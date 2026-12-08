"""Authenticated multipart client for uploading source files to Knowledge API."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .settings import KnowledgeApiSettings


class KnowledgeUploadError(RuntimeError):
    """Raised when Knowledge API upload fails or returns an invalid response."""


@dataclass(frozen=True)
class UploadedFile:
    file_id: str
    file_name: str
    file_ver_id: str


@dataclass(frozen=True)
class UploadFailure:
    file: str
    error: str


@dataclass(frozen=True)
class UploadResult:
    status: str
    results: tuple[UploadedFile, ...]
    failures: tuple[UploadFailure, ...]
    message: str = ""


class KnowledgeUploadClient:
    """Upload one or more PDFs using repeated multipart `files` fields."""

    def __init__(self, settings: KnowledgeApiSettings) -> None:
        self._settings = settings

    def upload(self, files: Sequence[tuple[str, bytes]]) -> UploadResult:
        if not self._settings.origin:
            raise KnowledgeUploadError("Set KNOWLEDGE_API_ORIGIN before uploading files.")
        if not self._settings.upload_path:
            raise KnowledgeUploadError("Set KNOWLEDGE_API_UPLOAD_PATH to the upload route.")
        if not self._settings.api_token:
            raise KnowledgeUploadError("Set KNOWLEDGE_API_TOKEN to the Knowledge API JWT.")
        if not self._settings.auth_header:
            raise KnowledgeUploadError("Set KNOWLEDGE_API_AUTH_HEADER.")
        if not files:
            raise KnowledgeUploadError("Select at least one file to upload.")

        boundary = "----IntelligentSearch" + uuid.uuid4().hex
        chunks: list[bytes] = []
        for filename, content in files:
            safe_name = PurePath(filename.replace("\\", "/")).name
            safe_name = safe_name.replace('"', "_").replace("\r", "_").replace("\n", "_")
            chunks.extend([
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="files"; filename="{safe_name}"\r\n'.encode(),
                b"Content-Type: application/pdf\r\n\r\n",
                content,
                b"\r\n",
            ])
        chunks.append(f"--{boundary}--\r\n".encode())
        body = b"".join(chunks)

        token = (self._settings.api_token or "").strip()
        scheme = self._settings.auth_scheme.strip()
        while scheme and token.casefold().startswith((scheme + " ").casefold()):
            token = token[len(scheme):].strip()
        authorization = f"{scheme} {token}" if scheme else token
        url = self._settings.origin + "/" + self._settings.upload_path.lstrip("/")
        request = Request(
            url,
            data=body,
            headers={
                self._settings.auth_header: authorization,
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._settings.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 401:
                detail = "JWT missing, expired, or rejected; check KNOWLEDGE_API_TOKEN and the auth scheme."
            elif exc.code == 403:
                detail = "JWT accepted but not authorized to upload files."
            else:
                detail = f"Knowledge upload API returned HTTP {exc.code}."
            raise KnowledgeUploadError(detail) from exc
        except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise KnowledgeUploadError("Could not read a valid Knowledge upload response.") from exc
        return self._parse_response(payload)

    @staticmethod
    def _parse_response(payload: Any) -> UploadResult:
        if not isinstance(payload, dict):
            raise KnowledgeUploadError(
                "Knowledge upload response must be a JSON object; "
                f"received {type(payload).__name__}."
            )
        # Some API gateways wrap all or part of the documented body in `data`.
        wrapped = payload.get("data")
        if isinstance(wrapped, dict) and {"status", "results", "failures"}.intersection(wrapped):
            payload = {**payload, **wrapped}
        status = payload.get("status")
        results = payload.get("results")
        failures = payload.get("failures")
        message = payload.get("message", "")
        if failures is None and status == "success" and isinstance(results, list):
            failures = []
        invalid_fields = []
        if not isinstance(status, str):
            invalid_fields.append(f"status ({type(status).__name__})")
        if not isinstance(results, list):
            invalid_fields.append(f"results ({type(results).__name__})")
        if not isinstance(failures, list):
            invalid_fields.append(f"failures ({type(failures).__name__})")
        if not isinstance(message, str):
            invalid_fields.append(f"message ({type(message).__name__})")
        if invalid_fields:
            keys = ", ".join(sorted(str(key) for key in payload.keys())) or "none"
            raise KnowledgeUploadError(
                "Knowledge upload response shape mismatch. Expected top-level "
                "status (string), results (array), failures (array); invalid/missing: "
                + ", ".join(invalid_fields)
                + f". Available response keys: {keys}."
            )

        parsed_results: list[UploadedFile] = []
        for row in results:
            if not isinstance(row, dict):
                raise KnowledgeUploadError("Each Knowledge upload result must be an object.")
            file_id, file_name, file_ver_id = (
                row.get("file_id"), row.get("file_name"), row.get("file_ver_id")
            )
            if not all(isinstance(value, str) and value.strip()
                       for value in (file_id, file_name, file_ver_id)):
                raise KnowledgeUploadError("Upload results need string file_id, file_name, and file_ver_id values.")
            parsed_results.append(UploadedFile(file_id, file_name, file_ver_id))

        parsed_failures: list[UploadFailure] = []
        for row in failures:
            if not isinstance(row, dict):
                raise KnowledgeUploadError("Each Knowledge upload failure must be an object.")
            filename, error = row.get("file"), row.get("error")
            if not isinstance(filename, str) or not isinstance(error, str):
                raise KnowledgeUploadError("Upload failures need string file and error values.")
            parsed_failures.append(UploadFailure(filename, error))
        return UploadResult(status, tuple(parsed_results), tuple(parsed_failures), message)

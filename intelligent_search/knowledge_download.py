"""Authenticated retrieval of stored source PDFs from the Knowledge API."""
from __future__ import annotations

from email.message import Message
from pathlib import PurePath
from typing import NamedTuple
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .settings import KnowledgeApiSettings


class KnowledgeDownloadError(RuntimeError):
    """Raised when a stored source document cannot be downloaded."""


class DownloadedFile(NamedTuple):
    filename: str
    content: bytes


class KnowledgeDownloadClient:
    """Fetch a stored document using its Knowledge ``file_id``."""

    def __init__(self, settings: KnowledgeApiSettings) -> None:
        self._settings = settings

    def download(self, file_id: str) -> DownloadedFile:
        settings = self._settings
        if not settings.origin:
            raise KnowledgeDownloadError("Set KNOWLEDGE_API_ORIGIN before downloading files.")
        if not settings.download_path_template or "{file_id}" not in settings.download_path_template:
            raise KnowledgeDownloadError("Set KNOWLEDGE_API_DOWNLOAD_PATH_TEMPLATE with a {file_id} placeholder.")
        if not settings.api_token:
            raise KnowledgeDownloadError("Set KNOWLEDGE_API_TOKEN to the Knowledge API JWT.")
        if not settings.auth_header:
            raise KnowledgeDownloadError("Set KNOWLEDGE_API_AUTH_HEADER.")

        path = settings.download_path_template.format(file_id=quote(file_id, safe=""))
        url = settings.origin + "/" + path.lstrip("/")
        token = (settings.api_token or "").strip()
        scheme = settings.auth_scheme.strip()
        while scheme and token.casefold().startswith((scheme + " ").casefold()):
            token = token[len(scheme):].strip()
        authorization = f"{scheme} {token}" if scheme else token
        request = Request(url, headers={
            settings.auth_header: authorization,
            "Accept": "application/pdf, application/octet-stream, */*",
        }, method="GET")
        try:
            with urlopen(request, timeout=settings.timeout_seconds) as response:
                content = response.read()
                content_type = response.headers.get_content_type().lower()
                disposition = response.headers.get("Content-Disposition", "")
        except HTTPError as exc:
            if exc.code == 401:
                detail = "JWT missing, expired, or rejected; check KNOWLEDGE_API_TOKEN and the auth scheme."
            elif exc.code == 403:
                detail = "JWT accepted but not authorized to download this file."
            elif exc.code == 404:
                detail = "Knowledge API could not find the uploaded file_id."
            else:
                detail = f"Knowledge file download API returned HTTP {exc.code}."
            raise KnowledgeDownloadError(detail) from exc
        except (URLError, TimeoutError) as exc:
            raise KnowledgeDownloadError("Could not reach the Knowledge file download API.") from exc

        # Download endpoints may omit Content-Type; PDF files start with the PDF magic header.
        if not content or (content_type not in {"application/pdf", "application/octet-stream"}
                           and not content.lstrip().startswith(b"%PDF-")):
            raise KnowledgeDownloadError(
                f"Knowledge download returned {content_type or 'an unknown content type'}, not PDF bytes."
            )
        if not content.startswith(b"%PDF-"):
            raise KnowledgeDownloadError("Knowledge download response is not a valid PDF document.")

        filename = ""
        if disposition:
            headers = Message()
            headers["content-disposition"] = disposition
            filename = headers.get_filename() or ""
        filename = PurePath(filename.replace("\\", "/")).name if filename else ""
        return DownloadedFile(filename or f"file-{file_id}.pdf", content)

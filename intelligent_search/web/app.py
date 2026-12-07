"""Loopback-only UI backend for running Knowledge Agent planning locally."""
from __future__ import annotations

import base64
import json
import uuid
from typing import Any

import pymupdf as fitz
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..agents.knowledge_catalogue import KnowledgeCatalogueClient, KnowledgeCatalogueError
from ..agents.knowledge_processing import (
    FileProfile, KnowledgeRequest, KnowledgeTools, PlanValidationError,
)
from ..agents.factory import build_knowledge_processing_agent
from ..knowledge_upload import KnowledgeUploadClient, KnowledgeUploadError
from ..settings import KnowledgeApiSettings, PROJECT_ROOT, load_env_file

load_env_file()
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_RENDERED_PAGES = 12
FILES: dict[str, tuple[str, bytes, int]] = {}
EXTRACTION_FIELDS = (
    "extract_headers",
    "extract_footers",
    "extract_footnotes",
    "extract_tables",
    "extract_hyperlinks",
    "extract_images",
)


class LocalPlanningTools(KnowledgeTools):
    """Ephemeral, loopback-scoped tools; this adapter cannot create knowledge."""

    def __init__(self, chunking_schemas: dict[str, dict[str, Any]],
                 extraction_options: frozenset[str], embedding_models: frozenset[str]) -> None:
        self.schemas = chunking_schemas
        self.extraction_options = extraction_options
        self.embedding_models = embedding_models
        self._visual_inputs: dict[str, tuple[str, ...]] = {}

    def authorize_files(self, user_id: str, project_scope: str, file_ids: Any) -> None:
        if user_id != "local-ui" or project_scope != "local-session" or any(fid not in FILES for fid in file_ids):
            raise PlanValidationError("Uploaded files are not available in this local session.")

    def profile_file(self, file_id: str, page_range: tuple[int, int] | None) -> FileProfile:
        name, raw, page_count = FILES[file_id]
        start, end = page_range or (1, page_count)
        if start < 1 or end < start or end > page_count:
            raise PlanValidationError(f"Page range is outside {name} ({page_count} pages).")
        if end - start + 1 > MAX_RENDERED_PAGES:
            raise PlanValidationError(f"Select no more than {MAX_RENDERED_PAGES} pages per PDF for a planning request.")
        document = fitz.open(stream=raw, filetype="pdf")
        images: list[str] = []
        for index in range(start - 1, end):
            pixmap = document[index].get_pixmap(matrix=fitz.Matrix(1.15, 1.15), alpha=False)
            images.append("data:image/png;base64," + base64.b64encode(pixmap.tobytes("png")).decode("ascii"))
        self._visual_inputs[file_id] = tuple(images)
        return FileProfile(file_id=file_id, source_name=name, page_count=page_count, document_type="PDF",
                           is_scanned=None, has_tables=None, has_images=None)

    def get_visual_inputs(self, file_ids: Any, page_ranges: Any) -> dict[str, tuple[str, ...]]:
        return {file_id: self._visual_inputs[file_id] for file_id in file_ids}

    def get_extraction_options(self) -> frozenset[str]:
        return self.extraction_options

    def get_chunking_schemas(self) -> dict[str, dict[str, Any]]:
        return self.schemas

    def get_approved_embedding_models(self) -> frozenset[str]:
        return self.embedding_models

    def validate_chunking_parameters(self, strategy_id: int, parameters: Any,
                                     strategy_schema: Any) -> None:
        KnowledgeCatalogueClient.validate_chunking_parameters(strategy_id, parameters, strategy_schema)

    def create_knowledge(self, request: Any, plan: Any, idempotency_key: str) -> Any:
        raise RuntimeError("The local UI is planning-only; connect the deployed Knowledge API adapter to submit.")

    def get_processing_snapshot(self, job_id: str) -> Any:
        raise RuntimeError("Processing status is unavailable in planning-only mode.")


def _knowledge_api_calls(settings: KnowledgeApiSettings) -> list[str]:
    api_root = f"{settings.origin}{settings.base_path}"
    return [
        f"GET {api_root}{settings.chunking_strategy_master_path}",
        f"GET {api_root}{settings.chunking_strategy_params_path}",
        f"GET {api_root}{settings.embedding_models_path or '<KNOWLEDGE_API_EMBEDDING_MODELS_PATH not configured>'}",
    ]


def _upload_api_call(settings: KnowledgeApiSettings) -> str:
    return f"POST {settings.origin}/{settings.upload_path.lstrip('/')}"


app = FastAPI(title="Intelligent Search Agent UI", docs_url=None, redoc_url=None)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "local-planning-only"}


@app.get("/api/capabilities")
def capabilities() -> dict[str, Any]:
    settings = KnowledgeApiSettings.from_env()
    knowledge_calls = _knowledge_api_calls(settings)
    try:
        catalogue = KnowledgeCatalogueClient(settings)
        schemas = catalogue.get_chunking_schemas()
        embedding_models = catalogue.fetch_embedding_models()
    except KnowledgeCatalogueError as exc:
        raise HTTPException(502, {"message": str(exc), "requested_by_ui": "GET /api/capabilities",
                                  "knowledge_api_calls": knowledge_calls}) from exc
    return {
        "strategies": list(schemas.values()),
        "extraction_options": list(EXTRACTION_FIELDS),
        "embedding_models": list(embedding_models),
        "api_calls": {
            "ui_to_local_backend": "GET /api/capabilities",
            "knowledge_api": knowledge_calls,
            "upload_api": _upload_api_call(settings),
        },
    }


@app.post("/api/upload")
async def upload_source_files(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Validate PDFs, forward them to Knowledge API, and return real IDs/page counts."""
    if not files:
        raise HTTPException(400, "Select at least one PDF to upload.")
    payloads: list[tuple[str, bytes]] = []
    page_counts: dict[str, int] = {}
    total_bytes = 0
    for upload in files:
        filename = upload.filename or ""
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(400, f"Only PDF files are supported: {filename or 'unnamed file'}.")
        content = await upload.read(MAX_UPLOAD_BYTES + 1)
        total_bytes += len(content)
        if len(content) > MAX_UPLOAD_BYTES or total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "The combined PDF upload must be 25 MB or smaller.")
        try:
            with fitz.open(stream=content, filetype="pdf") as document:
                page_count = document.page_count
                if page_count < 1:
                    raise ValueError("PDF has no pages")
        except Exception as exc:
            raise HTTPException(400, f"Could not read PDF {filename}.") from exc
        payloads.append((filename, content))
        page_counts[filename] = page_count

    settings = KnowledgeApiSettings.from_env()
    upload_call = _upload_api_call(settings)
    try:
        response = KnowledgeUploadClient(settings).upload(payloads)
    except KnowledgeUploadError as exc:
        raise HTTPException(502, {"message": str(exc), "knowledge_api_call": upload_call}) from exc
    return {
        "status": response.status,
        "results": [
            {"file_id": item.file_id, "file_name": item.file_name,
             "file_ver_id": item.file_ver_id,
             "page_count": page_counts.get(item.file_name)}
            for item in response.results
        ],
        "failures": [{"file": item.file, "error": item.error} for item in response.failures],
        "api_call": upload_call,
    }


@app.post("/api/plan")
async def create_plan(
    knowledge_name: str = Form(...), objective: str = Form(...),
    page_ranges: str = Form(...), extraction_options: str = Form("[]"),
    is_embedding: bool = Form(False), embedding_model_id: str = Form(""),
    knowledge_file_ids: str = Form(...),
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    if not knowledge_name.strip() or not objective.strip() or not files:
        raise HTTPException(400, "Knowledge name, objective, and at least one PDF are required.")
    try:
        ranges = json.loads(page_ranges)
        selected_options = json.loads(extraction_options)
        supplied_file_ids = json.loads(knowledge_file_ids)
    except json.JSONDecodeError as exc:
        raise HTTPException(400, "Page ranges and extraction options must be JSON.") from exc
    if (not isinstance(ranges, dict) or not isinstance(selected_options, list)
            or not isinstance(supplied_file_ids, list) or len(supplied_file_ids) != len(files)
            or any(not isinstance(item, str) or not item.strip() for item in supplied_file_ids)):
        raise HTTPException(400, "Invalid page ranges, extraction options, or Knowledge file IDs.")
    settings = KnowledgeApiSettings.from_env()
    knowledge_calls = _knowledge_api_calls(settings)
    try:
        catalogue = KnowledgeCatalogueClient(settings)
        schemas = catalogue.get_chunking_schemas()
        embedding_models = catalogue.fetch_embedding_models()
    except KnowledgeCatalogueError as exc:
        raise HTTPException(502, {"message": str(exc), "knowledge_api_calls": knowledge_calls}) from exc
    allowed_options = frozenset(EXTRACTION_FIELDS)
    allowed_models = frozenset(str(model["model_id"]) for model in embedding_models)
    if any(not isinstance(item, str) or item not in allowed_options for item in selected_options):
        raise HTTPException(400, "Selected extraction options are not recognized.")
    if is_embedding and embedding_model_id not in allowed_models:
        raise HTTPException(400, "Choose an embedding model returned by GET /master/model.")

    file_ids: list[str] = []
    request_ranges: dict[str, tuple[int, int]] = {}
    pending_files: dict[str, tuple[str, bytes, int]] = {}
    total_bytes = 0
    total_pages = 0
    for upload in files:
        if not upload.filename or not upload.filename.lower().endswith(".pdf"):
            raise HTTPException(400, "Only PDF uploads are supported.")
        raw = await upload.read(MAX_UPLOAD_BYTES + 1)
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Each PDF must be 25 MB or smaller.")
        total_bytes += len(raw)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "The combined PDF upload must be 25 MB or smaller.")
        try:
            document = fitz.open(stream=raw, filetype="pdf")
            page_count = document.page_count
            if page_count < 1:
                raise ValueError("Empty PDF")
        except Exception as exc:
            raise HTTPException(400, f"Could not read PDF {upload.filename}.") from exc
        value = ranges.get(upload.filename, [1, page_count])
        if not isinstance(value, list) or len(value) != 2 or any(not isinstance(x, int) for x in value):
            raise HTTPException(400, f"Invalid page range for {upload.filename}.")
        if value[0] < 1 or value[1] < value[0] or value[1] > page_count:
            raise HTTPException(400, f"Page range is outside {upload.filename} ({page_count} pages).")
        total_pages += value[1] - value[0] + 1
        if total_pages > MAX_RENDERED_PAGES:
            raise HTTPException(413, f"Select no more than {MAX_RENDERED_PAGES} pages total for one planning request.")
        file_id = str(uuid.uuid4())
        pending_files[file_id] = (upload.filename, raw, page_count)
        file_ids.append(file_id)
        request_ranges[file_id] = (value[0], value[1])

    FILES.update(pending_files)
    tools = LocalPlanningTools(schemas, allowed_options, allowed_models)
    agent = build_knowledge_processing_agent(tools)
    request = KnowledgeRequest(
        objective=objective.strip(), user_id="local-ui", project_scope="local-session",
        file_ids=tuple(file_ids), knowledge_name=knowledge_name.strip(),
        page_ranges=request_ranges,
        constraints={"extraction_options": {name: name in selected_options for name in allowed_options},
                     "is_embedding": is_embedding, "embedding_model_id": embedding_model_id or None},
    )
    try:
        plan = agent.plan(request)
    except PlanValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc
    finally:
        for file_id in file_ids:
            FILES.pop(file_id, None)
    strategy = schemas[str(plan.chunking_strategy_id)]
    request_body = {
        "file_id": [
            {"file_id": api_file_id, "start_page": page_range[0], "end_page": page_range[1]}
            for api_file_id, page_range in zip(supplied_file_ids, request_ranges.values())
        ],
        **{field: bool(plan.extraction_options.get(field, False)) for field in EXTRACTION_FIELDS},
        "knowledge_name": knowledge_name.strip(),
        "operation": "create",
        "is_embedding": plan.is_embedding,
        "embedding_model_id": plan.embedding_model_id or "",
        "is_checker": False,
        "strategy_id": str(plan.chunking_strategy_id),
        "strategy_parameter": dict(plan.chunking_parameters),
    }
    return {
        "document_perspective": plan.document_perspective,
        "strategy_id": plan.chunking_strategy_id,
        "strategy_name": strategy["strategy_name"],
        "chunking_parameters": dict(plan.chunking_parameters),
        "extraction_options": dict(plan.extraction_options),
        "is_embedding": plan.is_embedding,
        "embedding_model_id": plan.embedding_model_id,
        "rationale": plan.rationale,
        "warnings": list(plan.warnings),
        "request_body": request_body,
        "verdict": "request_body_ready",
        "validation": {"agent_validation": "passed", "strategy_catalogue": "live API",
                       "embedding_models": "live API"},
    }


@app.get("/")
@app.get("/ui")
def index() -> FileResponse:
    return FileResponse(PROJECT_ROOT / "intelligent_search" / "web" / "index.html")

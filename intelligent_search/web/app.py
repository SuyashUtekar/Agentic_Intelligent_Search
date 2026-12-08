"""Loopback-only UI backend for running Knowledge Agent planning locally."""
from __future__ import annotations

import base64
import json
from typing import Any

import pymupdf as fitz
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..agents.knowledge_catalogue import KnowledgeCatalogueClient, KnowledgeCatalogueError
from ..agents.knowledge_processing import (
    FileProfile, KnowledgeRequest, KnowledgeTools, PlanValidationError,
)
from ..agents.factory import build_knowledge_processing_agent
from ..agents.orchestrator import OrchestratorAgent
from ..agents.workflow_store import WorkflowStore
from ..knowledge_upload import KnowledgeUploadClient, KnowledgeUploadError
from ..knowledge_download import KnowledgeDownloadClient, KnowledgeDownloadError
from ..settings import KnowledgeApiSettings, PROJECT_ROOT, load_env_file

load_env_file()
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_RENDERED_PAGES = 12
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
                 extraction_options: frozenset[str], embedding_models: frozenset[str],
                 download_client: KnowledgeDownloadClient) -> None:
        self.schemas = chunking_schemas
        self.extraction_options = extraction_options
        self.embedding_models = embedding_models
        self.download_client = download_client
        self._visual_inputs: dict[str, tuple[str, ...]] = {}
        self._rendered_page_count = 0

    def authorize_files(self, user_id: str, project_scope: str, file_ids: Any) -> None:
        if user_id != "local-ui" or project_scope != "local-session" or not file_ids or any(not fid for fid in file_ids):
            raise PlanValidationError("A valid uploaded Knowledge file_id is required for each source file.")

    def profile_file(self, file_id: str, page_range: tuple[int, int] | None) -> FileProfile:
        try:
            downloaded = self.download_client.download(file_id)
        except KnowledgeDownloadError as exc:
            raise PlanValidationError(f"Could not download Knowledge file {file_id}: {exc}") from exc
        name, raw = downloaded
        try:
            document = fitz.open(stream=raw, filetype="pdf")
        except Exception as exc:
            raise PlanValidationError(f"Downloaded document {name} is not a readable PDF.") from exc
        page_count = document.page_count
        if page_count < 1:
            raise PlanValidationError(f"Downloaded document {name} has no pages.")
        start, end = page_range or (1, page_count)
        if start < 1 or end < start or end > page_count:
            raise PlanValidationError(f"Page range is outside {name} ({page_count} pages).")
        if end - start + 1 > MAX_RENDERED_PAGES:
            raise PlanValidationError(f"Select no more than {MAX_RENDERED_PAGES} pages per PDF for a planning request.")
        self._rendered_page_count += end - start + 1
        if self._rendered_page_count > MAX_RENDERED_PAGES:
            raise PlanValidationError(f"Select no more than {MAX_RENDERED_PAGES} pages total for a planning request.")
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


def _download_api_call(settings: KnowledgeApiSettings, file_id: str = "{fileId}") -> str:
    path = settings.download_path_template.format(file_id=file_id)
    return f"GET {settings.origin}/{path.lstrip('/')}"


app = FastAPI(title="Intelligent Search Agent UI", docs_url=None, redoc_url=None)
orchestrator = OrchestratorAgent(WorkflowStore())


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "local-planning-only"}


@app.get("/api/tasks/{task_id}")
def get_task_status(task_id: str) -> dict[str, Any]:
    task = orchestrator.get_task(task_id)
    if task is None:
        raise HTTPException(404, "Workflow task was not found.")
    return {key: task[key] for key in (
        "task_id", "task_type", "status", "current_agent", "created_at", "updated_at",
        "result", "error",
    )}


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
        "download_api": _download_api_call(settings),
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
        "message": response.message,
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
) -> dict[str, Any]:
    if not knowledge_name.strip() or not objective.strip():
        raise HTTPException(400, "Knowledge name and objective are required.")
    try:
        ranges = json.loads(page_ranges)
        selected_options = json.loads(extraction_options)
        supplied_file_ids = json.loads(knowledge_file_ids)
    except json.JSONDecodeError as exc:
        raise HTTPException(400, "Page ranges and extraction options must be JSON.") from exc
    if (not isinstance(ranges, dict) or not isinstance(selected_options, list)
            or not isinstance(supplied_file_ids, list) or not supplied_file_ids
            or any(not isinstance(item, str) or not item.strip() for item in supplied_file_ids)
            or len(set(supplied_file_ids)) != len(supplied_file_ids)
            or set(ranges) != set(supplied_file_ids)):
        raise HTTPException(400, "Invalid page ranges, extraction options, or Knowledge file IDs.")
    request_ranges: dict[str, tuple[int, int]] = {}
    for file_id in supplied_file_ids:
        value = ranges.get(file_id, [1, 1])
        if not isinstance(value, list) or len(value) != 2 or any(not isinstance(x, int) for x in value):
            raise HTTPException(400, f"Invalid page range for Knowledge file {file_id}.")
        if value[0] < 1 or value[1] < value[0]:
            raise HTTPException(400, f"Invalid page range for Knowledge file {file_id}.")
        request_ranges[file_id] = (value[0], value[1])
    allowed_options = frozenset(EXTRACTION_FIELDS)
    request = KnowledgeRequest(
        objective=objective.strip(), user_id="local-ui", project_scope="local-session",
        file_ids=tuple(supplied_file_ids), knowledge_name=knowledge_name.strip(),
        page_ranges=request_ranges,
        constraints={"extraction_options": {name: name in selected_options for name in allowed_options},
                     "is_embedding": is_embedding, "embedding_model_id": embedding_model_id or None},
    )
    task_id = orchestrator.begin_knowledge_plan(request)
    settings = KnowledgeApiSettings.from_env()
    knowledge_calls = _knowledge_api_calls(settings)
    try:
        catalogue = KnowledgeCatalogueClient(settings)
        schemas = catalogue.get_chunking_schemas()
        embedding_models = catalogue.fetch_embedding_models()
    except KnowledgeCatalogueError as exc:
        orchestrator.fail_task(task_id, str(exc))
        raise HTTPException(502, {"message": str(exc), "task_id": task_id,
                                  "knowledge_api_calls": knowledge_calls}) from exc
    allowed_models = frozenset(str(model["model_id"]) for model in embedding_models)
    if any(not isinstance(item, str) or item not in allowed_options for item in selected_options):
        orchestrator.fail_task(task_id, "Selected extraction options are not recognized.")
        raise HTTPException(400, "Selected extraction options are not recognized.")
    if is_embedding and embedding_model_id not in allowed_models:
        orchestrator.fail_task(task_id, "Choose an embedding model returned by GET /master/model.")
        raise HTTPException(400, "Choose an embedding model returned by GET /master/model.")

    try:
        tools = LocalPlanningTools(schemas, allowed_options, allowed_models,
                                   KnowledgeDownloadClient(settings))
        agent = build_knowledge_processing_agent(tools)
        plan = orchestrator.delegate_knowledge_plan(task_id, request, agent)
        request_body = agent.build_create_request_body(request, plan)
    except PlanValidationError as exc:
        orchestrator.fail_task(task_id, str(exc), current_agent="knowledge_processing_agent")
        raise HTTPException(422, {"message": str(exc), "task_id": task_id}) from exc
    except Exception as exc:
        orchestrator.fail_task(task_id, str(exc), current_agent="knowledge_processing_agent")
        raise HTTPException(502, {"message": str(exc), "task_id": task_id}) from exc
    strategy = schemas[str(plan.chunking_strategy_id)]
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
        "task_id": task_id,
        "task_status": "plan_ready",
        "orchestrator": "orchestrator_agent",
        "delegated_agent": "knowledge_processing_agent",
        "request_body": request_body,
        "verdict": "request_body_ready",
        "validation": {"agent_validation": "passed", "strategy_catalogue": "live API",
                       "embedding_models": "live API"},
        "api_calls": {"knowledge_catalogue": knowledge_calls,
                       "file_download": [_download_api_call(settings, file_id)
                                         for file_id in supplied_file_ids]},
    }


@app.get("/")
@app.get("/ui")
def index() -> FileResponse:
    return FileResponse(PROJECT_ROOT / "intelligent_search" / "web" / "index.html")

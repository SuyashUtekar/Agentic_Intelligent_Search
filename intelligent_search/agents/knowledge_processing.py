"""Knowledge Processing Agent core, independent of API/framework details.

The agent plans with an injected planner, validates the plan against live
capabilities, and submits work through an injected Knowledge API adapter.
Document extraction, chunking, consolidation, embedding and Kafka execution
remain the responsibility of the existing deterministic pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Protocol, Sequence


class KnowledgeAgentError(Exception):
    """Base error for planning, validation, or submission failures."""


class PlanValidationError(KnowledgeAgentError):
    """Raised when a proposed plan exceeds supported capabilities."""


class ProcessorStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class KnowledgeRequest:
    """User-authorized inputs for creating a knowledge candidate."""

    objective: str
    user_id: str
    project_scope: str
    file_ids: tuple[str, ...]
    knowledge_name: str
    page_ranges: Mapping[str, tuple[int, int]] = field(default_factory=dict)
    constraints: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class FileProfile:
    file_id: str
    source_name: str | None = None
    page_count: int | None = None
    document_type: str | None = None
    is_scanned: bool | None = None
    has_tables: bool | None = None
    has_images: bool | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlanningContext:
    """Capabilities and profiles supplied by trusted application tools."""

    profiles: tuple[FileProfile, ...]
    extraction_options: frozenset[str]
    chunking_schemas: Mapping[str, Mapping[str, object]]
    embedding_models: frozenset[str]
    visual_inputs: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    constraints: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ProcessingPlan:
    """A candidate plan produced by the planner and checked before use."""

    extraction_options: Mapping[str, bool]
    chunking_strategy_id: int
    chunking_parameters: Mapping[str, object]
    is_embedding: bool
    embedding_model_id: str | None
    rationale: str
    document_perspective: str = ""
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class KnowledgeSubmission:
    knowledge_id: str
    job_id: str
    configuration_snapshot_id: str


@dataclass(frozen=True)
class ProcessingSnapshot:
    """Normalized job state; API-specific status values belong in adapters."""

    job_id: str
    overall_status: str
    is_embedding: bool
    processors: Mapping[str, ProcessorStatus]
    artifact_refs: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class WorkflowAssessment:
    state: str
    completed_processors: tuple[str, ...]
    pending_processors: tuple[str, ...]
    failed_processors: tuple[str, ...]
    invariant_violations: tuple[str, ...]


class KnowledgeTools(Protocol):
    """Authorized adapters to existing Knowledge services and APIs."""

    def authorize_files(self, user_id: str, project_scope: str,
                        file_ids: Sequence[str]) -> None: ...

    def profile_file(self, file_id: str,
                     page_range: tuple[int, int] | None) -> FileProfile: ...

    def get_extraction_options(self) -> frozenset[str]: ...

    def get_chunking_schemas(self) -> Mapping[str, Mapping[str, object]]: ...

    def get_approved_embedding_models(self) -> frozenset[str]: ...

    def get_visual_inputs(self, file_ids: Sequence[str],
                          page_ranges: Mapping[str, tuple[int, int]]) -> Mapping[str, tuple[str, ...]]: ...

    def validate_chunking_parameters(
        self,
        strategy_id: int,
        parameters: Mapping[str, object],
        strategy_schema: Mapping[str, object],
    ) -> None: ...

    def create_knowledge(self, request: KnowledgeRequest,
                         plan: ProcessingPlan,
                         idempotency_key: str) -> KnowledgeSubmission: ...

    def get_processing_snapshot(self, job_id: str) -> ProcessingSnapshot: ...


class KnowledgePlanner(Protocol):
    """Model-backed or rule-backed planner; its decisions are not authority."""

    def create_plan(self, request: KnowledgeRequest,
                    context: PlanningContext) -> ProcessingPlan: ...


class KnowledgeProcessingAgent:
    """Plan, validate, submit, and observe a Knowledge processing job."""

    PROCESSORS = (
        "data_extractor",
        "chunking_processor",
        "visual_intelligence_processor",
        "data_consolidator",
        "embedding_processor",
    )

    def __init__(self, tools: KnowledgeTools, planner: KnowledgePlanner) -> None:
        self._tools = tools
        self._planner = planner

    def plan(self, request: KnowledgeRequest) -> ProcessingPlan:
        """Profile authorized inputs, obtain capabilities, and validate a plan."""
        self._validate_request(request)
        self._tools.authorize_files(request.user_id, request.project_scope,
                                    request.file_ids)
        profiles = tuple(
            self._tools.profile_file(file_id, request.page_ranges.get(file_id))
            for file_id in request.file_ids
        )
        if {profile.file_id for profile in profiles} != set(request.file_ids):
            raise KnowledgeAgentError("File profiling returned an unexpected file set.")
        self._validate_profile_ranges(request, profiles)

        schemas = self._tools.get_chunking_schemas()
        context = PlanningContext(
            profiles=profiles,
            extraction_options=self._tools.get_extraction_options(),
            chunking_schemas=schemas,
            embedding_models=self._tools.get_approved_embedding_models(),
            visual_inputs=self._tools.get_visual_inputs(request.file_ids, request.page_ranges),
            constraints=request.constraints,
        )
        proposed = self._planner.create_plan(request, context)
        self._validate_plan(proposed, context)
        self._tools.validate_chunking_parameters(
            proposed.chunking_strategy_id,
            proposed.chunking_parameters,
            schemas[str(proposed.chunking_strategy_id)],
        )
        return proposed

    def build_create_request_body(self, request: KnowledgeRequest,
                                  plan: ProcessingPlan) -> dict[str, object]:
        """Build the reviewable Knowledge create contract from a validated plan."""
        self._validate_request(request)
        schemas = self._tools.get_chunking_schemas()
        context = PlanningContext(
            profiles=(),
            extraction_options=self._tools.get_extraction_options(),
            chunking_schemas=schemas,
            embedding_models=self._tools.get_approved_embedding_models(),
            constraints=request.constraints,
        )
        self._validate_plan(plan, context)
        self._tools.validate_chunking_parameters(
            plan.chunking_strategy_id,
            plan.chunking_parameters,
            schemas[str(plan.chunking_strategy_id)],
        )
        return {
            "file_id": [
                {"file_id": file_id,
                 "start_page": request.page_ranges[file_id][0],
                 "end_page": request.page_ranges[file_id][1]}
                for file_id in request.file_ids
            ],
            **{field: bool(plan.extraction_options.get(field, False))
               for field in context.extraction_options},
            "knowledge_name": request.knowledge_name,
            "operation": "create",
            "is_embedding": plan.is_embedding,
            "embedding_model_id": plan.embedding_model_id or "",
            "is_checker": False,
            "strategy_id": str(plan.chunking_strategy_id),
            "strategy_parameter": dict(plan.chunking_parameters),
        }

    def submit(self, request: KnowledgeRequest, plan: ProcessingPlan,
               idempotency_key: str) -> KnowledgeSubmission:
        """Revalidate and submit through the Knowledge API adapter."""
        if not idempotency_key.strip():
            raise PlanValidationError("An idempotency key is required for submission.")
        self._validate_request(request)
        self._tools.authorize_files(request.user_id, request.project_scope,
                                    request.file_ids)
        context = PlanningContext(
            profiles=(),
            extraction_options=self._tools.get_extraction_options(),
            chunking_schemas=self._tools.get_chunking_schemas(),
            embedding_models=self._tools.get_approved_embedding_models(),
            visual_inputs={},
            constraints={},
        )
        self._validate_plan(plan, context)
        self._tools.validate_chunking_parameters(
            plan.chunking_strategy_id,
            plan.chunking_parameters,
            context.chunking_schemas[str(plan.chunking_strategy_id)],
        )
        return self._tools.create_knowledge(request, plan, idempotency_key)

    def observe(self, job_id: str) -> tuple[ProcessingSnapshot, WorkflowAssessment]:
        """Read one durable job snapshot and assess known pipeline invariants."""
        snapshot = self._tools.get_processing_snapshot(job_id)
        if snapshot.job_id != job_id:
            raise KnowledgeAgentError("Job-status adapter returned a mismatched job ID.")

        expected = set(self.PROCESSORS)
        missing = expected - set(snapshot.processors)
        violations: list[str] = []
        if missing:
            violations.append("Missing processor states: " + ", ".join(sorted(missing)))

        states = snapshot.processors
        chunking = states.get("chunking_processor")
        visual = states.get("visual_intelligence_processor")
        consolidator = states.get("data_consolidator")
        embedding = states.get("embedding_processor")
        is_embedding = snapshot.is_embedding
        if consolidator == ProcessorStatus.SUCCESS and (
            chunking != ProcessorStatus.SUCCESS or visual != ProcessorStatus.SUCCESS
        ):
            violations.append("Data Consolidator succeeded before both parallel branches.")
        if is_embedding and embedding == ProcessorStatus.SKIPPED:
            violations.append("Embedding was requested but the processor was skipped.")
        if not is_embedding and embedding not in (ProcessorStatus.SKIPPED,
                                                   ProcessorStatus.NOT_STARTED):
            violations.append("Embedding ran although is_embedding is false.")

        failed = tuple(sorted(name for name, status in states.items()
                              if status == ProcessorStatus.FAILED))
        completed = tuple(sorted(name for name, status in states.items()
                                 if status == ProcessorStatus.SUCCESS
                                 or (name == "embedding_processor" and not is_embedding
                                     and status in (ProcessorStatus.SKIPPED,
                                                    ProcessorStatus.NOT_STARTED))))
        pending = tuple(sorted(name for name, status in states.items()
                               if status in (ProcessorStatus.NOT_STARTED,
                                             ProcessorStatus.IN_PROGRESS)))
        if violations or failed:
            state = "needs_attention"
        elif not pending and not missing:
            state = "processing_complete"
        else:
            state = "processing"
        return snapshot, WorkflowAssessment(
            state=state,
            completed_processors=completed,
            pending_processors=pending,
            failed_processors=failed,
            invariant_violations=tuple(violations),
        )

    @staticmethod
    def _validate_request(request: KnowledgeRequest) -> None:
        if not request.objective.strip() or not request.knowledge_name.strip():
            raise PlanValidationError("Objective and knowledge name are required.")
        if not request.user_id or not request.project_scope:
            raise PlanValidationError("User and project scope are required.")
        if not request.file_ids or len(set(request.file_ids)) != len(request.file_ids):
            raise PlanValidationError("Provide unique source file IDs.")
        if set(request.page_ranges) != set(request.file_ids):
            raise PlanValidationError("Provide a page range for every selected source file.")
        for file_id, page_range in request.page_ranges.items():
            if (len(page_range) != 2 or page_range[0] < 1
                    or page_range[1] < page_range[0]):
                raise PlanValidationError(f"Invalid page range for file {file_id}.")

    @staticmethod
    def _validate_profile_ranges(request: KnowledgeRequest,
                                 profiles: Sequence[FileProfile]) -> None:
        profile_by_id = {profile.file_id: profile for profile in profiles}
        for file_id, (_, last_page) in request.page_ranges.items():
            page_count = profile_by_id[file_id].page_count
            if page_count is not None and last_page > page_count:
                raise PlanValidationError(
                    f"Page range for file {file_id} exceeds its {page_count} pages."
                )

    @staticmethod
    def _validate_plan(plan: ProcessingPlan, context: PlanningContext) -> None:
        if not plan.rationale.strip():
            raise PlanValidationError("The plan must include a concise rationale.")
        if any(not isinstance(enabled, bool)
               for enabled in plan.extraction_options.values()):
            raise PlanValidationError("Extraction option values must be boolean.")
        unknown_options = set(plan.extraction_options) - context.extraction_options
        if unknown_options:
            raise PlanValidationError(
                "Unsupported extraction options: " + ", ".join(sorted(unknown_options))
            )
        requested_options = context.constraints.get("extraction_options")
        if isinstance(requested_options, Mapping) and dict(plan.extraction_options) != dict(requested_options):
            raise PlanValidationError("The proposed extraction options differ from the user's selected options.")
        if (not isinstance(plan.chunking_strategy_id, int)
                or isinstance(plan.chunking_strategy_id, bool)
                or plan.chunking_strategy_id <= 0):
            raise PlanValidationError("The selected chunking strategy ID is invalid.")
        strategy_key = str(plan.chunking_strategy_id)
        if strategy_key not in context.chunking_schemas:
            raise PlanValidationError("The selected chunking strategy is not supported.")
        if plan.is_embedding:
            if not plan.embedding_model_id:
                raise PlanValidationError("An embedding model is required when embeddings are enabled.")
            if plan.embedding_model_id not in context.embedding_models:
                raise PlanValidationError("The selected embedding model is not approved.")
        elif plan.embedding_model_id is not None:
            raise PlanValidationError("Do not select an embedding model when embeddings are disabled.")
        requested_embedding = context.constraints.get("is_embedding")
        if isinstance(requested_embedding, bool) and plan.is_embedding != requested_embedding:
            raise PlanValidationError("The proposed embedding setting differs from the user's selection.")
        requested_model = context.constraints.get("embedding_model_id")
        if plan.is_embedding and isinstance(requested_model, str) and plan.embedding_model_id != requested_model:
            raise PlanValidationError("The proposed embedding model differs from the user's selection.")

        # Strategy schemas can be application-specific; the trusted adapter
        # performs exact type/range validation against the current schema.
        # This local check prevents unsupported fields even if the adapter is lax.
        schema = context.chunking_schemas[strategy_key]
        properties = schema.get("properties", {})
        if isinstance(properties, Mapping):
            unknown = set(plan.chunking_parameters) - set(properties)
            if unknown:
                raise PlanValidationError(
                    "Unsupported chunking parameters: " + ", ".join(sorted(unknown))
                )


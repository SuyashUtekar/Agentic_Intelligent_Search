"""Versioned contracts exchanged between the supervisor and specialist agents."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AgentRunStatus(StrEnum):
    COMPLETED = "completed"
    NEEDS_HUMAN = "needs_human"
    FAILED = "failed"


class WorkflowStatus(StrEnum):
    CREATED = "created"
    RUNNING = "running"
    WAITING_FOR_HUMAN = "waiting_for_human"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowType(StrEnum):
    KNOWLEDGE_CREATE = "knowledge_create"
    KNOWLEDGE_STATUS = "knowledge_status"
    SEARCH = "search"
    SEARCH_CONFIGURATION = "search_configuration"


class ExecutionLimits(ContractModel):
    max_iterations: int = Field(default=3, ge=1, le=20)
    max_tool_calls: int = Field(default=30, ge=1, le=500)
    max_execution_seconds: int = Field(default=1800, ge=1, le=86400)
    max_total_tokens: int | None = Field(default=None, ge=1)
    max_estimated_cost: float | None = Field(default=None, gt=0)


class AgentRequest(ContractModel):
    schema_version: str = "1.0"
    task_id: str = Field(min_length=1, max_length=128)
    run_id: str = Field(min_length=1, max_length=128)
    parent_run_id: str | None = Field(default=None, max_length=128)
    agent_name: str = Field(min_length=1, max_length=128)
    objective: str = Field(min_length=1, max_length=4000)
    user_ref: str | None = Field(default=None, max_length=256)
    project_scope: str | None = Field(default=None, max_length=256)
    input_refs: list[str] = Field(default_factory=list)
    input: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    constraints: ExecutionLimits = Field(default_factory=ExecutionLimits)
    policy_context_ref: str | None = Field(default=None, max_length=256)
    correlation_id: str = Field(min_length=1, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentError(ContractModel):
    code: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=2000)
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class AgentDecision(ContractModel):
    decision: str = Field(min_length=1, max_length=128)
    rationale: str = Field(default="", max_length=4000)
    evidence_refs: list[str] = Field(default_factory=list)


class AgentMetrics(ContractModel):
    duration_ms: int | None = Field(default=None, ge=0)
    llm_calls: int = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    estimated_cost: float | None = Field(default=None, ge=0)


class BudgetUsage(ContractModel):
    iterations: int = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    llm_calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    estimated_cost: float = Field(default=0, ge=0)


class AgentResponse(ContractModel):
    schema_version: str = "1.0"
    task_id: str
    run_id: str
    agent_name: str
    status: AgentRunStatus
    summary: str = ""
    output: dict[str, Any] = Field(default_factory=dict)
    output_refs: list[str] = Field(default_factory=list)
    decisions: list[AgentDecision] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[AgentError] = Field(default_factory=list)
    metrics: AgentMetrics = Field(default_factory=AgentMetrics)
    requires_human_action: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class WorkflowState(ContractModel):
    schema_version: str = "1.0"
    task_id: str = Field(min_length=1, max_length=128)
    conversation_id: str | None = Field(default=None, max_length=128)
    workflow_type: WorkflowType
    status: WorkflowStatus = WorkflowStatus.CREATED
    current_agent: str | None = None
    current_run_id: str | None = None
    current_step: str | None = None
    user_ref: str | None = None
    project_scope: str | None = None
    knowledge_id: str | None = None
    job_id: str | None = None
    selected_knowledge_ids: list[str] = Field(default_factory=list)
    selected_search_config_id: str | None = None
    user_configuration: dict[str, Any] = Field(default_factory=dict)
    execution_history: list[dict[str, Any]] = Field(default_factory=list)
    budget_usage: BudgetUsage = Field(default_factory=BudgetUsage)
    retry_count: int = Field(default=0, ge=0)
    last_error: AgentError | None = None
    validation_decision: str | None = None
    correlation_id: str = Field(min_length=1, max_length=128)
    trace_id: str | None = None
    revision: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class HumanActionRequest(ContractModel):
    action_id: str = Field(min_length=1, max_length=128)
    task_id: str = Field(min_length=1, max_length=128)
    action_type: str = Field(min_length=1, max_length=128)
    summary: str = Field(min_length=1, max_length=2000)
    details_ref: str | None = None
    expires_at: datetime | None = None


class HumanActionDecision(ContractModel):
    action_id: str = Field(min_length=1, max_length=128)
    approved: bool
    reviewer_ref: str = Field(min_length=1, max_length=256)
    comment: str | None = Field(default=None, max_length=4000)
    decided_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

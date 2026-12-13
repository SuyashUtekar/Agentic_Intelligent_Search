"""Typed, allow-listed tool registry with authorization and audit hooks."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum
from time import perf_counter
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Protocol

from pydantic import BaseModel, ValidationError

if TYPE_CHECKING:
    from intelligent_search.core.state_store import SQLiteWorkflowStore


class ToolSideEffect(StrEnum):
    READ = "read"
    WRITE = "write"


class ToolAuthorizationError(PermissionError):
    pass


@dataclass(frozen=True, slots=True)
class ToolContext:
    task_id: str
    run_id: str
    agent_name: str
    user_ref: str | None
    project_scope: str | None
    correlation_id: str
    permitted_tools: frozenset[str]
    approved_write_tools: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    version: str
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    allowed_agents: frozenset[str]
    side_effect: ToolSideEffect
    required_scope: str | None = None


class ToolAuthorizer(Protocol):
    async def authorize(self, context: ToolContext, tool: ToolDefinition) -> bool: ...


class ToolAuditSink(Protocol):
    async def record(self, event: dict[str, Any]) -> None: ...


class ContextAllowListAuthorizer:
    """Enforce backend-minted tool grants; prompts are not an authorization source."""

    async def authorize(self, context: ToolContext, tool: ToolDefinition) -> bool:
        if tool.name not in context.permitted_tools:
            return False
        if tool.allowed_agents and context.agent_name not in tool.allowed_agents:
            return False
        if tool.required_scope and context.project_scope != tool.required_scope:
            return False
        if tool.side_effect == ToolSideEffect.WRITE:
            return tool.name in context.approved_write_tools
        return True


class LoggingToolAuditSink:
    """Log tool metadata only; never log input or output content."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("intelligent_search.tools.audit")

    async def record(self, event: dict[str, Any]) -> None:
        self._logger.info("tool_call", extra={"tool_audit": event})


class WorkflowStoreToolAuditSink:
    """Persist metadata-only tool audit records in the workflow event log."""

    def __init__(self, store: SQLiteWorkflowStore) -> None:
        self._store = store

    async def record(self, event: dict[str, Any]) -> None:
        self._store.append_event(
            task_id=event["task_id"],
            run_id=event["run_id"],
            event_type="tool_call",
            actor_ref=event["agent_name"],
            correlation_id=event["correlation_id"],
            event_data={
                "tool_name": event["tool_name"],
                "tool_version": event["tool_version"],
                "side_effect": event["side_effect"],
                "input_fields": event["input_fields"],
                "outcome": event["outcome"],
                "duration_ms": event["duration_ms"],
            },
        )


ToolHandler = Callable[[BaseModel, ToolContext], Awaitable[BaseModel | dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class _RegisteredTool:
    definition: ToolDefinition
    handler: ToolHandler


class ToolRegistry:
    def __init__(self, authorizer: ToolAuthorizer, audit_sink: ToolAuditSink) -> None:
        self._authorizer = authorizer
        self._audit_sink = audit_sink
        self._tools: dict[str, _RegisteredTool] = {}

    def register(self, definition: ToolDefinition, handler: ToolHandler) -> None:
        if definition.name in self._tools:
            raise ValueError(f"Tool already registered: {definition.name}")
        self._tools[definition.name] = _RegisteredTool(definition, handler)

    def available_to(self, agent_name: str) -> list[ToolDefinition]:
        return [
            item.definition
            for item in self._tools.values()
            if not item.definition.allowed_agents
            or agent_name in item.definition.allowed_agents
        ]

    async def invoke(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        context: ToolContext,
    ) -> BaseModel:
        registered = self._tools.get(name)
        if registered is None:
            raise KeyError(f"Unknown tool: {name}")
        definition = registered.definition
        started = perf_counter()
        input_fields = sorted(arguments.keys())
        outcome = "denied"
        try:
            if not await self._authorizer.authorize(context, definition):
                raise ToolAuthorizationError(f"Not authorized to call tool: {name}")
            parsed = definition.input_model.model_validate(arguments)
            raw_result = await registered.handler(parsed, context)
            if isinstance(raw_result, BaseModel):
                result = definition.output_model.model_validate(raw_result.model_dump())
            else:
                result = definition.output_model.model_validate(raw_result)
            outcome = "success"
            return result
        except ValidationError:
            outcome = "invalid_input"
            raise
        except ToolAuthorizationError:
            outcome = "denied"
            raise
        except Exception:
            outcome = "error"
            raise
        finally:
            await self._audit_sink.record(
                {
                    "task_id": context.task_id,
                    "run_id": context.run_id,
                    "agent_name": context.agent_name,
                    "tool_name": name,
                    "tool_version": definition.version,
                    "side_effect": definition.side_effect.value,
                    "input_fields": input_fields,
                    "outcome": outcome,
                    "duration_ms": round((perf_counter() - started) * 1000),
                    "correlation_id": context.correlation_id,
                }
            )

"""Bounded agent invocation that validates results and persists run state."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Iterable

from intelligent_search.core.agent import Agent
from intelligent_search.core.contracts import (
    AgentError,
    AgentRequest,
    AgentResponse,
    AgentRunStatus,
    BudgetUsage,
    WorkflowState,
    WorkflowStatus,
)
from intelligent_search.core.state_store import SQLiteWorkflowStore


class AgentExecutionError(RuntimeError):
    pass


class AgentRunner:
    def __init__(self, agents: Iterable[Agent], store: SQLiteWorkflowStore) -> None:
        self._agents: dict[str, Agent] = {}
        for agent in agents:
            if agent.name in self._agents:
                raise ValueError(f"Duplicate agent name: {agent.name}")
            self._agents[agent.name] = agent
        self._store = store

    async def run(self, request: AgentRequest) -> AgentResponse:
        agent = self._agents.get(request.agent_name)
        if agent is None:
            raise KeyError(f"Unknown agent: {request.agent_name}")
        state = self._store.get(request.task_id)
        if state is None:
            raise KeyError(f"Workflow task not found: {request.task_id}")
        if state.correlation_id != request.correlation_id:
            raise AgentExecutionError("Request correlation ID does not match workflow state")
        if state.status in {WorkflowStatus.SUCCEEDED, WorkflowStatus.CANCELLED}:
            raise AgentExecutionError(f"Workflow is terminal: {state.status.value}")
        was_retry = state.status == WorkflowStatus.FAILED
        state = self._store.update(
            state.model_copy(
                update={
                    "status": WorkflowStatus.RUNNING,
                    "current_agent": request.agent_name,
                    "current_run_id": request.run_id,
                    "current_step": "agent_execution",
                }
            ),
            expected_revision=state.revision,
            event_type="agent_run_started",
            actor_ref=request.agent_name,
            run_id=request.run_id,
            event_data={"agent_name": request.agent_name},
        )

        started_at = datetime.now(UTC)
        try:
            agent_result = await asyncio.wait_for(
                agent.run(request), timeout=request.constraints.max_execution_seconds
            )
            result = AgentResponse.model_validate(agent_result)
            if (
                result.task_id != request.task_id
                or result.run_id != request.run_id
                or result.agent_name != request.agent_name
            ):
                raise AgentExecutionError("Agent response identity does not match request")
        except asyncio.CancelledError:
            self._store.update(
                state.model_copy(update={"status": WorkflowStatus.CANCELLED}),
                expected_revision=state.revision,
                event_type="agent_run_cancelled",
                actor_ref=request.agent_name,
                run_id=request.run_id,
                event_data={"agent_name": request.agent_name},
            )
            raise
        except TimeoutError:
            result = self._failed_result(request, "AGENT_TIMEOUT", "Agent execution timed out")
        except Exception as exc:
            result = self._failed_result(
                request,
                "AGENT_EXECUTION_FAILED",
                f"Agent execution failed ({type(exc).__name__})",
            )

        final_status = {
            AgentRunStatus.COMPLETED: WorkflowStatus.SUCCEEDED,
            AgentRunStatus.NEEDS_HUMAN: WorkflowStatus.WAITING_FOR_HUMAN,
            AgentRunStatus.FAILED: WorkflowStatus.FAILED,
        }[result.status]
        finished_at = datetime.now(UTC)
        history = [
            *state.execution_history,
            {
                "run_id": request.run_id,
                "agent_name": request.agent_name,
                "status": result.status.value,
                "started_at": started_at.isoformat(),
                "finished_at": finished_at.isoformat(),
                "output_refs": result.output_refs,
                "error_codes": [error.code for error in result.errors],
            },
        ]
        last_error = result.errors[-1] if result.errors else None
        usage = state.budget_usage
        metrics = result.metrics
        updated_usage = BudgetUsage(
            iterations=usage.iterations + 1,
            tool_calls=usage.tool_calls + metrics.tool_calls,
            llm_calls=usage.llm_calls + metrics.llm_calls,
            input_tokens=usage.input_tokens + (metrics.input_tokens or 0),
            output_tokens=usage.output_tokens + (metrics.output_tokens or 0),
            estimated_cost=usage.estimated_cost + (metrics.estimated_cost or 0),
        )
        self._store.update(
            state.model_copy(
                update={
                    "status": final_status,
                    "current_agent": request.agent_name,
                    "current_run_id": request.run_id,
                    "execution_history": history,
                    "budget_usage": updated_usage,
                    "last_error": last_error,
                    "retry_count": state.retry_count + int(was_retry),
                }
            ),
            expected_revision=state.revision,
            event_type="agent_run_finished",
            actor_ref=request.agent_name,
            run_id=request.run_id,
            event_data={
                "agent_status": result.status.value,
                "error_codes": [error.code for error in result.errors],
            },
        )
        return result

    @staticmethod
    def _failed_result(request: AgentRequest, code: str, message: str) -> AgentResponse:
        return AgentResponse(
            task_id=request.task_id,
            run_id=request.run_id,
            agent_name=request.agent_name,
            status=AgentRunStatus.FAILED,
            summary="Agent execution failed",
            errors=[AgentError(code=code, message=message, retryable=code == "AGENT_TIMEOUT")],
        )

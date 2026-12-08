"""Supervisor/orchestrator for bounded Intelligent Search workflows."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Protocol

from .knowledge_processing import KnowledgeRequest, ProcessingPlan
from .workflow_store import WorkflowStore


class KnowledgePlanningAgent(Protocol):
    def plan(self, request: KnowledgeRequest) -> ProcessingPlan: ...


class OrchestratorAgent:
    """Route a knowledge-creation intent to its specialist planning agent."""

    def __init__(self, store: WorkflowStore) -> None:
        self._store = store

    @staticmethod
    def _request_payload(request: KnowledgeRequest) -> dict[str, Any]:
        return {
            "objective": request.objective,
            "knowledge_name": request.knowledge_name,
            "user_id": request.user_id,
            "project_scope": request.project_scope,
            "file_ids": list(request.file_ids),
            "page_ranges": {key: list(value) for key, value in request.page_ranges.items()},
            "constraints": dict(request.constraints),
        }

    def begin_knowledge_plan(self, request: KnowledgeRequest) -> str:
        return self._store.create("knowledge_creation_plan", self._request_payload(request))

    def delegate_knowledge_plan(self, task_id: str, request: KnowledgeRequest,
                                specialist: KnowledgePlanningAgent) -> ProcessingPlan:
        try:
            self._store.update(task_id, "delegated", "knowledge_processing_agent")
            self._store.update(task_id, "in_progress", "knowledge_processing_agent")
            plan = specialist.plan(request)
            result = asdict(plan)
            result["warnings"] = list(plan.warnings)
            self._store.update(task_id, "plan_ready", "orchestrator_agent", result=result)
            return plan
        except Exception as exc:
            self.fail_task(task_id, str(exc), current_agent="knowledge_processing_agent")
            raise

    def plan_knowledge(self, request: KnowledgeRequest,
                       specialist: KnowledgePlanningAgent) -> tuple[str, ProcessingPlan]:
        task_id = self.begin_knowledge_plan(request)
        return task_id, self.delegate_knowledge_plan(task_id, request, specialist)

    def fail_task(self, task_id: str, error: str,
                  current_agent: str = "orchestrator_agent") -> None:
        self._store.update(task_id, "failed", current_agent, error=error)

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        return self._store.get(task_id)

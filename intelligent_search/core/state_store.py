"""SQLAlchemy ORM store for workflow state and append-only execution events."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import URL, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.orm.exc import StaleDataError

from intelligent_search.core.contracts import WorkflowState, WorkflowStatus
from intelligent_search.database.models import (
    DatabaseBase,
    ExecutionEventRecord,
    WorkflowTaskRecord,
)


class StateConflictError(RuntimeError):
    """The task changed since the caller read its current revision."""


class InvalidWorkflowTransitionError(ValueError):
    """A requested task status transition is not allowed."""


class WorkflowAlreadyExistsError(ValueError):
    """A workflow with this task ID already exists."""


class SQLiteWorkflowStore:
    """Durable single-instance development store implemented with an ORM."""

    _ALLOWED_TRANSITIONS = {
        WorkflowStatus.CREATED: {
            WorkflowStatus.RUNNING,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.RUNNING: {
            WorkflowStatus.WAITING_FOR_HUMAN,
            WorkflowStatus.SUCCEEDED,
            WorkflowStatus.FAILED,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.WAITING_FOR_HUMAN: {
            WorkflowStatus.RUNNING,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.FAILED: {
            WorkflowStatus.RUNNING,
            WorkflowStatus.CANCELLED,
        },
        WorkflowStatus.SUCCEEDED: set(),
        WorkflowStatus.CANCELLED: set(),
    }

    def __init__(self, database_path: str | Path) -> None:
        path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._engine = create_engine(
            URL.create("sqlite", database=str(path)),
            connect_args={"timeout": 15.0, "check_same_thread": False},
            pool_pre_ping=True,
        )
        self._sessions = sessionmaker(
            bind=self._engine,
            class_=Session,
            expire_on_commit=False,
        )
        DatabaseBase.metadata.create_all(self._engine)

    def create(self, state: WorkflowState, *, actor_ref: str | None = None) -> WorkflowState:
        if state.status != WorkflowStatus.CREATED or state.revision != 0:
            raise ValueError("New workflow state must start at created with revision 0")
        now = datetime.now(UTC)
        created = WorkflowState.model_validate(
            state.model_dump(mode="json")
            | {"created_at": now.isoformat(), "updated_at": now.isoformat()}
        )
        with self._sessions.begin() as session:
            record = WorkflowTaskRecord(
                task_id=created.task_id,
                status=created.status.value,
                revision=created.revision,
                state_data=created.model_dump(mode="json"),
                created_at=created.created_at,
                updated_at=created.updated_at,
            )
            record.events.append(
                self._make_event(
                    task_id=created.task_id,
                    run_id=None,
                    event_type="workflow_created",
                    actor_ref=actor_ref,
                    correlation_id=created.correlation_id,
                    event_data={"workflow_type": created.workflow_type.value},
                )
            )
            session.add(record)
            try:
                session.flush()
            except IntegrityError as exc:
                raise WorkflowAlreadyExistsError(
                    f"Workflow task already exists: {created.task_id}"
                ) from exc
        return created

    def get(self, task_id: str) -> WorkflowState | None:
        with self._sessions() as session:
            record = session.get(WorkflowTaskRecord, task_id)
            if record is None:
                return None
            state_data = record.state_data
        return WorkflowState.model_validate(state_data)

    def update(
        self,
        state: WorkflowState,
        *,
        expected_revision: int,
        event_type: str,
        actor_ref: str | None = None,
        event_data: dict[str, Any] | None = None,
        run_id: str | None = None,
    ) -> WorkflowState:
        now = datetime.now(UTC)
        updated: WorkflowState | None = None
        try:
            with self._sessions.begin() as session:
                record = session.get(WorkflowTaskRecord, state.task_id)
                if record is None:
                    raise KeyError(f"Workflow task not found: {state.task_id}")
                if record.revision != expected_revision:
                    raise StateConflictError(
                        f"Expected revision {expected_revision}, found {record.revision}"
                    )
                current = WorkflowState.model_validate(record.state_data)
                if state.status != current.status and state.status not in self._ALLOWED_TRANSITIONS[
                    current.status
                ]:
                    raise InvalidWorkflowTransitionError(
                        f"Cannot transition {current.status.value} to {state.status.value}"
                    )

                updated = WorkflowState.model_validate(
                    state.model_dump(mode="json")
                    | {
                        "revision": expected_revision + 1,
                        "updated_at": now.isoformat(),
                    }
                )
                record.status = updated.status.value
                record.revision = updated.revision
                record.state_data = updated.model_dump(mode="json")
                record.updated_at = now
                record.events.append(
                    self._make_event(
                        task_id=updated.task_id,
                        run_id=run_id,
                        event_type=event_type,
                        actor_ref=actor_ref,
                        correlation_id=updated.correlation_id,
                        event_data=event_data or {},
                    )
                )
                session.flush()
        except StaleDataError as exc:
            raise StateConflictError(f"Workflow task changed: {state.task_id}") from exc
        assert updated is not None
        return updated

    def append_event(
        self,
        *,
        task_id: str,
        event_type: str,
        correlation_id: str,
        event_data: dict[str, Any] | None = None,
        actor_ref: str | None = None,
        run_id: str | None = None,
    ) -> None:
        with self._sessions.begin() as session:
            record = session.get(WorkflowTaskRecord, task_id)
            if record is None:
                raise KeyError(f"Workflow task not found: {task_id}")
            record.events.append(
                self._make_event(
                    task_id=task_id,
                    run_id=run_id,
                    event_type=event_type,
                    actor_ref=actor_ref,
                    correlation_id=correlation_id,
                    event_data=event_data or {},
                )
            )

    def list_events(self, task_id: str, *, after_event_id: int = 0) -> list[dict[str, Any]]:
        with self._sessions() as session:
            statement = (
                select(ExecutionEventRecord)
                .where(
                    ExecutionEventRecord.task_id == task_id,
                    ExecutionEventRecord.event_id > after_event_id,
                )
                .order_by(ExecutionEventRecord.event_id)
            )
            records = session.scalars(statement).all()
            return [
                {
                    "event_id": record.event_id,
                    "run_id": record.run_id,
                    "event_type": record.event_type,
                    "actor_ref": record.actor_ref,
                    "correlation_id": record.correlation_id,
                    "data": record.event_data,
                    "created_at": record.created_at.isoformat(),
                }
                for record in records
            ]

    @staticmethod
    def _make_event(
        *,
        task_id: str,
        run_id: str | None,
        event_type: str,
        actor_ref: str | None,
        correlation_id: str,
        event_data: dict[str, Any],
    ) -> ExecutionEventRecord:
        return ExecutionEventRecord(
            task_id=task_id,
            run_id=run_id,
            event_type=event_type,
            actor_ref=actor_ref,
            correlation_id=correlation_id,
            event_data=event_data,
            created_at=datetime.now(UTC),
        )

    def close(self) -> None:
        self._engine.dispose()

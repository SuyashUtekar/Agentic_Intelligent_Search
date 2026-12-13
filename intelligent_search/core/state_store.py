"""SQLite-backed durable workflow state and append-only execution events."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from intelligent_search.core.contracts import WorkflowState, WorkflowStatus


class StateConflictError(RuntimeError):
    """The task changed since the caller read its current revision."""


class InvalidWorkflowTransitionError(ValueError):
    """A requested task status transition is not allowed."""


class SQLiteWorkflowStore:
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
        self._path = Path(database_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=15.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS workflow_tasks (
                    task_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS execution_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL REFERENCES workflow_tasks(task_id),
                    run_id TEXT,
                    event_type TEXT NOT NULL,
                    actor_ref TEXT,
                    correlation_id TEXT NOT NULL,
                    event_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_workflow_tasks_status_updated
                    ON workflow_tasks(status, updated_at);
                CREATE INDEX IF NOT EXISTS idx_execution_events_task_event
                    ON execution_events(task_id, event_id);
                """
            )

    def create(self, state: WorkflowState, *, actor_ref: str | None = None) -> WorkflowState:
        if state.status != WorkflowStatus.CREATED or state.revision != 0:
            raise ValueError("New workflow state must start at created with revision 0")
        now = datetime.now(UTC)
        created = state.model_copy(update={"created_at": now, "updated_at": now})
        payload = created.model_dump_json()
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO workflow_tasks(task_id,status,revision,state_json,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (
                    created.task_id,
                    created.status.value,
                    created.revision,
                    payload,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
            self._insert_event(
                connection,
                task_id=created.task_id,
                run_id=None,
                event_type="workflow_created",
                actor_ref=actor_ref,
                correlation_id=created.correlation_id,
                event_data={"workflow_type": created.workflow_type.value},
            )
        return created

    def get(self, task_id: str) -> WorkflowState | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT state_json FROM workflow_tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            return None
        return WorkflowState.model_validate_json(row["state_json"])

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
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT status, revision, state_json FROM workflow_tasks WHERE task_id = ?",
                (state.task_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Workflow task not found: {state.task_id}")
            if row["revision"] != expected_revision:
                raise StateConflictError(
                    f"Expected revision {expected_revision}, found {row['revision']}"
                )
            current = WorkflowState.model_validate_json(row["state_json"])
            if state.status != current.status and state.status not in self._ALLOWED_TRANSITIONS[
                current.status
            ]:
                raise InvalidWorkflowTransitionError(
                    f"Cannot transition {current.status.value} to {state.status.value}"
                )

            now = datetime.now(UTC)
            updated = WorkflowState.model_validate(
                state.model_dump() | {"revision": expected_revision + 1, "updated_at": now}
            )
            cursor = connection.execute(
                "UPDATE workflow_tasks SET status=?, revision=?, state_json=?, updated_at=? "
                "WHERE task_id=? AND revision=?",
                (
                    updated.status.value,
                    updated.revision,
                    updated.model_dump_json(),
                    now.isoformat(),
                    updated.task_id,
                    expected_revision,
                ),
            )
            if cursor.rowcount != 1:
                raise StateConflictError(f"Workflow task changed: {state.task_id}")
            self._insert_event(
                connection,
                task_id=updated.task_id,
                run_id=run_id,
                event_type=event_type,
                actor_ref=actor_ref,
                correlation_id=updated.correlation_id,
                event_data=event_data or {},
            )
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
        with self._connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM workflow_tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if exists is None:
                raise KeyError(f"Workflow task not found: {task_id}")
            self._insert_event(
                connection,
                task_id=task_id,
                run_id=run_id,
                event_type=event_type,
                actor_ref=actor_ref,
                correlation_id=correlation_id,
                event_data=event_data or {},
            )

    def list_events(self, task_id: str, *, after_event_id: int = 0) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT event_id,run_id,event_type,actor_ref,correlation_id,event_json,created_at "
                "FROM execution_events WHERE task_id=? AND event_id>? ORDER BY event_id",
                (task_id, after_event_id),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "run_id": row["run_id"],
                "event_type": row["event_type"],
                "actor_ref": row["actor_ref"],
                "correlation_id": row["correlation_id"],
                "data": json.loads(row["event_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    @staticmethod
    def _insert_event(
        connection: sqlite3.Connection,
        *,
        task_id: str,
        run_id: str | None,
        event_type: str,
        actor_ref: str | None,
        correlation_id: str,
        event_data: dict[str, Any],
    ) -> None:
        connection.execute(
            "INSERT INTO execution_events"
            "(task_id,run_id,event_type,actor_ref,correlation_id,event_json,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                task_id,
                run_id,
                event_type,
                actor_ref,
                correlation_id,
                json.dumps(event_data, separators=(",", ":"), default=str),
                datetime.now(UTC).isoformat(),
            ),
        )

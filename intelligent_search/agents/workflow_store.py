"""Small SQLite store for local agent orchestration task state."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from ..settings import PROJECT_ROOT, load_env_file


class WorkflowStore:
    """Persist task lifecycle and compact results across local app restarts."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        load_env_file()
        configured = database_path or os.getenv(
            "AGENTIC_WORKFLOW_DB_PATH", str(PROJECT_ROOT / ".local" / "workflows.sqlite3")
        )
        self._path = Path(configured)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS agent_tasks (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_agent TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    result_json TEXT,
                    error TEXT
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self._path), timeout=10)

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def create(self, task_type: str, request: dict[str, Any]) -> str:
        task_id = str(uuid4())
        now = self._now()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO agent_tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (task_id, task_type, "received", "orchestrator_agent", now, now,
                 json.dumps(request, ensure_ascii=False), None, None),
            )
        return task_id

    def update(self, task_id: str, status: str, current_agent: str,
               result: dict[str, Any] | None = None,
               error: str | None = None) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                """UPDATE agent_tasks SET status=?, current_agent=?, updated_at=?,
                   result_json=COALESCE(?, result_json), error=? WHERE task_id=?""",
                (status, current_agent, self._now(),
                 json.dumps(result, ensure_ascii=False) if result is not None else None,
                 error, task_id),
            )
            if cursor.rowcount != 1:
                raise KeyError(task_id)

    def get(self, task_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT task_id, task_type, status, current_agent, created_at, updated_at, request_json, result_json, error FROM agent_tasks WHERE task_id=?",
                (task_id,),
            ).fetchone()
        if row is None:
            return None
        keys = ("task_id", "task_type", "status", "current_agent", "created_at", "updated_at")
        record = dict(zip(keys, row[:6]))
        record["request"] = json.loads(row[6])
        record["result"] = json.loads(row[7]) if row[7] else None
        record["error"] = row[8]
        return record

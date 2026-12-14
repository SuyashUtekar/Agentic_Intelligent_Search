"""SQLAlchemy ORM records for durable workflow state and event history."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class DatabaseBase(DeclarativeBase):
    pass


class WorkflowTaskRecord(DatabaseBase):
    __tablename__ = "workflow_tasks"

    task_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    events: Mapped[list[ExecutionEventRecord]] = relationship(
        back_populates="task", cascade="all, delete-orphan", order_by="ExecutionEventRecord.event_id"
    )

    __mapper_args__ = {
        "version_id_col": revision,
        "version_id_generator": False,
    }


class ExecutionEventRecord(DatabaseBase):
    __tablename__ = "execution_events"

    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("workflow_tasks.task_id"), nullable=False, index=True
    )
    run_id: Mapped[str | None] = mapped_column(String(128))
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_ref: Mapped[str | None] = mapped_column(String(256))
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    task: Mapped[WorkflowTaskRecord] = relationship(back_populates="events")

"""Correlation/trace context helpers for logs and downstream tool calls."""

from __future__ import annotations

import contextvars
import logging
from contextlib import contextmanager
from typing import Iterator

correlation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "correlation_id", default=None
)
trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "trace_id", default=None
)


@contextmanager
def bind_trace_context(
    *, correlation_id: str, trace_id: str | None = None
) -> Iterator[None]:
    correlation_token = correlation_id_var.set(correlation_id)
    trace_token = trace_id_var.set(trace_id)
    try:
        yield
    finally:
        trace_id_var.reset(trace_token)
        correlation_id_var.reset(correlation_token)


class TraceContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = correlation_id_var.get()
        record.trace_id = trace_id_var.get()
        return True

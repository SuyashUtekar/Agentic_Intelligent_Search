"""Bounded retry and timeout policy for transient agent/tool operations."""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 3
    initial_delay_seconds: float = 0.25
    max_delay_seconds: float = 4.0
    jitter_fraction: float = 0.2
    timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.initial_delay_seconds < 0 or self.max_delay_seconds < 0:
            raise ValueError("retry delays cannot be negative")
        if not 0 <= self.jitter_fraction <= 1:
            raise ValueError("jitter_fraction must be between 0 and 1")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")


async def run_with_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    policy: RetryPolicy,
    retryable: tuple[type[Exception], ...] = (TimeoutError, ConnectionError),
) -> T:
    """Run an async operation with bounded retries and a per-attempt timeout."""
    for attempt in range(policy.max_attempts):
        try:
            return await asyncio.wait_for(operation(), timeout=policy.timeout_seconds)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if attempt + 1 >= policy.max_attempts or not isinstance(exc, retryable):
                raise
            base = min(
                policy.initial_delay_seconds * (2**attempt), policy.max_delay_seconds
            )
            delay = base * (1 + random.uniform(-policy.jitter_fraction, policy.jitter_fraction))
            await asyncio.sleep(max(0.0, delay))
    raise RuntimeError("Retry loop exited unexpectedly")

"""Common agent protocol and base class."""

from __future__ import annotations

from abc import ABC, abstractmethod

from intelligent_search.core.contracts import AgentRequest, AgentResponse


class Agent(ABC):
    """A specialist that accepts and returns the versioned shared contract."""

    name: str

    @abstractmethod
    async def run(self, request: AgentRequest) -> AgentResponse:
        """Run one bounded unit of agent work."""
        raise NotImplementedError

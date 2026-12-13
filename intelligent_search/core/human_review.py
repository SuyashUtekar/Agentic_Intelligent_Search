"""Human-intervention boundary; persistence and delivery are supplied by the host app."""

from typing import Protocol

from intelligent_search.core.contracts import HumanActionDecision, HumanActionRequest


class HumanIntervention(Protocol):
    async def request_action(self, request: HumanActionRequest) -> None: ...

    async def wait_for_decision(self, action_id: str) -> HumanActionDecision: ...

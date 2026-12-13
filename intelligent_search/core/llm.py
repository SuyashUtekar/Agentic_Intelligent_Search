"""HTTP adapter for an OpenAI-compatible organization LiteLLM endpoint."""

from __future__ import annotations

from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict

from intelligent_search.core.settings import Settings


class LLMResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: str
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None


class LiteLLMHTTPClient:
    """Calls LiteLLM's OpenAI-compatible `/chat/completions` route over HTTP."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client or httpx.AsyncClient(
            timeout=settings.agentic_llm_timeout_seconds
        )
        self._owns_client = client is None

    async def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
        response_format: dict[str, Any] | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        base = self._settings.litellm_base_url.rstrip("/")
        url = f"{base}/chat/completions"
        headers = {"Content-Type": "application/json"}
        api_key = (
            self._settings.litellm_api_key.get_secret_value().strip()
            if self._settings.litellm_api_key
            else ""
        )
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        body: dict[str, Any] = {
            "model": self._settings.litellm_model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format is not None:
            body["response_format"] = response_format
        if max_tokens is not None:
            body["max_tokens"] = max_tokens

        response = await self._client.post(url, headers=headers, json=body)
        response.raise_for_status()
        payload = response.json()
        choice = payload["choices"][0]
        message = choice["message"]
        content = message.get("content", "")
        if not isinstance(content, str):
            raise ValueError("LiteLLM response message content must be text")
        usage = payload.get("usage") or {}
        return LLMResult(
            content=content,
            model=payload.get("model"),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            finish_reason=choice.get("finish_reason"),
        )

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

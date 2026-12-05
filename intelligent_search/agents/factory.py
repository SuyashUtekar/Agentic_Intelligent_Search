"""Composition root for constructing the Knowledge Processing Agent."""

from __future__ import annotations

from ..settings import LiteLLMSettings
from .knowledge_processing import KnowledgeProcessingAgent, KnowledgeTools
from .litellm_planner import LiteLLMKnowledgePlanner


def build_knowledge_processing_agent(
    tools: KnowledgeTools,
    settings: LiteLLMSettings | None = None,
) -> KnowledgeProcessingAgent:
    config = settings or LiteLLMSettings.from_env()
    if not config.model:
        raise ValueError("Set LITELLM_MODEL to the approved organization model alias.")
    planner = LiteLLMKnowledgePlanner(
        model=config.model,
        timeout=config.timeout_seconds,
        temperature=config.temperature,
        api_base=config.api_base,
        api_key=config.api_key,
        chat_completions_path=config.chat_completions_path,
    )
    return KnowledgeProcessingAgent(tools=tools, planner=planner)

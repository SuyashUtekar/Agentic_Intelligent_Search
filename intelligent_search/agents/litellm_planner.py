"""LiteLLM implementation of the Knowledge planner port."""

from __future__ import annotations

import json
from typing import Any, Callable

try:
    from litellm import completion as litellm_completion
except ImportError:  # Keep the domain package importable outside the org runtime.
    litellm_completion = None

from .knowledge_processing import (
    KnowledgeAgentError,
    KnowledgeRequest,
    KnowledgePlanner,
    PlanningContext,
    ProcessingPlan,
)
from .prompts.knowledge_processing import KNOWLEDGE_PLANNER_SYSTEM_PROMPT


class LiteLLMKnowledgePlanner:
    """Structured planner backed by LiteLLM's provider-neutral completion API.

    `model` is the deployment/model alias configured by the organization. The
    model proposes a plan only; KnowledgeProcessingAgent validates that plan
    against live capabilities and trusted parameter validation before use.
    """

    def __init__(self, model: str, completion: Callable[..., Any] | None = None,
                 timeout: float = 60.0, temperature: float = 0.0,
                 api_base: str | None = None, api_key: str | None = None) -> None:
        if not model.strip():
            raise ValueError("A LiteLLM model or deployment name is required.")
        self._model = model
        self._completion = completion or self._litellm_completion
        self._timeout = timeout
        self._temperature = temperature
        self._api_base = api_base
        self._api_key = api_key

    def create_plan(self, request: KnowledgeRequest,
                    context: PlanningContext) -> ProcessingPlan:
        system = KNOWLEDGE_PLANNER_SYSTEM_PROMPT
        payload = {
            "objective": request.objective,
            "knowledge_name": request.knowledge_name,
            "constraints": dict(request.constraints),
            "page_ranges": {key: list(value)
                            for key, value in request.page_ranges.items()},
            "file_profiles": [
                {
                    "file_id": p.file_id,
                    "page_count": p.page_count,
                    "document_type": p.document_type,
                    "is_scanned": p.is_scanned,
                    "has_tables": p.has_tables,
                    "has_images": p.has_images,
                    "warnings": list(p.warnings),
                }
                for p in context.profiles
            ],
            "allowed_extraction_options": sorted(context.extraction_options),
            "chunking_schemas": context.chunking_schemas,
            "approved_embedding_models": sorted(context.embedding_models),
        }
        try:
            user_content = json.dumps(payload, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise KnowledgeAgentError("Planning context is not JSON serializable.") from exc

        try:
            completion_kwargs = {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_content},
                ],
                "response_format": {"type": "json_object"},
                "temperature": self._temperature,
                "timeout": self._timeout,
            }
            if self._api_base:
                completion_kwargs["api_base"] = self._api_base
            if self._api_key:
                completion_kwargs["api_key"] = self._api_key
            response = self._completion(
                **completion_kwargs,
            )
            content = self._get_content(response)
            data = json.loads(content)
            return self._parse_plan(data)
        except KnowledgeAgentError:
            raise
        except Exception as exc:
            # Avoid returning provider messages that may contain request data
            # or credentials; detailed exceptions belong in protected logs.
            raise KnowledgeAgentError("LiteLLM could not produce a valid plan.") from exc

    @staticmethod
    def _litellm_completion(**kwargs: Any) -> Any:
        if litellm_completion is None:
            raise KnowledgeAgentError(
                "LiteLLM is required for LiteLLMKnowledgePlanner."
            )
        return litellm_completion(**kwargs)

    @staticmethod
    def _get_content(response: Any) -> str:
        try:
            message = response.choices[0].message
            content = message.content
        except (AttributeError, IndexError, KeyError, TypeError):
            try:
                content = response["choices"][0]["message"]["content"]
            except (IndexError, KeyError, TypeError) as exc:
                raise KnowledgeAgentError("LiteLLM returned an unexpected response shape.") from exc
        if not isinstance(content, str) or not content.strip():
            raise KnowledgeAgentError("LiteLLM returned an empty plan.")
        return content

    @staticmethod
    def _parse_plan(data: Any) -> ProcessingPlan:
        required = {
            "extraction_options", "chunking_strategy", "chunking_parameters",
            "is_embedding", "embedding_model_id", "rationale",
        }
        if not isinstance(data, dict) or not required.issubset(data):
            raise KnowledgeAgentError("LiteLLM plan is missing required fields.")
        options = data["extraction_options"]
        parameters = data["chunking_parameters"]
        warnings = data.get("warnings", [])
        if (not isinstance(options, dict) or not isinstance(parameters, dict)
                or not isinstance(warnings, list)
                or any(not isinstance(item, str) for item in warnings)):
            raise KnowledgeAgentError("LiteLLM plan contains fields with invalid types.")
        if not isinstance(data["is_embedding"], bool):
            raise KnowledgeAgentError("is_embedding must be a JSON boolean.")
        if not isinstance(data["chunking_strategy"], str):
            raise KnowledgeAgentError("chunking_strategy must be a string.")
        if not isinstance(data["rationale"], str):
            raise KnowledgeAgentError("rationale must be a string.")
        model_id = data["embedding_model_id"]
        if model_id is not None and not isinstance(model_id, str):
            raise KnowledgeAgentError("embedding_model_id must be a string or null.")
        if any(not isinstance(key, str) or not isinstance(value, bool)
               for key, value in options.items()):
            raise KnowledgeAgentError("Extraction options must map names to booleans.")
        return ProcessingPlan(
            extraction_options=options,
            chunking_strategy=data["chunking_strategy"],
            chunking_parameters=parameters,
            is_embedding=data["is_embedding"],
            embedding_model_id=model_id,
            rationale=data["rationale"],
            warnings=tuple(warnings),
        )


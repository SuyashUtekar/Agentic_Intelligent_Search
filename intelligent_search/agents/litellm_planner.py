"""LiteLLM implementation of the Knowledge planner port."""

from __future__ import annotations

import json
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .knowledge_processing import (
    KnowledgeAgentError,
    KnowledgeRequest,
    KnowledgePlanner,
    PlanningContext,
    ProcessingPlan,
)
from .prompts.knowledge_processing import KNOWLEDGE_PLANNER_SYSTEM_PROMPT


class LiteLLMKnowledgePlanner:
    """Structured planner using LiteLLM's OpenAI-compatible HTTP API.

    `model` is the deployment/model alias configured by the organization. The
    model proposes a plan only; KnowledgeProcessingAgent validates that plan
    against live capabilities and trusted parameter validation before use.
    """

    def __init__(self, model: str, completion: Callable[..., Any] | None = None,
                 timeout: float = 60.0, temperature: float = 0.0,
                 api_base: str | None = None, api_key: str | None = None,
                 chat_completions_path: str = "/chat/completions") -> None:
        if not model.strip():
            raise ValueError("A LiteLLM model or deployment name is required.")
        self._model = model
        self._completion = completion or self._http_completion
        self._timeout = timeout
        self._temperature = temperature
        self._api_base = api_base
        self._api_key = api_key
        self._chat_completions_path = chat_completions_path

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
                    "source_name": p.source_name,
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
                    {"role": "user", "content": self._multimodal_content(user_content, context)},
                ],
                "response_format": {"type": "json_object"},
                "temperature": self._temperature,
            }
            completion_kwargs["api_base"] = self._api_base
            completion_kwargs["api_key"] = self._api_key
            completion_kwargs["chat_completions_path"] = self._chat_completions_path
            completion_kwargs["timeout"] = self._timeout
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
    def _http_completion(**kwargs: Any) -> Any:
        api_base = kwargs.get("api_base")
        if not isinstance(api_base, str) or not api_base.strip():
            raise KnowledgeAgentError("Set LITELLM_API_BASE to your LiteLLM API URL.")
        base = api_base.strip().rstrip("/")
        endpoint_path = str(kwargs.get("chat_completions_path") or "/chat/completions").strip()
        if base.endswith("/chat/completions"):
            url = base
        else:
            if not endpoint_path.startswith("/"):
                endpoint_path = "/" + endpoint_path
            if base.endswith("/v1") and endpoint_path.startswith("/v1/"):
                endpoint_path = endpoint_path[3:]
            url = base + endpoint_path

        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        api_key = kwargs.get("api_key")
        if isinstance(api_key, str) and api_key.strip():
            headers["Authorization"] = "Bearer " + api_key.strip()
        body = {
            "model": kwargs["model"],
            "messages": kwargs["messages"],
            "response_format": kwargs["response_format"],
            "temperature": kwargs["temperature"],
        }
        request = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urlopen(request, timeout=float(kwargs["timeout"])) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise KnowledgeAgentError(f"LiteLLM API returned HTTP {exc.code}.") from exc
        except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise KnowledgeAgentError("Could not read a valid response from the LiteLLM API.") from exc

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
            "extraction_options", "chunking_strategy_id", "chunking_parameters",
            "is_embedding", "embedding_model_id", "rationale", "document_perspective",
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
        if (not isinstance(data["chunking_strategy_id"], int)
                or isinstance(data["chunking_strategy_id"], bool)):
            raise KnowledgeAgentError("chunking_strategy_id must be an integer.")
        if not isinstance(data["rationale"], str) or not isinstance(data["document_perspective"], str):
            raise KnowledgeAgentError("rationale and document_perspective must be strings.")
        model_id = data["embedding_model_id"]
        if model_id is not None and not isinstance(model_id, str):
            raise KnowledgeAgentError("embedding_model_id must be a string or null.")
        if any(not isinstance(key, str) or not isinstance(value, bool)
               for key, value in options.items()):
            raise KnowledgeAgentError("Extraction options must map names to booleans.")
        return ProcessingPlan(
            extraction_options=options,
            chunking_strategy_id=data["chunking_strategy_id"],
            chunking_parameters=parameters,
            is_embedding=data["is_embedding"],
            embedding_model_id=model_id,
            rationale=data["rationale"],
            document_perspective=data["document_perspective"],
            warnings=tuple(warnings),
        )

    @staticmethod
    def _multimodal_content(text: str, context: PlanningContext) -> Any:
        if not context.visual_inputs:
            return text
        content = [{"type": "text", "text": text}]
        profiles = {profile.file_id: profile for profile in context.profiles}
        for file_id, images in context.visual_inputs.items():
            profile = profiles.get(file_id)
            label = profile.source_name if profile and profile.source_name else file_id
            content.append({"type": "text", "text": f"Selected rendered pages from PDF: {label} (file ID {file_id})."})
            content.extend({"type": "image_url", "image_url": {"url": image}} for image in images)
        return content


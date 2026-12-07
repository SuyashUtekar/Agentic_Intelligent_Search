"""JWT-authenticated client for Knowledge chunking and embedding catalogues."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..settings import KnowledgeApiSettings
from .knowledge_processing import PlanValidationError


class KnowledgeCatalogueError(RuntimeError):
    """Raised when the live Knowledge catalogue cannot be loaded or parsed."""


@dataclass(frozen=True)
class ChunkingCatalogue:
    strategies: tuple[Mapping[str, Any], ...]
    strategy_params: tuple[Mapping[str, Any], ...]


class KnowledgeCatalogueClient:
    """Fetch live strategies, parameters, and embedding models."""

    def __init__(self, settings: KnowledgeApiSettings) -> None:
        self._settings = settings

    def get_chunking_schemas(self) -> dict[str, dict[str, Any]]:
        catalogue = self.fetch_chunking_catalogue()
        params_by_strategy: dict[int, list[dict[str, Any]]] = {}
        for row in catalogue.strategy_params:
            strategy_id = self._positive_int(
                row.get("strategy_id"), "strategyParam response strategy_id"
            )
            params = row.get("params")
            if not isinstance(params, list):
                raise KnowledgeCatalogueError("Strategy parameter 'params' must be an array.")
            if strategy_id in params_by_strategy:
                raise KnowledgeCatalogueError("Duplicate strategy_id in parameter response.")
            params_by_strategy[strategy_id] = params

        schemas: dict[str, dict[str, Any]] = {}
        strategy_ids: set[int] = set()
        for strategy in catalogue.strategies:
            strategy_id = self._positive_int(
                strategy.get("strategy_id"), "strategy master response strategy_id"
            )
            if strategy_id in strategy_ids:
                raise KnowledgeCatalogueError("Duplicate strategy_id in master response.")
            strategy_ids.add(strategy_id)
            name = strategy.get("strategy_name")
            description = strategy.get("strategy_description", "")
            if not isinstance(name, str) or not name.strip():
                raise KnowledgeCatalogueError("Each strategy needs a strategy_name.")
            if not isinstance(description, str):
                raise KnowledgeCatalogueError("strategy_description must be a string.")

            properties: dict[str, dict[str, Any]] = {}
            for param in params_by_strategy.get(strategy_id, []):
                if not isinstance(param, dict):
                    raise KnowledgeCatalogueError("Each strategy param must be an object.")
                param_id = self._positive_int(
                    param.get("param_id"), "strategyParam response param_id"
                )
                param_name = param.get("param_name")
                if not isinstance(param_name, str) or not param_name.strip():
                    raise KnowledgeCatalogueError("Each param needs a param_name.")
                if param_name in properties:
                    raise KnowledgeCatalogueError("Duplicate param_name for a strategy.")
                prop: dict[str, Any] = {"param_id": param_id}
                if "value" in param:
                    allowed_values = param["value"]
                    if not isinstance(allowed_values, list):
                        raise KnowledgeCatalogueError("Param 'value' must be an array when supplied.")
                    prop["allowed_values"] = allowed_values
                properties[param_name] = prop

            schemas[str(strategy_id)] = {
                "strategy_id": strategy_id,
                "strategy_name": name,
                "strategy_description": description,
                "properties": properties,
            }

        unknown_ids = set(params_by_strategy) - strategy_ids
        if unknown_ids:
            raise KnowledgeCatalogueError(
                "Parameter response references unknown strategy IDs: "
                + ", ".join(str(item) for item in sorted(unknown_ids))
            )
        return schemas

    def fetch_chunking_catalogue(self) -> ChunkingCatalogue:
        self._validate_configuration()
        master = self._get_json(self._settings.chunking_strategy_master_path)
        params = self._get_json(self._settings.chunking_strategy_params_path)
        if not isinstance(master, list) or not isinstance(params, list):
            raise KnowledgeCatalogueError("Chunking catalogue endpoints must return JSON arrays.")
        if any(not isinstance(row, dict) for row in master + params):
            raise KnowledgeCatalogueError("Chunking catalogue rows must be JSON objects.")
        return ChunkingCatalogue(tuple(master), tuple(params))

    def fetch_embedding_models(self) -> tuple[Mapping[str, Any], ...]:
        self._validate_configuration()
        if not self._settings.embedding_models_path:
            raise KnowledgeCatalogueError(
                "Set KNOWLEDGE_API_EMBEDDING_MODELS_PATH to the embedding-model GET route."
            )
        if not self._settings.api_token:
            raise KnowledgeCatalogueError("Set KNOWLEDGE_API_TOKEN to the Knowledge API JWT.")
        rows = self._get_json(self._settings.embedding_models_path)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise KnowledgeCatalogueError("Embedding model endpoint must return a JSON array of objects.")
        model_ids: set[int] = set()
        parsed: list[Mapping[str, Any]] = []
        for row in rows:
            model_id = self._positive_int(
                row.get("model_id"), "embedding model response model_id"
            )
            if model_id in model_ids:
                raise KnowledgeCatalogueError("Duplicate model_id in embedding model response.")
            model_ids.add(model_id)
            name = row.get("model_name")
            dimensions = row.get("dimensions")
            if not isinstance(name, str) or not name.strip():
                raise KnowledgeCatalogueError("Each embedding model needs a model_name.")
            if not isinstance(dimensions, int) or isinstance(dimensions, bool) or dimensions <= 0:
                raise KnowledgeCatalogueError("Each embedding model needs positive integer dimensions.")
            parsed.append({
                "model_id": model_id,
                "model_name": name,
                "dimensions": dimensions,
                "model_path": row.get("model_path"),
                "model_description": row.get("model_description", ""),
            })
        return tuple(parsed)

    @staticmethod
    def validate_chunking_parameters(
        strategy_id: int,
        parameters: Mapping[str, object],
        strategy_schema: Mapping[str, object],
    ) -> None:
        properties = strategy_schema.get("properties")
        if not isinstance(properties, Mapping):
            raise PlanValidationError("The live strategy schema has no parameter catalogue.")
        unknown = set(parameters) - set(properties)
        if unknown:
            raise PlanValidationError(
                "Unsupported parameters for strategy " + str(strategy_id) + ": "
                + ", ".join(sorted(unknown))
            )
        for name, value in parameters.items():
            definition = properties[name]
            if not isinstance(definition, Mapping):
                raise PlanValidationError(f"Parameter definition for {name} is invalid.")
            allowed_values = definition.get("allowed_values")
            if allowed_values is not None:
                choices = set(allowed_values)
                values = value if isinstance(value, list) else [value]
                if not values or any(item not in choices for item in values):
                    raise PlanValidationError(
                        f"Parameter {name} contains a value not allowed by the Knowledge API."
                    )
            elif value is None or isinstance(value, (dict, list)):
                raise PlanValidationError(
                    f"Parameter {name} must be a scalar; the API supplied no enum values."
                )

    def _get_json(self, path: str) -> Any:
        url = f"{self._settings.base_url}/{path.lstrip('/')}"
        token = (self._settings.api_token or "").strip()
        scheme = self._settings.auth_scheme.strip()
        while scheme and token.casefold().startswith((scheme + " ").casefold()):
            token = token[len(scheme):].strip()
        authorization = f"{scheme} {token}" if scheme else token
        request = Request(
            url,
            headers={
                self._settings.auth_header: authorization,
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            with urlopen(request, timeout=self._settings.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 401:
                message = (
                    "Knowledge catalogue API returned HTTP 401 Unauthorized. Check that "
                    "KNOWLEDGE_API_TOKEN is a current JWT with access to this API, "
                    "KNOWLEDGE_API_AUTH_SCHEME matches the API (default Bearer), and "
                    "the token value does not include a duplicate Bearer prefix. "
                    "A process environment variable overrides the value in .env."
                )
            elif exc.code == 403:
                message = (
                    "Knowledge catalogue API returned HTTP 403 Forbidden. The JWT was "
                    "accepted but may not have permission to read this catalogue."
                )
            else:
                message = f"Knowledge catalogue API returned HTTP {exc.code}."
            raise KnowledgeCatalogueError(
                message
            ) from exc
        except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise KnowledgeCatalogueError("Could not read a valid Knowledge catalogue response.") from exc

    def _validate_configuration(self) -> None:
        if not self._settings.is_configured:
            raise KnowledgeCatalogueError(
                "Set the Knowledge API origin, base path, and both catalogue paths in .env."
            )
        if not self._settings.api_token:
            raise KnowledgeCatalogueError("Set KNOWLEDGE_API_TOKEN to the Knowledge API JWT.")
        if not self._settings.auth_header:
            raise KnowledgeCatalogueError("Set KNOWLEDGE_API_AUTH_HEADER.")

    @staticmethod
    def _positive_int(value: Any, field: str) -> int:
        if isinstance(value, bool):
            raise KnowledgeCatalogueError(f"{field} must be a positive integer, not a boolean.")
        if isinstance(value, str) and value.strip().isdecimal():
            value = int(value.strip())
        elif isinstance(value, float) and math.isfinite(value) and value.is_integer():
            value = int(value)
        if not isinstance(value, int) or value <= 0:
            raise KnowledgeCatalogueError(
                f"{field} must be a positive integer; received {type(value).__name__}."
            )
        return value

"""Strict JSON parsing and schema validation for model-produced structured data."""

import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

ModelT = TypeVar("ModelT", bound=BaseModel)


class StructuredOutputError(ValueError):
    pass


def parse_model_output(content: str, schema: type[ModelT]) -> ModelT:
    """Parse a JSON object and validate it against the requested Pydantic model."""
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as exc:
        raise StructuredOutputError("Model output was not valid JSON") from exc
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        raise StructuredOutputError("Model output did not match the required schema") from exc

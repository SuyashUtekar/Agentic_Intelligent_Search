"""Prompt registry with explicit names and versions."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Prompt:
    name: str
    version: str
    template: str


class PromptManager:
    def __init__(self) -> None:
        self._prompts: dict[tuple[str, str], Prompt] = {}

    def register(self, prompt: Prompt) -> None:
        key = (prompt.name, prompt.version)
        if key in self._prompts:
            raise ValueError(f"Prompt already registered: {prompt.name}@{prompt.version}")
        self._prompts[key] = prompt

    def render(self, name: str, version: str, **values: object) -> str:
        try:
            prompt = self._prompts[(name, version)]
        except KeyError as exc:
            raise KeyError(f"Unknown prompt: {name}@{version}") from exc
        try:
            return prompt.template.format_map(_StrictValues(values))
        except KeyError as exc:
            raise ValueError(f"Missing prompt value: {exc.args[0]}") from exc


class _StrictValues(dict[str, object]):
    def __missing__(self, key: str) -> object:
        raise KeyError(key)

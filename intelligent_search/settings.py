"""Small environment settings loader; no dotenv dependency is required."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_env_file(path: Path | None = None) -> None:
    """Load simple KEY=VALUE entries without replacing process env values."""
    env_path = path or PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


@dataclass(frozen=True)
class LiteLLMSettings:
    model: str
    timeout_seconds: float = 60.0
    temperature: float = 0.0
    api_base: str | None = None
    api_key: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "LiteLLMSettings":
        load_env_file(env_file)
        try:
            timeout = float(os.getenv("LITELLM_TIMEOUT_SECONDS", "60"))
            temperature = float(os.getenv("LITELLM_TEMPERATURE", "0"))
        except ValueError as exc:
            raise ValueError("LiteLLM timeout and temperature must be numeric.") from exc
        if timeout <= 0:
            raise ValueError("LITELLM_TIMEOUT_SECONDS must be greater than zero.")
        return cls(
            model=os.getenv("LITELLM_MODEL", "").strip(),
            timeout_seconds=timeout,
            temperature=temperature,
            api_base=os.getenv("LITELLM_API_BASE", "").strip() or None,
            api_key=os.getenv("LITELLM_API_KEY", "").strip() or None,
        )

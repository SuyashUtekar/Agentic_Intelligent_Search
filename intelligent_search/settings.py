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
    chat_completions_path: str = "/chat/completions"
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
            chat_completions_path=os.getenv(
                "LITELLM_CHAT_COMPLETIONS_PATH", "/chat/completions"
            ).strip(),
            timeout_seconds=timeout,
            temperature=temperature,
            api_base=os.getenv("LITELLM_API_BASE", "").strip() or None,
            api_key=os.getenv("LITELLM_API_KEY", "").strip() or None,
        )


@dataclass(frozen=True)
class KnowledgeApiSettings:
    """Endpoint configuration for Knowledge catalogue and file APIs."""

    origin: str
    base_path: str
    chunking_strategy_master_path: str
    chunking_strategy_params_path: str
    embedding_models_path: str = ""
    upload_path: str = "/api/v1/knowledge/files/upload"
    download_path_template: str = "/api/v1/knowledge/files/download/{file_id}"
    timeout_seconds: float = 30.0
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"
    api_token: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "KnowledgeApiSettings":
        load_env_file(env_file)
        try:
            timeout = float(os.getenv("KNOWLEDGE_API_TIMEOUT_SECONDS", "30"))
        except ValueError as exc:
            raise ValueError("KNOWLEDGE_API_TIMEOUT_SECONDS must be numeric.") from exc
        if timeout <= 0:
            raise ValueError("KNOWLEDGE_API_TIMEOUT_SECONDS must be greater than zero.")
        return cls(
            origin=os.getenv("KNOWLEDGE_API_ORIGIN", "").strip().rstrip("/"),
            base_path=os.getenv("KNOWLEDGE_API_BASE_PATH", "").strip().rstrip("/"),
            chunking_strategy_master_path=os.getenv(
                "KNOWLEDGE_API_CHUNKING_STRATEGY_MASTER_PATH", ""
            ).strip(),
            chunking_strategy_params_path=os.getenv(
                "KNOWLEDGE_API_CHUNKING_STRATEGY_PARAMS_PATH", ""
            ).strip(),
            embedding_models_path=os.getenv(
                "KNOWLEDGE_API_EMBEDDING_MODELS_PATH", ""
            ).strip(),
            upload_path=os.getenv("KNOWLEDGE_API_UPLOAD_PATH", "/api/v1/knowledge/files/upload").strip(),
            download_path_template=os.getenv(
                "KNOWLEDGE_API_DOWNLOAD_PATH_TEMPLATE",
                "/api/v1/knowledge/files/download/{file_id}",
            ).strip(),
            timeout_seconds=timeout,
            auth_header=os.getenv("KNOWLEDGE_API_AUTH_HEADER", "Authorization").strip(),
            auth_scheme=os.getenv("KNOWLEDGE_API_AUTH_SCHEME", "Bearer").strip(),
            api_token=os.getenv("KNOWLEDGE_API_TOKEN", "").strip() or None,
        )

    @property
    def is_configured(self) -> bool:
        return bool(
            self.origin
            and self.base_path
            and self.chunking_strategy_master_path
            and self.chunking_strategy_params_path
        )

    @property
    def base_url(self) -> str:
        """Combined origin and API prefix, ready for a future HTTP adapter."""
        if not self.origin:
            return ""
        return f"{self.origin}/{self.base_path.lstrip('/')}" if self.base_path else self.origin

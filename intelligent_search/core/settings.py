"""Environment-backed application settings. Secrets are never logged."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    litellm_base_url: str
    litellm_model: str
    litellm_api_key: SecretStr | None = None
    agentic_database_path: str = "./.local/agentic_workflows.sqlite3"
    agentic_llm_timeout_seconds: float = 120.0

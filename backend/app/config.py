"""Application settings, loaded from environment variables (and backend/.env locally)."""
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "QueryPilot API"
    app_version: str = "0.1.0"

    # Secrets: SecretStr keeps them out of logs and repr() output.
    database_url: SecretStr = SecretStr("")
    llm_api_key: SecretStr = SecretStr("")

    llm_provider: str = "anthropic"
    llm_model: str = ""

    max_rows: int = Field(100, ge=1, le=1000)
    query_timeout_ms: int = Field(5000, ge=100, le=30000)
    max_history_turns: int = Field(6, ge=0, le=20)
    max_question_length: int = Field(500, ge=10, le=2000)

    # Comma-separated list, e.g. "http://localhost:5173,https://my-app.vercel.app"
    allowed_origins: str = "http://localhost:5173"
    rate_limit: str = "20/minute"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
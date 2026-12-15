from typing import Literal

from pydantic import (
    PostgresDsn,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        env_file="../.env",
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    FRONTEND_HOST: str = "http://localhost:5173"
    FASTAPI_ENV: Literal["development"] | None = None

    PROJECT_NAME: str = "Bug Bounty HackBot"
    DATABASE_URL: PostgresDsn

    # Local LLM (Ollama, OpenAI-compatible surface).
    LLM_BASE_URL: str = "http://192.168.1.97:11434"
    LLM_MODEL: str = "huihui_ai/Qwen3.8-abliterated:latest"

    # Our own Burp extension: whole messages. Tried first.
    BURP_EXTENSION_URL: str = "http://host.docker.internal:9877"
    # Burp MCP server (streamable HTTP), used when the extension is missing.
    BURP_MCP_URL: str = "http://host.docker.internal:9876/mcp"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: str | PostgresDsn) -> str:
        database_url = str(value)
        for scheme in ("postgres://", "postgresql://"):
            if database_url.startswith(scheme):
                return database_url.replace(scheme, "postgresql+psycopg://", 1)
        return database_url


settings = Settings()  # type: ignore

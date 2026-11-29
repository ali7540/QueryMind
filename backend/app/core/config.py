from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    app_version: str = "dev"

    # Database
    app_database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/querymind"
    analyst_database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/querymind"
    admin_database_url: str = "postgresql://postgres:postgres@localhost:5432/querymind"
    test_database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/querymind_test"

    # Auth & CORS
    jwt_secret: str = "change-me-to-a-long-random-string"
    access_token_ttl_min: int = 15
    refresh_token_ttl_days: int = 14
    google_client_id: str = ""
    frontend_origin: str = "http://localhost:3000"

    # LLM
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_fallback_model: str = "gemini-2.5-flash-lite"
    gemini_embed_model: str = "text-embedding-004"
    embed_dim: int = 768
    llm_provider_chain: str = "gemini,ollama"
    llm_timeout_s: int = 25
    ollama_enabled: bool = True
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"
    prompt_version: str = "v1"

    # Query limits
    max_rows: int = 500
    download_max_rows: int = 10000
    query_timeout_ms: int = 5000
    retrieval_top_k: int = 5

    # Uploads
    upload_max_mb: int = 10
    upload_max_rows: int = 200000
    upload_max_per_user: int = 5

    # Eval
    eval_requests_per_minute: int = 10

    # Observability
    sentry_dsn: str = ""
    sentry_environment: str = "development"
    sentry_traces_sample_rate: float = 0.1
    git_sha: str = "dev"
    log_level: str = "INFO"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()

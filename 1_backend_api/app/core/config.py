from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "EdTech Proctoring API"
    app_env: str = "development"
    app_debug: bool = True
    api_v1_prefix: str = "/api/v1"

    secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/edtech_proctoring"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str | None = "amqp://guest:guest@localhost:5672/"

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    proctor_judge_enabled: bool = True
    proctor_judge_model: str = "gpt-4o-mini"
    proctor_judge_timeout_seconds: float = 15.0
    proctor_judge_temperature: float = 0.2
    qdrant_url: str | None = "http://localhost:6333"
    chroma_persist_dir: str = "./.chroma"

    storage_backend: str = "local"
    s3_bucket_name: str | None = None
    s3_region: str | None = "ap-southeast-1"
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    risk_score_threshold: int = 80
    ws_ingest_batch_size: int = 100
    ws_event_rate_limit: int = 10

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

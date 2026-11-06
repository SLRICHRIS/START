import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="START_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    env: Literal["development", "testing", "production"] = "development"
    database_url: SecretStr
    database_url_file: Path | None = None
    migration_database_url: SecretStr | None = None
    migration_database_url_file: Path | None = None
    redis_url: SecretStr | None = None
    redis_url_file: Path | None = None
    key_pepper: SecretStr = Field(min_length=32)
    key_pepper_file: Path | None = None
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "testserver"]
    enable_docs: bool = False
    rate_limit_per_minute: int = Field(default=600, ge=1, le=100_000)
    max_body_bytes: int = Field(default=1_048_576, ge=1024, le=10_485_760)
    body_timeout_seconds: float = Field(default=10, ge=0.1, le=120)
    max_event_age_days: int = Field(default=90, ge=1, le=3650)
    freshness_slo_seconds: int = Field(default=60, ge=1)

    @model_validator(mode="before")
    @classmethod
    def mounted_secrets(cls, data):
        for field in ("database_url", "migration_database_url", "redis_url", "key_pepper"):
            path = data.get(field + "_file")
            if path and not data.get(field):
                data[field] = Path(path).read_text().strip()
        return data

    @model_validator(mode="after")
    def production_guard(self):
        if self.env == "production":
            if not self.database_url.get_secret_value().startswith("postgresql+psycopg://"):
                raise ValueError("Production requires PostgreSQL with the psycopg driver")
            if not self.redis_url or not self.redis_url.get_secret_value().startswith(
                ("redis://", "rediss://")
            ):
                raise ValueError("Production requires Redis")
            if "*" in self.allowed_hosts or not self.allowed_hosts:
                raise ValueError("Production requires explicit allowed hosts")
            if self.enable_docs:
                raise ValueError("Public API documentation must be disabled in production")
        return self


@lru_cache
def settings() -> Settings:
    return Settings(_env_file=os.environ.get("START_ENV_FILE", ".env") or None)

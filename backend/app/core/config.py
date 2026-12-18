"""Application configuration validated at startup via Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment configuration for DueSignal backend."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "DueSignal"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    business_timezone: str = "America/New_York"
    cors_origins: str = "http://localhost:3000"

    secret_key: str = Field(default="dev-only-insecure-secret-key-change-me", min_length=16)
    auth_disabled_for_demo: bool = True

    database_url: str = "postgresql+psycopg://duesignal:duesignal_dev@localhost:5433/duesignal"
    redis_url: str = "redis://localhost:6380/0"

    ai_provider: Literal["mock", "openai", "anthropic"] = "mock"
    openai_api_key: str = ""
    ai_model_name: str = "mock-deterministic-v1"

    email_delivery_mode: Literal["simulated"] = "simulated"
    upload_storage_dir: str = "./storage/uploads"

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key_in_prod(cls, v: str, info: object) -> str:
        """Reject default insecure secret key outside development/test."""
        data = getattr(info, "data", {})
        env = data.get("app_env", "development")
        if env in {"staging", "production"} and "insecure" in v:
            raise ValueError("SECRET_KEY must be overridden in staging/production")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

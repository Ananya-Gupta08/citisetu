from functools import lru_cache
from uuid import uuid4

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CITYSETU_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CitiSetu Backend"
    api_v1_prefix: str = "/api/v1"
    app_env: str = "development"
    debug: bool = False
    database_url: str | None = None
    redis_url: str | None = None
    redis_job_mode: str = "auto"
    supabase_url: str | None = None
    supabase_jwt_secret: str | None = None
    supabase_jwt_audience: str | None = "authenticated"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com"
    gemini_timeout_seconds: int = 60
    auth_bypass_enabled: bool = False
    internal_api_token: str | None = None
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    @property
    def supabase_jwks_url(self) -> str | None:
        if not self.supabase_url:
            return None
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def resolved_redis_job_mode(self) -> str:
        mode = self.redis_job_mode.strip().lower()
        if mode not in {"auto", "required", "sync"}:
            mode = "auto"
        if mode == "auto" and self.app_env.strip().lower() == "production":
            return "required"
        return mode

    @property
    def redis_fallback_enabled(self) -> bool:
        return self.resolved_redis_job_mode in {"auto", "sync"}

    @staticmethod
    def new_request_id() -> str:
        return str(uuid4())


@lru_cache
def get_settings() -> Settings:
    return Settings()

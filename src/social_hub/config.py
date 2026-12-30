"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core
    app_name: str = "Social Automation Hub"
    app_env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    public_base_url: str = "http://localhost:8000"

    # Security
    encryption_key: str = "dev-placeholder-key"
    agent_api_key_salt: str = "dev-salt"
    jwt_secret_key: str = "dev-jwt-secret"

    # Storage & DB
    database_url: str = "sqlite+aiosqlite:///./dev.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_backend: str = "local"
    local_media_dir: str = "./storage/media"
    max_upload_mb: int = 100

    # Telemetry (Ichnois / Sentry Drop-in)
    ichnois_dsn: str = ""
    ichnois_service_name: str = "social automation"
    ichnois_traces_sample_rate: float = 1.0

    # Safety & Compliance Guardrails
    require_human_approval: bool = True
    dry_run_mode: bool = True
    global_kill_switch: bool = False
    default_stagger_minutes: int = 30
    caption_similarity_warn_threshold: float = 0.85

    # OAuth2 Credentials (Optional — required only for live account linking)
    meta_client_id: str = ""
    meta_client_secret: str = ""
    meta_redirect_uri: str = ""
    x_client_id: str = ""
    x_client_secret: str = ""
    x_redirect_uri: str = ""
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_redirect_uri: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_redirect_uri: str = ""

    @property
    def media_path(self) -> Path:
        path = Path(self.local_media_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()

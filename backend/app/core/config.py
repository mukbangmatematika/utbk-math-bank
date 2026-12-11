"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """Normalize PostgreSQL URLs to use the installed psycopg v3 driver."""
    cleaned = (url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgres://")
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgresql://")
    return cleaned


class Settings(BaseSettings):
    """Runtime settings for the UTBK Math Bank backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "UTBK Math Bank"
    app_env: str = "development"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_origin: str = "http://localhost:3000"
    cors_allowed_origins: str = ""

    database_url: str = "sqlite:///./data/utbk_local.db"

    local_storage_dir: str = "./data/storage"
    google_drive_enabled: bool = False
    google_oauth_client_secrets_file: str = "./secrets/google_oauth_client.json"
    google_oauth_token_file: str = "./secrets/google_drive_token.json"
    google_oauth_client_secrets_json: str = ""
    google_oauth_token_json: str = ""
    google_drive_root_folder_name: str = "UTBK_Math_Bank_App"
    google_oauth_redirect_uri: str = "http://127.0.0.1:8000/api/storage/gdrive/callback"

    gemini_api_key: str = ""
    ai_default_ocr_model: str = "gemini-2.5-flash"
    ai_default_reasoning_model: str = "gemini-2.5-pro"
    ai_monthly_budget_usd: float = 10.0

    auth_enabled: bool = True
    auth_secret_key: str = ""
    auth_session_hours: int = 168  # 7 days
    auth_cookie_secure: bool = False  # Set true when behind HTTPS domain
    agent_access_key: str = ""

    @property
    def storage_path(self) -> Path:
        return Path(self.local_storage_dir).resolve()

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def is_postgres(self) -> bool:
        return self.normalized_database_url.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.normalized_database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

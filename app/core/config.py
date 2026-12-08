"""Application settings loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "News Processing and Classification API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    debug: bool = True
    database_url: str = "sqlite:///./news_articles.db"
    log_level: str = "INFO"
    log_dir: str = "logs"
    log_file: str = "app.log"
    api_prefix: str = "/api/v1"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"

    @property
    def log_path(self) -> Path:
        return Path(self.log_dir) / self.log_file


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()

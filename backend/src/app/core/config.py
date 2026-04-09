"""Application configuration with Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Automation Hub"
    app_version: str = "0.1.0"
    debug: bool = False
    environment: Literal["development", "staging", "production"] = "development"

    # API
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "sqlite+aiosqlite:///./automation_hub.db"

    # JWT Authentication
    jwt_secret_key: str = "CHANGE-ME-IN-PRODUCTION"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # ntfy.sh (self-hosted)
    ntfy_url: str = "http://localhost:8003"
    ntfy_topic: str = "automation-alerts"

    # Healthchecks.io (self-hosted)
    healthchecks_url: str = "http://localhost:8001"
    healthchecks_api_key: str = ""

    # Miniflux (self-hosted)
    miniflux_url: str = "http://localhost:8002"
    miniflux_api_key: str = ""

    # Apify (self-hosted)
    apify_url: str = "http://localhost:3000"

    # Telegram Bot
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Claude API (for AI skills and automations)
    anthropic_api_key: str = ""

    # GitHub (for Discussions)
    github_repo: str = ""

    # SSH
    ssh_poll_interval_seconds: int = 60
    ssh_known_hosts_path: str = "~/.ssh/known_hosts"

    # Encryption (for secret variables)
    encryption_key: str = ""

    # CORS
    cors_origins: list[str] = [
        "http://localhost:5174",
        "http://localhost:8010",
    ]


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()

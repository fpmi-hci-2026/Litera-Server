"""Application configuration via environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_cors_origins() -> List[str]:
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://localhost:8080",
        "https://fpmi-hci-2026.github.io",
    ]


class Settings(BaseSettings):
    """Runtime configuration for Litera-Server."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Litera API — Кроссплатформенный книжный онлайн-магазин"
    app_version: str = "1.0.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"

    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./litera.db")
    auto_sqlite_fallback: bool = True
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    jwt_secret_key: str = os.getenv(
        "JWT_SECRET_KEY",
        "litera-local-dev-jwt-signing-secret-key-2026-bsu",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cors_origins: str = os.getenv(
        "CORS_ORIGINS",
        ",".join(_default_cors_origins()),
    )

    def get_cors_origins(self) -> List[str]:
        """Parse comma-separated CORS origins list."""
        raw = (self.cors_origins or "").strip()
        if not raw:
            return _default_cors_origins()
        if raw == "*":
            return ["*"]
        return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

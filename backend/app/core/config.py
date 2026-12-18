"""Application settings loaded from environment variables (never hardcoded)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration parsed from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MediGraph AI"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Security
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "dev-only-set-JWT_SECRET_KEY-in-env")
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_MINUTES: int = 15
    ALLOW_PUBLIC_REGISTRATION: bool = True
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 240

    # Database (defaults to local SQLite only if DATABASE_URL env var is unset in local dev)
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'medigraph_dev.db').as_posix()}"

    # Neo4j
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = ""

    # Storage
    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024

    # ML & Safety
    RELIABILITY_FAIL_SAFE_THRESHOLD: float = 50.0
    OOD_ZSCORE_THRESHOLD: float = 3.5
    MODEL_DIR: str = str(BACKEND_DIR / "models")
    GRAPH_SEED_PATH: str = str(PROJECT_ROOT / "graph" / "seed_graph.cypher")

    # Optional seed credentials (used only by explicit dev seed helper)
    SEED_SUPERADMIN_EMAIL: str = "superadmin@medigraph.local"
    SEED_SUPERADMIN_PASSWORD: str = ""
    SEED_DOCTOR_EMAIL: str = "doctor@medigraph.local"
    SEED_DOCTOR_PASSWORD: str = ""
    SEED_ADMIN_EMAIL: str = "admin@medigraph.local"
    SEED_ADMIN_PASSWORD: str = ""
    SEED_RESEARCHER_EMAIL: str = "researcher@medigraph.local"
    SEED_RESEARCHER_PASSWORD: str = ""
    SEED_PATIENT_EMAIL: str = "patient@medigraph.local"
    SEED_PATIENT_PASSWORD: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def validate_production_safety(self) -> None:
        """Reject insecure default secrets when running in production mode."""
        if self.APP_ENV == "production" and (
            not self.JWT_SECRET_KEY
            or self.JWT_SECRET_KEY.startswith("dev-only-")
            or self.JWT_SECRET_KEY.startswith("change-me-")
            or len(self.JWT_SECRET_KEY) < 32
        ):
            raise RuntimeError(
                "Unsafe JWT_SECRET_KEY for production deployment. Set a >=32-char random secret in environment."
            )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()

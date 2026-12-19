from pathlib import Path
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_DIR / ".env"

_UNSAFE_SECRET_MARKERS = ("replace_with", "changeme", "default", "example", "secret_key")


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "UrbaSight"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: Optional[str] = None

    JWT_SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    EVIDENCE_STORAGE_DIR: str = str(BACKEND_DIR / "storage" / "evidence")
    OFFICER_DOC_STORAGE_DIR: str = str(BACKEND_DIR / "storage" / "officer_documents")
    MAX_EVIDENCE_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB
    MAX_OFFICER_DOC_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB

    MFA_ENCRYPTION_KEY: Optional[str] = None
    MFA_CHALLENGE_EXPIRE_MINUTES: int = 5
    MFA_SETUP_EXPIRE_MINUTES: int = 15
    STEP_UP_WINDOW_MINUTES: int = 10
    ADMIN_INVITATION_EXPIRE_HOURS: int = 24
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    SMTP_USE_TLS: bool = True

    RATE_LIMIT_ENABLED: bool = True
    AUTH_RATE_LIMIT_PER_MINUTE: int = 120
    MFA_RATE_LIMIT_PER_MINUTE: int = 20

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_postgres_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None or value.strip() == "":
            return None
        if value.startswith("sqlite"):
            raise ValueError("SQLite is not supported; configure a PostgreSQL DATABASE_URL.")
        return value.strip()

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    def validate_production_readiness(self) -> None:
        """Fail fast when ENVIRONMENT=production has unsafe or missing configuration."""
        if not self.is_production:
            return
        if self.DEBUG:
            raise ValueError("DEBUG must be false in production.")
        if not self.DATABASE_URL:
            raise ValueError("DATABASE_URL is required in production.")
        if not self.JWT_SECRET_KEY or len(self.JWT_SECRET_KEY.strip()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters in production.")
        secret_lower = self.JWT_SECRET_KEY.strip().lower()
        if any(marker in secret_lower for marker in _UNSAFE_SECRET_MARKERS):
            raise ValueError("JWT_SECRET_KEY appears to be a placeholder value; configure a strong random secret.")
        origins = self.cors_origins_list
        if not origins or "*" in origins:
            raise ValueError("CORS_ORIGINS must specify explicit allowed origins (never '*') in production.")
        if self.MFA_ENCRYPTION_KEY and any(
            marker in self.MFA_ENCRYPTION_KEY.strip().lower() for marker in _UNSAFE_SECRET_MARKERS
        ):
            raise ValueError("MFA_ENCRYPTION_KEY appears to be a placeholder value; configure a strong Fernet key.")


settings = Settings()

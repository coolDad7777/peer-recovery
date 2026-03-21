"""Configuration management via pydantic-settings."""
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # Database
    database_url: str = "postgresql+asyncpg://peer_recovery:recovery_pass@localhost:5432/peer_recovery_db"
    database_echo: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT & Auth
    jwt_secret_key: str = "your-super-secret-jwt-key-min-32-chars-here"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7
    jwt_algorithm: str = "HS256"

    # Encryption
    encryption_key: str = ""
    encryption_key_old: Optional[str] = None

    # 2FA
    totp_issuer: str = "Peer Recovery"

    # Compliance
    audit_retention_days: int = 2555  # ~7 years
    session_retention_days: int = 90
    crisis_log_retention_days: int = 90

    # Server
    mcp_server_port: int = 8000
    debug: bool = False
    log_level: str = "info"

    # AI Backend
    ai_backend: str = "mock"  # mock, anthropic, huggingface
    anthropic_api_key: Optional[str] = None
    huggingface_api_key: Optional[str] = None

    # Security
    cors_origins: str = "http://localhost:3000"
    rate_limit_requests_per_minute: int = 60

    # Monitoring
    sentry_dsn: Optional[str] = None

    # Feature Flags
    enable_2fa: bool = True
    enable_audit_logging: bool = True
    enable_field_encryption: bool = True

    # Derived paths
    @property
    def project_root(self) -> Path:
        """Get project root directory."""
        return Path(__file__).parent.parent.parent

    @property
    def migrations_dir(self) -> Path:
        """Get alembic migrations directory."""
        return self.project_root / "alembic" / "versions"


def get_settings() -> Settings:
    """Get or create global settings instance."""
    return Settings()  # type: ignore

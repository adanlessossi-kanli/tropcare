"""Centralized configuration via environment variables using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://tropcare:tropcare@db:5432/tropcare"

    # OpenSearch
    OPENSEARCH_URL: str = "http://localstack:4566"

    # S3
    S3_ENDPOINT_URL: str = "http://localstack:4566"
    S3_BUCKET: str = "tropcare-documents"

    # JWT key files
    JWT_PRIVATE_KEY_FILE: str = "/run/secrets/jwt_private_key"
    JWT_PUBLIC_KEY_FILE: str = "/run/secrets/jwt_public_key"

    # LLM
    LLM_API_URL: Optional[str] = None
    LLM_API_KEY: Optional[str] = None
    EMBEDDING_MODEL: str = "text-embedding-3-small"

    # Environment
    ENVIRONMENT: str = "development"

    # Encryption key for application-level field encryption (AES-256 via Fernet)
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ENCRYPTION_KEY: str = ""

    # Initial admin account (dev seeding)
    INITIAL_ADMIN_EMAIL: str = "admin@tropcare.tg"
    INITIAL_ADMIN_PASSWORD: str = ""

    # Seuils (thresholds)
    SEUIL_SIMILARITE: float = 0.75
    SEUIL_RESISTANCE: float = 0.30
    SEUIL_ALERTE_EPIDEMIO: int = 10

    # GraphQL limits (Req 7.5, 7.6)
    GRAPHQL_MAX_DEPTH: int = 10
    GRAPHQL_MAX_COMPLEXITY: int = 100

    @property
    def jwt_private_key(self) -> str:
        """Load JWT private key from file."""
        return Path(self.JWT_PRIVATE_KEY_FILE).read_text().strip()

    @property
    def jwt_public_key(self) -> str:
        """Load JWT public key from file."""
        return Path(self.JWT_PUBLIC_KEY_FILE).read_text().strip()


    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()

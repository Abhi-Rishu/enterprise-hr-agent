from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)
from sqlalchemy import URL


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):

    # Application settings
    app_name: str = "WorkforceIQ AI"
    app_version: str = "0.1.0"

    environment: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    # Database settings
    postgres_db: str = "workforceiq"
    app_db_user: str = "workforceiq_app"
    app_db_password: SecretStr | None = None

    db_host: str = "127.0.0.1"
    db_port: int = 5433

    # JWT settings
    jwt_secret: SecretStr | None = None
    jwt_issuer: str = "workforceiq-api"
    jwt_audience: str = "workforceiq-web"

    jwt_access_token_minutes: int = Field(
        default=15,
        ge=1,
        le=60,
    )

    jwt_refresh_token_days: int = Field(
        default=7,
        ge=1,
        le=30,
    )

    # Gemini LLM settings
    google_api_key: SecretStr | None = None

    gemini_model: str = "gemini-3.5-flash-lite"

    gemini_temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
    )

    gemini_max_output_tokens: int = Field(
        default=2048,
        ge=128,
        le=8192,
    )

    gemini_timeout: int = Field(
        default=60,
        ge=5,
        le=180,
    )

    gemini_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    # HR agent tool execution settings
    hr_tool_backend: Literal[
        "direct",
        "mcp",
    ] = "direct"
    # Gemini embedding settings

    embedding_model: Literal[
        "gemini-embedding-2"
    ] = "gemini-embedding-2"

    embedding_batch_size: int = Field(
        default=16,
        ge=1,
        le=32,
    )
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    # RAG retrieval settings

    policy_min_similarity: float = Field(
        default=0.40,
        ge=0.0,
        le=1.0,
    )

    @property
    def database_url(self) -> URL:

        if (
            self.app_db_password is None
            or not self.app_db_password.get_secret_value()
        ):
            raise RuntimeError(
                "Application database password is not configured."
            )

        return URL.create(
            drivername="postgresql+pg8000",
            username=self.app_db_user,
            password=self.app_db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.postgres_db,
        )


settings = Settings()
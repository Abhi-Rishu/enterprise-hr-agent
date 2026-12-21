from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)

from sqlalchemy import URL
from pydantic import Field


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):

    app_name: str = "WorkforceIQ AI"

    app_version: str = "0.1.0"

    environment: Literal[
        "development",
        "testing",
        "production"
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
        le=60
    )
    jwt_refresh_token_days: int = Field(
    default=7,
    ge=1,
    le=30,
)

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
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
            database=self.postgres_db
        )


settings = Settings()
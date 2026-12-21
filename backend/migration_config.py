from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class MigrationSettings(BaseSettings):

    postgres_db: str = "workforceiq"

    postgres_user: str
    postgres_password: SecretStr

    db_host: str = "127.0.0.1"
    db_port: int = 5433

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


def get_migration_url() -> URL:

    settings = MigrationSettings()

    return URL.create(
        drivername="postgresql+pg8000",
        username=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.postgres_db
    )
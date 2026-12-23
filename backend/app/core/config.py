"""Settings, read from backend/.env or environment variables starting OEE_."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"
FRONTEND_DIST = BACKEND_DIR.parent / "frontend" / "dist"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OEE_", env_file=ENV_FILE, extra="ignore")

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "oee"
    db_user: str = "oee_app"
    db_password: SecretStr
    secret_key: SecretStr = Field(min_length=32)
    session_hours: int = 12
    host: str = "127.0.0.1"
    port: int = 8000
    backup_dir: Path = BACKEND_DIR.parent / "backups"  # better on another disk or a network folder
    log_dir: Path = BACKEND_DIR / "logs"
    pg_bin: Path | None = None  # found automatically when empty
    # The daily email. Who gets it, and when, is set on the website.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_user: str | None = None
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str | None = None

    @property
    def database_url(self) -> URL:
        return URL.create("postgresql+psycopg", self.db_user, self.db_password.get_secret_value(),
                          self.db_host, self.db_port, self.db_name)


@lru_cache
def get_settings() -> Settings:
    return Settings()

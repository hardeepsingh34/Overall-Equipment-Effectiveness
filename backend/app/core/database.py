"""Database engine, sessions and migrations."""

from collections.abc import Iterator
from functools import lru_cache

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from .config import BACKEND_DIR, get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True, native_inet_types=False,
                         connect_args={"connect_timeout": 5})


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations").replace("%", "%%"))
    return config


def upgrade_database() -> None:
    command.upgrade(alembic_config(), "head")


def schema_is_current(session: Session) -> bool:
    current = MigrationContext.configure(session.connection()).get_current_revision()
    return current == ScriptDirectory.from_config(alembic_config()).get_current_head()

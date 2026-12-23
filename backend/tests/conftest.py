import os

import pytest

from tests.temp_postgres import PASSWORD, temp_postgres


@pytest.fixture(scope="session")
def database():
    """A temporary database, created and migrated the way real setup does it."""
    from app.core.config import get_settings
    from app.core.database import get_engine, upgrade_database
    from app.services.setup_service import create_database

    with temp_postgres() as port:
        password = create_database(host="127.0.0.1", port=port, admin_user="postgres",
                                   admin_password=PASSWORD)
        os.environ.update(OEE_DB_HOST="127.0.0.1", OEE_DB_PORT=str(port), OEE_DB_NAME="oee",
                          OEE_DB_USER="oee_app", OEE_DB_PASSWORD=password, OEE_SECRET_KEY="t" * 40)
        get_settings.cache_clear()
        get_engine.cache_clear()
        upgrade_database()
        yield port
        get_engine().dispose()


@pytest.fixture
def session(database):
    """Each test starts with empty tables."""
    from sqlalchemy.orm import Session

    from app.core.database import get_engine
    from app.core.security import login_limiter
    from app.models import Base

    with Session(get_engine()) as s:
        for table in reversed(Base.metadata.sorted_tables):
            s.execute(table.delete())
        s.commit()
        login_limiter._failures.clear()
        yield s


@pytest.fixture
def client(session):
    from fastapi.testclient import TestClient

    from app.main import create_app
    return TestClient(create_app())

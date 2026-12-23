from datetime import UTC, datetime

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.database import alembic_config, get_engine
from app.core.errors import AppError
from app.models import Dashboard, DashboardVersion, MachineStateLog, Plc, ReasonCode
from app.services.setup_service import create_database, write_env
from tests.temp_postgres import PASSWORD

pytestmark = pytest.mark.database


def test_migrations_match_the_models(database):
    command.check(alembic_config())


def test_updating_a_database_that_already_has_plcs(session):
    """Phase 1 databases may hold PLCs. Each one gets a screen when the tables are updated."""
    engine, config = get_engine(), alembic_config()
    command.downgrade(config, "0002")
    with engine.begin() as c:
        c.execute(text("DELETE FROM dashboards"))
        c.execute(text("INSERT INTO plcs (name, ip_address) VALUES ('A', '10.0.0.1'), ('B', '10.0.0.2')"))
    command.upgrade(config, "head")
    with engine.begin() as c:
        rows = c.execute(text("SELECT d.slug, p.name FROM dashboards d LEFT JOIN plcs p ON p.id = d.plc_id "
                              "ORDER BY d.slug")).all()
        assert [tuple(r) for r in rows] == [("1", "A"), ("2", "B"), ("3", None), ("4", None), ("all", None)]
        c.execute(text("DELETE FROM dashboards"))
        c.execute(text("DELETE FROM plcs"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")


def test_app_user_is_not_a_superuser(session):
    assert session.scalar(text("SELECT rolsuper OR rolcreatedb OR rolcreaterole "
                               "FROM pg_roles WHERE rolname = current_user")) is False


def test_setup_does_not_change_an_existing_user_silently(database):
    with pytest.raises(AppError, match="already exists"):
        create_database(host="127.0.0.1", port=database, admin_user="postgres",
                        admin_password=PASSWORD)


def test_env_file_is_never_overwritten(tmp_path):
    path = tmp_path / ".env"
    path.write_text("mine")
    with pytest.raises(FileExistsError):
        write_env(path, host="h", port=1, name="n", user="u", password="p")
    assert path.read_text() == "mine"


def rejects(session, *rows):
    with pytest.raises(IntegrityError):
        session.add_all(rows)
        session.flush()
    session.rollback()


def test_rules_enforced_by_the_database(session):
    plc = Plc(name="Machine 1", ip_address="192.168.0.11")
    board = Dashboard(slug="1", name="LED 1")
    session.add_all([plc, board])
    session.commit()
    plc_id, board_id, now = plc.id, board.id, datetime.now(UTC)

    rejects(session, Plc(name="Copy", ip_address="192.168.0.11"))
    rejects(session, MachineStateLog(plc_id=plc_id, state="flying", started_at=now))
    # One current state per machine, one shared text per code, one live layout per screen.
    rejects(session, *[MachineStateLog(plc_id=plc_id, state="idle", started_at=now) for _ in "ab"])
    rejects(session, *[ReasonCode(kind="reject", code=1, text=t) for t in "ab"])
    rejects(session, *[DashboardVersion(dashboard_id=board_id, version=v, status="published",
                                        layout={}) for v in (1, 2)])

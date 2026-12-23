import os
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine, upgrade_database
from app.core.errors import AppError
from app.models import Plc
from app.services import backup_service as backup
from app.services.auth_service import AuthService
from tests.temp_postgres import find_bin

pytestmark = pytest.mark.database


@pytest.fixture
def folder(session, tmp_path, monkeypatch):
    monkeypatch.setenv("OEE_BACKUP_DIR", str(tmp_path / "copies"))
    monkeypatch.setenv("OEE_PG_BIN", str(find_bin()))
    get_settings.cache_clear()
    yield tmp_path / "copies"
    monkeypatch.undo()
    get_settings.cache_clear()


def test_backup_and_restore(folder, session):
    session.add(Plc(name="Before", ip_address="10.0.0.1"))
    session.commit()
    assert backup.is_due()
    made = backup.make_backup()
    assert made.size > 1000 and not backup.is_due() and [p.name for p in folder.iterdir()] == [made.path.name]

    # Changes made later disappear, including tables the backup does not know.
    session.add(Plc(name="After", ip_address="10.0.0.2"))
    session.execute(text("CREATE TABLE later (id int)"))
    session.commit()
    session.close()
    get_engine().dispose()
    backup.check_nothing_running()
    backup.restore_backup(made.path)
    upgrade_database()
    names = session.scalars(text("SELECT name FROM plcs")).all()
    assert names == ["Before"] and session.scalar(text("SELECT to_regclass('later')")) is None
    session.add(Plc(name="New", ip_address="10.0.0.3"))  # numbering goes on where it was
    session.commit()
    with pytest.raises(AppError, match="still running"):
        backup.check_nothing_running()


def test_a_damaged_backup_changes_nothing(folder, session):
    session.add(Plc(name="Kept", ip_address="10.0.0.1"))
    session.commit()
    good = backup.make_backup().path
    broken = folder / "broken.dump"
    broken.write_bytes(good.read_bytes()[:-2000])
    session.close()
    with pytest.raises(AppError):
        backup.restore_backup(broken)
    assert session.scalars(text("SELECT name FROM plcs")).all() == ["Kept"]
    assert not list(folder.glob("*.sql"))


def test_old_backups_are_removed_but_nothing_else(folder, monkeypatch, session):
    monkeypatch.setattr(backup, "KEEP", 2)
    folder.mkdir()
    (folder / "my notes.txt").write_text("mine")
    for days in (1, 2, 3):
        path = folder / f"oee-2026-01-0{days}-000000.dump"
        path.write_text("x")
        at = (datetime.now(UTC) - timedelta(days=days)).timestamp()
        os.utime(path, (at, at))
    backup.make_backup()
    assert len(backup.list_backups()) == 2 and (folder / "my notes.txt").exists()


def test_problems_are_explained(folder, monkeypatch, client, session):
    AuthService(session).create_admin("admin", "a password")
    assert client.post("/api/system/backup").status_code == 401
    client.post("/api/auth/login", json={"username": "admin", "password": "a password"})
    assert client.post("/api/system/backup").status_code == 204
    assert len(client.get("/api/system/status").json()["backups"]) == 1
    monkeypatch.setenv("OEE_PG_BIN", str(folder))
    get_settings.cache_clear()
    failed = client.post("/api/system/backup")
    assert failed.status_code == 400 and "pg_dump" in failed.json()["detail"]
    assert len(backup.list_backups()) == 1 and not list(folder.glob("*.partial"))

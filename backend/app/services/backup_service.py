"""Backups of the whole database, made with PostgreSQL's own tools."""

import os
import shutil
import subprocess
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import psycopg

from app.core.config import get_settings
from app.core.errors import AppError, Conflict

KEEP = 30
EVERY = timedelta(hours=24)
TIMEOUT = 3600
_HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_running = threading.Lock()


@dataclass(frozen=True)
class Backup:
    path: Path
    made_at: datetime
    size: int


def _tool(name: str) -> str:
    """pg_dump must not be older than the server, so the newest installed version is used."""
    if folder := get_settings().pg_bin:
        return str(Path(folder) / name)
    root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    versions = [p for p in root.glob("*/bin") if (p / f"{name}.exe").exists() and p.parent.name.isdigit()]
    if versions:
        return str(max(versions, key=lambda p: int(p.parent.name)) / name)
    if found := shutil.which(name):
        return found
    raise AppError(f"{name} was not found. Set OEE_PG_BIN in backend/.env to PostgreSQL's bin folder.")


def _run(name: str, *args: str) -> None:
    s = get_settings()
    environment = {**os.environ, "PGHOST": s.db_host, "PGPORT": str(s.db_port), "PGUSER": s.db_user,
                   "PGDATABASE": s.db_name, "PGPASSWORD": s.db_password.get_secret_value(),
                   "PGCONNECT_TIMEOUT": "10"}
    try:
        done = subprocess.run([_tool(name), *args], env=environment, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=TIMEOUT, creationflags=_HIDDEN)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise AppError(f"{name} could not finish: {err}") from None
    if done.returncode:
        raise AppError(f"{name} failed: {done.stderr.decode(errors='replace').strip()[-500:]}")


def list_backups() -> list[Backup]:
    """Newest first."""
    files = [(p, p.stat()) for p in get_settings().backup_dir.glob("oee-*.dump")]
    return sorted((Backup(p, datetime.fromtimestamp(s.st_mtime).astimezone(), s.st_size)
                   for p, s in files), key=lambda b: b.made_at, reverse=True)


def is_due() -> bool:
    newest = next(iter(list_backups()), None)
    return newest is None or datetime.now().astimezone() - newest.made_at >= EVERY


def make_backup() -> Backup:
    if not _running.acquire(blocking=False):
        raise Conflict("A backup is already being made.")
    try:
        folder = get_settings().backup_dir
        path = folder / f"oee-{datetime.now():%Y-%m-%d-%H%M%S}.dump"
        partial = path.with_suffix(f".{os.getpid()}.partial")
        try:
            folder.mkdir(parents=True, exist_ok=True)
            _run("pg_dump", "--format=custom", f"--file={partial}")
            _run("pg_restore", "--list", str(partial))  # fails if the file is not a readable backup
            partial.replace(path)
        except OSError as err:
            raise AppError(f"The backup could not be saved in {folder}: {err.strerror}") from None
        finally:
            partial.unlink(missing_ok=True)
        backups = list_backups()
        for old in backups[KEEP:]:
            old.path.unlink(missing_ok=True)
        return next(b for b in backups if b.path == path)
    finally:
        _running.release()


def check_nothing_running() -> None:
    s = get_settings()
    with psycopg.connect(host=s.db_host, port=s.db_port, user=s.db_user, dbname=s.db_name,
                         password=s.db_password.get_secret_value(), connect_timeout=10) as conn:
        others = conn.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                              "AND pid <> pg_backend_pid() AND usename = current_user").fetchone()[0]
    if others:
        raise Conflict("The app is still running. Stop it first, then try again.")


def restore_backup(path: Path) -> None:
    """Replace everything in the database with a backup. If anything fails, nothing changes."""
    script = path.with_suffix(f".{os.getpid()}.sql")
    try:
        _run("pg_restore", "--no-owner", "--no-privileges", f"--file={script}", str(path))
        _run("psql", "--no-psqlrc", "--quiet", "--single-transaction", "--set=ON_ERROR_STOP=1",
             "--command=DROP OWNED BY CURRENT_USER", f"--file={script}")
    finally:
        script.unlink(missing_ok=True)

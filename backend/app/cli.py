"""Commands, run from the backend folder: python -m app.cli setup | migrate | run | backup | restore"""

import argparse
import getpass
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import psycopg
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import ENV_FILE, get_settings
from app.core.errors import AppError

log = logging.getLogger(__name__)
FIRST_BACKUP_CHECK = 60.0
BACKUP_CHECK_EVERY = 3600.0


def ask_password(prompt: str, variable: str, confirm: bool = False) -> str:
    """Ask for a password, or take it from an environment variable for scripted use."""
    if value := os.environ.get(variable):
        return value
    while True:
        password = getpass.getpass(prompt)
        if not confirm or password == getpass.getpass("Type it again: "):
            return password
        print("The passwords did not match.")


def setup(args) -> None:
    from app.core.database import get_engine, upgrade_database
    from app.services.auth_service import AuthService
    from app.services.setup_service import create_database, write_env

    if ENV_FILE.exists():
        print(f"Using the settings already in {ENV_FILE}")
    else:
        print(f"PostgreSQL server: {args.pg_host}:{args.pg_port}")
        admin_password = ask_password(f"Password of the PostgreSQL user '{args.pg_user}': ",
                                      "OEE_SETUP_PG_PASSWORD")
        password = create_database(host=args.pg_host, port=args.pg_port, admin_user=args.pg_user,
                                   admin_password=admin_password,
                                   reset_password=args.reset_db_password)
        write_env(ENV_FILE, host=args.pg_host, port=args.pg_port, name="oee", user="oee_app",
                  password=password)
        print("Created the database 'oee' and its user 'oee_app'.")

    upgrade_database()
    print("Database tables are up to date.")
    with Session(get_engine()) as session:
        auth = AuthService(session)
        if auth.users.admin_exists():
            print("An admin login already exists.")
        else:
            password = ask_password("Choose a website password for 'admin' (8 characters or more): ",
                                    "OEE_SETUP_ADMIN_PASSWORD", confirm=True)
            auth.create_admin("admin", password)
            print("Created the website login 'admin'.")


def migrate(_) -> None:
    from app.core.database import upgrade_database
    upgrade_database()
    print("Database tables are up to date.")


def serve(_) -> None:
    import uvicorn

    from app.core.logs import start_logging
    from app.main import create_app
    settings = get_settings()
    start_logging("website")
    log.info("OEE dashboard: http://localhost:%s", settings.port)
    uvicorn.run(create_app(), host=settings.host, port=settings.port, log_config=None)


def collect(_) -> None:
    from app.core.database import get_engine
    from app.core.logs import start_logging
    from app.workers.collector import Collector

    start_logging("collector")
    collector = Collector(get_engine())
    log.info("Collector started.")
    try:
        if not collector.run():
            raise AppError("Another collector is already running.")
    except KeyboardInterrupt:
        pass  # run() has already stopped its workers


def backup(args) -> None:
    from app.core.logs import start_logging
    from app.services.backup_service import is_due, make_backup

    if args.if_due and not is_due():
        return
    start_logging("backup")
    try:
        made = make_backup()
    except AppError as err:
        log.error("Backup failed: %s", err)
        raise
    log.info("Backup saved: %s (%.1f MB)", made.path, made.size / 1e6)


def restore(args) -> None:
    from app.core.database import upgrade_database
    from app.services.backup_service import check_nothing_running, make_backup, restore_backup

    path = Path(args.file).resolve()
    if not path.is_file():
        raise AppError(f"{path} does not exist.")
    check_nothing_running()
    print(f"This replaces ALL data in the database '{get_settings().db_name}' with {path.name}.")
    if input("Type RESTORE to go on: ").strip() != "RESTORE":
        raise AppError("Cancelled. Nothing was changed.")
    print(f"The data you have now was first saved as {make_backup().path}")
    restore_backup(path)
    upgrade_database()  # the backup may be from an older version of the app
    print("Restored.")


def run(_) -> None:
    """Start the website and the collector, restart either one if it stops, and back up daily."""
    from app.core.logs import start_logging
    from app.core.process_group import end_children_with_this_process

    get_settings()  # show missing settings here, not twice below
    start_logging("run")
    end_children_with_this_process()

    def start(*command: str) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-m", "app.cli", *command])

    children: dict[str, subprocess.Popen] = {}
    backing_up, next_backup_check = None, time.monotonic() + FIRST_BACKUP_CHECK
    try:
        while True:
            for name in ("serve", "collect"):
                child = children.get(name)
                if child is None or child.poll() is not None:
                    if child is not None:
                        log.warning("'%s' stopped. Starting it again.", name)
                        time.sleep(3)
                    children[name] = start(name)
            if time.monotonic() >= next_backup_check:
                next_backup_check = time.monotonic() + BACKUP_CHECK_EVERY
                if backing_up is None or backing_up.poll() is not None:
                    backing_up = start("backup", "--if-due")
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for child in children.values():
            child.terminate()
        for child in children.values():
            child.wait(20)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("setup", help="create the database, tables and admin login")
    p.add_argument("--pg-host", default="localhost")
    p.add_argument("--pg-port", type=int, default=5432)
    p.add_argument("--pg-user", default="postgres")
    p.add_argument("--reset-db-password", action="store_true")
    p.set_defaults(run=setup)
    commands.add_parser("migrate", help="update the tables").set_defaults(run=migrate)
    commands.add_parser("run", help="start the website and the collector").set_defaults(run=run)
    commands.add_parser("serve", help="start only the website").set_defaults(run=serve)
    commands.add_parser("collect", help="start only the collector").set_defaults(run=collect)
    p = commands.add_parser("backup", help="save a copy of the database now")
    p.add_argument("--if-due", action="store_true", help="only if the last one is a day old")
    p.set_defaults(run=backup)
    p = commands.add_parser("restore", help="replace the database with a backup")
    p.add_argument("file")
    p.set_defaults(run=restore)
    args = parser.parse_args()
    try:
        args.run(args)
    except ValidationError:
        print("Settings are missing or wrong. Run: python -m app.cli setup", file=sys.stderr)
        return 1
    except (AppError, psycopg.OperationalError, OperationalError) as err:
        print(f"Failed: {getattr(err, 'orig', None) or err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

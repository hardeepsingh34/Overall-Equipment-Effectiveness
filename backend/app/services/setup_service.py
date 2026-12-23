"""First-time setup: creates the PostgreSQL user, the database and backend/.env."""

import secrets
from pathlib import Path

import psycopg
from psycopg import sql

from app.core.errors import AppError


def create_database(*, host: str, port: int, admin_user: str, admin_password: str,
                    name: str = "oee", user: str = "oee_app", reset_password: bool = False) -> str:
    """Create a database owned by its own limited user. Returns that user's password."""
    password = secrets.token_urlsafe(24)
    with psycopg.connect(host=host, port=port, user=admin_user, password=admin_password,
                         dbname="postgres", autocommit=True, connect_timeout=5) as conn:
        # Hashed here, so the password never appears in PostgreSQL's logs.
        hashed = conn.pgconn.encrypt_password(password.encode(), user.encode(),
                                              b"scram-sha-256").decode()
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [user]).fetchone():
            if not reset_password:
                raise AppError(f"The PostgreSQL user {user} already exists, but its password is not "
                               "in backend/.env. Run setup again with --reset-db-password to give "
                               "it a new one.")
            statement = "ALTER ROLE {} LOGIN PASSWORD {}"
        else:
            statement = "CREATE ROLE {} LOGIN PASSWORD {}"
        conn.execute(sql.SQL(statement).format(sql.Identifier(user), sql.Literal(hashed)))
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name]).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0")
                         .format(sql.Identifier(name), sql.Identifier(user)))
    return password


def write_env(path: Path, *, host: str, port: int, name: str, user: str, password: str) -> None:
    lines = {"OEE_DB_HOST": host, "OEE_DB_PORT": port, "OEE_DB_NAME": name, "OEE_DB_USER": user,
             "OEE_DB_PASSWORD": password, "OEE_SECRET_KEY": secrets.token_urlsafe(48),
             "OEE_HOST": "127.0.0.1", "OEE_PORT": 8000}
    with path.open("x", encoding="utf-8", newline="\n") as file:  # "x" never overwrites
        file.writelines(f"{key}={value}\n" for key, value in lines.items())

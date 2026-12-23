"""A private, temporary PostgreSQL server. The installed one is never touched."""

import os
import shutil
import socket
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

PASSWORD = "temporary-test-password"


def find_bin() -> Path:
    if folder := os.environ.get("PG_BIN"):
        return Path(folder)
    if found := shutil.which("initdb"):
        return Path(found).parent
    root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
    versions = [p for p in root.glob("*/bin") if (p / "initdb.exe").exists()]
    if not versions:
        raise RuntimeError("PostgreSQL was not found. Set PG_BIN to its bin folder.")
    return max(versions, key=lambda p: int(p.parent.name) if p.parent.name.isdigit() else 0)


@contextmanager
def temp_postgres():
    """Yields the port of a server whose superuser is postgres / PASSWORD."""
    bin_dir = find_bin()
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        data, pwfile = Path(tmp, "data"), Path(tmp, "pw")
        pwfile.write_text(PASSWORD)
        subprocess.run([bin_dir / "initdb", "-D", data, "-U", "postgres", "-A", "scram-sha-256",
                        f"--pwfile={pwfile}", "-E", "UTF8", "--locale=C", "--no-sync"],
                       check=True, **quiet)
        subprocess.run([bin_dir / "pg_ctl", "-D", data, "-w", "-l", Path(tmp, "log"),
                        "-o", f"-p {port} -h 127.0.0.1 -c fsync=off", "start"], check=True, **quiet)
        try:
            yield port
        finally:
            subprocess.run([bin_dir / "pg_ctl", "-D", data, "-w", "-m", "immediate", "stop"], **quiet)

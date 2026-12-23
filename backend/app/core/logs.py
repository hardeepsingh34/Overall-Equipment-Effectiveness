"""Messages go to the screen and to a file in backend/logs, so problems can be found later."""

import logging
from logging.handlers import RotatingFileHandler

from .config import get_settings


def start_logging(name: str) -> None:
    """Each process writes its own file, because Windows cannot rotate a shared one."""
    folder = get_settings().log_dir
    folder.mkdir(parents=True, exist_ok=True)
    to_file = RotatingFileHandler(folder / f"{name}.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    to_file.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    to_screen = logging.StreamHandler()
    to_screen.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
    logging.basicConfig(level=logging.INFO, handlers=[to_file, to_screen])
    for noisy in ("alembic", "uvicorn.access", "uvicorn.error"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

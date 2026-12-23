"""Password hashing, session tokens and login rate limiting."""

import threading
import time
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from .config import get_settings

COOKIE_NAME = "oee_session"
ALGORITHM = "HS256"

_hasher = PasswordHash.recommended()
# Checked when a username does not exist, so both cases take the same time.
_DUMMY_HASH = _hasher.hash("no such user")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    matches = _hasher.verify(password, password_hash or _DUMMY_HASH)
    return matches and password_hash is not None


def create_token(user_id: int, token_version: int) -> str:
    settings = get_settings()
    payload = {"sub": str(user_id), "ver": token_version,
               "exp": datetime.now(UTC) + timedelta(hours=settings.session_hours)}
    return jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm=ALGORITHM)


def read_token(token: str) -> tuple[int, int] | None:
    """Return (user id, token version), or None if the token is not valid."""
    try:
        payload = jwt.decode(token, get_settings().secret_key.get_secret_value(),
                             algorithms=[ALGORITHM], options={"require": ["exp", "sub", "ver"]})
        return int(payload["sub"]), int(payload["ver"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


class LoginLimiter:
    """Blocks a client and username for a while after repeated failures."""

    def __init__(self, max_failures=5, window_seconds=60, clock=time.monotonic):
        self.max_failures = max_failures
        self.window = window_seconds
        self.clock = clock
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def is_blocked(self, key: tuple[str, str]) -> bool:
        with self._lock:
            self._forget_old()
            return len(self._failures.get(key, [])) >= self.max_failures

    def failed(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(self.clock())

    def succeeded(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def _forget_old(self) -> None:
        cutoff = self.clock() - self.window
        self._failures = {key: recent for key, times in self._failures.items()
                          if (recent := [t for t in times if t > cutoff])}


login_limiter = LoginLimiter()

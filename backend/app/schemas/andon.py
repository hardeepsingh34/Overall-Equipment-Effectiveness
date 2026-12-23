from datetime import datetime
from typing import Literal

from pydantic import BaseModel

CallKind = Literal["maintenance", "material", "quality", "supervisor"]


class CallIn(BaseModel):
    kind: CallKind


class CallOut(BaseModel):
    """An open call, or a long stop that raised an alert by itself (then id is empty)."""
    id: int | None
    kind: str  # a CallKind, or "stop"
    text: str
    since: datetime
    answered: bool
    answered_by: str | None = None

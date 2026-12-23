"""Calls for help from the lines. They are only shown on screens: nothing is sent to a machine."""

from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.models import AndonCall, Plc, User
from app.repositories.andon_repository import AndonRepository
from app.schemas.andon import CallOut

ANDON_AFTER_MIN = "andon_after_min"
DEFAULT_AFTER_MIN = 5
TEXTS = {"maintenance": "Maintenance needed", "material": "Material needed", "quality": "Quality needed",
         "supervisor": "Supervisor needed"}


def to_out(call: AndonCall, answered_by: str | None) -> CallOut:
    return CallOut(id=call.id, kind=call.kind, text=TEXTS[call.kind], since=call.started_at,
                   answered=call.answered_at is not None, answered_by=answered_by)


class AndonService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = AndonRepository(session)

    def open_calls(self) -> dict[int, list[CallOut]]:
        return {plc_id: [to_out(*row) for row in rows] for plc_id, rows in self.repository.open_calls().items()}

    def call(self, plc_id: int, kind: str, user: User, now: datetime) -> None:
        if self.session.get(Plc, plc_id) is None:
            raise NotFound("This machine no longer exists.")
        self.session.add(AndonCall(plc_id=plc_id, kind=kind, started_at=now, started_by=user.id))
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise Conflict("This call is already open.") from None

    def _open(self, call_id: int) -> AndonCall:
        call = self.session.get(AndonCall, call_id, with_for_update=True)
        if call is None or call.closed_at:
            raise NotFound("This call is already closed.")
        return call

    def answer(self, call_id: int, user: User, now: datetime) -> None:
        """Somebody is on the way."""
        call = self._open(call_id)
        if call.answered_at is None:
            call.answered_at, call.answered_by = now, user.id
        self.session.commit()

    def close(self, call_id: int, user: User, now: datetime) -> None:
        call = self._open(call_id)
        if call.answered_at is None:  # solved without anyone saying they were coming
            call.answered_at, call.answered_by = now, user.id
        call.closed_at, call.closed_by = now, user.id
        self.session.commit()

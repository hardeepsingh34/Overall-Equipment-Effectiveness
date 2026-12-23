from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AndonCall, Plc, User


class AndonRepository:
    def __init__(self, session: Session):
        self.session = session

    def open_calls(self) -> dict[int, list[tuple[AndonCall, str | None]]]:
        """Open calls of each machine with the name of who answered, oldest first."""
        calls: dict[int, list[tuple[AndonCall, str | None]]] = {}
        for call, name in self.session.execute(
                select(AndonCall, User.username).outerjoin(User, User.id == AndonCall.answered_by)
                .where(AndonCall.closed_at.is_(None)).order_by(AndonCall.started_at)):
            calls.setdefault(call.plc_id, []).append((call, name))
        return calls

    def totals(self, start: datetime, end: datetime, plc_id: int | None):
        """Rows of (machine, kind, calls, average seconds to an answer, and to the solution)."""
        def average(moment):
            return func.avg(func.extract("epoch", moment - AndonCall.started_at))
        query = (select(Plc.name, AndonCall.kind, func.count(), average(AndonCall.answered_at),
                        average(AndonCall.closed_at))
                 .join(Plc, Plc.id == AndonCall.plc_id)
                 .where(AndonCall.started_at >= start, AndonCall.started_at < end)
                 .group_by(Plc.name, AndonCall.kind).order_by(func.count().desc(), Plc.name, AndonCall.kind))
        if plc_id is not None:
            query = query.where(AndonCall.plc_id == plc_id)
        return self.session.execute(query).all()

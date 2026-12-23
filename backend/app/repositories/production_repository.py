from datetime import date, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import (MachineStateLog, PlcStatus, ProductionCount, ReasonCode, RejectLog,
                        ShiftSummary)


class ProductionRepository:
    def __init__(self, session: Session):
        self.session = session

    # Recording

    def status(self, plc_id: int) -> PlcStatus | None:
        return self.session.get(PlcStatus, plc_id)

    def add(self, row) -> None:
        self.session.add(row)

    def open_state(self, plc_id: int) -> MachineStateLog | None:
        return self.session.scalar(select(MachineStateLog).where(
            MachineStateLog.plc_id == plc_id, MachineStateLog.ended_at.is_(None)))

    def add_count(self, plc_id: int, minute: datetime, total: int, rejected: int,
                  ideal_sec: float | None) -> None:
        row = insert(ProductionCount).values(plc_id=plc_id, minute=minute, total=total,
                                             rejected=rejected, ideal_sec=ideal_sec)
        self.session.execute(row.on_conflict_do_update(
            index_elements=["plc_id", "minute"],
            set_={"total": ProductionCount.total + row.excluded.total,
                  "rejected": ProductionCount.rejected + row.excluded.rejected,
                  "ideal_sec": ProductionCount.ideal_sec + row.excluded.ideal_sec}))

    def reason_id(self, plc_id: int, kind: str, code: int) -> int:
        """The machine's own reason if it has one, else the shared one.

        An unknown code is added, so the admin only has to rename it.
        """
        query = (select(ReasonCode.id)
                 .where(ReasonCode.kind == kind, ReasonCode.code == code,
                        or_(ReasonCode.plc_id == plc_id, ReasonCode.plc_id.is_(None)))
                 .order_by(ReasonCode.plc_id.is_(None)).limit(1))
        found = self.session.scalar(query)
        if found is None:
            self.session.execute(insert(ReasonCode).values(
                kind=kind, code=code, text=f"{kind.capitalize()} code {code}").on_conflict_do_nothing())
            found = self.session.scalar(query)
        return found

    # Reading

    def statuses(self) -> dict[int, PlcStatus]:
        return {s.plc_id: s for s in self.session.scalars(select(PlcStatus))}

    def states(self, plc_id: int, start: datetime, end: datetime):
        """Rows of (state, started_at, ended_at, reason text, category) that touch a period."""
        return self.session.execute(
            select(MachineStateLog.state, MachineStateLog.started_at, MachineStateLog.ended_at,
                   ReasonCode.text, ReasonCode.category)
            .outerjoin(ReasonCode, ReasonCode.id == MachineStateLog.reason_code_id)
            .where(MachineStateLog.plc_id == plc_id, MachineStateLog.started_at < end,
                   or_(MachineStateLog.ended_at.is_(None), MachineStateLog.ended_at > start))
            .order_by(MachineStateLog.started_at)).all()

    def counts(self, plc_id: int, start: datetime, end: datetime) -> list[ProductionCount]:
        return list(self.session.scalars(select(ProductionCount).where(
            ProductionCount.plc_id == plc_id, ProductionCount.minute >= start,
            ProductionCount.minute < end)))

    def rejects_by_reason(self, plc_id: int, start: datetime, end: datetime) -> dict[str | None, int]:
        rows = self.session.execute(
            select(ReasonCode.text, func.sum(RejectLog.quantity))
            .select_from(RejectLog).outerjoin(ReasonCode, ReasonCode.id == RejectLog.reason_code_id)
            .where(RejectLog.plc_id == plc_id, RejectLog.recorded_at >= start,
                   RejectLog.recorded_at < end)
            .group_by(ReasonCode.text))
        return {text: int(quantity) for text, quantity in rows}

    def reject_times(self, plc_id: int, start: datetime, end: datetime) -> list[tuple[datetime, int]]:
        """Rejects with a log entry, by minute."""
        minute = func.date_trunc("minute", RejectLog.recorded_at)
        return [(at, int(quantity)) for at, quantity in self.session.execute(
            select(minute, func.sum(RejectLog.quantity))
            .where(RejectLog.plc_id == plc_id, RejectLog.recorded_at >= start, RejectLog.recorded_at < end)
            .group_by(minute))]

    def summary_keys(self, since: date) -> set[tuple[int, int, date]]:
        return {tuple(row) for row in self.session.execute(
            select(ShiftSummary.plc_id, ShiftSummary.shift_id, ShiftSummary.shift_date)
            .where(ShiftSummary.shift_date >= since))}

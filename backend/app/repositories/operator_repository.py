from datetime import datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import MachineStateLog, ProductionCount, ReasonCode, RejectLog, ShiftSummary, User

LONG_IDLE = timedelta(minutes=1)  # shorter waits are not worth explaining


class OperatorRepository:
    def __init__(self, session: Session):
        self.session = session

    def breakdowns(self, plc_id: int, start: datetime, end: datetime):
        """Rows of (breakdown, stop or long idle time, reason text), newest first."""
        return self.session.execute(
            select(MachineStateLog, ReasonCode.text)
            .outerjoin(ReasonCode, ReasonCode.id == MachineStateLog.reason_code_id)
            .where(MachineStateLog.plc_id == plc_id, 
                   or_(MachineStateLog.state.in_(("breakdown", "stopped")),
                       and_(MachineStateLog.state == "idle",
                            func.coalesce(MachineStateLog.ended_at, func.now()) - MachineStateLog.started_at >= LONG_IDLE)),
                   MachineStateLog.started_at < end,
                   or_(MachineStateLog.ended_at.is_(None), MachineStateLog.ended_at > start))
            .order_by(MachineStateLog.started_at.desc())).all()

    def reasons(self, plc_id: int, kind: str) -> list[ReasonCode]:
        """Reasons to choose from. A machine's own text replaces the shared one."""
        rows = self.session.scalars(
            select(ReasonCode).where(ReasonCode.kind == kind,
                                     or_(ReasonCode.plc_id == plc_id, ReasonCode.plc_id.is_(None)))
            .order_by(ReasonCode.plc_id.nulls_first()))
        by_code = {r.code: r for r in rows}
        return [by_code[code] for code in sorted(by_code) if by_code[code].is_active]

    def reject_entries(self, plc_id: int, start: datetime, end: datetime):
        """Rows of (entry, reason text, username) entered by operators, newest first."""
        return self.session.execute(
            select(RejectLog, ReasonCode.text, User.username)
            .outerjoin(ReasonCode, ReasonCode.id == RejectLog.reason_code_id)
            .outerjoin(User, User.id == RejectLog.user_id)
            .where(RejectLog.plc_id == plc_id, RejectLog.source == "operator",
                   RejectLog.recorded_at >= start, RejectLog.recorded_at < end)
            .order_by(RejectLog.id.desc())).all()

    def totals(self, plc_id: int, start: datetime, end: datetime) -> tuple[int, int, int]:
        """Parts made, rejects counted by the PLC, and rejects with a log entry."""
        total, rejected = self.session.execute(
            select(func.coalesce(func.sum(ProductionCount.total), 0),
                   func.coalesce(func.sum(ProductionCount.rejected), 0))
            .where(ProductionCount.plc_id == plc_id, ProductionCount.minute >= start,
                   ProductionCount.minute < end)).one()
        logged = self.session.scalar(
            select(func.coalesce(func.sum(RejectLog.quantity), 0))
            .where(RejectLog.plc_id == plc_id, RejectLog.recorded_at >= start,
                   RejectLog.recorded_at < end))
        return int(total), int(rejected), int(logged)

    def summary(self, plc_id: int, shift_id: int, day) -> ShiftSummary | None:
        return self.session.scalar(select(ShiftSummary).where(
            ShiftSummary.plc_id == plc_id, ShiftSummary.shift_id == shift_id,
            ShiftSummary.shift_date == day))

from datetime import date

from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.models import (AppSetting, MachineStateLog, ReasonCode, RejectLog, Shift, ShiftSchedule,
                        ShiftSummary)


class SettingsRepository:
    def __init__(self, session: Session):
        self.session = session

    def value(self, key: str, default):
        found = self.session.get(AppSetting, key)
        return default if found is None else found.value

    def set_value(self, key: str, value) -> None:
        self.session.execute(insert(AppSetting).values(key=key, value=value)
                             .on_conflict_do_update(index_elements=["key"], set_={"value": value}))

    def schedules(self) -> list[ShiftSchedule]:
        return list(self.session.scalars(
            select(ShiftSchedule).order_by(ShiftSchedule.effective_from)
            .options(selectinload(ShiftSchedule.shifts).selectinload(Shift.breaks))))

    def shift_closed_since(self, day: date) -> bool:
        return self.session.scalar(select(exists().where(ShiftSummary.shift_date >= day)))

    def reasons(self) -> list[ReasonCode]:
        return list(self.session.scalars(select(ReasonCode).order_by(
            ReasonCode.kind, ReasonCode.plc_id.nulls_first(), ReasonCode.code)))

    def reason_in_use(self, reason_id: int) -> bool:
        return self.session.scalar(select(func.count()).select_from(select(1).where(
            exists().where(MachineStateLog.reason_code_id == reason_id)
            | exists().where(RejectLog.reason_code_id == reason_id)).subquery())) > 0

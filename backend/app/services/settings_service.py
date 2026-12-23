from datetime import date, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models import ReasonCode, Shift, ShiftBreak, ShiftSchedule
from app.repositories.settings_repository import SettingsRepository
from app.schemas.settings import (OeeSettings, ReasonIn, ReasonUpdate, ScheduleIn, SchedulesOut)

from .andon_service import ANDON_AFTER_MIN, DEFAULT_AFTER_MIN
from .shift_calendar import check_shifts

SHUTDOWN_REDUCES_OEE = "shutdown_reduces_oee"


class SettingsService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = SettingsRepository(session)

    # Calculation

    def oee_settings(self) -> OeeSettings:
        return OeeSettings(shutdown_reduces_oee=self.repository.value(SHUTDOWN_REDUCES_OEE, True),
                           andon_after_min=self.repository.value(ANDON_AFTER_MIN, DEFAULT_AFTER_MIN))

    def save_oee_settings(self, data: OeeSettings) -> None:
        self.repository.set_value(SHUTDOWN_REDUCES_OEE, data.shutdown_reduces_oee)
        self.repository.set_value(ANDON_AFTER_MIN, data.andon_after_min)
        self.session.commit()

    # Shifts

    def schedules(self, today: date) -> SchedulesOut:
        everything = self.repository.schedules()
        started = [s for s in everything if s.effective_from <= today]
        return SchedulesOut.model_validate({
            "current": started[-1] if started else None,
            "upcoming": [s for s in everything if s.effective_from > today],
            "earliest": self._earliest(today)}, from_attributes=True)

    def _earliest(self, today: date) -> date:
        """Finished shifts keep their times, so a day with one cannot change."""
        return today + timedelta(days=1) if self.repository.shift_closed_since(today) else today

    def save_schedule(self, data: ScheduleIn, today: date) -> None:
        try:
            check_shifts(data.shifts)
        except ValueError as err:
            raise AppError(str(err)) from None
        earliest = self._earliest(today)
        if data.effective_from < earliest:
            raise Conflict("A shift has already finished today, so new times can start tomorrow."
                           if earliest > today else "New shift times cannot start in the past.")
        for schedule in self.repository.schedules():
            if schedule.effective_from == data.effective_from:
                self.session.delete(schedule)
                self.session.flush()
        self.session.add(ShiftSchedule(effective_from=data.effective_from, shifts=[
            Shift(**s.model_dump(exclude={"breaks"}), breaks=[ShiftBreak(**b.model_dump()) for b in s.breaks])
            for s in data.shifts]))
        self.session.commit()

    def delete_schedule(self, schedule_id: int, today: date) -> None:
        schedule = self.session.get(ShiftSchedule, schedule_id)
        if schedule is None:
            raise NotFound("This change no longer exists.")
        if schedule.effective_from <= today:
            raise Conflict("These shift times are already in use.")
        self.session.delete(schedule)
        self.session.commit()

    # Reasons

    def add_reason(self, data: ReasonIn) -> ReasonCode:
        reason = ReasonCode(**data.model_dump())
        self.session.add(reason)
        try:
            self.session.commit()
        except IntegrityError as err:
            self.session.rollback()
            if "fk_reason_codes" in str(err.orig):
                raise NotFound("This machine no longer exists.") from None
            raise Conflict("This code is already in the list.") from None
        return reason

    def _reason(self, reason_id: int) -> ReasonCode:
        reason = self.session.get(ReasonCode, reason_id)
        if reason is None:
            raise NotFound("This reason no longer exists.")
        return reason

    def update_reason(self, reason_id: int, data: ReasonUpdate) -> ReasonCode:
        reason = self._reason(reason_id)
        reason.text, reason.is_active, reason.category = data.text, data.is_active, data.category
        self.session.commit()
        return reason

    def delete_reason(self, reason_id: int) -> None:
        reason = self._reason(reason_id)
        if self.repository.reason_in_use(reason_id):
            raise Conflict("This reason is used in recorded data. Hide it instead.")
        self.session.delete(reason)
        self.session.commit()

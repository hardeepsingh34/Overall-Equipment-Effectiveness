"""Parts, the production plan, and which part a line is running."""

from datetime import date, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models import Part, PartRun, ProductionPlan, User
from app.repositories.planning_repository import PlanningRepository
from app.repositories.plc_repository import PlcRepository
from app.repositories.settings_repository import SettingsRepository
from app.schemas.planning import PartIn, PlanIn, PlanOut, PlanRow, PlanShift

from .shift_calendar import runs_on


class PlanningService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = PlanningRepository(session)

    # Parts

    def _part(self, part_id: int) -> Part:
        part = self.session.get(Part, part_id)
        if part is None:
            raise NotFound("This part no longer exists.")
        return part

    def save_part(self, data: PartIn, part_id: int | None = None) -> Part:
        part = Part() if part_id is None else self._part(part_id)
        if part_id is not None and part.plc_id != data.plc_id and self.repository.part_in_use(part_id):
            raise Conflict("This part is already used, so its line cannot be changed.")
        for name, value in data.model_dump().items():
            setattr(part, name, value)
        self.session.add(part)
        try:
            self.session.commit()
        except IntegrityError as err:
            self.session.rollback()
            if "fk_parts" in str(err.orig):
                raise NotFound("This line no longer exists.") from None
            raise Conflict("This part number is already in the list.") from None
        return part

    def delete_part(self, part_id: int) -> None:
        part = self._part(part_id)
        if self.repository.part_in_use(part_id):
            raise Conflict("This part is used in a plan or in recorded data. Hide it instead.")
        self.session.delete(part)
        self.session.commit()

    # Plan

    def plan(self, day: date) -> PlanOut:
        runs = sorted(runs_on(SettingsRepository(self.session).schedules(), day), key=lambda r: r.start)
        return PlanOut(day=day, rows=[PlanRow.model_validate(p) for p in self.repository.plan(day)], shifts=[
            PlanShift(name=r.name, start=r.start_time, end=r.end.astimezone().time()) for r in runs])

    def last_plan(self, before: date) -> PlanOut:
        day = self.repository.last_planned_day(before)
        if day is None:
            raise NotFound("There is no earlier plan to copy.")
        return self.plan(day)

    def save_plan(self, day: date, data: PlanIn) -> None:
        if len({(r.plc_id, r.shift_start) for r in data.rows}) != len(data.rows):
            raise AppError("A line can only have one plan for each shift.")
        starts = {s.start for s in self.plan(day).shifts}
        lines = {p.id for p in PlcRepository(self.session).all()}
        parts = {p.id: p for p in self.repository.parts()}
        for row in data.rows:
            if row.shift_start not in starts:
                raise Conflict("The shift times have changed. Reload the page and enter the plan again.")
            if row.plc_id not in lines:
                raise NotFound("This line no longer exists.")
            if row.part_id is not None and (
                    row.part_id not in parts or parts[row.part_id].plc_id not in (None, row.plc_id)):
                raise AppError("A chosen part cannot be made on that line.")
        self.repository.replace_plan(day, [ProductionPlan(plan_date=day, **r.model_dump()) for r in data.rows])
        self.session.commit()

    # Running part

    def set_running_part(self, plc_id: int, part_id: int | None, user: User, now: datetime) -> None:
        if PlcRepository(self.session).get(plc_id) is None:
            raise NotFound("This machine no longer exists.")
        if part_id is not None and part_id not in {p.id for p in self.repository.parts_for(plc_id)}:
            raise AppError("This part is not available. Choose another one.")
        current = self.repository.open_run(plc_id)
        if (current.part_id if current else None) == part_id:
            return
        try:
            if current:
                now = max(now, current.started_at)  # the PC clock may have been set back
                current.ended_at = now
                self.session.flush()  # only one part may be running at a time
            if part_id is not None:
                self.session.add(PartRun(plc_id=plc_id, part_id=part_id, user_id=user.id, started_at=now))
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise Conflict("Someone else has just changed the part. Try again.") from None

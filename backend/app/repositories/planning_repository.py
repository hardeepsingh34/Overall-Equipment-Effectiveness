from datetime import date, time

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.models import Part, PartRun, ProductionPlan


class PlanningRepository:
    def __init__(self, session: Session):
        self.session = session

    def parts(self) -> list[Part]:
        return list(self.session.scalars(select(Part).order_by(Part.number, Part.plc_id.nulls_first())))

    def parts_for(self, plc_id: int) -> list[Part]:
        """Active parts a line can make."""
        return list(self.session.scalars(
            select(Part).where(Part.is_active, or_(Part.plc_id == plc_id, Part.plc_id.is_(None)))
            .order_by(Part.number, Part.plc_id.nulls_first())))

    def part_in_use(self, part_id: int) -> bool:
        return bool(self.session.scalar(select(
            select(PartRun.id).where(PartRun.part_id == part_id).exists()
            | select(ProductionPlan.id).where(ProductionPlan.part_id == part_id).exists())))

    def open_run(self, plc_id: int) -> PartRun | None:
        return self.session.scalar(select(PartRun).where(PartRun.plc_id == plc_id, PartRun.ended_at.is_(None)))

    def running_part(self, plc_id: int) -> Part | None:
        return self.session.scalar(select(Part).join(PartRun, PartRun.part_id == Part.id)
                                   .where(PartRun.plc_id == plc_id, PartRun.ended_at.is_(None)))

    def plan(self, day: date) -> list[ProductionPlan]:
        return list(self.session.scalars(select(ProductionPlan).where(ProductionPlan.plan_date == day)))

    def plan_for(self, plc_id: int, day: date, shift_start: time) -> ProductionPlan | None:
        return self.session.scalar(select(ProductionPlan).where(
            ProductionPlan.plc_id == plc_id, ProductionPlan.plan_date == day,
            ProductionPlan.shift_start == shift_start))

    def last_planned_day(self, before: date) -> date | None:
        return self.session.scalar(select(func.max(ProductionPlan.plan_date))
                                   .where(ProductionPlan.plan_date < before))

    def replace_plan(self, day: date, rows: list[ProductionPlan]) -> None:
        self.session.execute(delete(ProductionPlan).where(ProductionPlan.plan_date == day))
        self.session.add_all(rows)

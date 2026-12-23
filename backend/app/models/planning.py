"""What each line should make: the parts, the plan, and the part running now."""

from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Part(Base):
    """A product. plc_id is empty for a part any line can make."""
    __tablename__ = "parts"
    __table_args__ = (
        CheckConstraint("ideal_cycle_sec > 0", name="ideal_cycle_positive"),
        Index("uq_parts_machine", "plc_id", "number", unique=True, postgresql_where=text("plc_id IS NOT NULL")),
        Index("uq_parts_shared", "number", unique=True, postgresql_where=text("plc_id IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plc_id: Mapped[int | None] = mapped_column(ForeignKey("plcs.id", ondelete="CASCADE"))
    number: Mapped[str] = mapped_column(String(60))
    ideal_cycle_sec: Mapped[float]
    is_active: Mapped[bool] = mapped_column(server_default="true")


class PartRun(Base):
    """A period a line ran one part. ended_at is empty while current."""
    __tablename__ = "part_runs"
    __table_args__ = (
        CheckConstraint("ended_at >= started_at", name="time_order"),
        Index("ix_part_runs_plc_started", "plc_id", "started_at"),
        Index("uq_part_runs_open", "plc_id", unique=True, postgresql_where=text("ended_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id"))
    part_id: Mapped[int] = mapped_column(ForeignKey("parts.id"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]


class ProductionPlan(Base):
    """Good parts to make on one line in one shift.

    The shift is known by its start time, because saving new shift times replaces the shifts.
    """
    __tablename__ = "production_plans"
    __table_args__ = (
        UniqueConstraint("plc_id", "plan_date", "shift_start"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id", ondelete="CASCADE"))
    plan_date: Mapped[date]
    shift_start: Mapped[time]
    quantity: Mapped[int]
    part_id: Mapped[int | None] = mapped_column(ForeignKey("parts.id"))

from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class ShiftSchedule(Base):
    """A set of shifts used from a date onwards.

    Changing shifts adds a schedule with a later date, so old reports keep the
    shifts they were made with.
    """
    __tablename__ = "shift_schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    effective_from: Mapped[date] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    shifts: Mapped[list["Shift"]] = relationship(cascade="all, delete-orphan",
                                                 order_by="Shift.start_time")


class Shift(Base):
    __tablename__ = "shifts"
    # An end before the start means the shift runs past midnight.
    __table_args__ = (CheckConstraint("start_time <> end_time", name="has_length"),
                      CheckConstraint("working_days BETWEEN 0 AND 127", name="working_days"))

    id: Mapped[int] = mapped_column(primary_key=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("shift_schedules.id", ondelete="CASCADE"),
                                             index=True)
    name: Mapped[str] = mapped_column(String(50))
    start_time: Mapped[time]
    end_time: Mapped[time]
    # One bit per day the shift starts on: Monday = 1, Tuesday = 2 ... Sunday = 64.
    working_days: Mapped[int] = mapped_column(server_default="63")
    breaks: Mapped[list["ShiftBreak"]] = relationship(cascade="all, delete-orphan",
                                                      order_by="ShiftBreak.start_time")


class ShiftBreak(Base):
    __tablename__ = "shift_breaks"
    __table_args__ = (CheckConstraint("start_time <> end_time", name="has_length"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(50))
    start_time: Mapped[time]
    end_time: Mapped[time]

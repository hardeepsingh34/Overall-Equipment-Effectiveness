from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, one_of

# "no_data" covers times when the PLC could not be read or this PC was off.
# "stopped" is a line that only sends a count and has made no parts for a while.
MACHINE_STATES = ("running", "idle", "stopped", "breakdown", "shutdown", "no_data")


class MachineStateLog(Base):
    """A period a machine spent in one state. ended_at is empty while current."""
    __tablename__ = "machine_state_logs"
    __table_args__ = (
        CheckConstraint(one_of("state", MACHINE_STATES), name="state"),
        CheckConstraint("ended_at >= started_at", name="time_order"),
        Index("ix_machine_state_logs_plc_started", "plc_id", "started_at"),
        Index("uq_machine_state_logs_open", "plc_id", unique=True,
              postgresql_where=text("ended_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id"))
    state: Mapped[str] = mapped_column(String(10))
    # Set when an operator chose the reason, empty when the PLC sent it.
    reason_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason_code_id: Mapped[int | None] = mapped_column(ForeignKey("reason_codes.id"))
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]


class ProductionCount(Base):
    """Parts made in one minute. Differences are stored, so PLC counter resets are safe."""
    __tablename__ = "production_counts"
    __table_args__ = (CheckConstraint("total >= 0 AND rejected >= 0", name="not_negative"),)

    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id"), primary_key=True)
    minute: Mapped[datetime] = mapped_column(primary_key=True)
    total: Mapped[int]
    rejected: Mapped[int]
    # Ideal cycle time x parts. Empty if the ideal cycle time was not known.
    ideal_sec: Mapped[float | None]


class RejectLog(Base):
    """Rejected parts by reason. reason_code_id is empty until one is known."""
    __tablename__ = "reject_logs"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint(one_of("source", ("plc", "operator")), name="source"),
        Index("ix_reject_logs_plc_recorded", "plc_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id"))
    recorded_at: Mapped[datetime]
    reason_code_id: Mapped[int | None] = mapped_column(ForeignKey("reason_codes.id"))
    quantity: Mapped[int]
    source: Mapped[str] = mapped_column(String(10))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


class ShiftSummary(Base):
    """Totals for a finished shift. Ratios are calculated from these when needed."""
    __tablename__ = "shift_summaries"
    __table_args__ = (UniqueConstraint("plc_id", "shift_id", "shift_date"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    shift_date: Mapped[date]
    # Time OEE was measured against: shift less breaks, missing data and,
    # depending on the setting that day, shutdowns.
    planned_sec: Mapped[float]
    run_sec: Mapped[float]
    stopped_sec: Mapped[float] = mapped_column(server_default="0")
    breakdown_sec: Mapped[float]
    shutdown_sec: Mapped[float]
    no_data_sec: Mapped[float]
    # Ideal cycle time x parts, so a cycle time change mid-shift stays correct.
    ideal_sec: Mapped[float | None]
    total: Mapped[int]
    rejected: Mapped[int]


class PlcStatus(Base):
    """The collector's latest reading of each PLC."""
    __tablename__ = "plc_status"

    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id", ondelete="CASCADE"), primary_key=True)
    updated_at: Mapped[datetime]  # last attempt
    last_seen_at: Mapped[datetime | None]  # last good reading
    last_part_at: Mapped[datetime | None]  # only for lines that send no status
    error: Mapped[str | None] = mapped_column(String(300))
    # Counters are compared with the next reading. They only apply to the same addresses.
    source_key: Mapped[str | None] = mapped_column(String(64))
    counters: Mapped[dict | None] = mapped_column(JSONB)
    ideal_cycle_sec: Mapped[float | None]
    # Extra values shown on screens: "address|type" -> value, or null if it cannot be read.
    extras: Mapped[dict | None] = mapped_column(JSONB)

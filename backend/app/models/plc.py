from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, one_of

REASON_SOURCES = ("plc", "operator")
REASON_KINDS = ("breakdown", "reject")
LOSS_CATEGORIES = ("machine", "material", "method", "manpower")
DATA_TYPES = ("BOOL", "BYTE", "INT", "WORD", "DINT", "DWORD", "REAL")


class Plc(Base):
    """One PLC, HMI or gateway, and the machine it belongs to."""
    __tablename__ = "plcs"
    __table_args__ = (
        UniqueConstraint("ip_address", "port", "unit_id"),
        CheckConstraint(one_of("protocol", ("s7", "modbus")), name="protocol"),
        CheckConstraint("ideal_cycle_sec > 0", name="ideal_cycle_positive"),
        CheckConstraint("stop_after_sec > 0", name="stop_after_positive"),
        CheckConstraint(one_of("breakdown_reason_source", REASON_SOURCES), name="breakdown_source"),
        CheckConstraint(one_of("reject_reason_source", REASON_SOURCES), name="reject_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    ip_address: Mapped[str] = mapped_column(INET)
    port: Mapped[int] = mapped_column(server_default="102")
    protocol: Mapped[str] = mapped_column(String(10), server_default="s7")
    rack: Mapped[int] = mapped_column(server_default="0")
    slot: Mapped[int] = mapped_column(server_default="1")
    unit_id: Mapped[int] = mapped_column(server_default="1")  # Modbus
    low_word_first: Mapped[bool] = mapped_column(server_default="false")  # Modbus
    enabled: Mapped[bool] = mapped_column(server_default="true")
    display_order: Mapped[int] = mapped_column(server_default="0")
    # Used when the PLC does not send its own ideal cycle time.
    ideal_cycle_sec: Mapped[float | None]
    # A line that only sends a count is "stopped" after this long without a part.
    stop_after_sec: Mapped[int] = mapped_column(server_default="60")
    breakdown_reason_source: Mapped[str] = mapped_column(String(10), server_default="plc")
    reject_reason_source: Mapped[str] = mapped_column(String(10), server_default="plc")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TagMapping(Base):
    """Where one OEE field is stored in a PLC."""
    __tablename__ = "tag_mappings"
    __table_args__ = (
        UniqueConstraint("plc_id", "field"),
        CheckConstraint(one_of("data_type", DATA_TYPES), name="data_type"),
        CheckConstraint("db_number > 0 AND byte_offset >= 0", name="address"),
        CheckConstraint("bit_offset BETWEEN 0 AND 7", name="bit_offset"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id", ondelete="CASCADE"))
    field: Mapped[str] = mapped_column(String(40))
    db_number: Mapped[int]  # for Modbus, the function code: see app/plc/modbus.py
    byte_offset: Mapped[int]
    bit_offset: Mapped[int] = mapped_column(server_default="0")
    data_type: Mapped[str] = mapped_column(String(10))
    scale: Mapped[float] = mapped_column(server_default="1")


class ReasonCode(Base):
    """Text for a breakdown or reject code. plc_id is empty for all machines."""
    __tablename__ = "reason_codes"
    __table_args__ = (
        CheckConstraint(one_of("kind", REASON_KINDS), name="kind"),
        CheckConstraint("code > 0", name="code_positive"),
        CheckConstraint(one_of("category", LOSS_CATEGORIES), name="category"),
        Index("uq_reason_codes_machine", "plc_id", "kind", "code", unique=True,
              postgresql_where=text("plc_id IS NOT NULL")),
        Index("uq_reason_codes_shared", "kind", "code", unique=True,
              postgresql_where=text("plc_id IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plc_id: Mapped[int | None] = mapped_column(ForeignKey("plcs.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))
    code: Mapped[int]
    text: Mapped[str] = mapped_column(String(120))
    category: Mapped[str | None] = mapped_column(String(10))  # 4M, for reasons that stop a machine
    is_active: Mapped[bool] = mapped_column(server_default="true")

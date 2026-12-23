from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, one_of

CALL_KINDS = ("maintenance", "material", "quality", "supervisor")


class AndonCall(Base):
    """A line asking for help. closed_at is empty until it is solved."""
    __tablename__ = "andon_calls"
    __table_args__ = (
        CheckConstraint(one_of("kind", CALL_KINDS), name="kind"),
        Index("ix_andon_calls_started", "started_at"),
        Index("uq_andon_calls_open", "plc_id", "kind", unique=True, postgresql_where=text("closed_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plc_id: Mapped[int] = mapped_column(ForeignKey("plcs.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))
    started_at: Mapped[datetime]
    started_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    answered_at: Mapped[datetime | None]
    answered_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    closed_at: Mapped[datetime | None]
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

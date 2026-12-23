from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, LargeBinary, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, one_of


class Dashboard(Base):
    """One LED screen, showing either one machine or an overview of all of them."""
    __tablename__ = "dashboards"
    __table_args__ = (CheckConstraint(one_of("kind", ("machine", "overview")), name="kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)  # used in /display/<slug>
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10), server_default="machine")
    plc_id: Mapped[int | None] = mapped_column(ForeignKey("plcs.id", ondelete="SET NULL"))


class DashboardVersion(Base):
    """A saved layout. Publishing archives the previous one so it can be restored."""
    __tablename__ = "dashboard_versions"
    __table_args__ = (
        UniqueConstraint("dashboard_id", "version"),
        CheckConstraint(one_of("status", ("draft", "published", "archived")), name="status"),
        Index("uq_dashboard_versions_draft", "dashboard_id", unique=True,
              postgresql_where=text("status = 'draft'")),
        Index("uq_dashboard_versions_published", "dashboard_id", unique=True,
              postgresql_where=text("status = 'published'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dashboard_id: Mapped[int] = mapped_column(ForeignKey("dashboards.id", ondelete="CASCADE"))
    version: Mapped[int]
    status: Mapped[str] = mapped_column(String(10))
    # Position, size, colours and data source of every component.
    layout: Mapped[dict] = mapped_column(JSONB)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class DashboardImage(Base):
    """A logo or picture used on the screens."""
    __tablename__ = "dashboard_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    content_type: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

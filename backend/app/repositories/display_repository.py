from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dashboard, DashboardImage, DashboardVersion, User


class DisplayRepository:
    def __init__(self, session: Session):
        self.session = session

    def all(self) -> list[Dashboard]:
        return list(self.session.scalars(select(Dashboard).order_by(Dashboard.kind, Dashboard.id)))

    def by_slug(self, slug: str) -> Dashboard | None:
        return self.session.scalar(select(Dashboard).where(Dashboard.slug == slug))

    def published_layouts(self) -> dict[int, dict]:
        return dict(self.session.execute(
            select(DashboardVersion.dashboard_id, DashboardVersion.layout)
            .where(DashboardVersion.status == "published")).all())

    # Editing

    def lock(self, slug: str) -> Dashboard | None:
        """The screen, held until the end of the transaction so two admins cannot save at once."""
        return self.session.scalar(select(Dashboard).where(Dashboard.slug == slug).with_for_update())

    def versions(self, dashboard_id: int):
        """Rows of (version, username), newest first."""
        return self.session.execute(
            select(DashboardVersion, User.username)
            .outerjoin(User, User.id == DashboardVersion.created_by)
            .where(DashboardVersion.dashboard_id == dashboard_id)
            .order_by(DashboardVersion.version.desc())).all()

    def layouts_in_use(self) -> list[tuple[int | None, dict]]:
        """(the screen's PLC, layout) for every published layout and draft."""
        return [tuple(row) for row in self.session.execute(
            select(Dashboard.plc_id, DashboardVersion.layout)
            .join(DashboardVersion, DashboardVersion.dashboard_id == Dashboard.id)
            .where(DashboardVersion.status.in_(("published", "draft"))))]

    def all_layouts(self) -> list[dict]:
        return list(self.session.scalars(select(DashboardVersion.layout)))

    def images(self) -> list[DashboardImage]:
        return list(self.session.scalars(select(DashboardImage).order_by(DashboardImage.name)))

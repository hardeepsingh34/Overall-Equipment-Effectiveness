import hashlib
import json

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFound
from app.models import Dashboard
from app.plc.scanner import local_addresses
from app.repositories.display_repository import DisplayRepository
from app.repositories.plc_repository import PlcRepository
from app.schemas.display import DisplayList, DisplayOut, DisplayUpdate, DisplayWithLayout

from .default_layouts import machine_layout, overview_layout


def default_layout(display: Dashboard, plc_ids: list[int]) -> dict:
    return machine_layout() if display.kind == "machine" else overview_layout(plc_ids)


class DisplayService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = DisplayRepository(session)

    def list(self) -> DisplayList:
        settings = get_settings()
        return DisplayList(
            displays=[DisplayOut(slug=d.slug, name=d.name, kind=d.kind, plc_id=d.plc_id)
                      for d in self.repository.all()],
            addresses=local_addresses(), port=settings.port,
            open_to_network=settings.host not in ("127.0.0.1", "localhost"))

    def with_layouts(self) -> list[DisplayWithLayout]:
        """Every screen with its published layout, or the default one."""
        published = self.repository.published_layouts()
        plc_ids = [p.id for p in PlcRepository(self.session).all() if p.enabled]
        result = []
        for d in self.repository.all():
            layout = published.get(d.id) or default_layout(d, plc_ids)
            content = json.dumps([layout, d.name, d.plc_id], sort_keys=True).encode()
            result.append(DisplayWithLayout(
                slug=d.slug, name=d.name, kind=d.kind, plc_id=d.plc_id, layout=layout,
                version=hashlib.sha256(content).hexdigest()[:16]))
        return result

    def get(self, slug: str) -> DisplayWithLayout:
        for display in self.with_layouts():
            if display.slug == slug:
                return display
        raise NotFound("This screen does not exist.")

    def update(self, slug: str, data: DisplayUpdate) -> None:
        display = self.repository.by_slug(slug)
        if display is None:
            raise NotFound("This screen does not exist.")
        if display.kind == "overview" and data.plc_id is not None:
            raise AppError("This screen shows all machines.")
        display.name, display.plc_id = data.name, data.plc_id
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise NotFound("This machine no longer exists.") from None

    def give_screen_to(self, plc_id: int) -> None:
        """Assign a new PLC to the first machine screen that has none."""
        free: Dashboard | None = next(
            (d for d in self.repository.all() if d.kind == "machine" and d.plc_id is None), None)
        if free:
            free.plc_id = plc_id
            self.session.commit()

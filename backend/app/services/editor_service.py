"""Editing screens: a draft is changed freely and only reaches the LED when published."""

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.models import Dashboard, DashboardVersion, User
from app.repositories.display_repository import DisplayRepository
from app.repositories.plc_repository import PlcRepository
from app.schemas.display import EditorOut, VersionOut
from app.schemas.layout import Layout

from .display_service import default_layout

KEEP_ARCHIVED = 20


def _mark(version: DashboardVersion | None) -> str:
    """Changes whenever the saved layout does."""
    if version is None:
        return "default"
    content = json.dumps(version.layout, sort_keys=True).encode()
    return f"{version.version}-{hashlib.sha256(content).hexdigest()[:16]}"


class EditorService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = DisplayRepository(session)

    def _locked(self, slug: str) -> tuple[Dashboard, list[DashboardVersion]]:
        display = self.repository.lock(slug)
        if display is None:
            raise NotFound("This screen does not exist.")
        return display, [v for v, _ in self.repository.versions(display.id)]

    @staticmethod
    def _with(versions: list[DashboardVersion], status: str) -> DashboardVersion | None:
        return next((v for v in versions if v.status == status), None)

    def _check(self, versions: list[DashboardVersion], base: str) -> None:
        if base != _mark(self._with(versions, "draft") or self._with(versions, "published")):
            raise Conflict("This screen was changed in another window. Reload the page to see the latest version.")

    def open(self, slug: str) -> EditorOut:
        display = self.repository.by_slug(slug)
        if display is None:
            raise NotFound("This screen does not exist.")
        rows = self.repository.versions(display.id)
        versions = [v for v, _ in rows]
        draft = self._with(versions, "draft")
        current = draft or self._with(versions, "published")
        default = default_layout(display, [p.id for p in PlcRepository(self.session).all() if p.enabled])
        return EditorOut(
            slug=display.slug, name=display.name, kind=display.kind, plc_id=display.plc_id,
            layout=current.layout if current else default, default_layout=default,
            has_draft=draft is not None, base=_mark(current),
            versions=[VersionOut(version=v.version, status=v.status, created_at=v.created_at, created_by=name)
                      for v, name in rows if v.status != "draft"])

    def layout_of(self, slug: str, number: int) -> dict:
        display = self.repository.by_slug(slug)
        for version, _ in self.repository.versions(display.id) if display else []:
            if version.version == number:
                return version.layout
        raise NotFound("This version no longer exists.")

    def save_draft(self, slug: str, layout: Layout, base: str, user: User) -> EditorOut:
        display, versions = self._locked(slug)
        self._check(versions, base)
        draft = self._with(versions, "draft")
        if draft is None:
            draft = DashboardVersion(dashboard_id=display.id, status="draft",
                                     version=max((v.version for v in versions), default=0) + 1)
            self.session.add(draft)
        draft.layout, draft.created_by = layout.as_json(), user.id
        self.session.commit()
        return self.open(slug)

    def discard_draft(self, slug: str) -> EditorOut:
        _, versions = self._locked(slug)
        if draft := self._with(versions, "draft"):
            self.session.delete(draft)
        self.session.commit()
        return self.open(slug)

    def publish(self, slug: str, base: str, user: User) -> EditorOut:
        _, versions = self._locked(slug)
        self._check(versions, base)
        draft = self._with(versions, "draft")
        if draft is None:
            raise Conflict("There are no changes to publish.")
        if published := self._with(versions, "published"):
            published.status = "archived"
            self.session.flush()  # only one version may be published at a time
        draft.status, draft.created_by, draft.created_at = "published", user.id, datetime.now(UTC)
        for old in [v for v in versions if v.status == "archived"][KEEP_ARCHIVED:]:
            self.session.delete(old)
        self.session.commit()
        return self.open(slug)

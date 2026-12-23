from fastapi import APIRouter

from app.schemas.display import (DisplayList, DisplayUpdate, DisplayWithLayout, DraftIn, EditorOut,
                                 PublishIn)
from app.services.display_service import DisplayService
from app.services.editor_service import EditorService

from .dependencies import AdminUser, SessionDep

router = APIRouter(prefix="/api/displays", tags=["displays"])


@router.get("", response_model=DisplayList)
def list_displays(_: AdminUser, session: SessionDep):
    return DisplayService(session).list()


@router.get("/{slug}", response_model=DisplayWithLayout)
def get_display(slug: str, session: SessionDep):
    """Open to everyone on the network, because an LED screen cannot log in."""
    return DisplayService(session).get(slug)


@router.put("/{slug}", status_code=204)
def update_display(slug: str, body: DisplayUpdate, _: AdminUser, session: SessionDep):
    DisplayService(session).update(slug, body)


@router.get("/{slug}/editor", response_model=EditorOut)
def open_editor(slug: str, _: AdminUser, session: SessionDep):
    return EditorService(session).open(slug)


@router.get("/{slug}/versions/{number}")
def get_version(slug: str, number: int, _: AdminUser, session: SessionDep) -> dict:
    return EditorService(session).layout_of(slug, number)


@router.put("/{slug}/draft", response_model=EditorOut)
def save_draft(slug: str, body: DraftIn, admin: AdminUser, session: SessionDep):
    return EditorService(session).save_draft(slug, body.layout, body.base, admin)


@router.delete("/{slug}/draft", response_model=EditorOut)
def discard_draft(slug: str, _: AdminUser, session: SessionDep):
    return EditorService(session).discard_draft(slug)


@router.post("/{slug}/publish", response_model=EditorOut)
def publish(slug: str, body: PublishIn, admin: AdminUser, session: SessionDep):
    return EditorService(session).publish(slug, body.base, admin)

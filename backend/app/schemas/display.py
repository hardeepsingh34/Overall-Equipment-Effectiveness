from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, StringConstraints

from .layout import Layout
from .oee import LiveOut


class DisplayUpdate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    plc_id: int | None


class DisplayOut(BaseModel):
    slug: str
    name: str
    kind: str
    plc_id: int | None


class DisplayWithLayout(DisplayOut):
    version: str
    layout: dict[str, Any]


class DisplayList(BaseModel):
    displays: list[DisplayOut]
    addresses: list[str]  # this PC's network addresses
    port: int
    open_to_network: bool


class LiveMessage(LiveOut):
    """Sent to every screen once a second."""
    local_time: datetime  # plant time, because screens often have the wrong clock
    versions: dict[str, str]  # a screen loads its layout again when this changes
    build: str  # a screen reloads itself when the website is updated


class VersionOut(BaseModel):
    version: int
    status: str
    created_at: datetime
    created_by: str | None


class EditorOut(DisplayOut):
    layout: dict[str, Any]
    default_layout: dict[str, Any]
    has_draft: bool
    base: str  # identifies the saved layout this editor started from
    versions: list[VersionOut]


class DraftIn(BaseModel):
    layout: Layout
    base: str


class PublishIn(BaseModel):
    base: str


class ImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str

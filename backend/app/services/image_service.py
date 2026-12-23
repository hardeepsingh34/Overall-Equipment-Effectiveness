from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models import DashboardImage
from app.repositories.display_repository import DisplayRepository

MAX_BYTES = 2_000_000
# Recognised by their first bytes. SVG is left out because it can contain scripts.
KINDS = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg",
         b"GIF87a": "image/gif", b"GIF89a": "image/gif"}


class ImageService:
    def __init__(self, session: Session):
        self.session = session
        self.repository = DisplayRepository(session)

    def add(self, name: str, data: bytes) -> DashboardImage:
        if len(data) > MAX_BYTES:
            raise AppError("The picture is larger than 2 MB.")
        kind = next((k for start, k in KINDS.items() if data.startswith(start)), None)
        if kind is None:
            raise AppError("Use a PNG, JPEG or GIF picture.")
        image = DashboardImage(name=name.strip()[:100] or "Picture", content_type=kind, data=data)
        self.session.add(image)
        self.session.commit()
        return image

    def get(self, image_id: int) -> DashboardImage:
        image = self.session.get(DashboardImage, image_id)
        if image is None:
            raise NotFound("This picture no longer exists.")
        return image

    def delete(self, image_id: int) -> None:
        image = self.get(image_id)
        if any(c["props"].get("image") == image_id
               for layout in self.repository.all_layouts() for c in layout["components"]):
            raise Conflict("This picture is used on a screen, or in an earlier version of one.")
        self.session.delete(image)
        self.session.commit()

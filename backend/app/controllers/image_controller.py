from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.core.errors import AppError
from app.schemas.display import ImageOut
from app.services.image_service import MAX_BYTES, ImageService

from .dependencies import AdminUser, SessionDep

router = APIRouter(prefix="/api/images", tags=["images"])


@router.get("", response_model=list[ImageOut])
def list_images(_: AdminUser, session: SessionDep):
    return ImageService(session).repository.images()


@router.post("", response_model=ImageOut, status_code=201)
async def add_image(request: Request, _: AdminUser, session: SessionDep,
                    name: Annotated[str, Query(max_length=200)] = ""):
    """The request body is the picture itself."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BYTES:
            raise AppError("The picture is larger than 2 MB.")
    return await run_in_threadpool(ImageService(session).add, name, bytes(data))


@router.get("/{image_id}")
def get_image(image_id: int, session: SessionDep):
    """Open to everyone on the network, because an LED screen cannot log in."""
    image = ImageService(session).get(image_id)
    return Response(image.data, media_type=image.content_type, headers={
        "Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"})


@router.delete("/{image_id}", status_code=204)
def delete_image(image_id: int, _: AdminUser, session: SessionDep):
    ImageService(session).delete(image_id)

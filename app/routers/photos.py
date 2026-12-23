import uuid

from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import HERO_SLIDES, IMAGES, MAX_IMAGE_BYTES
from app.photos import image_type, save_photo
from app.schemas import PhotoIn
from app.security import require_admin

router = APIRouter(prefix="/api", tags=["Photos"], dependencies=[Depends(require_admin)])


@router.post("/images")
async def upload_image(request: Request):
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Photo is too large (maximum 8 MB)")
    kind = image_type(bytes(data))
    if kind is None:
        raise HTTPException(400, "Please choose a JPG, PNG or WEBP photo")
    name = f"{uuid.uuid4().hex}.{kind}"
    (IMAGES / name).write_bytes(data)
    return {"image": name}


@router.put("/hero/{index}")
def set_hero(index: int, body: PhotoIn):
    if not 0 <= index < HERO_SLIDES:
        raise HTTPException(404, "Slide not found")
    save_photo("hero", str(index), body.image)
    return {"ok": True}


@router.put("/categories/{name}")
def set_category(name: str, body: PhotoIn):
    save_photo("category", name, body.image)
    return {"ok": True}

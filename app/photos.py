"""Checking, saving and removing photo files."""
from pathlib import Path

from fastapi import HTTPException

from app.config import IMAGES
from app.database import database


def image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def check_image(name: str | None) -> None:
    if name is None:
        return
    if Path(name).name != name or not (IMAGES / name).is_file():
        raise HTTPException(400, "Photo not found. Please upload it again")


def delete_if_unused(name: str | None) -> None:
    if not name:
        return
    with database() as db:
        used = db.execute(
            "SELECT 1 FROM products WHERE image = ? UNION SELECT 1 FROM photos WHERE image = ?",
            (name, name),
        ).fetchone()
    if not used:
        (IMAGES / name).unlink(missing_ok=True)


def save_photo(kind: str, key: str, image: str) -> None:
    check_image(image)
    with database() as db:
        old = db.execute(
            "SELECT image FROM photos WHERE kind = ? AND key = ?", (kind, key)
        ).fetchone()
        db.execute("INSERT OR REPLACE INTO photos VALUES (?, ?, ?)", (kind, key, image))
    delete_if_unused(old["image"] if old else None)

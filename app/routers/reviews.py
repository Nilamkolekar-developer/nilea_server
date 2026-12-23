from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.schemas import ReviewIn
from app.security import require_admin

router = APIRouter(prefix="/api/reviews", tags=["Reviews"])
admin_only = [Depends(require_admin)]

# Stops someone from filling the database with unapproved reviews.
MAX_WAITING = 200


@router.post("")
def add_review(body: ReviewIn):
    """Anyone can write a review. It stays hidden until the admin approves it."""
    with database() as db:
        waiting = db.execute("SELECT COUNT(*) FROM reviews WHERE approved = 0").fetchone()[0]
        if waiting >= MAX_WAITING:
            raise HTTPException(429, "Too many reviews are waiting. Please try later")
        db.execute(
            "INSERT INTO reviews (name, city, rating, text, created) VALUES (?, ?, ?, ?, ?)",
            (
                body.name,
                body.city,
                body.rating,
                body.text,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return {"ok": True}


@router.get("/waiting", dependencies=admin_only)
def waiting_reviews():
    with database() as db:
        rows = db.execute(
            "SELECT id, name, city, rating, text, created FROM reviews WHERE approved = 0 ORDER BY id"
        ).fetchall()
    return {"reviews": [dict(r) for r in rows]}


@router.put("/{review_id}/approve", dependencies=admin_only)
def approve_review(review_id: int):
    with database() as db:
        cur = db.execute("UPDATE reviews SET approved = 1 WHERE id = ?", (review_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, "Review not found")
    return {"ok": True}


@router.delete("/{review_id}", dependencies=admin_only)
def delete_review(review_id: int):
    with database() as db:
        db.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    return {"ok": True}
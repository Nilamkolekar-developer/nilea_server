"""Lets a customer see where the order is, without an account."""
import time

from fastapi import APIRouter, HTTPException

from app.database import database
from app.order_view import customer_view
from app.schemas import TrackIn

router = APIRouter(prefix="/api/track", tags=["Tracking"])

# Wrong tries for each order, so nobody can guess the mobile number.
MAX_WRONG = 10
WRONG_SECONDS = 15 * 60
_wrong: dict[int, list[float]] = {}


@router.post("")
def track_order(body: TrackIn):
    now = time.monotonic()
    wrong = [t for t in _wrong.get(body.id, []) if now - t < WRONG_SECONDS]
    if len(wrong) >= MAX_WRONG:
        raise HTTPException(429, "Too many tries. Please wait 15 minutes or message us")

    with database() as db:
        row = db.execute(
            "SELECT * FROM orders WHERE id = ? AND phone = ?", (body.id, body.phone)
        ).fetchone()
    if row is None:
        if len(_wrong) > 10000:
            _wrong.clear()
        _wrong[body.id] = [*wrong, now]
        # The same answer for both, so it does not tell which orders exist.
        raise HTTPException(404, "We cannot find this order. Please check both numbers")

    return customer_view(row)
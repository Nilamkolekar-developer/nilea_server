from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.config import FIRST_ORDER_PERCENT, REWARD_EVERY, REWARD_PERCENT
from app.coupons import coupon_view, find_coupon, has_ended
from app.database import database
from app.rewards import CODES, completed, rewards_for
from app.schemas import CouponCodeIn, CouponIn
from app.security import optional_user, require_admin

router = APIRouter(prefix="/api/coupons", tags=["Coupons"])
admin_only = [Depends(require_admin)]


@router.post("/check")
def check_coupon(body: CouponCodeIn, account: dict | None = Depends(optional_user)):
    """Anyone who knows the code can see what it gives."""
    with database() as db:
        return coupon_view(find_coupon(db, body.code, account))


@router.get("/mine")
def my_rewards(account: dict | None = Depends(optional_user)):
    """Offers of this customer, and how far the next one is."""
    with database() as db:
        return {
            "rewards": [coupon_view(r) for r in rewards_for(db, account)],
            "firstPercent": FIRST_ORDER_PERCENT,
            "completed": completed(db, account),
            "every": REWARD_EVERY,
            "percent": REWARD_PERCENT,
        }


@router.get("", dependencies=admin_only)
def get_coupons():
    with database() as db:
        rows = db.execute("SELECT * FROM coupons ORDER BY created DESC").fetchall()
    return {"coupons": [{**coupon_view(r), "hasEnded": has_ended(r)} for r in rows]}


@router.post("", dependencies=admin_only)
def save_coupon(body: CouponIn):
    """Adds a coupon. The same code again replaces the old one."""
    if body.code in CODES:
        raise HTTPException(409, "The shop uses this code by itself. Please choose another one")
    with database() as db:
        db.execute(
            "INSERT OR REPLACE INTO coupons "
            "(code, is_percent, value, min_total, max_discount, ends, once, shown, created) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                body.code,
                body.isPercent,
                body.value,
                body.minTotal,
                body.maxDiscount if body.isPercent else 0,
                body.ends.isoformat() if body.ends else "",
                body.once,
                body.shown,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return {"ok": True}


@router.delete("/{code}", dependencies=admin_only)
def delete_coupon(code: str):
    """Orders that used it keep their discount."""
    with database() as db:
        db.execute("DELETE FROM coupons WHERE code = ?", (code.upper(),))
    return {"ok": True}
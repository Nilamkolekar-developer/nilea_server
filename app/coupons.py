"""Rules of the coupons. The app shows them, but the server decides."""
from fastapi import HTTPException

from app.order_status import today
from app.rewards import CODES, FIRST, find_reward


def coupon_view(row) -> dict:
    return {
        "code": row["code"],
        "isPercent": bool(row["is_percent"]),
        "value": row["value"],
        "minTotal": row["min_total"],
        "maxDiscount": row["max_discount"],
        "ends": row["ends"],
        "once": bool(row["once"]),
        "shown": bool(row["shown"]),
        "note": row["note"] if "note" in row.keys() else "",
    }


def has_ended(row) -> bool:
    """A coupon still works on its last day."""
    return row["ends"] != "" and row["ends"] < today().isoformat()


def find_coupon(db, code: str, account: dict | None, phone: str = ""):
    code = code.strip().upper()
    if code in CODES:
        reward = find_reward(db, code, account, phone)
        if reward:
            return reward
        if account is None:
            raise HTTPException(409, "Please sign in to use this offer")
        raise HTTPException(
            409,
            "The first order offer is only for new customers. Please remove it"
            if code == FIRST
            else "You do not have this offer now. Please remove it",
        )
    row = db.execute("SELECT * FROM coupons WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise HTTPException(404, "This coupon is not correct. Please check the code")
    if has_ended(row):
        raise HTTPException(409, "This coupon has ended. Please remove it")
    return row


def discount_for(row, items_total: int) -> int:
    """Whole rupees. The app must calculate it the same way."""
    if not row["is_percent"]:
        return row["value"]
    discount = items_total * row["value"] // 100
    return min(discount, row["max_discount"]) if row["max_discount"] else discount


def use_coupon(
    db, code: str, phone: str, items_total: int, account: dict | None
) -> tuple[str, int]:
    """Code and discount for a new order. Fails if it cannot be used."""
    if not code:
        return "", 0
    row = find_coupon(db, code, account, phone)
    if items_total < row["min_total"]:
        raise HTTPException(
            409, f"This coupon is for orders of ₹{row['min_total']} or more. Please remove it"
        )
    if row["once"] and db.execute(
        # An order that was cancelled or never paid does not count.
        "SELECT 1 FROM orders WHERE coupon = ? AND phone = ? AND status NOT IN ('Cancelled', 'Unpaid')",
        (row["code"], phone),
    ).fetchone():
        raise HTTPException(409, "You have already used this coupon. Please remove it")
    return row["code"], discount_for(row, items_total)
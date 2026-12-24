"""Discounts that a customer gets without the admin: for the first order, and
after every few completed orders. They need an account, to count the orders."""
from app.config import FIRST_ORDER_PERCENT, REWARD_EVERY, REWARD_PERCENT

FIRST = "FIRSTORDER"
THANKS = "THANKYOU"
CODES = (FIRST, THANKS)

# Never sent, so they are not real orders.
NOT_COUNTED = "('Cancelled', 'Unpaid')"


def _reward(code: str, percent: int, note: str) -> dict:
    """The same fields as a coupon of the admin."""
    return {
        "code": code, "is_percent": 1, "value": percent, "min_total": 0,
        "max_discount": 0, "ends": "", "once": 0, "shown": 1, "note": note,
    }


def _is_customer(account: dict | None) -> bool:
    return account is not None and account["role"] != "admin"


def completed(db, account: dict | None) -> int:
    """Orders that were delivered and kept."""
    if not _is_customer(account):
        return 0
    return db.execute(
        "SELECT COUNT(*) FROM orders WHERE user_id = ? AND status IN ('Delivered', 'Return declined')",
        (account["id"],),
    ).fetchone()[0]


def rewards_for(db, account: dict | None, phone: str = "") -> list[dict]:
    """What this customer can use now. With a phone number, someone who makes
    a second account does not get the first order again."""
    if not _is_customer(account):
        return []
    result = []
    if FIRST_ORDER_PERCENT and not db.execute(
        "SELECT 1 FROM orders WHERE (user_id = ? OR phone = ?) "
        f"AND status NOT IN {NOT_COUNTED} LIMIT 1",
        (account["id"], phone),
    ).fetchone():
        result.append(_reward(FIRST, FIRST_ORDER_PERCENT, "For your first order"))
    if REWARD_EVERY and REWARD_PERCENT:
        used = db.execute(
            "SELECT COUNT(*) FROM orders WHERE user_id = ? AND coupon = ? "
            f"AND status NOT IN {NOT_COUNTED}",
            (account["id"], THANKS),
        ).fetchone()[0]
        if completed(db, account) // REWARD_EVERY > used:
            result.append(
                _reward(THANKS, REWARD_PERCENT, f"Thank you for {REWARD_EVERY} orders")
            )
    return result


def find_reward(db, code: str, account: dict | None, phone: str = "") -> dict | None:
    return next((r for r in rewards_for(db, account, phone) if r["code"] == code), None)
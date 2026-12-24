"""What a customer may see and do with an order."""
import json
from datetime import datetime, timedelta, timezone

from app.config import RETURN_DAYS
from app.order_status import is_late

# The packet is still in the shop.
CAN_CANCEL = ("Unpaid", "New", "Confirmed", "Packed")


def return_until(order) -> datetime | None:
    """The last moment for a return, or None if it was never delivered."""
    delivered = json.loads(order["times"]).get("Delivered")
    if not delivered or RETURN_DAYS <= 0:
        return None
    return datetime.fromisoformat(delivered) + timedelta(days=RETURN_DAYS)


def can_return(order) -> bool:
    until = return_until(order)
    return (
        order["status"] == "Delivered"
        and until is not None
        and datetime.now(timezone.utc) <= until
    )


def customer_view(order) -> dict:
    """Name, phone and address are left out on purpose."""
    until = return_until(order)
    shown = (
        "id", "status", "created", "courier", "tracking", "tracking_url",
        "delivery", "total", "payment", "paid", "refunded",
        "expected", "first_expected", "delay_note", "pickup",
        "coupon", "discount", "platform_fee",
    )
    return {
        **{key: order[key] for key in shown},
        "isLate": is_late(order),
        "times": json.loads(order["times"]),
        "items": json.loads(order["items"]),
        "returnUntil": until.isoformat() if until else None,
    }
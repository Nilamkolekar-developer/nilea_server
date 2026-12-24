"""The steps of an order, when each one happened and the expected delivery."""
import json
from datetime import date, datetime, timedelta, timezone

from app.config import DELIVERY_DAYS

# "Confirmed" is only for orders from before the other steps were added.
STEPS = ("New", "Confirmed", "Packed", "Shipped", "Delivered")
RETURN_STEPS = ("Return requested", "Pickup planned", "Picked up", "Returned")

# Orders that are still on the way to the customer.
OPEN = STEPS[:-1]

INDIA = timezone(timedelta(hours=5, minutes=30))


def today() -> date:
    """The date in India, wherever the server is."""
    return datetime.now(INDIA).date()


def expected_date() -> str:
    """When an order that is confirmed now should arrive."""
    return (today() + timedelta(days=DELIVERY_DAYS)).isoformat()


def is_late(order) -> bool:
    """The delivery or the planned pickup should have been before today."""
    if order["status"] in OPEN and order["expected"]:
        return date.fromisoformat(order["expected"]) < today()
    if order["status"] == "Pickup planned" and order["pickup"]:
        return datetime.fromisoformat(order["pickup"]).astimezone(INDIA).date() < today()
    return False


def add_time(times: str, status: str) -> str:
    """Adds the time of [status]. Later steps are removed, because the order
    went back if there are any."""
    done = json.loads(times or "{}")
    if status == "Delivered" and "Delivered" in done:
        # Keeps the first time, or the days for a return would start again.
        return times
    if status in STEPS:
        done = {k: v for k, v in done.items() if k in STEPS[: STEPS.index(status)]}
    elif status in RETURN_STEPS:
        later = RETURN_STEPS[RETURN_STEPS.index(status) :]
        done = {k: v for k, v in done.items() if k not in later}
    done[status] = datetime.now(timezone.utc).isoformat()
    return json.dumps(done)


def confirm(db, order) -> None:
    """Confirms an order that waited for the payment."""
    day = expected_date()
    db.execute(
        "UPDATE orders SET status = 'New', times = ?, expected = ?, first_expected = ? "
        "WHERE id = ? AND status = 'Unpaid'",
        (add_time(order["times"], "New"), day, day, order["id"]),
    )
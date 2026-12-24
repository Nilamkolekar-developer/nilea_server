"""Online payment of an order. Only Razorpay decides if an order is paid."""
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException

from app import razorpay, stock
from app.config import ONLINE_READY, PAYMENT_IS_TEST
from app.database import database
from app.order_status import confirm
from app.schemas import PayIn

router = APIRouter(prefix="/api/orders", tags=["Payments"])

# One at a time, so an order never gets two links that can both be paid.
_link_lock = threading.Lock()

# An order that is not paid in this time gives its pieces back.
PAY_WITHIN = timedelta(minutes=60)

_next_release = 0.0

# Order id -> time of the last question to Razorpay.
_asked: dict[int, float] = {}


def find_order(order_id: int, key: str) -> dict:
    """The key is known only to the customer who placed the order."""
    with database() as db:
        row = db.execute(
            "SELECT * FROM orders WHERE id = ? AND key = ? AND payment = 'online'", (order_id, key)
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Order not found")
    return dict(row)


def save_if_paid(order: dict, link: dict) -> bool:
    payment = razorpay.payment_id(link, order["total"])
    if payment is None:
        return False
    with database() as db:
        db.execute(
            "UPDATE orders SET paid = 1, payment_id = ? WHERE id = ?", (payment, order["id"])
        )
        confirm(db, order)
    return True


def check(order: dict, wait: float = 3) -> bool:
    """Asks Razorpay if the order is paid, but not again within [wait] seconds."""
    if order["paid"]:
        return True
    now = time.monotonic()
    if not ONLINE_READY or not order["payment_link"]:
        return False
    if now - _asked.get(order["id"], -wait) < wait:
        return False
    _asked[order["id"]] = now
    try:
        return save_if_paid(order, razorpay.get_link(order["payment_link"]))
    except razorpay.PaymentError:
        return False


def check_unpaid() -> None:
    """Finds payments of customers who closed the shop right after paying."""
    if not ONLINE_READY:
        return
    since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    with database() as db:
        rows = db.execute(
            "SELECT * FROM orders WHERE payment_link != '' AND paid = 0 AND status != 'Cancelled' "
            "AND created > ? ORDER BY id DESC LIMIT 20",
            (since,),
        ).fetchall()
    for row in rows:
        check(dict(row), wait=60)


def close_link(order_id: int) -> bool:
    """Stops a payment for an order that is cancelled or paid in another way.
    Returns False if the customer could still pay, or has paid."""
    with database() as db:
        row = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None or not row["payment_link"] or row["payment_id"] or not ONLINE_READY:
        return True
    try:
        razorpay.cancel_link(row["payment_link"])
        return True
    except razorpay.PaymentError:
        # It may have been paid a moment ago.
        check({**dict(row), "paid": 0}, wait=0)
        return False


def release_unpaid() -> None:
    """Cancels orders that nobody paid, so others can buy the pieces. Runs
    while customers use the shop, but at most once in a minute."""
    global _next_release
    now = time.monotonic()
    if not ONLINE_READY or now < _next_release:
        return
    _next_release = now + 60
    before = (datetime.now(timezone.utc) - PAY_WITHIN).isoformat()
    with database() as db:
        rows = db.execute(
            "SELECT id FROM orders WHERE status = 'Unpaid' AND created < ? LIMIT 20", (before,)
        ).fetchall()
    for row in rows:
        with _link_lock:
            # A payment at the last moment confirms the order instead.
            if not close_link(row["id"]):
                continue
            with database() as db:
                db.execute(
                    "UPDATE orders SET status = 'Cancelled', reason = 'Not paid in time' "
                    "WHERE id = ? AND status = 'Unpaid'",
                    (row["id"],),
                )
                stock.update(db, row["id"])


@router.post("/{order_id}/pay")
def start_payment(order_id: int, body: PayIn):
    """Returns the page where the customer pays this order."""
    if not ONLINE_READY:
        raise HTTPException(503, "Online payment is not ready. We will send you a payment link")

    with _link_lock:
        order = find_order(order_id, body.key)
        if order["paid"]:
            return {"paid": True, "url": "", "test": PAYMENT_IS_TEST}
        if order["status"] == "Cancelled":
            raise HTTPException(409, "This order is cancelled")
        try:
            if order["payment_link"]:
                link = razorpay.get_link(order["payment_link"])
                if save_if_paid(order, link):
                    return {"paid": True, "url": "", "test": PAYMENT_IS_TEST}
                if link.get("status") == "created":
                    return {"paid": False, "url": order["payment_url"], "test": PAYMENT_IS_TEST}
            link = razorpay.create_link(order)
        except razorpay.PaymentError:
            raise HTTPException(
                503, "Could not open the payment page. Please try again"
            ) from None
        with database() as db:
            db.execute(
                "UPDATE orders SET payment_link = ?, payment_url = ? WHERE id = ?",
                (link["id"], link["short_url"], order_id),
            )
    return {"paid": False, "url": link["short_url"], "test": PAYMENT_IS_TEST}


@router.post("/{order_id}/pay/check")
def is_paid(order_id: int, body: PayIn):
    return {"paid": check(find_order(order_id, body.key))}


@router.post("/{order_id}/pay/cancel")
def choose_again(order_id: int, body: PayIn):
    """The customer wants to pay in another way, so this order is not needed."""
    with _link_lock:
        order = find_order(order_id, body.key)
        if order["status"] == "Unpaid" and not close_link(order_id):
            # Never leave a page open that takes money for a cancelled order.
            if not find_order(order_id, body.key)["paid"]:
                raise HTTPException(503, "Please try again in a moment")
        with database() as db:
            db.execute(
                "UPDATE orders SET status = 'Cancelled' WHERE id = ? AND status = 'Unpaid'",
                (order_id,),
            )
            stock.update(db, order_id)
    return {"paid": bool(find_order(order_id, body.key)["paid"])}
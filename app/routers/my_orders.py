"""Orders of one customer: see them, cancel them and ask for a return.

A signed-in customer sees the orders of the account. Without an account, the
app sends the secret keys of the orders that were placed on that device.
"""

from fastapi import APIRouter, Depends, HTTPException

from app import stock
from app.database import database
from app.order_status import add_time
from app.order_view import CAN_CANCEL, can_return, customer_view
from app.routers.payments import choose_again
from app.schemas import MyOrdersIn, PayIn, ReturnIn
from app.security import optional_user

router = APIRouter(prefix="/api", tags=["My orders"])


@router.post("/my-orders")
def my_orders(body: MyOrdersIn, account: dict | None = Depends(optional_user)):
    # -1 is never a user, so a guest finds orders only by key.
    user_id = account["id"] if account else -1
    marks = ",".join("?" * len(body.keys))
    with database() as db:
        rows = db.execute(
            f"SELECT * FROM orders WHERE user_id = ? OR key IN ({marks}) ORDER BY id DESC LIMIT 100",
            (user_id, *body.keys),
        ).fetchall()
    return {
        "orders": [
            {
                **customer_view(row),
                # Needed to pay, cancel or return this order.
                "key": row["key"],
                "canCancel": row["status"] in CAN_CANCEL,
                "canReturn": can_return(row),
            }
            for row in rows
        ]
    }


def _change(db, order_id: int, key: str) -> dict:
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT * FROM orders WHERE id = ? AND key = ?", (order_id, key)).fetchone()
    if row is None:
        raise HTTPException(404, "Order not found")
    return dict(row)


def _save(db, order: dict, status: str, reason: str) -> None:
    db.execute(
        "UPDATE orders SET status = ?, times = ?, reason = ? WHERE id = ?",
        (status, add_time(order["times"], status), reason, order["id"]),
    )
    stock.update(db, order["id"])


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, body: PayIn):
    with database() as db:
        order = _change(db, order_id, body.key)
        if order["status"] == "Cancelled":
            return {"ok": True}
        if order["status"] not in CAN_CANCEL:
            raise HTTPException(409, "This order is already sent, so it cannot be cancelled")
        if order["status"] != "Unpaid":
            _save(db, order, "Cancelled", "Cancelled by the customer")
            return {"ok": True}
    # Closes the payment page first, so nobody pays for a cancelled order.
    if choose_again(order_id, body)["paid"]:
        raise HTTPException(
            409, "Your payment has just arrived, so the order is confirmed. You can cancel it again"
        )
    return {"ok": True}


@router.post("/orders/{order_id}/return")
def ask_return(order_id: int, body: ReturnIn):
    with database() as db:
        order = _change(db, order_id, body.key)
        if order["status"] == "Return requested":
            return {"ok": True}
        if order["status"] != "Delivered":
            raise HTTPException(409, "You can return an order only after it is delivered")
        if not can_return(order):
            raise HTTPException(409, "The time for returning this order is over")
        _save(db, order, "Return requested", body.reason)
    return {"ok": True}
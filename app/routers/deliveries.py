"""What a delivery person sees: only the orders the admin gave to them."""
import json

from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.order_status import add_time, is_late
from app.schemas import DeliveryDoneIn
from app.security import require_delivery

router = APIRouter(prefix="/api/deliveries", tags=["Deliveries"])

# Status now -> after the delivery person is done.
NEXT = {"Shipped": "Delivered", "Pickup planned": "Picked up"}


@router.get("")
def get_deliveries(account: dict = Depends(require_delivery)):
    with database() as db:
        rows = db.execute(
            "SELECT id, name, phone, address, location, note, items, total, payment, paid, "
            "status, expected, pickup FROM orders "
            "WHERE rider = ? AND status IN ('Shipped', 'Pickup planned') ORDER BY expected, id",
            (account["id"],),
        ).fetchall()
    return {
        "deliveries": [
            {**dict(r), "items": json.loads(r["items"]), "isLate": is_late(r)} for r in rows
        ]
    }


@router.put("/{order_id}/done")
def set_done(order_id: int, body: DeliveryDoneIn, account: dict = Depends(require_delivery)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        order = db.execute(
            "SELECT status, times, payment, paid FROM orders WHERE id = ? AND rider = ?",
            (order_id, account["id"]),
        ).fetchone()
        if order is None:
            raise HTTPException(404, "This order is not given to you")
        if order["status"] != body.status:
            raise HTTPException(409, "This order has changed. Please check the list again")
        status = NEXT[body.status]
        # The customer pays a cash order when they receive it.
        paid = order["paid"] or (status == "Delivered" and order["payment"] == "cod")
        db.execute(
            "UPDATE orders SET status = ?, times = ?, paid = ? WHERE id = ?",
            (status, add_time(order["times"], status), int(paid), order_id),
        )
    return {"ok": True}
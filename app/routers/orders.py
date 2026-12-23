import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.config import COD_LIMIT, delivery_for
from app.database import database
from app.schemas import OrderIn, OrderPaidIn, OrderStatusIn
from app.security import require_admin

router = APIRouter(prefix="/api/orders", tags=["Orders"])
admin_only = [Depends(require_admin)]

# Stops someone from filling the database with fake orders.
MAX_NEW_ORDERS = 500


@router.post("")
def place_order(body: OrderIn):
    """Anyone can order. Prices always come from the database, not from the app."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        same = db.execute("SELECT id, total FROM orders WHERE key = ?", (body.key,)).fetchone()
        if same:
            return {"id": same["id"], "total": same["total"]}

        new_orders = db.execute("SELECT COUNT(*) FROM orders WHERE status = 'New'").fetchone()[0]
        if new_orders >= MAX_NEW_ORDERS:
            raise HTTPException(429, "We cannot take more orders right now. Please call us")

        items = []
        for item in body.items:
            product = db.execute(
                "SELECT name, price FROM products WHERE id = ?", (item.id,)
            ).fetchone()
            if product is None:
                raise HTTPException(409, "A piece is no longer available. Please check your bag")
            items.append(
                {
                    "id": item.id,
                    "name": product["name"],
                    "price": product["price"],
                    "quantity": item.quantity,
                    "size": item.size,
                }
            )
        items_total = sum(i["price"] * i["quantity"] for i in items)
        delivery = delivery_for(items_total)
        total = items_total + delivery
        if total != body.total:
            raise HTTPException(409, "A price has changed. Please check your bag again")

        if body.payment == "cod" and total > COD_LIMIT:
            raise HTTPException(
                400, "Cash on delivery is not available for this amount. Please choose online"
            )

        cur = db.execute(
            "INSERT INTO orders (key, name, phone, address, location, note, payment, items, delivery, total, "
            "created) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                body.key,
                body.name,
                body.phone,
                body.address,
                body.location,
                body.note,
                body.payment,
                json.dumps(items, ensure_ascii=False),
                delivery,
                total,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return {"id": cur.lastrowid, "total": total}


@router.get("", dependencies=admin_only)
def get_orders():
    with database() as db:
        rows = db.execute(
            "SELECT id, name, phone, address, location, note, payment, paid, items, delivery, total, "
            "status, created "
            "FROM orders ORDER BY id DESC LIMIT 500"
        ).fetchall()
    return {"orders": [{**dict(r), "items": json.loads(r["items"])} for r in rows]}


@router.put("/{order_id}", dependencies=admin_only)
def set_status(order_id: int, body: OrderStatusIn):
    with database() as db:
        cur = db.execute("UPDATE orders SET status = ? WHERE id = ?", (body.status, order_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Order not found")
    return {"ok": True}


@router.put("/{order_id}/paid", dependencies=admin_only)
def set_paid(order_id: int, body: OrderPaidIn):
    with database() as db:
        cur = db.execute("UPDATE orders SET paid = ? WHERE id = ?", (body.paid, order_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Order not found")
    return {"ok": True}
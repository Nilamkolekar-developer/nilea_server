import json
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app import stock
from app.config import COD_LIMIT, ONLINE_READY, PLATFORM_FEE, delivery_for
from app.coupons import use_coupon
from app.database import database
from app.order_status import OPEN, add_time, confirm, expected_date, is_late, today
from app.routers.payments import check_unpaid, close_link
from app.schemas import OrderExpectedIn, OrderIn, OrderPaidIn, OrderRefundedIn, OrderRiderIn, OrderStatusIn
from app.security import optional_user, require_admin

router = APIRouter(prefix="/api/orders", tags=["Orders"])
admin_only = [Depends(require_admin)]

# Stops someone from filling the database with fake orders.
MAX_NEW_ORDERS = 500


@router.post("")
def place_order(body: OrderIn, account: dict | None = Depends(optional_user)):
    """Anyone can order. Prices always come from the database, not from the app."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        same = db.execute("SELECT id, total, status FROM orders WHERE key = ?", (body.key,)).fetchone()
        if same:
            return {
                "id": same["id"],
                "total": same["total"],
                "payNow": same["status"] == "Unpaid",
            }

        new_orders = db.execute(
            "SELECT COUNT(*) FROM orders WHERE status IN ('New', 'Unpaid')"
        ).fetchone()[0]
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
        coupon, discount = use_coupon(db, body.coupon, body.phone, items_total, account)
        total = items_total - discount + delivery + PLATFORM_FEE
        if total != body.total:
            raise HTTPException(409, "A price has changed. Please check your bag again")

        if body.payment == "cod" and total > COD_LIMIT:
            raise HTTPException(
                400, "Cash on delivery is not available for this amount. Please choose online"
            )

        stock.take(db, items)

        # An online order is confirmed only after the payment.
        pay_now = body.payment == "online" and ONLINE_READY
        # Not known before the payment.
        expected = "" if pay_now else expected_date()
        cur = db.execute(
            "INSERT INTO orders (key, name, phone, address, location, note, payment, items, delivery, total, "
            "status, user_id, created, expected, first_expected, coupon, discount, platform_fee) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
                "Unpaid" if pay_now else "New",
                account["id"] if account else 0,
                datetime.now(timezone.utc).isoformat(),
                expected,
                expected,
                coupon,
                discount,
                PLATFORM_FEE,
            ),
        )
    return {"id": cur.lastrowid, "total": total, "payNow": pay_now}


@router.get("", dependencies=admin_only)
def get_orders(tasks: BackgroundTasks):
    # Runs after the reply, so new payments show the next time the list loads.
    tasks.add_task(check_unpaid)
    with database() as db:
        rows = db.execute(
            "SELECT id, name, phone, address, location, note, "
            "payment, paid, payment_url, payment_id, items, "
            "courier, tracking, tracking_url, delivery, total, status, created, reason, refunded, "
            "expected, first_expected, delay_note, pickup, coupon, discount, platform_fee, rider "
            "FROM orders ORDER BY id DESC LIMIT 500"
        ).fetchall()
        riders = db.execute(
            "SELECT id, name FROM users WHERE role = 'delivery' ORDER BY name"
        ).fetchall()
    return {
        "riders": [dict(r) for r in riders],
        "orders": [
            {**dict(r), "items": json.loads(r["items"]), "isLate": is_late(r)} for r in rows
        ]
    }


@router.put("/{order_id}", dependencies=admin_only)
def set_status(order_id: int, body: OrderStatusIn):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        order = db.execute("SELECT status, times FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            raise HTTPException(404, "Order not found")
        if order["status"] == "Unpaid" and body.status != "Cancelled":
            raise HTTPException(409, "This order is not paid yet, so do not send it")
        if body.status == "Pickup planned":
            if body.pickup is None:
                raise HTTPException(400, "Please choose the date and time of the pickup")
            db.execute(
                "UPDATE orders SET pickup = ? WHERE id = ?", (body.pickup.isoformat(), order_id)
            )
        db.execute(
            "UPDATE orders SET status = ?, times = ? WHERE id = ?",
            (body.status, add_time(order["times"], body.status), order_id),
        )
        stock.update(db, order_id)
        if body.status == "Shipped":
            db.execute(
                "UPDATE orders SET courier = ?, tracking = ?, tracking_url = ? WHERE id = ?",
                (body.courier, body.tracking, body.trackingUrl, order_id),
            )
    if body.status == "Cancelled":
        close_link(order_id)
    return {"ok": True}


@router.put("/{order_id}/rider", dependencies=admin_only)
def set_rider(order_id: int, body: OrderRiderIn):
    """Gives the order to a delivery person. They see it when it is shipped."""
    with database() as db:
        if body.rider and not db.execute(
            "SELECT 1 FROM users WHERE id = ? AND role = 'delivery'", (body.rider,)
        ).fetchone():
            raise HTTPException(409, "This person is not a delivery person any more")
        cur = db.execute("UPDATE orders SET rider = ? WHERE id = ?", (body.rider, order_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Order not found")
    return {"ok": True}


@router.put("/{order_id}/paid", dependencies=admin_only)
def set_paid(order_id: int, body: OrderPaidIn):
    with database() as db:
        cur = db.execute(
            "UPDATE orders SET paid = ? WHERE id = ? AND payment_id = ''", (body.paid, order_id)
        )
        if cur.rowcount == 0:
            raise HTTPException(409, "This order was paid through Razorpay, so it stays paid")
        if body.paid:
            confirm(db, db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
    if body.paid:
        close_link(order_id)
    return {"ok": True}


@router.put("/{order_id}/refunded", dependencies=admin_only)
def set_refunded(order_id: int, body: OrderRefundedIn):
    """Only a note. The admin sends the money back in Razorpay or by UPI."""
    with database() as db:
        cur = db.execute(
            "UPDATE orders SET refunded = ? WHERE id = ? AND status IN ('Cancelled', 'Returned')",
            (body.refunded, order_id),
        )
    if cur.rowcount == 0:
        raise HTTPException(409, "Only a cancelled or returned order can be refunded")
    return {"ok": True}


@router.put("/{order_id}/expected", dependencies=admin_only)
def set_expected(order_id: int, body: OrderExpectedIn):
    """Changes the delivery date. A later date shows as a delay."""
    if body.day < today():
        raise HTTPException(400, "Please choose today or a later date")
    day = body.day.isoformat()
    marks = ",".join("?" * len(OPEN))
    with database() as db:
        cur = db.execute(
            # An order without a date gets its first one now.
            "UPDATE orders SET expected = ?, delay_note = ?, "
            "first_expected = CASE first_expected WHEN '' THEN ? ELSE first_expected END "
            f"WHERE id = ? AND status IN ({marks})",
            (day, body.note, day, order_id, *OPEN),
        )
    if cur.rowcount == 0:
        raise HTTPException(409, "The date can be changed only until the order is delivered")
    return {"ok": True}
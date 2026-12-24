import json

from fastapi import APIRouter, BackgroundTasks

from app.config import (
    DELIVERY_DAYS,
    DELIVERY_FEE,
    DELIVERY_IS_SET,
    FREE_DELIVERY_FROM,
    ONLINE_READY,
    PLATFORM_FEE,
    RETURN_DAYS,
)
from app.coupons import coupon_view, has_ended
from app.database import database
from app.routers.payments import release_unpaid

router = APIRouter(prefix="/api", tags=["Store"])


@router.get("/store")
def get_store(tasks: BackgroundTasks):
    # Runs after the reply.
    tasks.add_task(release_unpaid)
    with database() as db:
        products = [
            {**dict(r), "collections": json.loads(r["collections"])}
            for r in db.execute("SELECT * FROM products ORDER BY id")
        ]
        photos = db.execute("SELECT * FROM photos").fetchall()
        reviews = [
            dict(r)
            for r in db.execute(
                "SELECT id, name, city, rating, text, created FROM reviews "
                "WHERE approved = 1 ORDER BY id DESC"
            )
        ]
        offers = [
            coupon_view(r)
            for r in db.execute("SELECT * FROM coupons WHERE shown = 1 ORDER BY created DESC")
            if not has_ended(r)
        ]
    return {
        "reviews": reviews,
        "delivery": {
            "isSet": DELIVERY_IS_SET,
            "fee": DELIVERY_FEE,
            "freeFrom": FREE_DELIVERY_FROM,
        },
        "platformFee": PLATFORM_FEE,
        "offers": offers,
        "onlinePayment": ONLINE_READY,
        "deliveryDays": DELIVERY_DAYS,
        "returnDays": RETURN_DAYS,
        "products": products,
        "hero": {p["key"]: p["image"] for p in photos if p["kind"] == "hero"},
        "categories": {p["key"]: p["image"] for p in photos if p["kind"] == "category"},
    }
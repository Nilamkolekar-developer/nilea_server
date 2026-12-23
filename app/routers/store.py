import json

from fastapi import APIRouter

from app.config import DELIVERY_FEE, DELIVERY_IS_SET, FREE_DELIVERY_FROM
from app.database import database

router = APIRouter(prefix="/api", tags=["Store"])


@router.get("/store")
def get_store():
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
    return {
        "reviews": reviews,
        "delivery": {
            "isSet": DELIVERY_IS_SET,
            "fee": DELIVERY_FEE,
            "freeFrom": FREE_DELIVERY_FROM,
        },
        "products": products,
        "hero": {p["key"]: p["image"] for p in photos if p["kind"] == "hero"},
        "categories": {p["key"]: p["image"] for p in photos if p["kind"] == "category"},
    }
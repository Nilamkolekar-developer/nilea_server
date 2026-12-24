import json

from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.photos import check_image, delete_if_unused
from app.schemas import ProductIn, StockIn, StockItemIn
from app.security import require_admin

router = APIRouter(prefix="/api", tags=["Products"], dependencies=[Depends(require_admin)])


@router.post("/products")
def add_product(body: ProductIn):
    check_image(body.image)
    with database() as db:
        cur = db.execute(
            "INSERT INTO products (name, metal, price, category, image, tag, collections, stock) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                body.name,
                body.metal,
                body.price,
                body.category,
                body.image,
                body.tag,
                json.dumps(body.collections),
                body.stock,
            ),
        )
    return {"id": cur.lastrowid}


def new_stock(now: int | None, body: ProductIn | StockItemIn) -> int | None:
    """Someone may have bought a piece while the admin had the form open."""
    if body.stock == body.stockBefore:
        return now
    if None in (now, body.stock, body.stockBefore):
        return body.stock
    return max(0, now + body.stock - body.stockBefore)


@router.put("/products/{product_id}")
def update_product(product_id: int, body: ProductIn):
    check_image(body.image)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute(
            "SELECT image, stock FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        if old is None:
            raise HTTPException(404, "Product not found")
        db.execute(
            "UPDATE products SET name = ?, metal = ?, price = ?, category = ?, image = ?, tag = ?, "
            "collections = ?, stock = ? WHERE id = ?",
            (
                body.name,
                body.metal,
                body.price,
                body.category,
                body.image,
                body.tag,
                json.dumps(body.collections),
                new_stock(old["stock"], body),
                product_id,
            ),
        )
    if old["image"] != body.image:
        delete_if_unused(old["image"])
    return {"ok": True}


@router.put("/stock")
def set_stock(body: StockIn):
    """The stock of many products at once."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        for item in body.items:
            old = db.execute("SELECT stock FROM products WHERE id = ?", (item.id,)).fetchone()
            # A product that was deleted in the meantime is left out.
            if old:
                db.execute(
                    "UPDATE products SET stock = ? WHERE id = ?",
                    (new_stock(old["stock"], item), item.id),
                )
    return {"ok": True}


@router.delete("/products/{product_id}")
def delete_product(product_id: int):
    with database() as db:
        old = db.execute("SELECT image FROM products WHERE id = ?", (product_id,)).fetchone()
        db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    delete_if_unused(old["image"] if old else None)
    return {"ok": True}
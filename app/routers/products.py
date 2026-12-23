import json

from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.photos import check_image, delete_if_unused
from app.schemas import ProductIn
from app.security import require_admin

router = APIRouter(prefix="/api", tags=["Products"], dependencies=[Depends(require_admin)])


@router.post("/products")
def add_product(body: ProductIn):
    check_image(body.image)
    with database() as db:
        cur = db.execute(
            "INSERT INTO products (name, metal, price, category, image, tag, collections) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                body.name,
                body.metal,
                body.price,
                body.category,
                body.image,
                body.tag,
                json.dumps(body.collections),
            ),
        )
    return {"id": cur.lastrowid}


@router.put("/products/{product_id}")
def update_product(product_id: int, body: ProductIn):
    check_image(body.image)
    with database() as db:
        old = db.execute("SELECT image FROM products WHERE id = ?", (product_id,)).fetchone()
        if old is None:
            raise HTTPException(404, "Product not found")
        db.execute(
            "UPDATE products SET name = ?, metal = ?, price = ?, category = ?, image = ?, tag = ?, "
            "collections = ? WHERE id = ?",
            (
                body.name,
                body.metal,
                body.price,
                body.category,
                body.image,
                body.tag,
                json.dumps(body.collections),
                product_id,
            ),
        )
    if old["image"] != body.image:
        delete_if_unused(old["image"])
    return {"ok": True}


@router.delete("/products/{product_id}")
def delete_product(product_id: int):
    with database() as db:
        old = db.execute("SELECT image FROM products WHERE id = ?", (product_id,)).fetchone()
        db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    delete_if_unused(old["image"] if old else None)
    return {"ok": True}
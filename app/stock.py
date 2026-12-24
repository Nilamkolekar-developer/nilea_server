"""How many pieces are left. A product without a number is never sold out."""
import json

from fastapi import HTTPException


def take(db, items: list[dict]) -> None:
    """Takes the pieces of a new order. Fails if there are not enough.
    Items that were counted are marked, so only those can come back."""
    for item in items:
        row = db.execute("SELECT stock FROM products WHERE id = ?", (item["id"],)).fetchone()
        if row["stock"] is None:
            continue
        # The same piece in two sizes is two items, so this checks both.
        if row["stock"] < item["quantity"]:
            left = row["stock"]
            raise HTTPException(
                409,
                f"{item['name']} has just sold out. Please check your bag"
                if left == 0
                else f"Only {left} of {item['name']} left. Please check your bag",
            )
        _change(db, item, -item["quantity"])
        item["counted"] = True


def update(db, order_id: int) -> None:
    """Call this after every change of a status. A cancelled order gives its
    pieces back, and takes them again if the admin opens it again. A return
    is not added, because the admin has to look at the piece first."""
    order = db.execute(
        "SELECT status, items, stock_taken FROM orders WHERE id = ?", (order_id,)
    ).fetchone()
    needs = order["status"] != "Cancelled"
    if needs == bool(order["stock_taken"]):
        return
    for item in json.loads(order["items"]):
        if item.get("counted"):
            _change(db, item, -item["quantity"] if needs else item["quantity"])
    db.execute("UPDATE orders SET stock_taken = ? WHERE id = ?", (int(needs), order_id))


def _change(db, item: dict, amount: int) -> None:
    db.execute(
        "UPDATE products SET stock = MAX(0, stock + ?) WHERE id = ? AND stock IS NOT NULL",
        (amount, item["id"]),
    )
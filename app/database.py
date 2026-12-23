"""SQLite database: products and photo names."""
import json
import sqlite3
from contextlib import contextmanager

from app.config import DB

DEFAULT_PRODUCTS = [
    ("Classic Stone Ring", "1 gram gold plated", 499, "Rings", ["1 Gram Gold", "Party Wear"]),
    ("Green Cocktail Ring", "1 gram gold plated, green stone", 599, "Rings", ["1 Gram Gold", "Party Wear"]),
    ("Ghungroo Payal", "Oxidised metal", 399, "Payal", ["Oxidised", "Gen Z"]),
    ("Slim Stone Bracelet", "1 gram gold plated", 449, "Bracelets", ["1 Gram Gold", "Office Wear"]),
    ("Daily Wear Mangalsutra", "1 gram gold plated, black beads", 899, "Mangalsutra", ["1 Gram Gold", "Office Wear"]),
    ("Festive Jhumke", "1 gram gold plated", 699, "Jhumke", ["1 Gram Gold", "Party Wear"]),
    ("Purple Stone Jhumke", "Mixed metal, purple stones", 349, "Jhumke", ["Gen Z"]),
    ("Boho Charm Bracelet", "Oxidised metal", 299, "Bracelets", ["Oxidised", "Gen Z"]),
]

# The first sample products. Untouched ones are replaced by the samples above.
OLD_SAMPLES = [
    ("Solitaire Diamond Ring", "18K Gold · VVS1 Diamond", 84500, "Rings"),
    ("Kundan Bridal Necklace", "22K Gold · Kundan Set", 215000, "Bridal Sets"),
    ("Pearl Drop Earrings", "Freshwater Pearl · 14K", 12900, "Earrings"),
    ("Temple Jhumka Earrings", "22K Gold", 48700, "Earrings"),
    ("Gold Bangle Pair", "22K Gold", 136000, "Bangles"),
    ("Rose Gold Pendant", "14K Rose Gold", 18400, "Pendants"),
    ("Emerald Cocktail Ring", "18K Gold · Emerald", 96300, "Rings"),
    ("Mangalsutra Classic", "22K Gold", 72800, "Necklaces"),
]


@contextmanager
def database():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def create_tables() -> None:
    with database() as db:
        first_run = not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'products'"
        ).fetchone()
        db.execute(
            "CREATE TABLE IF NOT EXISTS products ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, metal TEXT NOT NULL,"
            "price INTEGER NOT NULL, category TEXT NOT NULL, image TEXT)"
        )
        # Older databases have no tag. Existing products are kept.
        columns = [c["name"] for c in db.execute("PRAGMA table_info(products)")]
        if "tag" not in columns:
            db.execute("ALTER TABLE products ADD COLUMN tag TEXT NOT NULL DEFAULT ''")
        # "collections" is a JSON list, such as ["Oxidised", "Gen Z"].
        if "collections" not in columns:
            db.execute("ALTER TABLE products ADD COLUMN collections TEXT NOT NULL DEFAULT '[]'")
            for before, after in zip(OLD_SAMPLES, DEFAULT_PRODUCTS):
                # Products with a photo or any other change are left alone.
                db.execute(
                    "UPDATE products SET name = ?, metal = ?, price = ?, category = ?, collections = ? "
                    "WHERE name = ? AND metal = ? AND price = ? AND category = ? AND image IS NULL",
                    (*after[:4], json.dumps(after[4]), *before),
                )
        db.execute(
            "CREATE TABLE IF NOT EXISTS photos ("
            "kind TEXT NOT NULL, key TEXT NOT NULL, image TEXT NOT NULL, PRIMARY KEY (kind, key))"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS reviews ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, rating INTEGER NOT NULL,"
            "text TEXT NOT NULL, created TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0)"
        )
        # Older databases have no city. Existing reviews are kept.
        columns = [c["name"] for c in db.execute("PRAGMA table_info(reviews)")]
        if "city" not in columns:
            db.execute("ALTER TABLE reviews ADD COLUMN city TEXT NOT NULL DEFAULT ''")
        # "items" is JSON with the name and price at the time of the order.
        db.execute(
            "CREATE TABLE IF NOT EXISTS orders ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, name TEXT NOT NULL,"
            "phone TEXT NOT NULL, address TEXT NOT NULL, note TEXT NOT NULL, items TEXT NOT NULL,"
            "total INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'New', created TEXT NOT NULL)"
        )
        # Older databases have no payment, location or paid. Orders are kept.
        columns = [c["name"] for c in db.execute("PRAGMA table_info(orders)")]
        for name, kind in (
            ("payment", "TEXT NOT NULL DEFAULT 'cod'"),
            ("location", "TEXT NOT NULL DEFAULT ''"),
            ("paid", "INTEGER NOT NULL DEFAULT 0"),
            ("delivery", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if name not in columns:
                db.execute(f"ALTER TABLE orders ADD COLUMN {name} {kind}")
        # Ids start at 1001, because the accounts in ".env" use 1 and 2.
        db.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,"
            "email TEXT NOT NULL UNIQUE, password TEXT NOT NULL, created TEXT NOT NULL)"
        )
        if not db.execute("SELECT 1 FROM sqlite_sequence WHERE name = 'users'").fetchone():
            db.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('users', 1000)")
        if first_run:
            db.executemany(
                "INSERT INTO products (name, metal, price, category, collections) "
                "VALUES (?, ?, ?, ?, ?)",
                [(*p[:4], json.dumps(p[4])) for p in DEFAULT_PRODUCTS],
            )
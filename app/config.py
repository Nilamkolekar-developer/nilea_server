"""Settings and folders. Passwords come from the ".env" file."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()

DATA = Path(os.environ.get("NILEA_DATA", ROOT / "data"))
IMAGES = DATA / "images"
IMAGES.mkdir(parents=True, exist_ok=True)
DB = DATA / "store.db"

# Copy the result of "flutter build web" here to open the shop from this server.
WEB = ROOT / "web"

MAX_IMAGE_BYTES = 8 * 1024 * 1024
# People stay signed in this long, unless they log out.
TOKEN_SECONDS = 90 * 24 * 60 * 60
HERO_SLIDES = 3

# Largest order total for cash on delivery, in rupees.
COD_LIMIT = int(os.environ.get("COD_LIMIT", "199999"))

# Delivery charge in rupees. Empty means that it is not decided yet.
_fee = os.environ.get("DELIVERY_FEE", "")
DELIVERY_IS_SET = _fee != ""
DELIVERY_FEE = int(_fee or 0)
# Orders of this amount or more are delivered free. 0 means never.
FREE_DELIVERY_FROM = int(os.environ.get("FREE_DELIVERY_FROM") or 0)


def delivery_for(items_total: int) -> int:
    if FREE_DELIVERY_FROM and items_total >= FREE_DELIVERY_FROM:
        return 0
    return DELIVERY_FEE

ACCOUNTS = [
    {
        "id": 1,
        "name": "Store Admin",
        "role": "admin",
        "email": os.environ.get("ADMIN_EMAIL", "admin@nilea.com").lower(),
        "password": os.environ.get("ADMIN_PASSWORD", "admin123"),
    },
    {
        "id": 2,
        "name": "Demo Customer",
        "role": "customer",
        "email": os.environ.get("CUSTOMER_EMAIL", "customer@nilea.com").lower(),
        "password": os.environ.get("CUSTOMER_PASSWORD", "customer123"),
    },
]
if ACCOUNTS[0]["password"] == "admin123":
    print("WARNING: demo admin password in use. Set ADMIN_PASSWORD in .env")
"""Checks that every file for the practice payment is in its place."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEEDED = {
    "app/demo_payment.py": "def call(",
    "app/razorpay.py": "demo_payment",
    "app/config.py": "REWARD_EVERY",
    "app/main.py": "team.router",
    "app/database.py": "stock_taken",
    "app/schemas.py": "class StockIn",
    "app/routers/payments.py": "def release_unpaid",
    "app/routers/orders.py": "stock.take",
    "app/routers/store.py": "release_unpaid",
    "app/order_status.py": "def is_late",
    "app/routers/tracking.py": "customer_view",
    "app/routers/my_orders.py": "stock.update",
    "app/order_view.py": "platform_fee",
    "app/routers/team.py": "def set_name",
    "app/routers/deliveries.py": "def set_done",
    "app/stock.py": "def take",
    "app/routers/products.py": "def set_stock",
    "app/coupons.py": "find_reward",
    "app/rewards.py": "def rewards_for",
    "app/routers/coupons.py": "def my_rewards",
    "app/security.py": "def require_owner",
}



def problem(name: str, text: str) -> str | None:
    """Finds a file that was pasted twice or only in part."""
    try:
        compile(text, name, "exec")
    except (SyntaxError, ValueError) as error:
        return f"DAMAGED at line {getattr(error, 'lineno', '?')}, replace it"
    return None


wrong = []
for name, word in NEEDED.items():
    file = ROOT / name
    text = file.read_text(encoding="utf-8", errors="replace") if file.exists() else None
    if text is None:
        state = "MISSING"
    elif word not in text:
        state = "OLD, replace it"
    else:
        state = problem(name, text) or "ok"
    print(f"  {name:28} {state}")
    if state != "ok":
        wrong.append(name)

if wrong:
    print("\nNOT READY. Copy these files again:", ", ".join(wrong))
    sys.exit(1)

# Keys in .env would switch the practice page off.
sys.path.insert(0, str(ROOT))
os.environ["DEMO_PAYMENT"] = "yes"
from app import config  # noqa: E402

if not config.DEMO_PAYMENT:
    print("\nRazorpay keys are set, so the real payment page is used.")
print("\nALL FILES ARE OK. The server starts now. Keep this window open.\n")
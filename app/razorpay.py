"""Payment links from Razorpay. The secret key never leaves the server."""
import base64
import json
import time
import urllib.error
import urllib.request

from app import demo_payment
from app.config import DEMO_PAYMENT, RAZORPAY_API, RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET


class PaymentError(Exception):
    pass


def _call(method: str, path: str, body: dict | None = None) -> dict:
    if DEMO_PAYMENT:
        answer = demo_payment.call(method, path, body)
        if answer is None:
            raise PaymentError
        return answer

    login = base64.b64encode(f"{RAZORPAY_KEY_ID}:{RAZORPAY_KEY_SECRET}".encode()).decode()
    request = urllib.request.Request(
        f"{RAZORPAY_API}/v1/payment_links{path}",
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Basic {login}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        # Shown only in the server window, to help find the problem.
        print("Razorpay:", error.code, error.read(500).decode(errors="replace"))
        raise PaymentError from error
    except (OSError, ValueError) as error:
        print("Razorpay:", error)
        raise PaymentError from error


def create_link(order: dict) -> dict:
    return _call(
        "POST",
        "",
        {
            # Razorpay counts in paise.
            "amount": order["total"] * 100,
            "currency": "INR",
            "accept_partial": False,
            # Must be different for every link, also for a second try.
            "reference_id": f"order-{order['id']}-{int(time.time())}",
            "description": f"Nila order {order['id']}",
            "customer": {"name": order["name"], "contact": f"+91{order['phone']}"},
            "notify": {"sms": False, "email": False},
            "reminder_enable": False,
        },
    )


def get_link(link_id: str) -> dict:
    return _call("GET", f"/{link_id}")


def cancel_link(link_id: str) -> None:
    _call("POST", f"/{link_id}/cancel", {})


def payment_id(link: dict, total: int) -> str | None:
    """The payment, or None if the full amount has not been paid."""
    if link.get("status") != "paid" or link.get("amount_paid", 0) < total * 100:
        return None
    payments = link.get("payments") or []
    return payments[0].get("payment_id", "paid") if payments else "paid"
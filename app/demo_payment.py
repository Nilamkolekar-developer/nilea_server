"""A practice payment page for testing without Razorpay. No money moves.

Switched on with DEMO_PAYMENT=yes in ".env". It stops by itself when the
Razorpay keys are set, and only works on the computer that runs the server.
"""
import json
import threading
import uuid

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.config import DATA, DEMO_PAYMENT, DEMO_URL

router = APIRouter(prefix="/demo-payment", include_in_schema=False)

_FILE = DATA / "demo_payments.json"
_lock = threading.Lock()


def _load() -> dict:
    return json.loads(_FILE.read_text()) if _FILE.exists() else {}


def _change(link_id: str, **values) -> dict:
    """Saves a new or changed link and returns it."""
    with _lock:
        links = _load()
        links[link_id] = {**links.get(link_id, {}), **values}
        _FILE.write_text(json.dumps(links))
        return links[link_id]


def call(method: str, path: str, body: dict | None) -> dict | None:
    """Answers like Razorpay. None if it would refuse."""
    _, link_id, *action = [*path.split("/"), ""]
    if not link_id:
        link_id = f"demo_{uuid.uuid4().hex}"
        return _change(
            link_id,
            id=link_id,
            status="created",
            amount=body["amount"],
            amount_paid=0,
            description=body["description"],
            short_url=f"{DEMO_URL}/demo-payment/{link_id}",
        )
    link = _load().get(link_id)
    if link and "cancel" in action:
        return _change(link_id, status="cancelled") if link["status"] == "created" else None
    return link


def _find(link_id: str, request: Request) -> dict:
    is_here = request.client and request.client.host in ("127.0.0.1", "::1")
    link = _load().get(link_id) if DEMO_PAYMENT and is_here else None
    if link is None:
        raise HTTPException(404, "Page not found")
    return link


def _page(content: str) -> HTMLResponse:
    return HTMLResponse(
        """<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Practice payment</title>
<style>body{margin:0;font:16px/1.5 system-ui,sans-serif;background:#fbf9f4;color:#1c1b2e;text-align:center}
p.top{margin:0;padding:12px;background:#c62828;color:#fff}main{max-width:380px;margin:48px auto;padding:32px;
background:#fff;border:1px solid #e8e2d0;border-radius:16px}b{display:block;font-size:36px;margin:8px 0 24px}
button{width:100%;padding:14px;border:0;border-radius:40px;background:#c9a227;font:inherit;cursor:pointer}</style>
<p class="top">Practice page for testing. No real money is paid here.</p><main>"""
        + content
        + "</main></html>"
    )


@router.get("/{link_id}")
def show(link_id: str, request: Request):
    link = _find(link_id, request)
    if link["status"] == "paid":
        return _page("<h1>Practice payment done</h1>Close this tab and go back to the shop.")
    if link["status"] != "created":
        return _page("<h1>This page is closed</h1>Go back to the shop.")
    # The description is written by this server, never by the customer.
    return _page(
        f"{link['description']}<b>₹{link['amount'] // 100:,}</b>"
        '<form method="post"><button>Practice: pay now</button></form>'
        "<p>To test a payment that fails, close this tab.</p>"
    )


@router.post("/{link_id}")
def pay(link_id: str, request: Request):
    link = _find(link_id, request)
    if link["status"] == "created":
        _change(
            link_id,
            status="paid",
            amount_paid=link["amount"],
            payments=[{"payment_id": f"practice_{link_id[5:13]}"}],
        )
    return show(link_id, request)
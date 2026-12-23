"""Finds the address of a map location, using OpenStreetMap."""
import json
import threading
import time
import urllib.parse
import urllib.request

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/address", tags=["Address"])

# OpenStreetMap's free service allows one request a second, from a named app.
_URL = "https://nominatim.openstreetmap.org/reverse"
_HEADERS = {"User-Agent": "NILEA-jewellery-shop/1.0", "Accept-Language": "en"}
_lock = threading.Lock()
_last_call = 0.0


def fetch(lat: float, lng: float) -> dict:
    global _last_call
    query = urllib.parse.urlencode({"format": "jsonv2", "lat": lat, "lon": lng, "zoom": 18})
    # Do not let many customers wait in a long queue.
    if not _lock.acquire(timeout=5):
        raise TimeoutError
    try:
        time.sleep(max(0, 1 - (time.monotonic() - _last_call)))
        _last_call = time.monotonic()
        request = urllib.request.Request(f"{_URL}?{query}", headers=_HEADERS)
        with urllib.request.urlopen(request, timeout=8) as response:
            return json.load(response)
    finally:
        _lock.release()


def first(address: dict, *keys: str) -> str:
    return next((address[k] for k in keys if address.get(k)), "")


@router.get("")
def find_address(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180)):
    try:
        address = fetch(lat, lng).get("address") or {}
    except (OSError, ValueError):
        raise HTTPException(503, "Could not find your address. Please type it") from None

    street = [
        first(address, "house_number"),
        first(address, "building", "amenity", "shop", "office"),
        first(address, "road", "pedestrian"),
        first(address, "neighbourhood", "residential", "quarter"),
        first(address, "suburb", "city_district", "village"),
    ]
    return {
        "street": ", ".join(dict.fromkeys(p for p in street if p)),
        "city": first(address, "city", "town", "municipality", "village", "county"),
        "pincode": first(address, "postcode").replace(" ", ""),
    }
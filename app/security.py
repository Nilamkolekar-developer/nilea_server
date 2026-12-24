"""Login tokens, and who may do what."""
import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import Depends, Header, HTTPException

from app.config import ACCOUNTS, DATA, TOKEN_SECONDS
from app.database import database


def token_secret() -> bytes:
    path = DATA / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip().encode()


SECRET = token_secret()


def sign(payload: str) -> str:
    return hmac.new(SECRET, payload.encode(), hashlib.sha256).hexdigest()


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return f"{salt}${digest.hex()}"


def find_account(where: str, value: str | int) -> dict | None:
    """Finds an account by "id" or "email", from .env first and then the database."""
    assert where in ("id", "email")
    for account in ACCOUNTS:
        if account[where] == value:
            return account
    with database() as db:
        row = db.execute(f"SELECT * FROM users WHERE {where} = ?", (value,)).fetchone()
    return {**dict(row), "hashed": True} if row else None


def password_matches(account: dict, password: str) -> bool:
    saved = account["password"]
    if account.get("hashed"):
        password = hash_password(password, saved.split("$")[0])
    return hmac.compare_digest(saved.encode(), password.encode())


def public_user(account: dict) -> dict:
    return {k: account[k] for k in ("id", "name", "email", "role")}


def password_mark(account: dict) -> str:
    """Goes into the token, so changing a password signs everyone out."""
    return sign("password:" + account["password"])[:16]


def make_token(account: dict) -> str:
    body = json.dumps(
        {
            "id": account["id"],
            "mark": password_mark(account),
            "exp": int(time.time()) + TOKEN_SECONDS,
        }
    )
    payload = base64.urlsafe_b64encode(body.encode()).decode()
    return f"{payload}.{sign(payload)}"


def require_user(authorization: str = Header(default="")) -> dict:
    error = HTTPException(401, "Please sign in again")
    payload, _, signature = authorization.removeprefix("Bearer ").partition(".")
    if not hmac.compare_digest(sign(payload).encode(), signature.encode()):
        raise error
    data = json.loads(base64.urlsafe_b64decode(payload))
    if data["exp"] < time.time() or "id" not in data:
        raise error
    account = find_account("id", data["id"])
    if account is None or data["mark"] != password_mark(account):
        raise error
    return account


def optional_user(authorization: str = Header(default="")) -> dict | None:
    """The account, or None for a guest or a login that is no longer valid."""
    try:
        return require_user(authorization)
    except HTTPException:
        return None


def require_admin(account: dict = Depends(require_user)) -> None:
    """The admin or a manager."""
    if account["role"] not in ("admin", "manager"):
        raise HTTPException(403, "Only the admin can do this")


def require_owner(account: dict = Depends(require_user)) -> None:
    """Only the admin of the ".env" file, not a manager."""
    if account["role"] != "admin":
        raise HTTPException(403, "Only the admin can do this")


def require_delivery(account: dict = Depends(require_user)) -> dict:
    if account["role"] != "delivery":
        raise HTTPException(403, "Only a delivery person can do this")
    return account
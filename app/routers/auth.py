import sqlite3
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.schemas import LoginIn, RegisterIn
from app.security import (
    find_account,
    hash_password,
    make_token,
    password_matches,
    public_user,
    require_user,
)

router = APIRouter(prefix="/api", tags=["Login"])


@router.post("/login")
def login(body: LoginIn):
    account = find_account("email", body.email.strip().lower())
    if account is None or not password_matches(account, body.password):
        time.sleep(0.5)
        raise HTTPException(401, "Invalid email or password")
    return {"token": make_token(account), "user": public_user(account)}


@router.post("/register")
def register(body: RegisterIn):
    """New accounts are always customers."""
    email = body.email.strip().lower()
    taken = HTTPException(409, "This email already has an account. Please sign in")
    if find_account("email", email):
        raise taken
    try:
        with database() as db:
            db.execute(
                "INSERT INTO users (name, email, password, created) VALUES (?, ?, ?, ?)",
                (
                    body.name.strip(),
                    email,
                    hash_password(body.password),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
    except sqlite3.IntegrityError:
        raise taken from None
    account = find_account("email", email)
    return {"token": make_token(account), "user": public_user(account)}


@router.get("/me")
def me(account: dict = Depends(require_user)):
    """The app calls this when it opens, to check that the login is still valid."""
    return {"user": public_user(account)}
"""Registration, login and logout, plus the dependencies that protect other routes.

Passwords are hashed with salted scrypt. Sessions are random opaque tokens; only
their SHA-256 hash is stored, so a database leak does not expose live tokens.
"""

import hashlib
import secrets
import sqlite3
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

SESSION_SECONDS = 24 * 60 * 60
bearer = HTTPBearer()


class Credentials(BaseModel):
    # Rejecting unknown fields stops a client from registering with "admin": true.
    model_config = ConfigDict(extra="forbid")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=128)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


def start_session(db, email):
    """Issue a new token for the user and return what the client needs to store."""
    token = secrets.token_urlsafe(32)
    user = db.execute("SELECT id,admin FROM users WHERE email=?", (email,)).fetchone()
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?)",
        (hash_token(token), user["id"], int(time.time()) + SESSION_SECONDS),
    )
    return dict(token=token, admin=bool(user["admin"]), email=email)


def dependencies(connection):
    """Build the current-user and admin-only dependencies for a database."""

    def current_user(auth=Depends(bearer), db=Depends(connection)):
        user = db.execute(
            "SELECT users.id,email,admin FROM sessions JOIN users ON users.id=user_id"
            " WHERE hash=? AND expires>?",
            (hash_token(auth.credentials), time.time()),
        ).fetchone()
        if not user:
            raise HTTPException(401, "Please sign in again")
        return user

    def require_admin(user=Depends(current_user)):
        if not user["admin"]:
            raise HTTPException(403, "Admin access required")

    return current_user, require_admin


def router(connection):
    api = APIRouter(prefix="/api/auth")

    @api.post("/register", status_code=201)
    def register(data: Credentials, db=Depends(connection)):
        """Create a buyer account and sign it in."""
        salt = secrets.token_bytes(16)
        email = data.email.lower()
        with db:
            try:
                db.execute(
                    "INSERT INTO users(email,salt,password) VALUES(?,?,?)",
                    (email, salt, hash_password(data.password, salt)),
                )
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Email already registered")
            return start_session(db, email)

    @api.post("/login")
    def login(data: Credentials, db=Depends(connection)):
        email = data.email.lower()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user or not secrets.compare_digest(
            user["password"], hash_password(data.password, user["salt"])
        ):
            raise HTTPException(401, "Incorrect email or password")
        with db:
            return start_session(db, email)

    @api.post("/logout", status_code=204)
    def logout(auth=Depends(bearer), db=Depends(connection)):
        """Revoke the token so it stops working before it expires."""
        with db:
            db.execute(
                "DELETE FROM sessions WHERE hash=?", (hash_token(auth.credentials),)
            )

    return api

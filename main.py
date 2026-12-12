import hashlib
import os
import secrets
import sqlite3
import time
from contextlib import closing

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

import events


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=128)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)


def create_app(path=None):
    path = path or os.getenv("AISLE_DB", "aisle.db")
    app = FastAPI(title="Aisle")

    def connect():
        db = sqlite3.connect(path, check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    with closing(connect()) as db:
        db.executescript("""
  CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,salt BLOB,password BLOB,admin INTEGER DEFAULT 0);
  CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,user_id INTEGER REFERENCES users,expires INTEGER);
  """)

    def connection():
        with closing(connect()) as db:
            yield db

    def user(auth=Depends(HTTPBearer()), db=Depends(connection)):
        row = db.execute(
            "SELECT users.id,email,admin FROM sessions JOIN users ON users.id=user_id WHERE hash=? AND expires>?",
            (digest(auth.credentials), time.time()),
        ).fetchone()
        if not row:
            raise HTTPException(401, "Please sign in again")
        return row

    def admin(actor=Depends(user)):
        if not actor["admin"]:
            raise HTTPException(403, "Admin access required")

    def session(db, email):
        token = secrets.token_urlsafe(32)
        row = db.execute(
            "SELECT id,admin FROM users WHERE email=?", (email,)
        ).fetchone()
        db.execute(
            "INSERT INTO sessions VALUES(?,?,?)",
            (digest(token), row["id"], int(time.time()) + 86400),
        )
        return dict(token=token, admin=bool(row["admin"]), email=email)

    @app.post("/api/auth/register", status_code=201)
    def register(data: Credentials, db=Depends(connection)):
        salt = secrets.token_bytes(16)
        email = data.email.lower()
        with db:
            try:
                db.execute(
                    "INSERT INTO users(email,salt,password) VALUES(?,?,?)",
                    (email, salt, derive(data.password, salt)),
                )
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Email already registered")
            return session(db, email)

    @app.post("/api/auth/login")
    def login(data: Credentials, db=Depends(connection)):
        email = data.email.lower()
        row = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not row or not secrets.compare_digest(
            row["password"], derive(data.password, row["salt"])
        ):
            raise HTTPException(401, "Incorrect email or password")
        with db:
            return session(db, email)

    @app.post("/api/auth/logout", status_code=204)
    def logout(auth=Depends(HTTPBearer()), db=Depends(connection)):
        with db:
            db.execute("DELETE FROM sessions WHERE hash=?", (digest(auth.credentials),))

    with closing(connect()) as db:
        db.executescript(events.schema)
    events.routes(app, connection, user, admin)
    if os.path.isdir("dist"):
        app.mount("/", StaticFiles(directory="dist", html=True))
    return app

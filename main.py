"""Application entry point: wires the database, routers and compiled React app."""

import os
from contextlib import closing

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

import auth
import bookings
import database
import events


def create_app(path=None):
    path = path or os.getenv("AISLE_DB", "aisle.db")
    with closing(database.connect(path)) as db:
        db.executescript(database.SCHEMA)

    def connection():
        """One connection per request, closed when the request ends."""
        with closing(database.connect(path)) as db:
            yield db

    current_user, require_admin = auth.dependencies(connection)
    app = FastAPI(title="Aisle")
    app.include_router(auth.router(connection))
    app.include_router(events.router(connection, current_user, require_admin))
    app.include_router(bookings.router(connection, current_user))
    if os.path.isdir("dist"):
        app.mount("/", StaticFiles(directory="dist", html=True))
    return app

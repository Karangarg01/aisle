"""Local demo only. Never promote a pre-existing account."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from backend.main import create_app

shows = [
    ("After Hours", "Music", "The Piano Man, Delhi", 650, 1),
    ("Paper Moons", "Theatre", "Kamani Auditorium, Delhi", 450, 28),
    ("Sunday Rally", "Sports", "Siri Fort, Delhi", 300, 64),
    ("Sound Check", "Comedy", "The Habitat, Delhi", 499, 0),
    ("Form & Field", "Design", "India Habitat Centre, Delhi", 800, 32),
    ("Blue Note Trio", "Music", "Depot48, Delhi", 550, 16),
]
path = os.getenv("AISLE_DB", "aisle.db")
if os.path.exists(path):
    raise SystemExit("Demo requires a fresh database. Set AISLE_DB to a new filename.")
client = TestClient(create_app(path))
result = client.post(
    "/api/auth/register",
    json=dict(email="admin@example.org", password="local-demo-only"),
)
result.raise_for_status()
with closing(sqlite3.connect(path)) as db, db:
    db.execute("UPDATE users SET admin=1 WHERE email='admin@example.org'")
client.headers["Authorization"] = "Bearer " + result.json()["token"]
today = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(
    hour=19, minute=30, second=0, microsecond=0
)
for i, (name, category, venue, price, seats) in enumerate(shows):
    starts = today + timedelta(days=2 + i * 3)
    client.post(
        "/api/events",
        json=dict(
            code=f"DEL-{101 + i}",
            name=name,
            venue=venue,
            category=category,
            price=price,
            seats=seats,
            starts=starts.isoformat(),
        ),
    ).raise_for_status()

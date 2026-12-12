import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

now = time.time


class Order(BaseModel):
    tickets: int = Field(strict=True, gt=0, le=10000000)


schema = """
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY AUTOINCREMENT,code TEXT UNIQUE COLLATE NOCASE,
 name TEXT,venue TEXT,category TEXT,starts REAL,paise INTEGER,seats INTEGER CHECK(seats>=0));
CREATE TABLE IF NOT EXISTS bookings(
 id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users,event_id INTEGER REFERENCES events,
 tickets INTEGER,total INTEGER,created REAL,status TEXT DEFAULT 'confirmed');
"""


class Event(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    code: str = Field(pattern="^[a-zA-Z0-9_-]{1,24}$")
    name: str = Field(min_length=1, max_length=120)
    venue: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=40)
    starts: AwareDatetime
    price: Decimal = Field(ge=0, max_digits=9, decimal_places=2)
    seats: int = Field(strict=True, ge=0, le=1000000)

    def values(self):
        return (
            self.code.upper(),
            self.name,
            self.venue,
            self.category,
            self.starts.timestamp(),
            int(self.price * 100),
            self.seats,
        )


class Extra(BaseModel):
    seats: int = Field(strict=True, gt=0, le=1000000)


def show(row):
    data = dict(row)
    data["price"] = data.pop("paise") / 100
    data["starts"] = datetime.fromtimestamp(data["starts"], timezone.utc)
    return data


def find(db, id):
    row = db.execute("SELECT * FROM events WHERE id=?", (id,)).fetchone()
    if not row:
        raise HTTPException(404, "Event not found")
    return row


def write(db, sql, args):
    try:
        return db.execute(sql, args)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Event code already in use")


def routes(app, connection, user, admin):
    path = "/api/events"
    staff = [Depends(admin)]

    @app.post(path, status_code=201, dependencies=staff)
    def create(data: Event, db=Depends(connection)):
        with db:
            id = write(
                db,
                "INSERT INTO events(code,name,venue,category,starts,paise,seats) VALUES(?,?,?,?,?,?,?)",
                data.values(),
            ).lastrowid
            return show(find(db, id))

    @app.get(path, dependencies=[Depends(user)])
    @app.get(path + "/search", dependencies=[Depends(user)])
    def search(
        name: str = "",
        venue: str = "",
        category: str = "",
        start: date | None = None,
        end: date | None = None,
        minimum: Decimal | None = None,
        maximum: Decimal | None = None,
        db=Depends(connection),
    ):
        zone = timezone(timedelta(hours=5, minutes=30))
        rows = db.execute(
            """SELECT * FROM events WHERE starts>? AND instr(lower(name),lower(?))
  AND instr(lower(venue),lower(?)) AND (?='' OR category=? COLLATE NOCASE)
  ORDER BY starts,id""",
            (now(), name, venue, category, category),
        )
        result = []
        for row in rows:
            day = datetime.fromtimestamp(row["starts"], zone).date()
            if (start and day < start) or (end and day > end):
                continue
            if minimum is not None and row["paise"] < minimum * 100:
                continue
            if maximum is not None and row["paise"] > maximum * 100:
                continue
            result.append(show(row))
        return result

    @app.put(path + "/{id}", dependencies=staff)
    def update(id: int, data: Event, db=Depends(connection)):
        with db:
            db.execute("BEGIN IMMEDIATE")
            old = find(db, id)
            if (
                db.execute("SELECT 1 FROM bookings WHERE event_id=?", (id,)).fetchone()
                and old["seats"] != data.seats
            ):
                raise HTTPException(409, "Inventory changed. Refresh or use Add seats.")
            write(
                db,
                "UPDATE events SET code=?,name=?,venue=?,category=?,starts=?,paise=?,seats=? WHERE id=?",
                (*data.values(), id),
            )
            return show(find(db, id))

    @app.post(path + "/{id}/add-seats", dependencies=staff)
    def add(id: int, data: Extra, db=Depends(connection)):
        with db:
            db.execute("UPDATE events SET seats=seats+? WHERE id=?", (data.seats, id))
            return show(find(db, id))

    @app.delete(path + "/{id}", status_code=204, dependencies=staff)
    def remove(id: int, db=Depends(connection)):
        with db:
            try:
                deleted = db.execute("DELETE FROM events WHERE id=?", (id,))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "This event has booking history")
            if not deleted.rowcount:
                raise HTTPException(404, "Event not found")

    def available(db, id):
        row = find(db, id)
        if row["starts"] <= now():
            raise HTTPException(409, "This event has started")
        return row

    def receipt(row):
        return dict(
            id=row["id"],
            event_id=row["event_id"],
            tickets=row["tickets"],
            total=row["total"] / 100,
            created=datetime.fromtimestamp(row["created"], timezone.utc),
            status=row["status"],
        )

    @app.post(path + "/{id}/book", status_code=201)
    def book(id: int, data: Order, actor=Depends(user), db=Depends(connection)):
        with db:
            # Acquire the write lock before reading the remaining inventory.
            db.execute("BEGIN IMMEDIATE")
            event = available(db, id)
            if data.tickets > event["seats"]:
                raise HTTPException(409, "Not enough seats left")
            db.execute("UPDATE events SET seats=seats-? WHERE id=?", (data.tickets, id))
            key = db.execute(
                "INSERT INTO bookings(user_id,event_id,tickets,total,created) VALUES(?,?,?,?,?)",
                (actor["id"], id, data.tickets, event["paise"] * data.tickets, now()),
            ).lastrowid
            return receipt(
                db.execute("SELECT * FROM bookings WHERE id=?", (key,)).fetchone()
            )

    @app.get("/api/bookings/me")
    def mine(actor=Depends(user), db=Depends(connection)):
        rows = db.execute(
            "SELECT * FROM bookings WHERE user_id=? ORDER BY created DESC",
            (actor["id"],),
        )
        return [
            dict(receipt(row), event=show(find(db, row["event_id"]))) for row in rows
        ]

    @app.post("/api/bookings/{id}/cancel")
    def cancel(id: int, actor=Depends(user), db=Depends(connection)):
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM bookings WHERE id=?", (id,)).fetchone()
            if not row:
                raise HTTPException(404, "Booking not found")
            if row["user_id"] != actor["id"]:
                raise HTTPException(403, "Only the buyer can cancel")
            if row["status"] != "confirmed":
                raise HTTPException(409, "Already cancelled")
            available(db, row["event_id"])
            db.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (id,))
            db.execute(
                "UPDATE events SET seats=seats+? WHERE id=?",
                (row["tickets"], row["event_id"]),
            )
            return dict(receipt(row), status="cancelled")

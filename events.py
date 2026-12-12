import sqlite3, time
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field, AwareDatetime, ConfigDict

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
            (time.time(), name, venue, category, category),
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

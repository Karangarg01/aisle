"""Event catalogue: listing and search for signed-in users, management for admins.

Prices are stored as integer paise to avoid floating-point rounding. Start times
are stored as UNIX timestamps; date filters are interpreted in Indian Standard Time.
"""

import sqlite3
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from backend import clock

IST = timezone(timedelta(hours=5, minutes=30))


MAX_SEATS = 1_000_000


class EventDetails(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    code: str = Field(pattern="^[a-zA-Z0-9_-]{1,24}$")
    name: str = Field(min_length=1, max_length=120)
    venue: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=40)
    starts: AwareDatetime
    price: Decimal = Field(ge=0, max_digits=9, decimal_places=2)
    seats: int = Field(strict=True, ge=0, le=MAX_SEATS)

    def to_row(self):
        """Column values in schema order, with the code upper-cased and price in paise."""
        return (
            self.code.upper(),
            self.name,
            self.venue,
            self.category,
            self.starts.timestamp(),
            int(self.price * 100),
            self.seats,
        )


class SeatIncrease(BaseModel):
    seats: int = Field(strict=True, gt=0, le=MAX_SEATS)


def serialize_event(row):
    event = dict(row)
    event["price"] = event.pop("paise") / 100
    event["starts"] = datetime.fromtimestamp(event["starts"], timezone.utc)
    return event


def get_event_or_404(db, event_id):
    event = db.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
    if not event:
        raise HTTPException(404, "Event not found")
    return event


def save_event(db, sql, args):
    """Run an insert or update, reporting a duplicate event code as a conflict."""
    try:
        return db.execute(sql, args)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Event code already in use")


def matches_filters(row, start, end, minimum, maximum):
    day = datetime.fromtimestamp(row["starts"], IST).date()
    if (start and day < start) or (end and day > end):
        return False
    if minimum is not None and row["paise"] < minimum * 100:
        return False
    return maximum is None or row["paise"] <= maximum * 100


def router(connection, current_user, require_admin):
    api = APIRouter(prefix="/api/events")
    admin_only = [Depends(require_admin)]

    @api.post("", status_code=201, dependencies=admin_only)
    def create_event(data: EventDetails, db=Depends(connection)):
        with db:
            event_id = save_event(
                db,
                "INSERT INTO events(code,name,venue,category,starts,paise,seats)"
                " VALUES(?,?,?,?,?,?,?)",
                data.to_row(),
            ).lastrowid
            return serialize_event(get_event_or_404(db, event_id))

    @api.get("", dependencies=[Depends(current_user)])
    @api.get("/search", dependencies=[Depends(current_user)])
    def search_events(
        name: str = "",
        venue: str = "",
        category: str = "",
        start: date | None = None,
        end: date | None = None,
        minimum: Decimal | None = None,
        maximum: Decimal | None = None,
        db=Depends(connection),
    ):
        """Upcoming events. Name and venue match partially, category exactly,
        and date and price ranges include both ends."""
        rows = db.execute(
            """SELECT * FROM events WHERE starts>? AND instr(lower(name),lower(?))
  AND instr(lower(venue),lower(?)) AND (?='' OR category=? COLLATE NOCASE)
  ORDER BY starts,id""",
            (clock.now(), name, venue, category, category),
        )
        return [
            serialize_event(row)
            for row in rows
            if matches_filters(row, start, end, minimum, maximum)
        ]

    @api.put("/{event_id}", dependencies=admin_only)
    def update_event(event_id: int, data: EventDetails, db=Depends(connection)):
        with db:
            db.execute("BEGIN IMMEDIATE")
            current = get_event_or_404(db, event_id)
            has_bookings = db.execute(
                "SELECT 1 FROM bookings WHERE event_id=?", (event_id,)
            ).fetchone()
            # Compare inside the write lock even before the first sale.
            # Inventory increases always go through the additive endpoint.
            if current["seats"] != data.seats:
                raise HTTPException(409, "Inventory changed. Refresh or use Add seats.")
            save_event(
                db,
                "UPDATE events SET code=?,name=?,venue=?,category=?,starts=?,paise=?,seats=?"
                " WHERE id=?",
                (*data.to_row(), event_id),
            )
            return serialize_event(get_event_or_404(db, event_id))

    @api.post("/{event_id}/add-seats", dependencies=admin_only)
    def add_seats(event_id: int, data: SeatIncrease, db=Depends(connection)):
        with db:
            # Sold tickets can return through cancellation. Include them in
            # the capacity check and apply the increase in the same SQL write.
            updated = db.execute(
                """UPDATE events SET seats = seats + ?
                   WHERE id = ? AND seats + ? + (
                       SELECT COALESCE(SUM(tickets), 0) FROM bookings
                       WHERE event_id = events.id AND status = 'confirmed'
                   ) <= ?""",
                (data.seats, event_id, data.seats, MAX_SEATS),
            )
            event = get_event_or_404(db, event_id)
            if not updated.rowcount:
                raise HTTPException(409, f"Event capacity cannot exceed {MAX_SEATS:,} seats")
            return serialize_event(event)

    @api.delete("/{event_id}", status_code=204, dependencies=admin_only)
    def delete_event(event_id: int, db=Depends(connection)):
        with db:
            try:
                deleted = db.execute("DELETE FROM events WHERE id=?", (event_id,))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "This event has booking history")
            if not deleted.rowcount:
                raise HTTPException(404, "Event not found")

    return api

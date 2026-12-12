"""Booking and cancellation.

Each write starts with BEGIN IMMEDIATE, which takes SQLite's write lock before the
seat count is read. Two buyers racing for the last seat are therefore serialized:
the second one reads the updated count and gets a 409 instead of overselling.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from backend import clock
from backend.events import get_event_or_404, serialize_event


class BookingRequest(BaseModel):
    tickets: int = Field(strict=True, gt=0, le=10000000)


def serialize_booking(row):
    return dict(
        id=row["id"],
        event_id=row["event_id"],
        tickets=row["tickets"],
        total=row["total"] / 100,
        created=datetime.fromtimestamp(row["created"], timezone.utc),
        status=row["status"],
    )


def get_unstarted_event(db, event_id):
    event = get_event_or_404(db, event_id)
    if event["starts"] <= clock.now():
        raise HTTPException(409, "This event has started")
    return event


def router(connection, current_user):
    api = APIRouter(prefix="/api")

    @api.post("/events/{event_id}/book", status_code=201)
    def book(
        event_id: int,
        data: BookingRequest,
        key: str | None = Header(None, alias="Idempotency-Key", min_length=1, max_length=128),
        user=Depends(current_user),
        db=Depends(connection),
    ):
        with db:
            db.execute("BEGIN IMMEDIATE")
            # Look up retries before the inventory check. The first request
            # may have purchased the last seat.
            if key:
                previous = db.execute(
                    "SELECT b.* FROM booking_keys k JOIN bookings b ON b.id=k.booking_id "
                    "WHERE k.user_id=? AND k.request_key=?", (user["id"], key)
                ).fetchone()
                if previous:
                    if previous["event_id"] != event_id or previous["tickets"] != data.tickets:
                        raise HTTPException(409, "Key already used for another order")
                    return serialize_booking(previous)
            event = get_unstarted_event(db, event_id)
            if data.tickets > event["seats"]:
                raise HTTPException(409, "Not enough seats left")
            db.execute(
                "UPDATE events SET seats=seats-? WHERE id=?", (data.tickets, event_id)
            )
            # The total is fixed now, so later price edits do not change receipts.
            booking_id = db.execute(
                "INSERT INTO bookings(user_id,event_id,tickets,total,created)"
                " VALUES(?,?,?,?,?)",
                (
                    user["id"],
                    event_id,
                    data.tickets,
                    event["paise"] * data.tickets,
                    clock.now(),
                ),
            ).lastrowid
            if key:
                db.execute(
                    "INSERT INTO booking_keys(user_id,request_key,booking_id) VALUES(?,?,?)",
                    (user["id"], key, booking_id),
                )
            booking = db.execute(
                "SELECT * FROM bookings WHERE id=?", (booking_id,)
            ).fetchone()
            return serialize_booking(booking)

    @api.get("/bookings/me")
    def my_bookings(user=Depends(current_user), db=Depends(connection)):
        rows = db.execute(
            """SELECT b.*, e.code, e.name, e.venue, e.category, e.starts, e.paise, e.seats
               FROM bookings b JOIN events e ON e.id=b.event_id
               WHERE b.user_id=? ORDER BY b.created DESC""",
            (user["id"],),
        )
        result = []
        for row in rows:
            event = {k: row[k] for k in ("code", "name", "venue", "category", "starts", "paise", "seats")}
            event["id"] = row["event_id"]
            result.append(dict(serialize_booking(row), event=serialize_event(event)))
        return result

    @api.post("/bookings/{booking_id}/cancel")
    def cancel(booking_id: int, user=Depends(current_user), db=Depends(connection)):
        with db:
            db.execute("BEGIN IMMEDIATE")
            booking = db.execute(
                "SELECT * FROM bookings WHERE id=?", (booking_id,)
            ).fetchone()
            if not booking:
                raise HTTPException(404, "Booking not found")
            if booking["user_id"] != user["id"]:
                raise HTTPException(403, "Only the buyer can cancel")
            if booking["status"] != "confirmed":
                raise HTTPException(409, "Already cancelled")
            get_unstarted_event(db, booking["event_id"])
            db.execute(
                "UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,)
            )
            db.execute(
                "UPDATE events SET seats=seats+? WHERE id=?",
                (booking["tickets"], booking["event_id"]),
            )
            return dict(serialize_booking(booking), status="cancelled")

    return api

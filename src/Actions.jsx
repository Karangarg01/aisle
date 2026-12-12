import React, { useEffect, useRef, useState } from "react";
import { money, date, request, istInput } from "./api";
const fields = [
  ["name", "Name"],
  ["code", "Code"],
  ["venue", "Venue"],
  ["category", "Category"],
  ["starts", "Starts (IST)", "datetime-local"],
  ["price", "Price (₹)", "number"],
  ["seats", "Seats", "number"],
];
export default function Actions({ action, item, close, reload }) {
  const order = useRef(null);
  const dialog = useRef(null);
  const [count, setCount] = useState(1),
    [ticket, setTicket] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  const event = item.event || item;
  const url = "events/" + event.id;
  const edit = action === "Edit" || action === "New event";
  async function submit(e) {
    e.preventDefault();
    if (ticket) {
      close();
      return;
    }
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    try {
      if (edit) {
        data.seats = Number(data.seats);
        data.starts += ":00+05:30";
        await request(
          event.id ? url : "events",
          event.id ? "PUT" : "POST",
          data,
        );
      }
      if (action === "Add seats")
        await request(url + "/add-seats", "POST", {
          seats: Number(data.seats),
        });
      if (action === "Cancel booking")
        await request("bookings/" + item.id + "/cancel", "POST");
      if (action === "Delete") await request(url, "DELETE");
      if (action === "Book") {
        const tickets = Number(count);
        // Keep the key for a retry after a lost response in this dialog.
        if (order.current?.tickets !== tickets) {
          order.current = { tickets, key: crypto.randomUUID() };
        }
        setTicket(
          await request(url + "/book", "POST", { tickets }, undefined, order.current.key),
        );
      } else close();
      reload();
    } catch (err) {
      setError(err.message);
      reload();
    } finally {
      setBusy(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
      aria-labelledby="heading"
    >
      <form onSubmit={submit} className="grid gap-5">
        <div className="flex justify-between items-center">
          <strong className="tag">
            {ticket ? "Booking confirmed" : action}
          </strong>
          <button
            type="button"
            disabled={busy}
            onClick={close}
            aria-label="Close"
          >
            ✕
          </button>
        </div>
        <h2 id="heading">{event.name || "Event details"}</h2>
        {!edit && (
          <p>
            {date(event.starts)}
            <br />
            {event.venue}
          </p>
        )}
        {edit ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {fields.map(([key, label, type]) => (
              <label
                key={key}
                className={key === "starts" ? "sm:col-span-2" : ""}
              >
                {label}
                <input
                  readOnly={key === "seats" && Boolean(event.id)}
                  required
                  type={type}
                  min={type === "number" ? 0 : undefined}
                  step={key === "price" ? ".01" : undefined}
                  name={key}
                  defaultValue={
                    key === "starts" && event.starts
                      ? istInput(event.starts)
                      : event[key]
                  }
                />
              </label>
            ))}
          </div>
        ) : ticket ? (
          <div className="stub">
            <b>
              AISLE / {event.code} · #{ticket.id}
            </b>
            <p>
              {ticket.tickets} {ticket.tickets === 1 ? "ticket" : "tickets"} ·{" "}
              {money(ticket.total)}
            </p>
            <small>Saved in My bookings</small>
          </div>
        ) : action === "Book" ? (
          <>
            <label>
              Tickets
              <input
                type="number"
                required
                min="1"
                max={event.seats}
                value={count}
                onChange={(e) => setCount(e.target.value)}
              />
            </label>
            <b>
              {money(event.price)} × {count} = {money(event.price * count)}
            </b>
          </>
        ) : action === "Add seats" ? (
          <label>
            Extra seats
            <input type="number" min="1" required name="seats" />
          </label>
        ) : (
          <p>
            {action === "Delete"
              ? "This permanently removes the event."
              : "All " + item.tickets + " ticket(s) will be released."}
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>
          {ticket
            ? "Done"
            : edit
              ? "Save event"
              : {
                  Book: "Confirm booking",
                  "Cancel booking": "Yes, cancel",
                  Delete: "Delete event",
                  "Add seats": "Save seats",
                }[action]}
        </button>
      </form>
    </dialog>
  );
}

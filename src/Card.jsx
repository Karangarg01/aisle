import React from "react";
import { date, money } from "./api";
import Poster from "./Poster";

/** An upcoming event, or one of the user's bookings when `item.event` is set. */
export default function Card({ item, admin, open, now }) {
  const event = item.event || item;
  const started = Date.parse(event.starts) <= now;
  const bookable = !started && event.seats > 0;
  return (
    <article>
      <Poster event={event} />
      <div className="p-5">
        <div className="tag">{date(event.starts)}</div>
        <h2 className="mt-2">{event.name}</h2>
        <p className="text-stone-600">{event.venue}</p>
        <div className="flex items-center justify-between gap-2 mt-5 border-t border-stone-300 pt-4">
          {item.event ? (
            <>
              <b>
                {item.tickets} {item.tickets === 1 ? "ticket" : "tickets"} ·{" "}
                {money(item.total)}
              </b>
              {item.status === "cancelled" ? (
                <span>Cancelled</span>
              ) : started ? (
                "Ended"
              ) : (
                <button onClick={() => open("Cancel booking", item)}>
                  Cancel booking
                </button>
              )}
            </>
          ) : (
            <>
              <div>
                <b>{money(event.price)}</b>{" "}
                <small>
                  {event.seats > 0 && <span>{event.seats} left</span>}
                </small>
              </div>
              <button
                disabled={!bookable}
                className="primary"
                onClick={() => open("Book", item)}
              >
                {started ? "Started" : bookable ? "Book" : "Sold out"}
              </button>
            </>
          )}
        </div>
        {admin && !item.event && (
          <div className="flex justify-between mt-4">
            {["Edit", "Add seats", "Delete"].map((action) => (
              <button key={action} onClick={() => open(action, item)}>
                {action}
              </button>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}

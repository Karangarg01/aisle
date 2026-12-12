import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { request, date, money } from "./api";
import Poster from "./Poster";
import Actions from "./Actions";
import "./style.css";

const brand = <strong className="brand">◒ aisle</strong>;
function Login() {
  const [signup, toggle] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function enter(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const session = await request(
        "auth/" + (signup ? "register" : "login"),
        "POST",
        Object.fromEntries(new FormData(e.currentTarget)),
      );
      sessionStorage.setItem("session", JSON.stringify(session));
      location.reload();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }
  return (
    <main className="min-h-screen grid items-center sm:grid-cols-2 gap-10 py-10">
      <section>
        {brand}
        <h1>
          Delhi,
          <br />
          live<span>.</span>
        </h1>
        <Poster event={{ id: 1, category: "On stage" }} />
      </section>
      <form className="grid gap-5 max-w-sm w-full mx-auto" onSubmit={enter}>
        <h2>{signup ? "Create an account" : "Welcome back"}</h2>
        <label>
          Email
          <input name="email" type="email" autoComplete="email" required />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            minLength="8"
            placeholder="At least 8 characters"
            autoComplete={signup ? "new-password" : "current-password"}
            required
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button disabled={busy} className="primary">
          {signup ? "Register" : "Sign in"}
        </button>
        <button
          type="button"
          onClick={() => {
            toggle(!signup);
            setError("");
          }}
        >
          {signup ? "Back to sign in" : "Create account"}
        </button>
      </form>
    </main>
  );
}

function Filters({ filters, change }) {
  const [open, setOpen] = useState(false);
  const input = (key) => ({
    value: filters[key] || "",
    onChange: (e) => change({ ...filters, [key]: e.target.value }),
  });
  return (
    <section className="mb-7">
      <div className="flex gap-3 items-center">
        <input
          type="search"
          aria-label="Search events"
          placeholder="Search events by name"
          {...input("name")}
        />
        <button
          className="outlineBtn"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          Filters
        </button>
        {Object.values(filters).some(Boolean) && (
          <button onClick={() => change({})}>Clear</button>
        )}
      </div>
      {open && (
        <div className="grid grid-cols-2 lg:grid-cols-6 gap-3 mt-4">
          {[
            ["venue", "Venue"],
            ["category", "Category"],
            ["start", "From", "date"],
            ["end", "Until", "date"],
            ["minimum", "Min ₹", "number"],
            ["maximum", "Max ₹", "number"],
          ].map(([key, title, type]) => (
            <label key={key}>
              {title}
              <input
                type={type}
                min="0"
                step={type === "number" ? ".01" : undefined}
                {...input(key)}
              />
            </label>
          ))}
        </div>
      )}
    </section>
  );
}

function Card({ item, admin, open, now }) {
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

function App({ session }) {
  const [mine, setMine] = useState(false),
    [filters, filter] = useState({}),
    [items, setItems] = useState(null),
    [error, setError] = useState(""),
    [modal, setModal] = useState(null),
    [version, bump] = useState(0),
    [now, tick] = useState(Date.now());
  const reload = () => bump((x) => x + 1);
  const open = (action, item = {}) => setModal({ action, item });
  useEffect(() => {
    const clock = setInterval(() => tick(Date.now()), 1000);
    window.addEventListener("focus", reload);
    return () => {
      clearInterval(clock);
      window.removeEventListener("focus", reload);
    };
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams(
      Object.entries(filters).filter(([, value]) => value),
    );
    setError("");
    request(
      mine ? "bookings/me" : "events/search?" + query,
      "GET",
      undefined,
      controller.signal,
    )
      .then((rows) => {
        if (!controller.signal.aborted) setItems(rows);
      })
      .catch((err) => {
        if (!controller.signal.aborted) setError(err.message);
      });
    return () => controller.abort();
  }, [mine, filters, version]);
  function navigate(next) {
    setMine(next);
    filter({});
    setItems(null);
  }
  return (
    <main>
      <header className="flex flex-wrap items-center justify-between gap-4 py-5 border-b border-stone-400">
        {brand}
        <nav className="flex gap-6">
          <button aria-pressed={!mine} onClick={() => navigate(false)}>
            Explore
          </button>
          <button aria-pressed={mine} onClick={() => navigate(true)}>
            My bookings
          </button>
        </nav>
        <button
          onClick={() =>
            // Sign out locally even if the server is unreachable.
            request("auth/logout", "POST")
              .catch(() => {})
              .finally(() => {
                sessionStorage.removeItem("session");
                location.reload();
              })
          }
        >
          Sign out
        </button>
      </header>
      <div className="flex flex-wrap items-center justify-between mb-5">
        <h1>
          {mine ? "My bookings" : "Delhi, live"}
          <span>.</span>
        </h1>
        {!mine &&
          (session.admin ? (
            <button className="primary" onClick={() => open("New event")}>
              New event
            </button>
          ) : (
            <span className="tag">New Delhi / India</span>
          ))}
      </div>
      {!mine && <Filters filters={filters} change={filter} />}
      {error ? (
        <p role="alert">
          {error} <button onClick={reload}>Retry</button>
        </p>
      ) : !items ? (
        "Loading…"
      ) : items.length === 0 ? (
        <h2>{mine ? "No bookings yet" : "No events found"}</h2>
      ) : (
        <section className="grid gap-6 md:grid-cols-2 lg:grid-cols-3 pb-12">
          {items.map((item) => (
            <Card
              key={item.id}
              item={item}
              now={now}
              admin={session.admin}
              open={open}
            />
          ))}
        </section>
      )}
      {modal && (
        <Actions {...modal} reload={reload} close={() => setModal(null)} />
      )}
    </main>
  );
}
const session = JSON.parse(sessionStorage.getItem("session"));
createRoot(document.getElementById("root")).render(
  session ? <App session={session} /> : <Login />,
);

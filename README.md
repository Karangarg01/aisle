# Aisle

A small Delhi event guide built around one question. If two people reach the last seat at the same time, who gets a ticket?

![Aisle's Delhi programme](docs/discover.png)

## Run locally

Use Python 3.12 and Node 22. From a fresh checkout on macOS or Linux, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci
npm run build
python seed.py
python -m uvicorn main:create_app --factory
```

Open [Aisle](http://127.0.0.1:8000) or [interactive API docs](http://127.0.0.1:8000/docs). FastAPI serves the compiled React app. For frontend development, leave the API running and run `npm run dev` in another terminal. Vite proxies /api to port 8000.

Run the seed once. It creates six fictional listings relative to today's date and refuses to overwrite an existing database. To reset without losing data, export `AISLE_DB=another.db` before seeding and starting the server. The environment variable is read directly.

## Try the last seat

1. Create a buyer account. Search for **After Hours** and book its one remaining ticket.
2. Close the confirmation. The show now says **Sold out**. Under **My bookings**, cancel it and return to **Explore**. One seat is available again.
3. Sign out. Use **admin@example.org** with **local-demo-only** to edit an event or add seats. These are public demo credentials for local use only.
4. For a simultaneous purchase, open a second account in a private window before step 1. Submit both booking forms. The second buyer gets a conflict and the listing refreshes.

![Booking confirmation](docs/ticket.png)

[Mobile organiser view](docs/mobile.png) · [Test results](docs/tests.txt)

## Design decisions

- **One writer at a time.** Each request gets its own SQLite connection. Booking and cancellation take a write lock with BEGIN IMMEDIATE before reading state. The inventory change and receipt commit together. SQLite serializes writes across all events, a reasonable limit for this local exercise. A busy service could use PostgreSQL row locks per event.
- **Stable receipts.** The API accepts rupees. Storage uses integer paise. A booking stores its total at purchase, so editing the price cannot change old receipts. Event names and times reflect the current listing.
- **History.** An event with any booking history cannot be deleted. Once sales begin, adding seats requires the dedicated endpoint. A stale edit cannot overwrite the count. Cancellation releases the entire order once, before the start time.
- **Time.** Clients send a timestamp with an offset. The server stores an instant. Search dates are inclusive Indian calendar dates. Name and venue use substring matches, category uses an exact match and price bounds are inclusive.
- **Access.** Registration always creates a buyer. Passwords use salted scrypt. Sessions last 24 hours and the database holds a SHA-256 hash of each random bearer token. Sign-out clears the tab's token. Server-side revocation, rate limiting and production deployment are outside this demo.

## Checks

Build the frontend first. The browser test seeds its own temporary database on port 8765. Set CHROMIUM_PATH to use an existing Chromium executable instead of installing a browser.

```sh
python -m coverage run --source=main,events -m unittest -v
python -m coverage report -m
python -m playwright install chromium
python smoke.py
```

Use `python smoke.py --capture` to refresh screenshots. The report measures statement coverage in the two API modules. It does not measure every branch, UI state or load condition.

## My AI Usage

ChatGPT (Codex) read the brief, proposed the design, wrote the implementation and tests, ran them, debugged the demo, and prepared the documentation and Git commits. The requester asked for a reviewer-friendly project, discussed attribution and delegated the interface choices. The candidate profile is [Karan Garg](https://github.com/Karangarg01). The commits record who generated the code.

The most useful part of the workflow was turning the last-seat example into a repeatable test. A successful booking alone would never have exposed a double sale. The first browser run also caught a bad header call in the seed script. A later run exposed a timing assumption in the admin test, which now waits for the new listing before filtering. The process still needs human review, especially the trade-off between protecting booking history and allowing organisers to remove events.

The conversation is in [prompts](prompts/).

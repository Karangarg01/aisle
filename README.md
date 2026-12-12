# Aisle

[![Test Aisle](https://github.com/Karangarg01/aisle/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Karangarg01/aisle/actions/workflows/check.yml)

A Delhi event guide for finding shows, booking tickets and managing cancellations. Organisers can publish events, edit listings and release extra seats.

**React · Tailwind CSS · FastAPI · SQLite**  
**[Live demo](https://aisle-0sll.onrender.com)** · [API reference](https://aisle-0sll.onrender.com/docs) · [Run locally](#run-locally) · [Try the last seat](#try-the-last-seat) · [Test report](docs/tests.txt) · [Design decisions](docs/decisions.md) · [AI development notes](prompts/)

> **Demo only.** The live site uses SQLite on Render’s temporary filesystem. A restart or redeploy can erase accounts, bookings and event edits. Use a test email and a unique password. For a persistent deployment, move the database to durable storage.

![Aisle on desktop showing six events in Delhi with dates, venues, prices and remaining seats](docs/discover.png)

## Try the last seat

1. [Create a demo account](https://aisle-0sll.onrender.com) with a test email and a unique password. Search for **After Hours**, which starts with one seat.
2. Book the seat and check the confirmation total. Close the ticket to see **Sold out**.
3. Open **My bookings**, cancel and return to **Explore**. The seat is available again.

The demo is shared. If another visitor took the last seat, try an available listing or use the [local setup](#run-locally) for a fresh catalogue. The free Render instance can take about a minute to wake up.

**Organiser review** — Use the private credentials supplied separately. Create a temporary event, edit its name, add seats and delete it before anyone books it. Events with booking history cannot be deleted.

[Ticket confirmation](docs/ticket.png) · [Mobile organiser view](docs/mobile.png)

## Run locally

Use Python 3.12 and Node.js 22. From the repository root on macOS or Linux, run the following once.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci
npm run build
python -m backend.seed
```

Start the app from the activated environment.

```sh
python -m uvicorn backend.main:create_app --factory
```

Open [Aisle](http://127.0.0.1:8000) or the [interactive API reference](http://127.0.0.1:8000/docs). FastAPI serves the compiled React app. For live frontend updates, keep the API running and use `npm run dev` in a second terminal.

The seed script creates six fictional listings dated relative to the day you run it. It refuses to overwrite an existing database. To start another demo, run `export AISLE_DB=second-demo.db` before seeding and starting the server.

## Project layout

| Path | Contents |
| --- | --- |
| [backend/](backend/) | FastAPI app: `auth`, `events`, `bookings`, `database` and the demo `seed` |
| [src/](src/) | React client and its Vitest tests |
| [tests/](tests/) | API tests and the Playwright browser walkthrough |
| [docs/](docs/) | Design decisions, test report and screenshots |
| [prompts/](prompts/) | Practice conversations and their scope |

## Deployment

The [Dockerfile](Dockerfile) builds the React client with Node 22. The Python image serves both the API and the compiled client. [start.sh](start.sh) seeds the database only if it does not exist.

For a local container, run `docker build -t aisle .` followed by `docker run --rm -p 8000:8000 aisle`. The local organiser login is `admin@example.org` with password `local-demo-only`.

The hosted demo uses a private startup script in Render to replace the local organiser password before serving requests. The [blueprint](render.yaml) does not contain that secret. Configure private organiser access before exposing another deployment publicly.

## How a booking works

A seat count can change between opening a booking form and submitting it. The [booking handler](backend/bookings.py) checks inventory again after acquiring SQLite’s write lock.

| Request | Decision inside the transaction | Result |
| --- | --- | --- |
| First buyer requests the last seat | Check the start time and inventory, deduct one seat and insert the receipt | 201 · Confirmed |
| Another buyer submits the same request | Read the updated count of zero | 409 · Sold out |
| The owner cancels before the show | Mark the booking cancelled and restore one seat | 200 · Cancelled |
| The owner retries cancellation | Read the cancelled status and leave inventory unchanged | 409 · Already cancelled |

SQLite serializes writes across events. That keeps the local demo simple, but a sale for one show can delay sales for another. Measuring that delay under load would help decide when to move to row-level locking.

### Retrying a booking

The client sends an `Idempotency-Key` with each booking. Retrying the same quantity in the same open dialog reuses that key. The API checks for an existing order before reading availability, so a lost response on the last seat can be retried without buying twice. A different event or quantity with the same key returns 409. Keys are scoped to one buyer. Opening a new dialog starts a new order.

### Other decisions

- **Money.** Store integer paise and save the total at purchase. Changing the ticket price leaves existing totals intact. Event names and times still follow the current listing.
- **Inventory.** Listing edits cannot change the seat count, even before the first sale. A stale count returns 409. Organisers use **Add seats** instead. Available seats plus confirmed tickets cannot exceed 1,000,000 per event. A request above that limit returns 409 without changing inventory, so a cancellation can always return its tickets. Deleting an event with booking history is blocked.
- **Search.** Name and venue accept partial matches. Category uses an exact match. Price and date ranges include both endpoints. Dates follow Indian Standard Time.
- **Access.** Registration creates a buyer. The API checks roles and booking ownership. Passwords use salted scrypt. Bearer tokens expire after 24 hours. Signing out deletes the session on the server, so a copied token stops working.

## Verification

The regression suite includes a failed receipt insert, a stale edit before the first sale, session isolation across devices, simultaneous retries of one purchase and competing seat increases at the capacity limit. [API tests](tests/test_api.py) use temporary databases.

The [recorded run](docs/tests.txt) passed **20 API tests**, **12 frontend tests** and **one Chromium walkthrough**. Backend statement coverage is 230 of 230 across `backend/`, excluding the demo seed script. The frontend tests cover the booking button rules, the API client and IST formatting.

```sh
python -m coverage run --source=backend --omit=backend/seed.py -m unittest -v
python -m coverage report -m
npm test
python -m playwright install chromium
python tests/smoke.py
```

The [browser test](tests/smoke.py) starts a temporary database and server on port 8765. It exercises registration, booking, cancellation, organiser actions and a 390 px mobile layout. Set `CHROMIUM_PATH` to use an installed browser, or run `python tests/smoke.py --capture` to refresh the screenshots.

## My AI Usage

I used ChatGPT and Claude Code at different stages of development.

### ChatGPT

I used ChatGPT during the initial implementation to discuss
architecture, break down requirements, write tests and implement
the booking and cancellation workflows.

One particularly useful discussion was around concurrent bookings.
We explored what happens when two users attempt to book the last
available seats and how SQLite transactions could prevent overselling.

### Claude Code

I used Claude Code for a second review of the implementation.
This included refactoring the backend, improving session revocation,
adding frontend tests and reviewing the deployment configuration.

It also helped identify a gap in the original logout implementation,
where clearing the browser session alone left the token valid
on the server.

### Reflection

The biggest takeaway for me was learning to question whether a
working implementation was actually correct.

A successful booking doesn't necessarily mean concurrent bookings
are safe. Similarly, a working logout button doesn't guarantee
that the session has been invalidated.

These were the areas where writing regression tests and checking
the underlying behaviour made the biggest difference.

AI helped me iterate faster, particularly during debugging and
refactoring. The tests gave me a way to verify the changes.

### Conversation records

The two files below are practice walkthroughs. They do not provide the complete session history required by the assessment. See the [file descriptions](prompts/README.md).

- [ChatGPT](prompts/ChatGPT.txt)
- [Claude Code](prompts/ClaudeCode.txt)

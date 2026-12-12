# Aisle

A Delhi event guide for finding shows, booking tickets and managing cancellations. Organisers can publish events, edit listings and release extra seats.

**React · Tailwind CSS · FastAPI · SQLite**  
**[Live demo](https://aisle-0sll.onrender.com)** · [Run locally](#run-locally) · [Try the last seat](#try-the-last-seat) · [Test report](docs/tests.txt) · [Design decisions](docs/decisions.md) · [AI chat history](prompts/)

![Aisle on desktop showing six events in Delhi with dates, venues, prices and remaining seats](docs/discover.png)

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
| [prompts/](prompts/) | Unedited AI chat history |

## Deploy

The repository includes a [Dockerfile](Dockerfile) and a [Render blueprint](render.yaml). In Render, choose **New → Blueprint**, select this repository and apply. The container builds the React client, seeds the demo on first start and serves everything from one process.

The [live demo](https://aisle-0sll.onrender.com) runs this setup. Register any email to try booking as a buyer. Organiser access on the live site uses separate credentials, configured privately in Render and shared with evaluators alongside the submission. The organiser login in this README works only for local runs.

On Render's free plan the disk is not persistent, so the demo resets to the seeded events whenever the service restarts. The first request after a quiet period can take up to a minute while the service wakes. Moving to a managed PostgreSQL database would make bookings survive restarts.

## Try the last seat

1. Create a buyer account and search for **After Hours**. The demo starts with one seat left.
2. Book it. The confirmation shows the order number and total. Close the ticket to see **Sold out**.
3. Open **My bookings** and cancel. Return to **Explore** to see the seat available again.
4. Sign out and sign in as the local organiser with `admin@example.org` and `local-demo-only`. Add seats to **Sound Check**, which starts sold out.

These credentials are public and work only for a local run. The live demo uses private organiser credentials.

[View the ticket confirmation](docs/ticket.png) · [View organiser controls on mobile](docs/mobile.png)

## How a booking works

A seat count can change between opening a booking form and submitting it. The [booking handler](backend/bookings.py) checks inventory again after acquiring SQLite’s write lock.

| Request | Decision inside the transaction | Result |
| --- | --- | --- |
| First buyer requests the last seat | Check the start time and inventory, deduct one seat and insert the receipt | 201 · Confirmed |
| Another buyer submits the same request | Read the updated count of zero | 409 · Sold out |
| The owner cancels before the show | Mark the booking cancelled and restore one seat | 200 · Cancelled |
| The owner retries cancellation | Read the cancelled status and leave inventory unchanged | 409 · Already cancelled |

SQLite serializes writes across events. That keeps the local demo simple, but a sale for one show can delay sales for another. Measuring that delay under load would help decide when to move to row-level locking.

### Other decisions

- **Money.** Store integer paise and save the total at purchase. Changing the ticket price leaves existing totals intact. Event names and times still follow the current listing.
- **Inventory.** Once a booking exists, edits cannot change the seat count. Organisers use **Add seats** instead. Deleting an event with booking history is blocked.
- **Search.** Name and venue accept partial matches. Category uses an exact match. Price and date ranges include both endpoints. Dates follow Indian Standard Time.
- **Access.** Registration creates a buyer. The API checks roles and booking ownership. Passwords use salted scrypt. Bearer tokens expire after 24 hours. Signing out deletes the session on the server, so a copied token stops working.

## Verification

The [recorded run](docs/tests.txt) passed **13 API tests**, **11 frontend tests** and **one Chromium walkthrough**. Backend statement coverage is 213 of 213 across `backend/`, excluding the demo seed script. The frontend tests cover the booking button rules, the API client and IST formatting.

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

### Development Notes

- [ChatGPT](prompts/ChatGPT.txt)
- [Claude Code](prompts/ClaudeCode.jsonl)

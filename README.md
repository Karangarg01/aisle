# Aisle

A Delhi event guide for finding shows, booking tickets and managing cancellations. Organisers can publish events, edit listings and release extra seats.

**React · Tailwind CSS · FastAPI · SQLite**  
[Run locally](#run-locally) · [Try the last seat](#try-the-last-seat) · [Test report](docs/tests.txt) · [AI development notes](prompts/README.md)

![Aisle on desktop showing six events in Delhi with dates, venues, prices and remaining seats](docs/discover.png)

## Run locally

Use Python 3.12 and Node.js 22. From the repository root on macOS or Linux, run the following once.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci
npm run build
python seed.py
```

Start the app from the activated environment.

```sh
python -m uvicorn main:create_app --factory
```

Open [Aisle](http://127.0.0.1:8000) or the [interactive API reference](http://127.0.0.1:8000/docs). FastAPI serves the compiled React app. For live frontend updates, keep the API running and use `npm run dev` in a second terminal.

The seed script creates six fictional listings dated relative to the day you run it. It refuses to overwrite an existing database. To start another demo, run `export AISLE_DB=second-demo.db` before seeding and starting the server.

## Try the last seat

1. Create a buyer account and search for **After Hours**. The demo starts with one seat left.
2. Book it. The confirmation shows the order number and total. Close the ticket to see **Sold out**.
3. Open **My bookings** and cancel. Return to **Explore** to see the seat available again.
4. Sign out and sign in as the local organiser with `admin@example.org` and `local-demo-only`. Add seats to **Sound Check**, which starts sold out.

These credentials are public and intended only for the local demo.

[View the ticket confirmation](docs/ticket.png) · [View organiser controls on mobile](docs/mobile.png)

## How a booking works

A seat count can change between opening a booking form and submitting it. The [booking handler](events.py) checks inventory again after acquiring SQLite’s write lock.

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
- **Access.** Registration creates a buyer. The API checks roles and booking ownership. Passwords use salted scrypt. Bearer tokens expire after 24 hours. Signing out clears the tab’s token without revoking it on the server.

## Verification

The [recorded run](docs/tests.txt) passed **12 API tests** and **one Chromium walkthrough**. Coverage reached 190 of 190 executable statements across `main.py` and `events.py`. This measures backend statement coverage only.

```sh
python -m coverage run --source=main,auth,events,bookings,database,clock -m unittest -v
python -m coverage report -m
python -m playwright install chromium
python smoke.py
```

The [browser test](smoke.py) starts a temporary database and server on port 8765. It exercises registration, booking, cancellation, organiser actions and a 390 px mobile layout. Set `CHROMIUM_PATH` to use an installed browser, or run `python smoke.py --capture` to refresh the screenshots.

## My AI Usage

ChatGPT (Codex) proposed the architecture, wrote the application and tests, ran the checks, debugged the demo and prepared the documentation and commits.

The most useful check was asking what happens when two buyers submit the same order at once. The test checks the response to each buyer and the final seat count. Browser testing also caught an invalid header call in the seed script and a timing issue in the organiser flow.

The [reconstructed development notes](prompts/README.md) link these decisions to tests and commits. They are a retrospective summary, not a verbatim chat export.

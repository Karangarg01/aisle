"""Exercise the built SPA against a disposable local database."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:8765"


def exercise(browser):
    page = browser.new_page(viewport=dict(width=1366, height=930))
    page.set_default_timeout(8000)
    page.goto(base)

    def click(label):
        page.get_by_role("button", name=label, exact=True).first.click()

    def fill(label, value):
        page.get_by_label(label, exact=True).fill(value)

    def shot(name):
        if "--capture" in sys.argv:
            Path("docs").mkdir(exist_ok=True)
            page.screenshot(path=f"docs/{name}.png")

    click("Create account")
    fill("Email", "guest@example.org")
    fill("Password", "weekender")
    click("Register")
    page.get_by_text("After Hours", exact=True).first.wait_for()
    shot("discover")
    fill("Search events", "After Hours")
    page.locator("article").nth(1).wait_for(state="detached")
    click("Book")
    click("Confirm booking")
    page.get_by_text("Booking confirmed").wait_for()
    shot("ticket")
    click("Done")
    page.get_by_text("Sold out", exact=True).first.wait_for()
    click("My bookings")
    click("Cancel booking")
    click("Yes, cancel")
    page.get_by_text("Cancelled", exact=True).wait_for()
    click("Explore")
    click("Book")
    click("Close")
    click("Sign out")
    fill("Email", "admin@example.org")
    fill("Password", "local-demo-only")
    click("Sign in")
    click("New event")
    for key, value in [
        ("Name", "Open Mic"),
        ("Code", "MIC"),
        ("Category", "Comedy"),
        ("Venue", "Studio"),
        ("Starts (IST)", "2099-01-02T12:00"),
        ("Price (₹)", "100"),
        ("Seats", "3"),
    ]:
        fill(key, value)
    click("Save event")
    page.get_by_text("Open Mic", exact=True).wait_for()
    fill("Search events", "Open Mic")
    page.locator("article").nth(1).wait_for(state="detached")
    click("Edit")
    fill("Name", "Open Mic Night")
    click("Save event")
    page.get_by_text("Open Mic Night", exact=True).wait_for()
    click("Add seats")
    fill("Extra seats", "2")
    click("Save seats")
    page.get_by_text("5 left", exact=True).wait_for()
    click("Delete")
    click("Delete event")
    page.get_by_text("No events found").wait_for()
    fill("Search events", "")
    page.set_viewport_size(dict(width=390, height=844))
    page.get_by_text("After Hours", exact=True).first.wait_for()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    shot("mobile")
    print(
        "PASS: registration, discovery, booking, sold out, cancellation, login, admin CRUD, seat addition, mobile layout"
    )


with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, AISLE_DB=tmp + "/test.db")
    subprocess.run([sys.executable, "-m", "backend.seed"], env=env, check=True)
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:create_app",
            "--factory",
            "--port",
            "8765",
            "--log-level",
            "error",
        ],
        env=env,
    )
    try:
        for _ in range(50):
            try:
                httpx.get(base, trust_env=False)
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            exercise(browser)
    finally:
        server.terminate()
        server.wait()

import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.main import create_app

credentials = dict(email="fan@example.org", password="passphrase")


class Fixture(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = folder.name + "/tickets.db"
        self.api = TestClient(create_app(self.path))

    def account(self, email="fan@example.org"):
        response = self.api.post(
            "/api/auth/register", json=dict(credentials, email=email)
        )
        self.assertEqual(response.status_code, 201, response.text)
        return {"Authorization": "Bearer " + response.json()["token"]}


class API(Fixture):
    def test_login_after_restart(self):
        self.account()
        client = TestClient(create_app(self.path))
        self.assertEqual(
            client.post("/api/auth/login", json=credentials).status_code, 200
        )
        self.assertEqual(
            client.post(
                "/api/auth/login", json=dict(credentials, password="wrongpassword")
            ).status_code,
            401,
        )
        self.assertEqual(
            client.post(
                "/api/auth/register", json=dict(credentials, email="FAN@example.org")
            ).status_code,
            409,
        )

    def test_logout_revokes_token(self):
        headers = self.account()
        self.assertEqual(
            self.api.post("/api/auth/logout", headers=headers).status_code, 204
        )
        self.assertEqual(self.api.get("/api/events", headers=headers).status_code, 401)

    def test_role_cannot_be_supplied(self):
        self.assertEqual(
            self.api.post(
                "/api/auth/register", json=dict(credentials, admin=True)
            ).status_code,
            422,
        )


import sqlite3
from contextlib import closing

event = dict(
    code="N1",
    name="Night Shift",
    venue="Hall",
    category="Music",
    starts="2099-03-10T20:00:00+05:30",
    price=10.25,
    seats=2,
)
events = "/api/events"


class Shows(Fixture):
    def setUp(self):
        super().setUp()
        self.staff = self.account("staff@example.org")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE users SET admin=1")
        self.fan = self.account()
        self.api.headers.update(self.staff)
        r = self.api.post(events, json=event)
        self.assertEqual(r.status_code, 201, r.text)
        self.url = events + "/" + str(r.json()["id"])

    def test_permissions(self):
        self.assertEqual(
            self.api.get(
                events, headers={"Authorization": "Bearer invalid"}
            ).status_code,
            401,
        )
        self.api.headers.update(self.fan)
        for method, path, data in [
            ("post", events, event),
            ("put", self.url, event),
            ("delete", self.url, None),
            ("post", self.url + "/add-seats", {"seats": 1}),
        ]:
            self.assertEqual(self.api.request(method, path, json=data).status_code, 403)

    def test_codes_and_edit(self):
        self.assertEqual(
            self.api.post(events, json=dict(event, code="n1")).status_code, 409
        )
        other = self.api.post(events, json=dict(event, code="B")).json()
        self.assertEqual(
            self.api.put(events + "/" + str(other["id"]), json=event).status_code, 409
        )
        self.assertEqual(
            self.api.put(self.url, json=dict(event, name="New")).json()["name"], "New"
        )
        self.assertEqual(
            self.api.post(self.url + "/add-seats", json={"seats": 4}).json()["seats"], 6
        )
        self.assertEqual(self.api.delete(self.url).status_code, 204)

    def test_filters(self):
        search = events + "/search"
        params = dict(
            name="night",
            venue="hall",
            category="Music",
            start="2099-03-10",
            end="2099-03-10",
            minimum=10.25,
            maximum=10.25,
        )
        self.assertEqual(len(self.api.get(search, params=params).json()), 1)
        for key, value in dict(
            name="x",
            venue="x",
            category="x",
            start="2100-01-01",
            end="2000-01-01",
            minimum=11,
            maximum=10,
        ).items():
            self.assertEqual(self.api.get(search, params={key: value}).json(), [])

    def book(self, n):
        return self.api.post(self.url + "/book", headers=self.fan, json={"tickets": n})

    def seats(self):
        return self.api.get(events).json()[0]["seats"]

    def test_invalid_quantity(self):
        for n in [0, -1, True, "2", 1.5, None, 3]:
            self.assertIn(self.book(n).status_code, [409, 422])
            self.assertEqual(self.seats(), 2)

    def test_race(self):
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(
                sorted(r.status_code for r in pool.map(self.book, [2, 2])), [201, 409]
            )
        self.assertEqual(self.seats(), 0)

    def test_receipt_and_return(self):
        receipt = self.book(2).json()
        self.assertEqual(self.seats(), 0)
        self.assertEqual(self.api.delete(self.url).status_code, 409)
        self.assertEqual(
            self.api.put(self.url, json=dict(event, price=99, seats=0)).status_code, 200
        )
        mine = "/api/bookings/me"
        self.assertEqual(self.api.get(mine).json(), [])
        self.assertEqual(self.api.get(mine, headers=self.fan).json()[0]["total"], 20.5)
        cancel = f"/api/bookings/{receipt['id']}/cancel"
        self.assertEqual(self.api.post(cancel).status_code, 403)
        self.assertEqual(self.seats(), 0)
        self.assertEqual(
            self.api.post(cancel, headers=self.fan).json()["status"], "cancelled"
        )
        self.assertEqual(self.api.post(cancel, headers=self.fan).status_code, 409)
        self.assertEqual(self.seats(), 2)

    def test_started(self):
        receipt = self.book(1).json()
        from unittest.mock import patch

        with patch("backend.clock.now", return_value=4200000000):
            self.assertEqual(self.api.get(events).json(), [])
            self.assertEqual(self.book(1).status_code, 409)
            self.assertEqual(
                self.api.post(
                    f"/api/bookings/{receipt['id']}/cancel", headers=self.fan
                ).status_code,
                409,
            )

    def test_stale_admin_and_missing_records(self):
        self.book(1)
        self.assertEqual(self.api.put(self.url, json=event).status_code, 409)
        self.assertEqual(self.seats(), 1)
        self.assertEqual(self.api.delete(events + "/999").status_code, 404)
        self.assertEqual(
            self.api.post(events + "/999/book", json={"tickets": 1}).status_code, 404
        )
        self.assertEqual(self.api.post("/api/bookings/999/cancel").status_code, 404)

    def test_invalid_seats_and_prices(self):
        for seats in (0, True, -5, 2.2):
            self.assertEqual(
                self.api.post(
                    self.url + "/add-seats", json={"seats": seats}
                ).status_code,
                422,
            )
        for price in (-1, "3.001"):
            self.assertEqual(
                self.api.put(self.url, json=dict(event, price=price)).status_code, 422
            )
        self.assertEqual(self.seats(), 2)

    def test_cancel_race(self):
        from concurrent.futures import ThreadPoolExecutor

        booking = self.book(2).json()

        def cancel(_):
            return self.api.post(
                f"/api/bookings/{booking['id']}/cancel", headers=self.fan
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(cancel, range(2))), [200, 409])
        self.assertEqual(self.seats(), 2)

    def test_unsold_event_cannot_lose_added_seats(self):
        self.api.post(self.url + "/add-seats", json={"seats": 5}).raise_for_status()
        result = self.api.put(self.url, json=dict(event, name="Revised"))
        self.assertEqual(result.status_code, 409)
        self.assertEqual(self.seats(), 7)
        self.assertEqual(self.api.get(events).json()[0]["name"], event["name"])

    def test_logout_leaves_other_session_active(self):
        second = self.api.post("/api/auth/login", json=credentials).json()
        self.api.post("/api/auth/logout", headers=self.fan).raise_for_status()
        self.assertEqual(self.api.get(events, headers=self.fan).status_code, 401)
        headers = {"Authorization": "Bearer " + second["token"]}
        self.assertEqual(self.api.get(events, headers=headers).status_code, 200)

    def test_failed_receipt_rolls_back_inventory(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TRIGGER fail_receipt BEFORE INSERT ON bookings
                          BEGIN SELECT RAISE(ABORT, 'receipt failed'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "receipt failed"):
            self.book(1)
        self.assertEqual(self.seats(), 2)
        self.assertEqual(self.api.get("/api/bookings/me", headers=self.fan).json(), [])

    def test_concurrent_retry_and_changed_payload(self):
        from concurrent.futures import ThreadPoolExecutor

        headers = {**self.fan, "Idempotency-Key": "retry-1"}

        def purchase(count):
            return self.api.post(self.url + "/book", json={"tickets": count}, headers=headers)

        with ThreadPoolExecutor(2) as pool:
            first, retry = pool.map(purchase, [1, 1])
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json(), retry.json())
        self.assertEqual(self.seats(), 1)
        self.assertEqual(purchase(2).status_code, 409)
        self.assertEqual(len(self.api.get("/api/bookings/me", headers=self.fan).json()), 1)
        second_buyer = self.account("second-buyer@example.org")
        other = self.api.post(
            self.url + "/book",
            json={"tickets": 1},
            headers={**second_buyer, "Idempotency-Key": "retry-1"},
        )
        self.assertEqual(other.status_code, 201)
        self.assertNotEqual(first.json()["id"], other.json()["id"])
        history = self.api.get("/api/bookings/me", headers=second_buyer).json()
        self.assertEqual([row["id"] for row in history], [other.json()["id"]])
        self.assertEqual(self.api.get("/api/bookings/me").json(), [])
        self.assertEqual(self.seats(), 0)

    def test_capacity_reserves_room_for_cancellations(self):
        add = self.url + "/add-seats"
        order = self.book(1).json()
        self.api.post(add, json={"seats": 999_998}).raise_for_status()
        self.assertEqual(self.seats(), 999_999)
        self.assertEqual(self.api.post(add, json={"seats": 1}).status_code, 409)
        self.assertEqual(self.seats(), 999_999)

        cancel = f"/api/bookings/{order['id']}/cancel"
        self.api.post(cancel, headers=self.fan).raise_for_status()
        self.assertEqual(self.seats(), 1_000_000)
        self.assertEqual(self.api.post(add, json={"seats": 1}).status_code, 409)
        self.assertEqual(self.seats(), 1_000_000)

    def test_concurrent_additions_respect_capacity(self):
        from concurrent.futures import ThreadPoolExecutor

        def add(count):
            return self.api.post(self.url + "/add-seats", json={"seats": count})

        add(999_997).raise_for_status()
        with ThreadPoolExecutor(2) as pool:
            statuses = sorted(response.status_code for response in pool.map(add, [1, 1]))
        self.assertEqual(statuses, [200, 409])
        self.assertEqual(self.seats(), 1_000_000)

    def test_invalid_receipts_rejected_by_database(self):
        self.book(1)
        with closing(sqlite3.connect(self.path)) as db:
            for sql in ("UPDATE bookings SET tickets=0", "UPDATE bookings SET status='other'"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)

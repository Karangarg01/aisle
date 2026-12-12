import unittest, tempfile
from fastapi.testclient import TestClient
from main import create_app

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

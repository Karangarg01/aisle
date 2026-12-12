import unittest, tempfile
from fastapi.testclient import TestClient
from main import create_app

credentials = dict(email="fan@example.org", password="passphrase")


class API(unittest.TestCase):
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

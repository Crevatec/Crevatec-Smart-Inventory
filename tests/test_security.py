"""Security regression tests for authenticated deployments."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from webapp.main import create_app


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "secure.db"
        self.client = TestClient(create_app(self.db, auth_required=True, secret_key="test-secret-key-with-sufficient-randomness"))

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def bootstrap_admin(self):
        response = self.client.post("/api/users", json={"username": "admin", "password": "a-very-long-secure-password", "role": "STAFF"})
        self.assertEqual(response.status_code, 201, response.text)
        login = self.client.post("/api/auth/login", json={"username": "admin", "password": "a-very-long-secure-password"})
        self.assertEqual(login.status_code, 200, login.text)
        return login.json()["access_token"]

    def test_protected_api_rejects_anonymous_request(self):
        response = self.client.get("/api/products")
        self.assertEqual(response.status_code, 401)

    def test_login_issues_token_and_protected_api_accepts_it(self):
        token = self.bootstrap_admin()
        response = self.client.get("/api/products", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 200, response.text)

    def test_logout_revokes_token(self):
        token = self.bootstrap_admin()
        headers = {"Authorization": f"Bearer {token}"}
        self.assertEqual(self.client.post("/api/auth/logout", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/products", headers=headers).status_code, 401)

    def test_staff_role_is_read_only(self):
        admin_token = self.bootstrap_admin()
        headers = {"Authorization": f"Bearer {admin_token}"}
        create = self.client.post("/api/users", headers=headers, json={"username": "staff", "password": "another-long-secure-password", "role": "STAFF"})
        self.assertEqual(create.status_code, 201, create.text)
        login = self.client.post("/api/auth/login", json={"username": "staff", "password": "another-long-secure-password"})
        staff_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        self.assertEqual(self.client.get("/api/products", headers=staff_headers).status_code, 200)
        self.assertEqual(self.client.post("/api/products", headers=staff_headers, json={"sku":"X1","name":"Blocked"}).status_code, 403)

    def test_bad_login_is_rejected_and_setup_is_one_time(self):
        self.bootstrap_admin()
        self.assertEqual(self.client.post("/api/auth/login", json={"username":"admin","password":"wrong-password"}).status_code, 401)
        self.assertEqual(self.client.post("/api/users", json={"username":"second","password":"a-very-long-secure-password"}).status_code, 401)


if __name__ == "__main__":
    unittest.main()

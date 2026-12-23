from tests.base import BaseTestCase


class AuthTests(BaseTestCase):
    def test_register_returns_token_and_user(self):
        r = self.client.post("/api/auth/register", json={"username": "alice", "password": "secret1"})
        self.assertEqual(r.status_code, 201)
        body = r.json()
        self.assertTrue(body["token"])
        self.assertEqual(body["user"]["username"], "alice")

    def test_register_duplicate_username_400(self):
        self.register("alice")
        r = self.client.post("/api/auth/register", json={"username": "alice", "password": "secret1"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "用户名已存在")

    def test_register_rejects_short_password(self):
        r = self.client.post("/api/auth/register", json={"username": "bob", "password": "123"})
        self.assertEqual(r.status_code, 422)

    def test_login_wrong_password_401(self):
        self.register("alice")
        r = self.client.post("/api/auth/login", json={"username": "alice", "password": "wrong1"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.json()["detail"], "用户名或密码错误")

    def test_login_success(self):
        self.register("alice")
        r = self.client.post("/api/auth/login", json={"username": "alice", "password": "secret1"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["token"])

    def test_me_requires_token_401(self):
        r = self.client.get("/api/auth/me")
        self.assertEqual(r.status_code, 401)

    def test_me_returns_current_user(self):
        self.register("alice")
        r = self.client.get("/api/auth/me", headers=self.auth_headers())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["username"], "alice")

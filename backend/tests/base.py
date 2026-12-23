import os
import unittest

_DB_USER = os.environ.get("TEST_DB_USER", "root")
_DB_PASSWORD = os.environ.get("TEST_DB_PASSWORD", "")
os.environ["DATABASE_URL"] = (
    f"mysql+pymysql://{_DB_USER}:{_DB_PASSWORD}@127.0.0.1:3306/deepseek_chat_test?charset=utf8mb4"
)
os.environ.setdefault("DEEPSEEK_API_KEY", "test-key")
os.environ.setdefault("JWT_SECRET", "test-secret")

import pymysql
from fastapi.testclient import TestClient

from app.database import SCHEMA, get_connection
from app.main import app


def _ensure_test_db() -> None:
    conn = pymysql.connect(host="127.0.0.1", port=3306, user=_DB_USER, password=_DB_PASSWORD)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE DATABASE IF NOT EXISTS deepseek_chat_test CHARACTER SET utf8mb4")
    finally:
        conn.close()


def _reset_schema() -> None:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS = 0")
            for table in ("messages", "conversations", "users"):
                cur.execute(f"DROP TABLE IF EXISTS {table}")
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")
            for statement in SCHEMA:
                cur.execute(statement)
    finally:
        conn.close()


class BaseTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _ensure_test_db()

    def setUp(self):
        _reset_schema()
        self.client = TestClient(app)

    def register(self, username: str = "alice", password: str = "secret1") -> dict:
        r = self.client.post("/api/auth/register", json={"username": username, "password": password})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def auth_headers(self, username: str = "alice", password: str = "secret1") -> dict:
        r = self.client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": "Bearer " + r.json()["token"]}

    def create_conversation(self, headers: dict) -> int:
        r = self.client.post("/api/conversations", json={}, headers=headers)
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["id"]

import json

from app.database import get_connection
from tests.base import BaseTestCase


class ConversationTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.register("alice")
        self.headers = self.auth_headers("alice")

    def test_create_conversation_default_title(self):
        r = self.client.post("/api/conversations", json={}, headers=self.headers)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["title"], "新对话")
        self.assertEqual(r.json()["model"], "deepseek-flash")

    def test_list_conversations_newest_first(self):
        first = self.create_conversation(self.headers)
        second = self.create_conversation(self.headers)
        self.client.patch(f"/api/conversations/{first}", json={"title": "最近更新"}, headers=self.headers)
        ids = [c["id"] for c in self.client.get("/api/conversations", headers=self.headers).json()]
        self.assertEqual(ids[0], first)
        self.assertIn(second, ids)

    def test_rename_conversation(self):
        cid = self.create_conversation(self.headers)
        r = self.client.patch(f"/api/conversations/{cid}", json={"title": "旅行规划"}, headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["title"], "旅行规划")

    def test_update_model_persists(self):
        cid = self.create_conversation(self.headers)
        r = self.client.patch(f"/api/conversations/{cid}", json={"model": "deepseek-v4-pro"}, headers=self.headers)
        self.assertEqual(r.status_code, 200)
        listed = self.client.get("/api/conversations", headers=self.headers).json()
        self.assertEqual(listed[0]["model"], "deepseek-v4-pro")

    def test_update_rejects_unknown_model_400(self):
        cid = self.create_conversation(self.headers)
        r = self.client.patch(f"/api/conversations/{cid}", json={"model": "gpt-4"}, headers=self.headers)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "不支持的模型")

    def test_rename_rejects_blank_title_400(self):
        cid = self.create_conversation(self.headers)
        r = self.client.patch(f"/api/conversations/{cid}", json={"title": "   "}, headers=self.headers)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "标题不能为空")

    def test_delete_conversation_cascades_messages(self):
        cid = self.create_conversation(self.headers)
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content) VALUES (%s, 'user', 'hi')", (cid,)
            )
        conn.close()
        r = self.client.delete(f"/api/conversations/{cid}", headers=self.headers)
        self.assertEqual(r.status_code, 204)
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM messages WHERE conversation_id = %s", (cid,))
            self.assertEqual(cur.fetchone()["n"], 0)
        conn.close()

    def test_cannot_access_other_users_conversation(self):
        cid = self.create_conversation(self.headers)
        self.register("bob")
        bob = self.auth_headers("bob")
        self.assertEqual(self.client.get(f"/api/conversations/{cid}/messages", headers=bob).status_code, 404)
        self.assertEqual(
            self.client.patch(f"/api/conversations/{cid}", json={"title": "x"}, headers=bob).status_code, 404
        )
        self.assertEqual(self.client.delete(f"/api/conversations/{cid}", headers=bob).status_code, 404)

    def test_messages_list_returns_saved_fields(self):
        cid = self.create_conversation(self.headers)
        annotations = [{"type": "url_citation", "url_citation": {"url": "https://example.com", "title": "示例"}}]
        tool_calls = [{"index": 0, "reasoning_content": "", "calls": []}]
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, reasoning_content, annotations, server_tool_calls, model) "
                "VALUES (%s, 'assistant', '答', '想', %s, %s, 'deepseek-flash')",
                (cid, json.dumps(annotations, ensure_ascii=False), json.dumps(tool_calls)),
            )
        conn.close()
        msgs = self.client.get(f"/api/conversations/{cid}/messages", headers=self.headers).json()
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["reasoning_content"], "想")
        self.assertEqual(msgs[0]["annotations"], annotations)
        self.assertEqual(msgs[0]["server_tool_calls"], tool_calls)

import asyncio
import json
from datetime import datetime

from app.database import get_connection
from app.routers import chat as chat_router
from app.services.deepseek import DeepSeekStreamError
from tests.base import BaseTestCase


def make_fake_stream(events, captured):
    async def fake_stream(messages, model, thinking, web_search):
        captured.append({"messages": messages, "model": model, "thinking": thinking, "web_search": web_search})
        for event, data in events:
            yield event, data

    return fake_stream


class ChatTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.register("alice")
        self.headers = self.auth_headers("alice")
        self.cid = self.create_conversation(self.headers)

    def _patch_stream(self, events, captured):
        original = chat_router.stream_chat
        chat_router.stream_chat = make_fake_stream(events, captured)
        self.addCleanup(setattr, chat_router, "stream_chat", original)

    def _db_messages(self):
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM messages WHERE conversation_id = %s ORDER BY id", (self.cid,))
                return cur.fetchall()
        finally:
            conn.close()

    def test_chat_stream_emits_events_and_saves_assistant(self):
        annotations = [
            {"type": "url_citation", "url_citation": {"url": "https://example.com", "title": "示例", "start_index": 0, "end_index": 2}}
        ]
        tool_calls = [{"index": 0, "reasoning_content": "", "calls": []}]
        self._patch_stream(
            [
                ("reasoning", {"delta": "想一想"}),
                ("content", {"delta": "你好"}),
                ("annotations", {"annotations": annotations}),
                ("tool_calls", {"server_tool_calls": tool_calls}),
            ],
            [],
        )
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "你好", "model": "deepseek-flash"},
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("text/event-stream"))
        for event in ("event: reasoning", "event: content", "event: message", "event: done"):
            self.assertIn(event, r.text)
        msgs = self._db_messages()
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant"])
        assistant = msgs[1]
        self.assertEqual(assistant["content"], "你好")
        self.assertEqual(assistant["reasoning_content"], "想一想")
        self.assertEqual(assistant["model"], "deepseek-flash")
        self.assertIsNotNone(assistant["annotations"])
        self.assertIsNotNone(assistant["server_tool_calls"])

    def test_chat_stream_passes_flags_to_upstream(self):
        captured = []
        self._patch_stream([("content", {"delta": "ok"})], captured)
        r = self.client.post(
            "/api/chat/stream",
            json={
                "conversation_id": self.cid,
                "content": "你好",
                "model": "deepseek-v4-pro",
                "thinking": True,
                "web_search": False,
            },
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200)
        call = captured[0]
        self.assertEqual(call["model"], "deepseek-v4-pro")
        self.assertTrue(call["thinking"])
        self.assertFalse(call["web_search"])
        self.assertEqual(call["messages"][-1], {"role": "user", "content": "你好"})

    def test_chat_stream_upstream_error_emits_error_and_saves_partial(self):
        async def failing_stream(messages, model, thinking, web_search):
            yield "content", {"delta": "部分"}
            raise DeepSeekStreamError("上游错误")

        original = chat_router.stream_chat
        chat_router.stream_chat = failing_stream
        self.addCleanup(setattr, chat_router, "stream_chat", original)

        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "你好"},
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("event: error", r.text)
        self.assertIn("上游错误", r.text)
        self.assertIn("event: message", r.text)
        self.assertIn("event: done", r.text)
        assistant = self._db_messages()[-1]
        self.assertEqual(assistant["content"], "部分")

    def test_chat_stream_client_disconnect_saves_partial(self):
        async def two_part_stream(messages, model, thinking, web_search):
            yield "content", {"delta": "第一段"}
            yield "content", {"delta": "第二段"}

        original = chat_router.stream_chat
        chat_router.stream_chat = two_part_stream
        self.addCleanup(setattr, chat_router, "stream_chat", original)

        async def run():
            gen = chat_router.event_generator(
                self.cid, "deepseek-flash", False, False, [{"role": "user", "content": "你好"}]
            )
            first = await gen.__anext__()
            await gen.aclose()
            return first

        first = asyncio.run(run())
        self.assertIn("第一段", first)
        assistant = self._db_messages()[-1]
        self.assertEqual(assistant["role"], "assistant")
        self.assertEqual(assistant["content"], "第一段")

    def test_chat_rejects_blank_content_400(self):
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "   "},
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "消息不能为空")

    def test_chat_rejects_unknown_model_400(self):
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "你好", "model": "x"},
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "不支持的模型")

    def test_chat_rejects_other_users_conversation_404(self):
        self.register("bob")
        bob = self.auth_headers("bob")
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "你好"},
            headers=bob,
        )
        self.assertEqual(r.status_code, 404)

    def test_chat_auto_title_from_first_message(self):
        captured = []
        self._patch_stream([("content", {"delta": "好的"})], captured)
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "今天北京天气怎么样"},
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("今天北京天气怎么样", r.text)
        convs = self.client.get("/api/conversations", headers=self.headers).json()
        self.assertEqual(convs[0]["title"], "今天北京天气怎么样")

    def test_chat_history_includes_prior_messages(self):
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, reasoning_content) VALUES (%s, 'user', '之前的问题', NULL)",
                (self.cid,),
            )
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, reasoning_content) VALUES (%s, 'assistant', '之前的回答', '之前的思考')",
                (self.cid,),
            )
        conn.close()
        captured = []
        self._patch_stream([("content", {"delta": "ok"})], captured)
        self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "继续", "web_search": True},
            headers=self.headers,
        )
        history = captured[0]["messages"]
        self.assertEqual(history[0]["role"], "system")
        self.assertIn(datetime.now().strftime("%Y-%m-%d"), history[0]["content"])
        self.assertEqual(history[1], {"role": "user", "content": "之前的问题"})
        self.assertEqual(history[2]["role"], "assistant")
        self.assertEqual(history[2]["reasoning_content"], "之前的思考")
        self.assertEqual(history[-1], {"role": "user", "content": "继续"})

    def test_chat_web_search_rejects_non_flash_model_400(self):
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "今天天气", "model": "deepseek-v4-pro", "web_search": True},
            headers=self.headers,
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "联网搜索仅支持 deepseek-flash 模型")

    def test_chat_rejects_unauthenticated_401(self):
        r = self.client.post(
            "/api/chat/stream",
            json={"conversation_id": self.cid, "content": "你好"},
        )
        self.assertEqual(r.status_code, 401)

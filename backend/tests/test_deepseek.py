import unittest

from app.services.deepseek import build_upstream_payload, translate_chunk


class DeepSeekServiceTests(unittest.TestCase):
    def test_build_payload_thinking_and_search(self):
        payload = build_upstream_payload([{"role": "user", "content": "hi"}], "deepseek-flash", True, True)
        self.assertEqual(payload["model"], "deepseek-flash")
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["thinking"], {"type": "enabled"})
        self.assertEqual(payload["reasoning_effort"], "high")
        self.assertEqual(payload["tools"], [{"type": "deepseek_web_search"}])

    def test_build_payload_disables_thinking(self):
        payload = build_upstream_payload([{"role": "user", "content": "hi"}], "deepseek-flash", False, False)
        self.assertEqual(payload["thinking"], {"type": "disabled"})
        self.assertNotIn("reasoning_effort", payload)
        self.assertNotIn("tools", payload)

    def test_translate_chunk_reasoning_and_content(self):
        self.assertEqual(
            translate_chunk({"choices": [{"delta": {"reasoning_content": "想", "content": None}}]}),
            [("reasoning", {"delta": "想"})],
        )
        self.assertEqual(
            translate_chunk({"choices": [{"delta": {"content": "答"}}]}),
            [("content", {"delta": "答"})],
        )

    def test_translate_chunk_search_events(self):
        call = {"index": 0, "id": "s1", "type": "deepseek_web_search", "action": {"type": "search", "queries": ["q"]}}
        started = {"choices": [{"delta": {}, "server_tool_event": {"type": "call_started", "step": 0, "call": call}}]}
        self.assertEqual(translate_chunk(started), [("search", {"type": "call_started", "call": call})])
        completed = {
            "choices": [
                {
                    "delta": {},
                    "server_tool_event": {
                        "type": "call_completed",
                        "step": 0,
                        "call": {"index": 0, "id": "s1", "status": "completed", "sources": []},
                    },
                }
            ]
        }
        self.assertEqual(translate_chunk(completed)[0][0], "search")

    def test_translate_chunk_ignores_step_reasoning_done(self):
        chunk = {"choices": [{"delta": {}, "server_tool_event": {"type": "step_reasoning_done", "step": 0}}]}
        self.assertEqual(translate_chunk(chunk), [])

    def test_translate_chunk_annotations_and_tool_calls(self):
        annotations = [{"type": "url_citation", "url_citation": {"url": "https://example.com", "title": "示例"}}]
        tool_calls = [{"index": 0, "reasoning_content": "", "calls": []}]
        chunk = {"choices": [{"delta": {"annotations": annotations, "server_tool_calls": tool_calls}}]}
        self.assertEqual(
            translate_chunk(chunk),
            [
                ("annotations", {"annotations": annotations}),
                ("tool_calls", {"server_tool_calls": tool_calls}),
            ],
        )

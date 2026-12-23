import json
from typing import AsyncIterator

import httpx

from ..config import settings


class DeepSeekStreamError(Exception):
    pass


def build_upstream_payload(
    messages: list[dict], model: str, thinking: bool, web_search: bool
) -> dict:
    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": True,
        "thinking": {"type": "enabled" if thinking else "disabled"},
    }
    if thinking:
        payload["reasoning_effort"] = "high"
    if web_search:
        payload["tools"] = [{"type": "deepseek_web_search"}]
    return payload


def translate_chunk(chunk: dict) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    choices = chunk.get("choices") or []
    if not choices:
        return events
    choice = choices[0]
    delta = choice.get("delta") or {}

    reasoning = delta.get("reasoning_content")
    if reasoning:
        events.append(("reasoning", {"delta": reasoning}))
    content = delta.get("content")
    if content:
        events.append(("content", {"delta": content}))

    tool_event = choice.get("server_tool_event")
    if tool_event and tool_event.get("type") in ("call_started", "call_completed"):
        events.append(("search", {"type": tool_event["type"], "call": tool_event.get("call", {})}))

    annotations = delta.get("annotations")
    if annotations:
        events.append(("annotations", {"annotations": annotations}))
    server_tool_calls = delta.get("server_tool_calls")
    if server_tool_calls:
        events.append(("tool_calls", {"server_tool_calls": server_tool_calls}))
    return events


async def stream_chat(
    messages: list[dict], model: str, thinking: bool, web_search: bool
) -> AsyncIterator[tuple[str, dict]]:
    payload = build_upstream_payload(messages, model, thinking, web_search)
    url = settings.deepseek_base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(120.0, connect=10.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    body = (await response.aread()).decode("utf-8", "replace")
                    raise DeepSeekStreamError(
                        f"上游接口错误 {response.status_code}: {body[:200]}"
                    )
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        if data == "[DONE]":
                            break
                        continue
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    for event, event_data in translate_chunk(chunk):
                        yield event, event_data
    except DeepSeekStreamError:
        raise
    except Exception as exc:
        raise DeepSeekStreamError(str(exc))

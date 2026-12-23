import json
from datetime import datetime
from typing import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..auth import get_current_user
from ..database import get_connection
from ..schemas import ChatRequest
from ..services.deepseek import DeepSeekStreamError, stream_chat
from .conversations import ALLOWED_MODELS

router = APIRouter(prefix="/api/chat", tags=["chat"])


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_history(messages: list[dict], web_search: bool) -> list[dict]:
    today = datetime.now().strftime("%Y-%m-%d")
    history = [{"role": "system", "content": f"当前日期是 {today}。请以该日期为准进行联网搜索和回答。"}]
    for m in messages:
        item = {"role": m["role"], "content": m["content"]}
        if web_search and m["role"] == "assistant":
            item["reasoning_content"] = m.get("reasoning_content") or ""
        history.append(item)
    return history


def _load_messages(conn, conversation_id: int) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT role, content, reasoning_content FROM messages WHERE conversation_id = %s ORDER BY id ASC",
            (conversation_id,),
        )
        return cur.fetchall()


async def event_generator(
    conversation_id: int,
    model: str,
    thinking: bool,
    web_search: bool,
    history: list[dict],
) -> AsyncIterator[str]:
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    annotations = None
    tool_calls = None
    saved: tuple | None = None

    try:
        async for event, data in stream_chat(history, model, thinking, web_search):
            if event == "reasoning":
                reasoning_parts.append(data["delta"])
            elif event == "content":
                content_parts.append(data["delta"])
            elif event == "annotations":
                annotations = data["annotations"]
            elif event == "tool_calls":
                tool_calls = data["server_tool_calls"]
            yield sse(event, data)
    except DeepSeekStreamError as exc:
        yield sse("error", {"detail": str(exc)})
    except Exception as exc:
        yield sse("error", {"detail": f"生成失败: {exc}"})
    finally:
        try:
            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO messages (conversation_id, role, content, reasoning_content, annotations, server_tool_calls, model) "
                        "VALUES (%s, 'assistant', %s, %s, %s, %s, %s)",
                        (
                            conversation_id,
                            "".join(content_parts),
                            "".join(reasoning_parts) or None,
                            json.dumps(annotations, ensure_ascii=False) if annotations else None,
                            json.dumps(tool_calls, ensure_ascii=False) if tool_calls else None,
                            model,
                        ),
                    )
                    message_id = cur.lastrowid
                    cur.execute(
                        "UPDATE conversations SET model = %s, updated_at = NOW(6) WHERE id = %s",
                        (model, conversation_id),
                    )
                    cur.execute("SELECT title FROM conversations WHERE id = %s", (conversation_id,))
                    row = cur.fetchone()
                saved = (message_id, row["title"] if row else "新对话")
            finally:
                conn.close()
        except Exception:
            saved = None

    if saved is not None:
        yield sse("message", {"id": saved[0], "conversation_id": conversation_id, "title": saved[1]})
    yield sse("done", {})


@router.post("/stream")
async def chat_stream(body: ChatRequest, user: dict = Depends(get_current_user)):
    if body.model not in ALLOWED_MODELS:
        raise HTTPException(status_code=400, detail="不支持的模型")
    if body.web_search and body.model != "deepseek-flash":
        raise HTTPException(status_code=400, detail="联网搜索仅支持 deepseek-flash 模型")
    content = body.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="消息不能为空")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title FROM conversations WHERE id = %s AND user_id = %s",
                (body.conversation_id, user["id"]),
            )
            conv = cur.fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="会话不存在")

        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (conversation_id, role, content, model) VALUES (%s, 'user', %s, %s)",
                (body.conversation_id, content, body.model),
            )
            title = conv["title"]
            if title == "新对话":
                title = content[:30]
                cur.execute(
                    "UPDATE conversations SET title = %s, model = %s, updated_at = NOW(6) WHERE id = %s",
                    (title, body.model, body.conversation_id),
                )
            else:
                cur.execute(
                    "UPDATE conversations SET model = %s, updated_at = NOW(6) WHERE id = %s",
                    (body.model, body.conversation_id),
                )
        rows = _load_messages(conn, body.conversation_id)
    finally:
        conn.close()

    history = build_history(rows, body.web_search)
    return StreamingResponse(
        event_generator(body.conversation_id, body.model, body.thinking, body.web_search, history),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

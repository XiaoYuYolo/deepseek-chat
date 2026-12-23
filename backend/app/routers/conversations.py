import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response

from ..auth import get_current_user
from ..database import get_connection
from ..schemas import ConversationCreate, ConversationOut, ConversationUpdate, MessageOut

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

ALLOWED_MODELS = {"deepseek-flash", "deepseek-v4-pro"}


def _fmt_dt(value) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if isinstance(value, datetime) else str(value)


def _row_to_conversation(row: dict) -> ConversationOut:
    return ConversationOut(
        id=row["id"], title=row["title"], model=row["model"], updated_at=_fmt_dt(row["updated_at"])
    )


def _get_owned(conn, conversation_id: int, user_id: int) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, title, model, updated_at FROM conversations WHERE id = %s AND user_id = %s",
            (conversation_id, user_id),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="会话不存在")
    return row


@router.get("", response_model=list[ConversationOut])
def list_conversations(user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title, model, updated_at FROM conversations WHERE user_id = %s ORDER BY updated_at DESC, id DESC",
                (user["id"],),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return [_row_to_conversation(r) for r in rows]


@router.post("", status_code=201, response_model=ConversationOut)
def create_conversation(body: ConversationCreate, user: dict = Depends(get_current_user)):
    title = (body.title or "").strip() or "新对话"
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO conversations (user_id, title) VALUES (%s, %s)", (user["id"], title)
            )
            new_id = cur.lastrowid
        row = _get_owned(conn, new_id, user["id"])
    finally:
        conn.close()
    return _row_to_conversation(row)


@router.patch("/{conversation_id}", response_model=ConversationOut)
def update_conversation(
    conversation_id: int, body: ConversationUpdate, user: dict = Depends(get_current_user)
):
    conn = get_connection()
    try:
        _get_owned(conn, conversation_id, user["id"])
        updates = []
        params = []
        if body.title is not None:
            title = body.title.strip()
            if not title:
                raise HTTPException(status_code=400, detail="标题不能为空")
            updates.append("title = %s")
            params.append(title)
        if body.model is not None:
            if body.model not in ALLOWED_MODELS:
                raise HTTPException(status_code=400, detail="不支持的模型")
            updates.append("model = %s")
            params.append(body.model)
        if updates:
            updates.append("updated_at = NOW(6)")
            params.extend([conversation_id, user["id"]])
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE conversations SET {', '.join(updates)} WHERE id = %s AND user_id = %s",
                    params,
                )
        row = _get_owned(conn, conversation_id, user["id"])
    finally:
        conn.close()
    return _row_to_conversation(row)


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        _get_owned(conn, conversation_id, user["id"])
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM conversations WHERE id = %s AND user_id = %s", (conversation_id, user["id"])
            )
    finally:
        conn.close()
    return Response(status_code=204)


def _row_to_message(row: dict) -> MessageOut:
    annotations = row["annotations"]
    tool_calls = row["server_tool_calls"]
    if isinstance(annotations, str):
        annotations = json.loads(annotations)
    if isinstance(tool_calls, str):
        tool_calls = json.loads(tool_calls)
    return MessageOut(
        id=row["id"],
        role=row["role"],
        content=row["content"],
        reasoning_content=row["reasoning_content"],
        annotations=annotations,
        server_tool_calls=tool_calls,
        model=row["model"],
        created_at=_fmt_dt(row["created_at"]),
    )


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(conversation_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        _get_owned(conn, conversation_id, user["id"])
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, role, content, reasoning_content, annotations, server_tool_calls, model, created_at "
                "FROM messages WHERE conversation_id = %s ORDER BY id ASC",
                (conversation_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return [_row_to_message(r) for r in rows]

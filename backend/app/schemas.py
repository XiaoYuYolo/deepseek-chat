from typing import Optional

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, max_length=72)


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str


class TokenResponse(BaseModel):
    token: str
    user: UserOut


class ConversationCreate(BaseModel):
    title: Optional[str] = None


class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    model: Optional[str] = None


class ConversationOut(BaseModel):
    id: int
    title: str
    model: str
    updated_at: str


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    reasoning_content: Optional[str] = None
    annotations: Optional[list] = None
    server_tool_calls: Optional[list] = None
    model: Optional[str] = None
    created_at: str


class ChatRequest(BaseModel):
    conversation_id: int
    content: str = Field(min_length=1)
    model: str = "deepseek-flash"
    thinking: bool = False
    web_search: bool = False

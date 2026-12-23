# DeepSeek 聊天页面 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用 React + FastAPI + MySQL 实现仿 DeepSeek 网页版聊天应用，支持登录注册、SSE 流式对话、会话管理、深度思考、联网搜索、Markdown 流式渲染、模型切换，并以 gitflow + Docker compose 交付。

**Architecture:** Vite React SPA（Nginx 托管并反代 `/api`）→ FastAPI（JWT 认证、会话 CRUD、`POST /api/chat/stream` 自定义 SSE）→ MySQL 8；后端调用 DeepSeek 官方 API（`deepseek-flash` / `deepseek-v4-pro`，`thinking`、`tools: [{"type":"deepseek_web_search"}]`）。

**Tech Stack:** React 18 + TypeScript + Vite、FastAPI + SQLAlchemy 2 + PyMySQL + PyJWT + bcrypt + httpx、MySQL 8、Docker compose、pytest、vitest、react-markdown + remark-gfm + rehype-highlight。

**Spec:** `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`

## Global Constraints

- 前端 React（Vite + TypeScript），后端 FastAPI（Python 3.10），数据库 MySQL 8
- 模型白名单：`deepseek-flash`（显示 `DeepSeek-V4.1-Flash`）、`deepseek-v4-pro`（显示 `DeepSeek-V4-Pro`）
- `.env` 含密钥，禁止入库；仓库只提交 `.env.example`
- `main` 只经 PR 合入；所有开发在 `feature/*` → `dev`，禁止在 `main` 提交/推送
- 本地开发 MySQL：`root/root@127.0.0.1:3306`；测试库 `deepseek_chat_test`，开发库 `deepseek_chat`
- 官方 API 基址 `https://api.deepseek.com`，路径 `/chat/completions`
- 用户可见文案使用简体中文
- 后端测试命令：`cd backend && python -m pytest -q`；前端构建：`cd frontend && npm run build`；前端测试：`cd frontend && npm test`
- 每完成一个任务：提交到 feature 分支 → `git checkout dev && git merge --no-ff feature/<name>` → `git push origin dev` → 删除 feature 分支

## Review Focus

1. 流式生成中客户端断开（停止按钮）：后端应取消上游请求并在 `finally` 中保存已生成部分，不得抛未处理异常。→ Task 4 `test_chat_stream_client_disconnect_saves_partial`
2. 上游 API 失败（401/超时/断流）：SSE 发 `error` 事件、保存已生成部分、发 `message` 与 `done`，前端不卡在加载态。→ Task 4 `test_chat_stream_upstream_error_emits_error_and_saves_partial`
3. 越权访问他人会话（GET/PATCH/DELETE/messages/chat）：一律 404，不泄露存在性。→ Task 3 `test_cannot_access_other_users_conversation`、Task 4 `test_chat_rejects_other_users_conversation_404`
4. 空白消息：前端禁用发送，后端 400 `消息不能为空`。→ Task 4 `test_chat_rejects_blank_content_400`
5. 流式输出中途 Markdown 不完整（未闭合代码块）：渲染不抛错。→ Task 7 `Markdown.test.tsx`
6. 重复注册用户名 → 400；未登录/无效 token → 401。→ Task 2 `test_register_duplicate_username_400`、`test_me_requires_token_401`
7. 会话不属于用户/不存在、未知模型名 → 400/404。→ Task 3、Task 4

---

### Task 1: 仓库初始化、gitflow 与文档

**Files:**
- Create: `.env.example`、`README.md`、`docs/gitflow.md`（`.gitignore`、`docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`、本计划已存在）

**Interfaces:**
- Consumes: 无
- Produces: 本地 git 仓库（`main`、`dev`）、远程 `origin` = `https://github.com/XiaoYuYolo/deepseek-chat`、main 分支保护规则、`docs/gitflow.md`

- [ ] **Step 1: 写 `.env.example` 与 `README.md` 骨架**

`.env.example`：
```
DEEPSEEK_API_KEY=sk-your-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DATABASE_URL=mysql+pymysql://root:root@127.0.0.1:3306/deepseek_chat?charset=utf8mb4
JWT_SECRET=change-me-in-production
MYSQL_ROOT_PASSWORD=root
```

`README.md`：项目名、技术栈、本地运行、Docker 启动、目录结构、文档链接（`docs/superpowers/specs/`、`docs/superpowers/plans/`、`docs/gitflow.md`）。

- [ ] **Step 2: 初始化仓库并在 main 提交初始版本**

```bash
cd /c/Users/Lulu/Desktop/deepseek-chat
git init -b main
git add .gitignore .env.example README.md docs/
git commit -m "chore: 初始化项目仓库、规格与计划文档"
```

- [ ] **Step 3: 创建公开远程仓库并推送 main**

```bash
gh repo create XiaoYuYolo/deepseek-chat --public --source=. --remote=origin --push
```

- [ ] **Step 4: 配置 main 分支保护（规则集：禁止删除、禁止强推、必须 PR 合入）**

写入临时文件 `ruleset.json`（提交后删除或放入 `/tmp`）：
```json
{
  "name": "protect-main",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 0,
      "dismiss_stale_reviews_on_push": false,
      "require_code_owner_review": false,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false
    }}
  ]
}
```
```bash
gh api -X POST repos/XiaoYuYolo/deepseek-chat/rulesets --input /tmp/ruleset.json
gh api repos/XiaoYuYolo/deepseek-chat/rulesets --jq '.[].name'
```
Expected: 输出 `protect-main`。若规则集 API 返回 422，回退到经典保护：
```bash
gh api -X PUT repos/XiaoYuYolo/deepseek-chat/branches/main/protection \
  -H "Accept: application/vnd.github+json" --input /tmp/protection.json
```
（`protection.json`：`{"required_status_checks":null,"enforce_admins":true,"required_pull_request_reviews":null,"restrictions":null,"allow_force_pushes":false,"allow_deletions":false}`），并在 `docs/gitflow.md` 说明。

- [ ] **Step 5: 创建 dev 分支并推送**

```bash
git checkout -b dev && git push -u origin dev
```

- [ ] **Step 6: 创建 `docs/gitflow.md`（feature/docs 分支）**

```bash
git checkout -b feature/docs
```
`docs/gitflow.md` 内容：分支职责（`main` 受保护只经 PR、`dev` 集成、`feature/<task>` 从 dev 建、合回 dev 用 `--no-ff`）、任务分支清单、提交规范（`feat:`/`fix:`/`chore:`/`docs:`/`test:`）、合并与 PR 流程、规则集说明。

- [ ] **Step 7: 提交并合入 dev**

```bash
git add docs/gitflow.md && git commit -m "docs: 补充 gitflow 分支规范"
git checkout dev && git merge --no-ff feature/docs -m "merge: feature/docs 合入 dev" && git push origin dev
git branch -d feature/docs
```

---

### Task 2: 后端基础与认证（feature/backend-auth）

**Files:**
- Create: `backend/requirements.txt`、`backend/requirements-dev.txt`、`backend/pytest.ini`、`backend/app/__init__.py`、`backend/app/config.py`、`backend/app/database.py`、`backend/app/models.py`、`backend/app/schemas.py`、`backend/app/auth.py`、`backend/app/main.py`、`backend/app/routers/__init__.py`、`backend/app/routers/auth.py`、`backend/app/services/__init__.py`、`backend/tests/__init__.py`、`backend/tests/conftest.py`、`backend/tests/test_auth.py`

**Interfaces:**
- Consumes: 无
- Produces:
  - `app.config.settings`：`database_url`、`deepseek_api_key`、`deepseek_base_url`、`jwt_secret`、`jwt_algorithm`、`jwt_expire_minutes`
  - `app.database`：`Base`、`engine`、`SessionLocal`、`get_db()`
  - `app.models`：`User`、`Conversation`、`Message`
  - `app.auth`：`hash_password(str)->str`、`verify_password(str,str)->bool`、`create_access_token(int)->str`、`get_current_user()->User`（FastAPI 依赖，401 文案 `未登录或登录已过期`）
  - `app.schemas`：`RegisterRequest`、`LoginRequest`、`UserOut`、`TokenResponse`（字段 `token`、`user`）
  - `POST /api/auth/register`（201）、`POST /api/auth/login`（200）、`GET /api/auth/me`（200）
  - `GET /api/health` → `{"status": "ok"}`

- [ ] **Step 1: 创建分支与依赖文件**

```bash
git checkout dev && git checkout -b feature/backend-auth
```
`backend/requirements.txt`：
```
fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy==2.0.36
pymysql==1.1.1
cryptography==44.0.0
pydantic==2.10.4
pydantic-settings==2.7.0
PyJWT==2.10.1
bcrypt==4.2.1
httpx==0.28.1
```
`backend/requirements-dev.txt`：
```
-r requirements.txt
pytest==8.3.4
pytest-asyncio==0.25.0
```
`backend/pytest.ini`：
```ini
[pytest]
pythonpath = .
testpaths = tests
asyncio_mode = auto
```
安装：`cd backend && python -m pip install -r requirements-dev.txt`。创建开发库：`python -c "import pymysql; c=pymysql.connect(host='127.0.0.1',user='root',password='root'); c.cursor().execute('CREATE DATABASE IF NOT EXISTS deepseek_chat CHARACTER SET utf8mb4'); c.close()"`。

- [ ] **Step 2: 写 conftest 与失败测试**

`backend/tests/conftest.py`：
```python
import os
os.environ["DATABASE_URL"] = "mysql+pymysql://root:root@127.0.0.1:3306/deepseek_chat_test?charset=utf8mb4"
os.environ.setdefault("DEEPSEEK_API_KEY", "test-key")
os.environ.setdefault("JWT_SECRET", "test-secret")

import pymysql
_conn = pymysql.connect(host="127.0.0.1", port=3306, user="root", password="root")
_conn.cursor().execute("CREATE DATABASE IF NOT EXISTS deepseek_chat_test CHARACTER SET utf8mb4")
_conn.close()

import pytest
from fastapi.testclient import TestClient
from app.database import Base, engine
from app.main import app

@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def auth(client):
    r = client.post("/api/auth/register", json={"username": "alice", "password": "secret1"})
    assert r.status_code == 201
    return {"Authorization": "Bearer " + r.json()["token"]}
```
`backend/tests/test_auth.py` 测试名与断言：
- `test_register_returns_token_and_user`：POST register `{"username":"alice","password":"secret1"}` → 201，`token` 非空，`user["username"] == "alice"`
- `test_register_duplicate_username_400`：重复注册 → 400，`detail == "用户名已存在"`
- `test_register_rejects_short_password`：password `"123"` → 422
- `test_login_wrong_password_401`：→ 401，`detail == "用户名或密码错误"`
- `test_login_success`：→ 200 含 token
- `test_me_requires_token_401`：无 header GET `/api/auth/me` → 401
- `test_me_returns_current_user`：带 token → 200 `username == "alice"`

- [ ] **Step 3: 运行测试确认失败**

Run: `cd backend && python -m pytest tests/test_auth.py -q`
Expected: FAIL（`ModuleNotFoundError: No module named 'app'` 或导入错误）

- [ ] **Step 4: 实现 config/database/models/schemas/auth/routers/auth/main**

`config.py`：`Settings(BaseSettings)` 字段名对应环境变量 `DATABASE_URL`、`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`JWT_SECRET`，`model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")`，模块级 `settings = Settings()`。

`database.py`：`create_engine(settings.database_url, pool_pre_ping=True, pool_recycle=3600)`、`SessionLocal`、`class Base(DeclarativeBase)`、`get_db()` 生成器。

`models.py`：按设计文档 5.2 建三表。要点：`User.username` unique+index；`Conversation.user_id` FK `users.id` ondelete CASCADE、`title` 默认 `"新对话"`、`model` 默认 `"deepseek-flash"`、`updated_at` default/onupdate `datetime.utcnow`；`Message.conversation_id` FK ondelete CASCADE、`content`/`reasoning_content` 用 `sqlalchemy.dialects.mysql.LONGTEXT`、`annotations`/`server_tool_calls` 用 `JSON`、关系 `cascade="all, delete-orphan", order_by="Message.id"`。

`schemas.py`：`RegisterRequest(username: str = Field(min_length=3, max_length=30), password: str = Field(min_length=6, max_length=72))`、`LoginRequest(username: str, password: str)`、`UserOut(id, username)`、`TokenResponse(token: str, user: UserOut)`，`UserOut` 用 `ConfigDict(from_attributes=True)`。

`auth.py`：bcrypt 哈希/校验；PyJWT HS256，payload `{"sub": str(user_id), "exp": now + jwt_expire_minutes}`；`get_current_user` 用 `HTTPBearer(auto_error=False)`，无凭证/解析失败/用户不存在均 `HTTPException(401, "未登录或登录已过期")`。

`routers/auth.py`：`APIRouter(prefix="/api/auth", tags=["auth"])`；register 重复用户名 `HTTPException(400, "用户名已存在")`；login 校验失败 `HTTPException(401, "用户名或密码错误")`；均返回 `TokenResponse(token=create_access_token(user.id), user=user)`。

`main.py`：`Base.metadata.create_all(bind=engine)`、`FastAPI(title="DeepSeek Chat API")`、CORS `allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]`、include `auth.router`、`GET /api/health`。

- [ ] **Step 5: 运行测试确认通过**

Run: `cd backend && python -m pytest tests/test_auth.py -q`
Expected: 7 passed

- [ ] **Step 6: 提交并合入 dev**

```bash
git add backend && git commit -m "feat: 后端基础结构与 JWT 认证接口"
git checkout dev && git merge --no-ff feature/backend-auth -m "merge: feature/backend-auth 合入 dev" && git push origin dev
git branch -d feature/backend-auth
```

---

### Task 3: 后端会话管理（feature/backend-conversations）

**Files:**
- Create: `backend/app/routers/conversations.py`、`backend/tests/test_conversations.py`
- Modify: `backend/app/schemas.py`、`backend/app/main.py`

**Interfaces:**
- Consumes: Task 2 的 `get_current_user`、`get_db`、`User`、`Conversation`、`Message`
- Produces:
  - schemas：`ConversationCreate(title: str | None = None)`、`ConversationUpdate(title: str | None = None, model: str | None = None)`、`ConversationOut(id, title, model, updated_at)`、`MessageOut(id, role, content, reasoning_content, annotations, server_tool_calls, model, created_at)`
  - 路由（均需认证，越权/不存在 → 404 `会话不存在`）：
    - `GET /api/conversations` → `list[ConversationOut]` 按 `updated_at` 倒序
    - `POST /api/conversations` → 201 `ConversationOut`
    - `PATCH /api/conversations/{id}` → `ConversationOut`（`title` strip 后非空，否则 400 `标题不能为空`；`model` 不在白名单 → 400 `不支持的模型`）
    - `DELETE /api/conversations/{id}` → 204
    - `GET /api/conversations/{id}/messages` → `list[MessageOut]` 按 `id` 升序
  - 模块级常量 `ALLOWED_MODELS = {"deepseek-flash", "deepseek-v4-pro"}`

- [ ] **Step 1: 创建分支**

```bash
git checkout dev && git checkout -b feature/backend-conversations
```

- [ ] **Step 2: 写失败测试**

`backend/tests/test_conversations.py`（复用 conftest 的 `client`、`auth`）：
- `test_create_conversation_default_title`：POST `/api/conversations` `{}` → 201，`title == "新对话"`、`model == "deepseek-flash"`
- `test_list_conversations_newest_first`：建两个会话并 PATCH 第一个 title 触发 updated_at 更新 → 列表首个为刚更新的
- `test_rename_conversation`：PATCH `{"title":"旅行规划"}` → 200 `title == "旅行规划"`
- `test_update_model_persists`：PATCH `{"model":"deepseek-v4-pro"}` → 200，再 GET 列表该会话 `model == "deepseek-v4-pro"`
- `test_update_rejects_unknown_model_400`：PATCH `{"model":"gpt-4"}` → 400 `不支持的模型`
- `test_rename_rejects_blank_title_400`：PATCH `{"title":"   "}` → 400 `标题不能为空`
- `test_delete_conversation_cascades_messages`：建会话，直接经 `SessionLocal` 插一条 Message，DELETE → 204，再查 `messages` 表该 conversation_id 无记录
- `test_cannot_access_other_users_conversation`：alice 建会话；bob 注册后 GET messages / PATCH / DELETE 均 404
- `test_messages_list_returns_saved_fields`：经 `SessionLocal` 插入含 `reasoning_content`、`annotations`、`server_tool_calls` 的 assistant 消息 → GET messages 字段一致

- [ ] **Step 3: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_conversations.py -q`
Expected: FAIL（404 或导入错误）

- [ ] **Step 4: 实现 schemas 与路由，挂载到 main**

`routers/conversations.py`：`APIRouter(prefix="/api/conversations", tags=["conversations"])`；查询统一 `db.query(Conversation).filter(Conversation.id == cid, Conversation.user_id == user.id).first()`，为空 → 404；PATCH 只更新传入字段；`updated_at = datetime.utcnow()` 显式刷新；DELETE 后 commit 返回 `Response(status_code=204)`。`main.py` include `conversations.router`。

- [ ] **Step 5: 运行全部后端测试**

Run: `cd backend && python -m pytest -q`
Expected: 全部 passed（Task 2 的 7 个 + 本任务 9 个）

- [ ] **Step 6: 提交并合入 dev**

```bash
git add backend && git commit -m "feat: 会话管理 CRUD 接口"
git checkout dev && git merge --no-ff feature/backend-conversations -m "merge: feature/backend-conversations 合入 dev" && git push origin dev
git branch -d feature/backend-conversations
```

---

### Task 4: 后端 SSE 对话（feature/backend-chat）

**Files:**
- Create: `backend/app/services/deepseek.py`、`backend/app/routers/chat.py`、`backend/tests/test_deepseek.py`、`backend/tests/test_chat.py`
- Modify: `backend/app/schemas.py`、`backend/app/main.py`

**Interfaces:**
- Consumes: Task 2/3 的 `settings`、`SessionLocal`、`get_current_user`、`ALLOWED_MODELS`、models
- Produces:
  - schemas：`ChatRequest(conversation_id: int, content: str = Field(min_length=1), model: str = "deepseek-flash", thinking: bool = False, web_search: bool = False)`
  - `services/deepseek.py`：
    - `class DeepSeekStreamError(Exception)`
    - `build_upstream_payload(messages: list[dict], model: str, thinking: bool, web_search: bool) -> dict`
    - `translate_chunk(chunk: dict) -> list[tuple[str, dict]]`
    - `async def stream_chat(messages, model, thinking, web_search) -> AsyncIterator[tuple[str, dict]]`
  - `routers/chat.py`：
    - `sse(event: str, data: dict) -> str`
    - `build_history(messages: list[Message], web_search: bool) -> list[dict]`
    - `async def event_generator(conversation_id: int, model: str, thinking: bool, web_search: bool, history: list[dict]) -> AsyncIterator[str]`
    - `POST /api/chat/stream` → `StreamingResponse(media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})`

- [ ] **Step 1: 创建分支**

```bash
git checkout dev && git checkout -b feature/backend-chat
```

- [ ] **Step 2: 写 `test_deepseek.py` 失败测试**

- `test_build_payload_thinking_and_search`：`build_upstream_payload([{"role":"user","content":"hi"}], "deepseek-flash", True, True)` 结果含 `model == "deepseek-flash"`、`stream is True`、`thinking == {"type": "enabled"}`、`reasoning_effort == "high"`、`tools == [{"type": "deepseek_web_search"}]`
- `test_build_payload_disables_thinking`：`thinking=False, web_search=False` → `thinking == {"type": "disabled"}`，无 `reasoning_effort`，无 `tools`
- `test_translate_chunk_reasoning_and_content`：`{"choices":[{"delta":{"reasoning_content":"想","content":None}}]}` → `[("reasoning", {"delta": "想"})]`；`{"choices":[{"delta":{"content":"答"}}]}` → `[("content", {"delta": "答"})]`
- `test_translate_chunk_search_events`：`{"choices":[{"delta":{},"server_tool_event":{"type":"call_started","step":0,"call":{"index":0,"id":"s1","type":"deepseek_web_search","action":{"type":"search","queries":["q"]}}}}]}` → `[("search", {"type": "call_started", "call": {...}})]`；`call_completed` 同理
- `test_translate_chunk_ignores_step_reasoning_done`：`{"choices":[{"delta":{},"server_tool_event":{"type":"step_reasoning_done","step":0}}]}` → `[]`
- `test_translate_chunk_annotations_and_tool_calls`：delta 含 `annotations` 与 `server_tool_calls` 时各产出 `("annotations", {"annotations": [...]})`、`("tool_calls", {"server_tool_calls": [...]})`

- [ ] **Step 3: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_deepseek.py -q`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 4: 写 `test_chat.py` 失败测试**

辅助函数：在测试内 `monkeypatch.setattr(chat_router, "stream_chat", fake_stream)`，`fake_stream` 为 `async def(messages, model, thinking, web_search)` 异步生成器。请求：`client.post("/api/chat/stream", json={...}, headers=auth)`（TestClient 会缓冲完整响应，`r.text` 含全部 SSE 事件）。

- `test_chat_stream_emits_events_and_saves_assistant`：先建会话；fake 依次 yield `("reasoning", {"delta": "想一想"})`、`("content", {"delta": "你好"})`、`("annotations", {"annotations": [{"type": "url_citation", "url_citation": {"url": "https://example.com", "title": "示例", "start_index": 0, "end_index": 2}}]})`、`("tool_calls", {"server_tool_calls": [{"index": 0, "reasoning_content": "", "calls": []}]})`。断言响应 200、`text/event-stream` 前缀、`event: reasoning`、`event: content`、`event: message`、`event: done` 均存在；查库 assistant 消息 `content == "你好"`、`reasoning_content == "想一想"`、`annotations` 非空、`model == "deepseek-flash"`；user 消息已保存
- `test_chat_stream_passes_flags_to_upstream`：请求 `thinking: true, web_search: true, model: "deepseek-v4-pro"`，fake 记录收到的 `model, thinking, web_search` 与 `history[-1] == {"role": "user", "content": "你好"}` 并断言
- `test_chat_stream_upstream_error_emits_error_and_saves_partial`：fake 先 yield `("content", {"delta": "部分"})` 再 `raise DeepSeekStreamError("上游错误")`。断言响应含 `event: error` 与 `上游错误`、`event: message`、`event: done`；库中 assistant `content == "部分"`
- `test_chat_stream_client_disconnect_saves_partial`：直接调用 `gen = chat_router.event_generator(conv_id, "deepseek-flash", False, False, history)`，`first = await gen.__anext__()`，`await gen.aclose()`；查库 assistant 消息存在且 `content == "第一段"`（fake yield 两段 content）
- `test_chat_rejects_blank_content_400`：`content: "   "` → 400 `消息不能为空`
- `test_chat_rejects_unknown_model_400`：`model: "x"` → 400 `不支持的模型`
- `test_chat_rejects_other_users_conversation_404`：bob 对 alice 的会话调用 → 404
- `test_chat_auto_title_from_first_message`：默认标题会话发送 `"今天北京天气怎么样"` → 会话标题变为该内容（≤30 字），`message` 事件含 `title`
- `test_chat_history_includes_prior_messages`：先插两条历史消息再发请求，断言 fake 收到的 `messages` 包含历史 + 新 user 消息；`web_search=True` 时历史 assistant 带 `reasoning_content`
- `test_chat_rejects_unauthenticated_401`：无 header → 401

- [ ] **Step 5: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_chat.py -q`
Expected: FAIL

- [ ] **Step 6: 实现 `services/deepseek.py`**

`build_upstream_payload`：`{"model": model, "messages": messages, "stream": True, "thinking": {"type": "enabled" if thinking else "disabled"}}`；`thinking` 为真时加 `"reasoning_effort": "high"`；`web_search` 为真时加 `"tools": [{"type": "deepseek_web_search"}]`。

`translate_chunk`：取 `chunk.get("choices")` 首项；依次处理 `delta.reasoning_content`、`delta.content`（非空才产出）；`choice.get("server_tool_event")` 的 `type` 为 `call_started`/`call_completed` 时产出 `("search", {"type": ev["type"], "call": ev["call"]})`；`delta.get("annotations")` → `("annotations", ...)`；`delta.get("server_tool_calls")` → `("tool_calls", ...)`。

`stream_chat`：`httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0))`，`client.stream("POST", settings.deepseek_base_url.rstrip("/") + "/chat/completions", headers={"Authorization": f"Bearer {settings.deepseek_api_key}", "Content-Type": "application/json"}, json=payload)`；非 200 读取 body 抛 `DeepSeekStreamError(f"上游接口错误 {status}: {body[:200]}")`；`aiter_lines()` 中 `data:` 行解析 JSON（`[DONE]` 结束），对每个 chunk `for event, data in translate_chunk(chunk): yield event, data`；网络异常包成 `DeepSeekStreamError(str(exc))`。

- [ ] **Step 7: 实现 `routers/chat.py` 并挂载 main**

`sse(event, data)` 返回 `f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"`。

`POST /api/chat/stream`：校验会话归属（404 `会话不存在`）、模型白名单（400 `不支持的模型`）、`content.strip()` 非空（400 `消息不能为空`）；取 `content = req.content.strip()`；插入 user `Message`；若 `conv.title == "新对话"` 则 `conv.title = content[:30]`；`conv.model = req.model`；`conv.updated_at = datetime.utcnow()`；commit；查询该会话全部消息构造 `history = build_history(msgs, req.web_search)`；返回 `StreamingResponse(event_generator(...))`。

`build_history`：每条 `{"role": m.role, "content": m.content}`；`web_search` 为真且 `m.role == "assistant"` 时加 `"reasoning_content": m.reasoning_content or ""`。

`event_generator`：累积 `content_parts`、`reasoning_parts`、`annotations`、`tool_calls`；`try: async for event, data in stream_chat(...): 记录累积并 yield sse(event, data)`；`except Exception as exc: yield sse("error", {"detail": str(exc)})`；`finally:` 用独立 `SessionLocal()` 保存 assistant 消息（`content="".join(content_parts)`、`reasoning_content="".join(reasoning_parts) or None`、`annotations`、`server_tool_calls=tool_calls`、`model`），同步更新会话 `model` 与 `updated_at`，commit 后取 `(msg.id, conv.title)` 存 `saved`；`try` 之后的正常路径（正常或 error 分支）`yield sse("message", {"id": saved[0], "conversation_id": conversation_id, "title": saved[1]})` 再 `yield sse("done", {})`。客户端断开（`GeneratorExit`/`CancelledError`）时 `finally` 仍保存，后续 yield 不执行。

`main.py` include `chat.router`。

- [ ] **Step 8: 运行全部后端测试**

Run: `cd backend && python -m pytest -q`
Expected: 全部 passed

- [ ] **Step 9: 提交并合入 dev**

```bash
git add backend && git commit -m "feat: SSE 流式对话接口（深度思考、联网搜索、模型切换）"
git checkout dev && git merge --no-ff feature/backend-chat -m "merge: feature/backend-chat 合入 dev" && git push origin dev
git branch -d feature/backend-chat
```

---

### Task 5: 前端初始化与认证（feature/frontend-auth）

**Files:**
- Create: `frontend/package.json`、`frontend/index.html`、`frontend/vite.config.ts`、`frontend/tsconfig.json`、`frontend/tsconfig.node.json`、`frontend/src/main.tsx`、`frontend/src/App.tsx`、`frontend/src/styles.css`、`frontend/src/api/client.ts`、`frontend/src/components/AuthPage.tsx`、`frontend/src/vite-env.d.ts`

**Interfaces:**
- Consumes: Task 2 的 `/api/auth/*`
- Produces:
  - `client.ts`：`User`、`ApiError`、`getToken()/setToken(token|null)`、`api<T>(path, options?)`、`register(username, password): Promise<TokenResponse>`、`login(username, password): Promise<TokenResponse>`、`fetchMe(): Promise<User>`
  - `AuthPage`：props `{ onSuccess: (user: User) => void }`
  - `App`：已登录显示占位主界面（Task 6 替换），未登录显示 `AuthPage`

- [ ] **Step 1: 创建分支并初始化 Vite 项目**

```bash
git checkout dev && git checkout -b feature/frontend-auth
mkdir -p frontend/src/api frontend/src/components
cd frontend
npm install react react-dom react-markdown remark-gfm rehype-highlight highlight.js
npm install -D vite @vitejs/plugin-react typescript @types/react @types/react-dom vitest
```
`package.json` scripts：`"dev": "vite"`、`"build": "tsc -b && vite build"`、`"preview": "vite preview"`、`"test": "vitest run"`。

`vite.config.ts`：
```ts
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } } },
})
```
`tsconfig.json`：`target ES2020`、`lib ["ES2020","DOM","DOM.Iterable"]`、`jsx react-jsx`、`module ESNext`、`moduleResolution bundler`、`strict true`、`noEmit true`、`skipLibCheck true`。`index.html`：`<div id="root">` + `/src/main.tsx`，标题 `DeepSeek 聊天`。

- [ ] **Step 2: 实现 `api/client.ts` 认证部分与 `AuthPage.tsx`、`App.tsx`、`styles.css`**

`client.ts`：`api<T>` 自动加 `Authorization: Bearer` 与 `Content-Type: application/json`，非 2xx 解析 `detail` 抛 `ApiError(status, message)`；`register`/`login` POST 对应接口；`fetchMe` GET `/api/auth/me`。

`AuthPage.tsx`：居中卡片，登录/注册 tab 切换，输入用户名密码，错误显示 `err.message`，成功调 `onSuccess(user)` 并 `setToken(token)`。

`App.tsx`：`useState<User|null>`，挂载时有 token 则 `fetchMe()`，失败 `setToken(null)`；加载中显示“加载中…”。

`styles.css`：全局浅色主题变量、卡片、输入框、主按钮、错误文案样式（后续任务复用）。

- [ ] **Step 3: 构建验证**

Run: `cd frontend && npm run build`
Expected: `tsc -b && vite build` 成功，生成 `dist/`

- [ ] **Step 4: 提交并合入 dev**

```bash
git add frontend && git commit -m "feat: 前端初始化与登录注册页面"
git checkout dev && git merge --no-ff feature/frontend-auth -m "merge: feature/frontend-auth 合入 dev" && git push origin dev
git branch -d feature/frontend-auth
```

---

### Task 6: 前端会话与聊天界面（feature/frontend-chat）

**Files:**
- Create: `frontend/src/api/sse.ts`、`frontend/src/api/sse.test.ts`、`frontend/src/components/Sidebar.tsx`、`frontend/src/components/ChatArea.tsx`、`frontend/src/components/MessageBubble.tsx`、`frontend/src/components/Composer.tsx`
- Modify: `frontend/src/api/client.ts`、`frontend/src/App.tsx`、`frontend/src/styles.css`

**Interfaces:**
- Consumes: Task 3/4 接口、Task 5 的 `api`、`User`
- Produces:
  - `sse.ts`：`parseSSEBlocks(buffer: string): { events: Array<{event: string; data: any}>; rest: string }`
  - `client.ts` 新增：`Conversation`、`Message`、`Citation`、`SearchEvent`、`ChatRequest`、`listConversations()`、`createConversation()`、`updateConversation(id, patch)`、`deleteConversation(id)`、`listMessages(id)`、`streamChat(body, onEvent, signal)`
  - `Sidebar`：props `{ conversations, activeId, onSelect, onCreate, onRename, onDelete, username, onLogout }`
  - `Composer`：props `{ disabled, onSend(content, opts), onStop, streaming }`，opts `{ model, thinking, webSearch }`
  - `ChatArea`：props `{ messages, streaming, onCopy }`
  - `MessageBubble`：props `{ message: Message }`

- [ ] **Step 1: 创建分支**

```bash
git checkout dev && git checkout -b feature/frontend-chat
```

- [ ] **Step 2: 写 `sse.test.ts` 失败测试**

- `test_parse_complete_block`：`parseSSEBlocks('event: content\ndata: {"delta":"a"}\n\n')` → 1 个事件 `{event:'content', data:{delta:'a'}}`，`rest === ''`
- `test_parse_keeps_incomplete_tail`：`parseSSEBlocks('event: content\ndata: {"del')` → `events` 为空，`rest` 原样保留
- `test_parse_multiple_blocks`：两个完整块 → 2 个事件

Run: `cd frontend && npm test` → FAIL（模块不存在）

- [ ] **Step 3: 实现 `sse.ts` 与 `client.ts` 扩展**

`parseSSEBlocks`：按 `\n\n` 切分；完整块解析 `event:` 与 `data:` 行，`JSON.parse(data)`；最后一段若不含结尾空行作为 `rest` 返回。注意处理 `\r\n`。

`streamChat(body, onEvent, signal)`：`fetch('/api/chat/stream', {method:'POST', headers:{Authorization, Content-Type:'application/json'}, body: JSON.stringify(body), signal})`；非 2xx 解析 `detail` 抛 `ApiError`；`res.body.getReader()` + `TextDecoder` 循环，`buffer += decoder.decode(value, {stream:true})`，调 `parseSSEBlocks`，对每个事件调 `onEvent(event, data)`。`ChatRequest` 字段与后端一致：`conversation_id, content, model, thinking, web_search`。

- [ ] **Step 4: 运行 `npm test` 通过**

Run: `cd frontend && npm test`
Expected: 3 passed

- [ ] **Step 5: 实现组件与 App 状态**

- `App`：状态 `conversations`、`activeId`、`messages`、`sending`、`streamingMsg`（`{content, reasoning, searches: SearchEvent[], annotations: Citation[]}` 或 null）、`model`、`thinking`、`webSearch`、`input`。挂载后 `listConversations()`，有会话则选中第一个并 `listMessages`。
- 新建对话：`createConversation()` → 插入列表头部并选中，清空 messages。
- 选择会话：`listMessages(id)`，`model` 恢复为该会话 `model`。
- 重命名：行内输入，Enter/失焦提交 `updateConversation(id, {title})`；删除：`window.confirm` 后 `deleteConversation(id)`，若删的是当前会话则切到列表首个或清空。
- 模型切换：`onChange` 立即 `updateConversation(activeId, {model})`（无会话时仅更新本地状态）；显示文案 `DeepSeek-V4.1-Flash` / `DeepSeek-V4-Pro`。
- 发送：`if (!input.trim() || sending) return`；把用户消息乐观加入 `messages`，`streamingMsg` 置空对象，调 `streamChat({conversation_id: activeId, content, model, thinking, web_search: webSearch}, onEvent, AbortController.signal)`；`onEvent` 处理 `reasoning`/`content` 追加、`search` 按 `call.id` 合并、`annotations` 赋值、`message` 更新标题与列表、`error` 显示错误提示、`done` 结束；结束后 `listMessages(activeId)` 重新加载权威数据并清空 `streamingMsg`；`AbortError` 时同样重新加载。
- 停止按钮：`abortRef.current?.abort()`。
- `Sidebar`：顶部“新建对话”；列表项 hover 显示重命名/删除；底部用户名与“退出登录”。
- `ChatArea`：空会话显示欢迎语；消息列表渲染 `MessageBubble`，流式中的 `streamingMsg` 作为最后一个 assistant 气泡渲染（含“深度思考”折叠块、搜索来源卡片、正文）；自动滚动到底部（仅当用户接近底部）。
- `MessageBubble`：用户消息右侧气泡；assistant 消息：若 `reasoning_content` 显示 `<details>`“深度思考”；若有 `server_tool_calls` 提取 `calls` 中 `sources`/`page` 显示来源卡片；正文先纯文本渲染（Task 7 替换为 Markdown）；`annotations` 显示来源链接；复制按钮。
- `Composer`：textarea（Enter 发送、Shift+Enter 换行）；“深度思考”“联网搜索”切换按钮（激活高亮）；模型 `<select>`；发送/停止按钮；`disabled` 或空输入时禁用发送。
- `styles.css`：仿参考图布局（左侧 260px 浅灰栏、主区白色、圆角输入框、蓝色主按钮、气泡样式、来源卡片）。

- [ ] **Step 6: 构建验证**

Run: `cd frontend && npm run build`
Expected: 成功

- [ ] **Step 7: 提交并合入 dev**

```bash
git add frontend && git commit -m "feat: 会话列表、聊天界面、SSE 流式输出与模型切换"
git checkout dev && git merge --no-ff feature/frontend-chat -m "merge: feature/frontend-chat 合入 dev" && git push origin dev
git branch -d feature/frontend-chat
```

---

### Task 7: 前端 Markdown 流式渲染（feature/frontend-markdown）

**Files:**
- Create: `frontend/src/components/Markdown.tsx`、`frontend/src/components/Markdown.test.tsx`
- Modify: `frontend/src/components/MessageBubble.tsx`、`frontend/src/styles.css`、`frontend/src/main.tsx`

**Interfaces:**
- Consumes: `react-markdown`、`remark-gfm`、`rehype-highlight`、`highlight.js/styles/github.css`
- Produces: `Markdown` 组件 `{ content: string }`

- [ ] **Step 1: 创建分支**

```bash
git checkout dev && git checkout -b feature/frontend-markdown
```

- [ ] **Step 2: 写失败测试 `Markdown.test.tsx`**

```tsx
import { describe, it, expect } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { Markdown } from './Markdown'

describe('Markdown', () => {
  it('renders headings, lists and code blocks', () => {
    const html = renderToStaticMarkup(<Markdown content={'# 标题\n\n- 一\n- 二\n\n```js\nconst a = 1\n```'} />)
    expect(html).toContain('<h1')
    expect(html).toContain('<li')
    expect(html).toContain('hljs')
  })
  it('renders unclosed code fence without throwing', () => {
    const html = renderToStaticMarkup(<Markdown content={'说明\n\n```python\nprint(1)'} />)
    expect(html).toContain('<pre')
  })
  it('does not render raw html', () => {
    const html = renderToStaticMarkup(<Markdown content={'<script>alert(1)</script>'} />)
    expect(html).not.toContain('<script>')
  })
})
```

Run: `cd frontend && npm test`
Expected: FAIL（`Markdown.tsx` 不存在）

- [ ] **Step 3: 实现 `Markdown.tsx` 并接入 `MessageBubble`**

`Markdown.tsx`：`<ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>{content}</ReactMarkdown>`；自定义 `code` 组件给块级代码加复制按钮（`navigator.clipboard.writeText`）。`MessageBubble` 正文改用 `<Markdown content={...} />`。`main.tsx` 引入 `highlight.js/styles/github.css` 与 `./styles.css`。`styles.css` 补充 `.markdown` 排版（代码块背景、表格、引用）。

- [ ] **Step 4: 运行测试与构建**

Run: `cd frontend && npm test && npm run build`
Expected: 全部测试 passed，构建成功

- [ ] **Step 5: 提交并合入 dev**

```bash
git add frontend && git commit -m "feat: Markdown 流式渲染与代码高亮"
git checkout dev && git merge --no-ff feature/frontend-markdown -m "merge: feature/frontend-markdown 合入 dev" && git push origin dev
git branch -d feature/frontend-markdown
```

---

### Task 8: Docker 容器化部署（feature/docker）

**Files:**
- Create: `backend/Dockerfile`、`backend/.dockerignore`、`frontend/Dockerfile`、`frontend/.dockerignore`、`frontend/nginx.conf`、`docker-compose.yml`
- Modify: `.env.example`、`README.md`

**Interfaces:**
- Consumes: 后端/前端全部代码、根 `.env`
- Produces: `docker compose up -d --build` 后 `http://localhost:8080` 可用；`/api/health` 经 Nginx 返回 `{"status":"ok"}`

- [ ] **Step 1: 创建分支与 Docker 文件**

```bash
git checkout dev && git checkout -b feature/docker
```
`backend/Dockerfile`：
```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```
`backend/.dockerignore`：`__pycache__`、`.venv`、`tests`、`*.pyc`、`.pytest_cache`。

`frontend/Dockerfile`：
```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```
`frontend/.dockerignore`：`node_modules`、`dist`、`*.log`。

`frontend/nginx.conf`：
```nginx
server {
    listen 80;
    root /usr/share/nginx/html;
    index index.html;
    location / { try_files $uri $uri/ /index.html; }
    location /api/ {
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
    }
}
```
`docker-compose.yml`：
```yaml
services:
  mysql:
    image: mysql:8.0
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD:-root}
      MYSQL_DATABASE: deepseek_chat
    volumes:
      - mysql_data:/var/lib/mysql
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-uroot", "-p${MYSQL_ROOT_PASSWORD:-root}"]
      interval: 5s
      timeout: 5s
      retries: 20
  backend:
    build: ./backend
    restart: unless-stopped
    environment:
      DATABASE_URL: mysql+pymysql://root:${MYSQL_ROOT_PASSWORD:-root}@mysql:3306/deepseek_chat?charset=utf8mb4
      DEEPSEEK_API_KEY: ${DEEPSEEK_API_KEY}
      DEEPSEEK_BASE_URL: ${DEEPSEEK_BASE_URL:-https://api.deepseek.com}
      JWT_SECRET: ${JWT_SECRET:-change-me-in-production}
    depends_on:
      mysql:
        condition: service_healthy
    ports:
      - "8000:8000"
  frontend:
    build: ./frontend
    restart: unless-stopped
    depends_on:
      - backend
    ports:
      - "8080:80"
volumes:
  mysql_data:
```

- [ ] **Step 2: 启动 Docker Desktop 并等待就绪**

```bash
"/c/Program Files/Docker/Docker/Docker Desktop.exe" &
for i in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 2; done
docker info --format '{{.ServerVersion}}'
```
Expected: 输出 Docker 版本号。

- [ ] **Step 3: 构建并启动**

```bash
cd /c/Users/Lulu/Desktop/deepseek-chat && docker compose up -d --build
docker compose ps
```
Expected: mysql（healthy）、backend、frontend 三个容器运行中。

- [ ] **Step 4: 验证经 Nginx 的接口**

```bash
curl -s http://localhost:8080/api/health
curl -s -X POST http://localhost:8080/api/auth/register -H "Content-Type: application/json" -d '{"username":"dockertest","password":"secret1"}'
```
Expected: `{"status":"ok"}`；注册返回 `token`。

- [ ] **Step 5: 提交并合入 dev**

```bash
git add backend/Dockerfile backend/.dockerignore frontend/Dockerfile frontend/.dockerignore frontend/nginx.conf docker-compose.yml .env.example README.md
git commit -m "feat: Docker 容器化与 compose 三容器编排"
git checkout dev && git merge --no-ff feature/docker -m "merge: feature/docker 合入 dev" && git push origin dev
git branch -d feature/docker
```

---

### Task 9: 集成验证、远程仓库与 PR（feature/integration）

**Files:**
- Modify: `README.md`、`docs/gitflow.md`（如需要）

**Interfaces:**
- Consumes: 全部已完成功能、运行中的 Docker compose
- Produces: 通过 PR 合并到 `main` 的完整仓库；验证记录

- [ ] **Step 1: 创建分支并做端到端验证（Docker 环境）**

```bash
git checkout dev && git checkout -b feature/integration
```
用 `curl` 经 `http://localhost:8080` 验证并记录：
1. 注册新用户 → 拿 token
2. 新建会话 → 记 id
3. `POST /api/chat/stream`（`thinking: true, web_search: true, model: "deepseek-flash"`，问题 `用 Markdown 列出三种排序算法并给出 Python 代码`），`curl -N` 观察 `event: reasoning`、`event: search`、`event: content`、`event: message`、`event: done`
4. `GET /api/conversations/{id}/messages` 确认保存了 reasoning_content、annotations
5. PATCH 重命名为 `排序算法`；PATCH 切换 `deepseek-v4-pro`；DELETE 另一个临时会话
6. `docker compose logs backend --tail 50` 无报错
7. 浏览器打开 `http://localhost:8080` 手动确认登录、流式渲染、深度思考折叠、来源卡片、模型下拉、会话重命名/删除

- [ ] **Step 2: 完善 README**

补充：功能清单、技术栈、本地开发步骤（MySQL 建库、后端 uvicorn、前端 npm run dev）、Docker 步骤（复制 `.env.example` 为 `.env` 填 Key、`docker compose up -d --build`、访问 `http://localhost:8080`）、测试命令、gitflow 说明、目录结构、文档链接。

- [ ] **Step 3: 提交并合入 dev**

```bash
git add README.md docs/gitflow.md && git commit -m "docs: 完善 README 与部署说明"
git checkout dev && git merge --no-ff feature/integration -m "merge: feature/integration 合入 dev" && git push origin dev
git branch -d feature/integration
```

- [ ] **Step 4: 提交 PR 合并到 main**

```bash
gh pr create --base main --head dev --title "feat: DeepSeek 聊天页面完整实现" --body "## 功能\n- 登录注册（JWT）\n- 会话管理（列表/新建/重命名/删除）\n- SSE 流式对话（深度思考、联网搜索）\n- Markdown 流式渲染\n- 模型切换 deepseek-flash / deepseek-v4-pro\n\n## 规范\n- gitflow：feature → dev → PR → main\n- Docker compose 三容器（frontend/backend/mysql）\n\n## 文档\n- docs/superpowers/specs/2026-12-23-deepseek-chat-design.md\n- docs/superpowers/plans/2026-12-23-deepseek-chat-plan.md\n- docs/gitflow.md"
gh pr merge --merge
```
Expected: PR 合并成功；`gh pr view --json state,mergedAt` 显示 `MERGED`。若因分支保护无法合并，检查规则集 `required_approving_review_count` 为 0，必要时 `gh api` 更新规则集后重试。

- [ ] **Step 5: 同步本地 main 并确认远程状态**

```bash
git checkout main && git pull origin main
git log --oneline -5
gh api repos/XiaoYuYolo/deepseek-chat/rulesets --jq '.[].name'
```
Expected: main 含合并提交；远程存在 `protect-main` 规则集。

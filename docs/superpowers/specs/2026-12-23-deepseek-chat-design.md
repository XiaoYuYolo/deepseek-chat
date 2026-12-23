# DeepSeek 聊天页面 — 规格设计文档

日期：2026-12-23
项目：DeepSeek 聊天页面（2601B 第一周周考技能试题）

## 1. 意图与背景

用 vibe coding 方式完成一套仿 DeepSeek 网页版的聊天应用，覆盖试题全部功能与开发规范评分点：

- 前端 React，后端 FastAPI，数据库 MySQL，Docker compose 三容器编排
- gitflow 分支规范，`main` 受保护，所有功能经 `feature/*` → `dev` → PR → `main`
- 产出规格设计文档与计划文档

参考图（试题内嵌）给出界面布局：左侧会话列表（顶部“新建对话”，下方会话条目）；主区为消息流；底部输入框，含“深度思考”“联网搜索”两个开关与模型下拉（`DeepSeek-V4.1-Flash` 等），发送按钮在右侧。

## 2. 目标与非目标

**目标**

- 用户注册、登录（JWT）
- 会话管理：列表、新建、重命名、删除
- SSE 流式对话输出
- 深度思考（展示思维链）
- 联网搜索（工具调用过程与来源引用展示）
- Markdown 流式渲染（含代码高亮）
- 手动切换模型 `deepseek-flash` / `deepseek-v4-pro`
- 完整 gitflow、Docker 容器化部署

**非目标**

- 多用户协作、分享、移动端专门适配
- 消息重新生成、编辑、语音、文件上传
- 管理员后台、密码找回
- 模拟/离线模式（使用官方 API）

**反目标**

- 任何功能报错或页面崩溃
- 主分支出现直接提交或强推
- 只写 Dockerfile 不实际构建运行

## 3. 约束

- 技术栈：前端 React（Vite + TypeScript）、后端 FastAPI（Python 3.10）、数据库 MySQL 8
- 后端调用 DeepSeek 官方 API：`https://api.deepseek.com`，`DEEPSEEK_API_KEY` 来自 `.env`（不入库）
- 官方 API 行为（已实测）：
  - 模型：`deepseek-flash`、`deepseek-v4-pro`
  - 流式：`stream: true`，`data: ...` 行，`data: [DONE]` 结束
  - 思考：`thinking: {"type":"enabled"}` + `reasoning_effort: "high"`；思维链在 `delta.reasoning_content`
  - 联网：`tools: [{"type":"deepseek_web_search"}]`；流式返回 `server_tool_event`（`step_reasoning_done`/`call_started`/`call_completed`），最终 chunk 带 `delta.annotations`（`url_citation`）与 `delta.server_tool_calls`
- 本机环境：Node v24.14、Python 3.10.11、Docker Desktop（需启动）、本机 MySQL 8.0.12（root/root）可用于开发；GitHub 账户 `XiaoYuYolo`（gh 已登录），公开仓库可启用 main 分支保护

## 4. 方案与取舍

| 方案 | 说明 | 取舍 |
|---|---|---|
| A. Vite React SPA + FastAPI + MySQL + Nginx（选用） | 前后端分离，SSE 用 fetch 流式读取 | 结构清晰，完全满足评分点；需要手写 SSE 解析 |
| B. Next.js 全栈 + FastAPI | 双服务但前端框架过重 | 偏离“前后端分别初始化”要求，复杂度高 |
| C. FastAPI 托管静态前端 | 单进程 | 不符合前后端分离要求 |

选用 A。

## 5. 架构

```
Browser (React SPA)
   │  /api/* (fetch, Authorization: Bearer JWT)
   ▼
Nginx (frontend 容器, 静态文件 + /api 反代)
   ▼
FastAPI (backend 容器)
   ├─▶ MySQL 8 (mysql 容器)
   └─▶ https://api.deepseek.com (官方 API)
```

本地开发：前端 `vite dev` 代理 `/api` 到 `http://localhost:8000`；后端直连本机 MySQL。

### 5.1 目录结构

```
deepseek-chat/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 入口、CORS、路由挂载
│   │   ├── config.py          # 环境变量配置
│   │   ├── database.py        # SQLAlchemy engine/session
│   │   ├── models.py          # User, Conversation, Message
│   │   ├── schemas.py         # Pydantic 请求/响应模型
│   │   ├── auth.py            # 密码哈希、JWT、依赖注入
│   │   ├── routers/
│   │   │   ├── auth.py        # /api/auth/register, /api/auth/login
│   │   │   ├── conversations.py # 会话 CRUD
│   │   │   └── chat.py        # /api/chat/stream (SSE)
│   │   └── services/
│   │       └── deepseek.py    # 调用官方 API 并转发流
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── main.tsx, App.tsx
│   │   ├── api/client.ts      # fetch 封装、SSE 流解析
│   │   ├── components/        # Sidebar, ChatArea, MessageBubble, Markdown, Composer, AuthPage
│   │   └── styles.css
│   ├── package.json, vite.config.ts, tsconfig.json
│   ├── nginx.conf
│   └── Dockerfile
├── docs/
│   ├── superpowers/specs/2026-12-23-deepseek-chat-design.md
│   ├── plans/2026-12-23-deepseek-chat-plan.md
│   └── gitflow.md
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

### 5.2 数据模型（MySQL）

**users**
| 字段 | 类型 | 说明 |
|---|---|---|
| id | INT PK AUTO_INCREMENT | |
| username | VARCHAR(50) UNIQUE NOT NULL | |
| password_hash | VARCHAR(255) NOT NULL | bcrypt |
| created_at | DATETIME DEFAULT CURRENT_TIMESTAMP | |

**conversations**
| 字段 | 类型 | 说明 |
|---|---|---|
| id | INT PK AUTO_INCREMENT | |
| user_id | INT NOT NULL, FK users.id | 索引 |
| title | VARCHAR(200) NOT NULL DEFAULT '新对话' | |
| model | VARCHAR(50) NOT NULL DEFAULT 'deepseek-flash' | 最近使用模型 |
| created_at / updated_at | DATETIME | 列表按 updated_at 倒序 |

**messages**
| 字段 | 类型 | 说明 |
|---|---|---|
| id | INT PK AUTO_INCREMENT | |
| conversation_id | INT NOT NULL, FK conversations.id ON DELETE CASCADE | |
| role | VARCHAR(20) NOT NULL | user / assistant |
| content | LONGTEXT NOT NULL | 正文 |
| reasoning_content | LONGTEXT NULL | 思维链 |
| annotations | JSON NULL | 引用来源 |
| server_tool_calls | JSON NULL | 工具调用记录 |
| model | VARCHAR(50) NULL | 生成模型 |
| created_at | DATETIME | |

表由后端启动时 `Base.metadata.create_all` 自动创建。

### 5.3 API 设计

统一响应：错误返回 `{"detail": "..."}`，401 表示未登录。

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/register` | body `{username, password}`；用户名 3-30 字符、密码 ≥6 位；重复用户名 400；成功返回 token + user |
| POST | `/api/auth/login` | body `{username, password}`；失败 401；成功返回 token + user |
| GET | `/api/auth/me` | 校验 token，返回当前用户 |
| GET | `/api/conversations` | 当前用户会话列表（id, title, model, updated_at） |
| POST | `/api/conversations` | 新建会话 `{title?}`，默认“新对话” |
| PATCH | `/api/conversations/{id}` | 重命名 `{title}` |
| DELETE | `/api/conversations/{id}` | 删除会话（级联消息） |
| GET | `/api/conversations/{id}/messages` | 会话消息列表（含 reasoning_content、annotations、server_tool_calls） |
| POST | `/api/chat/stream` | 发送消息并返回 SSE 流 |

**POST /api/chat/stream 请求体**

```json
{
  "conversation_id": 1,
  "content": "今天北京天气怎么样",
  "model": "deepseek-flash",
  "thinking": true,
  "web_search": true
}
```

后端处理：
1. 校验 JWT 与会话归属。
2. 插入 user 消息；若会话标题为“新对话”且为第一条消息，自动用前 30 字作标题。
3. 取该会话历史消息（role, content）构造 `messages`；按开关追加 `thinking`、`reasoning_effort`、`tools`。
4. 调官方 API `stream: true`，解析上游 SSE，向客户端发自定义 SSE 事件。
5. 流结束后保存 assistant 消息（content、reasoning_content、annotations、server_tool_calls）并更新 `conversations.updated_at`。

**SSE 事件格式**（`text/event-stream`，每条 `data: {json}\n\n`）：

| event | 数据 | 说明 |
|---|---|---|
| `reasoning` | `{"delta": "..."}` | 思维链增量 |
| `content` | `{"delta": "..."}` | 正文增量 |
| `search` | `{"type": "call_started"\|"call_completed", "call": {...}}` | 联网搜索过程 |
| `annotations` | `{"annotations": [...]}` | 最终引用来源 |
| `message` | `{"id": 123, "conversation_id": 1, "title": "..."}` | 消息保存完成与最终标题 |
| `error` | `{"detail": "..."}` | 出错 |
| `done` | `{}` | 流结束 |

### 5.4 前端设计

**页面**

- 未登录：居中登录/注册卡片（切换 tab），校验错误提示。
- 已登录：左侧栏 + 主区。
  - 左侧栏：顶部“新建对话”按钮；会话列表（当前高亮，悬浮出现重命名/删除按钮，重命名行内输入，删除有确认）；底部当前用户名与“退出登录”。
  - 主区：空会话显示欢迎语与示例问题；消息流：用户消息右侧气泡，助手消息左侧，含可折叠“深度思考”块、正文 Markdown、联网搜索过程/来源卡片、复制按钮。
  - 底部输入区：多行 textarea（Enter 发送，Shift+Enter 换行）；“深度思考”“联网搜索”开关按钮（选中高亮）；模型下拉 `DeepSeek-V4.1-Flash`（deepseek-flash）/ `DeepSeek-V4-Pro`（deepseek-v4-pro）；发送/停止按钮。
- 流式过程中：逐字追加渲染；自动滚动到底部（用户上滚时不强制）；停止按钮中止 fetch 并保留已生成内容。

**状态**：token 与 user 存 localStorage；会话与消息由 API 加载；流式响应通过 `fetch` + `ReadableStream` 手写 SSE 解析（因为 `EventSource` 不支持 POST 和自定义 Header）。

**Markdown**：`react-markdown` + `remark-gfm` + `rehype-highlight` + `highlight.js` 样式，代码块带复制按钮。

**样式**：仿参考图浅色风格（白色主区、浅灰侧栏、圆角输入框、蓝色主按钮），手写 CSS，不引入 UI 库。

### 5.5 认证

- 密码：`bcrypt` 哈希
- JWT：`python-jose` 或 `PyJWT`，HS256，`sub=user_id`，有效期 7 天，密钥 `JWT_SECRET`（环境变量，默认开发值）
- FastAPI 依赖 `get_current_user` 从 `Authorization: Bearer <token>` 解析

### 5.6 Docker 部署

- `backend/Dockerfile`：`python:3.10-slim`，安装 requirements，`uvicorn app.main:app --host 0.0.0.0 --port 8000`
- `frontend/Dockerfile`：多阶段：`node:22-alpine` 构建 `dist` → `nginx:alpine` 托管，`nginx.conf` 将 `/api` 反代到 `http://backend:8000`（支持 SSE：`proxy_buffering off`、`proxy_read_timeout 300s`、`proxy_http_version 1.1`）
- `docker-compose.yml`：
  - `mysql`: `mysql:8.0`，环境变量建库 `deepseek_chat`，数据卷，healthcheck
  - `backend`: build `./backend`，depends_on mysql healthy，env `DATABASE_URL`、`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`JWT_SECRET`
  - `frontend`: build `./frontend`，端口 `8080:80`，depends_on backend
  - 根 `.env` 提供 `DEEPSEEK_API_KEY` 等，compose 读取；`.env.example` 给出模板

### 5.7 gitflow 规范（详见 docs/gitflow.md）

- `main`：只经 PR 合入，远程开启分支保护（禁止删除、禁止直接推送、要求 PR）
- `dev`：集成分支，功能分支合并目标
- `feature/<task>`：每个任务从 `dev` 新建，完成合回 `dev`（`--no-ff`）
- 任务列表：`feature/backend-auth`、`feature/backend-conversations`、`feature/backend-chat`、`feature/frontend-auth`、`feature/frontend-chat-ui`、`feature/frontend-markdown`、`feature/docker`、`feature/docs`
- 全部完成：推送 `dev`，`gh pr create --base main --head dev`，PR 合并
- 分支创建、合并、PR 全部通过命令执行并记录；main 不直接 commit/push

## 6. 关键决策（已定）

| 决策 | 选择 |
|---|---|
| 联网搜索 | 官方 `deepseek_web_search` 工具（官方 API Key 已提供） |
| 模型名 | `deepseek-flash`（显示 DeepSeek-V4.1-Flash）、`deepseek-v4-pro`（显示 DeepSeek-V4-Pro） |
| 对话 API | `POST /api/chat/stream` 自定义 SSE 事件 |
| ORM | SQLAlchemy 2.x + PyMySQL |
| 密码哈希 | bcrypt（passlib 或 bcrypt 库） |
| JWT | PyJWT |
| 前端构建 | Vite 6 + React 18 + TypeScript |
| Markdown | react-markdown + remark-gfm + rehype-highlight |
| 测试 | 后端 pytest（auth、会话 CRUD、chat SSE 用 mock 上游）；前端 `npm run build` 通过 |
| 远程仓库 | `XiaoYuYolo/deepseek-chat`，public |

## 6.1 构建者审阅后补充的决策（均为作者决定，非用户指定）

1. **停止生成 / 上游失败时的落库**：客户端点“停止”导致断开，或上游报错/超时/断流时，后端在 `finally` 中把已收到的 `content` 与 `reasoning_content` 保存为 assistant 消息（可能为空则仍保存空串），保留已插入的 user 消息。正常结束时发 `done`；异常时先发 `error` 再发 `done`。刷新页面后可恢复已生成部分。
2. **新建对话**：点击“新建对话”立即 `POST /api/conversations` 创建空会话并选中（默认标题“新对话”）；首条消息后自动改标题。
3. **模型持久化**：`PATCH /api/conversations/{id}` 同时支持 `title` 与 `model`；切换模型下拉立即 PATCH 持久化；打开已有会话时下拉恢复该会话的 `model`。`/api/chat/stream` 请求体中的 `model` 为准，并在流结束后同步写入 `conversations.model`。
4. **上游事件样例**（实测官方 API 返回）：
   - `call_started`：`{"type":"call_started","step":0,"call":{"index":0,"id":"srvtoolu_...","type":"deepseek_web_search","kind":"deep_search","action":{"type":"search","queries":["..."]}}}`；`open_page` 动作为 `{"type":"open_page","url":"..."}`
   - `call_completed`：`{"type":"call_completed","step":0,"call":{"index":0,"id":"...","status":"completed","sources":[{"type":"url","url":"...","title":"...","snippet":"..."}]}}`；阅读网页时带 `page":{"url","title","published_at"}`
   - 最终 chunk 的 `delta.annotations`：`[{"type":"url_citation","url_citation":{"url":"...","title":"...","start_index":0,"end_index":48}}]`
   - 最终 chunk 的 `delta.server_tool_calls`：按步数组 `[{"index":0,"reasoning_content":"...","calls":[...]}]`，原样存 `messages.server_tool_calls`
   - 思考 + 联网时多段 `reasoning_content` 依次流式输出，后端将全部 `reasoning_content` 增量拼接存入一个字段；`step_reasoning_done` 忽略不转发
   - `deepseek-flash` 与 `deepseek-v4-pro` 均支持 `thinking`、`deepseek_web_search`（已实测）

## 7. 留给构建者的自由

- 具体 CSS 细节、组件拆分粒度
- 错误提示文案
- 是否使用 `passlib` 或直接 `bcrypt`
- 测试覆盖的具体用例数

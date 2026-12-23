# DeepSeek 聊天页面

仿 DeepSeek 网页版聊天应用：React + FastAPI + MySQL，支持登录注册、SSE 流式对话、会话管理、深度思考、联网搜索、Markdown 流式渲染、模型切换（DeepSeek-V4.1-Flash / DeepSeek-V4-Pro），Docker compose 三容器部署。

## 技术栈

- 前端：React 18 + TypeScript + Vite、react-markdown + remark-gfm + rehype-highlight
- 后端：FastAPI + SQLAlchemy 2 + PyMySQL + PyJWT + bcrypt + httpx
- 数据库：MySQL 8
- 部署：Docker Compose（frontend / backend / mysql）

## 文档

- 规格设计：`docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`
- 实现计划：`docs/superpowers/plans/2026-12-23-deepseek-chat-plan.md`
- Gitflow 规范：`docs/gitflow.md`

## 本地开发

```bash
# 1. 环境变量
cp .env.example .env   # 填入 DEEPSEEK_API_KEY

# 2. 数据库
mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS deepseek_chat CHARACTER SET utf8mb4"

# 3. 后端
cd backend && pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

# 4. 前端
cd frontend && npm install && npm run dev   # http://localhost:5173
```

## Docker 部署

```bash
cp .env.example .env   # 填入 DEEPSEEK_API_KEY
docker compose up -d --build
# 访问 http://localhost:8080
```

## 测试

```bash
cd backend && python -m pytest -q
cd frontend && npm test
cd frontend && npm run build
```

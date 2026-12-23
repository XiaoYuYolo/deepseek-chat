# Gitflow 分支规范

## 分支职责

| 分支 | 职责 | 规则 |
|---|---|---|
| `main` | 生产分支 | 只经 PR 合入；远程已配置规则集 `protect-main`：禁止删除、禁止强推、必须通过 PR 合并；不允许直接提交/推送 |
| `dev` | 集成分支 | 所有功能分支的合并目标；功能完成后推送远程 |
| `feature/<task>` | 功能分支 | 每个任务从 `dev` 新建；开发完成后合并回 `dev` 并删除 |

## 任务分支

- `feature/docs` — gitflow 文档
- `feature/backend-auth` — 后端基础与 JWT 认证
- `feature/backend-conversations` — 会话管理 CRUD
- `feature/backend-chat` — SSE 流式对话
- `feature/frontend-auth` — 前端初始化与登录注册
- `feature/frontend-chat` — 会话与聊天界面
- `feature/frontend-markdown` — Markdown 流式渲染
- `feature/docker` — Docker 容器化
- `feature/integration` — 集成验证与 README

## 提交规范

- `feat:` 新功能
- `fix:` 修复
- `chore:` 构建/配置
- `docs:` 文档
- `test:` 测试

## 工作流程

```bash
git checkout dev && git checkout -b feature/<task>
# 开发、测试、提交
git checkout dev && git merge --no-ff feature/<task> -m "merge: feature/<task> 合入 dev"
git push origin dev
git branch -d feature/<task>
```

全部功能完成后：推送 `dev` → `gh pr create --base main --head dev` → PR 合并到 `main`。

## 分支保护

远程仓库 `XiaoYuYolo/deepseek-chat` 已通过 GitHub Rulesets 启用 `protect-main`：

- 规则类型：`deletion`（禁止删除 main）、`non_fast_forward`（禁止强推）、`pull_request`（必须经 PR 合入）
- 目标：默认分支 `main`
- 管理命令：`gh api repos/XiaoYuYolo/deepseek-chat/rulesets`

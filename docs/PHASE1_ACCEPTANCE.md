# Phase 1 本地验收与切换记录

2026-12-13 · dev · Windows / Python 3.13 / Node 24

## 已验证

- 在 backend 运行 `uv sync --locked` 和 `uv run --locked python -m pytest -q`，248 项通过。覆盖应用工厂、配置、错误响应、连接和事务、健康检查、静态资源、公开内容、附件、积分和迁移。测试专用路由检查 HTTPS 会话 Cookie 属性和同主机回传，公共页面不主动发 Cookie。未加入登录端点。
- 在 gellow-homepage/backend 使用新版虚拟环境的 Python 运行 `-m pytest -q`，16 项通过。旧库驱动用临时 SQLite 替换。
- 在 gellow-blogpage 运行 `node --test scripts/test-legacy-post-redirect.mjs scripts/test-sec01-upload.mjs`，8 项通过。`npm run build` 成功，包含 main 的 ff46b93 新文章、游戏和三张补齐的图片。仍有大于 500 kB 的分块提示。
- 在 backend 运行 `uv run --locked python check_local.py`。临时 v1 库升级到 v2，VitePress 转发到本机随机端口 Flask。检查游戏页面、健康、公开内容、提交和读取积分、负分错误和附件缺失。真实 HTTP 已跑通，未进行浏览器视觉和真实登录验收。

## 发布前检查和回退

1. 保留原域名路由和旧应用版本，记录当前配置。停止写入并独立备份。在隔离环境验证目标数据库驱动的参数、事务、RETURNING 与连接清理。禁止把本地 SQLite 文件当成无状态部署的持久存储。
2. 本地副本按 [后端手册](../backend/README.md) 升级。核对表结构、行数、文章和附件，抽测积分读写。远程 Turso 需要独立验证迁移工具，不直接运行本地命令。
3. 在预发布 HTTPS 同一域名下将 health、scores、content 和 attachments 的 API 路由转给新应用。保留静态路径与上传隔离。VitePress 本地代理只在 dev server 生效。切换前将游戏的 GELLOW_CONTENT_API_BASE 指向该站点 origin，并验证请求没有绕过代理。当前生产域名仍走原后端。
4. 验证页面和接口状态、错误格式、缓存、Cookie 域与属性。Phase 2 登录后再验收实际浏览器会话和 CSRF。Linux/Vercel 构建按此前要求延期，真实 Turso、线上路由和部署均未执行。
5. 获得发布授权后才切换。若有错误，停止新写入，保留新库，恢复旧应用与路由。核对切换后新增数据，完成增量处理后再恢复写入。原库仅为 v1 时只可恢复积分服务。

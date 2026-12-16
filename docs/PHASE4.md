# Phase 4 · Blog 用户管理

2026-12-14，Phase 3 本地提交 745bdad，Phase 4 在 dev 完成隔离验收。仅 personal-blog 使用。生产仍为 Phase 2，未修改线上数据库或分配真实管理员。

## 入口和操作

管理员在博客 /account 登录后点“用户管理”。后台地址 /api/auth/admin 由 Flask + Jinja2 动态渲染，复用 Blog 的会话、CSRF 和 Vercel 单层动态路由。未登录返回 401，缺少 user:read 返回 403。后台页面和用户数据禁止缓存，构建的公开 dist 不包含后台模板或用户列表。

- 每页显示 12 个账号，按编号倒序。输入用户名、邮箱片段或完整编号后搜索，重置恢复第一页。
- 选择账号可看编号、邮箱、注册时间、启用状态、角色和权限。禁用时显示的权限是账号的角色配置，禁用账号不能登录或使用会话。
- 授予和移除 note_reader、admin 使用 role:assign。授予管理员后目标须重新登录。
- 启停使用 user:manage。禁用立即撤销会话，重新启用后需重新登录。不能操作自己的角色或状态。变更需确认，失败时页面显示原因。

## 接口和代码

GET /api/auth/users?q=...&page=1 与 GET /api/auth/user?user_id=... 要求 user:read。POST /api/auth/status 接受 JSON 字段 user_id（正整数）和 enabled（布尔值）。POST /api/auth/roles 沿用 [Phase 3](PHASE3.md)。写操作须携带 X-CSRF-Token，实际写入时再次检查当前登录会话和授权。列表不返回密码哈希或会话。

编辑 backend/app 下路由、服务、模板后，在 backend 运行 python sync_blog.py。随后用 python sync_blog.py --check 校验博客函数包。Warp 不注册这些路由。

## 验收

在 backend 运行 uv run --locked python -m pytest -q，290 项通过，包含真实临时 SQLite、模拟 Turso、会话撤销、失权和 Warp 隔离。运行 uv run --locked --with playwright python check_blog_admin.py 使用本机 Chrome 和新建临时数据库验证账号入口、搜索、取消、双向角色和状态变更、自身保护及 375 像素布局。脚本结束自动关闭本机服务。gellow-blogpage 的 npm run build 与 node --test scripts/test-*.mjs 通过，共 12 项前端测试。

生产发布前需先执行并核对 Phase 3 迁移，确认首位管理员的身份及初始化方式。Phase 4 无额外表结构。没有在生产环境测试写入。

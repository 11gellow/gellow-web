# Phase 3 · 博客角色与权限

2026-12-14，dev 本地验收。只在 personal-blog 注册 API，沿用博客的同源会话和 CSRF 机制。Warp 默认工厂无认证或权限路由。公开笔记列表保持原状。线上仍为 87d61be，未迁移或部署。

| 身份 | 来源 | 额外权限 |
| --- | --- | --- |
| guest | 无有效会话 | 无 |
| user | 注册时自动加入，迁移时补齐旧账号 | 无 |
| note_reader | 管理员授予 | note:read |
| admin | 首次通过运维命令，之后由其他管理员授予 | note:read、user:read、user:manage、role:assign |

已登录用户可有多个角色，权限取并集。角色存放在 roles、permissions、user_roles、role_permissions，未把权限写进 Cookie。每次请求从有效会话和数据库重查。提为管理员时撤销该用户原有会话，要求重新登录。禁止修改自己的角色。禁用、删除最后一个有效管理员或撤销其管理员身份会被数据库拒绝。禁止在注册时指定角色。

## 接口

- GET /api/auth/access 返回本人角色、权限。游客返回 guest 和空列表。
- GET /api/auth/me 登录后返回 user、roles 和 permissions。账号页显示本人编号、身份和权限。
- GET /api/auth/note-access 要求 note:read，仅验证授权，不返回正文。Phase 6 的私有内容接口必须独立应用服务端装饰器。
- GET /api/auth/roles?user_id=42 要求 user:read，返回目标账号角色与权限。
- POST /api/auth/roles 要求 role:assign、JSON 与有效 X-CSRF-Token。请求示例为 `{"user_id":42,"role":"note_reader","action":"grant"}`。角色仅可为 note_reader 或 admin，操作仅可为 grant 或 revoke。权限在写入 SQL 中再次核对。成功后重新查询可见新权限。
- 身份缺失或失效返回 401，权限不足或 CSRF 无效返回 403，格式错误 400，目标不存在 404，重复操作或目标状态冲突 409。管理界面及 user:manage 相关账号管理操作留在 Phase 4。

## 初始化和验证

在 backend 目录执行。先备份所选数据库。SQLite 本地初始化支持重复执行，不替换已有账号。管理员必须是已启用的真实账号，使用账号页显示的编号和已核实的邮箱，密码只在本机隐藏提示输入。示例值仅供本地演练。

```powershell
uv run --locked python -m flask --app app:create_app init-local-auth --database ./instance/account-demo.sqlite3
uv run --locked python -m flask --app app:create_app bootstrap-blog-admin --database ./instance/account-demo.sqlite3 --user-id 42 --email owner@example.com
python sync_blog.py --check
uv run --locked python -m pytest -q
```

Turso 的运维工具不放入 Vercel 函数包。明确设置目标的 TURSO_DATABASE_URL 和 TURSO_AUTH_TOKEN，先在隔离库核实。生产需获得授权并备份，检查用户数、已有角色与恢复点。工具只接受与环境配置完全相符的主机名。旧版仅有账号表的库先迁移，随后发布博客并验证，再由持有账号密码的操作者初始化首位管理员，不需要向他人发送密码。

```powershell
uv run --locked python blog_operator.py --host <目标主机名> migrate
uv run --locked python blog_operator.py --host <目标主机名> bootstrap --user-id 42 --email owner@example.com
```

先核对旧用户均有 user，确认没有未经授权的 admin。保留原账号数据和迁移备份。出现应用问题先回退博客版本，保留新增关联数据，不删除用户表。禁止使用旧四表校验工具覆盖账号库。

## 验收记录

后端 285 项通过，包含隔离 SQLite 的博客工厂、角色矩阵和模拟 Turso 协议。前端构建成功，12 项 Node 测试通过。未对真实 Turso 执行 Phase 3 写入，未进行生产或浏览器界面验收。

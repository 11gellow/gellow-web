# Phase 2 · 本地账号与方案 D

2026-12-14 用户更正主页为 blog.gellow.top。账号中心 /account 和同源 /api/auth/* 仅部署在 personal-blog，Warp 不加载认证。已按授权备份并新增认证表，原有四张表逐行核对通过。博客生产变量独立配置。开发环境先执行 python backend/sync_blog.py --check 验证函数代码，再在本地 Flask 设置 GELLOW_BLOG_LOCAL=1 并启动 VitePress。旧版独立打包步骤不再用于账号发布。

2026-12-13，dev。保留 Vercel 与东京 Turso。ECS 保留旧快照，定时备份不覆盖线上后续变动。

## 在 backend 目录运行（PowerShell）

以下步骤使用新的本地测试文件，若目标已存在，先选择不同的文件名。仅在回环地址开发时使用 HTTP。

```powershell
uv sync --locked
$env:GELLOW_DB_ENGINE = "sqlite"
$env:GELLOW_DATABASE_PATH = Join-Path $PWD "instance/account-demo.sqlite3"
$env:GELLOW_SECRET_KEY = uv run --locked python -c "import secrets; print(secrets.token_hex(32))"
$env:GELLOW_LOCAL_HTTP = "1"
uv run --locked python -m flask --app app:create_app init-local-auth --database $env:GELLOW_DATABASE_PATH
uv run --locked python -m flask --app app:create_app run --host 127.0.0.1 --port 5001
```

打开 http://127.0.0.1:5001/account 。仅初始化账号表即可使用此页面。需要公开接口时先按后端手册准备 v2 的新副本，再在该副本初始化账号表。不要将已加入账号的库交给只认四表的 ECS 工具。

## 行为

GET /api/auth/csrf 获取 csrfToken。写请求使用 JSON 与 X-CSRF-Token，登录和退出后采用新令牌。POST /api/auth/register 提交 username、email、password，成功 201。用户名 NFKC 后 3–24 个汉字、英文字母、数字或下划线。用户名与邮箱忽略大小写判重。邮箱仅校验格式，不代表验证了归属。密码 12–128 个可打印字符，Werkzeug scrypt 存储。

POST /api/auth/login 提交 identifier（用户名或邮箱）和 password。GET /api/auth/me 返回当前用户，未登录 401。POST /api/auth/logout 撤销该会话。会话 12 小时，服务端存摘要，禁用账号时触发器清理所有会话。每个来源地址每十分钟最多 5 次注册、10 次登录。限流以服务端 remote_addr 为准，部署后需验证代理转发的客户端地址。缺少至少 32 字符的随机 GELLOW_SECRET_KEY 时认证不可用。生产须持久化密钥，HTTPS，禁止设置 GELLOW_LOCAL_HTTP。

## Vercel 构建与发布边界

在 backend 运行 `uv run --locked python build_vercel.py instance/phase2-preview`，目标须尚不存在。只打包 Git 跟踪的应用和前端文件，生成独立入口与 hnd1 配置。旧 gellow-homepage 入口仅更新区域，不能用于发布新账号接口。需要比较延迟时使用不同目录与 --region hkg1 或 iad1 构建对照版本。对相同隔离库分别测健康检查、查榜和登录的冷启动与热请求，再比较中位数和高分位数。

预览环境需独立 Turso 数据库和独立密钥。设置 GELLOW_DB_ENGINE=turso、TURSO_DATABASE_URL、TURSO_AUTH_TOKEN、GELLOW_SECRET_KEY。先备份，确认目标，再在隔离库用应用上下文显式调用 app.auth_schema.initialize_auth()。应用导入不自动建表。上线前核对用户表、触发器和唯一约束，验证 HTTPS 登录和退出，另获授权再操作生产。回退保留账号表并恢复旧部署。不可将 instance 目录整体上传。

## 验收

新后端 273、旧后端 16、前端 8 项通过。Chrome 临时库完成注册、登录、刷新、退出与再次刷新。VitePress 联调和博客构建通过。独立东京包本地确认首页、账号页、CSRF、健康、真实 Turso 成绩及公开内容读取。远程认证写入通过本地 HTTP 模拟协议验证，真实 Turso 仅执行只读查询和回滚。未部署预览或生产，未修改线上表，东京实际提速尚未测量。

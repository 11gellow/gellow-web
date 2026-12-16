# Phase 5 · Blog 第三方登录

Blog 账号中心自定义用户名已在 dev 本地通过验证，后端 303 项、前端 12 项及 375px 模拟第三方改名重登通过。沿用注册规则和唯一索引，账号编号与绑定不变。未发布。用户反馈线上 Google 登录成功。

生产更新 · 218d665 已合并到 GitHub main 和 dev。已获授权并完成 Turso 备份、恢复演练和 Phase 3～5 迁移，原七表 18 行逐行一致。备份在 dev 本机 backend/instance/blog-before-phase345-218d665，未入库。Blog 两家授权入口、取消与重放、匿名后台拒绝已实测。首次管理员待用户注册指定，真实授权与令牌交换待验证。

仅 personal-blog 启用。Warp 不注册接口。未配置的服务商不显示按钮。入口为 /account，登录后需确认绑定，回调固定返回账户页。每个浏览器以最近一次发起的授权为准。

## 上线准备（已核对生产变量名，待迁移和真实联调）

1. [GitHub OAuth App](https://github.com/settings/developers) 主页填 https://blog.gellow.top，回调精确填 https://blog.gellow.top/api/auth/github-callback 。使用 user:email 读取已验证主邮箱。
2. [Google Cloud](https://console.cloud.google.com/auth/clients) 配置同意屏幕与 Web 应用客户端，授权重定向 URI 填 https://blog.gellow.top/api/auth/google-callback 。范围 openid email，测试模式需添加测试账号。
3. 将 GITHUB_CLIENT_ID、GITHUB_CLIENT_SECRET、GOOGLE_CLIENT_ID、GOOGLE_CLIENT_SECRET 设置到 personal-blog 的 Production 服务端环境。密钥用敏感变量，不放入前端或 Git。
4. 获得授权后先备份并验证 Turso 快照，确认 Phase 2 表完整。在 backend 使用目标库环境变量，依次运行 uv run --locked python blog_operator.py --host 实际主机名 migrate 和同参数的 oauth 子命令。前者初始化 Phase 3 权限，后者新增 external_identities、oauth_flows 和过期索引。Phase 4 无额外表。
5. 发布 Blog 后分别验证真实授权、取消、同邮箱冲突、绑定、退出重登和权限。回退时禁用对应变量并重新部署或回退部署，保留关联记录。仅第三方登录的账号在对应服务停用期间需要其他已绑定方式。

## 设计和验证

服务端按 (provider, subject) 查找。新用户须有已验证邮箱，自动创建普通账号，密码位使用不可验证的占位值。相同邮箱阻止隐式合并。已登录用户可明确绑定另一身份，每个平台最多一个，冲突不覆盖。绑定和发会话同事务，仍执行本地禁用和 RBAC。无自动管理员，无第三方令牌持久化。

POST /api/auth/oauth 需要 CSRF 和明确意图。state 一次性消费，绑定浏览器、原会话和服务商，十分钟过期。两家均使用 PKCE S256。Google 通过固定 JWKS 验证 RS256、签发方、受众、时间及 nonce。参考 [GitHub OAuth](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps) 与 [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect)。

本地 backend 运行 uv run --locked python -m pytest -q（302 passed，含模拟 Turso 和签名测试），uv run --locked --with playwright python check_blog_oauth.py（Chrome 375px 模拟授权往返），python sync_blog.py --check。gellow-blogpage 构建通过，node --test scripts/test-*.mjs 共 12 项通过。未连接真实提供商验证。

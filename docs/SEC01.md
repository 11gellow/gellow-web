# SEC-01：旧管理与上传隔离及 L1 教学

2026-11-04 用户授权；Phase 0 已保存为 5ef7741。本地练习、Review、复盘、整合与最终回归已完成；2026-11-04 开发者在验收汇报后指示“进行下一步”，确认创建 dev 最终功能提交。本提交保存本任务；未 Push、合并 main 或部署。

## 业务范围与调用关系

目标是隔离旧匿名管理读取/写入和上传，保留公开文章、旧附件读取和积分，不同时实现用户系统。

- Flask 请求 → before_request 临时隔离 → 被隔离端点直接返回 403 JSON/no-store；其他请求进入原路由 → libsql → 响应。
- Blob 请求 → Node handler → 直接拒绝，不解析正文、不导入 SDK、不生成令牌；新请求和上传完成回调均拒绝。
- pytest → 本地临时 SQLite/假 libsql 模块 → Flask test_client；dotenv 与网络被测试夹具禁用。只验证本地 HTTP 行为，不证明 Turso 驱动或生产部署成功。

本轮改动仅旧 app.py、Blob handler、隔离测试/pytest 配置和文档，未修改 Vercel 配置或前端。原 Blob 代码可从 Git 基线恢复，不复制进公开静态资产。恢复功能必须先完成真实服务端认证授权，不能靠开关绕过隔离。

## 暴露面只读检查

Vercel 插件 get_project/get_deployment/list_project_domains 返回：personal-warp、personal-blog 的当前 production 分别为 dpl_4NVWU1SZvQqDxGegDTRbqV2Xi9Dp、dpl_5sW8pcDcyKE8EKob73EePG8ekU31；Git 来源 main 6a3b09c。平台 SSO 配置为 all_except_custom_domains，所以不能把预览访问保护推定为自定义域名已保护。

插件 fetch 会使用临时分享链接，不适合匿名暴露检测，因此通过不带 Cookie/平台凭据的独立 HTTP GET，只记录状态、类型、JSON 顶层键和条目数量，不保存正文。

| 匿名 GET | 本轮结果 | 可以得出的结论 |
| --- | --- | --- |
| warp.gellow.top/api/health | 200 JSON，ok | 健康路径可达 |
| warp.gellow.top/api/content/admin | 200 JSON，posts/settings，7 条 | 管理读取匿名暴露；不在文档复制正文 |
| warp.gellow.top/api/content/public | 200 JSON，7 条 | 公开内容可达 |
| warp.gellow.top/api/scores?limit=1 | 200 JSON，scores | 公开积分读取可达 |
| blog.gellow.top/api/blob-upload | 405 JSON | handler 路径存在；不能据此推定匿名 POST 成功/失败 |

未发送生产 POST/PUT/DELETE、上传文件、请求真实令牌，也未读写生产数据库凭据。管理写/上传风险由源码与当前部署提交对应关系支持，未做实际写入验证。相关生产发布及平台隔离仍待明确发布任务，不自动执行。既有令牌和公共文件不会因本地禁用自动撤销。

## 本次学习与练习

等级 **L1**；仅一个练习点 **L1-SEC01-A**，位于 learn：

`gellow-homepage/backend/tests/exercises/sec01/test_response_contract.py`

输入为真实本地 test_client response；在 assert_isolated_response 中补全状态码、JSON 字典、Cache-Control 三项断言，满足注释给出的契约，然后移除 NotImplementedError。保留 is_json 断言与调用方。这个测试检查实际被隔离的管理响应，不更改访问控制，也不制造安全漏洞。先说出每项断言的用途，再尝试编码；需要时可请求 Hint 1～4。

Codex 已完成安全拦截、测试夹具、正式回归和 JS 入口；开发者负责本次响应断言。dev 完整参考不主动展示。两个工作区安全运行代码一致；开发者的四行断言（含既有 is_json）已经选择性整合到 dev，dev 仅清理了完成后的教学 TODO 注释，learn 文件保持原样。没有整分支合并。

## 验证命令与预期

在 PowerShell：

```powershell
Set-Location G:/python_code/gellow-web-learn/gellow-homepage/backend
uv run --no-project --with 'Flask>=3,<4' --with pytest python -m pytest -q
uv run --no-project --with 'Flask>=3,<4' --with pytest python -m pytest tests/exercises/sec01/test_response_contract.py -q
Set-Location G:/python_code/gellow-web-learn
node --test gellow-blogpage/scripts/test-sec01-upload.mjs
```

历史准备时正式 Python 16 通过、Node 7 通过、learn 练习 1 预期失败；开发者完成后 learn 练习单独运行 1 通过，整合后 dev 最终运行正式回归加练习共 17 通过、Node 7 通过。pytest.ini 默认不递归 exercises，显式传练习文件才运行。uv 临时提供 Flask/pytest，不修改全局 Python 或生产依赖；首次运行需要下载依赖。

正式用例验证管理 GET/HEAD、写接口、上传及预检、编码 URL、伪造客户端身份均不能进入旧处理器/数据库；上传拒绝不读取流；内容/设置/附件无意外写入；公开正文过滤、旧附件、积分读写与主页静态资源保留。Node 用例覆盖 Fetch 和 Vercel response 两种 handler 调用形式、令牌/回调拒绝。

## Review 与提交门槛

本地代码 Review 通过，安全拦截不存在教学 TODO；开发者在分步提示后完成练习，并能说明 assert 条件不符会报错。实际代码已与参考比较：行为等价，字典空格为风格差异，优先采用开发者版本。学习复盘见 LEARNING。最终回归 17 个 Python / 7 个 Node 通过，git diff --check 通过。开发者已确认本次任务完成并授权进入本地提交步骤；本提交满足教学流程门槛，不自动 Push、合并 main 或部署。完整请求生命周期与独立测试设计的掌握情况仍需后续练习观察。

本次 Review 未发现该切片的阻断问题：Flask 对已登记危险端点的正常请求/HEAD/自动预检在路由前拒绝，Node 在读取请求体或 SDK 前拒绝；公开内容/旧附件/积分有本地回归。旧 app 导入即建表、Turso 实测、现有有效令牌和生产发布不在这次已验证范围。

快照入口为共享 .git/gellow-recovery，恢复步骤见 WORKFLOW；dev 实现由本次功能提交保护；learn 教学工作文件仍未提交，保留独立快照。

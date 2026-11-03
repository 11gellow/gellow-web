# 长期技术决策

日期均为 2026-11-04。已确认只记录用户授权的基线；候选不构成实施授权。

## D-001｜保留网站、模块化单体与教学工作流

- 状态：已确认。
- 背景与问题：长期维护和学习不能被一次性重写替代。
- 最终选择：VitePress 静态公开博客 + Flask 模块化单体 + Jinja2 首版后台；main/dev/learn 与独立 Worktree，参考实现先保留未提交，教学验收后提交。
- 原因：复用现有功能，缩小每次任务，优先开发者理解与代码所有权。
- 替代方案：整体重写、微服务、直接将 AI 答案提交；用户规范明确不采用。
- 影响：按阶段迁移，不整体合并 learn，不自动推送部署；未提交代码需本地快照。
- 确认依据：本轮用户明确指定两份原始规范为长期依据，见 specs/。
- 新旧关系：无。
- 架构与事实：ARCHITECTURE、WORKFLOW；本轮创建两分支，旧历史原样保留。

## D-002｜保留既有 Turso，本地 SQLite；生产兼容性门槛

- 状态：已确认（现有系统保留与本地 SQLite 范围）；生产新系统驱动/迁移工具候选见 D-003。
- 背景与问题：旧库仅支持远程 Turso，导入即写库；Windows 学习和测试需要隔离、可重复环境。
- 最终选择：不迁移/替换现有生产 Turso；新工程本地与测试优先标准库 SQLite，数据访问隔离驱动差异；优先继续评估 Turso，验证通过后才接入新工程。
- 原因：满足用户保留和优先评估要求；本机 sqlite3 可用，官方 libSQL 声明 SQLite 兼容。已核查 PyPI libsql 0.1.11 有 CPython 3.13 Windows/Linux wheel。
- 替代方案：立即换 PostgreSQL 增加迁移成本；本地直连生产库可能有写入副作用；现在都不采用。
- 影响：不得把 SQLite 测试推定为 Turso 验收；生产接入前验证连接、关闭、回滚、并发、外键、RETURNING、迁移及 Vercel 打包。无线上建表授权。
- 确认依据：用户总规划技术栈和本轮保留代码/历史要求；本条不代表用户已批准未知生产驱动。
- 新旧关系：无。
- 相关证据：[官方 SDK](https://github.com/tursodatabase/libsql-python)、[Flask SQLite 教程](https://flask.palletsprojects.com/en/stable/tutorial/database/)、[PyPI 元数据](https://pypi.org/pypi/libsql/json)，核查日期同上。

## D-003｜待验证的依赖与部署集成

- 状态：待确认。
- 背景与问题：源码 requirements 不一致，尚无锁文件/迁移/隔离云端验收，当前跨域 API 不满足目标同源 Session 方案。
- 最终选择：未确认；候选 uv + pyproject.toml + 锁文件、pytest、libsql 精确版本及迁移方案；应用工厂、同源 /api 代理。
- 原因：用户要求先核查兼容性；[Flask 官方工厂模式](https://flask.palletsprojects.com/en/stable/patterns/appfactories/)支持隔离应用配置。
- 替代方案：保留 requirements 或其他成熟迁移工具；最终工具组合尚未比较，不凭 AI 偏好批准 ORM。
- 影响：P1-01 可做已授权目标内最小工厂方案；远程 DB、迁移和生产入口切换需隔离验证及后续授权，不在 Phase 0 实施。
- 确认依据：仅为 Phase 0 提案，生产实测和具体版本未确认。
- 新旧关系：补充 D-002，不替代。
- 相关架构：ARCHITECTURE；验收 P1-02/P1-03/P1-06。

## D-004｜旧管理和上传临时隔离

- 状态：已确认（SEC-01 授权范围内的临时实现选择）。
- 日期：2026-11-04。
- 背景与问题：匿名线上 GET /api/content/admin 返回 200，源码的管理写/上传未鉴权；尚无正式认证基础。
- 最终选择：旧管理读取/写入与 Flask/Blob 上传入口统一拒绝，返回 403 JSON、no-store；保留公开内容/附件读取/积分；不做临时管理密码或可重启用开关。
- 选择原因：直接消除这些入口的新请求处理路径，以小任务隔离风险，避免提前实现完整账号系统。
- 替代方案：只改 CORS/隐藏按钮无法阻止直接请求；临时密钥认证增加密钥与授权流程，超出本切片必要范围；删除整个后端会破坏积分。
- 影响：旧迁移工具和管理写入/上传暂不可用；恢复必须在成熟认证授权和测试完成后的独立任务中进行。已公开附件和既有有效 Blob 令牌不因此被撤销；生产环境仍需单独发布/核验。
- 确认依据：用户本轮“先保存 Phase 0 文档，然后开始 SEC-01，遵守双分支教学流程”；SEC-01 已有隔离验收目标。未授权部署或生产配置变更。
- 新旧关系：补充 D-001，不替代未来正式认证/RBAC 规划。
- 架构/证据：[SEC-01](SEC01.md)、ARCHITECTURE；参考 [Flask 请求前处理](https://flask.palletsprojects.com/en/stable/api/#flask.Flask.before_request)、[官方测试指南](https://flask.palletsprojects.com/en/stable/testing/)。

D-003 实施事实补充（2026-11-04）：P1-01 在既定授权范围内实现最小应用工厂、独立配置、健康路由和 pytest 骨架；验证结果见 P1_01.md。此事实不把生产驱动、依赖锁定或部署方案自动升级为已确认；uv 临时依赖继续沿用 SEC-01 的本地验证方式，具体依赖治理留 P1-02。

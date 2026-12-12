# ECS-01 数据迁移记录

初始记录。2026-12-13，Phase 1 已提交 9bdb424。当前线上仍使用 Turso，未变更 DNS、Vercel、Nginx 或生产读写。

## 当前状态（2026-12-13，优先于下方记录）

用户选择 ECS 同机 Flask + SQLite，DNS 由用户稍后处理。dev 部署源为 9bdb424 的 backend/app 与旧主页 frontend，Docker Python 3.13 + Waitress，绑定 127.0.0.1:18551。依赖由 uv export --locked --extra ecs --no-dev --no-emit-project 导出，下载带哈希的 Linux wheels 后离线构建。构建目录仅放代码、静态主页、Dockerfile、requirements.txt 和 wheels，不得包含备份或环境文件。

Turso /dump 原件及恢复副本保存在本机 backend/instance/ecs-20261213021045 和服务器 /srv/gellow-web/migration/ecs-20261213021045。SHA-256 对应一致。源库四表逐行比对通过，成绩 5、文章 7、设置 4、附件 2。自增序号和附件字节一致。本次快照时旧站仍运行，尚非最终切换点。

服务目录 /srv/gellow-web，数据 data/gellow.sqlite3，gellow-backup.timer 每日北京时间 04:15 运行，backups 保留最近 30 份。首份已恢复至独立临时文件并验证。日常备份与数据库同盘，本机额外保留首次迁移备份。后续表结构变化时同步更新校验器。当前 249 测试通过。

Nginx 已加载 bootstrap.conf，仅健康检查与 ACME 验证入口可用，未开放写入。指定域名直连 ECS 公网 HTTP 返回 403 Non-compliance ICP Filing。不要切换 DNS。原域名仍指向 Vercel。先处理阿里云备案接入，确认公网健康检查，再安排域名证书和切换窗口。warp.conf 为未启用的 HTTPS 模板，需有效证书并通过 nginx -t。切换前冻结旧写入口，重新导出完整源库并比对增量，停容器后以独立新副本切换，检查权限与恢复点。验证后才能移除积分 POST 的写入限制。回退前先核对新写入。禁止将本次仍在更新的旧库与新库并行开放写入。

## 初次演练

ECS 有 Python 3.14 和 SQLite 3.46.1。已创建仅 root 可访问的 /srv/gellow-web/migration。演练目录 rehearsal.HnkWskm6 仅有四张表的合成数据和核对工具，不可用于线上启动。SSH 传输后核对文件 SHA-256，通过 SQLite backup 恢复，再对比四张表逐行摘要、二进制附件、自增序号和完整性。dev 后端 249 项通过。

## 原切换计划

1. 确认目标架构。可将 Flask 和 SQLite 放在同机，需为应用准备非 root 身份、兼容 Python 环境及 HTTPS 入口。若保留 Vercel 计算层，需使用支持远程连接的数据库服务。当前未决定。
2. 获取授权的完整 Turso 导出或可用连接配置，禁止将凭据、数据库、备份或私有内容加入 Git。Vercel 的敏感变量不可读回。只读公开 API 无法替代全量导出。
3. 识别源库所有表、约束和数据范围。未知表或兼容性异常必须保留原始快照并暂停自动升级。先演练，最终冻结写入后再取最新一致快照并核对增量。
4. 保留独立原始备份，传输后验证文件摘要。SQLite 路线以 migrate-local-public 制作新副本，在 backend 运行 uv run --locked python verify_snapshot.py 原始快照 新副本。核对序号、行数和内容，验证服务读写、恢复及持久化。
5. 切换期间只保留一个写入端。确认旧入口已停止写入后切换并验收。失败时停写，先保存新数据并处理增量，再恢复旧路由与 Turso。不得删除原库。

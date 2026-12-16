# Phase 6 · Blog 私有笔记

账号中心按 note:read 展示入口。管理员和笔记读者共用一套私有笔记。普通用户与访客不能读取。现有公开 NOTE 保持公开，Warp 不接入。没有迁移真实内容。

## 数据与访问

private_notes 保存作者、标题、唯一 slug、Markdown、状态与时间，按状态和更新时间分页。private_files 以笔记编号和文件名唯一定位二进制附件。用独立表隔离原有公开查询。正文和附件的源文件须放在所有工作区之外，禁止放入 VitePress、公开仓库或公开 Blob。小附件随库备份，代价是读取时整文件传输，每个文件及 Markdown 限 1 MiB。

同源 GET /api/auth/notes、/api/auth/note?slug=…、/api/auth/note-file?slug=…&name=… 每次重查会话、权限和发布状态。访客 401，普通用户 403，授权后草稿和缺失资源统一 404。响应禁止缓存及外部资源加载。Markdown 禁用原始 HTML，图片使用同一笔记内的文件名，PNG、JPEG 和 GIF 内联，其余作为下载。撤权影响后续请求，无法收回已下载的副本。

## 运维

生产已完成建表。发布前备份并验证当前库，在 backend 配置 TURSO_DATABASE_URL 与 TURSO_AUTH_TOKEN，核对目标主机。先运行建表命令，再发布 Blog。导入使用库外源文件，标题、slug 和文件名可能出现在命令历史或请求日志中，避免使用敏感标识。

```powershell
uv run --locked python blog_operator.py --host $hostName notes
uv run --locked python blog_operator.py --host $hostName import-note --author 1 --slug demo --title "示例" C:\Private\demo.md C:\Private\diagram.png
uv run --locked python blog_operator.py --host $hostName publish-note demo
```

导入默认草稿，重复 slug 不覆盖。正文引用示例为 `![示意图](diagram.png)`（仅示例语法）。发布仅对有权限的读者生效。回退应用时保留私有表。

## 本地验收

后端 304 项通过，含 Turso 协议模拟、草稿隔离、附件直链、撤权和回滚。Blog 静态构建及前端 12 项通过，扫描 dist 未发现测试正文、附件标记或私有模板。Chrome 375px 模拟用户读取图片与 Markdown，登出后重访详情及附件均为 401。管理员和第三方登录浏览器回归通过。

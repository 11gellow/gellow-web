# 架构与模块边界

[Phase 6.5](PHASE6_5.md) 在 dev 扩展 Phase 6。Blog 新增文章库及作者管理，五种可见范围共用正文和附件过滤，保留静态 Git 文章。生产 Turso 已完成四表增量迁移及原表逐行核对，随 Phase 6 和 6.5 一同发布。

[Phase 6](PHASE6.md) 私有笔记本地验收通过。采用独立表、服务器渲染和逐请求授权，保留公开 NOTE。生产进度见上方。线上已按指定账号授予首位管理员，旧会话失效，线上权限映射及内存副本后台访问通过。

2026-12-14 [Phase 5](PHASE5.md) Blog 第三方登录与绑定本地通过，沿用本地角色，以稳定身份标识防止同邮箱误合并。Warp 不变。已核对 Vercel 变量名，线上仍为 Phase 2 表结构。迁移前保留密码登录，关闭第三方入口且不授予管理权限。待授权迁移及真实授权验证。

2026-12-14 Phase 3 已提交至本地 dev（745bdad）。[Phase 4 博客管理后台](PHASE4.md) 本地验收完成。选择服务端渲染和现有 Blog 同源路由，避免将后台数据写入公开静态产物。Warp 不变。线上仍为 Phase 2，未推送、部署或操作线上数据库。

2026-12-14 [Phase 3](PHASE3.md) 博客 RBAC 本地验收完成。线上仍为 Phase 2。按用户要求只在 Blog 启用，Warp 不注册相关路由。角色在数据库实时查询，增加一次关联查询以使撤权即时生效。首位管理员仅通过受控命令初始化，避免首个注册者自动获得管理权。

2026-12-14 用户更正主页为 blog.gellow.top。账号中心 /account 和同源 /api/auth/* 仅部署在 personal-blog，Warp 不加载认证。已按授权备份并新增认证表，原有四张表逐行核对通过。博客生产变量独立配置。开发环境先执行 python backend/sync_blog.py --check 验证函数代码，再在本地 Flask 设置 GELLOW_BLOG_LOCAL=1 并启动 VitePress。旧版独立打包步骤不再用于账号发布。

## 当前实现（2026-11-04，main 6a3b09c）

| 位置 | 职责与依赖 |
| --- | --- |
| gellow-homepage/backend/app.py | 单文件 Flask，直接 libsql SQL、请求处理、建表种子、静态主页；导入时校验 Turso 凭据并执行 init_db |
| gellow-homepage/frontend | 静态主页 HTML/CSS/JS，含独立 feedback.js |
| gellow-blogpage/.vitepress | 自定义 Vue 主题，Layout 按 pageKind 分派，保留欢迎页、阅读页、音乐、小游戏 |
| gellow-blogpage/site | 静态 Markdown；posts.data.ts 构建期扫描 posts/*.md，collection 分 Blog/公开 NOTE |
| gellow-blogpage/note | 独立浏览器文章生成器，复用 PostEditor，localStorage、沙箱预览、下载 Markdown；非私有笔记服务 |
| gellow-blogpage/api/blob-upload.js | Vercel Node 上传令牌接口，现存内容 API 辅助代码可调用；未见身份校验 |
| gellow-notespage | 旧静态 Notes；保留待用途核查，不作为新系统基础 |
| physics_web、_local_archive | 本地目录；git ls-files 未包含 physics_web，archive 已忽略；不删除或迁移 |

当前流：Markdown → VitePress 构建 → dist → 公开阅读；Arcade → 跨域 warp.gellow.top/api/scores → Flask → Turso。content-api.ts 保留旧内容管理/上传客户端，但当前 BlogHome、BlogPost、PostEditor 不调用它；迁移脚本仍调用旧 admin API。

## 目标（来自已确认规划）

公开 VitePress 保持静态；动态账号、RBAC、管理、私有 Note 由 Flask 提供。浏览器优先同源 /api/；Jinja2 后台受服务端权限控制。生产代理/路由尚未配置，现有跨域地址不能直接视为 Session 可用方案。

目标后端 backend/app：应用工厂与配置；routes 接收 HTTP、services 执行业务、models/数据访问负责 SQL 与事务；模板独立，tests 使用隔离数据库，migrations 显式执行。依赖方向 routes → services → 数据访问；HTTP 对象不进入数据访问，避免单文件继续膨胀，不为简单逻辑创建无用抽象。

## 渐进迁移方案（Phase 1 执行，当前不移动文件）

先新增根 backend 的最小可测试工厂，不导入旧 app.py，不触发远程数据库；旧入口与部署维持。随后按健康检查、连接与事务、scores、主页兼容逐项迁移；每次迁移保留接口契约和回归检查。旧内容写接口先隔离，再按用途决定保留/退役。最后经验收切换 Vercel 入口，确认无调用方后才清理旧代码。

配置、连接、响应处理先做最小边界；Auth/RBAC/Note 随对应阶段加入，不提前创建完整空目录树。SQLAlchemy/Authlib/迁移工具等具体组合见 DECISIONS，未确认项不视为实施授权。

## 私有边界

collection: note 仅控制列表分类，正文仍静态输出；现有公开八篇保持公开属性，真实私有清单需内容所有者指定。未来私有存储不得位于 site 或复制 assets 的目录。私有正文、附件响应须逐请求鉴权并避免公共缓存；不能复用 apply_public_cache_headers。已公开内容不能通过删除当前文件撤销历史泄露，需单独处理历史与缓存，禁止擅自重写 Git 历史。

详细依据见 [审查](PHASE0_REVIEW.md)、[数据库初稿](DATABASE.md)。

## SEC-01 当前工作区实现（dev 已提交 62f24eb，未部署）

dev/learn 在旧 Flask 路由执行前增加临时隔离，对管理读取、文章创建更新/删除、设置修改、附件上传统一返回 403 JSON + no-store；公开文章、旧附件读取和 scores 不变。Node Blob 入口在处理任何请求体/SDK 前直接拒绝，旧代码可从 5ef7741 追溯。没有启用开关，不用前端或 CORS 代替服务端限制。旧后端导入即初始化数据库的问题未在此任务扩展处理。

安全运行代码在两个工作区一致，练习只发生于隔离测试目录。完整记录见 [SEC-01](SEC01.md)。

## P1-01 新骨架（本次提交保存在 dev；learn 工作文件保留）

根 backend/app/__init__.py 提供 create_app(config=None)，每次创建独立 Flask 实例；config.py 每次读 GELLOW_SITE_NAME，显式配置覆盖环境配置。routes/health.py 通过 Blueprint 注册 GET /api/health，当前应用配置 → build_health_payload → jsonify。没有数据库、业务服务或全局 app 实例，不导入旧 backend/app.py。

新旧后端并行，现有 Vercel 入口不变。dev 完整；learn 的健康数据函数已由开发者完成、清理占位并通过检查，其实际 return 语句优先用于 dev。dev 健康测试为正式 tests/test_health.py，learn 移到独立 exercises/p1_01，不把基础测试通过视为练习完成。详见 [P1-01](P1_01.md)。

## P1-02 依赖边界（未提交）

新backend由pyproject.toml和uv.lock管理，.python-version选择3.13；Flask运行依赖和pytest dev组分开，每个Worktree独立.venv。没有变更应用路由、业务调用链、旧requirements或Vercel配置。Linux目标wheel检查不等于云端构建，细节见[P1_02](P1_02.md)。

## P1-03本地数据库切片（本次dev提交保存）

app/db.py负责本地连接配置、上下文内复用、关闭和显式事务。create_app只注册teardown，DATABASE默认backend/instance/gellow.sqlite3，环境GELLOW_DATABASE_PATH和显式配置可覆盖；get_db首次调用才打开文件，不建表。新业务未来使用get_db/transaction，不复用旧app.py的Turso初始化副作用。
transaction明确BEGIN、成功commit、业务或提交失败rollback并抛错，当前不支持嵌套/已有活动事务。close_db丢弃未提交内容并finally关闭；没有调用get_db的健康请求不会生成数据库。测试表只存在tmp_path。Turso适配尚未实现，未更改云端持久化；细节见[P1_03](P1_03.md)。

## P1-04响应与异常处理（本次dev提交保存）

app/responses.py集中提供success_response、error_response和HTTP异常映射；工厂在应用级注册HTTPException与普通Exception处理器，可覆盖路由404/405。健康路由通过success_response返回，原JSON形状不变，所有该模块响应显式no-store。普通异常记录服务端日志，响应固定通用500，不回显内部错误；HTTP错误保留实际状态及Allow/Retry-After/WWW-Authenticate等协议头。错误响应不会替数据库提交，事务回滚和teardown仍由db模块负责。

## P1-05-A积分读取（未提交）

routes/scores.py接收query参数并适配旧JSON/400契约；services/scores.py负责limit规则、单行转换和列表组装；repositories/scores.py执行已参数化/排序的SELECT，复用db.get_db。工厂注册GET路由，不自动建表。测试临时scores与旧表字段一致，真实新数据库迁移留P1-06。
此兼容路由保留scores数组或error字符串，不调用会加ok/嵌套error的统一辅助函数；意外错误仍由P1-04处理。既有Arcade仍指向旧后端，本轮不新增POST或替换线上入口。


P1-05-B本地实现补充：POST路由解析JSON并映射已知输入错误400；业务层在开事务前完成名字/分数校验，在transaction内部调用数据层insert_score_row与序列化，成功退出后返回。数据层只执行参数化INSERT RETURNING、不commit；生命周期/提交回滚仍由db模块负责。错误和成功JSON保留旧契约，未知错误走既有全局500。无导入自动建表；参考104测试通过不代表真实数据库/云端部署验收。


P1-05-C本地参考：routes/posts.py接收路径slug，services/posts.py处理查无行/非published返回None并序列化已发布文章，repositories/posts.py只做参数化SELECT。工厂注册蓝图不打开DB。成功沿旧公开缓存，未找到明确no-store；未知异常走既有500。无自动建表、无真实数据迁移。历史A“未提交”标题仅为当时记录，A现为1b61e35、B为63298e0，C参考仍未提交。


P1-05-D参考：repositories/posts.py新增已发布列表（原datetime/时间/id倒序）及设置行SELECT；services/posts.py解析设置JSON文本、格式不合法保留原文，组装posts/settings；routes/posts.py增加旧公开接口与成功缓存。复用已写文章序列化，不逐篇重新查详情。没有写库或导入建表，site_settings仍为公开展示数据，不承载密钥或私有正文。


P1-05-E参考：repositories/attachments.py按id参数化SELECT；services/attachments.py处理MIME/后缀分类、预览判定与Row→三字段字典或None；routes/attachments.py用BytesIO/send_file返回原bytes，URL名字不覆盖数据库名字。工厂注册不访问DB；公开成功缓存max_age=86400，缺失404显式no-store。旧公开表没有私有资源归属，不能承载未来私有Note附件。


P1-05-F参考：FRONTEND_ROOT默认该工作区gellow-homepage/frontend，可create_app显式覆盖；工厂仅注册frontend蓝图，不读取文件。services/frontend.py纯选择index/原path/None，routes/frontend.py先做路径/API边界检查再send_from_directory或404。未知路径保持真实旧404状态，JSON错误沿既有全局处理。实际旧Flask默认静态路由优先，历史关于未找到回退index.html的源代码描述不代表真实请求结果，本轮实测已纠正。旧静态文件未修改，Blog跳转后续核对。


P1-06-A参考：app/schema.py显式初始化本地scores表，CREATE_SCORES_SQL沿旧四列结构，SQLite PRAGMA user_version=1标识第一步。read_schema_version只读；create_scores_table不提交；initialize_local_scores使用现有transaction将建表/兼容校验/版本一起提交，重复只校验返回False。校验完整提供，拒绝不兼容旧结构和未知版本，不删旧表/数据；工厂不导入或自动调用初始化。仅临时库验证，未新增CLI、其它表迁移或Turso适配。


P1-06-B参考：app/schema_cli.py注册init-local-scores，Click必填--database解析为本地Path；完整helper为目标创建独立app/context并调用A的initialize_local_scores，不改原app配置或复用缓存g.db，退出由close_db清理。格式化函数bool→str，命令成功echo，预期RuntimeError/sqlite3.Error/OSError转ClickException退出1。工厂仅注册命令，不建立文件/表；使用Flask现有Click依赖，无新依赖/锁文件变化。

P1-06-C 的 public_schema.py 将公开库版本提升到 2，包含 scores、blog_posts、site_settings 和 attachments。原 init-local-scores 仅支持 v1，v2 不再运行该命令。应用启动不执行迁移。

新后端使用根 backend/app 工厂。VitePress 开发服务器将指定公开 API 转到本机 Flask，浏览器保持同源。生产入口仍沿用旧配置。详见 [Phase 1](PHASE1_ACCEPTANCE.md)。

Phase 2 新增同源 /account 和 /api/auth/*。数据库由 GELLOW_DB_ENGINE 选择，Vercel 独立构建包固定 Turso。账号结构与公开表分开初始化，禁止使用 Phase 1 四表迁移器或校验器处理已加入账号表的数据库。见 [Phase 2](PHASE2.md)。

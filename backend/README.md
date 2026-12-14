# 新 Flask 后端：开发与依赖管理

新版 Flask 工厂已支持本地 SQLite、积分、公开文章、设置、附件与首页。旧线上入口保持不变。参见 [Phase 1 验收和回退](../docs/PHASE1_ACCEPTANCE.md)。

- app/__init__.py：create_app 创建新的 Flask 应用，加载配置、注册路由并返回应用。
- app/config.py：每次创建应用时读取 GELLOW_SITE_NAME；空白使用默认名，调用方传入配置可覆盖它。
- app/routes/health.py：GET /api/health 是应用存活检查，不验证数据库。
- tests：配置隔离、无数据库初始化和 HTTP 行为测试。

## 本地运行

在本目录运行；uv 根据 .python-version 选择 Python 3.13，安装 backend/pyproject.toml 与 uv.lock 中的依赖到本工作区 backend/.venv：

```powershell
uv sync --locked
uv run --locked python -m flask --app app:create_app run --host 127.0.0.1 --port 5001 --no-debugger --no-reload
```

访问 http://127.0.0.1:5001/api/health。不要在旧 backend 目录执行此命令，否则同名 app 会指向旧后端。CTRL+C 停止。P1-01 的健康函数练习已经完成，learn 原手写代码保留。

## 验证

```powershell
uv run --locked python -m pytest -q
```

learn 的健康练习测试位于 tests/exercises/p1_01/test_health.py，须显式运行：

```powershell
uv run --locked python -m pytest tests/exercises/p1_01/test_health.py -q
```

完整覆盖 learn 的基础与 P1-01 健康测试：

```powershell
uv run --locked python -m pytest tests/test_app.py tests/exercises/p1_01/test_health.py -q
```

pyproject.toml 声明依赖范围；uv.lock 保存本次解析的精确版本与分发散列。修改依赖后用 uv lock 更新，日常安装/运行使用 --locked；不要手改锁文件。uv sync --no-dev --locked 仅安装运行依赖，不能用它运行 pytest；切回开发时再 uv sync --locked。--frozen 不检查声明是否改变，本项目日常优先用 --locked。

IDE 解释器选择本目录 .venv/Scripts/python.exe（Windows）。终端原有 Conda/系统 Python 保留；在 IDE 里选到其他环境，可能找不到 Flask 或使用错版本。Python 3.13 是当前受测目标，不声明兼容 3.12/3.14。

应用工厂说明见 ../docs/P1_01.md，依赖与兼容性证据见 ../docs/P1_02.md。Windows 干净开发/运行环境与 Linux wheel 制品已检查；实际 Linux 执行/Vercel 构建未完成，不据此宣布生产兼容。暂不修改 Vercel、旧 Flask 或 Blog。

## 本地数据库（P1-03）

新app/db.py在首次get_db时才打开SQLite，默认instance/gellow.sqlite3；创建应用/健康接口不建库、不建表。GELLOW_DATABASE_PATH或create_app的DATABASE配置可覆盖路径。业务使用transaction显式提交/回滚，teardown关闭连接；目前不支持嵌套事务，不读取生产库或迁移旧内容。
learn成组练习及完整命令见../docs/P1_03.md；本组数据库测试需显式运行tests/exercises/p1_03/test_db.py。dev对应正式测试为tests/test_db.py。

## 响应与错误（P1-04）

app/responses.py统一成功/失败JSON和错误状态，健康正文仍兼容；客户端得到公开错误提示，内部异常只进服务端日志，响应显式no-store。learn须先完成三个响应函数再访问健康接口，讲义与完整37项命令见../docs/P1_04.md。默认pytest不收集exercises，不能用基础6通过代表P1-04完成。

## 旧积分读取迁移（P1-05-A）

新GET /api/scores有独立routes/services/repositories，保留旧JSON/状态，不覆盖旧端点或前端配置。当前仅测试临时scores表，默认真实数据库未自动建表，正式结构迁移留P1-06。learn三个业务函数和完整64项命令见../docs/P1_05_A.md；POST仍未迁移。


P1-05-B提供本地POST /api/scores兼容切片，先修/练习/104回归命令见../docs/P1_05_B.md。运行应用不会自动建立scores表，正式迁移仍待P1-06；不要接入生产数据试写。


P1-05-C新增公开文章详情本地读取切片，先读../docs/P1_05_C.md；不自动创建blog_posts表，不切换生产入口。新增15测试，完整目标119。


P1-05-D增加GET /api/content/public本地兼容切片；讲义../docs/P1_05_D.md，新增17/完整136目标。应用仍不自动创建blog_posts/site_settings，正式数据迁移留后续。


P1-05-E旧公开附件读取本地切片，讲义../docs/P1_05_E.md；新增34/完整176目标。SQL只读，不自动建表，不开放上传；私有附件仍在后续阶段。


P1-05-F提供旧主页/静态文件本地读取，FRONTEND_ROOT默认工作区gellow-homepage/frontend（可create_app覆盖）。实际旧未知路径为404，本轮保持；新组23/完整199。先读../docs/P1_05_F.md，未进行浏览器视觉验收或生产切换。


P1-06-A显式本地scores表初始化（只含版本1第一切片），无导入建表或CLI；先读../docs/P1_06_A.md。新增16/完整215目标。不要把本地测试当作生产迁移验收，其余表/备份升级/部署仍待后续。


P1-06-B 在 backend 目录运行以下命令，显式指定本地 SQLite 文件。

```powershell
uv run --locked python -m flask --app app:create_app init-local-scores --database ./instance/scores.sqlite3
```

首次运行创建版本 1 的积分表，重复执行保留已有成绩。命令不使用环境变量选择写入路径。请使用普通本地文件路径，避免 URI、网络共享路径和内存库。启动 API 时将 GELLOW_DATABASE_PATH 指向同一文件。此命令不初始化文章或附件表。

## P1-06-C 离线迁移本地公开库

停止写入后在 backend 目录运行。只使用已确认可公开的本地 SQLite 数据，迁移会完整复制库内数据，不会筛除私有内容。先保留独立备份。新文件的父目录必须存在。

```powershell
uv run --locked python -m flask --app app:create_app migrate-local-public --source ./instance/scores.sqlite3 --destination ./instance/public-v2.sqlite3
```

命令以只读方式打开源，拒绝覆盖目标。支持无版本的旧公开表、v1 积分库和已完整的 v2。补齐缺失的旧版公开表，检查列、唯一索引、完整性和外键，不填充示例内容。未知表、视图、触发器、异常版本或结构冲突需先人工核对。

验收时将 GELLOW_DATABASE_PATH 指向新库绝对路径并重启本地应用，核对成绩、公开文章、设置和附件。确认前保持停写。若失败，停止新应用并恢复原路径与原应用版本。若新库已接收写入，保留两份库并先核对增量。原 v1 库仅支持积分。此次流程不适用于远程 Turso。

## 同源联调

安装 gellow-blogpage 的前端依赖后，在 backend 执行 `uv run --locked python check_local.py`。脚本运行临时数据库与两个本地服务，使用真实 HTTP 请求验证代理，结束后关闭服务。手动联调请先准备 v2 库，按上文设置 GELLOW_DATABASE_PATH 并运行 Flask，然后在 gellow-blogpage 执行 `npm run dev` 并访问它打印的地址下的 /arcade.html。默认后端端口 5001，可用 GELLOW_DEV_API_PORT 覆盖。

账号入口仅属于 blog.gellow.top。参见 [Phase 2 本地运行、认证与方案 D 发布说明](../docs/PHASE2.md)。

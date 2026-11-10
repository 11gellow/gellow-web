# 新 Flask 后端：开发与依赖管理

这是与旧 gellow-homepage/backend/app.py 并行的最小工程，不迁移旧业务，不连接数据库，不修改现有部署入口。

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

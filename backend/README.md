# 新 Flask 后端：P1-01

这是与旧 gellow-homepage/backend/app.py 并行的最小工程，不迁移旧业务，不连接数据库，不修改现有部署入口。

- app/__init__.py：create_app 创建新的 Flask 应用，加载配置、注册路由并返回应用。
- app/config.py：每次创建应用时读取 GELLOW_SITE_NAME；空白使用默认名，调用方传入配置可覆盖它。
- app/routes/health.py：GET /api/health 是应用存活检查，不验证数据库。
- tests：配置隔离、无数据库初始化和 HTTP 行为测试。

## 本地运行

在本目录使用 uv 临时依赖，pyproject/锁文件留 P1-02：

```powershell
uv run --no-project --with 'Flask>=3,<4' python -m flask --app app:create_app run --host 127.0.0.1 --port 5001 --no-debugger --no-reload
```

访问 http://127.0.0.1:5001/api/health。不要在旧 backend 目录执行此命令，否则同名 app 会指向旧后端。CTRL+C 停止。learn 练习未完成时，应用可创建，但健康请求会触发 NotImplementedError；用测试先完成练习。

## 验证

```powershell
uv run --no-project --with 'Flask>=3,<4' --with 'pytest>=8,<10' python -m pytest -q
```

learn 的健康练习测试位于 tests/exercises/p1_01/test_health.py，须显式运行：

```powershell
uv run --no-project --with 'Flask>=3,<4' --with 'pytest>=8,<10' python -m pytest tests/exercises/p1_01/test_health.py -q
```

任务与教学说明见 ../docs/P1_01.md。没有生产依赖安装/打包兼容性结论；暂不修改 Vercel、旧 Flask 或 Blog。

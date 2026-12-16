"""Exercise the HTTPS adapter against a local protocol fixture, never a live DB."""
import json
import sqlite3
from contextlib import closing

import httpx
import pytest

from app.auth_schema import initialize_auth
from app.turso import _decode, _encode, Turso

pytestmark = pytest.mark.sqlite


def test_turso_auth(factory, monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://fixture.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "test")
    app = factory({"BLOG_AUTH": True, "DB_ENGINE": "turso", "SECRET_KEY": "s"*40})
    real_client = httpx.Client
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        def handle(request):
            assert request.url == "https://fixture.turso.io/v2/pipeline"
            assert request.headers["authorization"] == "Bearer test"
            body = json.loads(request.content)
            assert body.get("baton") == ("active" if db.in_transaction else None)
            stmt = body["requests"][0]["stmt"]
            cursor = db.execute(stmt["sql"], [_decode(x) for x in stmt["args"]])
            cols = [{"name": col[0]} for col in cursor.description or []]
            rows = [[_encode(x) for x in row] for row in cursor]
            return httpx.Response(200, json={
                "baton": "active" if db.in_transaction else None,
                "results": [{"type":"ok","response":{"result":{"cols":cols,"rows":rows}}}]
            })

        monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(
            transport=httpx.MockTransport(handle), **kw))
        with app.app_context():
            initialize_auth()
        c = app.test_client()
        csrf = c.get("/api/auth/csrf").json["csrfToken"]
        headers = {"X-CSRF-Token": csrf}
        data = dict(username="fixture", email="fixture@example.com", password="test-fixture-12")
        assert c.post("/api/auth/register", json=data, headers=headers).status_code == 201
        login = c.post("/api/auth/login", json={"identifier":"fixture","password":data["password"]},
                       headers=headers)
        assert login.status_code == 200
        assert c.get("/api/auth/me").json["user"]["username"] == "fixture"
        headers["X-CSRF-Token"] = login.json["csrfToken"]
        assert c.get("/api/auth/note-access").status_code == 403
        assert c.get("/api/auth/access").json["roles"] == ["user"]
        assert c.post("/api/auth/logout", json={}, headers=headers).status_code == 200
        assert c.get("/api/auth/me").status_code == 401
        from blog_operator import cli
        from click.testing import CliRunner
        runner = CliRunner()
        assert runner.invoke(cli, ["--host","wrong.turso.io","migrate"]).exit_code != 0
        target = ["--host","fixture.turso.io"]
        assert runner.invoke(cli, target+["migrate"]).exit_code == 0
        outcome = runner.invoke(cli, target+["bootstrap","--user-id","1","--email",data["email"]],
                                input=data["password"]+chr(10))
        assert outcome.exit_code == 0
        assert db.execute("SELECT count(*) FROM user_roles WHERE role='admin'").fetchone()[0] == 1
        headers["X-CSRF-Token"] = c.get("/api/auth/csrf").json["csrfToken"]
        second = dict(data, username="second", email="second@example.com")
        assert c.post("/api/auth/register", json=second, headers=headers).status_code == 201
        login = c.post("/api/auth/login", json={"identifier":"fixture","password":data["password"]},
                       headers=headers)
        headers["X-CSRF-Token"] = login.json["csrfToken"]
        assert c.get("/api/auth/admin").status_code == 200
        assert c.get("/api/auth/users?q=second").json["users"][0]["id"] == 2
        for enabled in (False, True):
            response = c.post("/api/auth/status",headers=headers,json={"user_id":2,"enabled":enabled})
            assert response.status_code == 200
            assert c.get("/api/auth/user?user_id=2").json["user"]["enabled"] is enabled


        from app.db import transaction
        with app.app_context(), transaction() as conn:
            conn.execute("""INSERT INTO private_notes VALUES
                (1,'demo','Mock','**protected**',1,'published',1,1)""")
            conn.execute("INSERT INTO private_files VALUES(1,1,'file.bin',?)", (b"mock",))
        assert "protected" in c.get("/api/auth/note?slug=demo").text
        assert c.get("/api/auth/note-file?slug=demo&name=file.bin").data == b"mock"

        from app.services import oauth, auth
        from urllib.parse import urlsplit, parse_qs
        with app.app_context():
            browser, url = oauth.start("google", "")
            state = parse_qs(urlsplit(url).query)["state"][0]
            assert oauth.consume("google", state, browser, "")
            sid = oauth.finish("google", "123", "provider@example.com", "")
            user = auth.current_user(sid)
            assert oauth.linked(user["id"]) == ["google"]


def test_turso_rejects_unexpected_host():
    with pytest.raises(RuntimeError):
        Turso("libsql://unrelated.example.com", "test")

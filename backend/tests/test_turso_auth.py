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
        assert c.post("/api/auth/logout", json={}, headers=headers).status_code == 200
        assert c.get("/api/auth/me").status_code == 401


def test_turso_rejects_unexpected_host():
    with pytest.raises(RuntimeError):
        Turso("libsql://unrelated.example.com", "test")

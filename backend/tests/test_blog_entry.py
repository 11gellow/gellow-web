from pathlib import Path
import runpy
import pytest


@pytest.mark.sqlite
def test_blog_function_only(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2] / "gellow-blogpage"
    monkeypatch.syspath_prepend(str(root))
    app = runpy.run_path(str(root/"api/auth/[action].py"))["app"]
    app.config.update(TESTING=True, SECRET_KEY="x"*40, DB_ENGINE="sqlite",
                      DATABASE=str(tmp_path/"blog.db"))
    from app.auth_schema import initialize_auth
    with app.app_context():
        initialize_auth()
    client = app.test_client()
    assert client.get("/api/scores").status_code == 404
    assert client.get("/").status_code == 404
    token = client.get("/api/auth/csrf")
    assert "gellow_blog=" in token.headers["Set-Cookie"]
    headers = {"X-CSRF-Token":token.json["csrfToken"]}
    user = dict(username="Reader", email="reader@example.com", password="long-sample-key")
    assert client.post("/api/auth/register", json=user, headers=headers).status_code == 201
    result = client.post("/api/auth/login", json=dict(identifier=user["email"],
                         password=user["password"]), headers=headers)
    assert result.status_code == 200
    assert client.get("/api/auth/me").json["user"]["username"] == "Reader"
    headers["X-CSRF-Token"] = result.json["csrfToken"]
    assert client.post("/api/auth/logout", json={}, headers=headers).status_code == 200
    assert client.get("/api/auth/me").status_code == 401

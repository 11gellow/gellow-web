import pytest

from app.auth_schema import initialize_auth
from app.db import get_db

pytestmark = pytest.mark.sqlite
PASSWORD = "correct horse 43"
DATA = dict(username="Gellow", email="Test@example.com", password=PASSWORD)
LOGIN = dict(identifier="gellow", password=PASSWORD)


@pytest.fixture
def account(factory, tmp_path):
    app = factory({"BLOG_AUTH": True, "SECRET_KEY": "k"*40, "TESTING": True, "DATABASE": str(tmp_path/"account.db")})
    with app.app_context():
        initialize_auth()
        initialize_auth()
    return app


def post(client, endpoint, data, token=None):
    if token is None:
        token = client.get("/api/auth/csrf").json["csrfToken"]
    response = client.post("/api/auth/"+endpoint, json=data, headers={"X-CSRF-Token": token})
    assert response.headers["Cache-Control"] == "no-store"
    return response


def test_lifecycle(account):
    c = account.test_client()
    assert c.get("/account").status_code == 404
    assert c.get("/api/auth/me").status_code == 401
    assert post(c,"register",DATA).status_code == 201
    with account.app_context():
        stored = get_db().execute("SELECT password_hash FROM users").fetchone()[0]
        assert PASSWORD not in stored and stored.startswith("scrypt:")
    csrf = c.get("/api/auth/csrf").json["csrfToken"]
    r = post(c,"login",LOGIN,csrf)
    assert r.status_code == 200
    assert set(r.json["user"]) == {"id","username","email"}
    old = c.get_cookie("session").value
    assert c.get("/api/auth/me").json["user"] == r.json["user"]
    assert post(c,"logout",{},csrf).status_code == 403
    assert post(c,"logout",{}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    c.set_cookie("session",old)
    assert c.get("/api/auth/me").status_code == 401
    assert post(c,"login",dict(LOGIN,identifier="TEST@EXAMPLE.COM")).status_code == 200


@pytest.mark.parametrize("patch", [
    {"username":"ab"}, {"username":"a b"}, {"username":"a"*25},
    {"email":"bad@"}, {"password":"short"}, {"password":" "*15}, {"password":123},
    {"email":None}, {"username":"<script>"}, {"password":"x"*129}
])
def test_invalid(account,patch):
    assert post(account.test_client(),"register",dict(DATA,**patch)).status_code == 400


def test_duplicate_and_wrong_password(account):
    c=account.test_client()
    assert post(c,"register",DATA).status_code == 201
    assert post(c,"register",dict(DATA,username="ＧＥＬＬＯＷ",email="a@example.com")).status_code == 409
    assert post(c,"register",dict(DATA,username="other",email="test@example.com")).status_code == 409
    wrong=post(c,"login",dict(LOGIN,password="incorrect-password"))
    unknown=post(c,"login",dict(LOGIN,identifier="unknown"))
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json == unknown.json


def test_disabled_and_expired(account):
    c=account.test_client()
    post(c,"register",DATA)
    post(c,"login",LOGIN)
    with account.app_context():
        db=get_db()
        db.execute("UPDATE auth_sessions SET expires=0")
        db.commit()
    assert c.get("/api/auth/me").status_code == 401
    post(c,"login",LOGIN)
    with account.app_context():
        db=get_db()
        db.execute("UPDATE users SET enabled=0")
        db.commit()
    assert c.get("/api/auth/me").status_code == 401
    assert post(c,"login",LOGIN).status_code == 401
    with account.app_context():
        db=get_db()
        db.execute("UPDATE users SET enabled=1")
        db.commit()
        assert db.execute("SELECT count(*) FROM auth_sessions").fetchone()[0] == 0
    assert post(c,"login",LOGIN).status_code == 200


@pytest.mark.parametrize("endpoint",["login","register","logout"])
def test_csrf(account,endpoint):
    c=account.test_client()
    assert post(c,endpoint,DATA,"").status_code==403
    other=account.test_client().get("/api/auth/csrf").json["csrfToken"]
    assert post(c,endpoint,DATA,other).status_code==403


@pytest.mark.parametrize("endpoint,limit",[("login",10),("register",5)])
def test_limit(account,endpoint,limit):
    c=account.test_client()
    for _ in range(limit):
        assert post(c,endpoint,{}).status_code in (400,401)
    assert post(c,endpoint,{}).status_code==429
    with account.app_context():
        get_db().execute("UPDATE auth_limits SET resets=0")
        get_db().commit()
    assert post(c,endpoint,{}).status_code!=429


def test_unconfigured_and_cli(factory,tmp_path,monkeypatch):
    app=factory({"BLOG_AUTH": True})
    assert app.test_client().get("/api/auth/csrf").status_code==503
    monkeypatch.setenv("GELLOW_DB_ENGINE","turso")
    path=tmp_path/"local.sqlite3"
    result=app.test_cli_runner().invoke(args=["init-local-auth","--database",str(path)])
    assert result.exit_code==0 and path.is_file()


def test_relogin_revokes_previous_session(account):
    c = account.test_client()
    post(c, "register", DATA)
    assert post(c, "login", LOGIN).status_code == 200
    previous = c.get_cookie("session").value
    assert post(c, "login", LOGIN).status_code == 200
    c.set_cookie("session", previous)
    assert c.get("/api/auth/me").status_code == 401


def test_cross_site_and_oversize_requests(account):
    c = account.test_client()
    token = c.get("/api/auth/csrf").json["csrfToken"]
    headers = {"X-CSRF-Token": token, "Sec-Fetch-Site":"cross-site"}
    assert c.post("/api/auth/register", headers=headers, json=DATA).status_code == 403
    assert post(c, "register", dict(DATA, username="x"*8500)).status_code == 413


def test_warp_has_no_accounts(factory):
    client = factory({"SECRET_KEY": "x"*40}).test_client()
    assert b'href="/account"' not in client.get("/").data
    assert client.get("/account").status_code == 404
    assert client.get("/api/auth/csrf").status_code == 404

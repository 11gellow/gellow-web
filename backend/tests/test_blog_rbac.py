"""Run the production Blog factory against isolated SQLite snapshots."""
from pathlib import Path
import sqlite3
import pytest

from app.auth_schema import DDL, initialize_auth
from app.db import get_db
from app.rbac_schema import initialize_rbac
from app.services.rbac import bootstrap_admin

pytestmark = pytest.mark.sqlite
PASSWORD = "fixture-blog-password"


@pytest.fixture
def blog(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "gellow-blogpage"))
    from blog_auth import create_blog_app
    app = create_blog_app(dict(TESTING=True, SECRET_KEY="x"*40, DB_ENGINE="sqlite",
                               DATABASE=str(tmp_path/"blog.db")))
    with app.app_context():
        initialize_auth()
    return app


def post(client, action, data):
    token = client.get("/api/auth/csrf").json["csrfToken"]
    return client.post("/api/auth/"+action, json=data, headers={"X-CSRF-Token":token})


def login(client, name):
    result = post(client, "login", dict(identifier=name, password=PASSWORD))
    assert result.status_code == 200


def member(blog, name):
    client = blog.test_client()
    data = dict(username=name, email=name+"@example.com", password=PASSWORD)
    result = post(client, "register", data)
    assert result.status_code == 201
    login(client, name)
    return client, result.json["user"]["id"]


def admin(blog):
    client, uid = member(blog, "founder")
    with blog.app_context():
        assert bootstrap_admin(uid, "founder@example.com", PASSWORD)
    assert client.get("/api/auth/me").status_code == 401
    login(client, "founder")
    return client, uid


def change(client, uid, role="note_reader", action="grant"):
    return post(client, "roles", dict(user_id=uid, role=role, action=action))


def test_guest_and_warp_separation(blog, factory):
    client = blog.test_client()
    assert client.get("/api/auth/access").json["roles"] == ["guest"]
    for path in ("note-access", "roles", "me"):
        assert client.get("/api/auth/"+path).status_code == 401
    assert change(client, 1).status_code == 401
    warp = factory({"SECRET_KEY":"x"*40}).test_client()
    for path in ("note-access", "roles", "me", "access", "csrf"):
        assert warp.get("/api/auth/"+path).status_code == 404


def test_matrix_and_immediate_revocation(blog):
    operator, owner = admin(blog)
    reader, uid = member(blog, "reader")
    assert reader.get("/api/auth/me").json["roles"] == ["user"]
    assert reader.get("/api/auth/note-access").status_code == 403
    assert reader.get("/api/auth/roles?user_id=1").status_code == 403
    assert change(reader, uid, "admin").status_code == 403
    assert change(reader, owner, "admin", "revoke").status_code == 403
    assert change(operator, uid).status_code == 200
    assert reader.get("/api/auth/note-access").status_code == 200
    assert reader.get("/api/auth/access").json["permissions"] == ["note:read"]
    assert change(reader, uid, "admin").status_code == 403
    assert change(operator, uid).status_code == 409
    assert operator.get(f"/api/auth/roles?user_id={uid}").json["roles"] == ["note_reader","user"]
    assert change(operator, uid, action="revoke").status_code == 200
    assert reader.get("/api/auth/note-access").status_code == 403
    assert change(operator, uid, "admin").status_code == 200
    assert reader.get("/api/auth/me").status_code == 401
    login(reader, "reader")
    assert reader.get("/api/auth/note-access").status_code == 200
    assert reader.get("/api/auth/me").json["permissions"] == [
        "note:read","role:assign","user:manage","user:read"]
    assert change(operator, uid, "admin", "revoke").status_code == 200
    assert reader.get("/api/auth/roles?user_id=1").status_code == 403


@pytest.mark.parametrize("key", ["role","roles","permissions","is_admin"])
def test_reject_registration_escalation(blog,key):
    data = dict(username="Hacker",email="test@example.com",password=PASSWORD)
    data[key] = "admin"
    assert post(blog.test_client(), "register", data).status_code == 400
    with blog.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 0


def test_assignment_rechecks_actor_after_permission_check(blog):
    from app.services.rbac import change_role
    from flask import session
    client, uid = admin(blog)
    _, target = member(blog, "second")
    with client.session_transaction() as logged_in:
        sid = logged_in["sid"]
    with blog.test_request_context():
        session["sid"] = sid
        db = get_db()
        db.execute("DELETE FROM auth_sessions WHERE user_id=?", (uid,))
        db.commit()
        assert not change_role(target, "admin", "grant")
        assert db.execute("SELECT count(*) FROM user_roles WHERE role='admin'").fetchone()[0] == 1


def test_reject_bad_changes_and_csrf(blog):
    client, uid = admin(blog)
    assert change(client, uid, "admin", "revoke").status_code == 403
    assert client.post("/api/auth/roles",json={}).status_code == 403
    assert change(client, 99).status_code == 404
    assert client.get("/api/auth/roles?user_id=99").status_code == 404
    for target in (True, 2**63, 0, -5, "1"):
        assert change(client, target).status_code == 400
    for role in ("guest","root","user",["admin"]):
        assert change(client, 2, role).status_code == 400
    assert change(client,2,action="replace").status_code == 400
    assert client.post("/api/auth/bootstrap",json={}).status_code == 404


def test_disabled_and_last_admin(blog):
    client, uid = admin(blog)
    _, target = member(blog, "other")
    with blog.app_context():
        db = get_db()
        for sql in ("DELETE FROM user_roles WHERE role='admin'",
                    "DELETE FROM users WHERE id=1", "UPDATE users SET enabled=0 WHERE id=1"):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(sql)
            db.rollback()
        db.execute("UPDATE users SET enabled=0 WHERE id=?", (target,))
        db.commit()
        assert not bootstrap_admin(target,"other@example.com",PASSWORD)
    assert change(client,target,"admin").status_code == 409


def test_operator_cli_checks_identity_and_runs_once(blog, factory):
    _, uid = member(blog,"alice")
    _, other = member(blog,"bob")
    runner = factory().test_cli_runner()
    args = ["bootstrap-blog-admin","--database",blog.config["DATABASE"],"--user-id"]
    for user, email, password, code in [
        (uid,"alice","wrong",1), (uid,"bob",PASSWORD,1),
        (uid,"alice",PASSWORD,0), (other,"bob",PASSWORD,1)
    ]:
        result = runner.invoke(args=args+[str(user),"--email",email+"@example.com"],
                               input=password+chr(10))
        assert result.exit_code == code
        assert PASSWORD not in result.output


def test_migration_preserves_accounts_and_is_repeatable(factory,tmp_path):
    app = factory({"DATABASE":str(tmp_path/"existing.db")})
    with app.app_context():
        db = get_db()
        for statement in DDL:
            db.execute(statement)
        db.execute("INSERT INTO users VALUES(8,'Old','old','old@example.com','hash',1,1)")
        db.commit()
        initialize_rbac()
        initialize_rbac()
        assert [tuple(row) for row in db.execute("SELECT * FROM user_roles")] == [(8,"user")]
        assert db.execute("SELECT password_hash FROM users").fetchone()[0] == "hash"
        assert db.execute("SELECT count(*) FROM role_permissions").fetchone()[0] == 5

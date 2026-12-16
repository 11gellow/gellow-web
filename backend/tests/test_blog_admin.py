"""Exercise the packaged Blog app with real temporary SQLite users."""
import pytest

from app.db import get_db
from test_blog_rbac import blog, member, admin, change, post, login, PASSWORD

pytestmark = pytest.mark.sqlite
BASE = "/api/auth/"


def test_admin_boundaries(blog, factory):
    guest = blog.test_client()
    regular, uid = member(blog, "ordinary")
    warp = factory({"SECRET_KEY":"w"*40}).test_client()
    for path in ("admin","users","user?user_id=1"):
        assert guest.get(BASE+path).status_code == 401
        assert regular.get(BASE+path).status_code == 403
        assert warp.get(BASE+path).status_code == 404
    payload = {"user_id":uid,"enabled":False}
    assert guest.post(BASE+"status",json=payload).status_code == 401
    assert post(regular,"status",payload).status_code == 403
    assert not any(rule.rule.startswith(BASE) for rule in warp.application.url_map.iter_rules())
    assert warp.post(BASE+"status",json=payload).status_code == 405


def test_admin_dashboard_and_search(blog):
    client, owner = admin(blog)
    _, uid = member(blog,"Read_er")
    page = client.get(BASE+"admin")
    assert page.status_code == 200 and page.mimetype == "text/html"
    assert "no-store" in page.headers["Cache-Control"]
    assert page.headers["X-Frame-Options"] == "DENY"
    assert "用户管理" in page.text and "password_hash" not in page.text
    for query in ("READ_ER","read_ER@EXAMPLE",str(uid),"_"):
        response = client.get(BASE+"users",query_string={"q":query})
        assert response.status_code == 200
        assert [u["id"] for u in response.json["users"]] == [uid]
        assert "no-store" in response.headers["Cache-Control"]
        assert "password_hash" not in response.text
    assert client.get(BASE+"users?q=%25").json["users"] == []
    assert client.get(BASE+"users?q="+"x"*129).status_code == 400
    for value in ("0","-1","NaN","9999999999999999999"):
        assert client.get(BASE+"users?page="+value).status_code == 400
    assert client.get(BASE+"user").status_code == 400
    assert client.get(BASE+"user?user_id=999").status_code == 404
    change(client,uid)
    item = client.get(BASE+f"user?user_id={uid}").json["user"]
    assert item["roles"] == ["note_reader","user"]
    assert item["permissions"] == ["note:read"]
    assert set(item) == {"id","username","email","created_at","roles","permissions","enabled"}
    assert item["enabled"] is True


def test_pagination(blog):
    client, owner = admin(blog)
    with blog.app_context():
        db=get_db()
        for n in range(13):
            db.execute("INSERT INTO users(username,username_key,email,password_hash,created_at) "
                       "VALUES(?,?,?,?,1)",(f"U{n}",f"u{n}",f"a{n}@example.com","unused"))
        db.commit()
    first, second = [client.get(BASE+f"users?page={n}").json for n in (1,2)]
    assert first["has_more"] and not second["has_more"]
    assert len(first["users"]) == 12
    assert [u["id"] for u in first["users"]+second["users"]] == list(range(14,0,-1))


def test_status_contract_and_session_revocation(blog):
    client, owner = admin(blog)
    reader, uid = member(blog,"friend")
    payload = {"user_id":uid,"enabled":False}
    assert client.post(BASE+"status",json=payload).status_code == 403
    assert post(client,"status",dict(payload,user_id=owner)).status_code == 403
    assert post(client,"status",dict(payload,user_id=999)).status_code == 404
    for invalid in ({"user_id":True},{"enabled":0},{"enabled":"true"},{"role":"admin"}):
        assert post(client,"status",payload|invalid).status_code == 400
    assert post(client,"status",payload).status_code == 200
    assert post(client,"status",payload).status_code == 409
    assert reader.get(BASE+"me").status_code == 401
    assert post(reader,"login",dict(identifier="friend",password=PASSWORD)).status_code == 401
    assert post(client,"status",dict(payload,enabled=True)).status_code == 200
    assert reader.get(BASE+"me").status_code == 401
    login(reader,"friend")
    assert reader.get(BASE+"me").status_code == 200


def test_permission_is_checked_again_at_write(blog):
    client, owner = admin(blog)
    _, uid = member(blog,"second")
    with blog.app_context():
        db=get_db()
        db.execute("DELETE FROM role_permissions WHERE permission='user:manage'")
        db.commit()
    assert client.get(BASE+"admin").status_code == 200
    assert post(client,"status",{"user_id":uid,"enabled":False}).status_code == 403
    from blog_auth.services.admin import set_enabled
    from flask import session
    with client.session_transaction() as active:
        sid=active["sid"]
    with blog.test_request_context():
        session["sid"]=sid
        assert not set_enabled(uid,False)

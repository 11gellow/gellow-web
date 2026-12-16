import pytest
from test_blog_rbac import blog, admin, member, post, login, PASSWORD

pytestmark = pytest.mark.sqlite


def test_username(blog):
    c, uid = admin(blog)
    other, _ = member(blog, "another")
    data = {"username":"新名字_123"}
    assert post(blog.test_client(),"username",data).status_code == 401
    assert c.post("/api/auth/username",json=data).status_code == 403
    for bad in ({"username":"ab"}, {"username":42}, {**data,"user_id":uid}):
        assert post(other,"username",bad).status_code == 400
    assert post(c,"username",{"username":"Another"}).status_code == 409
    assert post(c,"username",data).json["user"]["id"] == uid
    assert c.get("/api/auth/admin").status_code == 200
    assert other.get("/api/auth/me").json["user"]["username"] == "another"
    post(c,"logout",{})
    assert post(c,"login",dict(identifier="founder",password=PASSWORD)).status_code == 401
    login(c, data["username"])
    assert c.get("/api/auth/me").json["user"]["id"] == uid

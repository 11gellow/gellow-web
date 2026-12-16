import pytest
from test_blog_rbac import blog, member, admin, post, change, login

pytestmark = pytest.mark.sqlite
BASE = "/api/auth/"


def test_article_audience(blog):
    owner, _ = admin(blog)
    guest = blog.test_client()
    user, uid = member(blog,"selected")
    reader, rid = member(blog,"reader")
    second, aid = member(blog,"second")
    assert change(owner,rid).status_code == 200
    assert change(owner,aid,"admin").status_code == 200
    login(second,"second")
    data = dict(slug="demo",title="UniqueTitle",content="PrivateValue",category="Blog",
                status="published",revision=-1,uploads=[dict(name="a.txt",data="YWJj")],
                users=[],remove=[],audience="self")
    assert guest.get(BASE+"editor").status_code == 401
    assert post(user,"article-save",data).status_code == 403
    assert owner.post(BASE+"article-save",json=data).status_code == 403
    assert owner.get(BASE+"editor").status_code==200
    clients = [owner,guest,user,reader,second]
    for audience, allowed in [("public","01234"),("login","0234"),("reader","034"),
                              ("selected","02"),("self","0")]:
        data.update(audience=audience,users=[uid] if audience=="selected" else [])
        assert post(owner,"article-save",data).status_code==200
        assert post(owner,"article-save",data).status_code==409
        data.update(revision=data["revision"]+1,uploads=[])
        for i,c in enumerate(clients):
            visible = str(i) in allowed
            assert ("UniqueTitle" in c.get(BASE+"articles").text)==visible
            for path in ["article?slug=demo","article-file?slug=demo&name=a.txt"]:
                r=c.get(BASE+path)
                assert r.status_code==(200 if visible else 404)
                assert "no-store" in r.headers["Cache-Control"]
    assert second.get(BASE+"editor?slug=demo").status_code==404
    assert post(second,"article-save",data).status_code==409
    assert second.get(BASE+"note-file?slug=demo&name=a.txt").status_code==404
    assert post(owner,"article-save",data|dict(audience="selected",users=[9999])).status_code==400
    assert post(owner,"article-save",data|dict(remove=["a.txt"])).status_code==200
    assert owner.get(BASE+"article-file?slug=demo&name=a.txt").status_code==404
    assert post(owner,"article-save",data|dict(revision=5,status="draft",audience="public")).status_code==200
    assert owner.get(BASE+"article?slug=demo").status_code==404
    assert "PrivateValue" in owner.get(BASE+"editor?slug=demo").text

import sqlite3
import pytest
from app.note_schema import add_note, initialize_notes
from test_blog_rbac import blog, member, admin, change

pytestmark = pytest.mark.sqlite
BASE = "/api/auth/"
PATHS = ["notes", "note?slug=example", "note-file?slug=example&name=test.png"]


def test_private_access(blog, tmp_path, factory):
    owner, author = admin(blog)
    reader, uid = member(blog, "visitor")
    source, image = tmp_path/"demo.md", tmp_path/"test.png"
    source.write_text("## PRIVATE_MARKER_67B9\n\n<script>alert(1)</script>\n\n"
                      "![ok](test.png) ![bad](https://tracker.invalid/log)",encoding="utf8")
    image.write_bytes(bytes.fromhex("89504e470d0a1a0a")+b"SECRET_FILE_67B9")
    with blog.app_context():
        initialize_notes()
        add_note(author,"example","A <B>",True,source,[image])
        add_note(author,"hidden","Draft",False,source,[image])
        with pytest.raises(sqlite3.IntegrityError):
            add_note(author,"partial","Rollback",True,source,[image,image])
    guest = blog.test_client()
    warp = factory().test_client()
    for path in PATHS:
        assert warp.get(BASE+path).status_code == 404
        for client, status in [(guest,401),(reader,403),(owner,200)]:
            r = client.get(BASE+path)
            assert r.status_code == status
            assert "no-store" in r.headers["Cache-Control"]
            if status != 200:
                assert b"67B9" not in r.data
                assert client.head(BASE+path).status_code == status
    assert change(owner,uid).status_code == 200
    feed, detail, file = [reader.get(BASE+p) for p in PATHS]
    assert "A &lt;B&gt;" in feed.text and "Draft" not in feed.text and "Rollback" not in feed.text
    assert "<h2>PRIVATE_MARKER_67B9</h2>" in detail.text
    assert "<script>" not in detail.text and "tracker.invalid" not in detail.text
    assert "/api/auth/article-file?" in detail.text
    assert file.data == image.read_bytes() and file.mimetype=="image/png"
    assert reader.get(BASE+"notes?page=-1").status_code==400
    for p in PATHS[1:]:
        assert reader.get(BASE+p.replace("example","hidden")).status_code==404
    assert change(owner,uid,action="revoke").status_code==200
    for path in PATHS:
        assert reader.get(BASE+path,headers={"Range":"bytes=0-10"}).status_code==403
    for p in ("/test.png","/assets/test.png","/private_notes/example.md"):
        assert guest.get(p).status_code==404

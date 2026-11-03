from io import BytesIO

import pytest


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/content/admin"),
    ("HEAD", "/api/content/admin"),
    ("POST", "/api/content/posts"),
    ("DELETE", "/api/content/posts/1"),
    ("PUT", "/api/content/settings"),
    ("POST", "/api/attachments"),
    ("GET", "/api/content/%61dmin?ignored=1"),
    ("OPTIONS", "/api/content/admin"),
    ("OPTIONS", "/api/content/posts"),
    ("OPTIONS", "/api/content/posts/1"),
    ("OPTIONS", "/api/content/settings"),
    ("OPTIONS", "/api/attachments"),
])
def test_management_is_denied_before_database_or_handler(legacy_app, monkeypatch, method, path):
    def forbidden(*args, **kwargs):
        pytest.fail("Quarantined request reached legacy handler or database")
    monkeypatch.setattr(legacy_app, "get_db_connection", forbidden)
    for endpoint in legacy_app.QUARANTINED_ENDPOINTS:
        monkeypatch.setitem(legacy_app.app.view_functions, endpoint, forbidden)
    response = legacy_app.app.test_client().open(path, method=method, json={"id": 1})
    assert response.status_code == 403
    assert response.headers["Cache-Control"] == "no-store"
    if method != "HEAD":
        assert response.get_json() == {"error": "legacy management endpoint disabled"}


def test_upload_is_denied_without_reading_request_stream(legacy_app):
    class UnreadableStream:
        def read(self, *args):
            pytest.fail("Quarantined upload read request body")
        def readinto(self, *args):
            pytest.fail("Quarantined upload read request body")
    response = legacy_app.app.test_client().open(
        "/api/attachments", method="POST",
        environ_overrides={"wsgi.input": UnreadableStream(), "CONTENT_LENGTH": "100000000"},
        content_type="multipart/form-data; boundary=unused",
    )
    assert response.status_code == 403


def test_denied_requests_do_not_change_existing_data(legacy_app):
    client = legacy_app.app.test_client()
    with legacy_app.get_db_connection() as db:
        before = db.execute("SELECT * FROM blog_posts").fetchall()
        settings = db.execute("SELECT * FROM site_settings").fetchall()
    client.post("/api/content/posts", json={"title": "bad"})
    client.delete("/api/content/posts/1")
    client.put("/api/content/settings", json={"mission_notes_title": "bad"})
    client.post("/api/attachments", data={"file": (BytesIO(b"new"), "new.txt")})
    with legacy_app.get_db_connection() as db:
        assert db.execute("SELECT * FROM blog_posts").fetchall() == before
        assert db.execute("SELECT * FROM site_settings").fetchall() == settings
        assert db.execute("SELECT COUNT(*) FROM attachments").fetchone()[0] == 0


def test_public_content_score_roundtrip_and_existing_attachment_are_preserved(legacy_app):
    client = legacy_app.app.test_client()
    assert client.get("/api/health").get_json() == {"ok": True}
    public = client.get("/api/content/public")
    assert public.status_code == 200
    assert len(public.get_json()["posts"]) == 3
    assert all(post["status"] == "published" for post in public.get_json()["posts"])
    assert client.get("/api/content/posts/homepage-structure").status_code == 200
    assert client.get("/api/content/posts/notes-subsite-migration").status_code == 404
    created = client.post("/api/scores", json={"name": "local-player", "score": 42})
    assert created.status_code == 201
    scores = client.get("/api/scores?limit=1").get_json()["scores"]
    assert scores[0]["name"] == "local-player"
    assert scores[0]["score"] == 42
    assert client.post("/api/scores", json={"name": "", "score": -1}).status_code == 400
    with legacy_app.get_db_connection() as db:
        db.execute("INSERT INTO attachments (filename,mime_type,file_size,file_blob) VALUES (?,?,?,?)",
                   ("old.txt", "text/plain", 3, b"old"))
        db.commit()
    attachment = client.get("/api/attachments/1/old.txt")
    assert attachment.status_code == 200
    assert attachment.data == b"old"
    assert client.get("/").status_code == 200
    assert client.get("/js/main.js").status_code == 200


def test_client_claimed_identity_cannot_reenable_quarantined_routes(legacy_app):
    client = legacy_app.app.test_client()
    client.set_cookie("session", "pretend-admin")
    response = client.post("/api/content/posts", json={"role": "admin"},
                           headers={"Authorization": "Bearer pretend-admin"})
    assert response.status_code == 403

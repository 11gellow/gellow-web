"""Published article rules and actual legacy contract, only on temporary DBs."""
from urllib.parse import quote

import pytest

from app.db import get_db
from app.services import posts
from test_scores import legacy_score_client

pytestmark = pytest.mark.sqlite
COLUMNS = ("id","slug","title","summary","content","status","published_at","updated_at")
ROWS = [
    (1,"hello","标题","摘要","公开正文","published","2026-01-01","2026-01-02"),
    (2,"draft","草稿标题","草稿摘要","DRAFT_BODY_SENTINEL","draft","","2026-01-03"),
    (3,"archived","归档","摘要","ARCHIVED_BODY_SENTINEL","archived","2026-01-01","2026-01-04"),
    (4,"中文文章","中文","","多行\n内容","published","","2026-01-05"),
]
SCHEMA = """CREATE TABLE blog_posts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE,
 title TEXT NOT NULL, summary TEXT NOT NULL, content TEXT NOT NULL,
 status TEXT NOT NULL, published_at TEXT NOT NULL, updated_at TEXT NOT NULL
)"""
INSERT = "INSERT INTO blog_posts (id,slug,title,summary,content,status,published_at,updated_at) VALUES (?,?,?,?,?,?,?,?)"


@pytest.fixture()
def article_client(db_application):
    with db_application.app_context():
        db = get_db()
        db.execute(SCHEMA)
        db.executemany(INSERT, ROWS)
        db.commit()
    return db_application.test_client()


@pytest.fixture()
def legacy_article_client(legacy_score_client):
    # This client was imported with a temporary SQLite driver stub and no network.
    old = legacy_score_client.application.view_functions["get_post_by_slug"].__globals__
    with old["get_db_connection"]() as db:
        db.execute("DELETE FROM blog_posts")
        db.executemany(INSERT, ROWS)
        db.commit()
    return legacy_score_client


def test_serializer_maps_fields_without_mutating_input():
    row = dict(zip(COLUMNS, ROWS[0]))
    before = row.copy()
    assert posts.serialize_public_post(row) == {
        "id":1,"slug":"hello","title":"标题","summary":"摘要","content":"公开正文",
        "status":"published","publishedAt":"2026-01-01","updatedAt":"2026-01-02",
    }
    assert row == before


@pytest.mark.parametrize("state", [None,"draft","archived","Published",""])
def test_hidden_or_missing_row_is_not_serialized(monkeypatch, state):
    row = None if state is None else {"status":state}
    seen = []
    def fetch(slug):
        seen.append(slug)
        return row
    def forbidden(row):
        pytest.fail("Missing or unpublished data must not be serialized")
    monkeypatch.setattr(posts,"fetch_post_by_slug",fetch)
    monkeypatch.setattr(posts,"serialize_public_post",forbidden)
    assert posts.get_public_post("requested-slug") is None
    assert seen == ["requested-slug"]


def test_published_row_is_serialized_once(monkeypatch):
    row = {"status":"published"}
    result = {"content":"test"}
    seen = []
    monkeypatch.setattr(posts,"fetch_post_by_slug",lambda slug:row)
    def serialize(value):
        seen.append(value)
        return result
    monkeypatch.setattr(posts,"serialize_public_post",serialize)
    assert posts.get_public_post("hello") is result
    assert seen == [row]


@pytest.mark.parametrize("slug", ["hello","中文文章","draft","archived","missing","' OR 1=1 --"])
def test_detail_matches_actual_old_json_and_status(article_client, legacy_article_client, slug):
    url = "/api/content/posts/" + quote(slug, safe="")
    current = article_client.get(url)
    old = legacy_article_client.get(url)
    assert current.status_code == old.status_code
    assert current.get_json() == old.get_json()
    if current.status_code == 200:
        assert current.headers["Cache-Control"] == old.headers["Cache-Control"]
    else:
        assert current.get_json() == {"error":"post not found"}
        assert current.headers["Cache-Control"] == "no-store"
    assert "DRAFT_BODY_SENTINEL" not in current.get_data(as_text=True)
    assert "ARCHIVED_BODY_SENTINEL" not in current.get_data(as_text=True)


def test_detail_read_does_not_modify_rows(article_client, db_application):
    with db_application.app_context():
        before = [tuple(r) for r in get_db().execute("SELECT * FROM blog_posts ORDER BY id")]
    assert article_client.get("/api/content/posts/hello").status_code == 200
    with db_application.app_context():
        assert [tuple(r) for r in get_db().execute("SELECT * FROM blog_posts ORDER BY id")] == before


def test_empty_table_returns_not_found(db_application):
    with db_application.app_context():
        get_db().execute(SCHEMA)
    response = db_application.test_client().get("/api/content/posts/hello")
    assert response.status_code == 404
    assert response.get_json() == {"error":"post not found"}

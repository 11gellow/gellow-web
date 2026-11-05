"""Public homepage content contract, all data is fictitious and temporary."""
import pytest

from app.db import get_db
from app.services import posts
from test_public_posts import article_client, legacy_article_client, SCHEMA, INSERT, ROWS
from test_scores import legacy_score_client

pytestmark = pytest.mark.sqlite
SETTINGS_SCHEMA = "CREATE TABLE site_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL)"
SETTINGS = [("featured_latest", '["hello"]'), ("show_music", "false"), ("title", "Gellow Test"), ("options", '{"size":2}'), ("empty", "null")]
EXTRA_POSTS = [
 (5,"tie-a","A","","a","published","2026-01-01","2026-01-02"),
 (6,"tie-b","B","","b","published","2026-01-01","2026-01-02"),
]


@pytest.fixture()
def content_client(article_client, db_application):
    with db_application.app_context():
        db = get_db()
        db.execute(SETTINGS_SCHEMA)
        db.executemany("INSERT INTO site_settings VALUES (?,?)", SETTINGS)
        db.executemany(INSERT, EXTRA_POSTS)
        db.commit()
    return article_client


@pytest.fixture()
def legacy_content_client(legacy_article_client):
    old = legacy_article_client.application.view_functions["get_public_content"].__globals__
    with old["get_db_connection"]() as db:
        db.execute("DELETE FROM site_settings")
        db.executemany("INSERT INTO site_settings (setting_key,setting_value) VALUES (?,?)", SETTINGS)
        db.executemany(INSERT, EXTRA_POSTS)
        db.commit()
    return legacy_article_client


@pytest.mark.parametrize("raw,expected", [
 ('["a"]',["a"]), ('{"enabled":true}',{"enabled":True}),
 ('true',True), ('false',False), ('null',None), ('42',42), ('1.5',1.5),
 ('"hello"','hello'), ('plain','plain'), ('',''), ('{bad','{bad'),
])
def test_setting_json_or_original_text(raw, expected):
    result = posts.parse_setting_value(raw)
    assert result == expected
    assert type(result) is type(expected)


def test_settings_map_converts_each_value_without_mutation():
    rows = [{"setting_key":"enabled","setting_value":"false"}, {"setting_key":"title","setting_value":"site"}]
    before = [r.copy() for r in rows]
    assert posts.build_settings_map(rows) == {"enabled":False,"title":"site"}
    assert posts.build_settings_map([]) == {}
    assert rows == before


def test_content_combines_queries_and_preserves_order(monkeypatch):
    rows = [{"id":2},{"id":1}]
    settings = [{"setting_key":"feature","setting_value":"true"}]
    called = []
    def fetch_posts():
        called.append("posts")
        return rows
    def fetch_settings():
        called.append("settings")
        return settings
    def serialize(row):
        called.append(row["id"])
        return {"id":row["id"]}
    monkeypatch.setattr(posts,"fetch_published_posts",fetch_posts)
    monkeypatch.setattr(posts,"fetch_setting_rows",fetch_settings)
    monkeypatch.setattr(posts,"serialize_public_post",serialize)
    assert posts.get_public_content() == {"posts":[{"id":2},{"id":1}],"settings":{"feature":True}}
    assert called.count("posts") == called.count("settings") == 1
    assert [v for v in called if isinstance(v,int)] == [2,1]


def test_empty_service_returns_stable_shapes(monkeypatch):
    monkeypatch.setattr(posts,"fetch_published_posts",lambda:[])
    monkeypatch.setattr(posts,"fetch_setting_rows",lambda:[])
    assert posts.get_public_content() == {"posts":[],"settings":{}}


def test_homepage_json_and_cache_match_real_legacy(content_client, legacy_content_client):
    response = content_client.get("/api/content/public")
    previous = legacy_content_client.get("/api/content/public")
    assert response.status_code == previous.status_code == 200
    assert response.get_json() == previous.get_json()
    assert response.headers["Cache-Control"] == previous.headers["Cache-Control"]
    data = response.get_json()
    assert [p["id"] for p in data["posts"]] == [6,5,1,4]
    assert data["settings"] == {"featured_latest":["hello"],"show_music":False,"title":"Gellow Test","options":{"size":2},"empty":None}
    assert "DRAFT_BODY_SENTINEL" not in response.get_data(as_text=True)
    assert "ARCHIVED_BODY_SENTINEL" not in response.get_data(as_text=True)


def test_empty_database_has_empty_posts_and_settings(db_application):
    with db_application.app_context():
        get_db().execute(SCHEMA)
        get_db().execute(SETTINGS_SCHEMA)
    response = db_application.test_client().get("/api/content/public")
    assert response.status_code == 200
    assert response.get_json() == {"posts":[],"settings":{}}


def test_public_content_does_not_modify_database(content_client, db_application):
    with db_application.app_context():
        before = [tuple(r) for r in get_db().execute("SELECT * FROM blog_posts ORDER BY id")]
        settings = [tuple(r) for r in get_db().execute("SELECT * FROM site_settings ORDER BY setting_key")]
    assert content_client.get("/api/content/public").status_code == 200
    with db_application.app_context():
        assert [tuple(r) for r in get_db().execute("SELECT * FROM blog_posts ORDER BY id")] == before
        assert [tuple(r) for r in get_db().execute("SELECT * FROM site_settings ORDER BY setting_key")] == settings


@pytest.mark.parametrize("key", ["true", "null", "42", "[]", '"title"', '{"a":1}'])
def test_setting_names_are_preserved_as_literal_strings(key):
    rows = [{"setting_key":key, "setting_value":"false"}]
    assert posts.build_settings_map(rows) == {key:False}
    assert rows == [{"setting_key":key, "setting_value":"false"}]

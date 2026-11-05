import importlib.util
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from app.db import get_db
from app.services import scores

pytestmark = pytest.mark.sqlite

SAMPLE_ROWS = [
    (index, f"player-{index}", (index % 3) * 100, f"2026-01-{(index % 5) + 1:02d} 12:00:00")
    for index in range(1, 17)
]
SCHEMA = """CREATE TABLE scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    score INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
)"""


@pytest.fixture()
def seeded_client(db_application):
    with db_application.app_context():
        db = get_db()
        db.execute(SCHEMA)
        db.executemany("INSERT INTO scores (id, username, score, created_at) VALUES (?, ?, ?, ?)", SAMPLE_ROWS)
        db.commit()
    return db_application.test_client()


@pytest.fixture()
def legacy_score_client(monkeypatch, tmp_path):
    # Load the old HTTP contract against a temporary SQLite stub, never Turso.
    connections = []
    def connect(*, database, auth_token):
        assert database == "local-legacy-contract"
        assert auth_token == "test-token"
        connection = sqlite3.connect(str(tmp_path / "legacy-contract.sqlite3"))
        connections.append(connection)
        return connection
    monkeypatch.setitem(sys.modules, "libsql", SimpleNamespace(connect=connect))
    monkeypatch.setitem(sys.modules, "dotenv", SimpleNamespace(load_dotenv=lambda: None))
    monkeypatch.setenv("TURSO_DATABASE_URL", "local-legacy-contract")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "test-token")
    repository = next(parent for parent in Path(__file__).resolve().parents if (parent / "gellow-homepage/backend/app.py").is_file())
    source = repository / "gellow-homepage/backend/app.py"
    spec = importlib.util.spec_from_file_location("gellow_legacy_score_contract", source)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    try:
        spec.loader.exec_module(module)
        module.app.config.update(TESTING=True)
        with connect(database="local-legacy-contract", auth_token="test-token") as db:
            db.executemany("INSERT INTO scores (id, username, score, created_at) VALUES (?, ?, ?, ?)", SAMPLE_ROWS)
            db.commit()
        yield module.app.test_client()
    finally:
        for connection in connections:
            connection.close()


@pytest.mark.parametrize("raw,expected", [(None,12),("1",1),("0",1),("-9",1),("200",100),("100",100),(" 2 ",2)])
def test_parse_score_limit_applies_legacy_default_and_bounds(raw, expected):
    assert scores.parse_score_limit(raw) == expected


@pytest.mark.parametrize("raw", ["", "abc", "1.5", "1; DROP TABLE scores"])
def test_parse_score_limit_rejects_invalid_text(raw):
    with pytest.raises(ValueError, match="limit must be an integer"):
        scores.parse_score_limit(raw)


def test_serialize_score_maps_database_names_to_api_names():
    row = {"id": 2, "username": "玩家", "score": 123, "created_at": "2026-01-01 00:00:00"}
    assert scores.serialize_score(row) == {"id":2,"name":"玩家","score":123,"createdAt":"2026-01-01 00:00:00"}
    assert "username" in row and "name" not in row


def test_list_scores_serializes_each_row_and_preserves_repository_order(monkeypatch):
    rows = [{"id":2,"username":"A","score":9,"created_at":"date-a"}, {"id":1,"username":"B","score":8,"created_at":"date-b"}]
    observed = []
    def fetch(limit):
        observed.append(limit)
        return rows
    monkeypatch.setattr(scores, "fetch_score_rows", fetch)
    assert scores.list_scores(2) == [{"id":2,"name":"A","score":9,"createdAt":"date-a"}, {"id":1,"name":"B","score":8,"createdAt":"date-b"}]
    assert observed == [2]
    monkeypatch.setattr(scores, "fetch_score_rows", lambda limit: [])
    assert scores.list_scores(2) == []


@pytest.mark.parametrize("raw", [None,"1","2","0","-1","100","200"," 2 ","","abc","1.5"])
def test_get_scores_matches_actual_legacy_body_and_status(seeded_client, legacy_score_client, raw):
    query = {} if raw is None else {"limit": raw}
    current = seeded_client.get("/api/scores", query_string=query)
    legacy = legacy_score_client.get("/api/scores", query_string=query)
    assert current.status_code == legacy.status_code
    assert current.get_json() == legacy.get_json()
    assert current.headers["Cache-Control"] == "no-store"


def test_empty_scoreboard_has_legacy_empty_array(db_application):
    with db_application.app_context():
        get_db().execute(SCHEMA)
    response = db_application.test_client().get("/api/scores")
    assert response.status_code == 200
    assert response.get_json() == {"scores": []}


def test_get_scores_order_is_score_then_date_then_id_and_does_not_write(seeded_client, db_application):
    with db_application.app_context():
        before = [tuple(row) for row in get_db().execute("SELECT * FROM scores ORDER BY id")]
    payload = seeded_client.get("/api/scores?limit=100").get_json()
    expected = sorted(SAMPLE_ROWS, key=lambda row:(row[2],row[3],row[0]), reverse=True)
    assert [row["id"] for row in payload["scores"]] == [row[0] for row in expected]
    assert len(seeded_client.get("/api/scores").get_json()["scores"]) == 12
    with db_application.app_context():
        assert [tuple(row) for row in get_db().execute("SELECT * FROM scores ORDER BY id")] == before


def test_invalid_limit_does_not_query_database(factory, monkeypatch):
    def forbidden(limit):
        pytest.fail("Invalid input must not reach the query")
    monkeypatch.setattr(scores, "fetch_score_rows", forbidden)
    response = factory({"TESTING":True}).test_client().get("/api/scores?limit=bad")
    assert response.status_code == 400
    assert response.get_json() == {"error":"limit must be an integer"}

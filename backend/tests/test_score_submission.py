"""POST contract and transaction tests use temporary SQLite only."""
import sqlite3

import pytest

from app.db import get_db
from app.services import scores
from test_scores import legacy_score_client, seeded_client

pytestmark = pytest.mark.sqlite


@pytest.mark.parametrize("raw,expected", [(" A ", "A"), (" 玩家 ", "玩家"), ("x" * 16, "x" * 16), (None, "None"), (12, "12")])
def test_name_normalization_retains_legacy_conversion(raw, expected):
    assert scores.normalize_score_name(raw) == expected


@pytest.mark.parametrize("raw,message", [("", "name is required"), ("   ", "name is required"), ("x" * 17, "name must be 16 characters or fewer")])
def test_name_rejects_invalid_values(raw, message):
    with pytest.raises(ValueError, match=message):
        scores.normalize_score_name(raw)


@pytest.mark.parametrize("raw,expected", [(0,0), ("42",42), (" 2 ",2), (True,1), (2.9,2)])
def test_score_conversion_retains_legacy_int_semantics(raw, expected):
    assert scores.parse_score_value(raw) == expected


@pytest.mark.parametrize("raw,message", [(None,"score must be an integer"), ("bad","score must be an integer"), ("1.2","score must be an integer"), ([],"score must be an integer"), (-1,"score must be non-negative")])
def test_score_rejects_invalid_values(raw, message):
    with pytest.raises(ValueError, match=message):
        scores.parse_score_value(raw)


PAYLOADS = [
    None, [], {}, {"name":"A"}, {"score":2},
    {"name":"   ","score":2}, {"name":"x"*17,"score":2},
    {"name":"A","score":None}, {"name":"A","score":"bad"},
    {"name":"A","score":"1.2"}, {"name":"A","score":-1},
    {"name":" 玩家 ","score":"42"}, {"name":"x"*16,"score":0},
    {"name":None,"score":True}, {"name":123,"score":2.9},
    {"name":"O'Reilly","score":7,"ignored":"extra"},
]


@pytest.mark.parametrize("payload", PAYLOADS)
def test_post_body_and_status_match_actual_legacy(seeded_client, legacy_score_client, payload):
    kwargs = {"data":"null", "content_type":"application/json"} if payload is None else {"json":payload}
    current = seeded_client.post("/api/scores", **kwargs)
    legacy = legacy_score_client.post("/api/scores", **kwargs)
    assert current.status_code == legacy.status_code
    actual, previous = current.get_json(), legacy.get_json()
    if current.status_code == 201:
        # Each database generates its own timestamp; compare its type/shape separately.
        for body in (actual, previous):
            stamp = body["score"].pop("createdAt")
            assert isinstance(stamp, str) and len(stamp) == 19
    assert actual == previous
    assert current.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("kwargs", [{"data":"{bad", "content_type":"application/json"}, {"data":"name=A", "content_type":"text/plain"}])
def test_non_json_body_matches_legacy(seeded_client, legacy_score_client, kwargs):
    current = seeded_client.post("/api/scores", **kwargs)
    previous = legacy_score_client.post("/api/scores", **kwargs)
    assert current.status_code == previous.status_code == 400
    assert current.get_json() == previous.get_json() == {"error":"request body must be JSON"}


def test_invalid_submission_never_starts_transaction(factory, monkeypatch):
    def forbidden():
        pytest.fail("Invalid data must be rejected before opening a transaction")
    monkeypatch.setattr(scores, "transaction", forbidden)
    response = factory({"TESTING":True}).test_client().post("/api/scores", json={"name":"A","score":-1})
    assert response.status_code == 400


def test_post_persists_normalized_row_and_get_can_read_it(seeded_client, db_application):
    payload = {"name":"  玩家  ","score":"9999"}
    response = seeded_client.post("/api/scores", json=payload)
    assert response.status_code == 201
    result = response.get_json()["score"]
    assert result["name"] == "玩家" and result["score"] == 9999
    assert set(result) == {"id","name","score","createdAt"}
    assert seeded_client.get("/api/scores?limit=1").get_json() == {"scores":[result]}
    with db_application.app_context():
        row = get_db().execute("SELECT username,score FROM scores WHERE id=?", (result["id"],)).fetchone()
        assert tuple(row) == ("玩家",9999)
    assert payload == {"name":"  玩家  ","score":"9999"}


def test_failure_after_insert_rolls_back_and_returns_generic_500(seeded_client, db_application, monkeypatch):
    with db_application.app_context():
        before = get_db().execute("SELECT count(*) FROM scores").fetchone()[0]
    original = scores.insert_score_row
    def failing_insert(connection, username, score):
        original(connection, username, score)
        raise sqlite3.OperationalError("private database details")
    monkeypatch.setattr(scores, "insert_score_row", failing_insert)
    response = seeded_client.post("/api/scores", json={"name":"A","score":99})
    assert response.status_code == 500
    assert "private database details" not in response.get_data(as_text=True)
    with db_application.app_context():
        assert get_db().execute("SELECT count(*) FROM scores").fetchone()[0] == before


def test_serialization_failure_also_rolls_back(seeded_client, db_application, monkeypatch):
    with db_application.app_context():
        before = get_db().execute("SELECT count(*) FROM scores").fetchone()[0]
    def broken(row):
        raise RuntimeError("serialization failed")
    monkeypatch.setattr(scores, "serialize_score", broken)
    with db_application.app_context():
        with pytest.raises(RuntimeError, match="serialization failed"):
            scores.submit_score({"name":"A","score":1})
        assert not get_db().in_transaction
        assert get_db().execute("SELECT count(*) FROM scores").fetchone()[0] == before

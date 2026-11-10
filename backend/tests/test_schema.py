"""Local scores bootstrap, never production or cloud data."""
import pytest

from app import schema
from app.db import get_db, transaction

pytestmark = pytest.mark.sqlite


@pytest.mark.parametrize("version", [0,1])
def test_reads_schema_version_without_changing_it(db_application,version):
    with db_application.app_context():
        db = get_db()
        db.execute(f"PRAGMA user_version = {version}")
        assert schema.read_schema_version(db) == version
        assert db.execute("PRAGMA user_version").fetchone()[0] == version
        assert not db.in_transaction


def test_create_scores_table_uses_callers_transaction(db_application):
    with db_application.app_context():
        with transaction() as db:
            schema.create_scores_table(db)
            assert db.in_transaction
            assert {r["name"] for r in db.execute("PRAGMA table_info(scores)")} == {"id","username","score","created_at"}
            assert schema.read_schema_version(db) == 0


def test_initialization_creates_table_and_advances_version(db_application):
    with db_application.app_context():
        assert schema.initialize_local_scores() is True
        db = get_db()
        assert schema.read_schema_version(db) == 1
        assert not db.in_transaction
        schema._validate_scores_schema(db)
    with db_application.app_context():
        assert schema.read_schema_version(get_db()) == 1


def test_repeat_initialization_preserves_data(db_application):
    with db_application.app_context():
        schema.initialize_local_scores()
        with transaction() as db:
            db.execute("INSERT INTO scores (username,score) VALUES (?,?)",("existing",12))
        before = [tuple(r) for r in db.execute("SELECT * FROM scores")]
        assert schema.initialize_local_scores() is False
        assert [tuple(r) for r in db.execute("SELECT * FROM scores")] == before


def test_compatible_legacy_table_can_be_adopted_without_deleting_rows(db_application):
    with db_application.app_context():
        db = get_db()
        db.execute(schema.CREATE_SCORES_SQL)
        db.execute("INSERT INTO scores (username,score) VALUES ('legacy',7)")
        db.commit()
        assert schema.initialize_local_scores() is True
        assert tuple(db.execute("SELECT username,score FROM scores").fetchone()) == ("legacy",7)
        assert schema.read_schema_version(db) == 1


@pytest.mark.parametrize("sql", [
 "CREATE TABLE scores (id INTEGER PRIMARY KEY, score INTEGER)",
 "CREATE TABLE scores (id INTEGER PRIMARY KEY, username TEXT, score INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT 'date')",
 "CREATE TABLE scores (id INTEGER PRIMARY KEY, username TEXT NOT NULL, score INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT 'date', extra TEXT)",
])
def test_incompatible_table_is_left_untouched(db_application,sql):
    with db_application.app_context():
        db = get_db()
        db.execute(sql)
        before = [tuple(r) for r in db.execute("PRAGMA table_info(scores)")]
        with pytest.raises(RuntimeError,match="incompatible"):
            schema.initialize_local_scores()
        assert [tuple(r) for r in db.execute("PRAGMA table_info(scores)")] == before
        assert schema.read_schema_version(db) == 0
        assert not db.in_transaction


@pytest.mark.parametrize("version,message", [(2,"newer"),(-1,"Invalid")])
def test_unsupported_version_never_initializes(db_application,version,message):
    with db_application.app_context():
        db = get_db()
        db.execute(f"PRAGMA user_version = {version}")
        with pytest.raises(RuntimeError,match=message):
            schema.initialize_local_scores()
        assert schema.read_schema_version(db) == version
        assert db.execute("SELECT name FROM sqlite_master WHERE name='scores'").fetchone() is None


def test_failure_during_bootstrap_rolls_back_table_and_version(db_application,monkeypatch):
    def broken(db):
        raise RuntimeError("planned validation failure")
    monkeypatch.setattr(schema,"_validate_scores_schema",broken)
    with db_application.app_context():
        with pytest.raises(RuntimeError,match="planned validation failure"):
            schema.initialize_local_scores()
        db = get_db()
        assert schema.read_schema_version(db) == 0
        assert db.execute("SELECT name FROM sqlite_master WHERE name='scores'").fetchone() is None
        assert not db.in_transaction


def test_app_creation_does_not_initialize_schema(db_application):
    with db_application.app_context():
        db = get_db()
        assert schema.read_schema_version(db) == 0
        assert db.execute("SELECT name FROM sqlite_master WHERE name='scores'").fetchone() is None


def test_version_one_with_missing_table_is_not_silently_recreated(db_application):
    with db_application.app_context():
        db = get_db()
        db.execute("PRAGMA user_version = 1")
        with pytest.raises(RuntimeError,match="incompatible"):
            schema.initialize_local_scores()
        assert db.execute("SELECT name FROM sqlite_master WHERE name='scores'").fetchone() is None


def test_initialized_database_supports_post_then_get(db_application):
    with db_application.app_context():
        schema.initialize_local_scores()
    client = db_application.test_client()
    result = client.post("/api/scores",json={"name":"player","score":25})
    assert result.status_code == 201
    assert client.get("/api/scores").get_json() == {"scores":[result.get_json()["score"]]}


def test_existing_transaction_is_not_committed_by_initialization(db_application):
    with db_application.app_context():
        db = get_db()
        db.execute("BEGIN")
        with pytest.raises(RuntimeError,match="Nested or already active"):
            schema.initialize_local_scores()
        assert db.in_transaction
        assert schema.read_schema_version(db) == 0
        db.rollback()


def test_version_write_failure_rolls_back_created_table(db_application):
    import sqlite3

    with db_application.app_context():
        db = get_db()
        def authorizer(action, arg1, arg2, database, source):
            if action == sqlite3.SQLITE_PRAGMA and arg1 == "user_version" and arg2 is not None:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(authorizer)
        try:
            with pytest.raises(sqlite3.DatabaseError):
                schema.initialize_local_scores()
        finally:
            db.set_authorizer(None)
        assert schema.read_schema_version(db) == 0
        assert db.execute("SELECT name FROM sqlite_master WHERE name='scores'").fetchone() is None
        assert not db.in_transaction

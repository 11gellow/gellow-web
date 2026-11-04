import sqlite3
from pathlib import Path

import pytest

from app.db import close_db, get_db, transaction

pytestmark = pytest.mark.sqlite


def create_items(connection):
    connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE)")
    connection.commit()


def test_connection_is_lazy_reused_and_foreign_keys_enabled(db_application):
    database = Path(db_application.config["DATABASE"])
    assert not database.exists()
    with db_application.app_context():
        first = get_db()
        assert get_db() is first
        assert first.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert first.execute("SELECT 7 AS value").fetchone()["value"] == 7
    with pytest.raises(sqlite3.ProgrammingError):
        first.execute("SELECT 1")


def test_explicit_close_is_idempotent_and_next_call_reopens(db_application):
    with db_application.app_context():
        first = get_db()
        close_db()
        close_db()
        second = get_db()
        assert second is not first
        with pytest.raises(sqlite3.ProgrammingError):
            first.execute("SELECT 1")


def test_health_request_does_not_open_a_database(db_application):
    assert db_application.test_client().get("/api/health").status_code == 200
    assert not Path(db_application.config["DATABASE"]).exists()


def test_successful_transaction_is_visible_after_context_reopens(db_application):
    with db_application.app_context():
        create_items(get_db())
        with transaction() as connection:
            row = connection.execute("INSERT INTO items (name) VALUES (?) RETURNING id, name", ("first",)).fetchone()
            assert row["name"] == "first"
        assert connection.in_transaction is False
    with db_application.app_context():
        assert get_db().execute("SELECT name FROM items").fetchone()["name"] == "first"


def test_body_error_rolls_back_all_writes_and_preserves_error(db_application):
    with db_application.app_context():
        create_items(get_db())
        with pytest.raises(ValueError, match="original failure"):
            with transaction() as connection:
                connection.execute("INSERT INTO items (name) VALUES (?)", ("one",))
                connection.execute("INSERT INTO items (name) VALUES (?)", ("two",))
                raise ValueError("original failure")
        assert get_db().execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0
        assert connection.in_transaction is False
        with transaction() as connection:
            connection.execute("INSERT INTO items (name) VALUES (?)", ("after rollback",))


def test_unique_constraint_rolls_back_previous_write_in_same_transaction(db_application):
    with db_application.app_context():
        create_items(get_db())
        with pytest.raises(sqlite3.IntegrityError):
            with transaction() as connection:
                connection.execute("INSERT INTO items (name) VALUES (?)", ("same",))
                connection.execute("INSERT INTO items (name) VALUES (?)", ("same",))
        assert get_db().execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0


def test_foreign_key_constraint_is_enforced(db_application):
    with db_application.app_context():
        connection = get_db()
        connection.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY)")
        connection.execute("CREATE TABLE children (parent_id INTEGER REFERENCES parents(id))")
        with pytest.raises(sqlite3.IntegrityError):
            with transaction() as connection:
                connection.execute("INSERT INTO children VALUES (?)", (99,))
        assert connection.in_transaction is False


def test_commit_failure_is_rolled_back(db_application):
    with db_application.app_context():
        connection = get_db()
        connection.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY)")
        connection.execute("CREATE TABLE children (parent_id INTEGER REFERENCES parents(id) DEFERRABLE INITIALLY DEFERRED)")
        with pytest.raises(sqlite3.IntegrityError):
            with transaction() as connection:
                connection.execute("INSERT INTO children VALUES (?)", (99,))
        assert connection.in_transaction is False
        assert connection.execute("SELECT COUNT(*) FROM children").fetchone()[0] == 0


def test_uncommitted_write_is_discarded_on_context_exception(db_application):
    with pytest.raises(ValueError, match="request failed"):
        with db_application.app_context():
            connection = get_db()
            create_items(connection)
            connection.execute("INSERT INTO items (name) VALUES (?)", ("not committed",))
            raise ValueError("request failed")
    with pytest.raises(sqlite3.ProgrammingError):
        connection.execute("SELECT 1")
    with db_application.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0


def test_nested_transaction_rejection_does_not_commit_or_rollback_outer_work(db_application):
    with db_application.app_context():
        create_items(get_db())
        with transaction() as outer:
            outer.execute("INSERT INTO items (name) VALUES (?)", ("outer",))
            with pytest.raises(RuntimeError, match="already active"):
                with transaction():
                    pytest.fail("Nested scope must not run")
            assert outer.in_transaction is True
        assert get_db().execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1


def test_two_applications_use_different_databases(factory, tmp_path):
    first = factory({"DATABASE": str(tmp_path / "first.sqlite3")})
    second = factory({"DATABASE": str(tmp_path / "second.sqlite3")})
    with first.app_context():
        first_connection = get_db()
        create_items(first_connection)
    with second.app_context():
        assert get_db() is not first_connection
        assert get_db().execute("SELECT name FROM sqlite_master WHERE name='items'").fetchone() is None

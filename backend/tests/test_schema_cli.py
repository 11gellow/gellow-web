"""CLI tests use explicit temporary SQLite paths only."""
from contextlib import closing
import sqlite3

import pytest

from app import schema_cli
from app.db import get_db

pytestmark = pytest.mark.sqlite


@pytest.mark.parametrize("changed,expected", [(True,"Initialized local scores schema (version 1)."),(False,"Local scores schema is already initialized (version 1).")])
def test_format_result_returns_a_message(changed,expected):
    assert schema_cli.format_initialization_result(changed) == expected


def test_database_argument_is_required_and_does_not_create_files(factory,tmp_path):
    application = factory()
    result = application.test_cli_runner().invoke(args=["init-local-scores"])
    assert result.exit_code == 2
    assert "--database" in result.output
    assert list(tmp_path.iterdir()) == []


def test_help_is_available_without_database_access(factory,tmp_path):
    result = factory().test_cli_runner().invoke(args=["init-local-scores","--help"])
    assert result.exit_code == 0
    assert "--database" in result.output
    assert list(tmp_path.iterdir()) == []


def test_explicit_command_initializes_file_and_closes_connection(factory,tmp_path):
    database = tmp_path / "local" / "scores.sqlite3"
    result = factory().test_cli_runner().invoke(args=["init-local-scores","--database",str(database)])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "Initialized local scores schema (version 1)."
    with closing(sqlite3.connect(str(database))) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM scores").fetchone()[0] == 0
    # A closed command connection must not keep the temporary file locked on Windows.
    moved = database.with_name("moved.sqlite3")
    database.rename(moved)
    assert moved.is_file()


def test_repeat_command_preserves_existing_scores(factory,tmp_path):
    database = tmp_path / "repeat.sqlite3"
    runner = factory().test_cli_runner()
    args = ["init-local-scores","--database",str(database)]
    assert runner.invoke(args=args).exit_code == 0
    with closing(sqlite3.connect(str(database))) as db:
        db.execute("INSERT INTO scores (username,score) VALUES ('saved',9)")
        db.commit()
    result = runner.invoke(args=args)
    assert result.exit_code == 0
    assert result.output.strip() == "Local scores schema is already initialized (version 1)."
    with closing(sqlite3.connect(str(database))) as db:
        assert db.execute("SELECT username,score FROM scores").fetchone() == ("saved",9)


def test_incompatible_file_is_reported_without_replacing_table(factory,tmp_path):
    database = tmp_path / "incompatible.sqlite3"
    with closing(sqlite3.connect(str(database))) as db:
        db.execute("CREATE TABLE scores (sentinel TEXT)")
        db.execute("INSERT INTO scores VALUES ('keep')")
        db.commit()
    result = factory().test_cli_runner().invoke(args=["init-local-scores","--database",str(database)])
    assert result.exit_code == 1
    assert "incompatible" in result.output
    with closing(sqlite3.connect(str(database))) as db:
        assert db.execute("SELECT sentinel FROM scores").fetchone()[0] == "keep"
        assert db.execute("PRAGMA user_version").fetchone()[0] == 0


def test_newer_database_is_not_downgraded(factory,tmp_path):
    database = tmp_path / "newer.sqlite3"
    with closing(sqlite3.connect(str(database))) as db:
        db.execute("PRAGMA user_version = 2")
    result = factory().test_cli_runner().invoke(args=["init-local-scores","--database",str(database)])
    assert result.exit_code == 1
    assert "newer" in result.output
    with closing(sqlite3.connect(str(database))) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2


@pytest.mark.parametrize("error", [RuntimeError("invalid version"),sqlite3.OperationalError("database unavailable"),OSError("cannot access local path")])
def test_expected_failures_have_nonzero_exit_and_no_success_message(factory,tmp_path,monkeypatch,error):
    def fail(database):
        raise error
    monkeypatch.setattr(schema_cli,"_run_scores_initialization",fail)
    database = tmp_path / "not-created.sqlite3"
    result = factory().test_cli_runner().invoke(args=["init-local-scores","--database",str(database)])
    assert result.exit_code == 1
    assert str(error) in result.output
    assert "Initialized local scores" not in result.output
    assert not database.exists()


def test_command_does_not_reuse_or_mutate_existing_app_database(db_application,tmp_path):
    target = tmp_path / "separate.sqlite3"
    with db_application.app_context():
        original = get_db()
        original_path = db_application.config["DATABASE"]
        result = db_application.test_cli_runner().invoke(args=["init-local-scores","--database",str(target)])
        assert result.exit_code == 0, result.output
        assert db_application.config["DATABASE"] == original_path
        assert get_db() is original
        assert original.execute("SELECT name FROM sqlite_master WHERE name='scores'").fetchone() is None


def test_explicit_path_overrides_database_environment(factory,tmp_path,monkeypatch):
    decoy = tmp_path / "environment.sqlite3"
    target = tmp_path / "explicit.sqlite3"
    monkeypatch.setenv("GELLOW_DATABASE_PATH",str(decoy))
    result = factory().test_cli_runner().invoke(args=["init-local-scores","--database",str(target)])
    assert result.exit_code == 0
    assert target.exists()
    assert not decoy.exists()


@pytest.mark.parametrize("target", [
    "", ":memory:", "libsql://example.invalid/db", "file:local.db", "//host/share/db",
])
def test_invalid_database_target_is_rejected_before_open(factory, tmp_path, target):
    result = factory().test_cli_runner().invoke(
        args=["init-local-scores", "--database", target]
    )
    assert result.exit_code == 2
    assert "local SQLite file path" in result.output
    assert list(tmp_path.iterdir()) == []

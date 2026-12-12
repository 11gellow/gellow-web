"""No real network, database or dotenv files are needed by this backend."""
import importlib
import socket
import sqlite3
import sys
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_runtime(monkeypatch, tmp_path, request):
    def forbidden(*args, **kwargs):
        raise AssertionError("P1-01 must not access a network or database")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    native_connect = sqlite3.connect

    def temporary_connect(database, *args, **kwargs):
        if database != ":memory:":
            path = Path(database)
            if kwargs.get("uri"):
                uri, query = database.split("?", 1)
                assert query == "mode=ro"
                path = Path.from_uri(uri)
                assert path.as_uri() == uri
            assert path.resolve().is_relative_to(tmp_path.resolve()), "Tests must use tmp_path"
        return native_connect(database, *args, **kwargs)

    connector = temporary_connect if request.node.get_closest_marker("sqlite") else forbidden
    monkeypatch.setattr(sqlite3, "connect", connector)
    monkeypatch.setitem(sys.modules, "libsql", None)
    monkeypatch.setitem(sys.modules, "dotenv", None)
    for name in ("GELLOW_LOCAL_HTTP", "GELLOW_SECRET_KEY", "GELLOW_DB_ENGINE", "TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN", "GELLOW_SITE_NAME", "GELLOW_DATABASE_PATH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture()
def factory():
    # Import after the isolation fixture takes effect; never load the legacy app.
    return importlib.import_module("app").create_app


@pytest.fixture()
def db_application(factory, tmp_path, monkeypatch):
    from app import db

    application = factory({"TESTING": True, "DATABASE": str(tmp_path / "db" / "test.sqlite3")})
    opened = []
    original_open = db._open_connection

    def tracked_open(database):
        connection = original_open(database)
        opened.append(connection)
        return connection

    monkeypatch.setattr(db, "_open_connection", tracked_open)
    try:
        yield application
    finally:
        # Also cleans up connections while the learner implementation is incomplete.
        for connection in opened:
            connection.close()

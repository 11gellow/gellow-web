"""No real network, database or dotenv files are needed by this backend."""
import importlib
import socket
import sqlite3
import sys

import pytest


@pytest.fixture(autouse=True)
def isolated_runtime(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("P1-01 must not access a network or database")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(sqlite3, "connect", forbidden)
    monkeypatch.setitem(sys.modules, "libsql", None)
    monkeypatch.setitem(sys.modules, "dotenv", None)
    for name in ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN", "GELLOW_SITE_NAME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture()
def factory():
    # Import after the isolation fixture takes effect; never load the legacy app.
    return importlib.import_module("app").create_app

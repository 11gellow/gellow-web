"""Import the legacy app only behind a local SQLite driver and disabled dotenv."""
import importlib.util
import socket
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture()
def legacy_app(monkeypatch, tmp_path):
    connections = []

    def connect(*, database: str, auth_token: str):
        assert database == "local-test-only"
        assert auth_token == "not-a-real-token"
        connection = sqlite3.connect(str(tmp_path / "legacy.sqlite3"))
        connections.append(connection)
        return connection

    def forbid_network(*args, **kwargs):
        raise AssertionError("SEC-01 tests must not access the network")

    monkeypatch.setattr(socket.socket, "connect", forbid_network)
    monkeypatch.setattr(socket, "create_connection", forbid_network)
    monkeypatch.setitem(sys.modules, "libsql", SimpleNamespace(connect=connect))
    monkeypatch.setitem(sys.modules, "dotenv", SimpleNamespace(load_dotenv=lambda: None))
    monkeypatch.setenv("TURSO_DATABASE_URL", "local-test-only")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "not-a-real-token")
    monkeypatch.setenv("MAX_ATTACHMENT_SIZE_MB", "1")
    path = Path(__file__).resolve().parents[1] / "app.py"
    spec = importlib.util.spec_from_file_location("gellow_sec01_legacy_app", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    try:
        spec.loader.exec_module(module)
        module.app.config.update(TESTING=True)
        yield module
    finally:
        for connection in connections:
            connection.close()

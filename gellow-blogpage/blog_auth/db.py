"""Lazy application connections and an explicit, non-nested transaction scope."""
from contextlib import contextmanager
from pathlib import Path
import os
import sqlite3

from flask import current_app, g


def _open_connection(database: str) -> sqlite3.Connection:
    if database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database, timeout=5.0, isolation_level="DEFERRED")
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
    except BaseException:
        connection.close()
        raise
    return connection


def get_db():
    """Reuse one connection inside the current Flask application context."""
    if "db" not in g:
        engine = current_app.config["DB_ENGINE"]
        if engine == "sqlite":
            g.db = _open_connection(current_app.config["DATABASE"])
        elif engine == "turso":
            from .turso import Turso
            g.db = Turso(os.getenv("TURSO_DATABASE_URL", ""), os.getenv("TURSO_AUTH_TOKEN", ""))
        else:
            raise RuntimeError("Unsupported DB_ENGINE")
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    """Discard uncommitted work and always close when the context ends."""
    connection = g.pop("db", None)
    if connection is None:
        return
    try:
        if connection.in_transaction:
            connection.rollback()
    finally:
        connection.close()


@contextmanager
def transaction():
    """Commit once on success; roll back on body or commit failure."""
    connection = get_db()
    if connection.in_transaction:
        raise RuntimeError("Nested or already active transactions are not supported")
    connection.execute("BEGIN")
    try:
        yield connection
    except BaseException:
        connection.rollback()
        raise
    else:
        try:
            connection.commit()
        except BaseException:
            connection.rollback()
            raise


@contextmanager
def single_write():
    """One statement only. Turso closes the stream in the same HTTP request."""
    if current_app.config["DB_ENGINE"] == "turso":
        yield get_db()
    else:
        with transaction() as db:
            yield db


def init_app(app) -> None:
    # Registration does not open a database or create tables.
    app.teardown_appcontext(close_db)

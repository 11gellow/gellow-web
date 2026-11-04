"""Lazy local SQLite connections and an explicit, non-nested transaction scope."""
from contextlib import contextmanager
from pathlib import Path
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


def get_db() -> sqlite3.Connection:
    """Reuse one connection inside the current Flask application context."""
    if "db" not in g:
        g.db = _open_connection(current_app.config["DATABASE"])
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


def init_app(app) -> None:
    # Registration does not open a database or create tables.
    app.teardown_appcontext(close_db)

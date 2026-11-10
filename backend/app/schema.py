"""Explicit local SQLite bootstrap, version 1 contains the public scores table only."""

from .db import get_db, transaction

CURRENT_SCHEMA_VERSION = 1
CREATE_SCORES_SQL = """
CREATE TABLE IF NOT EXISTS scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    score INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
)
"""


def _validate_scores_schema(connection) -> None:
    """Reject incompatible existing tables rather than relabelling or replacing them."""
    rows = connection.execute("PRAGMA table_info(scores)").fetchall()
    columns = {row["name"]: row for row in rows}
    expected = {"id":"INTEGER", "username":"TEXT", "score":"INTEGER", "created_at":"TEXT"}
    if set(columns) != set(expected):
        raise RuntimeError("Existing scores schema is incompatible")
    if any(columns[name]["type"].upper() != kind for name, kind in expected.items()):
        raise RuntimeError("Existing scores schema is incompatible")
    if columns["id"]["pk"] != 1 or any(columns[name]["notnull"] != 1 for name in ("username","score","created_at")):
        raise RuntimeError("Existing scores schema is incompatible")
    if columns["created_at"]["dflt_value"] is None:
        raise RuntimeError("Existing scores schema is incompatible")


def read_schema_version(connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def create_scores_table(connection) -> None:
    connection.execute(CREATE_SCORES_SQL)


def initialize_local_scores() -> bool:
    connection = get_db()
    version = read_schema_version(connection)
    if version > CURRENT_SCHEMA_VERSION:
        raise RuntimeError("Database schema is newer than this application")
    if version == CURRENT_SCHEMA_VERSION:
        _validate_scores_schema(connection)
        return False
    if version == 0:
        with transaction() as connection:
            create_scores_table(connection)
            _validate_scores_schema(connection)
            connection.execute("PRAGMA user_version = 1")
    if version < 0:
        raise RuntimeError("Invalid database schema version")
    return True

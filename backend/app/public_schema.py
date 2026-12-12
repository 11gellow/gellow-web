"""Offline upgrade of a local SQLite copy. The input remains the recovery point."""
from contextlib import closing
from pathlib import Path
import sqlite3

from .schema import CREATE_SCORES_SQL, read_schema_version

PUBLIC_VERSION = 2
TABLES = {
    "scores": CREATE_SCORES_SQL,
    "blog_posts": """
    CREATE TABLE IF NOT EXISTS blog_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        summary TEXT NOT NULL,
        content TEXT NOT NULL,
        status TEXT NOT NULL,
        published_at TEXT NOT NULL,
        updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
    "site_settings": """
    CREATE TABLE IF NOT EXISTS site_settings (
        setting_key TEXT PRIMARY KEY,
        setting_value TEXT NOT NULL,
        updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
    "attachments": """
    CREATE TABLE IF NOT EXISTS attachments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        mime_type TEXT NOT NULL,
        file_size INTEGER NOT NULL,
        file_blob BLOB NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
}


def _signature(db, table):
    columns = db.execute(
        "SELECT name, upper(type), [notnull], dflt_value, pk, hidden "
        "FROM pragma_table_xinfo(?) ORDER BY name", (table,)
    ).fetchall()
    unique = set()
    for (index,) in db.execute(
        "SELECT name FROM pragma_index_list(?) WHERE [unique] AND NOT partial", (table,)
    ):
        unique.add(tuple(db.execute(
            "SELECT name, coll FROM pragma_index_xinfo(?) WHERE key ORDER BY seqno", (index,)
        )))
    return columns, unique


def _upgrade(db):
    version = read_schema_version(db)
    if not 0 <= version <= PUBLIC_VERSION:
        raise RuntimeError(f"Unsupported SQLite schema version {version}")
    required = {0: set(), 1: {"scores"}, 2: set(TABLES)}[version]
    existing = {name for (name,) in db.execute(
        "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'"
    )}
    if db.execute("SELECT 1 FROM sqlite_schema WHERE type IN ('view', 'trigger')").fetchone():
        raise RuntimeError("Unexpected views or triggers in public database")
    if existing - TABLES.keys() or not required <= existing:
        raise RuntimeError("Unexpected or missing tables for this public database")
    with closing(sqlite3.connect(":memory:")) as reference, db:
        db.execute("BEGIN IMMEDIATE")
        for table, sql in TABLES.items():
            reference.execute(sql)
            if table not in existing:
                db.execute(sql)
            if _signature(db, table) != _signature(reference, table):
                raise RuntimeError(f"Incompatible table: {table}")
        db.execute(f"PRAGMA user_version = {PUBLIC_VERSION}")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("SQLite foreign key check failed")


def migrate_copy(source: Path, destination: Path) -> None:
    """Read a snapshot through SQLite (including committed WAL pages), never replace a file."""
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
        if not original.execute("PRAGMA page_count").fetchone()[0]:
            raise RuntimeError("Empty input file; initialize scores first")
        for suffix in ("-wal", "-shm", "-journal"):
            if Path(str(destination) + suffix).exists():
                raise RuntimeError("Destination has leftover SQLite sidecar files")
        destination.touch(exist_ok=False)
        try:
            with closing(sqlite3.connect(str(destination))) as db:
                original.backup(db)
                _upgrade(db)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise

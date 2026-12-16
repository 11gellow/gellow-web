"""Additive migration. No content is seeded."""
from pathlib import Path
import re
from .db import transaction

DDL = (
    """CREATE TABLE IF NOT EXISTS private_notes(
        id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
        content TEXT NOT NULL, author_id INTEGER NOT NULL REFERENCES users(id),
        status TEXT NOT NULL CHECK(status IN ('draft','published')),
        created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS article_policy(
        note_id INTEGER PRIMARY KEY REFERENCES private_notes(id) ON DELETE CASCADE,
        category TEXT NOT NULL CHECK(category IN ('Blog','Note')),
        audience TEXT NOT NULL CHECK(audience IN ('public','login','reader','selected','self')),
        revision INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS article_grants(
        note_id INTEGER NOT NULL REFERENCES private_notes(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        PRIMARY KEY(note_id,user_id))""",
    "CREATE INDEX IF NOT EXISTS private_feed ON private_notes(status,updated_at DESC,id DESC)",
    """CREATE TABLE IF NOT EXISTS private_files(
        id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL REFERENCES private_notes(id) ON DELETE CASCADE,
        name TEXT NOT NULL, data BLOB NOT NULL CHECK(length(data)<=1048576),
        UNIQUE(note_id,name))""",
)


def initialize_notes():
    with transaction() as db:
        for sql in DDL:
            db.execute(sql)

def add_note(author, slug, title, publish, source, files):
    paths = [Path(s).resolve() for s in (source, *files)]
    root = Path(__file__).resolve().parents[2]
    if any(p.is_relative_to(root) or p.stat().st_size > 1048576 for p in paths):
        raise ValueError("Use external files up to 1 MiB each")
    if not re.fullmatch("[a-z0-9_-]{1,96}", slug) or not title.strip():
        raise ValueError("Invalid slug or title")
    body = paths[0].read_text(encoding="utf-8-sig")
    with transaction() as db:
        row = db.execute("""INSERT INTO private_notes
            (slug,title,content,author_id,status,created_at,updated_at)
            SELECT ?,?,?,id,?,unixepoch(),unixepoch() FROM users WHERE id=? AND enabled=1
            RETURNING id""", (slug,title,body,"published" if publish else "draft",author)).fetchone()
        if not row:
            raise ValueError("Unknown author")
        for path in paths[1:]:
            db.execute("INSERT INTO private_files(note_id,name,data) VALUES(?,?,?)",
                       (row["id"],path.name,path.read_bytes()))

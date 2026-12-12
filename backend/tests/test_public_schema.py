from contextlib import closing
import sqlite3

import pytest

from app.public_schema import TABLES

pytestmark = pytest.mark.sqlite


def migrate(factory, source, dest):
    return factory().test_cli_runner().invoke(args=[
        "migrate-local-public", "--source", str(source), "--destination", str(dest),
    ])


def test_upgrade_and_switch_back(factory, tmp_path):
    source = tmp_path / "scores #1.sqlite3"
    dest = tmp_path / "public.sqlite3"
    result = factory().test_cli_runner().invoke(
        args=["init-local-scores", "--database", str(source)]
    )
    assert result.exit_code == 0
    old = factory({"DATABASE": str(source)}).test_client()
    assert old.post("/api/scores", json={"name": "Ada", "score": 35}).status_code == 201
    original = source.read_bytes()
    result = migrate(factory, source, dest)
    assert result.exit_code == 0, result.output
    new = factory({"DATABASE": str(dest)}).test_client()
    assert new.get("/api/content/public").json == {"posts": [], "settings": {}}
    assert new.get("/api/scores").json == old.get("/api/scores").json
    assert new.post("/api/scores", json={"name": "Bob", "score": 90}).status_code == 201
    restored = factory({"DATABASE": str(source)}).test_client()
    assert [r["score"] for r in restored.get("/api/scores").json["scores"]] == [35]
    assert source.read_bytes() == original


@pytest.mark.parametrize("version", [0, 2])
def test_full_database_preserves_public_content(factory, tmp_path, version):
    source, dest = tmp_path / "old.db", tmp_path / "new.db"
    with closing(sqlite3.connect(str(source))) as db:
        for ddl in TABLES.values():
            db.execute(ddl)
        db.execute(f"PRAGMA user_version = {version}")
        db.execute("INSERT INTO blog_posts(slug,title,summary,content,status,published_at) "
                   "VALUES ('abc','hello','brief','body','published','2026-11-01')")
        db.execute("INSERT INTO site_settings(setting_key,setting_value) VALUES ('size','12')")
        db.execute("INSERT INTO attachments(filename,mime_type,file_size,file_blob) "
                   "VALUES ('a.txt','text/plain',3,?)", (b'abc',))
        db.commit()
    result = migrate(factory, source, dest)
    assert result.exit_code == 0, result.output
    with closing(sqlite3.connect(str(dest))) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
    client = factory({"DATABASE": str(dest)}).test_client()
    assert client.get("/api/content/public").json["settings"] == {"size": 12}
    assert client.get("/api/content/posts/abc").json["post"]["content"] == "body"
    assert client.get("/api/attachments/1/a.txt").data == b"abc"


@pytest.mark.parametrize("sql", [
    "CREATE TABLE attachments(id INTEGER)",
    "CREATE TABLE private_notes(body TEXT)",
    "PRAGMA user_version=1",
    "PRAGMA user_version=2",
    "PRAGMA user_version=3",
    "CREATE VIEW scores AS SELECT 1",
    TABLES["blog_posts"].replace(" UNIQUE", ""),
])
def test_rejected_copy_preserves_original(factory, tmp_path, sql):
    source, dest = tmp_path / "original.db", tmp_path / "new.db"
    with closing(sqlite3.connect(str(source))) as db:
        db.execute(sql)
    before = source.read_bytes()
    result = migrate(factory, source, dest)
    assert result.exit_code == 1 and "Error:" in result.output
    assert not dest.exists()
    assert source.read_bytes() == before


def test_never_overwrites_files(factory, tmp_path):
    source, dest = tmp_path / "original.db", tmp_path / "existing.db"
    with closing(sqlite3.connect(str(source))) as db:
        db.execute(TABLES["scores"])
    before = source.read_bytes()
    dest.write_bytes(b"keep")
    assert migrate(factory, source, dest).exit_code == 1
    assert migrate(factory, source, source).exit_code == 1
    assert dest.read_bytes() == b"keep"
    assert source.read_bytes() == before

def test_stale_wal_blocks_destination(factory, tmp_path):
    source, dest = tmp_path / "old.db", tmp_path / "new.db"
    with closing(sqlite3.connect(str(source))) as db:
        db.execute(TABLES["scores"])
    wal = tmp_path / "new.db-wal"
    wal.write_bytes(b"keep")
    result = migrate(factory, source, dest)
    assert result.exit_code == 1 and "sidecar" in result.output
    assert not dest.exists()
    assert wal.read_bytes() == b"keep"

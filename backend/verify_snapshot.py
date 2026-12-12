"""Compare an offline legacy SQLite snapshot with its ECS copy without printing data."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3


KEYS = {"scores": "id", "blog_posts": "id", "site_settings": "setting_key",
        "attachments": "id"}


def manifest(path: Path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Foreign key check failed")
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'"
        )}
        if tables != KEYS.keys():
            raise ValueError("Expected exactly the four legacy public tables")
        result = {}
        for table, key in KEYS.items():
            digest = hashlib.sha256()
            rows = db.execute(f"SELECT * FROM {table} ORDER BY {key}")
            columns = [col[0] for col in rows.description]
            digest.update(json.dumps(columns).encode())
            count = 0
            for count, row in enumerate(rows, 1):
                for value in row:
                    data = value if isinstance(value, bytes) else json.dumps(value).encode()
                    digest.update(b"B" if isinstance(value, bytes) else b"J")
                    digest.update(len(data).to_bytes(8, "big"))
                    digest.update(data)
            result[table] = {"rows": count, "sha256": digest.hexdigest()}
        result["sequences"] = db.execute(
            "SELECT name,seq FROM sqlite_sequence ORDER BY name"
        ).fetchall()
        return result


def compare(source: Path, destination: Path):
    if source.samefile(destination):
        raise ValueError("Independent database files required")
    before = manifest(source)
    after = manifest(destination)
    if before != after:
        raise ValueError("Data mismatch: " + ", ".join(k for k in before if before[k] != after[k]))
    return before


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.source, args.destination), sort_keys=True))

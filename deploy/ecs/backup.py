"""Daily SQLite online backup. Retain 30 recent verified copies plus the original export."""
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3

from verify_snapshot import manifest


def backup(source, directory):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = directory / f"gellow-{stamp}.sqlite3"
    partial = target.with_suffix(".partial")
    partial.touch(mode=0o600, exist_ok=False)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            with closing(sqlite3.connect(partial)) as copy:
                db.backup(copy)
        manifest(partial)
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    for old in sorted(directory.glob("gellow-????????T????????????Z.sqlite3"))[:-30]:
        old.unlink()
    return target


if __name__ == "__main__":
    os.umask(0o077)
    base = Path(__file__).resolve().parent
    print(backup(base / "data/gellow.sqlite3", base / "backups").name)

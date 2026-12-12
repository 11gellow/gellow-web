from contextlib import closing
import sqlite3

import pytest

from app.public_schema import TABLES, migrate_copy
from verify_snapshot import compare

pytestmark = pytest.mark.sqlite


def test_snapshot_verification_detects_same_size_blob_changes(tmp_path):
    old, new = tmp_path / "original.db", tmp_path / "copy.db"
    with closing(sqlite3.connect(str(old))) as db:
        for ddl in TABLES.values():
            db.execute(ddl)
        db.execute("INSERT INTO attachments VALUES (1,'a','image/png',3,?, '2026')", (b'abc',))
        db.commit()
    migrate_copy(old, new)
    assert compare(old, new)["attachments"]["rows"] == 1
    with closing(sqlite3.connect(str(new))) as db:
        db.execute("UPDATE attachments SET file_blob=?", (b'xyz',))
        db.commit()
    with pytest.raises(ValueError, match="attachments"):
        compare(old, new)
    with pytest.raises(ValueError, match="Independent"):
        compare(old, old)

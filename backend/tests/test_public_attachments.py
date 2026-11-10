"""Legacy public downloads, using fictitious bytes and temporary DBs only."""
import pytest

from app.db import get_db
from app.services import attachments
from test_scores import legacy_score_client

pytestmark = pytest.mark.sqlite
SCHEMA = """CREATE TABLE attachments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL,
 mime_type TEXT NOT NULL, file_size INTEGER NOT NULL, file_blob BLOB NOT NULL,
 created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
)"""
ROWS = [(1,"picture.PNG","image/png",b"image-test-bytes"), (2,"report.pdf","application/pdf",b"%PDF-test"), (3,"说明.txt","text/plain",b"hello text"), (4,"archive.zip","application/zip",b"archive-bytes"), (5,"empty.txt","text/plain",b"")]
INSERT = "INSERT INTO attachments (id,filename,mime_type,file_size,file_blob) VALUES (?,?,?,?,?)"


@pytest.fixture()
def attachment_client(db_application):
    with db_application.app_context():
        db = get_db()
        db.execute(SCHEMA)
        db.executemany(INSERT, [(i,n,m,len(b),b) for i,n,m,b in ROWS])
        db.commit()
    return db_application.test_client()


@pytest.fixture()
def legacy_attachment_client(legacy_score_client):
    old = legacy_score_client.application.view_functions["get_attachment"].__globals__
    with old["get_db_connection"]() as db:
        db.executemany(INSERT, [(i,n,m,len(b),b) for i,n,m,b in ROWS])
        db.commit()
    return legacy_score_client


@pytest.mark.parametrize("mime,name,expected", [
 ("image/png","file.bin","image"), ("application/octet-stream","PHOTO.JPG","image"),
 ("video/mp4","file.bin","video"), ("application/octet-stream","clip.ogg","video"),
 ("audio/ogg","track.ogg","video"), ("audio/ogg","track.bin","audio"),
 ("application/pdf","file.bin","pdf"), ("application/octet-stream","REPORT.PDF","pdf"),
 ("application/octet-stream","report.XLSX","office"), ("application/msword","file.bin","file"),
 ("text/plain","readme.txt","file"), ("","file.dat","file"),
 ("IMAGE/PNG","file.bin","image"), ("video/mp4","file.png","image"),
])
def test_classification_matches_actual_legacy(legacy_score_client, mime, name, expected):
    old = legacy_score_client.application.view_functions["get_attachment"].__globals__
    assert attachments.classify_attachment(mime,name) == old["classify_attachment"](mime,name) == expected


@pytest.mark.parametrize("mime,name,expected", [("image/png","a.png",True), ("audio/mpeg","a.mp3",True), ("text/plain","a.txt",True), ("application/pdf","a.pdf",False), ("application/octet-stream","a.docx",False), ("TEXT/plain","a.bin",False)])
def test_inline_rule_is_a_boolean(legacy_score_client,mime,name,expected):
    old = legacy_score_client.application.view_functions["get_attachment"].__globals__
    assert attachments.is_inline_attachment(mime,name) is expected
    assert old["is_inline_attachment"](mime,name) is expected


def test_missing_lookup_returns_none(monkeypatch):
    seen = []
    def fetch(value):
        seen.append(value)
        return None
    monkeypatch.setattr(attachments,"fetch_attachment_row",fetch)
    assert attachments.get_public_attachment(99) is None
    assert seen == [99]


def test_lookup_preserves_binary_bytes_without_mutating_row(monkeypatch):
    row = {"filename":"a.dat","mime_type":"application/octet-stream","file_blob":b"\x00\xff"}
    before = row.copy()
    seen = []
    def fetch(value):
        seen.append(value)
        return row
    monkeypatch.setattr(attachments,"fetch_attachment_row",fetch)
    result = attachments.get_public_attachment(7)
    assert result == before
    assert result is not row
    assert row == before and seen == [7]


@pytest.mark.parametrize("attachment_id", [1,2,3,4])
@pytest.mark.parametrize("range_header", [None,"bytes=0-3"])
def test_download_and_range_match_legacy(attachment_client,legacy_attachment_client,attachment_id,range_header):
    headers = {} if range_header is None else {"Range":range_header}
    url = f"/api/attachments/{attachment_id}/display-name"
    current = attachment_client.get(url,headers=headers)
    old = legacy_attachment_client.get(url,headers=headers)
    assert current.status_code == old.status_code == (200 if range_header is None else 206)
    assert current.data == old.data
    for header in ["Content-Type","Content-Disposition","Cache-Control","Content-Length","Content-Range"]:
        assert current.headers.get(header) == old.headers.get(header)


def test_missing_file_has_legacy_json_404(attachment_client,legacy_attachment_client):
    url = "/api/attachments/999/missing.txt"
    current = attachment_client.get(url)
    old = legacy_attachment_client.get(url)
    assert current.status_code == old.status_code == 404
    assert current.get_json() == old.get_json() == {"error":"attachment not found"}
    assert current.headers["Cache-Control"] == "no-store"


def test_url_filename_does_not_override_stored_filename(attachment_client):
    response = attachment_client.get("/api/attachments/4/untrusted/other.txt")
    assert response.data == b"archive-bytes"
    assert "archive.zip" in response.headers["Content-Disposition"]
    assert "other.txt" not in response.headers["Content-Disposition"]


def test_empty_file_is_success_not_missing(attachment_client):
    response = attachment_client.get("/api/attachments/5/empty.txt")
    assert response.status_code == 200
    assert response.data == b""


def test_download_does_not_modify_rows(attachment_client,db_application):
    with db_application.app_context():
        before = [tuple(r) for r in get_db().execute("SELECT * FROM attachments ORDER BY id")]
    assert attachment_client.get("/api/attachments/1/a").status_code == 200
    with db_application.app_context():
        assert [tuple(r) for r in get_db().execute("SELECT * FROM attachments ORDER BY id")] == before

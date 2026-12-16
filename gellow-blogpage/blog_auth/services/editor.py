"""Owner-scoped article editing. Commit content, policy and files together."""
import base64
import re
from flask import session
from ..db import get_db, transaction
from .auth import digest

AUDIENCES = dict(self="仅自己", selected="指定用户", reader="笔记读者", login="登录可见", public="公开")


def library(uid):
    return get_db().execute("""SELECT n.slug,n.title,n.status,coalesce(p.audience,'reader') audience
        FROM private_notes n LEFT JOIN article_policy p ON p.note_id=n.id
        WHERE n.author_id=? ORDER BY n.updated_at DESC,n.id DESC""",(uid,)).fetchall()


def load(uid, slug):
    db = get_db()
    row = db.execute("""SELECT n.*,coalesce(p.category,'Note') category,
        coalesce(p.audience,'reader') audience,coalesce(p.revision,0) revision
        FROM private_notes n LEFT JOIN article_policy p ON p.note_id=n.id
        WHERE n.author_id=? AND n.slug=?""",(uid,slug)).fetchone()
    if not row:
        return None
    args = (row["id"],)
    files = [r["name"] for r in db.execute("SELECT name FROM private_files WHERE note_id=?",args).fetchall()]
    grants = [dict(r) for r in db.execute("""SELECT u.id,u.username FROM article_grants a
        JOIN users u ON u.id=a.user_id WHERE note_id=?""",args).fetchall()]
    return dict(row) | dict(files=files, grants=grants)


class Conflict(Exception):
    pass


def save(uid, data):
    if not isinstance(data, dict):
        raise ValueError()
    slug,title,body,category,audience,status = [data[k] for k in
        ("slug","title","content","category","audience","status")]
    revision = data["revision"]
    ids, remove, uploads = data["users"], data["remove"], data["uploads"]
    if (not isinstance(slug,str) or not re.fullmatch("[a-z0-9_-]{1,96}",slug) or not isinstance(title,str)
            or not title.isprintable() or not 1 <= len(title.strip()) <= 160 or not isinstance(body,str)
            or len(body.encode()) > 1048576 or category not in ("Blog","Note")
            or audience not in AUDIENCES or status not in ("draft","published")
            or type(revision) is not int or not -1 <= revision < 2**62
            or not all(isinstance(v,list) for v in (ids,remove,uploads))
            or len(ids)>100 or any(type(i) is not int or not 0<i<2**63 for i in ids)
            or (audience=="selected") != bool(ids)
            or any(not isinstance(n,str) for n in remove)):
        raise ValueError()
    files = {}
    for item in uploads:
        name = item["name"]
        if not isinstance(item["data"], str):
            raise ValueError()
        blob = base64.b64decode(item["data"],validate=True)
        if (not isinstance(name,str) or not name.isprintable() or not 1<=len(name)<=160 or "/" in name or chr(92) in name
                or name in files or len(blob)>1048576):
            raise ValueError()
        files[name] = blob
    with transaction() as db:
        if not db.execute("""SELECT 1 FROM auth_sessions s JOIN users u ON s.user_id=u.id
            JOIN user_roles r ON r.user_id=u.id WHERE u.enabled=1 AND u.id=? AND r.role='admin'
            AND s.digest=? AND s.expires>unixepoch()""",(uid,digest(session["sid"]))).fetchone():
            raise PermissionError()
        if revision == -1:
            row = db.execute("""INSERT INTO private_notes
                (slug,title,content,author_id,status,created_at,updated_at)
                VALUES(?,?,?,?,?,unixepoch(),unixepoch()) RETURNING id""",
                (slug,title.strip(),body,uid,status)).fetchone()
        else:
            row = db.execute("""UPDATE private_notes SET title=?,content=?,status=?,updated_at=unixepoch()
                WHERE slug=? AND author_id=? AND coalesce((SELECT revision FROM article_policy
                WHERE note_id=private_notes.id),0)=? RETURNING id""",
                (title.strip(),body,status,slug,uid,revision)).fetchone()
        if not row:
            raise Conflict()
        nid = row["id"]
        db.execute("""INSERT INTO article_policy VALUES(?,?,?,?)
            ON CONFLICT(note_id) DO UPDATE SET category=excluded.category,
            audience=excluded.audience,revision=excluded.revision""",
            (nid,category,audience,revision+1))
        db.execute("DELETE FROM article_grants WHERE note_id=?",(nid,))
        if ids:
            marks = ",".join("?" for _ in ids)
            granted = db.execute(f"""INSERT INTO article_grants SELECT ?,id FROM users
                WHERE enabled=1 AND id IN ({marks}) RETURNING user_id""",(nid,*ids)).fetchall()
            if len(granted)!=len(ids):
                raise ValueError()
        for name in remove:
            db.execute("DELETE FROM private_files WHERE note_id=? AND name=?",(nid,name))
        for name,blob in files.items():
            db.execute("INSERT INTO private_files(note_id,name,data) VALUES(?,?,?)",(nid,name,blob))

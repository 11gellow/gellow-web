"""Blog account management. Never return hashes or session metadata."""
import unicodedata

from flask import session

from ..db import get_db, single_write
from .auth import digest
from .rbac import _access

PAGE_SIZE = 12


def _summary(row):
    return dict(id=row["id"], username=row["username"], email=row["email"],
                enabled=bool(row["enabled"]), created_at=row["created_at"])


def users(term, page):
    key = unicodedata.normalize("NFKC", term).casefold()
    rows = get_db().execute("""
        SELECT u.id,u.username,u.email,u.enabled,u.created_at,
               (SELECT group_concat(role) FROM user_roles WHERE user_id=u.id) AS roles
        FROM users u
        WHERE instr(username_key,?)>0 OR instr(email,?)>0 OR CAST(id AS TEXT)=?
        ORDER BY id DESC LIMIT ? OFFSET ?
    """, (key, key, key, PAGE_SIZE+1, (page-1)*PAGE_SIZE)).fetchall()
    return {
        "users": [_summary(row) | {"roles": sorted(row["roles"].split(",")) if row["roles"] else []}
                  for row in rows[:PAGE_SIZE]],
        "page": page, "has_more": len(rows) > PAGE_SIZE,
    }


def detail(target):
    rows = get_db().execute("""
        SELECT u.id,u.username,u.email,u.enabled,u.created_at,r.role,p.permission
        FROM users u LEFT JOIN user_roles r ON r.user_id=u.id
        LEFT JOIN role_permissions p ON p.role=r.role WHERE u.id=?
    """, (target,)).fetchall()
    return _summary(rows[0]) | _access(rows) if rows else None


def exists(target):
    return get_db().execute("SELECT 1 AS present FROM users WHERE id=?", (target,)).fetchone()


def set_enabled(target, enabled):
    # Session and permission can change between the route guard and this write.
    with single_write() as db:
        row = db.execute("""
            UPDATE users SET enabled=? WHERE id=? AND enabled<>?
            AND EXISTS (
                SELECT 1 FROM auth_sessions s JOIN users actor ON actor.id=s.user_id
                JOIN user_roles r ON r.user_id=actor.id
                JOIN role_permissions p ON p.role=r.role
                WHERE s.digest=? AND s.expires>unixepoch() AND actor.enabled=1
                  AND actor.id<>? AND p.permission='user:manage'
            )
            RETURNING id
        """, (int(enabled), target, int(enabled), digest(session["sid"]), target)).fetchone()
    return row is not None

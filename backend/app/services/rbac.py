"""Only server-side session and current database membership confer permissions."""
from functools import wraps

from flask import g, session
from werkzeug.security import check_password_hash

from ..db import get_db, single_write
from ..responses import error_response
from .auth import digest, normalize_email

ASSIGNABLE = ("note_reader", "admin")


def _access(rows):
    return {
        "roles": sorted({r["role"] for r in rows if r["role"]}),
        "permissions": sorted({r["permission"] for r in rows if r["permission"]}),
    }


def schema_ready(*, external=False):
    # Deployments may precede the operator's additive migrations.
    if "blog_tables" not in g:
        rows = get_db().execute("""SELECT name FROM sqlite_master WHERE type='table'
            AND name IN ('roles','permissions','user_roles','role_permissions',
                         'external_identities','oauth_flows')""").fetchall()
        g.blog_tables = {row["name"] for row in rows}
    required = {"roles","permissions","user_roles","role_permissions"}
    if external:
        required.update(("external_identities","oauth_flows"))
    return required <= g.blog_tables


def principal():
    token = session.get("sid")
    if not token:
        return None
    if not schema_ready():
        from .auth import current_user
        user = current_user(token)
        if not user:
            session.pop("sid", None)
            return None
        return user | {"roles": ["user"], "permissions": []}
    rows = get_db().execute("""
        SELECT u.id,u.username,u.email,r.role,p.permission
        FROM auth_sessions s JOIN users u ON u.id=s.user_id
        LEFT JOIN user_roles r ON r.user_id=u.id
        LEFT JOIN role_permissions p ON p.role=r.role
        WHERE s.digest=? AND s.expires>unixepoch() AND u.enabled=1
    """, (digest(token),)).fetchall()
    if not rows:
        session.pop("sid", None)
        return None
    return {key: rows[0][key] for key in ("id","username","email")} | _access(rows)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        g.blog_user = principal()
        if not g.blog_user:
            return error_response("unauthenticated", "请先登录", 401)
        return view(*args, **kwargs)
    return wrapper


def permission_required(permission):
    def decorate(view):
        @login_required
        @wraps(view)
        def wrapper(*args, **kwargs):
            if permission not in g.blog_user["permissions"]:
                return error_response("forbidden", "当前账号没有此权限", 403)
            return view(*args, **kwargs)
        return wrapper
    return decorate


def access_for(user_id):
    rows = get_db().execute("""
        SELECT r.role,p.permission FROM users u
        LEFT JOIN user_roles r ON u.id=r.user_id
        LEFT JOIN role_permissions p ON p.role=r.role WHERE u.id=?
    """, (user_id,)).fetchall()
    return _access(rows) if rows else None


def bootstrap_admin(user_id, email, password):
    """Operator-only. Pin the selected account and recheck credentials during insert."""
    user = get_db().execute(
        "SELECT password_hash FROM users WHERE id=? AND email=? AND enabled=1",
        (user_id, normalize_email(email))).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return False
    with single_write() as db:
        row = db.execute("""
            INSERT INTO user_roles(user_id,role)
            SELECT id,'admin' FROM users
            WHERE id=? AND enabled=1 AND password_hash=? AND email=?
              AND NOT EXISTS (SELECT 1 FROM user_roles WHERE role='admin')
            RETURNING user_id
        """, (user_id, user["password_hash"], normalize_email(email))).fetchone()
    return row is not None


# Recheck actor, session and target within the mutation, including concurrent revocation.
_AUTHORIZED = """
    EXISTS (SELECT 1 FROM auth_sessions s JOIN users u ON u.id=s.user_id
            JOIN user_roles r ON r.user_id=u.id JOIN role_permissions p ON p.role=r.role
            WHERE s.digest=? AND s.expires>unixepoch() AND u.enabled=1
              AND u.id<>? AND p.permission='role:assign')
"""


def change_role(user_id, role, action):
    if role not in ASSIGNABLE or action not in ("grant", "revoke"):
        raise ValueError("Invalid role change")
    params = (role, user_id, digest(session["sid"]), user_id)
    with single_write() as db:
        if action == "grant":
            row = db.execute("""
                INSERT INTO user_roles(user_id,role)
                SELECT id,? FROM users WHERE id=? AND enabled=1 AND """ + _AUTHORIZED +
                " ON CONFLICT DO NOTHING RETURNING user_id", params).fetchone()
        else:
            row = db.execute(
                "DELETE FROM user_roles WHERE role=? AND user_id=? AND " + _AUTHORIZED +
                " RETURNING user_id", params).fetchone()
    return row is not None

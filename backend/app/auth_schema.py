"""Explicit additive schema for Phase 2, independent of the public schema version."""
from .db import transaction
from .note_schema import DDL as NOTE_DDL
from .oauth_schema import DDL as OAUTH_DDL
from .rbac_schema import DDL as RBAC_DDL

DDL = (
    """CREATE TABLE IF NOT EXISTS users (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       username TEXT NOT NULL, username_key TEXT NOT NULL UNIQUE,
       email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
       enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
       created_at INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS auth_sessions (
       digest TEXT PRIMARY KEY NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id),
       expires INTEGER NOT NULL, previous_digest TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS auth_expiry ON auth_sessions(expires)",
    """CREATE TABLE IF NOT EXISTS auth_limits (
       bucket TEXT PRIMARY KEY NOT NULL, attempts INTEGER NOT NULL, resets INTEGER NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS limit_expiry ON auth_limits(resets)",
    """CREATE TRIGGER IF NOT EXISTS cleanup_sessions AFTER INSERT ON auth_sessions
       BEGIN
         DELETE FROM auth_sessions WHERE digest=NEW.previous_digest;
         DELETE FROM auth_sessions WHERE expires<=unixepoch();
         DELETE FROM auth_limits WHERE resets<=unixepoch();
       END""",
    """CREATE TRIGGER IF NOT EXISTS revoke_disabled AFTER UPDATE OF enabled ON users
       WHEN NEW.enabled=0 BEGIN DELETE FROM auth_sessions WHERE user_id=NEW.id; END""",
)


def initialize_auth():
    with transaction() as db:
        for sql in (*DDL, *RBAC_DDL, *OAUTH_DDL, *NOTE_DDL):
            db.execute(sql)
        db.execute("SELECT digest,user_id,expires,previous_digest FROM auth_sessions LIMIT 0")
        db.execute("SELECT id,username,username_key,email,password_hash,enabled,created_at FROM users LIMIT 0")

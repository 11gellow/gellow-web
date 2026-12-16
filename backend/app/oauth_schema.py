"""Additive Blog identity migration after RBAC."""
from .db import transaction

DDL = (
    """CREATE TABLE IF NOT EXISTS external_identities (
        provider TEXT NOT NULL CHECK(provider IN ('github','google')),
        subject TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at INTEGER NOT NULL, PRIMARY KEY(provider,subject), UNIQUE(user_id,provider)
    )""",
    """CREATE TABLE IF NOT EXISTS oauth_flows (
        state_hash TEXT PRIMARY KEY NOT NULL, browser_hash TEXT NOT NULL,
        provider TEXT NOT NULL, session_hash TEXT NOT NULL,
        verifier TEXT NOT NULL, nonce TEXT NOT NULL, expires INTEGER NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS oauth_expiry ON oauth_flows(expires)",
)


def initialize_oauth():
    with transaction() as db:
        for sql in DDL:
            db.execute(sql)

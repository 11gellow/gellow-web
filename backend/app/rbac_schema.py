"""Explicit, additive blog RBAC migration. No administrator is seeded."""
from .db import transaction

DDL = (
    """CREATE TABLE IF NOT EXISTS roles (
       name TEXT PRIMARY KEY NOT NULL CHECK(name IN ('guest','user','note_reader','admin'))
    )""",
    "CREATE TABLE IF NOT EXISTS permissions (name TEXT PRIMARY KEY NOT NULL)",
    """CREATE TABLE IF NOT EXISTS user_roles (
       user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
       role TEXT NOT NULL REFERENCES roles(name) CHECK(role <> 'guest'),
       PRIMARY KEY(user_id,role)
    )""",
    "CREATE INDEX IF NOT EXISTS role_members ON user_roles(role,user_id)",
    """CREATE TABLE IF NOT EXISTS role_permissions (
       role TEXT NOT NULL REFERENCES roles(name) ON DELETE CASCADE,
       permission TEXT NOT NULL REFERENCES permissions(name) ON DELETE CASCADE,
       PRIMARY KEY(role,permission)
    )""",
    "INSERT OR IGNORE INTO roles VALUES ('guest'),('user'),('note_reader'),('admin')",
    """INSERT OR IGNORE INTO permissions VALUES
       ('note:read'),('user:read'),('user:manage'),('role:assign')""",
    """INSERT OR IGNORE INTO role_permissions VALUES
       ('note_reader','note:read'),('admin','note:read'),('admin','user:read'),
       ('admin','user:manage'),('admin','role:assign')""",
    """CREATE TRIGGER IF NOT EXISTS blog_default_role AFTER INSERT ON users
       BEGIN INSERT INTO user_roles(user_id,role) VALUES(NEW.id,'user'); END""",
    "INSERT OR IGNORE INTO user_roles(user_id,role) SELECT id,'user' FROM users",
    """CREATE TRIGGER IF NOT EXISTS blog_admin_login AFTER INSERT ON user_roles
       WHEN NEW.role='admin'
       BEGIN DELETE FROM auth_sessions WHERE user_id=NEW.user_id; END""",
    """CREATE TRIGGER IF NOT EXISTS blog_keep_admin BEFORE DELETE ON user_roles
       WHEN OLD.role='admin' AND EXISTS (SELECT 1 FROM users WHERE id=OLD.user_id AND enabled=1)
       AND NOT EXISTS (SELECT 1 FROM user_roles r JOIN users u ON u.id=r.user_id
          WHERE r.role='admin' AND u.enabled=1 AND u.id<>OLD.user_id)
       BEGIN SELECT RAISE(ABORT,'Last active admin'); END""",
    """CREATE TRIGGER IF NOT EXISTS blog_keep_account BEFORE DELETE ON users
       WHEN OLD.enabled=1 AND EXISTS (SELECT 1 FROM user_roles WHERE role='admin' AND user_id=OLD.id)
       AND NOT EXISTS (SELECT 1 FROM user_roles r JOIN users u ON u.id=r.user_id
          WHERE r.role='admin' AND u.enabled=1 AND u.id<>OLD.id)
       BEGIN SELECT RAISE(ABORT,'Last active admin'); END""",
    """CREATE TRIGGER IF NOT EXISTS blog_keep_enabled BEFORE UPDATE OF enabled ON users
       WHEN NEW.enabled=0 AND OLD.enabled=1 AND EXISTS (
          SELECT 1 FROM user_roles WHERE role='admin' AND user_id=OLD.id)
       AND NOT EXISTS (SELECT 1 FROM user_roles r JOIN users u ON u.id=r.user_id
          WHERE r.role='admin' AND u.enabled=1 AND u.id<>OLD.id)
       BEGIN SELECT RAISE(ABORT,'Last active admin'); END""",
)


def initialize_rbac():
    with transaction() as db:
        for statement in DDL:
            db.execute(statement)

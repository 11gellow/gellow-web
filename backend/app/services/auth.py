import hashlib
import re
import secrets
import time
import unicodedata

from email_validator import EmailNotValidError, validate_email
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db, single_write


def normalize_name(raw):
    name = unicodedata.normalize("NFKC", raw.strip())
    if not re.fullmatch(r"[a-zA-Z0-9_\u4e00-\u9fff]{3,24}", name):
        raise ValueError("用户名需要 3 至 24 个汉字、字母、数字或下划线")
    return name


def normalize_email(raw):
    try:
        return validate_email(raw.strip(), check_deliverability=False,
                              allow_smtputf8=False).normalized.casefold()
    except EmailNotValidError:
        raise ValueError("请输入有效邮箱") from None


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def allowed(action, address, limit):
    now = int(time.time())
    bucket = digest(action + ":" + address)
    with single_write() as db:
        row = db.execute("""
            INSERT INTO auth_limits(bucket,attempts,resets) VALUES (?,1,?)
            ON CONFLICT(bucket) DO UPDATE SET
                attempts=CASE WHEN resets<=? THEN 1 ELSE attempts+1 END,
                resets=CASE WHEN resets<=? THEN excluded.resets ELSE resets END
            RETURNING attempts
        """, (bucket, now + 600, now, now)).fetchone()
    return row["attempts"] <= limit


def register(username, email, password):
    name = normalize_name(username)
    email = normalize_email(email)
    if not 12 <= len(password) <= 128 or not password.strip():
        raise ValueError("密码需要 12 至 128 个字符，不能全为空白")
    hashed = generate_password_hash(password, method="scrypt")
    with single_write() as db:
        return db.execute("""
            INSERT INTO users(username,username_key,email,password_hash,created_at)
            VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id,username,email
        """, (name, name.casefold(), email, hashed, int(time.time()))).fetchone()


def login(identifier, password, previous, lifetime):
    key = (normalize_email(identifier) if "@" in identifier
           else normalize_name(identifier).casefold())
    row = get_db().execute(
        "SELECT id,username,email,enabled,password_hash FROM users WHERE username_key=? OR email=?",
        (key, key)).fetchone()
    if not row:
        generate_password_hash(password, method="scrypt")
        return None
    if not check_password_hash(row["password_hash"], password) or not row["enabled"]:
        return None
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    with single_write() as db:
        created = db.execute("""
            INSERT INTO auth_sessions(digest,user_id,expires,previous_digest)
            SELECT ?,id,?,? FROM users WHERE id=? AND enabled=1 AND password_hash=?
            RETURNING user_id
        """, (digest(token), now + lifetime, digest(previous) if previous else None,
              row["id"], row["password_hash"])).fetchone()
    return (token, public_user(row)) if created else None


def public_user(row):
    return {key: row[key] for key in ("id", "username", "email")}


def current_user(token):
    if not token:
        return None
    row = get_db().execute("""
        SELECT u.id,u.username,u.email FROM auth_sessions s JOIN users u ON s.user_id=u.id
        WHERE s.digest=? AND s.expires>? AND u.enabled=1
    """, (digest(token), int(time.time()))).fetchone()
    return public_user(row) if row else None


def rename(user_id, token, raw):
    name = normalize_name(raw)
    with single_write() as db:
        return db.execute("""
            UPDATE users SET username=?, username_key=?
            WHERE id=? AND enabled=1 AND EXISTS (
                SELECT 1 FROM auth_sessions WHERE user_id=users.id
                AND digest=? AND expires>unixepoch()
            ) RETURNING id,username,email
        """, (name, name.casefold(), user_id, digest(token))).fetchone()


def logout(token):
    with single_write() as db:
        db.execute("DELETE FROM auth_sessions WHERE digest=?", (digest(token),))

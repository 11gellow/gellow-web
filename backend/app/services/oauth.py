"""Blog identity providers. No access or refresh tokens are persisted."""
import base64
import hashlib
import os
import secrets
import time
from urllib.parse import urlencode

import httpx
import jwt
from flask import current_app

from ..db import get_db, single_write, transaction
from .auth import digest, normalize_email

PROVIDERS = {
    "github": ("https://github.com/login/oauth/authorize",
               "https://github.com/login/oauth/access_token", "user:email"),
    "google": ("https://accounts.google.com/o/oauth2/v2/auth",
               "https://oauth2.googleapis.com/token", "openid email"),
}


class Conflict(Exception):
    pass


def credentials(provider):
    prefix = provider.upper() + "_CLIENT_"
    return tuple(os.getenv(prefix + key, "").strip() for key in ("ID", "SECRET"))


def available():
    from .rbac import schema_ready
    configured = [p for p in PROVIDERS if all(credentials(p))]
    return configured if configured and schema_ready(external=True) else []


def callback(provider):
    return "https://blog.gellow.top/api/auth/" + provider + "-callback"


def start(provider, sid):
    state, browser, verifier, nonce = [secrets.token_urlsafe(32) for _ in range(4)]
    now = int(time.time())
    with transaction() as db:
        db.execute("DELETE FROM oauth_flows WHERE expires<=?", (now,))
        db.execute("""INSERT INTO oauth_flows
            (state_hash,browser_hash,provider,session_hash,verifier,nonce,expires)
            VALUES(?,?,?,?,?,?,?)""", (digest(state), digest(browser), provider,
            digest(sid), verifier, nonce, now + 600))
    url, _, scope = PROVIDERS[provider]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    params = dict(client_id=credentials(provider)[0], redirect_uri=callback(provider),
                  response_type="code", scope=scope, state=state,
                  code_challenge=challenge.decode().rstrip("="), code_challenge_method="S256")
    if provider == "google":
        params.update(nonce=nonce, prompt="select_account")
    return browser, url + "?" + urlencode(params)


def consume(provider, state, browser, sid):
    with single_write() as db:
        return db.execute("""DELETE FROM oauth_flows WHERE state_hash=? AND browser_hash=?
            AND provider=? AND session_hash=? AND expires>? RETURNING verifier,nonce""",
            (digest(state), digest(browser), provider, digest(sid), int(time.time()))).fetchone()


def google_identity(client, token, audience, nonce):
    kid = jwt.get_unverified_header(token)["kid"]
    keys = client.get("https://www.googleapis.com/oauth2/v3/certs").raise_for_status().json()
    key = next(k for k in keys["keys"] if k["kid"] == kid and k["kty"] == "RSA"
               and k.get("use") == "sig" and k.get("alg") == "RS256")
    claims = jwt.decode(token, jwt.PyJWK.from_dict(key).key, algorithms=["RS256"],
                        audience=audience, issuer=["https://accounts.google.com", "accounts.google.com"],
                        options={"require": ["exp", "iat", "sub", "nonce"], "strict_aud": True})
    if claims["nonce"] != nonce or claims.get("azp", audience) != audience:
        raise ValueError()
    return claims["sub"], claims.get("email") if claims.get("email_verified") is True else None


def exchange(provider, flow, code):
    client_id, secret = credentials(provider)
    with httpx.Client(timeout=6, headers={"Accept": "application/json"}) as client:
        data = dict(client_id=client_id, client_secret=secret, code=code,
                    redirect_uri=callback(provider), code_verifier=flow["verifier"],
                    grant_type="authorization_code")
        tokens = client.post(PROVIDERS[provider][1], data=data).raise_for_status().json()
        if provider == "google":
            return google_identity(client, tokens["id_token"], client_id, flow["nonce"])
        headers = {"Authorization": "Bearer " + tokens["access_token"]}
        api = "https://api.github.com/user"
        uid = client.get(api, headers=headers).raise_for_status().json()["id"]
        if type(uid) is not int or uid <= 0:
            raise ValueError()
        emails = client.get(api + "/emails", headers=headers).raise_for_status().json()
        return str(uid), next((e["email"] for e in emails if e["primary"] is True
                               and e["verified"] is True), None)


def linked(uid):
    return [r["provider"] for r in get_db().execute(
        "SELECT provider FROM external_identities WHERE user_id=?", (uid,)).fetchall()]


def finish(provider, subject, email, sid):
    if not isinstance(subject, str) or not 1 <= len(subject) <= 255:
        raise ValueError()
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    with transaction() as db:
        identity = db.execute("""SELECT user_id FROM external_identities
            WHERE provider=? AND subject=?""", (provider, subject)).fetchone()
        if sid:
            actor = db.execute("""SELECT s.user_id FROM auth_sessions s JOIN users u ON u.id=s.user_id
                WHERE digest=? AND expires>? AND enabled=1""", (digest(sid), now)).fetchone()
            if not actor:
                raise ValueError()
            uid = actor["user_id"]
            if identity and identity["user_id"] != uid:
                raise Conflict()
        elif identity:
            uid = identity["user_id"]
        else:
            if not email:
                raise ValueError()
            name = provider + "_" + secrets.token_hex(6)
            uid = db.execute("""INSERT INTO users(username,username_key,email,password_hash,created_at)
                VALUES(?,?,?,'!',?) RETURNING id""", (name, name, normalize_email(email), now)).fetchone()["id"]
        if not identity:
            db.execute("""INSERT INTO external_identities(provider,subject,user_id,created_at)
                VALUES(?,?,?,?)""", (provider, subject, uid, now))
        created = db.execute("""INSERT INTO auth_sessions(digest,user_id,expires,previous_digest)
            SELECT ?,id,?,? FROM users WHERE id=? AND enabled=1 RETURNING user_id""",
            (digest(token), now + current_app.config["AUTH_LIFETIME"],
             digest(sid) if sid else None, uid)).fetchone()
        if not created:
            raise ValueError()
    return token

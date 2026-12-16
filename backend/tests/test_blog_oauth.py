"""Provider HTTP is simulated, but JWT signatures, Flask sessions and SQLite are real."""
import base64
import hashlib
import time
from urllib.parse import urlsplit, parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.db import get_db
from test_blog_rbac import blog, post, member, admin

pytestmark = pytest.mark.sqlite
BASE = "/api/auth/"


@pytest.fixture
def providers(blog, monkeypatch):
    from blog_auth.services import oauth
    for provider in ("GOOGLE", "GITHUB"):
        monkeypatch.setenv(provider + "_CLIENT_ID", "client")
        monkeypatch.setenv(provider + "_CLIENT_SECRET", "test-secret")
    return oauth


def begin(client, provider="github", intent="login"):
    response = post(client, "oauth", dict(provider=provider, intent=intent))
    assert response.status_code == 200
    url = response.json["url"]
    assert "test-secret" not in url
    params = {k:v[0] for k,v in parse_qs(urlsplit(url).query).items()}
    assert params["redirect_uri"] == "https://blog.gellow.top/api/auth/"+provider+"-callback"
    assert params["code_challenge_method"] == "S256"
    return params


def complete(client, params, provider="github", **kw):
    args = dict(state=params["state"], code="test")
    args.update(kw)
    response = client.get(BASE+provider+"-callback", query_string=args)
    assert response.status_code == 303 and response.headers["Referrer-Policy"] == "no-referrer"
    return response.location.split("=")[-1]


def test_pre_migration_password_login(blog, providers):
    with blog.app_context():
        db = get_db()
        db.execute("DROP TRIGGER blog_default_role")
        for table in ("external_identities", "oauth_flows", "user_roles", "role_permissions"):
            db.execute("DROP TABLE " + table)
        db.commit()
    c, uid = member(blog, "legacy")
    assert c.get(BASE+"csrf").json["providers"] == []
    me = c.get(BASE+"me").json
    assert me["user"]["id"] == uid and me["permissions"] == []
    assert c.get(BASE+"admin").status_code == 403
    assert post(c,"oauth",dict(provider="github",intent="bind")).status_code == 400


def test_github_login(blog, providers, monkeypatch):
    c = blog.test_client()
    params = begin(c)
    def handle(req):
        if req.method == "POST":
            values = parse_qs(req.content.decode())
            verifier = values["code_verifier"][0]
            assert base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=") == params["code_challenge"]
            return httpx.Response(200, json={"access_token":"token"})
        assert req.headers["authorization"] == "Bearer token"
        if req.url.path == "/user":
            return httpx.Response(200, json={"id":123})
        return httpx.Response(200, json=[dict(primary=True, verified=True, email="g@example.com")])
    mock_http(monkeypatch, handle)
    assert complete(c, params) == "success"
    me = c.get(BASE+"me").json
    assert me["linked"] == ["github"] and me["roles"] == ["user"]
    assert c.get(BASE+"admin").status_code == 403
    post(c, "logout", {})
    params = begin(c)
    assert complete(c, params) == "success"
    assert c.get(BASE+"me").json["user"] == me["user"]


def mock_http(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))


@pytest.mark.parametrize("bad", ["nonce","aud","iss","exp","signature","azp","email_verified",None])
def test_oidc(blog, providers, monkeypatch, bad):
    c = blog.test_client()
    params = begin(c, "google")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="key", use="sig", alg="RS256")
    now = int(time.time())
    claims = dict(sub="abc", email="test@example.com", email_verified=True,
                  aud="client", iss="https://accounts.google.com", nonce=params["nonce"],
                  iat=now, exp=now+300)
    if bad == "signature":
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    elif bad:
        claims[bad] = 1 if bad == "exp" else "invalid"
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid":"key"})
    mock_http(monkeypatch, lambda req: httpx.Response(200, json=(
        {"id_token":token} if req.method == "POST" else {"keys":[jwk]})))
    assert complete(c, params, "google") == ("failed" if bad else "success")
    assert c.get(BASE+"me").status_code == (401 if bad else 200)


def test_bind_and_conflicts(blog, providers, monkeypatch):
    owner, uid = admin(blog)
    guest = blog.test_client()
    other, _ = member(blog, "someone")
    monkeypatch.setattr(providers,"exchange",lambda *a: ("11","founder@example.com"))
    assert complete(guest, begin(guest)) == "conflict"
    assert guest.get(BASE+"me").status_code == 401
    assert complete(owner, begin(owner,intent="bind")) == "bound"
    assert complete(other, begin(other,intent="bind")) == "conflict"
    assert complete(guest, begin(guest)) == "success"
    assert guest.get(BASE+"me").json["user"]["id"] == uid
    assert guest.get(BASE+"admin").status_code == 200
    monkeypatch.setattr(providers,"exchange",lambda *a: ("22","second@example.com"))
    assert complete(owner, begin(owner,intent="bind")) == "conflict"
    assert complete(other, begin(other,intent="bind")) == "bound"
    target = other.get(BASE+"me").json["user"]["id"]
    assert post(owner,"status",dict(user_id=target,enabled=False)).status_code == 200
    anon = blog.test_client()
    assert complete(anon,begin(anon)) == "failed"


def test_state_replay(blog, providers):
    c = blog.test_client()
    assert c.post(BASE+"oauth",json={}).status_code == 403
    assert post(c,"oauth",dict(provider="github",intent="bind")).status_code == 409
    params = begin(c)
    assert complete(blog.test_client(),params) == "expired"
    assert complete(c,params,"google") == "expired"
    assert complete(c,params,state="bad") == "expired"
    cookie = c.get_cookie("gellow_blog").value
    assert complete(c,params,error="access_denied") == "cancelled"
    c.set_cookie("gellow_blog",cookie)
    assert complete(c,params) == "expired"
    params = begin(c)
    with blog.app_context():
        db = get_db()
        db.execute("UPDATE oauth_flows SET expires=1")
        db.commit()
    assert complete(c,params) == "expired"

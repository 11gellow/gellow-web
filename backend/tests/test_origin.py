"""Test-only routes exercise session behavior without adding a login endpoint."""
from flask import session


def test_https_cookie_round_trip(factory):
    app = factory({"SECRET_KEY": "test-only", "TESTING": True})

    @app.post("/api/test-session")
    def save_session():
        session["marker"] = "local"
        return "", 204

    @app.get("/api/test-session")
    def read_session():
        return {"marker": session.get("marker")}

    client = app.test_client()
    origin = "https://example.test"
    response = client.post("/api/test-session", base_url=origin)
    assert response.status_code == 204
    cookie = response.headers["Set-Cookie"]
    for attribute in ("HttpOnly", "Secure", "SameSite=Lax", "Path=/"):
        assert attribute in cookie.split("; ")
    assert "Domain=" not in cookie
    assert client.get("/api/test-session", base_url=origin).json == {"marker": "local"}
    assert client.get("/api/test-session", base_url="https://other.example.test").json == {"marker": None}


def test_public_home_and_health_are_stateless(factory):
    client = factory().test_client()
    for path in ("/", "/api/health"):
        response = client.get(path)
        assert response.status_code == 200
        assert "Set-Cookie" not in response.headers
        assert "Access-Control-Allow-Origin" not in response.headers
        response.close()

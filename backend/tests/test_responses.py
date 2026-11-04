import logging
import sqlite3

import pytest
from flask import abort
from werkzeug.datastructures import WWWAuthenticate
from werkzeug.exceptions import TooManyRequests, Unauthorized

from app.db import get_db, transaction
from app.responses import error_response, handle_http_error, success_response


def test_success_response_preserves_input_and_sets_status(factory):
    application = factory()
    data = {"ok": False, "items": [1, 2]}
    with application.app_context():
        response = success_response(data, status=201)
        assert response.status_code == 201
        assert response.get_json() == {"ok": True, "items": [1, 2]}
        assert response.headers["Cache-Control"] == "no-store"
        assert data == {"ok": False, "items": [1, 2]}


def test_error_response_has_stable_nested_shape(factory):
    with factory().app_context():
        response = error_response("invalid_name", "Name is required", 400)
        assert response.status_code == 400
        assert response.is_json
        assert response.get_json() == {"ok": False, "error": {"code": "invalid_name", "message": "Name is required"}}
        assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("status,code,message", [
    (400, "bad_request", "Invalid request"),
    (401, "unauthorized", "Authentication required"),
    (403, "forbidden", "Permission denied"),
    (404, "not_found", "Resource not found"),
    (409, "conflict", "Request conflicts with current state"),
    (413, "payload_too_large", "Request body is too large"),
    (415, "unsupported_media_type", "Unsupported content type"),
    (422, "unprocessable_entity", "Request could not be processed"),
    (429, "too_many_requests", "Too many requests"),
    (418, "http_error", "Request failed"),
    (500, "internal_error", "Internal server error"),
    (503, "internal_error", "Internal server error"),
])
def test_http_errors_keep_status_and_do_not_echo_private_description(factory, status, code, message):
    application = factory({"TESTING": True})
    @application.get("/_test/error")
    def trigger():
        abort(status, description="private-description-must-not-leak")
    response = application.test_client().get("/_test/error")
    assert response.status_code == status
    assert response.get_json() == {"ok": False, "error": {"code": code, "message": message}}
    assert "private-description" not in response.get_data(as_text=True)
    assert response.headers["Cache-Control"] == "no-store"


def test_missing_route_is_json_and_unknown_method_preserves_allow(factory):
    client = factory({"TESTING": True}).test_client()
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"
    response = client.post("/api/health")
    assert response.status_code == 405
    assert response.get_json()["error"]["code"] == "method_not_allowed"
    assert {"GET", "HEAD"}.issubset({item.strip() for item in response.headers["Allow"].split(",")})


def test_protocol_headers_are_preserved(factory):
    with factory().app_context():
        response = handle_http_error(TooManyRequests(retry_after=12))
        assert response.headers["Retry-After"] == "12"
        response = handle_http_error(Unauthorized(www_authenticate=WWWAuthenticate("basic", {"realm": "example"})))
        assert "Basic" in response.headers["WWW-Authenticate"]
        assert response.content_type.startswith("application/json")


def test_unexpected_error_is_logged_but_not_exposed(factory, caplog):
    application = factory({"TESTING": True})
    @application.get("/_test/crash")
    def trigger():
        raise ValueError("private-file-and-token")
    with caplog.at_level(logging.ERROR):
        response = application.test_client().get("/_test/crash")
    assert response.status_code == 500
    assert response.get_json() == {"ok": False, "error": {"code": "internal_error", "message": "Internal server error"}}
    assert "private-file-and-token" not in response.get_data(as_text=True)
    assert any(record.exc_info and record.exc_info[0] is ValueError for record in caplog.records)
    assert response.headers["Cache-Control"] == "no-store"


def test_health_payload_is_compatible_and_not_publicly_cached(factory):
    response = factory({"TESTING": True}).test_client().get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"ok": True, "service": "Gellow Web"}
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.sqlite
def test_error_response_does_not_accidentally_commit_failed_database_work(db_application):
    with db_application.app_context():
        get_db().execute("CREATE TABLE items (name TEXT)")
    observed = []
    @db_application.get("/_test/database-failure")
    def trigger():
        with transaction() as connection:
            observed.append(connection)
            connection.execute("INSERT INTO items VALUES (?)", ("not committed",))
            raise RuntimeError("private database failure")
    response = db_application.test_client().get("/_test/database-failure")
    assert response.status_code == 500
    with pytest.raises(sqlite3.ProgrammingError):
        observed[0].execute("SELECT 1")
    with db_application.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0

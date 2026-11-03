"""SEC-01 L1: a regression test only; never changes runtime access control."""


def assert_isolated_response(response):
    assert response.is_json
    assert response.status_code == 403
    assert response.get_json() == {"error" : "legacy management endpoint disabled"}
    assert response.headers["Cache-Control"] == "no-store"


def test_admin_response_contract(legacy_app):
    response = legacy_app.app.test_client().get("/api/content/admin")
    assert_isolated_response(response)

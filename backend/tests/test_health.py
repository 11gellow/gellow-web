def test_health_response_uses_active_application_configuration(factory):
    default_app = factory({"TESTING": True})
    named_app = factory({"TESTING": True, "SITE_NAME": "学习后端"})
    default_response = default_app.test_client().get("/api/health")
    named_response = named_app.test_client().get("/api/health")
    assert default_response.status_code == 200
    assert default_response.is_json
    assert default_response.get_json() == {"ok": True, "service": "Gellow Web"}
    assert named_response.status_code == 200
    assert named_response.get_json() == {"ok": True, "service": "学习后端"}
    # A second app must not overwrite the first app's request-time configuration.
    assert default_app.test_client().get("/api/health").get_json()["service"] == "Gellow Web"
    assert default_app.test_client().post("/api/health").status_code == 405

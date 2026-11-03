import pytest


def test_application_can_be_created_without_credentials_or_database(factory, tmp_path):
    app = factory()
    assert app.config["SITE_NAME"] == "Gellow Web"
    assert app.config["TESTING"] is False
    assert app.config["DEBUG"] is False
    assert any(rule.rule == "/api/health" for rule in app.url_map.iter_rules())
    assert list(tmp_path.iterdir()) == []


def test_application_configs_are_independent(factory):
    settings = {"TESTING": True, "SITE_NAME": "First"}
    first = factory(settings)
    second = factory({"TESTING": True, "SITE_NAME": "Second"})
    assert first is not second
    first.config["SITE_NAME"] = "Changed"
    assert second.config["SITE_NAME"] == "Second"
    assert settings["SITE_NAME"] == "First"


def test_environment_is_read_at_creation_and_explicit_config_wins(factory, monkeypatch):
    monkeypatch.setenv("GELLOW_SITE_NAME", "  First environment  ")
    first = factory()
    monkeypatch.setenv("GELLOW_SITE_NAME", "Second environment")
    second = factory()
    override = factory({"SITE_NAME": "Explicit"})
    assert first.config["SITE_NAME"] == "First environment"
    assert second.config["SITE_NAME"] == "Second environment"
    assert override.config["SITE_NAME"] == "Explicit"


@pytest.mark.parametrize("name", ["", " ", "\t"])
def test_empty_service_name_uses_default(factory, monkeypatch, name):
    monkeypatch.setenv("GELLOW_SITE_NAME", name)
    assert factory().config["SITE_NAME"] == "Gellow Web"

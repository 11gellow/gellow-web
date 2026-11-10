"""Homepage/static compatibility; no browser, network or real database."""
from pathlib import Path

import pytest

from app.services.frontend import choose_frontend_file
from test_scores import legacy_score_client

pytestmark = pytest.mark.sqlite


@pytest.fixture()
def frontend_client(factory,tmp_path):
    root = tmp_path / "public"
    root.mkdir()
    for name,data in {"index.html":b"<h1>Test Home</h1>","css/style.css":b"body{color:red}","js/app.js":b"console.log('test')", "assets/pixel.bin":b"\x00\xff", "api/fake.txt":b"must not serve API files"}.items():
        target = root / name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    (tmp_path / "outside.txt").write_bytes(b"OUTSIDE_SENTINEL")
    return factory({"TESTING":True,"FRONTEND_ROOT":str(root)}).test_client()


@pytest.mark.parametrize("path,exists,expected", [("",False,"index.html"),("",True,"index.html"),("css/a.css",True,"css/a.css"),("unknown",False,None),("index.html",False,None),("folder/",False,None)])
def test_choose_frontend_file(path,exists,expected):
    assert choose_frontend_file(path,exists) == expected


@pytest.mark.parametrize("path,status,body", [("/",200,b"<h1>Test Home</h1>"),("/css/style.css",200,b"body{color:red}"),("/js/app.js",200,b"console.log('test')"),("/assets/pixel.bin",200,b"\x00\xff"),("/missing-client-path",404,None),("/api/fake.txt",404,None)])
def test_homepage_and_assets(frontend_client,path,status,body):
    response = frontend_client.get(path)
    assert response.status_code == status
    if body is not None:
        assert response.data == body
    else:
        assert response.is_json
        assert response.get_json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("path", ["/","/css/style.css","/js/boot.js","/assets/favicon.png"])
def test_actual_existing_frontend_bytes_match_legacy(factory,legacy_score_client,path):
    repository = next(parent for parent in Path(__file__).resolve().parents if (parent / "gellow-homepage/frontend/index.html").is_file())
    root = repository / "gellow-homepage/frontend"
    current = factory({"TESTING":True,"FRONTEND_ROOT":str(root)}).test_client().get(path)
    previous = legacy_score_client.get(path)
    assert current.status_code == previous.status_code == 200
    assert current.data == previous.data
    assert current.headers["Content-Type"] == previous.headers["Content-Type"]


@pytest.mark.parametrize("path", ["/../outside.txt","/%2e%2e/outside.txt","/C:/outside.txt"])
def test_request_stays_within_frontend_root(frontend_client,path):
    response = frontend_client.get(path)
    assert response.status_code == 404
    assert b"OUTSIDE_SENTINEL" not in response.data


def test_known_api_keeps_json_and_unknown_api_is_not_homepage(frontend_client):
    assert frontend_client.get("/api/health").get_json()["ok"] is True
    assert frontend_client.get("/api/unknown").status_code == 404
    assert frontend_client.get("/api/unknown").is_json


def test_head_serves_file_metadata_without_body(frontend_client):
    response = frontend_client.head("/css/style.css")
    assert response.status_code == 200
    assert response.data == b""
    assert int(response.headers["Content-Length"]) == len(b"body{color:red}")


def test_missing_frontend_root_is_404_without_creating_directory(factory,tmp_path):
    root = tmp_path / "absent"
    response = factory({"TESTING":True,"FRONTEND_ROOT":str(root)}).test_client().get("/")
    assert response.status_code == 404
    assert not root.exists()


def test_unknown_frontend_status_matches_actual_legacy(factory,legacy_score_client):
    current = factory({"TESTING":True}).test_client().get("/missing-client-path")
    previous = legacy_score_client.get("/missing-client-path")
    assert current.status_code == previous.status_code == 404
    assert current.is_json

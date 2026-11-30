"""The production entry point: website at /, API at /api, one process."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def site(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>FarmLink app</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    monkeypatch.setenv("FARMLINK_WEB_DIR", str(tmp_path))
    import importlib

    from app import server

    importlib.reload(server)
    with TestClient(server.app) as c:
        yield c
    importlib.reload(server)


def test_pages_get_the_app_and_it_routes_itself(site):
    for path in ("/", "/login", "/marketplace/12", "/app/enquiries", "/reset"):
        r = site.get(path)
        assert r.status_code == 200 and "FarmLink app" in r.text, path


def test_real_files_are_served(site):
    assert site.get("/assets/app.js").text == "console.log(1)"
    assert site.get("/favicon.svg").text == "<svg/>"


def test_the_api_answers_under_api(site):
    assert site.get("/api/health").json() == {"status": "ok"}
    assert site.get("/health").json() == {"status": "ok"}
    assert site.get("/api/auth/me").status_code == 401


def test_unknown_api_and_asset_paths_are_404_not_the_app(site):
    assert site.get("/api/nothing-here").status_code == 404
    assert site.get("/assets/missing.js").status_code == 404


def test_files_outside_the_site_folder_are_never_served(site):
    for path in ("/../app/server.py", "/%2e%2e/app/server.py", "/..%2fapp%2fserver.py"):
        r = site.get(path)
        assert "FastAPI" not in r.text and "def website" not in r.text

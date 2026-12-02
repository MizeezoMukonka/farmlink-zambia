"""Photos kept in a private Supabase Storage bucket instead of local disk (checked against a fake)."""

import pytest

from app import media
from tests.conftest import PASSWORD  # noqa: F401
from tests.test_marketplace import create, farmer, photo, png, upload_dir  # noqa: F401

KEY = "service-role-secret-key-123"


class FakeSupabase:
    """Stands in for Supabase Storage: remembers objects and records every call."""

    def __init__(self):
        self.objects, self.calls, self.fail = {}, [], None

    def __call__(self, method, path, data=None, content_type=None):
        self.calls.append((method, path))
        if self.fail:
            return self.fail, b""
        if method == "POST":
            self.objects[path] = data
            return 200, b"{}"
        if method == "GET":
            obj = self.objects.get(path.removeprefix("authenticated/"))
            return (200, obj) if obj is not None else (404, b"")
        if method == "DELETE":
            self.objects.pop(path, None)
            return 200, b"{}"
        raise AssertionError(method)


@pytest.fixture()
def remote(monkeypatch, tmp_path):
    monkeypatch.setenv("FARMLINK_SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.setenv("FARMLINK_SUPABASE_SERVICE_KEY", KEY)
    fake = FakeSupabase()
    monkeypatch.setattr(media, "_http", fake)
    return fake


def test_disk_is_the_default(monkeypatch):
    monkeypatch.delenv("FARMLINK_SUPABASE_URL", raising=False)
    monkeypatch.delenv("FARMLINK_SUPABASE_SERVICE_KEY", raising=False)
    assert media.storage_kind() == "disk"


def test_half_a_configuration_falls_back_to_disk(monkeypatch):
    monkeypatch.setenv("FARMLINK_SUPABASE_URL", "https://abc.supabase.co")
    monkeypatch.delenv("FARMLINK_SUPABASE_SERVICE_KEY", raising=False)
    assert media.storage_kind() == "disk"
    monkeypatch.setenv("FARMLINK_SUPABASE_URL", "http://insecure.example")  # plain http is refused
    monkeypatch.setenv("FARMLINK_SUPABASE_SERVICE_KEY", KEY)
    assert media.storage_kind() == "disk"


def test_photos_go_to_the_bucket_and_not_to_disk(client, farmer, remote, tmp_path):
    h = create(farmer)
    assert photo(farmer, h["id"]).status_code == 201
    assert len(remote.objects) == 1
    (path,) = remote.objects
    assert path.startswith("farmlink-media/produce/") and path.endswith(".jpg")
    assert not list((tmp_path).rglob("*.jpg"))  # nothing written locally


def test_photos_are_served_by_farmlink_from_the_bucket(client, farmer, remote):
    h = create(farmer)
    url = photo(farmer, h["id"]).json()["images"][0]["url"]
    r = client.get(url)  # no login: listing photos are public content
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.content[:3] == b"\xff\xd8\xff"
    assert "immutable" in r.headers["cache-control"]
    assert any(m == "GET" and p.startswith("authenticated/") for m, p in remote.calls)  # private bucket access


def test_the_service_key_never_reaches_a_browser(client, farmer, remote):
    h = create(farmer)
    r = photo(farmer, h["id"])
    listing = client.get(f"/public/listings/{h['id']}")
    for resp in (r, listing, client.get(r.json()["images"][0]["url"])):
        assert KEY not in resp.text and KEY not in str(resp.headers)


def test_profile_pictures_use_the_bucket_too(client, farmer, remote):
    r = client.post("/profiles/me/picture", headers=farmer.headers, files={"file": ("a.png", png(), "image/png")})
    assert r.status_code in (200, 201), r.text
    assert any(p.startswith("farmlink-media/profiles/") for p in remote.objects)


def test_deleting_a_photo_deletes_it_from_the_bucket(client, farmer, remote):
    h = create(farmer)
    img = photo(farmer, h["id"]).json()["images"][0]
    assert farmer.client.delete(f"/harvests/{h['id']}/images/{img['id']}", headers=farmer.headers).status_code in (200, 204)
    assert remote.objects == {}


def test_a_storage_outage_gives_a_clear_error_and_keeps_the_listing(client, farmer, remote):
    h = create(farmer)
    remote.fail = 500
    r = photo(farmer, h["id"])
    assert r.status_code == 503 and "try again" in r.json()["detail"].lower()
    remote.fail = None
    assert client.get(f"/public/listings/{h['id']}").status_code == 200  # the listing itself is fine
    assert photo(farmer, h["id"]).status_code == 201  # and works again afterwards


def test_names_are_checked_before_the_bucket_is_asked(client, remote):
    for bad in ("../secret.jpg", "x.jpg", "A" * 32 + ".jpg", "0" * 32 + ".png"):
        assert client.get(f"/media/produce/{bad}").status_code in (404, 422)
    assert not remote.calls  # nothing went out to Supabase


def test_a_missing_photo_is_a_404_and_a_broken_storage_is_a_503(client, remote):
    name = "0" * 32 + ".jpg"
    assert client.get(f"/media/produce/{name}").status_code == 404
    remote.fail = 500
    assert client.get(f"/media/produce/{name}").status_code == 503


# --- the real network code, against a small local server ---------------------------------------


def test_http_layer_sends_the_right_requests(monkeypatch):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen, store = [], {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _go(self, method):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else b""
            seen.append((method, self.path, self.headers.get("Authorization"), self.headers.get("Content-Type")))
            key = self.path.replace("/storage/v1/object/authenticated/", "").replace("/storage/v1/object/", "")
            if method == "POST":
                store[key] = body
                code, out = 200, b"{}"
            elif method == "GET":
                code, out = (200, store[key]) if key in store else (404, b'{"error":"not found"}')
            else:
                store.pop(key, None)
                code, out = 200, b"{}"
            self.send_response(code)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        do_POST = lambda self: self._go("POST")  # noqa: E731
        do_GET = lambda self: self._go("GET")  # noqa: E731
        do_DELETE = lambda self: self._go("DELETE")  # noqa: E731

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("FARMLINK_SUPABASE_SERVICE_KEY", KEY)
    # the app insists on https for real projects, so exercise the transport directly
    monkeypatch.setattr(media, "_remote", lambda: (f"http://127.0.0.1:{srv.server_port}", KEY, "farmlink-media"))
    try:
        name = "ab" * 16 + ".jpg"
        assert media._http("POST", media._key("produce", name), b"\xff\xd8\xffDATA", "image/jpeg")[0] == 200
        assert media._http("GET", "authenticated/" + media._key("produce", name)) == (200, b"\xff\xd8\xffDATA")
        assert media.read_produce_photo(name) == b"\xff\xd8\xffDATA"
        media.delete_produce_photo(name)
        assert media.read_produce_photo(name) is None
    finally:
        srv.shutdown()
    assert all(a == f"Bearer {KEY}" for _, _, a, _ in seen)
    assert ("POST", f"/storage/v1/object/farmlink-media/produce/{name}", f"Bearer {KEY}", "image/jpeg") in seen


def test_an_unreachable_storage_is_reported_not_raised(monkeypatch):
    monkeypatch.setattr(media, "_remote", lambda: ("http://127.0.0.1:9", KEY, "b"))
    assert media._http("GET", "authenticated/b/produce/x.jpg") == (0, b"")


# --- row level security (matters on Supabase, where the database has a public web API) ----------


def test_lock_down_does_nothing_on_sqlite_and_is_safe_to_call():
    from sqlalchemy import create_engine

    from app.migrate import lock_down_tables

    with create_engine("sqlite://").connect() as conn:
        assert lock_down_tables(conn) == 0


def test_lock_down_issues_the_right_statements_on_postgres():
    from app.migrate import lock_down_tables

    class Dialect:
        name = "postgresql"

    class Result:
        def scalars(self):
            return self

        def all(self):
            return ["users", "locations", "alembic_version"]

    class Conn:
        dialect, sql = Dialect(), []

        def execute(self, stmt):
            self.sql.append(str(stmt))
            return Result()

    conn = Conn()
    assert lock_down_tables(conn) == 3
    assert 'ALTER TABLE public."users" ENABLE ROW LEVEL SECURITY' in conn.sql
    assert 'ALTER TABLE public."alembic_version" ENABLE ROW LEVEL SECURITY' in conn.sql


def test_new_style_secret_keys_go_in_the_apikey_header_only(monkeypatch):
    import urllib.request

    sent = {}

    class R:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"{}"

    def fake_open(req, timeout=0):
        sent.update({k.lower(): v for k, v in req.header_items()})
        return R()

    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    for key, bearer in (("sb_secret_abc123", False), ("eyJlegacy.jwt.key", True)):
        sent.clear()
        monkeypatch.setattr(media, "_remote", lambda k=key: ("https://x.supabase.co", k, "b"))
        media._http("GET", "authenticated/b/produce/x.jpg")
        assert sent["apikey"] == key
        assert ("authorization" in sent) is bearer

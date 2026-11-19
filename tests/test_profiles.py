import io

import pytest
from PIL import Image

from tests.conftest import harvest_body


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("FARMLINK_UPLOAD_DIR", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


def png_bytes(size=(40, 30), mode="RGB", fmt="PNG"):
    buf = io.BytesIO()
    Image.new(mode, size, (30, 140, 60) if mode == "RGB" else (30, 140, 60, 128)).save(buf, format=fmt)
    return buf.getvalue()


def upload(actor, data, name="me.png", ctype="image/png"):
    return actor.client.post("/profiles/me/picture", headers=actor.headers, files={"file": (name, data, ctype)})


@pytest.fixture()
def farmer(make_actor):
    return make_actor("f@x.zm", "farmer", "Mary Phiri", location="Chongwe")


@pytest.fixture()
def buyer(make_actor):
    return make_actor("b@x.zm", "buyer", "Fresh Mart", buyer_type="retailer")


# --- profile text ----------------------------------------------------------


def test_my_profile_is_private_and_starts_empty(farmer):
    r = farmer.get("/profiles/me")
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "f@x.zm"
    assert body["description"] == ""
    assert body["picture_url"] is None
    assert body["verification_status"] == "unverified"


def test_update_profile(farmer):
    r = farmer.client.put(
        "/profiles/me", headers=farmer.headers, json={"description": "  Grows tomatoes.  ", "location": "Kafue"}
    )
    assert r.status_code == 200
    assert r.json()["description"] == "Grows tomatoes."
    assert r.json()["location"] == "Kafue"
    assert farmer.get("/profiles/me").json()["description"] == "Grows tomatoes."


def test_update_cannot_change_role_email_or_verification(farmer):
    r = farmer.client.put(
        "/profiles/me",
        headers=farmer.headers,
        json={"role": "buyer", "email": "evil@x.zm", "verification_status": "verified", "description": "hi"},
    )
    assert r.status_code == 200
    me = farmer.get("/profiles/me").json()
    assert me["role"] == "farmer" and me["email"] == "f@x.zm" and me["verification_status"] == "unverified"


def test_update_validation(farmer):
    h = farmer.headers
    assert farmer.client.put("/profiles/me", headers=h, json={"description": "x" * 501}).status_code == 422
    assert farmer.client.put("/profiles/me", headers=h, json={"name": ""}).status_code == 422


def test_profile_requires_login(client):
    assert client.get("/profiles/me").status_code == 401
    assert client.put("/profiles/me", json={"description": "x"}).status_code == 401
    assert client.get("/profiles/1").status_code == 401
    assert client.post("/profiles/me/picture", files={"file": ("a.png", png_bytes(), "image/png")}).status_code == 401


def test_cannot_edit_someone_elses_profile(farmer, buyer):
    # There is no route that edits another user's profile.
    r = buyer.client.put(f"/profiles/{farmer.id}", headers=buyer.headers, json={"description": "hacked"})
    assert r.status_code == 405
    assert farmer.get("/profiles/me").json()["description"] == ""


# --- public profile privacy --------------------------------------------------

PRIVATE_WORDS = ["email", "phone", "password", "hashed", "latitude", "longitude", "coordinates", "f@x.zm", "b@x.zm"]


def test_public_profile_hides_private_data(farmer, buyer):
    farmer.client.put("/profiles/me", headers=farmer.headers, json={"description": "Tomato farm"})
    r = buyer.get(f"/profiles/{farmer.id}")
    assert r.status_code == 200
    raw = r.text.lower()
    for word in PRIVATE_WORDS:
        assert word.lower() not in raw, word
    body = r.json()
    assert body["name"] == "Mary Phiri" and body["description"] == "Tomato farm"
    assert body["location"] == "Chongwe" and body["verification_status"] == "unverified"


def test_public_buyer_profile_hides_private_data(farmer, buyer):
    raw = farmer.get(f"/profiles/{buyer.id}").text.lower()
    for word in PRIVATE_WORDS:
        assert word.lower() not in raw, word
    assert farmer.get(f"/profiles/{buyer.id}").json()["buyer_type"] == "retailer"


def test_other_responses_do_not_leak_email(farmer, buyer):
    farmer.post("/harvests", json=harvest_body())
    buyer_listing = {
        "crop": "tomatoes", "quantity_kg": 100, "price_per_kg": "16", "needed_by": harvest_body()["expected_date"],
        "location": "Lusaka",
    }
    buyer.post("/demands", json=buyer_listing)
    for actor, urls in ((farmer, ["/dashboard", "/offers", "/demands"]), (buyer, ["/offers", "/demands"])):
        for url in urls:
            assert "@x.zm" not in actor.get(url).text, url


def test_unknown_profile_is_404(farmer):
    assert farmer.get("/profiles/9999").status_code == 404


def test_farmer_public_profile_lists_upcoming_harvests_only(farmer, buyer):
    farmer.post("/harvests", json=harvest_body("tomatoes", 500))
    listings = buyer.get(f"/profiles/{farmer.id}").json()["listings"]
    assert [(x["crop"], x["quantity_kg"]) for x in listings] == [("tomatoes", 500)]
    assert buyer.get(f"/profiles/{buyer.id}").json()["listings"] == []


def test_offers_and_demands_expose_ids_for_profile_links(farmer, buyer):
    h = farmer.post("/harvests", json=harvest_body()).json()
    d = buyer.post(
        "/demands",
        json={"crop": "tomatoes", "quantity_kg": 100, "price_per_kg": "16", "needed_by": harvest_body()["expected_date"],
              "location": "Lusaka"},
    ).json()
    assert d["buyer_id"] == buyer.id
    o = farmer.post("/offers", json={"harvest_id": h["id"], "demand_id": d["id"], "quantity_kg": 50}).json()
    assert o["farmer_id"] == farmer.id and o["buyer_id"] == buyer.id
    sug = farmer.get(f"/harvests/{h['id']}/status").json()["market_suggestions"]
    assert sug and sug[0]["buyer_id"] == buyer.id


# --- pictures -----------------------------------------------------------------


def test_upload_picture_and_serve_it(farmer, buyer, client):
    r = upload(farmer, png_bytes())
    assert r.status_code == 200, r.text
    url = r.json()["picture_url"]
    assert url.startswith("/media/profiles/") and url.endswith(".jpg")
    assert buyer.get(f"/profiles/{farmer.id}").json()["picture_url"] == url
    img = client.get(url)  # pictures are viewable without a token
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert img.headers["x-content-type-options"] == "nosniff"
    assert Image.open(io.BytesIO(img.content)).format == "JPEG"


def test_auth_me_includes_picture_url(farmer):
    assert farmer.get("/auth/me").json()["picture_url"] is None
    url = upload(farmer, png_bytes()).json()["picture_url"]
    assert farmer.get("/auth/me").json()["picture_url"] == url


@pytest.mark.parametrize("fmt,name,ctype", [("JPEG", "a.jpg", "image/jpeg"), ("WEBP", "a.webp", "image/webp")])
def test_accepts_jpeg_and_webp(farmer, fmt, name, ctype):
    assert upload(farmer, png_bytes(fmt=fmt), name, ctype).status_code == 200


def test_transparent_png_is_flattened(farmer):
    assert upload(farmer, png_bytes(mode="RGBA")).status_code == 200


def test_large_picture_is_resized(farmer, client):
    url = upload(farmer, png_bytes(size=(2000, 1000))).json()["picture_url"]
    img = Image.open(io.BytesIO(client.get(url).content))
    assert max(img.size) == 512


def test_gps_metadata_is_stripped(farmer, client):
    exif = Image.Exif()
    exif[0x8825] = {1: "S", 2: (15.0, 25.0, 0.0), 3: "E", 4: (28.0, 17.0, 0.0)}  # GPS block
    exif[0x010F] = "SecretCamera"
    buf = io.BytesIO()
    Image.new("RGB", (50, 50), "green").save(buf, format="JPEG", exif=exif)
    assert b"SecretCamera" in buf.getvalue()  # sanity: the test image really carries metadata
    url = upload(farmer, buf.getvalue(), "gps.jpg", "image/jpeg").json()["picture_url"]
    stored = client.get(url).content
    assert b"SecretCamera" not in stored
    assert len(Image.open(io.BytesIO(stored)).getexif()) == 0


def test_rejects_non_images(farmer):
    for data, name in [(b"hello world", "a.png"), (b"<?php echo 1; ?>", "shell.php"), (b"GIF89a....", "a.gif")]:
        r = upload(farmer, data, name)
        assert r.status_code == 422, (name, r.text)
    assert farmer.get("/profiles/me").json()["picture_url"] is None


def test_rejects_disallowed_image_format(farmer):
    r = upload(farmer, png_bytes(fmt="GIF"), "a.gif", "image/gif")
    assert r.status_code == 422
    assert "JPEG, PNG or WebP" in r.json()["detail"]


def test_extension_and_content_type_are_not_trusted(farmer):
    # A real PNG sent as ".txt" is fine; fake content labelled ".png" is not.
    assert upload(farmer, png_bytes(), "photo.txt", "text/plain").status_code == 200
    assert upload(farmer, b"not an image", "photo.png", "image/png").status_code == 422


def test_rejects_oversized_and_empty(farmer):
    assert upload(farmer, b"x" * (2 * 1024 * 1024 + 10)).status_code in (413, 422)
    assert upload(farmer, b"").status_code == 422


def test_rejects_too_many_pixels(farmer, monkeypatch):
    from app import media

    monkeypatch.setattr(media, "MAX_PIXELS", 100)
    r = upload(farmer, png_bytes(size=(50, 50)))
    assert r.status_code == 422 and "pixels" in r.json()["detail"]


def test_replacing_deletes_old_file(farmer, upload_dir):
    first = upload(farmer, png_bytes()).json()["picture_url"].split("/")[-1]
    second = upload(farmer, png_bytes(size=(60, 60))).json()["picture_url"].split("/")[-1]
    files = {p.name for p in (upload_dir / "profiles").iterdir()}
    assert files == {second} and first != second


def test_remove_picture(farmer, client, upload_dir):
    url = upload(farmer, png_bytes()).json()["picture_url"]
    r = farmer.client.delete("/profiles/me/picture", headers=farmer.headers)
    assert r.status_code == 200 and r.json()["picture_url"] is None
    assert client.get(url).status_code == 404
    assert list((upload_dir / "profiles").iterdir()) == []
    # removing again is harmless
    assert farmer.client.delete("/profiles/me/picture", headers=farmer.headers).status_code == 200


def test_pictures_belong_to_their_owner(farmer, buyer):
    upload(farmer, png_bytes())
    assert buyer.get("/profiles/me").json()["picture_url"] is None
    buyer.client.delete("/profiles/me/picture", headers=buyer.headers)
    assert farmer.get("/profiles/me").json()["picture_url"] is not None


@pytest.mark.parametrize(
    "name", ["../../etc/passwd", "..%2f..%2fetc%2fpasswd", "x.jpg", "a" * 32 + ".png", "A" * 32 + ".jpg", "%00.jpg", ".env"]
)
def test_media_route_only_serves_generated_names(client, name):
    assert client.get(f"/media/profiles/{name}").status_code == 404


def test_media_route_cannot_reach_other_upload_folders(farmer, client, upload_dir):
    (upload_dir / "profiles").mkdir(parents=True, exist_ok=True)
    (upload_dir / "secret.jpg").write_bytes(b"secret")
    assert client.get("/media/profiles/..%2fsecret.jpg").status_code == 404


def test_server_survives_missing_pillow(farmer, monkeypatch):
    """If Pillow cannot load, only uploads fail, with a clear message."""
    import builtins

    real_import = builtins.__import__

    def blocked(name, *a, **kw):
        if name == "PIL" or name.startswith("PIL."):
            raise ImportError("blocked by policy")
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", blocked)
    r = upload(farmer, png_bytes())
    monkeypatch.undo()
    assert r.status_code == 503 and "not available" in r.json()["detail"]
    assert farmer.get("/profiles/me").status_code == 200

"""Phase 8 additions: public marketplace, proposed price, password change."""

import subprocess
import sys
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import create_engine, inspect

from app import security, throttle
from app.schemas import PublicProduceOut
from tests.conftest import PASSWORD, demand_body
from tests.test_marketplace import buyer, create, farmer, other_farmer, photo, put_loc, upload_dir  # noqa: F401

PUBLIC_FIELDS = set(PublicProduceOut.model_fields)


# --- the public marketplace ---------------------------------------------------------------


def pub(client, **params):
    return client.get("/public/listings", params=params)


def test_anyone_can_browse_without_an_account(client, farmer):
    create(farmer, crop="tomatoes", kg=300, price="18", quality="Grade A")
    r = pub(client)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    item = body["results"][0]
    assert (item["crop"], item["available_quantity"], item["unit"], item["currency"], item["quality"]) == ("tomatoes", 300, "kg", "ZMW", "Grade A")
    assert item["seller_name"] == "Mary Phiri"


def test_public_listings_show_only_the_approved_fields(client, farmer):
    h = create(farmer)
    assert set(pub(client).json()["results"][0]) == PUBLIC_FIELDS
    assert set(client.get(f"/public/listings/{h['id']}").json()) == PUBLIC_FIELDS
    for banned in ("seller", "farmer_id", "picture_url", "distance_km", "email", "phone", "latitude", "longitude"):
        assert banned not in PUBLIC_FIELDS


def test_public_listings_never_leak_private_details(client, make_actor):
    f = make_actor("secret.public@x.zm", "farmer", "Public Farm")
    put_loc(f, "Lusaka", "Chongwe", latitude=-15.33017, longitude=28.68013)
    f.client.post("/profiles/me/picture", headers=f.headers, files={"file": ("a.png", b"x", "image/png")})
    h = create(f)
    text = pub(client).text + client.get(f"/public/listings/{h['id']}").text
    for bad in ("secret.public@x.zm", "-15.33017", "28.68013", "-15.330", "28.680", "hashed", "/media/profiles", "distance"):
        assert bad not in text, bad
    assert '"province":"Lusaka"' in text.replace(" ", "") and '"district":"Chongwe"' in text.replace(" ", "")


def test_public_marketplace_filters_and_sorts(client, farmer, other_farmer):
    put_loc(farmer, "Lusaka", "Kafue")
    put_loc(other_farmer, "Copperbelt", "Kitwe")
    a = create(farmer, crop="tomatoes", kg=100, price="18", days=10)
    b = create(other_farmer, crop="goats", kg=10, price="900", days=3, unit="head", category="livestock")
    c = create(other_farmer, crop="tomatoes", kg=800, price="12", days=20)
    ids = lambda **p: [x["id"] for x in pub(client, **p).json()["results"]]  # noqa: E731
    assert ids() == [c["id"], b["id"], a["id"]]  # newest first
    assert set(ids(q="tomato")) == {a["id"], c["id"]}
    assert ids(category="livestock") == [b["id"]]
    assert ids(farm_province="Copperbelt", sort="price_low") == [c["id"], b["id"]]
    assert ids(sort="price_high")[0] == b["id"]
    assert ids(sort="ready_soon")[0] == b["id"]
    assert set(ids(min_price=15, max_price=100)) == {a["id"]}
    assert pub(client, q="%").json()["total"] == 0


def test_public_marketplace_cannot_search_by_distance_or_people(client, farmer):
    create(farmer)
    assert pub(client, sort="nearest").status_code == 422
    assert pub(client, category="weapons").status_code == 422
    assert pub(client, min_price=20, max_price=10).status_code == 422
    assert pub(client, limit=25).status_code == 422 and pub(client, limit=0).status_code == 422
    assert client.get("/public/people").status_code == 404 and client.get("/public/farmers").status_code == 404


def test_public_list_hides_sold_and_past_date_but_detail_still_says_so(client, farmer, buyer):
    h = create(farmer, kg=100)
    e = buyer.post("/enquiries", json={"listing_id": h["id"], "quantity": 100}).json()
    farmer.post(f"/enquiries/{e['id']}/respond", json={"action": "accept"})
    assert pub(client).json()["total"] == 0
    assert client.get(f"/public/listings/{h['id']}").json()["status"] == "sold"
    assert client.get("/public/listings/99999").status_code == 404


def test_public_listings_include_photos_and_are_paged(client, farmer):
    first = create(farmer, crop="onions")
    photo(farmer, first["id"])
    for i in range(14):
        create(farmer, crop=f"crop{i}")
    page1, page2 = pub(client, limit=12).json(), pub(client, limit=12, offset=12).json()
    assert page1["total"] == 15 and len(page1["results"]) == 12 and len(page2["results"]) == 3
    onions = next(x for x in page2["results"] if x["crop"] == "onions")
    assert onions["images"][0]["url"].startswith("/media/produce/")


def test_an_empty_marketplace_is_just_empty(client):
    assert pub(client).json() == {"results": [], "total": 0}


def test_public_browsing_is_rate_limited_per_visitor(client, monkeypatch):
    monkeypatch.setattr(throttle, "PUBLIC_PER_VISITOR", 3)
    assert [pub(client).status_code for _ in range(3)] == [200, 200, 200]
    r = pub(client)
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0


# --- a buyer's proposed price -----------------------------------------------------------------


def test_buyer_can_propose_a_price(buyer, farmer):
    h = create(farmer, kg=500, price="20")
    r = buyer.post("/enquiries", json={"listing_id": h["id"], "quantity": 100, "proposed_price": "17.50", "message": "Cash on collection"})
    assert r.status_code == 201, r.text
    e = r.json()
    assert float(e["proposed_price"]) == 17.5 and float(e["estimated_total"]) == 2000  # estimate stays at the asking price
    assert float(farmer.get(f"/enquiries/{e['id']}").json()["proposed_price"]) == 17.5


def test_proposed_price_is_optional(buyer, farmer):
    h = create(farmer)
    assert buyer.post("/enquiries", json={"listing_id": h["id"], "quantity": 10}).json()["proposed_price"] is None


@pytest.mark.parametrize("price", [0, -5, "abc", "12.345", "99999999999"])
def test_bad_proposed_prices_are_refused(buyer, farmer, price):
    h = create(farmer)
    assert buyer.post("/enquiries", json={"listing_id": h["id"], "quantity": 10, "proposed_price": price}).status_code == 422


def test_a_proposed_price_does_not_change_the_listing(buyer, farmer):
    h = create(farmer, kg=500, price="20")
    buyer.post("/enquiries", json={"listing_id": h["id"], "quantity": 100, "proposed_price": "1"})
    assert float(farmer.get(f"/harvests/{h['id']}").json()["asking_price_per_kg"]) == 20


# --- changing your password --------------------------------------------------------------------


def change(actor, current=PASSWORD, new="mango-tree-99"):
    return actor.client.post("/auth/password", headers=actor.headers, json={"current_password": current, "new_password": new})


def test_changing_password_works_and_signs_out_older_sessions(client, farmer, buyer):
    # a token from an earlier sign-in, as if from another phone
    earlier = jwt.encode({"sub": str(farmer.id), "iat": int(datetime.now(UTC).timestamp()) - 100, "exp": datetime.now(UTC) + timedelta(hours=1)}, security.SECRET_KEY, algorithm="HS256")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {earlier}"}).status_code == 200

    r = change(farmer)
    assert r.status_code == 200, r.text
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/auth/me", headers=fresh).status_code == 200  # this device stays signed in
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {earlier}"}).status_code == 401  # others do not
    assert client.get("/auth/me", headers=farmer.headers).status_code == 401  # the old token of this device too
    assert client.post("/auth/login", data={"username": "f@x.zm", "password": PASSWORD}).status_code == 401
    assert client.post("/auth/login", data={"username": "f@x.zm", "password": "mango-tree-99"}).status_code == 200
    assert client.get("/auth/me", headers=buyer.headers).status_code == 200  # nobody else is affected


def test_wrong_current_password_changes_nothing_and_does_not_sign_you_out(client, farmer):
    r = change(farmer, current="not-my-password")
    assert r.status_code == 400 and "current password" in r.json()["detail"]
    assert client.get("/auth/me", headers=farmer.headers).status_code == 200
    assert client.post("/auth/login", data={"username": "f@x.zm", "password": PASSWORD}).status_code == 200


def test_guessing_the_current_password_is_limited(farmer):
    for _ in range(throttle.LOGIN_PER_ACCOUNT):
        assert change(farmer, current="nope-nope-1").status_code == 400
    r = change(farmer)  # even the right one is refused for a while
    assert r.status_code == 429 and "retry-after" in r.headers


@pytest.mark.parametrize("new", ["password", "12345678", "short", "aaaaaaaa", PASSWORD, "f"])
def test_new_password_must_be_different_and_not_obvious(client, farmer, new):
    assert change(farmer, new=new).status_code == 422
    assert client.post("/auth/login", data={"username": "f@x.zm", "password": PASSWORD}).status_code == 200


def test_tokens_without_an_issue_time_are_refused(client, farmer):
    old_style = jwt.encode({"sub": str(farmer.id), "exp": datetime.now(UTC) + timedelta(hours=1)}, security.SECRET_KEY, algorithm="HS256")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {old_style}"}).status_code == 401


# --- migration 0006 -----------------------------------------------------------------------------


def test_migration_0006_adds_the_columns_and_reverses(tmp_path):
    import os
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    db = tmp_path / "m6.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db}"}
    up = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=root, env=env, capture_output=True, text=True)
    assert up.returncode == 0, up.stderr
    eng = create_engine(f"sqlite:///{db}")
    assert "proposed_price" in {c["name"] for c in inspect(eng).get_columns("enquiries")}
    assert "password_changed_at" in {c["name"] for c in inspect(eng).get_columns("users")}
    down = subprocess.run([sys.executable, "-m", "alembic", "downgrade", "0005"], cwd=root, env=env, capture_output=True, text=True)
    assert down.returncode == 0, down.stderr
    eng2 = create_engine(f"sqlite:///{db}")
    assert "proposed_price" not in {c["name"] for c in inspect(eng2).get_columns("enquiries")}
    assert "password_changed_at" not in {c["name"] for c in inspect(eng2).get_columns("users")}

import datetime
import io
from datetime import date

import pytest
from PIL import Image

from app import listings
from tests.conftest import demand_body, future, harvest_body


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("FARMLINK_UPLOAD_DIR", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


def png(size=(60, 40)):
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 40, 40)).save(buf, format="PNG")
    return buf.getvalue()


def listing_body(crop="tomatoes", kg=500, price="18.00", days=5, **extra):
    return {**harvest_body(crop, kg, price, days), **extra}


def put_loc(actor, province, district, **extra):
    r = actor.client.put("/locations/me", headers=actor.headers, json={"province": province, "district": district, **extra})
    assert r.status_code == 200, r.text


@pytest.fixture()
def farmer(make_actor):
    return make_actor("f@x.zm", "farmer", "Mary Phiri")


@pytest.fixture()
def other_farmer(make_actor):
    return make_actor("g@x.zm", "farmer", "Grace Banda")


@pytest.fixture()
def buyer(make_actor):
    return make_actor("b@x.zm", "buyer", "Fresh Mart", buyer_type="retailer")


def create(actor, **kw):
    r = actor.post("/harvests", json=listing_body(**kw))
    assert r.status_code == 201, r.text
    return r.json()


def photo(actor, hid, data=None, name="p.png"):
    return actor.client.post(f"/harvests/{hid}/images", headers=actor.headers, files={"file": (name, png() if data is None else data, "image/png")})


# --- catalog ------------------------------------------------------------------------


def test_catalog_is_public_and_has_the_brief_categories(client):
    r = client.get("/catalog")
    assert r.status_code == 200
    body = r.json()
    assert body["currency"] == "ZMW"
    assert {c["value"] for c in body["categories"]} == {
        "cereals_grains", "vegetables", "fruits", "legumes", "root_crops", "livestock", "poultry", "other",
    }
    assert "kg" in {u["value"] for u in body["units"]}


# --- creating listings -----------------------------------------------------------------


def test_old_style_listing_still_works_with_sensible_defaults(farmer):
    h = create(farmer)
    assert (h["category"], h["unit"], h["currency"], h["status"]) == ("vegetables", "kg", "ZMW", "available")
    assert h["available_quantity"] == 500 and h["images"] == [] and h["minimum_order"] is None
    assert h["created_at"] and h["updated_at"]


def test_full_listing_details(farmer):
    h = create(farmer, crop="Village Chickens", kg=40, unit="head", category="poultry", minimum_order=5,
               description="  Free range.  ", quality="Grade A, live")
    assert (h["category"], h["unit"], h["minimum_order"]) == ("poultry", "head", 5)
    assert (h["description"], h["quality"], h["crop"]) == ("Free range.", "Grade A, live", "village chickens")


@pytest.mark.parametrize(
    "extra",
    [
        {"category": "weapons"},
        {"unit": "tonne"},
        {"minimum_order": 0},
        {"minimum_order": 600},  # more than the 500 kg on offer
        {"description": "x" * 501},
        {"quality": "x" * 121},
    ],
)
def test_invalid_listing_details_are_refused(farmer, extra):
    assert farmer.post("/harvests", json=listing_body(**extra)).status_code == 422


def test_unknown_crop_falls_back_to_other_category(farmer):
    assert create(farmer, crop="dragon fruit")["category"] == "other"


def test_only_farmers_manage_listings(buyer):
    assert buyer.post("/harvests", json=listing_body()).status_code == 403


# --- status is worked out from the numbers ------------------------------------------------

TODAY = date(2026, 6, 1)
LATER = date(2026, 6, 10)


@pytest.mark.parametrize(
    "qty,confirmed,pending,when,expected",
    [
        (100, 0, 0, LATER, "available"),
        (100, 0, 30, LATER, "partially_available"),
        (100, 20, 0, LATER, "partially_available"),
        (100, 20, 80, LATER, "reserved"),
        (100, 0, 100, LATER, "reserved"),
        (100, 100, 0, LATER, "sold"),
        (100, 0, 0, date(2026, 5, 1), "expired"),
        (100, 100, 0, date(2026, 5, 1), "sold"),  # sold stays sold after its date
        (100, 0, 50, date(2026, 5, 1), "expired"),
        (100, 0, 0, TODAY, "available"),  # ready today is not expired
    ],
)
def test_derive_status(qty, confirmed, pending, when, expected):
    assert listings.derive_status(qty, confirmed, pending, when, TODAY) == expected


def test_status_follows_offers_through_the_api(farmer, buyer):
    h = create(farmer, kg=500)
    d = buyer.post("/demands", json=demand_body("tomatoes", 600)).json()
    offer = farmer.post("/offers", json={"harvest_id": h["id"], "demand_id": d["id"], "quantity_kg": 100}).json()
    mine = {x["id"]: x for x in farmer.get("/harvests").json()}[h["id"]]
    assert (mine["status"], mine["available_quantity"]) == ("partially_available", 400)
    big = farmer.post("/offers", json={"harvest_id": h["id"], "demand_id": buyer.post("/demands", json=demand_body("tomatoes", 600)).json()["id"], "quantity_kg": 400})
    assert big.status_code == 201
    assert farmer.get(f"/harvests/{h['id']}").json()["status"] == "reserved"
    accepted = buyer.post(f"/offers/{offer['id']}/respond", json={"accept": True})
    assert accepted.status_code == 200 and accepted.json()["status"] == "accepted"
    farmer.client.post(f"/offers/{big.json()['id']}/cancel", headers=farmer.headers)
    after = farmer.get(f"/harvests/{h['id']}").json()
    assert (after["status"], after["available_quantity"]) == ("partially_available", 400)


# --- editing ----------------------------------------------------------------------------------


def edit(actor, hid, **body):
    return actor.client.put(f"/harvests/{hid}", headers=actor.headers, json=body)


def test_farmer_edits_listing(farmer):
    h = create(farmer)
    r = edit(farmer, h["id"], quantity_kg=800, asking_price_per_kg="20", description="Fresh", quality="Grade A", minimum_order=50)
    assert r.status_code == 200, r.text
    b = r.json()
    assert (b["quantity_kg"], b["description"], b["quality"], b["minimum_order"]) == (800, "Fresh", "Grade A", 50)
    assert b["available_quantity"] == 800 and float(b["asking_price_per_kg"]) == 20
    assert edit(farmer, h["id"], minimum_order=None).json()["minimum_order"] is None  # null clears it


def test_edit_validation(farmer):
    h = create(farmer, kg=100)
    assert edit(farmer, h["id"], minimum_order=500).status_code == 422
    assert edit(farmer, h["id"], quantity_kg=0).status_code == 422
    assert edit(farmer, h["id"], category="nope").status_code == 422
    assert edit(farmer, h["id"], expected_date=(date.today() - datetime.timedelta(days=1)).isoformat()).status_code == 422
    create_min = create(farmer, kg=100, minimum_order=80)
    assert edit(farmer, create_min["id"], quantity_kg=50).status_code == 422  # would drop below the minimum order


def test_cannot_lower_quantity_below_what_is_promised(farmer, buyer):
    h = create(farmer, kg=500)
    d = buyer.post("/demands", json=demand_body("tomatoes", 400)).json()
    farmer.post("/offers", json={"harvest_id": h["id"], "demand_id": d["id"], "quantity_kg": 300})
    r = edit(farmer, h["id"], quantity_kg=200)
    assert r.status_code == 422 and "300" in r.json()["detail"]
    assert edit(farmer, h["id"], quantity_kg=300).status_code == 200
    assert edit(farmer, h["id"], quantity_kg=900).json()["available_quantity"] == 600


def test_product_and_unit_are_locked_once_offers_exist(farmer, buyer):
    h = create(farmer, kg=500)
    assert edit(farmer, h["id"], crop="cabbage").json()["category"] == "vegetables"  # fine before offers
    assert edit(farmer, h["id"], crop="tomatoes").status_code == 200
    d = buyer.post("/demands", json=demand_body("tomatoes", 400)).json()
    farmer.post("/offers", json={"harvest_id": h["id"], "demand_id": d["id"], "quantity_kg": 100})
    assert edit(farmer, h["id"], crop="onions").status_code == 409
    assert edit(farmer, h["id"], unit="bag").status_code == 409
    assert edit(farmer, h["id"], description="still editable").status_code == 200


def test_changing_crop_updates_the_guessed_category(farmer):
    h = create(farmer, crop="tomatoes")
    assert edit(farmer, h["id"], crop="mangoes").json()["category"] == "fruits"
    assert edit(farmer, h["id"], crop="cabbage", category="other").json()["category"] == "other"


def test_nobody_else_can_edit_or_delete_a_listing(farmer, other_farmer, buyer):
    h = create(farmer)
    assert edit(other_farmer, h["id"], description="hacked").status_code == 404
    assert edit(buyer, h["id"], description="hacked").status_code == 403
    assert other_farmer.client.delete(f"/harvests/{h['id']}", headers=other_farmer.headers).status_code == 404
    assert buyer.client.delete(f"/harvests/{h['id']}", headers=buyer.headers).status_code == 403
    assert farmer.get(f"/harvests/{h['id']}").json()["description"] == ""


def test_edit_requires_login(client):
    assert client.put("/harvests/1", json={"quantity_kg": 5}).status_code == 401
    assert client.delete("/harvests/1").status_code == 401


# --- deleting -------------------------------------------------------------------------------------


def test_delete_listing_and_its_photos(farmer, upload_dir):
    h = create(farmer)
    photo(farmer, h["id"])
    assert len(list((upload_dir / "produce").iterdir())) == 1
    r = farmer.client.delete(f"/harvests/{h['id']}", headers=farmer.headers)
    assert r.status_code == 204
    assert farmer.get(f"/harvests/{h['id']}").status_code == 404
    assert list((upload_dir / "produce").iterdir()) == []
    assert farmer.get("/harvests").json() == []


def test_cannot_delete_while_offers_are_live_but_can_after_cancelling(farmer, buyer):
    h = create(farmer)
    d = buyer.post("/demands", json=demand_body("tomatoes", 400)).json()
    offer = farmer.post("/offers", json={"harvest_id": h["id"], "demand_id": d["id"], "quantity_kg": 100}).json()
    assert farmer.client.delete(f"/harvests/{h['id']}", headers=farmer.headers).status_code == 409
    farmer.client.post(f"/offers/{offer['id']}/cancel", headers=farmer.headers)
    assert farmer.client.delete(f"/harvests/{h['id']}", headers=farmer.headers).status_code == 204
    assert buyer.get("/offers").json() == []


# --- units other than kilograms ------------------------------------------------------------------


def test_non_kg_listings_are_marketplace_only(farmer, buyer):
    goats = create(farmer, crop="goats", kg=12, unit="head", category="livestock")
    kg_listing = create(farmer, kg=500)
    d = buyer.post("/demands", json=demand_body("goats", 10)).json()
    r = farmer.post("/offers", json={"harvest_id": goats["id"], "demand_id": d["id"], "quantity_kg": 5})
    assert r.status_code == 409 and "kilogram" in r.json()["detail"]
    st = farmer.get(f"/harvests/{goats['id']}/status").json()
    assert st["market_suggestions"] == [] and st["alternative_suggestions"] == []
    dash = farmer.get("/dashboard").json()
    assert dash["total_expected_kg"] == 500  # 12 goats are not added to kilograms
    assert len(dash["harvests"]) == 2 and kg_listing["id"]


# --- photos ----------------------------------------------------------------------------------------------


def test_add_and_serve_photos(farmer, client, upload_dir):
    h = create(farmer)
    r = photo(farmer, h["id"], png((2000, 1500)))
    assert r.status_code == 201, r.text
    url = r.json()["images"][0]["url"]
    assert url.startswith("/media/produce/") and url.endswith(".jpg")
    img = client.get(url)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert img.headers["x-content-type-options"] == "nosniff"
    assert max(Image.open(io.BytesIO(img.content)).size) == 1024
    assert farmer.get(f"/harvests/{h['id']}").json()["images"][0]["url"] == url


def test_at_most_four_photos(farmer):
    h = create(farmer)
    for _ in range(4):
        assert photo(farmer, h["id"]).status_code == 201
    r = photo(farmer, h["id"])
    assert r.status_code == 422 and "4 photos" in r.json()["detail"]


def test_bad_photos_are_refused(farmer, upload_dir):
    h = create(farmer)
    assert photo(farmer, h["id"], b"not an image").status_code == 422
    assert photo(farmer, h["id"], b"").status_code == 422
    assert photo(farmer, h["id"], b"x" * (2 * 1024 * 1024 + 5)).status_code in (413, 422)
    assert farmer.get(f"/harvests/{h['id']}").json()["images"] == []
    assert not (upload_dir / "produce").exists() or list((upload_dir / "produce").iterdir()) == []


def test_only_the_owner_can_change_photos(farmer, other_farmer, buyer, client):
    h = create(farmer)
    assert photo(other_farmer, h["id"]).status_code == 404
    assert photo(buyer, h["id"]).status_code == 403
    assert client.post(f"/harvests/{h['id']}/images", files={"file": ("a.png", png(), "image/png")}).status_code == 401
    img = photo(farmer, h["id"]).json()["images"][0]
    r = other_farmer.client.delete(f"/harvests/{h['id']}/images/{img['id']}", headers=other_farmer.headers)
    assert r.status_code == 404
    assert len(farmer.get(f"/harvests/{h['id']}").json()["images"]) == 1


def test_remove_photo(farmer, client, upload_dir):
    h = create(farmer)
    img = photo(farmer, h["id"]).json()["images"][0]
    r = farmer.client.delete(f"/harvests/{h['id']}/images/{img['id']}", headers=farmer.headers)
    assert r.status_code == 200 and r.json()["images"] == []
    assert client.get(img["url"]).status_code == 404
    assert farmer.client.delete(f"/harvests/{h['id']}/images/{img['id']}", headers=farmer.headers).status_code == 404


@pytest.mark.parametrize("name", ["../../etc/passwd", "..%2fsecret.jpg", "x.jpg", "A" * 32 + ".jpg", ".env"])
def test_produce_media_route_only_serves_generated_names(client, name):
    assert client.get(f"/media/produce/{name}").status_code == 404


def test_profile_pictures_are_not_served_from_the_produce_route(farmer, client):
    r = farmer.client.post("/profiles/me/picture", headers=farmer.headers, files={"file": ("a.png", png(), "image/png")})
    name = r.json()["picture_url"].split("/")[-1]
    assert client.get(f"/media/produce/{name}").status_code == 404


# --- browsing the marketplace -------------------------------------------------------------------------------


def market(actor, **params):
    return actor.client.get("/marketplace/listings", headers=actor.headers, params=params)


def ids(r):
    return [x["id"] for x in r.json()["results"]]


@pytest.fixture()
def shop(make_actor, buyer):
    """Three farms and five listings."""
    put_loc(buyer, "Lusaka", "Lusaka")
    a = make_actor("a@x.zm", "farmer", "Kafue Farm")
    b = make_actor("b3@x.zm", "farmer", "Kitwe Farm")
    c = make_actor("c@x.zm", "farmer", "Nowhere Farm")
    put_loc(a, "Lusaka", "Kafue")
    put_loc(b, "Copperbelt", "Kitwe")
    L = {}
    L["tom_a"] = create(a, crop="tomatoes", kg=300, price="18", days=10, quality="Grade A")
    L["onion_a"] = create(a, crop="onions", kg=100, price="12", days=3)
    L["tom_b"] = create(b, crop="tomatoes", kg=800, price="15", days=20)
    L["goat_b"] = create(b, crop="goats", kg=10, price="900", days=7, unit="head", category="livestock")
    L["maize_c"] = create(c, crop="green maize", kg=2000, price="6", days=15)
    return L


def test_browse_requires_login_but_any_role_can_browse(client, shop, farmer, buyer):
    assert client.get("/marketplace/listings").status_code == 401
    assert market(farmer).status_code == 200
    assert market(buyer).json()["total"] == 5


def test_default_order_is_newest_first(buyer, shop):
    assert ids(market(buyer)) == sorted([v["id"] for v in shop.values()], reverse=True)


def test_product_search(buyer, shop):
    assert set(ids(market(buyer, q="tomato"))) == {shop["tom_a"]["id"], shop["tom_b"]["id"]}
    assert market(buyer, q="zzz").json()["total"] == 0
    assert market(buyer, q="%").json()["total"] == 0  # wildcards are literal


def test_category_filter(buyer, shop):
    assert set(ids(market(buyer, category="vegetables"))) == {shop["tom_a"]["id"], shop["onion_a"]["id"], shop["tom_b"]["id"]}
    assert ids(market(buyer, category="livestock")) == [shop["goat_b"]["id"]]
    assert market(buyer, category="nope").status_code == 422


def test_price_range(buyer, shop):
    assert set(ids(market(buyer, min_price=12, max_price=15))) == {shop["onion_a"]["id"], shop["tom_b"]["id"]}
    assert market(buyer, min_price=20, max_price=10).status_code == 422
    assert market(buyer, min_price=-1).status_code == 422


def test_quantity_filter_uses_what_is_still_available(buyer, shop, make_actor):
    assert set(ids(market(buyer, min_quantity=500))) == {shop["tom_b"]["id"], shop["maize_c"]["id"]}
    farmer_a = make_actor("a@x.zm", "farmer", "x") if False else None  # noqa: F841
    d = buyer.post("/demands", json=demand_body("tomatoes", 900)).json()
    # Kitwe farm promises 700 of its 800 kg: only 100 is left to find
    kitwe_login = buyer.client.post("/auth/login", data={"username": "b3@x.zm", "password": "correct-horse-1"})
    token = kitwe_login.json()["access_token"]
    r = buyer.client.post("/offers", headers={"Authorization": f"Bearer {token}"},
                          json={"harvest_id": shop["tom_b"]["id"], "demand_id": d["id"], "quantity_kg": 700})
    assert r.status_code == 201, r.text
    assert shop["tom_b"]["id"] not in ids(market(buyer, min_quantity=500))
    card = next(x for x in market(buyer, q="tomato").json()["results"] if x["id"] == shop["tom_b"]["id"])
    assert (card["available_quantity"], card["status"]) == (100, "partially_available")


def test_farm_location_filters(buyer, shop):
    assert set(ids(market(buyer, farm_province="Lusaka"))) == {shop["tom_a"]["id"], shop["onion_a"]["id"]}
    assert set(ids(market(buyer, farm_district="Kitwe"))) == {shop["tom_b"]["id"], shop["goat_b"]["id"]}
    assert market(buyer, farm_province="Atlantis").json()["total"] == 0


def test_sorting(buyer, shop):
    price_low = [x["price"] for x in market(buyer, sort="price_low").json()["results"]]
    assert [float(p) for p in price_low] == sorted(float(p) for p in price_low)
    price_high = [float(x["price"]) for x in market(buyer, sort="price_high").json()["results"]]
    assert price_high == sorted(price_high, reverse=True)
    soon = [x["expected_date"] for x in market(buyer, sort="ready_soon").json()["results"]]
    assert soon == sorted(soon)
    assert market(buyer, sort="sideways").status_code == 422


def test_nearest_sort_and_radius(buyer, shop):
    r = market(buyer, sort="nearest")
    order = [x["seller"]["name"] for x in r.json()["results"]]
    assert order[:2] == ["Kafue Farm", "Kafue Farm"] and order[-1] == "Nowhere Farm"  # unknown location last
    near = market(buyer, radius_km=100)
    assert {x["seller"]["name"] for x in near.json()["results"]} == {"Kafue Farm"}
    assert all(x["distance_km"] % 5 == 0 for x in near.json()["results"])
    assert r.json()["search_area"]["source"] == "saved"


def test_distance_search_needs_a_starting_point(make_actor, shop):
    nobody = make_actor("n@x.zm", "buyer", "No Place", buyer_type="trader")
    assert market(nobody, radius_km=50).status_code == 422
    assert market(nobody, sort="nearest").status_code == 422
    assert market(nobody).status_code == 200  # plain browsing needs no location
    assert market(nobody, radius_km=50, province="Lusaka", district="Lusaka").status_code == 200


def test_unavailable_listings_hidden_unless_asked_for(buyer, shop, monkeypatch):
    import app.routers.marketplace as mp

    class Later(datetime.date):
        @classmethod
        def today(cls):
            return datetime.date.today() + datetime.timedelta(days=5)  # the onions (3 days) are now past

    monkeypatch.setattr(mp, "date", Later)
    assert shop["onion_a"]["id"] not in ids(market(buyer))
    r = market(buyer, availability="all")
    assert shop["onion_a"]["id"] in ids(r)
    assert next(x for x in r.json()["results"] if x["id"] == shop["onion_a"]["id"])["status"] == "expired"
    assert market(buyer, availability="maybe").status_code == 422


def test_paging(buyer, shop):
    first = market(buyer, limit=2).json()
    assert first["total"] == 5 and len(first["results"]) == 2
    seen = ids(market(buyer, limit=2)) + ids(market(buyer, limit=2, offset=2)) + ids(market(buyer, limit=2, offset=4))
    assert len(seen) == 5 and len(set(seen)) == 5
    assert market(buyer, limit=0).status_code == 422 and market(buyer, limit=51).status_code == 422


def test_filters_combine(buyer, shop):
    r = market(buyer, q="tomato", category="vegetables", max_price=16, farm_province="Copperbelt")
    assert ids(r) == [shop["tom_b"]["id"]]


def test_listing_card_has_everything_a_buyer_needs(buyer, shop, farmer):
    photo_owner = farmer  # noqa: F841
    card = next(x for x in market(buyer, q="tomato", farm_district="Kafue").json()["results"])
    assert card["crop"] == "tomatoes" and card["category"] == "vegetables" and card["quality"] == "Grade A"
    assert (card["unit"], card["currency"], card["quantity"], card["available_quantity"]) == ("kg", "ZMW", 300, 300)
    assert card["status"] == "available" and card["seller"]["name"] == "Kafue Farm"
    assert card["seller"]["district"] == "Kafue" and card["seller"]["verification_status"] == "unverified"
    assert card["distance_km"] % 5 == 0 and card["created_at"] and card["updated_at"]


def test_marketplace_shows_photos(buyer, shop, make_actor):
    login = buyer.client.post("/auth/login", data={"username": "a@x.zm", "password": "correct-horse-1"}).json()["access_token"]
    r = buyer.client.post(f"/harvests/{shop['tom_a']['id']}/images", headers={"Authorization": f"Bearer {login}"},
                          files={"file": ("a.png", png(), "image/png")})
    assert r.status_code == 201
    card = next(x for x in market(buyer, q="tomato", farm_district="Kafue").json()["results"])
    assert len(card["images"]) == 1 and card["images"][0]["url"].startswith("/media/produce/")


def test_detail(buyer, shop):
    r = buyer.get(f"/marketplace/listings/{shop['tom_a']['id']}")
    assert r.status_code == 200 and r.json()["seller"]["name"] == "Kafue Farm"
    assert r.json()["distance_km"] is not None  # buyer has a saved location
    assert buyer.get("/marketplace/listings/99999").status_code == 404


def test_marketplace_exposes_no_private_data(make_actor, buyer):
    f = make_actor("secret@x.zm", "farmer", "Secret")
    put_loc(f, "Lusaka", "Chongwe", latitude=-15.3301, longitude=28.6801)
    h = create(f)
    put_loc(buyer, "Lusaka", "Lusaka")
    for r in (market(buyer), buyer.get(f"/marketplace/listings/{h['id']}")):
        text = r.text
        for bad in ("secret@x.zm", "-15.3301", "28.6801", "hashed", "password"):
            assert bad not in text, bad
        assert "latitude" not in text.lower() and "longitude" not in text.lower()

import pytest

from tests.conftest import demand_body, future, harvest_body

LUSAKA = {"province": "Lusaka", "district": "Lusaka"}


def put_loc(actor, province, district, **extra):
    r = actor.client.put("/locations/me", headers=actor.headers, json={"province": province, "district": district, **extra})
    assert r.status_code == 200, r.text


def search(actor, **params):
    return actor.client.get("/farmers/nearby", headers=actor.headers, params=params)


@pytest.fixture()
def buyer(make_actor):
    b = make_actor("b@x.zm", "buyer", "Fresh Mart", buyer_type="retailer")
    put_loc(b, "Lusaka", "Lusaka")
    return b


@pytest.fixture()
def farms(make_actor):
    """Three farmers at different distances from Lusaka, plus one with no location."""
    out = {}
    for key, (prov, dist, crop, kg) in {
        "kafue": ("Lusaka", "Kafue", "tomatoes", 300),
        "chongwe": ("Lusaka", "Chongwe", "cabbage", 200),
        "kitwe": ("Copperbelt", "Kitwe", "tomatoes", 800),
    }.items():
        f = make_actor(f"{key}@x.zm", "farmer", key.title())
        put_loc(f, prov, dist)
        r = f.post("/harvests", json=harvest_body(crop, kg))
        assert r.status_code == 201
        out[key] = f
    nowhere = make_actor("nowhere@x.zm", "farmer", "Nowhere")
    nowhere.post("/harvests", json=harvest_body("tomatoes", 100))
    out["nowhere"] = nowhere
    return out


def names(r):
    return [x["name"] for x in r.json()["results"]]


# --- access -----------------------------------------------------------------------


def test_requires_login(client):
    assert client.get("/farmers/nearby").status_code == 401


def test_only_buyers_can_search(farms):
    assert search(farms["kafue"]).status_code == 403


def test_needs_a_starting_point(make_actor):
    b = make_actor("nb@x.zm", "buyer", "No Place", buyer_type="trader")
    r = search(b)
    assert r.status_code == 422 and "Choose where to search" in r.json()["detail"]


# --- ordering and filtering ---------------------------------------------------------


def test_closest_farms_first_and_unknown_location_last(buyer, farms):
    r = search(buyer)
    assert r.status_code == 200
    assert names(r) == ["Kafue", "Chongwe", "Kitwe", "Nowhere"]
    dists = [x["distance_km"] for x in r.json()["results"]]
    assert dists[-1] is None and dists[:3] == sorted(dists[:3])
    assert all(d % 5 == 0 for d in dists[:3])
    assert r.json()["search_area"] == {"province": "Lusaka", "district": "Lusaka", "source": "saved"}


def test_product_filter_shows_only_farms_with_that_produce(buyer, farms):
    r = search(buyer, crop="tomatoes")
    assert names(r) == ["Kafue", "Kitwe", "Nowhere"]  # Chongwe grows cabbage only
    for farmer in r.json()["results"]:
        assert [p["crop"] for p in farmer["products"]] == ["tomatoes"]


def test_filter_lists_only_the_matching_products(make_actor, buyer):
    f = make_actor("mix@x.zm", "farmer", "Mixed")
    put_loc(f, "Lusaka", "Chilanga")
    f.post("/harvests", json=harvest_body("tomatoes", 100))
    f.post("/harvests", json=harvest_body("onions", 50))
    assert {p["crop"] for p in search(buyer).json()["results"][0]["products"]} == {"tomatoes", "onions"}
    only = search(buyer, crop="onions").json()["results"][0]["products"]
    assert [(p["crop"], p["available_kg"]) for p in only] == [("onions", 50)]


def test_partial_and_case_insensitive_product_match(buyer, farms):
    assert names(search(buyer, crop="TOMATO"))[:1] == ["Kafue"]
    assert search(buyer, crop="zzz").json()["results"] == []


def test_wildcards_in_the_search_are_literal(buyer, farms):
    assert search(buyer, crop="%").json()["results"] == []
    assert search(buyer, crop="_").json()["results"] == []


def test_radius_excludes_far_farms_and_counts_unlocated(buyer, farms):
    r = search(buyer, crop="tomatoes", radius_km=100).json()
    assert [x["name"] for x in r["results"]] == ["Kafue"]
    assert r["unlocated_count"] == 1 and r["radius_km"] == 100 and r["total"] == 1
    wide = search(buyer, crop="tomatoes", radius_km=1000).json()
    assert [x["name"] for x in wide["results"]] == ["Kafue", "Kitwe"]


def test_radius_validation(buyer):
    assert search(buyer, radius_km=1).status_code == 422
    assert search(buyer, radius_km="far").status_code == 422


# --- what counts as available ----------------------------------------------------------


def test_past_harvests_do_not_appear(make_actor, buyer, monkeypatch):
    f = make_actor("old@x.zm", "farmer", "Old")
    put_loc(f, "Lusaka", "Kafue")
    f.post("/harvests", json=harvest_body("tomatoes", 100, days=1))
    assert names(search(buyer)) == ["Old"]
    import datetime

    import app.routers.nearby as nearby

    class Tomorrow(datetime.date):
        @classmethod
        def today(cls):
            return datetime.date.today() + datetime.timedelta(days=3)

    monkeypatch.setattr(nearby, "date", Tomorrow)
    assert search(buyer).json()["results"] == []


def test_fully_promised_harvests_are_hidden_and_partly_promised_show_the_rest(make_actor, buyer):
    f = make_actor("busy@x.zm", "farmer", "Busy")
    put_loc(f, "Lusaka", "Kafue")
    h = f.post("/harvests", json=harvest_body("tomatoes", 500)).json()
    d = buyer.post("/demands", json=demand_body("tomatoes", 400)).json()
    f.post("/offers", json={"harvest_id": h["id"], "demand_id": d["id"], "quantity_kg": 300})
    shown = search(buyer).json()["results"][0]["products"][0]
    assert shown["available_kg"] == 200  # 300 kg is promised in a pending offer
    d2 = buyer.post("/demands", json=demand_body("tomatoes", 400)).json()
    r2 = f.post("/offers", json={"harvest_id": h["id"], "demand_id": d2["id"], "quantity_kg": 100})
    assert r2.status_code == 201, r2.text
    assert search(buyer).json()["results"][0]["products"][0]["available_kg"] == 100
    d3 = buyer.post("/demands", json=demand_body("tomatoes", 400)).json()
    assert f.post("/offers", json={"harvest_id": h["id"], "demand_id": d3["id"], "quantity_kg": 100}).status_code == 201
    assert search(buyer).json()["results"] == []


# --- choosing where to search from ----------------------------------------------------------


def test_search_from_a_chosen_district(buyer, farms):
    near_kitwe = search(buyer, province="Copperbelt", district="Kitwe")
    assert names(near_kitwe)[0] == "Kitwe"
    assert near_kitwe.json()["search_area"]["source"] == "chosen"


def test_search_from_device_position(buyer, farms):
    r = search(buyer, lat=-12.81, lon=28.21)  # in Kitwe
    assert names(r)[0] == "Kitwe"
    assert r.json()["search_area"] == {"province": "Copperbelt", "district": "Kitwe", "source": "device"}


def test_device_position_is_not_stored(buyer, farms):
    search(buyer, lat=-12.81, lon=28.21)
    assert buyer.get("/locations/me").json()["latitude"] is None


@pytest.mark.parametrize(
    "params",
    [
        {"lat": 51.5, "lon": -0.1},
        {"lat": -15.4},
        {"lon": 28.2},
        {"province": "Atlantis", "district": "X"},
        {"province": "Lusaka", "district": "Kitwe"},
        {"province": "Lusaka"},
    ],
)
def test_bad_search_origins_are_refused(buyer, farms, params):
    assert search(buyer, **params).status_code == 422


# --- paging ----------------------------------------------------------------------------------


def test_paging(make_actor, buyer):
    for i in range(5):
        f = make_actor(f"p{i}@x.zm", "farmer", f"Farm {i}")
        put_loc(f, "Lusaka", "Kafue")
        f.post("/harvests", json=harvest_body("tomatoes", 10 + i))
    first = search(buyer, limit=2).json()
    assert first["total"] == 5 and len(first["results"]) == 2
    second = search(buyer, limit=2, offset=2).json()
    last = search(buyer, limit=2, offset=4).json()
    ids = [x["farmer_id"] for x in first["results"] + second["results"] + last["results"]]
    assert len(ids) == 5 and len(set(ids)) == 5
    assert search(buyer, limit=0).status_code == 422 and search(buyer, limit=51).status_code == 422


# --- privacy ----------------------------------------------------------------------------------


def test_response_has_no_private_data(make_actor, buyer):
    f = make_actor("secret@x.zm", "farmer", "Secret")
    put_loc(f, "Lusaka", "Chongwe", latitude=-15.3301, longitude=28.6801)
    f.post("/harvests", json=harvest_body("tomatoes", 100))
    r = search(buyer, crop="tomatoes")
    text = r.text
    for bad in ("latitude", "longitude", "secret@x.zm", "-15.3301", "28.6801", "email", "phone", "password"):
        assert bad not in text.lower() if bad.isalpha() else bad not in text, bad
    assert r.json()["results"][0]["distance_km"] % 5 == 0


def test_nearby_gps_farms_look_the_same_to_a_searcher(make_actor, buyer):
    a = make_actor("a@x.zm", "farmer", "A")
    b = make_actor("b2@x.zm", "farmer", "B")
    put_loc(a, "Lusaka", "Chongwe", latitude=-15.3301, longitude=28.6801)
    put_loc(b, "Lusaka", "Chongwe", latitude=-15.3399, longitude=28.6899)
    for f in (a, b):
        f.post("/harvests", json=harvest_body("tomatoes", 100))
    d = {x["name"]: x["distance_km"] for x in search(buyer).json()["results"]}
    assert d["A"] == d["B"]

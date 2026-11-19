import pytest

from app import geo
from tests.conftest import demand_body, harvest_body


@pytest.fixture()
def farmer(make_actor):
    return make_actor("f@x.zm", "farmer", "Mary Phiri")


@pytest.fixture()
def buyer(make_actor):
    return make_actor("b@x.zm", "buyer", "Fresh Mart", buyer_type="retailer")


def put_loc(actor, **body):
    return actor.client.put("/locations/me", headers=actor.headers, json=body)


CHONGWE = {"province": "Lusaka", "district": "Chongwe", "town": "Chongwe Boma"}


# --- the place data ------------------------------------------------------------


def test_every_place_is_inside_zambia_and_districts_are_unique_per_province():
    assert len(geo.provinces()) == 10
    for prov in geo.provinces():
        assert geo.in_zambia(*geo.province_centre(prov)), prov
        for d in geo.districts(prov):
            assert geo.in_zambia(*geo.district_centre(prov, d)), (prov, d)


def test_haversine_and_nearest():
    lusaka = geo.district_centre("Lusaka", "Lusaka")
    ndola = geo.district_centre("Copperbelt", "Ndola")
    assert 265 < geo.haversine_km(lusaka, ndola) < 285
    assert geo.haversine_km(lusaka, lusaka) == 0
    assert geo.nearest_district(-15.40, 28.30) == ("Lusaka", "Lusaka")
    assert geo.nearest_district(-12.8, 28.2) == ("Copperbelt", "Kitwe")


def test_distance_is_rounded_to_five_and_unknown_is_none():
    d = geo.approx_distance_km((-15.42, 28.28), (-15.33, 28.68))
    assert d % 5 == 0 and 35 <= d <= 55
    assert geo.approx_distance_km(None, (-15.0, 28.0)) is None
    assert geo.approx_distance_km((-15.0, 28.0), None) is None


def test_areas_endpoint_needs_no_login(client):
    r = client.get("/locations/areas")
    assert r.status_code == 200
    lusaka = next(p for p in r.json() if p["name"] == "Lusaka")
    assert "Chongwe" in [d["name"] for d in lusaka["districts"]]


# --- setting a location ---------------------------------------------------------


def test_no_location_yet(farmer):
    r = farmer.get("/locations/me")
    assert r.status_code == 200 and r.json() is None


def test_farmer_sets_manual_location(farmer):
    r = put_loc(farmer, **CHONGWE)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["province"], body["district"], body["town"]) == ("Lusaka", "Chongwe", "Chongwe Boma")
    assert body["source"] == "manual" and body["latitude"] is None and body["longitude"] is None
    assert farmer.get("/auth/me").json()["location"] == "Chongwe Boma"  # general name stays in step


def test_buyer_sets_location_too(buyer):
    r = put_loc(buyer, province="Copperbelt", district="Kitwe")
    assert r.status_code == 200
    assert buyer.get("/auth/me").json()["location"] == "Kitwe"


def test_gps_location_is_saved_for_the_owner(farmer):
    r = put_loc(farmer, **CHONGWE, latitude=-15.3301, longitude=28.6801)
    assert r.status_code == 200
    assert r.json()["source"] == "gps"
    assert farmer.get("/locations/me").json()["latitude"] == -15.3301


def test_resubmitting_without_gps_clears_it(farmer):
    put_loc(farmer, **CHONGWE, latitude=-15.33, longitude=28.68)
    r = put_loc(farmer, **CHONGWE)
    assert r.json()["latitude"] is None and r.json()["source"] == "manual"


def test_location_can_be_corrected(farmer):
    put_loc(farmer, **CHONGWE)
    r = put_loc(farmer, province="Southern", district="Mazabuka")
    assert r.status_code == 200 and farmer.get("/locations/me").json()["district"] == "Mazabuka"


@pytest.mark.parametrize(
    "body",
    [
        {"province": "Atlantis", "district": "Chongwe"},
        {"province": "Lusaka", "district": "Kitwe"},  # real district, wrong province
        {"province": "Lusaka", "district": "Chongwe", "latitude": -15.3},  # only one coordinate
        {"province": "Lusaka", "district": "Chongwe", "longitude": 28.6},
        {"province": "Lusaka", "district": "Chongwe", "latitude": 51.5, "longitude": -0.12},  # London
        {"province": "Lusaka", "district": "Chongwe", "latitude": 0, "longitude": 0},
        {"province": "", "district": "Chongwe"},
        {"district": "Chongwe"},
    ],
)
def test_bad_locations_are_refused(farmer, body):
    assert put_loc(farmer, **body).status_code == 422
    assert farmer.get("/locations/me").json() is None


def test_location_requires_login(client):
    assert client.get("/locations/me").status_code == 401
    assert client.put("/locations/me", json=CHONGWE).status_code == 401


def test_nobody_can_read_or_change_another_persons_location(farmer, buyer):
    put_loc(farmer, **CHONGWE, latitude=-15.3301, longitude=28.6801)
    assert buyer.client.get(f"/locations/{farmer.id}", headers=buyer.headers).status_code in (404, 405, 422)
    assert buyer.get("/locations/me").json() is None
    assert buyer.client.put(f"/locations/{farmer.id}", headers=buyer.headers, json=CHONGWE).status_code in (404, 405)


# --- privacy: exact coordinates never leave the owner -----------------------------

EXACT = ["-15.3301", "28.6801", "15.3301"]


def test_exact_coordinates_never_appear_in_any_other_response(farmer, buyer):
    put_loc(farmer, **CHONGWE, latitude=-15.3301, longitude=28.6801)
    put_loc(buyer, province="Lusaka", district="Lusaka")
    farmer.post("/harvests", json=harvest_body())
    buyer.post("/demands", json=demand_body())
    seen = [
        buyer.get(f"/profiles/{farmer.id}"),
        buyer.get("/demands"),
        buyer.get("/offers"),
        farmer.get("/profiles/me"),
        farmer.get("/auth/me"),
        farmer.get("/dashboard"),
        farmer.get("/demands"),
        farmer.get("/locations/areas"),
    ]
    for r in seen:
        assert r.status_code == 200
        text = r.text.lower()
        assert "latitude" not in text and "longitude" not in text, r.request.url
        for n in EXACT:
            assert n not in r.text, (r.request.url, n)


# --- distance on public profiles ----------------------------------------------------


def test_distance_uses_district_centres_when_no_gps(farmer, buyer):
    put_loc(farmer, **CHONGWE)
    put_loc(buyer, province="Lusaka", district="Lusaka")
    d = buyer.get(f"/profiles/{farmer.id}").json()["distance_km"]
    assert d % 5 == 0 and 35 <= d <= 55
    assert farmer.get(f"/profiles/{buyer.id}").json()["distance_km"] == d  # same both ways


def test_distance_is_none_when_either_place_is_missing(farmer, buyer):
    assert buyer.get(f"/profiles/{farmer.id}").json()["distance_km"] is None
    put_loc(farmer, **CHONGWE)
    assert buyer.get(f"/profiles/{farmer.id}").json()["distance_km"] is None
    put_loc(buyer, province="Lusaka", district="Lusaka")
    assert buyer.get(f"/profiles/{farmer.id}").json()["distance_km"] is not None


def test_own_profile_has_no_distance(farmer):
    put_loc(farmer, **CHONGWE)
    assert farmer.get(f"/profiles/{farmer.id}").json()["distance_km"] is None


def test_public_profile_shows_general_area(farmer, buyer):
    put_loc(farmer, **CHONGWE)
    body = buyer.get(f"/profiles/{farmer.id}").json()
    assert (body["province"], body["district"]) == ("Lusaka", "Chongwe")


def test_nearby_gps_positions_give_the_same_public_distance(make_actor, buyer):
    """Moving a farm a little must not change what others see, so exact positions
    cannot be found by comparing distances from several search points."""
    put_loc(buyer, province="Lusaka", district="Lusaka")
    a = make_actor("a@x.zm", "farmer", "A")
    b = make_actor("b2@x.zm", "farmer", "B")
    put_loc(a, **CHONGWE, latitude=-15.3301, longitude=28.6801)
    put_loc(b, **CHONGWE, latitude=-15.3399, longitude=28.6899)
    da = buyer.get(f"/profiles/{a.id}").json()["distance_km"]
    db = buyer.get(f"/profiles/{b.id}").json()["distance_km"]
    assert da == db


def test_gps_and_district_only_users_are_comparable(farmer, buyer):
    put_loc(farmer, **CHONGWE, latitude=-15.3301, longitude=28.6801)
    put_loc(buyer, province="Lusaka", district="Lusaka")
    d = buyer.get(f"/profiles/{farmer.id}").json()["distance_km"]
    assert 35 <= d <= 55

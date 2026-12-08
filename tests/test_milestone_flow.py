"""The first milestone, end to end, using the 500 kg tomato example."""

from .conftest import demand_body, harvest_body


def setup_market(make_actor):
    farmer = make_actor("zeezo@example.com", "farmer", "Test Farmer", location="Chongwe")
    trader_a = make_actor("a@example.com", "buyer", "Market trader A", buyer_type="trader")
    restaurant = make_actor("b@example.com", "buyer", "Restaurant B", buyer_type="restaurant")
    trader_c = make_actor("c@example.com", "buyer", "Market trader C", buyer_type="trader")
    processor = make_actor("p@example.com", "buyer", "Tomato processor", buyer_type="processor")
    return farmer, trader_a, restaurant, trader_c, processor


def test_full_milestone_flow(client, make_actor):
    farmer, trader_a, restaurant, trader_c, processor = setup_market(make_actor)

    # 1-2. Farmer records an expected harvest of 500 kg of tomatoes.
    r = farmer.post("/harvests", harvest_body(kg=500))
    assert r.status_code == 201
    harvest_id = r.json()["id"]

    # 3. Two or more buyers register their demand (100 + 50 + 100 = 250 kg).
    d_a = trader_a.post("/demands", demand_body(kg=100, price="16.00")).json()["id"]
    d_b = restaurant.post("/demands", demand_body(kg=50, price="18.00")).json()["id"]
    d_c = trader_c.post("/demands", demand_body(kg=100, price="15.00")).json()["id"]

    # 4-5. FarmLink matches and calculates the surplus.
    s = farmer.get(f"/harvests/{harvest_id}/status").json()["status"]
    assert s["expected_kg"] == 500
    assert s["matched_market_kg"] == 250
    assert s["surplus_kg"] == 250
    assert s["surplus_warning"] is True
    assert s["confirmed_kg"] == 0

    # 6. Farmer sends offers. A pending offer is NOT a confirmed sale.
    o_a = farmer.post("/offers", {"harvest_id": harvest_id, "demand_id": d_a, "quantity_kg": 100})
    assert o_a.status_code == 201, o_a.text
    s = farmer.get(f"/harvests/{harvest_id}/status").json()["status"]
    assert s["offered_kg"] == 100
    assert s["confirmed_kg"] == 0
    assert s["available_kg"] == 400

    # 7-8. Buyer accepts; confirmed quantity and surplus update.
    r = trader_a.post(f"/offers/{o_a.json()['id']}/respond", {"accept": True})
    assert r.status_code == 200
    assert r.json()["status"] == "accepted"
    s = farmer.get(f"/harvests/{harvest_id}/status").json()["status"]
    assert s["confirmed_kg"] == 100
    assert s["offered_kg"] == 0
    assert s["available_kg"] == 400
    assert s["matched_market_kg"] == 150  # restaurant 50 + trader C 100
    assert s["surplus_kg"] == 250

    # Offer to the restaurant, which rejects: nothing changes.
    o_b = farmer.post("/offers", {"harvest_id": harvest_id, "demand_id": d_b, "quantity_kg": 50}).json()
    assert restaurant.post(f"/offers/{o_b['id']}/respond", {"accept": False}).json()["status"] == "rejected"
    s = farmer.get(f"/harvests/{harvest_id}/status").json()["status"]
    assert s["confirmed_kg"] == 100 and s["offered_kg"] == 0

    # The surplus is suggested to the processor once it lists demand.
    d_p = processor.post("/demands", demand_body(kg=150, price="9.00")).json()["id"]
    body = farmer.get(f"/harvests/{harvest_id}/status").json()
    assert [(x["buyer_name"], x["quantity_kg"]) for x in body["alternative_suggestions"]] == [
        ("Tomato processor", 150)
    ]

    # Processor confirms 150 kg: matches the project document's example.
    o_p = farmer.post("/offers", {"harvest_id": harvest_id, "demand_id": d_p, "quantity_kg": 150}).json()
    processor.post(f"/offers/{o_p['id']}/respond", {"accept": True})

    # 9. Dashboard shows the latest state.
    dash = farmer.get("/dashboard").json()
    assert dash["total_expected_kg"] == 500
    assert dash["total_confirmed_kg"] == 250  # 100 trader + 150 processor
    assert dash["confirmed_to_alternatives_kg"] == 150  # only the processor counts as redirected
    assert dash["total_offered_kg"] == 0
    s = dash["harvests"][0]["status"]
    assert s["needs_attention_kg"] == 250

    # 10. Data survives "logging out": log in again and read it back.
    r = client.post("/auth/login", data={"username": "zeezo@example.com", "password": "correct-horse-1"})
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/dashboard", headers=headers).json()["total_confirmed_kg"] == 250


# --- the cases the project advice said must be tested -------------------------


def test_demand_exceeds_supply(make_actor):
    farmer, trader_a, restaurant, *_ = setup_market(make_actor)
    h = farmer.post("/harvests", harvest_body(kg=100)).json()["id"]
    trader_a.post("/demands", demand_body(kg=300, price="16.00"))
    s = farmer.get(f"/harvests/{h}/status").json()["status"]
    assert s["matched_market_kg"] == 100
    assert s["surplus_kg"] == 0
    assert s["surplus_warning"] is False


def test_multiple_buyers_cannot_exceed_one_harvest(make_actor):
    farmer, trader_a, restaurant, *_ = setup_market(make_actor)
    h = farmer.post("/harvests", harvest_body(kg=100)).json()["id"]
    d1 = trader_a.post("/demands", demand_body(kg=80)).json()["id"]
    d2 = restaurant.post("/demands", demand_body(kg=80)).json()["id"]
    assert farmer.post("/offers", {"harvest_id": h, "demand_id": d1, "quantity_kg": 80}).status_code == 201
    r = farmer.post("/offers", {"harvest_id": h, "demand_id": d2, "quantity_kg": 80})
    assert r.status_code == 400
    assert "20 kg" in r.json()["detail"]


def test_buyer_accepts_only_part_of_an_offer(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    h = farmer.post("/harvests", harvest_body(kg=500)).json()["id"]
    d = trader_a.post("/demands", demand_body(kg=100)).json()["id"]
    o = farmer.post("/offers", {"harvest_id": h, "demand_id": d, "quantity_kg": 100}).json()
    r = trader_a.post(f"/offers/{o['id']}/respond", {"accept": True, "quantity_kg": 60})
    assert r.json()["status"] == "partially_accepted"
    assert r.json()["quantity_confirmed_kg"] == 60
    s = farmer.get(f"/harvests/{h}/status").json()["status"]
    assert s["confirmed_kg"] == 60
    assert s["available_kg"] == 440  # the other 40 kg is free again
    # The buyer cannot accept more than was offered.
    o2 = farmer.post("/offers", {"harvest_id": h, "demand_id": d, "quantity_kg": 40}).json()
    r = trader_a.post(f"/offers/{o2['id']}/respond", {"accept": True, "quantity_kg": 90})
    assert r.status_code == 400


def test_cancelling_a_confirmed_order_releases_the_quantity(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    h = farmer.post("/harvests", harvest_body(kg=500)).json()["id"]
    d = trader_a.post("/demands", demand_body(kg=100)).json()["id"]
    o = farmer.post("/offers", {"harvest_id": h, "demand_id": d, "quantity_kg": 100}).json()
    trader_a.post(f"/offers/{o['id']}/respond", {"accept": True})
    assert farmer.get(f"/harvests/{h}/status").json()["status"]["confirmed_kg"] == 100
    r = farmer.post(f"/offers/{o['id']}/cancel")
    assert r.json()["status"] == "cancelled"
    s = farmer.get(f"/harvests/{h}/status").json()["status"]
    assert s["confirmed_kg"] == 0
    assert s["available_kg"] == 500
    # The buyer's demand is open again.
    assert trader_a.get("/demands/mine").json()[0]["remaining_kg"] == 100
    # A cancelled offer cannot be cancelled twice.
    assert farmer.post(f"/offers/{o['id']}/cancel").status_code == 409


def test_buyer_cannot_confirm_more_than_demand_left(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    farmer2 = make_actor("f2@example.com", "farmer", "Second Farmer")
    h1 = farmer.post("/harvests", harvest_body(kg=100)).json()["id"]
    h2 = farmer2.post("/harvests", harvest_body(kg=100)).json()["id"]
    d = trader_a.post("/demands", demand_body(kg=100)).json()["id"]
    o1 = farmer.post("/offers", {"harvest_id": h1, "demand_id": d, "quantity_kg": 100}).json()
    o2 = farmer2.post("/offers", {"harvest_id": h2, "demand_id": d, "quantity_kg": 100}).json()
    assert trader_a.post(f"/offers/{o1['id']}/respond", {"accept": True}).status_code == 200
    r = trader_a.post(f"/offers/{o2['id']}/respond", {"accept": True})
    assert r.status_code == 400 and "0 kg" in r.json()["detail"]


# --- access control and validation -------------------------------------------


def test_requires_login(client):
    assert client.get("/dashboard").status_code == 401
    assert client.get("/demands").status_code == 401


def test_roles_are_enforced(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    assert trader_a.post("/harvests", harvest_body()).status_code == 403
    assert farmer.post("/demands", demand_body()).status_code == 403


def test_users_cannot_see_each_others_harvests_or_offers(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    other = make_actor("other@example.com", "farmer", "Other Farmer")
    h = farmer.post("/harvests", harvest_body()).json()["id"]
    assert other.get(f"/harvests/{h}/status").status_code == 404
    d = trader_a.post("/demands", demand_body()).json()["id"]
    assert other.post("/offers", {"harvest_id": h, "demand_id": d, "quantity_kg": 10}).status_code == 404
    o = farmer.post("/offers", {"harvest_id": h, "demand_id": d, "quantity_kg": 10}).json()
    assert other.post(f"/offers/{o['id']}/cancel").status_code == 404
    # A different buyer cannot answer someone else's offer.
    stranger = make_actor("s@example.com", "buyer", "Stranger", buyer_type="trader")
    assert stranger.post(f"/offers/{o['id']}/respond", {"accept": True}).status_code == 404


def test_offer_for_wrong_crop_rejected(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    h = farmer.post("/harvests", harvest_body(crop="tomatoes")).json()["id"]
    d = trader_a.post("/demands", demand_body(crop="cabbage")).json()["id"]
    assert farmer.post("/offers", {"harvest_id": h, "demand_id": d, "quantity_kg": 10}).status_code == 400


def test_crop_names_are_normalised(make_actor):
    farmer, trader_a, *_ = setup_market(make_actor)
    h = farmer.post("/harvests", harvest_body(crop="  Tomatoes ")).json()["id"]
    trader_a.post("/demands", demand_body(crop="TOMATOES", kg=40))
    assert farmer.get(f"/harvests/{h}/status").json()["status"]["matched_market_kg"] == 40


def test_registration_rules(client):
    base = {"accept_terms": True, "email": "x@example.com", "password": "longenough1", "name": "X", "location": "Kafue"}
    assert client.post("/auth/register", json={**base, "role": "buyer"}).status_code == 422  # no buyer type
    assert client.post("/auth/register", json={**base, "role": "farmer", "buyer_type": "trader"}).status_code == 422
    assert client.post("/auth/register", json={**base, "role": "farmer", "password": "short"}).status_code == 422
    assert client.post("/auth/register", json={**base, "role": "farmer"}).status_code == 201
    assert client.post("/auth/register", json={**base, "role": "farmer"}).status_code == 409  # duplicate
    assert client.post("/auth/login", data={"username": "x@example.com", "password": "wrong-password"}).status_code == 401


def test_past_dates_and_bad_quantities_rejected(make_actor):
    farmer, *_ = setup_market(make_actor)
    assert farmer.post("/harvests", harvest_body(days=-1)).status_code == 422
    assert farmer.post("/harvests", harvest_body(kg=0)).status_code == 422
    assert farmer.post("/harvests", harvest_body(kg=-5)).status_code == 422

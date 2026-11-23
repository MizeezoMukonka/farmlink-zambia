import pytest

from tests.conftest import demand_body, harvest_body
from tests.test_marketplace import create, edit, photo, put_loc  # noqa: F401  (shared helpers and fixtures)
from tests.test_marketplace import buyer, farmer, other_farmer, upload_dir  # noqa: F401


@pytest.fixture()
def other_buyer(make_actor):
    return make_actor("b2@x.zm", "buyer", "Green Grocer", buyer_type="trader")


def ask(actor, listing_id, quantity=50, message="", **kw):
    return actor.post("/enquiries", json={"listing_id": listing_id, "quantity": quantity, "message": message, **kw})


def answer(actor, eid, action="accept", note=""):
    return actor.post(f"/enquiries/{eid}/respond", json={"action": action, "note": note})


@pytest.fixture()
def listing(farmer):
    return create(farmer, kg=500, price="20", minimum_order=10)


# --- sending ------------------------------------------------------------------------------


def test_buyer_sends_an_enquiry(buyer, farmer, listing):
    r = ask(buyer, listing["id"], 50, "  Can you deliver to Lusaka?  ")
    assert r.status_code == 201, r.text
    e = r.json()
    assert (e["status"], e["quantity"], e["unit"], e["message"]) == ("pending", 50, "kg", "Can you deliver to Lusaka?")
    assert float(e["estimated_total"]) == 1000 and e["currency"] == "ZMW"
    assert e["buyer"]["name"] == "Fresh Mart" and e["seller"]["name"] == "Mary Phiri"
    assert e["listing"]["crop"] == "tomatoes" and e["responded_at"] is None


def test_it_works_for_every_unit(buyer, farmer):
    goats = create(farmer, crop="goats", kg=12, unit="head", category="livestock", price="900")
    e = ask(buyer, goats["id"], 3).json()
    assert (e["unit"], float(e["estimated_total"])) == ("head", 2700)
    bags = create(farmer, crop="groundnuts", kg=40, unit="bag", price="300")
    assert ask(buyer, bags["id"], 40).status_code == 201


@pytest.mark.parametrize("qty", [0, -5, 1_000_001])
def test_quantity_must_be_sensible(buyer, listing, qty):
    assert ask(buyer, listing["id"], qty).status_code == 422


def test_message_is_limited(buyer, listing):
    assert ask(buyer, listing["id"], 20, "x" * 501).status_code == 422
    assert ask(buyer, listing["id"], 20, "x" * 500).status_code == 201


def test_quantity_limits_follow_the_listing(buyer, other_buyer, listing):
    r = ask(buyer, listing["id"], 501)
    assert r.status_code == 400 and "500" in r.json()["detail"]
    r = ask(buyer, listing["id"], 5)  # minimum order is 10
    assert r.status_code == 400 and "10" in r.json()["detail"]
    assert ask(buyer, listing["id"], 10).status_code == 201


def test_only_buyers_can_send(farmer, other_farmer, listing, client):
    assert ask(farmer, listing["id"]).status_code == 403
    assert ask(other_farmer, listing["id"]).status_code == 403
    assert client.post("/enquiries", json={"listing_id": listing["id"], "quantity": 5}).status_code == 401


def test_unknown_listing(buyer):
    assert ask(buyer, 9999).status_code == 404


def test_one_waiting_enquiry_per_listing(buyer, listing):
    first = ask(buyer, listing["id"], 20).json()
    r = ask(buyer, listing["id"], 30)
    assert r.status_code == 409
    buyer.post(f"/enquiries/{first['id']}/cancel")
    assert ask(buyer, listing["id"], 30).status_code == 201


def test_a_buyer_cannot_flood_farmers(buyer, farmer, monkeypatch):
    import app.enquiries as eq

    monkeypatch.setattr(eq, "MAX_OPEN_PER_BUYER", 3)
    for _ in range(3):
        assert ask(buyer, create(farmer)["id"], 10).status_code == 201
    r = ask(buyer, create(farmer)["id"], 10)
    assert r.status_code == 409 and "3 enquiries" in r.json()["detail"]


def test_closed_listings_take_no_enquiries(buyer, other_buyer, farmer, monkeypatch):
    sold = create(farmer, kg=100)
    e = ask(buyer, sold["id"], 100).json()
    answer(farmer, e["id"])
    r = ask(other_buyer, sold["id"], 1)
    assert r.status_code == 409 and "sold" in r.json()["detail"]

    reserved = create(farmer, kg=100)
    ask(buyer, reserved["id"], 100)
    r = ask(other_buyer, reserved["id"], 1)
    assert r.status_code == 409 and "reserved" in r.json()["detail"]

    import datetime

    import app.enquiries as eq

    class Later(datetime.date):
        @classmethod
        def today(cls):
            return datetime.date.today() + datetime.timedelta(days=30)

    old = create(farmer, kg=100)
    monkeypatch.setattr(eq, "date", Later)
    r = ask(other_buyer, old["id"], 1)
    assert r.status_code == 409 and "ready date" in r.json()["detail"]


# --- quantity is held ------------------------------------------------------------------------------


def test_enquiries_hold_quantity_for_everyone_else(buyer, other_buyer, farmer, listing):
    e = ask(buyer, listing["id"], 300).json()
    mine = farmer.get(f"/harvests/{listing['id']}").json()
    assert (mine["available_quantity"], mine["status"]) == (200, "partially_available")
    assert ask(other_buyer, listing["id"], 250).status_code == 400  # only 200 left
    assert ask(other_buyer, listing["id"], 200).status_code == 201
    assert farmer.get(f"/harvests/{listing['id']}").json()["status"] == "reserved"
    card = other_buyer.get(f"/marketplace/listings/{listing['id']}").json()
    assert (card["available_quantity"], card["status"]) == (0, "reserved")
    # declining frees the quantity again
    answer(farmer, e["id"], "reject")
    assert farmer.get(f"/harvests/{listing['id']}").json()["available_quantity"] == 300


def test_accepted_and_completed_stay_held_but_cancelled_frees(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 100).json()
    answer(farmer, e["id"])
    assert farmer.get(f"/harvests/{listing['id']}").json()["available_quantity"] == 400
    farmer.post(f"/enquiries/{e['id']}/complete")
    assert farmer.get(f"/harvests/{listing['id']}").json()["available_quantity"] == 400
    e2 = ask(buyer, listing["id"], 100).json()
    answer(farmer, e2["id"])
    buyer.post(f"/enquiries/{e2['id']}/cancel")
    assert farmer.get(f"/harvests/{listing['id']}").json()["available_quantity"] == 400


def test_kg_enquiries_and_offers_share_the_same_stock(buyer, farmer, make_actor):
    """A kg listing cannot be sold twice, once by offer and once by enquiry."""
    listing = create(farmer, kg=500)
    ask(buyer, listing["id"], 400)
    d = make_actor("b3@x.zm", "buyer", "Third", buyer_type="trader").post("/demands", json=demand_body("tomatoes", 500)).json()
    r = farmer.post("/offers", json={"harvest_id": listing["id"], "demand_id": d["id"], "quantity_kg": 200})
    assert r.status_code == 400 and "100" in r.json()["detail"]
    status = farmer.get(f"/harvests/{listing['id']}/status").json()["status"]
    assert (status["offered_kg"], status["confirmed_kg"]) == (400, 0)  # a waiting enquiry counts as waiting


def test_edit_and_delete_rules_include_enquiries(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 300).json()
    r = edit(farmer, listing["id"], quantity_kg=200)
    assert r.status_code == 422 and "300" in r.json()["detail"]
    assert edit(farmer, listing["id"], unit="bag").status_code == 409
    assert farmer.client.delete(f"/harvests/{listing['id']}", headers=farmer.headers).status_code == 409
    answer(farmer, e["id"], "reject")
    assert edit(farmer, listing["id"], unit="bag").status_code == 200


def test_deleting_a_listing_removes_its_closed_enquiries(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 30).json()
    answer(farmer, e["id"], "reject")
    assert farmer.client.delete(f"/harvests/{listing['id']}", headers=farmer.headers).status_code == 204
    assert buyer.get("/enquiries").json() == []
    assert buyer.get(f"/enquiries/{e['id']}").status_code == 404


# --- the farmer answers --------------------------------------------------------------------------------


def test_farmer_accepts_with_a_note(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 50).json()
    r = answer(farmer, e["id"], "accept", "  Come on Friday.  ")
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["status"], body["response"]) == ("accepted", "Come on Friday.") and body["responded_at"]
    assert buyer.get(f"/enquiries/{e['id']}").json()["response"] == "Come on Friday."


def test_farmer_declines(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 50).json()
    assert answer(farmer, e["id"], "reject", "Sold elsewhere").json()["status"] == "rejected"


def test_an_enquiry_is_answered_only_once(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 50).json()
    assert answer(farmer, e["id"]).status_code == 200
    assert answer(farmer, e["id"], "reject").status_code == 409
    assert answer(farmer, e["id"]).status_code == 409


def test_bad_answers(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 50).json()
    assert farmer.post(f"/enquiries/{e['id']}/respond", json={"action": "maybe"}).status_code == 422
    assert farmer.post(f"/enquiries/{e['id']}/respond", json={"action": "accept", "note": "x" * 301}).status_code == 422
    assert farmer.get(f"/enquiries/{e['id']}").json()["status"] == "pending"


def test_only_the_listing_owner_can_answer(buyer, other_farmer, other_buyer, listing, farmer):
    e = ask(buyer, listing["id"], 50).json()
    assert answer(other_farmer, e["id"]).status_code == 404
    assert answer(buyer, e["id"]).status_code == 403  # a buyer cannot answer their own enquiry
    assert answer(other_buyer, e["id"]).status_code == 403
    assert other_farmer.post(f"/enquiries/{e['id']}/complete").status_code == 404
    assert farmer.get(f"/enquiries/{e['id']}").json()["status"] == "pending"


# --- cancelling and completing ---------------------------------------------------------------------------


def test_buyer_cancels_waiting_or_accepted(buyer, farmer, listing):
    e1 = ask(buyer, listing["id"], 20).json()
    assert buyer.post(f"/enquiries/{e1['id']}/cancel").json()["status"] == "cancelled"
    assert buyer.post(f"/enquiries/{e1['id']}/cancel").status_code == 409
    e2 = ask(buyer, listing["id"], 20).json()
    answer(farmer, e2["id"])
    assert buyer.post(f"/enquiries/{e2['id']}/cancel").json()["status"] == "cancelled"


def test_buyer_cannot_cancel_after_completion_or_decline(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 20).json()
    answer(farmer, e["id"], "reject")
    assert buyer.post(f"/enquiries/{e['id']}/cancel").status_code == 409
    e = ask(buyer, listing["id"], 20).json()
    answer(farmer, e["id"])
    farmer.post(f"/enquiries/{e['id']}/complete")
    assert buyer.post(f"/enquiries/{e['id']}/cancel").status_code == 409


def test_farmer_can_cancel_only_an_accepted_enquiry(buyer, farmer, listing):
    e = ask(buyer, listing["id"], 20).json()
    assert farmer.post(f"/enquiries/{e['id']}/cancel").status_code == 409  # decline it instead
    answer(farmer, e["id"])
    r = farmer.post(f"/enquiries/{e['id']}/cancel")
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert buyer.get("/enquiries/count").json()["count"] == 1  # the buyer is told


def test_complete_needs_an_accepted_enquiry(buyer, farmer, listing, other_farmer):
    e = ask(buyer, listing["id"], 20).json()
    assert farmer.post(f"/enquiries/{e['id']}/complete").status_code == 409
    answer(farmer, e["id"])
    assert buyer.post(f"/enquiries/{e['id']}/complete").status_code == 403
    assert farmer.post(f"/enquiries/{e['id']}/complete").json()["status"] == "completed"
    assert farmer.post(f"/enquiries/{e['id']}/complete").status_code == 409


def test_unrelated_people_cannot_cancel(buyer, other_buyer, other_farmer, listing):
    e = ask(buyer, listing["id"], 20).json()
    assert other_buyer.post(f"/enquiries/{e['id']}/cancel").status_code == 404
    assert other_farmer.post(f"/enquiries/{e['id']}/cancel").status_code == 404


# --- who can see what -------------------------------------------------------------------------------------


def test_lists_are_private_to_each_side(buyer, other_buyer, farmer, other_farmer, listing):
    mine = ask(buyer, listing["id"], 20).json()
    theirs = ask(other_buyer, listing["id"], 20).json()
    assert [e["id"] for e in buyer.get("/enquiries").json()] == [mine["id"]]
    assert [e["id"] for e in other_buyer.get("/enquiries").json()] == [theirs["id"]]
    assert {e["id"] for e in farmer.get("/enquiries").json()} == {mine["id"], theirs["id"]}
    assert other_farmer.get("/enquiries").json() == []
    for who in (other_farmer, other_buyer):
        assert who.get(f"/enquiries/{mine['id']}").status_code == 404
    assert buyer.get(f"/enquiries/{theirs['id']}").status_code == 404


def test_filters_and_paging(buyer, farmer):
    ids = []
    for _ in range(3):
        ids.append(ask(buyer, create(farmer)["id"], 10).json()["id"])
    answer(farmer, ids[0], "reject")
    assert [e["id"] for e in farmer.get("/enquiries", params={"status": "pending"}).json()] == [ids[2], ids[1]]
    assert [e["id"] for e in farmer.get("/enquiries", params={"status": "rejected"}).json()] == [ids[0]]
    assert len(farmer.get("/enquiries", params={"limit": 2}).json()) == 2
    assert len(farmer.get("/enquiries", params={"limit": 2, "offset": 2}).json()) == 1
    assert farmer.get("/enquiries", params={"status": "bogus"}).status_code == 422
    assert farmer.get("/enquiries", params={"limit": 101}).status_code == 422
    first = farmer.get("/harvests").json()[-1]["id"]
    assert len(farmer.get("/enquiries", params={"listing_id": first}).json()) == 1


def test_everything_needs_login(client):
    for method, url in [("get", "/enquiries"), ("get", "/enquiries/count"), ("post", "/enquiries/seen"), ("get", "/enquiries/1"),
                        ("post", "/enquiries/1/respond"), ("post", "/enquiries/1/cancel"), ("post", "/enquiries/1/complete")]:
        assert getattr(client, method)(url).status_code == 401, url


def test_no_private_details_in_enquiries(make_actor, buyer, farmer):
    put_loc(farmer, "Lusaka", "Chongwe", latitude=-15.3301, longitude=28.6801)
    h = create(farmer)
    e = ask(buyer, h["id"], 20).json()
    for who in (buyer, farmer):
        text = who.get(f"/enquiries/{e['id']}").text + who.get("/enquiries").text
        for bad in ("f@x.zm", "b@x.zm", "-15.3301", "28.6801", "hashed", "password", "latitude", "phone"):
            assert bad not in text, bad
    assert e["seller"]["area"] == "Chongwe, Lusaka"


# --- the number on the Enquiries tab -----------------------------------------------------------------------------


def test_farmer_count_is_new_requests(buyer, other_buyer, farmer, listing):
    assert farmer.get("/enquiries/count").json() == {"count": 0}
    a = ask(buyer, listing["id"], 20).json()
    ask(other_buyer, listing["id"], 20)
    assert farmer.get("/enquiries/count").json()["count"] == 2
    answer(farmer, a["id"])
    assert farmer.get("/enquiries/count").json()["count"] == 1


def test_buyer_count_is_unread_replies_and_clears_when_seen(buyer, farmer, listing):
    a = ask(buyer, listing["id"], 20).json()
    assert buyer.get("/enquiries/count").json()["count"] == 0  # nothing new until the farmer answers
    answer(farmer, a["id"], "accept", "Yes")
    assert buyer.get("/enquiries/count").json()["count"] == 1
    assert buyer.get(f"/enquiries/{a['id']}").json()["unread"] is True
    assert farmer.get(f"/enquiries/{a['id']}").json()["unread"] is False
    assert buyer.post("/enquiries/seen").json() == {"count": 0}
    assert buyer.get("/enquiries/count").json()["count"] == 0
    assert buyer.get(f"/enquiries/{a['id']}").json()["unread"] is False
    farmer.post(f"/enquiries/{a['id']}/complete")
    assert buyer.get("/enquiries/count").json()["count"] == 1


def test_farmers_cannot_mark_seen(farmer):
    assert farmer.post("/enquiries/seen").status_code == 403

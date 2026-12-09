import pytest

from app import mailer
from tests.test_enquiries import answer, ask
from tests.test_marketplace import buyer, create, farmer, other_farmer, put_loc, upload_dir  # noqa: F401


def courier_actor(make_actor, email="c@x.zm", name="Peter Courier", covers=("Lusaka",), vehicle="motorbike"):
    return make_actor(email, "courier", name, vehicle=vehicle, covers=list(covers))


@pytest.fixture()
def courier(make_actor):
    return courier_actor(make_actor)


@pytest.fixture()
def sale(farmer, buyer):
    """An accepted enquiry, farm in Chongwe (Lusaka province), buyer in Ndola (Copperbelt)."""
    put_loc(farmer, "Lusaka", "Chongwe")
    put_loc(buyer, "Copperbelt", "Ndola")
    listing = create(farmer, kg=500, price="20", minimum_order=10)
    e = ask(buyer, listing["id"], 50).json()
    assert answer(farmer, e["id"]).status_code == 200
    return e["id"]


def order(actor, enquiry_id, note="Gate by the main road"):
    return actor.post("/deliveries", json={"enquiry_id": enquiry_id, "note": note})


# --- signing up as a courier ---------------------------------------------------------------


def test_courier_signs_up_with_vehicle_and_areas(courier):
    r = courier.get("/courier/profile").json()
    assert r == {"vehicle": "motorbike", "covers": ["Lusaka"], "available": True}
    assert courier.get("/auth/me").json()["role"] == "courier"


@pytest.mark.parametrize(
    "extra",
    [
        {},  # nothing
        {"vehicle": "motorbike", "covers": []},
        {"vehicle": "rocket", "covers": ["Lusaka"]},
        {"vehicle": "van", "covers": ["Narnia"]},
        {"vehicle": "van", "covers": ["Lusaka"] * 11},
    ],
)
def test_courier_signup_needs_real_vehicle_and_provinces(client, extra):
    body = {"email": "z@x.zm", "password": "correct-horse-1", "name": "Z", "role": "courier", "location": "Lusaka", "accept_terms": True, **extra}
    assert client.post("/auth/register", json=body).status_code == 422


def test_only_couriers_get_courier_fields(client):
    body = {"email": "z@x.zm", "password": "correct-horse-1", "name": "Z", "role": "farmer", "location": "Lusaka", "accept_terms": True}
    assert client.post("/auth/register", json={**body, "vehicle": "van", "covers": ["Lusaka"]}).status_code == 422
    assert client.post("/auth/register", json={**body, "buyer_type": "trader"}).status_code == 422


def test_courier_changes_areas_and_availability(courier):
    r = courier.client.put("/courier/profile", headers=courier.headers, json={"vehicle": "van", "covers": ["Lusaka", "Central", "Lusaka"], "available": False})
    assert r.status_code == 200 and r.json() == {"vehicle": "van", "covers": ["Lusaka", "Central"], "available": False}
    assert courier.client.put("/courier/profile", headers=courier.headers, json={"vehicle": "van", "covers": []}).status_code == 422


def test_others_have_no_courier_profile(farmer, buyer):
    for a in (farmer, buyer):
        assert a.get("/courier/profile").status_code == 403
        assert a.get("/deliveries/open").status_code == 403
        assert a.client.put("/courier/profile", headers=a.headers, json={"vehicle": "van", "covers": ["Lusaka"]}).status_code == 403


def test_couriers_cannot_use_farmer_or_buyer_features(courier, farmer):
    assert courier.post("/harvests", json={}).status_code in (403, 422)
    assert courier.get("/enquiries").json() == []
    assert courier.get("/enquiries/count").json() == {"count": 0}
    assert courier.post("/enquiries", json={"listing_id": 1, "quantity": 5}).status_code == 403


# --- asking for a courier -------------------------------------------------------------------


def test_either_person_asks_for_a_courier(farmer, buyer, sale):
    d = order(buyer, sale).json()
    assert d["status"] == "requested" and d["note"] == "Gate by the main road"
    assert d["pickup_area"] == "Chongwe, Lusaka" and d["dropoff_area"] == "Ndola, Copperbelt"
    assert d["courier_name"] is None and d["mine"] is False
    assert order(farmer, sale).status_code == 409  # one live delivery per sale


def test_request_needs_an_accepted_sale(farmer, buyer):
    listing = create(farmer, kg=500, price="20")
    e = ask(buyer, listing["id"], 50).json()
    assert order(buyer, e["id"]).status_code == 409  # still waiting for the farmer
    answer(farmer, e["id"], "reject")
    assert order(buyer, e["id"]).status_code == 409


def test_strangers_cannot_ask_or_look(sale, other_farmer, courier, make_actor):
    stranger = make_actor("s@x.zm", "buyer", "Stranger", buyer_type="trader")
    assert order(stranger, sale).status_code == 404
    assert order(other_farmer, sale).status_code == 404
    assert order(courier, sale).status_code == 404


def test_note_is_limited(buyer, sale):
    assert order(buyer, sale, "x" * 301).status_code == 422


# --- the job board -------------------------------------------------------------------------


def test_board_shows_jobs_without_names(buyer, sale, courier):
    order(buyer, sale)
    jobs = courier.get("/deliveries/open").json()
    assert len(jobs) == 1
    job = jobs[0]
    assert (job["crop"], job["quantity"], job["unit"]) == ("tomatoes", 50, "kg")
    assert job["farmer_name"] is None and job["buyer_name"] is None and job["enquiry_id"] == 0
    assert job["note"] == ""  # the meeting note is only for the courier who takes the job
    text = str(job).lower()
    assert "mary" not in text and "fresh mart" not in text and "@" not in text
    assert courier.get(f"/deliveries/{job['id']}").json()["farmer_name"] is None


def test_board_follows_coverage(buyer, sale, make_actor):
    order(buyer, sale)
    # Either end of the trip counts: Lusaka (pickup) or Copperbelt (drop-off).
    assert len(courier_actor(make_actor, "a@x.zm", covers=("Copperbelt",)).get("/deliveries/open").json()) == 1
    elsewhere = courier_actor(make_actor, "b2@x.zm", covers=("Western",))
    assert elsewhere.get("/deliveries/open").json() == []
    job_id = buyer.get("/deliveries").json()[0]["id"]
    assert elsewhere.get(f"/deliveries/{job_id}").status_code == 404
    assert elsewhere.post(f"/deliveries/{job_id}/accept").status_code == 404


def test_unavailable_couriers_see_nothing_and_cannot_accept(buyer, sale, courier):
    order(buyer, sale)
    job_id = courier.get("/deliveries/open").json()[0]["id"]
    courier.client.put("/courier/profile", headers=courier.headers, json={"vehicle": "motorbike", "covers": ["Lusaka"], "available": False})
    assert courier.get("/deliveries/open").json() == []
    assert courier.post(f"/deliveries/{job_id}/accept").status_code == 409


# --- the steps --------------------------------------------------------------------------------


def test_full_delivery(farmer, buyer, sale, courier):
    d = order(buyer, sale).json()
    jid = d["id"]
    a = courier.post(f"/deliveries/{jid}/accept").json()
    assert a["status"] == "accepted" and a["mine"] and a["accepted_at"]
    # Now the courier sees who is who, and both people see the courier.
    assert (a["farmer_name"], a["buyer_name"], a["courier_name"], a["vehicle"]) == ("Mary Phiri", "Fresh Mart", "Peter Courier", "motorbike")
    assert a["note"] == "Gate by the main road"
    assert courier.get("/deliveries/open").json() == []
    assert courier.post(f"/deliveries/{jid}/deliver").status_code == 409  # not picked up yet
    assert courier.post(f"/deliveries/{jid}/pickup").json()["status"] == "picked_up"
    assert courier.post(f"/deliveries/{jid}/pickup").status_code == 409
    done = courier.post(f"/deliveries/{jid}/deliver").json()
    assert done["status"] == "delivered" and done["delivered_at"]
    assert [x["status"] for x in courier.get("/deliveries").json()] == ["delivered"]
    for person in (farmer, buyer):
        assert person.get(f"/deliveries/{jid}").json()["courier_name"] == "Peter Courier"
    # The enquiry card carries a short summary too.
    summary = buyer.get(f"/enquiries/{sale}").json()["delivery"]
    assert summary["status"] == "delivered" and summary["courier_name"] == "Peter Courier"
    # A finished delivery is not live, so no new one can be queued... and nothing can cancel it.
    assert buyer.post(f"/deliveries/{jid}/cancel").status_code == 409


def test_only_the_courier_on_the_job_moves_it(buyer, farmer, sale, courier, make_actor):
    jid = order(buyer, sale).json()["id"]
    courier.post(f"/deliveries/{jid}/accept")
    rival = courier_actor(make_actor, "r@x.zm", "Rival")
    for step in ("pickup", "deliver", "release", "accept"):
        assert rival.post(f"/deliveries/{jid}/{step}").status_code in (404, 409), step
    for person in (buyer, farmer):
        for step in ("accept", "pickup", "deliver", "release"):
            assert person.post(f"/deliveries/{jid}/{step}").status_code == 403, step


def test_two_couriers_cannot_both_take_a_job(buyer, sale, courier, make_actor):
    jid = order(buyer, sale).json()["id"]
    rival = courier_actor(make_actor, "r@x.zm", "Rival")
    assert courier.post(f"/deliveries/{jid}/accept").status_code == 200
    r = rival.post(f"/deliveries/{jid}/accept")
    assert r.status_code == 404  # taken: it is no longer on their board
    assert buyer.get(f"/deliveries/{jid}").json()["courier_name"] == "Peter Courier"


def test_giving_a_job_back(buyer, sale, courier, make_actor):
    jid = order(buyer, sale).json()["id"]
    courier.post(f"/deliveries/{jid}/accept")
    r = courier.post(f"/deliveries/{jid}/release").json()
    assert r["status"] == "requested" and r["courier_name"] is None
    rival = courier_actor(make_actor, "r@x.zm", "Rival")
    assert rival.post(f"/deliveries/{jid}/accept").status_code == 200
    courier.post(f"/deliveries/{jid}/pickup")
    rival.post(f"/deliveries/{jid}/pickup")
    assert rival.post(f"/deliveries/{jid}/release").status_code == 409  # too late once picked up


def test_courier_job_limit(farmer, buyer, courier):
    put_loc(farmer, "Lusaka", "Chongwe")
    listing = create(farmer, kg=5000, price="20", minimum_order=10)
    ids = []
    for i in range(6):
        e = ask(buyer, listing["id"], 10).json()
        answer(farmer, e["id"])
        ids.append(order(buyer, e["id"]).json()["id"])
    codes = [courier.post(f"/deliveries/{i}/accept").status_code for i in ids]
    assert codes == [200] * 5 + [409]


# --- cancelling ------------------------------------------------------------------------------


def test_cancel_before_and_after_a_courier_takes_it(farmer, buyer, sale, courier):
    jid = order(buyer, sale).json()["id"]
    assert farmer.post(f"/deliveries/{jid}/cancel").json()["status"] == "cancelled"
    assert courier.get("/deliveries/open").json() == []
    jid2 = order(buyer, sale).json()["id"]  # a new one is allowed after a cancel
    courier.post(f"/deliveries/{jid2}/accept")
    assert buyer.post(f"/deliveries/{jid2}/cancel").json()["status"] == "cancelled"
    assert courier.post(f"/deliveries/{jid2}/pickup").status_code == 409
    assert courier.post(f"/deliveries/{jid2}/cancel").status_code == 404  # couriers give back, they do not cancel


def test_cancelling_the_sale_cancels_the_delivery(farmer, buyer, sale, courier):
    jid = order(buyer, sale).json()["id"]
    courier.post(f"/deliveries/{jid}/accept")
    assert buyer.post(f"/enquiries/{sale}/cancel").status_code == 200
    assert courier.get(f"/deliveries/{jid}").json()["status"] == "cancelled"
    assert buyer.get(f"/enquiries/{sale}").json()["delivery"] is None


# --- email and privacy -------------------------------------------------------------------------


def test_emails_carry_no_contact_details(buyer, farmer, sale, courier):
    mailer.outbox.clear()
    jid = order(buyer, sale, "Ask for Mrs Banda").json()["id"]
    courier.post(f"/deliveries/{jid}/accept")
    courier.post(f"/deliveries/{jid}/pickup")
    courier.post(f"/deliveries/{jid}/deliver")
    assert mailer.outbox, "people should be emailed about deliveries"
    people = {"b@x.zm", "f@x.zm", "c@x.zm"}
    for m in mailer.outbox:
        text = (m["subject"] + " " + m["body"]).lower()
        assert not any(addr in text for addr in people), "an email address leaked into an email"
        assert "banda" not in text  # the note stays in the app


def test_nobody_sees_email_or_exact_place_in_a_delivery(buyer, sale, courier):
    put_loc(buyer, "Copperbelt", "Ndola", latitude=-12.9587, longitude=28.6366)
    jid = order(buyer, sale).json()["id"]
    text = str(courier.get(f"/deliveries/{jid}").json()) + str(courier.get("/deliveries/open").json())
    assert "12.95" not in text and "28.63" not in text and "@" not in text
    mine = str(buyer.get(f"/deliveries/{jid}").json())
    assert "12.95" not in mine and "x.zm" not in mine


def test_unknown_ids_are_404(courier):
    assert courier.get("/deliveries/999").status_code == 404
    assert courier.post("/deliveries/999/accept").status_code == 404

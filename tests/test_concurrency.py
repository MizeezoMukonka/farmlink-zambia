"""Two people acting at the same instant must never be promised the same produce.

These use a real SQLite file and separate threads, because an in-memory test database
shares one connection and would hide the problem.
"""

import threading
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from tests.conftest import PASSWORD

READY = (date.today() + timedelta(days=5)).isoformat()
RACERS = 8


@pytest.fixture()
def shared(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'race.db'}", connect_args={"check_same_thread": False, "timeout": 30})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield
    app.dependency_overrides.clear()
    engine.dispose()


def person(email, role, **extra):
    c = TestClient(app)
    c.post("/auth/register", json={"accept_terms": True, "email": email, "password": PASSWORD, "name": email.split("@")[0], "role": role, "location": "Kafue", **extra})
    token = c.post("/auth/login", data={"username": email, "password": PASSWORD}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def together(jobs):
    """Run all the jobs at the same moment and return their results."""
    gate, out = threading.Barrier(len(jobs)), [None] * len(jobs)

    def run(i, job):
        gate.wait()
        out[i] = job()

    threads = [threading.Thread(target=run, args=(i, j)) for i, j in enumerate(jobs)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out


def listing(farmer, kg=500, unit="kg"):
    r = farmer.post("/harvests", json={"crop": "tomatoes", "quantity_kg": kg, "expected_date": READY, "asking_price_per_kg": "10", "location": "Kafue", "unit": unit})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_many_buyers_cannot_enquire_for_more_than_exists(shared):
    farmer = person("farmer@x.zm", "farmer")
    hid = listing(farmer, 500)
    buyers = [person(f"b{i}@x.zm", "buyer", buyer_type="trader") for i in range(RACERS)]
    results = together([lambda c=c: c.post("/enquiries", json={"listing_id": hid, "quantity": 400}).status_code for c in buyers])
    assert results.count(201) == 1, results
    mine = farmer.get(f"/harvests/{hid}").json()
    assert mine["available_quantity"] == 100  # 400 held, never more than the 500 there is


def test_enquiries_that_fit_together_all_succeed(shared):
    """The lock must not turn real demand away: eight buyers of 50 kg each fit in 500 kg."""
    farmer = person("farmer@x.zm", "farmer")
    hid = listing(farmer, 500)
    buyers = [person(f"b{i}@x.zm", "buyer", buyer_type="trader") for i in range(RACERS)]
    results = together([lambda c=c: c.post("/enquiries", json={"listing_id": hid, "quantity": 50}).status_code for c in buyers])
    assert results == [201] * RACERS
    assert farmer.get(f"/harvests/{hid}").json()["available_quantity"] == 100


def test_one_farmer_cannot_over_promise_by_offering_in_parallel(shared):
    farmer = person("farmer@x.zm", "farmer")
    hid = listing(farmer, 500)
    demands = []
    for i in range(RACERS):
        b = person(f"b{i}@x.zm", "buyer", buyer_type="trader")
        d = b.post("/demands", json={"crop": "tomatoes", "quantity_kg": 400, "price_per_kg": "12", "needed_by": READY, "location": "Kafue"}).json()
        demands.append(d["id"])
    results = together([lambda d=d: farmer.post("/offers", json={"harvest_id": hid, "demand_id": d, "quantity_kg": 400}).status_code for d in demands])
    assert results.count(201) == 1, results
    assert farmer.get(f"/harvests/{hid}").json()["available_quantity"] == 100


def test_a_buyers_demand_cannot_be_filled_twice(shared):
    """Two farmers' offers are accepted at the same moment against one 400 kg demand."""
    farmers = [person(f"f{i}@x.zm", "farmer") for i in range(2)]
    buyer = person("buyer@x.zm", "buyer", buyer_type="retailer")
    d = buyer.post("/demands", json={"crop": "tomatoes", "quantity_kg": 400, "price_per_kg": "12", "needed_by": READY, "location": "Kafue"}).json()
    offers = []
    for f in farmers:
        r = f.post("/offers", json={"harvest_id": listing(f, 400), "demand_id": d["id"], "quantity_kg": 400})
        assert r.status_code == 201, r.text
        offers.append(r.json()["id"])
    results = together([lambda o=o: buyer.post(f"/offers/{o}/respond", json={"accept": True}).status_code for o in offers])
    assert sorted(results) == [200, 400], results
    assert sum(o["quantity_confirmed_kg"] for o in buyer.get("/offers").json()) == 400


def test_lowering_the_quantity_cannot_slip_past_a_simultaneous_enquiry(shared):
    farmer = person("farmer@x.zm", "farmer")
    hid = listing(farmer, 500)
    buyer = person("b@x.zm", "buyer", buyer_type="trader")
    results = together([
        lambda: buyer.post("/enquiries", json={"listing_id": hid, "quantity": 400}).status_code,
        lambda: farmer.put(f"/harvests/{hid}", json={"quantity_kg": 100}).status_code,
    ])
    enquiry_ok, edit_ok = results[0] == 201, results[1] == 200
    assert enquiry_ok != edit_ok, results  # exactly one wins: the quantity can never drop below what is held
    after = farmer.get(f"/harvests/{hid}").json()
    held = after["quantity_kg"] - after["available_quantity"]
    assert 0 <= held <= after["quantity_kg"], after

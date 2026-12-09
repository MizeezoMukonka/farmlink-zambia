"""
Many couriers press "Take this job" at the same moment. Exactly one may win.
Run against a live server (ideally on PostgreSQL):  python e2e/courier_race.py http://127.0.0.1:8000
"""
import sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/") + "/api"
PW, RUN = "correct-horse-1", str(int(time.time()))


def account(role, i, **extra):
    email = f"{role}{i}.{RUN}@race.zm"
    body = {"accept_terms": True, "email": email, "password": PW, "name": f"{role} {i}", "role": role, "location": "Lusaka", **extra}
    c = httpx.Client(base_url=BASE, timeout=30, headers={"X-Forwarded-For": f"10.1.{i}.1"})
    assert c.post("/auth/register", json=body).status_code == 201
    c.headers["Authorization"] = "Bearer " + c.post("/auth/login", data={"username": email, "password": PW}).json()["access_token"]
    return c


farmer, buyer = account("farmer", 0), account("buyer", 1, buyer_type="trader")
for c in (farmer, buyer):
    c.put("/locations/me", json={"province": "Lusaka", "district": "Lusaka"})
listing = farmer.post("/harvests", json={"crop": "tomatoes", "quantity_kg": 100, "asking_price_per_kg": "18.00",
    "expected_date": (date.today() + timedelta(days=5)).isoformat(), "location": "Lusaka"}).json()
enq = buyer.post("/enquiries", json={"listing_id": listing["id"], "quantity": 40, "message": ""}).json()
farmer.post(f"/enquiries/{enq['id']}/respond", json={"action": "accept", "note": ""})
job = buyer.post("/deliveries", json={"enquiry_id": enq["id"], "note": ""}).json()
couriers = [account("courier", i + 2, vehicle="van", covers=["Lusaka"]) for i in range(12)]

with ThreadPoolExecutor(12) as pool:
    codes = list(pool.map(lambda c: c.post(f"/deliveries/{job['id']}/accept").status_code, couriers))
print("answers:", sorted(codes))
assert codes.count(200) == 1, "exactly one courier may take the job"
print("OK: one courier got the job")

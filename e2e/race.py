"""
Many buyers ask for the same produce at the same moment. Only as many as fit may succeed.
Run against a live server (ideally on PostgreSQL, where row locks do the work):

    python e2e/race.py http://127.0.0.1:8000
"""
import sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/") + "/api"
PW, RUN = "correct-horse-1", str(int(time.time()))


def account(role, i):
    email = f"{role}{i}.{RUN}@race.zm"
    body = {"accept_terms": True, "email": email, "password": PW, "name": f"{role} {i}", "role": role, "location": "Lusaka"}
    if role == "buyer":
        body["buyer_type"] = "trader"
    c = httpx.Client(base_url=BASE, timeout=30, headers={"X-Forwarded-For": f"10.0.{i}.1"})
    assert c.post("/auth/register", json=body).status_code == 201
    tok = c.post("/auth/login", data={"username": email, "password": PW}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    return c


farmer = account("farmer", 0)
listing = farmer.post("/harvests", json={"crop": "tomatoes", "quantity_kg": 100, "asking_price_per_kg": "18.00",
    "expected_date": (date.today() + timedelta(days=5)).isoformat(), "location": "Chongwe"}).json()
buyers = [account("buyer", i + 1) for i in range(12)]

with ThreadPoolExecutor(12) as pool:
    codes = list(pool.map(lambda b: b.post("/enquiries", json={"listing_id": listing["id"], "quantity": 40, "message": ""}).status_code, buyers))

print("answers:", sorted(codes))
won = codes.count(201)
state = farmer.get(f"/harvests/{listing['id']}").json()
print("successful enquiries:", won, "| listing status:", state.get("status"))
assert won == 2, "100 kg fits exactly two orders of 40 kg"
print("OK: no double booking")

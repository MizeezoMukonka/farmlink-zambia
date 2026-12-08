"""The brief's 15-step journey, end to end through the real API, in order.

Alongside the farmer in the story there are two other farmers, so that "relevant farmers" and
"sorted by approximate distance" mean something. Every step also checks that nothing private leaks.
"""

import io
from datetime import date, timedelta

from PIL import Image

from tests.conftest import PASSWORD

PRIVATE = ("@", "latitude", "longitude", "$argon2")


def png():
    buf = io.BytesIO()
    Image.new("RGB", (80, 60), (180, 40, 40)).save(buf, format="PNG")
    return buf.getvalue()


def register(client, email, name, role, **extra):
    r = client.post("/auth/register", json={"accept_terms": True, "email": email, "password": PASSWORD, "name": name, "role": role, "location": "Zambia", **extra})
    assert r.status_code == 201, r.text
    token = client.post("/auth/login", data={"username": email, "password": PASSWORD}).json()["access_token"]
    return r.json()["id"], {"Authorization": f"Bearer {token}"}


def test_the_complete_journey(client, tmp_path, monkeypatch):
    monkeypatch.setenv("FARMLINK_UPLOAD_DIR", str(tmp_path / "uploads"))
    ready = (date.today() + timedelta(days=7)).isoformat()

    # Two more farmers growing tomatoes, so there is something to sort. Chongwe is near Lusaka, Kitwe is far.
    near_id, near = register(client, "near@x.zm", "Near Farm", "farmer")
    far_id, far = register(client, "far@x.zm", "Far Farm", "farmer")
    client.put("/locations/me", headers=near, json={"province": "Lusaka", "district": "Chilanga"})
    client.put("/locations/me", headers=far, json={"province": "Copperbelt", "district": "Kitwe"})
    for h, who in ((near, "near"), (far, "far")):
        assert client.post("/harvests", headers=h, json={"crop": "tomatoes", "quantity_kg": 200, "expected_date": ready, "asking_price_per_kg": "17", "location": who}).status_code == 201

    # 1. A farmer registers.
    farmer_id, farmer = register(client, "mary@x.zm", "Mary Phiri", "farmer")
    assert client.get("/auth/me", headers=farmer).json()["role"] == "farmer"

    # 2. The farmer completes their profile.
    r = client.put("/profiles/me", headers=farmer, json={"description": "Growing vegetables in Chongwe for ten years."})
    assert r.status_code == 200 and r.json()["description"].startswith("Growing")

    # 3. The farmer adds their farm location (with exact GPS, kept private).
    r = client.put("/locations/me", headers=farmer, json={"province": "Lusaka", "district": "Chongwe", "latitude": -15.3301, "longitude": 28.6801})
    assert r.status_code == 200
    assert client.get("/locations/me", headers=farmer).json()["latitude"] == -15.3301  # the owner can see it

    # 4. The farmer uploads a profile picture.
    r = client.post("/profiles/me/picture", headers=farmer, files={"file": ("me.png", png(), "image/png")})
    assert r.status_code == 200 and r.json()["picture_url"].startswith("/media/profiles/")
    assert client.get(r.json()["picture_url"]).status_code == 200

    # 5. The farmer lists tomatoes (with a photo).
    r = client.post("/harvests", headers=farmer, json={"crop": "Tomatoes", "category": "vegetables", "quantity_kg": 500, "expected_date": ready, "asking_price_per_kg": "18", "location": "Chongwe", "quality": "Grade A", "minimum_order": 20})
    assert r.status_code == 201, r.text
    listing = r.json()
    assert listing["crop"] == "tomatoes" and listing["status"] == "available"
    assert client.post(f"/harvests/{listing['id']}/images", headers=farmer, files={"file": ("t.png", png(), "image/png")}).status_code == 201

    # 6. A buyer registers.
    buyer_id, buyer = register(client, "shop@x.zm", "Fresh Mart", "buyer", buyer_type="retailer")
    assert client.get("/auth/me", headers=buyer).json()["role"] == "buyer"

    # 7. The buyer completes their profile.
    assert client.put("/profiles/me", headers=buyer, json={"description": "A grocery shop on Cairo Road."}).status_code == 200

    # 8. The buyer sets their location.
    assert client.put("/locations/me", headers=buyer, json={"province": "Lusaka", "district": "Lusaka"}).status_code == 200

    # 9. The buyer searches for tomatoes.
    market = client.get("/marketplace/listings", headers=buyer, params={"q": "tomato", "sort": "nearest"})
    assert market.status_code == 200
    nearby = client.get("/farmers/nearby", headers=buyer, params={"crop": "tomatoes"})
    assert nearby.status_code == 200

    # 10. FarmLink displays relevant available farmers: all three, all with tomatoes still available.
    farmers = nearby.json()["results"]
    assert {f["name"] for f in farmers} == {"Mary Phiri", "Near Farm", "Far Farm"}
    assert all(p["crop"] == "tomatoes" and p["available_kg"] > 0 for f in farmers for p in f["products"])
    assert market.json()["total"] == 3
    assert all(x["status"] in ("available", "partially_available") for x in market.json()["results"])
    # irrelevant produce is not shown
    assert client.get("/farmers/nearby", headers=buyer, params={"crop": "goats"}).json()["results"] == []

    # 11. FarmLink sorts them by approximate distance, closest first, rounded to 5 km.
    order = [f["name"] for f in farmers]
    assert order.index("Far Farm") == 2, order  # Kitwe is the furthest from Lusaka
    kms = [f["distance_km"] for f in farmers]
    assert kms == sorted(kms) and all(k % 5 == 0 for k in kms)
    assert [x["seller"]["name"] for x in market.json()["results"]][-1] == "Far Farm"
    assert [x["distance_km"] for x in market.json()["results"]] == sorted(x["distance_km"] for x in market.json()["results"])

    # 12. The buyer views a farmer's public profile.
    p = client.get(f"/profiles/{farmer_id}", headers=buyer)
    assert p.status_code == 200
    prof = p.json()
    assert prof["name"] == "Mary Phiri" and prof["description"].startswith("Growing")
    assert (prof["province"], prof["district"]) == ("Lusaka", "Chongwe")
    assert prof["picture_url"] and prof["verification_status"] == "unverified"
    assert prof["listings"] and prof["listings"][0]["crop"] == "tomatoes"
    assert prof["distance_km"] is not None and prof["distance_km"] % 5 == 0

    # 13. The buyer opens a produce listing.
    d = client.get(f"/marketplace/listings/{listing['id']}", headers=buyer)
    assert d.status_code == 200
    detail = d.json()
    assert (detail["crop"], detail["quality"], detail["minimum_order"], detail["available_quantity"]) == ("tomatoes", "Grade A", 20, 500)
    assert detail["seller"]["name"] == "Mary Phiri" and len(detail["images"]) == 1

    # 14. The buyer submits a purchase enquiry.
    r = client.post("/enquiries", headers=buyer, json={"listing_id": listing["id"], "quantity": 100, "message": "Can I collect on Friday?"})
    assert r.status_code == 201, r.text
    enquiry = r.json()
    assert enquiry["status"] == "pending" and float(enquiry["estimated_total"]) == 1800

    # 15. The farmer receives it and responds.
    assert client.get("/enquiries/count", headers=farmer).json()["count"] == 1
    inbox = client.get("/enquiries", headers=farmer).json()
    assert [e["id"] for e in inbox] == [enquiry["id"]] and inbox[0]["buyer"]["name"] == "Fresh Mart"
    r = client.post(f"/enquiries/{enquiry['id']}/respond", headers=farmer, json={"action": "accept", "note": "Friday at 10am, farm gate."})
    assert r.status_code == 200 and r.json()["status"] == "accepted"
    # ...and the buyer is told, and the stock is held for them.
    assert client.get("/enquiries/count", headers=buyer).json()["count"] == 1
    reply = client.get(f"/enquiries/{enquiry['id']}", headers=buyer).json()
    assert (reply["status"], reply["response"]) == ("accepted", "Friday at 10am, farm gate.")
    assert client.get(f"/marketplace/listings/{listing['id']}", headers=buyer).json()["available_quantity"] == 400

    # Nothing private appeared anywhere a buyer or other farmer can look.
    for url in (f"/profiles/{farmer_id}", f"/marketplace/listings/{listing['id']}", "/marketplace/listings", "/farmers/nearby", "/enquiries"):
        text = client.get(url, headers=buyer).text
        assert "mary@x.zm" not in text and "-15.3301" not in text and "28.6801" not in text, url
    text = client.get(f"/profiles/{buyer_id}", headers=near).text + client.get(f"/profiles/{farmer_id}", headers=near).text
    assert "shop@x.zm" not in text and "mary@x.zm" not in text and "-15.3301" not in text

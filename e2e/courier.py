"""
A courier takes a delivery from request to drop-off, through the real web pages.

Run against the combined server (`python -m uvicorn app.server:app --port 8000`) on a fresh database:

    FARMLINK_URL=http://127.0.0.1:8000 python e2e/courier.py [desktop|phone]
"""
import os, sys, time
from datetime import date, timedelta

import httpx
from playwright.sync_api import sync_playwright

U = os.environ.get("FARMLINK_URL", "http://127.0.0.1:8000")
PW, RUN = "correct-horse-1", str(int(time.time()))
ok, bad = [], []


def check(label, cond):
    (ok if cond else bad).append(label)
    print(("PASS " if cond else "FAIL ") + label)


def account(role, name, **extra):
    c = httpx.Client(base_url=U + "/api", timeout=30)
    email = f"{role}{RUN}@e2e.zm"
    body = {"accept_terms": True, "email": email, "password": PW, "name": name, "role": role, "location": "Lusaka", **extra}
    assert c.post("/auth/register", json=body).status_code == 201
    tok = c.post("/auth/login", data={"username": email, "password": PW}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    return c, email


def login(pg, email):
    pg.goto(U + "/login"); pg.fill("#email", email); pg.fill("#pw", PW)
    pg.locator("button[type=submit]").click(); pg.wait_for_url("**/app", timeout=8000)


def main(mode):
    size = {"width": 390, "height": 820} if mode == "phone" else {"width": 1100, "height": 850}
    farmer, _ = account("farmer", "Mary Phiri")
    buyer, buyer_email = account("buyer", "Fresh Mart", buyer_type="retailer")
    farmer.put("/locations/me", json={"province": "Lusaka", "district": "Chongwe"})
    buyer.put("/locations/me", json={"province": "Copperbelt", "district": "Ndola"})
    listing = farmer.post("/harvests", json={"crop": "tomatoes", "quantity_kg": 200, "asking_price_per_kg": "18.00",
        "expected_date": (date.today() + timedelta(days=5)).isoformat(), "location": "Chongwe"}).json()
    enq = buyer.post("/enquiries", json={"listing_id": listing["id"], "quantity": 50, "message": ""}).json()
    farmer.post(f"/enquiries/{enq['id']}/respond", json={"action": "accept", "note": ""})
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()

        def new():
            pg = b.new_context(viewport=size).new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            return pg

        def fits(pg, label):
            check(f"{label} fits the screen", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))

        # the courier joins through the sign-up page
        c = new()
        c.goto(U + "/register"); c.locator("label[for=r-courier]").click()
        c.fill("#name", "Peter Courier"); c.select_option("#cv-vehicle", "motorbike")
        c.fill("#email", f"courier{RUN}@e2e.zm"); c.fill("#pw", PW); c.check("#accept")
        c.locator("button[type=submit]").click()
        c.wait_for_selector("text=Choose at least one province")
        check("a courier must choose a province", "/register" in c.url)
        c.locator("label.chip", has_text="Lusaka").click()
        c.locator("button[type=submit]").click(); c.wait_for_url("**/app", timeout=8000)
        c.wait_for_selector("text=Deliveries")
        check("courier lands on the deliveries page", c.locator("h1").inner_text() == "Deliveries")
        check("courier menu has no marketplace", c.locator("nav.tabbar a", has_text="Marketplace").count() == 0)
        fits(c, "courier home")

        # nothing is on the board until someone asks
        c.wait_for_selector("text=No open jobs right now")
        check("empty board is explained", True)

        # the buyer asks for a courier on the enquiry card
        y = new(); login(y, buyer_email)
        y.goto(U + "/app/enquiries"); y.wait_for_selector("text=Ask for a courier")
        y.get_by_role("button", name="Ask for a courier").click()
        y.fill("input[id^=dn]", "Gate by the main road, ask for Mrs Banda")
        y.get_by_role("button", name="Ask for a courier").last.click()
        y.wait_for_selector("text=Waiting for a courier")
        check("buyer sees the request waiting", True)
        fits(y, "enquiry with delivery")

        # the courier sees it, without names or the note, and takes it
        c.reload(); c.wait_for_selector("text=From Chongwe, Lusaka to Ndola, Copperbelt")
        board = c.locator("main").inner_text()
        check("board hides names and note", "Mary Phiri" not in board and "Fresh Mart" not in board and "Mrs Banda" not in board)
        fits(c, "job board")
        c.get_by_role("button", name="Take this job").click()
        c.get_by_role("tab", name="My jobs").click()
        c.wait_for_selector("text=Collect from")
        mine = c.locator("main").inner_text()
        check("names and note appear after taking it", "Mary Phiri" in mine and "Fresh Mart" in mine and "Mrs Banda" in mine)
        c.get_by_role("button", name="I have collected it").click()
        c.wait_for_selector("text=I have delivered it")
        c.get_by_role("button", name="I have delivered it").click()
        c.wait_for_selector("button:has-text('I have delivered it')", state="detached")
        check("courier finishes the delivery", c.locator("button", has_text="I have delivered it").count() == 0)
        fits(c, "finished job")

        # the buyer sees the result
        y.reload(); y.wait_for_selector("text=Peter Courier")
        check("buyer sees the delivery is done", "Delivered" in y.locator(".delivery-panel").inner_text())
        check("no page errors", not errors)
        b.close()
    print(f"\n{len(ok)} passed, {len(bad)} failed")
    sys.exit(1 if bad else 0)


main(sys.argv[1] if len(sys.argv) > 1 else "desktop")

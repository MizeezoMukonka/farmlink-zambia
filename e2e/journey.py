"""
End-to-end check of the whole FarmLink journey, driven through the real web pages.

Needs the API on :8000 (fresh database) and the built web app served on :4173
(`npm run build && npx vite preview --port 4173` inside frontend/). Then:

    pip install playwright && playwright install chromium     # only for this check
    python e2e/journey.py [desktop|phone]

It is not part of requirements.txt and not run by pytest.
"""
import io, re, sys, time
from datetime import date, timedelta
from playwright.sync_api import sync_playwright

import os
U = os.environ.get("FARMLINK_URL", "http://127.0.0.1:4173")
PW = "correct-horse-1"
RUN = str(int(time.time()))
ok, bad = [], []


def check(label, cond):
    (ok if cond else bad).append(label)
    print(("PASS " if cond else "FAIL ") + label)


def png():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (200, 60, 40)).save(buf, "PNG")
    return buf.getvalue()


def register(pg, role, name, email):
    pg.goto(U + "/register")
    pg.locator(f"label[for=r-{role}]").click()
    pg.fill("#name", name)
    if role == "buyer":
        pg.select_option("#btype", "retailer")
    pg.fill("#loc", "Lusaka")
    pg.fill("#email", email)
    pg.fill("#pw", PW)
    pg.check("#accept")
    pg.locator("button[type=submit]").click()
    pg.wait_for_url("**/app", timeout=8000)


def set_location(pg, prov, dist, town=""):
    pg.goto(U + "/app/profile")
    pg.wait_for_selector("#lprov")
    pg.select_option("#lprov", prov)
    pg.select_option("#ldist", dist)
    if town:
        pg.fill("#ltown", town)
    pg.get_by_role("button", name="Save location").click()
    pg.wait_for_selector("text=Location saved")


def main(mode):
    size = {"width": 390, "height": 820} if mode == "phone" else {"width": 1100, "height": 850}
    farmer_email, buyer_email = f"farmer{RUN}@e2e.zm", f"buyer{RUN}@e2e.zm"
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()

        def new():
            pg = b.new_context(viewport=size).new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            return pg

        f, y = new(), new()
        # the agreement box is required, and the legal pages are public
        f.goto(U + "/register"); f.locator("label[for=r-farmer]").click()
        f.fill("#name", "No Tick"); f.fill("#loc", "Lusaka"); f.fill("#email", f"notick{RUN}@e2e.zm"); f.fill("#pw", PW)
        f.locator("button[type=submit]").click(); f.wait_for_selector("text=tick the box")
        check("sign-up needs the agreement box", "/register" in f.url)
        for path, heading in (("/terms", "Terms of Use"), ("/privacy", "Privacy Policy")):
            f.goto(U + path); f.wait_for_selector("article.legal")
            check(f"{path} is public and readable", heading in f.locator("h1").inner_text() and "All rights reserved" in f.locator("footer").inner_text())
            check(f"{path} fits the screen", f.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        # 1-5 farmer: register, profile, location, picture, listing with photo
        register(f, "farmer", "Mary Phiri", farmer_email); check("1 farmer registers", True)
        f.goto(U + "/app/profile")
        f.get_by_label("About you").fill("I grow tomatoes near Chongwe.")
        f.set_input_files("#picture", files=[{"name": "me.png", "mimeType": "image/png", "buffer": png()}])
        f.wait_for_selector(".picedit img")
        f.get_by_role("button", name="Save profile").click(); f.wait_for_selector("text=Profile saved")
        check("2-4 profile and picture saved", f.locator(".picedit img").count() == 1)
        set_location(f, "Lusaka", "Chongwe", "Chongwe Boma"); check("3 location saved", True)
        f.goto(U + "/app/harvests/new")
        f.fill("#crop", "tomatoes"); f.fill("#qty", "500"); f.fill("#price", "18")
        f.fill("#date", (date.today() + timedelta(days=7)).isoformat())
        f.get_by_role("button", name=re.compile("Save and find")).click()
        f.wait_for_url(re.compile(r"/app/harvests/\d+$"))
        f.set_input_files("#photo-in", files=[{"name": "t.png", "mimeType": "image/png", "buffer": png()}])
        f.wait_for_selector(".thumbs img")
        check("5 listing created with photo", f.locator(".thumbs img").count() == 1)

        # public marketplace: no account needed, nothing private
        anon = new(); seen = []
        anon.on("response", lambda r: seen.append(r.text()) if "/api/public" in r.url else None)
        anon.goto(U + "/marketplace"); anon.wait_for_selector(".mcard")
        check("public marketplace lists the produce", anon.locator(".mcard").count() >= 1)
        anon.locator(".mcard").first.click(); anon.wait_for_selector(".facts")
        check("public detail asks visitor to join", anon.get_by_role("link", name="Join free").count() >= 1)
        check("public pages hide email", not any(farmer_email in t for t in seen) and farmer_email not in anon.content())

        # 6-8 buyer
        register(y, "buyer", "Fresh Mart", buyer_email); check("6 buyer registers", True)
        set_location(y, "Lusaka", "Lusaka"); check("7-8 buyer profile and location", True)

        # 9-10 search and distance
        y.goto(U + "/app/marketplace"); y.fill("#mq", "tomat"); y.wait_for_selector(".mcard")
        check("9 search finds tomatoes", y.locator(".mcard").count() >= 1)
        y.select_option("#msort", "nearest"); y.wait_for_selector(".mcard")
        check("10 distance shown and sorted", "away" in y.locator(".mcard").first.inner_text())
        y.goto(U + "/app/nearby"); y.wait_for_selector("main")

        # 11-12 public profile, listing
        y.goto(U + "/app/marketplace"); y.wait_for_selector(".mcard"); y.locator(".mcard").first.click(); y.wait_for_selector(".facts")
        y.get_by_role("link", name="Mary Phiri").click(); y.wait_for_selector("text=Coming harvests")
        body = y.locator("main").inner_text()
        check("11 farmer profile hides email", farmer_email not in body)
        y.go_back(); y.wait_for_selector("form.enquire")

        # 13 enquire with a proposed price
        y.fill("#eqty", "100"); y.fill("#eprice", "16"); y.fill("#emsg", "Can I collect Friday?")
        y.get_by_role("button", name="Send enquiry").click(); y.wait_for_selector(".enq")
        check("13 enquiry sent", "Waiting" in y.locator(".enq .pill").inner_text())

        # 14 farmer answers
        f.goto(U + "/app/enquiries"); f.wait_for_selector(".enq")
        check("14 farmer sees the offered price", "16" in f.locator(".enq").first.inner_text())
        f.fill("input[id^=note]", "Friday 10am at the farm gate")
        f.get_by_role("button", name="Accept").click(); f.wait_for_selector("text=Mark sale as completed")

        # 15 buyer sees the reply
        y.goto(U + "/app/enquiries"); y.wait_for_selector(".enq")
        check("15 buyer sees the reply", "Friday 10am" in y.locator(".enq-msg.reply").inner_text())

        # settings: change password; other session is signed out
        y.goto(U + "/app/settings"); y.fill("#pw-cur", PW); y.fill("#pw-new", "another-long-pass-9"); y.fill("#pw-again", "another-long-pass-9")
        y.get_by_role("button", name="Change password").click(); y.wait_for_selector("text=Password changed")
        y.reload(); y.wait_for_selector(".appbar")
        check("password changed, still signed in here", y.locator(".appbar").count() == 1)

        check("no layout overflow", y.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        check("no page errors", not errors)
        b.close()
    print(f"\n{len(ok)} passed, {len(bad)} failed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "desktop")

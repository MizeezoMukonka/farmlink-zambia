"""
Browser check for "forgot password" and email notifications.

Run the API with its output in a file, so the emailed link can be read (with no SMTP host set,
FarmLink logs emails instead of sending them):

    DATABASE_URL=sqlite:///e2e.db python -m uvicorn app.main:app --port 8000 > api.log 2>&1 &
    (cd frontend && npm run build && npx vite preview --port 4173 &)
    python e2e/recovery.py api.log
"""
import re, sys, time
from playwright.sync_api import sync_playwright

import os
U, PW, NEW = os.environ.get("FARMLINK_URL", "http://127.0.0.1:4173"), "correct-horse-1", "a-better-pass-77"
LOG = sys.argv[1] if len(sys.argv) > 1 else "api.log"
RUN = str(int(time.time()))
ok, bad = [], []


def check(label, cond):
    (ok if cond else bad).append(label)
    print(("PASS " if cond else "FAIL ") + label)


def last_link():
    text = open(LOG, errors="ignore").read()
    return re.findall(r"http\S*/reset\?token=[\w-]+", text)[-1]


def main():
    email = f"rec{RUN}@e2e.zm"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={"width": 390, "height": 820}).new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(U + "/register")
        pg.locator("label[for=r-farmer]").click()
        pg.fill("#name", "Recover Farm"); pg.fill("#loc", "Lusaka"); pg.fill("#email", email); pg.fill("#pw", PW)
        pg.check("#accept")
        pg.locator("button[type=submit]").click(); pg.wait_for_url("**/app")
        # log out, then forget the password
        pg.evaluate("localStorage.clear()"); pg.goto(U + "/login")
        pg.get_by_role("link", name="Forgot your password?").click()
        pg.fill("#fp-email", email); pg.get_by_role("button", name="Send me a link").click()
        pg.wait_for_selector("text=a link is on its way")
        check("forgot page shows the neutral answer", True)
        # an unknown address looks exactly the same
        pg.goto(U + "/forgot"); pg.fill("#fp-email", f"nobody{RUN}@e2e.zm")
        pg.get_by_role("button", name="Send me a link").click()
        pg.wait_for_selector("text=a link is on its way")
        check("unknown email looks the same", True)
        time.sleep(0.5)
        link = last_link().replace("http://localhost:5173", U)
        pg.goto(link); pg.fill("#rp-new", NEW); pg.fill("#rp-again", NEW)
        pg.get_by_role("button", name="Save new password").click(); pg.wait_for_url("**/app")
        pg.wait_for_selector(".appbar", timeout=8000)
        check("reset signs in", pg.locator(".appbar, nav").count() >= 1)
        # the link is single use
        pg.evaluate("localStorage.clear()"); pg.goto(link)
        pg.fill("#rp-new", "third-pass-word-3"); pg.fill("#rp-again", "third-pass-word-3")
        pg.get_by_role("button", name="Save new password").click()
        pg.wait_for_selector("text=not valid any more")
        check("link cannot be used twice", True)
        # old password dead, new one works
        pg.goto(U + "/login"); pg.fill("#email", email); pg.fill("#pw", PW); pg.locator("button[type=submit]").click()
        pg.wait_for_selector("text=Wrong email or password")
        pg.fill("#pw", NEW); pg.locator("button[type=submit]").click(); pg.wait_for_url("**/app")
        check("old password refused, new accepted", True)
        # settings toggle
        pg.goto(U + "/app/settings"); box = pg.get_by_label("Email me when")
        check("notifications on by default", box.is_checked())
        box.uncheck(); pg.reload(); pg.wait_for_selector("text=Email notifications")
        check("switch-off is remembered", not pg.get_by_label("Email me when").is_checked())
        check("no overflow", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        check("no page errors", not errors)
        b.close()
    print(f"\n{len(ok)} passed, {len(bad)} failed"); sys.exit(1 if bad else 0)


main()

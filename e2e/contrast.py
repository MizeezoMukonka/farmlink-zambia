"""
Reads every main screen in light AND dark mode and reports text that is hard to read.

Needs the API on :8000 and the built web app on :4173 (see e2e/journey.py), then:
    python e2e/contrast.py
"""
import os, sys, time
from datetime import date, timedelta
import httpx
from playwright.sync_api import sync_playwright

U = os.environ.get("FARMLINK_URL", "http://127.0.0.1:4173")
API = os.environ.get("FARMLINK_API", "http://127.0.0.1:8000")
PW, RUN = "correct-horse-1", str(int(time.time()))

JS = r"""
() => {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(',').map(parseFloat); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; };
  const lum = ({r,g,b}) => { const f=(v)=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)}; return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b); };
  const over = (top, bot) => ({r: top.r*top.a+bot.r*(1-top.a), g: top.g*top.a+bot.g*(1-top.a), b: top.b*top.a+bot.b*(1-top.a), a:1});
  const bgOf = (el) => { const stack=[]; for (let e=el; e; e=e.parentElement) { const c=parse(getComputedStyle(e).backgroundColor); if (c && c.a>0) { stack.push(c); if (c.a>=1) break; } }
    let base={r:255,g:255,b:255,a:1}; for (let i=stack.length-1;i>=0;i--) base=over(stack[i],base); return base; };
  const out = []; const seen = new Set();
  for (const el of document.querySelectorAll('body *')) {
    const hasText = [...el.childNodes].some(n => n.nodeType===3 && n.textContent.trim().length>0);
    if (!hasText) continue;
    const cs = getComputedStyle(el); if (cs.visibility==='hidden' || cs.display==='none') continue;
    const r = el.getBoundingClientRect(); if (r.width===0 || r.height===0) continue;
    if (el.closest('[disabled]')) continue;
    const fg = parse(cs.color); if (!fg) continue; const bg = bgOf(el); const f = over(fg, bg);
    const a = lum(f), b = lum(bg); const ratio = (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
    const size = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight)>=700;
    const need = (size>=24 || (size>=18.66 && bold)) ? 3 : 4.5;
    if (ratio < need) { const t = el.textContent.trim().slice(0,40); const k = el.tagName+t; if (!seen.has(k)) { seen.add(k); out.push({tag: el.tagName.toLowerCase()+'.'+(el.className||'').toString().split(' ')[0], text: t, ratio: Math.round(ratio*100)/100, need}); } }
  }
  return out;
}
"""


def client(email, role, name, **extra):
    c = httpx.Client(base_url=API + "/api", timeout=30)
    body = {"accept_terms": True, "email": email, "password": PW, "name": name, "role": role, "location": "Lusaka", **extra}
    if role == "buyer":
        body["buyer_type"] = "trader"
    assert c.post("/auth/register", json=body).status_code == 201
    tok = c.post("/auth/login", data={"username": email, "password": PW}).json()["access_token"]
    c.headers["Authorization"] = f"Bearer {tok}"
    return c, tok


def main():
    f, ftok = client(f"cf{RUN}@c.zm", "farmer", "Contrast Farmer")
    b, btok = client(f"cb{RUN}@c.zm", "buyer", "Contrast Buyer")
    for c in (f, b):
        c.put("/locations/me", json={"province": "Lusaka", "district": "Lusaka", "latitude": -15.4, "longitude": 28.3})
    h = f.post("/harvests", json={"crop": "tomatoes", "quantity_kg": 500, "asking_price_per_kg": "18.00",
        "expected_date": (date.today() + timedelta(days=6)).isoformat(), "location": "Lusaka"}).json()
    e1 = b.post("/enquiries", json={"listing_id": h["id"], "quantity": 50, "message": "I really want them tomorrow", "proposed_price": 16}).json()
    f.post(f"/enquiries/{e1['id']}/respond", json={"action": "accept", "note": "Friday at the farm gate"})
    e2 = b.post("/enquiries", json={"listing_id": h["id"], "quantity": 20, "message": "Second ask"}).json()
    k, ktok = client(f"ck{RUN}@c.zm", "courier", "Contrast Courier", vehicle="van", covers=["Lusaka"])
    d1 = b.post("/deliveries", json={"enquiry_id": e1["id"], "note": "Farm gate"}).json()
    f.post(f"/enquiries/{e2['id']}/respond", json={"action": "accept", "note": ""})
    d2 = f.post("/deliveries", json={"enquiry_id": e2["id"], "note": "Market side"}).json()
    k.post(f"/deliveries/{d2['id']}/accept")  # one job taken, one still open
    routes = {
        "public": ["/", "/login", "/register", "/forgot", "/terms", "/privacy", "/marketplace", f"/marketplace/{h['id']}"],
        "farmer": ["/app", "/app/harvests/new", f"/app/harvests/{h['id']}", "/app/marketplace", f"/app/marketplace/{h['id']}", "/app/enquiries", "/app/profile", "/app/settings", "/app/nearby"],
        "courier": ["/app", "/app#mine", "/app#details", "/app/settings", "/app/profile"],
        "buyer": ["/app", "/app/marketplace", f"/app/marketplace/{h['id']}", "/app/enquiries", "/app/profile", "/app/nearby", "/app/settings"],
    }
    bad = 0
    with sync_playwright() as p:
        br = p.chromium.launch()
        for scheme in ("light", "dark"):
            for who, token in (("public", None), ("farmer", ftok), ("buyer", btok), ("courier", ktok)):
                ctx = br.new_context(viewport={"width": 390, "height": 900}, color_scheme=scheme)
                if token:
                    ctx.add_init_script(f"try{{localStorage.setItem('farmlink_token','{token}')}}catch(e){{}}")
                pg = ctx.new_page()
                for r in routes[who]:
                    pg.goto(U + r.split("#")[0]); pg.wait_for_timeout(900)
                    if "#" in r:
                        pg.get_by_role("tab", name={"mine": "My jobs", "details": "My details"}[r.split("#")[1]]).click(); pg.wait_for_timeout(500)
                    for key in ("farmlink_token", "token", "access_token"):
                        pass
                    issues = pg.evaluate(JS)
                    for i in issues:
                        bad += 1
                        print(f"{scheme:5} {who:6} {r:28} {i['tag']:22} {i['ratio']:>5} (<{i['need']})  {i['text']!r}")
                ctx.close()
        br.close()
    print(f"\n{bad} low-contrast spots")
    sys.exit(1 if bad else 0)


main()

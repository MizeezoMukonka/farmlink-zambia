# FarmLink Zambia (Stage 1: Harvest + Sell)

Two parts: a Python API (`app/`) and a React web app (`frontend/`).

Farmers record expected harvests. Buyers list what they need. FarmLink matches the
two, warns the farmer early when part of a harvest has no buyer, and suggests
processors and food-recovery partners for the surplus.

This is Stage 1 of the plan. The Grow (AI advice) module comes later.

## Run it

Open two terminals.

**Terminal 1: the API**


```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export FARMLINK_SECRET_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')"
uvicorn app.main:app --reload
```

The API page is at http://127.0.0.1:8000/docs.

**Terminal 2: the web app** (needs Node 20 or newer)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The web app sends `/api/...` requests to the API
on port 8000 for you, so there is nothing to configure while developing.

Try it as a farmer and as a buyer at the same time: use one normal browser window and one
private window. Register buyers first and post demand for tomatoes, then register a farmer
and add a harvest.

Run the tests:

```bash
python3 -m pytest -q          # API: 434 tests
cd frontend && npm test       # web app: 24 tests
# Whole journey through the real pages (optional; see the top of e2e/journey.py):
python e2e/journey.py desktop    # and: phone
python e2e/contrast.py   # every screen, light and dark mode: reports text that is hard to read
python e2e/race.py http://127.0.0.1:8000   # many buyers at once: no double booking
python e2e/recovery.py api.log   # forgot password and email settings (see the top of the file)
```

## Database migrations

The API brings the database up to date every time it starts, using Alembic
(`migrations/`). An existing `farmlink.db` keeps all its data. To change a table, edit
`app/models.py`, then run `alembic revision --autogenerate -m "what changed"` and check
the file it writes. By hand: `alembic upgrade head`. A test confirms the migrations and the
models always describe the same tables.

## Profiles and pictures

Everyone has a profile (`/app/profile`). Other signed-in people see only name, area,
description, picture, member-since and, for farmers, upcoming harvests. Email is never
included, and no phone number or coordinates are stored. Pictures are re-encoded as a
512 px JPEG (which removes hidden location data), saved under `uploads/` (change with
`FARMLINK_UPLOAD_DIR`) with a random name. Back up `uploads/` with the database.

## Locations and distance

Farmers and buyers choose a province and district (and optionally a town) under
**Profile**. They can also press "Use my current location": the browser asks permission, the
nearest district is pre-selected, and the person reviews it before saving. Declining is fine.

Privacy rules, all covered by tests:
- The exact GPS point lives in its own table (`locations`) and is returned only to its owner.
- Distances shown to others use a point snapped to a ~5 km grid (or the district centre when there is no
  GPS), rounded to the nearest 5 km. Trying several search locations cannot reveal a farm's exact position.
- Re-saving a location without GPS deletes the saved GPS point.

`app/geo.py` holds the district list. It has the main districts of each province with approximate
centres (about 10 to 20 km accuracy), not all of Zambia's districts yet. Check it against the official list.

## Nearby farms

Buyers open **Nearby** to find farmers with produce still available, closest first. They search by
product (partial match, for example "tomato"), choose a distance limit, and search from their saved
location, a district they pick, or their current position (used for that search only, never saved).
Only farmers who actually have the product appear, and only that product is listed. Quantity shown is
what is left after confirmed orders and unanswered offers. Farmers who have not shared a location come
last, or are left out (and counted) when a distance limit is set. Results come back 20 at a time.

## Produce marketplace

Farmers add listings with a category, unit (kg, bag, crate or head), price in ZMW, minimum order,
quality, description and up to four photos, and can edit or delete them. A listing's status is worked
out from the numbers, never stored: *available*, *partly promised*, *reserved*, *sold* or *date passed*.
Buyers (and farmers) browse **Marketplace**: search, category, farm province, price range, minimum
quantity, distance, sort (newest, price, ready soonest, nearest) and paging. Sellers show only their name,
picture, general area and a distance rounded to 5 km. No email, phone or coordinates.
Product and unit are locked while buyers have offers on a listing; quantity cannot drop below what is
already promised. Automatic matching and offers still work only for produce sold by the kilogram;
other units are marketplace-only and use purchase enquiries instead.

## Purchase enquiries

On any marketplace listing, a buyer can ask to buy a quantity and add a message. This works for every
unit, not only kilograms. The farmer sees the buyer's name, type and general area (never an email, phone
or exact location) and accepts or declines with an optional note. An accepted enquiry can be marked
completed; the buyer can cancel a waiting or accepted one, and the farmer can cancel an accepted one.

- A waiting, accepted or completed enquiry holds its quantity, so two buyers can never take the same stock.
  For kilogram listings this is shared with offers, so produce cannot be sold twice.
- Rules: only buyers send; quantity within what is available and at least the minimum order; one waiting
  enquiry per buyer per listing; at most 20 waiting per buyer; sold, reserved and past-date listings take none.
- Only the buyer and the listing's farmer can see an enquiry. Anyone else gets "not found".
- The Enquiries tab shows a number: new requests for farmers, unread replies for buyers.
- The price shown is a guide (quantity x asking price). FarmLink does not take payments.

## The one rule that matters

Three different things are never mixed up:

| State | Meaning | Counts as saved? |
|---|---|---|
| **Matched** | FarmLink *suggests* a buyer. Nobody has been asked yet. | No |
| **Offered** | The farmer sent an offer. The buyer has not answered. | No |
| **Confirmed** | The buyer accepted (fully or partly). | Yes |

Only confirmed quantities appear as `confirmed_kg`. Cancelling an order releases its
quantity again.

## Password reset and email

- **Forgot password:** `/forgot` asks for an email and always answers the same way, so nobody can use it
  to find out who has an account. The link works once, for one hour, and only a hash of it is stored.
  Using it signs out every other device. At most 3 emails per address and 10 requests per visitor an hour.
- **Notifications:** farmers are emailed about new and cancelled enquiries, buyers about accepted,
  declined, cancelled and completed ones. Emails never contain phone numbers, message text, other
  people's email addresses or locations. Each person can switch them off in Settings.
- **Sending:** uses Python's own SMTP, no extra package. Set `FARMLINK_SMTP_HOST`, `FARMLINK_SMTP_PORT`,
  `FARMLINK_SMTP_USER`, `FARMLINK_SMTP_PASSWORD`, `FARMLINK_MAIL_FROM` and `FARMLINK_PUBLIC_URL`
  (the address in links). With no SMTP host nothing is sent: the email is printed in the server window,
  so while developing you can copy the reset link from there. A mail failure never breaks a request.
- Production: use a real mail provider and set `FARMLINK_PUBLIC_URL`, or reset links will point at localhost.

## Security

What is protected, and how it is checked (`tests/test_security.py`, `tests/test_journey.py`):

- **Login required everywhere** except sign-in, sign-up, health, the category list and the district list.
  The tests read the live OpenAPI description, so a new endpoint with no login check fails a test.
- **Roles and ownership are enforced on the server.** Buyers cannot use farmer endpoints and the reverse.
  Nobody can read, edit, delete, answer or cancel another person's listing, offer, demand or enquiry.
  Profile, registration and listing updates ignore attempts to set role, owner, id or "verified".
- **Tokens:** signed, expire after 8 hours, and must carry an expiry and a subject. Forged, altered,
  expired, `alg: none` and wrong-key tokens are refused.
- **Privacy:** no endpoint returns anyone else's email, phone or exact position. Exact GPS stays in the
  private `locations` table. Distances are rounded to 5 km. A sweep test reads every readable endpoint as
  each kind of user and fails if a private value appears.
- **Rate limits** (`app/throttle.py`): 5 wrong passwords per account and 40 per visitor in 15 minutes, then
  "too many attempts"; 30 sign-ups per connection per hour. Counts are kept in memory, per server process.
- **No double-booking:** checking what is left and then taking it runs one at a time. Eight buyers racing
  for the same 500 kg now give exactly one winner.
- **Passwords:** Argon2, at least 8 characters, and the most common ones are refused.
- **Request size:** 256 KB for normal requests and 2 MB plus framing for photos, enforced while the body
  streams, so a missing or false Content-Length cannot get around it.
- **Headers on every response:** `nosniff`, `X-Frame-Options: DENY`, `no-referrer`, a restrictive permissions policy.
- **Uploads:** re-encoded to JPEG (hidden location data removed), random names, served only for names the
  app generated.
- **Dependencies:** `pip-audit` and `npm audit` reported no known vulnerabilities at the time of this review.

## Putting it online

See **[DEPLOY.md](DEPLOY.md)**: website on Vercel, API on Render, database and photos on Supabase (or Docker with automatic HTTPS on one server). `python -m uvicorn app.server:app` serves the website and the API together. `python -m app.check_storage` tests the photo storage settings.

### Setting up for production

```
FARMLINK_ENV=production                 # the server refuses to start without a real secret, and hides /docs
FARMLINK_SECRET_KEY=<48+ random chars>  # python -c "import secrets; print(secrets.token_urlsafe(48))"
DATABASE_URL=postgresql+psycopg://...   # SQLite is for development and a small pilot
FARMLINK_UPLOAD_DIR=/var/farmlink/uploads
FARMLINK_CORS_ORIGINS=https://your-site  # only if the web app is on a different address
python -m uvicorn app.main:app --proxy-headers --forwarded-allow-ips="<your proxy address>"
```

Serve everything over HTTPS (a reverse proxy such as Caddy or nginx), and keep the secret out of Git:
`.env`, databases and uploads are already in `.gitignore`.

## How matching works (`app/matching.py`)

1. Market buyers (trader, restaurant, retailer, institution) are served first:
   highest price first, then earliest listing.
2. What is left is the **surplus**. This is the early-warning number.
3. The surplus is suggested to processors, then food-recovery partners.
4. Anything still left is **unplaced**.

Example: 500 kg of tomatoes, buyers want 250 kg, so `surplus_kg = 250` and the farmer is warned.
A processor then confirms 150 kg, leaving 100 kg that still needs a destination.

## API summary

| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/auth/register`, `/auth/login` | anyone | Create account, get a token |
| GET | `/auth/me` | any | Current user |
| POST/GET | `/harvests` | farmer | Record / list harvest plans |
| GET | `/harvests/{id}/status` | farmer | Matched, offered, confirmed, surplus, suggestions |
| GET | `/dashboard` | farmer | Totals across all plans |
| POST | `/demands` | buyer | List what you want to buy |
| GET | `/demands?crop=` | any | Browse open demand |
| GET | `/demands/mine`, POST `/demands/{id}/close` | buyer | Manage listings |
| POST | `/offers` | farmer | Send an offer to a buyer |
| GET | `/offers` | any | Offers you sent (farmer) or received (buyer) |
| POST | `/offers/{id}/respond` | buyer | Accept (all or part) or reject |
| POST | `/offers/{id}/cancel` | farmer or buyer | Cancel a pending or confirmed order |
| GET/PUT | `/profiles/me` | any | Your private profile / edit name, area, description |
| POST/DELETE | `/profiles/me/picture` | any | Upload (JPEG, PNG, WebP, up to 2 MB) or remove your picture |
| GET | `/profiles/{id}` | any | Someone's public profile, with approximate distance |
| GET | `/farmers/nearby` | buyer | Farmers with available produce, closest first (`crop`, `radius_km`, `province`+`district` or `lat`+`lon`, `limit`, `offset`) |
| GET | `/catalog` | anyone | Categories, units, currency |
| GET/PUT/DELETE | `/harvests/{id}` | farmer | Read, edit, delete your listing |
| POST/DELETE | `/harvests/{id}/images`, `/harvests/{id}/images/{image_id}` | farmer | Add (max 4) / remove a listing photo |
| GET | `/marketplace/listings` | any | Browse and filter listings (`q`, `category`, `farm_province`, `farm_district`, `min_price`, `max_price`, `min_quantity`, `radius_km`, `sort`, `availability`, `limit`, `offset`) |
| GET | `/marketplace/listings/{id}` | any | One listing with its seller |
| GET | `/public/listings`, `/public/listings/{id}` | anyone | Public marketplace for visitors without an account: no email, no exact place, no distance; `q`, `category`, `farm_province`, `min_price`, `max_price`, `sort` (newest, price_low, price_high, ready_soon), `limit` (max 24). Rate limited per visitor |
| POST | `/auth/forgot`, `/auth/reset` | anyone | Email a one-hour reset link; choose a new password with it (single use, signs the person in) |
| PUT | `/auth/notifications` | any | `{enabled}`: switch notification emails on or off |
| POST | `/auth/password` | any | Change password; older sign-ins stop working and a new token is returned |
| POST/GET | `/enquiries` (optional `proposed_price` per unit) | buyer sends / either side lists (`status`, `listing_id`, `limit`, `offset`) | Purchase enquiries |
| GET | `/enquiries/{id}` | buyer or listing's farmer | One enquiry |
| POST | `/enquiries/{id}/respond` | farmer | `{action: accept or reject, note}` |
| POST | `/enquiries/{id}/cancel`, `/enquiries/{id}/complete` | buyer or farmer / farmer | Cancel, or mark the sale completed |
| GET/POST | `/enquiries/count`, `/enquiries/seen` | any / buyer | Number for the tab; mark replies as read |
| GET | `/locations/areas` | anyone | Provinces and districts |
| GET/PUT | `/locations/me` | any | Your private location (province, district, town, optional GPS) |

## Photos

The landing page has three photo slots. Until you add real photos it shows drawn
illustrations, so nothing looks broken. Put JPG files in `frontend/public/photos/`
named `hero.jpg`, `farmers.jpg` and `market.jpg` and they replace the drawings
automatically. `frontend/public/photos/README.txt` explains which photo goes where,
how to keep them small for slow phone data, and the permission and licence points
to check. Use your own photos of real farms and markets if you can.

## What has and has not been tested

- Tested: the matching rules, and the full flow from the milestone (500 kg of tomatoes,
  offers, partial acceptance, rejection, cancellation, access control, dates and quantities).
  Data was also checked to survive a server restart.
- The web app was tested by driving the real API through a real browser: registering
  farmers and buyers, posting demand, offering, accepting in full and in part, declining,
  cancelling, logging out and back in, and a phone-sized screen with no sideways scrolling.
- Not tested: real phones and slow networks, screen readers, and Nyanja or Bemba (English only so far).
- Tests run on **SQLite**. The migrations (up, down, up), the full browser journey and the many-buyers race (`e2e/race.py`) were also run once on **PostgreSQL 16**, in production mode, and passed. PostgreSQL is supported by setting `DATABASE_URL`
  (for example `postgresql+psycopg://user:pass@localhost/farmlink`, plus `pip install "psycopg[binary]"`),
  but run the tests against it before relying on it.

## Known gaps before real users

- The login token is kept in the browser's local storage. Move to secure cookies before handling money.

- Photos are on local disk unless you set the `FARMLINK_SUPABASE_*` variables (private Supabase Storage bucket). That path was tested against a fake storage server only, so run `python -m app.check_storage` against your real project.
- Request size is limited inside the app; also cap it at the web server in production.
- Passwords can be reset by email, but sign-up does not verify that an email is real. "An account with this email already exists" also reveals which emails
  are registered; it is kept for usability and limited by the sign-up rate limit.
- Changing your password signs out every other device, but there is no "log out everywhere" button without changing it, and a stolen token works until it expires (8 hours) or the password changes.
- Rate limit counts live in one server process. With several workers or servers, move them to a shared store.
- Buyers are not verified. Decide how you will verify them before real money or produce moves.
- No phone or contact exchange and no SMS: people exchange messages only inside FarmLink (email only tells them to look).
- No map yet (the brief lists it as optional; Leaflet with OpenStreetMap would be the way). Nearby farms is a list.
- Nearby sorting is done in Python after loading matching harvests, fine for a pilot but move it into the database when there are thousands of farms.
- Matching ignores location and distance, and delivery dates versus harvest dates. Distance exists on profiles but is not used by matching yet.
- The district list is partial, and GPS is stored as plain database values (use disk encryption and database access controls in production).
- No payments or delivery tracking. Offers record agreement only.
- Food safety: the system does not check that produce is fit for a recovery partner. Add a
  quality or condition field and rules for it with advice from a food safety expert.
- Concurrency: offers, enquiries, accepting an offer and editing or deleting a listing run one at a time
  (`listings.serialised`), so two people can no longer be promised the same produce; tests with real
  threads check this. The lock covers one server process. On PostgreSQL the same code also takes
  `SELECT ... FOR UPDATE` row locks, which is what makes several servers safe. Run the concurrency
  tests against PostgreSQL before scaling out.

## Project layout

```
app/
  matching.py      pure matching and status logic (no database)
  services.py      business rules: offers, confirmation, cancellation
  models.py        database tables
  schemas.py       request and response shapes
  security.py      password hashing and login tokens
  routers/         thin API endpoints
frontend/
  src/pages/       landing, sign-in, farmer, buyer and offers screens
  src/components/  harvest bar, offer card, layout, illustrations
  public/photos/   put your real photos here
tests/
  test_matching.py        unit tests for the engine
  test_milestone_flow.py  end-to-end API tests
```

## Terms, privacy and consent

`/terms` and `/privacy` are public pages (plain-language template text, have a lawyer review before launch). Sign-up requires agreement, recorded with `terms_accepted_at` and `terms_version`. Set `VITE_CONTACT_EMAIL` on Vercel to show a contact address.

## Couriers and deliveries

A third kind of account, **courier**, carries produce for accepted sales.

- Sign-up asks for a vehicle and the provinces the courier works in (changeable later under *My details*, with an availability switch).
- Once the farmer accepts an enquiry, the farmer or the buyer can **Ask for a courier** on the enquiry card, with a short note (where and when to collect).
- Couriers see a job board of requests where the pickup or drop-off province is one they cover. The board shows only the produce and the districts. The farmer's and buyer's names and the note appear only to the courier who takes the job.
- Steps: requested, taken, collected, delivered. A courier can give a job back before collecting it. Either person can cancel before pickup; cancelling the sale cancels the delivery.
- One courier wins a job even if many press the button at once (one atomic update; `python e2e/courier_race.py URL`). A courier can hold 5 jobs at a time.
- No phone numbers or exact places are stored or shown; emails never contain names, notes or contact details. There is no payment handling and no live tracking.
- Tests: `tests/test_courier.py`, `e2e/courier.py` (real browser, phone and desktop), `e2e/courier_race.py`.

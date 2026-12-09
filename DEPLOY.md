# Putting FarmLink online

FarmLink is made of three parts, and each has a home:

| Part | Where | What it holds |
|---|---|---|
| Website (`frontend/`) | **Vercel** | the pages people see |
| API (`app/`) | **Render** | the rules; one program, built from the `Dockerfile` |
| Database and photos | **Supabase** | PostgreSQL, and a private Storage bucket for pictures |

Do the steps in this order, because each one gives you something the next one needs. Keep a text file
open and paste each value into it as you go. **Never put the secret values (database password, keys) in
GitHub.** They only ever go into the hosting dashboards.

(There is also an all-in-one-server route at the bottom, for later.)

---

## Step 1. Supabase (database + photos)

1. **New project.** Choose the region closest to Zambia that is offered, and set a **database password**.
   Write it down. Use only letters and numbers to avoid trouble with symbols in the address.
2. **Storage, New bucket.** Name it exactly `farmlink-media`. Leave **Public bucket OFF** (private).
3. **Database connection string:** click **Connect** at the top, choose **Session pooler**, copy the string
   (it looks like `postgresql://postgres.PROJECTREF:[YOUR-PASSWORD]@aws-0-REGION.pooler.supabase.com:5432/postgres`).
   Replace `[YOUR-PASSWORD]` with your password. Use the *Session* pooler: Render's free plan cannot use the
   "direct" address, and the *Transaction* pooler (port 6543) is not compatible with this app.
   Save it as **DATABASE_URL**.
4. **Project URL and key:** Settings, **API Keys**. Copy the **Project URL** (`https://xxxx.supabase.co`) and the
   **secret** key (starts `sb_secret_`). If the check in Step 4 fails with that key, use the older
   `service_role` key from the "Legacy API Keys" tab instead. These are your **FARMLINK_SUPABASE_URL** and
   **FARMLINK_SUPABASE_SERVICE_KEY**. The secret key can read everything: it goes on Render only.

You do not create any tables. FarmLink builds them itself when it starts, and it switches on
row level security for all of them, so the public Supabase API key cannot read anyone's data.
Also consider turning the Supabase **Data API** off (Settings, API) since FarmLink never uses it.

## Step 2. Render (the API)

1. **New, Blueprint**, pick the `farmlink-zambia` repository. Render reads `render.yaml`.
2. It asks for the values marked in the file. Fill in:
   - `DATABASE_URL`: from Step 1.3
   - `FARMLINK_SUPABASE_URL` and `FARMLINK_SUPABASE_SERVICE_KEY`: from Step 1.4
   - `FARMLINK_PUBLIC_URL` and `FARMLINK_CORS_ORIGINS`: your Vercel address. You do not have it yet, so
     type a placeholder like `https://placeholder.vercel.app` now and correct it in Step 3.
3. Deploy and wait for the build (several minutes). When it is live, open
   `https://YOUR-SERVICE.onrender.com/health`. You should see `{"status":"ok"}`.
4. Write down the service address. This is **YOUR-SERVICE.onrender.com**.

## Step 3. Vercel (the website)

1. **Add New, Project**, import the `farmlink-zambia` repository.
2. **Root Directory:** `frontend`. Vercel detects Vite (build `npm run build`, output `dist`).
3. **Environment Variable:** `VITE_API_URL` = `https://YOUR-SERVICE.onrender.com/api`
   (the Render address from Step 2.4 with `/api` on the end).
4. Deploy. Note your Vercel address, like `https://farmlink-zambia.vercel.app`.
5. **Back on Render, Environment:** set `FARMLINK_PUBLIC_URL` and `FARMLINK_CORS_ORIGINS` to that exact Vercel
   address (no slash at the end). Render restarts by itself.

4. **Optional:** `VITE_CONTACT_EMAIL` = the address people should write to about their data (shown on the Privacy page; hidden if unset). Add it as a normal (not Secret) variable.

Migrations `0008` (consent columns) and `0009` (couriers and deliveries) run automatically on Render at the next deploy.

If you ever change `VITE_API_URL`, redeploy on Vercel: it is baked in when the site is built.
Vercel "preview" addresses for other branches are different, so they will be blocked by the API on purpose.

## Step 4. Check everything

1. Open the **Render shell** (service, Shell) and run `python -m app.check_storage`. You should see
   `Storage in use: supabase`, then saved, read and deleted all `ok`. If it fails, re-check the Project URL,
   the key (try the legacy `service_role` key), and the bucket name.
2. On your Vercel address: register a farmer, add a harvest **with a photo**, register a buyer in a private
   window, send an enquiry, accept it.
3. In Render, **Manual Deploy, Restart**. Reload the site: the account, harvest and photo must still be there.
4. In Supabase, Table Editor: the tables exist. Storage: the photo is in `farmlink-media/produce/`.
5. Use "Forgot your password?" (see Email below).

**Free plan realities:** Render's free service sleeps after about 15 minutes without visitors, so the first
page after a quiet period takes around a minute ([Render free plan](https://render.com/docs/free)). Supabase free
projects have their own limits, including pausing when unused: check their current rules and open the dashboard
before a demo. Free plans are right for showing it; for real farmers, pay for always-on hosting and backups.

## Email

Without email settings, reset links only appear in Render's logs. For real emails get SMTP details from a mail
provider and add `FARMLINK_SMTP_HOST`, `FARMLINK_SMTP_PORT`, `FARMLINK_SMTP_USER`, `FARMLINK_SMTP_PASSWORD`
and `FARMLINK_MAIL_FROM` on Render.

## Updating

Push to GitHub: Render and Vercel both rebuild by themselves. Database changes apply when the API starts.

## Backups

Supabase free projects may not include backups you can rely on. Before real users: check what your plan
includes, and also take your own copy now and then (Supabase, Database, Backups, or `pg_dump` with the
connection string). A backup you have never restored is a hope, not a backup.

## Before real users

- Test email, backups and a restore.
- Add a short privacy notice explaining what FarmLink stores.
- Keep to **one** API instance: rate limits and locks live inside it (see the README's known gaps).

---

## Other route: one server you control (Docker, automatic HTTPS)

For a pilot where you want everything in one place. You need an Ubuntu server with Docker and a domain.

1. Create the server (Ubuntu 24.04, at least 1 GB of memory), point a domain's `A` record at its IP address.
2. `ssh root@YOUR_SERVER_IP`, then `curl -fsSL https://get.docker.com | sh`
3. `git clone https://YOUR_GITHUB_USER:YOUR_TOKEN@github.com/MizeezoMukonka/farmlink-zambia.git && cd farmlink-zambia`
4. `cp .env.example .env`, then `nano .env`: set `DOMAIN`, `FARMLINK_PUBLIC_URL`, `POSTGRES_PASSWORD` and
   `FARMLINK_SECRET_KEY` (make both with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`).
   Leave the Supabase and CORS lines empty: this setup keeps the database and photos on the server's disk.
5. `docker compose up -d --build`, then open `https://YOUR_DOMAIN`.
6. Update with `git pull && docker compose up -d --build`. Back up with
   `docker compose exec -T db pg_dump -U farmlink farmlink | gzip > farmlink-$(date +%F).sql.gz` and copy the
   photo volume too.

# Putting FarmLink online

FarmLink runs as **one program** (`app.server`): it serves the website and the API, and keeps its
data in PostgreSQL. Two ways to host it. Pick one.

| | A. Your own small server (recommended) | B. Render free plan (demo only) |
|---|---|---|
| Cost | a small virtual server, a few US dollars a month (check current prices) | free |
| Photos kept | yes (a disk volume) | **no**, lost whenever it restarts |
| Database kept | yes, plus you make backups | **expires after 30 days** |
| Site speed | always on | sleeps after 15 minutes idle, about a minute to wake |
| Good for | a pilot with real farmers | showing it to someone this week |

Before either: push the code to GitHub, and read "Before real users" at the bottom.

---

## A. Your own server (Docker, automatic HTTPS)

You need a server running Ubuntu with Docker, and a domain name. A domain costs about the same per
year as a server per month. Pick a data centre close to Zambia (Johannesburg if your provider has one).

1. **Create the server** (Ubuntu 24.04, at least 1 GB of memory). Note its IP address.
2. **Point your domain at it:** in your domain's DNS settings add an `A` record, name `@` (or a
   subdomain like `app`), value = the server's IP address. Wait a few minutes.
3. **Log in and install Docker:**
   ```bash
   ssh root@YOUR_SERVER_IP
   curl -fsSL https://get.docker.com | sh
   ```
4. **Get the code** (the repository is private, so use a GitHub token with read access to it):
   ```bash
   git clone https://YOUR_GITHUB_USER:YOUR_TOKEN@github.com/MizeezoMukonka/farmlink-zambia.git
   cd farmlink-zambia
   ```
5. **Fill in the settings:**
   ```bash
   cp .env.example .env
   nano .env
   ```
   Set `DOMAIN`, `FARMLINK_PUBLIC_URL` (`https://` plus the domain), `POSTGRES_PASSWORD` and
   `FARMLINK_SECRET_KEY`. Make the two secrets with
   `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep `.env` private. Never commit it.
6. **Start it:**
   ```bash
   docker compose up -d --build
   docker compose logs -f app      # look for "Application startup complete", then press Ctrl+C
   ```
   Open `https://YOUR_DOMAIN`. The first start takes a few minutes (building, then getting the HTTPS certificate).
7. **Check it works:** register a farmer, add a harvest with a photo, then run `docker compose restart`
   and confirm the photo and account are still there.

**Updating** after you push new code:
```bash
cd farmlink-zambia && git pull && docker compose up -d --build
```
Database changes apply by themselves when the app starts.

**Backups** (do this before real users arrive, and test restoring once):
```bash
docker compose exec -T db pg_dump -U farmlink farmlink | gzip > farmlink-$(date +%F).sql.gz
docker run --rm -v farmlink-zambia_uploads:/d -v "$PWD":/b alpine tar czf /b/uploads-$(date +%F).tgz -C /d .
```
Copy the two files somewhere that is not this server. Schedule the first command daily with `crontab -e`.

**Look at the logs / restart:** `docker compose logs app`, `docker compose restart app`.

---

## B. Render free plan (a demo you can show this week)

1. Create an account at render.com and connect your GitHub.
2. **New, Blueprint**, choose the `farmlink-zambia` repository. Render reads `render.yaml` and creates the web service and a free database.
3. When it asks for `FARMLINK_PUBLIC_URL`, type your site's address (shown on the service page, like `https://farmlink.onrender.com`). Deploy.
4. The first build takes several minutes. Open the address. The first visit after idle takes about a minute.

Remember: photos disappear on restart and the database is deleted after 30 days
([Render free plan limits](https://render.com/docs/free)). Treat everything as a demo.

---

## Email

Both routes work without email (reset links then only appear in the server logs, which does not help real
users). For real emails, get SMTP details from a mail provider and fill the `FARMLINK_SMTP_*` and
`FARMLINK_MAIL_FROM` settings, then restart. Test it: use "Forgot your password?" with your own address.

## Before real users

- Test email, backups and a restore. A backup you have never restored is a hope, not a backup.
- Use a long random `FARMLINK_SECRET_KEY` and keep `.env` out of GitHub (it is already ignored).
- One server process only. Rate limits and locks live inside it (see the README's known gaps).
- Decide who may see the site, and add a short privacy notice explaining what FarmLink stores.

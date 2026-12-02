# Build the website, then run API + website in one small Python image.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 FARMLINK_ENV=production FARMLINK_UPLOAD_DIR=/data/uploads
WORKDIR /srv
COPY requirements.txt requirements-prod.txt ./
RUN pip install -r requirements-prod.txt
COPY alembic.ini ./
COPY app ./app
COPY migrations ./migrations
COPY --from=web /web/dist ./frontend/dist
# Run as an ordinary user; uploaded photos live in /data (mount a volume there to keep them).
RUN useradd --create-home farm && mkdir -p /data/uploads && chown -R farm /data
USER farm
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os, urllib.request as u; u.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/health')"
# --proxy-headers so each visitor's real address reaches the rate limits (the proxy in front is trusted).
CMD ["sh", "-c", "uvicorn app.server:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]

"""Production entry point: one process serves the website and the API.

    uvicorn app.server:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips "*"

The API lives under /api (the same address the web app already uses in development) and the
built web app (frontend/dist) is served for every other address, so there is nothing else to host
and no cross-site settings to get wrong. In development keep using `app.main:app` and `npm run dev`.
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .main import app as api
from .migrate import upgrade_to_head

DIST = Path(os.environ.get("FARMLINK_WEB_DIR", Path(__file__).resolve().parent.parent / "frontend" / "dist")).resolve()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    upgrade_to_head()  # a mounted app's own start-up does not run, so do it here
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}  # for the hosting provider's health check


app.mount("/api", api)

if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        """Files that exist are served as they are; every other address gets the app, which routes itself."""
        target = (DIST / path).resolve()
        if path and target.is_file() and DIST in target.parents:
            return FileResponse(target)
        if path.startswith("api/") or path.startswith("assets/"):
            return JSONResponse({"detail": "Not found."}, status_code=404)
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})

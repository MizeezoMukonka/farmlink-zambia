from contextlib import asynccontextmanager

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import models  # noqa: F401  (registers the tables)
from .middleware import SafetyMiddleware
from .migrate import upgrade_to_head
from .security import PRODUCTION
from .routers import auth, deliveries, enquiries, public, harvests, locations, market, marketplace, nearby, profiles
from .services import DomainError


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema changes are tracked as Alembic migrations (see migrations/).
    upgrade_to_head()
    yield


app = FastAPI(
    title="FarmLink Zambia API",
    version="0.1.0",
    description="Harvest planning and market matching to reduce post-harvest food loss.",
    lifespan=lifespan,
    # The interactive API pages help developers and are not needed in production.
    docs_url=None if PRODUCTION else "/docs",
    redoc_url=None if PRODUCTION else "/redoc",
    openapi_url=None if PRODUCTION else "/openapi.json",
)
app.add_middleware(SafetyMiddleware)


# The React app talks to /api through the Vite dev proxy, so CORS is only needed
# when the front end is hosted on a different address from the API. Set
# FARMLINK_CORS_ORIGINS to a comma-separated list, e.g. https://farmlink.example.
_origins = [o.strip() for o in os.environ.get("FARMLINK_CORS_ORIGINS", "").split(",") if o.strip()]
if _origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(harvests.router)
app.include_router(market.router)
app.include_router(profiles.router)
app.include_router(locations.router)
app.include_router(nearby.router)
app.include_router(marketplace.router)
app.include_router(enquiries.router)
app.include_router(deliveries.router)
app.include_router(public.router)

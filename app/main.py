from contextlib import asynccontextmanager

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import models  # noqa: F401  (registers the tables)
from .database import Base, engine
from .routers import auth, harvests, market
from .services import DomainError


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Simple table creation for the MVP. Move to Alembic migrations before
    # the first real deployment so schema changes are tracked.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="FarmLink Zambia API",
    version="0.1.0",
    description="Harvest planning and market matching to reduce post-harvest food loss.",
    lifespan=lifespan,
)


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

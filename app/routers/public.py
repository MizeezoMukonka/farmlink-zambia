"""Produce anyone can browse without an account, so a visitor can see what FarmLink offers.

Only a short, fixed set of fields is shown (see PublicProduceOut). Seller pictures, profiles,
distances and enquiries all need an account.
"""

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from .. import catalog, throttle
from ..database import get_db
from ..models import HarvestPlan
from ..schemas import MarketListingOut, PublicProduceOut, PublicPageOut
from ..services import DomainError
from .marketplace import _card, collect_cards

router = APIRouter(prefix="/public", tags=["public"])

PublicSort = Literal["newest", "price_low", "price_high", "ready_soon"]


def _visitor(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _public(c: MarketListingOut) -> PublicProduceOut:
    return PublicProduceOut(
        id=c.id,
        crop=c.crop,
        category=c.category,
        description=c.description,
        quality=c.quality,
        available_quantity=c.available_quantity,
        unit=c.unit,
        price=c.price,
        currency=c.currency,
        minimum_order=c.minimum_order,
        expected_date=c.expected_date,
        status=c.status,
        images=c.images,
        updated_at=c.updated_at,
        seller_name=c.seller.name,
        province=c.seller.province,
        district=c.seller.district,
    )


@router.get("/listings", response_model=PublicPageOut)
def public_listings(
    request: Request,
    q: str | None = Query(default=None, max_length=60),
    category: str | None = None,
    farm_province: str | None = Query(default=None, max_length=40),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    sort: PublicSort = "newest",
    limit: int = Query(default=12, ge=1, le=24),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    throttle.check_public(_visitor(request))
    if category is not None and category not in catalog.CATEGORIES:
        raise DomainError(422, "Please choose a category from the list.")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise DomainError(422, "The lowest price is above the highest price.")
    cards = collect_cards(
        db, q=q, category=category, min_price=min_price, max_price=max_price,
        availability="available", farm_province=farm_province, sort=sort,
    )
    return PublicPageOut(results=[_public(c) for c in cards[offset : offset + limit]], total=len(cards))


@router.get("/listings/{listing_id}", response_model=PublicProduceOut)
def public_listing(listing_id: int, request: Request, db: Session = Depends(get_db)):
    from datetime import date

    from .. import listings

    throttle.check_public(_visitor(request))
    h = db.get(HarvestPlan, listing_id)
    if h is None:
        raise HTTPException(404, "Listing not found.")
    return _public(_card(h, listings.committed_map(db), None, date.today()))

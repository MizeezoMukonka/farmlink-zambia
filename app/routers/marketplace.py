from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import catalog, geo, listings
from ..database import get_db
from ..deps import current_user
from ..models import HarvestPlan, User
from ..schemas import CatalogOut, MarketListingOut, MarketPageOut, OptionOut, SellerOut
from ..services import DomainError
from .nearby import search_origin

router = APIRouter(tags=["marketplace"])

Sort = Literal["newest", "price_low", "price_high", "ready_soon", "nearest"]


@router.get("/catalog", response_model=CatalogOut)
def get_catalog():
    """Categories and units for the forms. Public, static data."""
    return CatalogOut(
        currency=catalog.CURRENCY,
        categories=[OptionOut(value=k, label=v) for k, v in catalog.CATEGORIES.items()],
        units=[OptionOut(value=k, label=v) for k, v in catalog.UNITS.items()],
        crop_categories=catalog.CROP_CATEGORY,
    )


def _seller(farmer: User) -> SellerOut:
    pl = farmer.place
    return SellerOut(
        id=farmer.id,
        name=farmer.name,
        picture_url=farmer.picture_url,
        location=farmer.location,
        province=pl.province if pl else None,
        district=pl.district if pl else None,
        verification_status=farmer.profile.verification_status if farmer.profile else "unverified",
    )


def _point(farmer: User):
    """A coarse position (never the exact GPS point) for distances shown to others."""
    pl = farmer.place
    return geo.public_point(pl.province, pl.district, pl.latitude, pl.longitude) if pl else None


def _card(h: HarvestPlan, committed, origin, today: date) -> MarketListingOut:
    state, available = listings.state_of(h, committed, today)
    return MarketListingOut(
        id=h.id,
        crop=h.crop,
        category=h.category,
        description=h.description,
        quality=h.quality,
        quantity=h.quantity_kg,
        available_quantity=available,
        unit=h.unit,
        price=h.asking_price_per_kg,
        currency=h.currency,
        minimum_order=h.minimum_order,
        expected_date=h.expected_date,
        status=state,
        images=h.images,
        created_at=h.created_at,
        updated_at=h.updated_at,
        seller=_seller(h.farmer),
        distance_km=geo.approx_distance_km(origin, _point(h.farmer)),
    )


def collect_cards(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    min_quantity: int | None = None,
    availability: str = "available",
    farm_province: str | None = None,
    farm_district: str | None = None,
    origin=None,
    radius_km: int | None = None,
    sort: str = "newest",
) -> list[MarketListingOut]:
    """Every listing that passes the filters, in order. Shared by the signed-in and the public marketplace."""
    query = select(HarvestPlan)
    term = " ".join((q or "").split()).lower()
    if term:
        query = query.where(HarvestPlan.crop.contains(term, autoescape=True))
    if category:
        query = query.where(HarvestPlan.category == category)
    if min_price is not None:
        query = query.where(HarvestPlan.asking_price_per_kg >= min_price)
    if max_price is not None:
        query = query.where(HarvestPlan.asking_price_per_kg <= max_price)
    rows = db.scalars(query).all()

    committed = listings.committed_map(db)
    today = date.today()
    cards: list[MarketListingOut] = []
    for h in rows:
        card = _card(h, committed, origin, today)
        if availability == "available" and card.status not in ("available", "partially_available"):
            continue
        if min_quantity is not None and card.available_quantity < min_quantity:
            continue
        if farm_province and card.seller.province != farm_province:
            continue
        if farm_district and card.seller.district != farm_district:
            continue
        if radius_km is not None and (card.distance_km is None or card.distance_km > radius_km):
            continue
        cards.append(card)

    if sort == "price_low":
        cards.sort(key=lambda c: (c.price, -c.id))
    elif sort == "price_high":
        cards.sort(key=lambda c: (-c.price, -c.id))
    elif sort == "ready_soon":
        cards.sort(key=lambda c: (c.expected_date, -c.id))
    elif sort == "nearest":
        cards.sort(key=lambda c: (c.distance_km is None, c.distance_km or 0, -c.id))
    else:
        cards.sort(key=lambda c: -c.id)
    return cards


@router.get("/marketplace/listings", response_model=MarketPageOut)
def search_listings(
    q: str | None = Query(default=None, max_length=60, description="Product name"),
    category: str | None = None,
    province: str | None = Query(default=None, max_length=40, description="Search from / filter: province"),
    district: str | None = Query(default=None, max_length=60),
    lat: float | None = None,
    lon: float | None = None,
    radius_km: int | None = Query(default=None, ge=5, le=2000),
    farm_province: str | None = Query(default=None, max_length=40, description="Only farms in this province"),
    farm_district: str | None = Query(default=None, max_length=60, description="Only farms in this district"),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    min_quantity: int | None = Query(default=None, ge=1),
    availability: Literal["available", "all"] = "available",
    sort: Sort = "newest",
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Browse produce for sale. Only public information is returned: never email, phone or exact positions."""
    if category is not None and category not in catalog.CATEGORIES:
        raise DomainError(422, "Please choose a category from the list.")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise DomainError(422, "The lowest price is above the highest price.")

    needs_origin = radius_km is not None or sort == "nearest"
    origin, area = search_origin(user, province, district, lat, lon, required=needs_origin)

    cards = collect_cards(
        db, q=q, category=category, min_price=min_price, max_price=max_price, min_quantity=min_quantity,
        availability=availability, farm_province=farm_province, farm_district=farm_district,
        origin=origin, radius_km=radius_km, sort=sort,
    )

    return MarketPageOut(results=cards[offset : offset + limit], total=len(cards), search_area=area)


@router.get("/marketplace/listings/{listing_id}", response_model=MarketListingOut)
def listing_detail(listing_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = db.get(HarvestPlan, listing_id)
    if h is None:
        raise HTTPException(404, "Listing not found.")
    origin, _ = search_origin(user, None, None, None, None, required=False)
    return _card(h, listings.committed_map(db), origin, date.today())

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .. import geo
from ..database import get_db
from ..deps import current_user
from ..models import CONFIRMED_STATUSES, HarvestPlan, Offer, OfferStatus, Role, User
from ..schemas import NearbyFarmerOut, NearbyOut, NearbyProductOut, SearchAreaOut
from ..services import DomainError, require_role

router = APIRouter(tags=["nearby"])


def _search_origin(buyer: User, province, district, lat, lon):
    """Where to measure from, and a description of it. Returns (point, area)."""
    if lat is not None or lon is not None:
        if lat is None or lon is None:
            raise DomainError(422, "Send both latitude and longitude, or neither.")
        if not geo.in_zambia(lat, lon):
            raise DomainError(422, "That position is not in Zambia. Choose a province and district instead.")
        prov, dist = geo.nearest_district(lat, lon)
        # The exact point is used only for this request and is never stored.
        return geo.snap(lat, lon), SearchAreaOut(province=prov, district=dist, source="device")
    if province or district:
        if province not in geo.provinces() or district not in geo.districts(province or ""):
            raise DomainError(422, "Please choose a province and a district from the list.")
        return geo.district_centre(province, district), SearchAreaOut(province=province, district=district, source="chosen")
    place = buyer.place
    if place is None:
        raise DomainError(422, "Choose where to search from, or save your location on your profile.")
    point = geo.public_point(place.province, place.district, place.latitude, place.longitude)
    return point, SearchAreaOut(province=place.province, district=place.district, source="saved")


@router.get("/farmers/nearby", response_model=NearbyOut)
def nearby_farmers(
    crop: str | None = Query(default=None, max_length=60),
    radius_km: int | None = Query(default=None, ge=5, le=2000),
    province: str | None = Query(default=None, max_length=40),
    district: str | None = Query(default=None, max_length=60),
    lat: float | None = None,
    lon: float | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    buyer: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Farmers with produce still available, closest first.

    With a crop, only farmers growing it appear, and only that produce is listed.
    Distances are approximate (see geo.py); exact positions are never returned.
    """
    require_role(buyer, Role.BUYER)
    origin, area = _search_origin(buyer, province, district, lat, lon)

    # Kilograms already promised on each harvest: confirmed amounts plus unanswered offers.
    committed = dict(
        db.execute(
            select(
                Offer.harvest_id,
                func.sum(
                    case(
                        (Offer.status.in_(CONFIRMED_STATUSES), Offer.quantity_confirmed_kg),
                        (Offer.status == OfferStatus.PENDING, Offer.quantity_offered_kg),
                        else_=0,
                    )
                ),
            ).group_by(Offer.harvest_id)
        ).all()
    )

    query = select(HarvestPlan).where(HarvestPlan.expected_date >= date.today())
    term = " ".join((crop or "").split()).lower()
    if term:
        query = query.where(HarvestPlan.crop.contains(term, autoescape=True))
    harvests = db.scalars(query.order_by(HarvestPlan.expected_date)).all()

    by_farmer: dict[int, list[NearbyProductOut]] = {}
    farmers: dict[int, User] = {}
    for h in harvests:
        available = h.quantity_kg - int(committed.get(h.id) or 0)
        if available <= 0:
            continue
        farmers[h.farmer_id] = h.farmer
        by_farmer.setdefault(h.farmer_id, []).append(
            NearbyProductOut(
                crop=h.crop,
                available_kg=available,
                asking_price_per_kg=h.asking_price_per_kg,
                expected_date=h.expected_date,
            )
        )

    rows: list[NearbyFarmerOut] = []
    unlocated = 0
    for fid, farmer in farmers.items():
        pl = farmer.place
        point = geo.public_point(pl.province, pl.district, pl.latitude, pl.longitude) if pl else None
        distance = geo.approx_distance_km(origin, point)
        if radius_km is not None:
            if distance is None:
                unlocated += 1
                continue
            if distance > radius_km:
                continue
        rows.append(
            NearbyFarmerOut(
                farmer_id=fid,
                name=farmer.name,
                picture_url=farmer.picture_url,
                location=farmer.location,
                province=pl.province if pl else None,
                district=pl.district if pl else None,
                verification_status=farmer.profile.verification_status if farmer.profile else "unverified",
                distance_km=distance,
                products=by_farmer[fid],
            )
        )

    # Closest first; farmers whose location is unknown go last.
    rows.sort(key=lambda r: (r.distance_km is None, r.distance_km or 0, r.name.lower()))
    return NearbyOut(
        results=rows[offset : offset + limit],
        total=len(rows),
        unlocated_count=unlocated,
        search_area=area,
        radius_km=radius_km,
    )

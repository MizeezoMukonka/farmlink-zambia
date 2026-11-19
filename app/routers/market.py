from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import services
from ..database import get_db
from ..deps import current_user
from ..models import DemandListing, Offer, Role, User
from ..schemas import DemandIn, DemandOut, OfferIn, OfferOut, OfferRespondIn

router = APIRouter(tags=["market"])


def _demand_out(db: Session, d: DemandListing) -> DemandOut:
    return DemandOut(
        id=d.id,
        crop=d.crop,
        quantity_kg=d.quantity_kg,
        remaining_kg=services.demand_remaining_kg(db, d),
        price_per_kg=d.price_per_kg,
        needed_by=d.needed_by,
        location=d.location,
        is_open=d.is_open,
        buyer_id=d.buyer_id,
        buyer_name=d.buyer.name,
        buyer_type=d.buyer.buyer_type,
    )


def _offer_out(o: Offer) -> OfferOut:
    return OfferOut(
        id=o.id,
        harvest_id=o.harvest_id,
        demand_id=o.demand_id,
        crop=o.harvest.crop,
        quantity_offered_kg=o.quantity_offered_kg,
        quantity_confirmed_kg=o.quantity_confirmed_kg,
        status=o.status.value,
        farmer_id=o.harvest.farmer_id,
        farmer_name=o.harvest.farmer.name,
        buyer_id=o.demand.buyer_id,
        buyer_name=o.demand.buyer.name,
        buyer_type=o.demand.buyer.buyer_type,
        price_per_kg=o.demand.price_per_kg,
        created_at=o.created_at,
        responded_at=o.responded_at,
    )


# --- demand listings ----------------------------------------------------------


@router.post("/demands", response_model=DemandOut, status_code=201)
def create_demand(body: DemandIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.BUYER)
    if body.needed_by < date.today():
        raise HTTPException(422, "The needed-by date cannot be in the past.")
    demand = DemandListing(buyer_id=user.id, **body.model_dump())
    db.add(demand)
    db.commit()
    db.refresh(demand)
    return _demand_out(db, demand)


@router.get("/demands", response_model=list[DemandOut])
def browse_demands(crop: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Open demand from all buyers. Farmers use this to see what is wanted."""
    stmt = select(DemandListing).where(
        DemandListing.is_open.is_(True), DemandListing.needed_by >= date.today()
    )
    if crop:
        stmt = stmt.where(DemandListing.crop == " ".join(crop.split()).lower())
    rows = db.scalars(stmt.order_by(DemandListing.id.desc())).all()
    return [out for out in (_demand_out(db, d) for d in rows) if out.remaining_kg > 0]


@router.get("/demands/mine", response_model=list[DemandOut])
def my_demands(db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.BUYER)
    rows = db.scalars(
        select(DemandListing).where(DemandListing.buyer_id == user.id).order_by(DemandListing.id.desc())
    ).all()
    return [_demand_out(db, d) for d in rows]


@router.post("/demands/{demand_id}/close", response_model=DemandOut)
def close_demand(demand_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.BUYER)
    demand = db.get(DemandListing, demand_id)
    if demand is None or demand.buyer_id != user.id:
        raise HTTPException(404, "Demand listing not found.")
    demand.is_open = False  # confirmed orders stay as they are
    db.commit()
    return _demand_out(db, demand)


# --- offers -------------------------------------------------------------------


@router.post("/offers", response_model=OfferOut, status_code=201)
def make_offer(body: OfferIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    offer = services.create_offer(db, user, body.harvest_id, body.demand_id, body.quantity_kg)
    return _offer_out(offer)


@router.get("/offers", response_model=list[OfferOut])
def my_offers(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Farmers see offers they sent. Buyers see offers sent to them."""
    return [_offer_out(o) for o in services.offers_for_user(db, user)]


@router.post("/offers/{offer_id}/respond", response_model=OfferOut)
def respond(
    offer_id: int, body: OfferRespondIn, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    offer = services.respond_to_offer(db, user, offer_id, body.accept, body.quantity_kg)
    return _offer_out(offer)


@router.post("/offers/{offer_id}/cancel", response_model=OfferOut)
def cancel(offer_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _offer_out(services.cancel_offer(db, user, offer_id))

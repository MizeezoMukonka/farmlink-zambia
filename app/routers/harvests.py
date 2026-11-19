from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import services
from ..database import get_db
from ..deps import current_user
from ..models import HarvestPlan, Role, User
from ..schemas import (
    DashboardOut,
    HarvestIn,
    HarvestOut,
    HarvestStatusOut,
    StatusOut,
    SuggestionOut,
)

router = APIRouter(tags=["harvests"])


def _own_harvest(db: Session, user: User, harvest_id: int) -> HarvestPlan:
    harvest = db.get(HarvestPlan, harvest_id)
    if harvest is None or harvest.farmer_id != user.id:
        raise HTTPException(404, "Harvest plan not found.")
    return harvest


def _status_out(db: Session, harvest: HarvestPlan) -> HarvestStatusOut:
    status, result, listings = services.harvest_status(db, harvest)

    def suggestions(allocs):
        out = []
        for a in allocs:
            listing = listings[a.demand_id]
            out.append(
                SuggestionOut(
                    demand_id=listing.id,
                    buyer_id=listing.buyer_id,
                    buyer_name=listing.buyer.name,
                    buyer_type=listing.buyer.buyer_type,
                    price_per_kg=listing.price_per_kg,
                    quantity_kg=a.quantity_kg,
                )
            )
        return out

    return HarvestStatusOut(
        harvest=HarvestOut.model_validate(harvest),
        status=StatusOut(**status.__dict__),
        market_suggestions=suggestions(result.market),
        alternative_suggestions=suggestions(result.alternative),
    )


@router.post("/harvests", response_model=HarvestOut, status_code=201)
def create_harvest(body: HarvestIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    if body.expected_date < date.today():
        raise HTTPException(422, "The expected harvest date cannot be in the past.")
    harvest = HarvestPlan(farmer_id=user.id, **body.model_dump())
    db.add(harvest)
    db.commit()
    db.refresh(harvest)
    return harvest


@router.get("/harvests", response_model=list[HarvestOut])
def list_harvests(db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    return db.scalars(
        select(HarvestPlan).where(HarvestPlan.farmer_id == user.id).order_by(HarvestPlan.id.desc())
    ).all()


@router.get("/harvests/{harvest_id}/status", response_model=HarvestStatusOut)
def harvest_status(harvest_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    return _status_out(db, _own_harvest(db, user, harvest_id))


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    harvests = db.scalars(
        select(HarvestPlan).where(HarvestPlan.farmer_id == user.id).order_by(HarvestPlan.id.desc())
    ).all()
    items = [_status_out(db, h) for h in harvests]
    return DashboardOut(
        harvests=items,
        total_expected_kg=sum(i.status.expected_kg for i in items),
        total_confirmed_kg=sum(i.status.confirmed_kg for i in items),
        total_offered_kg=sum(i.status.offered_kg for i in items),
        total_surplus_warning_kg=sum(i.status.surplus_kg for i in items),
        confirmed_to_alternatives_kg=services.confirmed_to_alternatives_kg(db, user.id),
    )

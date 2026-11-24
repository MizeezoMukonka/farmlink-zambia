from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import catalog, listings, media, services
from ..database import get_db
from ..deps import current_user
from ..models import Enquiry, HarvestPlan, Offer, ProduceImage, Role, User
from ..schemas import (
    DashboardOut,
    HarvestIn,
    HarvestOut,
    HarvestStatusOut,
    HarvestUpdate,
    StatusOut,
    SuggestionOut,
)

MAX_PHOTOS = 4

router = APIRouter(tags=["harvests"])


def _own_harvest(db: Session, user: User, harvest_id: int) -> HarvestPlan:
    harvest = db.get(HarvestPlan, harvest_id)
    if harvest is None or harvest.farmer_id != user.id:
        raise HTTPException(404, "Harvest plan not found.")
    return harvest


def harvest_out(db: Session, harvest: HarvestPlan, committed=None) -> HarvestOut:
    """A listing with its worked-out status and what is still available."""
    committed = committed if committed is not None else listings.committed_map(db)
    state, available = listings.state_of(harvest, committed, date.today())
    out = HarvestOut.model_validate(harvest)
    out.status = state
    out.available_quantity = available
    return out


def _status_out(db: Session, harvest: HarvestPlan, committed=None) -> HarvestStatusOut:
    status, result, demand_by_id = services.harvest_status(db, harvest)

    def suggestions(allocs):
        out = []
        for a in allocs:
            listing = demand_by_id[a.demand_id]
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
        harvest=harvest_out(db, harvest, committed),
        status=StatusOut(**status.__dict__),
        market_suggestions=suggestions(result.market),
        alternative_suggestions=suggestions(result.alternative),
    )


@router.post("/harvests", response_model=HarvestOut, status_code=201)
def create_harvest(body: HarvestIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    if body.expected_date < date.today():
        raise HTTPException(422, "The expected harvest date cannot be in the past.")
    data = body.model_dump()
    data["category"] = data["category"] or catalog.guess_category(body.crop)
    harvest = HarvestPlan(farmer_id=user.id, currency=catalog.CURRENCY, **data)
    db.add(harvest)
    db.commit()
    db.refresh(harvest)
    return harvest_out(db, harvest)


@router.get("/harvests", response_model=list[HarvestOut])
def list_harvests(db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    committed = listings.committed_map(db)
    rows = db.scalars(select(HarvestPlan).where(HarvestPlan.farmer_id == user.id).order_by(HarvestPlan.id.desc())).all()
    return [harvest_out(db, h, committed) for h in rows]


@router.get("/harvests/{harvest_id}", response_model=HarvestOut)
def get_harvest(harvest_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    return harvest_out(db, _own_harvest(db, user, harvest_id))


@router.put("/harvests/{harvest_id}", response_model=HarvestOut)
@listings.serialised  # a buyer must not be able to take stock while the farmer lowers the quantity
def update_harvest(harvest_id: int, body: HarvestUpdate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    harvest = _own_harvest(db, user, harvest_id)
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None or k == "minimum_order"}
    confirmed, pending = listings.committed_map(db).get(harvest.id, (0, 0))
    promised = confirmed + pending

    new_crop = changes.get("crop", harvest.crop)
    new_unit = changes.get("unit", harvest.unit)
    if (new_crop != harvest.crop or new_unit != harvest.unit) and promised > 0:
        raise HTTPException(409, "Buyers have offers or enquiries on this listing, so its product and unit cannot change. Cancel those first.")
    if "quantity_kg" in changes and changes["quantity_kg"] < promised:
        raise HTTPException(
            422, f"You have already promised {promised} to buyers, so the quantity cannot go below that."
        )
    if "expected_date" in changes and changes["expected_date"] < date.today():
        raise HTTPException(422, "The expected harvest date cannot be in the past.")
    if new_crop != harvest.crop and "category" not in changes:
        changes["category"] = catalog.guess_category(new_crop)
    quantity = changes.get("quantity_kg", harvest.quantity_kg)
    minimum = changes["minimum_order"] if "minimum_order" in changes else harvest.minimum_order
    if minimum is not None and minimum > quantity:
        raise HTTPException(422, "The minimum order cannot be more than the quantity you have.")

    for key, value in changes.items():
        setattr(harvest, key, value)
    db.commit()
    db.refresh(harvest)
    return harvest_out(db, harvest)


@router.delete("/harvests/{harvest_id}", status_code=204)
@listings.serialised
def delete_harvest(harvest_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    harvest = _own_harvest(db, user, harvest_id)
    if sum(listings.committed_map(db).get(harvest.id, (0, 0))) > 0:
        raise HTTPException(409, "This listing has offers or enquiries that are waiting or agreed. Cancel them first, then delete it.")
    names = [img.filename for img in harvest.images]
    db.execute(delete(Offer).where(Offer.harvest_id == harvest.id))  # only rejected or cancelled ones remain
    db.execute(delete(Enquiry).where(Enquiry.listing_id == harvest.id))  # likewise: live ones block deleting
    db.delete(harvest)
    db.commit()
    for name in names:
        media.delete_produce_photo(name)
    return Response(status_code=204)


# Slightly above the photo limit so multipart framing does not cause false refusals.
_MAX_BODY = media.MAX_UPLOAD_BYTES + 64 * 1024


@router.post("/harvests/{harvest_id}/images", response_model=HarvestOut, status_code=201)
def add_photo(
    harvest_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    services.require_role(user, Role.FARMER)
    harvest = _own_harvest(db, user, harvest_id)
    if len(harvest.images) >= MAX_PHOTOS:
        raise HTTPException(422, f"A listing can have up to {MAX_PHOTOS} photos. Remove one first.")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > _MAX_BODY:
        raise services.DomainError(413, "That photo is too large. Please use one under 2 MB.")
    name = media.save_produce_photo(file.file.read(media.MAX_UPLOAD_BYTES + 1))
    harvest.images.append(ProduceImage(filename=name))
    db.commit()
    db.refresh(harvest)
    return harvest_out(db, harvest)


@router.delete("/harvests/{harvest_id}/images/{image_id}", response_model=HarvestOut)
def remove_photo(harvest_id: int, image_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.FARMER)
    harvest = _own_harvest(db, user, harvest_id)
    image = next((i for i in harvest.images if i.id == image_id), None)
    if image is None:
        raise HTTPException(404, "Photo not found.")
    name = image.filename
    harvest.images.remove(image)
    db.commit()
    media.delete_produce_photo(name)
    db.refresh(harvest)
    return harvest_out(db, harvest)


@router.get("/media/produce/{filename}", include_in_schema=False)
def produce_photo(filename: str):
    """Listing photos are public content and <img> tags cannot send a login token.
    File names are random, and only names this app generated are ever served."""
    path = media.produce_photo_path(filename)
    if path is None:
        raise HTTPException(404, "Photo not found.")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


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
    committed = listings.committed_map(db)
    items = [_status_out(db, h, committed) for h in harvests]
    kg_items = [i for i in items if i.harvest.unit == catalog.MATCHING_UNIT]  # kilograms only, never mixed with heads or bags
    return DashboardOut(
        harvests=items,
        total_expected_kg=sum(i.status.expected_kg for i in kg_items),
        total_confirmed_kg=sum(i.status.confirmed_kg for i in kg_items),
        total_offered_kg=sum(i.status.offered_kg for i in kg_items),
        total_surplus_warning_kg=sum(i.status.surplus_kg for i in kg_items),
        confirmed_to_alternatives_kg=services.confirmed_to_alternatives_kg(db, user.id),
    )

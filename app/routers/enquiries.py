from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import deliveries, enquiries, listings, services
from ..database import get_db
from ..deps import current_user
from ..models import Enquiry, Role, User
from ..schemas import DeliverySummaryOut, EnquiryCountOut, EnquiryIn, EnquiryListingOut, EnquiryOut, EnquiryRespondIn, PartyOut

router = APIRouter(tags=["enquiries"])


def _area(u: User) -> str:
    pl = u.place
    return f"{pl.district}, {pl.province}" if pl else u.location


def _party(u: User) -> PartyOut:
    return PartyOut(
        id=u.id,
        name=u.name,
        picture_url=u.picture_url,
        area=_area(u),
        buyer_type=u.buyer_type if u.role == Role.BUYER else None,
    )


def enquiry_out(e: Enquiry, viewer: User, committed) -> EnquiryOut:
    h = e.listing
    state, _ = listings.state_of(h, committed, date.today())
    d = deliveries.latest(e)
    return EnquiryOut(
        id=e.id,
        status=e.status.value,
        quantity=e.quantity,
        unit=h.unit,
        message=e.message,
        response=e.response,
        proposed_price=e.proposed_price,
        estimated_total=h.asking_price_per_kg * e.quantity,
        currency=h.currency,
        created_at=e.created_at,
        updated_at=e.updated_at,
        responded_at=e.responded_at,
        listing=EnquiryListingOut(
            id=h.id,
            crop=h.crop,
            unit=h.unit,
            price=h.asking_price_per_kg,
            currency=h.currency,
            status=state,
            image_url=h.images[0].url if h.images else None,
        ),
        buyer=_party(e.buyer),
        seller=_party(h.farmer),
        unread=viewer.id == e.buyer_id and not e.buyer_seen,
        delivery=None
        if d is None
        else DeliverySummaryOut(
            id=d.id,
            status=d.status.value,
            courier_id=d.courier_id,
            courier_name=d.courier.name if d.courier else None,
            vehicle=d.courier.courier_profile.vehicle if d.courier and d.courier.courier_profile else None,
        ),
    )


def _one(db: Session, e: Enquiry, user: User) -> EnquiryOut:
    return enquiry_out(e, user, listings.committed_map(db))


@router.post("/enquiries", response_model=EnquiryOut, status_code=201)
def send_enquiry(body: EnquiryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _one(db, enquiries.create(db, user, body.listing_id, body.quantity, body.message, body.proposed_price), user)


@router.get("/enquiries", response_model=list[EnquiryOut])
def my_enquiries(
    status: Literal["pending", "accepted", "rejected", "cancelled", "completed"] | None = None,
    listing_id: int | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Farmers see enquiries on their listings. Buyers see the ones they sent. Newest first."""
    if user.role == Role.COURIER:
        return []
    if user.role == Role.FARMER:
        stmt = enquiries.listing_of_farmer(db, user, listing_id)
    else:
        stmt = select(Enquiry).where(Enquiry.buyer_id == user.id)
        if listing_id:
            stmt = stmt.where(Enquiry.listing_id == listing_id)
    if status:
        stmt = stmt.where(Enquiry.status == status)
    rows = db.scalars(stmt.order_by(Enquiry.id.desc()).limit(limit).offset(offset)).all()
    committed = listings.committed_map(db)
    return [enquiry_out(e, user, committed) for e in rows]


# Fixed paths come before /enquiries/{id} so "count" is never read as an id.
@router.get("/enquiries/count", response_model=EnquiryCountOut)
def count(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return EnquiryCountOut(count=enquiries.waiting_count(db, user))


@router.post("/enquiries/seen", response_model=EnquiryCountOut)
def seen(db: Session = Depends(get_db), user: User = Depends(current_user)):
    services.require_role(user, Role.BUYER)
    enquiries.mark_seen(db, user)
    return EnquiryCountOut(count=0)


@router.get("/enquiries/{enquiry_id}", response_model=EnquiryOut)
def get_enquiry(enquiry_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _one(db, enquiries.get(db, user, enquiry_id), user)


@router.post("/enquiries/{enquiry_id}/respond", response_model=EnquiryOut)
def respond(enquiry_id: int, body: EnquiryRespondIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _one(db, enquiries.respond(db, user, enquiry_id, body.action == "accept", body.note), user)


@router.post("/enquiries/{enquiry_id}/cancel", response_model=EnquiryOut)
def cancel(enquiry_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _one(db, enquiries.cancel(db, user, enquiry_id), user)


@router.post("/enquiries/{enquiry_id}/complete", response_model=EnquiryOut)
def complete(enquiry_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _one(db, enquiries.complete(db, user, enquiry_id), user)

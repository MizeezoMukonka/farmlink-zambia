"""Rules for purchase enquiries. Routers stay thin; every rule lives here."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import deliveries, listings, mailer
from .models import Enquiry, EnquiryStatus, HarvestPlan, Role, User
from .services import DomainError, require_role

MAX_OPEN_PER_BUYER = 20  # stops one account flooding farmers with requests
LIVE = (EnquiryStatus.PENDING, EnquiryStatus.ACCEPTED)


def _tell(user: User, enquiry: Enquiry, subject: str, line: str) -> None:
    """Email one of the two people about an enquiry. Contact details are never included."""
    mailer.notify(user, subject, f"{line}\n\nProduce: {enquiry.listing.crop}, {enquiry.quantity} {enquiry.listing.unit}.")


def _now() -> datetime:
    return datetime.now(UTC)


@listings.serialised
def create(db: Session, buyer: User, listing_id: int, quantity: int, message: str, proposed_price=None) -> Enquiry:
    require_role(buyer, Role.BUYER)
    listings.lock_rows(db, harvest_id=listing_id)
    listing = db.get(HarvestPlan, listing_id)
    if listing is None:
        raise DomainError(404, "Listing not found.")
    status, available = listings.state_of(listing, listings.committed_map(db), date.today())
    if status in ("sold", "expired", "reserved"):
        why = {
            "sold": "has been sold",
            "expired": "is past its ready date",
            "reserved": "is fully reserved by other buyers",
        }[status]
        raise DomainError(409, f"This listing {why}, so it cannot take new enquiries.")
    if quantity > available:
        raise DomainError(400, f"Only {available} {listing.unit} of this listing is still available.")
    if listing.minimum_order and quantity < listing.minimum_order:
        raise DomainError(400, f"The smallest order for this listing is {listing.minimum_order} {listing.unit}.")
    if db.scalar(
        select(Enquiry.id).where(
            Enquiry.listing_id == listing_id,
            Enquiry.buyer_id == buyer.id,
            Enquiry.status == EnquiryStatus.PENDING,
        )
    ):
        raise DomainError(409, "You already have an enquiry waiting on this listing. Cancel it first to send a new one.")
    open_count = db.scalar(
        select(func.count()).select_from(Enquiry).where(Enquiry.buyer_id == buyer.id, Enquiry.status == EnquiryStatus.PENDING)
    )
    if open_count >= MAX_OPEN_PER_BUYER:
        raise DomainError(409, f"You have {MAX_OPEN_PER_BUYER} enquiries waiting for answers. Wait for replies or cancel some first.")
    enquiry = Enquiry(listing_id=listing_id, buyer_id=buyer.id, quantity=quantity, message=message, proposed_price=proposed_price)
    db.add(enquiry)
    db.commit()
    db.refresh(enquiry)
    _tell(listing.farmer, enquiry, "New enquiry on FarmLink", f"{buyer.name} would like to buy your produce.")
    return enquiry


def _visible(db: Session, user: User, enquiry_id: int) -> Enquiry:
    """An enquiry is visible only to its buyer and to the farmer who owns the listing."""
    e = db.get(Enquiry, enquiry_id)
    if e is None or user.id not in (e.buyer_id, e.listing.farmer_id):
        raise DomainError(404, "Enquiry not found.")
    return e


def get(db: Session, user: User, enquiry_id: int) -> Enquiry:
    return _visible(db, user, enquiry_id)


def listing_of_farmer(db: Session, farmer: User, listing_id: int | None):
    return select(Enquiry).join(HarvestPlan, Enquiry.listing_id == HarvestPlan.id).where(
        HarvestPlan.farmer_id == farmer.id, *([Enquiry.listing_id == listing_id] if listing_id else [])
    )


def respond(db: Session, farmer: User, enquiry_id: int, accept: bool, note: str) -> Enquiry:
    require_role(farmer, Role.FARMER)
    e = _visible(db, farmer, enquiry_id)
    if e.listing.farmer_id != farmer.id:
        raise DomainError(404, "Enquiry not found.")
    if e.status != EnquiryStatus.PENDING:
        raise DomainError(409, f"This enquiry is already {e.status.value}.")
    e.status = EnquiryStatus.ACCEPTED if accept else EnquiryStatus.REJECTED
    e.response = note
    e.responded_at = _now()
    e.buyer_seen = False
    db.commit()
    db.refresh(e)
    word = "accepted" if accept else "declined"
    _tell(e.buyer, e, f"Your enquiry was {word}", f"{farmer.name} {word} your enquiry. Open FarmLink to read their note.")
    return e


def cancel(db: Session, user: User, enquiry_id: int) -> Enquiry:
    e = _visible(db, user, enquiry_id)
    is_buyer = user.id == e.buyer_id
    if is_buyer and e.status not in LIVE:
        raise DomainError(409, f"This enquiry is already {e.status.value}.")
    if not is_buyer and e.status != EnquiryStatus.ACCEPTED:
        raise DomainError(409, "Farmers answer a waiting enquiry by declining it. Only an accepted one can be cancelled.")
    e.status = EnquiryStatus.CANCELLED
    e.buyer_seen = is_buyer  # the buyer cancelled it themselves, so there is nothing new for them
    db.commit()
    db.refresh(e)
    deliveries.cancel_for_enquiry(db, e, "The sale it was for was cancelled.", skip=user.id)
    if is_buyer:
        _tell(e.listing.farmer, e, "An enquiry was cancelled", f"{e.buyer.name} cancelled their enquiry.")
    else:
        _tell(e.buyer, e, "An accepted enquiry was cancelled", f"{e.listing.farmer.name} cancelled the accepted enquiry.")
    return e


def complete(db: Session, farmer: User, enquiry_id: int) -> Enquiry:
    require_role(farmer, Role.FARMER)
    e = _visible(db, farmer, enquiry_id)
    if e.listing.farmer_id != farmer.id:
        raise DomainError(404, "Enquiry not found.")
    if e.status != EnquiryStatus.ACCEPTED:
        raise DomainError(409, "Only an accepted enquiry can be marked as completed.")
    e.status = EnquiryStatus.COMPLETED
    e.buyer_seen = False
    db.commit()
    db.refresh(e)
    _tell(e.buyer, e, "Sale marked as completed", f"{farmer.name} marked your sale as completed.")
    return e


def waiting_count(db: Session, user: User) -> int:
    """The number shown on the Enquiries tab: new requests for a farmer, unread replies for a buyer."""
    if user.role == Role.FARMER:
        stmt = select(func.count()).select_from(Enquiry).join(HarvestPlan, Enquiry.listing_id == HarvestPlan.id).where(
            HarvestPlan.farmer_id == user.id, Enquiry.status == EnquiryStatus.PENDING
        )
    else:
        stmt = select(func.count()).select_from(Enquiry).where(Enquiry.buyer_id == user.id, Enquiry.buyer_seen.is_(False))
    return db.scalar(stmt) or 0


def mark_seen(db: Session, buyer: User) -> None:
    for e in db.scalars(select(Enquiry).where(Enquiry.buyer_id == buyer.id, Enquiry.buyer_seen.is_(False))):
        e.buyer_seen = True
    db.commit()

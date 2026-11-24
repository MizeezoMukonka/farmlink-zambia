"""Rules for marketplace listings (a farmer's harvest plan with its marketplace details)."""

from __future__ import annotations

import functools
import threading
from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .models import CONFIRMED_STATUSES, DemandListing, Enquiry, EnquiryStatus, HarvestPlan, Offer, OfferStatus


def committed_map(db: Session) -> dict[int, tuple[int, int]]:
    """{harvest_id: (confirmed, pending)}: quantity already agreed, and asked for or offered but unanswered."""
    confirmed = case((Offer.status.in_(CONFIRMED_STATUSES), Offer.quantity_confirmed_kg), else_=0)
    pending = case((Offer.status == OfferStatus.PENDING, Offer.quantity_offered_kg), else_=0)
    rows = db.execute(
        select(Offer.harvest_id, func.sum(confirmed), func.sum(pending)).group_by(Offer.harvest_id)
    ).all()
    out = {hid: (int(c or 0), int(p or 0)) for hid, c, p in rows}
    # Enquiries hold quantity too: accepted or completed ones are agreed sales, pending ones are waiting.
    agreed = case((Enquiry.status.in_((EnquiryStatus.ACCEPTED, EnquiryStatus.COMPLETED)), Enquiry.quantity), else_=0)
    waiting = case((Enquiry.status == EnquiryStatus.PENDING, Enquiry.quantity), else_=0)
    for hid, c, p in db.execute(select(Enquiry.listing_id, func.sum(agreed), func.sum(waiting)).group_by(Enquiry.listing_id)):
        oc, op_ = out.get(hid, (0, 0))
        out[hid] = (oc + int(c or 0), op_ + int(p or 0))
    return out


def derive_status(quantity: int, confirmed: int, pending: int, expected_date: date, today: date) -> str:
    """Status is always worked out from the real numbers, so it can never disagree with them."""
    if confirmed >= quantity:
        return "sold"
    if expected_date < today:
        return "expired"
    if confirmed + pending >= quantity:
        return "reserved"
    if confirmed + pending > 0:
        return "partially_available"
    return "available"


def state_of(h: HarvestPlan, committed: dict[int, tuple[int, int]], today: date) -> tuple[str, int]:
    """(status, available quantity) of a listing."""
    confirmed, pending = committed.get(h.id, (0, 0))
    return (
        derive_status(h.quantity_kg, confirmed, pending, h.expected_date, today),
        max(h.quantity_kg - confirmed - pending, 0),
    )


# --- never promise the same produce twice ------------------------------------------------
#
# "Check how much is left, then take some" is a race: two buyers can both see 500 kg free and both
# take 400. Every operation that does this runs one at a time (this lock, which covers one server
# process, which is how the SQLite pilot runs) and also locks the database rows it checks (a no-op on
# SQLite, and what makes PostgreSQL safe across several servers).

_write_lock = threading.RLock()


def serialised(fn):
    """Run a check-then-write operation by itself, never alongside another one."""

    @functools.wraps(fn)
    def inner(*args, **kwargs):
        with _write_lock:
            return fn(*args, **kwargs)

    return inner


def lock_rows(db: Session, harvest_id: int | None = None, demand_id: int | None = None) -> None:
    """Hold the database rows whose free quantity is about to be checked, until the transaction ends."""
    if harvest_id is not None:
        db.execute(select(HarvestPlan.id).where(HarvestPlan.id == harvest_id).with_for_update())
    if demand_id is not None:
        db.execute(select(DemandListing.id).where(DemandListing.id == demand_id).with_for_update())

"""Rules for marketplace listings (a farmer's harvest plan with its marketplace details)."""

from __future__ import annotations

from datetime import date

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .models import CONFIRMED_STATUSES, HarvestPlan, Offer, OfferStatus


def committed_map(db: Session) -> dict[int, tuple[int, int]]:
    """{harvest_id: (confirmed, pending)}: quantity already agreed, and offered but unanswered."""
    confirmed = case((Offer.status.in_(CONFIRMED_STATUSES), Offer.quantity_confirmed_kg), else_=0)
    pending = case((Offer.status == OfferStatus.PENDING, Offer.quantity_offered_kg), else_=0)
    rows = db.execute(
        select(Offer.harvest_id, func.sum(confirmed), func.sum(pending)).group_by(Offer.harvest_id)
    ).all()
    return {hid: (int(c or 0), int(p or 0)) for hid, c, p in rows}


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

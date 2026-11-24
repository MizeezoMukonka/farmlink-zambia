"""Business rules. Routers stay thin and call into here.

Key rule: only a buyer's acceptance creates a *confirmed* quantity. Matching
suggestions and unanswered offers never count as confirmed or as saved produce.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import catalog, listings, matching
from .models import (
    CONFIRMED_STATUSES,
    DemandListing,
    Enquiry,
    EnquiryStatus,
    HarvestPlan,
    Offer,
    OfferStatus,
    Role,
    User,
)


class DomainError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


# --- quantity helpers ---------------------------------------------------------


def _enquiry_qty(db: Session, harvest_id: int, statuses) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(Enquiry.quantity), 0)).where(
            Enquiry.listing_id == harvest_id, Enquiry.status.in_(statuses)
        )
    )


def confirmed_kg_for_harvest(db: Session, harvest_id: int) -> int:
    """Agreed quantity: confirmed offers plus accepted or completed enquiries."""
    offers = db.scalar(
        select(func.coalesce(func.sum(Offer.quantity_confirmed_kg), 0)).where(
            Offer.harvest_id == harvest_id, Offer.status.in_(CONFIRMED_STATUSES)
        )
    )
    return offers + _enquiry_qty(db, harvest_id, (EnquiryStatus.ACCEPTED, EnquiryStatus.COMPLETED))


def pending_kg_for_harvest(db: Session, harvest_id: int) -> int:
    """Waiting quantity: unanswered offers plus unanswered enquiries."""
    offers = db.scalar(
        select(func.coalesce(func.sum(Offer.quantity_offered_kg), 0)).where(
            Offer.harvest_id == harvest_id, Offer.status == OfferStatus.PENDING
        )
    )
    return offers + _enquiry_qty(db, harvest_id, (EnquiryStatus.PENDING,))


def confirmed_kg_for_demand(db: Session, demand_id: int) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(Offer.quantity_confirmed_kg), 0)).where(
            Offer.demand_id == demand_id, Offer.status.in_(CONFIRMED_STATUSES)
        )
    )


def demand_remaining_kg(db: Session, demand: DemandListing) -> int:
    return max(0, demand.quantity_kg - confirmed_kg_for_demand(db, demand.id))


# --- accounts -----------------------------------------------------------------


def require_role(user: User, role: Role) -> None:
    if user.role != role:
        raise DomainError(403, f"Only {role.value}s can do this.")


# --- harvest status -----------------------------------------------------------


def open_demands_for_crop(db: Session, crop: str) -> list[tuple[DemandListing, int]]:
    """Open, unexpired listings for a crop, with their remaining quantity."""
    listings = db.scalars(
        select(DemandListing).where(
            DemandListing.crop == crop,
            DemandListing.is_open.is_(True),
            DemandListing.needed_by >= date.today(),
        )
    ).all()
    out = []
    for listing in listings:
        remaining = demand_remaining_kg(db, listing)
        if remaining > 0:
            out.append((listing, remaining))
    return out


def harvest_status(db: Session, harvest: HarvestPlan):
    """Return (HarvestStatus, MatchResult, {demand_id: DemandListing}).

    Buyers' demands are in kilograms, so produce sold by another unit (bags, heads) is not matched."""
    demands = open_demands_for_crop(db, harvest.crop) if harvest.unit == catalog.MATCHING_UNIT else []
    by_id = {listing.id: listing for listing, _ in demands}
    engine_input = [
        matching.Demand(
            id=listing.id,
            buyer_type=listing.buyer.buyer_type,
            remaining_kg=remaining,
            price_per_kg=listing.price_per_kg,
        )
        for listing, remaining in demands
    ]
    status, result = matching.build_status(
        expected_kg=harvest.quantity_kg,
        confirmed_kg=confirmed_kg_for_harvest(db, harvest.id),
        offered_kg=pending_kg_for_harvest(db, harvest.id),
        demands=engine_input,
    )
    return status, result, by_id


# --- offers -------------------------------------------------------------------


@listings.serialised
def create_offer(db: Session, farmer: User, harvest_id: int, demand_id: int, quantity_kg: int) -> Offer:
    require_role(farmer, Role.FARMER)
    listings.lock_rows(db, harvest_id, demand_id)
    harvest = db.get(HarvestPlan, harvest_id)
    if harvest is None or harvest.farmer_id != farmer.id:
        raise DomainError(404, "Harvest plan not found.")
    if harvest.unit != catalog.MATCHING_UNIT:
        raise DomainError(409, "Offers work for produce sold by the kilogram. This listing is sold by the " + harvest.unit + ".")
    demand = db.get(DemandListing, demand_id)
    if demand is None:
        raise DomainError(404, "Demand listing not found.")
    if not demand.is_open or demand.needed_by < date.today():
        raise DomainError(409, "This demand listing is closed.")
    if demand.crop != harvest.crop:
        raise DomainError(400, "The buyer wants a different crop from this harvest plan.")

    duplicate = db.scalar(
        select(Offer.id).where(
            Offer.harvest_id == harvest_id,
            Offer.demand_id == demand_id,
            Offer.status == OfferStatus.PENDING,
        )
    )
    if duplicate:
        raise DomainError(409, "You already have a pending offer to this buyer for this harvest.")

    available = (
        harvest.quantity_kg
        - confirmed_kg_for_harvest(db, harvest_id)
        - pending_kg_for_harvest(db, harvest_id)
    )
    if quantity_kg > available:
        raise DomainError(400, f"Only {available} kg of this harvest is still uncommitted.")
    remaining = demand_remaining_kg(db, demand)
    if quantity_kg > remaining:
        raise DomainError(400, f"The buyer only has {remaining} kg of demand left.")

    offer = Offer(harvest_id=harvest_id, demand_id=demand_id, quantity_offered_kg=quantity_kg)
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return offer


@listings.serialised
def respond_to_offer(
    db: Session, buyer: User, offer_id: int, accept: bool, quantity_kg: int | None
) -> Offer:
    require_role(buyer, Role.BUYER)
    offer = db.get(Offer, offer_id)
    if offer is not None:
        listings.lock_rows(db, offer.harvest_id, offer.demand_id)
        db.refresh(offer)
    if offer is None or offer.demand.buyer_id != buyer.id:
        raise DomainError(404, "Offer not found.")
    if offer.status != OfferStatus.PENDING:
        raise DomainError(409, f"This offer is already {offer.status.value}.")

    if not accept:
        if quantity_kg is not None:
            raise DomainError(400, "Do not give a quantity when rejecting an offer.")
        offer.status = OfferStatus.REJECTED
    else:
        quantity = quantity_kg if quantity_kg is not None else offer.quantity_offered_kg
        if quantity > offer.quantity_offered_kg:
            raise DomainError(400, "You cannot accept more than was offered.")
        remaining = demand_remaining_kg(db, offer.demand)
        if quantity > remaining:
            raise DomainError(400, f"Your listing only has {remaining} kg of demand left.")
        offer.quantity_confirmed_kg = quantity
        offer.status = (
            OfferStatus.ACCEPTED
            if quantity == offer.quantity_offered_kg
            else OfferStatus.PARTIALLY_ACCEPTED
        )
    offer.responded_at = datetime.now(UTC)
    db.commit()
    db.refresh(offer)
    return offer


def cancel_offer(db: Session, user: User, offer_id: int) -> Offer:
    offer = db.get(Offer, offer_id)
    if offer is None:
        raise DomainError(404, "Offer not found.")
    if user.id not in (offer.harvest.farmer_id, offer.demand.buyer_id):
        raise DomainError(404, "Offer not found.")
    if offer.status not in (OfferStatus.PENDING, *CONFIRMED_STATUSES):
        raise DomainError(409, f"A {offer.status.value} offer cannot be cancelled.")
    # The quantity is released automatically: only pending and confirmed
    # statuses are counted when working out what is still available.
    offer.status = OfferStatus.CANCELLED
    offer.responded_at = datetime.now(UTC)
    db.commit()
    db.refresh(offer)
    return offer


def offers_for_user(db: Session, user: User) -> list[Offer]:
    if user.role == Role.FARMER:
        stmt = (
            select(Offer)
            .join(HarvestPlan, Offer.harvest_id == HarvestPlan.id)
            .where(HarvestPlan.farmer_id == user.id)
        )
    else:
        stmt = (
            select(Offer)
            .join(DemandListing, Offer.demand_id == DemandListing.id)
            .where(DemandListing.buyer_id == user.id)
        )
    return list(db.scalars(stmt.order_by(Offer.id.desc())).all())


def confirmed_to_alternatives_kg(db: Session, farmer_id: int) -> int:
    """Confirmed kilograms that went to processors or food recovery partners."""
    return db.scalar(
        select(func.coalesce(func.sum(Offer.quantity_confirmed_kg), 0))
        .join(HarvestPlan, Offer.harvest_id == HarvestPlan.id)
        .join(DemandListing, Offer.demand_id == DemandListing.id)
        .join(User, DemandListing.buyer_id == User.id)
        .where(
            HarvestPlan.farmer_id == farmer_id,
            Offer.status.in_(CONFIRMED_STATUSES),
            User.buyer_type.in_(matching.ALTERNATIVE_BUYER_TYPES),
        )
    )

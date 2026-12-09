"""Rules for couriers and delivery requests. Routers stay thin; every rule lives here.

A delivery belongs to an accepted enquiry. Either person in the sale can ask for a courier.
Couriers see open jobs in the provinces they cover, with the produce and the general areas
only. The names of the farmer and the buyer are shown once a courier has taken the job.
No contact details are stored or shown anywhere: the requester's note says where and when.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import geo, listings, mailer
from .models import (
    DELIVERY_LIVE,
    VEHICLES,
    CourierProfile,
    Delivery,
    DeliveryStatus,
    Enquiry,
    EnquiryStatus,
    Role,
    User,
)
from .services import DomainError, require_role

MAX_ACTIVE_PER_COURIER = 5  # jobs a courier can hold at once, so nobody hoards the board
MAX_COURIERS_EMAILED = 20  # one request never floods more couriers than this
DELIVERED_AFTER_PICKUP = "A delivery can only be marked delivered after it was picked up."


def _now() -> datetime:
    return datetime.now(UTC)


# --- courier profile ------------------------------------------------------------------------


def check_coverage(vehicle: str | None, covers: list[str]) -> list[str]:
    """Return the clean, de-duplicated list of provinces, or raise a 422 in plain words."""
    if vehicle not in VEHICLES:
        raise DomainError(422, "Please choose what you deliver with.")
    valid = geo.provinces()
    chosen = []
    for p in covers:
        if p not in valid:
            raise DomainError(422, "Please choose provinces from the list.")
        if p not in chosen:
            chosen.append(p)
    if not chosen:
        raise DomainError(422, "Choose at least one province you will deliver in.")
    return chosen


def save_profile(db: Session, user: User, vehicle: str, covers: list[str], available: bool = True) -> CourierProfile:
    require_role(user, Role.COURIER)
    chosen = check_coverage(vehicle, covers)
    profile = db.get(CourierProfile, user.id)
    if profile is None:
        profile = CourierProfile(user_id=user.id, vehicle=vehicle, provinces="|".join(chosen), available=available)
        db.add(profile)
    else:
        profile.vehicle, profile.provinces, profile.available = vehicle, "|".join(chosen), available
    db.commit()
    db.refresh(profile)
    return profile


def get_profile(db: Session, user: User) -> CourierProfile:
    require_role(user, Role.COURIER)
    profile = db.get(CourierProfile, user.id)
    if profile is None:
        raise DomainError(404, "Set up your courier details first.")
    return profile


# --- areas ----------------------------------------------------------------------------------


def _province(u: User) -> str | None:
    return u.place.province if u.place else None


def area(u: User) -> str:
    pl = u.place
    return f"{pl.district}, {pl.province}" if pl else u.location


def _covered(profile: CourierProfile, d: Delivery) -> bool:
    """A job is in a courier's area when the pickup or the drop-off province is one they cover.
    When neither person has set a province, the job is shown to every courier."""
    e = d.enquiry
    places = {_province(e.listing.farmer), _province(e.buyer)} - {None}
    return not places or bool(places & set(profile.covers))


# --- who may see what -----------------------------------------------------------------------


def _party_ids(d: Delivery) -> tuple[int, int]:
    return d.enquiry.buyer_id, d.enquiry.listing.farmer_id


def _find(db: Session, delivery_id: int) -> Delivery:
    d = db.get(Delivery, delivery_id)
    if d is None:
        raise DomainError(404, "Delivery not found.")
    return d


def visible(db: Session, user: User, delivery_id: int) -> Delivery:
    d = _find(db, delivery_id)
    if user.id in _party_ids(d) or d.courier_id == user.id:
        return d
    if user.role == Role.COURIER and d.status == DeliveryStatus.REQUESTED:
        profile = db.get(CourierProfile, user.id)
        if profile and _covered(profile, d):
            return d
    raise DomainError(404, "Delivery not found.")


def sees_names(user: User, d: Delivery) -> bool:
    return user.id in _party_ids(d) or d.courier_id == user.id


# --- notifications --------------------------------------------------------------------------


def _produce(d: Delivery) -> str:
    e = d.enquiry
    return f"{e.quantity} {e.listing.unit} of {e.listing.crop}"


def _tell_parties(d: Delivery, subject: str, line: str, skip: int | None = None) -> None:
    for person in (d.enquiry.buyer, d.enquiry.listing.farmer):
        if person.id != skip:
            mailer.notify(person, subject, f"{line}\n\nProduce: {_produce(d)}.")


# --- the steps ------------------------------------------------------------------------------


@listings.serialised
def request(db: Session, user: User, enquiry_id: int, note: str) -> Delivery:
    e = db.get(Enquiry, enquiry_id)
    if e is None or user.id not in (e.buyer_id, e.listing.farmer_id):
        raise DomainError(404, "Enquiry not found.")
    if e.status != EnquiryStatus.ACCEPTED:
        raise DomainError(409, "You can ask for a courier once the farmer has accepted the enquiry, and before it is cancelled.")
    if db.scalar(select(Delivery.id).where(Delivery.enquiry_id == e.id, Delivery.status.in_(DELIVERY_LIVE))):
        raise DomainError(409, "There is already a delivery for this sale.")
    d = Delivery(enquiry_id=e.id, requested_by_id=user.id, note=note)
    db.add(d)
    db.commit()
    db.refresh(d)
    # Tell a few couriers who cover the area. Their contact details are never shown to anyone.
    sent = 0
    for profile in db.scalars(select(CourierProfile).where(CourierProfile.available.is_(True))):
        if sent >= MAX_COURIERS_EMAILED:
            break
        if _covered(profile, d) and (courier := db.get(User, profile.user_id)):
            mailer.notify(courier, "A new delivery job on FarmLink", f"A delivery of {_produce(d)} is waiting for a courier in your area.", path="/app")
            sent += 1
    other = e.listing.farmer if user.id == e.buyer_id else e.buyer
    mailer.notify(other, "A courier was requested", f"{user.name} asked for a courier for your sale.\n\nProduce: {_produce(d)}.")
    return d


def open_jobs(db: Session, courier: User, limit: int = 50) -> list[Delivery]:
    profile = get_profile(db, courier)
    if not profile.available:
        return []
    rows = db.scalars(
        select(Delivery).where(Delivery.status == DeliveryStatus.REQUESTED).order_by(Delivery.id.desc()).limit(200)
    ).all()
    return [d for d in rows if _covered(profile, d)][:limit]


def mine(db: Session, user: User, limit: int = 100) -> list[Delivery]:
    if user.role == Role.COURIER:
        stmt = select(Delivery).where(Delivery.courier_id == user.id)
    else:
        stmt = (
            select(Delivery)
            .join(Enquiry, Delivery.enquiry_id == Enquiry.id)
            .where((Enquiry.buyer_id == user.id) | Enquiry.listing.has(farmer_id=user.id))
        )
    return list(db.scalars(stmt.order_by(Delivery.id.desc()).limit(limit)).all())


def active_count(db: Session, courier: User) -> int:
    return len(
        db.scalars(
            select(Delivery.id).where(
                Delivery.courier_id == courier.id, Delivery.status.in_((DeliveryStatus.ACCEPTED, DeliveryStatus.PICKED_UP))
            )
        ).all()
    )


@listings.serialised
def accept(db: Session, courier: User, delivery_id: int) -> Delivery:
    profile = get_profile(db, courier)
    d = visible(db, courier, delivery_id)
    if d.status != DeliveryStatus.REQUESTED or d.courier_id is not None:
        raise DomainError(409, "Another courier has already taken this job, or it was cancelled.")
    if not profile.available:
        raise DomainError(409, "You are switched to unavailable. Turn availability on to take jobs.")
    if active_count(db, courier) >= MAX_ACTIVE_PER_COURIER:
        raise DomainError(409, f"You already have {MAX_ACTIVE_PER_COURIER} jobs in progress. Finish one first.")
    # One statement decides who wins, so two couriers pressing Accept at once cannot both succeed.
    taken = db.execute(
        update(Delivery)
        .where(Delivery.id == d.id, Delivery.status == DeliveryStatus.REQUESTED, Delivery.courier_id.is_(None))
        .values(status=DeliveryStatus.ACCEPTED, courier_id=courier.id, accepted_at=_now(), updated_at=_now())
    )
    if taken.rowcount != 1:
        db.rollback()
        raise DomainError(409, "Another courier has already taken this job, or it was cancelled.")
    db.commit()
    db.refresh(d)
    _tell_parties(d, "A courier took your delivery", f"{courier.name} will deliver your produce ({profile.vehicle}). Open FarmLink for the details.")
    return d


def _mine_to_move(db: Session, courier: User, delivery_id: int, expect: DeliveryStatus, why: str) -> Delivery:
    require_role(courier, Role.COURIER)
    d = _find(db, delivery_id)
    if d.courier_id != courier.id:
        raise DomainError(404, "Delivery not found.")
    if d.status != expect:
        raise DomainError(409, why)
    return d


def pick_up(db: Session, courier: User, delivery_id: int) -> Delivery:
    d = _mine_to_move(db, courier, delivery_id, DeliveryStatus.ACCEPTED, "Only a job you have accepted can be marked as picked up.")
    d.status, d.picked_up_at = DeliveryStatus.PICKED_UP, _now()
    db.commit()
    db.refresh(d)
    _tell_parties(d, "Your produce was picked up", f"{courier.name} has picked up your produce and is on the way.")
    return d


def deliver(db: Session, courier: User, delivery_id: int) -> Delivery:
    d = _mine_to_move(db, courier, delivery_id, DeliveryStatus.PICKED_UP, DELIVERED_AFTER_PICKUP)
    d.status, d.delivered_at = DeliveryStatus.DELIVERED, _now()
    db.commit()
    db.refresh(d)
    _tell_parties(d, "Your produce was delivered", f"{courier.name} marked your produce as delivered.")
    return d


def release(db: Session, courier: User, delivery_id: int) -> Delivery:
    """The courier cannot do it after all. The job goes back on the board before anything was picked up."""
    d = _mine_to_move(db, courier, delivery_id, DeliveryStatus.ACCEPTED, "You can only give a job back before you pick it up.")
    d.status, d.courier_id, d.accepted_at = DeliveryStatus.REQUESTED, None, None
    db.commit()
    db.refresh(d)
    _tell_parties(d, "Your courier gave the job back", f"{courier.name} can no longer do your delivery. It is back on the board for other couriers.")
    return d


def cancel(db: Session, user: User, delivery_id: int) -> Delivery:
    d = _find(db, delivery_id)
    if user.id not in _party_ids(d):
        raise DomainError(404, "Delivery not found.")
    if d.status not in (DeliveryStatus.REQUESTED, DeliveryStatus.ACCEPTED):
        raise DomainError(409, f"This delivery is already {d.status.value.replace('_', ' ')}, so it cannot be cancelled.")
    close(db, d, f"{user.name} cancelled the delivery.", skip=user.id)
    return d


def close(db: Session, d: Delivery, line: str, skip: int | None = None) -> None:
    """Cancel a live delivery and tell the courier, if one had taken it. Also used when the sale is cancelled."""
    courier = d.courier
    d.status = DeliveryStatus.CANCELLED
    db.commit()
    db.refresh(d)
    if courier is not None:
        mailer.notify(courier, "A delivery was cancelled", f"{line}\n\nProduce: {_produce(d)}.", path="/app")
    for person in (d.enquiry.buyer, d.enquiry.listing.farmer):
        if person.id != skip:
            mailer.notify(person, "A delivery was cancelled", f"{line}\n\nProduce: {_produce(d)}.")


def cancel_for_enquiry(db: Session, enquiry: Enquiry, line: str, skip: int | None = None) -> None:
    for d in db.scalars(select(Delivery).where(Delivery.enquiry_id == enquiry.id, Delivery.status.in_(DELIVERY_LIVE))):
        close(db, d, line, skip)


def latest(enquiry: Enquiry) -> Delivery | None:
    rows = [d for d in enquiry.deliveries if d.status != DeliveryStatus.CANCELLED]
    return max(rows, key=lambda d: d.id) if rows else None

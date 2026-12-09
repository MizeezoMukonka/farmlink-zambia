from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import deliveries
from ..database import get_db
from ..deps import current_user
from ..models import CourierProfile, Delivery, Role, User
from ..schemas import CourierProfileIn, CourierProfileOut, DeliveryOut, DeliveryRequestIn

router = APIRouter(tags=["couriers"])


def _profile_out(p: CourierProfile) -> CourierProfileOut:
    return CourierProfileOut(vehicle=p.vehicle, covers=p.covers, available=p.available)


def delivery_out(d: Delivery, viewer: User, db: Session) -> DeliveryOut:
    e = d.enquiry
    names = deliveries.sees_names(viewer, d)
    profile = db.get(CourierProfile, d.courier_id) if d.courier_id else None
    return DeliveryOut(
        id=d.id,
        enquiry_id=e.id if names else 0,  # a courier browsing the board has no use for the enquiry
        status=d.status.value,
        crop=e.listing.crop,
        quantity=e.quantity,
        unit=e.listing.unit,
        note=d.note if names else "",  # where to collect is for the courier who took the job
        pickup_area=deliveries.area(e.listing.farmer),
        dropoff_area=deliveries.area(e.buyer),
        farmer_name=e.listing.farmer.name if names else None,
        buyer_name=e.buyer.name if names else None,
        courier_id=d.courier_id,
        courier_name=d.courier.name if d.courier else None,
        vehicle=profile.vehicle if profile else None,
        created_at=d.created_at,
        accepted_at=d.accepted_at,
        picked_up_at=d.picked_up_at,
        delivered_at=d.delivered_at,
        mine=d.courier_id == viewer.id,
    )


@router.get("/courier/profile", response_model=CourierProfileOut)
def my_courier_profile(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _profile_out(deliveries.get_profile(db, user))


@router.put("/courier/profile", response_model=CourierProfileOut)
def save_courier_profile(body: CourierProfileIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _profile_out(deliveries.save_profile(db, user, body.vehicle, body.covers, body.available))


@router.post("/deliveries", response_model=DeliveryOut, status_code=201)
def request_delivery(body: DeliveryRequestIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.request(db, user, body.enquiry_id, body.note), user, db)


@router.get("/deliveries", response_model=list[DeliveryOut])
def my_deliveries(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Couriers see the jobs they took. Farmers and buyers see the deliveries on their sales."""
    return [delivery_out(d, user, db) for d in deliveries.mine(db, user)]


@router.get("/deliveries/open", response_model=list[DeliveryOut])
def open_jobs(limit: int = Query(50, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The job board: requests waiting for a courier in the provinces you cover."""
    return [delivery_out(d, user, db) for d in deliveries.open_jobs(db, user, limit)]


@router.get("/deliveries/{delivery_id}", response_model=DeliveryOut)
def get_delivery(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.visible(db, user, delivery_id), user, db)


@router.post("/deliveries/{delivery_id}/accept", response_model=DeliveryOut)
def accept(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.accept(db, user, delivery_id), user, db)


@router.post("/deliveries/{delivery_id}/pickup", response_model=DeliveryOut)
def pick_up(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.pick_up(db, user, delivery_id), user, db)


@router.post("/deliveries/{delivery_id}/deliver", response_model=DeliveryOut)
def deliver(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.deliver(db, user, delivery_id), user, db)


@router.post("/deliveries/{delivery_id}/release", response_model=DeliveryOut)
def release(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.release(db, user, delivery_id), user, db)


@router.post("/deliveries/{delivery_id}/cancel", response_model=DeliveryOut)
def cancel(delivery_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return delivery_out(deliveries.cancel(db, user, delivery_id), user, db)

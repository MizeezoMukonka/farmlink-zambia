from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import geo
from ..database import get_db
from ..deps import current_user
from ..models import Location, User
from ..schemas import LocationIn, LocationOut, ProvinceOut
from ..services import DomainError

router = APIRouter(tags=["locations"])


@router.get("/locations/areas", response_model=list[ProvinceOut])
def areas():
    """Provinces and districts for the pickers. Public, static data."""
    return geo.areas_payload()


@router.get("/locations/me", response_model=LocationOut | None)
def my_location(user: User = Depends(current_user)):
    return user.place


@router.put("/locations/me", response_model=LocationOut)
def set_my_location(body: LocationIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Set where you are based. Leaving out latitude and longitude removes any GPS point
    you saved before, so people can always go back to a general location only."""
    if body.province not in geo.provinces():
        raise DomainError(422, "Please choose a province from the list.")
    if body.district not in geo.districts(body.province):
        raise DomainError(422, "That district is not in the chosen province.")
    if (body.latitude is None) != (body.longitude is None):
        raise DomainError(422, "Send both latitude and longitude, or neither.")
    gps = body.latitude is not None
    if gps and not geo.in_zambia(body.latitude, body.longitude):
        raise DomainError(422, "Those coordinates are not in Zambia. Please check them or choose your district instead.")

    place = user.place
    if place is None:
        place = Location(user_id=user.id)
        db.add(place)
    place.province = body.province
    place.district = body.district
    place.town = body.town
    place.latitude = body.latitude
    place.longitude = body.longitude
    place.source = "gps" if gps else "manual"
    # Keep the general place name used around the app in step with this.
    user.location = body.town or body.district
    db.add(user)
    db.commit()
    db.refresh(user)
    return user.place

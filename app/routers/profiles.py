from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import geo, media
from ..database import get_db
from ..deps import current_user
from ..models import HarvestPlan, Profile, Role, User
from ..schemas import MyProfileOut, ProfileUpdate, PublicListingOut, PublicProfileOut
from ..services import DomainError

router = APIRouter(tags=["profiles"])


def _profile_of(db: Session, user: User) -> Profile:
    """The user's profile row, created on first use."""
    if user.profile is None:
        user.profile = Profile(user_id=user.id)
        db.add(user.profile)
        db.flush()
    return user.profile


def _public_point(user: User):
    """A coarse position for distances shown to others. Never the exact GPS point."""
    pl = user.place
    return geo.public_point(pl.province, pl.district, pl.latitude, pl.longitude) if pl else None


def _mine(user: User) -> MyProfileOut:
    p = user.profile
    return MyProfileOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role.value,
        buyer_type=user.buyer_type,
        location=user.location,
        description=p.description if p else "",
        picture_url=user.picture_url,
        verification_status=p.verification_status if p else "unverified",
        member_since=user.created_at,
    )


@router.get("/profiles/me", response_model=MyProfileOut)
def my_profile(user: User = Depends(current_user)):
    return _mine(user)


@router.put("/profiles/me", response_model=MyProfileOut)
def update_my_profile(body: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if "name" in changes:
        user.name = changes["name"]
    if body.description is not None:
        _profile_of(db, user).description = body.description
    db.add(user)
    db.commit()
    db.refresh(user)
    return _mine(user)


# Slightly above the picture limit so multipart framing does not cause false refusals.
_MAX_BODY = media.MAX_UPLOAD_BYTES + 64 * 1024


@router.post("/profiles/me/picture", response_model=MyProfileOut)
def upload_picture(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > _MAX_BODY:
        raise DomainError(413, "That picture is too large. Please use one under 2 MB.")
    data = file.file.read(media.MAX_UPLOAD_BYTES + 1)
    new_name = media.save_profile_picture(data)  # validates before anything is stored
    profile = _profile_of(db, user)
    old = profile.picture
    profile.picture = new_name
    db.commit()
    media.delete_profile_picture(old)
    db.refresh(user)
    return _mine(user)


@router.delete("/profiles/me/picture", response_model=MyProfileOut)
def remove_picture(user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = _profile_of(db, user)
    old = profile.picture
    profile.picture = None
    db.commit()
    media.delete_profile_picture(old)
    db.refresh(user)
    return _mine(user)


@router.get("/profiles/{user_id}", response_model=PublicProfileOut)
def public_profile(user_id: int, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    """What other signed-in people can see. Only fields meant to be public are built here."""
    person = db.get(User, user_id)
    if person is None:
        raise HTTPException(404, "Profile not found.")
    listings: list[PublicListingOut] = []
    if person.role == Role.FARMER:
        rows = db.scalars(
            select(HarvestPlan)
            .where(HarvestPlan.farmer_id == person.id, HarvestPlan.expected_date >= date.today())
            .order_by(HarvestPlan.expected_date)
        ).all()
        listings = [
            PublicListingOut(
                crop=h.crop,
                quantity_kg=h.quantity_kg,
                asking_price_per_kg=h.asking_price_per_kg,
                expected_date=h.expected_date,
                location=h.location,
            )
            for h in rows
        ]
    p = person.profile
    distance = None
    if viewer.id != person.id:
        distance = geo.approx_distance_km(_public_point(viewer), _public_point(person))
    return PublicProfileOut(
        id=person.id,
        name=person.name,
        role=person.role.value,
        buyer_type=person.buyer_type,
        location=person.location,
        description=p.description if p else "",
        picture_url=person.picture_url,
        verification_status=p.verification_status if p else "unverified",
        member_since=person.created_at,
        province=person.place.province if person.place else None,
        district=person.place.district if person.place else None,
        distance_km=distance,
        listings=listings,
    )


@router.get("/media/profiles/{filename}", include_in_schema=False)
def profile_picture(filename: str):
    """Pictures are public profile content and <img> tags cannot send a login token.
    File names are random, and only names this app generated are ever served."""
    path = media.profile_picture_path(filename)
    if path is None:
        raise HTTPException(404, "Picture not found.")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )

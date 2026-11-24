from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..models import Role, User
from ..schemas import RegisterIn, TokenOut, UserOut
from .. import throttle
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# Hash of a throwaway password, checked when the email is unknown so that
# logins for unknown and known emails take similar time.
_DUMMY_HASH = hash_password("not-a-real-password")


def _visitor(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    throttle.check_register(_visitor(request))
    if body.role == "buyer" and body.buyer_type is None:
        raise HTTPException(422, "Buyers must say what type of buyer they are.")
    if body.role == "farmer" and body.buyer_type is not None:
        raise HTTPException(422, "Farmers do not have a buyer type.")
    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        name=body.name,
        role=Role(body.role),
        buyer_type=body.buyer_type,
        location=body.location,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists.")
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form.username.strip().lower()[:254]
    visitor = _visitor(request)
    throttle.check_login(visitor, email)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(form.password, user.hashed_password if user else _DUMMY_HASH)
    if user is None or not ok:
        throttle.login_failed(visitor, email)
        raise HTTPException(401, "Wrong email or password.")
    throttle.login_ok(visitor, email)
    return TokenOut(access_token=create_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

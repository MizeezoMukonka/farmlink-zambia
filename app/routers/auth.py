import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..models import CourierProfile, PasswordReset, Role, User
from ..services import DomainError
from ..schemas import ForgotIn, NotificationsIn, PasswordChangeIn, ResetIn, RegisterIn, TokenOut, UserOut, check_password_strength
from .. import deliveries, mailer, throttle
from ..security import create_token, hash_password, verify_password

# Date of the Terms and Privacy Policy text shown on the website (frontend/src/legal.js uses the same value).
CURRENT_TERMS_VERSION = "2026-12-10"

router = APIRouter(prefix="/auth", tags=["auth"])

# Hash of a throwaway password, checked when the email is unknown so that
# logins for unknown and known emails take similar time.
_DUMMY_HASH = hash_password("not-a-real-password")


def _visitor(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    throttle.check_register(_visitor(request))
    if not body.accept_terms:
        raise HTTPException(422, "Please agree to the Terms of Use and the Privacy Policy to create an account.")
    if body.role == "buyer" and body.buyer_type is None:
        raise HTTPException(422, "Buyers must say what type of buyer they are.")
    if body.role != "buyer" and body.buyer_type is not None:
        raise HTTPException(422, "Only buyers have a buyer type.")
    covers: list[str] = []
    if body.role == "courier":
        try:
            covers = deliveries.check_coverage(body.vehicle, body.covers)
        except DomainError as e:
            raise HTTPException(422, e.detail)
    elif body.vehicle is not None or body.covers:
        raise HTTPException(422, "Only couriers have a vehicle and delivery areas.")
    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        name=body.name,
        role=Role(body.role),
        buyer_type=body.buyer_type,
        location=body.location,
        terms_accepted_at=datetime.now(UTC),
        terms_version=body.terms_version or CURRENT_TERMS_VERSION,
    )
    db.add(user)
    if body.role == "courier":
        db.flush()
    try:
        if body.role == "courier":
            db.add(CourierProfile(user_id=user.id, vehicle=body.vehicle, provinces="|".join(covers)))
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


@router.post("/password", response_model=TokenOut)
def change_password(body: PasswordChangeIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Change your password. Every other device is signed out; this one gets a fresh token."""
    visitor = _visitor(request)
    throttle.check_login(visitor, user.email)  # guessing the current password is limited like signing in
    if not verify_password(body.current_password, user.hashed_password):
        throttle.login_failed(visitor, user.email)
        raise HTTPException(400, "Your current password is not right.")  # 400, not 401, so the app does not log you out
    if body.new_password == body.current_password:
        raise HTTPException(422, "Please choose a different password from your current one.")
    try:
        check_password_strength(body.new_password, user.email)
    except ValueError as e:
        raise HTTPException(422, str(e))
    throttle.login_ok(visitor, user.email)
    user.hashed_password = hash_password(body.new_password)
    user.password_changed_at = datetime.now(UTC)
    db.commit()
    return TokenOut(access_token=create_token(user.id))


RESET_LIFETIME = timedelta(minutes=60)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/forgot", status_code=202)
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    """Email a one-hour reset link. The answer is the same whether or not the email has an account."""
    email = body.email.strip().lower()
    allowed = throttle.check_reset_request(_visitor(request), email)
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and allowed:
        token = secrets.token_urlsafe(32)
        db.add(PasswordReset(user_id=user.id, token_hash=_hash(token), expires_at=datetime.now(UTC) + RESET_LIFETIME))
        db.commit()
        mailer.send(
            user.email,
            "Reset your FarmLink password",
            f"Hello {user.name},\n\nSomeone asked to reset the password for your FarmLink account. "
            f"If that was you, open this link within one hour:\n\n{mailer.public_url()}/reset?token={token}\n\n"
            "If it was not you, ignore this email. Your password stays as it is.",
        )
    return {"detail": "If that email has an account, we have sent a link to reset the password."}


@router.post("/reset", response_model=TokenOut)
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    """Choose a new password with the emailed link. The link works once; every older sign-in stops working."""
    throttle.check_login(_visitor(request), "reset")  # guessing links is limited like guessing passwords
    now = datetime.now(UTC)
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == _hash(body.token)))
    if row is None or row.used_at is not None or row.expires_at < now:
        throttle.login_failed(_visitor(request), "reset")
        raise HTTPException(400, "This reset link is not valid any more. Ask for a new one.")
    user = db.get(User, row.user_id)
    try:
        check_password_strength(body.new_password, user.email)
    except ValueError as e:
        raise HTTPException(422, str(e))
    user.hashed_password = hash_password(body.new_password)
    user.password_changed_at = now
    for other in db.scalars(select(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None))):
        other.used_at = now  # every outstanding link dies with this one
    db.commit()
    return TokenOut(access_token=create_token(user.id))


@router.put("/notifications", response_model=UserOut)
def set_notifications(body: NotificationsIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    user.email_notifications = body.enabled
    db.commit()
    db.refresh(user)
    return user

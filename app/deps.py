from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    decoded = decode_token(token)
    user = db.get(User, decoded[0]) if decoded else None
    # A password change signs out every device that logged in before it.
    if user is not None and user.password_changed_at is not None and decoded[1] < user.password_changed_at.timestamp():
        user = None
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user

import logging
import os
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

log = logging.getLogger("farmlink")

_password_hash = PasswordHash.recommended()  # Argon2

ALGORITHM = "HS256"
TOKEN_MINUTES = 60 * 8

SECRET_KEY = os.environ.get("FARMLINK_SECRET_KEY")
if not SECRET_KEY:
    # Fine for development. Tokens stop working whenever the server restarts.
    # In production set FARMLINK_SECRET_KEY to a long random value.
    SECRET_KEY = secrets.token_urlsafe(48)
    log.warning("FARMLINK_SECRET_KEY is not set: using a temporary random key.")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_hash.verify(password, hashed)


def create_token(user_id: int) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None

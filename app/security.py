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

PRODUCTION = os.environ.get("FARMLINK_ENV", "").lower() == "production"
MIN_SECRET_LENGTH = 32


def load_secret(raw: str | None, production: bool) -> str:
    """The signing key. Development may use a throwaway one; production must not."""
    if raw:
        if production and len(raw) < MIN_SECRET_LENGTH:
            raise RuntimeError(f"FARMLINK_SECRET_KEY must be at least {MIN_SECRET_LENGTH} characters in production.")
        return raw
    if production:
        raise RuntimeError(
            "FARMLINK_SECRET_KEY is not set. In production it must be a long random value, "
            'for example: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )
    # Fine for development. Tokens stop working whenever the server restarts.
    log.warning("FARMLINK_SECRET_KEY is not set: using a temporary random key.")
    return secrets.token_urlsafe(48)


SECRET_KEY = load_secret(os.environ.get("FARMLINK_SECRET_KEY"), PRODUCTION)


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_hash.verify(password, hashed)


def create_token(user_id: int) -> str:
    now = datetime.now(UTC)
    # "iat" keeps fractions of a second so "issued before the password change" is exact.
    claims = {"sub": str(user_id), "iat": now.timestamp(), "exp": now + timedelta(minutes=TOKEN_MINUTES)}
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> tuple[int, float] | None:
    """(user id, issued-at time) for a valid token, otherwise None."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "iat"]})
        return int(payload["sub"]), float(payload["iat"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None

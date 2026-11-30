"""Small in-memory rate limits for sign-in and sign-up.

State lives in this process only. That is right for one server; with several workers each
keeps its own count, so limits are looser by that factor. Move to a shared store if you scale out.
Behind a proxy, run uvicorn with --proxy-headers so request.client is the real visitor.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException

# Wrong passwords: 5 per account per visitor, and 40 per visitor, in 15 minutes.
LOGIN_PER_ACCOUNT = 5
LOGIN_PER_VISITOR = 40
LOGIN_WINDOW = 15 * 60
# Sign-ups. Generous, because many people on a mobile network can share one address.
REGISTER_PER_VISITOR = 30
REGISTER_WINDOW = 60 * 60

# "Forgot password" emails: few per address, and few per visitor, so nobody can be spammed.
RESET_PER_EMAIL = 3
RESET_PER_VISITOR = 10
RESET_WINDOW = 60 * 60

# Anonymous browsing of the public marketplace: generous for people, slow for scrapers.
PUBLIC_PER_VISITOR = 120
PUBLIC_WINDOW = 60

_clock = time.monotonic
_events: dict[tuple, deque] = defaultdict(deque)


def reset() -> None:
    _events.clear()


def _recent(key: tuple, window: int) -> deque:
    q = _events[key]
    cutoff = _clock() - window
    while q and q[0] < cutoff:
        q.popleft()
    if not q:
        _events.pop(key, None)  # do not keep empty keys forever
        return deque()
    return q


def _blocked(key: tuple, limit: int, window: int) -> int:
    """Seconds until the oldest counted event expires, or 0 if under the limit."""
    q = _recent(key, window)
    if len(q) < limit:
        return 0
    return max(1, int(q[0] + window - _clock()) + 1)


def _refuse(wait: int, what: str) -> None:
    raise HTTPException(
        429,
        f"Too many {what}. Please wait {max(1, round(wait / 60))} minute(s) and try again.",
        headers={"Retry-After": str(wait)},
    )


def check_login(visitor: str, email: str) -> None:
    wait = max(
        _blocked(("login", visitor, email), LOGIN_PER_ACCOUNT, LOGIN_WINDOW),
        _blocked(("login", visitor), LOGIN_PER_VISITOR, LOGIN_WINDOW),
    )
    if wait:
        _refuse(wait, "sign-in attempts")


def login_failed(visitor: str, email: str) -> None:
    now = _clock()
    _events[("login", visitor, email)].append(now)
    _events[("login", visitor)].append(now)


def login_ok(visitor: str, email: str) -> None:
    _events.pop(("login", visitor, email), None)  # a right password clears that account's count


def check_register(visitor: str) -> None:
    wait = _blocked(("register", visitor), REGISTER_PER_VISITOR, REGISTER_WINDOW)
    if wait:
        _refuse(wait, "sign-ups from this connection")
    _events[("register", visitor)].append(_clock())


def check_public(visitor: str) -> None:
    wait = _blocked(("public", visitor), PUBLIC_PER_VISITOR, PUBLIC_WINDOW)
    if wait:
        _refuse(wait, "requests from this connection")
    _events[("public", visitor)].append(_clock())


def check_reset_request(visitor: str, email: str) -> bool:
    """Count a reset request. Returns False when this address already had enough emails
    (the caller then quietly sends nothing, so the answer never reveals anything)."""
    wait = _blocked(("reset", visitor), RESET_PER_VISITOR, RESET_WINDOW)
    if wait:
        _refuse(wait, "password reset requests from this connection")
    now = _clock()
    _events[("reset", visitor)].append(now)
    if _blocked(("reset-email", email), RESET_PER_EMAIL, RESET_WINDOW):
        return False
    _events[("reset-email", email)].append(now)
    return True

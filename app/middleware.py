"""Headers and size limits applied to every request."""

from __future__ import annotations

import json

# Photos are limited to 2 MB by media.py. The extra room is multipart framing.
UPLOAD_BODY_LIMIT = 2 * 1024 * 1024 + 64 * 1024
JSON_BODY_LIMIT = 256 * 1024
_UPLOAD_PATHS = ("/profiles/me/picture",)


def _is_upload(path: str) -> bool:
    return path in _UPLOAD_PATHS or (path.startswith("/harvests/") and path.endswith("/images"))


SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"permissions-policy", b"camera=(), microphone=(), payment=()"),
    (b"cross-origin-resource-policy", b"same-site"),
]


class _TooLarge(Exception):
    pass


class SafetyMiddleware:
    """Adds security headers, and refuses oversized request bodies before they are read.

    The limit is enforced while streaming, so a client that omits or lies about
    Content-Length cannot make the server buffer an unlimited upload.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        limit = UPLOAD_BODY_LIMIT if _is_upload(scope["path"]) else JSON_BODY_LIMIT
        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length")
        responded = False  # a response has started, ours or the app's

        async def send_with_headers(message):
            nonlocal responded
            if message["type"] == "http.response.start":
                if responded:
                    return  # we already answered 413; ignore whatever the app tries to say
                responded = True
                present = {k.lower() for k, _ in message.get("headers", [])}
                extra = [h for h in SECURITY_HEADERS if h[0] not in present]
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            elif message["type"] == "http.response.body" and refused:
                return
            await send(message)

        refused = False

        async def refuse():
            nonlocal refused
            if not responded:
                await send_with_headers({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(self._body(limit))).encode())]})
                await send({"type": "http.response.body", "body": self._body(limit)})
                refused = True

        if declared and declared.isdigit() and int(declared) > limit:
            return await refuse()

        seen = 0

        async def limited_receive():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    await refuse()  # answer now, before the app can turn it into some other error
                    raise _TooLarge
            return message

        try:
            await self.app(scope, limited_receive, send_with_headers)
        except _TooLarge:
            pass  # already answered

    @staticmethod
    def _body(limit: int) -> bytes:
        mb = limit / (1024 * 1024)
        text = f"That request is too large (the limit is {mb:.0f} MB)." if mb >= 1 else "That request is too large."
        return json.dumps({"detail": text}).encode()

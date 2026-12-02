"""Profile picture handling: validation, safe re-encoding and storage.

Uploaded bytes are never stored as sent. The image is decoded, checked, resized,
stripped of metadata (including any GPS position in the photo) and saved as a new
JPEG under a random name, so a disguised file or a path trick cannot get through.
"""

from __future__ import annotations

import io
import logging
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .services import DomainError

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB as sent
MAX_PIXELS = 24_000_000  # refuse enormous images that could exhaust memory
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
PICTURE_SIZE = 512  # longest side of a profile picture, in pixels
PRODUCE_SIZE = 1024  # longest side of a listing photo, in pixels
STORED_NAME = re.compile(r"^[0-9a-f]{32}\.jpg$")


log = logging.getLogger("farmlink.media")


# --- where the bytes live ------------------------------------------------------------------------
# By default on local disk (FARMLINK_UPLOAD_DIR). Set both of these to keep them in a PRIVATE
# Supabase Storage bucket instead, which survives restarts on hosts with no permanent disk:
#   FARMLINK_SUPABASE_URL          https://<project>.supabase.co
#   FARMLINK_SUPABASE_SERVICE_KEY  the secret key (sb_secret_...) or the older service_role key; server only
#   FARMLINK_SUPABASE_BUCKET       default "farmlink-media"
# The bucket stays private. Pictures are still served by FarmLink itself, under the same
# /media/... addresses and the same name checks, so nothing about who can see what changes.


def _remote() -> tuple[str, str, str] | None:
    url, key = os.environ.get("FARMLINK_SUPABASE_URL", "").strip(), os.environ.get("FARMLINK_SUPABASE_SERVICE_KEY", "").strip()
    if not url and not key:
        return None
    if not (url.startswith("https://") and key):
        log.error("FARMLINK_SUPABASE_URL (https://...) and FARMLINK_SUPABASE_SERVICE_KEY must both be set; using local disk.")
        return None
    return url.rstrip("/"), key, os.environ.get("FARMLINK_SUPABASE_BUCKET", "farmlink-media").strip() or "farmlink-media"


def storage_kind() -> str:
    return "supabase" if _remote() else "disk"


def _http(method: str, path: str, data: bytes | None = None, content_type: str | None = None) -> tuple[int, bytes]:
    """One call to Supabase Storage. The only place that touches the network (tests replace it)."""
    base, key, _ = _remote()
    req = urllib.request.Request(base + "/storage/v1/object/" + path, data=data, method=method)
    req.add_header("apikey", key)
    if not key.startswith("sb_"):  # new-style sb_secret_... keys are not tokens: apikey header only
        req.add_header("Authorization", f"Bearer {key}")  # the older long service_role key is a token
    if content_type:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, b""


def _key(kind: str, name: str) -> str:
    bucket = _remote()[2]
    return f"{urllib.parse.quote(bucket)}/{kind}/{name}"  # kind and name are checked values, never user text


def upload_root() -> Path:
    return Path(os.environ.get("FARMLINK_UPLOAD_DIR", "uploads")).resolve()


def _dir(kind: str) -> Path:
    d = upload_root() / kind
    d.mkdir(parents=True, exist_ok=True)
    return d


def profile_dir() -> Path:
    return _dir("profiles")


def clean_image(data: bytes, max_side: int = PICTURE_SIZE) -> bytes:
    """Validate an uploaded image and return a safe, re-encoded JPEG."""
    try:
        # Imported here, not at the top, so the rest of FarmLink still starts if this
        # machine blocks Pillow's compiled code (e.g. a Windows Application Control policy).
        from PIL import Image, ImageOps, UnidentifiedImageError
    except (ImportError, OSError):
        raise DomainError(503, "Picture uploads are not available on this server right now.")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    if not data:
        raise DomainError(422, "The file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise DomainError(413, "That picture is too large. Please use one under 2 MB.")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ALLOWED_FORMATS:
            raise DomainError(422, "Please upload a JPEG, PNG or WebP picture.")
        if img.width * img.height > MAX_PIXELS:
            raise DomainError(422, "That picture has too many pixels. Please use a smaller one.")
        img.load()
    except DomainError:
        raise
    except Image.DecompressionBombError:
        raise DomainError(422, "That picture has too many pixels. Please use a smaller one.")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise DomainError(422, "That file is not a valid picture. Please upload a JPEG, PNG or WebP.")

    img = ImageOps.exif_transpose(img)  # respect phone rotation before metadata is dropped
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        flat = Image.new("RGB", rgba.size, (255, 255, 255))
        flat.paste(rgba, mask=rgba.getchannel("A"))
        img = flat
    else:
        img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85, optimize=True)  # no exif passed: metadata is dropped
    return out.getvalue()


def clean_profile_picture(data: bytes) -> bytes:
    return clean_image(data, PICTURE_SIZE)


def _save(kind: str, data: bytes, max_side: int) -> str:
    name = f"{secrets.token_hex(16)}.jpg"
    clean = clean_image(data, max_side)  # validated before anything is stored
    if _remote():
        status, _body = _http("POST", _key(kind, name), clean, "image/jpeg")
        if status not in (200, 201):
            log.error("Photo upload to storage failed (status %s)", status)
            raise DomainError(503, "Photos cannot be saved right now. Please try again in a moment.")
    else:
        (_dir(kind) / name).write_bytes(clean)
    return name


def _read(kind: str, name: str) -> bytes | None:
    """Stored image bytes, or None if the name is not one we generated or there is no such image."""
    if not STORED_NAME.fullmatch(name or ""):
        return None  # checked before anything is looked up, locally or remotely
    if _remote():
        status, body = _http("GET", "authenticated/" + _key(kind, name))
        if status == 200:
            return body
        if status in (400, 404):
            return None  # Supabase answers 400 or 404 for a missing object
        log.error("Photo download from storage failed (status %s)", status)
        raise DomainError(503, "Photos cannot be loaded right now.")
    path = _dir(kind) / name
    return path.read_bytes() if path.is_file() else None


def _delete(kind: str, name: str | None) -> None:
    if not (name and STORED_NAME.fullmatch(name)):
        return
    try:
        if _remote():
            _http("DELETE", _key(kind, name))
        else:
            (_dir(kind) / name).unlink(missing_ok=True)
    except OSError:
        pass  # a leftover file is harmless; it is no longer referenced


def save_profile_picture(data: bytes) -> str:
    return _save("profiles", data, PICTURE_SIZE)


def read_profile_picture(name: str) -> bytes | None:
    return _read("profiles", name)


def delete_profile_picture(name: str | None) -> None:
    _delete("profiles", name)


def save_produce_photo(data: bytes) -> str:
    return _save("produce", data, PRODUCE_SIZE)


def read_produce_photo(name: str) -> bytes | None:
    return _read("produce", name)


def delete_produce_photo(name: str | None) -> None:
    _delete("produce", name)

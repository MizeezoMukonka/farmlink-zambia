"""Profile picture handling: validation, safe re-encoding and storage.

Uploaded bytes are never stored as sent. The image is decoded, checked, resized,
stripped of metadata (including any GPS position in the photo) and saved as a new
JPEG under a random name, so a disguised file or a path trick cannot get through.
"""

from __future__ import annotations

import io
import os
import re
import secrets
from pathlib import Path

from .services import DomainError

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB as sent
MAX_PIXELS = 24_000_000  # refuse enormous images that could exhaust memory
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
PICTURE_SIZE = 512  # longest side of a profile picture, in pixels
PRODUCE_SIZE = 1024  # longest side of a listing photo, in pixels
STORED_NAME = re.compile(r"^[0-9a-f]{32}\.jpg$")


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
    (_dir(kind) / name).write_bytes(clean_image(data, max_side))  # validated before anything is stored
    return name


def _path(kind: str, name: str) -> Path | None:
    """Path of a stored image, or None if the name is not one we generated."""
    if not STORED_NAME.fullmatch(name or ""):
        return None
    path = _dir(kind) / name
    return path if path.is_file() else None


def _delete(kind: str, name: str | None) -> None:
    if name and STORED_NAME.fullmatch(name):
        try:
            (_dir(kind) / name).unlink(missing_ok=True)
        except OSError:
            pass  # a leftover file is harmless; it is no longer referenced


def save_profile_picture(data: bytes) -> str:
    return _save("profiles", data, PICTURE_SIZE)


def profile_picture_path(name: str) -> Path | None:
    return _path("profiles", name)


def delete_profile_picture(name: str | None) -> None:
    _delete("profiles", name)


def save_produce_photo(data: bytes) -> str:
    return _save("produce", data, PRODUCE_SIZE)


def produce_photo_path(name: str) -> Path | None:
    return _path("produce", name)


def delete_produce_photo(name: str | None) -> None:
    _delete("produce", name)

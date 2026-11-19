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
PICTURE_SIZE = 512  # longest side, in pixels
STORED_NAME = re.compile(r"^[0-9a-f]{32}\.jpg$")


def upload_root() -> Path:
    return Path(os.environ.get("FARMLINK_UPLOAD_DIR", "uploads")).resolve()


def profile_dir() -> Path:
    d = upload_root() / "profiles"
    d.mkdir(parents=True, exist_ok=True)
    return d


def clean_profile_picture(data: bytes) -> bytes:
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
    img.thumbnail((PICTURE_SIZE, PICTURE_SIZE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85, optimize=True)  # no exif passed: metadata is dropped
    return out.getvalue()


def save_profile_picture(data: bytes) -> str:
    name = f"{secrets.token_hex(16)}.jpg"
    (profile_dir() / name).write_bytes(clean_profile_picture(data))
    return name


def profile_picture_path(name: str) -> Path | None:
    """Path of a stored picture, or None if the name is not one we generated."""
    if not STORED_NAME.fullmatch(name or ""):
        return None
    path = profile_dir() / name
    return path if path.is_file() else None


def delete_profile_picture(name: str | None) -> None:
    if name and STORED_NAME.fullmatch(name):
        try:
            (profile_dir() / name).unlink(missing_ok=True)
        except OSError:
            pass  # a leftover file is harmless; it is no longer referenced

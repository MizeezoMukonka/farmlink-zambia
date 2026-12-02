"""Check the photo storage settings with one command (run it where the app runs):

    python -m app.check_storage

Saves a tiny test picture, reads it back, deletes it, and says what worked.
"""
import io
import sys

from . import media
from .services import DomainError


def main() -> int:
    from PIL import Image

    print(f"Storage in use: {media.storage_kind()}")
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (30, 140, 60)).save(buf, "PNG")
    try:
        name = media.save_produce_photo(buf.getvalue())
        print(f"  saved    {name}")
        data = media.read_produce_photo(name)
        print("  read     " + ("ok" if data and data[:3] == b"\xff\xd8\xff" else "FAILED"))
        media.delete_produce_photo(name)
        print("  deleted  " + ("ok" if media.read_produce_photo(name) is None else "FAILED (still there)"))
        ok = bool(data)
    except DomainError as e:
        print(f"  FAILED: {e.detail}")
        print("  Check FARMLINK_SUPABASE_URL, the service_role key, and that the bucket exists (default name farmlink-media).")
        ok = False
    print("All good." if ok else "Not working.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

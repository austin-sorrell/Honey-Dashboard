"""Small gallery images. Originals stay untouched for zoom and download."""
from functools import lru_cache
from io import BytesIO
from threading import BoundedSemaphore

from PIL import Image

_slots = BoundedSemaphore(2)


@lru_cache(maxsize=96)
def thumbnail(source, version):
    # Version is part of the cache key. Bound concurrent full-size decodes.
    with _slots, Image.open(BytesIO(source) if isinstance(source, bytes) else source) as image:
        if image.width * image.height > 24_000_000:
            return None
        image.thumbnail((420, 420), Image.Resampling.LANCZOS, reducing_gap=2)
        buf = BytesIO()
        image.convert("RGB").save(buf, format="JPEG", quality=87)
        return buf.getvalue()

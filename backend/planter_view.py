"""Keep one validated Planter Studio view per linked Windows desktop."""

import base64
import ctypes
import hashlib
import sqlite3
import threading
import time
import io
import math

from PIL import ImageGrab

INTERVAL = 12
MAX_AGE = 48 * 3600

# Reference layout in Revolution's 598 x 424 client area. Allow for window
# borders, theme, ring fill and display scaling, but never fall back to a
# general screenshot if Planter Studio can't be recognized.
RINGS = ((482, 135), (522, 135), (562, 135), (502, 173), (542, 173))
CIRCLE = [
    (round(13 * math.cos(i * math.pi / 8)), round(13 * math.sin(i * math.pi / 8)))
    for i in range(16)
]


def studio_crop(image):
    if not (400 <= image.width <= 2400 and 1.32 <= image.width / image.height <= 1.51):
        return None
    probe = image.convert("RGB").resize((598, 424))
    pixels = probe.load()

    def ring(x, y):
        # Bright rim surrounding a dark disk, including partially filled rings.
        if max(pixels[x - 8, y]) > 160 and max(pixels[x + 8, y]) > 160:
            return False
        return sum(max(pixels[x + i, y + j]) >= 145 for i, j in CIRCLE) >= 11

    def button(y):
        r, g, b = pixels[572, y]
        return b > 135 and b > r + 65 and g > r + 28

    if not all(any(button(y + d) for d in range(-8, 9)) for y in (213, 246, 280)):
        return None
    for dy in sorted(range(-8, 9), key=abs):
        for dx in sorted(range(-14, 15), key=abs):
            if all(ring(x + dx, y + dy) for x, y in RINGS):
                # Omit title, tabs, account, preset, status and hotkeys.
                box = (dx, 70 + dy, 598 + dx, 354 + dy)
                return image.crop(
                    tuple(
                        round(p * scale)
                        for p, scale in zip(
                            box, (image.width / 598, image.height / 424) * 2
                        )
                    )
                )
    return None


def png(view, box):
    # Coordinates are relative to the 598 x 284 recognized panel.
    image = view.crop(
        tuple(
            round(p * scale)
            for p, scale in zip(box, (view.width / 598, view.height / 284) * 2)
        )
    )
    image.thumbnail((880, 486))
    output = io.BytesIO()
    image.save(output, format="PNG", compress_level=3)
    return output.getvalue()


def studio_parts(image):
    view = studio_crop(image)
    if view is None:
        return None
    # Keep only the timetable and Revolution's own clock and five rings.
    # In particular, never expose buttons as if they were interactive.
    return png(view, (3, 39, 443, 282)), png(view, (450, 5, 594, 124))


def capture_studio():
    from command_catalog import revolution_windows

    windows = revolution_windows(ctypes.windll.user32)
    if len(windows) != 1:
        return None
    return studio_parts(ImageGrab.grab(window=windows[0]))


def sync(db, slot, now, capture=capture_studio):
    if not db.execute(
        "SELECT 1 FROM accounts WHERE id=? AND active=1", (slot,)
    ).fetchone():
        return
    parts = capture()
    if not parts:
        return
    timeline, meters = parts
    version = hashlib.sha256(timeline + meters).hexdigest()[:24]
    with db:
        # A clock tick without a visual change needs no new image or download.
        if db.execute(
            """UPDATE planter_schedule SET seen=?
                       WHERE account=? AND version=?""",
            (now, slot, version),
        ).rowcount:
            return
        db.execute(
            """INSERT OR REPLACE INTO planter_schedule
            SELECT id,?,?,?,? FROM accounts WHERE id=? AND active=1""",
            (now, version, timeline, meters, slot),
        )


def start_watcher(path, slot):
    # A stalled Windows window must never hold up log ingestion or commands.
    # One serial loop per desktop, irrespective of connected dashboard clients.
    def watch():
        with sqlite3.connect(path, timeout=2) as db:
            while True:
                try:
                    sync(db, slot, int(time.time()))
                except Exception:
                    # Window closed during capture, desktop locked or DB busy.
                    # Never substitute a screen grab or advance the last good time.
                    db.rollback()
                time.sleep(INTERVAL)

    threading.Thread(target=watch, name="Planter Studio", daemon=True).start()


async def latest(db, slot, now, version):
    result = await db.execute_fetchall(
        """
        SELECT seen,version,CASE WHEN version!=? THEN timeline END,
            CASE WHEN version!=? THEN meters END
        FROM planter_schedule JOIN accounts ON account=id
        WHERE account=? AND active=1 AND seen BETWEEN ? AND ?""",
        (version, version, slot, now - MAX_AGE, now),
    )
    if not result:
        return None
    seen, current, timeline, meters = result[0]
    payload = dict(seen=seen, version=current, recent=now - seen <= INTERVAL * 2)
    if timeline:
        payload.update(
            timeline=base64.b64encode(timeline).decode("ascii"),
            meters=base64.b64encode(meters).decode("ascii"),
        )
    return payload

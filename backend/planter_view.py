"""Read the visible Revolution Planter Studio on request, without sending input."""

import ctypes
import io
import math

from PIL import ImageGrab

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
    for dy in range(-8, 9):
        for dx in range(-12, 13):
            if all(ring(x + dx, y + dy) for x, y in RINGS):
                # Omit title, tabs, account, preset, status and hotkeys.
                box = (max(0, dx), 70 + dy, min(598, 598 + dx), 354 + dy)
                return image.crop(
                    tuple(
                        round(p * scale)
                        for p, scale in zip(
                            box, (image.width / 598, image.height / 424) * 2
                        )
                    )
                )
    return None


def capture_studio():
    from command_catalog import revolution_windows

    user = ctypes.windll.user32
    windows = revolution_windows(user)
    if len(windows) != 1:
        raise ValueError("Open one unminimized Revolution window on this desktop.")
    view = studio_crop(ImageGrab.grab(window=windows[0]))
    if view is None:
        raise ValueError(
            "Open the Planters tab at its normal window size and close any dialogs."
        )
    output = io.BytesIO()
    view.thumbnail((1200, 600))
    view.save(output, format="PNG")
    return output.getvalue()

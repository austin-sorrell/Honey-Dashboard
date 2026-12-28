"""Validate the game's two stacked HUD strips before replacing the last good frame."""

from io import BytesIO

from PIL import Image


def valid_hud(data):
    try:
        with Image.open(BytesIO(data)) as image:
            if image.size != (294, 71):
                return False
            rgb = image.convert("RGB")
    except (ValueError, OSError, Image.DecompressionBombError):
        return False
    for y in (0, 36):
        # Each strip begins with a light gray label and near-black lettering.
        # Ignore the actual counters and the variable fill of the pollen gauge.
        light = dark = 0
        pixels = rgb.crop((3, y + 6, 48, y + 30)).tobytes()
        for r, g, b in zip(*[iter(pixels)] * 3):
            if max(r, g, b) - min(r, g, b) < 38:
                light += min(r, g, b) >= 130
                dark += max(r, g, b) <= 85
        if light < 320 or dark < 24:
            return False
    return True


def find_bars(image):
    """Require two separated label blocks and gold honey digits on the same row."""
    if image.width < 600 or image.height < 300:
        return None
    center = image.width // 2
    band = image.crop((center - 300, 0, center + 300, min(230, image.height))).convert(
        "RGB"
    )
    px = band.load()
    candidates = []
    for y in range(18, band.height - 18, 2):
        # Only scan near the two expected label centers. Never guess from the field.
        for dx in (0, 3, 6, 9, 12):
            left, right = dx, 300 + dx

            def grey(x, dy):
                r, g, b = px[x, y + dy]
                return 135 <= r <= 235 and max(r, g, b) - min(r, g, b) < 19

            if not all(grey(x + 22, dy) for x in (left, right) for dy in (-9, 10)):
                continue
            if any(grey(x + 22, dy) for x in (left, right) for dy in (-16, 16)):
                continue
            if not all(
                sum(grey(x + i, dy) for i in range(4, 44, 4)) >= 9
                for x in (left, right)
                for dy in (-9, 10)
            ):
                continue
            region = band.crop((left + 49, y - 8, left + 190, y + 9))
            digits = (
                region.get_flattened_data()
                if hasattr(region, "get_flattened_data")
                else region.getdata()
            )
            gold = sum(
                r > 205 and 135 < g < 249 and b < 155 and r > b + 80
                for r, g, b in digits
            )
            if gold < 16:
                continue
            # Find the left edge of each label to correct for the window border.
            x0 = next((i for i in range(21) if grey(i, -9) and grey(i, 10)), None)
            x1 = next((i for i in range(300, 321) if grey(i, -9) and grey(i, 10)), None)
            if x0 is not None and x1 is not None and 291 <= x1 - x0 <= 305:
                candidates.append((x0, x1, y))
            break
    if not candidates or candidates[-1][2] - candidates[0][2] > 8:
        return None
    x0, x1, y = candidates[len(candidates) // 2]
    stacked = Image.new("RGB", (294, 71), "#222225")
    for x, dy in ((x0, 0), (x1, 36)):
        width = min(294, 600 - x)
        stacked.paste(band.crop((x, y - 12, x + width, y + 12)), (0, dy + 6))
    out = BytesIO()
    stacked.save(out, format="PNG")
    return out.getvalue() if valid_hud(out.getvalue()) else None


def pollen_meter(frame):
    """Estimate fill only on the standard validated 294px game HUD."""
    if not valid_hud(frame):
        return None
    with Image.open(BytesIO(frame)) as image:
        rgb = image.convert("RGB")
    pixels = rgb.load()

    def column(x):
        # Ignore white counter glyphs. Require agreement across most rows.
        votes = {"rim": 0, "empty": 0, "fill": 0}
        for y in range(43, 65):
            r, g, b = pixels[x, y]
            if max(r, g, b) - min(r, g, b) < 16:
                if 135 <= g <= 220:
                    votes["rim"] += 1
                elif 65 <= g <= 112:
                    votes["empty"] += 1
            elif max(r, g) >= 125 and max(r, g) - b > 55:
                votes["fill"] += 1
        return next((key for key, count in votes.items() if count >= 12), None)

    if column(53) != "rim" or column(285) != "rim":
        return None
    track = [column(x) for x in range(54, 285)]
    while track and track[0] == "rim":
        track.pop(0)
    while track and track[-1] == "rim":
        track.pop()
    if not 216 <= len(track) <= 228 or "rim" in track or track.count(None) > 18:
        return None
    # A valid bar is a single colored prefix followed by gray.
    left = len(track) - track[::-1].index("fill") if "fill" in track else 0
    right = track.index("empty") if "empty" in track else len(track)
    if left > right or right - left > 6:
        return None
    return round(50 * (left + right) / len(track))

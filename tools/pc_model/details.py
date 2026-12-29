"""Local, procedurally drawn material maps, hardware markings and fasteners."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from geometry import SIDE, TOP, add, box, cylinder, panel

font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
atlas = Image.new("RGBA", (1024, 512))
labels = {}


def label(c, text, w, h, color="e4e5ea", basis=SIDE):
    if text not in labels:
        index = len(labels)
        assert index < 32
        u, v = (index % 4) * 256, (index // 4) * 64
        draw = ImageDraw.Draw(atlas)
        f = ImageFont.truetype(str(font), 40)
        size = draw.textbbox((0, 0), text, font=f)
        if size[2] > 242:
            f = ImageFont.truetype(str(font), int(40 * 242 / size[2]))
        x, y, r, b = draw.textbbox((0, 0), text, font=f)
        draw.text((u + 4 - x, v + 4 - y), text, font=f, fill="white")
        labels[text] = np.array(
            [
                [u + 3, v + 5 + b - y],
                [u + 5 + r - x, v + 5 + b - y],
                [u + 5 + r - x, v + 3],
                [u + 3, v + 3],
            ]
        ) / [1024, 512]
    p = np.array([[-w, -h], [w, -h], [w, h], [-w, h]]) / 2 @ basis[:, :2].T + c
    add("legend", p, [[0, 1, 2], [0, 2, 3]], basis[:, 2], color, labels[text])


def filter_mesh(c, w, h, basis=TOP, pitch=3.5):
    panel(
        c, (w, h), "697079", "filter", basis, 20, (w / pitch, h / (pitch * np.sqrt(3)))
    )


def maps():
    # Perforations on the magnetic dust filter and the smaller blanking plates.
    # Staggered hexagonal punches with a narrow lit edge. Two rows repeat
    # every sqrt(3) pitches, including the split cells at the tile edges.
    tex = Image.new("RGB", (128, 222), "#888888")
    draw = ImageDraw.Draw(tex)
    for x, y in [(64, 111), (0, 0), (128, 0), (0, 222), (128, 222)]:
        for r, offset, shade in [(63, 0, "#ececec"), (60, -2, "#080808")]:
            points = [
                (x + r * np.sin(a), y + offset + r * np.cos(a))
                for a in np.arange(6) * np.pi / 3
            ]
            draw.polygon(points, fill=shade)
    # Motherboard copper paths under solder mask, vias and surface-mount pads.
    rng = np.random.default_rng(945)
    pcb = Image.new("RGB", (1024, 1280), "#23252a")
    draw = ImageDraw.Draw(pcb)
    for i in range(180):
        x, y = rng.integers(0, 1024), rng.integers(0, 1280)
        a, b, d = rng.integers(16, 128, 3)
        dx, dy = rng.choice([-1, 1], 2)
        ink = rng.choice(["#36373c", "#414247", "#191a1c"])
        for j in range(rng.integers(3, 11)):
            p, q = x + dx * j * 2, y - dy * j * 4
            path = [
                (p, q),
                (p + dx * a, q),
                (p + dx * (a + b), q + dy * b),
                (p + dx * (a + b + d), q + dy * b),
            ]
            draw.line(path, fill=ink, width=2)
            u, v = path[-1]
            draw.ellipse([u - 1, v - 1, u + 1, v + 1], fill="#a09b89")
    for _ in range(430):
        x, y = rng.integers(0, 1024), rng.integers(0, 1280)
        for i in range(rng.integers(2, 6)):
            draw.rectangle((x, y, x + 9, y + 4), fill="#bab9aa")
            draw.rectangle((x + 2, y, x + 7, y + 4), fill="#191919")
            y += 8
    return {"legend": atlas, "laminate": pcb, "filter": tex}


def screw(c, r=2.6, basis=SIDE, finish="74777e", cross=True):
    cylinder(c, r, 1.15, finish, "alloy", basis, 10)
    box(
        np.array(c) + basis[:, 2] * 0.62,
        [1.35 * r, 0.33 * r, 0.14],
        "0b0c0e",
        "polymer",
        basis=basis,
    )
    if cross:
        box(
            np.array(c) + basis[:, 2] * 0.64,
            [0.32 * r, 1.3 * r, 0.14],
            "0a0b0d",
            "polymer",
            basis=basis,
        )

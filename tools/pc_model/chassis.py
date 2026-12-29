"""4000D Airflow. Dimensions include the bezel, feet and rear thumbscrews."""

import numpy as np

from sails import SAILS
from details import filter_mesh, label, screw
from geometry import (
    FRONT,
    REAR,
    SIDE,
    TOP,
    box,
    circle,
    cylinder,
    panel,
    plate,
    rect,
    tube,
)

steel = "383b42"
black = "17191f"
trim = "4b4e53"
nickel = "999ba2"
yellow = "ecc444"


def lattice(columns, rows, pitch, badge=False):
    """Punch opposing triangles. Six meet at each hub of the Airflow grille."""
    half = pitch / 2
    rise = half / np.sqrt(3)
    holes = []
    for i in range(columns * 2):
        for j in range(-rows, rows + 1):
            # Stagger the vertical edges and finish with half hexagons.
            x = (i - columns + 0.5) * half
            y = j * rise
            direction = 1 if (i + j) % 2 else -1
            triangle = np.array([[-half / 2, -rise], [-half / 2, rise], [half / 2, 0]])
            triangle[:, 0] *= direction
            triangle += [x, y]
            center = triangle.mean(axis=0)
            if badge and np.linalg.norm(center - [0, -171]) < 11:
                continue
            holes.append(center + (triangle - center) * 0.76)
    return holes


def front():
    for z in (5, 225):
        box((433, 244, z), (40, 444, 10), trim, b=1.1)
    for y in (28, 461):
        box((433, y, 115), (40, 10, 211), trim, b=0.85)
    for y in (47, 438):
        box((427, y, 115), (28, 20, 180), black, b=1)
    for z in (35, 195):
        box((404.5, 243, z), (3.5, 417, 32), black, b=1)
    for y in (47, 438):
        box((413, y, 115), (4, 21, 174), black, b=0.6)
    plate(
        (446, 244, 115),
        rect(194, 406, 2),
        1.05,
        steel,
        basis=FRONT,
        holes=lattice(7, 30, 20.55, badge=True),
    )
    for z in (19, 211):
        box((438, 244, z), (15, 404, 2.5), steel, b=0.45)
    for sail in SAILS:
        plate((446.66, 73, 115), sail, 0.32, "c4c8cb", "satin", FRONT)


def oval(width, height):
    ring = circle(height / 2, 16)
    ring[:, 0] += np.sign(ring[:, 0]) * ((width - height) / 2)
    return ring


def roof():
    # Folded steel with through holes. Sockets extend below the roof skin.
    x = 383
    cutouts = {
        166: rect(16, 16, 0.85),
        134: rect(14.8, 7.8, 0.45),
        111: oval(10, 4.8),
        89: circle(4.25, 20),
        67: rect(8, 8, 0.65),
    }
    plate(
        (210, 463.5, 115),
        rect(406, 228, 1.2),
        2,
        steel,
        basis=TOP,
        holes=[shape + [x - 210, 115 - z] for z, shape in cutouts.items()],
    )
    for z in (4, 226):
        box((210, 458, z), (406, 9, 6), steel, b=0.65)
    box((188, 465, 121), (306, 1, 168), black, b=0.45)
    filter_mesh((188, 465.7, 121), 301, 163, pitch=4.6)
    box((39, 465.9, 121), (8, 0.57, 22), yellow, b=0.2)
    for z, w in [(166, 14.45), (67, 6.6)]:
        box((x, 461.8, z), (w + 3, 1.2, w + 3), "090a0b", "polymer")
        box((x, 463.83, z), (w, 3.1, w), "494c53", b=0.42)
    arc = np.linspace(0.56, 2 * np.pi - 0.56, 16)
    tube(
        [(x - 3.8 * np.cos(a), 465.44, 166 + 3.8 * np.sin(a)) for a in arc],
        0.34,
        "b0d9ef",
        "light",
        5,
    )
    box((x - 3, 465.46, 166), (5, 0.2, 0.85), "b0d9ef", "light")
    # Nickel sleeves, molded tongues, contact pads and a dark socket floor.
    for z, opening in [
        (134, rect(13.1, 6.25, 0.3)),
        (111, oval(8.9, 3.55)),
        (89, circle(3.24, 20)),
    ]:
        plate((x, 460.65, z), cutouts[z] * 0.995, 8.1, nickel, "alloy", TOP, [opening])
        plate((x, 456.3, z), cutouts[z], 0.6, "060609", "polymer", TOP)
    box((x, 460, 132.4), (11.8, 6.8, 1.7), yellow, "polymer", 0.12)
    box((x, 460, 111), (6.8, 6.8, 0.82), "34363c", "polymer", 0.12)
    for z, count, pitch in [(133.3, 4, 2.45), (111.45, 10, 0.55)]:
        for i in range(count):
            box(
                (x + (i - (count - 1) / 2) * pitch, 461.3, z),
                (pitch * 0.45, 3.35, 0.12),
                "dab66a",
                "alloy",
            )
    for z, txt in [(134, "USB"), (111, "C"), (89, "AUX"), (67, "R")]:
        label(
            (396, 464.68, z),
            txt,
            6 if len(txt) > 1 else 2,
            2.4,
            "a4a7ab",
            FRONT[:, [0, 2, 1]] * [1, -1, 1],
        )


def rear():
    # Cutouts for the ATX shield, exhaust, horizontal PCIe and vertical slots.
    vents = [
        rect(48, 158) + [-60, 103],
        circle(57, 40) + [34, 122],
        rect(123, 145) + [-7, -57],
        rect(37, 128) + [79, -57],
    ]
    plate(
        (8, 243, 115),
        rect(221, 430),
        2,
        steel,
        basis=REAR,
        holes=vents + [rect(154, 88) + [0, -173]],
    )
    holes = [h for h in lattice(7, 13, 16) if np.linalg.norm(h, axis=1).max() < 55]
    plate((6.5, 365, 149), circle(58, 40), 0.9, steel, basis=REAR, holes=holes)
    for z in (88, 209):
        for y in [314, 404]:
            box((6.4, y, z), (1.45, 39, 3.8), black, b=0.49)
            screw((5.2, y + 7, z), 3, REAR)
    for z in (8, 222):
        for y in (54, 432):
            cylinder((4, y, z), 5, 8, "2b2c30", "enamel", REAR, 12, 0.8)
    for j in range(7):
        y = 125.5 + 20.32 * j
        box((7.4, y, 108), (2.8, 19.7, 126), nickel if j in (4, 5) else trim, b=0.55)
        screw((5.4, y, 171), 3.25, REAR)
        if j != 5:
            filter_mesh((5.88, y, 107), 114, 14, REAR, 6)
    for z in (68, 94, 120, 146):
        box((5.7, 227, z), (1.2, 9, 20), nickel, "alloy", 0.44)
        box((4.99, 227, z), (0.48, 5, 15), black)
        box((4.67, 226, z), (0.25, 1.1, 12), "767677")
    for z in (185, 204):
        box((7.1, 186, z), (3, 132, 18.5), trim, b=0.65)
        filter_mesh((5.4, 186, z), 13, 119, REAR, 5)
    box((10, 346, 55), (3, 159, 49), "5d6064", "alloy", 0.7)
    for y, z, w, h, col in [
        (405, 54, 16, 7, "2a2b2e"),
        (389, 55, 17, 6, "2e2d2c"),
        (332, 45, 16, 14, "221b18"),
    ] + [
        (y, z, 14, 7, "3262a3" if y != 351 else "1a1b1b")
        for z in (44, 66)
        for y in (372, 361, 351, 315)
    ]:
        plate(
            (6.8, y, z),
            rect(w + 2, h + 2, 0.5),
            3.3,
            nickel,
            "alloy",
            REAR,
            [rect(w, h)],
        )
        box((8.24, y, z), (0.4, h, w), "090a0d")
        box((6.95, y - 1.4, z), (2.25, 2.1, w - 2), col)
    for z, col in zip((42, 55, 68), ("819ab6", "90ad99", "bc808b")):
        for y in (282, 296):
            cylinder((7.1, y, z), 4.7, 3.5, col, "satin", REAR)
            cylinder((5.21, y, z), 3, 0.4, "0a0b0c", "polymer", REAR)
    # IEC socket, power rocker, PSU grille.
    box((87, 70, 115), (159, 86, 151), black, b=1)
    filter_mesh((7.32, 70, 143), 91, 72, REAR, 6)
    for z in [44, 186]:
        for y in [32, 108]:
            screw((6.79, y, z), 3, REAR)
    # Recessed IEC C14 socket with chamfered shoulders and three flat pins.
    socket = np.array([[-13, -9], [13, -9], [13, 4], [8, 9], [-8, 9], [-13, 4]])
    plate((5.3, 57, 68), rect(32, 24, 1.5), 4.4, trim, "polymer", REAR, [socket])
    plate((7.15, 57, 68), socket, 0.45, "090a0c", "polymer", REAR)
    for z in (61, 68, 75):
        box((4.7, 61 if z == 68 else 54, z), (4.65, 5.1, 1.7), nickel, "alloy", 0.23)
    # A raised, tilted rocker seated inside a separate recessed surround.
    plate((6, 89, 68), rect(32, 19, 1.6), 3, trim, "polymer", REAR, [rect(26, 15, 0.8)])
    angle = 0.205
    axis = REAR @ np.array(
        [
            [np.cos(angle), 0, -np.sin(angle)],
            [0, 1, 0],
            [np.sin(angle), 0, np.cos(angle)],
        ]
    )
    pivot = np.array([4.65, 89, 68])
    box(pivot, (24, 13.4, 4.1), "25272b", "polymer", 0.8, axis)
    for sign, text in [(-1, "I"), (1, "O")]:
        label(
            pivot + axis @ [sign * 6, 0, 2.16],
            text,
            1.7 if sign < 0 else 5.5,
            5.4,
            "ebebee",
            axis,
        )


def feet():
    # The end rails continue down to short tapered corner shoes.
    for x, depth in [(24, 32), (433, 40)]:
        for side in (-1, 1):
            outline = np.array(
                [
                    [0, 23.5],
                    [0, 2],
                    [1.1, 0.9],
                    [21, 0.9],
                    [23, 1.6],
                    [46, 20.5],
                    [51, 22],
                    [51, 23.5],
                ]
            )
            outline[:, 0] = side * (outline[:, 0] - 115)
            plate((x, 0, 115), outline, depth, "303339", "polymer", REAR)
            box((x, 1, 115 + side * 103), (depth - 3, 2, 20), black, "polymer", 0.4)
            # Small reinforcement ribs at the inside return.
            for d in (-1, 1):
                box(
                    (x + d * (depth / 2 - 2), 19, 115 + side * 83),
                    (2, 6, 9),
                    black,
                    "polymer",
                )


def build_case():
    front()
    rear()
    roof()
    box((211, 241, 3), (407, 425, 6), steel, b=1)
    box((212, 25, 115), (411, 6, 224), steel, b=0.9)
    feet()
    box((209, 281, 29), (396, 337, 5), black, b=0.8)
    # Raised cable cover and grommet behind the DIMMs.
    box((318, 282, 42), (63, 330, 21), "2b2f36", b=2)
    box((296, 282, 56), (16, 330, 10), trim, b=1.5)
    label(
        (296, 156, 61.2), "CORSAIR", 23, 4.6, "bec0c4", SIDE[:, [1, 0, 2]] * [1, -1, 1]
    )
    box((296, 134, 61.3), (7, 0.95, 0.6), yellow)
    for y in (306, 395):
        box((271, y, 33), (23, 69, 2), "0b0d0f", "polymer", 0.86)
    # Window frame and folded shroud.
    for x in [16, 405]:
        box((x, 241, 219), (13, 426, 9), black, b=0.97)
    for y in [34, 448]:
        box((211, y, 219), (388, 12, 10), black, b=0.95)
    box((191, 71, 219), (359, 86, 3.2), steel, b=0.95)
    box((192, 112.4, 125), (360, 3.1, 186), steel, b=1.1)
    box((370, 71, 125), (3, 86, 185), steel, b=1)
    filter_mesh((100, 114.1, 133), 141, 135, pitch=6)
    for x in (208, 292):
        box((x, 114.3, 141), (60, 0.65, 18), black, b=0.3)
    for z in (61, 205):
        for x in (42, 155, 349):
            screw((x, 114.6, z), 2.6, TOP)
    for y in (36, 446):
        box((211, y, 226), (407, 18, 4), "101115", b=0.55)
    for x in (16, 406):
        box((x, 241, 226), (17, 392, 4), "101115", b=0.55)
    panel((211, 241, 229), (407, 428), "ffffff", "glass")

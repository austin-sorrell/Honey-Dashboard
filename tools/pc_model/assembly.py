"""B550 ATX layout, low-offset tower cooler, paired DIMMs and a Ventus-style card."""

import numpy as np

from cooling import gpu_fans
from details import label, screw
from geometry import (
    BOTTOM,
    FRONT,
    REAR,
    SIDE,
    TOP,
    add,
    box,
    circle,
    cylinder,
    lathe,
    panel,
    plate,
    rect,
    rgb,
    tube,
)

ink = "181b20"
alu = "999ea7"
dark = "373941"
gold = "d7aa58"
vertical = SIDE[:, [1, 0, 2]] * [1, -1, 1]
dimm_x = (204, 224)


def motherboard():
    box((136, 273.5, 47), (244, 305, 1.6), "202226", "polymer", 0.55)
    panel((136, 273.5, 47.93), (244, 305), "ffffff", "laminate", SIDE, 9, (1, 1))
    for x in (22, 177, 251):
        for y in (128, 262, 418):
            cylinder((x, y, 39), 3, 14, "ae9061", "alloy", SIDE, 8)
            cylinder((x, y, 48.23), 4, 0.5, alu, "satin", SIDE, 12)
            screw((x, y, 49), 2.7)
    # Rear connectors and I/O armour.
    for y, w in [(283, 26), (319, 37), (355, 30), (390, 34)]:
        box((31, y, 61), (35, w, 25), alu, "satin", 0.8)
        for j in [-6, 6]:
            box((49, y + j, 63), (1, 4, 12), "393d44")
    plate(
        (66, 352, 72),
        [(-14, -60), (8, -51), (8, 53), (2, 60), (-15, 60)],
        41,
        ink,
        "satin",
    )
    for j in range(6):
        box((54 + j * 3.5, 354, 92.8), (1.7, 90, 1.9), dark, "satin", 0.29)
    for j in range(3):
        plate(
            (62, 324 + j * 9, 94),
            [(-10, 4), (9, -12), (9, -8), (-10, 8)],
            0.43,
            gold if j == 1 else alu,
        )
    label((70, 370, 94), "TUF GAMING", 35, 4.4, basis=vertical)
    box((130, 410, 61), (99, 19, 24), ink, "satin", 1.25)
    for j in range(11):
        box((84 + j * 8.9, 410, 74), (5.5, 19, 3.8), dark, "satin", 0.69)
    # Power stages, ferrite chokes and silver-topped capacitors.
    for x, y in [(83, 307 + i * 10.5) for i in range(9)] + [
        (99 + i * 11, 392) for i in range(6)
    ]:
        box((x, y, 53), (8.6, 8.75, 9), dark, "satin", 0.5)
        cylinder(
            (x + 9, y - 9 if y == 392 else y, 54), 3.6, 11, "797e87", "alloy", SIDE, 10
        )
    box((143, 337, 51), (55, 55, 6), ink, "polymer")
    box((143, 337, 55), (40, 40, 2), alu, "alloy", 0.7)
    for x in [194, 204, 214, 224]:
        box((x, 337, 51), (8.7, 141, 6), "24252b", "polymer", 0.55)
        box((x, 337, 54.2), (2.7, 132, 0.6), "050606", "polymer")
        for y in [267, 407]:
            box(
                (x, y, 56),
                (8.4, 6, 15),
                "595b63" if x in dimm_x else ink,
                "polymer",
                0.7,
            )

    box((245, 358, 56), (7, 51, 15), ink, "polymer", 0.55)
    box((238, 358, 56), (7, 51, 15), ink, "polymer", 0.55)
    for j in range(6):
        box((251, 159 + j * 12, 55), (14, 10, 12), dark, "polymer", 0.45)
    # Reinforced PCIe slots, storage and chipset.
    for y, width in [(228, 93), (183, 32), (158, 93), (138, 32)]:
        x = 60 + width * 0.5
        box((x, y, 53), (width, 8, 10), alu if y == 228 else ink, "satin", 0.6)
        box((x, y, 58), (width - 3, 2, 1), "08090d")
        if width > 60:
            box((x + width / 2 + 3, y, 54), (7, 10, 12), "60646e", "polymer", 0.8)
    for y in [251, 141]:
        x = 137 if y == 251 else 193
        box((x, y, 52), (91, 20, 6), ink, "satin", 1)
        for i in range(-3, 4):
            box((x, y + i * 2.45, 55.67), (76, 1.2, 1.85), dark, "satin")
        for s in [-41, 41]:
            screw((x + s, y, 55), 2)
    for y in (148, 159, 170, 181):
        cylinder((43, y, 54), 4.3, 12, gold, "alloy", SIDE, 12)
        cylinder((43, y, 60.3), 3.6, 0.7, "c8b488", "alloy", SIDE, 12)
    cylinder((164, 178, 51), 12, 5, ink, "polymer", SIDE, 24)
    cylinder((164, 178, 54), 10.6, 1.7, "b7babf", "alloy", SIDE, 24)
    label((164, 178, 55), "+", 5, 5, "525357")
    box((213, 190, 54), (45, 63, 11), dark, "satin", 1.45)
    for j in range(5):
        plate(
            (213, 180 + j * 7, 60),
            [(-21, 0), (19, -19), (19, -17), (-21, 2)],
            1,
            gold if j == 0 else ink,
        )
    label((207, 187, 61.1), "TUF", 15, 6)
    for x in [36, 80, 117, 154, 207, 226]:
        box((x, 126, 51), (16, 6, 6), ink, "polymer")
        for j in range(5):
            box((x - 6 + j * 3, 126, 55), (1, 1, 4), gold, "alloy")
    label((139, 271, 48.25), "B550-PLUS", 35, 3.5)
    label((110, 168, 48.25), "ASUS", 22, 5)
    # ATX loom. The run turns behind the routing bar.
    for i in range(12):
        y = 335 + 4.1 * i
        tube(
            [
                (241, y, 64),
                (241, y, 84),
                (249, y - 1, 96),
                (263, y - 5, 101),
                (275, y - 9, 91),
                (278, y - 12, 73),
                (279, y - 12, 35),
            ],
            1.9,
            "383b44" if i % 3 == 0 else ink,
        )
    for x, y, z in [(241, 357, 71), (278, 345, 61)]:
        box((x, y, z), (9, 51, 5), "262933", "polymer", 0.8)
    for i in range(4):
        tube(
            [
                (47 + 4 * i, 415, 53),
                (47 + 4 * i, 417, 74),
                (43 + 4 * i, 435, 79),
                (53 + 4 * i, 442, 47),
                (56 + 4 * i, 442, 32),
            ],
            1.9,
            "20222a",
        )


def memory():
    for x in dimm_x:
        box((x, 337, 78), (1.6, 132, 46), "12141a", "polymer")
        for s in [-1, 1]:
            basis = FRONT if s == 1 else REAR
            plate(
                (x + 2.52 * s, 337, 78),
                [(-21, -66), (14, -66), (21, -56), (21, 56), (14, 66), (-21, 66)],
                3.5,
                "363940",
                "satin",
                basis,
            )
            box((x + 4.34 * s, 337, 82), (0.26, 78, 10), ink, "polymer")
            label(
                (x + 4.55 * s, 337, 82),
                "VENGEANCE RGB PRO",
                65,
                4.5,
                "d0cdca",
                np.column_stack([basis[:, 1], -basis[:, 0], basis[:, 2]]),
            )
            for y in (284, 291, 298, 305, 369, 376, 383, 390):
                box((x + 4.34 * s, y, 94), (0.29, 3, 4.8), "090a0e", "polymer")
        for y in (283, 391):
            box((x, y, 100), (8.6, 7, 5), dark, "satin", 0.8)
        box((x, 337, 102), (7.7, 125, 8), "c3e0ff", "light", 2.3)
        for y in range(277, 397, 12):

            def shade(t):
                return rgb("e4eaff") + [
                    0.065 * np.sin(t * 0.09),
                    0.035 * np.cos(t * 0.1),
                    0,
                ]

            add(
                "light",
                [
                    (x - 2.2, y, 106.1),
                    (x + 2.2, y, 106.1),
                    (x + 2.2, y + 12, 106.1),
                    (x - 2.2, y + 12, 106.1),
                ],
                [[0, 1, 2], [0, 2, 3]],
                [0, 0, 1],
                [shade(y)] * 2 + [shade(y + 12)] * 2,
            )
        for s in (-1, 1):
            add(
                "halo",
                [(x, y, 106.35) for y in (276, 398)]
                + [(x + s * 12, y, 106.35) for y in (398, 276)],
                np.array([[0, 1, 2], [0, 2, 3]])[:, ::-s],
                [0, 0, 1],
                [[0.69, 0.8, 1, 0.25]] * 2 + [[0.69, 0.8, 1, 0]] * 2,
            )


def cooler():
    # The heat spreader meets the base at z=56. A slim 45 mm stack clears A2.
    box((143, 337, 59.55), (40, 38, 6.9), "bbbac0", "alloy", 1.2)
    for s in [-1, 1]:
        box((143, 337 + s * 27, 60), (65, 11, 6), alu, "alloy", 1)
        for x in (116, 170):
            screw((x, 337 + s * 27, 64), 3.4)
    for j in range(5):
        x = 127 + 8 * j
        y = 363 + 7 * j
        for target in [y, 674 - y]:
            s = 1 if target > 337 else -1
            tube(
                [
                    (x, 337, 63),
                    (x, 337 + 17 * s, 63),
                    (x, target, 78),
                    (x, target, 95),
                    (x, target, 207),
                ],
                2.97,
                "aa8263",
                "alloy",
                10,
            )
            cylinder((x, target, 207), 3.16, 7, "737984", "alloy", SIDE, 12, 0.9)
    for i in range(50):
        box((143, 337, 95 + 2.2 * i), (45, 124, 0.66), "616570", "alloy")
    # Chamfered dark top cap with exposed heatpipe ends, retention clips and screws.
    plate((143, 337, 205), rect(45, 125, 5), 2.6, "363a43", "satin")
    for x in (123, 163):
        box((x, 337, 206.63), (1, 93, 0.55), "848b99", "alloy")
    for y in [318, 356]:
        cylinder((143, y, 206.6), 4.4, 0.9, "18191d", "satin")
        screw((143, y, 207.2), 2.6)
    label((143, 341, 206.54), "Cooler", 28, 6.5, "c6cad1")
    label((143, 333, 206.54), "Master", 29, 6.5, "c6cad1")
    for y, s in [(274, -1), (400, 1)]:
        tube(
            [
                (178, y, 98),
                (162, y + s * 2, 99),
                (156, y + s * 2, 112),
                (156, y + s * 2, 183),
                (162, y + s * 2, 204),
                (178, y, 204),
            ],
            0.99,
            "bec3cc",
            "alloy",
            6,
        )


def graphics():
    # 235 x 124 x 42 mm. Two open fan wells face down into the case.
    origin = np.array([129.5, 194, 123])
    holes = [circle(48.5, 48) + [x - origin[0], z - origin[2]] for x, _, z in gpu_fans]
    plate(origin, rect(231, 121, 8), 4, ink, "polymer", BOTTOM, holes)
    for x, y, z in gpu_fans:
        lathe(
            (x, y, z),
            [(49, -7), (50, 5), (49, 6.2), (48.3, 6), (48.3, -7)],
            "696c73",
            "satin",
            BOTTOM,
            40,
        )
    for x in (22, 237):
        box((x, 203, 123), (9, 17, 107), dark, "satin", 1.6)
    box((129, 226, 112), (230, 2, 98), "1d2323", "polymer")
    # Cooler core, vent gaps, and nickel-plated tubes visible through the side.
    for i in range(80):
        x = 27 + i * 2.61
        box((x, 216, 123), (0.92, 16, 109), "a4a7ab", "alloy")
    for z in (93, 126, 159):
        tube([(26, 218, z), (231, 218, z)], 3.1, "ad9781", "alloy", 10)
    box((124, 224, 172), (202, 4, 15), "515765", "alloy", 0.8)
    box((128, 230, 117), (224, 4, 109), ink, "polymer", 1)
    plate(
        (129, 233, 123),
        [
            (-116, -47),
            (-109, -60),
            (82, -60),
            (113, -37),
            (113, 49),
            (98, 59),
            (-116, 59),
        ],
        2,
        "383a40",
        "satin",
        TOP,
    )
    for i in range(5):
        plate(
            (129, 234.23, 123),
            [
                (-116, 12 - i * 5),
                (-70, 58 - i * 5),
                (-65, 58 - i * 5),
                (-116, 7 - i * 5),
            ],
            0.32,
            "565961",
            "satin",
            TOP,
        )
    for i in range(5):
        box((222, 234.3, 106 + i * 8), (28, 0.42, 4.2), ink, b=0.15)
    label((148, 234.25, 131), "GEFORCE", 52, 10, "c6cbd1", TOP)
    label((139, 234.25, 145), "RTX", 33, 11, "c6cbd1", TOP)
    for x in (31, 79, 121, 198):
        for z in (88, 158):
            screw((x, 234.7, z), 2.56, TOP, "757883")
    # End cap with vent scallops and return bends from the heat pipes.
    for z in (82, 116, 150):
        tube(
            [
                (226, 221, z),
                (240, 221, z),
                (245, 217, z + 3),
                (240, 212, z + 7),
                (226, 212, z + 7),
            ],
            2.35,
            "b4a591",
            "alloy",
            9,
        )
    for z in range(81, 168, 9):
        box((241.85, 202, z), (0.88, 11, 3.65), "181b22", "polymer", 0.34)
    box((239, 225, 114), (6, 4, 90), "898e99", "alloy", 1)
    # An angular outer rail frames the fins and the recessed lettering.
    plate(
        (128, 211, 181),
        [
            (-113, -13),
            (-96, -18),
            (-76, -18),
            (-61, -9),
            (-8, -9),
            (0, -16),
            (91, -16),
            (113, -7),
            (113, 2),
            (97, -5),
            (10, -5),
            (3, 1),
            (-61, 1),
            (-73, 7),
            (-93, 7),
        ],
        6.8,
        dark,
        "satin",
    )
    plate(
        (128, 211, 184),
        [(-113, -9), (-91, -17), (-83, -17), (-108, -6)],
        1.8,
        alu,
        "alloy",
    )
    plate(
        (128, 211, 184), [(52, -16), (87, -16), (108, -9), (97, -9)], 1.8, alu, "alloy"
    )
    box((65, 212, 182), (59, 16, 5), "202125", "polymer", 0.85)
    label((65, 212, 184.8), "msi", 29, 10, "f1f2f5")
    box((153, 216, 182), (97, 17, 5.9), ink, "polymer", 1.1)
    label((153, 216, 185.18), "GEFORCE RTX", 82, 9, "ffffff")
    for x in [34, 96, 106, 200]:
        screw((x, 211, 184.3), 1.65)
    # Eight pin PCIe loom, down to the shroud grommet.
    box((219, 224, 180), (21, 12, 10), "17181b", "polymer", 0.73)
    for i in range(8):
        x = 208.5 + 3 * i
        tube(
            [
                (x, 224, 185),
                (x, 224, 202),
                (x, 216, 213),
                (x, 185, 217),
                (x - 3, 149, 208),
                (x - 8, 132, 192),
                (x - 8, 116.7, 155),
            ],
            1.44,
            "444854" if i in [1, 6] else "21232b",
        )
    for y, z in [(207, 215), (173, 215)]:
        box((218, y, z), (27, 4, 8), dark, "satin", 0.83)

    # Leave space for the motherboard's chipset heatsink and engage the x16 slot.
    box((105, 228, 60.65), (85, 2.5, 4.1), gold, "alloy")

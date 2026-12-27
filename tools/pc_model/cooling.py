"""Swept rotors with a fixed stator, cap and diffuser. All pivots are at the shaft."""

from math import cos, pi, sin

import numpy as np

from details import label, screw
from geometry import (
    BOTTOM,
    FRONT,
    add,
    box,
    circle,
    cylinder,
    grid,
    lathe,
    pivots,
    plate,
    rect,
    rgb,
    unit,
)

case_fans = [(419, y, 115) for y in (121, 242, 363)] + [(22, 365, 149)]
cooler_fan = (179, 337, 151)
gpu_fans = [(74, 200, 124), (183, 200, 124)]


def blades(c, name, r, basis, count, gpu):
    pivots[name] = c
    # Radial sweep and changing twist from the motor to the tip.
    f = np.linspace(0, 1, 6)[:, None]
    u = np.array([0, 0.12, 0.36, 0.72, 0.89, 1])[None, :]
    radius = r * (0.315 + 0.68 * f - 0.06 * f**4 * (u - 0.5) ** 2 * 4)
    z = (1.8 - (u - 0.5) * (8.3 - 3.9 * f) - 2.0 * (2 * u - 1) ** 2) * (
        1 if gpu else 1.6
    )
    for i in range(count):
        phase = 2 * pi * (i + 0.13 * c[1]) / count
        a = phase + 0.9 * f - 0.36 * f * f + (0.54 + 0.16 * f) * (u - 0.5) * (9 / count)
        p = np.stack((radius * np.cos(a), radius * np.sin(a), z), axis=-1) @ basis.T + c
        normal = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
        tint = (
            rgb("515961" if gpu else "bddcec")
            * (0.6 + 0.3 * f + 0.12 * np.sin(u * 3.14))[:, :, None]
        )
        # Vary only the edge coverage for a single-pass shutter effect.
        alpha = np.broadcast_to([0.08, 0.68, 0.98, 0.96, 0.63, 0.08], z.shape)
        rgba = np.concatenate([tint, alpha[:, :, None]], axis=-1)
        add(
            name,
            p.reshape(-1, 3),
            grid(6, 6)[:, ::-1],
            normal.reshape(-1, 3),
            rgba.reshape(-1, 4),
        )


def led_ring(c, r, basis, width, phase):
    def hue(disc, i):
        t = disc @ basis[:, 1] * 0.42 + disc @ basis[:, 0] * 0.28 + phase
        return (rgb("99ddff") + t[:, None] * [0.30, -0.095, 0.0]) * [
            0.62,
            0.93,
            1,
            0.94,
            0.58,
        ][i]

    w = width / 2
    lathe(
        c,
        [(r + w, -2), (r + w, -0.45), (r + w * 0.7, 0), (r - w, 0), (r - w, -1.9)],
        hue,
        "light",
        basis,
        48,
    )

    def fade(disc, i):
        return np.column_stack(
            [hue(disc, 2), np.full(len(disc), [0, 0.24, 0.44, 0.23, 0][i])]
        )

    lathe(
        c,
        [(r + 9, 0.55), (r + w, 0.55), (r, 0.55), (r - w, 0.55), (r - 12, 0.55)],
        fade,
        "halo",
        basis,
        40,
    )


def frame(c, phase, cpu=False):
    c = np.array(c)
    dark = "24262d"
    # Front face, hollow bearing wall, corner grommets and motor supports.
    for s in [-1, 1]:
        plate(
            c + [s * 10.7, 0, 0],
            rect(120, 120, 7),
            3.6,
            dark,
            "polymer",
            FRONT,
            [circle(56.25, 48)],
        )
    lathe(
        c,
        [(57, -10), (57, 10), (55, 10), (55, -10), (57, -10)],
        "353841",
        "polymer",
        FRONT,
        48,
    )
    for i in range(4):
        a = pi * (0.25 + 0.5 * i)
        end = c + [0, round(sin(a)) * 52.5, round(cos(a)) * 52.5]
        box(end, (24.6, 13, 13), "24272f", "polymer", 2.25)
        box(end + [12.5, 0, 0], (0.85, 10, 10), "111318", "polymer", 0.34)
        screw(end + [13, 0, 0], 3.25, FRONT, "656870")
        p = np.array([[15, -2.3], [57, 5], [57, 9], [15, 2.3]]) @ np.array(
            [[cos(a), sin(a)], [-sin(a), cos(a)]]
        )
        plate(c + [-10.5, 0, 0], p, 3, dark, "polymer", FRONT)
    cylinder(c, 18.7, 21, "383a45", "satin", FRONT, 32, 1.75)
    cylinder(c + [11, 0, 0], 16, 2.5, "121419", "enamel", FRONT, 32, 0.72)
    cylinder(c + [-11, 0, 0], 14, 2.7, "202128", "polymer", FRONT, 24)
    for j in range(3):
        plate(
            c + [12.43, j - 0.8, 3.7 - j * 3.4],
            [(-2, -3), (0.9, -2.8), (1.5, 0.5), (0.1, 4.6), (-0.4, 0.2)],
            0.25,
            "efeff1",
            "satin",
            FRONT,
        )
    led_ring(c + [12.5, 0, 0], 53, FRONT, 5.2, phase)
    led_ring(c + [11.5, 0, 0], 18.7, FRONT, 2.8, phase)
    # The inner lip catches light on the intake side of the window.
    lathe(
        c,
        [(55, -11), (55, -7), (53, -7), (53, -11), (55, -11)],
        "6a99bc",
        "light",
        FRONT,
        36,
    )
    if cpu:
        for y in [-48, 48]:
            box(c + [-1, y, 59], (23, 5, 3.5), "3e4047", "polymer", 1)


def build_fans():
    for i, c in enumerate([*case_fans, cooler_fan]):
        frame(c, 0.32 - 0.18 * i, i == 4)
        blades(c, "RotorX" + str(i), 51, FRONT, 9, False)
    for i, c in enumerate(gpu_fans):
        blades(c, "RotorY" + str(i), 47, BOTTOM, 13, True)
        cylinder(c, 15.5, 12, "343840", "polymer", BOTTOM, 24, 1)
        cylinder(np.array(c) + [0, -6.2, 0], 13, 1, "171921", "enamel", BOTTOM, 24)
        label(np.array(c) + [0, -6.9, 0], "msi", 16, 6, basis=BOTTOM)

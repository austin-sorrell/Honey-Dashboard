"""Offline geometry in mm. X runs from rear to front, Y up, Z towards the window."""

from collections import defaultdict
from math import pi

import mapbox_earcut
import numpy as np

# Columns are local right, up and outward normal.
SIDE = np.eye(3)
FRONT = SIDE[:, [2, 1, 0]] * [-1, 1, 1]
REAR = SIDE[:, [2, 1, 0]] * [1, 1, -1]
TOP = SIDE[:, [0, 2, 1]] * [1, -1, 1]
BOTTOM = SIDE[:, [0, 2, 1]]
batches = defaultdict(list)
pivots = {}
finishes = {
    # metalness, perceptual roughness
    "enamel": (0.40, 0.41),
    "polymer": (0.04, 0.50),
    "alloy": (0.82, 0.30),
    "satin": (0.67, 0.46),
    "rotor": (0.15, 0.39),
    "glass": (0.0, 0.12),
    "light": (0, 0.8),
    "halo": (0, 1),
    "legend": (0.28, 0.44),
    "filter": (0.34, 0.58),
    "laminate": (0.34, 0.44),
}


def rgb(hexcode):
    return (
        np.array(list(bytes.fromhex(hexcode)), float) / 255
        if isinstance(hexcode, str)
        else np.array(hexcode)
    )


def add(name, points, faces, normals, color, uv=None):
    n = len(points)
    colors = rgb(color)
    if colors.ndim == 1:
        colors = np.broadcast_to(colors, (n, len(colors)))
    batches[name].append(
        (
            np.array(points),
            np.asarray(faces, dtype=np.int32),
            np.broadcast_to(normals, (n, 3)),
            colors,
            uv,
        )
    )


def unit(v):
    return v / np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def grid(w, h, wrap=False):
    a = np.arange(w * (h - 1))
    if not wrap:
        a = a[a % w != w - 1]
    b = np.where(a % w == w - 1, a + 1 - w, a + 1)
    return np.vstack(
        [np.column_stack((a, b, b + w)), np.column_stack((a, b + w, a + w))]
    )


def panel(center, size, color, mat="enamel", basis=SIDE, step=1000, tile=None):
    w, h = size
    nx, ny = np.maximum(1, np.ceil(np.array(size) / step).astype(int)) + 1
    uv = np.stack(
        np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)), axis=-1
    ).reshape(-1, 2)
    p = (uv - 0.5) * [w, h] @ basis[:, :2].T + center
    uv[:, 1] = 1 - uv[:, 1]
    add(
        mat,
        p,
        grid(nx, ny),
        basis[:, 2],
        color,
        uv * tile if tile is not None else None,
    )


# Cached bevel geometry. Separate broad faces keep the milled highlights off the flats.
import itertools
from functools import cache


@cache
def cube(size, b):
    p = []
    normals = []
    faces = []

    def face(points):
        start = len(p)
        normal = unit(np.cross(points[1] - points[0], points[2] - points[0]))
        if normal @ points[0] < 0:
            points.reverse()
            normal = -normal
        p.extend(points)
        normals.extend([normal] * len(points))
        faces.extend(
            [[start, start + j, start + j + 1] for j in range(1, len(points) - 1)]
        )

    axes = np.eye(3)
    r = np.array(size) / 2 - b
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i in range(3):
        x, y, z = np.roll(axes, -i, axis=0)
        for s in [-1, 1]:
            w, h = 2 * (y @ r), 2 * (z @ r)
            if min(size) > 1 and w >= 36 and h >= 36 and max(w, h) > 90:
                # Interior samples for soft shadows on the broad faces of panels.
                step = 16 if max(w, h) > 300 else 9
                nx, ny = int(w / step) + 2, int(h / step) + 2
                u, v = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny))
                faces.extend(len(p) + grid(nx, ny)[:, ::s])
                p.extend(
                    (s * x + y * u.reshape(-1, 1) + z * v.reshape(-1, 1)) * r
                    + x * s * b
                )
                normals.extend([s * x] * (nx * ny))
            else:
                face([(x * s + y * a + z * d) * r + x * s * b for a, d in corners])
        if b:
            for a, d in corners:
                edge = (y * a + z * d) * r
                face(
                    [
                        edge + x * r * s + t * b
                        for s, t in [(-1, a * y), (-1, d * z), (1, d * z), (1, a * y)]
                    ]
                )
    if b:
        for a, d in corners:
            for s in [-1, 1]:
                c = np.array([a, d, s])
                face([c * (r + axis * b) for axis in axes])
    return np.array(p), faces, np.array(normals)


def box(c, size, color, mat="enamel", b=0, basis=SIDE):
    assert min(size) > 2 * b, (size, b)
    p, f, n = cube(tuple(size), b)
    add(mat, p @ basis.T + c, f, n @ basis.T, color)


def circle(r, n=32):
    a = np.arange(n) * 2 * pi / n
    return np.stack((r * np.cos(a), r * np.sin(a)), axis=-1)


def plate(c, shape, t, color, mat="enamel", basis=SIDE, holes=()):
    # Polygon with open holes, both faces and inside walls.
    rings = []
    for loop, sign in [(shape, 1)] + [(h, -1) for h in holes]:
        q = np.asarray(loop, dtype=float)
        if (
            np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1))
            * sign
            < 0
        ):
            q = q[::-1]
        rings.append(q)
    ends = np.cumsum([len(r) for r in rings], dtype=np.uint32)
    v = np.concatenate(rings)
    tris = mapbox_earcut.triangulate_float64(v, ends).reshape(-1, 3)
    center = v @ basis[:, :2].T + c
    if t == 0:  # One-sided printed markings need no edges or backing.
        add(mat, center, tris, basis[:, 2], color)
        return
    offset = basis[:, 2] * t * 0.5
    for side in [1, -1]:
        add(mat, center + side * offset, tris[:, ::side], basis[:, 2] * side, color)
    endsNext = np.arange(len(v)) + 1
    endsNext[ends - 1] = np.r_[0, ends[:-1]]
    nxt = center[endsNext]
    wall = unit(np.cross(nxt - center, basis[:, 2]))
    p = np.stack(
        [center - offset, nxt - offset, nxt + offset, center + offset], axis=1
    ).reshape(-1, 3)
    f = (
        4 * np.arange(len(v))[:, None, None] + np.array([[0, 1, 2], [0, 2, 3]])
    ).reshape(-1, 3)
    add(mat, p, f, np.repeat(wall, 4, axis=0), color)


def rect(w, h, b=0):
    x, y = w / 2, h / 2
    if b == 0:
        return np.array([[-x, -y], [x, -y], [x, y], [-x, y]])
    return np.array(
        [
            [-x + b, -y],
            [x - b, -y],
            [x, -y + b],
            [x, y - b],
            [x - b, y],
            [-x + b, y],
            [-x, y - b],
            [-x, -y + b],
        ]
    )


def lathe(c, profile, color, mat="alloy", basis=SIDE, n=24):
    # Profile goes from the back cap outwards and around to the front cap.
    disc = circle(1, n) @ basis[:, :2].T
    verts = []
    norms = []
    colors = []
    faces = []
    for i, ((r0, z0), (r1, z1)) in enumerate(itertools.pairwise(profile)):
        normal = unit(disc * (z1 - z0) - basis[:, 2] * (r1 - r0))
        for j, (r, z) in enumerate(((r0, z0), (r1, z1))):
            verts.append(c + disc * r + basis[:, 2] * z)
            norms.append(normal)
            col = color(disc, i + j) if callable(color) else rgb(color)
            colors.append(np.broadcast_to(col, (n, np.shape(col)[-1])))
        f = grid(n, 2, True).reshape(2, -1, 3)
        faces.append(
            (f[0] if r1 == 0 else f[1] if r0 == 0 else f.reshape(-1, 3)) + 2 * n * i
        )
    add(mat, np.vstack(verts), np.vstack(faces), np.vstack(norms), np.vstack(colors))


def cylinder(c, r, t, color, mat="alloy", basis=SIDE, n=16, b=0):
    profile = (
        [(0, -t / 2), (r, -t / 2), (r, t / 2), (0, t / 2)]
        if not b
        else [
            (0, -t / 2),
            (r - b, -t / 2),
            (r, -t / 2 + b),
            (r, t / 2 - b),
            (r - b, t / 2),
            (0, t / 2),
        ]
    )
    lathe(c, profile, color, mat, basis, n)


def tube(points, r, color, mat="polymer", n=7):
    from scipy.interpolate import PchipInterpolator

    pts = np.array(points, dtype=float)
    if len(pts) > 2:
        length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        pts = PchipInterpolator(length, pts)(np.linspace(0, length[-1], 3 * len(pts)))
    tangents = unit(np.gradient(pts, axis=0))
    # Parallel transport avoids a twist at bends.
    axis = np.eye(3)[np.argmin(np.abs(tangents[0]))]
    normals = []
    ring = circle(1, n)
    for t in tangents:
        v = unit(np.cross(t, axis))
        axis = np.cross(v, t)
        normals.append(ring @ np.array([axis, v]))
    add(
        mat,
        (pts[:, None] + np.array(normals) * r).reshape(-1, 3),
        grid(n, len(pts), True),
        np.vstack(normals),
        color,
    )

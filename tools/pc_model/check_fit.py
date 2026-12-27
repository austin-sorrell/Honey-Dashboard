"""Export independent mm-space components and use Blender's mesh BVHs to check their fit."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def export_parts(path):
    import numpy as np

    import assembly
    import chassis
    import cooling
    import geometry

    output = {}

    def capture(name, build):
        geometry.batches.clear()
        build()
        verts = []
        faces = []
        for mat, parts in geometry.batches.items():
            if mat in ("halo", "legend"):
                continue
            for v, f, *_ in parts:
                faces.extend((f + len(verts)).tolist())
                verts.extend(v.tolist())
        output[name] = [verts, faces]

    capture("case", chassis.build_case)
    capture("mainboard", assembly.motherboard)
    capture("memory", assembly.memory)
    capture("tower", assembly.cooler)
    capture("card", assembly.graphics)
    for i, c in enumerate([*cooling.case_fans, cooling.cooler_fan]):
        capture("frame" + str(i), lambda c=c, i=i: cooling.frame(c, 0, i == 4))
    # Check a whole swept volume for the rotor, excluding its central bearing.
    for i, c in enumerate([*cooling.case_fans, cooling.cooler_fan, *cooling.gpu_fans]):
        gpu = i >= 5
        capture(
            "sweep" + str(i),
            lambda c=c, gpu=gpu: geometry.lathe(
                np.array(c),
                [(20, -7), (51, -7), (51, 6.5), (20, 6.5), (20, -7)]
                if not gpu
                else [(16, -4.6), (47, -4.6), (47, 4), (16, 4), (16, -4.6)],
                "ffffff",
                basis=geometry.BOTTOM if gpu else geometry.FRONT,
                n=64,
            ),
        )
    path.write_text(json.dumps(output))


def verify(path):
    from itertools import combinations

    from mathutils.bvhtree import BVHTree

    data = json.loads(path.read_text())
    trees = {
        name: BVHTree.FromPolygons(v, f, all_triangles=True)
        for name, (v, f) in data.items()
    }
    errors = []
    for a, b in combinations(trees, 2):
        pairs = trees[a].overlap(trees[b])
        if not pairs:
            continue
        verts, faces = data[a]
        pts = [verts[i] for k, _ in pairs for i in faces[k]]
        low = [round(min(v), 1) for v in zip(*pts)]
        high = [round(max(v), 1) for v in zip(*pts)]
        print(a, b, len(pairs), low, high)
        errors.append((a, b))
    assert not errors, errors
    print("No component intersections. Checked", len(trees), "parts and swept volumes.")


if __name__ == "__main__":
    if "--" in sys.argv:
        verify(Path(sys.argv[-1]))
    else:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "parts.json"
            export_parts(path)
            subprocess.run(
                [
                    "blender",
                    "-b",
                    "--factory-startup",
                    "--python-exit-code",
                    "1",
                    "-P",
                    __file__,
                    "--",
                    str(path),
                ],
                check=True,
            )

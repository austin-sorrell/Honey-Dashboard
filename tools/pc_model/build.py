"""Generate the production GLB. Only the finished GLB ships with the dashboard."""

import argparse
import io
import json
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene

import assembly
import chassis
import cooling
from details import maps
from geometry import batches, finishes, pivots, unit

center = np.array([226.5, 233, 115])
scale = 0.00623
output = Path(__file__).resolve().parents[2] / "frontend/public/models/pc.glb"


def group(name):
    parts = batches[name]
    offset = 0
    triangles = []
    for v, faces, _, _, _ in parts:
        triangles.append(faces + offset)
        offset += len(v)
    return (
        np.vstack([p[0] for p in parts]),
        np.vstack(triangles),
        np.vstack([p[2] for p in parts]),
        np.vstack([p[3] for p in parts]),
        np.vstack([p[4] for p in parts]) if parts[0][4] is not None else None,
    )


def assemble():
    chassis.build_case()
    assembly.motherboard()
    assembly.cooler()
    assembly.memory()
    assembly.graphics()
    cooling.build_fans()
    return {name: group(name) for name in batches}


def bake(meshes, samples):
    """Offline cosine-weighted ambient occlusion and the diffuse spill of the five LED rings."""
    blockers = ["alloy", "satin", "enamel", "polymer"]
    scene = EmbreeScene()
    static = np.vstack([meshes[name][0][meshes[name][1]] for name in blockers])
    TriangleMesh(scene, static.astype("f"))
    rng = np.random.default_rng(512)
    for name, (p, f, n, col, uv) in meshes.items():
        if name not in [*blockers, "laminate", "filter"]:
            continue
        local = np.ones((len(p), 1)) * 0.76
        if samples:
            # Same hemisphere sequence at each vertex, so long edges don't get noisy.
            origin = np.ascontiguousarray(p + n * 0.14, dtype="f")
            dist = np.zeros(len(p))
            for i in range(samples):
                v = unit(rng.normal(size=3))
                dirs = np.ascontiguousarray(unit(n + v), dtype="f")
                d = scene.run(origin, dirs, query="DISTANCE")
                dist += 1 / (1 + (np.clip(d, 0, 1e5) / 25) ** 1.25)
            local = np.clip(1.05 - dist[:, None] * (0.96 / samples), 0.14, 1)
        light = np.broadcast_to(local, (len(p), 3)).copy()
        for center in [*cooling.case_fans, cooling.cooler_fan]:
            dv = p - center
            radius = np.maximum(np.linalg.norm(dv[:, 1:], axis=-1), 0.01)
            dv[:, 1:] *= (1 - 52 / radius)[:, None]
            # Clamp close to the diffuser so there is no singular highlight at the LED.
            d2 = np.sum(dv**2, axis=1)
            facing = np.maximum(0, -np.sum(n * unit(dv), axis=1))
            strength = (0.3 + facing * 1.2) / (1 + d2 / 560) ** 1.45
            light += strength[:, None] * [0.52, 1.54, 2.8]
        # Low, broad reflections from the pair of memory light guides.
        d = np.column_stack(
            (p[:, 0] - 214, p[:, 1] - np.clip(p[:, 1], 278, 396), p[:, 2] - 105)
        )
        light += [0.32, 0.48, 1.04] / (1 + (d * d).sum(1)[:, None] / 520) ** 1.55
        if name == "alloy":
            shield = (abs(p[:, 0] - 8.5) < 0.01) & (n[:, 0] < -0.99)
            light[shield] = 0.79
            local[shield] = 0.85
        if name == "enamel":
            # Avoid interpolating near-field shadows across the entire punched
            # back panel between cutouts on this single plane.
            rear = (abs(p[:, 0] - 7) < 0.01) & (n[:, 0] < -0.99)
            # Long triangles between the sockets used to spread local contact
            # shadows across the roof. Only shade the recessed walls there.
            roof = (abs(p[:, 1] - 464.5) < 0.01) & (n[:, 1] > 0.99)
            light[roof] = 0.96
            local[roof] = 0.98
            face = (abs(p[:, 0] - 446.525) < 0.01) & (n[:, 0] > 0.99)
            light[face] = 0.92
            local[face] = 0.95
            light[rear] = 0.87
            local[rear] = 0.92
        # Blocked studio reflections should also fall off in narrow recesses.
        # Store their visibility in otherwise-unused alpha of opaque materials.
        exposure = np.clip(0.11 + local * 1.05, 0.14, 1)
        # Through-window soft shadow of the graphics card and its power loom.
        deck = (np.abs(p[:, 1] - 114) < 0.32) & (n[:, 1] > 0.99)
        if deck.any() and samples:
            origins = np.ascontiguousarray(p[deck] + [0, 0.36, 0], dtype="f")
            shade = np.zeros(len(origins))
            for i in range(samples):
                aim = unit(np.array([0.12, 1, 0.94]) + rng.normal(0, 0.24, 3))
                rays = np.ascontiguousarray(
                    np.broadcast_to(aim, origins.shape), dtype="f"
                )
                shade += scene.run(origins, rays, query="DISTANCE") < 305
            exposure[deck, 0] *= 1 - 0.73 * shade / samples
        col[:, :3] *= light**0.34
        meshes[name] = (p, f, n, np.column_stack([col, exposure]), uv)
    return meshes


def build_glb(meshes):
    model = {
        "asset": {"version": "2.0", "generator": "Dashboard PC"},
        "scene": 0,
        "scenes": [{"nodes": []}],
        "nodes": [],
        "materials": [],
        "meshes": [],
        "images": [],
        "textures": [],
        "accessors": [],
        "bufferViews": [],
    }
    data = bytearray()

    def view(raw):
        data.extend(bytes(-len(data) % 4))
        model["bufferViews"].append(
            {"buffer": 0, "byteOffset": len(data), "byteLength": len(raw)}
        )
        data.extend(raw)
        return len(model["bufferViews"]) - 1

    def attribute(t, a, position=False):
        unsigned = t == "SCALAR"
        values = a.astype("<u4" if unsigned else "<f")
        attr = {
            "bufferView": view(values.tobytes()),
            "componentType": 5125 if unsigned else 5126,
            "count": len(a),
            "type": t,
        }
        if position:
            attr.update(
                min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist()
            )
        model["accessors"].append(attr)
        return len(model["accessors"]) - 1

    textures = maps()
    # One repeating roughness map for powder coat and machined metal.
    from PIL import Image

    rng = np.random.default_rng(4)
    grain = rng.normal(211, 18, (128, 128)) + rng.normal(0, 19, (128, 1))
    roughness = Image.fromarray(
        np.stack(
            [
                np.full_like(grain, 255),
                np.clip(grain, 125, 255),
                np.full_like(grain, 255),
            ],
            -1,
        ).astype(np.uint8)
    )
    machined = {"enamel", "alloy", "satin"}
    textures["grain"] = roughness
    factors = {"enamel": 0.29, "polymer": 0.23, "rotor": 0.89}
    indices = {}
    for img in textures.values():
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        model["images"].append(
            {"bufferView": view(buf.getvalue()), "mimeType": "image/png"}
        )
        model["textures"].append({"source": len(model["images"]) - 1})
    for name, (metal, rough) in finishes.items():
        pbr = {
            "metallicFactor": metal,
            "roughnessFactor": rough,
            "baseColorFactor": [factors.get(name, 1)] * 3 + [1],
        }
        mat = {"name": name, "pbrMetallicRoughness": pbr}
        if name in textures:
            pbr["baseColorTexture"] = {"index": list(textures).index(name)}
        if name in machined:
            pbr["metallicRoughnessTexture"] = {"index": list(textures).index("grain")}
        if name == "legend":
            mat.update(alphaMode="MASK", alphaCutoff=0.45)
        if name in ["glass", "rotor", "halo"]:
            mat["alphaMode"] = "BLEND"
            if name == "glass":
                pbr["baseColorFactor"] = [0.02, 0.04, 0.055, 0.10]
        if name == "rotor":
            mat["doubleSided"] = True
        if name in ["light", "halo"]:
            mat["extensions"] = {"KHR_materials_unlit": {}}
            model["extensionsUsed"] = ["KHR_materials_unlit"]
        indices[name] = len(model["materials"])
        model["materials"].append(mat)
    for name, (p, f, n, c, uv) in meshes.items():
        key = "rotor" if name in pivots else name
        origin = pivots.get(name, center)
        color = c.copy()
        color[:, :3] = np.clip(
            ((color[:, :3] + 0.055) / 1.055) ** 2.4 / factors.get(key, 1), 0, 1
        )
        attrs = {
            "POSITION": attribute("VEC3", (p - origin) * scale, True),
            "NORMAL": attribute("VEC3", unit(n)),
            "COLOR_0": attribute("VEC" + str(color.shape[1]), color),
        }
        if key in machined:
            a = np.argmax(abs(n), axis=1)
            uv = np.column_stack(
                [np.where(a == 0, p[:, 2], p[:, 0]), np.where(a == 1, p[:, 2], p[:, 1])]
            ) / [109, 73]
        if uv is not None:
            attrs["TEXCOORD_0"] = attribute("VEC2", uv)
        primitive = {
            "attributes": attrs,
            "indices": attribute("SCALAR", f.flatten()),
            "material": indices[key],
        }
        i = len(model["meshes"])
        model["meshes"].append({"name": name, "primitives": [primitive]})
        model["nodes"].append(
            {
                "mesh": i,
                "name": name,
                "translation": ((origin - center) * scale).tolist(),
            }
        )
        model["scenes"][0]["nodes"].append(i)
    model["buffers"] = [{"byteLength": len(data)}]
    header = json.dumps(model, separators=(",", ":")).encode("utf8")
    header += b" " * (-len(header) % 4)
    data.extend(bytes(-len(data) % 4))
    return (
        struct.pack(
            "<4sIII4s", b"glTF", 2, 28 + len(header) + len(data), len(header), b"JSON"
        )
        + header
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=80)
    parser.add_argument("--packer", default="gltfpack")
    args = parser.parse_args()
    meshes = assemble()
    triangle_count = sum(len(m[1]) for m in meshes.values())
    assert triangle_count < 96000 and len(meshes) <= 17
    assert len(pivots) == 7
    for xyz, triangles, normals, colors, _ in meshes.values():
        assert np.isfinite(xyz).all() and np.isfinite(colors).all()
        assert np.allclose(np.linalg.norm(normals, axis=1), 1)
        assert triangles.min() >= 0 and triangles.max() < len(xyz)
    print("Triangles:", triangle_count, "meshes:", len(meshes), flush=True)
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d) / "assembly.glb"
        raw.write_bytes(build_glb(bake(meshes, args.samples)))
        target = Path(d) / "pc.glb"
        subprocess.run(
            [
                args.packer,
                "-i",
                raw,
                "-o",
                target,
                "-cc",
                "-kn",
                "-km",
                "-vp",
                "16",
                "-vt",
                "14",
                "-vn",
                "10",
            ],
            check=True,
        )
        print("Packed bytes:", target.stat().st_size)
        assert target.stat().st_size < 1_300_000
        output.write_bytes(target.read_bytes())

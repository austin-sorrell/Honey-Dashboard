# Rebuilding the Hardware model

The dashboard ships the prebuilt [GLB](../../frontend/public/models/pc.glb). The following tools are for model development only. The [reference sheet](../../frontend/public/models/CREDITS.md) lists the dimensions and product photos.

From this directory on Linux, use Python 3.12, DejaVu Sans Bold, Blender 4.3 or later and Node 18 or later. The font is used to rasterize the silkscreen markings. The clearance test runs Blender headlessly.

```sh
python -m venv /tmp/dashboard-model
. /tmp/dashboard-model/bin/activate
python -m pip install -r requirements.txt
npm install --prefix /tmp/dashboard-model gltfpack@1.3.0
python check_fit.py
python build.py --packer /tmp/dashboard-model/node_modules/.bin/gltfpack
```

- The axes run from rear to front, floor to roof and cable side to window. Geometry uses millimetres. The exporter and the callout anchors in `PcScene.tsx` share a centre of (226.5, 233, 115) and a scale of 0.00623.
- The Blender check compares the major assemblies and annular rotor envelopes. It ignores the transparent glow and printed labels. This checks the visual model, and cannot certify compatibility of real components.
- The exporter batches stationary surfaces by material. It bakes ambient occlusion, contact shadows and LED spill before compression. For quick iteration, pass `--samples 8`. Use the default sample count for publication.
- Preserve the rotor names and shaft origins when repacking. The viewer animates those seven nodes and applies the studio reflections. Change the cache key in `pcAsset.ts` when replacing the asset.

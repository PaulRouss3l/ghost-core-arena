"""Step 6c - Render the cel-shaded scene. Existing frames are never overwritten.

  blender --background output/step6/hegemony/6b_scene/scene_toon.blend --python-exit-code 1 \
    --python scripts/step6c_toon_render.py -- --camera front|back [--start N --end N] [--outdir DIR]
"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--faction", default="hegemony")
p.add_argument("--camera", choices=("front", "back"), default="front")
p.add_argument("--outdir")
p.add_argument("--samples", type=int, default=16)
p.add_argument("--start", type=int)
p.add_argument("--end", type=int)
p.add_argument("--step", type=int, default=1)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
r = sc.render
sc.camera = bpy.data.objects[f"Cam_{a.camera}"]
sc.eevee.taa_render_samples = a.samples
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.use_overwrite, r.use_placeholder = False, False
folder = os.path.abspath(a.outdir or f"output/step6/{a.faction}/6c_{a.camera}/frames")
os.makedirs(folder, exist_ok=True)
r.filepath = f"{folder}/frame_####"
sc.frame_start, sc.frame_end, sc.frame_step = a.start or sc.frame_start, a.end or sc.frame_end, a.step
bpy.ops.render.render(animation=True)

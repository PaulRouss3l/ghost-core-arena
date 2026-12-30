"""Step 7c - Render the cel-shaded shot. Existing frames are never overwritten.

  blender --background output/step7/7b_scene/eradicator_toon.blend --python-exit-code 1 \
    --python scripts/step7c_toon_render.py -- [--samples 16] [--start N --end N] [--outdir DIR]
"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--outdir", default="output/step7/7c_preview/frames")
p.add_argument("--samples", type=int, default=16)
p.add_argument("--scale", type=int, default=100, help="percent of 1920x1080")
p.add_argument("--start", type=int)
p.add_argument("--end", type=int)
p.add_argument("--step", type=int, default=1)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
r = sc.render
sc.eevee.taa_render_samples = a.samples
r.resolution_percentage = a.scale
r.image_settings.file_format = "PNG"
r.use_overwrite, r.use_placeholder = False, False
folder = os.path.abspath(a.outdir)
os.makedirs(folder, exist_ok=True)
r.filepath = f"{folder}/frame_####"
sc.frame_start, sc.frame_end, sc.frame_step = a.start or sc.frame_start, a.end or sc.frame_end, a.step
bpy.ops.render.render(animation=True)

"""Step 5b - Render the shot. Existing frames are never overwritten, so it can be resumed.

  blender --background output/step5/5a_scene/eradicator_shot.blend --python-exit-code 1 \
    --python scripts/step5b_render.py -- --quality low|high [--start N --end N]
"""
import argparse
import os
import sys

import bpy

Q = {"low": ((640, 360), 24, "output/step5/5b_preview/frames"),
     "high": ((1920, 1080), 128, "output/step5/frames")}
p = argparse.ArgumentParser()
p.add_argument("--quality", choices=Q, default="low")
p.add_argument("--outdir")
p.add_argument("--start", type=int)
p.add_argument("--end", type=int)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
res, samples, folder = Q[a.quality]
folder = os.path.abspath(a.outdir or folder)
os.makedirs(folder, exist_ok=True)
r = sc.render
r.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "OPTIX"
pr.get_devices()
for d in pr.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.cycles.samples = samples
sc.cycles.use_denoising = True
sc.cycles.use_animated_seed = True
r.use_persistent_data = True
r.resolution_x, r.resolution_y, r.resolution_percentage = *res, 100
sc.view_settings.view_transform = "AgX"
r.image_settings.file_format = "PNG"
r.use_overwrite, r.use_placeholder = False, False
r.filepath = f"{folder}/frame_####"
sc.frame_start, sc.frame_end = a.start or sc.frame_start, a.end or sc.frame_end
bpy.ops.render.render(animation=True)

"""Step 3b - Render the shot. Existing frames are never overwritten: use another OUTDIR after a change.

  blender --background SHOT.blend --python-exit-code 1 --python scripts/step3b_render.py -- --outdir DIR [--scale 50] [--part 0/3] [--frames 1 40 80]

--part i/n: one frame out of n, to share the work between n processes (3 at most on 8 GB).
"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--outdir", required=True)
p.add_argument("--scale", type=int, default=100)
p.add_argument("--part", default="0/1")
p.add_argument("--frames", type=int, nargs="+")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
sc.render.resolution_percentage = a.scale
sc.eevee.shadow_pool_size = "1024"                      # 512 is too small for the bridge of the Eradicator in 1080p: missing shadows
i, n = map(int, a.part.split("/"))
for f in (a.frames or range(sc.frame_start, sc.frame_end + 1))[i::n]:
    path = os.path.abspath(f"{a.outdir}/frame_{f:04d}.png")
    if os.path.exists(path):
        continue
    sc.frame_set(f)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

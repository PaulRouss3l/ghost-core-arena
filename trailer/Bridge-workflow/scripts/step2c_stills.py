"""Step 2c - Still of each camera. blender -b output/step2/2b_bridge/bridge.blend --python scripts/step2c_stills.py -- --outdir DIR [--views wide ...] [--scale 50]"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--outdir", default="output/step2/2c_stills")
p.add_argument("--views", nargs="+", default=["wide", "captain", "weapons", "front", "plan"])
p.add_argument("--scale", type=int, default=50)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
sc.render.resolution_percentage = a.scale
for v in a.views:
    sc.camera = bpy.data.objects[f"Cam_{v}"]
    bpy.data.collections["ceiling"].hide_render = v == "plan"
    sc.render.filepath = os.path.abspath(f"{a.outdir}/{v}.png")
    bpy.ops.render.render(write_still=True)
    print("QA", sc.render.filepath)

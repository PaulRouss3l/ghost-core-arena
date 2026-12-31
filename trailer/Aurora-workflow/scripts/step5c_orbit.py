"""Step 5c - Preview: 120 frames around the cel ship. The .blend is not modified.

  blender --background output/step5/5b_toon/aurora_toon.blend --python-exit-code 1 --python scripts/step5c_orbit.py -- OUTDIR FIRST STEP

FIRST, STEP: to share the frames between processes (0 3, 1 3, 2 3).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

outdir, first, step = sys.argv[-3], int(sys.argv[-2]), int(sys.argv[-1])
sc = bpy.context.scene
cam = bpy.data.objects.new("orbit", bpy.data.cameras.new("orbit"))
cam.data.lens = 45
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
for f in range(1 + first, 121, step):
    sc.frame_set(f)
    q = math.radians(200 + 360 * (f - 1) / 120)
    cam.location = (2.55 * math.sin(q), 2.55 * math.cos(q) - .1, .95)
    cam.rotation_euler = (Vector((0, -.12, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.abspath(f"{outdir}/frame_{f:04d}.png")
    bpy.ops.render.render(write_still=True)

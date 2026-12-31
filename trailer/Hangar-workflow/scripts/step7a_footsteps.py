"""Step 7a - Find the frames where the feet of the character land, for the sound mix.

  blender --background output/step6/hegemony/6b_scene/scene_toon.blend \
    --python-exit-code 1 --python scripts/step7a_footsteps.py -- --faction hegemony

The .blend is only read. Output: output/step7/{faction}/steps.json
A foot lands when it is down and has just stopped moving forward.
"""
import argparse
import json
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view

p = argparse.ArgumentParser()
p.add_argument("--faction", default="hegemony")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
body = next(o for o in bpy.data.objects if o.type == "MESH" and any(g.name == "mixamorig:LeftFoot" for g in o.vertex_groups))
names, feet = {g.index: g.name for g in body.vertex_groups}, {"left": [], "right": []}
for v in body.data.vertices:
    if v.groups:
        n = names[max(v.groups, key=lambda g: g.weight).group]
        if "Foot" in n or "Toe" in n:
            feet["left" if "Left" in n else "right"].append(v.index)

track = {k: [] for k in feet}
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f)
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    for k, ids in feet.items():
        pts = [ev.matrix_world @ me.vertices[i].co for i in ids]
        track[k].append((min(q.z for q in pts), sum((q for q in pts[1:]), pts[0]) / len(pts)))
    ev.to_mesh_clear()

steps = []
for k, t in track.items():
    moving = False
    for i in range(1, len(t)):
        v = (t[i][1] - t[i - 1][1]).length * sc.render.fps          # metres per second
        if v > 2:
            moving = True
        elif moving and v < 1.1 and t[i][0] < 0:
            moving = False
            f = sc.frame_start + i
            sc.frame_set(f)
            s = {"frame": f, "foot": k}
            for cam in ("front", "back"):
                c = bpy.data.objects[f"Cam_{cam}"]
                s[cam] = {"dist": round((t[i][1] - c.matrix_world.translation).length, 3), "x": round(world_to_camera_view(sc, c, t[i][1]).x * 2 - 1, 3)}
            steps.append(s)
steps.sort(key=lambda s: s["frame"])
out = f"output/step7/{a.faction}/steps.json"
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump({"fps": sc.render.fps, "frames": sc.frame_end - sc.frame_start + 1, "steps": steps}, open(out, "w"), indent=1)
for s in steps:
    print("QA", s)

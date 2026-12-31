"""Step 9a - Export what the sound mix needs from the final scene: distances and left / right positions.

  blender --background output/step8/8g_toon_scene/eradicator_armed_toon.blend \
    --python-exit-code 1 --python scripts/step9a_sound_cues.py

The .blend is only read. Output: output/step9/cues.json
"""
import json
import os

import bpy
from bpy_extras.object_utils import world_to_camera_view

OUT = "output/step9/cues.json"
sc, D = bpy.context.scene, bpy.data
fire = json.load(open("scripts/aim.json"))["fire"]
kind = {o.name[:6]: o.name[7:].split("_")[0] for o in D.objects if o.name.startswith("WS ") and o.name.endswith("_muzzle")}
hull = D.objects["eradicator"]
stern = min((hull.matrix_world @ v.co for v in hull.data.vertices), key=lambda c: c.y).copy()
stern.x = stern.z = 0


def seen(p):
    """distance, screen x (-1 left .. 1 right, not limited)"""
    c = world_to_camera_view(sc, sc.camera, p)
    return round((p - sc.camera.matrix_world.translation).length, 4), round(c.x * 2 - 1, 4), round(c.z, 4)


out = {"fps": sc.render.fps, "last": sc.frame_end, "engine": [], "shots": []}
for f in range(1, sc.frame_end + 1):
    sc.frame_set(f)
    out["engine"].append(seen(stern))
for slot, f, flight, *side in fire["shots"]:
    sc.frame_set(f)
    dist, x, _ = seen(D.objects[f"{slot} {kind[slot]}_muzzle"].matrix_world.translation)
    out["shots"].append({"slot": slot, "weapon": kind[slot], "frame": f, "dist": dist, "x": x,
                         "pass": f + flight if side else None, "side": side[0][0] if side else 0})
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, "w"), indent=1)
for s in out["shots"]:
    print("QA", s)
print("QA engine", [out["engine"][i] for i in (0, 60, 120, 180, 211)])

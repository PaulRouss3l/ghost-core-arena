"""Step 8e - Mount the weapons on the ship of the final shot.

  blender --background output/step5/5a_scene/eradicator_shot.blend \
    --python-exit-code 1 --python scripts/step8e_mount.py

The input .blend is only read. One empty per slot (`WS 005`...), parented to the hull:
rotate it around Z to aim the turret.
"""
import argparse
import json
import math
import os
import statistics
import sys

import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--spec", default="scripts/weapons.json")
p.add_argument("--ship", default="reference/eradicator.ship")
p.add_argument("--weapons", default="output/step8/8d_mesh/weapons.blend")
p.add_argument("--output", default="output/step8/8e_scene/eradicator_armed.blend")
p.add_argument("--hull", default="eradicator", help="name of the hull object")
p.add_argument("--hardpoint", type=float, default=8.5, help="height of the torpedo racks, sprite px (tube crest = 9.5)")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
PX = 1 / 160
ship = json.load(open(a.ship))
spec = json.load(open(a.spec))
hull = bpy.data.objects[a.hull]
with bpy.data.libraries.load(os.path.abspath(a.weapons)) as (src, dst):
    dst.collections = [c for c in src.collections if c.startswith("weapon_")]
kinds = {c.name[len("weapon_"):]: list(c.objects) for c in dst.collections}
col = bpy.data.collections.new("weapons")
bpy.context.scene.collection.children.link(col)
cx, cy = ship["center"]
for s in ship["weaponSlots"]:
    if s["id"] not in spec["slots"]:
        continue
    kind, angle, *shift = spec["slots"][s["id"]]
    # .ship: x forward, y left, from the centre of mass; sprite centre = Blender origin
    fwd, left = s["locations"]
    x, y = (cx - left - ship["width"] / 2) * PX, (cy + fwd - ship["height"] / 2) * PX
    if s["mount"] == "HARDPOINT":
        z = a.hardpoint * PX
    else:
        hits = [hull.ray_cast(Vector((x + dx * PX, y + dy * PX, 1)), Vector((0, 0, -1))) for dx in (-2, 0, 2) for dy in (-2, 0, 2)]
        z = statistics.median(h[1].z for h in hits if h[0])
    if shift:
        x, y, z = (v + d * PX for v, d in zip((x, y, z), shift[0]))
    e = bpy.data.objects.new(s["id"], None)
    e.empty_display_size = 0.03
    e.parent, e.location, e.rotation_euler.z = hull, (x, y, z), math.radians(angle)
    col.objects.link(e)
    for o in kinds[kind]:
        n = bpy.data.objects.new(f"{s['id']} {o.name}", o.data)      # the mesh is shared
        n.parent = e
        col.objects.link(n)
    print(f"QA {s['id']} {kind:12s} {s['mount']:9s} x={x / PX + ship['width'] / 2:.1f} y={ship['height'] / 2 - y / PX:.1f} z={z / PX:.1f} px angle={angle}")
for c in dst.collections:
    for o in list(c.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(c)
bpy.ops.file.pack_all()
out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

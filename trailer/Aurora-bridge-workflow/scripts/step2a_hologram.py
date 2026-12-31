"""Step 2a - Light copy of the Eradicator for the hologram of the bridge.

  blender --background --python-exit-code 1 --python scripts/step2a_hologram.py

Output: output/step2/2a_hologram/eradicator.blend, object `hologram`, bow = +Y, 1 m long.
"""
import argparse
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--ship", default="../Eradicator-workflow/output/step8/8g_toon_scene/eradicator_armed_toon.blend")
p.add_argument("--output", default="output/step2/2a_hologram/eradicator.blend")
p.add_argument("--faces", type=int, default=45000)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.abspath(a.ship)) as (src, dst):
    dst.objects = ["eradicator"]
o = dst.objects[0]
o.parent = None
o.animation_data_clear()
o.modifiers.clear()
o.matrix_world.identity()
bpy.context.scene.collection.objects.link(o)
m = o.modifiers.new("light", "DECIMATE")
m.ratio = a.faces / (2 * len(o.data.polygons))           # the hull is made of quads
me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
me.materials.clear()
co = [v.co for v in me.vertices]
lo, hi = min(c.y for c in co), max(c.y for c in co)
for v in me.vertices:
    v.co = (v.co.x / (hi - lo), (v.co.y - (lo + hi) / 2) / (hi - lo), v.co.z / (hi - lo))
h = bpy.data.objects.new("hologram", me)
for q in list(bpy.data.objects):
    if q != h:
        bpy.data.objects.remove(q)
bpy.context.scene.collection.objects.link(h)
bpy.data.orphans_purge(do_recursive=True)
os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.output), compress=True)
print("QA hologram", len(me.polygons), "faces", [round(v, 3) for v in h.dimensions])

"""Step 3b - One still of the ship. blender -b output/step3/3a_engines/aurora_engines.blend --python-exit-code 1 --python scripts/step3b_stills.py -- VIEW [OUTDIR]

VIEW: one or more names of VIEWS, separated by commas. At most three processes at the same time (8 GB of GPU memory). The .blend is not modified.
"""
import os
import sys

import bpy
from mathutils import Vector as V

VIEWS = {"lance": ((-.45, .95, .32), (-.06, .60, .01), 70), "lance_side": ((-.75, .62, .10), (-.06, .60, .01), 70),
         "jet_r": ((.85, -.45, .16), (.335, -.045, .01), 95), "jet_top": ((-.33, -.12, .9), (-.33, -.03, 0), 85),
         "jet": ((-.80, -.40, .16), (-.315, -.015, .01), 95), "module": ((-.18, .80, .42), (-.02, .22, .09), 95),
         "edge": ((1.35, -1.05, -.22), (.20, -.22, .02), 60),
         "bow_low": ((-.75, 1.75, .28), (0, .55, 0), 60), "bow_side": ((-1.7, .75, .12), (0, .55, .02), 60),
         "pd": ((-.12, -1.35, .42), (.098, -.76, .10), 105), "pd_top": ((-.60, -.18, .48), (-.21, -.35, .07), 85),
         "front34": ((-.95, 1.75, .85), (0, .32, 0), 55), "guns": ((.05, 1.0, 1.35), (0, .42, 0), 50), "side34": ((1.5, 1.0, .8), (.05, .15, 0), 50),
         "above": ((0, -.05, 4.2), (0, -.049, 0), 50), "top": ((0, -.8, 1.9), (0, -.78, 0), 62), "back": ((0, -2.2, .25), (0, -.7, 0), 70),
         "close": ((-.8, -1.7, .75), (0, -.6, 0), 60), "flank": ((-.75, -.75, .5), (-.30, .0, 0), 50), "bow": ((0, -.35, 2.6), (0, -.349, 0), 50), "ship": ((-1.35, -2.0, 1.15), (.05, -.28, 0), 56)}
view, outdir = (sys.argv[sys.argv.index("--") + 1:] + ["output/step3/3b_stills"])[:2]
sc = bpy.context.scene


def add(name, data, rotation, location=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    o.location, o.rotation_euler = location, rotation.to_euler()
    sc.collection.objects.link(o)
    return o


toon = sc.compositing_node_group is not None             # cel scene (step 5b): it has its own light and render settings
for d, e in () if toon else (((-.5, -1, 1), 3), ((1, -.3, .5), 1.5)):
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = e
    add("sun", sun, V(d).to_track_quat("Z", "Y"))
cam = bpy.data.cameras.new("still")
sc.camera = add("still", cam, V((0, 0, 1)).to_track_quat("Z", "Y"))
if not toon:
    sc.render.engine, sc.cycles.samples = "CYCLES", 48
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "CUDA"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type != "CPU"
sc.cycles.device = "GPU"
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = (1920, 1080, 100) if toon else (1200, 700, 100)
for name in view.split(","):
    loc, to, cam.lens = VIEWS[name]
    sc.camera.location, sc.camera.rotation_euler = loc, (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    r.filepath = os.path.abspath(f"{outdir}/{name}.png")
    bpy.ops.render.render(write_still=True)
    print("QA", r.filepath)

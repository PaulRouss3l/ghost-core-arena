"""Step 2f - Turntable of the ship, to judge the model. The .blend is only read, existing frames are kept.

  blender --background output/step2_hd/2d_mesh/aurora_round.blend --python scripts/step2f_turntable.py -- [--frames 96]
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--outdir", default="output/step2_hd/2f_turntable/frames")
p.add_argument("--frames", type=int, default=96)
p.add_argument("--samples", type=int, default=24)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "OPTIX"
pr.get_devices()
for d in pr.devices:
    d.use = d.type == "OPTIX"
r = sc.render
r.engine, r.use_persistent_data, r.fps = "CYCLES", True, 24
sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "GPU", a.samples, True
r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
sc.view_settings.view_transform = "AgX"
w = sc.world = bpy.data.worlds.new("qa")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.05, .06, .09, 1)


def sun(pos, power, colour, parent=None):
    l = bpy.data.lights.new("sun", "SUN")
    l.energy, l.color, l.angle = power, colour, .03
    o = bpy.data.objects.new("sun", l)
    o.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    o.parent = parent
    sc.collection.objects.link(o)


rig = bpy.data.objects.new("rig", None)                       # camera and lights turn around the ship
sc.collection.objects.link(rig)
sun((-1.5, -2, 1.8), 4.5, (1, .95, .88), rig)
sun((2, 1.5, .8), 3, (.5, .7, 1), rig)
sun((0, -1, -1.6), 1.2, (.6, .7, 1), rig)
c = bpy.data.cameras.new("cam")
c.lens = 50
cam = bpy.data.objects.new("cam", c)
cam.parent = rig
sc.collection.objects.link(cam)
sc.camera = cam
sc.frame_start, sc.frame_end = 1, a.frames
for f in range(1, a.frames + 1):
    q = 2 * math.pi * (f - 1) / a.frames
    rig.rotation_euler.z = q + math.radians(130)
    rig.keyframe_insert("rotation_euler", frame=f)
    cam.location = (0, -2.75, .95 + .55 * math.sin(q))
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
r.use_overwrite, r.image_settings.color_mode = False, "RGB"
r.filepath = os.path.abspath(a.outdir) + "/frame_####"
bpy.ops.render.render(animation=True)

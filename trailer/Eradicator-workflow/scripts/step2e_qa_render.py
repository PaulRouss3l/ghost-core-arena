"""Step 2e - QA renders of the relief mesh (does not modify the .blend).

  blender --background output/step2/2d_mesh/eradicator_relief.blend \
    --python scripts/step2e_qa_render.py -- --outdir output/step2/2e_qa [--clay] [--force]
"""
import argparse
import os
import sys

import bpy
from mathutils import Vector

VIEWS = {  # camera position, target, lens
    "front_34": ((1.15, 1.45, 0.95), (0, 0.02, 0), 50),
    "rear_34": ((-1.1, -1.5, 0.8), (0, -0.02, 0), 50),
    "flyby": ((1.25, 0.25, 0.38), (0, 0.05, 0), 35),
    "edge": ((1.15, -0.15, 0.10), (0.35, -0.05, 0.01), 60),
    "rear_wide": ((-1.7, -2.1, 0.9), (0, -0.35, 0), 45),
    "engines": ((-0.75, -1.25, 0.32), (-0.26, -0.62, 0), 55),
    "shot_bow": ((1.75, 0.95, 0.55), (0, 0.45, 0), 35),
    "shot_mid": ((1.85, 0.0, 0.58), (0, 0.0, 0), 35),
    "shot_stern": ((1.75, -1.05, 0.55), (0, -0.55, 0), 35),
    "wide": ((3.6, 2.6, 1.3), (-0.3, -0.2, 0), 32),
    "deck": ((0.62, 0.72, 0.42), (0.02, 0.06, 0.04), 50),
    "side_wide": ((2.6, -0.4, 0.55), (0, -0.3, 0), 40),
    "top": ((0, 0, 4.6), (0, 0, 0), 70),
    "below": ((1.2, 1.2, -0.7), (0, 0, 0), 50),
}
p = argparse.ArgumentParser()
p.add_argument("--outdir", default="output/step2/2e_qa")
p.add_argument("--views", nargs="+", default=[v for v in VIEWS if v not in ("rear_wide", "engines", "side_wide", "deck", "wide") and not v.startswith("shot")])
p.add_argument("--clay", action="store_true", help="grey material, shows the relief alone")
p.add_argument("--belly-light", action="store_true", help="extra light from below")
p.add_argument("--keep-scene", action="store_true", help="use the world and lights of the file (step 4+)")
p.add_argument("--space", action="store_true", help="near-black background, as in the final shot")
p.add_argument("--frame", type=int, default=1)
p.add_argument("--samples", type=int, default=64)
p.add_argument("--res", type=int, nargs=2, default=(1280, 720))
p.add_argument("--force", action="store_true", help="allow overwriting existing renders")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
os.makedirs(a.outdir, exist_ok=True)

sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "OPTIX"
pr.get_devices()
for d in pr.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = a.res
sc.view_settings.view_transform = "AgX"

if not a.keep_scene:
    w = sc.world = bpy.data.worlds.new("qa")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.10, 0.12, 0.17, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.08 if a.space else 1.0
sc.frame_set(a.frame)


def aim(ob, to):
    ob.rotation_euler = (Vector(to) - ob.location).to_track_quat("-Z", "Y").to_euler()


LIGHTS = [("key", (-2, 1.5, 1.6), 4.5, (1, .93, .85)), ("rim", (1.5, -2, .7), 2.0, (.6, .75, 1))]
if a.belly_light:
    LIGHTS.append(("belly", (-0.5, 2, -1.6), 4.0, (1, .93, .85)))
for name, pos, power, col in ([] if a.keep_scene else LIGHTS):
    l = bpy.data.lights.new(name, "SUN")
    l.energy, l.color, l.angle = power, col, 0.03
    o = bpy.data.objects.new(name, l)
    o.location = pos
    sc.collection.objects.link(o)
    aim(o, (0, 0, 0))
cam = bpy.data.objects.new("qa_cam", bpy.data.cameras.new("qa_cam"))
cam.data.clip_start = 0.01
sc.collection.objects.link(cam)
sc.camera = cam
if a.clay:
    m = bpy.data.materials.new("clay")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.5, .5, .5, 1)
    bpy.context.view_layer.material_override = m
for v in a.views:
    path = os.path.abspath(f"{a.outdir}/{v}{'_clay' if a.clay else ''}.png")
    if os.path.exists(path) and not a.force:
        print("SKIP existing", path)
        continue
    cam.location, tgt, cam.data.lens = VIEWS[v]
    if v == "top":
        cam.rotation_euler = (0, 0, 0)
    else:
        aim(cam, tgt)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

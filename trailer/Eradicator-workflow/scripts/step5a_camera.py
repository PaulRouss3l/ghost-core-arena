"""Step 5a - Lateral traveling camera, bow to stern, and slow ship roll.

  blender --background output/step4/4b_scene/eradicator_space.blend \
    --python-exit-code 1 --python scripts/step5a_camera.py

Only three keys on `shot_cam` and `shot_target`: easy to adjust in the GUI. The outer keys
sit outside the shot, so the camera is already moving on the first frame.
"""
import argparse
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--output", default="output/step5/5a_scene/eradicator_shot.blend")
p.add_argument("--lens", type=float, default=35)
p.add_argument("--elevation", type=float, default=31, help="camera height angle in degrees, same distance to the ship (0 = as in KEYS, about 17)")
p.add_argument("--sky-tilt", type=float, default=14, help="degrees, keeps the nebula behind the ship when looking down")
p.add_argument("--shutter", type=float, default=0.25, help="motion blur, fraction of a frame")
p.add_argument("--roll", type=float, default=1.5, help="total ship roll in degrees, 0 = none")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
end = sc.frame_end
hull = bpy.data.objects["eradicator"]
KEYS = [  # frame, camera, target
    (1 - end // 6, (1.65, 1.80, 0.56), (0.0, 0.80, 0.00)),
    (end // 2, (1.32, 0.00, 0.42), (0.0, 0.00, 0.00)),
    (end + end // 6, (1.50, -1.85, 0.48), (0.0, -0.82, 0.00)),
]
cam = bpy.data.objects.new("shot_cam", bpy.data.cameras.new("shot_cam"))
tgt = bpy.data.objects.new("shot_target", None)
tgt.empty_display_size = 0.05
for o in (cam, tgt):
    sc.collection.objects.link(o)
cam.data.lens, cam.data.clip_start = a.lens, 0.01
k = cam.constraints.new("TRACK_TO")
k.target, k.track_axis, k.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
for f, c, t in KEYS:
    if a.elevation:  # turn around the ship axis: distance is unchanged
        d, e = math.hypot(c[0], c[2]), math.radians(a.elevation)
        c = (d * math.cos(e), c[1], d * math.sin(e))
    cam.location, tgt.location = c, t
    cam.keyframe_insert("location", frame=f)
    tgt.keyframe_insert("location", frame=f)
if a.roll:
    for f, s in ((1 - end // 6, -0.5), (end + end // 6, 0.5)):
        hull.rotation_euler.y = math.radians(a.roll * s)
        hull.keyframe_insert("rotation_euler", index=1, frame=f)
sc.camera = cam
next(n for n in sc.world.node_tree.nodes if n.type == "MAPPING").inputs["Rotation"].default_value[1] = math.radians(a.sky_tilt)
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = a.shutter

lens_pts = [hull.matrix_world @ Vector(c) for c in hull.bound_box]
for f in (1, end // 4, end // 2, 3 * end // 4, end):
    sc.frame_set(f)
    pos = cam.matrix_world.translation
    down = math.degrees(math.asin(-(cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))).z))
    xs = [world_to_camera_view(sc, cam, q).x for q in lens_pts]
    near = min((o.matrix_world.translation - pos).length for o in bpy.data.collections["debris"].objects)
    print(f"QA frame {f}: cam={tuple(round(v, 2) for v in pos)} down={down:.1f} deg "
          f"ship spans x {min(xs):.2f}..{max(xs):.2f} nearest debris={near:.2f}")
sc.frame_set(1)
out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

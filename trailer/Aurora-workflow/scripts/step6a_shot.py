"""Step 6a - Shot: the Aurora cruises (blue exhaust), then the Plasma Jets start (green) and it leaps away. 120 frames, 24 fps.

  blender --background output/step5/5b_toon/aurora_toon.blend --python-exit-code 1 --python scripts/step6a_shot.py

The input is not modified. Frames of the action: `CUT` (exhaust dies), `JETS` (green ignition), `LEAP`. The ship flies to +Y.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Bridge-workflow/scripts"))
from acting import camera, curves, interpolation, key_colour, save  # noqa: E402
from cel import glow  # noqa: E402

D, V, rnd, sc = bpy.data, Vector, random.Random(6), bpy.context.scene
CUT, JETS, LEAP, END = 66, 73, 80, 120
BLUE, GREEN = ((.012, .10, .80), (.10, .45, 1), (.75, .92, 1)), ((.010, .40, .13), (.05, .92, .34), (.72, 1, .82))
ship = D.objects["aurora"]

# exhaust: short and blue, almost out, then long and green. The flank jets only fire with the Plasma Jets
for k in range(3):
    key_colour(f"flame_{k}", [(1, BLUE[k]), (JETS - 1, BLUE[k]), (JETS, GREEN[k])], "CONSTANT")
key_colour("engine_core", [(1, BLUE[2]), (JETS - 1, BLUE[2]), (JETS, GREEN[2])], "CONSTANT")
for o in [o for o in D.collections["flames"].objects if o.type == "MESH"]:
    full, flank = o.scale.y, int(o.name.split("_")[1]) >= 13
    keys = [(1, .02), (JETS - 1, .02)] if flank else [(1, .52), (CUT, .52), (CUT + 4, .12), (JETS - 1, .10)]
    for f, v in keys + [(JETS + 2, 1.45), (LEAP, 1.0), (LEAP + 6, 1.9), (END, 1.7)]:
        o.scale.y = full * v
        o.keyframe_insert("scale", index=1, frame=f)
    interpolation(o, "LINEAR")

# ship: floats, leans back on ignition, leaps
for f, y in ((1, 0), (JETS, 0), (LEAP, -.07), (LEAP + 6, .28), (LEAP + 14, 1.7), (LEAP + 26, 6.5), (END, 20)):
    ship.location.y = y
    ship.keyframe_insert("location", index=1, frame=f)
for f, roll, pitch in ((1, -3, 0), (46, 3, 0), (JETS, 0, 0), (LEAP, -2, 1.6), (LEAP + 8, -14, 0), (END, -20, 0)):
    ship.rotation_euler = (math.radians(pitch), math.radians(roll), 0)
    ship.keyframe_insert("rotation_euler", frame=f)
for c in curves(ship):
    for k in c.keyframe_points:
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"

fx = D.collections.new("fx")
sc.collection.children.link(fx)


def streaks(name, count, length, width, colour, keys, tube):
    """light dust around the ship. keys: (frame, distance flown)"""
    v, f = [], []
    for _ in range(count):
        q, r, y = rnd.uniform(0, math.tau), rnd.uniform(*tube), rnd.uniform(-8, 70)
        c, L, w = V((r * math.cos(q), y, r * math.sin(q))), length * rnd.uniform(.5, 1.5), width * rnd.uniform(.6, 1.4)
        n = len(v)
        v += [c + V(d) for d in ((0, -L / 2, 0), (w, 0, 0), (0, 0, w), (-w, 0, 0), (0, 0, -w), (0, L / 2, 0))]
        f += [(n, n + 1 + i, n + 1 + (i + 1) % 4) for i in range(4)] + [(n + 5, n + 1 + (i + 1) % 4, n + 1 + i) for i in range(4)]
    me = D.meshes.new(name)
    me.from_pydata(v, [], f)
    m = glow(name, colour, 1)
    for k in [k for k in m.node_tree.nodes if k.type == "OUTPUT_AOV" and k.aov_name != "ink_off"]:
        m.node_tree.nodes.remove(k)                      # no depth, no normal: else black ink dots around the far ones
    me.materials.append(m)
    o = D.objects.new(name, me)
    o.visible_shadow = False
    fx.objects.link(o)
    for t, d in keys:
        o.location.y = -d
        o.keyframe_insert("location", index=1, frame=t)
    interpolation(o, "LINEAR")
    return o


def visible(o, first, last):
    for f, hide in ((1, True), (first, False), (last + 1, True)):
        o.hide_render = o.hide_viewport = hide
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)


streaks("dust", 700, .05, .0022, (.42, .55, .85), [(1, 0), (LEAP, 5.0), (END, 14)], (.75, 7))
visible(streaks("speed_lines", 420, 1.6, .0040, (.45, .85, .78), [(1, 0), (LEAP, 0), (END, 52)], (1.0, 6)), LEAP + 2, END)

# light of the exhaust on the stern: the sun comes from the bow
l = D.lights.new("exhaust_light", "POINT")
l.shadow_soft_size, l.use_shadow = .3, False
o = D.objects.new(l.name, l)
o.location, o.parent = (0, -1.75, .75), ship
fx.objects.link(o)
for f, e in ((1, 9), (CUT, 9), (CUT + 4, 2), (JETS - 1, 2), (JETS + 2, 34), (LEAP, 20), (LEAP + 6, 34), (END, 34)):
    l.energy = e
    l.keyframe_insert("energy", frame=f)
interpolation(l, "LINEAR")

# along the flank, from the bow to the engines; stays behind when the ship leaves
cam = camera("Cam_shot", [(1, (1.25, 1.50, .46), (0, .42, 0), 34), (34, (1.50, .15, .55), (0, .02, 0), 30), (CUT, (.80, -1.95, .50), (0, -.42, .0), 34),
                          (LEAP, (.62, -2.15, .46), (0, -.40, .02), 33), (LEAP + 18, (.50, -1.90, .42), (0, 1.6, .06), 29), (END, (.44, -1.55, .38), (0, 2.6, .12), 32)])
cam.data.clip_start, cam.data.clip_end = .01, 500
for axis in (0, 2):                                      # shake: strong on the leap, then fades
    m = next(c for c in curves(cam) if c.data_path == "location" and c.array_index == axis).modifiers.new("NOISE")
    m.strength, m.scale, m.phase = .055, 2.2, 7 * axis
    m.use_restricted_range, m.frame_start, m.frame_end, m.blend_in, m.blend_out = True, JETS, END, 7, 40
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
save("output/step6/6a_shot/aurora_shot.blend", END)

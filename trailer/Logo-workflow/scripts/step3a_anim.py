"""Step 3a - The logo appears: the core lights up in the dark, the plates of the helmet close around it, then the title. 138 frames, 24 fps.

  blender --background output/step2/2b_logo/logo.blend --python-exit-code 1 --python scripts/step3a_anim.py

The input is not modified. Frames of the action: `CORE`, `PLATES` (they start to come), `LOCK` (helmet closed), `TITLE`, `ARENA`.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Euler, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Bridge-workflow/scripts"))
from acting import curves, interpolation, key_light, save  # noqa: E402

D, V, rnd, sc = bpy.data, Vector, random.Random(3), bpy.context.scene
CORE, PLATES, LOCK, TITLE, ARENA, END = 8, 22, 50, 60, 68, 138


def hidden_until(o, frame):
    for f, hide in ((1, True), (frame, False)):
        o.hide_render = o.hide_viewport = hide
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)


def ease(o, path):
    for c in curves(o):
        if path in c.data_path:
            for k in c.keyframe_points:
                k.interpolation, k.easing = "QUART", "EASE_OUT"


# core: two false starts, then steady; a flash when the helmet closes
beat = [(1, 0), (CORE - 1, 0), (CORE, .8), (CORE + 2, .1), (CORE + 5, .1), (CORE + 6, 1), (CORE + 8, .35), (CORE + 13, 1), (LOCK - 1, 1), (LOCK, 2.4), (LOCK + 9, 1), (END, 1)]
power = D.materials["core"].node_tree
halo = D.materials["halo"].node_tree
for f, v in beat:
    for s in (power.nodes["power"].outputs[0], halo.nodes["power"].inputs["Strength"]):
        s.default_value = v if s.node.type == "VALUE" else v * v
        s.keyframe_insert("default_value", frame=f)
for t in (power, halo):
    interpolation(t, "LINEAR")
key_light("core_light", [(f, (11 if f < LOCK else 6) * v, (.25, 1, .85)) for f, v in beat])
hidden_until(D.objects["core_gem"], CORE)
gem = D.objects["core_gem"]
for f, q in ((CORE, -250), (LOCK, 0)):
    gem.rotation_euler.y = math.radians(q)
    gem.keyframe_insert("rotation_euler", index=1, frame=f)
ease(gem, "rotation")
ring = D.objects["core_ring"]
hidden_until(ring, CORE + 6)
for f, q, s in ((CORE + 6, 300, .55), (LOCK, 0, 1)):
    ring.rotation_euler.z, ring.scale = math.radians(q), (s, s, s)
    ring.keyframe_insert("rotation_euler", index=2, frame=f)
    ring.keyframe_insert("scale", frame=f)
ease(ring, "rotation")
ease(ring, "scale")

# plates: from outside the picture, seen first in the light of the core only; both sides together
start = {"ear": 0, "bar": 3, "side": 5, "cheek": 7, "jaw": 9, "temple": 11, "brow": 13, "crown": 15}
for name, late in start.items():
    turn = V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.7, .7))) * 1.5
    for side, s in (("R", 1), ("L", -1)):
        o = D.objects[f"{name}_{side}"]
        home, f0 = o.location.copy(), PLATES + late
        away = (home - V((0, .53, 0)))
        away.z = 0
        away = away.normalized() * 3.6 + V((0, 0, 1.6))
        if abs(away.x) < .9:
            away.x = s * .9
        for f, k in ((f0, 1), (f0 + 12, .035), (LOCK - 1, .028), (LOCK, 0)):       # they wait just before contact, then close
            o.location = home + away * k
            o.rotation_euler = Euler((turn.x * k, turn.y * k * s, turn.z * k * s))
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
        for c in curves(o):
            for k in c.keyframe_points:
                k.interpolation, k.easing = "CUBIC", "EASE_OUT"
        hidden_until(o, f0)

# lights: almost nothing before the helmet closes; the key light then crosses it once more
for name, dark, full, colour in (("key", 6, 185, (1, .985, .95)), ("rim", 14, 62, (.55, .88, 1)), ("front", 0, 105, (.92, .96, 1))):
    key_light(name, [(1, 0, colour), (PLATES, 0, colour), (PLATES + 14, dark, colour), (LOCK - 1, dark, colour), (LOCK, full * 2.6, colour), (LOCK + 8, full, colour), (END, full, colour)])
key = D.objects["key"]
home = key.matrix_world.copy()
for f, dx in ((LOCK, 0), (78, 0), (92, -3.4), (108, 0)):
    key.location = home.translation + V((dx, 0, .25 * abs(dx)))
    key.rotation_euler = (V((0, .3, 0)) - key.location).to_track_quat("-Z", "Y").to_euler(home.to_euler().order)
    key.keyframe_insert("location", frame=f)
    key.keyframe_insert("rotation_euler", frame=f)

# title
o = D.objects["title"]
hidden_until(o, TITLE)
for f, z in ((TITLE, 1.5), (TITLE + 7, 0)):               # from the camera to its place
    o.location.z = z
    o.keyframe_insert("location", index=2, frame=f)
ease(o, "location")
hidden_until(D.objects["arena"], ARENA + 4)
for side in "LR":
    o = D.objects[f"line_{side}"]
    hidden_until(o, ARENA)
    for f, s in ((ARENA, .01), (ARENA + 12, 1)):
        o.scale.x = s
        o.keyframe_insert("scale", index=0, frame=f)
    ease(o, "scale")

# camera: slow push, a shock when the helmet closes and when the title lands
cam = sc.camera
base = cam.location.copy()
for f, z in ((1, 12.9), (END, 11.85)):
    cam.location.z = z
    cam.keyframe_insert("location", index=2, frame=f)
interpolation(cam, "LINEAR")
for at, size in ((LOCK, .030), (TITLE + 4, .018)):
    for i in range(9):
        k = size * (1 - i / 8) ** 2
        cam.location.x, cam.location.y = base.x + k * (-1) ** i, base.y + k * .8 * (-1) ** (i // 2)
        cam.keyframe_insert("location", index=0, frame=at + i)
        cam.keyframe_insert("location", index=1, frame=at + i)
save("output/step3/3a_anim/logo_anim.blend", END)

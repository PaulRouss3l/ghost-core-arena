"""Step 3a - Shot: the captain has the Eradicator locked, the bridge goes to red alert. 132 frames, 24 fps.

  blender --background output/step2/2b_bridge/aurora_bridge.blend --python-exit-code 1 --python scripts/step3a_shot.py

The input is not modified. Frames of the action: `LEAN`, `POINT`, `LOCK`, `ALERT`.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Bridge-workflow/scripts"))
from acting import Actor, camera, interpolation, key_colour, key_light, reticle, save, second_picture  # noqa: E402

D, V, rnd = bpy.data, Vector, random.Random(5)
LEAN, POINT, LOCK, ALERT, END = 40, 62, 76, 80, 132
RED, SCREENS = (1, .10, .13), "output/step2/2a_screens"

# captain: leans back, sits up, points at the enemy
c = Actor("captain", 0)
up = dict(Spine=(0, .02, 1), Spine1=(0, .05, 1), Spine2=(0, .08, 1), Neck=(0, .14, 1), Head=(0, .10, 1))
c.key(1)
c.key(20, Head=(-.05, .04, 1))
c.key(LEAN)
c.key(LEAN + 14, **up)
c.key(POINT - 6, **up, RightArm=(.42, .30, -.90), RightForeArm=(.25, .75, .62))
c.key(POINT + 4, **up, RightArm=(.34, .92, .20), RightForeArm=(.0, 1, .40), RightHand=(-.05, 1, .28))
c.key(POINT + 8, **up, RightArm=(.34, .92, .14), RightForeArm=(.0, 1, .33), RightHand=(-.05, 1, .24))
c.key(END - 14, **up, RightArm=(.34, .92, .12), RightForeArm=(.0, 1, .31), RightHand=(-.05, 1, .23))
c.key(END, **up, RightArm=(.36, .90, .06), RightForeArm=(.02, 1, .24), RightHand=(-.05, 1, .16))

# crew: hands on the panels, faster once the alert is on
for name, deg in (("shields", -76), ("engines", -27), ("helm", 27), ("weapons", 76)):
    w = Actor(name, -deg)
    f, last = 1, None
    while f <= END + 12:
        pose = {}
        for side, s in (("Left", -1), ("Right", 1)):
            pose[side + "Arm"] = (s * rnd.uniform(.16, .34), .52, -.85)
            pose[side + "ForeArm"] = (s * rnd.uniform(-.22, .16), 1, rnd.uniform(.12, .24))
            pose[side + "Hand"] = (s * rnd.uniform(-.1, .1), 1, rnd.uniform(-.25, 0))
        x = rnd.uniform(-.14, .14)
        pose["Spine2"], pose["Neck"], pose["Head"] = (x * .3, .07, 1), (x * .5, .10, 1), (x, rnd.uniform(.06, .16), 1)
        w.key(f, **pose)
        if rnd.random() < .6:                            # holds the pose for a while
            f += rnd.randint(4, 9)
            w.key(f, **pose)
        f += rnd.randint(6, 11) if f > ALERT else rnd.randint(9, 16)

# the enemy turns above the table and stops when it is locked
h = D.objects["hologram"]
tilt = Matrix.Rotation(math.radians(58), 3, "X")
h.rotation_mode = "QUATERNION"
prev = None
for f in range(1, LOCK + 3):
    t = f / (LOCK + 2)
    q = (tilt @ Matrix.Rotation(math.radians(68 - 125 * (1 - t) ** 1.6), 3, "Z")).to_quaternion()
    if prev and q.dot(prev) < 0:
        q.negate()
    prev = q.copy()
    h.rotation_quaternion = q
    h.keyframe_insert("rotation_quaternion", frame=f)
interpolation(h, "LINEAR")

EYE = V((1.16, -3.42, 2.10))
reticle(h.location + (EYE - h.location).normalized() * .75 + V((.10, 0, 0)), EYE, .90, LOCK, (1, .80, .80), D.collections["holograms"])
blink = [(1, 0), (LOCK, 1), (LOCK + 5, 0), (LOCK + 8, 1), (LOCK + 13, 0), (LOCK + 16, 1)]
for i in (0, 1):
    for kind in ("touch", "air"):
        second_picture(f"{kind}_weapons_{i}", f"{SCREENS}/weapons_lock_{i}.png", blink)

# red alert: two flashes, then a slow pulse
cold, line = (.80 * 1.35, .94 * 1.35, 1.35), (.16 * 1.25, .72 * 1.25, 1.25)
hot, low = tuple(1.35 * v for v in (1, .16, .16)), tuple(.75 * v for v in (1, .10, .12))
pulse = [(1, 0), (ALERT, 0), (ALERT + 2, 1), (ALERT + 9, .35), (ALERT + 16, 1), (ALERT + 27, .35), (ALERT + 36, 1), (END, .45)]
mixed = lambda a, b, k: tuple(x * (1 - k) + y * k for x, y in zip(a, b))
key_colour("lamp", [(f, cold if f <= ALERT else mixed(low, hot, k)) for f, k in pulse])
key_colour("line", [(f, line if f <= ALERT else mixed(low, hot, k)) for f, k in pulse])
key_light("ring", [(f, 210, (.80, .91, 1)) if f <= ALERT else (f, 80 + 170 * k, (1, .13, .13)) for f, k in pulse])
for s in (-1, 1):
    key_light(f"wall_{s}", [(f, 16, (.30, .75, 1)) if f <= ALERT else (f, 10 + 14 * k, RED) for f, k in pulse])
key_light("window", [(1, 85, (.50, .45, 1)), (ALERT, 85, (.50, .45, 1)), (ALERT + 3, 16, (.62, .35, .9))])
key_light("captain_key", [(1, 70, (.85, .94, 1)), (ALERT, 70, (.85, .94, 1)), (ALERT + 3, 60, (1, .55, .50))])

camera("Cam_shot", [(1, (1.85, -4.55, 2.55), (.10, 1.2, 1.30), 19), (96, EYE, (.40, 1.0, 1.50), 21.5), (END, EYE + V((-.05, .16, -.03)), (.38, 1.0, 1.52), 22)])
save("output/step3/3a_shot/aurora_bridge_shot.blend", END)

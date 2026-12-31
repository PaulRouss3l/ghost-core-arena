"""Step 3a - Shot: red alert on the bridge of the Eradicator, the captain gives the order to fire. 126 frames, 24 fps.

  blender --background output/step2/2b_bridge/bridge.blend --python-exit-code 1 --python scripts/step3a_shot.py

The input is not modified. Frames of the action: `ALERT`, `SIT`, `RAISE`, `FIRE`.
"""
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acting import Actor, camera, key_colour, key_light, save  # noqa: E402

D, V, rnd = bpy.data, Vector, random.Random(8)
ALERT, SIT, RAISE, FIRE, END = 20, 36, 72, 96, 126

# captain: sits up at the alarm, raises the fist, throws the arm forward
c = Actor("captain", 0)
up = dict(Spine=(0, .04, 1), Spine1=(0, .08, 1), Spine2=(0, .10, 1), Neck=(0, .12, 1), Head=(0, .06, 1))
fwd = dict(Spine=(-.02, .14, 1), Spine1=(-.03, .22, 1), Spine2=(-.05, .24, 1), Neck=(0, .16, 1), Head=(-.03, .10, 1))
fist = dict(RightArm=(.78, .38, .22), RightForeArm=(.10, .22, 1), RightHand=(.02, .15, 1))
fist.update(RightHandIndex1=(0, .9, .5), RightHandIndex2=(0, .5, -.9), RightHandIndex3=(0, -.8, -.5))
flat = lambda z: {f"RightHand{n}": (-.10, 1, z) for n in ("Index1", "Index2", "Index3")}    # the whole hand follows the index
c.key(1)
c.key(ALERT + 2)
c.key(ALERT + 7, Head=(.16, .06, 1))
c.key(SIT, Head=(-.14, .08, 1))
c.key(SIT + 10, **up)
c.key(RAISE - 6, **up)
c.key(RAISE + 4, **up, **fist)
c.key(FIRE - 5, **{**up, "Spine2": (.03, .02, 1)}, **{**fist, "RightArm": (.80, .22, .36), "RightForeArm": (.12, .02, 1), "RightHand": (.02, -.05, 1)})
c.key(FIRE, **fwd, RightArm=(.20, 1, .02), RightForeArm=(-.10, 1, .10), RightHand=(-.10, 1, .06), **flat(.04))
c.key(FIRE + 3, **fwd, RightArm=(.22, 1, -.10), RightForeArm=(-.08, 1, .0), RightHand=(-.10, 1, .02), **flat(.0))
c.key(FIRE + 7, **fwd, RightArm=(.20, 1, -.04), RightForeArm=(-.10, 1, .06), RightHand=(-.10, 1, .08), **flat(.05))
c.key(END, **fwd, RightArm=(.20, 1, -.05), RightForeArm=(-.10, 1, .05), RightHand=(-.10, 1, .08), **flat(.05))

# crew: calm, startled by the alarm, then hands all over the keys
for name, deg in (("shields", 48), ("engines", 10), ("helm", -10), ("weapons", -48)):
    w = Actor(name, deg)
    f, start = 1, ALERT + rnd.randint(3, 8)
    while f <= END + 10:
        busy = f >= start
        pose, r = {}, (1.0 if busy else .35)
        for side, s in (("Left", -1), ("Right", 1)):
            pose[side + "Arm"] = (s * (.22 + r * rnd.uniform(-.06, .16)), .52 + r * rnd.uniform(0, .25), -.85)
            pose[side + "ForeArm"] = (s * r * rnd.uniform(-.24, .22), 1, .10 + r * rnd.uniform(-.02, .16))
            pose[side + "Hand"] = (s * r * rnd.uniform(-.1, .1), 1, rnd.uniform(-.25, 0))
        x = r * rnd.uniform(-.30, .30)
        lean = .16 if busy else .06
        pose.update(Spine=(0, lean, 1), Spine1=(x * .2, lean, 1), Spine2=(x * .35, lean, 1), Neck=(x * .5, .12, 1), Head=(x, rnd.uniform(.04, .20), 1))
        w.key(f, **pose)
        nxt = f + (rnd.randint(5, 9) if busy else rnd.randint(9, 14))
        f = start if f < start < nxt else nxt

# alarm: every light turns red and flashes, a last flash on the order
pulse = [(1, None), (ALERT, None), (ALERT + 2, 1), (ALERT + 11, .2), (ALERT + 14, 1), (ALERT + 25, .2), (ALERT + 28, 1), (ALERT + 41, .2), (ALERT + 44, 1), (ALERT + 57, .2),
         (FIRE - 6, .15), (FIRE, .15), (FIRE + 2, 1.3), (END, .5)]
key_colour("strip", [(f, (1, .36, .07) if k is None else (.35 + 1.1 * k, .02 + .05 * k, .02 + .04 * k)) for f, k in pulse])
for s in (-1, 1):
    for y in (-5.2, -2.65, -.05, 2.55, 4.9):
        key_light(f"strip_{s}_{y}", [(f, 34, (1, .56, .24)) if k is None else (f, 10 + 62 * k, (1, .10, .07)) for f, k in pulse])
key_light("window", [(1, 150, (.50, .42, 1)), (ALERT, 150, (.50, .42, 1)), (ALERT + 3, 60, (.50, .32, 1))])
key_light("captain_key", [(1, 85, (1, .80, .58)), (ALERT, 85, (1, .80, .58)), (ALERT + 3, 95, (1, .70, .50)), (RAISE - 12, 95, (1, .70, .50)), (RAISE, 210, (1, .78, .60))])
key_light("captain_rim", [(1, 45, (.45, .60, 1)), (RAISE - 12, 45, (.45, .60, 1)), (RAISE, 160, (.45, .62, 1))])

# from the window, over the crew and the table, to the captain
camera("Cam_shot", [(1, (-.45, 5.05, 2.60), (0, -1.0, .95), 19), (42, (-.50, 4.45, 2.45), (0, -1.4, .98), 19.5),
                    (FIRE - 14, (-1.75, -1.85, 1.68), (-.02, -3.9, 1.50), 23), (FIRE, (-1.70, -2.05, 1.64), (-.10, -3.8, 1.54), 25), (END, (-1.60, -2.22, 1.60), (-.14, -3.75, 1.56), 27)])
save("output/step3/3a_shot/bridge_shot.blend", END)

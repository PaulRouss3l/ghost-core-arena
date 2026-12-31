"""Step 2a - Draw the screens of the stations (flat images, no AI). Output: output/step2/2a_screens/*.png

  $PY scripts/step2a_screens.py --game ~/Downloads/starsector
"""
import argparse
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument("--game", required=True)
p.add_argument("--outdir", default="output/step2/2a_screens")
p.add_argument("--side", choices=("eradicator", "aurora"), default="eradicator", help="whose bridge")
a = p.parse_args()
os.makedirs(a.outdir, exist_ok=True)
G = os.path.expanduser(a.game) + "/graphics/ships/"
W, H = 768, 512
font = lambda s: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", s)
rng = np.random.default_rng(4)
SHIP = {"eradicator": G + "eradicator/eradicator_base.png", "aurora": G + "aurora/aurora.png"}
COL = {"shields": (70, 215, 225), "weapons": (255, 84, 50), "engines": (255, 160, 45), "helm": (150, 225, 90), "tactical": (255, 176, 60)}

OWN, ENEMY = a.side, "aurora" if a.side == "eradicator" else "eradicator"
GUNS = [("MAULER", 1.0), ("HVD", .8), ("RAILGUN", .65), ("REAPER", 1.0), ("RANGE", .42)]
ALERT, HOT, TABLE = (255, 84, 50), (255, 70, 40), (46, 24, 6)
if a.side == "aurora":
    COL = {"shields": (70, 215, 235), "weapons": (255, 92, 128), "engines": (70, 240, 150), "helm": (140, 160, 255), "tactical": (90, 190, 255)}
    GUNS = [("PHASE LANCE", 1.0), ("ION PULSER", .8), ("IR PULSE", .65), ("SABOT", 1.0), ("RANGE", .42)]
    ALERT, HOT, TABLE = (255, 92, 128), (255, 255, 255), (6, 20, 40)


def ship(name, colour, h, turn=0):
    im = Image.open(SHIP[name]).convert("RGBA")
    al = np.asarray(im)[..., 3] > 128
    g = np.asarray(im.convert("L")).astype(float) / 255
    e = al & ~(np.roll(al, 1, 0) & np.roll(al, -1, 0) & np.roll(al, 1, 1) & np.roll(al, -1, 1))
    k = np.where(e, 1.0, np.round((.18 + .5 * g) * 5) / 5) * al
    out = np.zeros((*al.shape, 4), np.uint8)
    out[..., :3], out[..., 3] = colour, k * 255
    out = Image.fromarray(out).resize((round(im.width * h / im.height), h), Image.NEAREST)
    return out.rotate(turn, Image.NEAREST, expand=True)


def page(name, title):
    c = COL[name]
    im = Image.new("RGB", (W, H), tuple(int(v * .07) + 4 for v in c))
    d = ImageDraw.Draw(im)
    for x in range(0, W, 48):
        d.line((x, 0, x, H), fill=tuple(int(v * .14) + 4 for v in c))
    for y in range(0, H, 48):
        d.line((0, y, W, y), fill=tuple(int(v * .14) + 4 for v in c))
    d.rectangle((6, 6, W - 7, H - 7), outline=c, width=5)
    d.rectangle((6, 6, W - 7, 62), fill=c)
    d.text((24, 12), title, font=font(38), fill=(12, 8, 10))
    return im, d, c


def bars(d, c, x, y, labels, w=190, hot=None):
    for i, (t, v) in enumerate(labels):
        yy = y + i * 58
        d.text((x, yy), t, font=font(22), fill=c)
        d.rectangle((x, yy + 28, x + w, yy + 46), outline=c, width=3)
        d.rectangle((x + 5, yy + 33, x + 5 + (w - 10) * v, yy + 41), fill=(255, 60, 40) if hot == i else c)


def paste(im, s, cx, cy):
    im.paste(s, (round(cx - s.width / 2), round(cy - s.height / 2)), s)


def save(im, name):
    im.save(f"{a.outdir}/{name}.png")


# shields: the ship inside its bubble
im, d, c = page("shields", "SHIELDS")
for r, w in ((205, 9), (190, 3)):
    d.arc((270 - r, 285 - r, 270 + r, 285 + r), 195, 345, fill=c, width=w)
    d.arc((270 - r, 285 - r, 270 + r, 285 + r), 15, 165, fill=tuple(v // 3 for v in c), width=w)
paste(im, ship(OWN, c, 270), 270, 290)
bars(d, c, 520, 90, [("FRONT", .92), ("REAR", .35), ("FLUX", .58), ("VENTS", .7), ("ARC 180" if a.side == "aurora" else "ARC 150", .5)])
save(im, "shields_0")
im, d, c = page("shields", "FLUX")
x = np.linspace(20, W - 20, 90)
for k, amp in ((0, 80), (1, 45)):
    y = 290 + k * 70 - amp * np.abs(np.sin(x / 70 + k)) * (.6 + .4 * rng.random(90))
    d.line(list(zip(x, y)), fill=c if not k else tuple(v // 2 for v in c), width=6)
save(im, "shields_1")

# weapons: target and groups
im, d, c = page("weapons", "WEAPONS")
paste(im, ship(ENEMY, c, 330, 32), 250, 290)
for r in (110, 185):
    d.ellipse((250 - r, 290 - r, 250 + r, 290 + r), outline=c, width=5)
for q in range(4):
    x, y = math.cos(q * math.pi / 2), math.sin(q * math.pi / 2)
    d.line((250 + 150 * x, 290 + 150 * y, 250 + 215 * x, 290 + 215 * y), fill=c, width=8)
bars(d, c, 505, 90, GUNS, 210)
save(im, "weapons_0")
im, d, c = page("weapons", "LOCK")
for i in range(3):
    d.rectangle((40, 95 + i * 130, 200, 200 + i * 130), outline=c, width=5)
    d.rectangle((225, 95 + i * 130, 225 + 480 * (.9 - .25 * i), 130 + i * 130), fill=c)
    d.text((225, 145 + i * 130), ("READY", "READY", "LOADING")[i], font=font(38), fill=c)
save(im, "weapons_1")
# the same two once the target is locked (step 3)
im, d, c = page("weapons", "TARGET LOCKED")
d.rectangle((14, 70, W - 15, H - 15), fill=tuple(int(v * .30) for v in c))
paste(im, ship(ENEMY, (255, 235, 235), 330, 32), 250, 290)
for sx in (-1, 1):
    for sy in (-1, 1):
        x, y = 250 + sx * 190, 290 + sy * 190
        d.line((x, y - sy * 80, x, y, x - sx * 80, y), fill=(255, 235, 235), width=14)
bars(d, (255, 235, 235), 505, 90, [(t, 1.0) for t, _ in GUNS], 210)
save(im, "weapons_lock_0")
im, d, c = page("weapons", "LOCK")
for i in range(3):
    d.rectangle((40, 95 + i * 130, 200, 200 + i * 130), fill=c)
    d.rectangle((225, 95 + i * 130, 705, 130 + i * 130), fill=c)
    d.text((225, 145 + i * 130), "READY", font=font(38), fill=(255, 235, 235))
save(im, "weapons_lock_1")

# engines: two nacelles and gauges
im, d, c = page("engines", "ENGINES")
for k, v in ((0, .84), (1, .79)):
    x0 = 50 + k * 150
    d.rounded_rectangle((x0, 90, x0 + 105, 470), 40, outline=c, width=6)
    for i in range(10):
        on = i / 10 < v
        d.rectangle((x0 + 20, 430 - i * 33, x0 + 85, 452 - i * 33), fill=HOT if on and i > 7 else c if on else None, outline=c, width=2)
for i, (t, v) in enumerate((("THRUST", .8), ("HEAT", .6))):
    cx, cy, r = 530, 175 + i * 195, 78
    d.arc((cx - r, cy - r, cx + r, cy + r), 150, 390, fill=c, width=10)
    q = math.radians(150 + 240 * v)
    d.line((cx, cy, cx + 68 * math.cos(q), cy + 68 * math.sin(q)), fill=(255, 235, 200), width=9)
    d.text((cx + 92, cy - 14), t, font=font(26), fill=c)
save(im, "engines_0")
im, d, c = page("engines", "REACTOR")
for i in range(14):
    h = 340 * (.35 + .6 * abs(math.sin(i * .7)))
    d.rectangle((40 + i * 50, 480 - h, 76 + i * 50, 480), fill=c if i % 5 else HOT)
save(im, "engines_1")

# helm: course
im, d, c = page("helm", "HELM")
for r in (70, 140, 210):
    d.ellipse((290 - r, 290 - r, 290 + r, 290 + r), outline=tuple(v // 2 for v in c), width=4)
paste(im, ship(OWN, c, 110, -35), 290, 290)
pts = [(290 + t * 330, 290 - 190 * math.sin(t * 1.5)) for t in np.linspace(.15, 1, 14)]
for q in pts:
    d.ellipse((q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6), fill=c)
bars(d, c, 560, 230, [("SPEED", .7), ("TURN", .3), ("BURN", .55), ("DRIFT", .15)], 165)
save(im, "helm_0")
im, d, c = page("helm", "NAV")
for i in range(9):
    x, y = rng.integers(60, W - 60), rng.integers(100, H - 50)
    d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=c)
    d.text((x + 16, y - 14), f"{rng.integers(100, 999)}", font=font(24), fill=c)
save(im, "helm_1")

# tactical table, seen from above (square)
c = COL["tactical"]
im = Image.new("RGB", (1024, 1024), TABLE)
d = ImageDraw.Draw(im)
for r in (170, 320, 470):
    d.ellipse((512 - r, 512 - r, 512 + r, 512 + r), outline=c, width=7)
for q in range(12):
    x, y = math.cos(q * math.pi / 6), math.sin(q * math.pi / 6)
    d.line((512 + 170 * x, 512 + 170 * y, 512 + 470 * x, 512 + 470 * y), fill=tuple(v // 2 for v in c), width=4)
for name, h, turn, x, y, col in ((OWN, 190, 0, 512, 512, c), (ENEMY, 230, 200, 690, 215, ALERT)):
    paste(im, ship(name, col, h, turn), x, y)
d.line((512, 400, 655, 300), fill=ALERT, width=6)
im.save(f"{a.outdir}/tactical.png")
print("QA", sorted(os.listdir(a.outdir)))

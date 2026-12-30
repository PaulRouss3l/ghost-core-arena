"""Step 8k - The camera loses its signal after the hit: torn picture, static, fade to black.

  $PY scripts/step8k_signal_loss.py --frames DIR --last 212 [--seconds 3]

Adds frames after --last in the same folder (any resolution). Existing frames are never overwritten.
No Blender needed: made from the last rendered frame. Same result on each run (fixed seed).
"""
import argparse
import os

import cv2
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--frames", required=True)
p.add_argument("--last", type=int, default=212, help="last rendered frame")
p.add_argument("--seconds", type=float, default=3)
p.add_argument("--fps", type=int, default=24)
p.add_argument("--tear", type=float, default=.42, help="seconds until the picture is gone")
p.add_argument("--hold", type=float, default=1.1, help="seconds before the fade to black starts")
a = p.parse_args()

src = cv2.imread(f"{a.frames}/frame_{a.last:04d}.png")
assert src is not None, "last frame not found"
src = src.astype(np.float32) / 255
H, W = src.shape[:2]
N = round(a.seconds * a.fps)
GH = 270                    # static is drawn on 270 lines, whatever the output size
GW = round(GH * W / H)
smooth = lambda x: (lambda t: t * t * (3 - 2 * t))(min(max(x, 0), 1))
rows = np.arange(H)


def static(rng):
    """Grey levels in a few steps, short horizontal dashes, like the flat look of the shot."""
    n = rng.random((GH, GW), np.float32)
    n = np.maximum(n, np.roll(n, 1, 1) * .92) * .55 + cv2.resize(rng.random((GH, GW // 5), np.float32), (GW, GH), interpolation=cv2.INTER_NEAREST) * .45
    n = np.clip((n - .28) / .62, 0, 1) ** 1.7
    n = np.round(n * 5) / 5
    return cv2.resize(n, (W, H), interpolation=cv2.INTER_NEAREST)


def torn(img, k, rng):
    """Bands shifted sideways + colour channels apart. k: 0..1"""
    shift, y = np.zeros(H), 0
    while y < H:
        h = int(rng.integers(max(2, H // 90), H // 7))
        if rng.random() < .35 + .6 * k:
            shift[y:y + h] = rng.normal(0, .02 + .22 * k) * W
        y += h
    shift += np.sin(rows / H * 9 + rng.uniform(0, 6)) * W * .012 * k
    roll = int(H * .5 * k * k * rng.random())
    img, out = np.roll(img, roll, 0), np.empty_like(img)
    for c, off in enumerate((-1, 0, 1)):
        x = (np.arange(W)[None] + shift[:, None] + off * W * (.004 + .018 * k)).astype(int) % W
        out[..., c] = np.take_along_axis(img[..., c], x, 1)
    return out


for i in range(N):
    path = f"{a.frames}/frame_{a.last + 1 + i:04d}.png"
    if os.path.exists(path):
        continue
    rng = np.random.default_rng(4200 + i)
    t = i / a.fps
    k = min(1, (t + 1 / a.fps) / a.tear)
    n = static(rng)
    # slow dark bar rolling down, a few bright drop-out lines
    bar = ((rows / H - t * .55) % 1)
    n = n * (1 - .55 * np.exp(-((bar - .5) / .09) ** 2))[:, None]
    for _ in range(rng.poisson(2.2)):
        y, h = int(rng.integers(0, H)), max(1, int(rng.integers(1, 4) * H / 270))
        n[y:y + h] = np.clip(n[y:y + h] + .45, 0, 1)
    snow = n[..., None] * np.array([1.0, .94, .90], np.float32)         # BGR: slightly cold
    ghost = 0
    if k < 1:
        ghost = 1 - k ** 1.6
    elif i in (round(.62 * a.fps), round(.66 * a.fps), round(1.04 * a.fps)):     # the picture tries to come back
        ghost = .5
    img = snow * .85
    if ghost:
        pic = torn(src, max(k, .15) if k < 1 else .8, rng)
        mask = np.repeat((rng.random(H // 6 + 1) < ghost).astype(np.float32), 6)[:H, None, None] if k < 1 else 1
        img = img * (1 - ghost * mask) + pic * ghost * mask + snow * .25 * k
    if i == 0:              # the hit
        img = img * .45 + .55
    img *= np.where((rows // max(1, round(H / 540))) % 2, .84, 1)[:, None, None]        # scan lines
    black = N - 5           # the last frames are fully black
    fade = 1 - smooth((i - a.hold * a.fps) / (black - a.hold * a.fps))
    img = img * fade * (1 + .10 * (rng.random() - .5))
    cv2.imwrite(path, (np.clip(img, 0, 1) * 255).round().astype(np.uint8))
print(f"QA frames {a.last + 1}-{a.last + N} written, last one max value {cv2.imread(path).max()}")

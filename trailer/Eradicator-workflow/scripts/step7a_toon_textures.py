"""Step 7a - Flatten the hull texture and the nebula into a few solid colours (cel look).

Run with the ComfyUI venv python (needs opencv):  $PY scripts/step7a_toon_textures.py
"""
import argparse
import glob
import os

import cv2
import numpy as np


def flatten(bgr, colours, spatial, tone, passes, boost, clean, chroma):
    for _ in range(passes):
        bgr = cv2.bilateralFilter(bgr, 0, tone, spatial)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[..., 1:] = (lab[..., 1:] - 128) * chroma      # hue counts more than lightness
    px = lab.reshape(-1, 3)
    cv2.setRNGSeed(1)
    pick = np.random.default_rng(1).choice(len(px), 60000, replace=False)
    _, _, c = cv2.kmeans(px[pick], colours, None, (3, 60, 0.2), 4, cv2.KMEANS_PP_CENTERS)
    c = c[np.argsort(c[:, 0])]
    idx = np.empty(len(px), np.uint8)
    for i in range(0, len(px), 1 << 20):
        idx[i:i + (1 << 20)] = ((px[i:i + (1 << 20), None] - c) ** 2).sum(2).argmin(1)
    idx = idx.reshape(lab.shape[:2])
    # majority vote around each pixel: smooth borders, no speckles
    best, out = None, np.zeros_like(idx)
    for k in range(colours):
        v = cv2.GaussianBlur((idx == k).astype(np.float32), (0, 0), clean)
        win = v > best if best is not None else np.ones(v.shape, bool)
        best = np.maximum(best, v) if best is not None else v
        out[win] = k
    idx = out
    c[:, 1:] = c[:, 1:] / chroma * boost + 128
    pal = cv2.cvtColor(np.clip(c, 0, 255).astype(np.uint8)[None], cv2.COLOR_LAB2BGR)[0]
    return pal[idx]


p = argparse.ArgumentParser()
p.add_argument("--hull", default="output/step2_hd/2a_upscale/color_16x.png")
p.add_argument("--sky", default="output/step4/4a_skybox/nebula_4k.png")
p.add_argument("--no-sky", action="store_true")
p.add_argument("--outdir", default="output/step7/7a_textures")
p.add_argument("--colours", type=int, default=13, help="hull palette size")
p.add_argument("--sky-colours", type=int, default=14)
p.add_argument("--weapons", help="folder of step 8c: flatten only the weapon textures")
a = p.parse_args()
os.makedirs(a.outdir, exist_ok=True)

if a.weapons:
    for f in sorted(glob.glob(f"{a.weapons}/*_color.png") + glob.glob(f"{a.weapons}/*_side.png")):
        im = cv2.imread(f)
        side = f.endswith("_side.png")
        im = cv2.resize(im, (512, 512), interpolation=cv2.INTER_AREA)
        im = flatten(im, 3 if side else 6, 9, 28, 3, 1.35, 8 if side else 2.5, 2.0)
        cv2.imwrite(f"{a.outdir}/weapon_{os.path.basename(f)}", im)
        print("QA", os.path.basename(f), len(np.unique(im.reshape(-1, 3), axis=0)), "colours")
    raise SystemExit

hull = flatten(cv2.imread(a.hull), a.colours, 9, 28, 3, 1.35, 2.5, 2.0)
cv2.imwrite(f"{a.outdir}/hull_toon.png", hull)
print("QA colours hull:", len(np.unique(hull.reshape(-1, 3), axis=0)))
if a.no_sky:
    raise SystemExit

sky = cv2.imread(a.sky)
w = sky.shape[1]
wrap = np.concatenate([sky[:, -256:], sky, sky[:, :256]], 1)      # keep the seam invisible
wrap = cv2.GaussianBlur(wrap, (0, 0), 7)
sky = flatten(wrap, a.sky_colours, 9, 12, 1, 1.3, 7, 3.0)[:, 256:256 + w]
cv2.imwrite(f"{a.outdir}/nebula_toon.png", cv2.GaussianBlur(sky, (0, 0), 0.8))

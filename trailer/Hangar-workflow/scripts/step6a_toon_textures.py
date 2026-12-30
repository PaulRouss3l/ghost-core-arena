"""Step 6a - Flatten the colour textures into a few solid colours (cel look).

Run with the ComfyUI venv python (needs opencv):  $PY scripts/step6a_toon_textures.py --faction hegemony
"""
import argparse
import os
from multiprocessing import Pool

import cv2
import numpy as np

P, T = "output/step1/props", "output/step2/textures/{f}/{f}"
# file, palette size, max size, border smoothness, brightness gamma (<1 = lighter)
SETS = [
    ("output/step1/armor_tex_Image_0.png", 9, 2048, 2.5, 0.62),
    (f"{P}/dl_sci-fi-crate/textures/Crate_2_baseColor.jpg", 10, 2048, 1.6, 0.85),
    (f"{P}/dl_cyberpunk-weapon-crate/textures/CyberPunk_weapon_crate_lOW_DefaultMaterial.png", 8, 2048, 2.0, 0.85),
    (f"{P}/dl_military-crate/textures/military_crate_albedo.jpg", 8, 2048, 1.6, 0.85),
    (f"{P}/{{f}}_crate_texture.png", 9, 2048, 1.4, 0.75),
    (f"{T}_wall_seamless.png", 4, 1024, 3.0, 0.7),
    ("output/step2/skybox_hangar_{f}.png", 8, 2048, 3.0, 0.9),
    (f"{T}_ceiling_color.png", 5, 1024, 2.0, 0.8),
    (f"{T}_ceiling_v1_color.png", 5, 1024, 2.0, 0.8),
    (f"{T}_ceiling_v2_color.png", 5, 1024, 2.0, 0.8),
    (f"{T}_ceiling_v3_color.png", 5, 1024, 2.0, 0.8),
]
PAD = 64


def flatten(job):
    path, colours, size, clean, gamma, out = job
    cv2.setNumThreads(2)
    im = cv2.imread(path)
    k = size / max(im.shape[:2])
    if k < 1:
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    im = cv2.copyMakeBorder(im, PAD, PAD, PAD, PAD, cv2.BORDER_WRAP)      # tileable textures stay tileable
    for _ in range(3):
        im = cv2.bilateralFilter(im, 0, 26, 7)
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[..., 1:] = (lab[..., 1:] - 128) * 2.0                             # hue counts more than lightness
    px = lab.reshape(-1, 3)
    cv2.setRNGSeed(1)
    pick = np.random.default_rng(1).choice(len(px), 50000, replace=False)
    _, _, c = cv2.kmeans(px[pick], colours, None, (3, 50, 0.2), 4, cv2.KMEANS_PP_CENTERS)
    c = c[np.argsort(c[:, 0])]
    near = np.stack([((lab - q) ** 2).sum(2) for q in c]).argmin(0)
    best, idx = None, None
    for i in range(colours):                                              # majority vote: no speckles
        v = cv2.GaussianBlur((near == i).astype(np.float32), (0, 0), clean)
        if best is None:
            best, idx = v, np.zeros(v.shape, np.uint8)
        else:
            idx[v > best] = i
            best = np.maximum(best, v)
    c[:, 0] = 255 * (c[:, 0] / 255) ** gamma
    c[:, 1:] = c[:, 1:] / 2.0 * 1.3 + 128
    pal = cv2.cvtColor(np.clip(c, 0, 255).astype(np.uint8)[None], cv2.COLOR_LAB2BGR)[0]
    dst = f"{out}/{os.path.splitext(os.path.basename(path))[0]}.png"
    cv2.imwrite(dst, pal[idx][PAD:-PAD, PAD:-PAD])
    return dst


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--faction", default="hegemony")
    a = p.parse_args()
    out = f"output/step6/{a.faction}/6a_textures"
    os.makedirs(out, exist_ok=True)
    jobs = [(q.format(f=a.faction), n, s, c, g, out) for q, n, s, c, g in SETS]
    with Pool(4) as pool:
        for d in pool.imap(flatten, jobs):
            print("QA", d)

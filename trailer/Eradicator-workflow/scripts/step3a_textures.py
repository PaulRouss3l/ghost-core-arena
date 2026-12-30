#!/usr/bin/env python3
"""Step 3a - Metallic and roughness maps from the sprite and the GraphicsLib material map.

Bare steel = bright and grey, paint = saturated copper, grime = dark.
Run with the ComfyUI venv python (cv2).
"""
import argparse
import os

import cv2
import numpy as np
from PIL import Image


def ramp(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--color", default="output/step2/2a_upscale/color_8x.png")
    p.add_argument("--material", default="reference/eradicator_base_material.png")
    p.add_argument("--outdir", default="output/step3/3a_textures")
    a = p.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    rgb = np.asarray(Image.open(a.color)).astype(np.float32) / 255
    h, w = rgb.shape[:2]
    mat = np.asarray(Image.open(a.material).convert("RGBA")).astype(np.float32) / 255
    spec = cv2.resize(mat[..., :3].max(2) * mat[..., 3], (w, h), interpolation=cv2.INTER_CUBIC).clip(0, 1)

    val = rgb.max(2)
    sat = (val - rgb.min(2)) / np.maximum(val, 1e-3)
    grime = 1 - ramp(val, 0.12, 0.35)
    steel = (1 - ramp(sat, 0.10, 0.22)) * ramp(val, 0.25, 0.5)
    steel = cv2.GaussianBlur(steel, (0, 0), 2)
    metallic = (0.40 + 0.20 * spec) * (1 - steel) + 0.80 * steel
    metallic *= 1 - 0.6 * grime
    rough = (0.74 - 0.16 * spec) * (1 - steel) + 0.42 * steel
    rough = rough * (1 - grime) + 0.85 * grime
    for name, q in (("metallic", metallic), ("roughness", rough)):
        Image.fromarray((q.clip(0, 1) * 255).round().astype(np.uint8)).save(f"{a.outdir}/{name}_8x.png")
        print(name, np.percentile(q, [1, 50, 99]).round(2))


if __name__ == "__main__":
    main()

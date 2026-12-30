#!/usr/bin/env python3
"""Step 2a - Upscale the sprite 8x (Real-ESRGAN x4, twice, then halved).

Colours are bled outside the silhouette first, so no dark fringe reaches the
mesh edges. Alpha is upscaled separately to keep a clean outline.

Run with the ComfyUI venv python (torch, spandrel, cv2, scipy).
"""
import argparse
import os

import cv2
import numpy as np
import torch
from PIL import Image
from scipy import ndimage
from spandrel import ModelLoader


def bleed(rgb, solid):
    """Fill every non-solid pixel with the colour of the nearest solid one."""
    idx = ndimage.distance_transform_edt(~solid, return_distances=False, return_indices=True)
    return rgb[idx[0], idx[1]]


@torch.inference_mode()
def upscale(model, rgb, device, tile=256, pad=16):
    """Tiled inference, to stay well inside 8 GB of VRAM."""
    h, w = rgb.shape[:2]
    s = model.scale
    src = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    out = np.zeros((h * s, w * s, 3), np.float32)
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            th, tw = min(tile, h - y), min(tile, w - x)
            t = src[y:y + th + 2 * pad, x:x + tw + 2 * pad]
            t = torch.from_numpy(t.copy()).permute(2, 0, 1)[None].to(device)
            r = model(t)[0].permute(1, 2, 0).float().cpu().numpy()
            out[y * s:(y + th) * s, x * s:(x + tw) * s] = \
                r[pad * s:(pad + th) * s, pad * s:(pad + tw) * s]
    return out.clip(0, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sprite", default="reference/eradicator_base.png")
    p.add_argument("--model", required=True, help="RealESRGAN_x4plus.pth")
    p.add_argument("--outdir", default="output/step2/2a_upscale")
    p.add_argument("--ai-mix", type=float, default=0.6)
    a = p.parse_args()
    os.makedirs(a.outdir, exist_ok=True)

    img = np.asarray(Image.open(a.sprite).convert("RGBA")).astype(np.float32) / 255
    rgb = bleed(img[..., :3], img[..., 3] > 0.9)
    h, w = rgb.shape[:2]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = ModelLoader(device=device).load_from_file(a.model).eval()
    x4 = upscale(model, rgb, device)
    x16 = upscale(model, x4, device)
    x8 = cv2.resize(x16, (w * 8, h * 8), interpolation=cv2.INTER_AREA)

    # keep part of the plain resize: pure ESRGAN reinvents the smallest details
    plain = cv2.resize(rgb, (w * 8, h * 8), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    x8 = a.ai_mix * x8 + (1 - a.ai_mix) * plain

    # streak-free colour for the hull walls
    blur = cv2.GaussianBlur(x8, (0, 0), 4 * 8)
    Image.fromarray((blur * 255).round().astype(np.uint8)).save(f"{a.outdir}/color_blur_8x.png")

    alpha = cv2.resize(img[..., 3], (w * 8, h * 8), interpolation=cv2.INTER_CUBIC)
    alpha = cv2.GaussianBlur(alpha, (0, 0), 3.0)
    alpha = np.clip((alpha - 0.5) * 6 + 0.5, 0, 1)

    Image.fromarray((x8 * 255).round().astype(np.uint8)).save(f"{a.outdir}/color_8x.png")
    Image.fromarray((alpha * 255).round().astype(np.uint8)).save(f"{a.outdir}/alpha_8x.png")
    print("saved", a.outdir, x8.shape)


if __name__ == "__main__":
    main()

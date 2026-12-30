#!/usr/bin/env python3
"""Step 4a - Space skybox: Flux 2 nebula + computed stars.

  candidates : step4a_skybox.py --seeds 1 2 3 4          (ComfyUI running)
  final      : step4a_skybox.py --pick CANDIDATE.png [CANDIDATE.png ...]

Stars are drawn by code in their own 8K map: generated ones are blurry, and would be
stretched near the poles. Run with the ComfyUI venv python.
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image

from step2a_enhance import api, wait

PROMPT = (
    "Deep space nebula, wide panoramic astrophotography, dark background, vast soft clouds of blue and "
    "violet gas, faint teal wisps, dark dust lanes, a few subtle warm magenta glows, large areas of nearly "
    "black empty space, smooth gradients, no stars, no planets, no horizon, no text, cinematic, high detail.")


def graph(w, h, seed, steps, prompt):
    g = {
        "unet": ("UNETLoader", dict(unet_name="flux-2-klein-4b-fp8.safetensors", weight_dtype="default")),
        "clip": ("CLIPLoader", dict(clip_name="qwen_3_4b_fp8_mixed.safetensors", type="flux2")),
        "vae": ("VAELoader", dict(vae_name="flux2-vae.safetensors")),
        "txt": ("CLIPTextEncode", dict(text=prompt, clip=["clip", 0])),
        "neg": ("ConditioningZeroOut", dict(conditioning=["txt", 0])),
        "lat": ("EmptyFlux2LatentImage", dict(width=w, height=h, batch_size=1)),
        "ks": ("KSampler", dict(model=["unet", 0], positive=["txt", 0], negative=["neg", 0],
                                latent_image=["lat", 0], seed=seed, steps=steps, cfg=1.0,
                                sampler_name="euler", scheduler="simple", denoise=1.0)),
        "dec": ("VAEDecode", dict(samples=["ks", 0], vae=["vae", 0])),
        "out": ("PreviewImage", dict(images=["dec", 0])),
    }
    return {k: dict(class_type=c, inputs=i) for k, (c, i) in g.items()}


def make_nebula(paths, W=4096, H=2048):
    """Candidates side by side around the horizon, cross-faded, fading to dark at the poles."""
    n = len(paths)
    ov = W // n // 5                                                    # overlap between neighbours
    w = W // n + ov
    acc = np.zeros((H, W, 3), np.float32)
    k = np.linspace(0, 1, ov, dtype=np.float32)
    k = k * k * (3 - 2 * k)
    wx = np.ones(w, np.float32)
    wx[:ov], wx[-ov:] = k, 1 - k
    band = int(H * 0.62)                                                # 112 degrees of latitude
    y0 = (H - band) // 2
    lat = np.abs(np.linspace(-1, 1, band, dtype=np.float32))
    wy = np.clip((1 - lat) / 0.45, 0, 1)
    wy = (wy * wy * (3 - 2 * wy))[:, None, None]
    for i, path in enumerate(paths):
        im = cv2.medianBlur(np.asarray(Image.open(path).convert("RGB")).copy(), 7)   # drops generated stars
        im = cv2.resize(im.astype(np.float32) / 255, (w, band), interpolation=cv2.INTER_CUBIC)
        im = cv2.GaussianBlur(im, (0, 0), 1.2)
        dark = np.array([0.006, 0.007, 0.014], np.float32)
        im = im * wy + dark * (1 - wy)
        x = (np.arange(w) + i * (W // n) - ov // 2) % W
        acc[y0:y0 + band, x] += im * wx[None, :, None]
    acc[:y0], acc[y0 + band:] = dark, dark
    rng = np.random.default_rng(0)
    return acc + rng.normal(0, 0.6 / 255, acc.shape).astype(np.float32)  # dither against banding


def make_stars(count, seed, W=8192, H=4096):
    rng = np.random.default_rng(seed)
    z = rng.uniform(-1, 1, count)                                       # uniform on the sphere
    y, x = (0.5 - np.arcsin(z) / np.pi) * H, rng.uniform(0, W, count)
    mag = np.minimum(0.05 * rng.pareto(1.7, count) + 0.04, 1.0)         # many faint, few bright
    t = rng.normal(0, 1, count)
    col = np.stack([1 + 0.22 * t, np.ones(count) - 0.03 * np.abs(t), 1 - 0.28 * t], 1).clip(0.4, 1.3)
    col /= col.max(1, keepdims=True)
    img = np.zeros((H, W, 3), np.float32)
    for xi, yi, m, c in zip(x, y, mag, col):
        s = 0.60 + 0.55 * m
        stretch = min(1 / max(np.cos((0.5 - yi / H) * np.pi), 0.03), 30)  # stays round on the sphere
        rx, ry = int(np.ceil(3 * s * stretch)), int(np.ceil(3 * s))
        xs, ys = np.arange(int(xi) - rx, int(xi) + rx + 1), np.arange(int(yi) - ry, int(yi) + ry + 1)
        ys = ys[(ys >= 0) & (ys < H)]
        g = np.exp(-0.5 * (((xs - xi) / (s * stretch)) ** 2)[None] - 0.5 * (((ys - yi) / s) ** 2)[:, None])
        img[np.ix_(ys, xs % W)] += (g * m)[..., None] * c
    return img.clip(0, 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8188")
    p.add_argument("--outdir", default="output/step4/4a_skybox")
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4])
    p.add_argument("--steps", type=int, default=6)
    p.add_argument("--prompt", default=PROMPT)
    p.add_argument("--pick", nargs="+", help="chosen candidates, spread around 360 degrees: builds the final maps")
    p.add_argument("--stars", type=int, default=22000)
    a = p.parse_args()
    os.makedirs(f"{a.outdir}/candidates", exist_ok=True)
    if a.pick:
        n = make_nebula(a.pick)
        s = make_stars(a.stars, 7)
        Image.fromarray((n.clip(0, 1) * 255).round().astype(np.uint8)).save(f"{a.outdir}/nebula_4k.png")
        Image.fromarray((s * 255).round().astype(np.uint8)).save(f"{a.outdir}/stars_8k.png")
        jump = np.abs(n[:, 0] - n[:, -1]).mean() / np.abs(np.diff(n, axis=1)).mean()
        print(f"QA seam step / normal step = {jump:.2f}  nebula mean={n.mean():.3f}  star pixels={(s.max(2) > .1).mean():.4%}")
        return
    ids = [(s, json.loads(api(a.url, "/prompt", dict(prompt=graph(2048, 896, s, a.steps, a.prompt))))["prompt_id"])
           for s in a.seeds]
    for s, i in ids:
        wait(a.url, i).save(f"{a.outdir}/candidates/nebula_s{s}.png")
        print("saved seed", s, flush=True)


if __name__ == "__main__":
    main()

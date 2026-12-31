#!/usr/bin/env python3
"""Step 8a - Compose each weapon sprite and redraw it in high definition with Flux 2 Klein.

Needs a running ComfyUI. Run with the ComfyUI venv python.
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image

from step2a_enhance import api, graph, upload, wait

PROMPT = ("Restore this low resolution pixel art into an ultra sharp high resolution photograph of the same object: {look}. "
          "Orthographic top-down view, seen exactly from above. Keep exactly the same composition, silhouette, position, "
          "size and colors of every part. Crisp hard-surface machined metal, panel seams, small bolts, scratched paint, "
          "bare metal edges, grime in the recesses. Even flat studio lighting, no cast shadow, plain flat grey background.")


def compose(spec, ref):
    """Layers centred on the pivot, on a 48 px canvas. Returns float RGBA."""
    out = np.zeros((48, 48, 4))
    for name, fwd, *right in spec["layers"]:
        s = np.asarray(Image.open(f"{ref}/{name}.png").convert("RGBA")).astype(float)
        h, w = s.shape[:2]
        y, x = 24 - h // 2 - fwd, 24 - w // 2 + (right[0] if right else 0)
        a = s[..., 3:] / 255
        d = out[y:y + h, x:x + w]
        d[..., :3] = s[..., :3] * a + d[..., :3] * (1 - a)
        d[..., 3:] = np.maximum(d[..., 3:], s[..., 3:])
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8188")
    p.add_argument("--spec", default="scripts/weapons.json")
    p.add_argument("--ref", default="reference/weapons")
    p.add_argument("--outdir", default="output/step8/8a_redraw")
    p.add_argument("--only", nargs="+")
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
    p.add_argument("--denoise", type=float, nargs="+", default=[0.9])
    p.add_argument("--meta-only", action="store_true", help="only *_sprite.png and *.json, no ComfyUI")
    a = p.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    jobs = []
    for name, spec in json.load(open(a.spec))["weapons"].items():
        if a.only and name not in a.only:
            continue
        im = compose(spec, a.ref)
        ys, xs = np.nonzero(im[..., 3] > 100)
        half = max(24 - ys.min(), ys.max() - 23, 24 - xs.min(), xs.max() - 23) + 2      # centred crop
        im = im[24 - half:24 + half, 24 - half:24 + half]
        al = im[..., 3:] / 255
        rgb = np.where(al > 0, im[..., :3], 128) * al + 128 * (1 - al)
        big = cv2.resize(rgb.astype(np.float32), (1024, 1024), interpolation=cv2.INTER_CUBIC)
        big = cv2.GaussianBlur(big, (0, 0), 1024 / (2 * half) * 0.35).clip(0, 255).astype(np.uint8)
        Image.fromarray(big).save(f"{a.outdir}/{name}_sprite.png")
        json.dump({"half_px": int(half)}, open(f"{a.outdir}/{name}.json", "w"))
        if a.meta_only:
            continue
        upload(a.url, Image.fromarray(big), f"weapon_{name}.png")
        for d in a.denoise:
            for s in a.seeds:
                g = graph(f"weapon_{name}.png", 1024, 1024, s, 6, d, PROMPT.format(look=spec["look"]))
                jobs.append((name, d, s, json.loads(api(a.url, "/prompt", dict(prompt=g)))["prompt_id"]))
    for name, d, s, pid in jobs:
        wait(a.url, pid).save(f"{a.outdir}/{name}_d{d:g}_s{s}.png")
        print("QA", name, d, s, flush=True)


if __name__ == "__main__":
    main()

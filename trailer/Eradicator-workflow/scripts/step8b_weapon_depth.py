#!/usr/bin/env python3
"""Step 8b - Mask, height and normals of each HD weapon (MoGe-2, local weights).

The redraw shows the weapon lying on a flat grey floor: MoGe sees that floor, so
height = floor plane - depth is absolute, in sprite pixels.
Output per weapon: {name}.npz (height, normal, mask), {name}_rgba.png, qa sheet.

Run with the ComfyUI venv python (ComfyUI itself must be stopped: GPU memory).
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

N = 1024


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--comfy", required=True, help="ComfyUI root")
    p.add_argument("--spec", default="scripts/weapons.json")
    p.add_argument("--indir", default="output/step8/8a_redraw")
    p.add_argument("--outdir", default="output/step8/8b_depth")
    p.add_argument("--fov", type=float, default=12.0)
    a = p.parse_args()
    sys.argv = sys.argv[:1]
    sys.path.insert(0, os.path.abspath(a.comfy))
    import comfy.model_management as mm
    import comfy.utils
    import torch
    from comfy.ldm.moge.model import MoGeModel

    os.makedirs(a.outdir, exist_ok=True)
    m = MoGeModel(comfy.utils.load_torch_file(
        f"{a.comfy}/models/geometry_estimation/moge_2_vitl_normal_fp16.safetensors", safe_load=True))
    mm.load_model_gpu(m.patcher)
    yy, xx = np.mgrid[:N, :N].astype(np.float32)
    rows = []
    for name, spec in json.load(open(a.spec))["weapons"].items():
        half = json.load(open(f"{a.indir}/{name}.json"))["half_px"]
        rgb = np.asarray(Image.open(f"{a.indir}/{name}_{spec['pick']}.png").convert("RGB"))
        x = torch.from_numpy(rgb.astype(np.float32) / 255).permute(2, 0, 1)[None].to(m.load_device, m.dtype)
        with torch.inference_mode():
            r = m.infer(x, resolution_level=9, fov_x=a.fov, force_projection=True,
                        apply_mask=False, apply_metric_scale=False)
        d = r["depth"][0].float().cpu().numpy()
        n = r["normal"][0].float().cpu().numpy() * np.array([1, 1, -1], np.float32)
        # floor plane: robust fit on the border of the picture
        b = np.minimum.reduce([xx, yy, N - 1 - xx, N - 1 - yy]) < 60
        A = np.stack([xx, yy, np.ones_like(xx)], -1)
        c = np.linalg.lstsq(A[b], d[b], rcond=None)[0]
        for _ in range(5):
            e = np.abs(d - A @ c)
            k = b & (e < 2 * np.median(e[b]) + 1e-6)
            c = np.linalg.lstsq(A[k], d[k], rcond=None)[0]
        unit = 2 * d * np.tan(np.radians(a.fov / 2)) / (2 * half)     # one sprite pixel at that depth
        h = (A @ c - d) / unit
        # silhouette: sure weapon / sure floor from the height, exact edge from the colours
        gc = np.full((N, N), cv2.GC_PR_BGD, np.uint8)
        gc[h > 0.8] = cv2.GC_PR_FGD
        gc[cv2.erode((h > 2.0).astype(np.uint8), np.ones((9, 9))) > 0] = cv2.GC_FGD
        gc[cv2.dilate((h > 0.8).astype(np.uint8), np.ones((41, 41))) == 0] = cv2.GC_BGD
        cv2.grabCut(rgb[..., ::-1].copy(), gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        mask = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5)))
        cnt, lab, st, _ = cv2.connectedComponentsWithStats(mask)
        mask = lab == 1 + np.argmax(st[1:, 4])
        inv, lab, st, _ = cv2.connectedComponentsWithStats((~mask).astype(np.uint8))
        for i in range(1, inv):       # pinholes are not real openings
            if st[i, 4] < 400:
                mask[lab == i] = True
        np.savez_compressed(f"{a.outdir}/{name}.npz", height=h.astype(np.float32), normal=n.astype(np.float16), mask=mask)
        Image.fromarray(np.dstack([rgb, mask.astype(np.uint8) * 255])).save(f"{a.outdir}/{name}_rgba.png")
        hh = h[mask]
        print(f"QA {name}: half={half} mask={mask.mean():.2f} height p2/50/98 = {np.percentile(hh, [2, 50, 98]).round(1)}", flush=True)
        cut = np.where(mask[..., None], rgb, (255, 0, 255)).astype(np.uint8)
        g = (np.clip(h / np.percentile(hh, 99), 0, 1) * 255).astype(np.uint8)
        nn = ((n * .5 + .5).clip(0, 1) * 255).astype(np.uint8)
        rows.append(np.vstack([cv2.resize(q, (400, 400)) for q in (cut, np.dstack([g] * 3), nn)]))
    Image.fromarray(np.hstack(rows)).save(f"{a.outdir}/qa_sheet.png")


if __name__ == "__main__":
    main()

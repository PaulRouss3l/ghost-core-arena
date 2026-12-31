#!/usr/bin/env python3
"""Step 2b - AI depth + normals from the upscaled sprite (MoGe-2, local weights).

A narrow field of view is forced: the sprite is an orthographic top view.
Output: geometry.npz (depth, normal; image axes, normal.z towards viewer) + previews.

Run with the ComfyUI venv python.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--comfy", required=True, help="ComfyUI root")
    p.add_argument("--indir", default="output/step2/2a_upscale")
    p.add_argument("--outdir", default="output/step2/2b_geometry")
    p.add_argument("--fov", type=float, default=12.0)
    p.add_argument("--tiles", type=int, default=0, help="N columns of zoomed crops for fine normals (0 = off)")
    a = p.parse_args()
    sys.argv = sys.argv[:1]
    sys.path.insert(0, os.path.abspath(a.comfy))
    import comfy.model_management as mm
    import comfy.utils
    import torch
    from comfy.ldm.moge.model import MoGeModel

    os.makedirs(a.outdir, exist_ok=True)
    rgb = np.asarray(Image.open(f"{a.indir}/color_8x.png")).astype(np.float32) / 255
    alpha = np.asarray(Image.open(f"{a.indir}/alpha_8x.png")).astype(np.float32)[..., None] / 255
    comp = rgb * alpha + 0.5 * (1 - alpha)

    sd = comfy.utils.load_torch_file(
        f"{a.comfy}/models/geometry_estimation/moge_2_vitl_normal_fp16.safetensors", safe_load=True)
    m = MoGeModel(sd)
    mm.load_model_gpu(m.patcher)
    x = torch.from_numpy(comp).permute(2, 0, 1)[None].to(m.load_device, m.dtype)
    with torch.inference_mode():
        r = m.infer(x, resolution_level=9, fov_x=a.fov, force_projection=True,
                    apply_mask=False, apply_metric_scale=False)
    if a.tiles:
        # zoomed overlapping crops: much finer normals than one global pass
        H, W = comp.shape[:2]
        tw, th = W // 2, W // 2
        acc, ws = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 1), np.float32)
        win = np.outer(np.hanning(th + 2)[1:-1], np.hanning(tw + 2)[1:-1]).astype(np.float32)[..., None] + 1e-3
        rows = max(a.tiles + 1, int(np.ceil((H - th) / (.6 * th))) + 1)       # long ships need more rows
        for y in np.linspace(0, H - th, rows).astype(int):
            for xx in np.linspace(0, W - tw, a.tiles).astype(int):
                c = torch.from_numpy(comp[y:y + th, xx:xx + tw]).permute(2, 0, 1)[None].to(m.load_device, m.dtype)
                c = torch.nn.functional.interpolate(c, scale_factor=2, mode="bicubic").clamp(0, 1)
                with torch.inference_mode():
                    q = m.infer(c, resolution_level=9, fov_x=a.fov, force_projection=True,
                                apply_mask=False, apply_metric_scale=False)["normal"]
                q = torch.nn.functional.interpolate(q.float().permute(0, 3, 1, 2), size=(th, tw), mode="area")
                q = q[0].permute(1, 2, 0).cpu().numpy() * np.array([1, 1, -1], np.float32)
                acc[y:y + th, xx:xx + tw] += q * win
                ws[y:y + th, xx:xx + tw] += win
        fine = acc / ws
        fine /= np.maximum(np.linalg.norm(fine, axis=2, keepdims=True), 1e-6)
        np.savez_compressed(f"{a.outdir}/normal_fine.npz", normal=fine.astype(np.float16))
        Image.fromarray(((fine * .5 + .5).clip(0, 1) * 255 * (alpha > .5)).astype(np.uint8)).save(
            f"{a.outdir}/normal_fine_preview.png")
    depth = r["depth"][0].float().cpu().numpy()
    n = r["normal"][0].float().cpu().numpy()
    n = n * np.array([1, 1, -1], np.float32)      # OpenCV camera -> z towards viewer
    np.savez_compressed(f"{a.outdir}/geometry.npz", depth=depth, normal=n)

    on = alpha[..., 0] > 0.5
    lo, hi = np.percentile(depth[on], [1, 99])
    d = np.clip((hi - depth) / (hi - lo), 0, 1) * on      # white = close = high
    Image.fromarray((d * 255).astype(np.uint8)).save(f"{a.outdir}/depth_preview.png")
    Image.fromarray(((n * .5 + .5).clip(0, 1) * 255 * on[..., None]).astype(np.uint8)).save(
        f"{a.outdir}/normal_preview.png")
    print("depth range", lo, hi, "mean normal", n[on].mean(0))


if __name__ == "__main__":
    main()

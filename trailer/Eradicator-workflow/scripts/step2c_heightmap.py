#!/usr/bin/env python3
"""Step 2c - Fuse all height cues into one height map (units: sprite pixels).

height = edge + chamfer + gentle crown    (global volume)
       + high-passed MoGe depth, flattened into plates (rims, girders, pipes)
       then parts.json REPLACES the relief locally (clean circles and cylinders)

The high-passed game normal map is saved apart (detail_16bit.png) and used as
shader bump: as geometry it makes the armour look melted.

Run with the ComfyUI venv python (cv2, scipy).
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from skimage.restoration import denoise_tv_chambolle

S = 8  # upscale factor


def masked_blur(z, m, sigma):
    """Gaussian blur that ignores everything outside the silhouette."""
    m = m.astype(np.float32)
    return cv2.GaussianBlur(z * m, (0, 0), sigma) / np.maximum(cv2.GaussianBlur(m, (0, 0), sigma), 1e-4)


def integrate_normals(n, mask):
    """Least-squares height from normals, inside the mask only (no FFT wrap-around).

    Game map: +R = right, +G = down the image, so dz/dcol = -nx/nz, dz/drow = -ny/nz.
    """
    nz = np.maximum(n[..., 2], 0.25)
    gx, gy = -n[..., 0] / nz, -n[..., 1] / nz
    idx = -np.ones(mask.shape, int)
    idx[mask] = np.arange(mask.sum())
    r, c, v, b = [], [], [], []
    k = 0
    for g, s0, s1 in ((gx, np.s_[:, :-1], np.s_[:, 1:]), (gy, np.s_[:-1], np.s_[1:])):
        ok = mask[s0] & mask[s1]
        i0, i1 = idx[s0][ok], idx[s1][ok]
        e = np.arange(k, k + len(i0))
        r += [e, e]
        c += [i0, i1]
        v += [-np.ones(len(e)), np.ones(len(e))]
        b.append(((g[s0] + g[s1]) / 2)[ok])
        k += len(e)
    N = mask.sum()
    A = coo_matrix((np.concatenate(v), (np.concatenate(r), np.concatenate(c))), (k, N)).tocsr()
    reg = coo_matrix((np.full(N, 1e-6), (range(N), range(N))), (N, N))
    z = np.zeros(mask.shape, np.float32)
    z[mask] = spsolve((A.T @ A + reg).tocsc(), A.T @ np.concatenate(b))
    return z


def integrate_fine(n, mask):
    """FFT least squares on a mirrored domain, for the full resolution MoGe normals.

    Returns sprite pixels. Note the minus sign: Z = -i (wx Gx + wy Gy) / |w|^2.
    """
    nz = np.maximum(n[..., 2], 0.3)
    gx, gy = -n[..., 0] / nz * mask, -n[..., 1] / nz * mask
    gx = np.block([[gx, -gx[:, ::-1]], [gx[::-1], -gx[::-1, ::-1]]])
    gy = np.block([[gy, gy[:, ::-1]], [-gy[::-1], -gy[::-1, ::-1]]])
    wy, wx = np.meshgrid(*(2 * np.pi * np.fft.fftfreq(k) for k in gx.shape), indexing="ij")
    w2 = wx ** 2 + wy ** 2
    w2[0, 0] = 1
    z = np.fft.ifft2(-1j * (wx * np.fft.fft2(gx) + wy * np.fft.fft2(gy)) / w2).real
    return z[:n.shape[0], :n.shape[1]].astype(np.float32) / S


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def underside(parts, h, base, X, Y, belly):
    """Signed height of the underside: a flatter mirror of the top."""
    b = -belly * np.maximum(base + 0.6 * (h - base), 1.0)
    guns = np.zeros_like(b)  # 1 where a gun must stay single when the hull is mirrored
    for q in parts["capsule"]:
        if "bottom" not in q:
            continue
        p0, p1 = np.array(q["p0"]), np.array(q["p1"])
        d = p1 - p0
        t = np.clip(((X - p0[0]) * d[0] + (Y - p0[1]) * d[1]) / (d @ d), 0, 1)
        dist = np.hypot(X - p0[0] - t * d[0], Y - p0[1] - t * d[1]) / (q["r"] + 1.5)
        k = smoothstep((1.0 - dist) / 0.12)
        b = b * (1 - k) + q["bottom"] * k
        if q["name"].startswith("gun"):
            guns = np.maximum(guns, k)
    return np.minimum(b, h - 1.0), guns


def apply_parts(parts, relief, base, X, Y):
    """Replace the relief around each part by a clean analytic profile."""
    def level(c, r):
        near = np.hypot(X - c[0], Y - c[1]) < r
        return float(np.median((base + relief)[near & (base > 0)]))

    h = base + relief
    for q in parts["ring"]:
        t = np.hypot(X - q["c"][0], Y - q["c"][1]) / q["r"]
        z = level(q["c"], q["r"] * 1.3) + q["rim"] - (q["rim"] + q["sink"]) * smoothstep((0.84 - t) / 0.07)
        k = smoothstep((1.10 - t) / 0.07)
        h = h * (1 - k) + z * k
    for q in parts["dome"]:
        t2 = ((X - q["c"][0]) / q["r"][0]) ** 2 + ((Y - q["c"][1]) / q["r"][1]) ** 2
        z = level(q["c"], min(q["r"])) + q["h"] * np.sqrt(np.clip(1 - t2, 0, 1)) + 0.35 * relief
        k = smoothstep((1.0 - np.sqrt(t2)) / 0.12)
        h = h * (1 - k) + np.maximum(h, z) * k
    for q in parts["capsule"]:
        p0, p1 = np.array(q["p0"]), np.array(q["p1"])
        d = p1 - p0
        t = np.clip(((X - p0[0]) * d[0] + (Y - p0[1]) * d[1]) / (d @ d), 0, 1)
        dist = np.hypot(X - p0[0] - t * d[0], Y - p0[1] - t * d[1]) / q["r"]
        z = q["z"] + q["r"] * q.get("round", 1.0) * (np.sqrt(np.clip(1 - dist ** 2, 0, 1)) - 1)
        k = smoothstep((1.0 - dist) / 0.10)
        h = h * (1 - k) + z * k
    return h


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--normal", default="reference/eradicator_base_normal.png")
    p.add_argument("--parts", default="scripts/parts.json")
    p.add_argument("--root", default="output/step2")
    p.add_argument("--edge", type=float, default=6.0, help="half thickness at the outline")
    p.add_argument("--chamfer", type=float, default=4.0, help="chamfer height")
    p.add_argument("--chamfer-width", type=float, default=4.5)
    p.add_argument("--crown", type=float, default=4.0, help="extra height far from the outline")
    p.add_argument("--radius", type=float, default=32.0, help="distance over which the crown rises")
    p.add_argument("--structure", type=float, default=1.15, help="MoGe relief gain")
    p.add_argument("--structure-sigma", type=float, default=14.0)
    p.add_argument("--flatten", type=float, default=0.35, help="TV weight, higher = flatter plates")
    p.add_argument("--belly", type=float, default=0.6, help="underside height relative to top")
    p.add_argument("--detail-sigma", type=float, default=2.5)
    p.add_argument("--fine", type=float, default=0.6, help="HD variant: gain of the fine relief")
    p.add_argument("--fine-sigma", type=float, default=2.0)
    p.add_argument("--fov", type=float, default=12.0, help="must match step2b")
    p.add_argument("--flank", type=float, default=0.0, help="save the height found this far from the outline, for step2d --flank (sprite px)")
    p.add_argument("--shell", type=float, default=0.0, help="clean ship: share of the fine relief removed on the bright smooth armour")
    p.add_argument("--seams", type=float, default=0.0, help="clean ship: depth of the panel lines engraved in that armour, sprite px")
    a = p.parse_args()
    out = f"{a.root}/2c_heightmap"
    os.makedirs(out, exist_ok=True)

    alpha = np.asarray(Image.open(f"{a.root}/2a_upscale/alpha_8x.png")).astype(np.float32) / 255
    mask = alpha > 0.5
    H, W = mask.shape
    Y, X = (np.mgrid[0:H, 0:W].astype(np.float32) + 0.5) / S

    # 1. global volume: straight chamfer near the outline, then a soft crown
    d = ndimage.distance_transform_edt(mask).astype(np.float32) / S
    soft = masked_blur(d, mask, 0.6 * S)
    t = np.clip(d / a.radius, 0, 1)
    base = (a.edge + a.chamfer * np.clip(soft / a.chamfer_width, 0, 1)
            + a.crown * masked_blur(smoothstep(t), mask, 3.0 * S)) * mask

    # 2. MoGe structure, depth converted to sprite pixels
    depth = np.load(f"{a.root}/2b_geometry/geometry.npz")["depth"]
    depth = np.where(np.isfinite(depth) & mask, depth, np.median(depth[mask]))
    px_per_unit = (W / S) / (2 * np.median(depth[mask]) * np.tan(np.radians(a.fov / 2)))
    z = -depth * px_per_unit
    structure = z - masked_blur(z, mask, a.structure_sigma * S)
    structure = a.structure * 5 * np.tanh(structure / 5)
    small = cv2.resize(structure * mask, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    small = denoise_tv_chambolle(small, weight=a.flatten, eps=1e-5, max_num_iter=400)
    structure = cv2.resize(small.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)

    # 3. fine detail from the game normal map
    nm = np.asarray(Image.open(a.normal).convert("RGBA")).astype(np.float32)
    m0 = nm[..., 3] > 128
    z = integrate_normals(nm[..., :3] / 127.5 - 1, m0)
    z -= masked_blur(z, m0, a.detail_sigma)
    detail = np.clip(cv2.resize(z * m0, (W, H), interpolation=cv2.INTER_CUBIC), -2, 2)

    fine_geo = 0
    fine = f"{a.root}/2b_geometry/normal_fine.npz"
    if os.path.exists(fine):
        # HD variant: MoGe normals of the redrawn texture replace the game normal map
        z = integrate_fine(np.load(fine)["normal"].astype(np.float32), mask)
        fine_geo = a.fine * 2.5 * np.tanh((z - masked_blur(z, mask, a.fine_sigma * S)) / 2.5)
        detail = np.clip(2 * (z - masked_blur(z, mask, 0.8 * S)), -2, 2)
        fine_geo = fine_geo * smoothstep(d / 2.0) * mask
        print("fine geometry", np.percentile(fine_geo[mask], [1, 99]).round(2), "px")

    # 4. manual parts
    relief = smoothstep(d / 2.0) * structure
    h = apply_parts(json.load(open(a.parts)), relief, base, X, Y)
    parts = h - base - relief
    if np.ndim(fine_geo):  # keep the barbette rims perfectly round
        for q in json.load(open(a.parts))["ring"]:
            t = np.hypot(X - q["c"][0], Y - q["c"][1]) / q["r"]
            fine_geo = fine_geo * (1 - smoothstep((t - 0.72) / 0.08) * smoothstep((1.25 - t) / 0.12))
    if a.shell or a.seams:
        # smooth armour = bright areas once the thin dark lines are closed
        lum = cv2.cvtColor(cv2.imread(f"{a.root}/2a_upscale/color_8x.png"), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
        closed = cv2.morphologyEx(lum, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
        shell = cv2.morphologyEx(smoothstep((closed - 0.50) / 0.10), cv2.MORPH_OPEN, np.ones((17, 17)))
        shell = cv2.GaussianBlur(shell, (0, 0), 3) * mask
        line = smoothstep((cv2.GaussianBlur(closed, (0, 0), 2) - cv2.GaussianBlur(lum, (0, 0), 0.8) - 0.10) / 0.18)
        line = cv2.GaussianBlur(line, (0, 0), 0.8) * smoothstep((shell - 0.5) / 0.4)
        fine_geo = fine_geo * (1 - a.shell * shell) - a.seams * line
        detail = detail * (1 - a.shell * shell) - np.minimum(line, 1) * 0.8
        Image.fromarray((np.dstack([shell, line, mask]).clip(0, 1) * 255).astype(np.uint8)).save(f"{out}/shell.png")
        print("shell share", round(float(shell[mask].mean()), 2), "seam share", round(float(line[mask].mean()), 3))
    h = h + fine_geo
    h = np.maximum(h, 1.0) * mask
    Image.fromarray(((detail * mask / 4 + 0.5) * 65535).astype(np.uint16)).save(f"{out}/detail_16bit.png")
    bottom, guns = underside(json.load(open(a.parts)), h, base, X, Y, a.belly)
    extra = {}
    if a.flank:
        # height of the hull just inside the flank, carried outwards to the outline
        lowered = masked_blur(h, d >= a.flank, 1.5 * S)
        i = ndimage.distance_transform_edt(d < a.flank, return_distances=False, return_indices=True)
        extra["flank"] = masked_blur(lowered[tuple(i)], mask, 1.5 * S).astype(np.float32)
    np.savez_compressed(f"{out}/height.npz", **extra, height=h.astype(np.float32),
                        bottom=bottom.astype(np.float32),
                        guns=guns.astype(np.float32), dist=soft.astype(np.float32), mask=mask)
    Image.fromarray((h / h.max() * 65535).astype(np.uint16)).save(f"{out}/height_16bit.png")

    layers = [base * mask, structure * mask, detail * mask, parts * mask, h]
    sheet = []
    for q in layers:
        lo, hi = np.percentile(q[mask], [0.5, 99.5])
        sheet.append(cv2.resize((np.clip((q - lo) / (hi - lo + 1e-6), 0, 1) * mask * 255).astype(np.uint8), (W // 3, H // 3)))
    Image.fromarray(np.hstack(sheet)).save(f"{out}/layers_preview.png")
    for name, q in zip(("base", "structure", "detail", "parts", "TOTAL"), layers):
        print(f"{name:10s} {q[mask].min():6.2f} .. {q[mask].max():6.2f} px")


if __name__ == "__main__":
    main()

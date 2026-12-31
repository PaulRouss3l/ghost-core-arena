#!/usr/bin/env python3
"""Step 8c - Split each weapon into solid pieces and write their PBR textures.

A barrel seen from above hides what is below it. It becomes its own piece, and the
height and colour of the body are filled in underneath.
Output per piece: {weapon}__{piece}.npz (top, bottom, mask; sprite px) and _color / _orm / _side .png

Run with the ComfyUI venv python (cv2, scipy).
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

N = 1024


def spread(img, ok):
    """Fill everything outside `ok` with the nearest valid value."""
    i = ndimage.distance_transform_edt(~ok, return_distances=False, return_indices=True)
    return img[tuple(i)]


def cut_part(h, mask, q):
    """Pixels connected to the seed without crossing a depth jump."""
    x0, y0, x1, y1 = (int(v * N) for v in q["box"])
    sx, sy = (int(v * N) for v in q["seed"])
    ok = mask & (h > q["min_h"] * h[sy, sx])
    ok[:y0] = ok[y1:] = False
    ok[:, :x0] = ok[:, x1:] = False
    ok = cv2.morphologyEx(ok.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7)))
    _, lab = cv2.connectedComponents(ok, connectivity=4)
    assert lab[sy, sx], q["name"]
    return lab == lab[sy, sx]


def underside(top, mask, unit, thin=0.6):
    """Mirror the top around the axis of the piece: crest height minus local radius."""
    d = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5) / unit
    k = 2 * int(3 * unit) + 1
    rad = cv2.blur(cv2.dilate(d.astype(np.float32), np.ones((k, k))), (k, k))
    crest = np.where(mask, top, -99).astype(np.float32)
    crest = cv2.dilate(crest, np.ones((k, k)))
    crest = cv2.blur(spread(crest, mask), (k, k))
    return np.minimum(2 * (crest - np.minimum(rad, 3.5)) - top, top - thin)


def turned(h, mask, unit, q):
    """True round section on a straight horizontal axis; MoGe only adds the small relief (ribs, rings)."""
    y = np.nonzero(mask.any(1))[0]
    x0, x1 = mask[y].argmax(1), N - 1 - mask[y][:, ::-1].argmax(1)
    mid = np.median((x0 + x1) / 2)
    half = ndimage.gaussian_filter1d(ndimage.median_filter((x1 - x0 + 1) / 2, 9), 2, mode="nearest")
    w = np.zeros(N)
    w[y] = np.minimum(half, q.get("r", 99) * unit)
    w = np.maximum(w, 1)[:, None]
    z = np.sqrt(np.clip(w ** 2 - (np.arange(N)[None] - mid) ** 2, 0, None)) / unit
    k = mask.astype(np.float32)
    low = cv2.GaussianBlur(h * k, (0, 0), 12) / np.maximum(cv2.GaussianBlur(k, (0, 0), 12), 1e-3)
    core = np.clip(cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5) / 12, 0, 1)
    z = np.maximum(np.minimum(z, q.get("flat", 99)) + np.clip(h - low, -.35, .35) * core * q.get("relief", 1), q.get("edge", .15))
    axis = q["z"] - float((w / unit).max())
    return axis + z, axis - z


def pbr(rgb, amount=1):
    """occlusion-free ORM guess: grey = bare steel, orange = copper / gold, the rest = paint."""
    f = cv2.GaussianBlur(rgb, (0, 0), 2).astype(np.float32) / 255
    hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    s = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)
    steel = (1 - s(sat, .10, .20)) * s(val, .12, .3) * (1 - s(val, .80, .9))
    copper = s(sat, .30, .42) * ((hue > 8) & (hue < 38)) * s(val, .2, .35)
    metal = np.maximum(steel, 0.8 * copper)
    metal *= 0.6 * amount      # space is black: pure metal would only reflect darkness
    rough = 0.52 - 0.12 * metal + 0.3 * (1 - s(val, .08, .3))
    return np.dstack([np.ones_like(metal), rough, metal])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--spec", default="scripts/weapons.json")
    p.add_argument("--parts", default="scripts/weapon_parts.json")
    p.add_argument("--indir", default="output/step8/8b_depth")
    p.add_argument("--redraw", default="output/step8/8a_redraw")
    p.add_argument("--outdir", default="output/step8/8c_parts")
    a = p.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    parts = json.load(open(a.parts))
    yy, xx = np.mgrid[:N, :N]
    sheet = []
    for name in json.load(open(a.spec))["weapons"]:
        q = parts[name]
        unit = N / (2 * json.load(open(f"{a.redraw}/{name}.json"))["half_px"])      # image px per sprite px
        z = np.load(f"{a.indir}/{name}.npz")
        rgb = np.asarray(Image.open(f"{a.indir}/{name}_rgba.png"))[..., :3]
        mask = z["mask"]
        inner = cv2.erode(mask.astype(np.uint8), np.ones((9, 9))) > 0        # the outline is mixed with the floor
        h = spread(np.maximum(z["height"], 0.3), inner)
        color = spread(rgb, inner)
        taken = np.zeros_like(mask)
        pieces = []
        for w in q["parts"]:
            m = cut_part(h, mask, w)
            core = cv2.erode(m.astype(np.uint8), np.ones((7, 7))) > 0
            top = spread(h, core)
            top, bot = turned(top, m, unit, w)
            pieces.append((w["name"], top, bot, m, spread(rgb, core)))
            taken |= m
        # body: remove the pieces, fill below from the surroundings
        hole = cv2.dilate(taken.astype(np.uint8), np.ones((19, 19))) > 0
        r = np.hypot(xx - N / 2, yy - N / 2) / unit
        body = mask & ~(taken & (r > q["socket"]))
        body[:int(q.get("body_y", 0) * N)] = False
        body = cv2.morphologyEx(body.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9)))
        _, lab, st, _ = cv2.connectedComponentsWithStats(body)
        body = np.isin(lab, [i for i in range(1, len(st)) if st[i, 4] > 1500])
        keep = mask & ~hole
        hb = spread(h, keep)
        soft = cv2.GaussianBlur(hb, (0, 0), 14)
        hb = np.where(hole, soft, hb) * q["scale"]
        if taken.any():
            small = cv2.inpaint(cv2.resize(color, (256, 256)), cv2.resize(hole.astype(np.uint8), (256, 256)), 5, cv2.INPAINT_TELEA)
            cb = np.where(hole[..., None], np.array(q["fill"]) if "fill" in q else cv2.resize(small, (N, N)), color).astype(np.uint8)
        else:
            cb = color
        if "axis" in q:         # seen from below too: nothing hangs under this height
            hb = np.maximum(hb, q["axis"])
        deep = q.get("deep", -4.0)
        k = np.clip((r - q["socket"]) / 0.8, 0, 1)
        bot = np.minimum(deep * (1 - k) + np.maximum(underside(hb, body, unit), 0.2) * k, hb - 0.6)
        if "axis" in q:         # the underside is the soft mirror of the top
            k = body.astype(np.float32)
            soft = cv2.GaussianBlur(hb.astype(np.float32) * k, (0, 0), 8) / np.maximum(cv2.GaussianBlur(k, (0, 0), 8), 1e-3)
            bot = np.minimum(2 * q["axis"] - soft, hb - 0.8)
        pieces.insert(0, ("body", hb, bot, body, cb))
        for pn, top, bot, m, col in pieces:
            col = np.clip(col * np.array(q.get("tint", (1, 1, 1)) if pn == "body" else (1, 1, 1)), 0, 255)
            f = f"{a.outdir}/{name}__{pn}"
            np.savez_compressed(f + ".npz", top=top.astype(np.float32), bottom=bot.astype(np.float32), mask=m, unit=unit)
            Image.fromarray(col.astype(np.uint8)).save(f + "_color.png")
            # steep faces have no picture of their own: they read a blurred one
            wide = cv2.GaussianBlur(cv2.medianBlur(col.astype(np.uint8), 31), (0, 0), 16)
            Image.fromarray(wide).resize((256, 256)).save(f + "_side.png")
            if pn == "body" and "side" in q:
                Image.new("RGB", (256, 256), tuple(q["side"])).save(f + "_side.png")
            Image.fromarray((pbr(col.astype(np.uint8), q.get("metal", 1)) * 255).astype(np.uint8)).save(f + "_orm.png")
            print(f"QA {name}/{pn}: top {top[m].min():.1f}..{top[m].max():.1f}  bottom {bot[m].min():.1f}..{bot[m].max():.1f}")
            sheet.append(cv2.resize(np.where(m[..., None], col, (255, 0, 255)).astype(np.uint8), (330, 330)))
    while len(sheet) % 6:
        sheet.append(np.zeros_like(sheet[0]))
    Image.fromarray(np.vstack([np.hstack(sheet[i:i + 6]) for i in range(0, len(sheet), 6)])).save(f"{a.outdir}/qa_sheet.png")


if __name__ == "__main__":
    main()

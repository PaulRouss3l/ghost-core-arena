"""Step 2c - Still images of the logo with a transparent background: full logo, and the helmet alone for an icon.

  blender --background output/step2/2b_logo/logo.blend --python-exit-code 1 --python scripts/step2c_export.py -- --outdir output/step2/2c_export

Writes logo.png, icon.png (1024) and icon_256.png. Never overwrites.
The ink lines and the halo have no alpha of their own: each image is rendered over black, then over white, and the alpha is the
difference between the two.
"""
import argparse
import os
import sys
import tempfile

import bpy
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--outdir", required=True)
p.add_argument("--scale", type=int, default=200)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
out = {n: os.path.abspath(f"{a.outdir}/{n}.png") for n in ("logo", "icon", "icon_256")}
for f in out.values():
    assert not os.path.exists(f), f"exists, not overwritten: {f}"
os.makedirs(a.outdir, exist_ok=True)
sc, D = bpy.context.scene, bpy.data
sc.render.film_transparent, sc.render.resolution_percentage = True, a.scale
sc.render.image_settings.color_mode, sc.render.image_settings.color_depth = "RGB", "16"

# the background is added under the picture, before the ink; no bloom, it would spill from the white
t = sc.compositing_node_group
n, lk = t.nodes, t.links
rl = next(k for k in n if k.type == "R_LAYERS")
next(k for k in n if k.type == "GLARE").inputs["Strength"].default_value = 0
ink = next(l.to_socket for l in lk if l.from_socket == rl.outputs["Image"])
hole = n.new("ShaderNodeMath")
hole.operation, hole.inputs[0].default_value = "SUBTRACT", 1
lk.new(rl.outputs["Alpha"], hole.inputs[1])
back = n.new("ShaderNodeMath")
back.operation = "MULTIPLY"
lk.new(hole.outputs[0], back.inputs[0])
add = n.new("ShaderNodeMix")
add.data_type, add.blend_type, add.inputs["Factor"].default_value = "RGBA", "ADD", 1
lk.new(rl.outputs["Image"], add.inputs["A"])
lk.new(back.outputs[0], add.inputs["B"])
lk.new(add.outputs["Result"], ink)


def picture():
    """RGBA, straight alpha, display values, first row at the bottom"""
    res = []
    for v in (0, 1):
        back.inputs[1].default_value = v
        with tempfile.TemporaryDirectory() as d:
            sc.render.filepath = f"{d}/x.png"
            bpy.ops.render.render(write_still=True)
            im = D.images.load(sc.render.filepath)
            im.colorspace_settings.name = "Non-Color"
            x = np.empty(len(im.pixels), np.float32)
            im.pixels.foreach_get(x)
            res.append(x.reshape(im.size[1], im.size[0], 4)[..., :3])
    alpha = np.clip(1 - (res[1] - res[0]).mean(2), 0, 1)
    alpha[alpha < .004] = 0
    rgb = np.clip(res[0] / np.maximum(alpha, 1e-4)[..., None], 0, 1) * (alpha > 0)[..., None]
    return np.dstack((rgb, alpha)).astype(np.float32)


def crop(x, margin, square=False):
    ys, xs = (np.flatnonzero((x[..., 3] > .02).any(k)) for k in (1, 0))
    h, w = np.ptp(ys) + 1, np.ptp(xs) + 1
    m = int(max(h, w) * margin)
    H, W = (max(h, w) + 2 * m,) * 2 if square else (h + 2 * m, w + 2 * m)
    r = np.zeros((H, W, 4), np.float32)
    r[(H - h) // 2:(H - h) // 2 + h, (W - w) // 2:(W - w) // 2 + w] = x[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
    return r


def save(x, name, size=None):
    im = D.images.new(name, x.shape[1], x.shape[0], alpha=True)
    im.colorspace_settings.name = "sRGB"
    im.pixels.foreach_set(x.ravel())
    if size:
        im.scale(size, size)
    im.filepath_raw, im.file_format = out[name], "PNG"
    im.save()
    print(f"QA {name}: {im.size[0]}x{im.size[1]}, alpha {x[..., 3].min():.2f} to {x[..., 3].max():.2f}, opaque {(x[..., 3] > .99).mean():.0%}, clear {(x[..., 3] == 0).mean():.0%}")


save(crop(picture(), .04), "logo")
for o in ("title", "arena", "line_L", "line_R"):
    D.objects[o].hide_render = True
x = crop(picture(), .04, True)
save(x, "icon", 1024)
save(x, "icon_256", 256)

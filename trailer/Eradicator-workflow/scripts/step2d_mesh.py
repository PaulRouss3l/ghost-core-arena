"""Step 2d - Closed hull mesh from the height map, textured with the 8x sprite.

  blender --background --python scripts/step2d_mesh.py -- [options]

1 Blender unit = 160 sprite pixels, bow = +Y, same scale/origin as the older
eradicator.blend. Every edge of the hull is real geometry: no modifier needed.
"""
import argparse
import os
import sys

import bpy
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--root", default="output/step2")
p.add_argument("--step", type=int, default=2, help="8x pixels per grid cell (lower = denser)")
p.add_argument("--mirror", action="store_true", help="underside = exact mirror of the top")
p.add_argument("--plane", type=float, default=2.0, help="mirror plane height, sprite px (higher = thinner hull)")
p.add_argument("--mirror-guns", action="store_true", help="also mirror the bow guns (thicker barrels)")
p.add_argument("--round", type=float, default=0.0, help="edge rounding radius, sprite px (0 = vertical panelled wall)")
p.add_argument("--smooth", type=int, default=60, help="edge smoothing passes, with --round")
p.add_argument("--relax", type=int, default=40, help="edge quad relaxation passes, with --round")
p.add_argument("--cliff", type=int, default=0, help="smoothing passes on steep faces, with --round")
p.add_argument("--flank", type=float, default=0.0, help="width of a full, convex flank along the outline, sprite px; needs step2c --flank")
p.add_argument("--name", default="eradicator_relief", help="output .blend name")
p.add_argument("--color", default="color_8x", help="hull texture in 2a_upscale (HD: color_16x)")
p.add_argument("--rows", type=int, default=4, help="rows of faces on the outline wall")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
root = os.path.abspath(a.root)
out = f"{root}/2d_mesh"
os.makedirs(out, exist_ok=True)
S, PX = 8, 1 / 160

f = np.load(f"{root}/2c_heightmap/height.npz")
height, bottom, mask = f["height"], f["bottom"], f["mask"]
H, W = mask.shape
if a.mirror:
    flip = 2 * a.plane - height
    bottom = flip if a.mirror_guns else flip * (1 - f["guns"]) + bottom * f["guns"]
    bottom = np.minimum(bottom, height - 1.0)  # keep 1 px of matter in the deepest recesses
if a.round:
    # elliptical roll-off of both faces towards their mid surface; guns get a small radius
    dist = np.where(mask, f["dist"], 0)
    r = a.round * (1 - f["guns"]) + min(a.round, 1.5) * f["guns"]
    k = np.sqrt(np.clip(1 - (1 - np.clip(dist / r, 0, 1)) ** 2, 0.002, 1))
    mid, half = (height + bottom) / 2, (height - bottom) / 2
    half = half * k
    if a.flank:
        # no thin lip: the section is at least a quarter of an ellipse as high as the hull behind it
        t = np.clip(dist / a.flank, 0, 1)
        full = np.maximum(f["flank"] - a.plane, 1) * .80 * np.sqrt(np.clip(1 - (1 - t) ** 2, .002, 1))
        half = np.where(t < 1, np.maximum(half, full * (1 - f["guns"])), half)
    height, bottom = mid + half, mid - half
cells = mask[a.step // 2::a.step, a.step // 2::a.step]
ch, cw = cells.shape
vid = -np.ones((ch + 1, cw + 1), int)
use = np.zeros_like(vid, bool)
for dy in (0, 1):
    for dx in (0, 1):
        use[dy:ch + dy, dx:cw + dx] |= cells
vid[use] = np.arange(use.sum())
n = int(use.sum())
gy, gx = np.nonzero(use)
cy, cx = np.nonzero(cells)
# counter-clockwise seen from above
top = np.stack([vid[cy, cx], vid[cy + 1, cx], vid[cy + 1, cx + 1], vid[cy, cx + 1]], 1)

# outline edges = directed edges without an opposite twin
e = np.concatenate([top[:, [i, (i + 1) % 4]] for i in range(4)])
key, twin = e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0]
rim = e[~np.isin(key, twin)]

# relax the outline to remove the pixel staircase
xy = np.stack([gx, gy], 1).astype(np.float64) * a.step
for _ in range(10):
    acc, cnt = np.zeros_like(xy), np.zeros(n)
    for i, j in ((0, 1), (1, 0)):
        np.add.at(acc, rim[:, i], xy[rim[:, j]])
        np.add.at(cnt, rim[:, i], 1)
    b = cnt > 0
    xy[b] = 0.5 * xy[b] + 0.5 * acc[b] / cnt[b, None]


def sample(img, reduce, empty):
    """Value at grid vertices; outline ones may fall just outside the mask."""
    img = np.where(mask, img, empty)
    off = (a.step // 2 - a.step, a.step // 2)  # centres of the adjacent cells
    q = [img[np.clip(gy * a.step + dy, 0, H - 1), np.clip(gx * a.step + dx, 0, W - 1)]
         for dy in off for dx in off]
    return reduce(np.array(q), 0)


zt = sample(height, np.max, -1e3)
zb = sample(bottom, np.min, 1e3)
if a.round:  # outline vertices sit on the mid surface: no vertical wall
    rv0 = np.unique(rim)
    m = (zt[rv0] + zb[rv0]) / 2
    zt[rv0], zb[rv0] = m + 0.1 * (zt[rv0] - m), m + 0.1 * (zb[rv0] - m)
assert zt.min() > -100 and zb.max() < 100 and (zt > zb).all()
X = (xy[:, 0] / S - W / S / 2) * PX
Y = (H / S / 2 - xy[:, 1] / S) * PX

# wall: extra vertex rows between top and bottom outline
rv = np.unique(rim)
ri = -np.ones(n, int)
ri[rv] = np.arange(len(rv))
rowsV, rowsI = [], [np.arange(n)]
for k in range(1, a.rows):
    t = k / a.rows
    rowsV.append(np.stack([X[rv], Y[rv], (zt[rv] * (1 - t) + zb[rv] * t) * PX], 1))
    ids = -np.ones(n, int)
    ids[rv] = 2 * n + (k - 1) * len(rv) + np.arange(len(rv))
    rowsI.append(ids)
rowsI.append(np.arange(n) + n)
walls = [np.stack([rowsI[k][rim[:, 1]], rowsI[k][rim[:, 0]], rowsI[k + 1][rim[:, 0]], rowsI[k + 1][rim[:, 1]]], 1)
         for k in range(a.rows)]

co = np.concatenate([np.stack([X, Y, zt * PX], 1), np.stack([X, Y, zb * PX], 1)] + rowsV)
faces = np.concatenate([top, top[:, ::-1] + n] + walls)

# wall UVs: u = length along the outline, v = height, both in Blender units
nxt = dict(rim.tolist())
arc, seen = np.zeros(n), set()
arc_end = {}
for s0 in nxt:
    if s0 in seen:
        continue
    v, u = s0, 0.0
    while v not in seen:
        seen.add(v)
        arc[v] = u
        w = nxt[v]
        u += float(np.hypot(X[w] - X[v], Y[w] - Y[v]))
        arc_end[v] = u
        v = w
zone = np.concatenate([np.zeros(len(top), int), np.ones(len(top), int), np.full(len(rim) * a.rows, 2)])

# smoothing must happen before the mesh is created from co
tx, ty = co[:, 0].copy(), co[:, 1].copy()
if a.round:
    # the sprite has a dark outline: near the edge, read the texture a bit further inside
    gd = np.stack(np.gradient(dist.astype(np.float32)))
    gd /= np.maximum(np.hypot(*gd), 1e-6)
    iy, ix = np.clip(gy * a.step, 0, H - 1), np.clip(gx * a.step, 0, W - 1)
    push = 2.0 * np.clip(1 - dist[iy, ix] / 4, 0, 1) * PX
    sx, sy = gd[1][iy, ix] * push, -gd[0][iy, ix] * push
    rows = a.rows - 1
    tx += np.concatenate([sx, sx, np.tile(sx[rv], rows)])
    ty += np.concatenate([sy, sy, np.tile(sy[rv], rows)])
if a.round:
    # Taubin smoothing (no shrinkage): strong around the edge, light elsewhere
    ed = np.sort(np.concatenate([faces[:, [i, (i + 1) % 4]] for i in range(4)]), 1)
    ed = np.unique(ed[:, 0].astype(np.int64) * len(co) + ed[:, 1])
    ea, eb = ed // len(co), ed % len(co)
    deg = np.bincount(ea, minlength=len(co)) + np.bincount(eb, minlength=len(co))

    def lap(q):
        return np.stack([(np.bincount(ea, q[eb, c], len(co)) + np.bincount(eb, q[ea, c], len(co))) / deg - q[:, c]
                         for c in range(q.shape[1])], 1)

    near = np.clip(2 - dist[iy, ix] / 1.5, 0, 1)
    near = np.concatenate([near, near, np.ones(rows * len(rv))])[:, None]
    tex_xy = np.stack([tx, ty], 1)
    wide = np.clip(2 - dist[iy, ix] / 3, 0, 1)
    wide = np.concatenate([wide, wide, np.ones(rows * len(rv))])[:, None]
    for it in range(a.smooth):
        w = 1.0 if it < 6 else near
        co += 0.50 * w * lap(co)
        co -= 0.52 * w * lap(co)
        tex_xy += 0.5 * wide * lap(tex_xy)
    # plain Laplacian: evens out the stretched edge quads, which cast comb-like shadows
    body = 1 - f["guns"][iy, ix]
    body = near * np.concatenate([body, body, np.tile(body[rv], rows)])[:, None]
    for it in range(a.relax):
        co += 0.5 * body * lap(co)
        tex_xy += 0.5 * body * lap(tex_xy)
    # cliffs (barbettes, gun wells) follow the pixel grid: smooth only the steep zones
    if a.cliff:
        drop = np.abs(co[ea, 2] - co[eb, 2]) / PX
        steep = np.zeros(len(co))
        np.maximum.at(steep, ea, drop)
        np.maximum.at(steep, eb, drop)
        steep = np.clip((steep - 0.25) / 0.35, 0, 1)[:, None]
        for it in range(3):  # include the vertices right above and below
            steep = np.maximum(steep, np.clip(steep + 1.5 * lap(steep), 0, 1))
        for it in range(a.cliff):
            co += 0.5 * steep * lap(co)
            tex_xy += 0.5 * steep * lap(tex_xy)
        print("cliff vertices", round(float((steep > 0.5).mean()), 3))
    tx, ty = tex_xy.T

bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("eradicator")
me.from_pydata(co, [], faces)
me.update()
uv = np.stack([tx / PX / (W / S) + 0.5, ty / PX / (H / S) + 0.5], 1)
me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[faces.ravel()].ravel().astype(np.float32))
wall_uv = np.zeros((faces.size, 2), np.float32)
u0, u1 = arc[rim[:, 0]], np.array([arc_end[v] for v in rim[:, 0]])
wu = np.tile(np.stack([u1, u0, u0, u1], 1), (a.rows, 1)).ravel()
start = 8 * len(top)
wall_uv[start:, 0] = wu
wall_uv[start:, 1] = co[faces[2 * len(top):].ravel(), 2]
me.uv_layers.new(name="WallUV").data.foreach_set("uv", wall_uv.ravel())
me.uv_layers.active_index = 0
me.shade_smooth()
me.set_sharp_from_angle(angle=np.radians(40))
ob = bpy.data.objects.new("eradicator", me)
bpy.context.scene.collection.objects.link(ob)
ob.cycles.shadow_terminator_geometry_offset = 0.1


def material(name, tint, plating):
    """Sprite texture on top and belly, armour panels tinted by the sprite on walls."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N["Principled BSDF"]
    img = bpy.data.images.load(f"{root}/2a_upscale/{'color_blur_8x' if plating else a.color}.png", check_existing=True)
    tex = N.new("ShaderNodeTexImage")
    tex.image = img
    col = tex.outputs["Color"]
    if plating:
        uvw, br, bp = N.new("ShaderNodeUVMap"), N.new("ShaderNodeTexBrick"), N.new("ShaderNodeBump")
        uvw.uv_map = "WallUV"
        br.offset, br.squash, br.squash_frequency = 0.0, 0.45, 2
        for k, v in (("Scale", 1), ("Brick Width", 0.13), ("Row Height", 0.034), ("Mortar Size", 0.0009),
                     ("Mortar Smooth", 0.2), ("Bias", 0)):
            br.inputs[k].default_value = v
        br.inputs["Color1"].default_value = (1.35, 1.32, 1.3, 1)
        br.inputs["Color2"].default_value = (1.0, 1.0, 1.03, 1)
        br.inputs["Mortar"].default_value = (0.4, 0.4, 0.42, 1)
        L.new(uvw.outputs["UV"], br.inputs["Vector"])
        mx = N.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1
        L.new(col, mx.inputs["A"])
        L.new(br.outputs["Color"], mx.inputs["B"])
        col = mx.outputs["Result"]
        bp.invert = True
        bp.inputs["Distance"].default_value = 0.002
        L.new(br.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    mul = N.new("ShaderNodeMix")
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs["Factor"].default_value = 1
    mul.inputs["B"].default_value = (*tint, 1)
    L.new(col, mul.inputs["A"])
    L.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    # bright painted metal is smoother than dark grime
    bw, mr = N.new("ShaderNodeRGBToBW"), N.new("ShaderNodeMapRange")
    L.new(col, bw.inputs["Color"])
    L.new(bw.outputs["Val"], mr.inputs["Value"])
    mr.inputs["From Max"].default_value = 0.6
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.75, 0.42
    L.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.45
    if not plating:  # fine painted detail as bump, 4 sprite px full range
        dt, bp = N.new("ShaderNodeTexImage"), N.new("ShaderNodeBump")
        dt.image = bpy.data.images.load(f"{root}/2c_heightmap/detail_16bit.png", check_existing=True)
        dt.image.colorspace_settings.name = "Non-Color"
        bp.inputs["Distance"].default_value = 4 * PX
        bp.inputs["Strength"].default_value = 0.35
        L.new(dt.outputs["Color"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


for args in (("hull_top", (1, 1, 1), False), ("hull_belly", (1, 1, 1) if a.mirror else (0.55, 0.55, 0.58), False),
             ("hull_side", (0.85, 0.83, 0.83), True)):
    me.materials.append(material(*args))
if a.round:
    zone[zone == 2] = 0  # no panelled wall left
me.polygons.foreach_set("material_index", zone.astype(np.int32))

import bmesh
bm = bmesh.new()
bm.from_mesh(me)
bad = sum(not e.is_manifold for e in bm.edges)
vol = bm.calc_volume(signed=True)
bm.free()
print(f"QA faces={len(faces)} non_manifold_edges={bad} signed_volume={vol:.5f} dims={tuple(round(v, 3) for v in ob.dimensions)}")
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{a.name}.blend", compress=True)

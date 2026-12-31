"""Step 8d - Solid meshes from the weapon pieces, one collection per weapon.

  blender --background --python-exit-code 1 --python scripts/step8d_weapon_mesh.py

1 Blender unit = 160 sprite px. Origin = turret pivot at the socket level, barrels = +Y.
"""
import argparse
import glob
import json
import os
import sys

import bmesh
import bpy
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--indir", default="output/step8/8c_parts")
p.add_argument("--output", default="output/step8/8d_mesh/weapons.blend")
p.add_argument("--step", type=int, default=4, help="image pixels per grid cell")
p.add_argument("--clean", action="store_true", help="glossy finish without dirt (high-tech ships). Default: worn paint")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
PX, N = 1 / 160, 1024


def lap(q, e, deg):
    return np.stack([(np.bincount(e[:, 0], q[e[:, 1], c], len(q)) + np.bincount(e[:, 1], q[e[:, 0], c], len(q))) / deg
                     - q[:, c] for c in range(q.shape[1])], 1)


def solid(path):
    """Closed mesh between the top and bottom height maps, plus its UVs."""
    f = np.load(path)
    top, bot, mask, unit = f["top"], f["bottom"], f["mask"], float(f["unit"])
    s, o = a.step, a.step // 2
    cells = np.pad(mask, 8)[8 + o::s, 8 + o::s][:N // s, :N // s]
    # a vertex shared by two diagonal cells is not manifold: fill those corners
    for _ in range(4):
        q = np.pad(cells, 1)
        d1 = q[:-1, :-1] & q[1:, 1:] & ~q[:-1, 1:] & ~q[1:, :-1]
        d2 = ~q[:-1, :-1] & ~q[1:, 1:] & q[:-1, 1:] & q[1:, :-1]
        q[:-1, 1:] |= d1
        q[:-1, :-1] |= d2
        cells = q[1:-1, 1:-1]
    ch, cw = cells.shape
    use = np.zeros((ch + 1, cw + 1), bool)
    for dy in (0, 1):
        for dx in (0, 1):
            use[dy:ch + dy, dx:cw + dx] |= cells
    vid = -np.ones(use.shape, int)
    n = int(use.sum())
    vid[use] = np.arange(n)
    gy, gx = np.nonzero(use)
    cy, cx = np.nonzero(cells)
    quad = np.stack([vid[cy, cx], vid[cy + 1, cx], vid[cy + 1, cx + 1], vid[cy, cx + 1]], 1)
    e = np.concatenate([quad[:, [i, (i + 1) % 4]] for i in range(4)])
    rim = e[~np.isin(e[:, 0] * n + e[:, 1], e[:, 1] * n + e[:, 0])]
    xy = np.stack([gx, gy], 1).astype(float) * s
    for _ in range(8):      # pixel staircase of the outline
        acc, cnt = np.zeros_like(xy), np.zeros(n)
        for i, j in ((0, 1), (1, 0)):
            np.add.at(acc, rim[:, i], xy[rim[:, j]])
            np.add.at(cnt, rim[:, i], 1)
        b = cnt > 0
        xy[b] = .5 * xy[b] + .5 * acc[b] / cnt[b, None]
    iy, ix = np.clip(gy * s, 0, N - 1), np.clip(gx * s, 0, N - 1)
    zt, zb = top[iy, ix], bot[iy, ix]
    X, Y = (xy[:, 0] - N / 2) / unit, (N / 2 - xy[:, 1]) / unit
    rv = np.unique(rim)
    # wall rows about one cell high, so that walls shade like the rest
    rows = int(np.clip(np.ceil((zt[rv] - zb[rv]).max() * unit / s / 2), 2, 14))
    ids, V = [np.arange(n)], [np.stack([X, Y, zt], 1), np.stack([X, Y, zb], 1)]
    for k in range(1, rows):
        t = k / rows
        V.append(np.stack([X[rv], Y[rv], zt[rv] * (1 - t) + zb[rv] * t], 1))
        i = -np.ones(n, int)
        i[rv] = 2 * n + (k - 1) * len(rv) + np.arange(len(rv))
        ids.append(i)
    ids.append(np.arange(n) + n)
    walls = [np.stack([ids[k][rim[:, 1]], ids[k][rim[:, 0]], ids[k + 1][rim[:, 0]], ids[k + 1][rim[:, 1]]], 1) for k in range(rows)]
    co = np.concatenate(V)
    faces = np.concatenate([quad, quad[:, ::-1] + n] + walls)
    uv = np.stack([co[:, 0] * unit / N + .5, co[:, 1] * unit / N + .5], 1)
    ed = np.sort(np.concatenate([faces[:, [i, (i + 1) % 4]] for i in range(4)]), 1)
    ed = np.unique(ed, axis=0)
    deg = np.bincount(ed.ravel(), minlength=len(co))
    edge = np.zeros(len(co))
    edge[rv] = edge[rv + n] = edge[2 * n:] = 1
    for _ in range(2):
        np.maximum.at(edge, ed[:, 0], edge[ed[:, 1]] * .6)
        np.maximum.at(edge, ed[:, 1], edge[ed[:, 0]] * .6)
    for it in range(12):    # Taubin: no shrinkage, rounds the sharp outline a little
        w = 1.0 if it < 3 else edge[:, None]
        co += .50 * w * lap(co, ed, deg)
        co -= .52 * w * lap(co, ed, deg)
    return co * PX, faces, uv


def material(base):
    m = bpy.data.materials.new("weapon_" + os.path.basename(base))
    m.use_nodes = True
    nt, L = m.node_tree, m.node_tree.links
    b = nt.nodes["Principled BSDF"]
    c, o = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeTexImage")
    c.name, o.name = "color", "orm"
    c.image, o.image = bpy.data.images.load(base + "_color.png"), bpy.data.images.load(base + "_orm.png")
    o.image.colorspace_settings.name = "Non-Color"
    sep, bump, bw = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeBump"), nt.nodes.new("ShaderNodeRGBToBW")
    L.new(o.outputs["Color"], sep.inputs["Color"])
    # steep faces: blurred colour + noise instead of a stretched picture
    side, geo, tc = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeTexCoord")
    side.name, side.image = "side", bpy.data.images.load(base + "_side.png")
    xf, sx = nt.nodes.new("ShaderNodeVectorTransform"), nt.nodes.new("ShaderNodeSeparateXYZ")
    xf.vector_type, xf.convert_from, xf.convert_to = "NORMAL", "WORLD", "OBJECT"
    steep, noise, dirt = nt.nodes.new("ShaderNodeMapRange"), nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeMapRange")
    L.new(geo.outputs["Normal"], xf.inputs["Vector"])
    L.new(xf.outputs["Vector"], sx.inputs["Vector"])
    L.new(sx.outputs["Z"], steep.inputs["Value"])
    for k, v in (("From Min", .18), ("From Max", .42), ("To Min", 1), ("To Max", 0)):
        steep.inputs[k].default_value = v
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 90, 6
    L.new(noise.outputs[0], dirt.inputs["Value"])
    for k, v in (("From Min", .35), ("From Max", .65), ("To Min", .92 if a.clean else .55), ("To Max", 1.0 if a.clean else 1.05)):
        dirt.inputs[k].default_value = v
    worn, mix = nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeMix")
    worn.operation, mix.data_type = "SCALE", "RGBA"
    L.new(side.outputs["Color"], worn.inputs[0])
    L.new(dirt.outputs["Result"], worn.inputs["Scale"])
    L.new(steep.outputs["Result"], mix.inputs["Factor"])
    L.new(c.outputs["Color"], mix.inputs["A"])
    L.new(worn.outputs["Vector"], mix.inputs["B"])
    L.new(mix.outputs["Result"], b.inputs["Base Color"])
    L.new(sep.outputs["Green"], b.inputs["Roughness"])
    L.new(sep.outputs["Blue"], b.inputs["Metallic"])
    L.new(mix.outputs["Result"], bw.inputs["Color"])
    L.new(bw.outputs["Val"], bump.inputs["Height"])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .3, .25 * PX
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    if a.clean:
        bump.inputs["Strength"].default_value = .1
        b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = .7, .08
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
for path in sorted(glob.glob(f"{os.path.abspath(a.indir)}/*.npz")):
    base = path[:-4]
    weapon, piece = os.path.basename(base).split("__")
    col = bpy.data.collections.get("weapon_" + weapon)
    if not col:
        col = bpy.data.collections.new("weapon_" + weapon)
        bpy.context.scene.collection.children.link(col)
    co, faces, uv = solid(path)
    me = bpy.data.meshes.new(f"{weapon}_{piece}")
    me.from_pydata(co, [], faces)
    me.update()
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[faces.ravel()].ravel().astype(np.float32))
    me.materials.append(material(base))
    me.shade_smooth()
    me.set_sharp_from_angle(angle=np.radians(45))
    ob = bpy.data.objects.new(f"{weapon}_{piece}", me)
    col.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    print(f"QA {ob.name}: faces={len(faces)} non_manifold={sum(not e.is_manifold for e in bm.edges)} "
          f"volume_px3={bm.calc_volume(signed=True) / PX ** 3:.0f} size_px={[round(v / PX, 1) for v in ob.dimensions]}")
    bm.free()
bpy.ops.file.pack_all()
out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

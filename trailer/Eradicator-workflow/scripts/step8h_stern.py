"""Step 8h - Rebuild the stern (engine bays, tail) with hard-surface parts.

  blender --background output/step8/8e_scene/eradicator_armed.blend \
    --python-exit-code 1 --python scripts/step8h_stern.py

The AI relief is soft there: pipes and girders melt together. The hull is flattened to a
floor inside the bays, and the parts of scripts/stern.json are built on it.
The input .blend is only read.
"""
import argparse
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

p = argparse.ArgumentParser()
p.add_argument("--spec", default="scripts/stern.json")
p.add_argument("--output", default="output/step8/8h_stern/eradicator_armed_stern.blend")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
PX, D = 1 / 160, bpy.data
spec = json.load(open(a.spec))
hull = D.objects["eradicator"]
col = D.collections.new("stern")
bpy.context.scene.collection.children.link(col)


def material(name, colour, metal, rough, grime):
    """Painted / bare metal with soft patches, dirt in the corners. diffuse_color is read by the toon script."""
    m = D.materials.new("stern_" + name)
    m.diffuse_color = (*colour, 1)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    tc, big, fine, ao = (n.new("ShaderNode" + k) for k in ("TexCoord", "TexNoise", "TexNoise", "AmbientOcclusion"))
    for k, s in ((big, 14), (fine, 120)):
        k.inputs["Scale"].default_value, k.inputs["Detail"].default_value = s, 6
        l.new(tc.outputs["Object"], k.inputs["Vector"])
    ao.inputs["Distance"].default_value, ao.samples = 2.5 * PX, 8

    def remap(sock, f0, f1, t0, t1):
        k = n.new("ShaderNodeMapRange")
        for i, v in enumerate((f0, f1, t0, t1)):
            k.inputs[i + 1].default_value = v
        l.new(sock, k.inputs[0])
        return k.outputs[0]

    def times(x, y):
        k = n.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        l.new(x, k.inputs[0])
        l.new(y, k.inputs[1])
        return k.outputs[0]

    tone = times(times(remap(big.outputs[0], .35, .65, .62, 1.18), remap(fine.outputs[0], .35, .6, 1 - grime, 1.05)),
                 remap(ao.outputs["AO"], .15, .85, .22, 1.0))
    v = n.new("ShaderNodeVectorMath")
    v.operation = "SCALE"
    v.inputs[0].default_value = colour
    l.new(tone, v.inputs["Scale"])
    l.new(v.outputs[0], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = metal
    l.new(remap(fine.outputs[0], .3, .7, rough - .1, rough + .15), b.inputs["Roughness"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .25, .15 * PX
    l.new(fine.outputs[0], bump.inputs["Height"])
    l.new(bump.outputs[0], b.inputs["Normal"])
    return m


MAT = {"paint": material("paint", (.46, .20, .135), .25, .48, .12), "tan": material("tan", (.33, .235, .165), .25, .5, .3),
       "steel": material("steel", (.30, .29, .29), .6, .38, .25), "dark": material("dark", (.045, .042, .048), .4, .5, .2),
       "fin": material("fin", (.42, .41, .41), .6, .35, .15),
       "copper": material("copper", (.42, .15, .07), .5, .36, .2), "floor": material("floor", (.022, .019, .022), .2, .7, .3)}


def world(x, y, z):
    return Vector(((x - 80) * PX, (110 - y) * PX, z * PX))


def inside(pts, x, y):
    r = np.zeros(len(x), bool)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if y0 != y1:
            r ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


# ---------------------------------------------------------------- flat floor
me = hull.data
co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
x, y, z = 80 - np.abs(co[:, 0] / PX), 110 - co[:, 1] / PX, co[:, 2] / PX
hit = np.zeros(len(co), bool)
for f in spec["floor"]:
    k = inside(f["pts"], x, y)
    z = np.where(k, np.clip(z, 4 - f["z"], f["z"]), z)       # mirror plane is z = 2
    hit |= k
t = spec["trim"]
xn = np.where(hit & (y > t["inner"][0][0]) & (x > 37), np.minimum(x, np.interp(y, *zip(*t["inner"]))), x)
xn = np.where(hit & (y > t["outer"][0][0]) & (x < 25), np.maximum(xn, np.interp(y, *zip(*t["outer"]))), xn)
y = np.where(hit & (np.abs(x - t["nozzle"]["x"]) > t["nozzle"]["half"]), np.minimum(y, t["last_y"]), y)
q = t["nozzle"]
near = (np.abs(x - q["x"]) <= q["half"]) & (y > q["from"])
d = np.hypot(x - q["x"], z - q["z"])
s = np.where(near, np.minimum(1, q["r"] / np.maximum(d, .01)), 1)
xn, z = np.where(near, q["x"] + (x - q["x"]) * s, xn), np.where(near, q["z"] + (z - q["z"]) * s, z)
co[:, 0] = (80 - xn) * PX * np.where(co[:, 0] < 0, -1, 1)
co[:, 1] = (110 - y) * PX
co[:, 2] = z * PX
me.vertices.foreach_set("co", co.ravel())
me.materials.append(MAT["floor"])
start, total = np.empty(len(me.polygons), int), np.empty(len(me.polygons), int)
me.polygons.foreach_get("loop_start", start)
me.polygons.foreach_get("loop_total", total)
loops = np.empty(len(me.loops), int)
me.loops.foreach_get("vertex_index", loops)
idx = np.empty(len(me.polygons), int)
me.polygons.foreach_get("material_index", idx)
idx[np.logical_and.reduceat(hit[loops], start)] = len(me.materials) - 1
me.polygons.foreach_set("material_index", idx)
me.update()
me.set_sharp_from_angle(angle=math.radians(40))


# --------------------------------------------------------------------- parts
def plate(bm, q):
    z0, z1 = q["z"]
    bevel = q.get("bevel", .55)
    vs = [bm.verts.new(world(px, py, z0)) for px, py in q["pts"]]
    face = bm.faces.new(vs)
    up = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, 0, (z1 - z0) * PX), verts=[v for v in up["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, (z1 - z0) / 4) * PX, segments=3, profile=.5, affect="EDGES", clamp_overlap=True)


def tube(bm, q, n=20):
    """Smooth curve through the points (Catmull-Rom), round section, closed ends."""
    c = [world(*t) for t in q["pts"]]
    c = [2 * c[0] - c[1]] + c + [2 * c[-1] - c[-2]]
    line = []
    for i in range(1, len(c) - 2):
        for s in range(10):
            t = s / 10
            line.append(.5 * (2 * c[i] + (c[i + 1] - c[i - 1]) * t + (2 * c[i - 1] - 5 * c[i] + 4 * c[i + 1] - c[i + 2]) * t ** 2
                              + (3 * c[i] - c[i - 1] - 3 * c[i + 1] + c[i + 2]) * t ** 3))
    line.append(c[-2])
    rings = []
    for i, o in enumerate(line):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        u = d.cross(Vector((0, 0, 1))).normalized()
        w = u.cross(d)
        rings.append([bm.verts.new(o + (u * math.cos(k * math.tau / n) + w * math.sin(k * math.tau / n)) * q["r"] * PX) for k in range(n)])
    skin(bm, rings, n)


def drum(bm, q, n=48):
    skin(bm, [[bm.verts.new(world(q["x"] + max(r, .01) * math.cos(k * math.tau / n), py, q["z"] + max(r, .01) * math.sin(k * math.tau / n)))
               for k in range(n)] for py, r in q["profile"]], n)


def skin(bm, rings, n):
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def soften(me, wave):
    """Voxel remesh + smoothing + slow warp: the same soft edges as the hull relief."""
    s = spec["soft"]
    o = D.objects.new("tmp", me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size = "VOXEL", s["voxel"] * PX
    m = o.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = .5, s["smooth"]
    new = D.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    D.objects.remove(o)
    for v in new.vertices:
        v.co += noise.noise_vector(v.co / (s["wave_size"] * PX)) * wave * PX
    return new


count = 0


def build(q, mirror):
    global count
    kind = next(k for k in ("plate", "pipe", "drum", "box") if k in q)
    if kind == "box":
        x0, y0, x1, y1 = q["at"]
        q = dict(q, pts=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
    for side in ("L", "R") if mirror else ("",):
        bm = bmesh.new()
        {"plate": plate, "box": plate, "pipe": tube, "drum": drum}[kind](bm, q)
        if side == "R":
            for v in bm.verts:
                v.co.x *= -1
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bad = sum(not e.is_manifold for e in bm.edges)
        assert not bad, (q, bad)
        me = D.meshes.new(f"stern_{q[kind]}{side and '_' + side}")
        bm.to_mesh(me)
        bm.free()
        soft = kind in ("plate", "box") and not q.get("hard")
        if soft:
            name, old = me.name, me
            me = soften(me, q.get("wave", spec["soft"]["wave"]))
            D.meshes.remove(old)
            me.name = name
        me.materials.clear()
        me.materials.append(MAT[q["mat"]])
        me.shade_smooth()
        if not soft:
            me.set_sharp_from_angle(angle=math.radians(35))
        o = D.objects.new(me.name, me)
        o.parent = hull
        col.objects.link(o)
        count += 1


for q in spec["side"]:
    build(q, True)
for q in spec["centre"]:
    build(q, False)
for i, (bx, by, bz) in enumerate(spec["bolts"]["at"]):
    r = spec["bolts"]["r"]
    octagon = [[bx + r * math.cos(k * math.tau / 8), by + r * math.sin(k * math.tau / 8)] for k in range(8)]
    build({"plate": f"bolt_{i}", "mat": spec["bolts"]["mat"], "z": [bz - .2, bz + .4], "pts": octagon, "hard": True, "bevel": .1}, True)

q = spec["radiator"]
(x0, x1), (z0, z1), y0, y1 = q["x"], q["z"], q["y"], q["y"] + q["depth"]


def slab(name, mat, xa, xb, ya, yb, za, zb):
    build({"box": f"radiator_{name}", "mat": mat, "at": [xa, ya, xb, yb], "z": [za, zb], "hard": True, "bevel": .14}, True)


slab("back", "dark", x0, x1, y0 - .6, y0 + .45, z0, z1)
for name, xa, xb, za, zb in (("top", x0 - .5, x1 + .5, z1 - .4, z1 + .7), ("bottom", x0 - .5, x1 + .5, z0 - .7, z0 + .4),
                             ("left", x0 - .5, x0 + .5, z0, z1), ("right", x1 - .5, x1 + .5, z0, z1)):
    slab(name, "steel", xa, xb, y0 - .6, y1 + .3, za, zb)
for k in range(q["fins"]):
    c = x0 + (x1 - x0) * (k + 1) / (q["fins"] + 1)
    slab(f"fin_{k}", "fin", c - .42, c + .42, y0, y1, z0, z1)
slab("bar", "fin", x0, x1, y0, y1 - .5, (z0 + z1) / 2 - .3, (z0 + z1) / 2 + .3)
rib = spec["ribs"]          # evenly spaced along the inner side of the arms
pts = [np.array(t, float) for t in rib["path"]]
seg = [np.linalg.norm(t1 - t0) for t0, t1 in zip(pts, pts[1:])]
for i in range(rib["count"]):
    s = sum(seg) * (i + .5) / rib["count"]
    k = 0
    while s > seg[k]:
        s -= seg[k]
        k += 1
    d = (pts[k + 1] - pts[k]) / seg[k]
    c, w = pts[k] + d * s, np.array([-d[1], d[0]])
    h0, h1 = rib["size"][0] / 2, rib["size"][1] / 2
    quad = [c - d * h0 - w * h1, c + d * h0 - w * h1, c + d * h0 + w * h1, c - d * h0 + w * h1]
    build({"plate": f"rib_{i}", "mat": rib["mat"], "wave": 0, "z": rib["z"], "pts": [t.tolist() for t in quad]}, True)
print(f"QA {count} parts, all closed; {int(hit.sum())} hull vertices flattened")
bpy.ops.file.pack_all()
out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

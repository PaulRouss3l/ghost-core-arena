"""Step 8i - The large turrets and the railguns turn and end up pointing at the camera.

  blender --background output/step8/8e_scene/eradicator_armed.blend \
    --python-exit-code 1 --python scripts/step8i_aim.py [-- --check]

The input .blend is only read. Yaw = keys on the slot empty (`WS 005`), elevation = keys on
`WS 005 elevation`. One key per frame, because the target moves. Settings: scripts/aim.json
--check: look for turrets that touch each other or the hull (slower).
"""
import argparse
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

p = argparse.ArgumentParser()
p.add_argument("--aim", default="scripts/aim.json")
p.add_argument("--spec", default="scripts/weapons.json")
p.add_argument("--parts", default="output/step8/8c_parts")
p.add_argument("--output", default="output/step8/8i_aim/eradicator_armed_aim.blend")
p.add_argument("--check", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
PX, D = 1 / 160, bpy.data
sc = bpy.context.scene
hull, col = D.objects["eradicator"], D.collections["weapons"]
aim, slots = json.load(open(a.aim)), json.load(open(a.spec))["slots"]

# weapon textures may be newer than the ones packed in the scene
for m in D.materials:
    if m.name.startswith("weapon_"):
        for node, kind in (("color", "color"), ("orm", "orm"), ("side", "side")):
            i = D.images.load(os.path.abspath(f"{a.parts}/{m.name[7:]}_{kind}.png"))
            i.colorspace_settings.name = m.node_tree.nodes[node].image.colorspace_settings.name
            m.node_tree.nodes[node].image = i


# camera: replaces the keys of step 5a, before the turrets are aimed at it
shot = aim.get("camera", {})
for name, keys in (("shot_target", shot.get("target")), ("shot_cam", shot.get("path"))):
    if keys:
        o = D.objects[name]
        o.animation_data_clear()
        for f, *loc in keys:
            o.location = loc
            o.keyframe_insert("location", frame=f)


def plain(name, colour, metal, rough):
    m = D.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
    return m


steel, dark = plain("muzzle_metal", (.33, .33, .36), .6, .4), plain("muzzle_bore", (.004, .004, .005), 0, .9)


def muzzle(kind, r):
    """Steel ring around a black disc, along +Y. y = 0 is the end of the (solid) barrel."""
    prof = [(r + .30, -1.2, 0), (r + .30, .15, 0), (r + .15, .30, 0), (r, .30, 0), (r * .95, .04, 1), (0.001, .04, 1)]
    n, v, f, mi = 32, [], [], []
    for rad, y, _ in prof:
        v += [(rad * math.cos(t * 2 * math.pi / n) * PX, y * PX, rad * math.sin(t * 2 * math.pi / n) * PX) for t in range(n)]
    for i in range(len(prof) - 1):
        for t in range(n):
            f.append((i * n + t, i * n + (t + 1) % n, (i + 1) * n + (t + 1) % n, (i + 1) * n + t))
            mi.append(prof[i + 1][2])
    me = D.meshes.new(f"{kind}_muzzle")
    me.from_pydata(v, [], f)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(steel)
    me.materials.append(dark)
    me.polygons.foreach_set("material_index", mi)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(35))
    return me


# shots of step 8j: each one is aimed at its passing point beside the camera, not at the camera
fire = aim.get("fire")
shots = {}
if fire:
    sc.frame_end = fire["end"]
    for o in [hull, *D.collections["debris"].objects]:      # keep moving after the old last frame
        if o.animation_data and o.animation_data.action:
            for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                c.extrapolation = "LINEAR"
    for ws, f0, flight, *miss in fire["shots"]:
        sc.frame_set(f0 + flight if miss else fire["end"])
        m = sc.camera.matrix_world
        shots.setdefault(ws, []).append((f0, m @ Vector((*(miss[0] if miss else (0, 0)), 0))))


def aim_point(ws, f, cam):
    """World point the turret aims at: camera, then the passing point of each shot."""
    if ws not in shots or f <= shots[ws][0][0] - 12:
        return cam
    pts = [(shots[ws][0][0] - 12, cam)] + [q for at, w in shots[ws] for q in ((at - 1, w), (at + 1, w))]
    for (fa, wa), (fb, wb) in zip(pts, pts[1:]):
        if f <= fb:
            return wa.lerp(wb, ease((f - fa) / (fb - fa)))
    return pts[-1][1]


def ease(x):
    x = min(max(x, 0), 1)
    return x * x * x * (x * (6 * x - 15) + 10)


rigs, meshes = {}, {}
for ws, t in aim["turrets"].items():
    kind = slots[ws][0]
    w, e = aim["weapons"][kind], D.objects[ws]
    up = D.objects.new(f"{ws} elevation", None)
    up.empty_display_size = .02
    col.objects.link(up)
    up.parent = e
    base = next(o for o in e.children if o.type == "MESH").location.copy()       # GUI moves were made on the meshes
    piv = base + Vector((0, w["pivot"][0], w["pivot"][1])) * PX
    up.location = piv
    for o in list(e.children):
        if o.type == "MESH" and (w["lift"] == ["all"] or o.name.split(f"{kind}_")[1] in w["lift"]):
            loc = o.location - piv
            o.parent, o.location = up, loc
    # real end of the barrel around its axis
    reach, r0 = 0, w["bore"] + .2
    for o in up.children:
        for v in o.data.vertices:
            if abs(v.co.x) < r0 * PX and abs(v.co.z / PX - w["muzzle"]) < r0:
                reach = max(reach, v.co.y / PX)
    mz = D.objects.new(f"{ws} {kind}_muzzle", meshes.setdefault(kind, muzzle(kind, w["bore"])))
    col.objects.link(mz)
    mz.parent, mz.location = up, base + Vector((0, reach, w["muzzle"])) * PX - piv
    rigs[ws] = dict(t, e=e, up=up, piv=piv, rest=e.rotation_euler.z, mz=mz)

for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f)
    inv, eye = hull.matrix_world.inverted(), sc.camera.matrix_world.translation.copy()
    for ws, r in rigs.items():
        cam = inv @ aim_point(ws, f, eye)
        if f < r["start"] - 1:
            continue
        d = cam - r["e"].location
        yaw = math.atan2(-d.x, d.y)
        full = yaw - r["rest"]
        way = r.get("turn")
        full = (full + math.pi) % (2 * math.pi) - math.pi if not way else full % (2 * math.pi) - (2 * math.pi if way == "cw" else 0)
        k = ease((f - r["start"]) / (r["end"] - r["start"]))
        q = cam - (r["e"].location + Matrix.Rotation(yaw, 3, "Z") @ r["piv"])
        r["e"].rotation_euler.z = r["rest"] + full * k
        high = (aim["weapons"][slots[ws][0]]["muzzle"] - aim["weapons"][slots[ws][0]]["pivot"][1]) * PX      # barrel above its axis
        r["up"].rotation_euler.x = (math.atan2(q.z, math.hypot(q.x, q.y)) - math.asin(high / q.length)) * ease((f - r["start"]) / (.5 * (r["end"] - r["start"])))      # up first: clears the neighbours
        x = min(max((f - r["start"]) / (r["end"] - r["start"]), 0), 1)
        r["up"].rotation_euler.x += math.radians(r.get("hop", 0)) * math.sin(math.pi * x) ** 2
        r["e"].keyframe_insert("rotation_euler", index=2, frame=f)
        r["up"].keyframe_insert("rotation_euler", index=0, frame=f)

for f, ws in ([(f0, ws) for ws in shots for f0, _ in shots[ws]] or [(sc.frame_end, ws) for ws in rigs]):
    sc.frame_set(f)
    for r in (rigs[ws],):
        m = r["mz"].matrix_world
        to = (aim_point(ws, f, sc.camera.matrix_world.translation) - m.translation).normalized()
        print(f"QA frame {f} {ws}: aim error {math.degrees(to.angle(m.to_3x3() @ Vector((0, 1, 0)))):.2f} deg, "
              f"yaw {math.degrees(r['e'].rotation_euler.z):.0f} elevation {math.degrees(r['up'].rotation_euler.x):.0f}")

near = 9
for f in range(sc.frame_start, sc.frame_end + 1, 5):
    sc.frame_set(f)
    c = sc.camera.matrix_world.translation
    near = min([near] + [(o.matrix_world.translation - c).length for o in D.collections["debris"].objects])
print(f"QA nearest debris {near:.2f}")

if a.check:
    def tree(o, m):
        me = o.data
        return BVHTree.FromPolygons([m @ v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons])

    hinv = {}
    fixed = {}
    groups = {}
    for o in col.objects:
        if o.type == "MESH":
            groups.setdefault(o.name[:6], []).append(o)
    static = {k: [tree(o, hull.matrix_world.inverted() @ o.matrix_world) for o in v] for k, v in groups.items() if k not in rigs}
    ht = tree(hull, Matrix())
    seen = {}
    for f in range(min(r["start"] for r in rigs.values()), sc.frame_end + 1):
        sc.frame_set(f)
        inv = hull.matrix_world.inverted()
        now = {k: [tree(o, inv @ o.matrix_world) for o in groups[k]] for k in rigs}
        for k in rigs:
            for j, other in list(now.items()) + list(static.items()):
                if j != k and (j in static or j > k) and any(x.overlap(y) for x in now[k] for y in other):
                    seen.setdefault((k, j), []).append(f)
            # barrels only: the bodies sit in the hull on purpose
            for o, x in zip(groups[k], now[k]):
                if o.parent == rigs[k]["up"] and "muzzle" not in o.name and "hvel" not in o.name and x.overlap(ht):
                    seen.setdefault((k, "hull"), []).append(f)
    print("QA contacts:", seen or "none")

sc.frame_set(1)
out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
D.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

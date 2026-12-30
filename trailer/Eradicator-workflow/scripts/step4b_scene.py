"""Step 4b - Space environment around the detailed ship: sky, lights, drifting debris.

  blender --background output/step3_hd/3b_detail/eradicator_hd_detailed.blend \
    --python-exit-code 1 --python scripts/step4b_scene.py -- [options]

The input .blend is only read. Debris are pieces cut out of the hull itself, so they share
its texture. The camera is expected on the +X side (see step 5): that corridor stays free.
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

p = argparse.ArgumentParser()
p.add_argument("--sky", default="output/step4/4a_skybox")
p.add_argument("--output", default="output/step4/4b_scene/eradicator_space.blend")
p.add_argument("--sky-rotation", type=float, default=270, help="degrees; 270 = middle of the first nebula behind the ship")
p.add_argument("--nebula", type=float, default=0.6)
p.add_argument("--stars", type=float, default=3.5)
p.add_argument("--debris", type=int, default=26)
p.add_argument("--shapes", type=int, default=9, help="different debris meshes")
p.add_argument("--frames", type=int, default=180)
p.add_argument("--seed", type=int, default=5)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
rng = np.random.default_rng(a.seed)
sc = bpy.context.scene
hull = bpy.data.objects["eradicator"]
sc.frame_start, sc.frame_end, sc.render.fps = 1, a.frames, 24


def collection(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c


# ------------------------------------------------------------------------- sky
w = sc.world = bpy.data.worlds.new("space")
w.use_nodes = True
N, L = w.node_tree.nodes, w.node_tree.links
tc, mp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeMapping")
mp.inputs["Rotation"].default_value[2] = math.radians(a.sky_rotation)
L.new(tc.outputs["Generated"], mp.inputs["Vector"])
total = None
for f, gain in (("nebula_4k.png", a.nebula), ("stars_8k.png", a.stars)):
    t, bg = N.new("ShaderNodeTexEnvironment"), N.new("ShaderNodeBackground")
    t.image = bpy.data.images.load(os.path.abspath(f"{a.sky}/{f}"))
    t.interpolation = "Cubic" if "nebula" in f else "Linear"
    bg.inputs["Strength"].default_value = gain
    L.new(mp.outputs["Vector"], t.inputs["Vector"])
    L.new(t.outputs["Color"], bg.inputs["Color"])
    if total is None:
        total = bg.outputs[0]
    else:
        add = N.new("ShaderNodeAddShader")
        L.new(total, add.inputs[0])
        L.new(bg.outputs[0], add.inputs[1])
        total = add.outputs[0]
L.new(total, N["World Output"].inputs["Surface"])

# ---------------------------------------------------------------------- lights
lights = collection("lights")
for name, pos, power, col in (("sun", (1.1, 2.2, 1.5), 4.2, (1.0, 0.92, 0.82)),       # raking, from the bow
                              ("nebula_rim", (-2.0, -0.6, 1.0), 1.6, (0.42, 0.55, 1.0)),
                              ("nebula_fill", (1.5, -1.5, -0.8), 0.25, (0.55, 0.45, 1.0))):
    l = bpy.data.lights.new(name, "SUN")
    l.energy, l.color, l.angle = power, col, math.radians(0.8 if name == "sun" else 15)
    o = bpy.data.objects.new(name, l)
    o.location = pos
    o.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    lights.objects.link(o)

# ---------------------------------------------------------------------- debris
char = hull.data.materials["hull_top"].copy() if "hull_top" in hull.data.materials else hull.data.materials[0].copy()
char.name = "debris_hull"
g = char.node_tree
bsdf = g.nodes["Principled BSDF"]
src = bsdf.inputs["Base Color"].links[0].from_socket
no, cr, mx = g.nodes.new("ShaderNodeTexNoise"), g.nodes.new("ShaderNodeValToRGB"), g.nodes.new("ShaderNodeMix")
no.inputs["Scale"].default_value = 22
cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = 0.38, 0.62
cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = (0.10, 0.09, 0.09, 1), (0.75, 0.72, 0.7, 1)
mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
mx.inputs["Factor"].default_value = 1
g.links.new(no.outputs[0], cr.inputs[0])
g.links.new(src, mx.inputs["A"])
g.links.new(cr.outputs[0], mx.inputs["B"])
g.links.new(mx.outputs["Result"], bsdf.inputs["Base Color"])
raw = bpy.data.materials.new("debris_torn_metal")
raw.use_nodes = True
b = raw.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.05, 0.045, 0.045, 1)
b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = 0.85, 0.5

me = hull.data
nv, nf = len(me.vertices), len(me.polygons)
co = np.empty(nv * 3)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
fv = np.empty(nf * 4, int)
me.loops.foreach_get("vertex_index", fv)
fv = fv.reshape(-1, 4)
uv = np.empty(nf * 8)
me.uv_layers["UVMap"].data.foreach_get("uv", uv)
uv = uv.reshape(-1, 4, 2)
nz = np.empty(nf * 3)
me.polygons.foreach_get("normal", nz)
nz = nz.reshape(-1, 3)[:, 2]
cen = co[fv].mean(1)


def cut_piece(i):
    """Irregular patch of the upper hull, thickened, twisted and centred."""
    r = rng.uniform(0.06, 0.13)
    while True:
        c = np.array([rng.uniform(-0.36, 0.36), rng.uniform(-0.5, 0.5)])
        d = cen[:, :2] - c
        ang = np.arctan2(d[:, 1], d[:, 0])
        # jagged, elongated outline
        lim = r * (1 + sum(rng.uniform(0.05, 0.28) / k ** 0.5 * np.sin(k * ang + rng.uniform(0, 6.3)) for k in (2, 3, 5, 9, 14)))
        th = rng.uniform(0, 3.14)
        q = np.hypot(d @ [math.cos(th), math.sin(th)], (d @ [-math.sin(th), math.cos(th)]) * rng.uniform(1.3, 2.4))
        sel = (q < lim) & (nz > 0.05)
        if sel.sum() > 2500:
            break
    f = fv[sel]
    used, inv = np.unique(f, return_inverse=True)
    v = co[used] - co[used].mean(0)
    m = bpy.data.meshes.new(f"debris_{i}")
    m.from_pydata(v, [], inv.reshape(-1, 4))
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[sel].ravel())
    m.materials.append(char)
    m.materials.append(raw)
    o = bpy.data.objects.new(m.name, m)
    sc.collection.objects.link(o)
    bm = bmesh.new()                       # drop the small islands left by the steep faces
    bm.from_mesh(m)
    seen, best = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        stack, isl = [f0], []
        seen.add(f0)
        while stack:
            x = stack.pop()
            isl.append(x)
            for e in x.edges:
                for y in e.link_faces:
                    if y not in seen:
                        seen.add(y)
                        stack.append(y)
        if len(isl) > len(best):
            best = isl
    keep = set(best)
    bmesh.ops.delete(bm, geom=[x for x in bm.faces if x not in keep], context="FACES")
    bm.to_mesh(m)
    bm.free()
    for kind, axis, lo, hi in (("BEND", "X", 25, 70), ("TWIST", "Y", 20, 80)):
        k = o.modifiers.new(kind, "SIMPLE_DEFORM")
        k.deform_method, k.deform_axis = kind, axis
        k.angle = math.radians(rng.uniform(lo, hi)) * rng.choice([-1, 1])
    k = o.modifiers.new("thick", "SOLIDIFY")
    k.thickness, k.offset = rng.uniform(0.008, 0.016), -1
    k.material_offset, k.material_offset_rim = 1, 1
    bpy.context.view_layer.update()
    done = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    done.name = f"debris_shape_{i}"
    bpy.data.objects.remove(o)
    done.transform(__import__("mathutils").Matrix.Translation(-sum((Vector(x) for x in np.array(
        [q.co for q in done.vertices])[::50]), Vector()) / len(range(0, len(done.vertices), 50))))
    return done


shapes = [cut_piece(i) for i in range(a.shapes)]
debris = collection("debris")
radius = [max(v.co.length for v in s.vertices) for s in shapes]


def allowed(q, r):
    x, y, z = q
    if (x / (0.62 + r)) ** 2 + (y / (0.85 + r)) ** 2 + (z / (0.34 + r)) ** 2 < 1:
        return False                                      # hull
    if abs(x) < 0.5 + r and abs(z) < 0.2 + r and -1.6 < y < -0.5:
        return False                                      # exhaust
    if x > 0.45 and abs(z - 0.3 * x) < 0.55 + r and abs(y) < 1.6:
        return False                                      # line of sight camera -> ship
    return x < 1.1


placed = []
while len(placed) < a.debris:
    s = int(rng.integers(len(shapes)))
    size = float(rng.choice([0.45, 0.7, 1.0, 1.4], p=[0.4, 0.3, 0.2, 0.1]))
    r = radius[s] * size
    q = np.array([rng.uniform(-3.2, 1.1), rng.uniform(-2.6, 2.4), rng.uniform(-1.0, 0.9)])
    v = rng.normal(0, 0.045, 3)                            # slow drift over the whole shot
    if not (allowed(q, r) and allowed(q + v, r)) or any(np.linalg.norm(q - k) < r + kr + 0.12 for k, kr in placed):
        continue
    placed.append((q, r))
    o = bpy.data.objects.new(f"debris.{len(placed):02d}", shapes[s])
    debris.objects.link(o)
    o.scale = (size,) * 3
    rot = rng.uniform(0, 6.28, 3)
    spin = rng.uniform(-1, 1, 3) * math.radians(45) / max(size, 0.6)
    for fr, k in ((1, 0.0), (a.frames + 1, 1.0)):
        o.location, o.rotation_euler = q + v * k, Euler(rot + spin * k)
        o.keyframe_insert("location", frame=fr)
        o.keyframe_insert("rotation_euler", frame=fr)
    act = o.animation_data.action
    curves = act.fcurves if hasattr(act, "fcurves") else \
        [c for ly in act.layers for st in ly.strips for bag in st.channelbags for c in bag.fcurves]
    for c in curves:
        c.extrapolation = "LINEAR"
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"

out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
print(f"QA debris={len(placed)} shapes={len(shapes)} faces={[len(s.polygons) for s in shapes]} "
      f"closest to ship={min(float(np.linalg.norm(q)) for q, _ in placed):.2f}")
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

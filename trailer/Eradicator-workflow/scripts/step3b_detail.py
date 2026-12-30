"""Step 3b - PBR hull material, engine nozzles, animated exhaust, bloom.

  blender --background output/step2/2d_mesh/eradicator_rounded.blend \
    --python-exit-code 1 --python scripts/step3b_detail.py -- [options]

The input .blend is only read. Everything added is parented to the hull.
Engine positions and colour come from the game (eradicator.ship, LOW_TECH style);
the two overlapping slots of each nacelle are merged into one engine.
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--ship", default="reference/eradicator.ship")
p.add_argument("--textures", default="output/step3/3a_textures")
p.add_argument("--output", default="output/step3/3b_detail/eradicator_detailed.blend")
p.add_argument("--length", type=float, default=0.75, help="exhaust length, ship widths")
p.add_argument("--power", type=float, default=1.0, help="exhaust brightness")
p.add_argument("--soot", type=float, default=0.55, help="darkening of the recesses")
p.add_argument("--detail-bump", type=float, default=0.35, help="strength of the painted detail bump")
p.add_argument("--bloom", type=float, default=0.35)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
PX = 1 / 160
PLANE = 2 * PX  # mirror plane of the hull, see step2d --plane
hull = bpy.data.objects["eradicator"]
col = bpy.context.scene.collection


def img(path):
    i = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    i.colorspace_settings.name = "Non-Color"
    return i


class G:
    """Tiny helper to write shader maths compactly."""
    def __init__(self, tree):
        self.n, self.l = tree.nodes, tree.links

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        else:
            sock.default_value = v

    def m(self, op, x, y=0.0, z=0.0, clamp=False):
        k = self.n.new("ShaderNodeMath")
        k.operation, k.use_clamp = op, clamp
        for s, v in zip(k.inputs, (x, y, z)):
            self.put(s, v)
        return k.outputs[0]

    def mix(self, f, x, y, blend="MIX"):
        k = self.n.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", blend
        self.put(k.inputs["Factor"], f)
        self.put(k.inputs["A"], x)
        self.put(k.inputs["B"], y)
        return k.outputs["Result"]

    def noise(self, vec, scale, detail=4.0):
        k = self.n.new("ShaderNodeTexNoise")
        self.l.new(vec, k.inputs["Vector"])
        k.inputs["Scale"].default_value, k.inputs["Detail"].default_value = scale, detail
        return k.outputs[0]

    def tex(self, image):
        k = self.n.new("ShaderNodeTexImage")
        k.image = image
        return k.outputs["Color"]


# ---------------------------------------------------------------- 3a: hull PBR
for m in {s.material for s in hull.material_slots if s.material and s.material.name in ("hull_top", "hull_belly")}:
    g = G(m.node_tree)
    bsdf = g.n["Principled BSDF"]
    base = bsdf.inputs["Base Color"].links[0].from_socket
    obj = g.n.new("ShaderNodeTexCoord").outputs["Object"]
    # wear: convex edges lose paint, recesses collect soot (mesh is dense enough)
    point = g.n.new("ShaderNodeNewGeometry").outputs["Pointiness"]
    patches = g.noise(obj, 38)
    worn = g.m("MULTIPLY", g.m("MULTIPLY", g.m("SUBTRACT", point, 0.53), 14, clamp=True),
               g.m("MULTIPLY", g.m("SUBTRACT", patches, 0.42), 6, clamp=True), clamp=True)
    soot = g.m("MULTIPLY", g.m("SUBTRACT", 0.485, point), 9, clamp=True)
    tone = g.m("ADD", 0.82, g.m("MULTIPLY", g.noise(obj, 9), 0.36))
    grey = g.n.new("ShaderNodeCombineColor")
    for s in grey.inputs[:3]:
        g.put(s, tone)
    c = g.mix(1.0, base, grey.outputs[0], "MULTIPLY")
    c = g.mix(g.m("MULTIPLY", soot, a.soot), c, (0.012, 0.010, 0.009, 1))
    c = g.mix(g.m("MULTIPLY", worn, 0.55), c, (0.42, 0.38, 0.34, 1))
    g.put(bsdf.inputs["Base Color"], c)
    metal, rough = (g.tex(img(f"{a.textures}/{q}_8x.png")) for q in ("metallic", "roughness"))
    g.put(bsdf.inputs["Metallic"], g.m("ADD", metal, g.m("MULTIPLY", worn, 0.4), clamp=True))
    fine = g.noise(obj, 160, 6)
    r = g.m("ADD", rough, g.m("MULTIPLY", g.m("SUBTRACT", fine, 0.5), 0.30))
    g.put(bsdf.inputs["Roughness"], g.m("SUBTRACT", r, g.m("MULTIPLY", worn, 0.2), clamp=True))
    # micro relief, keeps close-ups from looking soft
    old = bsdf.inputs["Normal"].links[0].from_socket
    old.node.inputs["Strength"].default_value = a.detail_bump
    b = g.n.new("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 0.25, 0.0012
    g.put(b.inputs["Height"], fine)
    g.put(b.inputs["Normal"], old)
    g.put(bsdf.inputs["Normal"], b.outputs[0])

# ------------------------------------------------------------- 3b: engine parts
steel = bpy.data.materials.new("nozzle_metal")
steel.use_nodes = True
g = G(steel.node_tree)
bs = g.n["Principled BSDF"]
obj = g.n.new("ShaderNodeTexCoord").outputs["Object"]
bs.inputs["Metallic"].default_value = 0.95
g.put(bs.inputs["Base Color"], g.mix(g.noise(obj, 45), (0.05, 0.045, 0.045, 1), (0.30, 0.24, 0.20, 1)))
g.put(bs.inputs["Roughness"], g.m("ADD", 0.28, g.m("MULTIPLY", g.noise(obj, 90), 0.35)))

hot = bpy.data.materials.new("engine_core")
hot.use_nodes = True
g = G(hot.node_tree)
bs = g.n["Principled BSDF"]
bs.inputs["Base Color"].default_value = (0, 0, 0, 1)
bs.inputs["Emission Color"].default_value = (1.0, 0.33, 0.06, 1)
bs.inputs["Emission Strength"].default_value = 14 * a.power

R = 6.6 * PX      # exit radius of the bell
LEN = a.length

fire = bpy.data.materials.new("exhaust")
fire.use_nodes = True
g = G(fire.node_tree)
g.n.remove(g.n["Principled BSDF"])
obj = g.n.new("ShaderNodeTexCoord").outputs["Object"]
sep = g.n.new("ShaderNodeSeparateXYZ")
g.put(sep.inputs[0], obj)
t = g.m("DIVIDE", g.m("MULTIPLY", sep.outputs[1], -1), LEN, clamp=True)
rad = g.m("SQRT", g.m("ADD", g.m("POWER", sep.outputs[0], 2), g.m("POWER", sep.outputs[2], 2)))
# streaming turbulence: noise stretched along the jet, driven by the frame number
mp = g.n.new("ShaderNodeMapping")
g.put(mp.inputs["Vector"], obj)
mp.inputs["Scale"].default_value = (1, 0.22, 1)
drv = mp.inputs["Location"].driver_add("default_value", 1).driver
drv.expression = "frame * 0.012"
turb = g.noise(mp.outputs[0], 34, 4)
width = g.m("MULTIPLY", R, g.m("ADD", 0.92, g.m("MULTIPLY", t, -0.50)))
rn = g.m("DIVIDE", rad, width)
rn = g.m("ADD", rn, g.m("MULTIPLY", g.m("SUBTRACT", turb, 0.5), g.m("ADD", 0.35, g.m("MULTIPLY", t, 4.5))))
halo = g.m("EXPONENT", g.m("MULTIPLY", g.m("POWER", g.m("MAXIMUM", rn, 0), 2), -3.0))
core = g.m("EXPONENT", g.m("MULTIPLY", g.m("POWER", g.m("MAXIMUM", rn, 0), 2), -11.0))
fade = g.m("POWER", g.m("SUBTRACT", 1, t), 2.2)
coref = g.m("POWER", g.m("SUBTRACT", 1, t), 6)
e1 = g.n.new("ShaderNodeEmission")
e1.inputs["Color"].default_value = (1.0, 0.16, 0.006, 1)     # deeper than LOW_TECH 255,125,25
g.put(e1.inputs["Strength"], g.m("MULTIPLY", g.m("MULTIPLY", halo, fade), 22 * a.power))
e2 = g.n.new("ShaderNodeEmission")
e2.inputs["Color"].default_value = (1.0, 0.42, 0.07, 1)
g.put(e2.inputs["Strength"], g.m("MULTIPLY", g.m("MULTIPLY", core, coref), 90 * a.power))
add = g.n.new("ShaderNodeAddShader")
g.l.new(e1.outputs[0], add.inputs[0])
g.l.new(e2.outputs[0], add.inputs[1])
g.l.new(add.outputs[0], g.n["Material Output"].inputs["Volume"])


def lathe(name, profile, mat, seg=64, cap=False, ribs=0):
    """Surface of revolution around Y. profile = [(y, radius)]"""
    v, f = [], []
    for y, r in profile:
        for i in range(seg):
            q = 2 * math.pi * i / seg
            v.append((r * math.cos(q), y, r * math.sin(q)))
    for k in range(len(profile) - 1):
        for i in range(seg):
            j = (i + 1) % seg
            f.append((k * seg + i, (k + 1) * seg + i, (k + 1) * seg + j, k * seg + j))
    if cap:
        f += [tuple(range(seg)), tuple(range((len(profile) - 1) * seg, len(profile) * seg))[::-1]]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(35))
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = hull
    return o


ship = json.load(open(a.ship))
cx, cy = ship["center"]
slots = [(cx - s["location"][1], ship["height"] - cy - s["location"][0], s["width"]) for s in ship["engineSlots"]]
for side, sel in (("L", [s for s in slots if s[0] < 80]), ("R", [s for s in slots if s[0] >= 80])):
    x, y, _ = max(sel, key=lambda s: s[2])  # the wide slot sits on the visible nozzle
    x += -1 if side == "L" else 1            # drawn nozzle centre: 31 / 129
    y += 3.5                                 # bell mouth clears the closed end of the hull
    loc = ((x - 80) * PX, (110 - y) * PX, PLANE)
    k = R
    bell = lathe(f"nozzle_{side}", [   # outside, lip, inside
        (9.5 * PX, 0.98 * k), (4.6 * PX, 1.12 * k), (3.8 * PX, 1.12 * k), (3.6 * PX, 1.02 * k),
        (1.0 * PX, 1.04 * k), (0.8 * PX, 1.13 * k), (0.0, 1.13 * k), (-0.2 * PX, 1.05 * k),
        (-3.2 * PX, 1.16 * k), (-3.6 * PX, 1.16 * k), (-3.6 * PX, 1.05 * k),
        (0.5 * PX, 0.80 * k), (2.5 * PX, 0.62 * k)], steel)
    glow = lathe(f"engine_core_{side}", [(1.3 * PX, 0.70 * k), (1.2 * PX, 0.001)], hot)
    jet = lathe(f"exhaust_{side}", [(0, 0.70 * k), (-3.5 * PX, 0.98 * k), (-0.3 * LEN, 1.9 * k),
                                   (-LEN, 2.2 * k)], fire, cap=True)
    for o in (bell, glow, jet):
        o.location = loc
        o.scale = (1, 1, 1.22) if o is not jet else (1, 1, 1.15)
    for i, (d, e) in enumerate(((0.06, 0.35), (0.22, 0.18))):
        l = bpy.data.lights.new(f"engine_light_{side}{i}", "POINT")
        l.color, l.energy, l.shadow_soft_size = (1.0, 0.42, 0.14), e * a.power, 0.03
        o = bpy.data.objects.new(l.name, l)
        o.location = (loc[0], loc[1] - d, loc[2])
        o.parent = hull
        col.objects.link(o)
    print(f"QA engine {side}: slot px=({x},{y}) world={tuple(round(v, 3) for v in loc)}")

# ----------------------------------------------------------------------- bloom
sc = bpy.context.scene
tree = bpy.data.node_groups.new("bloom", "CompositorNodeTree")
tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl, gl, out = (tree.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeGlare", "NodeGroupOutput"))
rl.scene = sc
gl.inputs["Type"].default_value = "Bloom"
gl.inputs["Quality"].default_value = "High"
gl.inputs["Threshold"].default_value = 1.2
gl.inputs["Strength"].default_value = a.bloom
gl.inputs["Size"].default_value = 0.6
tree.links.new(rl.outputs["Image"], gl.inputs["Image"])
tree.links.new(gl.outputs["Image"], out.inputs[0])
sc.compositing_node_group = tree

out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)

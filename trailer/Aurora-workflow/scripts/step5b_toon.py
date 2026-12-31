"""Step 5b - Cel-shaded Aurora (EEVEE), same look as the Eradicator: its sky, its lights, its outlines. The input is not modified.

  blender --background output/step4/4g_armed/aurora_round_ceramic.blend --python-exit-code 1 --python scripts/step5b_toon.py

Materials and outlines follow ../Eradicator-workflow/scripts/step7b_toon_scene.py. New drawing of the flames every 2 frames.
"""
import argparse
import math
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--textures", default="output/step5/5a_textures")
p.add_argument("--scene", default="../Eradicator-workflow/output/step8/8g_toon_scene/eradicator_armed_toon.blend", help="cel scene that gives sky and lights")
p.add_argument("--output", default="output/step5/5b_toon/aurora_toon.blend")
p.add_argument("--mode", choices=("jets", "cruise"), default="jets", help="flames: green (Plasma Jets) or blue")
p.add_argument("--length", type=float, default=1.25, help="flame length, 1 = length in the game")
p.add_argument("--ink", type=float, default=1.0)
p.add_argument("--crease", type=float, default=.75, help="higher = fewer inner lines")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
D, sc = bpy.data, bpy.context.scene
hull = D.objects["aurora"]
FLAME = {"jets": ((.010, .40, .13), (.05, .92, .34), (.72, 1, .82)), "cruise": ((.012, .10, .80), (.10, .45, 1), (.75, .92, 1))}[a.mode]


class T:
    def __init__(self, m):
        m.use_nodes = True
        self.n, self.l = m.node_tree.nodes, m.node_tree.links
        self.n.clear()

    def ramp(self, fac, stops):
        r = self.n.new("ShaderNodeValToRGB")
        e = r.color_ramp
        e.interpolation = "CONSTANT"
        while len(e.elements) < len(stops):
            e.elements.new(.5)
        for k, (q, c) in zip(e.elements, stops):
            k.position, k.color = q, (*c, 1)
        self.l.new(fac, r.inputs[0])
        return r.outputs[0]

    def mix(self, blend, x, y, f=1.0):
        k = self.n.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", blend
        for s, v in (("Factor", f), ("A", x), ("B", y)):
            if isinstance(v, bpy.types.NodeSocket):
                self.l.new(v, k.inputs[s])
            else:
                k.inputs[s].default_value = v
        return k.outputs["Result"]

    def math(self, op, x, y):
        k = self.n.new("ShaderNodeMath")
        k.operation = op
        for s, v in zip(k.inputs, (x, y)):
            if isinstance(v, bpy.types.NodeSocket):
                self.l.new(v, s)
            else:
                s.default_value = v
        return k.outputs[0]

    def lit(self, shader):
        s = self.n.new("ShaderNodeShaderToRGB")
        self.l.new(shader.outputs[0], s.inputs[0])
        return s.outputs[0]

    def image(self, name):
        k = self.n.new("ShaderNodeTexImage")
        k.image = D.images.load(os.path.abspath(f"{a.textures}/{name}.png"), check_existing=True)
        return k.outputs[0]

    def ink(self, line):
        for name, sock, src in (("ink_normal", "Color", self.n.new("ShaderNodeNewGeometry").outputs["Normal"]),
                                ("ink_depth", "Value", self.n.new("ShaderNodeCameraData").outputs["View Distance"]), ("ink_off", "Value", None)):
            o = self.n.new("ShaderNodeOutputAOV")
            o.aov_name = name
            if src:
                self.l.new(src, o.inputs[sock])
            else:
                o.inputs[sock].default_value = 0.0 if line else 1.0


def toon(m, base, gloss, side=None, windows=False):
    """flat colour x 3 light steps + hard highlight"""
    t = T(m)
    n = t.n
    if isinstance(base, str):
        base = t.image(base)
        if side:                                         # weapons: steep faces have their own colour
            xf, sep = n.new("ShaderNodeVectorTransform"), n.new("ShaderNodeSeparateXYZ")
            xf.vector_type, xf.convert_from, xf.convert_to = "NORMAL", "WORLD", "OBJECT"
            t.l.new(n.new("ShaderNodeNewGeometry").outputs["Normal"], xf.inputs["Vector"])
            t.l.new(xf.outputs["Vector"], sep.inputs["Vector"])
            base = t.mix("MIX", base, t.image(side), t.math("LESS_THAN", sep.outputs["Z"], .3))
    else:
        base = (*base, 1)
    d, g = n.new("ShaderNodeBsdfDiffuse"), n.new("ShaderNodeBsdfGlossy")
    d.inputs["Color"].default_value = (1, 1, 1, 1)
    g.inputs["Roughness"].default_value = .32
    c = t.mix("MULTIPLY", base, t.ramp(t.lit(d), [(0, (.13, .13, .27)), (.16, (.50, .47, .61)), (.52, (1.12, 1.08, 1.03))]))
    c = t.mix("ADD", c, t.ramp(t.lit(g), [(0, (0, 0, 0)), (.80, (gloss,) * 3)]))
    if windows:                                          # lit, whatever the light
        c = t.mix("MIX", c, (.22, .78, 1, 1), t.math("GREATER_THAN", t.image("windows"), .5))
    e = n.new("ShaderNodeEmission")
    t.l.new(c, e.inputs[0])
    t.l.new(e.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    t.ink(True)


def flat(m, colour, back_only=False):
    t = T(m)
    n, l = t.n, t.l
    e, out = n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = (*colour, 1)
    if back_only:                                        # only the far side is drawn: nested flames show inside each other
        m1 = n.new("ShaderNodeMixShader")
        l.new(n.new("ShaderNodeNewGeometry").outputs["Backfacing"], m1.inputs[0])
        l.new(n.new("ShaderNodeBsdfTransparent").outputs[0], m1.inputs[1])
        l.new(e.outputs[0], m1.inputs[2])
        l.new(m1.outputs[0], out.inputs["Surface"])
        m.surface_render_method = "DITHERED"
    else:
        l.new(e.outputs[0], out.inputs["Surface"])
    t.ink(False)


SOLID = {"nozzle_metal": (.24, .27, .32), "nozzle_shell": (.10, .12, .16), "irpulse_dark": (.070, .072, .095), "irpulse_steel": (.34, .35, .39), "irpulse_orange": (.78, .30, .03)}
for m in [m for m in D.materials if m.users]:
    if m.name.startswith("hull_"):
        toon(m, "hull_toon", .34, windows=True)
    elif m.name.startswith("weapon_"):
        toon(m, m.name + "_color", .30, m.name + "_side")
    elif m.name in SOLID:
        toon(m, SOLID[m.name], .32)
    elif m.name != "exhaust":
        flat(m, {"engine_core": FLAME[2], "irpulse_tip": (1, .84, .55), "irpulse_pd_lens": (.30, .60, 1)}[m.name])

# ---------------------------------------------------------------------- flames
noise = D.textures.new("flame_noise", "CLOUDS")
noise.noise_scale, noise.noise_depth = .045, 1
SEG, RINGS = 28, 36
layers = []
for k, (length, rad, wobble) in enumerate(((1.0, 1.05, .80), (.68, .82, .55), (.40, .58, .30))):
    v = []
    for i in range(RINGS + 1):
        s = i / RINGS
        q = rad * (1 - s) ** .62 * (1 + .30 * math.sin(math.pi * min(1, s * 2.2)))
        v += [(q * math.cos(2 * math.pi * j / SEG), -length * s, q * math.sin(2 * math.pi * j / SEG)) for j in range(SEG)]
    f = [(i * SEG + j, i * SEG + (j + 1) % SEG, (i + 1) * SEG + (j + 1) % SEG, (i + 1) * SEG + j) for i in range(RINGS) for j in range(SEG)]
    me = D.meshes.new(f"flame_{k}")
    me.from_pydata(v, [], f)
    if me.polygons[SEG * 8].normal.dot(me.polygons[SEG * 8].center * 1) < 0:
        me.flip_normals()
    me.shade_smooth()
    m = D.materials.new(f"flame_{k}")
    flat(m, FLAME[k], True)
    me.materials.append(m)
    layers.append((me, wobble))
flames = D.collections.new("flames")
sc.collection.children.link(flames)
flow = D.objects.new("flame_flow", None)                 # moving this empty makes the flames stream
flow.parent = hull
flow.scale = (1, 2.4, 1)
flow.driver_add("location", 1).driver.expression = "-floor(frame / 2) * 0.034"
flames.objects.link(flow)
for jet in [o for o in D.objects if o.name.startswith("exhaust_")]:
    for k, (me, wobble) in enumerate(layers):
        o = D.objects.new(f"flame_{jet.name[-2:]}_{k}", me)
        flames.objects.link(o)
        o.parent, o.location, o.rotation_euler = jet.parent, jet.location, jet.rotation_euler
        o.scale = (jet.scale.x, jet.scale.y * a.length, jet.scale.z)
        o.visible_shadow = False
        g = o.vertex_groups.new(name="wobble")           # calm at the nozzle, wild at the tip
        for i in range(RINGS + 1):
            g.add(range(i * SEG, (i + 1) * SEG), min(1, 1.5 * i / RINGS, 6 * (1 - i / RINGS)), "REPLACE")
        for axis in "XZ":
            q = o.modifiers.new("wobble", "DISPLACE")
            q.texture, q.texture_coords, q.texture_coords_object = noise, "OBJECT", flow
            q.direction, q.vertex_group, q.strength, q.mid_level = axis, "wobble", wobble * (2.2 if axis == "X" else -1.6), .5
    D.objects.remove(jet)

# ------------------------------------------------------- sky and lights of the Eradicator
for o in [o for o in D.objects if o.type == "LIGHT"]:
    D.objects.remove(o)
with D.libraries.load(os.path.abspath(a.scene)) as (src, dst):
    dst.objects, dst.worlds = ["sun", "nebula_rim", "nebula_fill"], ["space"]
for o in dst.objects:
    sc.collection.objects.link(o)
sc.world = dst.worlds[0]

# -------------------------------------------------------------------- outlines
vl = sc.view_layers[0]
for name, kind in (("ink_normal", "COLOR"), ("ink_depth", "VALUE"), ("ink_off", "VALUE")):
    v = vl.aovs.add()
    v.name, v.type = name, kind
t = D.node_groups.new("ink", "CompositorNodeTree")
t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
n, l = t.nodes, t.links
rl = n.new("CompositorNodeRLayers")
rl.scene = sc


def node(kind, src, **inputs):
    k = n.new(kind)
    for s, v in inputs.items():
        k.inputs[s].default_value = v
    l.new(src, k.inputs[0])
    return k.outputs[0]


def m_(op, x, y=0.0, clamp=False):
    k = n.new("ShaderNodeMath")
    k.operation, k.use_clamp = op, clamp
    for s, v in zip(k.inputs, (x, y)):
        if isinstance(v, bpy.types.NodeSocket):
            l.new(v, s)
        else:
            s.default_value = v
    return k.outputs[0]


edge = lambda sock, kind: node("CompositorNodeRGBToBW", node("CompositorNodeFilter", sock, Type=kind))
near = m_("DIVIDE", 1.0, m_("ADD", rl.outputs["ink_depth"], .6))
sil = node("CompositorNodeDilateErode", m_("MULTIPLY", m_("SUBTRACT", edge(near, "Laplace"), .0035), 160, True), Size=1)
crease = m_("MULTIPLY", m_("SUBTRACT", edge(rl.outputs["ink_normal"], "Sobel"), a.crease), 1.5, True)
off = node("CompositorNodeDilateErode", m_("GREATER_THAN", rl.outputs["ink_off"], .02), Size=3)
line = m_("MULTIPLY", m_("MULTIPLY", m_("MAXIMUM", sil, m_("MULTIPLY", crease, .85)), m_("SUBTRACT", 1.0, off)), a.ink, True)
line = node("CompositorNodeBlur", node("CompositorNodeAntiAliasing", line), Size=(1, 1))
mx = n.new("ShaderNodeMix")
mx.data_type = "RGBA"
l.new(line, mx.inputs["Factor"])
l.new(rl.outputs["Image"], mx.inputs["A"])
mx.inputs["B"].default_value = (.006, .004, .012, 1)
gl = n.new("CompositorNodeGlare")
for s, v in (("Type", "Bloom"), ("Threshold", .75), ("Strength", .12), ("Size", .5)):
    gl.inputs[s].default_value = v
l.new(mx.outputs["Result"], gl.inputs["Image"])
l.new(gl.outputs["Image"], n.new("NodeGroupOutput").inputs[0])
sc.compositing_node_group = t
r = sc.render
r.engine, r.fps, r.use_motion_blur = "BLENDER_EEVEE", 24, False
sc.eevee.taa_render_samples, sc.eevee.use_raytracing = 16, False
sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100

D.orphans_purge(do_recursive=True)
path = os.path.abspath(a.output)
os.makedirs(os.path.dirname(path), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("QA saved", a.output, len(flames.objects) - 1, "flames")

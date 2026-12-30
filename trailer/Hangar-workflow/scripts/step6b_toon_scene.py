"""Step 6b - Cel-shaded version of the assembled scene (EEVEE). The input .blend is not modified.

  blender --background output/step3/hegemony/scene_armor.blend --python-exit-code 1 \
    --python scripts/step6b_toon_scene.py -- --faction hegemony
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

p = argparse.ArgumentParser()
p.add_argument("--faction", default="hegemony")
p.add_argument("--ink", type=float, default=1.0, help="outline strength, 0 = none")
p.add_argument("--crease", type=float, default=0.9, help="higher = fewer inner lines")
p.add_argument("--rim", type=float, default=1.0, help="orange edge light on the character")
p.add_argument("--lens", type=float, default=35)
p.add_argument("--radius", type=float, default=5.0)
p.add_argument("--arc", type=float, default=45)
p.add_argument("--height", type=float, default=1.5)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
D = bpy.data
ROOT = f"output/step6/{a.faction}"

# --------------------------------------------------------------- flat textures
for im in list(D.images):
    stem = os.path.splitext(os.path.basename(im.filepath))[0]
    path = os.path.abspath(f"{ROOT}/6a_textures/{stem}.png")
    if stem and os.path.exists(path):
        im.user_remap(D.images.load(path, check_existing=True))
        print("QA flat texture:", stem)


# ------------------------------------------------------------------- materials
class T:
    def __init__(self, tree):
        self.n, self.l = tree.nodes, tree.links

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        else:
            sock.default_value = v

    def ramp(self, fac, stops):
        r = self.n.new("ShaderNodeValToRGB")
        e = r.color_ramp
        e.interpolation = "CONSTANT"
        while len(e.elements) < len(stops):
            e.elements.new(0.5)
        for k, (pos, c) in zip(e.elements, stops):
            k.position, k.color = pos, (*c, 1)
        self.l.new(fac, r.inputs[0])
        return r.outputs[0]

    def mix(self, blend, x, y, f=1.0):
        k = self.n.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", blend
        for s, v in (("Factor", f), ("A", x), ("B", y)):
            self.put(k.inputs[s], v)
        return k.outputs["Result"]

    def lit(self, shader):
        s = self.n.new("ShaderNodeShaderToRGB")
        self.l.new(shader.outputs[0], s.inputs[0])
        return s.outputs[0]

    def ink(self, line=True):
        """Per-pixel data for the outlines, written as render passes."""
        for name, sock, src in (
                ("ink_normal", "Color", self.n.new("ShaderNodeNewGeometry").outputs["Normal"]),
                ("ink_depth", "Value", self.n.new("ShaderNodeCameraData").outputs["View Z Depth"]),
                ("ink_off", "Value", 0.0 if line else 1.0)):
            o = self.n.new("ShaderNodeOutputAOV")
            o.aov_name = name
            self.put(o.inputs[sock], src)

    def out(self, colour):
        e = self.n.new("ShaderNodeEmission")
        self.put(e.inputs[0], colour)
        o = next(k for k in self.n if k.type == "OUTPUT_MATERIAL")
        self.l.new(e.outputs[0], o.inputs["Surface"])


SHADOW, MID, LIGHT = (0.22, 0.12, 0.20), (0.66, 0.42, 0.40), (1.45, 1.02, 0.72)
GLOSS = {"ArmorTextured": 0.30, "copper_pipe": 0.45, "copper_pipe_aged": 0.3, "rusty_pipe": 0.0}
ROOM = ("Floor", "Wall", "mat_")
for m in D.materials:
    if not m.node_tree or not m.users:
        continue
    t = T(m.node_tree)
    bs = next((k for k in t.n if k.type == "BSDF_PRINCIPLED"), None)
    if not bs:                       # neon tubes: already a flat emission
        t.ink(False)
        continue
    c = bs.inputs["Base Color"]
    base = c.links[0].from_socket if c.links else tuple(c.default_value)
    if m.name == "rusty_pipe":       # procedural rust becomes three flat patches
        k = t.n.new("ShaderNodeTexNoise")
        k.inputs["Scale"].default_value, k.inputs["Detail"].default_value = 3.5, 3
        t.l.new(t.n.new("ShaderNodeNewGeometry").outputs["Position"], k.inputs["Vector"])
        base = t.ramp(k.outputs[0], [(0.0, (0.075, 0.035, 0.028)), (0.47, (0.15, 0.055, 0.028)), (0.60, (0.27, 0.095, 0.035))])
    if m.name.startswith("Floor"):   # flat slabs with inked joints: the photo texture shimmers when flattened
        k = t.n.new("ShaderNodeTexBrick")
        k.offset, k.squash = 0.5, 1.0
        for q, v in (("Scale", 1.0), ("Brick Width", 2.0), ("Row Height", 2.0), ("Mortar Size", 0.012),
                     ("Mortar Smooth", 0.0), ("Bias", 0.0), ("Color1", (0.092, 0.070, 0.062, 1)),
                     ("Color2", (0.112, 0.084, 0.073, 1)), ("Mortar", (0.030, 0.020, 0.022, 1))):
            k.inputs[q].default_value = v
        t.l.new(t.n.new("ShaderNodeNewGeometry").outputs["Position"], k.inputs["Vector"])
        base = k.outputs["Color"]
    if m.name == "screen_display_mat":
        e = bs.inputs["Emission Color"]
        t.out(e.links[0].from_socket if e.links else base)
        t.ink(False)
        continue
    d = t.n.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (1, 1, 1, 1)
    room = m.name.startswith(ROOM)
    nrm = bs.inputs["Normal"]
    if nrm.links and not room and m.name != "rusty_pipe":
        nrm.links[0].from_node.inputs["Strength"].default_value = 0.6
        t.l.new(nrm.links[0].from_socket, d.inputs["Normal"])
    col = t.mix("MULTIPLY", base, t.ramp(t.lit(d), [(0.0, SHADOW), (0.14, MID), (0.50, LIGHT)]))
    gloss = 0.0 if room else GLOSS.get(m.name, 0.12)
    if gloss:
        g = t.n.new("ShaderNodeBsdfGlossy")
        g.inputs["Roughness"].default_value = 0.30
        col = t.mix("ADD", col, t.ramp(t.lit(g), [(0.0, (0, 0, 0)), (0.75, (gloss, gloss * .85, gloss * .65))]))
    if m.name == "ArmorTextured" and a.rim:
        f = t.n.new("ShaderNodeLayerWeight")
        f.inputs["Blend"].default_value = 0.5
        col = t.mix("ADD", col, t.ramp(f.outputs["Facing"],
                                       [(0.0, (0, 0, 0)), (0.80, (0.42 * a.rim, 0.13 * a.rim, 0.025 * a.rim))]))
    t.out(col)
    t.ink()

# --------------------------------------------------------------------- light
# One hard key light instead of 14 soft ones: cel shading needs readable shadows.
for o in sc.objects:
    if o.type == "LIGHT":
        o.hide_render = True
    if o.name.startswith(("Wall", "Ceiling", "Neon", "VPipe")):
        o.visible_shadow = False


def sun(name, frm, energy, colour=(1, 1, 1)):
    d = D.lights.new(name, "SUN")
    d.energy, d.color, d.angle = energy, colour, 0.0
    o = D.objects.new(name, d)
    o.rotation_euler = Vector(frm).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(o)


sun("toon_key", (-0.55, 0.45, 1.0), 3.2)
sun("toon_fill", (0.8, 0.5, 0.35), 0.35)
w = sc.world.node_tree
for k in [k for k in w.nodes if k.type == "BACKGROUND"]:      # the panorama must not light the scene
    lp = w.nodes.new("ShaderNodeLightPath")
    w.links.new(lp.outputs["Is Camera Ray"], k.inputs["Strength"])

# ------------------------------------------------------------------- cameras
# Same orbit as step3_render_armor.py, both sides stored in the file.
tgt = D.objects["CamTarget"]
cams = {}
for side in ("front", "back"):
    cd = D.cameras.new(f"Cam_{side}")
    cd.lens = a.lens
    o = D.objects.new(cd.name, cd)
    sc.collection.objects.link(o)
    k = o.constraints.new("TRACK_TO")
    k.target, k.track_axis, k.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    cams[side] = o
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f)
    q = math.radians(-a.arc + 2 * a.arc * (f - sc.frame_start) / (sc.frame_end - sc.frame_start))
    c = tgt.matrix_world.translation
    for side, s in (("front", 1), ("back", -1)):
        cams[side].location = (c.x + a.radius * math.sin(q), c.y + s * a.radius * math.cos(q), c.z + a.height)
        cams[side].keyframe_insert("location", frame=f)
sc.camera = cams["front"]

# ------------------------------------------------------------------ outlines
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


def edge(sock, kind):
    return node("CompositorNodeRGBToBW", node("CompositorNodeFilter", sock, Type=kind))


# 1/depth is linear across any flat surface on screen: floors give no false lines
near = m_("DIVIDE", 1.0, m_("MAXIMUM", rl.outputs["ink_depth"], 0.1))
sil = m_("MULTIPLY", m_("SUBTRACT", edge(near, "Laplace"), 0.0022), 260, True)
sil = node("CompositorNodeDilateErode", sil, Size=1)
crease = m_("MULTIPLY", m_("SUBTRACT", edge(rl.outputs["ink_normal"], "Sobel"), a.crease), 1.5, True)
off = node("CompositorNodeDilateErode", m_("GREATER_THAN", rl.outputs["ink_off"], 0.02), Size=1)
line = m_("MULTIPLY", m_("MAXIMUM", sil, m_("MULTIPLY", crease, 0.8)), m_("SUBTRACT", 1.0, off))
line = m_("MULTIPLY", line, a.ink, True)
line = node("CompositorNodeBlur", node("CompositorNodeAntiAliasing", line), Size=(1, 1))
mx = n.new("ShaderNodeMix")
mx.data_type = "RGBA"
l.new(line, mx.inputs["Factor"])
l.new(rl.outputs["Image"], mx.inputs["A"])
mx.inputs["B"].default_value = (0.008, 0.004, 0.008, 1)
gl = n.new("CompositorNodeGlare")
for s, v in (("Type", "Bloom"), ("Threshold", 0.9), ("Strength", 0.12), ("Size", 0.5)):
    gl.inputs[s].default_value = v
l.new(mx.outputs["Result"], gl.inputs["Image"])
out = n.new("NodeGroupOutput")
l.new(gl.outputs["Image"], out.inputs[0])
sc.compositing_node_group = t

r = sc.render
r.engine = "BLENDER_EEVEE"
r.use_motion_blur = False
r.fps = 24
sc.eevee.taa_render_samples = 16
sc.eevee.use_raytracing = False
sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100

for m in D.materials:                      # drop texture nodes that no longer feed the output
    if not m.node_tree:
        continue
    keep, todo = set(), [k for k in m.node_tree.nodes if k.type in ("OUTPUT_MATERIAL", "OUTPUT_AOV")]
    while todo:
        k = todo.pop()
        if k.name not in keep:
            keep.add(k.name)
            todo += [x.from_node for s in k.inputs for x in s.links]
    for k in list(m.node_tree.nodes):
        if k.name not in keep and k.type == "TEX_IMAGE":
            m.node_tree.nodes.remove(k)
D.orphans_purge(do_recursive=True)
missing = [i.name for i in D.images if i.source == "FILE" and not i.packed_file
           and not os.path.exists(bpy.path.abspath(i.filepath))]
assert not missing, f"missing textures: {missing}"
path = os.path.abspath(f"{ROOT}/6b_scene/scene_toon.blend")
os.makedirs(os.path.dirname(path), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("QA saved", path)

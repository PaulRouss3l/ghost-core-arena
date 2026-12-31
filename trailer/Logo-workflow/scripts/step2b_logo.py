"""Step 2b - The logo in 3D: empty helmet, core of an AI inside, title. Cel look with sober metal (EEVEE).

  blender --background --python-exit-code 1 --python scripts/step2b_logo.py

Drawn after the idea chosen by the user, output/step1/helm_s2.png. Logo in the XY plane, facing +Z.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Bridge-workflow/scripts"))
import cel  # noqa: E402
from cel import Mesh, N, glow, outlines  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
D, V, sc = bpy.data, Vector, bpy.context.scene
UP = .53                                                 # height of the helmet above the centre of the logo
# plates, right half, in px of the idea: (x from the axis, y). Then the height of three points: the plate is flat
PLATES = {
    "crown": ([(-1.5, 89), (166, 155), (128, 272), (-1.5, 272)], ((0, 89, .34), (163, 154, .20), (0, 269, .56))),
    "brow": ([(-1.5, 274), (101, 274), (85, 333), (-1.5, 284)], ((0, 274, .43), (101, 274, .33), (85, 333, .20))),
    "temple": ([(167, 155), (231, 248), (224, 277), (259, 402), (259, 456), (104, 344), (128, 274)], ((167, 157, .19), (104, 342, .45), (257, 430, .06))),
    "side": ([(235, 253), (268, 394), (261, 400), (227, 277)], ((235, 253, .02), (227, 277, .05), (268, 394, -.06))),
    "ear": ([(262, 404), (287, 410), (287, 551), (262, 566)], ((262, 404, .04), (262, 566, .04), (287, 480, -.03))),
    "bar": ([(248, 459), (257, 459), (257, 530), (248, 530)], ((248, 459, .02), (257, 459, .0), (248, 530, .02))),
    "jaw": ([(257, 533), (261, 556), (238, 601), (119, 751), (101, 886), (74, 912), (56, 917), (57, 724), (104, 699)], ((257, 533, .07), (57, 724, .47), (101, 886, .33))),
    "cheek": ([(263, 570), (236, 715), (106, 868), (125, 753), (243, 604)], ((125, 753, .33), (263, 570, .0), (106, 868, .26))),
}


def metal(name, colour, gloss=.5, vary=.06):
    """flat steps of light, thin brushed lines, hard highlight that moves with the light"""
    m = D.materials.new(name)
    t = N(m)
    tone = t.n.new("ShaderNodeAttribute")
    tone.attribute_name = "tone"
    c = t.mix("MIX", tuple(v * (1 - vary) for v in colour), tuple(v * (1 + vary) for v in colour), tone.outputs["Fac"])
    co, mp, no = t.n.new("ShaderNodeTexCoord"), t.n.new("ShaderNodeMapping"), t.n.new("ShaderNodeTexNoise")
    mp.inputs["Rotation"].default_value, mp.inputs["Scale"].default_value = (0, 0, .62), (1.2, 120, 1)
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 1.6, 2
    t.l.new(co.outputs["Object"], mp.inputs["Vector"])
    t.l.new(mp.outputs[0], no.inputs["Vector"])
    c = t.mix("MULTIPLY", c, t.ramp(no.outputs[0], [(0, (.88, .89, .90)), (.38, (1, 1, 1)), (.66, (1.08, 1.08, 1.08))]))
    g, s = t.n.new("ShaderNodeBsdfGlossy"), t.n.new("ShaderNodeShaderToRGB")
    g.inputs["Roughness"].default_value = .38
    t.l.new(g.outputs[0], s.inputs[0])
    shine = t.ramp(s.outputs[0], [(0, (0, 0, 0)), (.30, (gloss * .18,) * 3), (.75, (gloss * .5,) * 3), (1.0, (gloss,) * 3)])
    t.out(t.mix("ADD", t.mix("MULTIPLY", c, t.light()), shine))
    return m


cel.TONES = [(0, (.045, .055, .075)), (.03, (.14, .165, .195)), (.10, (.32, .35, .385)), (.24, (.60, .63, .66)), (.48, (.95, .96, .96)), (.95, (1.25, 1.25, 1.22))]
cel.WOBBLE = [0, 1]
TEAL = (.20, .72, .62)
STEEL, MID, DARK, BONE = metal("steel", (.33, .365, .385)), metal("mid_steel", (.225, .25, .27), .4), metal("dark_steel", (.15, .17, .19), .3), metal("bone", (.80, .82, .80), .25, .0)
CORE, LINE, GREY = glow("core", TEAL, 1.25), glow("teal", TEAL, .85), glow("grey", (.30, .35, .37), 1)


def coll(name):
    c = D.collections.new(name)
    sc.collection.children.link(c)
    return c


helmet, core, title, lights = (coll(n) for n in ("helmet", "core", "title", "lights"))
px = lambda x, y, s=1: V((s * x / 400, (503 - y) / 400, 0))


def plate(name, pts, three, s):
    a, b, c = (px(x, y, s) + V((0, 0, z)) for x, y, z in three)
    n = (b - a).cross(c - a)
    front = []
    for x, y in pts:
        q = px(x, y, s)
        front.append(V((q.x, q.y, a.z - (n.x * (q.x - a.x) + n.y * (q.y - a.y)) / n.z)))
    if sum(p.x * q.y - q.x * p.y for p, q in zip(front, front[1:] + front[:1])) < 0:
        front.reverse()                                  # counter-clockwise, seen from the front
    k = len(front)
    mid = sum(front, V()) / k
    o = Mesh(name, Matrix.Translation(mid + V((0, UP, 0))))
    back = [q - V((0, 0, .15)) for q in front]
    thin = name.startswith(("bar", "side", "ear"))
    o.add([q - mid for q in front + back], [tuple(range(k)), tuple(reversed(range(k, 2 * k)))] + [(i, k + i, k + (i + 1) % k, (i + 1) % k) for i in range(k)],
          DARK if name.startswith(("brow", "ear", "bar")) else MID if name.startswith(("cheek", "side")) else STEEL, Matrix(), .008 if thin else .030)
    o.done(helmet)


for name, (pts, three) in PLATES.items():
    for s, side in ((1, "R"), (-1, "L")):
        plate(f"{name}_{side}", pts, three, s)

# core: octahedron in an open ring
g = Mesh("core_gem", Matrix.Translation((0, UP - .015, .12)))
r, h = .088, .098
g.add([(0, h, 0), (r, 0, 0), (0, -h, 0), (-r, 0, 0), (0, 0, r), (0, 0, -r)], [(4, 1, 0), (4, 0, 3), (4, 3, 2), (4, 2, 1), (5, 0, 1), (5, 3, 0), (5, 2, 3), (5, 1, 2)], CORE)
gem = g.done(core)
t = N(CORE)                                              # cut stone: every facet has its own flat tone
geo, dot = t.n.new("ShaderNodeNewGeometry"), t.n.new("ShaderNodeVectorMath")
dot.operation, dot.inputs[1].default_value = "DOT_PRODUCT", (-.55, .75, .10)
t.l.new(geo.outputs["Normal"], dot.inputs[0])
add = t.n.new("ShaderNodeMath")
add.inputs[1].default_value = .5
t.l.new(dot.outputs["Value"], add.inputs[0])
power = t.n.new("ShaderNodeValue")
power.name, power.outputs[0].default_value = "power", 1.0
t.out(t.mix("MULTIPLY", t.ramp(add.outputs[0], [(0, (.07, .34, .31)), (.32, (.18, .62, .55)), (.62, (.42, .95, .84)), (.95, (.85, 1.15, 1.08))]), power.outputs[0]), False)
halo = D.materials.new("halo")                           # soft light around the core
halo.use_nodes = True
nn, ll = halo.node_tree.nodes, halo.node_tree.links
nn.clear()
tc, gr, rp, em, tr, mx, out = (nn.new("ShaderNode" + k) for k in ("TexCoord", "TexGradient", "ValToRGB", "Emission", "BsdfTransparent", "AddShader", "OutputMaterial"))
gr.gradient_type = "SPHERICAL"
rp.color_ramp.interpolation = "EASE"
rp.color_ramp.elements[1].color = (.010, .062, .054, 1)
ll.new(tc.outputs["Object"], gr.inputs[0])
ll.new(gr.outputs[0], rp.inputs[0])
ll.new(rp.outputs[0], em.inputs[0])
ll.new(em.outputs[0], mx.inputs[0])
ll.new(tr.outputs[0], mx.inputs[1])
ll.new(mx.outputs[0], out.inputs["Surface"])
halo.surface_render_method = "BLENDED"
em.name = "power"
g = Mesh("core_halo", Matrix.Translation((0, UP - .015, -.25)))
g.add([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], halo)
g.done(core).scale = (.40, .40, 1)
g = Mesh("core_ring", Matrix.Translation((0, UP - .045, .10)))
n, r0, r1, a0, a1 = 72, .262, .294, 128, 128 + 332
q = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
v = [(rr * math.cos(a), rr * math.sin(a), z) for a in q for rr, z in ((r0, .012), (r1, .012), (r1, -.012), (r0, -.012))]
f = [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(n) for j in range(4)] + [(3, 2, 1, 0), tuple(4 * n + j for j in range(4))]
g.add(v, f, STEEL)
ring = g.done(core)
ring.data.flip_normals() if ring.data.polygons[0].normal.z < 0 else None


def text(name, words, size, gap, y, mat, depth):
    c = D.curves.new(name, "FONT")
    c.body, c.size, c.space_character, c.align_x = words, size, gap, "CENTER"
    c.font = D.fonts.load(os.path.abspath(f"output/step2/2a_font/{name}.ttf"))
    c.extrude, c.bevel_depth, c.bevel_resolution = depth, depth * .28, 0
    c.materials.append(mat)
    o = D.objects.new(name, c)
    title.objects.link(o)
    bpy.context.view_layer.update()
    lo, hi = min(q[0] for q in o.bound_box), max(q[0] for q in o.bound_box)
    o.location = (-(lo + hi) / 2, y, 0)                  # the space after the last letter must not count
    return (hi - lo) / 2


w = text("title", "GHOST CORE", .475, 1.12, -1.04, BONE, .022)
u = text("arena", "ARENA", .215, 1.95, -1.385, LINE, .004)
for s, side in ((-1, "L"), (1, "R")):
    g = Mesh(f"line_{side}", Matrix.Translation((s * (u + .13), -1.31, 0)))     # grows from its inner end
    g.box((s * (w - u - .13) / 2, 0, 0), (w - u - .13, .008, .004), GREY, Matrix(), 0)
    g.done(title)


def area(name, at, to, size, energy, colour):
    l = D.lights.new(name, "AREA")
    l.size, l.energy, l.color = size, energy, colour
    o = D.objects.new(name, l)
    o.matrix_world = Matrix.Translation(at) @ (V(to) - V(at)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    lights.objects.link(o)


area("key", (3.4, 4.4, 3.3), (0, .3, 0), 1.2, 185, (1, .985, .95))
area("rim", (-4.8, 1.0, 1.7), (0, .5, 0), 1.0, 62, (.55, .88, 1))
area("front", (0, -3.6, 3.0), (0, -1.1, 0), 1.6, 105, (.92, .96, 1))
l = D.lights.new("core_light", "POINT")
l.energy, l.color, l.shadow_soft_size = 6, (.25, 1, .85), .1
o = D.objects.new(l.name, l)
o.location = (0, UP, .30)
lights.objects.link(o)
w = sc.world = D.worlds.new("black")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
c = D.cameras.new("Cam_logo")
c.lens, c.clip_end = 73, 100
cam = D.objects.new("Cam_logo", c)
cam.location = (0, .09, 12)
sc.collection.objects.link(cam)
sc.camera = cam
outlines(sc)
sc.eevee.shadow_pool_size = "1024"
path = os.path.abspath("output/step2/2b_logo/logo.blend")
os.makedirs(os.path.dirname(path), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("QA saved", path, len(helmet.objects), "plates, title half width", round((hi := max(D.objects["title"].bound_box, key=lambda q: q[0])[0]), 2))

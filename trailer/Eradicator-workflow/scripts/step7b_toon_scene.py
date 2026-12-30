"""Step 7b - Cel-shaded version of the final shot (EEVEE). The input .blend is not modified.

  blender --background output/step5/5a_scene/eradicator_shot.blend --python-exit-code 1 \
    --python scripts/step7b_toon_scene.py

Armed ship: same command on step8/8e_scene/eradicator_armed.blend, with --output.
"""
import argparse
import math
import os
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("--textures", default="output/step7/7a_textures")
p.add_argument("--output", default="output/step7/7b_scene/eradicator_toon.blend")
p.add_argument("--ink", type=float, default=1.0, help="outline strength, 0 = none")
p.add_argument("--crease", type=float, default=0.75, help="higher = fewer inner lines")
p.add_argument("--nebula", type=float, default=1.0)
p.add_argument("--stars", type=float, default=2.5)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
sc = bpy.context.scene
D = bpy.data


def image(name):
    return D.images.load(os.path.abspath(f"{a.textures}/{name}.png"), check_existing=True)


def fresh(mat):
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat.node_tree


def ink_data(t, line):
    """Per-pixel data for the outlines, written as render passes: normal, distance, line on/off."""
    n, l = t.nodes, t.links
    for name, src in (("ink_normal", n.new("ShaderNodeNewGeometry").outputs["Normal"]),
                      ("ink_depth", n.new("ShaderNodeCameraData").outputs["View Distance"])):
        o = n.new("ShaderNodeOutputAOV")
        o.aov_name = name
        l.new(src, o.inputs["Color" if name == "ink_normal" else "Value"])
    o = n.new("ShaderNodeOutputAOV")
    o.aov_name = "ink_off"
    o.inputs["Value"].default_value = 0.0 if line else 1.0


def ramp(t, fac, stops):
    r = t.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp
    e.interpolation = "CONSTANT"
    while len(e.elements) < len(stops):
        e.elements.new(0.5)
    for k, (pos, c) in zip(e.elements, stops):
        k.position, k.color = pos, (*c, 1)
    t.links.new(fac, r.inputs[0])
    return r.outputs[0]


def mix(t, blend, x, y, f=1.0):
    k = t.nodes.new("ShaderNodeMix")
    k.data_type, k.blend_type = "RGBA", blend
    for s, v in (("Factor", f), ("A", x), ("B", y)):
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, k.inputs[s])
        else:
            k.inputs[s].default_value = v
    return k.outputs["Result"]


def lit(t, shader):
    s = t.nodes.new("ShaderNodeShaderToRGB")
    t.links.new(shader.outputs[0], s.inputs[0])
    return s.outputs[0]


def patches(t, c):
    """Uneven flat patches, like the palette of the hull texture."""
    n = t.nodes
    tc, k = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise")
    t.links.new(tc.outputs["Object"], k.inputs["Vector"])
    k.inputs["Scale"].default_value, k.inputs["Detail"].default_value, k.inputs["Distortion"].default_value = 26, 1.5, .6
    grey = sum(c) / 3
    tint = lambda f, s: tuple(min(1, (v * s + grey * (1 - s)) * f) for v in c)
    return ramp(t, k.outputs[0], [(0, tint(.42, .8)), (.38, tint(.70, .85)), (.47, c), (.57, tint(1.25, .72)), (.65, tint(1.05, .45))])


def toon(mat, base, gloss, side=None, patchy=False):
    """Flat colour x 3 light steps (cold shadow, mid, light) + a hard highlight."""
    t = fresh(mat)
    n = t.nodes
    if isinstance(base, str):
        tex = n.new("ShaderNodeTexImage")
        tex.image = image(base)
        base = tex.outputs[0]
        if side:        # weapons: steep faces have their own colour, see step8d
            sd, xf, sep = n.new("ShaderNodeTexImage"), n.new("ShaderNodeVectorTransform"), n.new("ShaderNodeSeparateXYZ")
            sd.image = image(side)
            xf.vector_type, xf.convert_from, xf.convert_to = "NORMAL", "WORLD", "OBJECT"
            t.links.new(n.new("ShaderNodeNewGeometry").outputs["Normal"], xf.inputs["Vector"])
            t.links.new(xf.outputs["Vector"], sep.inputs["Vector"])
            k = n.new("ShaderNodeMath")
            k.operation = "LESS_THAN"
            k.inputs[1].default_value = 0.3
            t.links.new(sep.outputs["Z"], k.inputs[0])
            base = mix(t, "MIX", base, sd.outputs[0], k.outputs[0])
    else:
        base = patches(t, base) if patchy else (*base, 1)
    d = n.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (1, 1, 1, 1)
    c = mix(t, "MULTIPLY", base, ramp(t, lit(t, d), [
        (0.0, (0.13, 0.12, 0.26)), (0.16, (0.50, 0.44, 0.58)), (0.52, (1.12, 1.06, 1.0))]))
    g = n.new("ShaderNodeBsdfGlossy")
    g.inputs["Roughness"].default_value = 0.32
    c = mix(t, "ADD", c, ramp(t, lit(t, g), [(0.0, (0, 0, 0)), (0.80, (gloss,) * 3)]))
    e = n.new("ShaderNodeEmission")
    t.links.new(c, e.inputs[0])
    t.links.new(e.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    ink_data(t, True)


for name, base, gloss in (("hull_top", "hull_toon", 0.22), ("hull_belly", "hull_toon", 0.22),
                          ("hull_side", "hull_toon", 0.22), ("debris_hull", "hull_toon", 0.15),
                          ("debris_torn_metal", (0.10, 0.08, 0.09), 0.2),
                          ("nozzle_metal", (0.17, 0.15, 0.17), 0.35),
                          ("muzzle_metal", (0.33, 0.33, 0.36), 0.35), ("muzzle_bore", (0.012, 0.01, 0.02), 0.0)):
    if name in D.materials:
        toon(D.materials[name], base, gloss)
TOON_STERN = {"paint": (.56, .195, .105), "tan": (.44, .31, .225), "steel": (.30, .29, .32), "dark": (.060, .052, .070),
              "copper": (.50, .155, .055), "fin": (.50, .49, .52), "floor": (.022, .016, .028)}
for m in list(D.materials):         # weapons of step 8, if the scene has them
    if m.name.startswith("weapon_") and m.users:
        toon(m, m.name + "_color", 0.25, m.name + "_side")
    elif m.name.startswith("stern_") and m.users:       # rebuilt stern, see step8h
        toon(m, TOON_STERN[m.name[6:]], 0.25, patchy=m.name[6:] in ("paint", "tan", "steel"))


def flat(mat, colour, back_only):
    t = fresh(mat)
    n, l = t.nodes, t.links
    e = n.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*colour, 1)
    out = n.new("ShaderNodeOutputMaterial")
    if back_only:       # only the far side is drawn, so nested flames show inside each other
        m, tr = n.new("ShaderNodeMixShader"), n.new("ShaderNodeBsdfTransparent")
        l.new(n.new("ShaderNodeNewGeometry").outputs["Backfacing"], m.inputs[0])
        l.new(tr.outputs[0], m.inputs[1])
        l.new(e.outputs[0], m.inputs[2])
        l.new(m.outputs[0], out.inputs["Surface"])
        mat.surface_render_method = "DITHERED"
    else:
        l.new(e.outputs[0], out.inputs["Surface"])
    ink_data(t, False)


flat(D.materials["engine_core"], (1.0, 0.86, 0.50), False)

# ------------------------------------------------- shots of step 8j, if any
TOON_SHELL = {"paint": (.80, .50, .06), "cream": (.80, .72, .48), "steel": (.36, .36, .40), "dark": (.05, .045, .06),
              "copper": (.62, .24, .08), "blue": (.30, .50, .64), "bright": (.80, .93, 1.0)}
TOON_FX = {"gun": ((1, .22, .015), (1, .56, .06), (1, .93, .62)), "hvd": ((1, .36, .02), (1, .74, .12), (1, .97, .78)),
           "rail": ((.10, .16, .95), (.34, .50, 1), (.90, .94, 1))}
for m in list(D.materials):
    if not m.users:
        continue
    if m.name.startswith("shell_"):
        toon(m, TOON_SHELL[m.name[6:]], 0.45)
        t = m.node_tree         # far away, the outline would be thicker than the projectile
        o = next(x for x in t.nodes if x.type == "OUTPUT_AOV" and x.aov_name == "ink_off")
        k = t.nodes.new("ShaderNodeMath")
        k.operation = "GREATER_THAN"
        k.inputs[1].default_value = 0.45
        t.links.new(t.nodes.new("ShaderNodeCameraData").outputs["View Distance"], k.inputs[0])
        t.links.new(k.outputs[0], o.inputs["Value"])
    elif m.name == "fx_smoke":
        toon(m, (.74, .66, .66), 0.0)
        next(x for x in m.node_tree.nodes if x.type == "OUTPUT_AOV" and x.aov_name == "ink_off").inputs["Value"].default_value = 1
    elif m.name.startswith("fx_"):
        _, kind, layer = m.name.split("_")
        flat(m, TOON_FX[kind][int(layer[-1])], True)

# ---------------------------------------------------------------------- flames
noise = D.textures.new("flame_noise", "CLOUDS")
noise.noise_scale, noise.noise_depth = 0.055, 1
SEG, RINGS = 48, 60
for side in "LR":
    jet = D.objects[f"exhaust_{side}"]
    jet.hide_render = jet.hide_viewport = True
    flow = D.objects.new(f"flame_flow_{side}", None)        # moving this empty makes the flame stream
    sc.collection.objects.link(flow)
    flow.parent, flow.matrix_parent_inverse = jet.parent, jet.matrix_parent_inverse
    flow.location = jet.location
    drv = flow.driver_add("location", 1).driver
    # new drawing every 2 frames, like hand-drawn animation
    drv.expression = f"{jet.location.y} - floor(frame / 2) * 0.034"
    flow.scale = (1, 2.4, 1)
    for k, (length, rad, col, wobble) in enumerate((
            (0.74, 0.0355, (0.80, 0.085, 0.012), 0.034), (0.52, 0.0285, (1.0, 0.27, 0.02), 0.024),
            (0.31, 0.0210, (1.0, 0.72, 0.20), 0.013))):
        v, f = [], []
        for i in range(RINGS + 1):
            s = i / RINGS
            q = rad * (1 - s) ** 0.62 * (1 + 0.35 * math.sin(math.pi * min(1, s * 2.2)))
            v += [(q * math.cos(2 * math.pi * j / SEG), -length * s, q * 1.15 * math.sin(2 * math.pi * j / SEG))
                  for j in range(SEG)]
        for i in range(RINGS):
            f += [(i * SEG + j, i * SEG + (j + 1) % SEG, (i + 1) * SEG + (j + 1) % SEG, (i + 1) * SEG + j)
                  for j in range(SEG)]
        me = D.meshes.new(f"flame_{side}{k}")
        me.from_pydata(v, [], f)
        # normals outwards
        if me.polygons[0].normal.dot(me.polygons[0].center - me.polygons[0].center * 0) < 0:
            me.flip_normals()
        me.shade_smooth()
        mat = D.materials.get(f"flame_{k}") or D.materials.new(f"flame_{k}")
        flat(mat, col, True)
        me.materials.append(mat)
        o = D.objects.new(me.name, me)
        sc.collection.objects.link(o)
        o.parent, o.matrix_parent_inverse, o.location = jet.parent, jet.matrix_parent_inverse, jet.location
        o.visible_shadow = False
        vg = o.vertex_groups.new(name="wobble")             # calm at the nozzle, wild at the tip
        for i in range(RINGS + 1):
            vg.add(range(i * SEG, (i + 1) * SEG), min(1, 1.5 * i / RINGS, 6 * (1 - i / RINGS)), "REPLACE")
        m = o.modifiers.new("wobble", "DISPLACE")
        m.texture, m.texture_coords, m.texture_coords_object = noise, "OBJECT", flow
        m.vertex_group, m.strength, m.mid_level = "wobble", wobble * 2.2, 0.5

# ------------------------------------------------------------------ light + sky
D.objects["sun"].data.energy = 3.4
for x in D.lights:
    if x.name.startswith("fx_light"):
        x.use_shadow = False
D.objects["sun"].data.angle = 0.0          # hard shadow edge
D.objects["nebula_rim"].data.energy = 0.9
D.objects["nebula_fill"].data.energy = 0.12
for o in sc.objects:
    if o.name.startswith("engine_light"):
        o.hide_render = True

w = sc.world.node_tree
env = {n.image.name.split(".")[0]: n for n in w.nodes if n.type == "TEX_ENVIRONMENT"}
sky = image("nebula_toon")
env["nebula_4k"].image = sky
bg = {k: n.outputs[0].links[0].to_node for k, n in env.items()}
# the sky is seen by the camera but does not light the ship: flat steps stay flat
lp = w.nodes.new("ShaderNodeLightPath")
for k, val in (("nebula_4k", a.nebula), ("stars_8k", a.stars)):
    s = bg[k].inputs["Strength"]
    for l in list(s.links):
        w.links.remove(l)
    m = w.nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    m.inputs[1].default_value = val
    w.links.new(lp.outputs["Is Camera Ray"], m.inputs[0])
    w.links.new(m.outputs[0], s)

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


def math_(op, x, y=0.0, clamp=False):
    k = n.new("ShaderNodeMath")
    k.operation, k.use_clamp = op, clamp
    for s, v in zip(k.inputs, (x, y)):
        if isinstance(v, bpy.types.NodeSocket):
            l.new(v, s)
        else:
            s.default_value = v
    return k.outputs[0]


def edge(sock, kind):
    f = n.new("CompositorNodeFilter")
    f.inputs["Type"].default_value = kind
    l.new(sock, f.inputs["Image"])
    return f.outputs[0]


def grow(sock, size):
    d = n.new("CompositorNodeDilateErode")
    d.inputs["Size"].default_value = size
    l.new(sock, d.inputs[0])
    return d.outputs[0]


def grey(sock):
    b = n.new("CompositorNodeRGBToBW")
    l.new(sock, b.inputs[0])
    return b.outputs[0]


# silhouettes: jump in distance, relative to the distance. Background has distance 0.
dep = rl.outputs["ink_depth"]
near = math_("DIVIDE", 1.0, math_("ADD", math_("MULTIPLY", dep, 1.0), 0.6))
sil = math_("MULTIPLY", math_("SUBTRACT", grey(edge(near, "Laplace")), 0.0035), 160, True)
sil = grow(sil, 1)
crease = math_("MULTIPLY", math_("SUBTRACT", grey(edge(rl.outputs["ink_normal"], "Sobel")), a.crease), 1.5, True)
off = grow(math_("GREATER_THAN", rl.outputs["ink_off"], 0.02), 3)
line = math_("MULTIPLY", math_("MAXIMUM", sil, math_("MULTIPLY", crease, 0.85)), math_("SUBTRACT", 1.0, off))
line = math_("MULTIPLY", line, a.ink, True)
gl = n.new("CompositorNodeGlare")
gl.inputs["Type"].default_value = "Bloom"
gl.inputs["Threshold"].default_value = 0.75
gl.inputs["Strength"].default_value = 0.12
gl.inputs["Size"].default_value = 0.5
mx = n.new("ShaderNodeMix")
mx.data_type = "RGBA"
l.new(rl.outputs["Image"], mx.inputs["A"])
mx.inputs["B"].default_value = (0.006, 0.004, 0.012, 1)
aa = n.new("CompositorNodeAntiAliasing")      # the ink passes are not anti-aliased
l.new(line, aa.inputs["Image"])
soft = n.new("CompositorNodeBlur")
soft.inputs["Size"].default_value = (1, 1)
l.new(aa.outputs[0], soft.inputs["Image"])
l.new(soft.outputs[0], mx.inputs["Factor"])
l.new(mx.outputs["Result"], gl.inputs["Image"])
out = n.new("NodeGroupOutput")
l.new(gl.outputs["Image"], out.inputs[0])
sc.compositing_node_group = t

r = sc.render
r.engine = "BLENDER_EEVEE"
r.use_motion_blur = False
sc.eevee.taa_render_samples = 16
sc.eevee.use_raytracing = False
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100

D.orphans_purge(do_recursive=True)
path = os.path.abspath(a.output)
os.makedirs(os.path.dirname(path), exist_ok=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("QA saved", path)

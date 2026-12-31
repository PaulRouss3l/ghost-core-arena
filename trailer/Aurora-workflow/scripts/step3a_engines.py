"""Step 3a - Engine bank on the stern, exhaust (green: plasma jets on), lit windows.

  blender --background output/step2_hd/2d_mesh/aurora_round.blend --python-exit-code 1 --python scripts/step3a_engines.py -- [options]

The input .blend is only read. Positions: engineSlots of aurora.ship (HIGH_TECH style), aligned on the cells drawn
in the sprite. Two small jets on the flanks (`SIDE`).
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--output", default="output/step3/3a_engines/aurora_engines.blend")
p.add_argument("--power", type=float, default=1.0, help="exhaust brightness")
p.add_argument("--mode", choices=("jets", "cruise"), default="jets", help="jets: green, ship system on; cruise: blue")
p.add_argument("--length", type=float, default=1.0, help="exhaust length, 1 = length in the game")
p.add_argument("--shell", help="mask of the armour (shell.png, step 2c with --shell or --seams): ceramic finish without brown tints. Default: painted finish of step 2d")
p.add_argument("--jet-out", type=float, default=2.0, help="axis of the flank jets outside the hull edge, sprite px (radius 2.5)")
p.add_argument("--windows", type=float, default=1.2, help="brightness of the blue windows")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
# linear colours: edge of the flame, heart of the flame, glowing core, light on the hull
EDGE, HEART, HOT, LIGHT = {"jets": ((.01, .85, .30), (.30, 1, .62), (.16, 1, .48), (.12, 1, .45)),
                           "cruise": ((.03, .20, 1), (.25, .62, 1), (.16, .48, 1), (.16, .46, 1))}[a.mode]
D, PX, PLANE = bpy.data, 1 / 160, 2.0
#          x sprite, width, height, exponent (2 = round, 6 = rounded box), exhaust length in px
ENGINES = [(28.8, 5.4, 7.0, 6, 48), (35.4, 5.4, 7.6, 6, 48), (43.5, 7.6, 9.6, 2, 64), (51.0, 4.8, 8.6, 6, 48), (56.4, 4.8, 8.8, 6, 48),
           (62.5, 5.0, 9.0, 6, 48), (69.0, 7.0, 10.4, 2, 80), (75.5, 5.0, 9.0, 6, 48), (81.6, 4.8, 8.8, 6, 48), (87.0, 4.8, 8.6, 6, 48),
           (94.5, 7.6, 9.6, 2, 64), (102.6, 5.4, 7.6, 6, 48), (109.2, 5.4, 7.0, 6, 48)]
# flank jets: x, y of the sprite, angle in the game (180 = straight back), diameter, exhaust length
SIDE = [(14, 141, 160, 5.0, 26), (116, 146, 190, 5.0, 26)]
hull = D.objects.get("eradicator") or D.objects["aurora"]
hull.name = "aurora"
col = D.collections.new("engines")
bpy.context.scene.collection.children.link(col)
co = np.empty(len(hull.data.vertices) * 3, np.float32)
hull.data.vertices.foreach_get("co", co)
co = co.reshape(-1, 3) / PX


def principled(name, colour, metal, rough, emission=None, strength=0):
    m = D.materials.new(name)
    m.diffuse_color = (*colour, 1)                       # read by the toon script
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
    if emission:
        b.inputs["Emission Color"].default_value = (*emission, 1)
        b.inputs["Emission Strength"].default_value = strength
    else:
        n, l = m.node_tree.nodes, m.node_tree.links      # heat stains
        tc, noise, mix = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMix")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 60, 5
        l.new(tc.outputs["Object"], noise.inputs["Vector"])
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*[c * .45 for c in colour], 1)
        mix.inputs["B"].default_value = (*[min(1, c * 1.4) for c in colour], 1)
        l.new(noise.outputs[0], mix.inputs["Factor"])
        l.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


STEEL = principled("nozzle_metal", (.26, .27, .29), .85, .36)
SHELL = principled("nozzle_shell", (.13, .15, .17), .6, .42)
CORE = principled("engine_core", (0, 0, 0), 0, 1, HOT, 16 * a.power)


def exhaust():
    """volume in unit space: radius 1, y from 0 to -1"""
    m = D.materials.new("exhaust")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n["Principled BSDF"])

    def f(op, *v):
        k = n.new("ShaderNodeMath")
        k.operation = op
        for s, q in zip(k.inputs, v):
            l.new(q, s) if isinstance(q, bpy.types.NodeSocket) else setattr(s, "default_value", q)
        return k.outputs[0]

    obj = n.new("ShaderNodeTexCoord").outputs["Object"]
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(obj, sep.inputs[0])
    t = f("MINIMUM", f("MAXIMUM", f("MULTIPLY", sep.outputs[1], -1), 0), 1)
    mp = n.new("ShaderNodeMapping")
    l.new(obj, mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (1, 2.2, 1)
    mp.inputs["Location"].driver_add("default_value", 1).driver.expression = "frame * 0.12"
    turb = n.new("ShaderNodeTexNoise")
    turb.noise_dimensions = "4D"
    turb.inputs["Scale"].default_value, turb.inputs["Detail"].default_value = 1.6, 3
    l.new(mp.outputs[0], turb.inputs["Vector"])
    l.new(f("MULTIPLY", n.new("ShaderNodeObjectInfo").outputs["Random"], 50), turb.inputs["W"])
    r = f("SQRT", f("ADD", f("POWER", sep.outputs[0], 2), f("POWER", sep.outputs[2], 2)))
    r = f("DIVIDE", r, f("SUBTRACT", 1.0, f("MULTIPLY", t, .55)))
    r = f("MAXIMUM", f("ADD", r, f("MULTIPLY", f("SUBTRACT", turb.outputs[0], .5), f("ADD", .25, f("MULTIPLY", t, 1.8)))), 0)
    add = n.new("ShaderNodeAddShader")
    for i, (c, sharp, fade, e) in enumerate((((*EDGE, 1), -3.0, 2.0, 60), ((*HEART, 1), -10.0, 5.0, 260))):
        s = n.new("ShaderNodeEmission")
        s.inputs["Color"].default_value = c
        l.new(f("MULTIPLY", f("MULTIPLY", f("EXPONENT", f("MULTIPLY", f("POWER", r, 2), sharp)), f("POWER", f("SUBTRACT", 1, t), fade)), e * a.power), s.inputs["Strength"])
        l.new(s.outputs[0], add.inputs[i])
    l.new(add.outputs[0], n["Material Output"].inputs["Volume"])
    return m


FIRE = exhaust()


def loft(name, profile, exponent, mat, n=48, caps=(False, False), sharp=35):
    """rings along y, superellipse section. profile: (y, half width, half height)"""
    bm = bmesh.new()
    rings = []
    for y, rx, rz in profile:
        ring = []
        for k in range(n):
            c, s = math.cos(math.tau * k / n), math.sin(math.tau * k / n)
            ring.append(bm.verts.new((rx * math.copysign(abs(c) ** (2 / exponent), c), y, rz * math.copysign(abs(s) ** (2 / exponent), s))))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r1[k], r1[(k + 1) % n], r0[(k + 1) % n]))
    for on, ring in zip(caps, (rings[0], rings[-1])):
        if on:
            bm.faces.new(ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = D.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    o = D.objects.new(name, me)
    o.parent = hull
    col.objects.link(o)
    return o


def engine(i, w, h, e, length, at, turn=0):
    """at: middle of the lip, px. turn: rotation around z, 0 = exhaust straight back"""
    rx, rz = w / 2 * PX, h / 2 * PX
    P = lambda *q: [(y * PX, rx * k, rz * k) for y, k in q]
    shell = loft(f"engine_{i:02d}_shell", P((17, .80), (8, .96), (4.2, 1.0), (4.0, .90), (3.2, .90), (3.0, 1.0), (2.2, 1.0)), e, SHELL, caps=(True, False))
    bell = loft(f"engine_{i:02d}_bell", P((2.4, .97), (2.2, .90), (1.4, .90), (1.2, 1.02), (.0, 1.04), (-.25, .98), (-.1, .86), (1.6, .72), (5, .60)), e, STEEL)
    core = loft(f"engine_{i:02d}_core", P((3.0, .70), (3.1, .02)), e, CORE, caps=(False, True))
    jet = loft(f"exhaust_{i:02d}", [(0, 1.0, 1.0), (-.08, 1.35, 1.35), (-.4, 1.6, 1.6), (-1, 1.6, 1.6)], 2, FIRE, n=24, caps=(True, True))
    jet.scale = (rx * .95, length * PX * a.length, rz * .95)
    for o in (shell, bell, core, jet):
        o.location = [v * PX for v in at]
        o.rotation_euler.z = turn


for i, (x, w, h, e, length) in enumerate(ENGINES):
    near = co[np.abs(co[:, 0] - (x - 64)) < w / 2]
    edge = near[:, 1].min()                              # last hull point behind this nozzle
    lip = edge - (4.8 if e == 2 else 4.2)                # the hull must end behind the glowing core
    engine(i, w, h, e, length, (x - 64, lip, PLANE))
    print(f"QA engine {i:02d} x={x} hull edge={edge:.1f}px")
for i, (x, y, angle, w, length) in enumerate(SIDE, len(ENGINES)):
    side, lip = math.copysign(1, x - 64), 140 - y
    behind = co[(np.abs(co[:, 1] - lip + 4) < 6) & (co[:, 0] * side > 0)]
    edge = (behind[:, 0] * side).max()                   # widest point of the hull around the mouth
    engine(i, w, w, 2, length, (side * (edge + a.jet_out), lip, PLANE), math.radians(angle - 180))
    print(f"QA flank jet {i}: slot x={x - 64}, hull edge x={side * edge:.1f}, nozzle x={side * (edge + a.jet_out):.1f}")
for x in (32, 43.5, 57, 69, 81, 94.5, 106):              # light on the hull around the nozzles
    l = D.lights.new("engine_light", "POINT")
    l.color, l.energy, l.shadow_soft_size = LIGHT, .10 * a.power, .03
    o = D.objects.new(l.name, l)
    o.location, o.parent = ((x - 64) * PX, -146 * PX, PLANE * PX), hull
    col.objects.link(o)

# clean high-tech look: glazed ceramic on the armour, satin metal on the machinery
if a.shell:
    mask = D.images.load(os.path.abspath(a.shell))
    mask.colorspace_settings.name = "Non-Color"
for m in hull.data.materials if a.shell else []:
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    if m.name == "hull_side":
        continue
    t, sep = n.new("ShaderNodeTexImage"), n.new("ShaderNodeSeparateColor")
    t.image = mask
    l.new(t.outputs["Color"], sep.inputs[0])
    for socket, machine, armour in (("Metallic", .30, 0), ("Roughness", .50, .30), ("Coat Weight", 0, .8)):
        k = n.new("ShaderNodeMapRange")
        k.inputs["To Min"].default_value, k.inputs["To Max"].default_value = machine, armour
        l.new(sep.outputs["Red"], k.inputs["Value"])
        l.new(k.outputs["Result"], b.inputs[socket])
    b.inputs["Coat Roughness"].default_value = .08
    # brown tints (old dirt) become neutral grey, the armour gets a little more blue
    src = b.inputs["Base Color"].links[0].from_socket
    rgb, warm, amount, bw = n.new("ShaderNodeSeparateColor"), n.new("ShaderNodeMath"), n.new("ShaderNodeMapRange"), n.new("ShaderNodeRGBToBW")
    l.new(src, rgb.inputs[0])
    l.new(src, bw.inputs[0])
    warm.operation = "DIVIDE"                            # red / blue
    l.new(rgb.outputs["Red"], warm.inputs[0])
    l.new(rgb.outputs["Blue"], warm.inputs[1])
    amount.inputs["From Min"].default_value, amount.inputs["From Max"].default_value = .95, 1.08
    l.new(warm.outputs[0], amount.inputs["Value"])
    neutral, clean, tint, paint = (n.new("ShaderNodeMix") for _ in range(4))
    for k in (neutral, clean, tint, paint):
        k.data_type = "RGBA"
    neutral.blend_type = paint.blend_type = "MULTIPLY"
    neutral.inputs["Factor"].default_value = paint.inputs["Factor"].default_value = 1
    l.new(bw.outputs[0], neutral.inputs["A"])
    neutral.inputs["B"].default_value = (1.0, 1.05, 1.12, 1)
    l.new(amount.outputs["Result"], clean.inputs["Factor"])
    l.new(src, clean.inputs["A"])
    l.new(neutral.outputs["Result"], clean.inputs["B"])
    l.new(sep.outputs["Red"], tint.inputs["Factor"])
    tint.inputs["A"].default_value, tint.inputs["B"].default_value = (1.35, 1.38, 1.45, 1), (1.06, 1.16, 1.30, 1)
    l.new(clean.outputs["Result"], paint.inputs["A"])
    l.new(tint.outputs["Result"], paint.inputs["B"])
    l.new(paint.outputs["Result"], b.inputs["Base Color"])

# windows: the only saturated blue of the texture
for m in hull.data.materials:
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n.get("Principled BSDF")
    if not b or not b.inputs["Base Color"].links or m.name == "hull_side":
        continue
    src = b.inputs["Base Color"].links[0].from_socket
    sep, sub, rng = n.new("ShaderNodeSeparateColor"), n.new("ShaderNodeMath"), n.new("ShaderNodeMapRange")
    l.new(src, sep.inputs[0])
    sub.operation = "SUBTRACT"
    l.new(sep.outputs[2], sub.inputs[0])
    l.new(sep.outputs[0], sub.inputs[1])
    l.new(sub.outputs[0], rng.inputs[0])
    for k, v in enumerate((.28, .55, 0, a.windows)):
        rng.inputs[k + 1].default_value = v
    l.new(src, b.inputs["Emission Color"])
    l.new(rng.outputs[0], b.inputs["Emission Strength"])

out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("QA saved", a.output, len(col.objects), "objects")

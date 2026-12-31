"""Step 4f - IR Pulse Laser, modelled by code from the proportions of the sprite, added to the weapon library.
Also the laser emitter on the front face of the Burst PD Laser.

  blender --background output/step4/4e_mesh/weapons.blend --python-exit-code 1 --python scripts/step4f_hard_parts.py

The image model cannot draw this gun lying flat. Saves over the input: step4e (step8d of the Eradicator) rebuilds it.
Units: sprite px, y = forward, origin = pivot.
"""
import math

import bmesh
import bpy

PX, D = 1 / 160, bpy.data
name = "weapon_irpulse"
if name in D.collections:
    for o in list(D.collections[name].objects):
        D.objects.remove(o)
    D.collections.remove(D.collections[name])
col = D.collections.new(name)
bpy.context.scene.collection.children.link(col)


def material(key, colour, metal, rough, glow=0):
    m = D.materials.new("irpulse_" + key)
    m.diffuse_color = (*colour, 1)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
    b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = .7, .08
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*colour, 1), glow
    tc, noise, mix = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMix")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 110, 6
    mix.data_type = "RGBA"
    l.new(tc.outputs["Object"], noise.inputs["Vector"])
    l.new(noise.outputs[0], mix.inputs["Factor"])
    mix.inputs["A"].default_value = (*[c * .85 for c in colour], 1)
    mix.inputs["B"].default_value = (*[min(1, c * 1.1) for c in colour], 1)
    l.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


DARK, STEEL = material("dark", (.075, .072, .08), .5, .42), material("steel", (.30, .29, .29), .6, .36)
ORANGE, TIP = material("orange", (.62, .26, .035), .35, .38), material("tip", (1, .80, .55), 0, .4, 1.5)


def turned(part, mat, profile, at=(0, 0, 0), axis="Y", squash=1.0, n=40):
    """closed surface of revolution. profile: (along the axis, radius); squash: height / width"""
    bm = bmesh.new()
    rings = []
    for t, r in profile:
        ring = []
        for k in range(n):
            c, s = r * math.cos(math.tau * k / n), r * math.sin(math.tau * k / n)
            q = {"Y": (c, t, s * squash), "Z": (c, s, t), "X": (t, c, s)}[axis]
            ring.append(bm.verts.new([(a + b) * PX for a, b in zip(q, at)]))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r1[k], r1[(k + 1) % n], r0[(k + 1) % n]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    assert all(e.is_manifold for e in bm.edges)
    me = D.meshes.new("irpulse_" + part)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(35))
    col.objects.link(D.objects.new(me.name, me))


Z = 3.6                                                  # height of the barrel axis
turned("socket", DARK, [(-4, 5.2), (.6, 5.2), (1.0, 4.8)], axis="Z")
turned("shell", DARK, [(-5.6, 3.6), (-5.2, 4.3), (-3, 5.3), (0, 5.7), (1.6, 5.2), (4.6, 3.2), (4.9, 2.6)], (0, 0, 2.4), squash=.55)
turned("body", STEEL, [(-5.9, 1.4), (-5.5, 2.4), (-2, 3.3), (2.2, 3.4), (5.0, 2.6), (7.4, 1.9), (9.0, 1.7), (10.8, 1.55), (11.0, 1.3)], (0, 0, Z))
turned("band_back", ORANGE, [(-.7, 3.4), (-.5, 3.72), (1.4, 3.74), (1.6, 3.4)], (0, 0, Z))
turned("band_mid", ORANGE, [(4.9, 2.6), (5.0, 3.0), (6.0, 2.85), (6.1, 2.2)], (0, 0, Z))
turned("collar", DARK, [(7.3, 1.8), (7.4, 2.15), (8.1, 2.1), (8.2, 1.7)], (0, 0, Z))
turned("band_front", ORANGE, [(9.0, 1.6), (9.1, 1.95), (10.0, 1.95), (10.1, 1.5)], (0, 0, Z))
turned("tip", TIP, [(10.8, 1.2), (11.4, 1.1), (11.6, .7)], (0, 0, Z))
for s in (-1, 1):
    turned(f"pin_{s}", STEEL, [(4.8, .9), (6.9, .9), (7.0, 1.15), (7.8, 1.15), (7.95, .9)][::1] if s > 0 else [(-7.95, .9), (-7.8, 1.15), (-7.0, 1.15), (-6.9, .9), (-4.8, .9)], (0, -.3, 2.6), "X", n=20)
    turned(f"canister_{s}", STEEL, [(-6.0, .7), (-5.8, 1.0), (-2.6, 1.0), (-2.3, .7)], (s * 3.9, 0, 3.6), n=20)
count = len(col.objects)

# ------------- Burst PD Laser: ring, short barrel, blue lens. The beam starts here (turretOffsets of the game: 10 px)
col = D.collections["weapon_pdburst"]
for o in [o for o in col.objects if o.name != "pdburst_body"]:
    D.objects.remove(o)
LENS = material("pd_lens", (.06, .20, 1), 0, .2, 2.6)
at = (0, 0, 4.5)
turned("pd_flange", DARK, [(9.6, 2.75), (10.9, 2.75), (11.2, 2.5)], at)
turned("pd_barrel", STEEL, [(9.6, 2.15), (12.9, 2.05), (13.3, 1.95), (13.4, 1.65), (13.3, 1.4), (12.3, 1.3), (12.2, .3)], at)
turned("pd_ring", DARK, [(11.8, 2.0), (11.9, 2.35), (12.5, 2.35), (12.6, 2.0)], at)
turned("pd_lens", LENS, [(12.1, 1.28), (12.6, 1.2), (12.9, .8), (13.0, .15)], at)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_mainfile(compress=True)
print("QA irpulse:", count, "parts, pdburst:", len(col.objects), "parts, all closed")

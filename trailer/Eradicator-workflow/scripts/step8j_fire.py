"""Step 8j - The aimed turrets fire at the camera: 3D projectiles, trails, muzzle flashes, smoke, recoil.

  blender --background output/step8/8i_aim/eradicator_armed_aim.blend \
    --python-exit-code 1 --python scripts/step8j_fire.py

Settings: "fire" in scripts/aim.json (read by step8i too: run 8i again after a change). Projectiles are modelled
after the game sprites shell_large_yellow and shell_gauss_cannon. Effects are meshes, one drawing per frame.
Materials: shell_* (solid) and fx_* (light), turned into flat colours by step7b.
"""
import argparse
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

p = argparse.ArgumentParser()
p.add_argument("--aim", default="scripts/aim.json")
p.add_argument("--spec", default="scripts/weapons.json")
p.add_argument("--output", default="output/step8/8j_fire/eradicator_armed_fire.blend")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
PX, D, TAU = 1 / 160, bpy.data, 2 * math.pi
sc = bpy.context.scene
hull = D.objects["eradicator"]
cfg = json.load(open(a.aim))
fire, guns = cfg["fire"], cfg["weapons"]
slots = json.load(open(a.spec))["slots"]
col = D.collections.new("fire")
sc.collection.children.link(col)
UP = Vector((0, 0, 1))

# ------------------------------------------------------------------ materials
SHELL = {"paint": ((.62, .40, .055), .0, .42), "cream": ((.72, .66, .46), .0, .5), "steel": ((.42, .42, .44), .9, .32),
         "dark": ((.035, .034, .034), .5, .5), "copper": ((.60, .27, .10), .9, .35), "blue": ((.34, .50, .60), .85, .25),
         "bright": ((.78, .90, .95), .7, .22)}
# game colours: muzzle flash and fringe / core of the .proj files
FX = {"gun": ((1, .33, .035), (1, .66, .14), (1, .93, .66)), "hvd": ((1, .48, .04), (1, .78, .20), (1, .97, .80)),
      "rail": ((.16, .24, 1), (.48, .60, 1), (.90, .93, 1))}


def solid(name):
    c, metal, rough = SHELL[name]
    m = D.materials.new("shell_" + name)
    m.use_nodes = True
    t, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Metallic"].default_value = metal
    tc, k, r, x = (t.nodes.new("ShaderNode" + n) for n in ("TexCoord", "TexNoise", "ValToRGB", "Mix"))
    k.inputs["Scale"].default_value, k.inputs["Detail"].default_value = 420, 6
    t.links.new(tc.outputs["Object"], k.inputs["Vector"])
    t.links.new(k.outputs[0], r.inputs[0])
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .36, .60
    x.data_type = "RGBA"
    x.inputs["A"].default_value, x.inputs["B"].default_value = (*(v * .45 for v in c), 1), (*c, 1)
    t.links.new(r.outputs[0], x.inputs["Factor"])
    t.links.new(x.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m


def light(name, colour, power, trail, soft):
    """Emission that fades at the edges, and towards the tail for a trail."""
    m = D.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    n, l = t.nodes, t.links
    n.clear()
    e, tr, mx, lw, pw = (n.new("ShaderNode" + k) for k in ("Emission", "BsdfTransparent", "MixShader", "LayerWeight", "Math"))
    e.inputs[0].default_value, e.inputs[1].default_value = (*colour, 1), power
    sub = n.new("ShaderNodeMath")
    sub.operation, sub.inputs[0].default_value = "SUBTRACT", 1
    lw.inputs[0].default_value = .5
    l.new(lw.outputs["Facing"], sub.inputs[1])
    pw.operation, pw.inputs[1].default_value = "POWER", soft
    l.new(sub.outputs[0], pw.inputs[0])
    fac = pw.outputs[0]
    if trail:
        tc, sp, mu = (n.new("ShaderNode" + k) for k in ("TexCoord", "SeparateXYZ", "Math"))
        l.new(tc.outputs["Generated"], sp.inputs[0])
        q = n.new("ShaderNodeMath")
        q.operation, q.inputs[1].default_value = "POWER", 1.6
        l.new(sp.outputs["Y"], q.inputs[0])
        mu.operation = "MULTIPLY"
        l.new(q.outputs[0], mu.inputs[0])
        l.new(fac, mu.inputs[1])
        fac = mu.outputs[0]
    l.new(fac, mx.inputs[0])
    l.new(tr.outputs[0], mx.inputs[1])
    l.new(e.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def smoke_mat():
    m = D.materials.new("fx_smoke")
    m.use_nodes = True
    t = m.node_tree
    n, l = t.nodes, t.links
    n.clear()
    d, tr, mx, lw, r = (n.new("ShaderNode" + k) for k in ("BsdfDiffuse", "BsdfTransparent", "MixShader", "LayerWeight", "ValToRGB"))
    d.inputs[0].default_value = (.30, .27, .26, 1)
    lw.inputs[0].default_value = .5
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (.42,) * 3 + (1,), (0, 0, 0, 1)
    r.color_ramp.elements[1].position = .85
    l.new(lw.outputs["Facing"], r.inputs[0])
    l.new(r.outputs[0], mx.inputs[0])
    l.new(tr.outputs[0], mx.inputs[1])
    l.new(d.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


MS = {k: solid(k) for k in SHELL}
MF = {k: [light(f"fx_{k}_{i}", c, pw, False, s) for i, (c, pw, s) in enumerate(zip(v, (6, 14, 40), (1.6, 1.2, .7)))] for k, v in FX.items()}
MT = {k: [light(f"fx_{k}_trail{i}", c, pw, True, s) for i, (c, pw, s) in enumerate(zip(v, (4, 10, 30), (2, 1.4, .8)))] for k, v in FX.items()}
SMOKE = smoke_mat()


# --------------------------------------------------------------------- meshes
class Build:
    """Mesh in sprite px, +Y = forward."""

    def __init__(self):
        self.v, self.f, self.m, self.mats = [], [], [], []

    def add(self, verts, faces, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        k = len(self.v)
        self.v += [tuple(x) for x in verts]
        self.f += [tuple(i + k for i in f) for f in faces]
        self.m += [self.mats.index(mat)] * len(faces)

    def lathe(self, prof, n=64, squash=1.0):
        """prof: (radius, y, material of the strip up to the next point)"""
        for (r0, y0, mat), (r1, y1, _) in zip(prof, prof[1:]):
            ring = lambda r, y: [(r * math.cos(TAU * i / n), y, r * math.sin(TAU * i / n) * squash) for i in range(n)]
            self.add(ring(r0, y0) + ring(r1, y1), [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat)

    def box(self, c, size, rot, mat):
        q = [rot @ Vector((c[0] + x * size[0], c[1] + y * size[1], c[2] + z * size[2])) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
        self.add(q, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat)

    def star(self, spikes, tip, valley, y, front, mat, rng):
        n = spikes * 2
        ring = []
        for i in range(n):
            t = TAU * (i + rng.uniform(-.25, .25)) / n
            r = tip * rng.uniform(.6, 1.1) if i % 2 == 0 else valley * rng.uniform(.85, 1.15)
            ring.append((r * math.cos(t), y * rng.uniform(.7, 1.3), r * math.sin(t)))
        self.add(ring + [(0, 0, 0), (0, front, 0)], [(i, (i + 1) % n, n) for i in range(n)] + [((i + 1) % n, i, n + 1) for i in range(n)], mat)

    def ball(self, c, r, mat, rough, seed):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        q = [Vector(c) + v.co * r * (1 + rough * noise.noise(v.co * 1.3 + Vector((seed * 7.1, 0, 0)))) for v in bm.verts]
        bm.verts.ensure_lookup_table()
        self.add(q, [[v.index for v in f.verts] for f in bm.faces], mat)
        bm.free()

    def dart(self, c, d, length, r, mat):
        q = d.to_track_quat("Y", "Z").to_matrix()
        c = Vector(c)
        pts = [c + q @ Vector(x) for x in ((0, length, 0), (0, -length, 0), (r, 0, 0), (0, 0, r), (-r, 0, 0), (0, 0, -r))]
        self.add(pts, [(0, 3, 2), (0, 4, 3), (0, 5, 4), (0, 2, 5), (1, 2, 3), (1, 3, 4), (1, 4, 5), (1, 5, 2)], mat)

    def bolt(self, pts, r, mat):
        """Jagged electric arc."""
        for p0, p1 in zip(pts, pts[1:]):
            p0, p1 = Vector(p0), Vector(p1)
            self.dart((p0 + p1) / 2, (p1 - p0).normalized(), (p1 - p0).length * .62, r, mat)

    def ring(self, radius, tube, y, mat, n=48):
        prof = [(radius + tube * math.cos(t), y + tube * .6 * math.sin(t), mat) for t in [TAU * i / 6 for i in range(7)]]
        self.lathe(prof, n)

    def mesh(self, name, smooth=None):
        me = D.meshes.new(name)
        me.from_pydata([(x * PX, y * PX, z * PX) for x, y, z in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            me.shade_smooth()
            me.set_sharp_from_angle(angle=math.radians(smooth))
        return me


def shell(kind, s):
    b = Build()
    if kind == "he":        # shell_large_yellow: grey tip, yellow ogive, cream band, steel base
        st, pa, cr, cu, dk = (MS[k] for k in ("steel", "paint", "cream", "copper", "dark"))
        prof = [(0, -.10, dk), (.055, -.10, dk), (.06, -.015, cu), (.105, -.005, cu), (.11, -.03, dk), (.125, -.03, dk), (.13, -.012, st),
                (.20, -.03, st), (.255, -.075, st), (.27, -.10, dk), (.285, -.10, st), (.31, -.24, st), (.33, -.27, dk), (.36, -.28, cu),
                (.44, -.30, cu), (.46, -.34, st), (.50, -.42, st), (.53, -.62, dk),
                (.47, -.64, dk), (.48, -.70, pa), (.57, -.72, pa), (.73, -1.02, pa), (.88, -1.40, pa), (.98, -1.85, pa), (1.02, -2.2, dk),
                (1.03, -2.32, pa), (1.05, -2.95, cr), (1.10, -2.98, cr), (1.10, -3.32, cr), (1.05, -3.35, st), (1.05, -3.6, cu),
                (1.13, -3.63, cu), (1.13, -3.90, cu), (1.05, -3.93, st), (1.05, -4.25, st), (.94, -4.5, dk), (0, -4.5, dk)]
        b.lathe([(r * s, y * s, m) for r, y, m in prof])
        for i in range(12):         # marks of the fuze setting ring
            rot = Matrix.Rotation(TAU * i / 12, 3, "Y")
            b.box((.165 * s, -.018 * s, 0), ((.05 if i % 3 else .075) * s, .012 * s, .012 * s), rot, dk)
            b.box((.40 * s, -.288 * s, 0), (.045 * s, .03 * s, .035 * s), rot, dk)
        for i in range(6):          # fuze slots, bolts behind the cream band
            rot = Matrix.Rotation(TAU * i / 6, 3, "Y")
            b.box((.50 * s, -.50 * s, 0), (.09 * s, .14 * s, .12 * s), rot, dk)
            b.box((1.06 * s, -3.48 * s, 0), (.06 * s, .12 * s, .12 * s), rot, dk)
    else:                   # shell_gauss_cannon: pale blue spindle with a bright spine
        bl, br, dk, st = (MS[k] for k in ("blue", "bright", "dark", "steel"))
        prof = [(0, 0, br), (.10, -.12, br), (.30, -.85, bl), (.48, -1.7, bl), (.62, -2.8, dk), (.60, -2.9, dk), (.60, -3.0, br), (.66, -3.1, br),
                (.68, -3.7, dk), (.63, -3.75, dk), (.63, -3.9, bl), (.67, -4.0, bl), (.55, -5.2, bl), (.40, -6.0, dk), (.28, -6.2, st), (.22, -6.6, dk), (0, -6.6, dk)]
        b.lathe([(r * s, y * s, m) for r, y, m in prof], 10)
        for i in range(4):
            b.box((.62 * s, -5.5 * s, 0), (.36 * s, 1.5 * s, .08 * s), Matrix.Rotation(TAU * i / 4 + .3, 3, "Y"), st)
    return b.mesh(f"shell_{kind}_{s:g}", 32)


def trail(fx, length, r):
    """Nested drops behind the projectile, tip of the shell = origin."""
    b = Build()
    rng = random.Random(3)
    for i, (l, w) in enumerate(((1, 1.75), (.62, 1.38), (.34, 1.12))):
        prof, n = [], 30
        for j in range(n + 1):
            s = j / n
            q = r * w * (1 - s) ** .75 * min(1, .55 + 3.5 * s) * (1 + .10 * math.sin(17 * s + i) * (1 - s))
            prof.append((max(q, .001), -r * 1.6 - length * l * s, MT[fx][i]))
        prof = [(.001, -r * 1.2, MT[fx][i])] + prof
        b.lathe(prof, 48)
    return b.mesh(f"trail_{fx}", 60)


FLASH = {"gun": dict(spikes=8, tip=18, valley=5.5, front=17), "hvd": dict(spikes=7, tip=17, valley=4.0, front=40),
         "rail": dict(spikes=10, tip=15, valley=3.0, front=10)}
GROW = (.75, 1, .85, .55, .28)


def blast(fx, age, seed):
    """Drawing number `age` of a muzzle blast. Returns (light mesh, smoke mesh)."""
    rng, b, q = random.Random(seed * 100 + age), Build(), Build()
    c, m = FLASH[fx], MF[fx]
    if age < len(GROW):
        g = GROW[age]
        for i, k in enumerate((1, .68, .40)):
            if age + i < 6:
                b.star(c["spikes"], c["tip"] * g * k, c["valley"] * g * k * (1 if age < 3 else .5), 2.2 * k, c["front"] * g * k, m[i], rng)
    if fx != "gun" and 1 <= age <= 5:       # shock ring
        b.ring((5, 10, 14, 17, 19)[age - 1], (.9, .7, .5, .32, .16)[age - 1], 2 + age * 1.5, m[1])
    fixed = random.Random(seed)
    for _ in range({"gun": 14, "hvd": 24, "rail": 10}[fx]):         # sparks
        t, s, v, life = fixed.uniform(0, TAU), fixed.uniform(.1, .55), fixed.uniform(3, 8), fixed.randint(4, 9)
        if 1 <= age <= life:
            d = Vector((math.cos(t) * s, 1, math.sin(t) * s)).normalized()
            k = 1 - age / (life + 1)
            b.dart(d * v * (1 - .86 ** age) / .14, d, 2.0 * k + .3, .28 * k + .05, m[2] if age < 3 else m[1])
    if fx == "rail" and age <= 6:           # leftover arcs
        for _ in range(4):
            t, pts = rng.uniform(0, TAU), []
            for j in range(6):
                pts.append((math.cos(t) * j * 1.5 + rng.uniform(-1, 1), rng.uniform(-3, 3), math.sin(t) * j * 1.5 + rng.uniform(-1, 1)))
            b.bolt(pts, .22 * (1 - age / 8), m[1 + _ % 2])
    if fx != "rail":
        for j in range({"gun": 9, "hvd": 6}[fx]):
            t, s, v, size, life = (fixed.uniform(0, TAU), fixed.uniform(.25, 1.1), fixed.uniform(.8, 1.9), fixed.uniform(3.0, 5.2), fixed.randint(11, 17))
            if 2 <= age < life:
                x = age / life
                d = Vector((math.cos(t) * s, .9, math.sin(t) * s))
                r = size * min(1, .45 + 1.4 * x) * (1 - max(0, (x - .45) / .55) ** 1.5)
                if r > .15:
                    q.ball(d * v * (1 - .84 ** age) / .16, r, SMOKE, .55, seed + j)
    return b, q


def link(name, data, parent=None):
    o = D.objects.new(name, data)
    col.objects.link(o)
    o.parent = parent
    return o


def show(o, f0, f1):
    """Visible from f0 to f1 included."""
    for f, off in ((min(f0 - 1, 0), True), (f0, False), (f1 + 1, True)):
        o.hide_render = o.hide_viewport = off
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)


def curves(o):
    return o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves


def linear(o, mode="LINEAR"):
    for c in curves(o):
        if not c.data_path.startswith("hide"):
            for k in c.keyframe_points:
                k.interpolation = mode


def no_shadow(o):
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False


# ---------------------------------------------------------------------- shots
END = fire["end"]
shells, trails, tracks = {}, {}, []
recoil = {}
for n, (ws, f0, flight, *miss) in enumerate(fire["shots"]):
    kind = slots[ws][0]
    w = fire["weapons"][kind]
    fx, r = w["fx"], (1.05 if w["shell"] == "he" else .68) * w["size"]
    hit = not miss
    up, mz = D.objects[f"{ws} elevation"], D.objects[f"{ws} {kind}_muzzle"]
    sc.frame_set(END if hit else f0 + flight)
    goal = sc.camera.matrix_world @ Vector((*(miss[0] if miss else (0, 0)), 0))
    sc.frame_set(f0)
    m0 = mz.matrix_world.copy()
    start = m0.translation.copy()
    d = (goal - start).normalized()
    dist = (goal - start).length
    print(f"QA shot {n} {ws} frame {f0}: bore to path {math.degrees(d.angle(m0.to_3x3() @ Vector((0, 1, 0)))):.2f} deg, range {dist:.2f}")

    # position along the path: constant speed, or slowed down close to the lens for the hit
    if hit:
        rate, stop, N = math.log(fire["slow"]), fire["stop"], END - f0
        lo, hi = 0.0, dist * rate       # speed such that the tip stops at `stop` on the last frame
        for _ in range(60):
            v = (lo + hi) / 2
            near = v / rate
            x = dist - v * N if dist - v * N > near else near * math.exp(-rate * (N - max(0, dist - near) / v))
            lo, hi = (v, hi) if x > stop else (lo, v)
        near = v / rate
        assert abs(x - stop) < stop / 5, "hit: not enough frames, raise end or slow"
        t1 = (dist - near) / v
        s = [dist - (dist - v * t if t < t1 else near * math.exp(-rate * (t - t1))) for t in range(N + 1)]
        print(f"QA hit: speed {v:.3f} per frame, slow from frame {f0 + t1:.0f}, last distances {[round(dist - x, 3) for x in s[-4:]]}")
    else:
        s = [dist * t / flight for t in range(flight + 6)]
    last = min(f0 + len(s) - 1, END)
    key = (w["shell"], w["size"])
    o = link(f"shot_{n} {ws}", shells.setdefault(key, shell(*key)))
    o.rotation_mode = "QUATERNION"
    q = d.to_track_quat("Y", "Z")
    tr = link(f"shot_{n} trail", trails.setdefault(kind, trail(fx, w["trail"], r)), o)
    no_shadow(tr)
    spin, prev = 0, 0
    for i, x in enumerate(s[:last - f0 + 1]):
        o.location = start + d * x
        spin += min(.45, .06 + (x - prev) * 4.2)
        prev = x
        o.rotation_quaternion = q @ Matrix.Rotation(spin, 3, "Y").to_quaternion()
        o.keyframe_insert("location", frame=f0 + i)
        o.keyframe_insert("rotation_quaternion", frame=f0 + i)
        # the trail grows out of the barrel, new drawing every 2 frames
        rnd = random.Random(n * 50 + (f0 + i) // 2)
        tr.scale = (rnd.uniform(.97, 1.14), max(.001, min(1, x / (w["trail"] * PX))) * rnd.uniform(.9, 1.05), rnd.uniform(.97, 1.14))
        tr.keyframe_insert("scale", frame=f0 + i)
    linear(o)
    linear(tr, "CONSTANT")
    show(o, f0, last)
    show(tr, f0 + 1, last)
    tracks.append(dict(n=n, ws=ws, f0=f0, s=s, start=start, d=d, dist=dist, hit=hit, r=r * PX))

    # blast: stays where the muzzle was
    for age in range(18):
        if f0 + age > END:
            break
        for b, tag in zip(blast(fx, age, n + 1), ("light", "smoke")):
            if b.v:
                e = link(f"blast_{n}_{tag}_{age}", b.mesh(f"blast_{n}_{tag}_{age}", 60 if tag == "smoke" else None))
                e.matrix_world = m0
                no_shadow(e)
                show(e, f0 + age, f0 + age)
    lamp = D.lights.new(f"fx_light_{n}", "POINT")
    lamp.color = [.35 + .65 * v for v in FX[fx][1]]
    lamp.shadow_soft_size = .01
    lo_ = link(f"fx_light_{n}", lamp)
    lo_.location = start + d * 10 * PX + UP * 5 * PX
    for f, e in ((f0 - 1, 0), (f0, .8), (f0 + 1, 1), (f0 + 2, .6), (f0 + 3, .25), (f0 + 5, 0)):
        lamp.energy = e * {"gun": 1.1, "hvd": 1.6, "rail": 1.0}[fx]
        lamp.keyframe_insert("energy", frame=f)

    # recoil: the barrel, or the whole gun when it is one piece
    recoil.setdefault(ws, []).append((f0, w["recoil"]))

    if fx == "rail":        # charge up: glow and arcs around the coil, 0.6 s as in the game
        for v in range(4):
            b, rng = Build(), random.Random(v + n)
            for j in range(5):
                t, pts = rng.uniform(0, TAU), []
                for i in range(7):
                    t += rng.uniform(-.7, .9)
                    rr = rng.uniform(2.2, 3.8)
                    pts.append((math.cos(t) * rr, -9 + i * 1.7, math.sin(t) * rr))
                b.bolt(pts, .20, MF[fx][1 + j % 2])
            e = link(f"charge_{n}_{v}", b.mesh(f"charge_{n}_{v}"), mz)
            no_shadow(e)
            e.hide_render = e.hide_viewport = True
            for f in range(f0 - 15, f0 + 1):
                e.hide_render = e.hide_viewport = f in (f0 - 15, f0) or (f // 2) % 4 != v
                e.keyframe_insert("hide_render", frame=f)
                e.keyframe_insert("hide_viewport", frame=f)
        b = Build()
        for i, k in enumerate((1, .7, .42)):
            b.ball((0, .5, 0), 3.2 * k, MF[fx][i], 0, 0)
        e = link(f"charge_{n}_glow", b.mesh(f"charge_{n}_glow", 60), mz)
        no_shadow(e)
        for f in range(f0 - 14, f0 + 1):
            e.scale = [((f - f0 + 15) / 15) ** 1.5 * (1 if f % 2 else .8)] * 3
            e.keyframe_insert("scale", frame=f)
        show(e, f0 - 14, f0 - 1)

for ws, kicks in recoil.items():
    for o in D.objects[f"{ws} elevation"].children:
        y0 = o.location.y
        for f0, amount in kicks:
            for f, k in ((f0, 0), (f0 + 1, 1), (f0 + 2, .8), (f0 + 6, 0)):
                o.location.y = y0 - amount * PX * k
                o.keyframe_insert("location", index=1, frame=f)
        linear(o)

# small light on the lens side, so the nose of the last shell is not a black shape
h = next(t for t in tracks if t["hit"])
sc.frame_set(END)
cm = sc.camera.matrix_world
lamp = D.lights.new("fx_lens_light", "POINT")
lamp.color, lamp.shadow_soft_size = (1, .90, .74), .01
o = link("fx_lens_light", lamp)
o.location = cm @ Vector((-.045, .05, .01))
for f, e in ((END - 16, 0), (END - 8, .05), (END, .05)):
    lamp.energy = e
    lamp.keyframe_insert("energy", frame=f)
sc.camera.data.clip_start = .002

# ------------------------------------------------------------------------- QA
pos = lambda t, f: t["start"] + t["d"] * (t["s"][0] + (t["s"][min(int(f - t["f0"]) + 1, len(t["s"]) - 1)] - t["s"][int(f - t["f0"])]) * ((f - t["f0"]) % 1) + t["s"][int(f - t["f0"])])
alive = lambda t, f: t["f0"] <= f < t["f0"] + len(t["s"]) - 1
gap, lens = (9, ""), {}
for i in range((END - fire["shots"][0][1]) * 8):
    f = fire["shots"][0][1] + i / 8
    now = [(t, pos(t, f)) for t in tracks if alive(t, f)]
    sc.frame_set(int(f), subframe=f % 1)
    eye = sc.camera.matrix_world.translation
    for t, x in now:
        lens[t["n"]] = min(lens.get(t["n"], 9), (x - eye).length)
        for u, y in now:
            if u["n"] > t["n"] and (x - y).length < gap[0]:
                gap = ((x - y).length, f"{t['n']}-{u['n']} frame {f:.0f}")
print("QA closest to the lens:", {k: round(v, 3) for k, v in lens.items()})
print(f"QA closest projectiles: {gap[0]:.3f} ({gap[1]}), diameter {2 * max(t['r'] for t in tracks):.3f}")
blocked, trees = [], {}
for t in tracks:
    sc.frame_set(t["f0"])
    for o in [hull, *D.collections["weapons"].objects, *D.collections["debris"].objects]:
        if o.type == "MESH" and not o.name.startswith(t["ws"]):
            inv = o.matrix_world.inverted()
            me = o.data
            if me.name not in trees:
                trees[me.name] = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(q.vertices) for q in me.polygons])
            tree = trees[me.name]
            side = t["d"].orthogonal().normalized()
            for k in range(6):
                off = Matrix.Rotation(TAU * k / 6, 3, t["d"]) @ side * t["r"] * 1.1
                p0 = inv @ (t["start"] + off)
                p1 = inv @ (t["start"] + off + t["d"] * t["dist"])
                if tree.ray_cast(p0, (p1 - p0).normalized(), (p1 - p0).length)[0]:
                    blocked.append((t["n"], o.name))
                    break
print("QA path blocked by:", blocked or "nothing")

sc.frame_set(1)
out = os.path.abspath(a.output)
os.makedirs(os.path.dirname(out), exist_ok=True)
D.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("QA saved", out)

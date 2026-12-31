"""Step 2b - Build the bridge of the Aurora: round room, panoramic window, hologram, 4 curved stations, captain. Cel look (EEVEE).

  blender --background --python-exit-code 1 --python scripts/step2b_bridge.py [-- --no-crew]

Metres, bow (window) = +Y. The room is a surface of revolution (`PROFILE`); wall coordinates are (u, v) in metres:
u around the room from the bow, v along the profile from the floor. Shared helpers: ../Bridge-workflow/scripts/cel.py
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Bridge-workflow/scripts"))
import cel  # noqa: E402
from cel import Mesh, N, aim, glow, outlines, paint, rnd  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--screens", default="output/step2/2a_screens")
p.add_argument("--nebula", default="../Eradicator-workflow/output/step4/4a_skybox/candidates/nebula_s1.png")
p.add_argument("--crew", default="output/step2/2a_crew/crew.blend")
p.add_argument("--hologram", default="output/step2/2a_hologram/eradicator.blend")
p.add_argument("--output", default="output/step2/2b_bridge/aurora_bridge.blend")
p.add_argument("--no-crew", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
D, sc, V, pi, rad = bpy.data, bpy.context.scene, Vector, math.pi, math.radians
cel.TONES[:] = [(0, (.13, .17, .30)), (.05, (.30, .39, .56)), (.13, (.70, .79, .90)), (.34, (1.06, 1.12, 1.16))]
cel.WOBBLE[:] = [0, 1]                                   # clean borders: smooth ceramic
COL = {"shields": (.06, .68, .85), "weapons": (1, .10, .22), "engines": (.06, .87, .30), "helm": (.26, .35, 1)}
STATIONS = {"shields": -76, "engines": -27, "helm": 27, "weapons": 76}          # degrees from the bow, seen from the centre
R_STATION = 3.05                                         # distance of the seats to the centre
CAPTAIN, DAIS, TABLE = V((0, -2.35, 0)), .34, V((0, .75, 0))
PROFILE = [(5.10, 0), (5.42, .60), (5.55, 1.35), (5.40, 2.10), (4.90, 2.80), (4.05, 3.32), (3.0, 3.58), (2.3, 3.64)]
RU = 5.45                                                # radius that turns u into an angle

M = {"shell": paint("shell", (.62, .70, .78), 0, .03), "back": paint("back", (.05, .07, .11)), "floor": paint("floor", (.075, .095, .14), 0, .10),
     "graphite": paint("graphite", (.10, .125, .17)), "steel": paint("steel", (.27, .33, .40)), "white": paint("white", (.72, .79, .85)),
     "seat": paint("seat", (.09, .12, .19)), "line": glow("line", (.16, .72, 1), 1.25), "lamp": glow("lamp", (.80, .94, 1), 1.35), "dim": glow("dim", (.05, .24, .38), 1)}


def hologram(name, colour, power, image=None, lines=0.0, alpha=1.0):
    """light added to what is behind. lines: scan lines per metre"""
    m = D.materials.new(name)
    m.surface_render_method = "BLENDED"
    t = N(m)
    n, l = t.n, t.l
    e, tr, add, o = (n.new(k) for k in ("ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeAddShader", "ShaderNodeOutputMaterial"))
    if image:
        i = n.new("ShaderNodeTexImage")
        i.image = D.images.load(os.path.abspath(image), check_existing=True)
        l.new(i.outputs[0], e.inputs[0])
        e.inputs[1].default_value = power
    else:                                                # brighter where the surface turns away
        e.inputs[0].default_value = (*colour, 1)
        f, k = n.new("ShaderNodeLayerWeight"), n.new("ShaderNodeMapRange")
        f.inputs[0].default_value = .35
        l.new(f.outputs["Facing"], k.inputs[0])
        k.inputs["To Min"].default_value, k.inputs["To Max"].default_value = power * .22, power
        last = k.outputs[0]
        if lines:
            c, s, w, q = (n.new(z) for z in ("ShaderNodeNewGeometry", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeMath"))
            l.new(c.outputs["Position"], s.inputs[0])
            w.operation, q.operation = "MULTIPLY", "SINE"
            l.new(s.outputs[2], w.inputs[0])
            w.inputs[1].default_value = lines * 2 * pi
            l.new(w.outputs[0], q.inputs[0])
            g, x = n.new("ShaderNodeMapRange"), n.new("ShaderNodeMath")
            l.new(q.outputs[0], g.inputs[0])
            for z, val in enumerate((-.3, .3, .72, 1)):
                g.inputs[z + 1].default_value = val
            x.operation = "MULTIPLY"
            l.new(last, x.inputs[0])
            l.new(g.outputs[0], x.inputs[1])
            last = x.outputs[0]
        l.new(last, e.inputs[1])
    tr.inputs[0].default_value = (alpha, alpha, alpha, 1)
    l.new(e.outputs[0], add.inputs[0])
    l.new(tr.outputs[0], add.inputs[1])
    l.new(add.outputs[0], o.inputs["Surface"])
    return m


M["holo"] = hologram("holo_ship", (1, .10, .17), 1.7, lines=40, alpha=.25)
M["holo"].use_backface_culling = True
M["beam"] = hologram("holo_beam", (.10, .50, .90), .10)
M["map"] = glow("table_map", (1, 1, 1), 1.2, f"{a.screens}/tactical.png")
for k, c in COL.items():
    M[k] = glow(f"glow_{k}", c, 1.3)
    for i in (0, 1):
        M[f"{k}_{i}"] = glow(f"touch_{k}_{i}", (1, 1, 1), 1.0, f"{a.screens}/{k}_{i}.png")
        M[f"{k}_air_{i}"] = hologram(f"air_{k}_{i}", (1, 1, 1), 1.15, f"{a.screens}/{k}_{i}.png", alpha=.28)


def coll(name):
    c = D.collections.new(name)
    sc.collection.children.link(c)
    return c


room, ceiling, desks, holo, crew, lights = (coll(n) for n in ("room", "ceiling", "stations", "holograms", "crew", "lights"))


def finish(g, where, sharp=32):
    o = g.done(where)
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=rad(sharp))
    return o


# --------------------------------------------------------------- wall surface
def spline(pts, n=24):
    pts = [2 * V(pts[0]) - V(pts[1])] + [V(q) for q in pts] + [2 * V(pts[-1]) - V(pts[-2])]
    out = []
    for p0, p1, p2, p3 in zip(pts, pts[1:], pts[2:], pts[3:]):
        for i in range(n):
            t = i / n
            out.append(.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return np.array(out + [pts[-2]])


CURVE = spline(PROFILE)
ARC = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(CURVE, axis=0), axis=1))])
VMAX = float(ARC[-1])


def wall(u, v, off=0.0):
    """point of the wall, `off` metres towards the room"""
    r, z = (float(np.interp(v, ARC, CURVE[:, k])) for k in (0, 1))
    d = V([float(np.interp(v + .02, ARC, CURVE[:, k]) - np.interp(v - .02, ARC, CURVE[:, k])) for k in (0, 1)]).normalized()
    r, z = r - d.y * off, z + d.x * off
    q = u / RU
    return V((r * math.sin(q), r * math.cos(q), z))


def height(z):
    return float(np.interp(z, CURVE[:, 1], ARC))


def tile(g, u0, u1, v0, v1, m, top=0.0, thick=.05, step=.22):
    """closed curved plate"""
    nu, nv = max(1, math.ceil((u1 - u0) / step)), max(1, math.ceil((v1 - v0) / step))
    pts = [wall(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv, o) for o in (top, top - thick) for j in range(nv + 1) for i in range(nu + 1)]
    w, k = nu + 1, (nu + 1) * (nv + 1)
    f = []
    for j in range(nv):
        for i in range(nu):
            q = (j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i)
            f += [q[::-1], tuple(x + k for x in q)]
    for j in range(nv):
        for i in (0, nu):
            q = (j * w + i, (j + 1) * w + i, (j + 1) * w + i + k, j * w + i + k)
            f.append(q if i else q[::-1])
    for i in range(nu):
        for j in (0, nv):
            q = (j * w + i, j * w + i + 1, j * w + i + 1 + k, j * w + i + k)
            f.append(q if not j else q[::-1])
    g.add(pts, f, m)


def ribbon(g, path, width, m, off=.012, closed=False):
    """flat line drawn on the wall. path: (u, v)"""
    pts = []
    for i, q in enumerate(path):
        q0, q1 = V(path[i - 1] if i or closed else path[0]), V(path[(i + 1) % len(path)] if i < len(path) - 1 or closed else path[-1])
        d = (q1 - q0).normalized()
        s = V((-d.y, d.x)) * width / 2
        pts += [wall(*(V(q) + s), off), wall(*(V(q) - s), off)]
    n = len(path)
    g.add(pts, [(2 * i, 2 * i + 1, (2 * i + 3) % (2 * n), (2 * i + 2) % (2 * n)) for i in range(n if closed else n - 1)], m)


def sweep(g, prof, a0, a1, m, mat=Matrix(), n=None, bend=1.0):
    """profile (radius, z) turned around z, angles in degrees from +Y, clockwise from above. Full turn: a1 - a0 = 360"""
    full = abs(a1 - a0) >= 359.9
    n = n or max(3, math.ceil(abs(a1 - a0) / 6))
    k, w = len(prof), n if full else n + 1
    pts = []
    for i in range(w):
        q = rad(a0 + (a1 - a0) * i / n)
        pts += [(r * math.sin(q), r * math.cos(q) * bend, z) for r, z in prof]
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) % w * k + (j + 1) % k, (i + 1) % w * k + j) for i in range(n) for j in range(k)]
    if not full:
        f += [tuple(reversed(range(k))), tuple(n * k + j for j in range(k))]
    fs = g.add(pts, f, m, mat)
    import bmesh
    bmesh.ops.recalc_face_normals(g.b, faces=fs)


def disc(g, r, z, m, mat=Matrix(), n=96):
    f = g.add([(r * math.cos(2 * pi * i / n), r * math.sin(2 * pi * i / n), z) for i in range(n)], [tuple(range(n))], m, mat)[0]
    for l in f.loops:
        l[g.uv].uv = (.5 + math.cos(2 * pi * l.vert.index / n) / 2, .5) if False else (.5, .5)
    return f


# window: superellipse on the wall
WU, W0, W1, POWER = 5.55, height(1.02), height(2.95), 3.4
WC, WH = (W0 + W1) / 2, (W1 - W0) / 2


def outline(grow=0.0, n=160):
    out = []
    for i in range(n):
        c, s = math.cos(2 * pi * i / n), math.sin(2 * pi * i / n)
        out.append((math.copysign(abs(c) ** (2 / POWER), c) * (WU + grow), WC + math.copysign(abs(s) ** (2 / POWER), s) * (WH + grow)))
    return out


def inside(u, v, grow=0.0):
    return abs(u / (WU + grow)) ** POWER + abs((v - WC) / (WH + grow)) ** POWER < 1


g = Mesh("cutter")
ring, K = outline(.07), 9
pts = [wall(u * k / K, WC + (v - WC) * k / K, o) for o in (.5, -.9) for k in range(1, K + 1) for u, v in ring]
n = len(ring)
c0, c1 = len(pts), len(pts) + 1
pts += [wall(0, WC, .5), wall(0, WC, -.9)]
f = []
for s in (0, 1):
    b = s * K * n
    for i in range(n):
        j = (i + 1) % n
        q = [(c0 + s, b + i, b + j)] + [(b + k * n + i, b + (k + 1) * n + i, b + (k + 1) * n + j, b + k * n + j) for k in range(K - 1)]
        f += [x[::-1] for x in q] if s else q
for i in range(n):
    j = (i + 1) % n
    f.append(((K - 1) * n + i, (2 * K - 1) * n + i, (2 * K - 1) * n + j, (K - 1) * n + j))
g.add(pts, f, M["back"])
cutter = g.done(room)
import bmesh  # noqa: E402
b = bmesh.new()
b.from_mesh(cutter.data)
bmesh.ops.recalc_face_normals(b, faces=b.faces)
b.to_mesh(cutter.data)

# plates: rows of different heights, joints shifted from row to row
ROWS = [0.02, height(.52), height(1.42), height(2.45), height(3.18), VMAX]
TURN = 2 * pi * RU
walls = []
for j, (v0, v1) in enumerate(zip(ROWS, ROWS[1:])):
    g = Mesh(f"wall_{j}")
    count = (18, 14, 14, 14, 10)[j]
    for i in range(count):
        u0 = TURN * ((i + (.5 if j % 2 else 0)) / count - .5)
        tile(g, u0 + .011, u0 + TURN / count - .011, v0 + .011, v1 - .011, M["shell"])
    walls.append(finish(g, ceiling if j > 3 else room))
g = Mesh("wall_back")
for i in range(12):
    tile(g, TURN * (i / 12 - .5), TURN * ((i + 1) / 12 - .5), 0, VMAX, M["back"], -.055, .05)
walls.append(finish(g, room))
bpy.context.view_layer.update()
for o in walls:
    md = o.modifiers.new("window", "BOOLEAN")
    md.object, md.operation, md.solver = cutter, "DIFFERENCE", "EXACT"
    me = D.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = me
D.objects.remove(cutter)

g = Mesh("window_frame")
path = outline()
prof = [(-.05, -.30), (-.05, .04), (-.02, .075), (.12, .075), (.17, .045), (.17, -.02), (.10, -.30)]        # (outwards, towards the room)
pts = []
for i, q in enumerate(path):
    d = (V(path[(i + 1) % len(path)]) - V(path[i - 1])).normalized()
    out = V((d.y, -d.x))
    pts += [wall(*(V(q) + out * w), o) for w, o in prof]
k, n = len(prof), len(path)
fs = g.add(pts, [(i * k + j, i * k + (j + 1) % k, (i + 1) % n * k + (j + 1) % k, (i + 1) % n * k + j) for i in range(n) for j in range(k)], M["white"])
bmesh.ops.recalc_face_normals(g.b, faces=fs)
ribbon(g, outline(.205), .028, M["line"], .015, True)
for s in (-1, 1):                                        # two slim mullions
    u = s * 1.95
    vs = np.linspace(W0 - .02, W1 + .02, 14)
    pts = [wall(u + s * (v - WC) * -.10 + du, v, o) for v in vs for du, o in ((-.05, -.02), (.05, -.02), (.035, -.22), (-.035, -.22))]
    fs = g.add(pts, [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(13) for j in range(4)], M["white"])
    bmesh.ops.recalc_face_normals(g.b, faces=fs)
finish(g, room)

g = Mesh("space")                                        # picture on a cylinder, 34 m away
for i in range(24):
    q0, q1 = (rad(-78 + 156 * k / 24) for k in (i, i + 1))
    f = g.quad([(34 * math.sin(q), 34 * math.cos(q), z) for q, z in ((q0, -14), (q1, -14), (q1, 25), (q0, 25))], glow("nebula", (1, 1, 1), 2.1, a.nebula) if not i else D.materials["nebula"])
    for l, uv in zip(f.loops, ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))):
        l[g.uv].uv = (uv[0] / 24, uv[1])
g.done(room)

# light lines on the wall
g = Mesh("light_lines")
line = lambda u0, u1, v: [(u0 + (u1 - u0) * i / 60, v) for i in range(61)]
ribbon(g, line(-TURN / 2, TURN / 2 - .001, .07), .035, M["line"])
for s in (-1, 1):
    ribbon(g, line(s * (WU + .42), s * (TURN / 2 - 1.15), height(1.42)), .032, M["line"])
    for u, v0, v1 in ((7.3, height(1.42), height(3.18)), (11.2, height(1.42), height(3.18)), (13.9, height(1.42), height(3.18))):
        ribbon(g, [(s * (u + .55 * math.sin(k / 24 * pi / 2)), v0 + (v1 - v0) * k / 24) for k in range(25)], .028, M["line"])
ribbon(g, line(-TURN / 2, TURN / 2 - .001, height(3.18)), .030, M["line"])
finish(g, room)

# door at the back
g = Mesh("door")
fr = Matrix.Translation((0, -5.36, 0))
arch = lambda w, h, r=.38: [(-w, 0), (w, 0)] + [(w - r + r * math.cos(rad(t)), h - r + r * math.sin(rad(t))) for t in range(0, 91, 10)] + \
    [(-w + r - r * math.sin(rad(t)), h - r + r * math.cos(rad(t))) for t in range(0, 91, 10)]
for w, h, y0, y1, m in ((.98, 2.45, -.5, .30, "white"), (.80, 2.27, .2, .32, "graphite"), (.74, 2.21, .25, .345, "steel")):
    q = arch(w, h)
    n = len(q)
    fs = g.add([(x, y, z) for y in (y0, y1) for x, z in q], [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], M[m], fr)
    bmesh.ops.recalc_face_normals(g.b, faces=fs)
g.box((0, .35, 1.1), (.022, .02, 2.16), M["back"], fr, 0)
for s in (-1, 1):
    g.box((s * .10, .352, 1.15), (.022, .02, .55), M["line"], fr, 0)
finish(g, room)

# ---------------------------------------------------------------------- floor
g = Mesh("floor")
disc(g, 5.3, -.03, M["back"])
for r0, r1, n, turn in ((3.62, 5.02, 14, 0), (1.9, 3.60, 10, 18), (0, 1.88, 1, 0)):
    for i in range(n):
        gap = lambda r: math.degrees(.009 / max(r, .3)) if n > 1 else 0
        pr = [(r0, -.02), (r1, -.02), (r1, 0), (r0, 0)]
        if n > 1:
            sweep(g, pr, turn + 360 * i / n + gap(r1), turn + 360 * (i + 1) / n - gap(r1), M["floor"], n=10)
        else:
            sweep(g, [(.001, -.02), (r1, -.02), (r1, 0), (.001, 0)], 0, 360, M["floor"], n=72)
sweep(g, [(5.04, -.02), (5.08, -.02), (5.08, .004), (5.04, .004)], 0, 360, M["line"], n=120)
sweep(g, [(3.602, -.02), (3.618, -.02), (3.618, .003), (3.602, .003)], 0, 360, M["dim"], n=120)
finish(g, room)

# ceiling: ring of light around a recessed disc
g = Mesh("ceiling_ring")
sweep(g, [(2.36, 3.60), (2.36, 3.95), (2.42, 3.95), (2.42, 3.62)], 0, 360, M["white"], n=96)
sweep(g, [(2.02, 3.58), (2.30, 3.58), (2.34, 3.62), (2.34, 3.72), (1.98, 3.72), (1.98, 3.62)], 0, 360, M["white"], n=96)
sweep(g, [(2.07, 3.572), (2.25, 3.572), (2.25, 3.59), (2.07, 3.59)], 0, 360, M["lamp"], n=96)
sweep(g, [(.001, 3.86), (2.4, 3.86), (2.4, 3.92), (.001, 3.92)], 0, 360, M["graphite"], n=96)
sweep(g, [(.62, 3.70), (.80, 3.70), (.84, 3.74), (.84, 3.88), (.58, 3.88), (.58, 3.74)], 0, 360, M["white"], n=64, mat=Matrix.Translation(TABLE))
sweep(g, [(.66, 3.692), (.76, 3.692), (.76, 3.71), (.66, 3.71)], 0, 360, M["line"], n=64, mat=Matrix.Translation(TABLE))
finish(g, ceiling)

# captain's platform, two round steps
g = Mesh("dais", Matrix.Translation(CAPTAIN))
for r, z0, z1 in ((1.62, 0, DAIS / 2), (1.30, DAIS / 2, DAIS)):
    sweep(g, [(.001, z0), (r - .05, z0), (r - .05, z0 + .05), (r, z0 + .06), (r, z1 - .03), (r - .03, z1), (.001, z1)], 0, 360, M["white"], n=96)
    sweep(g, [(r - .052, z0 + .008), (r - .035, z0 + .008), (r - .035, z0 + .05), (r - .052, z0 + .05)], 0, 360, M["line"], n=96)
sweep(g, [(.001, DAIS), (1.12, DAIS), (1.12, DAIS + .008), (.001, DAIS + .008)], 0, 360, M["floor"], n=96)
finish(g, room)


# ------------------------------------------------------------------ furniture
def chair(g, fr, captain=False):
    """seat at .46 m, faces +Y: one curved white shell"""
    k = 1.16 if captain else 1.0
    top = 1.50 if captain else 1.06
    sweep(g, [(.001, 0), (.30 * k, 0), (.28 * k, .035), (.07, .06), (.055, .10), (.055, .34), (.001, .34)], 0, 360, M["steel"], fr, 40)
    g.box((0, .03, .415), (.50 * k, .52, .09), M["seat"], fr, .035)
    g.box((0, .02, .36), (.44 * k, .44, .05), M["white"], fr, .02)
    c = fr @ Matrix.Translation((0, -.02, 0))
    rows = [(.40, .30, 66), (.62, .325, 62), (.85, .335, 52), (top - .18, .335, 44), (top - .07, .33, 39), (top - .02, .325, 32), (top, .32, 22)]
    for off, m, shrink in ((0, "white", 0), (-.035, "seat", 7)):                        # shell, then padding inside
        pts, n = [], 16
        for z, r, half in rows:
            z = z - (.05 if shrink and z > top - .1 else 0)
            for rr in (r * k + off, r * k + off - .032):
                for i in range(n + 1):
                    q = rad(180 + (half - shrink) * (2 * i / n - 1))
                    pts.append((rr * math.sin(q), rr * math.cos(q) - .10 * (z - .4), z))
        w, f, L = n + 1, [], len(rows)
        at = lambda j, s, i: (2 * j + s) * w + i
        for j in range(L - 1):
            for i in range(n):
                f += [(at(j, 0, i), at(j, 0, i + 1), at(j + 1, 0, i + 1), at(j + 1, 0, i)), (at(j, 1, i), at(j + 1, 1, i), at(j + 1, 1, i + 1), at(j, 1, i + 1))]
            f += [(at(j, 0, 0), at(j + 1, 0, 0), at(j + 1, 1, 0), at(j, 1, 0)), (at(j, 0, n), at(j, 1, n), at(j + 1, 1, n), at(j + 1, 0, n))]
        for i in range(n):
            f += [(at(0, 0, i), at(0, 1, i), at(0, 1, i + 1), at(0, 0, i + 1)), (at(L - 1, 0, i), at(L - 1, 0, i + 1), at(L - 1, 1, i + 1), at(L - 1, 1, i))]
        bmesh.ops.recalc_face_normals(g.b, faces=g.add(pts, f, M[m], c))
    for s in (-1, 1):
        x = s * (.31 * k + .03)
        g.box((x, .06, .665), (.085, .44, .045), M["white"], fr, .02)
        g.box((x, -.08, .55), (.045, .10, .22), M["steel"], fr, .012)
        if captain:
            g.quad([(x - .032, .10, .692), (x + .032, .10, .692), (x + .032, .26, .692), (x - .032, .26, .692)], M[("shields_1", "weapons_1")[s > 0]], fr)
            g.box((x, .06, .636), (.088, .40, .010), M["line"], fr, 0)


def curved(g, a0, a1, lo, hi, m, fr, n=10):
    """picture on a piece of cone, read from the inside. lo, hi: (radius, z)"""
    for i in range(n):
        q = [rad(a0 + (a1 - a0) * k / n) for k in (i, i + 1)]
        f = g.quad([(r * math.sin(t), r * math.cos(t), z) for t, (r, z) in ((q[0], lo), (q[1], lo), (q[1], hi), (q[0], hi))], m, fr)
        for l, uv in zip(f.loops, ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))):
            l[g.uv].uv = (uv[0] / n, uv[1])


SEATS, HALF = {}, 62
for name, deg in STATIONS.items():
    fr = Matrix.Rotation(-rad(deg), 4, "Z") @ Matrix.Translation((0, R_STATION, 0))
    g, I = Mesh(f"station_{name}", fr), Matrix()
    sweep(g, [(.62, .725), (.64, .70), (1.10, .70), (1.17, .76), (1.17, .895), (1.12, .925), (1.06, .925), (.62, .765)], -HALF, HALF, M["white"])
    sweep(g, [(.80, 0), (1.06, 0), (1.10, .70), (.86, .70)], -HALF + 9, HALF - 9, M["graphite"])
    sweep(g, [(.775, .60), (.80, .60), (.80, .632), (.775, .632)], -HALF + 9, HALF - 9, M[name])                       # coloured line: which station it is
    sweep(g, [(1.172, .80), (1.182, .80), (1.182, .835), (1.172, .835)], -HALF + 2, HALF - 2, M[name])
    sweep(g, [(1.10, .04), (1.115, .04), (1.13, .60), (1.115, .60)], -HALF + 14, HALF - 14, M["white"])
    for s in (-1, 1):                                    # round white feet at both ends
        sweep(g, [(.66, 0), (1.13, 0), (1.15, .03), (1.15, .71), (.66, .71)], s * (HALF - 13), s * HALF, M["white"], n=3)
    slope = lambda r: (r, .765 + (r - .62) * (.16 / .44) + .006)
    sweep(g, [(.66, .772), (1.045, .912), (1.045, .9225), (.66, .7825)], -HALF + 4, HALF - 4, M["back"])
    for a0, a1, pic in ((-56, -21, 1), (-18, 18, 0), (21, 56, 1)):
        lo, hi = slope(.69), slope(1.02)
        curved(g, a0, a1, (lo[0], lo[1] + .007), (hi[0], hi[1] + .007), M[f"{name}_{pic}"], I)
    chair(g, I)
    finish(g, desks)
    g = Mesh(f"screens_{name}", fr)
    for a0, a1, pic, up in ((-19, 19, 0, .06), (-58, -25, 1, 0), (25, 58, 1, 0)):
        curved(g, a0, a1, (1.13, 1.02 + up), (1.20, 1.44 + up), M[f"{name}_air_{pic}"], I)
    g.done(holo)
    g = Mesh(f"screen_edges_{name}", fr)
    for a0, a1, up in ((-19, 19, .06), (-58, -25, 0), (25, 58, 0)):
        sweep(g, [(1.125, 1.005 + up), (1.135, 1.005 + up), (1.135, 1.017 + up), (1.125, 1.017 + up)], a0, a1, M[name])
    g.done(holo)
    l = D.lights.new(f"screen_{name}", "AREA")
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", 1.2, .4, 7, tuple(.25 + .75 * c for c in COL[name])
    o = D.objects.new(l.name, l)
    o.matrix_world = fr @ Matrix.Translation((0, 1.0, 1.25)) @ V((0, -1, -.1)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    lights.objects.link(o)
    SEATS[name] = fr

cap = Matrix.Translation(CAPTAIN + V((0, .05, DAIS + .008)))
g = Mesh("captain_chair", cap)
chair(g, Matrix(), True)
finish(g, desks)
SEATS["captain"] = cap

# round table and the enemy above it
g = Mesh("holo_table", Matrix.Translation(TABLE))
sweep(g, [(.001, 0), (.50, 0), (.50, .04), (.34, .10), (.30, .40), (.42, .62), (.001, .62)], 0, 360, M["graphite"], n=64)
sweep(g, [(.001, .62), (.80, .62), (.90, .68), (.90, .76), (.86, .80), (.001, .80)], 0, 360, M["white"], n=96)
sweep(g, [(.902, .70), (.912, .70), (.912, .735), (.902, .735)], 0, 360, M["line"], n=96)
sweep(g, [(.78, .80), (.81, .80), (.81, .808), (.78, .808)], 0, 360, M["line"], n=96)
o = finish(g, desks)
me = o.data                                              # tactical map
g = Mesh("table_map", Matrix.Translation(TABLE))
n = 64
f = g.add([(.76 * math.cos(2 * pi * i / n), .76 * math.sin(2 * pi * i / n), .806) for i in range(n)], [tuple(range(n))], M["map"])[0]
for i, l in enumerate(f.loops):
    l[g.uv].uv = (.5 + math.cos(2 * pi * i / n) / 2, .5 + math.sin(2 * pi * i / n) / 2)
g.done(desks)
g = Mesh("holo_beam", Matrix.Translation(TABLE))
n = 64
g.add([(r * math.cos(2 * pi * i / n), r * math.sin(2 * pi * i / n), z) for r, z in ((.74, .81), (1.0, 1.75)) for i in range(n)],
      [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], M["beam"])
g.done(holo)
with D.libraries.load(os.path.abspath(a.hologram)) as (src, dst):
    dst.objects = ["hologram"]
h = dst.objects[0]
h.data.materials.append(M["holo"])
h.scale = (1.9, 1.9, 1.9)
# top of the ship turned to the captain, bow to the left
h.location, h.rotation_euler = TABLE + V((0, 0, 1.95)), (Matrix.Rotation(rad(58), 3, "X") @ Matrix.Rotation(rad(68), 3, "Z")).to_euler()
holo.objects.link(h)

# ---------------------------------------------------------------------- crew
if not a.no_crew:
    with D.libraries.load(os.path.abspath(a.crew)) as (src, dst):
        dst.objects = [o for o in src.objects if o.startswith("crew_")]
    wardrobe = {o.name: o for o in dst.objects}
    for name, seat in SEATS.items():
        cpt = name == "captain"
        suit = "commander" if cpt else "pilot"
        rig = wardrobe[f"crew_{suit}_rig"]
        arm = rig.copy()                                 # meshes are shared
        arm.name = f"{name}_rig"
        crew.objects.link(arm)
        for k in [k for k in wardrobe.values() if k.parent == rig]:
            o = k.copy()
            o.name = k.name.replace(f"crew_{suit}", name)
            o.parent = arm
            for md in o.modifiers:
                if md.type == "ARMATURE":
                    md.object = arm
            crew.objects.link(o)
        for b in arm.pose.bones:
            b.matrix_basis = Matrix()
        fr = seat.to_3x3().to_4x4()
        w = lambda x, y, z: fr.to_3x3() @ V((x, y, z))
        arm.matrix_world = fr @ Matrix.Rotation(pi, 4, "Z") @ Matrix.Rotation(pi / 2, 4, "X")
        bpy.context.view_layer.update()
        lean = -.12 if cpt else .08
        look = rnd.uniform(-.25, .25) if not cpt else 0
        for b, d in (("Spine", (0, lean, 1)), ("Spine1", (0, lean, 1)), ("Spine2", (0, lean * .8, 1)), ("Neck", (0, .1, 1)), ("Head", (look * .2, .02 if cpt else .12, 1))):
            aim(arm, b, w(*d))
        for side, s in (("Left", -1), ("Right", 1)):
            aim(arm, side + "UpLeg", w(s * (.22 if cpt else .10), 1, .02))
            aim(arm, side + "Leg", w(s * .02, .22 if cpt else -.05, -1))
            aim(arm, side + "Foot", w(s * .15, 1, -.42))
            aim(arm, side + "Arm", w(s * (.42 if cpt else .22), .34 if cpt else .52, -.85))
            aim(arm, side + "ForeArm", w(-s * (.02 if cpt else -.05 + .15 * rnd.random()), 1, -.10 if cpt else .12 + .10 * rnd.random()))
            aim(arm, side + "Hand", w(0, 1, -.12))
        hip = arm.matrix_world @ arm.pose.bones["mixamorig:LeftUpLeg"].head.lerp(arm.pose.bones["mixamorig:RightUpLeg"].head, .5)
        arm.matrix_world = Matrix.Translation(seat @ V((0, -.08, .53)) - hip) @ arm.matrix_world
        bpy.context.view_layer.update()
        print("QA crew", name, "wears", suit, "ankle height", round((arm.matrix_world @ arm.pose.bones["mixamorig:LeftFoot"].head).z - seat.translation.z, 3))
    for o in wardrobe.values():
        D.objects.remove(o)


# -------------------------------------------------------------------- lights
def lamp(name, kind, at, to, energy, colour, **k):
    l = D.lights.new(name, kind)
    l.energy, l.color = energy, colour
    for q, v in k.items():
        setattr(l, q, v)
    o = D.objects.new(name, l)
    o.location, o.rotation_euler = at, (V(to) - V(at)).to_track_quat("-Z", "Y").to_euler()
    lights.objects.link(o)


lamp("ring", "AREA", (0, 0, 3.5), (0, 0, 0), 210, (.80, .91, 1), shape="DISK", size=4.2)
lamp("window", "AREA", (0, 4.7, 2.1), (0, 0, 1.0), 85, (.50, .45, 1), shape="RECTANGLE", size=6, size_y=1.6)
lamp("hologram", "POINT", TABLE + V((0, 0, 1.3)), (0, 0, 0), 12, (1, .25, .32), shadow_soft_size=.4)
for s in (-1, 1):
    lamp(f"wall_{s}", "AREA", (s * 3.4, -3.2, .7), (s * 5.2, -2.4, 1.8), 16, (.30, .75, 1), size=1.6)
head = SEATS["captain"] @ V((0, 0, 1.0))
lamp("captain_key", "SPOT", head + V((-1.1, 2.0, 1.7)), head, 70, (.85, .94, 1), spot_size=rad(44), spot_blend=.5, shadow_soft_size=.08)
lamp("captain_rim", "SPOT", head + V((1.3, -1.2, 1.3)), head, 55, (.25, .65, 1), spot_size=rad(50), spot_blend=.5, shadow_soft_size=.08)
w = sc.world = D.worlds.new("dark")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.018, .024, .040, 1)

# ------------------------------------------------------------------- cameras
for name, loc, to, lens in (("wide", (1.55, -4.75, 2.45), (-.25, 1.6, 1.15), 18), ("captain", (-1.75, .1, 1.35), (.12, -2.35, 1.22), 30),
                            ("weapons", (1.0, -1.5, 1.95), (3.5, .95, 1.0), 26), ("front", (0, 4.75, 2.55), (0, -1.6, .85), 17), ("plan", (0, 0, 15), (0, .001, 0), 34)):
    c = D.cameras.new(name)
    c.lens, c.clip_end = lens, 200
    o = D.objects.new(f"Cam_{name}", c)
    o.location, o.rotation_euler = loc, (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
sc.camera = D.objects["Cam_wide"]

outlines(sc)
D.orphans_purge(do_recursive=True)
path = os.path.abspath(a.output)
os.makedirs(os.path.dirname(path), exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
print("QA saved", path, len(D.objects), "objects", sum(len(m.polygons) for m in D.meshes), "faces")

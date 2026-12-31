"""Step 2b - Build the bridge of the Eradicator: room, 4 stations, captain's chair, tactical table, crew. Cel look (EEVEE).

  blender --background --python-exit-code 1 --python scripts/step2b_bridge.py [-- --no-crew]

Metres, bow (window) = +Y. Stations: `STATIONS` below. Crew: step 2a, posed by code.
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cel import Mesh, N, aim, glow, outlines, paint, rnd  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--screens", default="output/step2/2a_screens")
p.add_argument("--nebula", default="../Eradicator-workflow/output/step4/4a_skybox/candidates/nebula_s1.png")
p.add_argument("--crew", default="output/step2/2a_crew/crew.blend")
p.add_argument("--output", default="output/step2/2b_bridge/bridge.blend")
p.add_argument("--suit", default="engines", help="armour of the crew, a role of step 2a (`own`: one armour per station)")
p.add_argument("--captain-suit", default="original", help="armour of the captain, a variant of step 2a")
p.add_argument("--no-crew", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
D, sc = bpy.data, bpy.context.scene
V, pi = Vector, math.pi
COL = {"shields": (.06, .68, .75), "weapons": (1, .09, .03), "engines": (1, .35, .03), "helm": (.30, .75, .10)}
# name: position of the console, heading in degrees (0 = faces the window), size
STATIONS = {"shields": ((-3.55, .75), 48), "weapons": ((3.55, .75), -48), "engines": ((-1.75, 3.75), 10), "helm": ((1.75, 3.75), -10)}
DAIS = .42                                              # height of the captain's platform
SECTION = [(-5.3, 0), (-5.3, 2.15), (-3.7, 3.75), (3.7, 3.75), (5.3, 2.15), (5.3, 0)]      # room cross-section
Y0, Y1 = -6.6, 6.0


M = {"wall": paint("wall", (.40, .17, .10), .42, .22), "rib": paint("rib", (.17, .085, .07), .38), "floor": paint("floor", (.15, .105, .10), .36, .18),
     "steel": paint("steel", (.20, .185, .20)), "dark": paint("dark", (.055, .045, .06)), "desk": paint("desk", (.26, .135, .09), .37),
     "leather": paint("leather", (.085, .055, .055)), "bolt": paint("bolt", (.30, .20, .16)), "copper": paint("copper", (.40, .17, .08)),
     "strip": glow("strip", (1, .36, .07), 1.0), "white": glow("lamp_white", (1, .85, .6), 1.4), "table": glow("table_map", (1, 1, 1), 1.5, f"{a.screens}/tactical.png")}
for k, c in COL.items():
    M[k] = glow(f"glow_{k}", c, 1.5)
    M[f"{k}_paint"] = paint(f"{k}_paint", tuple(.05 + .5 * v for v in c))
    for i in (0, 1):
        M[f"{k}_{i}"] = glow(f"screen_{k}_{i}", (1, 1, 1), 1.25, f"{a.screens}/{k}_{i}.png")


def coll(name):
    c = D.collections.new(name)
    sc.collection.children.link(c)
    return c


room, ceiling, desks, crew, lights = (coll(n) for n in ("room", "ceiling", "stations", "crew", "lights"))


def plates(g, o, u, v, m, cell=(1.25, .95), skip=None, rivets=True):
    """surface of riveted plates. o: corner, u / v: full side vectors; the room is on the side of u x v"""
    lu, lv = u.length, v.length
    n = u.cross(v).normalized()
    fr = Matrix((u.normalized(), v.normalized(), n)).transposed().to_4x4()
    fr.translation = o
    g.box((lu / 2, lv / 2, -.09), (lu, lv, .08), M["dark"], fr, 0)
    ny = max(1, round(lv / cell[1]))
    for j in range(ny):
        x, h = 0.0, lv / ny
        while x < lu - .01:
            w = min(cell[0] * rnd.uniform(.6, 1.5), lu - x)
            if lu - x - w < .35:
                w = lu - x
            c = (x + w / 2, (j + .5) * h)
            if not (skip and skip(fr @ V((*c, 0)))):
                t = rnd.choice((.0, .0, .018))
                g.box((*c, -.03 + t / 2), (w - .025, h - .025, .06 + t), m, fr, .01)
                if rivets:
                    nx = max(2, round((w - .14) / .24))
                    for i in range(nx):
                        for s in (-1, 1):
                            q = (x + .07 + (w - .14) * i / (nx - 1), c[1] + s * (h / 2 - .06))
                            g.cyl((*q, t), (*q, t + .014), .017, M["bolt"], fr, 6, .009)
            x += w


# ---------------------------------------------------------------------- room
g = Mesh("floor")
plates(g, V((-5.3, Y0, 0)), V((10.6, 0, 0)), V((0, Y1 - Y0, 0)), M["floor"], (1.7, 1.3))
g.done(room)
for i, name in ((0, "wall_left"), (1, "slope_left"), (2, "roof"), (3, "slope_right"), (4, "wall_right")):
    (x0, z0), (x1, z1) = SECTION[i], SECTION[i + 1]
    g = Mesh(name)
    # corner and sides chosen so that u x v points into the room
    plates(g, V((x0, Y0, z0)), V((0, Y1 - Y0, 0)), V((x1 - x0, 0, z1 - z0)), M["rib"] if name == "roof" else M["wall"], (1.5, .9))
    g.done(ceiling if name == "roof" else room)

g = Mesh("ribs")                                        # arches of the hull
for y in (-6.5, -3.95, -1.35, 1.25, 3.85):
    for i in range(5):
        (x0, z0), (x1, z1) = SECTION[i], SECTION[i + 1]
        d = V((x1 - x0, 0, z1 - z0))
        fr = Matrix((V((0, 1, 0)), d.normalized(), V((0, 1, 0)).cross(d.normalized()))).transposed().to_4x4()
        fr.translation = V((x0, y, z0))
        g.box((0, d.length / 2, .10), (.26, d.length + .12, .22), M["rib"], fr, .03)
        for k in range(int(d.length / .32)):
            for s in (-.085, .085):
                g.cyl((s, .2 + k * .32, .21), (s, .2 + k * .32, .232), .02, M["bolt"], fr, 6, .011)
g.done(room)

# front wall: octagonal bay in three panes
WX, WZ0, WZ1, CUT = 4.3, 1.32, 3.42, .70
g = Mesh("window")
octo = [(-WX, WZ0 + CUT), (-WX + CUT, WZ0), (WX - CUT, WZ0), (WX, WZ0 + CUT), (WX, WZ1 - CUT), (WX - CUT, WZ1), (-WX + CUT, WZ1), (-WX, WZ1 - CUT)]
hull = [(-5.4, 0), (-5.4, 0), (5.4, 0), (5.4, 0), (5.4, 2.2), (3.8, 3.85), (-3.8, 3.85), (-5.4, 2.2)]


def wedge(pts, y0, y1, m, bevel=.02):
    n = len(pts)
    g.add([(x, y, z) for y in (y0, y1) for x, z in pts], [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] +
          [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], m, Matrix(), bevel)


for i in range(8):
    j = (i + 1) % 8
    pts = [q for k, q in enumerate((hull[i], hull[j], octo[j], octo[i])) if k == 0 or q != hull[i]]
    wedge(pts, Y1 - .05, Y1 + .3, M["wall"])
    d = (V((*octo[j], 0)) - V((*octo[i], 0))).normalized()
    out = V((d.y, -d.x, 0)) * .17
    a0, a1 = V((*octo[i], 0)), V((*octo[j], 0))
    wedge([tuple((a0 + out).xy), tuple((a1 + out).xy), tuple((a1 - out * .5).xy), tuple((a0 - out * .5).xy)], Y1 - .24, Y1 + .34, M["steel"], .03)
    for k in range(int((a1 - a0).length / .3) + 1):
        q = a0 + d * (.1 + k * .3) + out * .45
        if (q - a0).length < (a1 - a0).length:
            g.cyl((q.x, Y1 - .24, q.y), (q.x, Y1 - .265, q.y), .028, M["bolt"], Matrix(), 6, .016)
for x in (-1.32, 1.32):
    g.box((x, Y1 + .05, (WZ0 + WZ1) / 2), (.24, .5, WZ1 - WZ0 + .1), M["steel"], Matrix(), .04)
g.done(room)
g = Mesh("space")
k = 1.0
g.quad([(-27 * k, 34, -9.5), (27 * k, 34, -9.5), (27 * k, 34, 14.1), (-27 * k, 34, 14.1)], glow("nebula", (1, 1, 1), 2.4, a.nebula))
g.done(room)

# back wall with an armoured door
g = Mesh("back_wall")
plates(g, V((5.4, Y0, 0)), V((-10.8, 0, 0)), V((0, 0, 3.9)), M["wall"], (1.5, .95))
g.box((0, Y0 + .1, DAIS + 1.1), (1.7, .22, 2.3), M["steel"], Matrix(), .06)
g.box((0, Y0 + .2, DAIS + 1.05), (1.25, .12, 2.0), M["rib"], Matrix(), .05)
g.box((0, Y0 + .28, DAIS + 1.05), (.06, .06, 1.9), M["dark"])
g.done(room)

# captain's platform: two steps
g = Mesh("dais")
for z, w, y in ((DAIS, 5.2, -2.55), (DAIS / 2, 5.9, -2.2)):
    g.extrude([(Y0, 0), (y, 0), (y, z), (Y0, z)], -w / 2, w / 2, M["rib"], Matrix(), .02)
    g.box((0, y - .02, z - .05), (w - .3, .06, .035), M["strip"], Matrix(), 0)
plates(g, V((-2.5, Y0 + .1, DAIS + .012)), V((5.0, 0, 0)), V((0, 3.85, 0)), M["floor"], (1.3, 1.0), rivets=False)
for s in (-1, 1):                                       # hand rails
    for y in (-5.6, -4.3, -2.95):
        g.cyl((s * 2.45, y, DAIS), (s * 2.45, y, DAIS + .95), .028, M["steel"])
    for z in (.5, .95):
        g.cyl((s * 2.45, -5.6, DAIS + z), (s * 2.45, -2.95, DAIS + z), .03, M["copper"])
g.done(room)


def tube(name, pts, r, m, where):
    cu = D.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", r, 3, 10
    s = cu.splines.new("BEZIER")
    s.bezier_points.add(len(pts) - 1)
    for b, q in zip(s.bezier_points, pts):
        b.co, b.handle_left_type, b.handle_right_type = q, "AUTO", "AUTO"
    cu.materials.append(m)
    where.objects.link(D.objects.new(name, cu))


g = Mesh("pipes")
for x, r, m in ((-3.05, .13, "steel"), (-2.65, .08, "copper"), (2.7, .15, "steel"), (3.15, .07, "copper"), (-.75, .06, "steel"), (.9, .09, "steel")):
    g.cyl((x, Y0, 3.42), (x, Y1, 3.42), r, M[m])
    for y in range(-6, 6, 2):
        g.cyl((x, y + .3, 3.42), (x, y + .42, 3.42), r + .03, M["rib"])
g.done(ceiling)
for i in range(9):
    x, y = rnd.uniform(-2.9, 2.9), rnd.uniform(-5.5, 3)
    dx, dy = rnd.uniform(-1.6, 1.6), rnd.uniform(1, 2.8)
    tube(f"cable_{i}", [(x, y, 3.6), (x + dx * .5, y + dy * .5, 3.6 - rnd.uniform(.35, .65)), (x + dx, y + dy, 3.6)], rnd.uniform(.018, .035), M["dark"], ceiling)
for s in (-1, 1):
    for i in range(3):
        y = -5 + i * 2.6
        tube(f"wall_cable_{s}_{i}", [(s * 5.18, y, .05), (s * 5.12, y + .15, 1.2), (s * 5.15, y + .1, 2.1), (s * 4.3, y + .3, 2.95), (s * 3.5, y + .3, 3.6)], .035, M["dark"], room)

# light strips on the slopes + wall cabinets
g = Mesh("strips")
for s in (-1, 1):
    for y in (-5.2, -2.65, -.05, 2.55, 4.9):
        n = V((-s * .707, 0, -.707))
        c = V((s * 4.5, y, 2.95)) + n * .06
        fr = Matrix((V((0, 1, 0)), n.cross(V((0, 1, 0))), n)).transposed().to_4x4()
        fr.translation = c
        long = 1.7 if y < 4 else .9
        g.box((0, 0, 0), (long, .24, .08), M["steel"], fr, .02)
        g.box((0, 0, .045), (long - .14, .12, .05), M["strip"], fr, 0)
        l = D.lights.new(f"strip_{s}_{y}", "AREA")
        l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", long, .2, 34, (1, .56, .24)
        o = D.objects.new(l.name, l)
        o.matrix_world = Matrix.Translation(c + n * .12) @ n.to_track_quat("-Z", "Y").to_matrix().to_4x4()
        lights.objects.link(o)
g.done(room)
g = Mesh("cabinets")
for s in (-1, 1):
    for y, h in ((-5.2, 1.9), (-2.65, 1.5)):
        fr = Matrix.Translation((s * 5.02, y, 0)) @ Matrix.Rotation(s * pi / 2, 4, "Z")           # local +Y faces the room
        g.box((0, 0, h / 2), (1.7, .55, h), M["desk"], fr, .03)
        for i in range(3):
            g.box((-.54 + i * .54, .29, h * .33), (.46, .04, h * .5), M["wall"], fr, .015)
            g.box((-.54 + i * .54 + .15, .33, h * .36), (.04, .05, .2), M["steel"], fr, .01)
        for i in range(12):
            g.box((-.66 + (i % 6) * .26, .29, h - .18 - (i // 6) * .14), (.09, .05, .07), rnd.choice([M["strip"], M["white"], M["weapons"], M["helm"], M["dark"]]), fr, .008)
g.done(room)


# ------------------------------------------------------------------ stations
def chair(g, fr, captain=False):
    """seat at .46 m, faces +Y"""
    w = .66 if captain else .52
    g.cyl((0, 0, 0), (0, 0, .06), .36 if captain else .27, M["steel"], fr, 20, bevel=.01)
    g.cyl((0, 0, .06), (0, 0, .36), .07, M["steel"], fr)
    g.box((0, .02, .40), (w, .54, .12), M["leather"], fr, .035)
    top = 1.42 if captain else 1.08
    tilt = fr @ Matrix.Translation((0, -.27, .42)) @ Matrix.Rotation(math.radians(8), 4, "X")
    g.box((0, -.05, (top - .42) / 2), (w, .12, top - .42), M["leather"], tilt, .04)
    g.box((0, -.13, (top - .42) / 2), (w * .7, .06, (top - .42) * .8), M["steel"], tilt, .02)
    if captain:
        g.box((0, .0, top - .36), (.36, .14, .22), M["leather"], tilt, .04)
        for s in (-1, 1):
            g.box((s * .29, .03, .5), (.09, .12, .75), M["desk"], tilt, .03)
    for s in (-1, 1):
        x = s * (w / 2 + .06)
        g.box((x, -.12, .52), (.06, .08, .26), M["steel"], fr, .01)
        g.box((x, .04, .66), (.11, .46, .06), M["desk"] if captain else M["leather"], fr, .02)
        if captain:
            g.quad([(x - .045, .08, .695), (x + .045, .08, .695), (x + .045, .24, .695), (x - .045, .24, .695)], M[("shields_1", "weapons_1")[s > 0]], fr)


SEATS = {}
for name, ((x, y), deg) in STATIONS.items():
    fr = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(deg), 4, "Z")
    g = Mesh(f"station_{name}", fr)
    I = Matrix()
    for wing in (-1, 0, 1):                            # centre + two angled wings
        q = I if not wing else Matrix.Translation((wing * .72, 0, 0)) @ Matrix.Rotation(-wing * math.radians(-38), 4, "Z") @ Matrix.Translation((wing * .42, 0, 0))
        q = I if not wing else Matrix.Translation((wing * .72, .0, 0)) @ Matrix.Rotation(-wing * math.radians(38), 4, "Z") @ Matrix.Translation((wing * .40, 0, 0))
        hw = .72 if not wing else .40
        g.extrude([(.12, 0), (.78, 0), (.78, .72), (.12, .72)], -hw + .03, hw - .03, M["desk"], q, .015)
        g.extrude([(-.12, .70), (.42, .78), (.42, .72), (-.12, .645)][::-1], -hw, hw, M["steel"], q, .012)
        g.extrude([(.38, .72), (.84, .72), (.84, 1.24), (.56, 1.24)], -hw, hw, M["desk"], q, .02)
        # screen on the sloped face: from (.38,.72) to (.56,1.24)
        lo, hi = V((0, .395, .80)), V((0, .535, 1.205))
        back = V((0, -.022, .008))
        for sx, sw, pic in (((0, .30, 0),) if wing else ((-.35, .30, 0), (.35, .30, 1))):
            pic = 1 if wing else pic
            g.quad([V((sx - sw, 0, 0)) + lo + back, V((sx + sw, 0, 0)) + lo + back, V((sx + sw, 0, 0)) + hi + back, V((sx - sw, 0, 0)) + hi + back], M[f"{name}_{pic}"], q)
            mid, slope = (lo + hi) / 2, math.atan2(hi.y - lo.y, hi.z - lo.z)
            f2 = q @ Matrix.Translation(V((sx, 0, 0)) + mid) @ Matrix.Rotation(-slope, 4, "X")
            L = (hi - lo).length
            for bx, bz, bw, bh in ((0, L / 2 + .012, 2 * sw + .05, .03), (0, -L / 2 - .012, 2 * sw + .05, .03), (-sw - .012, 0, .03, L), (sw + .012, 0, .03, L)):
                g.box((bx, -.02, bz), (bw, .06, bh), M["dark"], f2, .008)
        for i in range(3 if not wing else 2):          # doors, vents and lamps under the desk
            x = (i - (1 if not wing else .5)) * (.44 if not wing else .36)
            g.box((x, .11, .36), (.36 if not wing else .30, .035, .52), M["wall"], q, .012)
            for j in range(3):
                g.box((x, .085, .20 + j * .06), (.2, .02, .022), M["dark"], q, 0)
            g.box((x + .1, .085, .54), (.05, .02, .03), M[name], q, 0)
        keys = q @ Matrix.Translation((0, .12, .738)) @ Matrix.Rotation(math.atan2(.08, .54), 4, "X")
        nx = int(hw * 2 / .062) - 1
        for i in range(nx):
            for j in range(4):
                if rnd.random() < .8:
                    m = M["dark"] if rnd.random() < .5 else M["steel"] if rnd.random() < .55 else rnd.choice([M[name], M["strip"], M["white"]])
                    g.box(((i - (nx - 1) / 2) * .062, -.13 + j * .075, .01), (.044, .05, .028), m, keys, .005)
        for i in range(2 if wing else 0):              # levers
            g.cyl((-.12 + i * .24, .19, 0), (-.12 + i * .24, .13, .15), .011, M["steel"], keys, 8)
            g.cyl((-.12 + i * .24, .137, .13), (-.12 + i * .24, .12, .175), .024, M[f"{name}_paint"], keys, 10)
        g.box((0, .60, 1.262), (hw * 2 - .12, .10, .03), M[name], q, 0)                        # coloured strip: which station it is
        for i in range(3 if not wing else 2):
            g.box(((i - (1 if not wing else .5)) * .42, .805, .40), (.34, .05, .5), M["wall"], q, .015)
    l = D.lights.new(f"screen_{name}", "AREA")
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", 1.4, .4, 9, tuple(.25 + .75 * c for c in COL[name])
    o = D.objects.new(l.name, l)
    o.matrix_world = fr @ Matrix.Translation((0, .3, 1.05)) @ V((0, -1, .1)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    lights.objects.link(o)
    seat = Matrix.Translation((0, -.52, 0))
    chair(g, seat)
    g.done(desks)
    SEATS[name] = fr @ seat

cap = Matrix.Translation((0, -4.0, DAIS + .02))
g = Mesh("captain_chair", cap)
chair(g, Matrix(), True)
g.done(desks)
SEATS["captain"] = cap

# tactical table: enemy in the middle of the hologram
g = Mesh("tactical_table", Matrix.Translation((0, .15, 0)))
g.cyl((0, 0, 0), (0, 0, .14), .72, M["steel"], n=12, bevel=.02)
g.cyl((0, 0, .14), (0, 0, .66), .50, M["desk"], n=12, r1=.62, bevel=.02)
g.cyl((0, 0, .66), (0, 0, .84), .98, M["desk"], n=32, bevel=.025)
g.cyl((0, 0, .84), (0, 0, .87), .93, M["steel"], n=32)
g.quad([(-.88, -.88, .874), (.88, -.88, .874), (.88, .88, .874), (-.88, .88, .874)], M["table"])
g.done(desks)
# round map: cut the square corners
me = D.objects["tactical_table"].data
b = bmesh.new()
b.from_mesh(me)
sq = next(f for f in b.faces if me.materials[f.material_index] == M["table"])
uv, si = b.loops.layers.uv.active, sq.material_index
b.faces.remove(sq)
f = b.faces.new([b.verts.new((.88 * math.cos(t * pi / 24), .88 * math.sin(t * pi / 24), .874)) for t in range(48)])
f.material_index = si
for q in f.loops:
    q[uv].uv = (.5 + q.vert.co.x / 1.76, .5 + q.vert.co.y / 1.76)
b.to_mesh(me)
l = D.lights.new("table_light", "POINT")
l.energy, l.color, l.shadow_soft_size = 14, (1, .55, .16), .4
o = D.objects.new(l.name, l)
o.location = (0, .15, 1.25)
lights.objects.link(o)


# ---------------------------------------------------------------------- crew
if not a.no_crew:
    with D.libraries.load(os.path.abspath(a.crew)) as (src, dst):
        dst.objects = [o for o in src.objects if o.startswith("crew_")]
    wardrobe = {o.name: o for o in dst.objects}
    for name, seat in SEATS.items():
        suit = a.captain_suit if name == "captain" else a.suit
        suit = name if suit == "own" else suit
        rig = wardrobe[f"crew_{suit}_rig"]
        arm = rig.copy()                                 # meshes are shared between the people wearing the same armour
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
        cpt = name == "captain"
        lean = -.12 if cpt else .10
        for b, d in (("Spine", (0, lean, 1)), ("Spine1", (0, lean, 1)), ("Spine2", (0, lean * .8, 1)), ("Neck", (0, .1, 1)), ("Head", (0, .02 if cpt else .16, 1))):
            aim(arm, b, w(*d))
        for side, s in (("Left", -1), ("Right", 1)):
            aim(arm, side + "UpLeg", w(s * (.22 if cpt else .10), 1, .02))
            aim(arm, side + "Leg", w(s * .02, .22 if cpt else -.05, -1))
            aim(arm, side + "Foot", w(s * .15, 1, -.42))
            aim(arm, side + "Arm", w(s * (.42 if cpt else .20), .34 if cpt else .52, -.85))
            aim(arm, side + "ForeArm", w(-s * (.02 if cpt else .10), 1, -.10 if cpt else .02 + .10 * rnd.random()))
            aim(arm, side + "Hand", w(0, 1, -.12))
        hip = arm.matrix_world @ arm.pose.bones["mixamorig:LeftUpLeg"].head.lerp(arm.pose.bones["mixamorig:RightUpLeg"].head, .5)
        arm.matrix_world = Matrix.Translation(seat @ V((0, -.10, .53)) - hip) @ arm.matrix_world
        bpy.context.view_layer.update()
        print("QA crew", name, "wears", suit, "ankle height", round((arm.matrix_world @ arm.pose.bones["mixamorig:LeftFoot"].head).z - seat.translation.z, 3))

    for o in wardrobe.values():
        D.objects.remove(o)

# --------------------------------------------- captain: spot from the ceiling, cool light from behind
head = SEATS["captain"] @ V((0, 0, 1.15))
for name, d, e, c, size in (("captain_key", (-.9, 1.9, 1.5), 85, (1, .80, .58), 46), ("captain_rim", (1.0, -.55, 1.2), 45, (.45, .60, 1), 50)):
    l = D.lights.new(name, "SPOT")
    l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = e, c, math.radians(size), .5, .08
    o = D.objects.new(name, l)
    at = head + SEATS["captain"].to_3x3() @ V(d)
    o.matrix_world = Matrix.Translation(at) @ (head - V((0, 0, .25)) - at).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    lights.objects.link(o)

# ------------------------------------------------------ light from the window
l = D.lights.new("window", "AREA")
l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", 7, 1.8, 150, (.50, .42, 1.0)
o = D.objects.new("window", l)
o.matrix_world = Matrix.Translation((0, Y1 - .3, 2.4)) @ V((0, -1, -.35)).to_track_quat("-Z", "Y").to_matrix().to_4x4()
lights.objects.link(o)
w = sc.world = D.worlds.new("dark")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.020, .012, .022, 1)

# ------------------------------------------------------------------- cameras
for name, loc, to, lens in (("wide", (1.9, -6.1, 2.75), (-.35, 2.2, 1.0), 19), ("captain", (-2.1, .2, 1.75), (.25, -4.1, 1.35), 30),
                            ("weapons", (.6, -1.7, 1.85), (3.6, 1.0, .95), 28), ("front", (0, 5.3, 2.7), (0, -2.0, .8), 18), ("plan", (0, -.3, 15), (0, -.299, 0), 34)):
    c = D.cameras.new(name)
    c.lens, c.clip_end = lens, 200
    o = D.objects.new(f"Cam_{name}", c)
    o.location = loc
    o.rotation_euler = (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler()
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

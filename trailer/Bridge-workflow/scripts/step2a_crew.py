"""Step 2a - The original Hegemony armour + five variants, one per role: palette swap of the texture + 3D gear on the bones.

  blender --background --python-exit-code 1 --python scripts/step2a_crew.py

Input: soldier of ../Hangar-workflow. Output: output/step2/2a_crew/crew.blend (`crew_ROLE_rig` + meshes) and two pictures.
Gear is modelled on the T-pose: x = left - / right +, y = front, z = up, metres (feet -0.845, top of the head 0.837).
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cel import Mesh, N, aim, glow, outlines, paint  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--soldier", default="../Hangar-workflow/output/step6/hegemony/6b_scene/scene_toon.blend")
p.add_argument("--output", default="output/step2/2a_crew/crew.blend")
p.add_argument("--set", choices=("hegemony", "hightech"), default="hegemony", help="hightech: `pilot` and `commander` of the Aurora")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
D, sc, V, pi = bpy.data, bpy.context.scene, Vector, math.pi

# colours of the flattened texture (step 6a of the hangar) and what they are
OLD = {"plate": [(102, 96, 78), (79, 74, 64), (119, 102, 67), (99, 86, 60)], "suit": [(69, 69, 69), (64, 58, 50)],
       "trim": [(148, 111, 55), (182, 123, 44)], "visor": [(116, 138, 150)]}
#           armour plates    suit             trim             visor            helmet
ROLES = {
    "captain": ((64, 62, 84), (44, 38, 48), (214, 160, 62), (240, 190, 90), (150, 34, 30)),
    "shields": ((120, 140, 150), (50, 58, 70), (60, 190, 205), (130, 235, 245), (168, 186, 192)),
    "weapons": ((92, 74, 72), (52, 44, 48), (205, 58, 36), (255, 110, 70), (72, 60, 62)),
    "engines": ((176, 122, 44), (62, 54, 50), (58, 46, 44), (255, 214, 130), (206, 146, 48)),
    "helm": ((108, 120, 82), (54, 62, 56), (142, 196, 84), (190, 245, 130), (196, 196, 170)),
    "original": None,                                    # texture of the hangar soldier as it is, no gear
}
if a.set == "hightech":
    ROLES = {"pilot": ((206, 218, 230), (46, 58, 80), (64, 180, 235), (120, 225, 255), (224, 233, 241)),
             "commander": ((66, 82, 118), (32, 38, 56), (206, 220, 234), (120, 225, 255), (224, 233, 241))}
lin = lambda c: tuple((v / 255 / 12.92) if v < 11 else ((v / 255 + .055) / 1.055) ** 2.4 for v in c)

with D.libraries.load(os.path.abspath(a.soldier)) as (src, dst):
    dst.objects = ["Armature", "Mesh_0"]
arm0, body0 = dst.objects
old = body0.data.materials[0]
im0 = next(k.image for k in old.node_tree.nodes if k.type == "TEX_IMAGE" and any(l.to_socket.name in ("A", "B", "Base Color") for o in k.outputs for l in o.links))
W, H = im0.size
px = np.empty(W * H * 4, np.float32)
im0.pixels.foreach_get(px)
rgb = np.round(px.reshape(-1, 4)[:, :3] * 255)
flat = [(kind, i, c) for kind, cs in OLD.items() for i, c in enumerate(cs)]
index = np.stack([((rgb - np.array(c)) ** 2).sum(1) for _, _, c in flat]).argmin(0)

# helmet = faces that follow the head bone
names = {g.index: g.name for g in body0.vertex_groups}
zone = body0.data.attributes.new("helmet", "FLOAT", "POINT")
for v in body0.data.vertices:
    zone.data[v.index].value = float(bool(v.groups) and names[max(v.groups, key=lambda g: g.weight).group] in ("mixamorig:Head", "mixamorig:HeadTop_End"))


def suit(role):
    if not ROLES[role]:
        m = D.materials.new(f"armour_{role}")
        t = N(m)
        k = t.n.new("ShaderNodeTexImage")
        k.image = im0
        t.out(t.mix("MULTIPLY", t.mix("MULTIPLY", k.outputs[0], (1.35, 1.35, 1.35, 1)), t.light()))
        return m
    plate, cloth, trim, visor, helmet = ROLES[role]
    k0 = {"plate": (OLD["plate"][0], plate), "suit": (OLD["suit"][0], cloth), "trim": (OLD["trim"][1], trim), "visor": (OLD["visor"][0], visor)}
    pal = []
    for kind, i, c in flat:                              # keeps the light / dark steps of the original
        ref, new = k0[kind]
        pal.append([min(255, n * sum(c) / sum(ref)) / 255 for n in new])
    out = np.ones((W * H, 4), np.float32)
    out[:, :3] = np.array(pal, np.float32)[index]
    im = D.images.new(f"armour_{role}", W, H)
    im.pixels.foreach_set(out.ravel())
    im.pack()
    m = D.materials.new(f"armour_{role}")
    t = N(m)
    k = t.n.new("ShaderNodeTexImage")
    k.image = im
    z = t.n.new("ShaderNodeAttribute")
    z.attribute_name = "helmet"
    s = t.n.new("ShaderNodeTexImage")                    # original picture: tells the plates from the visor
    s.image = im0
    sep, sub, gt = t.n.new("ShaderNodeSeparateColor"), t.n.new("ShaderNodeMath"), t.n.new("ShaderNodeMath")
    t.l.new(s.outputs[0], sep.inputs[0])
    sub.operation = "SUBTRACT"                           # red > blue: painted plate, not glass nor rubber
    t.l.new(sep.outputs[0], sub.inputs[0])
    t.l.new(sep.outputs[2], sub.inputs[1])
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = .02
    t.l.new(sub.outputs[0], gt.inputs[0])
    f = t.n.new("ShaderNodeMath")
    f.operation = "MULTIPLY"
    t.l.new(z.outputs["Fac"], f.inputs[0])
    t.l.new(gt.outputs[0], f.inputs[1])
    c = t.mix("MIX", k.outputs[0], (*lin(helmet), 1), f.outputs[0])
    t.out(t.mix("MULTIPLY", t.mix("MULTIPLY", c, (1.35, 1.35, 1.35, 1)), t.light()))
    return m


def solid(name, c):
    return paint(name, lin(c))


GOLD, RED, BLACK, METAL = solid("gold", (226, 168, 66)), solid("red_cloth", (150, 26, 26)), solid("black", (40, 34, 42)), solid("metal", (128, 124, 128))
STAND = Matrix.Rotation(pi, 4, "Z") @ Matrix.Rotation(pi / 2, 4, "X")          # rig space -> x right, y front, z up


def shell(g, m, rings, a0, a1, n=28, centre=(0, 0), thick=.012):
    """open cloth around the body. rings: (rx, ry, z) from top to bottom; angles in degrees, 0 = front"""
    ang = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    grid = [[(centre[0] + (rx + o) * math.sin(q), centre[1] + (ry + o) * math.cos(q), z) for q in ang] for o in (0, -thick) for rx, ry, z in rings]
    w, r = n + 1, len(rings)
    v = [q for row in grid for q in row]
    f = []
    for s in (0, 1):
        for i in range(r - 1):
            for j in range(n):
                b = (s * r + i) * w + j
                q = (b, b + 1, b + w + 1, b + w)
                f.append(q if s else q[::-1])
    for j in range(n):                                   # hem and neck
        for i, flip in ((0, 0), (r - 1, 1)):
            q = (i * w + j, i * w + j + 1, (r + i) * w + j + 1, (r + i) * w + j)
            f.append(q[::-1] if flip else q)
    for i in range(r - 1):                               # two front edges
        for j, flip in ((0, 1), (n, 0)):
            q = (i * w + j, (i + 1) * w + j, (r + i + 1) * w + j, (r + i) * w + j)
            f.append(q[::-1] if flip else q)
    g.add(v, f, m)


def arc(g, m, r0, r1, t0, t1, x, half, centre, n=14):
    """band on the helmet, front to back. angles: 0 = front, 90 = top"""
    for i in range(n):
        q = [math.radians(t0 + (t1 - t0) * k / n) for k in (i, i + 1)]
        pr = [(centre[0] + r * k * math.cos(s), centre[1] + r * math.sin(s)) for r, s, k in ((r0, q[0], 1.12), (r1, q[0], 1.05), (r1, q[1], 1.05), (r0, q[1], 1.12))]
        g.extrude(pr[::-1], x - half, x + half, m, bevel=0)


HEAD = (.035, .725)                                      # centre of the helmet (y, z)


def gear(role, part):
    """part(bone) gives a Mesh whose content follows this bone"""
    glowing = glow(f"light_{role}", lin(ROLES[role][3]), 1.3)
    trim = solid(f"trim_{role}", ROLES[role][2])
    plate = solid(f"plate_{role}", ROLES[role][0])
    head, chest = part("Head"), part("Spine2")
    if role == "captain":
        arc(head, GOLD, .108, .124, 20, 205, 0, .026, HEAD)
        arc(head, RED, .122, .178, 32, 212, 0, .015, HEAD, 18)
        R = [(.115, .125, .668), (.19, .165, .664), (.265, .20, .630), (.315, .225, .555), (.335, .24, .455)]
        shell(chest, RED, R, 38, 322)
        shell(chest, GOLD, [(.337, .242, .468), (.341, .246, .440)], 38, 322, thick=.018)
        shell(chest, GOLD, [(.118, .135, .690), (.124, .141, .655)], 25, 335, thick=.02)
        for s in (-1, 1):
            chest.cyl((s * .135, .176, .60), (s * .135, .200, .60), .026, GOLD, n=16)
        for i in range(3):
            chest.box((-.075, .196, .555 - i * .026), (.075, .02, .014), GOLD, bevel=.003)
    if role in ("pilot", "commander"):                   # smooth headset, light on the chest
        for s in (-1, 1):
            head.cyl((s * .098, HEAD[0] - .01, HEAD[1]), (s * .128, HEAD[0] - .01, HEAD[1]), .050, plate, n=24, bevel=.010)
            head.cyl((s * .127, HEAD[0] - .01, HEAD[1]), (s * .132, HEAD[0] - .01, HEAD[1]), .026, glowing, n=18)
        arc(head, trim, .108, .118, 35, 200, 0, .016, HEAD)
        chest.cyl((0, .185, .52), (0, .208, .52), .040, METAL, n=24, bevel=.006)
        chest.cyl((0, .207, .52), (0, .213, .52), .027, glowing, n=20)
    if role == "commander":                              # short cape
        cloth = solid("cape", (52, 66, 104))
        R = [(.115, .125, .668), (.19, .165, .664), (.265, .20, .630), (.315, .225, .555), (.335, .24, .455)]
        shell(chest, cloth, R, 42, 318)
        shell(chest, trim, [(.337, .242, .466), (.341, .246, .448)], 42, 318, thick=.018)
        for s in (-1, 1):
            chest.cyl((s * .135, .176, .60), (s * .135, .198, .60), .022, trim, n=16)
    if role == "shields":
        for s, h in ((-1, .30), (1, .22)):
            chest.box((s * .13, -.165, .625), (.07, .07, .10), plate)
            chest.cyl((s * .13, -.165, .66), (s * .15, -.19, .66 + h), .012, METAL, n=8)
            chest.cyl((s * .15, -.19, .66 + h), (s * .153, -.194, .70 + h), .021, glowing, n=10)
            chest.cyl((s * .14, -.178, .66 + h * .5), (s * .142, -.18, .68 + h * .5), .03, trim, n=12)
            head.cyl((s * .100, HEAD[0] - .01, HEAD[1]), (s * .132, HEAD[0] - .01, HEAD[1]), .046, plate, n=18, bevel=.006)
            head.cyl((s * .131, HEAD[0] - .01, HEAD[1]), (s * .137, HEAD[0] - .01, HEAD[1]), .027, glowing, n=14)
        arc(head, trim, .108, .120, 35, 200, 0, .012, HEAD)
        chest.cyl((0, .185, .52), (0, .212, .52), .050, METAL, n=20, bevel=.006)
        chest.cyl((0, .21, .52), (0, .217, .52), .034, glowing, n=18)
    if role == "weapons":
        for side, s in (("LeftArm", -1), ("RightArm", 1)):
            q = part(side)
            for i, (x, z, w) in enumerate(((.215, .640, .15), (.300, .622, .12), (.375, .604, .09))):
                fr = Matrix.Translation((s * x, -.02, z)) @ Matrix.Rotation(s * math.radians(6 + 3 * i), 4, "Y")
                q.box((0, 0, 0), (w, .30 - .03 * i, .035), plate, fr, .010)
                q.box((s * w * .42, 0, .004), (.018, .305 - .03 * i, .037), trim, fr, .003)
        for i in range(9):                               # shells across the chest
            k = i / 8
            c = V((-.165 + .32 * k, .185 + .022 * math.sin(k * pi), .585 - .27 * k))
            fr = Matrix.Translation(c) @ Matrix.Rotation(math.radians(-40), 4, "Y")
            chest.box((0, -.012, 0), (.046, .012, .062), BLACK, fr, 0)
            chest.cyl((0, .006, -.034), (0, .006, .020), .013, GOLD, fr, 10)
            chest.cyl((0, .006, .020), (0, .006, .044), .013, trim, fr, 10, .003)
        head.box((.122, .055, .765), (.045, .13, .055), BLACK, bevel=.008)                 # rangefinder
        head.cyl((.122, .12, .765), (.122, .135, .765), .021, glowing, n=14)
        arc(head, trim, .108, .119, 45, 200, -.035, .010, HEAD)
        arc(head, trim, .108, .119, 45, 200, .035, .010, HEAD)
    if role == "engines":
        for s in (-1, 1):                                # ear defenders
            head.cyl((s * .098, HEAD[0] - .015, HEAD[1] - .01), (s * .150, HEAD[0] - .015, HEAD[1] - .01), .056, BLACK, n=20, bevel=.012)
            head.cyl((s * .149, HEAD[0] - .015, HEAD[1] - .01), (s * .156, HEAD[0] - .015, HEAD[1] - .01), .034, plate, n=16)
            chest.box((s * .10, .195, .44), (.085, .05, .085), BLACK, bevel=.010)          # tool pouches
            chest.box((s * .10, .224, .466), (.088, .012, .034), plate, bevel=.003)
            part("LeftUpLeg" if s < 0 else "RightUpLeg").box((s * .245, .0, -.14), (.06, .13, .17), BLACK, bevel=.012)
        for i in range(9):                               # band over the head
            q = [math.radians(-5 + 190 * k / 9) for k in (i, i + 1)]
            y = HEAD[0] - .015
            pr = [(r * math.cos(k), HEAD[1] + r * .92 * math.sin(k)) for r, k in ((.121, q[0]), (.137, q[0]), (.137, q[1]), (.121, q[1]))]
            head.add([(x, yy, z) for yy in (y - .014, y + .014) for x, z in pr], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], BLACK)
        head.cyl((0, .115, .812), (0, .165, .806), .036, BLACK, n=18, bevel=.006)          # lamp
        head.cyl((0, .165, .806), (0, .170, .8055), .028, glowing, n=18)
        for i in range(7):                               # hazard stripes on the chest
            chest.box((-.132 + i * .044, .196, .565), (.021, .014, .050), BLACK if i % 2 else plate, Matrix.Translation((0, 0, 0)), .002)
        chest.cyl((.10, .19, .60), (.125, .12, .67), .013, METAL, n=8)
    if role == "helm":
        shell(chest, solid("scarf", (112, 168, 62)), [(.112, .122, .700), (.140, .152, .688), (.150, .162, .660), (.128, .142, .632)], 0, 360, thick=.02)
        chest.box((-.055, .205, .575), (.075, .022, .15), D.materials["scarf"], Matrix.Rotation(math.radians(6), 4, "Y"), .008)
        n = 12                                           # head-up visor
        q = [math.radians(-62 + 124 * i / n) for i in range(n + 1)]
        v = [(.138 * math.sin(k) * 1.0, HEAD[0] + .150 * math.cos(k), z) for z in (.722, .770) for k in q]
        head.add(v, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], glowing)
        for s in (-1, 1):
            head.cyl((s * .100, HEAD[0] - .01, HEAD[1] + .01), (s * .138, HEAD[0] - .01, HEAD[1] + .01), .044, BLACK, n=18, bevel=.008)
            head.box((s * .132, HEAD[0] + .035, .746), (.016, .10, .058), METAL, bevel=.004)
        head.cyl((-.128, HEAD[0] + .01, .705), (-.075, .185, .672), .006, METAL, n=8)      # microphone
        head.cyl((-.085, .180, .674), (-.060, .190, .670), .011, BLACK, n=10)
        head.cyl((.13, HEAD[0] - .02, .74), (.145, HEAD[0] - .05, .90), .006, METAL, n=8)
        arc(head, trim, .108, .118, 35, 200, 0, .022, HEAD)


crew = D.collections.new("crew")
sc.collection.children.link(crew)
for i, role in enumerate(ROLES):
    arm, body = (arm0, body0) if not i else (arm0.copy(), body0.copy())
    if i:
        body.data = body0.data.copy()
    arm.parent = None
    arm.animation_data_clear()
    for c in list(arm.constraints):
        arm.constraints.remove(c)
    crew.objects.link(arm)
    crew.objects.link(body)
    arm.name, body.name = f"crew_{role}_rig", f"crew_{role}"
    body.parent, body.matrix_parent_inverse = arm, Matrix()
    for md in body.modifiers:
        if md.type == "ARMATURE":
            md.object = arm
    body.data.materials[0] = suit(role)
    for b in arm.pose.bones:
        b.matrix_basis = Matrix()
    arm.matrix_world = STAND
    parts = {}

    def part(bone):
        return parts.setdefault(bone, Mesh(f"crew_{role}_{bone}"))

    if ROLES[role]:
        gear(role, part)
    for bone, g in parts.items():
        o = g.done(crew)
        o.data.transform(STAND.inverted())
        o.parent, o.matrix_parent_inverse, o.matrix_basis = arm, Matrix(), Matrix()
        o.vertex_groups.new(name="mixamorig:" + bone).add(range(len(o.data.vertices)), 1, "REPLACE")
        o.modifiers.new("rig", "ARMATURE").object = arm
    # standing at ease, for the pictures
    arm.matrix_world = Matrix.Translation(((i - (len(ROLES) - 1) / 2) * .95, 0, .845)) @ STAND
    bpy.context.view_layer.update()
    for side, s in (("Left", -1), ("Right", 1)):
        aim(arm, side + "Arm", (s * .28, .02, -1))
        aim(arm, side + "ForeArm", (s * .12, .30, -1))
        aim(arm, side + "Hand", (s * .05, .25, -1))
    print("QA", role, len(parts), "gear parts")

for name, d, e, c in (("key", (-.5, 1, .9), 3.2, (1, .9, .8)), ("back", (.6, -1, .8), 2.6, (.8, .85, 1))):
    l = D.lights.new(name, "SUN")
    l.energy, l.color = e, c
    o = D.objects.new(name, l)
    o.rotation_euler = V(d).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(o)
w = sc.world = D.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.045, .032, .05, 1)
outlines(sc)
folder = os.path.dirname(os.path.abspath(a.output))
os.makedirs(folder, exist_ok=True)
D.orphans_purge(do_recursive=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.output), compress=True)
cd = D.cameras.new("cam")
cd.type, cd.ortho_scale = "ORTHO", 5.9
cam = D.objects.new("cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 1920, 720
for name, y in (("front", 6), ("back", -6)):
    cam.location = (0, y, 1.5)
    cam.rotation_euler = (V((0, 0, .92)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{folder}/crew_{name}.png"
    bpy.ops.render.render(write_still=True)
print("QA saved", a.output)

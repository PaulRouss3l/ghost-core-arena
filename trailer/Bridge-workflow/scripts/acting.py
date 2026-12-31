"""Shared by the shots of the two bridges (step 3): key poses, animated lights and screens, camera, target reticle."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cel import Mesh, aim, glow  # noqa: E402

D, V = bpy.data, Vector


def curves(holder):
    """animation curves of an object, light or node tree"""
    act = holder.animation_data.action
    return [c for l in act.layers for s in l.strips for b in s.channelbags for c in b.fcurves]


def interpolation(holder, kind, path=None):
    for c in curves(holder):
        if path is None or path in c.data_path:
            for k in c.keyframe_points:
                k.interpolation = kind


class Actor:
    """crew member seated by step 2b. Key poses start from the seated pose, directions are local: x right, y front, z up"""

    def __init__(self, name, heading):
        self.arm = D.objects[f"{name}_rig"]
        self.fr = Matrix.Rotation(math.radians(heading), 3, "Z")
        self.base = {b.name: b.matrix_basis.copy() for b in self.arm.pose.bones}
        self.last = {}
        for b in self.arm.pose.bones:
            b.rotation_mode = "QUATERNION"

    def key(self, frame, **bones):
        """bones: name=(x, y, z) direction, parents first. The others keep the seated pose"""
        for b in self.arm.pose.bones:
            b.matrix_basis = self.base[b.name]
        bpy.context.view_layer.update()
        keep = {n: (self.arm.matrix_world.to_3x3() @ self.arm.pose.bones["mixamorig:" + n].matrix.to_3x3()) @ V((0, 1, 0))
                for s in ("Left", "Right") for n in (s + "Arm", s + "ForeArm", s + "Hand")}
        for n in ("Spine", "Spine1", "Spine2", "Neck", "Head"):
            if n in bones:
                aim(self.arm, n, self.fr @ V(bones[n]))
        for n, d in keep.items():                        # arms do not follow the back
            aim(self.arm, n, self.fr @ V(bones[n]) if n in bones else d)
        for n in bones:                                  # fingers
            if "Thumb" in n or "Index" in n:
                aim(self.arm, n, self.fr @ V(bones[n]))
        for b in self.arm.pose.bones:
            q = b.matrix_basis.to_quaternion()
            if b.name in self.last and q.dot(self.last[b.name]) < 0:
                q.negate()
            self.last[b.name] = q.copy()
            b.rotation_quaternion = q
            b.keyframe_insert("rotation_quaternion", frame=frame)


def key_colour(mat, keys, kind="LINEAR"):
    """keys: (frame, colour) on the emission of a plain glow material"""
    t = D.materials[mat].node_tree
    s = next(n for n in t.nodes if n.type == "EMISSION").inputs[0]
    for f, c in keys:
        s.default_value = (*c, 1)
        s.keyframe_insert("default_value", frame=f)
    interpolation(t, kind)


def key_light(name, keys, kind="LINEAR"):
    """keys: (frame, energy, colour)"""
    l = D.lights[name]
    for f, e, c in keys:
        l.energy, l.color = e, c
        l.keyframe_insert("energy", frame=f)
        l.keyframe_insert("color", frame=f)
    interpolation(l, kind)


def second_picture(mat, path, keys):
    """screen that switches to another picture. keys: (frame, 0 or 1)"""
    t = D.materials[mat].node_tree
    one = next(n for n in t.nodes if n.type == "TEX_IMAGE")
    to = [l.to_socket for l in one.outputs[0].links]
    two, mix = t.nodes.new("ShaderNodeTexImage"), t.nodes.new("ShaderNodeMix")
    two.image = D.images.load(os.path.abspath(path), check_existing=True)
    mix.data_type = "RGBA"
    t.links.new(one.outputs[0], mix.inputs["A"])
    t.links.new(two.outputs[0], mix.inputs["B"])
    for s in to:
        t.links.new(mix.outputs["Result"], s)
    for f, v in keys:
        mix.inputs["Factor"].default_value = v
        mix.inputs["Factor"].keyframe_insert("default_value", frame=f)
    interpolation(t, "CONSTANT")


def camera(name, keys, kind="BEZIER"):
    """keys: (frame, position, target, lens)"""
    sc = bpy.context.scene
    cam, aim_at = D.objects.new(name, D.cameras.new(name)), D.objects.new(name + "_target", None)
    aim_at.empty_display_size = .1
    for o in (cam, aim_at):
        sc.collection.objects.link(o)
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = aim_at, "TRACK_NEGATIVE_Z", "UP_Y"
    cam.data.clip_end = 200
    for f, loc, to, lens in keys:
        cam.location, aim_at.location, cam.data.lens = loc, to, lens
        cam.keyframe_insert("location", frame=f)
        aim_at.keyframe_insert("location", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
    for h in (cam, aim_at, cam.data):
        for q in curves(h):
            for k in q.keyframe_points:
                k.interpolation, k.handle_left_type, k.handle_right_type = kind, "AUTO_CLAMPED", "AUTO_CLAMPED"
    sc.camera = cam
    return cam


def reticle(at, eye, size, frame, colour, coll, text="TARGET LOCKED"):
    """brackets, ring and text that close on the target at `frame`, turned to `eye`"""
    m = glow("reticle", colour, 1.6)
    q = (V(eye) - V(at)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    root = D.objects.new("reticle", None)
    root.matrix_world = Matrix.Translation(at) @ q
    coll.objects.link(root)
    g = Mesh("reticle_lines")
    s, w, k = size, size * .035, size * .34
    for x in (-1, 1):
        for y in (-1, 1):
            g.box((x * (s - k / 2), y * s * .72, 0), (k, w, .004), m, bevel=0)
            g.box((x * s, y * (s * .72 - k / 2 + w / 2), 0), (w, k, .004), m, bevel=0)
    for i in range(4):
        d = Matrix.Rotation(i * math.pi / 2, 4, "Z")
        g.box((s * .16, 0, 0), (s * .12, w * .7, .004), m, d, 0)
    o = g.done(coll)
    cu = D.curves.new("reticle_text", "FONT")
    cu.body, cu.size, cu.align_x = text, size * .20, "CENTER"
    cu.font = D.fonts.load("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", check_existing=True)
    cu.materials.append(m)
    tx = D.objects.new("reticle_text", cu)
    tx.location = (0, -size * .98, 0)
    coll.objects.link(tx)
    for c in (o, tx):
        c.parent = root
        c.visible_shadow = False
    for f, v in ((frame - 7, 2.3), (frame, .94), (frame + 2, 1.0)):
        root.scale = (v, v, v)
        root.keyframe_insert("scale", frame=f)
    for c, start, blink in ((o, frame - 7, ()), (tx, frame + 1, (frame + 5, frame + 8, frame + 12, frame + 15))):
        for f, hide in [(1, True), (start, False)] + [(b, i % 2 == 0) for i, b in enumerate(blink)]:
            c.hide_render = c.hide_viewport = hide
            c.keyframe_insert("hide_render", frame=f)
            c.keyframe_insert("hide_viewport", frame=f)
    return root


def save(path, end):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end, sc.render.fps = 1, end, 24
    sc.frame_set(1)
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("QA saved", path, end, "frames")

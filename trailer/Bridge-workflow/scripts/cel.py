"""Shared by the bridge scripts: cel materials, simple solids, bone posing, inked outlines (EEVEE)."""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

D, V, pi, rnd = bpy.data, Vector, math.pi, random.Random(11)


# shadow to light, (start, multiplier). A scene can replace the list before it makes its materials.
TONES = [(0, (.30, .17, .27)), (.035, (.56, .40, .42)), (.15, (.95, .82, .76)), (.55, (1.5, 1.32, 1.15))]
WOBBLE = [1.5, .25]                                     # hand-drawn border between two tones: noise factor, offset


# ------------------------------------------------------------------ materials
class N:
    def __init__(self, m):
        m.use_nodes = True
        self.n, self.l = m.node_tree.nodes, m.node_tree.links
        self.n.clear()

    def put(self, s, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, s)
        else:
            s.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v

    def ramp(self, fac, stops):
        r = self.n.new("ShaderNodeValToRGB")
        e = r.color_ramp
        e.interpolation = "CONSTANT"
        while len(e.elements) < len(stops):
            e.elements.new(.5)
        for k, (q, c) in zip(e.elements, stops):
            k.position, k.color = q, (*c, 1)
        self.l.new(fac, r.inputs[0])
        return r.outputs[0]

    def mix(self, blend, x, y, f=1.0):
        k = self.n.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", blend
        for s, v in (("Factor", f), ("A", x), ("B", y)):
            self.put(k.inputs[s], v)
        return k.outputs["Result"]

    def noise(self, scale, detail=3, obj=False):
        k, c = self.n.new("ShaderNodeTexNoise"), self.n.new("ShaderNodeTexCoord")
        k.inputs["Scale"].default_value, k.inputs["Detail"].default_value = scale, detail
        self.l.new(c.outputs["Object"], k.inputs["Vector"])
        return k.outputs[0]

    def light(self, normal=None):
        """light received, in 4 flat steps, keeping part of its colour"""
        d, s = self.n.new("ShaderNodeBsdfDiffuse"), self.n.new("ShaderNodeShaderToRGB")
        d.inputs["Color"].default_value = (1, 1, 1, 1)
        if normal:
            self.l.new(normal, d.inputs["Normal"])
        self.l.new(d.outputs[0], s.inputs[0])
        hsv, back = self.n.new("ShaderNodeSeparateColor"), self.n.new("ShaderNodeCombineColor")
        hsv.mode = back.mode = "HSV"
        self.l.new(s.outputs[0], hsv.inputs[0])
        m = self.n.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = .75
        self.l.new(hsv.outputs[1], m.inputs[0])
        self.l.new(hsv.outputs[0], back.inputs[0])
        self.l.new(m.outputs[0], back.inputs[1])
        back.inputs[2].default_value = 1
        wob = self.n.new("ShaderNodeMath")              # hand-drawn border between two tones
        wob.operation = "MULTIPLY_ADD"
        self.l.new(self.noise(2.6, 4), wob.inputs[0])
        wob.inputs[1].default_value, wob.inputs[2].default_value = WOBBLE
        lum = self.n.new("ShaderNodeMath")
        lum.operation = "MULTIPLY"
        self.l.new(hsv.outputs[2], lum.inputs[0])
        self.l.new(wob.outputs[0], lum.inputs[1])
        tone = self.ramp(lum.outputs[0], TONES)
        return self.mix("MULTIPLY", tone, back.outputs[0])

    def out(self, colour, ink=True):
        e, o = self.n.new("ShaderNodeEmission"), self.n.new("ShaderNodeOutputMaterial")
        self.put(e.inputs[0], colour)
        self.l.new(e.outputs[0], o.inputs["Surface"])
        for name, sock, src in (("ink_normal", "Color", self.n.new("ShaderNodeNewGeometry").outputs["Normal"]),
                                ("ink_depth", "Value", self.n.new("ShaderNodeCameraData").outputs["View Z Depth"]),
                                ("ink_off", "Value", 0.0 if ink else 1.0)):
            q = self.n.new("ShaderNodeOutputAOV")
            q.aov_name = name
            self.put(q.inputs[sock], src)


def paint(name, colour, rust=0.0, vary=.0):
    m = D.materials.new(name)
    t = N(m)
    c = (*colour, 1)
    if vary:                                            # each plate a little different
        i = t.n.new("ShaderNodeAttribute")
        i.attribute_name = "tone"
        c = t.mix("MIX", tuple(v * (1 - vary) for v in colour), tuple(v * (1 + vary) for v in colour), i.outputs["Fac"])
    if rust:
        k = t.ramp(t.noise(1.7, 6), [(0, (0, 0, 0)), (1 - rust, (1, 1, 1))])
        c = t.mix("MIX", c, (.30, .085, .03, 1), k)
        k = t.ramp(t.noise(2.3, 7), [(0, (0, 0, 0)), (1 - rust * .8, (1, 1, 1))])
        c = t.mix("MIX", c, (.12, .055, .05, 1), k)
    t.out(t.mix("MULTIPLY", c, t.light()))
    return m


def glow(name, colour, power=1.0, image=None):
    m = D.materials.new(name)
    t = N(m)
    c = tuple(v * power for v in colour)
    if image:
        i = t.n.new("ShaderNodeTexImage")
        i.image = D.images.load(os.path.abspath(image))
        c = t.mix("MULTIPLY", i.outputs[0], (power, power, power, 1))
    t.out(c, False)
    return m


# ------------------------------------------------------------------ geometry
class Mesh:
    """collects simple solids in one object, one slot per material"""

    def __init__(self, name, at=Matrix()):
        self.b, self.name, self.at, self.mats = bmesh.new(), name, at, []
        self.tone = self.b.faces.layers.float.new("tone")
        self.uv = self.b.loops.layers.uv.new("UVMap")

    def slot(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def add(self, verts, faces, m, mat=Matrix(), bevel=0.0):
        vs = [self.b.verts.new(mat @ V(v)) for v in verts]
        fs = [self.b.faces.new([vs[i] for i in f]) for f in faces]
        if bevel:
            r = bmesh.ops.bevel(self.b, geom=list({e for f in fs for e in f.edges}), offset=bevel, segments=1, affect="EDGES", profile=.5)
            fs = list({f for v in vs if v.is_valid for f in v.link_faces} | set(r["faces"]) | {f for f in fs if f.is_valid})
        t, s = rnd.random(), self.slot(m)
        for f in fs:
            f.material_index, f[self.tone] = s, t
        return fs

    def box(self, c, size, m, mat=Matrix(), bevel=.012):
        x, y, z = (q / 2 for q in size)
        v = [(c[0] + i * x, c[1] + j * y, c[2] + k * z) for k in (-1, 1) for j in (-1, 1) for i in (-1, 1)]
        return self.add(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], m, mat, bevel)

    def extrude(self, prof, x0, x1, m, mat=Matrix(), bevel=.012):
        """profile (y, z) counter-clockwise seen from +X, extruded along X"""
        n = len(prof)
        v = [(x, y, z) for x in (x0, x1) for y, z in prof]
        f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return self.add(v, f, m, mat, bevel)

    def cyl(self, p0, p1, r, m, mat=Matrix(), n=16, r1=None, bevel=0.0):
        p0, p1 = V(p0), V(p1)
        q = (p1 - p0).to_track_quat("Z", "Y").to_matrix()
        r1 = r if r1 is None else r1
        v = [p0 + q @ V((r * math.cos(t * 2 * pi / n), r * math.sin(t * 2 * pi / n), 0)) for t in range(n)] + \
            [p1 + q @ V((r1 * math.cos(t * 2 * pi / n), r1 * math.sin(t * 2 * pi / n), 0)) for t in range(n)]
        f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return self.add(v, f, m, mat, bevel)

    def quad(self, pts, m, mat=Matrix()):
        """picture: points from bottom left, counter-clockwise"""
        f = self.add(pts, [(0, 1, 2, 3)], m, mat)[0]
        for l, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l[self.uv].uv = uv
        return f

    def done(self, coll, smooth=False):
        me = D.meshes.new(self.name)
        self.b.to_mesh(me)
        for m in self.mats:
            me.materials.append(m)
        o = D.objects.new(self.name, me)
        o.matrix_world = self.at
        coll.objects.link(o)
        return o


def aim(arm, name, d, roll=None):
    """turn a bone so that it points to d (world direction)"""
    b = arm.pose.bones["mixamorig:" + name]
    d = (arm.matrix_world.to_3x3().inverted() @ V(d)).normalized()
    m = b.matrix.copy()
    q = (m.to_3x3() @ V((0, 1, 0))).rotation_difference(d)
    r = (q.to_matrix() @ m.to_3x3()).to_4x4()
    r.translation = m.translation
    b.matrix = r
    bpy.context.view_layer.update()


def outlines(sc):
    """compositor: ink lines from depth and normals + light bloom, and the render settings"""
    vl = sc.view_layers[0]
    for name, kind in (("ink_normal", "COLOR"), ("ink_depth", "VALUE"), ("ink_off", "VALUE")):
        v = vl.aovs.add()
        v.name, v.type = name, kind
    t = D.node_groups.new("ink", "CompositorNodeTree")
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n, lk = t.nodes, t.links
    rl = n.new("CompositorNodeRLayers")
    rl.scene = sc


    def node(kind, src, **inputs):
        k = n.new(kind)
        for s, v in inputs.items():
            k.inputs[s].default_value = v
        lk.new(src, k.inputs[0])
        return k.outputs[0]


    def m_(op, x, y=0.0, clamp=False):
        k = n.new("ShaderNodeMath")
        k.operation, k.use_clamp = op, clamp
        for s, v in zip(k.inputs, (x, y)):
            if isinstance(v, bpy.types.NodeSocket):
                lk.new(v, s)
            else:
                s.default_value = v
        return k.outputs[0]


    edge = lambda sock, kind: node("CompositorNodeRGBToBW", node("CompositorNodeFilter", sock, Type=kind))
    near = m_("DIVIDE", 1.0, m_("MAXIMUM", rl.outputs["ink_depth"], .1))
    sil = m_("MULTIPLY", m_("SUBTRACT", edge(near, "Laplace"), .004), 200, True)
    crease = m_("MULTIPLY", m_("SUBTRACT", edge(rl.outputs["ink_normal"], "Sobel"), .9), 1.5, True)
    off = m_("GREATER_THAN", rl.outputs["ink_off"], .02)
    line = m_("MULTIPLY", m_("MAXIMUM", sil, m_("MULTIPLY", crease, .7)), m_("SUBTRACT", 1.0, off), True)
    line = node("CompositorNodeBlur", node("CompositorNodeAntiAliasing", line), Size=(1, 1))
    mx = n.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    lk.new(line, mx.inputs["Factor"])
    lk.new(rl.outputs["Image"], mx.inputs["A"])
    mx.inputs["B"].default_value = (.008, .004, .008, 1)
    gl = n.new("CompositorNodeGlare")
    for s, v in (("Type", "Bloom"), ("Threshold", .95), ("Strength", .22), ("Size", .5)):
        gl.inputs[s].default_value = v
    lk.new(mx.outputs["Result"], gl.inputs["Image"])
    lk.new(gl.outputs["Image"], n.new("NodeGroupOutput").inputs[0])
    sc.compositing_node_group = t
    r = sc.render
    r.engine, r.fps, r.resolution_x, r.resolution_y = "BLENDER_EEVEE", 24, 1920, 1080
    sc.eevee.taa_render_samples, sc.eevee.use_raytracing = 16, False
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"

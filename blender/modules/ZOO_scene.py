# -*- coding: utf-8 -*-
"""ZOO_scene.py —— 小动物园第五版的布景：地面、花境、树、各栏的家、门头和牌子、鱼鸭池。只被 ZOO.py 引用。"""
import math
import os
import random

import bpy
from mathutils.bvhtree import BVHTree
import bmesh
import numpy as np
from mathutils import Vector, Matrix, noise

import kit
import mat
import ZOO_animals as za

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "blender", "out", "ZOO_tex")
RNG = random.Random(505)
G = 0.02
POND = (-52.0, 76.2, 3.7, 2.45)          # 中心 x y，半长轴


# ------------------------------------------------------------------ 基础
def obj(name, me, loc=(0, 0, 0), yaw=0.0, s=1.0, **tags):
    o = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(yaw))
    o.scale = (s, s, s) if not isinstance(s, (tuple, list)) else s
    if tags:
        kit.tag(o, **tags)
    return o


def leafm():
    return za.vcol_material("ZOO_花叶", 0.7, spec=0.25)


class MB:
    """带顶点色的小网格拼装。"""

    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def face(self, pts, col):
        n = len(self.v)
        self.v += [tuple(p) for p in pts]
        cc = za.lin(col) if isinstance(col, str) else col
        self.c += [cc] * len(pts)
        self.f.append(list(range(n, n + len(pts))))

    def quad_leaf(self, c, d, side, col, bend=0.0):
        c, d, side = Vector(c), Vector(d), Vector(side)
        m = c + d * 0.5 + Vector((0, 0, bend))
        self.face([c, m + side * 0.5, c + d, m - side * 0.5], col)

    def stem(self, a, b, w, col):
        a, b = Vector(a), Vector(b)
        self.face([a + Vector((w, 0, 0)), a - Vector((w, 0, 0)), b - Vector((w * 0.6, 0, 0)), b + Vector((w * 0.6, 0, 0))], col)

    def mesh(self, name, m=None, smooth=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        za.set_col(me, np.array(self.c))
        me.materials.append(m or leafm())
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        return me


GREENS = ("#3F6B2A", "#4E7F31", "#5E8F38", "#35602A", "#6C9A3C")


def petals(mb, c, n, r, w, col, lift=0.3, phase=0.0):
    c = Vector(c)
    for i in range(n):
        a = phase + i * 6.2832 / n
        d = Vector((math.cos(a), math.sin(a), lift)) * r
        side = Vector((-math.sin(a), math.cos(a), 0)) * w
        mb.quad_leaf(c, d, side, col)


def flower_clump(kind, variant=0):
    name = "ZOO_花_%s_%d" % (kind, variant)
    me = bpy.data.meshes.get(name)
    if me:
        return me
    rng = random.Random(hash((kind, variant)) & 0xFFFF)
    mb = MB()
    for _ in range(6):                                    # 底叶
        a = rng.uniform(0, 6.28)
        d = Vector((math.cos(a), math.sin(a), rng.uniform(0.25, 0.8))) * rng.uniform(0.10, 0.17)
        mb.quad_leaf((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.0), d,
                     Vector((-math.sin(a), math.cos(a), 0)) * 0.055, rng.choice(GREENS))
    n = {"lavender": 9, "forget": 9}.get(kind, 6)
    for _ in range(n):
        x, y = rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)
        if kind == "daisy":
            h = rng.uniform(0.20, 0.32)
            top = (x * 1.2, y * 1.2, h)
            mb.stem((x, y, 0), top, 0.005, "#4E7F31")
            petals(mb, top, 8, 0.042, 0.020, "#F7F3E8", 0.18, rng.random())
            petals(mb, (top[0], top[1], h + 0.008), 5, 0.015, 0.014, "#F2B82E", 0.1)
        elif kind == "tulip":
            h = rng.uniform(0.24, 0.36)
            top = (x * 1.2, y * 1.2, h)
            mb.stem((x, y, 0), top, 0.006, "#4E7F31")
            col = ("#D8323C", "#EE6FA0", "#F4C430")[variant % 3]
            petals(mb, top, 5, 0.045, 0.034, col, 1.7, rng.random())
        elif kind == "lavender":
            h = rng.uniform(0.30, 0.48)
            top = Vector((x * 1.5, y * 1.5, h))
            mb.stem((x, y, 0), top, 0.004, "#6C8A5A")
            for k in range(4):
                petals(mb, top - Vector((0, 0, k * 0.028)), 3, 0.022, 0.016, "#8264C4" if k % 2 else "#9B7FD6", 0.7,
                       k * 1.1)
        elif kind == "marigold":
            h = rng.uniform(0.12, 0.22)
            top = (x, y, h)
            mb.stem((x, y, 0), top, 0.005, "#4E7F31")
            petals(mb, top, 8, 0.036, 0.024, "#F28C1E", 0.25, rng.random())
            petals(mb, (x, y, h + 0.012), 6, 0.024, 0.018, "#F9B233", 0.6)
        else:                                             # 勿忘我
            h = rng.uniform(0.08, 0.16)
            top = (x * 1.4, y * 1.4, h)
            mb.stem((x, y, 0), top, 0.004, "#4E7F31")
            petals(mb, top, 5, 0.022, 0.017, "#5C9BE8" if variant % 2 == 0 else "#F08CC0", 0.15, rng.random())
    return mb.mesh(name)


def shrub_clump(variant=0, flowers=None):
    name = "ZOO_矮篱_%d_%s" % (variant, "f" if flowers else "n")
    me = bpy.data.meshes.get(name)
    if me:
        return me
    rng = random.Random(70 + variant)
    mb = MB()
    for i in range(110):
        while True:
            x, y, z = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0, 1)
            if x * x + y * y + z * z <= 1:
                break
        p = Vector((x * 0.34, y * 0.30, z * 0.42 + 0.02))
        a, b = rng.uniform(0, 6.28), rng.uniform(-0.5, 0.9)
        d = Vector((math.cos(a), math.sin(a), b)).normalized() * 0.11
        mb.quad_leaf(p, d, d.cross(Vector((0, 0, 1))).normalized() * 0.065, rng.choice(GREENS))
    if flowers:
        for i in range(16):
            a = rng.uniform(0, 6.28)
            r = rng.uniform(0.05, 0.3)
            z = 0.44 * math.sqrt(max(0.05, 1 - (r / 0.34) ** 2))
            petals(mb, (r * math.cos(a), r * math.sin(a), z), 5, 0.034, 0.03, flowers, 0.35, rng.random())
    return mb.mesh(name)


def grass_tuft(variant=0):
    name = "ZOO_软草_%d" % variant
    me = bpy.data.meshes.get(name)
    if me:
        return me
    rng = random.Random(30 + variant)
    mb = MB()
    cols = ("#6F8F3A", "#87A046", "#A7A457", "#5F8434", "#BBA96A")
    for i in range(26):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(0, 0.11)
        base = Vector((r * math.cos(a), r * math.sin(a), 0))
        lean = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.04, 0.10)
        h = rng.uniform(0.05, 0.11)
        side = Vector((-math.sin(a), math.cos(a), 0)) * 0.007
        mid = base + lean * 0.4 + Vector((0, 0, h * 0.8))
        tip = base + lean + Vector((0, 0, h))
        col = rng.choice(cols)
        mb.face([base - side, base + side, mid + side * 0.7, mid - side * 0.7], col)
        mb.face([mid - side * 0.7, mid + side * 0.7, tip], col)
    return mb.mesh(name)


def fern_mesh(variant=0):
    name = "ZOO_蕨_%d" % variant
    me = bpy.data.meshes.get(name)
    if me:
        return me
    rng = random.Random(90 + variant)
    mb = MB()
    for i in range(9):
        a = i * 0.698 + rng.uniform(-0.2, 0.2)
        dx, dy = math.cos(a), math.sin(a)
        L = rng.uniform(0.40, 0.62)
        prev = Vector((0, 0, 0.03))
        for k in range(1, 8):
            t = k / 7.0
            p = Vector((dx * L * t, dy * L * t, 0.03 + L * (1.5 * t - 1.25 * t * t)))
            w = 0.13 * (1 - t) + 0.02
            side = Vector((-dy, dx, 0))
            col = "#4C7F2E" if k % 2 else "#66983A"
            for sg in (-1, 1):
                mb.face([prev, p, p + side * sg * w + Vector((dx, dy, 0)) * 0.04 - Vector((0, 0, w * 0.25))], col)
            prev = p
    return mb.mesh(name)


def litter_mesh(variant=0):
    name = "ZOO_落叶_%d" % variant
    me = bpy.data.meshes.get(name)
    if me:
        return me
    rng = random.Random(120 + variant)
    mb = MB()
    cols = ("#B7802F", "#8E5A2A", "#C9A23C", "#7A5A34", "#A4642A")
    for i in range(16):
        p = Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0.004 + rng.uniform(0, 0.012)))
        a = rng.uniform(0, 6.28)
        d = Vector((math.cos(a), math.sin(a), rng.uniform(-0.05, 0.1))) * rng.uniform(0.05, 0.09)
        mb.quad_leaf(p, d, Vector((-math.sin(a), math.cos(a), 0)) * 0.04, rng.choice(cols))
    return mb.mesh(name)


def rock_mesh(variant=0):
    name = "ZOO_石_%d" % variant
    me = bpy.data.meshes.get(name)
    if me:
        return me
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.5)
    off = Vector((variant * 7.3, variant * 3.1, 0))
    for v in bm.verts:
        n = noise.noise(v.co * 2.2 + off) * 0.22 + noise.noise(v.co * 5.5 + off) * 0.025
        v.co *= 1.0 + n
        v.co.z *= 0.62
        v.co.z = max(v.co.z, -0.08)
    for f in bm.faces:                                     # 做顺：不然减面后像揉皱的纸
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat.get("岩石"))
    za.box_uv(me, 1.0)
    return me


def scatter(rect_, n, meshes, zmin=G, s=(0.8, 1.2), name="ZOO_散", keep=None, seed=1):
    rng = random.Random(seed)
    x0, y0, x1, y1 = rect_
    for i in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if keep and not keep(x, y):
            continue
        obj(name, rng.choice(meshes), (x, y, zmin), rng.uniform(0, 360), rng.uniform(*s))


# ------------------------------------------------------------------ 地面
def vcol_tint(base_name, new_name):
    m = bpy.data.materials.get(new_name)
    if m:
        return m
    m = mat.get(base_name).copy()
    m.name = new_name
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "col"
    lk = b.inputs["Base Color"].links
    if lk:
        src = lk[0].from_socket
        nt.links.remove(lk[0])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(src, mx.inputs[6])
        nt.links.new(ca.outputs["Color"], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    return m


def lawn_color(x, y):
    """深浅和枯黄（乘在草地贴图上的系数，线性）。"""
    a = noise.noise(Vector((x * 0.11, y * 0.11, 0.3)))
    b = noise.noise(Vector((x * 0.35, y * 0.35, 7.1)))
    c = np.array((0.52, 0.88, 0.34))
    yellow = np.array((0.82, 0.92, 0.40))
    t = max(0.0, min(1.0, (a * 1.6 + b * 0.6)))
    c = c * (1 - t) + yellow * t
    return c * (1.0 + 0.30 * b - 0.10 * a)


def grid_ground(name, x0, y0, x1, y1, step, z, m, colfn, zfn=None, low=None):
    nx, ny = int(math.ceil((x1 - x0) / step)), int(math.ceil((y1 - y0) / step))
    V, F, C = [], [], []
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    if low:                                     # low=(x0, y0, x1, y1, z)：这一框里的格子整块压到 z
        xs, ys = sorted(set(xs) | {low[0], low[2]}), sorted(set(ys) | {low[1], low[3]})
    nx, ny = len(xs) - 1, len(ys) - 1
    for y in ys:
        for x in xs:
            V.append((x, y, z + (zfn(x, y) if zfn else 0.0)))
            C.append(colfn(x, y))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            f = (a, a + 1, a + nx + 2, a + nx + 1)
            if low and low[0] <= (xs[i] + xs[i + 1]) / 2 <= low[2] and low[1] <= (ys[j] + ys[j + 1]) / 2 <= low[3]:
                n = len(V)
                V += [(V[k][0], V[k][1], low[4]) for k in f]
                C += [C[k] for k in f]
                f = (n, n + 1, n + 2, n + 3)
            F.append(f)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    za.set_col(me, np.array(C))
    me.materials.append(m)
    za.box_uv(me, 1.0)
    for p in me.polygons:
        p.use_smooth = True
    return obj(name, me)


PATCHES = []


def patch(name, cx, cy, rx, ry, base="草土混合", z=G + 0.003, seed=1, tint=(0.95, 0.85, 0.7), edge=True):
    """毛边泥地：边缘锯齿不齐、贴平地面，交界上压草、小石子、落叶。"""
    rng = random.Random(seed)
    z = min(z, G + 0.005)
    n = 72

    def rad(i):
        a = i * 6.2832 / n
        return (1.0 + 0.17 * noise.noise(Vector((math.cos(a) * 2.1 + seed, math.sin(a) * 2.1, 0.5)))
                + 0.13 * noise.noise(Vector((math.cos(a) * 7.0, math.sin(a) * 7.0, seed * 1.7)))
                + rng.uniform(-0.07, 0.07))

    R = [rad(i) for i in range(n)]
    V = [(cx, cy, z)]
    C = [tint]
    soft = tuple(tint[k] * 0.35 + (0.72, 0.92, 0.55)[k] * 0.65 for k in range(3))
    for ring, col, dz in ((0.68, tint, 0.0), (1.0, soft, -0.0015)):
        for i in range(n):
            a = i * 6.2832 / n
            r = R[i] * (ring if ring == 1.0 else ring * rng.uniform(0.85, 1.15))
            V.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a), z + dz))
            C.append(col)
    F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    F += [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    za.set_col(me, np.array(C))
    me.materials.append(vcol_tint(base, "ZOO_地_" + base))
    za.box_uv(me, 1.0)
    o = obj(name, me, x_ground=True)
    o["float_ok"] = True
    PATCHES.append((o.name, cx, cy, rx, ry))
    if edge:
        tufts = [grass_tuft(i) for i in range(3)]
        litters = [litter_mesh(i) for i in range(3)]
        per = math.pi * (rx + ry)
        for i in range(int(per / 0.48)):
            a = rng.uniform(0, 6.2832)
            r = R[int(a / 6.2832 * n) % n] * rng.uniform(0.86, 1.12)
            x, y = cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)
            t = rng.random()
            if t < 0.5:
                obj("ZOO_界草", rng.choice(tufts), (x, y, G - 0.012), rng.uniform(0, 360), rng.uniform(0.45, 0.9))["float_ok"] = True
            elif t < 0.75:
                obj("ZOO_界石", rock_mesh(rng.randint(0, 2)), (x, y, G), rng.uniform(0, 360), rng.uniform(0.04, 0.11))["float_ok"] = True
            else:
                obj("ZOO_界叶", rng.choice(litters), (x, y, G - 0.004), rng.uniform(0, 360), rng.uniform(0.3, 0.5))["float_ok"] = True
    return o


def ground_extras():
    spots = [(-72.0, 108.0, 1.6, 6.5), (-78.5, 113.0, 2.4, 2.0), (-74.0, 113.6, 2.2, 1.6), (-79.0, 119.6, 1.8, 1.6),
             (-90.0 - 3.6, 65.0, 1.4, 6.5), (-98.0, 78.5, 1.8, 1.6), (-108.0, 61.2, 1.8, 2.4), (-92.9, 60.0, 0.9, 1.5),
             (-59.5, 120.6, 3.6, 1.8), (-61.0, 126.0, 3.0, 2.0), (-77.5, 76.2, 3.8, 1.4), (-71.0, 76.0, 3.0, 1.4),
             (-90.0, 98.8, 1.4, 1.2), (-69.0, 79.0, 1.4, 0.9)]
    for i, (cx, cy, rx, ry) in enumerate(spots):
        patch("ZOO_泥地_%d" % i, cx, cy, rx, ry, "草土混合", G + 0.017 + i * 0.0001, i + 3)
    # 野花成片、石头、草丛
    tufts = [grass_tuft(i) for i in range(3)]
    wild = [flower_clump("daisy", 0), flower_clump("forget", 0), flower_clump("forget", 1), flower_clump("marigold", 0)]
    rocks = [rock_mesh(i) for i in range(3)]
    rng = random.Random(11)
    areas = [(-124, 100, -71, 134), (-124, 43, -93, 93), (-87.5, 84.5, -64, 97), (-61, 45, -43.5, 72),
             (-46, 86, -43.5, 99)]
    for x0, y0, x1, y1 in areas:
        area = (x1 - x0) * (y1 - y0)
        for k in range(int(area / 90) + 2):
            cx, cy = rng.uniform(x0 + 1, x1 - 1), rng.uniform(y0 + 1, y1 - 1)
            sp = rng.choice(wild)
            for _ in range(rng.randint(3, 7)):
                obj("ZOO_野花", sp, (cx + rng.gauss(0, 0.5), cy + rng.gauss(0, 0.5), G), rng.uniform(0, 360),
                    rng.uniform(0.6, 0.95))
        for k in range(int(area / 42)):
            obj("ZOO_软草", rng.choice(tufts), (rng.uniform(x0, x1), rng.uniform(y0, y1), G), rng.uniform(0, 360),
                rng.uniform(0.8, 1.6))
        for k in range(int(area / 260) + 1):
            obj("ZOO_碎石头", rng.choice(rocks), (rng.uniform(x0, x1), rng.uniform(y0, y1), G + 0.01),
                rng.uniform(0, 360), rng.uniform(0.15, 0.45))
    # 栏根一溜草
    lines = [((-124.6, 98.35), (-92, 98.35)), ((-87.5, 98.35), (-71.5, 98.35)), ((-92.25, 43), (-92.25, 58)),
             ((-92.25, 72), (-92.25, 93)), ((-45.9, 119), (-45.9, 135))]
    for a, b in lines:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        for i in range(int(L / 0.7)):
            t = (i + rng.random()) / (L / 0.7)
            obj("ZOO_软草", rng.choice(tufts), (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, G), rng.uniform(0, 360),
                rng.uniform(0.8, 1.5))


# ------------------------------------------------------------------ 花境、矮篱
def border(x0, y0, x1, y1, seed=1, hedge=False, dens=1.0):
    rng = random.Random(seed)
    horiz = (x1 - x0) >= (y1 - y0)
    L = (x1 - x0) if horiz else (y1 - y0)
    W = (y1 - y0) if horiz else (x1 - x0)
    patch_ = patch("ZOO_花境土_%d" % seed, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 * 1.02, (y1 - y0) / 2 * 1.05,
                   "泥土", G2_ + 0.004, seed, (0.8, 0.7, 0.6))
    kinds = [("daisy", 0), ("tulip", 0), ("tulip", 1), ("tulip", 2), ("lavender", 0), ("marigold", 0), ("forget", 0),
             ("forget", 1)]
    s = 0.15
    seg = rng.choice(kinds)
    nxt = 0.0
    while s < L - 0.1:
        if s > nxt:
            seg = rng.choice(kinds)
            nxt = s + rng.uniform(0.6, 1.4)
        for off, sc in ((0.3, 0.9), (0.68, 1.05)):
            w = W * off + rng.uniform(-0.08, 0.08)
            p = (x0 + s + rng.uniform(-0.08, 0.08), y0 + w) if horiz else (x0 + w, y0 + s + rng.uniform(-0.08, 0.08))
            obj("ZOO_花境", flower_clump(*seg), (p[0], p[1], G2_), rng.uniform(0, 360), sc * rng.uniform(0.85, 1.15))
        s += 0.27 / dens
    return patch_


G2_ = 0.036


def hedge(a, b, seed=1, flowers=None, s=1.0):
    rng = random.Random(seed)
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = int(L / 0.46) + 1
    for i in range(n):
        t = i / max(1, n - 1)
        m = shrub_clump(rng.randint(0, 2), flowers if rng.random() < 0.4 else None)
        obj("ZOO_矮篱", m, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, G), rng.uniform(0, 360),
            s * rng.uniform(0.85, 1.15))


def borders():
    border(-87.6, 83.75, -64.0, 84.55, 2)                  # 主路北
    border(-87.6, 78.45, -76.2, 79.9, 3)                   # 猫院前
    border(-73.8, 78.45, -70.0, 79.9, 4)                   # 狗院前
    border(-66.4, 78.45, -56.8, 79.9, 5)
    border(-63.9, 83.75, -59.6, 84.35, 6, dens=1.1)        # 谷仓大门两侧；门前和门扇扫过的地方（x -59.45~-54.55）不种
    border(-54.4, 83.75, -50.6, 84.35, 11, dens=1.1)
    border(-65.6, 116.2, -63.3, 117.5, 7)                  # 兔村口两侧
    for k, (x, y) in enumerate(((-63.55, 115.45), (-63.0, 115.45), (-62.45, 115.45), (-56.06, 115.45), (-55.6, 115.45), (-55.15, 115.45))):    # 种在兔村口两只花箱里
        obj("ZOO_花境", flower_clump("marigold", k % 3), (x, y, 0.31), k * 70, 0.75)["float_ok"] = True
    border(-49.8, 116.2, -46.8, 117.5, 8)
    border(-57.2, 72.6, -47.0, 73.4, 9)                    # 池南
    border(-47.6, 73.6, -46.6, 79.6, 10)                   # 池东
    hedge((-58.2, 72.0), (-46.0, 72.0), 3, "#F2A7C8")
    hedge((-57.6, 73.0), (-57.6, 79.4), 4, "#FFFFFF")
    hedge((-87.4, 85.2), (-78.0, 85.2), 5, "#E8506A", 1.1)
    hedge((-74.0, 85.2), (-65.0, 85.2), 6, "#F4C430", 1.1)
    hedge((-44.0 + 1.3, 86.0), (-42.7, 98.0), 7, "#B58CE0")
    hedge((-69.4, 116.9), (-66.2, 116.9), 8, "#FFFFFF", 0.9)


# ------------------------------------------------------------------ 树
TREES = []


def tree(kind, x, y, s, yaw=None, label="遮阴树"):
    aid = {"oak": "tree_oak_medium", "ash": "tree_ash_large", "sakura": "tree_sakura", "cyp": "tree_cypress"}[kind]
    o = kit.place(aid, (x, y, G), RNG.uniform(0, 360) if yaw is None else yaw, s,
                  name="ZOO_树_%s_%d" % (kind, len(TREES)), label_zh=label)
    o["float_ok"] = True
    TREES.append(o)
    return o


def trees():
    # 梅花鹿的小树林
    for k, x, y, s in (("oak", -103, 57, 0.62), ("cyp", -108, 68, 0.75), ("sakura", -101.5, 74.5, 0.7), ("oak", -112, 80, 0.8),
                       ("ash", -104, 86, 0.38), ("oak", -118, 62, 0.85), ("oak", -99.5, 82.5, 0.55),
                       ("cyp", -96.5, 75.0, 0.6), ("ash", -101.2, 67.0, 0.42), ("cyp", -101.0, 59.0, 0.55), ("cyp", -103.5, 71.5, 0.7), ("cyp", -102, 63.5, 0.45), ("oak", -119, 74, 0.75), ("ash", -116, 90, 0.4), ("oak", -100, 51, 0.6)):
        tree(k, x, y, s, label="鹿苑小树林")
    for k, x, y, sc in (("ash", -98.4, 68.0, 0.55), ("oak", -99.0, 61.6, 0.58), ("oak", -101.3, 65.6, 0.7), ("ash", -97.0, 70.8, 0.4),
                        ("oak", -100.3, 58.4, 0.46)):
        tree(k, x, y, sc, label="鹿苑树荫")
    tree("oak", -77.2, 101.8, 0.55)
    tree("ash", -79.8, 112.8, 0.45)
    tree("oak", -64.6, 69.5, 0.4)
    # 羊驼树荫
    for k, x, y, s in (("oak", -79, 117.5, 0.75), ("oak", -86.5, 103.5, 0.65), ("ash", -93, 121, 0.42),
                       ("oak", -108, 110, 0.9), ("oak", -83, 128, 0.7), ("oak", -101, 131, 0.8)):
        tree(k, x, y, s)
    tree("sakura", -56.6, 71.0, 0.8, label="樱花树")
    tree("sakura", -45.0, 88.5, 0.55, label="樱花树")
    tree("oak", -66.5, 88.0, 0.55)
    tree("oak", -84.0, 92.0, 0.7)
    tree("oak", -56, 52, 0.8)
    tree("ash", -50, 62, 0.45)
    for y in (46.0, 56.0, 66.0):
        tree("cyp", -43.6, y, 0.45, label="柏树")


# ------------------------------------------------------------------ 羊驼的家
def hill(cx, cy, R, H, name):
    V, F, C = [], [], []
    nr, na = 14, 40
    for i in range(nr + 1):
        r = R * i / nr
        for j in range(na if i else 1):             # 山顶只放一个点（以前 40 个叠在一起，出黑点）
            a = j * 6.2832 / na
            x, y = cx + r * math.cos(a), cy + r * math.sin(a) * 0.8
            z = H * max(0, 1 - (i / nr) ** 2) ** 1.4 + (noise.noise(Vector((x * 0.6, y * 0.6, 0))) * 0.10 if i < nr else 0)
            V.append((x, y, G + max(0.0, z) + 0.002))
            C.append(lawn_color(x, y) * (1.0 + 0.10 * (z / H)))
    for i in range(nr):
        for j in range(na):
            if i == 0:
                F.append((0, 1 + j, 1 + (j + 1) % na))
                continue
            a, b = 1 + (i - 1) * na + j, 1 + (i - 1) * na + (j + 1) % na
            F.append((a, a + na, b + na, b))
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    za.set_col(me, np.array(C))
    me.materials.append(vcol_tint("草地_野", "ZOO_地_草地"))
    za.box_uv(me, 1.0)
    for p in me.polygons:
        p.use_smooth = True
    return obj(name, me, label_zh="小山坡")


def rockpile(cx, cy, seed=1, s=1.0):
    rng = random.Random(seed)
    for dx, dy, dz, k in ((0, 0, 0, 1.5), (0.8, 0.3, 0, 1.0), (-0.7, 0.45, 0, 0.9), (0.15, -0.65, 0, 0.7),
                          (0.2, 0.15, 0.55, 0.8), (-0.25, -0.1, 0.45, 0.6)):
        obj("ZOO_石头堆", rock_mesh(rng.randint(0, 2)), (cx + dx * s, cy + dy * s, G + dz * s), rng.uniform(0, 360), k * s)["float_ok"] = bool(dz)


def alpaca_home():
    hill(-82.5, 112.0, 5.0, 1.15, "ZOO_羊驼小山坡")
    rockpile(-79.4, 105.2, 2, 0.9)
    rockpile(-86.0, 118.5, 5, 1.1)
    for i, (cx, cy) in enumerate(((-74.0, 113.4), (-97.0, 115.0))):
        rng = random.Random(i)
        for k in range(70):
            a, r = rng.uniform(0, 6.28), abs(rng.gauss(0, 0.8))
            obj("ZOO_散干草", straw_mesh(), (cx + r * math.cos(a), cy + r * math.sin(a), G + 0.003), rng.uniform(0, 360), rng.uniform(0.7, 1.4))
    patch("ZOO_沙浴坑", -79.0, 101.2, 1.8, 1.4, "沙", G + 0.005, 41, (1.0, 0.92, 0.8), edge=False)
    for i in range(14):
        a = i * 6.2832 / 14
        obj("ZOO_沙坑石", rock_mesh(i % 3), (-79.0 + 1.9 * math.cos(a), 101.2 + 1.5 * math.sin(a), G), i * 40, 0.3)


def straw_mesh():
    me = bpy.data.meshes.get("ZOO_干草丝")
    if me:
        return me
    rng = random.Random(61)
    mb = MB()
    for i in range(14):
        p = Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, 0.02)))
        a = rng.uniform(0, 6.28)
        d = Vector((math.cos(a), math.sin(a), rng.uniform(-0.02, 0.08))) * rng.uniform(0.12, 0.24)
        mb.quad_leaf(p, d, Vector((-math.sin(a), math.cos(a), 0)) * 0.012, rng.choice(("#D9B866", "#C39A4C", "#E6CC82")))
    return mb.mesh("ZOO_干草丝")


# ------------------------------------------------------------------ 梅花鹿的家
def cyl_between(a, b, r, m, name, seg=12, r2=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    o = kit.cylinder(r, d.length, (0, 0, 0), mat=m, name=name, segments=seg, r_top=r2)
    bpy.context.view_layer.update()
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    o.data.transform(Matrix.Translation(o.location))
    o.data.transform(Matrix.Translation(a) @ q.to_matrix().to_4x4())
    o.location = (0, 0, 0)
    return o


def mushrooms(x, y, seed=1):
    rng = random.Random(seed)
    mb = MB()
    for i in range(7):
        cx, cy = rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25)
        h, r = rng.uniform(0.05, 0.11), rng.uniform(0.03, 0.06)
        mb.stem((cx, cy, 0), (cx, cy, h), r * 0.28, "#EDE3CF")
        top = Vector((cx, cy, h + r * 0.6))
        col = rng.choice(("#B8452E", "#C97B3A", "#D9B27A"))
        for k in range(8):
            a, b = k * 0.785, (k + 1) * 0.785
            mb.face([top, (cx + r * math.cos(a), cy + r * math.sin(a), h), (cx + r * math.cos(b), cy + r * math.sin(b), h)], col)
    obj("ZOO_蘑菇", mb.mesh("ZOO_蘑菇_%d" % seed), (x, y, G))


def deer_home():
    ferns = [fern_mesh(i) for i in range(3)]
    litters = [litter_mesh(i) for i in range(3)]
    rng = random.Random(77)
    for t in TREES:
        if not t.get("label_zh", "").startswith("鹿苑"):
            continue
        x, y = t.location.x, t.location.y
        for i in range(8):
            a, r = rng.uniform(0, 6.28), rng.uniform(0.5, 1.9)
            obj("ZOO_蕨丛", rng.choice(ferns), (x + r * math.cos(a), y + r * math.sin(a), G - 0.03), rng.uniform(0, 360),
                rng.uniform(0.7, 1.25))
        for i in range(22):
            a, r = rng.uniform(0, 6.28), abs(rng.gauss(0, 1.8))
            obj("ZOO_落叶", rng.choice(litters), (x + r * math.cos(a), y + r * math.sin(a), G - 0.004), rng.uniform(0, 360), 1.0)
    for x, y in ((-96.8, 69.8), (-97.6, 59.0), (-99.6, 66.8), (-95.4, 71.6), (-100.4, 61.2), (-101, 70)):
        for i in range(4):
            obj("ZOO_蕨丛", rng.choice(ferns), (x + rng.gauss(0, 0.5), y + rng.gauss(0, 0.5), G - 0.03), rng.uniform(0, 360),
                rng.uniform(0.8, 1.3))
    for i in range(130):
        obj("ZOO_落叶", rng.choice(litters), (rng.uniform(-104, -92.6), rng.uniform(55, 76), G - 0.004), rng.uniform(0, 360),
            rng.uniform(0.7, 1.1))
    bark = mat.get("树皮")
    for a, b, r in (((-102.6, 64.0, 0.2), (-100.4, 68.6, 0.24), 0.2), ((-97.6, 56.0, 0.16), (-95.0, 57.4, 0.14), 0.14)):
        o = cyl_between(a, b, r, bark, "ZOO_林下倒木", 14, r * 0.85)
        kit.tag(o, label_zh="倒木")
        mushrooms((a[0] + b[0]) / 2 + 0.45, (a[1] + b[1]) / 2 - 0.2, int(-a[0]))
    rockpile(-99.2, 56.6, 9, 0.8)


# ------------------------------------------------------------------ 兔村
def mound_tunnel(cx, cy, yaw, name):
    """草丘地道：半圆拱洞外面堆草皮，两头洞口。"""
    Lh, ri, ro = 0.75, 0.22, 0.52
    V, F, C = [], [], []
    ns, na = 10, 16
    for i in range(ns + 1):
        t = -1 + 2 * i / ns
        k = 1.0 - 0.25 * abs(t) ** 3
        for j in range(na + 1):
            a = math.pi * j / na
            x, z = math.cos(a) * ro * 1.35 * k, math.sin(a) * ro * k
            V.append((x, t * Lh, z + noise.noise(Vector((x * 4, t * 3, z * 4))) * 0.04))
            C.append(lawn_color(x + cx, t + cy) * 1.05)
    for i in range(ns):
        for j in range(na):
            a = i * (na + 1) + j
            F.append((a, a + 1, a + na + 2, a + na + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    za.set_col(me, np.array(C))
    me.materials.append(vcol_tint("草地_野", "ZOO_地_草地"))
    uv = me.uv_layers.new(name="UVMap")
    arc = math.pi * math.sqrt(((ro * 1.35) ** 2 + ro ** 2) / 2)
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            i, j = divmod(vi, na + 1)
            uv.data[li].uv = (j / na * arc, (-1 + 2 * i / ns) * Lh)
    obj(name, me, (cx, cy, G), yaw, label_zh="草丘地道")
    mb = MB()
    for s in (-1, 1):
        y = s * Lh
        k = 0.75
        for j in range(na):
            a, b = math.pi * j / na, math.pi * (j + 1) / na
            o0 = (math.cos(a) * ro * 1.35 * k, y, math.sin(a) * ro * k)
            o1 = (math.cos(b) * ro * 1.35 * k, y, math.sin(b) * ro * k)
            i0 = (math.cos(a) * ri, y, math.sin(a) * ri)
            i1 = (math.cos(b) * ri, y, math.sin(b) * ri)
            mb.face([o0, o1, i1, i0], "#6B4A2E")
            mb.face([(i0[0], y + s * 0.001, i0[2]), (i1[0], y + s * 0.001, i1[2]), (0, y + s * 0.001, 0.0)], "#1C140E")
            mb.face([(i0[0] * 1.08, y + s * 0.02, i0[2] * 1.08), (i1[0] * 1.08, y + s * 0.02, i1[2] * 1.08),
                     (i1[0] * 1.3, y + s * 0.02, i1[2] * 1.3), (i0[0] * 1.3, y + s * 0.02, i0[2] * 1.3)], "#A97B4C")
    obj(name + "_洞口", mb.mesh(name + "_洞口"), (cx, cy, G), yaw)
    tufts = [grass_tuft(i) for i in range(3)]
    ya = math.radians(yaw)
    rng = random.Random(int(abs(cx * 10)))
    for i in range(24):
        a, t = rng.uniform(0.25, 2.9), rng.uniform(-0.9, 0.9)
        x, yy, z = math.cos(a) * ro * 1.3, t * Lh, math.sin(a) * ro * 0.93
        obj("ZOO_软草", rng.choice(tufts), (cx + x * math.cos(ya) - yy * math.sin(ya), cy + x * math.sin(ya) + yy * math.cos(ya), G + z * 0.92),
            rng.uniform(0, 360), rng.uniform(0.5, 0.9)).__setitem__("float_ok", True)


def carrot_mesh():
    me = bpy.data.meshes.get("ZOO_胡萝卜")
    if me:
        return me
    rng = random.Random(8)
    mb = MB()
    for k in range(8):                                    # 露出土的橙头
        a, b = k * 0.785, (k + 1) * 0.785
        r = 0.028
        mb.face([(r * math.cos(a), r * math.sin(a), 0.045), (r * math.cos(b), r * math.sin(b), 0.045), (0, 0, -0.01)], "#EE7A1E")
        mb.face([(r * math.cos(a), r * math.sin(a), 0.045), (0, 0, 0.055), (r * math.cos(b), r * math.sin(b), 0.045)], "#F58A2A")
    for i in range(9):
        a = rng.uniform(0, 6.28)
        tip = Vector((math.cos(a) * rng.uniform(0.04, 0.1), math.sin(a) * rng.uniform(0.04, 0.1), rng.uniform(0.14, 0.24)))
        mb.stem((0, 0, 0.05), tip, 0.004, "#5E8F38")
        for t in (0.55, 0.8, 1.0):
            p = Vector((0, 0, 0.05)).lerp(tip, t)
            for sg in (-1, 1):
                side = Vector((-math.sin(a), math.cos(a), 0.2)) * sg * 0.04
                mb.face([p, p + side, p + Vector((0, 0, 0.035))], "#6FA63E")
    return mb.mesh("ZOO_胡萝卜")


def loose_carrot(x, y, z, yaw):
    mb = MB()
    for k in range(8):
        a, b = k * 0.785, (k + 1) * 0.785
        r = 0.022
        mb.face([(0, r * math.cos(a), r * math.sin(a)), (0, r * math.cos(b), r * math.sin(b)), (0.15, 0, 0)], "#EE7A1E")
        mb.face([(0, r * math.cos(b), r * math.sin(b)), (0, r * math.cos(a), r * math.sin(a)), (-0.008, 0, 0)], "#F58A2A")
    for i in (-1, 0, 1):
        mb.face([(0, 0, 0), (-0.09, i * 0.04, 0.02), (-0.07, i * 0.02 + 0.015, 0.035)], "#6FA63E")
    obj("ZOO_胡萝卜条", mb.mesh("ZOO_胡萝卜条_%d" % int(abs(x * 100))), (x, y, z), yaw)


def rabbit_home():
    cm = carrot_mesh()
    patch("ZOO_胡萝卜地", -59.9, 122.45, 2.0, 0.95, "泥土", G + 0.004, 51, (0.85, 0.72, 0.6))
    rng = random.Random(52)
    for j in range(4):
        for i in range(9):
            obj("ZOO_胡萝卜苗", cm, (-61.6 + i * 0.42 + rng.uniform(-0.05, 0.05), 121.8 + j * 0.42, G + 0.004), rng.uniform(0, 360),
                rng.uniform(0.85, 1.2))
    mound_tunnel(-56.2, 123.9, 62, "ZOO_草丘地道_1")
    mound_tunnel(-61.6, 124.4, -55, "ZOO_草丘地道_2")
    mound_tunnel(-52.4, 120.2, 15, "ZOO_草丘地道_3")
    for x, y in ((-60.0, 121.0), (-57.7, 120.3), (-61.8, 122.4)):
        for k in range(30):
            obj("ZOO_散干草", straw_mesh(), (x + rng.gauss(0, 0.45), y + rng.gauss(0, 0.35), G + 0.004), rng.uniform(0, 360), 0.8)
    for x, y, yaw in ((-59.55, 119.35, 20), (-59.0, 119.75, 130), (-57.2, 120.1, -40), (-60.3, 119.2, 200)):
        loose_carrot(x, y, G + 0.022, yaw)
    tufts = [grass_tuft(i) for i in range(3)]
    wild = [flower_clump("daisy", 0), flower_clump("forget", 1)]
    scatter((-66, 126, -48, 134), 90, tufts, G, (0.9, 1.6), "ZOO_软草", seed=5)
    scatter((-66, 123.2, -48, 134), 36, wild, G, (0.6, 0.9), "ZOO_野花", seed=6)
    scatter((-55, 119, -47, 123), 14, wild, G, (0.6, 0.9), "ZOO_野花", seed=7)


# ------------------------------------------------------------------ 猫、狗
def cat_home(M):
    """吊桥（两座爬架之间）和吊球。"""
    ps = []
    ax, bx, y, z = -78.8, -77.1, 74.6, 0.55
    for i in range(13):
        t = i / 12.0
        x = ax + (bx - ax) * t
        sag = -0.10 * math.sin(math.pi * t)
        ps.append(kit.box((0.14, 0.42, 0.028), (x, y, z + sag), 0, M["木"], "板", anchor="bottom"))
    for dy in (-0.22, 0.22):
        for i in range(12):
            t0, t1 = i / 12.0, (i + 1) / 12.0
            p0 = (ax + (bx - ax) * t0, y + dy, z + 0.26 - 0.12 * math.sin(math.pi * t0))
            p1 = (ax + (bx - ax) * t1, y + dy, z + 0.26 - 0.12 * math.sin(math.pi * t1))
            ps.append(cyl_between(p0, p1, 0.012, M["剑麻"], "绳", 6))
        for x in (ax, bx):
            ps.append(kit.box((0.08, 0.08, z + 0.34), (x, y + dy, 0.02), 0, M["柱"], "桩", anchor="bottom"))
    for o in ps:
        o["float_ok"] = True
    return ps


def dog_home():
    # 跑道：一圈沙地 + 彩色小旗
    cx, cy, rx, ry = -68.4, 64.0, 5.0, 10.0
    V, F = [], []
    n = 56
    for i in range(n):
        a = i * 6.2832 / n
        for k in (1.0, 0.72):
            V.append((cx + rx * k * math.cos(a), cy + ry * (1 - (1 - k) * 0.5) * math.sin(a), 0.052))
    for i in range(n):
        a, b = i * 2, ((i + 1) % n) * 2
        F.append((a, b, b + 1, a + 1))
    me = bpy.data.meshes.new("ZOO_狗跑道")
    me.from_pydata(V, [], F)
    me.update()
    za.set_col(me, np.tile(np.array((1.0, 0.88, 0.7)), (len(V), 1)))
    me.materials.append(vcol_tint("沙", "ZOO_地_沙"))
    za.box_uv(me, 1.0)
    obj("ZOO_狗跑道", me, label_zh="小狗跑道")["float_ok"] = True
    mb = MB()
    cols = ("#D8323C", "#F4C430", "#2E7FD8", "#3FA34D")
    for i in range(16):
        a = i * 6.2832 / 16
        x, y = cx + rx * 1.08 * math.cos(a), cy + ry * 1.04 * math.sin(a)
        mb.stem((x, y, 0.03), (x, y, 0.6), 0.012, "#EDE8DE")
        mb.face([(x, y, 0.6), (x + 0.22, y, 0.53), (x, y, 0.46)], cols[i % 4])
    obj("ZOO_跑道小旗", mb.mesh("ZOO_跑道小旗"))


# ------------------------------------------------------------------ 鱼鸭池
def disc(name, cx, cy, rx, ry, z, m, n=48):
    V = [(cx, cy, z)] + [(cx + rx * math.cos(i * 6.2832 / n), cy + ry * math.sin(i * 6.2832 / n), z) for i in range(n)]
    F = [(0, i, i % n + 1) for i in range(1, n + 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    me.materials.append(m)
    za.box_uv(me, 1.0)
    return obj(name, me)


def pond_water_mat():
    m = bpy.data.materials.get("ZOO_浅池水")
    if m:
        return m
    m = bpy.data.materials.new("ZOO_浅池水")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.04, 0.16, 0.17, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["Alpha"].default_value = 0.30
    b.inputs["IOR"].default_value = 1.33
    m.surface_render_method = "BLENDED"
    return m


def pond(M):
    cx, cy, rx, ry = POND
    bottom = disc("ZOO_鱼鸭池_底", cx, cy, rx, ry, 0.038, mat.paint("#2E4A48", 0.6, name="ZOO_池底"))
    bottom["float_ok"] = True
    # 水下安全格栅：水面下 0.04（格栅上积水 ≤0.05）
    g = disc("ZOO_鱼鸭池_水下格栅", cx, cy, rx - 0.02, ry - 0.02, 0.150, M["水下网"])
    g["float_ok"] = True
    g.visible_shadow = False
    kit.tag(g, label_zh="水下安全格栅（水深 0.04，踩不下去）", x_depth_m=0.04)
    w = disc("ZOO_鱼鸭池_水面", cx, cy, rx - 0.01, ry - 0.01, 0.190, pond_water_mat())
    w.visible_shadow = False
    w["float_ok"] = True
    kit.tag(w, role="water", web_role="water", label_zh="鱼鸭池")
    n = 34
    rng = random.Random(21)
    for i in range(n):
        a = i * 6.2832 / n
        x, y = cx + (rx + 0.13) * math.cos(a), cy + (ry + 0.13) * math.sin(a)
        tang = math.degrees(math.atan2(ry * math.cos(a), -rx * math.sin(a)))
        L = math.hypot((rx + 0.13) * math.sin(a), (ry + 0.13) * math.cos(a)) * 6.2832 / n
        k = kit.beveled_box((L * 0.95, 0.30, 0.22 + rng.uniform(-0.015, 0.02)), (x, y, 0.02), tang, mat.get("石灰岩_米白"),
                            "ZOO_池沿石", anchor="bottom", width=0.035)
    mb = MB()
    for x, y, r in ((cx - 2.3, cy - 0.7, 0.24), (cx - 1.7, cy - 1.2, 0.17), (cx + 2.4, cy + 0.5, 0.2), (cx - 2.6, cy + 0.5, 0.15),
                    (cx + 1.6, cy - 1.3, 0.22), (cx + 0.4, cy + 1.5, 0.18)):
        for k in range(36):                                 # 36 段的圆叶，留一个小豁口
            a, b = 0.2 + k * (6.2832 - 0.4) / 36, 0.2 + (k + 1) * (6.2832 - 0.4) / 36
            mb.face([(x, y, 0.194), (x + r * math.cos(a), y + r * math.sin(a), 0.194), (x + r * math.cos(b), y + r * math.sin(b), 0.194)],
                    "#3F7A35" if k % 7 else "#56913E")
        if r > 0.19:
            petals(mb, (x, y, 0.21), 8, 0.09, 0.05, "#F59BC1", 0.5)
            petals(mb, (x, y, 0.23), 6, 0.06, 0.035, "#FBD0E2", 0.9)
    obj("ZOO_睡莲", mb.mesh("ZOO_睡莲"))["float_ok"] = True
    mb = MB()
    for _ in range(90):
        a = rng.uniform(1.9, 4.4)
        k = rng.uniform(1.14, 1.36)
        x, y = cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)
        h = rng.uniform(0.4, 0.85)
        lean = rng.uniform(-0.1, 0.1)
        mb.stem((x, y, 0.02), (x + lean, y, h), 0.008, rng.choice(("#5E8F38", "#4E7F31", "#87A046")))
        if rng.random() < 0.18:
            mb.stem((x + lean, y, h - 0.14), (x + lean * 1.05, y, h + 0.02), 0.022, "#6E3F22")
    obj("ZOO_芦苇", mb.mesh("ZOO_芦苇"))


# ------------------------------------------------------------------ 牌子和门头
def sign_mat():
    m = bpy.data.materials.get("ZOO_牌面")
    if m:
        return m
    m = bpy.data.materials.new("ZOO_牌面")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, "r5_signs.png"), check_existing=True)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    return m


def face_board(name, w, h, px, loc, yaw, **tags):
    """竖直牌面，正面朝本地 -Y。px = 图集里的 (x0,y0,x1,y1) 像素。"""
    x0, y0, x1, y1 = px
    V = [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], [(0, 1, 2, 3)])
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    for li, c in enumerate(((x0, y1), (x1, y1), (x1, y0), (x0, y0))):
        uv.data[li].uv = (c[0] / 1024.0, 1 - c[1] / 1024.0)
    me.materials.append(sign_mat())
    o = obj(name, me, loc, yaw, **tags)
    o["float_ok"] = True
    return o


SIGNS = {"alpaca": (0, 256, 512, 416), "deer": (512, 256, 1024, 416), "rabbit": (0, 416, 512, 576),
         "cat": (512, 416, 1024, 576), "dog": (0, 576, 512, 736), "fish": (512, 576, 1024, 736)}


def post_sign(kind, x, y, face_deg, label, M, z=0.78, w=0.96):
    """face_deg：牌面朝向（0=朝南 -Y，90=朝东 +X，180=朝北）。"""
    h = w * 160 / 512
    a = math.radians(face_deg)
    fx, fy = math.sin(a), -math.cos(a)
    rx, ry = math.cos(a), math.sin(a)
    for s in (-1, 1):
        kit.beveled_box((0.07, 0.07, z + h / 2 + 0.03), (x + rx * s * (w / 2 + 0.035), y + ry * s * (w / 2 + 0.035), 0.02),
                        face_deg, M["柱"], "ZOO_牌柱", anchor="bottom", width=0.01)
    kit.box((w + 0.06, 0.045, h + 0.06), (x, y, z - h / 2 - 0.03 + 0.02), face_deg, M["柱"], "ZOO_牌框", anchor="bottom")["float_ok"] = True
    face_board("ZOO_牌_" + kind, w, h, SIGNS[kind], (x + fx * 0.026, y + fy * 0.026, z + 0.02), face_deg, label_zh=label,
               clickable=True)


def signs(M):
    post_sign("alpaca", -69.55, 112.2, 90, "羊驼牌", M, 0.82)
    post_sign("deer", -91.55, 68.4, 90, "梅花鹿牌", M, 0.62)
    post_sign("rabbit", -62.4, 117.35, 0, "小兔村牌", M, 0.62)
    post_sign("cat", -78.9, 79.6, 180, "小猫乐园牌", M, 0.60)
    post_sign("dog", -71.4, 79.6, 180, "小狗跑道牌", M, 0.60)
    post_sign("fish", -47.0, 78.35, 130, "鱼鸭池牌", M, 0.62)
    # 导览图牌
    x, y, yaw = -43.6, 85.3, 90
    a = math.radians(yaw)
    for s in (-1, 1):
        kit.beveled_box((0.1, 0.1, 1.9), (x + math.cos(a) * s * 0.94, y + math.sin(a) * s * 0.94, 0.02), yaw, M["柱"], "ZOO_导览柱",
                        anchor="bottom", width=0.012)
    kit.box((1.86, 0.06, 0.6), (x, y, 0.82), yaw, M["柱"], "ZOO_导览框", anchor="bottom")["float_ok"] = True
    face_board("ZOO_导览图牌", 1.78, 0.5, (0, 736, 1024, 1024), (x + math.sin(a) * 0.035, y - math.cos(a) * 0.035, 1.12), yaw,
               label_zh="导览图", clickable=True)


def silhouette(kind, x, y, z, s, m):
    """门头横梁上的木头动物剪影（面朝东西两面都能看：板面在 y-z 平面）。"""
    def ell_(cy, cz, ry, rz, n=14):
        return [(cy + ry * math.cos(i * 6.2832 / n), cz + rz * math.sin(i * 6.2832 / n)) for i in range(n)]

    def bar(y0, z0, y1, z1, w):
        d = Vector((y1 - y0, z1 - z0))
        p = Vector((-d.y, d.x)).normalized() * w / 2
        return [(y0 + p.x, z0 + p.y), (y0 - p.x, z0 - p.y), (y1 - p.x, z1 - p.y), (y1 + p.x, z1 + p.y)]

    if kind == "alpaca":
        polys = [ell_(0, .30, .24, .15), bar(.14, .34, .22, .62, .12), ell_(.26, .66, .09, .07), bar(.2, .7, .18, .82, .04),
                 bar(.27, .7, .29, .82, .04)] + [bar(a, .25, a, 0, .06) for a in (-.17, -.08, .08, .16)]
    elif kind == "deer":
        polys = [ell_(0, .32, .23, .10), bar(.14, .34, .25, .55, .08), ell_(.28, .57, .09, .05), bar(.23, .6, .12, .84, .025),
                 bar(.18, .72, .28, .84, .022), bar(.15, .78, .06, .84, .022)] + [bar(a, .28, a + b, 0, .038) for a, b in ((-.17, -.02), (-.1, .02), (.09, -.01), (.16, .02))]
    else:
        polys = [ell_(-.02, .15, .18, .15), ell_(.15, .31, .11, .10), bar(.12, .36, .06, .62, .06), bar(.19, .36, .21, .62, .06),
                 ell_(-.2, .14, .06, .06)]
    for i, poly in enumerate(polys):
        n = len(poly)
        t = 0.018 + 0.0006 * i
        V = [(-t, p[0] * s, p[1] * s) for p in poly] + [(t, p[0] * s, p[1] * s) for p in poly]
        F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
        me = bpy.data.meshes.new("ZOO_剪影_%s_%d_%d" % (kind, i, int(y)))
        me.from_pydata(V, [], F)
        me.update()
        me.materials.append(m)
        obj("ZOO_门头剪影", me, (x, y, z))["float_ok"] = True


def entry_arch(M):
    x = -42.2
    stone = mat.get("石灰岩_米白")
    wood = M["柱"]
    for y in (79.92, 84.08):
        kit.beveled_box((0.34, 0.34, 0.27), (x, y, 0.0), 0, stone, "ZOO_门头石墩", anchor="bottom", width=0.05)
        kit.beveled_box((0.24, 0.24, 2.98), (x, y, 0.27), 0, wood, "ZOO_门头立柱", anchor="bottom", width=0.02)["float_ok"] = True
    k = 0
    for y in (79.66, 84.34):                                  # 柱上挂花篮（最低 2.3 m）
        kit.box((0.22, 0.22, 0.16), (x - 0.03, y, 2.30), 0, M["木"], "ZOO_门头花篮", anchor="bottom")["float_ok"] = True
        for i, (dx, dy) in enumerate(((0, 0), (0.09, 0.07), (-0.07, 0.06), (0.05, -0.09), (-0.06, -0.07))):
            obj("ZOO_花篮花", flower_clump(("daisy", "tulip", "marigold")[(i + k) % 3], i % 2), (x - 0.03 + dx, y + dy, 2.40),
                i * 70, 0.55)["float_ok"] = True
        k += 1
    rng = random.Random(5)
    kinds = ("tulip", "daisy", "marigold", "lavender", "forget")
    for y0, y1 in ((76.2, 79.6), (84.4, 87.8)):               # 栏里门两侧花境
        for i in range(28):
            yy = rng.uniform(y0, y1)
            obj("ZOO_门头花境", flower_clump(kinds[int((yy - y0) * 1.6) % 5], rng.randint(0, 1)),
                (rng.uniform(-43.25, -42.55), yy, G - 0.01), rng.uniform(0, 360), rng.uniform(0.9, 1.3))["float_ok"] = True
    kit.beveled_box((0.20, 4.7, 0.20), (x, 82.0, 2.50), 0, wood, "ZOO_门头横梁_下", anchor="bottom", width=0.02)
    kit.beveled_box((0.22, 4.9, 0.20), (x, 82.0, 3.25), 0, wood, "ZOO_门头横梁_上", anchor="bottom", width=0.02)
    kit.box((0.09, 3.9, 0.58), (x, 82.0, 2.69), 0, M["木"], "ZOO_门头牌底", anchor="bottom")
    for dx, yaw in ((0.052, 90), (-0.052, -90)):
        face_board("ZOO_园名牌", 3.5, 0.5, (8, 8, 1016, 250), (x + dx, 82.0, 2.98), yaw, label_zh="小动物园园名牌")
    for kind, y in (("alpaca", 80.7), ("deer", 82.0), ("rabbit", 83.3)):
        silhouette(kind, x, y, 3.45, 0.9, mat.paint("#C9873A", 0.7, name="ZOO_剪影_暖木漆"))
    mb = MB()
    cols = ("#D8323C", "#F4C430", "#2E7FD8", "#3FA34D", "#EE6FA0")
    for i in range(15):
        y = 80.1 + i * 0.27
        z = 2.48 - 0.08 * math.sin(math.pi * i / 14)
        mb.face([(x, y, z), (x, y + 0.2, z - 0.01), (x, y + 0.1, z - 0.12)], cols[i % 5])
    obj("ZOO_门头彩旗", mb.mesh("ZOO_门头彩旗"))["float_ok"] = True
    for y in (79.4, 84.6):
        for k, m_ in enumerate((shrub_clump(0, "#EE6FA0"), shrub_clump(1, "#F4C430"))):
            obj("ZOO_矮篱", m_, (x - 0.45 - k * 0.4, y + (0.1 if k else -0.1), G), k * 90, 0.9)


def parasol(x, y, col1="#D8323C", col2="#F7F3E8", h=2.2, R=1.25):
    mb = MB()
    n = 12
    for i in range(n):
        a, b = i * 6.2832 / n, (i + 1) * 6.2832 / n
        col = col1 if i % 2 == 0 else col2
        p0 = (R * math.cos(a), R * math.sin(a), h - 0.34)
        p1 = (R * math.cos(b), R * math.sin(b), h - 0.34)
        mb.face([(0, 0, h), p0, p1], col)
        mb.face([p0, (p0[0] * 0.99, p0[1] * 0.99, h - 0.46), (p1[0] * 0.99, p1[1] * 0.99, h - 0.46), p1], col)
    for k in range(6):
        a, b = k * 1.047, (k + 1) * 1.047
        mb.face([(0.028 * math.cos(a), 0.028 * math.sin(a), 0), (0.028 * math.cos(b), 0.028 * math.sin(b), 0),
                 (0.028 * math.cos(b), 0.028 * math.sin(b), h), (0.028 * math.cos(a), 0.028 * math.sin(a), h)], "#C9C4BA")
    obj("ZOO_遮阳伞", mb.mesh("ZOO_遮阳伞_%d" % int(abs(x * 10))), (x, y, 0.035), label_zh="遮阳伞")["float_ok"] = True


def amenities(M, bench):
    for x, y, yaw in ((-52.4, 84.95, 0), (-60.5, 85.0, 0), (-71.0, 86.2, 0), (-83.0, 86.2, 0), (-50.0, 70.6, 180)):
        bench(x, y, yaw, 1.6)
    parasol(-53.3, 82.8)          # 原来插在谷仓南墙里，挪到门外东边
    parasol(-80.0, 88.0, "#2E7FD8")
    parasol(-76.0, 92.0, "#3FA34D")
    parasol(-58.8, 70.6, "#F4C430")
    for x, y in ((-68.6, 115.45), (-63.0, 115.45), (-55.6, 115.45), (-49.4, 115.45)):
        kit.beveled_box((1.6, 0.36, 0.28), (x, y, 0.035), 0, M["棚"], "ZOO_花箱", anchor="bottom", width=0.015)
        for i in range(7):
            obj("ZOO_花境", flower_clump(("tulip", "daisy", "marigold")[i % 3], i % 3), (x - 0.66 + i * 0.22, y, 0.28), i * 70, 0.75)["float_ok"] = True


def build(M, bench):
    borders()
    trees()
    alpaca_home()
    deer_home()
    rabbit_home()
    enrich()
    cat_home(M)
    dog_home()
    pond(M)
    entry_arch(M)
    signs(M)
    amenities(M, bench)
    ground_extras()


# ------------------------------------------------------------------ 高精版草皮（毛发，不进网页）
BIGROCKS = ((-99.3, 66.9, 0.9), (-98.0, 58.4, 0.7), (-100.0, 69.6, 1.15), (-97.3, 69.9, 0.55), (-78.4, 110.9, 0.8),
            (-83.5, 100.5, 0.9))
LOGS = (((-96.0, 69.4, 0.13), (-98.6, 70.2, 0.15), 0.15), ((-96.2, 59.2, 0.12), (-98.0, 58.0, 0.13), 0.13),
        ((-80.3, 114.3, 0.14), (-78.7, 115.8, 0.16), 0.16))
PUDDLE = (-98.2, 64.9, 1.05, 0.68)


def enrich():
    """大园子里加真动物园里有的：灌木丛、大石头、倒木、浅水塘、长草。树和石头反复摆同一份。"""
    rng = random.Random(202)
    bark = mat.get("树皮")
    for x, y, sc in BIGROCKS:
        obj("ZOO_大石", rock_mesh(rng.randint(0, 2)), (x, y, G + 0.08 * sc), rng.uniform(0, 360), sc)["float_ok"] = True
        for k in range(3):
            obj("ZOO_碎石头", rock_mesh(k), (x + rng.uniform(-0.8, 0.8) * sc, y + rng.uniform(-0.8, 0.8) * sc, G),
                rng.uniform(0, 360), rng.uniform(0.14, 0.3))["float_ok"] = True
    for a, b, r in LOGS:
        o = cyl_between(a, b, r, bark, "ZOO_林下倒木", 12, r * 0.82)
        o["float_ok"] = True
        kit.tag(o, label_zh="倒木")
    for x, y in ((-97.9, 57.6), (-99.9, 60.2), (-101.0, 62.6), (-100.7, 68.2), (-99.2, 71.2), (-94.4, 70.8), (-95.3, 57.6),
                 (-101.9, 59.6), (-101.6, 72.2), (-77.6, 103.6), (-81.8, 110.2), (-78.4, 116.4), (-84.2, 101.2), (-63.6, 64.0),
                 (-73.6, 59.6), (-63.6, 57.0), (-65.8, 126.8), (-53.2, 127.2), (-49.0, 122.0)):
        for k in range(rng.randint(2, 3)):
            obj("ZOO_灌木", shrub_clump(rng.randint(0, 2)), (x + rng.uniform(-0.35, 0.35), y + rng.uniform(-0.35, 0.35), G - 0.03),
                rng.uniform(0, 360), rng.uniform(1.0, 1.8))["float_ok"] = True
    for k, x, y, s in (("oak", -121.5, 62.0, 0.9), ("cyp", -119.0, 52.0, 0.8), ("oak", -122.0, 84.0, 0.8), ("ash", -121.0, 104.0, 0.5),
                       ("oak", -119.0, 126.0, 0.85), ("cyp", -106.0, 132.0, 0.8), ("oak", -92.0, 131.5, 0.75), ("ash", -74.0, 132.0, 0.45)):
        tree(k, x, y, s, label="园子后排的树")
    straw = straw_mesh()                                       # 羊驼喂食栏边撒的草料
    for i in range(130):
        obj("ZOO_散干草", straw, (-70.45 - abs(rng.gauss(0, 0.9)), rng.uniform(102.0, 112.5), G + 0.004), rng.uniform(0, 360),
            rng.uniform(0.6, 1.2))["float_ok"] = True
    tufts = [grass_tuft(i) for i in range(3)]
    for x, y in ((-99.6, 63.0), (-97.8, 66.2), (-95.6, 70.0), (-99.0, 59.4), (-97.0, 57.8), (-100.6, 70.8), (-98.9, 65.8), (-97.6, 63.9),
                 (-96.7, 68.6), (-101.4, 60.8), (-79.0, 104.0), (-77.0, 115.0), (-81.0, 111.0)):
        for k in range(9):
            obj("ZOO_软草", rng.choice(tufts), (x + rng.gauss(0, 0.3), y + rng.gauss(0, 0.3), G - 0.012), rng.uniform(0, 360),
                rng.uniform(1.5, 2.5))["float_ok"] = True
    # 鹿饮水的浅水塘：水深 2 厘米，底铺卵石
    cx, cy, rx, ry = PUDDLE
    patch("ZOO_水塘泥边", cx, cy, rx * 1.45, ry * 1.5, "泥土", G + 0.003, 61, (0.7, 0.6, 0.5))
    w = disc("ZOO_浅水塘_水面", cx, cy, rx, ry, G + 0.022, pond_water_mat())
    w["float_ok"] = True
    kit.tag(w, label_zh="小鹿喝水的浅水塘", role="water")
    for i in range(30):
        a = i * 6.2832 / 30
        obj("ZOO_塘边石", rock_mesh(i % 3), (cx + rx * 1.02 * math.cos(a), cy + ry * 1.02 * math.sin(a), G), rng.uniform(0, 360),
            rng.uniform(0.09, 0.2))["float_ok"] = True


def turf_mat():
    m = bpy.data.materials.get("ZOO_草丝")
    if m:
        return m
    m = bpy.data.materials.new("ZOO_草丝")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.3
    nz.inputs["Detail"].default_value = 4.0
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    hi = nt.nodes.new("ShaderNodeHairInfo")
    ad = nt.nodes.new("ShaderNodeMath")
    ad.operation = "MULTIPLY_ADD"
    ad.inputs[1].default_value = 0.30
    ad.inputs[2].default_value = -0.15
    nt.links.new(hi.outputs["Random"], ad.inputs[0])
    sm = nt.nodes.new("ShaderNodeMath")
    sm.operation = "ADD"
    nt.links.new(nz.outputs["Fac"], sm.inputs[0])
    nt.links.new(ad.outputs[0], sm.inputs[1])
    r = nt.nodes.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    els[0].position, els[0].color = 0.32, (0.055, 0.115, 0.018, 1)
    els[1].position, els[1].color = 0.72, (0.33, 0.29, 0.09, 1)
    e = els.new(0.50)
    e.color = (0.14, 0.235, 0.04, 1)
    nt.links.new(sm.outputs[0], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    b.inputs["Specular IOR Level"].default_value = 0.2
    return m


_COVER = {}


def cover_bvh():
    """贴地的东西（地面、路、泥地、石头、屋、台）合成一棵树，往下打一次就知道踩在谁身上。"""
    bpy.context.view_layer.update()
    V, F, N = [], [], []
    for o in bpy.context.scene.collection.all_objects:
        if o.type != "MESH" or o.hide_render or o.name.startswith(("ZOO_界", "ZOO_草", "ZOO_树", "ZOO_栏边", "ANIM_", "ZOO_软草", "ZOO_落叶",
                                                                   "ZOO_野花", "ZOO_散干草", "ZOO_蕨")):
            continue
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = [min(p[k] for p in ws) for k in range(3)]
        hi = [max(p[k] for p in ws) for k in range(3)]
        if lo[2] > 0.12 or (hi[0] - lo[0]) * (hi[1] - lo[1]) < 0.15:
            continue
        base = len(V)
        mw = o.matrix_world
        V += [mw @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            F.append([base + i for i in p.vertices])
            N.append(o.name)
    _COVER["bvh"] = BVHTree.FromPolygons(V, F)
    _COVER["names"] = N


def lawn_weight(x, y, info, rng, skip_ok):
    loc, nrm, idx, dist = _COVER["bvh"].ray_cast(Vector((x, y, 0.45)), Vector((0, 0, -1)), 1.0)
    if loc is None:
        return 0.0
    nm = _COVER["names"][idx]
    if nm.startswith("ZOO_地面_草地") or nm.startswith(skip_ok):
        return 1.0
    if nm.startswith("ZOO_土路"):
        return 0.06
    if nm in info:
        cx, cy, rx, ry = info[nm]
        d = math.hypot((x - cx) / rx, (y - cy) / ry)
        w = max(0.0, min(0.85, (d - 0.62) / 0.42)) + (0.10 if rng.random() < 0.05 else 0.0)
        if "胡萝卜" in nm or "沙" in nm:
            w *= 0.25
        return w
    return 0.0


SKIP_OK = ("ZOO_界", "ZOO_落叶", "ZOO_散干草", "ZOO_胡萝卜", "ZOO_软草", "ZOO_野花", "ZOO_蘑菇", "ZOO_蕨")


def trail(pts, width, seed=1):
    """踩出来的小土路：沿折线铺一条边缘毛糙的窄泥带。"""
    rng = random.Random(seed)
    path = []
    for a, b in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.2))
        for i in range(n):
            t = i / n
            path.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    path.append(pts[-1])
    V, F, C = [], [], []
    soft = (0.72, 0.86, 0.55)
    core = (0.92, 0.80, 0.66)
    for i, (x, y) in enumerate(path):
        p0, p1 = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        wig = noise.noise(Vector((i * 0.21, seed * 3.7, 0))) * 0.22
        end = min(1.0, i / 4.0, (len(path) - 1 - i) / 4.0)
        hw = width / 2 * (0.25 + 0.75 * end) * (1 + noise.noise(Vector((i * 0.4, seed, 2.0))) * 0.45)
        for k, col in ((-1.0, soft), (-0.45, core), (0.45, core), (1.0, soft)):
            j = 1.0 + (rng.uniform(-0.3, 0.3) if abs(k) == 1.0 else 0.0)
            V.append((x + nx * (wig + k * hw * j), y + ny * (wig + k * hw * j), G + 0.0035))
            C.append(col)
    for i in range(len(path) - 1):
        for k in range(3):
            a = i * 4 + k
            F.append((a, a + 4, a + 5, a + 1))
    me = bpy.data.meshes.new("ZOO_土路")
    me.from_pydata(V, [], F)
    me.update()
    za.set_col(me, np.array(C))
    me.materials.append(vcol_tint("草土混合", "ZOO_地_草土混合"))
    za.box_uv(me, 1.0)
    o = obj("ZOO_土路", me, x_ground=True)
    o["float_ok"] = True
    return o


def flora(zones, seed=21):
    """草地里的三叶草、小野花、落叶：每一片区并成一个网格，只长在草地上。"""
    cover_bvh()
    rng = random.Random(seed)
    info = {p[0]: p[1:] for p in PATCHES}
    cache = {}

    def ok(x, y):
        return lawn_weight(x, y, info, rng, SKIP_OK) > 0.75

    for zi, (x0, y0, x1, y1) in enumerate(zones):
        area = (x1 - x0) * (y1 - y0)
        spots = []
        for i in range(int(area * 0.55)):                       # 三叶草成片
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if ok(x, y):
                spots.append(("clover", x, y))
        for i in range(int(area * 0.35)):                       # 小花丛
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if ok(x, y):
                spots.append(("flower", x, y))
        for i in range(int(area * 1.6)):                        # 落叶
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if lawn_weight(x, y, info, rng, SKIP_OK) > 0.0 or rng.random() < 0.0:
                spots.append(("leaf", x, y))
        mb = MB()
        for kind, cx, cy in spots:
            if kind == "clover":
                for n in range(rng.randint(5, 11)):
                    x, y = cx + rng.gauss(0, 0.09), cy + rng.gauss(0, 0.09)
                    z = G + rng.uniform(0.018, 0.045)
                    col = rng.choice(("#3F7A2A", "#4E8C33", "#5C9A3A", "#376B24"))
                    a0 = rng.uniform(0, 6.28)
                    r = rng.uniform(0.014, 0.022)
                    for k in range(3):
                        a = a0 + k * 2.094
                        c, sn = math.cos(a), math.sin(a)
                        tip = (x + c * r * 1.6, y + sn * r * 1.6, z + 0.006)
                        l = (x + c * r - sn * r * 0.75, y + sn * r + c * r * 0.75, z + 0.003)
                        rr = (x + c * r + sn * r * 0.75, y + sn * r - c * r * 0.75, z + 0.003)
                        mb.face([(x, y, z), rr, tip, l], col)
                if rng.random() < 0.35:                          # 白车轴草花球
                    x, y, z = cx, cy, G + 0.06
                    for k in range(6):
                        a, b = k * 1.047, (k + 1) * 1.047
                        p, q = (x + 0.016 * math.cos(a), y + 0.016 * math.sin(a), z), (x + 0.016 * math.cos(b), y + 0.016 * math.sin(b), z)
                        mb.face([p, q, (x, y, z + 0.016)], "#F1EFE4")
                        mb.face([q, p, (x, y, z - 0.012)], "#D9D6C4")
                    mb.stem((x, y, G), (x, y, z - 0.008), 0.0025, "#4E8C33")
            elif kind == "flower":
                col, eye = rng.choice((("#F7F5EE", "#F2C21E"), ("#FFD21E", "#E59A00"), ("#B792E6", "#F2C21E"), ("#F7F5EE", "#F2C21E"), ("#FF9EC4", "#F2C21E")))
                for n in range(rng.randint(2, 6)):
                    x, y = cx + rng.gauss(0, 0.12), cy + rng.gauss(0, 0.12)
                    h = rng.uniform(0.05, 0.11)
                    z = G + h
                    mb.stem((x, y, G), (x + rng.uniform(-0.01, 0.01), y, z), 0.002, "#4E8C33")
                    r = rng.uniform(0.014, 0.024)
                    a0 = rng.uniform(0, 6.28)
                    for k in range(5):
                        a = a0 + k * 1.2566
                        c, sn = math.cos(a), math.sin(a)
                        mid = (x + c * r * 0.55, y + sn * r * 0.55, z + 0.002)
                        tip = (x + c * r, y + sn * r, z + 0.010)
                        l = (mid[0] - sn * r * 0.34, mid[1] + c * r * 0.34, z + 0.005)
                        rr = (mid[0] + sn * r * 0.34, mid[1] - c * r * 0.34, z + 0.005)
                        mb.face([(x, y, z), rr, tip, l], col)
                    q = r * 0.30
                    mb.face([(x + q, y, z + 0.005), (x, y + q, z + 0.005), (x - q, y, z + 0.005), (x, y - q, z + 0.005)], eye)
            else:
                z = G + rng.uniform(0.012, 0.035)
                a = rng.uniform(0, 6.28)
                L = rng.uniform(0.028, 0.055)
                c, sn = math.cos(a), math.sin(a)
                col = rng.choice(("#B7802F", "#8E5A2A", "#C9A23C", "#7A5A34", "#A4642A", "#99A23C"))
                mb.face([(cx - c * L, cy - sn * L, z), (cx + sn * L * 0.55, cy - c * L * 0.55, z + 0.008), (cx + c * L, cy + sn * L, z + 0.002),
                         (cx - sn * L * 0.55, cy + c * L * 0.55, z + 0.010)], col)
        o = obj("ZOO_草花_%d" % zi, mb.mesh("ZOO_草花_%d" % zi), x_flora=True)
        o["float_ok"] = True


def turf(zones, density=200, length=0.042, tag="草皮"):
    """机位一带的草地长一层短草：往下打射线，只长在草地上，泥地边缘渐稀。"""
    cover_bvh()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    hm = turf_mat()
    total = 0
    skip_ok = SKIP_OK + ("ZOO_草花", "ZOO_草皮")
    info = {p[0]: p[1:] for p in PATCHES}
    rng = random.Random(9)
    for zi, (x0, y0, x1, y1) in enumerate(zones):
        step = min(0.28, (x1 - x0) / 3, (y1 - y0) / 3)
        nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
        V, W = [], []
        for j in range(ny):
            for i in range(nx):
                x, y = x0 + i * step, y0 + j * step
                V.append((x, y, G + 0.001))
                w = lawn_weight(x, y, info, rng, skip_ok)
                W.append(w)
        F, area = [], 0.0
        for j in range(ny - 1):
            for i in range(nx - 1):
                a = j * nx + i
                q = (a, a + 1, a + nx + 1, a + nx)
                wm = sum(W[k] for k in q) / 4
                if wm > 0.0:
                    F.append(q)
                    area += wm * step * step
        if not F:
            continue
        me = bpy.data.meshes.new("ZOO_%s发生器_%d" % (tag, zi))
        me.from_pydata(V, [], F)
        me.update()
        me.materials.append(hm)
        o = obj("ZOO_%s发生器_%d" % (tag, zi), me, x_turf=True)
        o["float_ok"] = True
        vg = o.vertex_groups.new(name="草")
        for k, w in enumerate(W):
            if w > 0:
                vg.add([k], w, "REPLACE")
        ps = o.modifiers.new("草皮", "PARTICLE_SYSTEM").particle_system
        st = ps.settings
        st.type = "HAIR"
        n = int(area * density)
        for k, v in (("count", n), ("hair_length", length), ("emit_from", "FACE"), ("use_even_distribution", True),
                     ("child_type", "INTERPOLATED"), ("rendered_child_count", 8), ("child_percent", 1),
                     ("roughness_endpoint", length * 0.45), ("roughness_2", length * 0.32), ("roughness_1", length * 0.18), ("material", 1),
                     ("root_radius", 1.0), ("tip_radius", 0.08), ("radius_scale", 0.0042), ("display_step", 1), ("render_step", 2)):
            try:
                setattr(st, k, v)
            except (AttributeError, TypeError) as e:
                kit.warn("草皮参数 %s 设不上：%s" % (k, e))
        ps.vertex_group_density = "草"
        ps.seed = 100 + zi
        o.show_instancer_for_render = False
        o.show_instancer_for_viewport = False
        total += n
    kit.log("草皮：父毛 %d 根" % total)

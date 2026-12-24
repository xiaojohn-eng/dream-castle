# -*- coding: utf-8 -*-
"""ATR_flora.py —— 中庭花瀑布（第 5 版）：程序做的玫瑰、绣球、百合、蝴蝶兰、紫藤串、蕨、藤叶。
高精版是带弯度和深浅的真花瓣（顶点色）；网页版换成贴图薄片（花团正面渲一张图集）。"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

# ---------------------------------------------------------------- 颜色（sRGB 十六进制）
STAGES = [   # 从下往上：玫红 → 粉 → 蜜桃 → 奶白 → 淡紫 → 天蓝
    dict(n="玫红", rose=("#8E0A35", "#E0345F"), alt=("#B3135A", "#F06A96"), lily=("#D84573", "#FFC9D8"), orchid=("#9E146E", "#E86BBB"), tiny="#FFD24A"),
    dict(n="粉", rose=("#C73B68", "#FF9DB8"), alt=("#E35A93", "#FFC1DA"), lily=("#F27FA6", "#FFE6EE"), orchid=("#D0459A", "#FFB7E0"), tiny="#FFF3F6"),
    dict(n="蜜桃", rose=("#D94A2B", "#FFAB7C"), alt=("#F08B2E", "#FFD39A"), lily=("#FF9A63", "#FFE7CF"), orchid=("#E36A6A", "#FFC9B8"), tiny="#FFD65C"),
    dict(n="奶白", rose=("#E5C98E", "#FFF7E4"), alt=("#EDE4C4", "#FFFFFF"), lily=("#D9E3A0", "#FFFFFF"), orchid=("#D7CFF0", "#FFFFFF"), tiny="#FFE9A0"),
    dict(n="淡紫", rose=("#6E3D9E", "#C79BEB"), alt=("#8556C7", "#D8C0FF"), lily=("#A278D8", "#F0E4FF"), orchid=("#6B2FA8", "#CE9BF2"), tiny="#FFFFFF"),
    dict(n="天蓝", rose=("#2F55B8", "#8DB6FF"), alt=("#3A7BD5", "#B8E0FF"), lily=("#6F9BE8", "#EAF4FF"), orchid=("#4350C4", "#AAB8FF"), tiny="#FFFFFF"),
]


def srgb2lin(c):
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


class B:
    """累积顶点 / 面 / 顶点色。"""

    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def add(self, pts, cols, faces, M=None):
        k = len(self.v)
        for p in pts:
            q = M @ Vector(p) if M is not None else Vector(p)
            self.v.append(q)
        self.c.extend(cols)
        self.f.extend(tuple(k + i for i in f) for f in faces)

    def merge(self, o, M=None):
        self.add(o.v, o.c, o.f, M)

    def mesh(self, name, mat):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        me.update()
        lay = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        flat = np.ones((len(self.v), 4), np.float32)
        flat[:, :3] = np.array([srgb2lin(c) for c in self.c], np.float32)
        lay.data.foreach_set("color", flat.ravel())
        me.color_attributes.active_color = lay
        me.materials.append(mat)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
        return me

    def bounds(self):
        a = np.array([tuple(p) for p in self.v])
        return a.min(0), a.max(0)


def petal_mat(name, rough=0.55, emit=0.07):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], bs.inputs["Base Color"])
    if emit > 0:
        nt.links.new(vc.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.2
    m.use_backface_culling = False
    return m


# ---------------------------------------------------------------- 花瓣
def _shape(u):
    return (min(1.0, u * 2.6)) ** 0.55 * math.sqrt(max(0.0, 1 - (max(0.0, u - 0.55) / 0.47) ** 2))


def petal(bd, M, L, W, lift, curl, cup, c0, c1, nu=4, nv=3, rng=None, rib=0.1):
    """一片花瓣：长沿 +X、宽沿 ±Y、朝上 +Z。lift 仰角(度)，curl>0 往里卷 / <0 往外翻，cup 横向兜成勺。"""
    a = math.radians(lift)
    ca, sa = math.cos(a), math.sin(a)
    pts, cols, faces = [], [], []
    j1 = (rng.uniform(-0.05, 0.05) if rng else 0.0)
    for i in range(nu + 1):
        u = i / nu
        w = W * 0.5 * max(_shape(u), 0.04)
        bend = curl * L * u ** 3
        x = L * u * ca - bend * sa
        z = L * u * sa + bend * ca
        for j in range(nv + 1):
            v = 2.0 * j / nv - 1
            zz = z + cup * w * v * v
            ruffle = 0.0025 * math.sin(7 * v + 3 * u) * u if u > 0.6 else 0.0
            pts.append((x, w * v, zz + ruffle))
            t = min(1.0, max(0.0, u ** 0.8 + j1))
            col = lerp(c0, c1, t)
            mid = 1.0 - min(1.0, abs(v) * 2.2)          # 中脉略浅
            col = lerp(col, (1, 1, 1), rib * mid * u)
            edge = max(0.0, abs(v) - 0.7) / 0.3
            col = tuple(max(0.0, min(1.0, k * (1 - 0.1 * edge))) for k in col)
            cols.append(col)
    for i in range(nu):
        for j in range(nv):
            a0 = i * (nv + 1) + j
            faces.append((a0, a0 + nv + 1, a0 + nv + 2, a0 + 1))
    bd.add(pts, cols, faces, M)


def Rz(d):
    return Matrix.Rotation(math.radians(d), 4, "Z")


def Ry(d):
    return Matrix.Rotation(math.radians(d), 4, "Y")


def Rx(d):
    return Matrix.Rotation(math.radians(d), 4, "X")


def T(x, y, z):
    return Matrix.Translation((x, y, z))


def rose(st, rng, low=False, scale=1.0, key="rose"):
    """玫瑰：花心朝 +Z。"""
    bd = B()
    c0, c1 = hexc(st[key][0]), hexc(st[key][1])
    nu, nv = (2, 2) if low else (5, 4)
    rings = [(3, 0.030, 0.040, 84, 0.20, 0.003, 0.016, 0.00), (4, 0.040, 0.052, 72, 0.14, 0.006, 0.010, 0.15),
             (5, 0.052, 0.064, 55, -0.06, 0.009, 0.004, 0.40), (6, 0.064, 0.074, 34, -0.24, 0.010, 0.000, 0.65),
             (6, 0.070, 0.076, 14, -0.20, 0.008, -0.006, 0.80)]
    if low:
        rings = [(3, 0.040, 0.055, 75, 0.15, 0.004, 0.012, 0.0), (5, 0.056, 0.070, 45, -0.1, 0.008, 0.003, 0.4),
                 (5, 0.068, 0.078, 18, -0.2, 0.008, -0.004, 0.8)]
    for ri, (n, L, W, lift, curl, rad, zz, mix) in enumerate(rings):
        off = ri * 37 + rng.uniform(0, 20)
        for k in range(n):
            az = off + 360.0 * k / n + rng.uniform(-8, 8)
            a = lerp(c0, c1, mix * 0.55)
            b = lerp(c0, c1, min(1.0, 0.35 + mix * 0.75))
            petal(bd, Rz(az) @ T(rad, 0, zz), L * scale, W * scale, lift + rng.uniform(-6, 6), curl, 0.55, a, b,
                  nu, nv, rng, rib=0.06)
    return bd


def hydrangea(st, rng, low=False, R=0.085, key="alt"):
    """绣球：半球上一百来朵四瓣小花。"""
    bd = B()
    c0, c1 = hexc(st[key][0]), hexc(st[key][1])
    n = 26 if low else 62
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        zz = 1 - (i + 0.5) / n * 1.35
        rr = math.sqrt(max(0.0, 1 - zz * zz))
        th = ga * i
        d = Vector((rr * math.cos(th), rr * math.sin(th), zz)).normalized()
        q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        M = T(*(d * R)) @ q @ Rz(rng.uniform(0, 90))
        col = lerp(c0, c1, rng.random())
        col2 = lerp(col, (1, 1, 1), 0.28)
        s = 0.022 * rng.uniform(0.85, 1.15) * (1.3 if low else 1.0)
        pts = [(0, 0, 0.001)]
        cols = [lerp(c0, (0.35, 0.45, 0.2), 0.35)]
        faces = []
        for k in range(4):
            a = math.radians(90 * k)
            l = (s * math.cos(a - 0.62) * 0.72, s * math.sin(a - 0.62) * 0.72, s * 0.22)
            tip = (s * math.cos(a), s * math.sin(a), s * 0.36)
            r = (s * math.cos(a + 0.62) * 0.72, s * math.sin(a + 0.62) * 0.72, s * 0.22)
            base = len(pts)
            pts += [l, tip, r]
            cols += [col, col2, col]
            faces += [(0, base, base + 1), (0, base + 1, base + 2)]
        bd.add(pts, cols, faces, M)
    return bd


def lily(st, rng, low=False):
    bd = B()
    c0, c1 = hexc(st["lily"][0]), hexc(st["lily"][1])
    nu, nv = (3, 1) if low else (6, 3)
    for k in range(6):
        az = 60 * k + rng.uniform(-6, 6)
        W = 0.036 if k % 2 == 0 else 0.028
        petal(bd, Rz(az) @ T(0.006, 0, 0), 0.095, W, 62 - (k % 2) * 6, -0.5, 0.4, c0, c1, nu, nv, rng, rib=0.35)
    g = hexc("#B8D977")
    for k in range(6):
        az = math.radians(60 * k + 30)
        x, y = math.cos(az), math.sin(az)
        p0 = (0, 0, 0.0)
        p1 = (0.03 * x, 0.03 * y, 0.085)
        e = 0.0016
        pts = [(p0[0] - e, p0[1], 0), (p0[0] + e, p0[1], 0), (p1[0] + e, p1[1], p1[2]), (p1[0] - e, p1[1], p1[2])]
        bd.add(pts, [g] * 4, [(0, 1, 2, 3)])
        a = hexc("#E5891D")
        pts = [(p1[0] - 0.006, p1[1], p1[2]), (p1[0], p1[1] - 0.003, p1[2] + 0.002), (p1[0] + 0.006, p1[1], p1[2]),
               (p1[0], p1[1] + 0.003, p1[2] - 0.002)]
        bd.add(pts, [a] * 4, [(0, 1, 2, 3)])
    return bd


def orchid(st, rng, low=False):
    """蝴蝶兰，朝 +Z。"""
    bd = B()
    c0, c1 = hexc(st["orchid"][0]), hexc(st["orchid"][1])
    nu, nv = (2, 2) if low else (4, 3)
    for az in (90, 215, 325):
        petal(bd, Rz(az + rng.uniform(-5, 5)) @ T(0.004, 0, -0.001), 0.046, 0.032, 8, 0.0, 0.3,
              lerp(c0, c1, 0.4), c1, nu, nv, rng)
    for az in (8, 172):
        petal(bd, Rz(az + rng.uniform(-4, 4)) @ T(0.004, 0, 0.001), 0.052, 0.056, 10, 0.08, 0.2,
              lerp(c0, c1, 0.25), lerp(c1, (1, 1, 1), 0.25), nu, nv, rng, rib=0.3)
    petal(bd, Rz(270) @ T(0.002, 0, 0.006), 0.034, 0.030, 40, 0.35, 0.8, hexc("#F2C62E"), c0, nu, nv, rng)
    petal(bd, Rz(90) @ T(0, 0, 0.008), 0.012, 0.012, 70, 0.2, 0.6, (1, 1, 1), (1, 0.93, 0.7), 2, 2, rng)
    return bd


def tiny(st, rng, n=18, R=0.05):
    """小碎花（满天星 / 小雏菊）一小团。"""
    bd = B()
    white = (0.98, 0.97, 0.94)
    heart = hexc(st["tiny"])
    for i in range(n):
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1))).normalized()
        M = T(*(d * R * rng.uniform(0.6, 1.0))) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        s = rng.uniform(0.008, 0.012)
        col = lerp(white, heart, rng.uniform(0.0, 0.35))
        pts = [(0, 0, 0.002)]
        cols = [heart]
        faces = []
        for k in range(5):
            a = math.radians(72 * k)
            tip = (s * math.cos(a), s * math.sin(a), 0.002)
            side = (s * 0.45 * math.cos(a + 0.63), s * 0.45 * math.sin(a + 0.63), 0.0)
            pts += [tip, side]
            cols += [col, col]
        for k in range(5):
            faces.append((0, 1 + 2 * k, 2 + 2 * k))
            faces.append((0, 2 + 2 * ((k + 4) % 5), 1 + 2 * k))
        bd.add(pts, cols, faces, M)
    return bd


# ---------------------------------------------------------------- 叶
def leaf(rng, L=0.13, W=0.07, tone=0, fold=0.35, low=False):
    """玫瑰叶 / 阔叶：沿 +X，锯齿边、中脉折。"""
    bd = B()
    pal = [("#1F5126", "#4E9138"), ("#2C6B2D", "#7FB94A"), ("#1B4A33", "#3E8652"), ("#4C7E2A", "#A9C95C")][tone % 4]
    c0, c1 = hexc(pal[0]), hexc(pal[1])
    n = 3 if low else 9
    pts, cols, faces = [], [], []
    for i in range(n + 1):
        u = i / n
        w = W * 0.5 * math.sin(math.pi * min(0.97, 0.06 + u * 0.94)) ** 0.8
        saw = 1.0 + (0.13 if (i % 2) else -0.04) if not low else 1.0
        z = -0.18 * L * (u - 0.4) ** 2 * 2
        pts += [(L * u, -w * saw, z + fold * w), (L * u, 0, z), (L * u, w * saw, z + fold * w)]
        col = lerp(c0, c1, 0.25 + 0.6 * u)
        cols += [lerp(col, (0, 0, 0), 0.06), lerp(col, (0.75, 0.9, 0.45), 0.5), col]
    for i in range(n):
        a = 3 * i
        faces += [(a, a + 3, a + 4, a + 1), (a + 1, a + 4, a + 5, a + 2)]
    bd.add(pts, cols, faces)
    return bd


def ivy(rng, s=0.05):
    bd = B()
    c = hexc(["#2B6030", "#3C7A37", "#1F4B2A", "#5B9440"][rng.integers(4) if hasattr(rng, "integers") else rng.randrange(4)])
    out = [(1.0, 0), (0.55, 0.3), (0.55, 0.75), (0.15, 0.55), (-0.35, 0.6), (-0.3, 0.2)]
    ring = out + [(x, -y) for x, y in reversed(out[1:])]
    pts = [(0, 0, 0)] + [(x * s, y * s, abs(y) * s * 0.3) for x, y in ring]
    cols = [lerp(c, (0.8, 0.9, 0.5), 0.4)] + [c] * len(ring)
    faces = [(0, 1 + i, 1 + (i + 1) % len(ring)) for i in range(len(ring))]
    bd.add(pts, cols, faces)
    return bd


def fern(rng, L=0.32, low=False):
    """蕨叶：一根弯轴，两边小羽片。沿 +X 弯着垂下。"""
    bd = B()
    c0, c1 = hexc("#2F6E2B"), hexc("#86BF4C")
    n = 8 if low else 16

    def P(u):
        return Vector((L * u, 0, L * (0.28 * math.sin(u * 2.4) - 0.3 * u * u)))
    for i in range(n):
        u = (i + 0.6) / (n + 0.6)
        p = P(u)
        ln = L * 0.2 * (1 - u * 0.75) + 0.012
        for s in (-1, 1):
            tip = p + Vector((ln * 0.45, s * ln, -ln * 0.18))
            m1 = p + Vector((ln * 0.55, s * ln * 0.4, 0.004))
            m2 = p + Vector((ln * 0.02, s * ln * 0.55, 0.004))
            col = lerp(c0, c1, 0.3 + 0.6 * u)
            bd.add([tuple(p), tuple(m1), tuple(tip), tuple(m2)], [c0, col, c1, col], [(0, 1, 2, 3)])
    for i in range(8):
        a, b = P(i / 8), P((i + 1) / 8)
        bd.add([tuple(a + Vector((0, -0.003, 0))), tuple(a + Vector((0, 0.003, 0))), tuple(b + Vector((0, 0.002, 0))),
                tuple(b + Vector((0, -0.002, 0)))], [c0] * 4, [(0, 1, 2, 3)])
    return bd


def stem(bd, pts, r, col, seg=4):
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        ring = [u * math.cos(2 * math.pi * k / seg) * r + v * math.sin(2 * math.pi * k / seg) * r for k in range(seg)]
        q = [tuple(a + x) for x in ring] + [tuple(b + x) for x in ring]
        faces = [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]
        bd.add(q, [col] * len(q), faces)


# ---------------------------------------------------------------- 组合
def raceme(st, rng, L=0.55, low=False):
    """紫藤一样的垂串：原点在上端，往 -Z 挂下去。"""
    bd = B()
    c0, c1 = hexc(st["alt"][0]), hexc(st["alt"][1])
    g = hexc("#4D7D34")
    pts = [(0.012 * math.sin(i * 1.3), 0.012 * math.cos(i * 1.7), -L * i / 6) for i in range(7)]
    stem(bd, pts, 0.004, g)
    n = 20 if low else 62
    for i in range(n):
        u = (i + 0.5) / n
        rr = 0.062 * (1 - u * 0.82) + 0.006
        th = i * 2.399
        base = Vector((rr * math.cos(th), rr * math.sin(th), -L * (0.04 + 0.95 * u)))
        d = Vector((math.cos(th), math.sin(th), -0.25)).normalized()
        M = T(*base) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Rz(rng.uniform(-20, 20))
        col = lerp(c0, c1, min(1.0, u * 0.9 + rng.uniform(-0.1, 0.2)))
        light = lerp(col, (1, 1, 1), 0.45)
        s = 0.030 * (1 - u * 0.45) * (1.5 if low else 1.0)
        p = [(0, 0, 0), (-s * 0.7, s * 0.35, s * 0.1), (-s * 0.35, s * 0.95, s * 0.35), (s * 0.35, s * 0.95, s * 0.35),
             (s * 0.7, s * 0.35, s * 0.1), (0, -s * 0.55, s * 0.55), (-s * 0.35, -s * 0.2, s * 0.3),
             (s * 0.35, -s * 0.2, s * 0.3)]
        cl = [lerp(col, (1, 0.9, 0.35), 0.5), col, light, light, col, lerp(col, c0, 0.4), col, col]
        bd.add(p, cl, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 6, 5), (0, 5, 7)], M)
    for i in range(3):
        bd.merge(leaf(rng, 0.09, 0.045, i + 1, low=True), T(0, 0, -0.02) @ Rz(120 * i + 20) @ Ry(35))
    return bd


def orchid_spray(st, rng, low=False):
    """一枝蝴蝶兰：往 +X 伸出去再垂下。"""
    bd = B()
    g = hexc("#567F35")

    def P(u):
        return Vector((0.30 * math.sin(u * 1.6), 0.02 * math.sin(u * 7), 0.13 * math.sin(u * 2.4) - 0.34 * u * u))
    stem(bd, [tuple(P(i / 10)) for i in range(11)], 0.0032, g)
    for i in range(9):
        u = 0.14 + 0.86 * i / 8
        p = P(u) + Vector((0, (0.036 if i % 2 else -0.036), rng.uniform(-0.01, 0.02)))
        d = Vector((0.75, (0.35 if i % 2 else -0.35), 0.28 + 0.3 * u)).normalized()
        M = T(*p) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bd.merge(orchid(st, rng, low), M @ Matrix.Scale(1.05 - 0.45 * u * u, 4))
    for i in range(2):
        bd.merge(leaf(rng, 0.17, 0.065, 2 + i, fold=0.5, low=low), Rz(-35 + 70 * i) @ Ry(18))
    return bd


def clump(st, variant, rng, low=False):
    """一个花团：朝 +X（花柱外侧），直径约 0.4。"""
    bd = B()
    face = Ry(90)        # 花心 +Z → +X

    def put(h, x, y, z, s=1.0, tilt=26):
        M = T(x, y, z) @ Rz(rng.uniform(-tilt, tilt)) @ Ry(rng.uniform(-tilt, tilt)) @ face @ Rz(
            rng.uniform(0, 360)) @ Matrix.Scale(s, 4)
        bd.merge(h, M)

    def green(n, rad, size):
        for i in range(n):
            az = 360.0 * i / n + rng.uniform(-18, 18)
            a = math.radians(az)
            y, z = rad * math.cos(a), rad * math.sin(a)
            lf = leaf(rng, size * rng.uniform(0.85, 1.15), size * 0.52, rng.randrange(4), low=low)
            d = Vector((0.18, math.cos(a), math.sin(a))).normalized()
            M = T(-0.02 + rng.uniform(-0.015, 0.02), y * 0.35, z * 0.35) @ d.to_track_quat("X", "Z").to_matrix().to_4x4() @ Rx(
                rng.uniform(-25, 25))
            bd.merge(lf, M)

    if variant == 0:          # 玫瑰团
        green(8, 0.11, 0.14)
        put(rose(st, rng, low), 0.06, 0.0, 0.0, 1.15)
        put(rose(st, rng, low, key="alt"), 0.035, -0.11, 0.055, 0.95)
        put(rose(st, rng, low), 0.035, 0.11, -0.03, 1.0)
        put(rose(st, rng, low, key="alt"), 0.02, 0.025, -0.12, 0.85)
        put(rose(st, rng, low), 0.0, 0.03, 0.12, 0.8)
        bd.merge(tiny(st, rng, 12 if low else 22, 0.045), T(0.04, -0.08, -0.07))
    elif variant == 1:        # 绣球团
        green(7, 0.12, 0.15)
        put(hydrangea(st, rng, low, 0.082), 0.02, -0.05, 0.03, 1.0, 14)
        put(hydrangea(st, rng, low, 0.066, key="rose"), 0.0, 0.10, -0.06, 1.0, 20)
        put(rose(st, rng, low), 0.07, 0.07, 0.07, 1.0)
        put(rose(st, rng, low, key="alt"), 0.06, -0.01, -0.11, 0.85)
        bd.merge(tiny(st, rng, 10 if low else 18, 0.04), T(0.03, -0.13, -0.05))
    else:                     # 百合 + 蝴蝶兰团
        green(5, 0.12, 0.13)
        for i in range(3):
            bd.merge(fern(rng, rng.uniform(0.22, 0.3), low), T(-0.02, 0, 0) @ Rz(rng.uniform(-50, 50)) @ Rx(120 * i))
        put(lily(st, rng, low), 0.045, -0.02, 0.035, 1.05, 30)
        put(lily(st, rng, low), 0.02, 0.10, -0.05, 0.85, 30)
        put(orchid(st, rng, low), 0.09, -0.09, -0.05, 1.15, 22)
        put(orchid(st, rng, low), 0.085, 0.07, 0.09, 1.0, 22)
        put(rose(st, rng, low), 0.05, -0.08, 0.09, 0.75)
        put(rose(st, rng, low, key="alt"), 0.06, 0.04, -0.10, 0.75)
        for i in range(6):
            bd.merge(ivy(rng, 0.045), T(-0.01, rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15)) @ Ry(70) @ Rz(
                rng.uniform(0, 360)))
    return bd


def foliage_clump(rng, variant, low=False):
    """花后面的叶团，把芯杆挡住。"""
    bd = B()
    if variant == 0:
        for i in range(9):
            d = Vector((rng.uniform(0.2, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
            bd.merge(leaf(rng, rng.uniform(0.11, 0.17), 0.08, rng.randrange(4), low=True),
                     d.to_track_quat("X", "Z").to_matrix().to_4x4() @ Rx(rng.uniform(-60, 60)))
        for i in range(14):
            bd.merge(ivy(rng, 0.06), T(rng.uniform(0.02, 0.09), rng.uniform(-0.14, 0.14), rng.uniform(-0.14, 0.14))
                     @ Ry(90 + rng.uniform(-35, 35)) @ Rz(rng.uniform(0, 360)))
    else:
        for i in range(6):
            bd.merge(fern(rng, rng.uniform(0.24, 0.34), low), Rz(rng.uniform(-55, 55)) @ Rx(60 * i))
        for i in range(8):
            bd.merge(ivy(rng, 0.055), T(rng.uniform(0.0, 0.08), rng.uniform(-0.13, 0.13), rng.uniform(-0.13, 0.13))
                     @ Ry(90 + rng.uniform(-35, 35)) @ Rz(rng.uniform(0, 360)))
    return bd


# ---------------------------------------------------------------- 薄片图集
def render_atlas(entries, out_png, cell=340, cols=6):
    """entries: [(key, mesh)]。每个花团从 +X 正着拍一张透明底图，拼成 cols×cols 图集。
    返回 {key: (u0, v0, u1, v1, ymin, ymax, zmin, zmax, xmax)}。"""
    sc = bpy.data.scenes.new("_atlas")
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 32
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    wd = bpy.data.worlds.new("_atlas_w")
    nt = wd.node_tree
    nt.nodes["Background"].inputs["Color"].default_value = (0.9, 0.92, 0.95, 1)
    nt.nodes["Background"].inputs["Strength"].default_value = 0.55
    sc.world = wd
    sun = bpy.data.objects.new("_atlas_sun", bpy.data.lights.new("_atlas_sun", "SUN"))
    sun.data.energy = 2.2
    sun.rotation_euler = (math.radians(50), math.radians(65), 0)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("_atlas_cam", bpy.data.cameras.new("_atlas_cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.rotation_euler = (math.radians(90), 0, math.radians(90))     # 朝 -X 看
    W = cell * cols
    atlas = np.zeros((W, W, 4), np.float32)
    uvs = {}
    tmp = out_png + ".tmp.png"
    for i, (key, me) in enumerate(entries):
        ob = bpy.data.objects.new("_atlas_o", me)
        sc.collection.objects.link(ob)
        a = np.array([v.co[:] for v in me.vertices])
        lo, hi = a.min(0), a.max(0)
        dy, dz = hi[1] - lo[1], hi[2] - lo[2]
        side = max(dy, dz)
        rw = max(32, int(round((cell - 8) * dy / side)))
        rh = max(32, int(round((cell - 8) * dz / side)))
        sc.render.resolution_x, sc.render.resolution_y = rw, rh
        cam.data.ortho_scale = max(dy, dz)
        cam.location = (5.0, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
        sc.render.filepath = tmp
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        bpy.ops.render.render(write_still=True, scene=sc.name)
        img = bpy.data.images.load(tmp, check_existing=False)
        px = np.empty(rw * rh * 4, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(rh, rw, 4)
        bpy.data.images.remove(img)
        r, c = i // cols, i % cols
        ox, oy = c * cell + (cell - rw) // 2, r * cell + (cell - rh) // 2
        atlas[oy:oy + rh, ox:ox + rw] = px
        uvs[key] = (ox / W, oy / W, (ox + rw) / W, (oy + rh) / W, float(lo[1]), float(hi[1]), float(lo[2]),
                    float(hi[2]), float(hi[0]))
        bpy.data.objects.remove(ob)
    os.remove(tmp)
    # 透明处的颜色向外铺两圈，缩图时边缘不发黑
    rgb = atlas[..., :3].copy()
    al = atlas[..., 3]
    have = al > 0.02
    for _ in range(6):
        acc = np.zeros_like(rgb)
        cnt = np.zeros(al.shape, np.float32)
        for dy_, dx_ in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            m = np.roll(have, (dy_, dx_), (0, 1))
            acc += np.roll(rgb, (dy_, dx_), (0, 1)) * m[..., None]
            cnt += m
        new = (~have) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        have = have | new
    out = np.dstack([rgb, al]).astype(np.float32)
    _save(out, "ATR_花卡图集", out_png)
    half = out.reshape(W // 2, 2, W // 2, 2, 4).mean((1, 3)).astype(np.float32)
    _save(half, "ATR_花卡图集_手机", out_png.replace(".png", "_手机.png"))
    bpy.data.scenes.remove(sc)
    return uvs


def _save(arr, name, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(arr.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def card_mat(path, name, emit=0.22):
    img = bpy.data.images.load(path, check_existing=True)
    img.name = name
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = emit
    gt = nt.nodes.new("ShaderNodeMath")          # alpha 过半才画 → glTF alphaMode=MASK，不用排序
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.45
    nt.links.new(tx.outputs["Alpha"], gt.inputs[0])
    nt.links.new(gt.outputs[0], bs.inputs["Alpha"])
    bs.inputs["Roughness"].default_value = 0.65
    bs.inputs["Specular IOR Level"].default_value = 0.1
    m.surface_render_method = "DITHERED"
    m.use_backface_culling = False
    return m


def card_mesh(name, uv, mat, kind="clump", bulge=0.07):
    """一张鼓起来的薄片（花团 8 三角 + 斜着一张 2 三角）；垂串是十字两片。"""
    u0, v0, u1, v1, y0, y1, z0, z1, xmax = uv
    verts, faces, uvs = [], [], []

    def quad_grid(pts_uv, n, m):
        k = len(verts)
        for p, t in pts_uv:
            verts.append(p)
            uvs.append(t)
        for i in range(n):
            for j in range(m):
                a = k + i * (m + 1) + j
                faces.append((a, a + 1, a + m + 2, a + m + 1))
    if kind == "clump":
        g = []
        for i in range(3):
            s = i / 2
            for j in range(3):
                t = j / 2
                d = ((s - 0.5) ** 2 + (t - 0.5) ** 2) * 2
                g.append(((xmax * 0.35 + bulge * (1 - d), y0 + (y1 - y0) * s, z0 + (z1 - z0) * t),
                          (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t)))
        quad_grid(g, 2, 2)
        cz = (z0 + z1) / 2
        hh = (z1 - z0) * 0.34
        quad_grid([((-0.03, y0 * 0.85, cz - hh * 0.2), (u0, v0)), ((-0.03 + 0.1, y0 * 0.85, cz + hh), (u0, v1)),
                   ((-0.03, y1 * 0.85, cz - hh * 0.2), (u1, v0)), ((-0.03 + 0.1, y1 * 0.85, cz + hh), (u1, v1))], 1, 1)
    elif kind == "spray":
        quad_grid([((-0.0, y0, z0), (u0, v0)), ((0.0, y0, z1), (u0, v1)), ((0.0, y1, z0), (u1, v0)),
                   ((0.0, y1, z1), (u1, v1))], 1, 1)
        quad_grid([((y0 * 0 - 0.02, 0, z0), (u0, v0)), ((-0.02, 0, z1), (u0, v1)), ((xmax * 0.9, 0, z0), (u1, v0)),
                   ((xmax * 0.9, 0, z1), (u1, v1))], 1, 1)
    else:          # raceme：两片十字
        for ang in (0.0, math.pi / 2):
            c, s_ = math.cos(ang), math.sin(ang)
            pl = [((-y0 * s_ if False else y0 * s_, y0 * c, z0), (u0, v0)), ((y0 * s_, y0 * c, z1), (u0, v1)),
                  ((y1 * s_, y1 * c, z0), (u1, v0)), ((y1 * s_, y1 * c, z1), (u1, v1))]
            quad_grid(pl, 1, 1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    lay = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            lay.data[li].uv = uvs[me.loops[li].vertex_index]
    me.materials.append(mat)
    me.update()
    return me

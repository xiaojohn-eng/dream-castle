# -*- coding: utf-8 -*-
"""
SITE_C_flora.py —— 后花园的花、叶、树（给 SITE_C.py 用）。
高精版：真花瓣几何（有弯度、有深浅，顶点色）。网页版：把这些花丛正面渲成透明贴图，拼成图集，用交叉薄片。
"""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

UP = Vector((0, 0, 1))


def lin(hexc):
    h = hexc.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def jit(c, rng, k=0.12):
    f = 1.0 + rng.uniform(-k, k)
    return (c[0] * f, c[1] * f, c[2] * f)


# =========================================================================== 网格累加器
class G:
    def __init__(self):
        self.v, self.f, self.c, self.m = [], [], [], []

    def vert(self, p, c):
        self.v.append((p[0], p[1], p[2]))
        self.c.append(c)
        return len(self.v) - 1

    def face(self, ids, mi=0):
        self.f.append(ids)
        self.m.append(mi)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def mesh(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        flat = np.ones(len(self.c) * 4, np.float32)
        flat.reshape(-1, 4)[:, :3] = np.array(self.c, np.float32)
        ca.data.foreach_set("color", flat)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.array(self.m, np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(self.f), bool))
        me.update()
        return me


def frame(d, n):
    d = Vector(d).normalized()
    side = d.cross(Vector(n))
    if side.length < 1e-5:
        side = d.cross(Vector((1, 0, 0)))
    side.normalize()
    return d, side, side.cross(d).normalized()


def petal(g, base, d, n, L, W, curl, cup, c0, c1, rng, nl=4, nw=2, mi=0):
    """花瓣：沿 d 伸出 L，沿 n 翘 curl，横向兜 cup；根部色 c0 到瓣尖色 c1；圆头。"""
    d, side, up = frame(d, n)
    base = Vector(base)
    k = 1.0 + rng.uniform(-0.09, 0.09)
    rows = []
    for i in range(nl + 1):
        u = i / nl
        if u <= 0.62:
            w = W * math.sqrt(max(0.0, 1 - ((u - 0.62) / 0.66) ** 2))
        else:
            w = W * math.sqrt(max(0.0, 1 - 0.9 * ((u - 0.62) / 0.40) ** 2))
        col = mix(c0, c1, u ** 0.8)
        col = (col[0] * k, col[1] * k, col[2] * k)
        row = []
        for j in range(nw + 1):
            v = -1 + 2 * j / nw
            p = base + d * (L * u) + up * (curl * L * u * u + cup * w * v * v * 0.55) + side * (w * v * 0.5)
            row.append(g.vert(p, col if j != nw // 2 else (col[0] * 0.9, col[1] * 0.9, col[2] * 0.9)))
        rows.append(row)
    for i in range(nl):
        for j in range(nw):
            g.face((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]), mi)


def leaf(g, base, d, n, L, W, droop, col, rng, nl=3, mi=1):
    """叶片：尖头、中脉下凹、往下垂。"""
    d, side, up = frame(d, n)
    base = Vector(base)
    k = 1.0 + rng.uniform(-0.18, 0.18)
    col = (col[0] * k, col[1] * k, col[2] * k)
    mid = (col[0] * 1.35, col[1] * 1.3, col[2] * 1.1)
    prev = None
    for i in range(nl + 1):
        u = i / nl
        w = W * max(0.04, math.sin(math.pi * min(u * 0.94 + 0.03, 1.0))) ** 0.85
        c = base + d * (L * u) - up * (droop * L * u * u)
        a = g.vert(c - side * (w * 0.5) + up * (0.12 * w), col)
        m = g.vert(c, mid)
        b = g.vert(c + side * (w * 0.5) + up * (0.12 * w), col)
        if prev:
            g.face((prev[0], prev[1], m, a), mi)
            g.face((prev[1], prev[2], b, m), mi)
        prev = (a, m, b)


def stem(g, p0, p1, r, col, bend=(0, 0, 0), sides=3, segs=3, mi=1, r1=None):
    p0, p1 = Vector(p0), Vector(p1)
    ctl = (p0 + p1) / 2 + Vector(bend)
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append(p0 * (1 - t) ** 2 + ctl * 2 * t * (1 - t) + p1 * t ** 2)
    r1 = r * 0.6 if r1 is None else r1
    prev = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, segs)] - pts[max(i - 1, 0)]).normalized()
        a = t.orthogonal().normalized()
        b = t.cross(a)
        rr = r + (r1 - r) * i / segs
        ring = [g.vert(p + a * (rr * math.cos(2 * math.pi * k / sides)) + b * (rr * math.sin(2 * math.pi * k / sides)),
                       col) for k in range(sides)]
        if prev:
            for k in range(sides):
                g.face((prev[k], prev[(k + 1) % sides], ring[(k + 1) % sides], ring[k]), mi)
        prev = ring
    return pts


def floret(g, c, n, r, col, ccol, rng, k=5, lift=0.35, mi=0):
    c = Vector(c)
    n = Vector(n).normalized()
    a = n.orthogonal().normalized()
    b = n.cross(a)
    ph = rng.uniform(0, 6.28)
    ctr = g.vert(c, ccol)
    col = jit(col, rng, 0.15)
    for i in range(k):
        t = ph + 2 * math.pi * i / k
        w = math.pi / k * 0.9
        p1 = c + (a * math.cos(t - w) + b * math.sin(t - w)) * r * 0.72 + n * r * lift * 0.6
        p2 = c + (a * math.cos(t) + b * math.sin(t)) * r + n * r * lift
        p3 = c + (a * math.cos(t + w) + b * math.sin(t + w)) * r * 0.72 + n * r * lift * 0.6
        i1, i2, i3 = g.vert(p1, col), g.vert(p2, col), g.vert(p3, col)
        g.face((ctr, i1, i2, i3), mi)


def dome(g, c, n, r, h, col, rng, sides=7, mi=0):
    c = Vector(c)
    n = Vector(n).normalized()
    a = n.orthogonal().normalized()
    b = n.cross(a)
    rings = []
    for rr, hh in ((1.0, 0.0), (0.78, 0.65)):
        rings.append([g.vert(c + (a * math.cos(2 * math.pi * i / sides) + b * math.sin(2 * math.pi * i / sides)) *
                             r * rr + n * h * hh, jit(col, rng, 0.3)) for i in range(sides)])
    top = g.vert(c + n * h, col)
    for i in range(sides):
        j = (i + 1) % sides
        g.face((rings[0][i], rings[0][j], rings[1][j], rings[1][i]), mi)
        g.face((rings[1][i], rings[1][j], top), mi)


def rdir(rng, zmin=-0.1, zmax=0.6):
    a = rng.uniform(0, 2 * math.pi)
    return Vector((math.cos(a), math.sin(a), rng.uniform(zmin, zmax))).normalized()


def foliage(g, o, rng, n, rx, rz, zc, L, W, col, droop=0.35):
    """一团叶子：在椭球里撒，叶尖朝外。"""
    o = Vector(o)
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        r = math.sqrt(rng.random())
        z = zc + rng.uniform(-1, 1) * rz
        p = o + Vector((math.cos(a) * r * rx, math.sin(a) * r * rx, max(0.01, z)))
        d = Vector((math.cos(a) + rng.uniform(-0.6, 0.6), math.sin(a) + rng.uniform(-0.6, 0.6),
                    rng.uniform(-0.2, 0.7)))
        leaf(g, p, d, UP, L * rng.uniform(0.75, 1.25), W * rng.uniform(0.75, 1.25), droop, col, rng)


# =========================================================================== 花的品种
GREEN = lin("#3F6B2A")
GREEN_D = lin("#2C5220")
GREEN_L = lin("#6E9443")
GREEN_G = lin("#8A9E7A")
STEM = lin("#4C6E2E")

PAL = {
    "红": ("#5E0512", "#C8132F"), "粉": ("#C4466F", "#F6B8CC"), "奶白": ("#E3C98F", "#FBF5EA"),
    "杏": ("#D9702B", "#FAC79A"), "黄": ("#D99A08", "#FFE14A"), "蓝": ("#23329A", "#5C7CF2"),
    "紫": ("#3D1872", "#9A62D6"), "淡紫": ("#7C5CB8", "#CDB6F0"), "白": ("#D8D9C8", "#FFFFFF"),
    "玫红": ("#8E0E55", "#E8499A"), "橙": ("#B33A05", "#F98A1E"),
}


def pal(k):
    a, b = PAL[k]
    return lin(a), lin(b)


def bloom_rose(g, c, axis, R, cw, rng):
    c0, c1 = pal(cw)
    axis = Vector(axis).normalized()
    a = axis.orthogonal().normalized()
    b = axis.cross(a)
    ph = rng.uniform(0, 6.28)
    for li, (k, elev, L, W, curl, cup) in enumerate(((6, 12, 1.12, 1.25, 0.20, 0.55), (6, 40, 0.92, 1.0, 0.30, 0.70),
                                                    (5, 68, 0.66, 0.75, -0.08, 0.90))):
        for i in range(k):
            t = ph + li * 0.55 + 2 * math.pi * i / k + rng.uniform(-0.15, 0.15)
            rad = a * math.cos(t) + b * math.sin(t)
            e = math.radians(elev + rng.uniform(-9, 9))
            d = rad * math.cos(e) + axis * math.sin(e)
            n = -rad * math.sin(e) + axis * math.cos(e)
            petal(g, c, d, n, R * L, R * W, curl, cup, mix(c0, c1, li * 0.12 if li < 2 else 0.0),
                  mix(c1, c0, 0.0 if li == 0 else 0.18 * li), rng)
    dome(g, c + axis * R * 0.12, axis, R * 0.22, R * 0.5, mix(c0, c1, 0.3), rng)


def sp_rose(g, o, rng, cw="红", s=1.0):
    o = Vector(o)
    foliage(g, o, rng, int(150 * s), 0.30 * s, 0.20 * s, 0.27 * s, 0.095, 0.060, GREEN_D, 0.25)
    foliage(g, o, rng, int(60 * s), 0.24 * s, 0.10 * s, 0.46 * s, 0.080, 0.050, GREEN, 0.25)
    for i in range(int(16 * s + 0.5)):
        a = rng.uniform(0, 6.28)
        r = math.sqrt(rng.random()) * 0.30 * s
        h = (0.66 - r * 0.62 + rng.uniform(-0.07, 0.08)) * s
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, h))
        stem(g, o + Vector((math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, 0)), p, 0.005, STEM, sides=3, segs=2)
        ax = Vector((math.cos(a) * r * 2.4, math.sin(a) * r * 2.4, 0.75)) + rdir(rng) * 0.3
        bloom_rose(g, p, ax, rng.uniform(0.045, 0.063), cw, rng)


def sp_peony(g, o, rng, cw="粉", s=1.0):
    o = Vector(o)
    foliage(g, o, rng, int(130 * s), 0.32 * s, 0.17 * s, 0.24 * s, 0.14, 0.065, GREEN, 0.3)
    c0, c1 = pal(cw)
    for i in range(6):
        a = i * 1.1 + rng.uniform(-0.3, 0.3)
        r = 0.07 + 0.2 * (i % 3) / 2
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, rng.uniform(0.46, 0.68) * s))
        stem(g, o, p, 0.007, STEM, segs=2)
        ax = Vector((math.cos(a), math.sin(a), rng.uniform(1.0, 2.2))).normalized()
        x = ax.orthogonal().normalized()
        y = ax.cross(x)
        R = rng.uniform(0.065, 0.085)
        for li, (k, elev, L, curl, cup) in enumerate(((8, 8, 1.15, 0.22, 0.4), (8, 38, 0.95, 0.3, 0.7),
                                                      (7, 62, 0.7, 0.2, 1.0))):
            for j in range(k):
                t = li * 0.4 + 2 * math.pi * j / k + rng.uniform(-0.25, 0.25)
                rad = x * math.cos(t) + y * math.sin(t)
                e = math.radians(elev + rng.uniform(-14, 14))
                petal(g, p, rad * math.cos(e) + ax * math.sin(e), -rad * math.sin(e) + ax * math.cos(e), R * L,
                      R * L * 0.95, curl + rng.uniform(-0.15, 0.15), cup, c0, c1, rng)


def _spike_base(g, o, rng, L, W, col, n=16):
    for i in range(n):
        d = rdir(rng, 0.15, 1.1)
        leaf(g, o + Vector((d.x * 0.05, d.y * 0.05, rng.uniform(0.02, 0.22))), d, UP, L * rng.uniform(0.7, 1.2), W,
             0.5, col, rng)


def sp_delphinium(g, o, rng, cw="蓝", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    _spike_base(g, o, rng, 0.24, 0.09, GREEN, 26)
    for i in range(6):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.03, 0.2)
        h = rng.uniform(1.05, 1.55) * s
        base = o + Vector((math.cos(a) * r * 0.5, math.sin(a) * r * 0.5, 0))
        top = o + Vector((math.cos(a) * r, math.sin(a) * r, h))
        pts = stem(g, base, top, 0.008, STEM, bend=(rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0), segs=4)
        for k in range(46):
            u = 0.45 + 0.55 * k / 46
            i0 = min(int(u * 4), 3)
            p = pts[i0].lerp(pts[i0 + 1], u * 4 - i0)
            ang = k * 2.4
            rr = 0.055 * (1.15 - u) * 1.6 + 0.012
            d = Vector((math.cos(ang), math.sin(ang), 0.25))
            floret(g, p + d * rr, d, 0.036 * (1.35 - u * 0.75), mix(c0, c1, rng.random()), lin("#EEF0FF"), rng)


def sp_foxglove(g, o, rng, cw="玫红", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    _spike_base(g, o, rng, 0.28, 0.11, GREEN_L, 22)
    for i in range(5):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.03, 0.2)
        h = rng.uniform(0.9, 1.35) * s
        top = o + Vector((math.cos(a) * r, math.sin(a) * r, h))
        pts = stem(g, o, top, 0.008, STEM, segs=4)
        face = rng.uniform(0, 6.28)
        for k in range(24):
            u = 0.42 + 0.58 * k / 24
            i0 = min(int(u * 4), 3)
            p = pts[i0].lerp(pts[i0 + 1], u * 4 - i0)
            ang = face + rng.uniform(-1.4, 1.4)
            out = Vector((math.cos(ang), math.sin(ang), 0))
            sc = 1.25 - u * 0.7
            ax = (out * 0.6 - UP * 0.8).normalized()
            x = ax.orthogonal().normalized()
            y = ax.cross(x)
            q0 = p + out * 0.015
            rings = []
            for tt, rad, col in ((0.0, 0.006, c0), (0.035, 0.018, mix(c0, c1, 0.6)), (0.062, 0.024, c1)):
                rings.append([g.vert(q0 + ax * (tt * sc) + (x * math.cos(2 * math.pi * j / 6) +
                                                            y * math.sin(2 * math.pi * j / 6)) * rad * sc, jit(col, rng))
                              for j in range(6)])
            for m in range(2):
                for j in range(6):
                    g.face((rings[m][j], rings[m][(j + 1) % 6], rings[m + 1][(j + 1) % 6], rings[m + 1][j]), 0)


def sp_lupin(g, o, rng, cw="紫", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    for i in range(14):
        d = rdir(rng, 0.0, 0.0)
        p = o + d * rng.uniform(0.08, 0.26) + UP * rng.uniform(0.12, 0.34)
        stem(g, o, p, 0.004, STEM, sides=3, segs=2)
        for j in range(8):
            t = 2 * math.pi * j / 8
            leaf(g, p, Vector((math.cos(t), math.sin(t), 0.12)), UP, 0.075, 0.022, 0.35, GREEN, rng, nl=2)
    for i in range(8):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.0, 0.22)
        h = rng.uniform(0.6, 0.95) * s
        top = o + Vector((math.cos(a) * r, math.sin(a) * r, h))
        pts = stem(g, o, top, 0.007, STEM, segs=4)
        for k in range(52):
            u = 0.48 + 0.52 * k / 52
            i0 = min(int(u * 4), 3)
            p = pts[i0].lerp(pts[i0 + 1], u * 4 - i0)
            ang = k * 2.4
            rr = 0.045 * (1.08 - u) * 1.7 + 0.008
            d = Vector((math.cos(ang), math.sin(ang), 0.1))
            floret(g, p + d * rr, d, 0.022 * (1.3 - u * 0.6), mix(c0, c1, min(1, (u - 0.48) * 1.7 + rng.random() * .25)),
                   c0, rng, k=4, lift=0.7)


def _daisy_head(g, p, ax, R, k, curl, c0, c1, dc, dr, dh, rng):
    ax = Vector(ax).normalized()
    x = ax.orthogonal().normalized()
    y = ax.cross(x)
    for j in range(k):
        t = 2 * math.pi * j / k + rng.uniform(-0.08, 0.08)
        rad = x * math.cos(t) + y * math.sin(t)
        petal(g, p + rad * dr * 0.7, rad + ax * 0.12, ax, R, R * (7.0 / k), curl + rng.uniform(-0.1, 0.1), 0.35,
              c0, c1, rng, nl=3, nw=2)
    dome(g, p, ax, dr, dh, dc, rng)


def sp_daisy(g, o, rng, cw="白", s=1.0, n=18):
    o = Vector(o)
    c0, c1 = pal(cw)
    foliage(g, o, rng, 55, 0.26 * s, 0.07, 0.11 * s, 0.09, 0.025, GREEN, 0.4)
    for i in range(n):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.26
        h = rng.uniform(0.27, 0.50) * s
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, h))
        stem(g, o + Vector((math.cos(a) * r * 0.55, math.sin(a) * r * 0.55, 0.02)), p, 0.0035, STEM, segs=2)
        _daisy_head(g, p, Vector((math.cos(a) * r, math.sin(a) * r, 0.45)) + rdir(rng) * 0.25,
                    rng.uniform(0.032, 0.044), 14, 0.06, c0, c1, lin("#F0B100"), 0.013, 0.01, rng)


def sp_cone(g, o, rng, cw="玫红", s=1.0):
    """紫锥菊（花瓣下垂）；cw=黄 时是黑心金光菊。"""
    o = Vector(o)
    c0, c1 = pal(cw)
    foliage(g, o, rng, 60, 0.24, 0.16, 0.24 * s, 0.13, 0.045, GREEN_D, 0.35)
    dc = lin("#3A1E0C") if cw in ("黄", "橙") else lin("#C25A0E")
    for i in range(10):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.24
        h = rng.uniform(0.55, 0.85) * s
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, h))
        stem(g, o, p, 0.005, STEM, segs=3)
        _daisy_head(g, p, Vector((math.cos(a) * r, math.sin(a) * r, 0.6)) + rdir(rng) * 0.2, rng.uniform(0.055, 0.07),
                    13, -0.38 if cw == "玫红" else -0.12, c0, c1, dc, 0.024, 0.028, rng)


def sp_allium(g, o, rng, cw="紫", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    _spike_base(g, o, rng, 0.3, 0.035, GREEN_G, 12)
    for i in range(7):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.02, 0.22)
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, rng.uniform(0.7, 1.1) * s))
        stem(g, o, p, 0.007, STEM, segs=2)
        R = rng.uniform(0.055, 0.075)
        for k in range(75):
            z = 1 - 2 * (k + 0.5) / 75
            rr = math.sqrt(1 - z * z)
            d = Vector((rr * math.cos(k * 2.39996), rr * math.sin(k * 2.39996), z))
            floret(g, p + d * R, d, 0.016, mix(c0, c1, rng.random()), c0, rng, k=4, lift=0.2)


def sp_lavender(g, o, rng, cw="紫", s=1.0):
    o = Vector(o)
    c0, c1 = lin("#3B2A8C"), lin("#8C74D8")
    for i in range(80):
        d = rdir(rng, 0.5, 2.0)
        leaf(g, o + Vector((d.x * 0.14 * rng.random(), d.y * 0.14 * rng.random(), rng.uniform(0.0, 0.14))), d, UP,
             rng.uniform(0.09, 0.16), 0.012, 0.3, GREEN_G, rng, nl=2)
    for i in range(52):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random())
        h = (0.58 - 0.18 * r * r) * s * rng.uniform(0.85, 1.12)
        top = o + Vector((math.cos(a) * r * 0.30, math.sin(a) * r * 0.30, h))
        base = o + Vector((math.cos(a) * r * 0.07, math.sin(a) * r * 0.07, 0.06))
        stem(g, base, top, 0.0028, GREEN_G, segs=2)
        axis = (top - base).normalized()
        for k in range(12):
            q = top - axis * (0.010 * k)
            t = k * 2.4
            d = Vector((math.cos(t), math.sin(t), 0.6))
            floret(g, q + Vector((math.cos(t), math.sin(t), 0)) * 0.006, d, 0.011 * (0.65 + 0.05 * min(k, 7)),
                   mix(c0, c1, rng.random()), c0, rng, k=3, lift=0.8)


def sp_tulip(g, o, rng, cw="红", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    for i in range(13):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.27
        h = rng.uniform(0.30, 0.46) * s
        base = o + Vector((math.cos(a) * r, math.sin(a) * r, 0))
        p = base + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), h))
        stem(g, base, p, 0.005, STEM, segs=2)
        for k in range(2):
            d = rdir(rng, 1.0, 2.6)
            leaf(g, base, d, UP, h * rng.uniform(0.6, 0.85), 0.045, 0.22, GREEN_G, rng, nl=4)
        ph = rng.uniform(0, 6.28)
        for k in range(6):
            t = ph + k * math.pi / 3
            rad = Vector((math.cos(t), math.sin(t), 0))
            elev = math.radians(52 if k % 2 == 0 else 62)
            d = rad * math.cos(elev) + UP * math.sin(elev)
            n = -rad * math.sin(elev) + UP * math.cos(elev)
            petal(g, p, d, n, 0.075, 0.052, 0.34, 0.75, c0, c1, rng)


def sp_poppy(g, o, rng, cw="红", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    foliage(g, o, rng, 30, 0.2, 0.06, 0.09, 0.09, 0.018, GREEN_G, 0.4)
    for i in range(9):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.3
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, rng.uniform(0.32, 0.6) * s))
        stem(g, o + Vector((math.cos(a) * r * 0.5, math.sin(a) * r * 0.5, 0)), p, 0.0028, STEM, segs=3,
             bend=(rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), 0))
        ax = (UP + rdir(rng) * 0.5).normalized()
        x = ax.orthogonal().normalized()
        y = ax.cross(x)
        if cw == "蓝":
            _daisy_head(g, p, ax, 0.028, 11, 0.45, c0, c1, lin("#2A1650"), 0.007, 0.008, rng)
        else:
            for k in range(5):
                t = 2 * math.pi * k / 5
                rad = x * math.cos(t) + y * math.sin(t)
                petal(g, p, rad + ax * 0.55, ax - rad * 0.55, 0.055, 0.065, 0.22, 0.6, c0, c1, rng)
            dome(g, p, ax, 0.012, 0.012, lin("#15110A"), rng)


def sp_geranium(g, o, rng, cw="淡紫", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    foliage(g, o, rng, 130, 0.33 * s, 0.11, 0.14 * s, 0.065, 0.058, GREEN, 0.2)
    for i in range(55):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.32 * s
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, (0.30 - r * r * 0.9) * s + rng.uniform(-0.02, 0.05)))
        floret(g, p, UP + rdir(rng) * 0.6, rng.uniform(0.020, 0.028), mix(c0, c1, rng.random()), lin("#F4F0D8"), rng)


def sp_froth(g, o, rng, cw="黄", s=1.0):
    """白色香雪球 / 黄绿羽衣草：低矮一层细碎小花。"""
    o = Vector(o)
    c0, c1 = pal(cw)
    if cw == "黄":
        c0, c1 = lin("#9DB51E"), lin("#DCE65C")
    foliage(g, o, rng, 60, 0.30 * s, 0.05, 0.07, 0.07, 0.04, GREEN_L, 0.2)
    for i in range(230):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.33 * s
        p = o + Vector((math.cos(a) * r, math.sin(a) * r, max(0.04, 0.18 - r * r * 0.8) + rng.uniform(-0.025, 0.03)))
        floret(g, p, UP + rdir(rng) * 0.7, rng.uniform(0.010, 0.015), mix(c0, c1, rng.random()), c0, rng, k=4)


def sp_grass(g, o, rng, cw="", s=1.0, n=70):
    o = Vector(o)
    for i in range(n):
        d = rdir(rng, 1.2, 4.0)
        base = o + Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), 0))
        col = mix(lin("#4E7326"), lin("#B4A75C"), rng.random() ** 2.2)
        leaf(g, base, d, UP, rng.uniform(0.18, 0.42) * s, 0.010, rng.uniform(0.15, 0.6), col, rng, nl=3)


def sp_plume(g, o, rng, cw="", s=1.0):
    """观赏草（芒）：弯长叶 + 羽状穗。"""
    o = Vector(o)
    for i in range(150):
        d = rdir(rng, 0.9, 3.0)
        col = mix(lin("#5E7F38"), lin("#A8A766"), rng.random() ** 2)
        leaf(g, o + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0)), d, UP, rng.uniform(0.6, 1.15) * s,
             0.016, rng.uniform(0.3, 0.6), col, rng, nl=4)
    for i in range(16):
        d = rdir(rng, 3.0, 8.0)
        top = o + d * rng.uniform(1.0, 1.45) * s
        stem(g, o, top, 0.004, lin("#B8A36A"), segs=3)
        for k in range(26):
            t = rng.random()
            p = top - d * (0.2 * t)
            dd = (rdir(rng, -0.2, 1.0) + d).normalized()
            leaf(g, p, dd, UP, rng.uniform(0.05, 0.11), 0.008, 0.9, lin("#E0CBA0"), rng, nl=2)


def sp_fern(g, o, rng, cw="", s=1.0):
    o = Vector(o)
    for i in range(12):
        a = 2 * math.pi * i / 12 + rng.uniform(-0.2, 0.2)
        out = Vector((math.cos(a), math.sin(a), 0))
        L = rng.uniform(0.45, 0.7) * s
        p0 = o
        p1 = o + out * L * 0.55 + UP * L * 0.72
        p2 = o + out * L + UP * L * rng.uniform(0.2, 0.5)
        prev = p0
        side = out.cross(UP)
        col = mix(lin("#3E7A24"), lin("#7DAA3A"), rng.random())
        for k in range(1, 13):
            t = k / 12
            p = p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t ** 2
            w = 0.13 * math.sin(math.pi * min(0.95, t * 0.85 + 0.1)) * s
            fwd = (p - prev).normalized()
            for sg in (-1, 1):
                leaf(g, p, side * sg + fwd * 0.55, UP, w, w * 0.3, 0.25, col, rng, nl=2)
            prev = p


def sp_bluebell(g, o, rng, cw="蓝", s=1.0):
    o = Vector(o)
    c0, c1 = pal(cw)
    for i in range(40):
        d = rdir(rng, 1.0, 3.5)
        leaf(g, o + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 0)), d, UP, rng.uniform(0.14, 0.26),
             0.014, 0.5, GREEN, rng, nl=3)
    for i in range(22):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.3
        base = o + Vector((math.cos(a) * r, math.sin(a) * r, 0))
        h = rng.uniform(0.22, 0.36) * s
        face = Vector((math.cos(a * 3), math.sin(a * 3), 0))
        pts = stem(g, base, base + face * 0.09 + UP * h * 0.9, 0.003, STEM, bend=(0, 0, h * 0.35), segs=4)
        for k in (2, 3, 4):
            q = pts[k]
            ax = (face * 0.4 - UP).normalized()
            x = ax.orthogonal().normalized()
            y = ax.cross(x)
            r1 = [g.vert(q + (x * math.cos(j * 1.2566) + y * math.sin(j * 1.2566)) * 0.006, c0) for j in range(5)]
            r2 = [g.vert(q + ax * 0.034 + (x * math.cos(j * 1.2566) + y * math.sin(j * 1.2566)) * 0.017,
                         jit(c1, rng)) for j in range(5)]
            for j in range(5):
                g.face((r1[j], r1[(j + 1) % 5], r2[(j + 1) % 5], r2[j]), 0)


SPECIES = dict(rose=sp_rose, peony=sp_peony, delph=sp_delphinium, fox=sp_foxglove, lupin=sp_lupin, daisy=sp_daisy,
               cone=sp_cone, allium=sp_allium, lavender=sp_lavender, tulip=sp_tulip, poppy=sp_poppy,
               geranium=sp_geranium, froth=sp_froth, grass=sp_grass, plume=sp_plume, fern=sp_fern, bluebell=sp_bluebell)

# 图集里的 16 格（品种, 颜色, 画框边长 m）
CARD_CELLS = [("rose", "红", 0.82), ("rose", "粉", 0.82), ("rose", "奶白", 0.82), ("peony", "粉", 0.82),
              ("delph", "蓝", 1.65), ("fox", "玫红", 1.45), ("lupin", "紫", 1.05), ("cone", "玫红", 0.95),
              ("cone", "黄", 0.95), ("daisy", "白", 0.72), ("allium", "紫", 1.2), ("lavender", "紫", 0.74),
              ("tulip", "红", 0.66), ("tulip", "黄", 0.66), ("poppy", "红", 0.72), ("plume", "", 1.55)]
# 没在图集里的品种，网页片借哪一格
CARD_ALIAS = {("delph", "紫"): 4, ("delph", "白"): 4, ("fox", "奶白"): 5, ("fox", "粉"): 5, ("lupin", "玫红"): 6,
              ("lupin", "粉"): 6, ("lupin", "黄"): 8, ("daisy", "黄"): 8, ("peony", "白"): 2, ("tulip", "粉"): 12,
              ("tulip", "紫"): 12, ("poppy", "蓝"): 4, ("geranium", "淡紫"): 11, ("geranium", "玫红"): 1,
              ("froth", "白"): 9, ("froth", "黄"): 9, ("froth", "粉"): 1, ("grass", ""): 15, ("fern", ""): 15,
              ("bluebell", "蓝"): 11, ("rose", "杏"): 3, ("cone", "橙"): 8, ("allium", "淡紫"): 10,
              ("peony", "红"): 0, ("peony", "奶白"): 2}


def card_index(sp, cw):
    for i, (s, c, _) in enumerate(CARD_CELLS):
        if s == sp and c == cw:
            return i
    return CARD_ALIAS.get((sp, cw), 9)


# =========================================================================== 材质
def vc_material(name, rough, trans, spec=0.3):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "Col"
    nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(a.outputs["Color"], tr.inputs["Color"])
    mx = nt.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = trans
    nt.links.new(b.outputs[0], mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = False
    return m


def mats():
    return [vc_material("SITE_C_花瓣", 0.55, 0.30, 0.25), vc_material("SITE_C_花叶", 0.50, 0.22, 0.35)]


def clump_mesh(name, sp, cw, seed, s=1.0):
    rng = random.Random(seed)
    g = G()
    SPECIES[sp](g, (0, 0, 0), rng, cw, s) if cw else SPECIES[sp](g, (0, 0, 0), rng, s=s)
    return g.mesh(name, mats())


def patch_mesh(name, items, seed):
    """items = [(品种, 颜色, x, y, 缩放)]：几丛合成一块花毯，当一个实例用。"""
    rng = random.Random(seed)
    g = G()
    for (sp, cw, x, y, s) in items:
        if cw:
            SPECIES[sp](g, (x, y, 0), rng, cw, s)
        else:
            SPECIES[sp](g, (x, y, 0), rng, s=s)
    return g.mesh(name, mats())


def meadow_mesh(name, seed, R, grass_n, flowers):
    """野花草甸：稀一点的草丛 + 零星罂粟、矢车菊、雏菊、黄花。"""
    rng = random.Random(seed)
    g = G()
    for i in range(grass_n):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * R
        sp_grass(g, (math.cos(a) * r, math.sin(a) * r, 0), rng, s=rng.uniform(0.7, 1.15), n=26)
    for (sp, cw, n) in flowers:
        for i in range(n):
            a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * R
            o = Vector((math.cos(a) * r, math.sin(a) * r, 0))
            c0, c1 = pal(cw)
            for k in range(rng.randint(3, 6)):
                q = o + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0.2, 0.48)))
                stem(g, Vector((q.x, q.y, 0)), q, 0.003, STEM, segs=2)
                if sp == "poppy":
                    ax = (UP + rdir(rng) * 0.5).normalized()
                    x = ax.orthogonal().normalized()
                    y = ax.cross(x)
                    for j in range(4):
                        t = 1.5708 * j
                        rad = x * math.cos(t) + y * math.sin(t)
                        petal(g, q, rad + ax * 0.55, ax - rad * 0.55, 0.05, 0.065, 0.22, 0.6, c0, c1, rng, nl=3)
                    dome(g, q, ax, 0.011, 0.01, lin("#15110A"), rng, sides=5)
                else:
                    _daisy_head(g, q, UP + rdir(rng) * 0.4, 0.030, 10, 0.12, c0, c1, lin("#E3A400"), 0.011, 0.009, rng)
    return g.mesh(name, mats())


# =========================================================================== 网页贴图片：渲图集、建薄片
def render_cards(objs_sizes, out_path, cols, rows, cw, ch, work):
    """objs_sizes = [(网格, 画框宽 m, 画框高 m)]；每个正面正交渲一张透明图，拼成 cols×rows 图集。"""
    old = bpy.context.window.scene
    sc = bpy.data.scenes.new("_cards")
    bpy.context.window.scene = sc
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = cw, ch
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    wd = bpy.data.worlds.new("_cardw")
    wd.use_nodes = True
    bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1)
    bg.inputs["Strength"].default_value = 0.75
    sc.world = wd
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 2.6
    sun.data.color = (1.0, 0.95, 0.86)
    sun.rotation_euler = (math.radians(42), 0, math.radians(-28))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    atlas = np.zeros((rows * ch, cols * cw, 4), np.float32)
    for i, (me, w, h) in enumerate(objs_sizes):
        o = bpy.data.objects.new("_c", me)
        sc.collection.objects.link(o)
        cam.data.ortho_scale = max(w, h)
        cam.location = (0, -40, h / 2 - 0.02)
        cam.rotation_euler = (math.radians(90), 0, 0)
        cam.data.clip_end = 100
        p = os.path.join(work, "_card_%02d.png" % i)
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
        img = bpy.data.images.load(p)
        a = np.empty(cw * ch * 4, np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(ch, cw, 4)
        bpy.data.images.remove(img)
        os.remove(p)
        a[:2, :, 3] = 0
        a[-2:, :, 3] = 0
        a[:, :2, 3] = 0
        a[:, -2:, 3] = 0
        # 透明处的颜色填平均色，缩小贴图时边上不发黑
        m = a[..., 3] > 0.3
        if m.any():
            mean = a[..., :3][m].mean(axis=0)
            a[..., :3][a[..., 3] < 0.05] = mean
        r, c = divmod(i, cols)
        atlas[(rows - 1 - r) * ch:(rows - r) * ch, c * cw:(c + 1) * cw] = a
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.window.scene = old
    bpy.data.scenes.remove(sc)
    img = bpy.data.images.new(os.path.basename(out_path), cols * cw, rows * ch, alpha=True)
    img.pixels.foreach_set(atlas.ravel())
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def card_material(name, path, cutoff=0.4):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    tx.extension = "CLIP"
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = cutoff
    nt.links.new(tx.outputs["Alpha"], gt.inputs[0])
    nt.links.new(gt.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Specular IOR Level"].default_value = 0.05
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    m.use_backface_culling = False
    return m


def cards_mesh(name, items, cols, rows, m, planes=2, seed=0):
    """items = [(格号, x, y, z, 宽, 高, 转角)]，每个几张交叉竖片；法线朝上，受光像地面不发黑。"""
    rng = random.Random(seed)
    verts, faces, uvs = [], [], []
    for (cell, x, y, z, w, h, rot) in items:
        r, c = divmod(cell, cols)
        u0, u1 = (c + 0.004) / cols, (c + 0.996) / cols
        v0, v1 = (rows - 1 - r + 0.002) / rows, (rows - r - 0.002) / rows
        a0 = rot + rng.uniform(-0.3, 0.3)
        for k in range(planes):
            a = a0 + math.pi * k / planes
            dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
            n = len(verts)
            verts += [(x - dx, y - dy, z), (x + dx, y + dy, z), (x + dx, y + dy, z + h), (x - dx, y - dy, z + h)]
            faces.append((n, n + 1, n + 2, n + 3))
            uvs += [u0, v0, u1, v0, u1, v1, u0, v1]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array(uvs, np.float32))
    me.materials.append(m)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.update()
    me.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(verts))
    return me


# =========================================================================== 自己做的两种树：云杉、垂柳
def spruce_mesh(name, seed, H, bark):
    rng = random.Random(seed)
    g = G()
    trunk = lin("#4A3322")
    stem(g, (0, 0, 0), (0, 0, H - 0.3), H * 0.026, trunk, sides=8, segs=5, mi=1, r1=0.02)
    z = H * 0.09
    lvl = 0
    while z < H - 0.25:
        R = (H - z) * 0.30 + 0.12
        n = 9 if z < H * 0.6 else 6
        for i in range(n):
            a = 2 * math.pi * i / n + lvl * 0.73 + rng.uniform(-0.2, 0.2)
            out = Vector((math.cos(a), math.sin(a), 0))
            p0 = Vector((0, 0, z + rng.uniform(-0.08, 0.08)))
            p2 = p0 + out * R * rng.uniform(0.85, 1.1) - UP * R * 0.28
            p1 = p0 + out * R * 0.55 + UP * R * 0.04
            prev = p0
            steps = max(3, int(R / 0.2))
            side = out.cross(UP)
            for k in range(1, steps + 1):
                t = k / steps
                p = p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t ** 2
                fwd = (p - prev).normalized()
                col = mix(lin("#17391F"), lin("#4C7A49"), t * 0.7 + rng.uniform(-0.15, 0.25))
                wl = (0.55 - 0.25 * t) * min(1.0, 0.6 + R * 0.25)
                for sg in (-1, 1):
                    leaf(g, p, side * sg * 0.8 + fwd * 0.75 - UP * 0.15, UP, wl, wl * 0.48, 0.35, col, rng, nl=2)
                leaf(g, p, fwd, UP, wl * 1.1, wl * 0.48, 0.2, col, rng, nl=2)
                leaf(g, p, fwd * 0.4 - UP, out, wl * 0.8, wl * 0.4, 0.2, mix(col, trunk, 0.15), rng, nl=2)
                prev = p
        z += 0.19 + (H - z) * 0.016
        lvl += 1
    for i in range(14):
        leaf(g, (0, 0, H - 0.35), rdir(rng, 0.6, 2.5), UP, 0.3, 0.07, 0.1, lin("#3F6B3C"), rng, nl=2)
    return g.mesh(name, mats())


def willow_mesh(name, seed, H, bark):
    rng = random.Random(seed)
    g = G()
    trunk = lin("#5C4A33")
    stem(g, (0, 0, 0), (0.15, 0.1, H * 0.45), H * 0.030, trunk, bend=(0.2, -0.1, 0), sides=10, segs=6, mi=1,
         r1=H * 0.018)
    fork = Vector((0.15, 0.1, H * 0.45))
    for b in range(11):
        a = 2 * math.pi * b / 11 + rng.uniform(-0.2, 0.2)
        out = Vector((math.cos(a), math.sin(a), 0))
        R = H * rng.uniform(0.28, 0.48)
        end = out * R + UP * H * rng.uniform(0.70, 0.9)
        pts = stem(g, fork, end, H * 0.012, trunk, bend=(out.x * 0.3, out.y * 0.3, H * 0.22), sides=5, segs=8, mi=1,
                   r1=0.015)
        for s_ in range(24):
            k = rng.uniform(2.0, 7.999)
            p = pts[int(k)].lerp(pts[int(k) + 1], k - int(k))
            p = p + Vector((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(-0.1, 0.25)))
            low = max(2.35, p.z - rng.uniform(1.2, 3.4))
            if p.z - low < 0.4:
                continue
            tip = Vector((p.x + out.x * 0.25, p.y + out.y * 0.25, low))
            sp = stem(g, p, tip, 0.006, lin("#8A8B3A"), bend=(out.x * 0.35, out.y * 0.35, 0.1), segs=3, mi=1)
            col = mix(lin("#5E8A2C"), lin("#A8BE4E"), rng.random())
            nleaf = int((p.z - low) / 0.12)
            for j in range(nleaf):
                t = (j + 0.5) / nleaf * 2.999
                q = sp[int(t)].lerp(sp[int(t) + 1], t - int(t))
                leaf(g, q, rdir(rng, -2.2, -0.4), out, 0.27, 0.055, 0.15, col, rng, nl=2)
                leaf(g, q, rdir(rng, -1.6, 0.0), out, 0.22, 0.05, 0.15, col, rng, nl=2)
    return g.mesh(name, mats())

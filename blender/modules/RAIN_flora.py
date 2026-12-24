# -*- coding: utf-8 -*-
"""
RAIN_flora.py —— 雨林房花草原型（程序建模 + 顶点色，不带贴图）。
每个原型是一个网格：原点在根部中心、+Z 朝上、花头最高处约 = 返回的高度 H。lod=0 桌面，lod=1 手机。
材质两个：花叶（顶点色）、发光（常数色自发光）。面的 material_index 0 / 1。
"""
import math
import random

import bpy
from mathutils import Vector, Matrix

UP = Vector((0, 0, 1))


def lin(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (out[0], out[1], out[2], 1.0)


def mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(4))


class Geo:
    def __init__(self):
        self.v, self.c, self.f, self.m = [], [], [], []

    def vert(self, p, col):
        self.v.append(tuple(p))
        self.c.append(col)
        return len(self.v) - 1

    def face(self, idx, mi=0):
        self.f.append(tuple(idx))
        self.m.append(mi)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def mesh(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        att = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        flat = []
        for c in self.c:
            flat.extend(c)
        att.data.foreach_set("color", flat)
        me.color_attributes.active_color = att
        for m in mats:
            me.materials.append(m)
        for p, mi in zip(me.polygons, self.m):
            p.material_index = mi
            p.use_smooth = True
        return me


# --------------------------------------------------------------------------- 基本件
def side(az):
    return Vector((-math.sin(az), math.cos(az), 0))


def fwd(az, pitch):
    return Vector((math.cos(az) * math.cos(pitch), math.sin(az) * math.cos(pitch), math.sin(pitch)))


def blade(g, base, az, pitch, length, width, c_mid, c_edge, droop=0.35, seg=3, fold=0.22, c_tip=None, w0=0.12, shape=0.7):
    """叶片/长瓣：沿中脉 seg 段，每段 左-中-右 三点（中脉略低、颜色另给），末端收成一点。"""
    base = Vector(base)
    d, s = fwd(az, pitch), side(az)
    rows = []
    for k in range(seg + 1):
        t = k / seg
        p = base + d * (length * t) + UP * (-droop * length * t * t)
        w = width * 0.5 * max(math.sin(math.pi * min(0.95, t * 0.9 + 0.05)) ** shape, w0 if k == 0 else 0.0)
        tc = c_tip if c_tip else c_edge
        ce, cm = mix(c_edge, tc, t * t), mix(c_mid, tc, t * t * 0.7)
        if k == seg:
            rows.append((g.vert(p, tc),))
        else:
            nz = UP * (fold * w)
            rows.append((g.vert(p + s * w + nz, ce), g.vert(p, cm), g.vert(p - s * w + nz, ce)))
    for k in range(seg):
        a, b = rows[k], rows[k + 1]
        if len(b) == 3:
            g.face((a[0], a[1], b[1], b[0]))
            g.face((a[1], a[2], b[2], b[1]))
        else:
            g.face((a[0], a[1], b[0]))
            g.face((a[1], a[2], b[0]))


def fan(g, center, u, v, outline, c_center, c_rim, lift=0.0, mi=0):
    """扇面：中心点 + 轮廓点（局部 u,v 平面，单位米），lift = 轮廓相对中心抬高。"""
    n = u.cross(v).normalized()
    c0 = g.vert(center, c_center)
    ids = [g.vert(center + u * x + v * y + n * lift, c_rim) for x, y in outline]
    for i in range(len(ids)):
        g.face((c0, ids[i], ids[(i + 1) % len(ids)]), mi)


def frame_of(normal_az, tilt):
    """花面坐标系：法线朝上偏向 az 方向倾 tilt。返回 (u, v, n)，v 指向倾斜方向。"""
    n = Vector((math.cos(normal_az) * math.sin(tilt), math.sin(normal_az) * math.sin(tilt), math.cos(tilt)))
    v = Vector((math.cos(normal_az), math.sin(normal_az), 0))
    v = (v - n * v.dot(n)).normalized()
    u = v.cross(n).normalized()
    return u, v, n


def petal_outline(ang, length, width, lod, round_=False):
    """花瓣轮廓（从花心向 ang 方向长 length、宽 width）。返回局部 (x,y) 点列（不含花心）。"""
    c, s = math.cos(ang), math.sin(ang)
    pts = [(0.55, -0.5), (0.95, -0.28), (1.0, 0.28), (0.55, 0.5)] if lod == 0 else [(0.7, -0.45), (0.7, 0.45)]
    if lod == 1:
        pts = [(0.62, -0.5), (1.0, 0.0), (0.62, 0.5)]
    if round_:
        pts = [(0.45, -0.42), (0.80, -0.52), (1.0, -0.22), (0.95, 0.0), (1.0, 0.22), (0.80, 0.52), (0.45, 0.42)] if lod == 0 else [(0.6, -0.5), (1.0, -0.2), (1.0, 0.2), (0.6, 0.5)]
    return [(c * px * length - s * py * width, s * px * length + c * py * width) for px, py in pts]


def petal(g, center, u, v, ang, length, width, c_in, c_out, cup, lod, round_=False):
    n = u.cross(v).normalized()
    c0 = g.vert(center, c_in)
    out = petal_outline(ang, length, width, lod, round_)
    ids = []
    for i, (x, y) in enumerate(out):
        r = math.hypot(x, y) / max(length, 1e-6)
        ids.append(g.vert(center + u * x + v * y + n * (cup * length * r * r), mix(c_in, c_out, min(1.0, r))))
    for i in range(len(ids) - 1):
        g.face((c0, ids[i], ids[i + 1]))


def stick(g, p0, p1, r, col, sides=3, r1=None):
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a).normalized()
    r1 = r if r1 is None else r1
    lo, hi = [], []
    for k in range(sides):
        an = 2 * math.pi * k / sides
        off = a * math.cos(an) + b * math.sin(an)
        lo.append(g.vert(p0 + off * r, col))
        hi.append(g.vert(p1 + off * r1, col))
    for k in range(sides):
        k2 = (k + 1) % sides
        g.face((lo[k], lo[k2], hi[k2], hi[k]))


def dome(g, center, r, h, col, col_top, sides=6, mi=0):
    top = g.vert(Vector(center) + UP * h, col_top)
    ids = [g.vert(Vector(center) + Vector((r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), 0)), col)
           for k in range(sides)]
    for k in range(sides):
        g.face((ids[k], ids[(k + 1) % sides], top), mi)


def heart_leaf(g, base, az, pitch, size, c_center, c_rim, lod):
    """心形大叶（彩叶芋/红掌叶）：叶柄点在凹口，叶尖朝 az。"""
    d, s = fwd(az, pitch), side(az)
    if lod == 0:
        pts = [(0.02, 0), (-0.18, 0.22), (-0.12, 0.45), (0.18, 0.52), (0.55, 0.40), (1.0, 0.0),
               (0.55, -0.40), (0.18, -0.52), (-0.12, -0.45), (-0.18, -0.22)]
    else:
        pts = [(-0.15, 0.3), (0.3, 0.5), (1.0, 0.0), (0.3, -0.5), (-0.15, -0.3)]
    base = Vector(base)
    c0 = g.vert(base + d * (size * 0.3) + UP * (size * 0.02), c_center)
    ids = [g.vert(base + d * (size * x) + s * (size * y) + UP * (size * (0.06 * abs(y) - 0.12 * max(0, x - 0.3) ** 2)), c_rim)
           for x, y in pts]
    for i in range(len(ids)):
        g.face((c0, ids[i], ids[(i + 1) % len(ids)]))


GREEN_D, GREEN_M, GREEN_L, GREEN_Y = lin("#1E5B25"), lin("#2F8A34"), lin("#6CC043"), lin("#A5D23F")
TEAL = lin("#1F7A5A")


def under_leaves(g, rng, n, length, width, z, lod, cols=((GREEN_M, GREEN_D), (GREEN_L, GREEN_M), (TEAL, GREEN_D))):
    for k in range(n):
        az = 2 * math.pi * k / n + rng.uniform(-0.3, 0.3)
        cm, ce = cols[k % len(cols)]
        blade(g, (0, 0, z + rng.uniform(-0.02, 0.02)), az, rng.uniform(0.25, 0.6), length * rng.uniform(0.8, 1.15),
              width * rng.uniform(0.85, 1.15), cm, ce, droop=0.42, seg=2 if lod == 0 else 1, fold=0.25,
              w0=0.12 if lod == 0 else 0.85)


def lv(g, base, az, pitch, length, width, cm, ce, lod, droop=0.4, **kw):
    """普通叶/长瓣：桌面 2 段（6 三角），手机 1 段（2 三角）。"""
    blade(g, base, az, pitch, length, width, cm, ce, droop=droop, seg=2 if lod == 0 else 1,
          w0=0.12 if lod == 0 else 0.85, **kw)


# --------------------------------------------------------------------------- 花
def hibiscus_head(g, c, r, col, az, tilt, lod):
    u, v, n = frame_of(az, tilt)
    core = mix(col, lin("#4A000C"), 0.6)
    for k in range(5):
        ang = 2 * math.pi * k / 5
        cen = c + n * (0.002 * (k % 2))
        if lod == 0:
            out = [(0.55, -0.62), (1.0, -0.36), (1.0, 0.36), (0.55, 0.62)]
        else:
            out = [(0.9, -0.55), (0.9, 0.55)]
        ca, sa = math.cos(ang), math.sin(ang)
        c0 = g.vert(cen, core)
        ids = [g.vert(cen + u * (r * (ca * x - sa * y)) + v * (r * (sa * x + ca * y)) + n * (0.28 * r * x * x), col) for x, y in out]
        for i in range(len(ids) - 1):
            g.face((c0, ids[i], ids[i + 1]))
    if lod == 0:
        stick(g, c, c + n * (r * 0.95), r * 0.08, lin("#FFCF10"), 3)
        dome(g, c + n * (r * 0.95), r * 0.16, r * 0.12, lin("#FFE45C"), lin("#FFF3B0"), 4)


def p_hibiscus(g, rng, lod, col="#F0242E"):
    under_leaves(g, rng, 6 if lod == 0 else 3, 0.17, 0.095, 0.13, lod)
    heads = [(Vector((0.055, 0.035, 0.27)), 0.095), (Vector((-0.08, -0.05, 0.22)), 0.078)]
    for p, r in heads:
        if lod == 0:
            stick(g, (p.x * 0.3, p.y * 0.3, -0.12), p, 0.006, GREEN_D, 3)
        hibiscus_head(g, p, r, lin(col), math.atan2(p.y, p.x) + rng.uniform(-0.3, 0.3), 0.3, lod)
    return 0.29


def orchid_head(g, c, r, col, lip, az, tilt, lod):
    u, v, n = frame_of(az, tilt)
    if lod == 1:
        pts = [(math.cos(math.radians(a)) * r * 1.15, math.sin(math.radians(a)) * r * 1.15) for a in (90, 178, 242, 298, 2)]
        fan(g, c, u, v, pts, lip, col, lift=r * 0.1)
        return
    white = mix(col, lin("#FFFFFF"), 0.45)
    spec = [(90, 1.0, 0.8), (175, 1.12, 1.15), (5, 1.12, 1.15), (240, 0.92, 0.66), (300, 0.92, 0.66)]
    for i, (a, l, w) in enumerate(spec):
        petal(g, c, u, v, math.radians(a), r * l, r * w, white if i in (1, 2) else col, col, 0.12, 1)
    petal(g, c + n * 0.008, u, v, math.radians(270), r * 0.8, r * 0.62, lin("#FFD21F"), lip, 0.55, 1)


def p_orchid(g, rng, lod, col="#F27BC8", lip="#B0106E"):
    for k in range(3 if lod == 0 else 2):
        az = 2 * math.pi * k / 3 + rng.uniform(-0.3, 0.3)
        lv(g, (0, 0, 0.05), az, 0.35, 0.19, 0.095, GREEN_M, GREEN_D, lod, droop=0.3)
    for sp in range(2):
        az = sp * math.pi + rng.uniform(-0.5, 0.5)
        prev = Vector((0, 0, -0.1))
        nb = 3 if lod == 0 else 2
        for k in range(nb):
            t = (k + 1) / nb
            p = Vector((math.cos(az) * 0.17 * t, math.sin(az) * 0.17 * t, 0.17 + 0.13 * math.sin(math.pi * (0.25 + 0.6 * t))))
            if lod == 0:
                stick(g, prev, p, 0.0035, lin("#4E6B2A"), 3)
            prev = p
            orchid_head(g, p + UP * 0.012, 0.056, lin(col), lin(lip), az + rng.uniform(-0.8, 0.8), 0.45, lod)
    return 0.33


def anthurium_head(g, c, r, col, az, tilt, lod):
    u, v, n = frame_of(az, tilt)
    pts = [(0, -1.25), (0.95, -0.1), (0.9, 0.62), (0.45, 0.92), (0.0, 0.55), (-0.45, 0.92), (-0.9, 0.62), (-0.95, -0.1)]
    if lod == 1:
        pts = [(0, -1.25), (0.95, 0.45), (0, 0.65), (-0.95, 0.45)]
    fan(g, c, u, v, [(x * r, y * r) for x, y in pts], mix(col, lin("#FFFFFF"), 0.18), col, lift=r * 0.12)
    if lod == 0:
        base = c + n * 0.004 + v * (r * 0.15)
        stick(g, base, base + n * (r * 0.7) - v * (r * 0.45), r * 0.11, lin("#FFE14A"), 3, r1=r * 0.05)


def p_anthurium(g, rng, lod, col="#D80F22"):
    for k in range(4 if lod == 0 else 2):
        az = 2 * math.pi * k / 4 + rng.uniform(-0.3, 0.3)
        heart_leaf(g, (math.cos(az) * 0.04, math.sin(az) * 0.04, 0.13 + rng.uniform(-0.03, 0.03)), az, 0.15, 0.16,
                   GREEN_M, GREEN_D, 1)
    for k in range(4 if lod == 0 else 3):
        az = 2 * math.pi * k / 4 + 0.6 + rng.uniform(-0.3, 0.3)
        p = Vector((math.cos(az) * 0.09, math.sin(az) * 0.09, 0.22 + 0.05 * (k % 3) / 2))
        if lod == 0:
            stick(g, (0, 0, -0.1), p, 0.004, GREEN_D, 3)
        anthurium_head(g, p, 0.062, lin(col), az, 0.35, lod)
    return 0.29


def p_bromeliad(g, rng, lod, c_in="#E3142A", spike="#FFC300"):
    ci = lin(c_in)
    n1 = 9 if lod == 0 else 6
    for k in range(n1):
        az = 2 * math.pi * k / n1 + rng.uniform(-0.15, 0.15)
        lv(g, (0, 0, 0.09), az, 0.50, 0.22 * rng.uniform(0.9, 1.1), 0.058, GREEN_L, GREEN_M, lod, droop=0.55, c_tip=GREEN_Y)
    n2 = 7 if lod == 0 else 5
    for k in range(n2):
        az = 2 * math.pi * k / n2 + 0.3
        lv(g, (0, 0, 0.12), az, 0.80, 0.15, 0.058, ci, ci, lod, droop=0.40, c_tip=mix(ci, lin("#FF9A1F"), 0.55))
    if lod == 0:
        for k in range(3):
            az = 2 * math.pi * k / 3
            lv(g, (0, 0, 0.15), az, 1.25, 0.11, 0.030, lin(spike), lin("#FF7A00"), lod, droop=0.12)
        stick(g, (0, 0, -0.12), (0, 0, 0.11), 0.02, GREEN_D, 3)
    return 0.26


def p_bird(g, rng, lod):
    """天堂鸟。"""
    for k in range(4 if lod == 0 else 3):
        az = 2 * math.pi * k / 4 + rng.uniform(-0.3, 0.3)
        lv(g, (0, 0, 0.02), az, 0.95, 0.25, 0.10, TEAL, GREEN_D, lod, droop=0.45)
    for h, (dx, dy, z) in enumerate([(0.07, 0.04, 0.29), (-0.08, -0.05, 0.25)]):
        az = math.atan2(dy, dx) + h * 0.6
        head = Vector((dx, dy, z))
        if lod == 0:
            stick(g, (dx * 0.2, dy * 0.2, -0.1), head - Vector((0, 0, 0.02)), 0.006, GREEN_D, 3)
            lv(g, head - fwd(az, 0) * 0.05, az, 0.05, 0.17, 0.05, lin("#7A9A32"), lin("#C2402E"), lod, droop=0.0,
               c_tip=lin("#E0552A"))
        for k in range(4 if lod == 0 else 3):
            a2 = az + (k - (1.5 if lod == 0 else 1)) * 0.36
            lv(g, head, a2, 1.05 - 0.14 * abs(k - 1.5), 0.13, 0.038, lin("#FFA800"), lin("#FF6A00"), lod, droop=0.18,
               c_tip=lin("#FF4A00"))
        if lod == 0:
            lv(g, head + Vector((0, 0, 0.004)), az + 0.1, 0.45, 0.11, 0.026, lin("#2E55E0"), lin("#1C2F9E"), lod, droop=0.1)
    return 0.37


def p_heliconia(g, rng, lod):
    """赫蕉（蝎尾蕉）。"""
    for k in range(3 if lod == 0 else 2):
        az = 2 * math.pi * k / 3 + 0.4
        lv(g, (0, 0, 0.02), az, 0.8, 0.30, 0.13, GREEN_L, GREEN_D, lod, droop=0.55)
    for j in range(2):
        az0 = j * math.pi + 0.9 + rng.uniform(-0.3, 0.3)
        a = Vector((0, 0, -0.08))
        tip = Vector((math.cos(az0) * 0.14, math.sin(az0) * 0.14, 0.30))
        if lod == 0:
            stick(g, a, tip, 0.006, lin("#C22A1E"), 3)
        nb = 5 if lod == 0 else 3
        for k in range(nb):
            t = 0.35 + 0.65 * k / (nb - 1)
            p = a.lerp(tip, t)
            az = az0 + (math.pi / 2 if k % 2 else -math.pi / 2)
            lv(g, p, az, 0.45, 0.12 - 0.04 * (k / nb), 0.052, lin("#E2150A"), lin("#F03A0A"), lod, droop=0.0,
               c_tip=lin("#FFD000"), fold=0.55)
    return 0.34


def p_caladium(g, rng, lod, center="#FF5C8A", rim="#2E8B3A"):
    cc, cr = lin(center), lin(rim)
    n = 7 if lod == 0 else 4
    for k in range(n):
        az = 2 * math.pi * k / n + rng.uniform(-0.25, 0.25)
        rad = 0.03 + 0.06 * (k % 2)
        z = 0.17 + 0.05 * (k % 3) / 2
        if lod == 0:
            stick(g, (0, 0, -0.1), (math.cos(az) * rad, math.sin(az) * rad, z), 0.004, GREEN_D, 3)
        heart_leaf(g, (math.cos(az) * rad, math.sin(az) * rad, z), az, 0.22, 0.15 * rng.uniform(0.85, 1.15), cc, cr, lod)
    return 0.27


def daisy(g, c, r, col, eye, az, tilt, lod):
    u, v, n = frame_of(az, tilt)
    pts = []
    for k in range(5):
        a = 2 * math.pi * k / 5
        for da, rr in ([(-0.45, 0.98), (0.45, 0.98)] if lod == 0 else [(0.0, 1.05)]):
            pts.append((r * rr * math.cos(a + da * 0.62), r * rr * math.sin(a + da * 0.62)))
        if lod == 1:
            pts.append((r * 0.5 * math.cos(a + 0.63), r * 0.5 * math.sin(a + 0.63)))
    fan(g, c, u, v, pts, mix(col, eye, 0.35), col, lift=r * 0.15)
    if lod == 0:
        dome(g, c + n * 0.002, r * 0.3, r * 0.28, eye, mix(eye, lin("#FFFFFF"), 0.3), 4)


def p_daisies(g, rng, lod, cols=("#FFD400", "#FFFFFF", "#FF7A00"), eye="#E86A00"):
    under_leaves(g, rng, 4 if lod == 0 else 2, 0.15, 0.07, 0.09, lod)
    n = 7 if lod == 0 else 4
    for k in range(n):
        rad = 0.15 * math.sqrt((k + 0.3) / n)
        a = k * 2.39996
        p = Vector((rad * math.cos(a), rad * math.sin(a), 0.19 + rng.uniform(-0.015, 0.035)))
        if lod == 0 and k % 3 == 0:
            stick(g, (p.x * 0.5, p.y * 0.5, -0.05), p, 0.003, GREEN_D, 3)
        daisy(g, p, (0.058 if lod == 0 else 0.070) * rng.uniform(0.85, 1.15), lin(cols[k % len(cols)]),
              lin(eye if cols[k % len(cols)] != "#FFDD10" else "#A33A00"), a, 0.25, lod)
    return 0.23


def p_mushroom(g, rng, lod, cap="#E0261C", dots=True):
    for k in range(3 if lod == 0 else 2):
        az = 2 * math.pi * k / 3
        lv(g, (0, 0, 0.0), az, 0.55, 0.15, 0.06, GREEN_L, GREEN_M, lod, droop=0.5)
    spec = [(0.03, 0.02, 0.21, 0.082), (-0.09, 0.05, 0.15, 0.056), (0.06, -0.09, 0.12, 0.046)]
    cc = lin(cap)
    for i, (x, y, h, r) in enumerate(spec[: 3 if lod == 0 else 2]):
        sides = 6 if lod == 0 else 5
        stick(g, (x, y, -0.08), (x, y, h), r * 0.28, lin("#F4ECD8"), 4 if lod == 0 else 3, r1=r * 0.2)
        top = g.vert((x, y, h + r * 0.75), mix(cc, lin("#FFFFFF"), 0.08))
        mid = [g.vert((x + r * 0.72 * math.cos(2 * math.pi * k / sides), y + r * 0.72 * math.sin(2 * math.pi * k / sides),
                       h + r * 0.52), cc) for k in range(sides)]
        rim = [g.vert((x + r * math.cos(2 * math.pi * k / sides), y + r * math.sin(2 * math.pi * k / sides), h + r * 0.08),
                      mix(cc, lin("#7A0E08"), 0.25)) for k in range(sides)]
        for k in range(sides):
            k2 = (k + 1) % sides
            g.face((mid[k], mid[k2], top))
            g.face((rim[k], rim[k2], mid[k2], mid[k]))
        if dots and lod == 0:
            for d in range(3):
                a = d * 2.1 + i
                rr = r * (0.15 if d == 0 else 0.5)
                zz = h + r * 0.75 - (r * 0.23) * min(1.0, rr / (r * 0.72)) + 0.006
                cx, cy = x + rr * math.cos(a), y + rr * math.sin(a)
                q = r * 0.17
                g.face([g.vert((cx + q * math.cos(2 * math.pi * j / 3), cy + q * math.sin(2 * math.pi * j / 3), zz),
                               lin("#FFF8E8")) for j in range(3)])
    return 0.27


def p_glow(g, rng, lod, col="#56F0E6"):
    """会发光的小花：花瓣走发光材质（material_index 1）。"""
    under_leaves(g, rng, 3 if lod == 0 else 1, 0.15, 0.065, 0.08, lod, cols=((TEAL, GREEN_D),))
    n = 8 if lod == 0 else 5
    for k in range(n):
        a = k * 2.39996
        rad = 0.14 * math.sqrt((k + 0.4) / n)
        p = Vector((rad * math.cos(a), rad * math.sin(a), 0.19 + rng.uniform(0, 0.06)))
        if lod == 0:
            stick(g, (p.x * 0.4, p.y * 0.4, -0.08), p, 0.0028, lin("#2D6A52"), 3)
        u, v, nn = frame_of(a, 0.35)
        pts = []
        for j in range(5):
            aa = 2 * math.pi * j / 5
            pts.append((0.030 * math.cos(aa), 0.030 * math.sin(aa)))
            if lod == 0:
                pts.append((0.016 * math.cos(aa + 0.63), 0.016 * math.sin(aa + 0.63)))
        fan(g, p, u, v, pts, lin(col), lin(col), lift=0.012, mi=1)
    return 0.26


def p_fern(g, rng, lod):
    nf = 6 if lod == 0 else 4
    for k in range(nf):
        az = 2 * math.pi * k / nf + rng.uniform(-0.25, 0.25)
        L = rng.uniform(0.25, 0.34)
        pitch = rng.uniform(0.55, 0.95)
        d, s = fwd(az, pitch), side(az)
        col = mix(GREEN_M, GREEN_Y, rng.random() * 0.5)
        nl = 6 if lod == 0 else 3
        pts = [Vector((0, 0, 0.05)) + d * (L * i / nl) + UP * (-0.55 * L * (i / nl) ** 2) for i in range(nl + 1)]
        for i in range(nl):
            t = (i + 0.5) / nl
            p = (pts[i] + pts[i + 1]) / 2
            w = 0.075 * math.sin(math.pi * (0.12 + 0.82 * t))
            for sg in (1, -1):
                a = g.vert(pts[i], GREEN_D)
                b = g.vert(p + s * (sg * w) + d * 0.025, col)
                c = g.vert(pts[i + 1], GREEN_M)
                g.face((a, b, c) if sg < 0 else (c, b, a))
    return 0.24


def p_monstera(g, rng, lod):
    n = 4 if lod == 0 else 3
    for k in range(n):
        az = 2 * math.pi * k / n + rng.uniform(-0.3, 0.3)
        base = Vector((math.cos(az) * 0.05, math.sin(az) * 0.05, 0.19 + 0.04 * (k % 2)))
        if lod == 0:
            stick(g, (0, 0, -0.1), base, 0.006, GREEN_D, 3)
        d, s = fwd(az, 0.12), side(az)
        size = 0.21 * rng.uniform(0.85, 1.15)
        if lod == 0:
            pts = [(0, 0.05), (-0.1, 0.35), (0.2, 0.52), (0.30, 0.22), (0.38, 0.54), (0.55, 0.45), (0.56, 0.18),
                   (0.68, 0.42), (0.86, 0.24), (1.0, 0.0), (0.86, -0.24), (0.68, -0.42), (0.56, -0.18), (0.55, -0.45),
                   (0.38, -0.54), (0.30, -0.22), (0.2, -0.52), (-0.1, -0.35), (0, -0.05)]
        else:
            pts = [(-0.05, 0.3), (0.45, 0.5), (1.0, 0.0), (0.45, -0.5), (-0.05, -0.3)]
        col = mix(GREEN_M, TEAL, rng.random())
        c0 = g.vert(base + d * size * 0.45, mix(col, GREEN_L, 0.5))
        ids = [g.vert(base + d * (size * x) + s * (size * y) - UP * (size * 0.18 * x * x), col) for x, y in pts]
        for i in range(len(ids)):
            g.face((c0, ids[i], ids[(i + 1) % len(ids)]))
    return 0.25


def p_ground(g, rng, lod):
    """地被：一丛小叶 + 几点小花，垫在大花下面。"""
    n = 9 if lod == 0 else 5
    for k in range(n):
        a = k * 2.39996
        rad = 0.16 * math.sqrt((k + 0.3) / n)
        c = Vector((rad * math.cos(a), rad * math.sin(a), 0.06 + rng.uniform(-0.02, 0.05)))
        cm = mix(GREEN_L, GREEN_M, rng.random())
        lv(g, c, a + rng.uniform(-0.6, 0.6), rng.uniform(0.0, 0.5), 0.10, 0.075 if lod == 0 else 0.09, cm, GREEN_D, lod, droop=0.3)
    for k in range(4 if lod == 0 else 2):
        a = k * 2.6
        rad = 0.05 + 0.11 * rng.random()
        daisy(g, Vector((rad * math.cos(a), rad * math.sin(a), 0.13 + 0.03 * rng.random())), 0.032,
              lin(("#FFFFFF", "#FF3D9A", "#7B35F0", "#FFC800", "#FF2020")[k % 5]), lin("#FFB000"), a, 0.2, lod)
    return 0.15


def p_canopy(g, rng, lod):
    """树冠叶团：从中心向四周的一球大叶（天花板下看）。"""
    n = 16 if lod == 0 else 7
    for k in range(n):
        a = k * 2.39996
        zz = 0.16 * (1 - 2 * (k + 0.5) / n)
        rad = 0.20 * math.sqrt(max(0.05, 1 - (zz / 0.2) ** 2))
        c = Vector((rad * math.cos(a) * 0.55, rad * math.sin(a) * 0.55, zz + 0.12))
        cm = mix(mix(GREEN_D, GREEN_L, rng.random()), TEAL, rng.random() * 0.4)
        lv(g, c, a + rng.uniform(-0.5, 0.5), rng.uniform(-0.35, 0.3), 0.21, 0.12 if lod == 0 else 0.16, mix(cm, GREEN_Y, 0.25), cm, lod, droop=0.35)
    return 0.28


# key: (函数, 参数, 中文, 种子)
KINDS = {
    "hib_red": (p_hibiscus, dict(col="#D9000F"), "扶桑（红）"),
    "hib_orange": (p_hibiscus, dict(col="#FF5E00"), "扶桑（橙）"),
    "hib_pink": (p_hibiscus, dict(col="#F5067A"), "扶桑（粉）"),
    "orc_pink": (p_orchid, dict(col="#EE3FAE", lip="#8A0055"), "蝴蝶兰（粉）"),
    "orc_violet": (p_orchid, dict(col="#7B25E0", lip="#35006E"), "蝴蝶兰（紫）"),
    "orc_white": (p_orchid, dict(col="#FFF4F8", lip="#D4006C"), "蝴蝶兰（白）"),
    "ant_red": (p_anthurium, dict(col="#C80014"), "红掌"),
    "ant_pink": (p_anthurium, dict(col="#FF2F80"), "粉掌"),
    "brom_red": (p_bromeliad, dict(c_in="#D4001C"), "凤梨（红心）"),
    "brom_pink": (p_bromeliad, dict(c_in="#F0006E", spike="#FFB300"), "凤梨（粉心）"),
    "bird": (p_bird, {}, "天堂鸟"),
    "heli": (p_heliconia, {}, "赫蕉"),
    "cal_pink": (p_caladium, dict(center="#F5105A", rim="#1F7A2E"), "彩叶芋（粉）"),
    "cal_white": (p_caladium, dict(center="#FBF6EA", rim="#4AA046"), "彩叶芋（白）"),
    "daisy_y": (p_daisies, dict(cols=("#FFC800", "#FFDD10", "#FF6A00")), "小雏菊（黄）"),
    "daisy_w": (p_daisies, dict(cols=("#FFFFFF", "#9D6CFF", "#5A1FD6"), eye="#FFB000"), "小雏菊（白紫）"),
    "mush_red": (p_mushroom, dict(cap="#E0261C"), "红蘑菇"),
    "mush_orange": (p_mushroom, dict(cap="#F5921E"), "橙蘑菇"),
    "glow_cyan": (p_glow, dict(col="#56F0E6"), "发光小花（青）"),
    "glow_pink": (p_glow, dict(col="#FF7BF2"), "发光小花（粉）"),
    "fern": (p_fern, {}, "蕨"),
    "monstera": (p_monstera, {}, "龟背竹"),
    "ground": (p_ground, {}, "地被小花叶"),
    "canopy": (p_canopy, {}, "树冠叶团"),
}


def build(key, lod, mats, seed=None, name=None):
    """返回 (mesh, H)。mats = [花叶, 发光青, 发光粉]。"""
    fn, kw, _ = KINDS[key]
    rng = random.Random(seed if seed is not None else sum(map(ord, key)) * 31)
    g = Geo()
    H = fn(g, rng, lod, **kw)
    m = [mats[0], mats[2] if key == "glow_pink" else mats[1]]
    me = g.mesh(name or ("RAIN_花_%s_%d" % (key, lod)), m)
    return me, H

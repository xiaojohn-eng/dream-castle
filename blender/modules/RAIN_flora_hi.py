# -*- coding: utf-8 -*-
"""RAIN 雨林房的细花：弯花瓣、圆边、花心、花瓣深浅、叶脉。全部顶点色，无贴图。
高精版直接用这些网格；网页、手机版用它们正投影拍出来的透明贴片（RAIN_花卡.py）。"""
import math
import random

from mathutils import Vector

import RAIN_flora as F
from RAIN_flora import Geo, lin, mix, fwd, side, stick

UP = Vector((0, 0, 1))
GD, GM, GL, GY, TL = lin("#1C5424"), lin("#2F8A34"), lin("#6CC043"), lin("#A8D648"), lin("#1F7A5A")
WHITE = lin("#FFFFFF")


# 扫描叶图集 1024×512 里的区域（像素：x0, y0, 宽, 高）
SCAN = {"a": (0, 0, 512, 256), "b": (512, 0, 512, 256), "c": (512, 256, 512, 128)}


class GeoU(Geo):
    """在 Geo 上多记一套 UV（只有扫描叶的面用得到）。"""

    def __init__(self):
        super().__init__()
        self.uv = {}

    def mesh(self, name, mats):
        me = super().mesh(name, mats)
        if self.uv:
            lay = me.uv_layers.new(name="UVMap")
            for lp in me.loops:
                lay.data[lp.index].uv = self.uv.get(lp.vertex_index, (0.0, 0.0))
        return me


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def prof(v, tip):
    """宽度轮廓（0..1）。round=圆头花瓣，point=尖叶，heart=心形，strap=带状叶。"""
    if tip == "round":
        if v < 0.6:
            return 0.16 + 0.84 * smooth(v / 0.6)
        return max(0.04, math.sqrt(max(0.0, 1 - ((v - 0.6) / 0.4) ** 2)))
    if tip == "heart":
        if v < 0.3:
            return 0.80 + 0.20 * smooth(v / 0.3)
        t = (v - 0.3) / 0.7
        return max(0.02, (1 - t ** 1.6) * (1 - 0.12 * t))
    if tip == "strap":
        return max(0.03, (1 - v ** 3) * (0.75 + 0.25 * smooth(v * 3)))
    return max(0.03, math.sin(math.pi * min(0.985, 0.07 + 0.93 * v)) ** 0.75)


def blade(g, base, d, s, L, W, tip="round", cup=0.0, curl=0.0, ruffle=0.0, nu=6, nv=8, col=None, mi=0, notch=0.0, holes=False, scan=None):
    """一片弯的瓣/叶。d=伸出方向，s=横向。col(i, j, u, v)->颜色。cup=两边翘，curl=尖端翘(+)/垂(-)。"""
    base, d, s = Vector(base), Vector(d).normalized(), Vector(s).normalized()
    n = d.cross(s).normalized()
    rows = []
    for j in range(nv + 1):
        v = j / nv
        w = W * 0.5 * prof(v, tip)
        row = []
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            back = notch * L * abs(u) * (1 - v) ** 3
            p = base + d * (L * v - back) + s * (w * u) + n * (cup * w * u * u + curl * L * v * v + ruffle * W * v * math.sin(5.1 * u + 8.3 * v))
            k = g.vert(p, col(i - nu // 2, j, u, v))
            if scan:
                x0, y0, rw, rh = SCAN[scan]
                px = x0 + rw * (0.11 + 0.86 * v)
                py = y0 + rh * 0.5 - u * rh * 0.42 * prof(v, tip)
                g.uv[k] = (px / 1024.0, 1.0 - py / 512.0)
            row.append(k)
        rows.append(row)
    for j in range(nv):
        for i in range(nu):
            if holes and j in (2, 4, 6) and (i < 2 or i >= nu - 2):
                continue
            g.face((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]), mi)


def petal_col(c_base, c_mid, c_tip, vein=None, speck=None, seed=0):
    rng = random.Random(seed)

    def f(k, j, u, v):
        c = mix(c_base, c_mid, smooth(v / 0.45)) if v < 0.45 else mix(c_mid, c_tip, smooth((v - 0.45) / 0.55))
        if vein is not None:
            if k == 0 and v < 0.85:
                c = mix(c, vein, 0.55)
            elif abs(k) == 2 and 0.15 < v < 0.8:
                c = mix(c, vein, 0.30)
        if abs(u) > 0.95:
            c = mix(c, WHITE, 0.16)
        if speck is not None and 0.12 < v < 0.55 and rng.random() < 0.22:
            c = mix(c, speck, 0.7)
        return c
    return f


def leaf_col(c, c_vein, c_rim=None):
    def f(k, j, u, v):
        x = mix(c, GD, 0.45 * abs(u) if c_rim is None else 0.0)
        if c_rim is not None:
            x = mix(c, c_rim, smooth((max(abs(u), v) - 0.45) / 0.45))
        if k == 0:
            return mix(x, c_vein, 0.75)
        if (j - abs(k)) % 3 == 0 and abs(u) < 0.9:
            return mix(x, c_vein, 0.45)
        return x
    return f


def tint_col(c):
    """扫描叶上乘的颜色：照原来的绿调一点冷暖深浅，不把照片盖住。"""
    t = mix(WHITE, c, 0.45)
    k = 1.75

    def f(i, j, u, v):
        return (min(1.9, t[0] * k), min(1.9, t[1] * k), min(1.9, t[2] * k), 1.0)
    return f


def leaf(g, base, az, pitch, L, W, c=None, vein=None, droop=0.35, fold=0.30, tip="point", nu=6, nv=9, rim=None, notch=0.0, holes=False,
         ruffle=0.02, scan="a"):
    c = c or GM
    if scan and rim is None:
        blade(g, base, fwd(az, pitch), side(az), L, W, tip, cup=fold, curl=-droop, ruffle=ruffle, nu=nu, nv=nv, col=tint_col(c),
              mi=2, notch=notch, holes=holes, scan=scan)
        return
    blade(g, base, fwd(az, pitch), side(az), L, W, tip, cup=fold, curl=-droop, ruffle=ruffle, nu=nu, nv=nv,
          col=leaf_col(c, vein or mix(c, GY, 0.8), rim), notch=notch, holes=holes)


def blob(g, c, r, col, col_top=None, seg=8, rings=4, squash=1.0, mi=0, spot=None, rng=None):
    c = Vector(c)
    col_top = col_top or col
    rows = []
    for j in range(rings + 1):
        a = -math.pi / 2 + math.pi * j / rings
        row = []
        for i in range(seg):
            b = 2 * math.pi * i / seg
            cc = mix(col, col_top, (j / rings) ** 2)
            if spot is not None and j >= rings // 2 and rng.random() < 0.20:
                cc = spot
            row.append(g.vert(c + Vector((r * math.cos(a) * math.cos(b), r * math.cos(a) * math.sin(b), r * squash * math.sin(a))), cc))
        rows.append(row)
    for j in range(rings):
        for i in range(seg):
            k = (i + 1) % seg
            g.face((rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]), mi)


def curve(g, pts, r0, r1, col, sides=5):
    n = len(pts)
    for i in range(n - 1):
        stick(g, pts[i], pts[i + 1], r0 + (r1 - r0) * i / (n - 1), col, sides, r1=r0 + (r1 - r0) * (i + 1) / (n - 1))


def bez(p0, p1, p2, n=6):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t for t in [i / n for i in range(n + 1)]]


def skirt(g, rng, n, L, W, z, tip="point", cols=(GM, GL, TL)):
    for k in range(n):
        az = 2 * math.pi * k / n + rng.uniform(-0.3, 0.3)
        leaf(g, (0, 0, z + rng.uniform(-0.02, 0.02)), az, rng.uniform(0.15, 0.55), L * rng.uniform(0.82, 1.12), W * rng.uniform(0.85, 1.12),
             cols[k % len(cols)], droop=0.38, tip=tip)


# --------------------------------------------------------------------------- 扶桑
def hib_head(g, rng, c, R, col, spin):
    base_c = mix(col, lin("#4A0014"), 0.75)
    tipc = mix(col, WHITE, 0.22)
    for k in range(5):
        az = spin + 2 * math.pi * k / 5
        blade(g, Vector(c) + fwd(az, 0) * 0.006 + UP * (0.0015 * (k % 2)), fwd(az, 0.42), side(az), R, R * 1.12, "round", cup=0.28,
              curl=-0.20, ruffle=0.05, nu=8, nv=9, col=petal_col(base_c, col, tipc, vein=mix(col, WHITE, 0.45), seed=k))
    c = Vector(c)
    pts = bez(c, c + Vector((0, 0, R * 0.55)), c + fwd(spin, 1.0) * R * 0.95, 6)
    curve(g, pts, 0.0045, 0.0030, lin("#F6A5B4"))
    for k in range(16):
        t = 0.45 + 0.5 * k / 16
        p = pts[min(5, int(t * 6))].lerp(pts[min(6, int(t * 6) + 1)], (t * 6) % 1)
        a = k * 2.4
        blob(g, p + Vector((math.cos(a) * 0.008, math.sin(a) * 0.008, 0)), 0.0038, lin("#FFB000"), lin("#FFE45A"), 6, 3)
    for k in range(5):
        a = k * 1.2566
        blob(g, pts[-1] + Vector((math.cos(a) * 0.006, math.sin(a) * 0.006, 0.006)), 0.0036, lin("#B00020"), lin("#FF3048"), 6, 3)


def p_hibiscus(g, rng, col="#D9000F"):
    c = lin(col)
    skirt(g, rng, 6, 0.14, 0.085, 0.07)
    hib_head(g, rng, (0.012, 0.01, 0.17), 0.085, c, rng.uniform(0, 6.28))
    hib_head(g, rng, (-0.075, -0.055, 0.125), 0.055, c, rng.uniform(0, 6.28))
    stick(g, (0, 0, 0), (0.012, 0.01, 0.17), 0.005, GD, 5)
    return 0.24


# --------------------------------------------------------------------------- 蝴蝶兰
def orchid_head(g, c, R, col, lip, spin, tilt_az):
    c = Vector(c)
    nn = Vector((math.cos(tilt_az) * 0.45, math.sin(tilt_az) * 0.45, 1)).normalized()
    v0 = Vector((math.cos(spin), math.sin(spin), 0))
    v0 = (v0 - nn * v0.dot(nn)).normalized()
    u0 = v0.cross(nn).normalized()

    def dr(a, lift=0.0):
        return (u0 * math.cos(a) + v0 * math.sin(a) + nn * lift).normalized()
    deep = mix(col, lin("#5A0044"), 0.45)
    pale = mix(col, WHITE, 0.30)
    for a in (math.pi / 2, math.radians(218), math.radians(322)):          # 萼片
        d = dr(a, 0.10)
        blade(g, c - nn * 0.003, d, nn.cross(d), R, R * 0.66, "round", cup=0.18, curl=0.05, nu=4, nv=7,
              col=petal_col(deep, col, pale, vein=mix(col, WHITE, 0.55)))
    for a in (math.radians(12), math.radians(168)):                        # 两片宽瓣
        d = dr(a, 0.14)
        blade(g, c, d, nn.cross(d), R * 1.02, R * 1.15, "round", cup=0.16, curl=0.08, nu=6, nv=8,
              col=petal_col(deep, col, pale, vein=mix(col, WHITE, 0.55)))
    d = dr(math.radians(270), 0.55)                                          # 唇瓣
    blade(g, c + nn * 0.004, d, nn.cross(d), R * 0.62, R * 0.52, "heart", cup=0.9, curl=-0.35, nu=6, nv=6,
          col=petal_col(lin("#FFC800"), lip, lip, speck=lin("#FFE060")))
    for sg in (-1, 1):
        d2 = dr(math.radians(270 + 38 * sg), 0.5)
        blade(g, c + nn * 0.004, d2, nn.cross(d2), R * 0.34, R * 0.26, "round", cup=0.4, nu=4, nv=5, col=petal_col(lin("#FFC800"), lip, lip))
    blob(g, c + nn * 0.012 + v0 * R * 0.04, R * 0.13, lin("#FFF2F8"), WHITE, 7, 4, squash=1.2)


def p_orchid(g, rng, col="#EE3FAE", lip="#8A0055"):
    col, lip = lin(col), lin(lip)
    for k in range(4):
        leaf(g, (0, 0, 0.035), k * 1.62 + 0.4, 0.28, 0.135, 0.07, lin("#2C7A38"), droop=0.3, tip="round", nu=6, nv=8)
    pts = bez((0, 0, 0.02), (-0.02, 0.0, 0.30), (0.12, 0.03, 0.19), 10)
    curve(g, pts, 0.0045, 0.002, lin("#3F6B28"))
    for k, (i, off, R) in enumerate(((3, (-0.06, 0.035, 0.0), 0.048), (5, (0.0, -0.05, -0.002), 0.050), (7, (0.015, 0.055, -0.004), 0.047),
                                      (9, (0.035, -0.02, 0.0), 0.042))):
        p = pts[i] + Vector(off)
        stick(g, pts[i], p, 0.0016, lin("#3F6B28"), 4)
        orchid_head(g, p, R, col, lip, math.pi / 2 + rng.uniform(-0.5, 0.5), math.atan2(off[1], off[0] + 0.001))
    blob(g, pts[-1], 0.008, mix(col, GL, 0.5), col, 7, 4)
    return 0.24


# --------------------------------------------------------------------------- 红掌
def p_anthurium(g, rng, col="#C80014"):
    col = lin(col)
    for k in range(5):
        az = k * 1.2566 + 0.6
        leaf(g, (math.cos(az) * 0.02, math.sin(az) * 0.02, 0.055), az, 0.30, 0.13, 0.095, lin("#1F6A2C"), droop=0.35, tip="heart", nu=8, nv=9, notch=0.22)
    for k, (x, y, z, R, az) in enumerate(((0.035, 0.025, 0.17, 0.105, 0.5), (-0.062, 0.03, 0.135, 0.085, 2.7), (0.0, -0.066, 0.125, 0.08, 4.6))):
        stick(g, (0, 0, 0), (x, y, z), 0.0036, lin("#4C7A2A"), 5)
        blade(g, (x, y, z), fwd(az, 0.18), side(az), R, R * 0.90, "heart", cup=0.22, curl=0.06, ruffle=0.025, nu=8, nv=10, notch=0.28,
              col=petal_col(mix(col, lin("#5A0010"), 0.35), col, mix(col, WHITE, 0.16), vein=mix(col, WHITE, 0.30)))
        d = fwd(az, 0.95)
        pts = bez(Vector((x, y, z + 0.006)), Vector((x, y, z + 0.006)) + d * R * 0.35, Vector((x, y, z + 0.006)) + d * R * 0.55 + UP * 0.01, 6)
        curve(g, pts, 0.0070, 0.0035, lin("#FFD23A"), 7)
        for i, p in enumerate(pts[1:]):
            for j in range(3):
                a = j * 2.1 + i
                blob(g, p + Vector((math.cos(a), math.sin(a), 0)) * (0.0066 - i * 0.0004), 0.0022, lin("#FFEC8A"), WHITE, 5, 2)
    for k in range(5):
        leaf(g, (0, 0, 0.082), k * 1.2566, 0.45, 0.065, 0.045, lin("#2F7A34"), droop=0.2, tip="heart", nu=4, nv=6)
    return 0.22


# --------------------------------------------------------------------------- 凤梨
def p_bromeliad(g, rng, c_in="#D4001C", spike=None):
    red = lin(c_in)
    for k in range(17):
        az = k * 2.39996
        t = k / 17
        L = 0.17 - 0.05 * t

        def f(kk, j, u, v, a=az):
            c = mix(lin("#2E7D32"), lin("#7CB342"), v)
            if (j + abs(kk)) % 3 == 0:
                c = mix(c, lin("#1B4D24"), 0.45)
            c = mix(c, red, max(0.0, 1 - v * 3.2) * 0.75)
            return mix(c, red, smooth((v - 0.85) / 0.15) * 0.6)
        blade(g, (0, 0, 0.035 + 0.05 * t), fwd(az, 0.22 + 0.55 * t), side(az), L, 0.040, "strap", cup=0.75, curl=-0.32, nu=4, nv=10, col=f)
    for k in range(10):
        az = k * 2.39996 + 0.3
        t = k / 10
        blade(g, (0, 0, 0.085 + 0.05 * t), fwd(az, 0.55 + 0.6 * t), side(az), 0.085 - 0.03 * t, 0.034, "point", cup=0.5, curl=-0.22,
              nu=4, nv=8, col=petal_col(mix(red, lin("#4A0010"), 0.4), red, mix(red, WHITE, 0.14), vein=mix(red, WHITE, 0.25)))
    sp = lin(spike) if spike else lin("#FFD000")
    for k in range(9):
        a = k * 2.4
        r = 0.004 + 0.015 * (k / 9)
        stick(g, (0, 0, 0.11), (r * math.cos(a), r * math.sin(a), 0.158 - r), 0.0028, sp, 5)
        blob(g, (r * math.cos(a), r * math.sin(a), 0.160 - r), 0.0048, sp, WHITE, 6, 3)
    return 0.18


# --------------------------------------------------------------------------- 天堂鸟
def p_bird(g, rng):
    for k in range(5):
        az = k * 1.2566 + 0.3
        leaf(g, (0, 0, 0.03), az, rng.uniform(0.35, 0.65), 0.19, 0.072, lin("#3A8A4C"), droop=0.3, tip="point", nu=6, nv=10, scan="c")
    for k, (az, z, sc) in enumerate(((0.4, 0.175, 1.0), (3.4, 0.135, 0.82))):
        o = Vector((math.cos(az) * -0.02, math.sin(az) * -0.02, z))
        stick(g, (0, 0, 0), o, 0.0055, lin("#3F6B28"), 6)
        d, s = fwd(az, 0.08), side(az)
        blade(g, o - d * 0.02, d, s, 0.135 * sc, 0.034 * sc, "point", cup=1.3, curl=0.02, nu=4, nv=8,
              col=petal_col(lin("#3F6B28"), lin("#5C7A34"), lin("#A0344A"), vein=lin("#C24A55")))
        for i in range(6):
            a2 = az + (i - 2.5) * 0.34 + rng.uniform(-0.08, 0.08)
            pit = 0.55 + 0.55 * (1 - abs(i - 2.5) / 3)
            b = o + d * (0.012 + 0.011 * i) * sc
            blade(g, b, fwd(a2, pit), side(a2), (0.085 + 0.012 * (i % 2)) * sc, 0.022 * sc, "point", cup=0.45, curl=-0.10, nu=4, nv=8,
                  col=petal_col(lin("#FF9A00"), lin("#FF7000"), lin("#FFC31A"), vein=lin("#FFD84A")))
        for sg in (-1, 1):
            blade(g, o + d * 0.035 * sc + s * 0.004 * sg, fwd(az + 0.18 * sg, 0.75), side(az + 0.18 * sg), 0.072 * sc, 0.017 * sc, "point",
                  cup=0.7, nu=4, nv=7, col=petal_col(lin("#1E1490"), lin("#2B3BE0"), lin("#6A50FF")))
    return 0.26


# --------------------------------------------------------------------------- 赫蕉
def p_heliconia(g, rng):
    for k in range(4):
        az = k * 1.57 + 0.5
        leaf(g, (0, 0, 0.02), az, 0.55, 0.22, 0.078, lin("#2E7D32"), droop=0.40, nu=6, nv=11)
    for sx, sy, lean in ((0.01, 0.0, 0.4), (-0.05, 0.05, 2.6)):
        pts = [Vector((sx + math.cos(lean) * 0.085 * t * t, sy + math.sin(lean) * 0.085 * t * t, 0.01 + 0.235 * t - 0.06 * t * t)) for t in [i / 8 for i in range(9)]]
        curve(g, pts, 0.0055, 0.0028, lin("#B0201A"), 6)
        for i in range(2, 9):
            az = lean + (math.pi / 2 if i % 2 else -math.pi / 2) + rng.uniform(-0.2, 0.2)
            L = 0.082 - 0.004 * i
            blade(g, pts[i], fwd(az, 0.45), side(az), L, L * 0.46, "point", cup=1.15, curl=0.22, nu=4, nv=8,
                  col=lambda kk, j, u, v: mix(mix(lin("#D00018"), lin("#FF3A10"), v), lin("#FFD21A"), 1.0 if (abs(u) > 0.9 or v > 0.86) else 0.0))
            blob(g, pts[i] + fwd(az, 0.9) * (L * 0.35), 0.0042, lin("#FFF0B0"), WHITE, 5, 3)
    return 0.26


# --------------------------------------------------------------------------- 彩叶芋
def p_caladium(g, rng, center="#F5105A", rim="#1F7A2E"):
    center, rim = lin(center), lin(rim)
    vein = mix(center, lin("#8A0030"), 0.55) if center[1] < 0.5 else lin("#E0407A")
    for k, (az, z, L, pit, r) in enumerate(((0.3, 0.15, 0.135, 0.12, 0.0), (2.1, 0.12, 0.125, 0.2, 0.035), (3.7, 0.135, 0.13, 0.15, 0.03),
                                             (5.2, 0.095, 0.115, 0.28, 0.045), (1.2, 0.085, 0.10, 0.3, 0.05), (4.5, 0.165, 0.09, 0.1, 0.0))):
        base = Vector((math.cos(az) * r * 0.3, math.sin(az) * r * 0.3, z))
        stick(g, (0, 0, 0), base, 0.003, lin("#5A7A34"), 5)
        blade(g, base, fwd(az, pit), side(az), L, L * 0.82, "heart", cup=0.20, curl=-0.22, ruffle=0.03, nu=8, nv=10, notch=0.3,
              col=leaf_col(center, vein, rim))
    return 0.21


# --------------------------------------------------------------------------- 小雏菊
def daisy(g, rng, c, R, col, eye, spin, tilt):
    c = Vector(c)
    pale = mix(col, WHITE, 0.3)
    for layer, (cnt, rr, pit) in enumerate(((14, 1.0, 0.14), (9, 0.72, 0.45))):
        for k in range(cnt):
            az = spin + 2 * math.pi * k / cnt + layer * 0.21
            blade(g, c + UP * (0.002 * layer) + fwd(az, 0) * R * 0.16, fwd(az, pit + tilt * math.cos(az - spin)), side(az), R * rr, R * 0.34, "round",
                  cup=0.30, curl=-0.10, nu=2, nv=5, col=petal_col(mix(col, eye, 0.35), col, pale))
    blob(g, c + UP * R * 0.14, R * 0.28, mix(eye, lin("#7A3A00"), 0.35), eye, 9, 4, squash=0.6)
    for k in range(11):
        a = k * 2.39996
        r = R * 0.20 * math.sqrt((k + 0.4) / 11)
        blob(g, c + Vector((r * math.cos(a), r * math.sin(a), R * 0.31 - r * 0.25)), R * 0.045, lin("#FFE45A"), WHITE, 5, 2)


def p_daisies(g, rng, cols=("#FFC800",), eye="#C86400"):
    skirt(g, rng, 7, 0.105, 0.055, 0.03)
    for k in range(8):
        a = k * 2.39996
        r = 0.125 * math.sqrt((k + 0.25) / 8)
        p = Vector((r * math.cos(a), r * math.sin(a), 0.125 - r * 0.25 + rng.uniform(-0.015, 0.018)))
        stick(g, (p.x * 0.35, p.y * 0.35, 0.0), p, 0.0024, lin("#3F7A2C"), 4)
        daisy(g, rng, p, 0.036 * rng.uniform(0.85, 1.15), lin(cols[k % len(cols)]), lin(eye), a, 0.12)
    return 0.16


# --------------------------------------------------------------------------- 小蘑菇
def cap(g, rng, c, r, col):
    c = Vector(c)
    seg, rings = 14, 6
    rows = []
    for j in range(rings + 1):
        t = j / rings
        a = t * math.pi / 2
        row = []
        for i in range(seg):
            b = 2 * math.pi * i / seg
            rr = r * math.cos(a) * (1.0 if j else 1.02)
            cc = mix(mix(col, lin("#FFD070"), 0.5 * (1 - t)), col, smooth(t * 2))
            if j == 0:
                cc = mix(col, WHITE, 0.55)
            row.append(g.vert(c + Vector((rr * math.cos(b), rr * math.sin(b), r * 0.72 * math.sin(a) - (0.12 * r if j == 0 else 0))), cc))
        rows.append(row)
    for j in range(rings):
        for i in range(seg):
            k = (i + 1) % seg
            g.face((rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]))
    for k in range(9):
        a = k * 2.39996
        q = math.sqrt((k + 0.6) / 10)
        el = math.acos(min(1.0, q * 0.92))
        p = c + Vector((r * math.cos(el) * math.cos(a), r * math.cos(el) * math.sin(a), r * 0.72 * math.sin(el) + 0.001))
        blob(g, p, r * (0.11 - 0.03 * q), lin("#FFF6E0"), WHITE, 7, 2, squash=0.45)
    mid = g.vert(c - UP * r * 0.02, lin("#F4E6C8"))
    for i in range(seg):
        g.face((mid, rows[0][(i + 1) % seg], rows[0][i]))


def p_mushroom(g, rng, cap="#E0261C"):
    col = lin(cap)
    for k in range(9):
        a = k * 2.0
        leaf(g, (math.cos(a) * 0.05, math.sin(a) * 0.05, 0.012), a, 0.18, 0.065, 0.045, (GM, GL)[k % 2], droop=0.2, tip="round", nu=4, nv=5)
    for k, (x, y, h, r) in enumerate(((0.0, 0.0, 0.125, 0.056), (0.076, 0.035, 0.08, 0.036), (-0.066, 0.05, 0.072, 0.032),
                                       (-0.035, -0.07, 0.09, 0.040), (0.055, -0.055, 0.052, 0.024), (-0.09, -0.01, 0.04, 0.018))):
        curve(g, bez((x * 0.8, y * 0.8, 0), (x * 1.15, y * 1.15, h * 0.5), (x, y, h), 4), r * 0.28, r * 0.20, lin("#F1E4C6"), 8)
        globals()["cap"](g, rng, (x, y, h), r, col)
    return 0.17


# --------------------------------------------------------------------------- 发光小花
def p_glow(g, rng, col="#56F0E6"):
    col = lin(col)
    skirt(g, rng, 7, 0.10, 0.042, 0.025, cols=(lin("#14483A"), TL, lin("#1C5A40")))
    for k in range(7):
        a = k * 2.39996
        r = 0.115 * math.sqrt((k + 0.3) / 7)
        p = Vector((r * math.cos(a), r * math.sin(a), 0.14 - r * 0.3 + rng.uniform(-0.012, 0.015)))
        curve(g, bez((p.x * 0.2, p.y * 0.2, 0), (p.x * 0.5, p.y * 0.5, p.z * 1.25), p, 5), 0.0022, 0.0015, lin("#2D6A52"), 4)
        R = 0.028 * rng.uniform(0.85, 1.2)
        for i in range(5):
            az = a + i * 1.2566
            blade(g, p + fwd(az, 0) * R * 0.14, fwd(az, 0.55), side(az), R, R * 0.60, "round", cup=0.45, curl=-0.22, nu=6, nv=7, mi=1,
                  col=petal_col(mix(col, lin("#202060"), 0.35), col, mix(col, WHITE, 0.3)))
        blob(g, p + UP * 0.006, 0.0055, lin("#FFF2A0"), WHITE, 6, 3)
    return 0.18


# --------------------------------------------------------------------------- 蕨、龟背竹、地被、树冠、梁边垂叶
def p_fern(g, rng):
    for k in range(9):
        az = 2 * math.pi * k / 9 + rng.uniform(-0.25, 0.25)
        L = rng.uniform(0.24, 0.33)
        d, s = fwd(az, rng.uniform(0.6, 1.0)), side(az)
        pts = [Vector((0, 0, 0.02)) + d * (L * i / 10) + UP * (-0.62 * L * (i / 10) ** 2) for i in range(11)]
        curve(g, pts, 0.0026, 0.0008, lin("#3F6B28"), 4)
        col = mix(GM, GY, rng.random() * 0.55)
        for i in range(1, 11):
            t = i / 10
            w = 0.062 * math.sin(math.pi * (0.10 + 0.83 * t))
            tg = (pts[i] - pts[i - 1]).normalized()
            for sg in (1, -1):
                dd = (s * sg + tg * 0.55).normalized()
                blade(g, pts[i], dd, tg * sg, w, w * 0.34, "point", cup=0.25, curl=-0.18, nu=2, nv=4, col=leaf_col(col, mix(col, GY, 0.7)))
    return 0.24


def p_monstera(g, rng):
    for k in range(5):
        az = 2 * math.pi * k / 5 + rng.uniform(-0.3, 0.3)
        base = Vector((math.cos(az) * 0.035, math.sin(az) * 0.035, 0.12 + 0.045 * (k % 3)))
        curve(g, bez((0, 0, 0), (0, 0, base.z), base, 4), 0.0055, 0.004, GD, 6)
        sz = 0.17 * rng.uniform(0.85, 1.12)
        blade(g, base, fwd(az, 0.14), side(az), sz, sz * 0.92, "heart", cup=0.16, curl=-0.22, nu=10, nv=12, notch=0.2, holes=True,
              col=tint_col(mix(GM, TL, rng.random())), mi=2, scan="a")
    return 0.25


def p_ground(g, rng):
    for k in range(16):
        a = k * 2.39996
        rad = 0.15 * math.sqrt((k + 0.3) / 16)
        c = Vector((rad * math.cos(a), rad * math.sin(a), 0.035 + rng.uniform(-0.015, 0.045)))
        leaf(g, c, a + rng.uniform(-0.6, 0.6), rng.uniform(0.0, 0.45), 0.075, 0.056, mix(GL, GM, rng.random()), droop=0.25, tip="round", nu=4, nv=6)
    return 0.15


def p_canopy(g, rng):
    """树冠叶团：一小枝一小枝地长，叶尖微垂。"""
    for k in range(14):
        a = k * 2.39996
        zz = 0.13 * (1 - 2 * (k + 0.5) / 14)
        rad = 0.19 * math.sqrt(max(0.08, 1 - (zz / 0.17) ** 2)) * 0.62
        c = Vector((rad * math.cos(a), rad * math.sin(a), zz + 0.14))
        stick(g, (0, 0, 0.12), c, 0.0035, lin("#54431F"), 4)
        for i in range(3):
            cm = mix(mix(lin("#2F8A2E"), lin("#8FD04A"), rng.random()), TL, rng.random() * 0.35)
            leaf(g, c, a + (i - 1) * 0.85 + rng.uniform(-0.2, 0.2), rng.uniform(-0.4, 0.3), rng.uniform(0.11, 0.155), 0.066, cm, droop=0.3, nu=4, nv=6)
    for k in range(7):
        a = k * 0.8976
        leaf(g, (0, 0, 0.265), a, rng.uniform(-0.35, 0.1), 0.12, 0.07, mix(lin("#3C9A34"), lin("#8FD04A"), rng.random()), droop=0.25, nu=4, nv=6)
    return 0.28


def p_sprig(g, rng):
    """梁边垂下来的一小枝：几片叶 + 一两朵小花。原点在枝根，+X 朝梁外。"""
    for k in range(7):
        az = rng.uniform(-1.25, 1.25)
        leaf(g, (0.004, (k - 3) * 0.012, 0.0), az, -rng.uniform(0.3, 1.1), rng.uniform(0.05, 0.085), 0.034,
             mix(mix(GM, GL, rng.random()), TL, rng.random() * 0.3), droop=0.12, nu=4, nv=6)
    return 0.02


FN = {"p_hibiscus": p_hibiscus, "p_orchid": p_orchid, "p_anthurium": p_anthurium, "p_bromeliad": p_bromeliad, "p_bird": p_bird,
      "p_heliconia": p_heliconia, "p_caladium": p_caladium, "p_daisies": p_daisies, "p_mushroom": p_mushroom, "p_glow": p_glow,
      "p_fern": p_fern, "p_monstera": p_monstera, "p_ground": p_ground, "p_canopy": p_canopy}
KINDS = dict(F.KINDS)
KINDS["sprig"] = (None, {}, "梁边垂叶")


def build(key, mats, scan, name=None):
    """返回 (mesh, H)。种类和颜色照 RAIN_flora.KINDS。"""
    rng = random.Random(sum(map(ord, key)) * 31)
    g = GeoU()
    if key == "sprig":
        H = p_sprig(g, rng)
    else:
        fn, kw, _ = F.KINDS[key]
        H = FN[fn.__name__](g, rng, **kw)
    me = g.mesh(name or ("RAIN_花细_" + key), [mats[0], mats[2] if key == "glow_pink" else mats[1], scan])
    return me, H

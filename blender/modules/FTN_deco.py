# -*- coding: utf-8 -*-
"""FTN 池边：白廊架爬藤玫瑰和紫藤（透明贴图片）、帆布大阳伞、躺椅毛巾和小桌上的果汁、泳镜、小黄鸭。"""
import math
import random

import numpy as np
import bpy
import bmesh
from mathutils import Vector

import FTN_tex as T
import FTN_garden as G
import FTN_reef as R


def vine_atlas():
    """左上：玫瑰叶丛；右上：粉玫瑰；左下：白玫瑰；右下：紫藤花串。"""
    s = 256
    rgb_, al_ = np.zeros((s * 2, s * 2, 3), np.float32), np.zeros((s * 2, s * 2), np.float32)
    for q in range(4):
        rr = random.Random(300 + q)
        rgb, al = np.zeros((s, s, 3), np.float32), np.zeros((s, s), np.float32)

        def leaf(x, y, ang, ln, col):
            q_ = (x + math.cos(ang) * ln, y + math.sin(ang) * ln)
            m_ = ((x + q_[0]) / 2, (y + q_[1]) / 2)
            R._stroke(rgb, al, (x, y), m_, 1.5, ln * 0.27, col)
            R._stroke(rgb, al, m_, q_, ln * 0.27, 0.8, [c * 1.12 for c in col])
            R._stroke(rgb, al, (x, y), q_, 1.0, 0.6, [c * 1.5 for c in col])
        if q == 0:
            for _ in range(80):
                x, y = s / 2 + rr.gauss(0, 46), s / 2 + rr.gauss(0, 46)
                g = rr.uniform(0.3, 0.55)
                leaf(x, y, rr.uniform(0, 6.28), rr.uniform(24, 44), (g * 0.45, g, g * 0.24))
        elif q in (1, 2):
            base = (1.0, 0.45, 0.62) if q == 1 else (0.97, 0.94, 0.9)
            for _ in range(26):
                x, y = s / 2 + rr.gauss(0, 50), s / 2 + rr.gauss(0, 50)
                leaf(x, y, rr.uniform(0, 6.28), rr.uniform(22, 36), (0.18, 0.42, 0.12))
            for cx, cy, rad in [(rr.uniform(60, 196), rr.uniform(60, 196), rr.uniform(22, 34)) for _ in range(6)]:
                for ring, (f, n, k) in enumerate(((1.0, 7, 0.82), (0.7, 6, 0.95), (0.42, 5, 1.08), (0.2, 3, 0.75))):
                    for i in range(n):
                        a = 6.283 * i / n + ring * 0.6
                        p = (cx + math.cos(a) * rad * f * 0.55, cy + math.sin(a) * rad * f * 0.55)
                        R._stroke(rgb, al, p, (p[0] + 0.1, p[1]), rad * f * 0.52, rad * f * 0.52,
                                  [min(1.0, c * k * rr.uniform(0.95, 1.06)) for c in base])
        else:
            R._stroke(rgb, al, (s / 2, 4), (s / 2 + 6, s - 30), 2.5, 1.0, (0.3, 0.45, 0.15))
            for i in range(150):
                t = rr.random() ** 0.9
                w = 62 * (1 - t) ** 0.6 + 6
                x, y = s / 2 + rr.uniform(-w, w), 16 + t * (s - 28) + rr.uniform(-6, 6)
                col = (0.62 - 0.22 * t, 0.42 - 0.2 * t, 0.95 - 0.1 * t)
                rad = rr.uniform(6, 11) * (1 - 0.45 * t)
                R._stroke(rgb, al, (x, y), (x + rr.uniform(-4, 4), y + 5), rad, rad * 0.7,
                          [min(1, c * rr.uniform(0.85, 1.25)) for c in col])
                if i % 3 == 0:
                    R._stroke(rgb, al, (x, y), (x + 0.1, y), rad * 0.3, rad * 0.3, (1.0, 0.95, 0.7))
            for _ in range(14):
                leaf(s / 2 + rr.uniform(-50, 50), rr.uniform(4, 40), rr.uniform(0, 6.28), 26, (0.22, 0.46, 0.14))
        oy, ox = (q // 2) * s, (q % 2) * s
        rgb_[oy:oy + s, ox:ox + s] = rgb
        al_[oy:oy + s, ox:ox + s] = al
    return rgb_, al_


def _uvq(q):
    u0, v0 = (q % 2) * 0.5, 0.5 - (q // 2) * 0.5
    return [(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)]


def pergola_vines(F):
    kit, tg = F.kit, F.tg
    rng = random.Random(1212)
    rgb, al = vine_atlas()
    m = R.cardmat("FTN_藤花片", rgb, al, True, 0.16, 0.6)
    stem = G._pm(F, "FTN_藤干", "#5A4326", 0.9)
    stone = T.m_marble()
    soil = G._pm(F, "FTN_花土", "#3A2A1C", 0.95)

    def quad(c, w, h, yaw, tilt):
        d = Vector((math.cos(yaw), math.sin(yaw), 0)) * w / 2
        up = Vector((-math.sin(yaw) * math.sin(tilt), math.cos(yaw) * math.sin(tilt), math.cos(tilt))) * h / 2
        return [c - d - up, c + d - up, c + d + up, c - d + up]
    leaves, roses, wist = [], [], []
    bm = bmesh.new()
    xs = [-15 + 5 * k for k in range(7)]
    for i, x in enumerate(xs):                            # 北排柱脚大花盆 + 缠上去的藤
        y = 77.2
        for dx0, dx1, dy0, dy1 in ((-0.34, 0.34, -0.34, -0.25), (-0.34, 0.34, 0.25, 0.34), (-0.34, -0.25, -0.25, 0.25),
                                   (0.25, 0.34, -0.25, 0.25)):
            o = F.bx("FTN_花架_花盆", x + dx0, x + dx1, y + dy0, y + dy1, 0.0, 0.4, stone, 0.012)
            tg(o, label_zh="廊架花盆", collide=True)
        F.bx("FTN_花架_花盆_土", x - 0.25, x + 0.25, y - 0.25, y + 0.25, 0.0, 0.34, soil)
        for s_ in range(2):
            ph = rng.uniform(0, 6.28)
            prev = Vector((x + 0.17 * math.cos(ph), y + 0.17 * math.sin(ph), 0.33))
            for j in range(1, 19):
                t = j / 18
                a = ph + (5.5 if s_ else -5.5) * t
                p = Vector((x + 0.135 * math.cos(a), y + 0.135 * math.sin(a), 0.33 + 2.6 * t))
                F.cyl_bm(bm, prev, p, 0.022 * (1 - 0.6 * t), 0.02 * (1 - 0.6 * t), 4)
                prev = p
        for j in range(34):
            z = rng.uniform(0.34, 2.95)
            a = rng.uniform(0, 6.28)
            r = rng.uniform(0.13, 0.2)
            c = Vector((x + r * math.cos(a), y + r * math.sin(a), z))
            sz = rng.uniform(0.3, 0.46) * (1.25 if z > 2.2 else 1.0)
            (roses if j % 3 == 0 else leaves).append((c, sz, sz, a + 1.57, rng.uniform(-0.25, 0.25),
                                                       (1 if i % 2 else 2) if j % 3 == 0 else 0))
        for j in range(5):                                # 盆口的叶子
            c = Vector((x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), 0.46))
            leaves.append((c, 0.34, 0.3, rng.uniform(0, 3.14), 0.0, 0))
    # 顶上：藤爬过梁和椽子
    for _ in range(420):
        x = rng.uniform(-15.3, 15.3)
        y = rng.choice((rng.uniform(76.6, 77.6), rng.uniform(76.6, 77.6), rng.uniform(72.0, 72.5), rng.uniform(72.5, 76.6)))
        c = Vector((x, y, rng.uniform(3.2, 3.4)))
        sz = rng.uniform(0.35, 0.62)
        flat = math.radians(rng.uniform(55, 88))
        (roses if rng.random() < 0.2 else leaves).append((c, sz, sz, rng.uniform(0, 3.14), flat,
                                                           rng.choice((1, 2)) if rng.random() < 2 else 0))
    for i, (c, w, h, yaw, tl, q) in enumerate(roses):
        if q == 0:
            roses[i] = (c, w, h, yaw, tl, 1)
    # 紫藤花串：挂在北主梁外沿和椽头，最低点离走道 ≥2.25
    x = -15.0
    while x < 15.2:
        y = rng.choice((77.32, 77.45, 77.06, 76.95))
        ln = rng.uniform(0.38, 0.66)
        top = 2.95 if ln > 0.55 else rng.uniform(2.9, 3.05)
        ln = min(ln, top - 2.27)
        wist.append((Vector((x, y, top - ln / 2)), ln * 0.55, ln, rng.uniform(-0.5, 0.5), 0.0, 3))
        x += rng.uniform(0.22, 0.55)
    o = F.mesh_obj("FTN_花架_藤干", bm, stem, 60)
    tg(o, role="hanging", float_ok=True)

    def emit(name, items, crossed):
        quads = []
        for c, w, h, yaw, tl, q in items:
            quads.append((quad(c, w, h, yaw, tl), _uvq(q)))
            if crossed:
                quads.append((quad(c, w * 0.9, h, yaw + 1.57, tl * 0.4), _uvq(q)))
        o = R.card_obj(F, name, m, quads)
        tg(o, role="hanging", float_ok=True, label_zh="爬藤玫瑰和紫藤")
        return o
    emit("FTN_花架_藤叶", leaves, False)
    emit("FTN_花架_玫瑰", roses, False)
    emit("FTN_花架_紫藤", wist, True)


def umbrella(F, name, x, y, stripe, R_=1.35):
    """八骨帆布伞：米白/蓝白条伞面、荷叶垂边、伞骨、顶珠、石伞座（伞杆另有）。"""
    cream = G._pm(F, "FTN_帆布_米白", "#F1E9D6", 0.85)
    blue = G._pm(F, "FTN_帆布_蓝", "#2F6FA8", 0.85)
    rib = G._pm(F, "FTN_伞骨木", "#8A6238", 0.5)
    stone = G._pm(F, "FTN_伞座石", "#B9B2A2", 0.7)
    bm = bmesh.new()
    nseg, sub = 8, 4
    apex_z, rim_z = 2.46, 2.08
    n = nseg * sub

    def pt(i, t):
        a = 6.2832 * i / n
        sag = 0.055 * math.sin(math.pi * (i % sub) / sub) * t
        r = R_ * t * (1 - 0.035 * math.sin(math.pi * (i % sub) / sub) * t)
        return (r * math.cos(a), r * math.sin(a), apex_z - (apex_z - rim_z) * t ** 1.25 - sag)
    top = bm.verts.new((0, 0, apex_z))
    rows = [[bm.verts.new(pt(i, t)) for i in range(n)] for t in (0.3, 0.62, 1.0)]
    mi = lambda i: (1 if stripe and (i // sub) % 2 else 0)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((top, rows[0][i], rows[0][j]))
        f.material_index, f.smooth = mi(i), True
        for k in range(2):
            f = bm.faces.new((rows[k][i], rows[k + 1][i], rows[k + 1][j], rows[k][j]))
            f.material_index, f.smooth = mi(i), True
    hem = []
    for i in range(n):
        p = Vector(pt(i, 1.0))
        d = 0.1 + 0.07 * abs(math.sin(math.pi * (i % 2 + 0.5) / 2)) + (0.05 if i % 2 else 0.0)
        hem.append(bm.verts.new((p.x * 1.008, p.y * 1.008, p.z - d)))
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((rows[2][i], hem[i], hem[j], rows[2][j]))
        f.material_index = mi(i)
    for k in range(nseg):
        a = 6.2832 * k / nseg
        v = F.cyl_bm(bm, (0, 0, apex_z - 0.06), (R_ * math.cos(a), R_ * math.sin(a), rim_z - 0.012), 0.012, 0.008, 4)
        m_ = F.cyl_bm(bm, (0, 0, 1.78), (R_ * 0.5 * math.cos(a), R_ * 0.5 * math.sin(a), apex_z - 0.21), 0.009, 0.009, 4)
        for f in {f for vv in v + m_ for f in vv.link_faces}:
            f.material_index = 2
    for vv in (F.ellipsoid(bm, (0, 0, apex_z + 0.05), (0.045, 0.045, 0.06), 8, 6),
               F.cyl_bm(bm, (0, 0, 1.74), (0, 0, 1.82), 0.055, 0.055, 8)):
        for f in {f for v_ in vv for f in v_.link_faces}:
            f.material_index = 2
    for vv in (F.cyl_bm(bm, (0, 0, 0.0), (0, 0, 0.07), 0.34, 0.32, 20), F.cyl_bm(bm, (0, 0, 0.07), (0, 0, 0.17), 0.09, 0.05, 10)):
        for f in {f for v_ in vv for f in v_.link_faces}:
            f.material_index = 3
    for m_ in (cream, blue, rib, stone):
        m_.use_backface_culling = False
    bm.normal_update()
    o = F.kit._from_bm(name, bm, None, (0, 0, 0), None, [cream, blue, rib, stone], uv=True)
    o.location = (x, y, 0.02)
    F.tg(o, label_zh="遮阳伞")
    return o


def lounger_things(F, chairs):
    """每张躺椅搭一条条纹毛巾；两张之间一张小圆桌：果汁、泳镜、小黄鸭。"""
    kit, tg = F.kit, F.tg
    rng = random.Random(31)
    bpy.context.view_layer.update()
    cols = [("#E8545F", "#F7F2E8"), ("#2F8FC4", "#F7F2E8"), ("#F2B431", "#F7F2E8"), ("#3FAE7E", "#F7F2E8")]
    for i, o in enumerate(chairs):
        mw = o.matrix_world
        pts = [mw @ v.co for v in o.data.vertices] if o.type == "MESH" else \
            [c.matrix_world @ v.co for c in o.children_recursive if c.type == "MESH" for v in c.data.vertices]
        if not pts:
            continue
        cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)
        half = (max(p.x for p in pts) - min(p.x for p in pts)) / 2
        nb = 14
        zs = []
        for k in range(nb + 1):
            yy = y0 + (y1 - y0) * (0.16 + 0.56 * k / nb)
            near = [p.z for p in pts if abs(p.y - yy) < (y1 - y0) / 18 and abs(p.x - cx) < half * 0.55]
            zs.append((yy, max(near) if near else (zs[-1][1] if zs else 0.4)))
        c1, c2 = cols[i % 4]
        ms = [G._pm(F, "FTN_毛巾_" + c[1:], c, 0.95) for c in (c1, c2)]
        bm = bmesh.new()
        w = min(0.27, half * 0.72)
        rows = []
        for k, (yy, z) in enumerate(zs):
            z += 0.016 + 0.006 * math.sin(k * 1.9 + i)
            row = [bm.verts.new((cx + dx, yy + rng.uniform(-0.006, 0.006), z + dz))
                   for dx, dz in ((-w - 0.05, -0.14), (-w, 0.0), (0.0, 0.006), (w, 0.0), (w + 0.05, -0.1))]
            rows.append(row)
        for k in range(len(rows) - 1):
            for j in range(4):
                f = bm.faces.new((rows[k][j], rows[k][j + 1], rows[k + 1][j + 1], rows[k + 1][j]))
                f.material_index, f.smooth = (1 if (k // 2) % 2 else 0), True
        for m_ in ms:
            m_.use_backface_culling = False
        bm.normal_update()
        t = F.kit._from_bm("FTN_躺椅毛巾_%d" % (i + 1), bm, None, (0, 0, 0), None, ms, uv=True)
        tg(t, label_zh="浴巾", float_ok=True)
    wood = G._pm(F, "FTN_小桌木", "#B08355", 0.5)
    glass = F.own_mat("FTN_果汁杯", (0.92, 0.97, 1.0), 0.02, 0.9, 1.45, None, "glass", 0.25)
    juice = G._pm(F, "FTN_橙汁", "#FF9A1F", 0.3, 0.3)
    straw = G._pm(F, "FTN_吸管", "#E8364F", 0.4)
    yel = G._pm(F, "FTN_鸭黄", "#FFD21F", 0.35, 0.12)
    orange = G._pm(F, "FTN_鸭嘴", "#FF7A14", 0.4)
    black = G._pm(F, "FTN_镜带", "#1B2733", 0.4)
    lens = G._pm(F, "FTN_镜片", "#2FB7D6", 0.08, 0.15)
    for i, x in enumerate((-12.0, -6.0, 6.0, 12.0)):
        y = 55.45
        for nm, z0, z1, r0, r1, mm in (("FTN_池边小桌_面", 0.48, 0.52, 0.23, 0.23, wood),
                                       ("FTN_池边小桌_腿", 0.05, 0.48, 0.03, 0.03, wood),
                                       ("FTN_池边小桌_座", 0.02, 0.05, 0.16, 0.14, wood)):
            bm = bmesh.new()
            F.cyl_bm(bm, (x, y, z0), (x, y, z1), r0, r1, 18 if r0 > 0.1 else 8)
            o = F.mesh_obj(nm, bm, mm, 30)
            tg(o, label_zh="池边小桌")
        gx, gy = x + 0.09, y - 0.05
        for nm, z0, z1, r0, r1, mm in (("FTN_果汁杯", 0.52, 0.67, 0.038, 0.048, glass), ("FTN_果汁", 0.525, 0.625, 0.034, 0.042, juice)):
            bm = bmesh.new()
            F.cyl_bm(bm, (gx, gy, z0), (gx, gy, z1), r0, r1, 14)
            o = F.mesh_obj(nm, bm, mm, 30)
            tg(o, label_zh="一杯果汁", float_ok=True)
        bm = bmesh.new()
        F.cyl_bm(bm, (gx, gy, 0.55), (gx + 0.05, gy + 0.02, 0.76), 0.005, 0.005, 5)
        o = F.mesh_obj("FTN_果汁吸管", bm, straw, 30)
        tg(o, float_ok=True)
        dx, dy = x - 0.07, y + 0.07
        bm = bmesh.new()
        F.ellipsoid(bm, (dx, dy, 0.567), (0.062, 0.082, 0.047), 14, 9)
        F.ellipsoid(bm, (dx, dy - 0.05, 0.638), (0.04, 0.042, 0.04), 12, 8)
        F.ellipsoid(bm, (dx, dy + 0.074, 0.588), (0.024, 0.03, 0.02), 8, 5)
        for s in (-1, 1):
            F.ellipsoid(bm, (dx + s * 0.052, dy + 0.012, 0.572), (0.018, 0.046, 0.028), 8, 5)
        o = F.mesh_obj("FTN_小黄鸭", bm, yel, 60)
        tg(o, label_zh="小黄鸭", float_ok=True)
        bm = bmesh.new()
        F.ellipsoid(bm, (dx, dy - 0.094, 0.632), (0.021, 0.022, 0.009), 9, 5)
        o = F.mesh_obj("FTN_小黄鸭_嘴", bm, orange, 60)
        tg(o, float_ok=True)
        bm = bmesh.new()
        for s in (-1, 1):
            F.ellipsoid(bm, (dx + s * 0.02, dy - 0.086, 0.652), (0.006, 0.006, 0.007), 6, 4)
        o = F.mesh_obj("FTN_小黄鸭_眼", bm, black, 60)
        tg(o, float_ok=True)
        hx, hy = x - 0.03, y - 0.13
        bm = bmesh.new()
        for s in (-1, 1):
            F.ellipsoid(bm, (hx + s * 0.043, hy, 0.536), (0.036, 0.026, 0.016), 12, 6)
        o = F.mesh_obj("FTN_泳镜_片", bm, lens, 60)
        tg(o, label_zh="泳镜", float_ok=True)
        bm = bmesh.new()
        prev = None
        for k in range(17):
            a = math.pi * k / 16
            p = (hx + 0.082 * math.cos(a), hy + 0.085 * math.sin(a), 0.527)
            if prev:
                F.cyl_bm(bm, prev, p, 0.006, 0.006, 4)
            prev = p
        F.cyl_bm(bm, (hx - 0.012, hy, 0.54), (hx + 0.012, hy, 0.54), 0.006, 0.006, 4)
        o = F.mesh_obj("FTN_泳镜_带", bm, black, 40)
        tg(o, float_ok=True)

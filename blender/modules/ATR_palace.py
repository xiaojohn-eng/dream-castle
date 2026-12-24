# -*- coding: utf-8 -*-
"""ATR_palace.py —— 中庭花瀑布摆放、楼梯垂藤、大厅宫殿细节、电梯花格、网页 / 手机换薄片。
A = ATR.py 的全局（函数和常量）。"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import ATR_flora as F
import ATR_mobile as AM
import ATR_paint as PT
import kit
import mat

LIB = {}          # key → 高精网格
REC = []          # (物体, key, kind)  kind: clump / foliage / raceme / spray / bouquet / vine
MAT = {}
UV = {}


# ================================================================ 花库
def build_library():
    MAT["petal"] = F.petal_mat("花瀑布_ATR", rough=0.55, emit=0.07)
    rng = random.Random(1207)
    for s, st in enumerate(F.STAGES):
        for v in range(3):
            key = "c%d_%d" % (s, v)
            LIB[key] = F.clump(st, v, rng).mesh("ATR_花团_%s" % key, MAT["petal"])
        LIB["r%d" % s] = F.raceme(st, rng, 0.56).mesh("ATR_垂串_%d" % s, MAT["petal"])
        LIB["o%d" % s] = F.orchid_spray(st, rng).mesh("ATR_兰枝_%d" % s, MAT["petal"])
    for v in range(2):
        LIB["f%d" % v] = F.foliage_clump(rng, v).mesh("ATR_花间叶_%d" % v, MAT["petal"])
    for s, st in enumerate(F.STAGES):          # 探出来的大花枝：一朵大的带几片叶，朝 +X
        bd = F.B()
        head = (F.rose(st, rng, False, 1.25), F.lily(st, rng, False), F.orchid(st, rng, False))[s % 3]
        bd.merge(head, F.T(0.075, 0, 0) @ F.Ry(78) @ (F.Matrix.Scale(1.25, 4) if s % 3 == 2 else F.Matrix.Scale(1.0, 4)))
        for k in range(4):
            bd.merge(F.leaf(rng, rng.uniform(0.1, 0.14), 0.06, rng.randrange(4), low=True),
                     F.Rx(90 * k + rng.uniform(-25, 25)) @ F.Ry(rng.uniform(-30, 5)) @ F.Rz(rng.uniform(-25, 25)))
        LIB["b%d" % s] = bd.mesh("ATR_探花_%d" % s, MAT["petal"])
    for v in range(2):                          # 探出来的叶枝
        bd = F.B()
        for k in range(7):
            t = k / 7.0
            bd.merge(F.leaf(rng, rng.uniform(0.09, 0.15) * (1 - 0.35 * t), 0.055, rng.randrange(4), low=True),
                     F.T(0.14 * t, 0.012 * math.sin(3 * k), -0.04 * t * t) @ F.Rz((-1) ** k * rng.uniform(35, 70)) @ F.Ry(rng.uniform(-15, 25))
                     @ F.Rx(rng.uniform(-40, 40)))
        LIB["g%d" % v] = bd.mesh("ATR_探叶_%d" % v, MAT["petal"])
    n = sum(sum(len(p.vertices) - 2 for p in m.polygons) for m in LIB.values())
    kit.log("花库：%d 个网格，去重 %d 三角" % (len(LIB), n))


def put(A, name, key, kind, M, label=None):
    o = bpy.data.objects.new(name, LIB[key])
    A.COLL.objects.link(o)
    loc, rot, sc = M.decompose()
    o.location = loc
    o.rotation_euler = rot.to_euler()
    o.scale = sc
    tags = dict(float_ok=True)
    if label:
        tags["label_zh"] = label
    kit.tag(o, **tags)
    REC.append((o, key, kind))
    return o


def _maxr(A, key, M):
    a = np.array([v.co[:] for v in LIB[key].vertices], np.float64)
    m = np.array(M)
    w = a @ m[:3, :3].T + m[:3, 3]
    return float(np.hypot(w[:, 0] - A.CX, w[:, 1] - A.CY).max())


def place_in_tube(A, name, key, kind, r, th, z, rot, s, rmax=0.968):
    """摆进花柱玻璃筒，超出内壁就往里挪。"""
    for _ in range(6):
        M = Matrix.Translation(A.pc(r, th, z)) @ rot @ Matrix.Scale(s, 4)
        over = _maxr(A, key, M) - rmax
        if over <= 0:
            break
        r -= over + 0.003
    return put(A, name, key, kind, M, label="花柱里的花")


# ================================================================ 花瀑布
def flower_column(A):
    A.grp("花柱")
    rng = random.Random(4021)
    zlo = A.F1 + 0.47 + 0.06
    ztop = A.FC["z"][1]
    zhi = ztop - 0.36

    CYC = (0, 1, 2, 3, 5, 4)          # 玫红→粉→蜜桃→奶白→天蓝→淡紫，再回到玫红

    def stage(z, th, jitter=0.22):
        # 螺旋色带：每升高约 1.25 m 换一色，绕一圈走完六色；哪一层平视都看得到三四种颜色
        u = (z - zlo) / 1.25 + th / 60.0 + 0.35 * math.sin(math.radians(2 * th) + z * 1.7) + rng.uniform(-jitter, jitter)
        return CYC[int(math.floor(u)) % 6]
    Rz, Ry = F.Rz, F.Ry
    nr = int((zhi - zlo) / 0.245) + 1
    n_c = 0
    for i in range(nr):
        z = zlo + (zhi - zlo) * i / (nr - 1)
        for k in range(10):
            th = i * 19 + 36 * k + rng.uniform(-7, 7)
            stream = math.sin(math.radians(3 * th) - z * 2.0)          # 三股螺旋水流
            r = 0.615 + 0.075 * stream + rng.uniform(-0.035, 0.035)
            s = stage(z, th)
            v = 2 if stream < -0.55 else (0 if rng.random() < 0.55 else 1)
            sc = rng.uniform(0.95, 1.25) if stream > 0 else rng.uniform(0.7, 1.0)
            tilt = rng.uniform(-28, 2) if z < 2.2 else (rng.uniform(-14, 18) if z < 4.5 else rng.uniform(0, 32))
            zz = max(zlo + 0.05, z + rng.uniform(-0.08, 0.08))
            place_in_tube(A, "ATR_花柱花团", "c%d_%d" % (s, v), "clump", r, th, zz,
                          Rz(th) @ Ry(tilt) @ F.Rx(rng.uniform(-35, 35)), sc)
            n_c += 1
    # 垂串：顺着三股水流往下挂，让花「流」下来
    n_r = 190
    for i in range(n_r):
        z = zlo + 0.75 + (zhi - zlo - 0.75) * (i + rng.random()) / n_r
        j = i % 3
        th = math.degrees((math.pi / 2 + 2 * math.pi * j + 2.0 * z) / 3) + rng.uniform(-10, 10)
        s = stage(z - 0.25, th, 0.15)
        sc = rng.uniform(0.8, 1.2)
        zz = max(z, zlo + 0.6 * sc)
        place_in_tube(A, "ATR_花柱垂串", "r%d" % s, "raceme", rng.uniform(0.82, 0.88), th, zz,
                      Rz(th + rng.uniform(-40, 40)), sc)
    # 白瀑：三股奶白 / 淡紫长串顺着水流盘旋而下，远看就是「流水」
    n_w = 210
    for i in range(n_w):
        j = i % 3
        z = zlo + 0.9 + (zhi - zlo - 0.9) * (i // 3 + rng.random()) / (n_w // 3)
        th = math.degrees((math.pi / 2 + 2 * math.pi * j + 2.0 * z) / 3) + 9 + rng.uniform(-6, 6)
        sc = rng.uniform(1.15, 1.55)
        place_in_tube(A, "ATR_花柱垂串", "r%d" % (3 if rng.random() < 0.8 else 4), "raceme", 0.91, th,
                      max(z, zlo + 0.6 * sc), Rz(th + rng.uniform(-18, 18)), sc)
    # 探出来的大花和叶枝：比花面高出 5–15 cm，有大有小，自己投得出影子
    for kind, key, n, lab in (("clump", "b", 230, "ATR_花柱探花"), ("foliage", "g", 150, "ATR_花柱探叶")):
        for i in range(n):
            z = zlo + 0.15 + (zhi - zlo - 0.3) * (i + rng.random()) / n
            th = (i * 137.508 + (0 if key == "b" else 61) + rng.uniform(-9, 9)) % 360
            if key == "b":
                k_ = "b%d" % stage(z, th, 0.3)
                r, sc, tilt = rng.uniform(0.75, 0.85), rng.uniform(0.65, 1.3), rng.uniform(-25, 30)
            else:
                k_ = "g%d" % (i % 2)
                r, sc, tilt = rng.uniform(0.72, 0.82), rng.uniform(0.75, 1.2), rng.uniform(-35, 45)
            place_in_tube(A, lab, k_, kind, r, th, max(zlo + 0.2 * sc, z),
                          Rz(th + rng.uniform(-22, 22)) @ Ry(tilt) @ F.Rx(rng.uniform(-60, 60)), sc)
    # 兰花枝：从水流之间拱出来
    n_o = 75
    for i in range(n_o):
        z = zlo + 0.45 + (zhi - zlo - 0.6) * (i + rng.random()) / n_o
        j = i % 3
        th = math.degrees((-math.pi / 2 + 2 * math.pi * j + 2.0 * z) / 3) + 22 + rng.uniform(-10, 10)
        s = stage(z, th + 70, 0.5)
        place_in_tube(A, "ATR_花柱兰枝", "o%d" % s, "spray", 0.62, th, z, Rz(th + rng.uniform(-20, 20)),
                      rng.uniform(0.85, 1.05))
    # 后面衬叶：挡住芯杆
    nf = int((zhi - zlo) / 0.33) + 1
    for i in range(nf):
        z = zlo + (zhi - zlo) * i / (nf - 1)
        for k in range(7):
            th = i * 31 + 360.0 * k / 7 + rng.uniform(-8, 8)
            place_in_tube(A, "ATR_花柱衬叶", "f%d" % ((i + k) % 2), "foliage", 0.40, th, z + rng.uniform(-0.06, 0.06),
                          Rz(th) @ Ry(rng.uniform(-20, 20)), rng.uniform(0.95, 1.15))
    # 顶盖上的花冠（亭子里看得见，孩子够不到）
    def cap_z(r):
        return float(np.interp(r, [0, 0.25, 0.75, 1.025], [ztop, ztop, ztop - 0.06, ztop - 0.15]))
    for ring_r, n in ((0.82, 14), (0.55, 10), (0.27, 6)):
        for k in range(n):
            th = 360.0 * k / n + rng.uniform(-8, 8) + ring_r * 100
            s = int((k * 6) // n) if ring_r > 0.5 else 5 - (k % 2)
            put(A, "ATR_花柱花冠", "c%d_%d" % (s, k % 2), "clump",
                Matrix.Translation(A.pc(ring_r, th, cap_z(ring_r) + 0.1)) @ Rz(th) @ Ry(-70 + 35 * (ring_r > 0.7)),
                label="花柱顶上的花")
    for k in range(20):
        th = 18 * k + rng.uniform(-6, 6)
        put(A, "ATR_花柱花冠垂串", "r%d" % (k % 6), "raceme",
            Matrix.Translation(A.pc(1.06, th, ztop - 0.12)) @ Rz(th) @ Matrix.Scale(rng.uniform(0.7, 1.15), 4),
            label="花柱顶上的花")
    kit.log("花瀑布：花团 %d、垂串 %d、兰枝 %d、衬叶 %d" % (n_c, n_r, n_o, nf * 7))


def stair_vines(A, treads, lands, zs):
    """外侧钢梁底下垂花藤：在栏杆外面、踏面以下；最低点离它正下方能站的面 ≥2.2 m。"""
    A.grp("楼梯")
    rng = random.Random(88)
    a_end = lands[-1][1]
    n = 0
    low_clear = 99.0
    th = A.A0 + 4
    while th < a_end - 3:
        top = zs(th) - 0.27
        am = th % 360
        floor = A.F1
        if abs((am - 90 + 180) % 360 - 180) < 19 and top > A.F2:
            floor = A.F2
        if abs((am - 130 + 180) % 360 - 180) < 19 and top > A.RF:
            floor = A.RF
        room = top - (floor + 2.25)
        if room > 0.3 and abs((am - 90 + 180) % 360 - 180) > 15 and abs((am - 130 + 180) % 360 - 180) > 15:
            sc = min(rng.uniform(0.7, 1.55), room / 0.66)
            s = int(max(0, min(5, round((zs(th) / 10.4) * 6 - 0.5 + rng.uniform(-0.6, 0.6)))))
            put(A, "ATR_楼梯垂藤", "r%d" % s, "vine",
                Matrix.Translation(A.pc(2.975 + rng.uniform(-0.008, 0.02), th, top)) @ F.Rz(th + rng.uniform(-60, 60))
                @ Matrix.Scale(sc, 4), label="楼梯垂花藤")
            low_clear = min(low_clear, top - 0.64 * sc - floor)
            n += 1
        th += rng.uniform(3.6, 6.4)
    kit.log("楼梯垂藤 %d 串，最低点离下面能站的面 %.2f m" % (n, low_clear))
    return dict(n=n, min_clear=round(low_clear, 3))


def bouquet(A, x, y, ztop, seed, r=0.1, s=0.9, name="ATR_瓶花"):
    """花瓶上的一大束：几团花围一圈 + 顶上一团。"""
    rng = random.Random(seed)
    base = seed % 6
    for k in range(5):
        th = 72 * k + seed * 13
        a = math.radians(th)
        put(A, name, "c%d_%d" % ((base + k // 2) % 6, k % 3), "bouquet",
            Matrix.Translation((x + r * math.cos(a), y + r * math.sin(a), ztop + 0.1 * s)) @ F.Rz(th)
            @ F.Ry(-25 + rng.uniform(-10, 10)) @ Matrix.Scale(s * 0.85, 4), label="插花")
    put(A, name, "c%d_0" % ((base + 1) % 6), "bouquet",
        Matrix.Translation((x, y, ztop + 0.27 * s)) @ F.Ry(-90) @ Matrix.Scale(s, 4), label="插花")


# ================================================================ 宫殿细节
def _ribbon(name, paths, w, m, A, normal):
    """扁金条花纹：paths 是若干点列，normal 是所在面的法线。"""
    n = Vector(normal).normalized()
    vs, fs = [], []
    for pts in paths:
        P = [Vector(p) for p in pts]
        k0 = len(vs)
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            side = d.cross(n).normalized() * (w / 2)
            vs += [tuple(p + side), tuple(p - side)]
        for i in range(len(P) - 1):
            a = k0 + 2 * i
            fs.append((a, a + 1, a + 3, a + 2))
    return A.mk(name, vs, fs, m, recalc=False, uv=False)


def _spiral(cx, cz, r0, turns, a0, sgn, n=14):
    out = []
    for i in range(n + 1):
        t = i / n
        a = a0 + sgn * turns * 2 * math.pi * t
        r = r0 * (1 - 0.75 * t)
        out.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return out


def elevator_filigree(A, G):
    A.grp("电梯")
    gold = G["gold"]
    faces = (("x", A.SX0 + 0.028, -1), ("x", A.SX1 - 0.028, 1), ("y", A.SY0 + 0.028, -1), ("y", A.SY1 - 0.028, 1))
    bands = [A.F1 + 2.4, A.F2 - 0.34, A.F2 + 2.4, A.RF - 0.34, A.RF + 2.4]
    half = 0.80
    for axis, pos, sg in faces:
        def W(u, v, z0):
            if axis == "x":
                return (pos, A.EY + u, z0 + v)
            return (A.EX + u, pos, z0 + v)
        nrm = (sg, 0, 0) if axis == "x" else (0, sg, 0)
        paths = []
        for k in range(4):
            u0 = -half + 0.4 * k + 0.2
            for s in (-1, 1):
                sp = _spiral(s * 0.085, 0.11, 0.085, 1.35, math.pi / 2 + s * math.pi / 2, s)
                paths.append([(u0 + p[0], p[1]) for p in sp])
            paths.append([(u0 - 0.035, 0.11), (u0, 0.20), (u0 + 0.035, 0.11), (u0, 0.02), (u0 - 0.035, 0.11)])
        for yy in (0.0, 0.22):
            paths.append([(-half, yy), (half, yy)])
        for bi, z0 in enumerate(bands):
            o = _ribbon("ATR_电梯花格_%d" % bi, [[W(u, v, z0) for u, v in p] for p in paths], 0.012, gold, A, nrm)
            kit.tag(o, float_ok=True, label_zh="电梯金色花格")
        # 每一大格玻璃上面两个角：卷草
        for bi, ztop in enumerate((A.F1 + 2.3, A.F2 - 0.34, A.F2 + 2.3, A.RF - 0.34, A.RF + 2.3, A.EL["shaft_z"][1] - 0.15)):
            cp = []
            for s in (-1, 1):
                u0 = s * (half - 0.02)
                sp = _spiral(0, 0, 0.13, 1.4, math.pi / 2, s)
                cp.append([(u0 - s * 0.14 + p[0], -0.14 + p[1]) for p in sp])
                cp.append([(u0, -0.5), (u0 - s * 0.03, -0.25), (u0 - s * 0.14, -0.012), (u0 - s * 0.45, -0.004)])
            if axis == "x" and sg > 0 and bi in (0, 2, 4):
                continue          # 门洞上方留给门框
            o = _ribbon("ATR_电梯角花_%d" % bi, [[W(u, v, ztop) for u, v in p] for p in cp], 0.012, gold, A, nrm)
            kit.tag(o, float_ok=True, label_zh="电梯金色花格")


def cab_decor(A, G, cab, tex_dir):
    A.grp("电梯")
    img = PT.cab_ceiling(os.path.join(tex_dir, "轿厢花顶.png"))
    m = PT.tex_mat(img, "轿厢花顶_ATR", rough=0.55, emit=0.0)
    H = 2.35
    w, d = A.CAB_D - 0.08, A.CAB_W - 0.08

    def child(o):
        o.parent = cab
        kit.tag(o, float_ok=True)
        return o
    c = child(A.mk("ATR_轿厢花顶", [(-w / 2, -d / 2, H - 0.012), (-w / 2, d / 2, H - 0.012), (w / 2, d / 2, H - 0.012),
                                  (w / 2, -d / 2, H - 0.012)], [(0, 1, 2, 3)], m, recalc=False, uv=False))
    A.set_uv(c, lambda co, w=w, d=d: (co.y / d + 0.5, co.x / w + 0.5))
    # 地面花形拼花
    for k in range(8):
        a = math.radians(45 * k)
        pts = []
        for i in range(9):
            t = math.pi * i / 8
            pts.append((0.06 + 0.3 * (1 - math.cos(t)) / 2, 0.07 * math.sin(t)))
        pts += [(x, -y) for x, y in reversed(pts[1:-1])]
        poly = [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in pts]
        o = kit.extrude_polygon(poly, 0.0004, 0.0022, G["rose_marble"] if k % 2 else G["brass"], name="ATR_轿厢地花")
        child(o)
    # 按钮盘上的圆按钮
    hw, hd = A.CAB_D / 2, A.CAB_W / 2
    for k, z in enumerate((0.94, 1.02, 1.1, 1.18)):
        o = A.cyls("ATR_轿厢按钮", [(Matrix.Translation((hw - 0.074, hd - 0.06, z)) @ F.Ry(90), 0.022, 0.012)],
                   G["led_soft"], seg=12)
        child(o)


def _leaf(bd, M, L, W, lift, curl, cup, col):
    """v6c 手机档叶片：和 F.petal 同一条弯线，横向三格两道折，过了半腰一路收到尖；轮廓 15 点、33 面。"""
    a = math.radians(lift)
    ca, sa = math.cos(a), math.sin(a)
    U, nv = (0.0, 0.12, 0.3, 0.52, 0.68, 0.83, 1.0), 3
    pts, cols, faces = [], [], []
    for i, u in enumerate(U):
        tip = i == len(U) - 1
        w = W * 0.5 * (max(F._shape(u), 0.04) if u <= 0.52 else F._shape(0.52) * (1.0 - ((u - 0.52) / 0.48) ** 1.3))
        bend = curl * L * u ** 3
        x, z = L * u * ca - bend * sa, L * u * sa + bend * ca
        for v in ((0.0,) if tip else [2.0 * j / nv - 1 for j in range(nv + 1)]):
            ruffle = 0.0025 * math.sin(7 * v + 3 * u) * u if u > 0.6 and not tip else 0.0
            pts.append((x, w * v, z + cup * w * v * v + ruffle))
            edge = max(0.0, abs(v) - 0.7) / 0.3
            cols.append(tuple(k * (1 - 0.1 * edge) for k in col))
    last = (len(U) - 2) * (nv + 1)
    for i in range(len(U) - 2):
        for j in range(nv):
            a0 = i * (nv + 1) + j
            faces.append((a0, a0 + nv + 1, a0 + nv + 2, a0 + 1))
    for j in range(nv):
        faces.append((last + j, len(pts) - 1, last + j + 1))
    bd.add(pts, cols, faces, M)


def _capital_mobile(g, gold):
    """v6c 手机档柱头：叶和卷须照 capitals 的位置；卷须段数照电脑档，连成一根三边细管。"""
    bd = F.B()
    for z, L, W, n, off in ((3.92, 0.34, 0.17, 8, 0), (4.1, 0.34, 0.15, 8, 22.5)):
        for k in range(n):
            _leaf(bd, F.Rz(off + 360.0 / n * k) @ F.T(0.29, 0, z), L, W, 84, -0.42, 0.35, g)
    for k in range(4):
        sp = _spiral(0.0, 0.0, 0.085, 1.5, -math.pi / 2, 1, 16)
        pts = [Vector((0.34 + p[0] * 0.9, 0, 4.39 + p[1])) for p in sp]
        side = Vector((0, 1, 0))                     # 卷须在 xz 面里
        verts = []
        for i, c in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            u = d.cross(side).normalized()
            verts += [tuple(c + (side * math.cos(2 * math.pi * m / 3) + u * math.sin(2 * math.pi * m / 3)) * 0.012) for m in range(3)]
        faces = [(i * 3 + m, i * 3 + (m + 1) % 3, i * 3 + 3 + (m + 1) % 3, i * 3 + 3 + m)
                 for i in range(len(pts) - 1) for m in range(3)]
        bd.add(verts, [g] * len(verts), faces, F.Rz(45 + 90 * k))
    me = bd.mesh("ATR_柱头叶_手机", gold)
    AM.box_uv(me)
    return me


def capitals(A, G):
    """12 根圆柱加金色莨苕叶柱头和柱础金环（都在 2 m 以上或贴地，踩不着）。"""
    A.grp("圆厅")
    bd = F.B()
    g = (0.8, 0.66, 0.38)
    for tier, (z, L, W, n, off) in enumerate(((3.92, 0.34, 0.17, 8, 0), (4.1, 0.34, 0.15, 8, 22.5))):
        for k in range(n):
            a = off + 360.0 / n * k
            F.petal(bd, F.Rz(a) @ F.T(0.29, 0, z), L, W, 84, -0.42, 0.35, g, g, 7, 4, None, rib=0.0)
    for k in range(4):
        a = 45 + 90 * k
        sp = _spiral(0.0, 0.0, 0.085, 1.5, -math.pi / 2, 1, 16)
        pts = [(0.34 + p[0] * 0.9, 0, 4.39 + p[1]) for p in sp]
        F.stem(bd, [tuple(F.Rz(a) @ Vector(p)) for p in pts], 0.012, g, 5)
    me = bd.mesh("ATR_柱头叶", G["gold"])
    AM.LEAF[me.name] = lambda: _capital_mobile(g, G["gold"])
    cr = A.AT["rotunda_columns"]
    for i in range(cr["count"]):
        a = cr["start_angle_deg"] + 360.0 / cr["count"] * i
        x, y, _ = A.pc(cr["radius"], a, 0)
        o = bpy.data.objects.new("ATR_圆厅柱头_金叶", me)
        A.COLL.objects.link(o)
        o.location = (x, y, 0)
        o.rotation_euler = (0, 0, math.radians(a))
        kit.tag(o, float_ok=True, label_zh="金色柱头")
        ab = kit.beveled_box((0.78, 0.78, 0.06), (x, y, A.CE1 - 0.07), a, G["gold"], "ATR_圆厅柱头_顶板",
                             anchor="bottom", width=0.01)
        kit.tag(ab, float_ok=True)
        for z, r in ((3.9, 0.305), (A.F1 + 0.3, 0.325)):
            t = A.ring("ATR_圆厅柱头_金环", r - 0.02, r + 0.018, z - 0.022, z + 0.022, G["gold"], seg=48, cx=x, cy=y)
            kit.tag(t, float_ok=True)


def arches(A, G):
    """相邻两柱之间的扁拱券 + 金线 + 拱心石。"""
    A.grp("圆厅")
    cr = A.AT["rotunda_columns"]
    n = cr["count"]
    for i in range(n):
        a0 = cr["start_angle_deg"] + 360.0 / n * i
        p0 = Vector(A.pc(cr["radius"], a0, 0))
        p1 = Vector(A.pc(cr["radius"], a0 + 360.0 / n, 0))
        M_ = (p0 + p1) / 2
        d = (p1 - p0).normalized()
        nr = Vector((M_.x - A.CX, M_.y - A.CY, 0)).normalized()
        h = (p1 - p0).length / 2 - 0.27
        spring, rise = 3.82, 0.56
        profs, line_in = [], []
        K = AM.ARCH_SEG
        for k in range(K + 1):
            t = math.pi - math.pi * k / K
            c = M_ + d * (h * math.cos(t)) + Vector((0, 0, spring + rise * math.sin(t)))
            nv = Vector((0, 0, 1)) * (math.sin(t) / rise) + d * (math.cos(t) / h)
            nv.normalize()
            q = c + nv * 0.1
            profs.append([tuple(c - nr * 0.08), tuple(c + nr * 0.08), tuple(q + nr * 0.08), tuple(q - nr * 0.08)])
            line_in.append(tuple(c - nr * 0.09 - nv * 0.004))
        o = A.loft("ATR_圆厅拱券", profs, G["white"], smooth=True)
        o.data.set_sharp_from_angle(angle=math.radians(46.0))
        AM.ASIS.add(o.data.name)
        kit.tag(o, float_ok=True, label_zh="拱券")
        o = A.tube("ATR_圆厅拱券金线", line_in, 0.014, G["gold"], seg=6)
        AM.ASIS.add(o.data.name)
        kit.tag(o, float_ok=True)
        k_ = M_ + Vector((0, 0, spring + rise + 0.07))
        o = kit.beveled_box((0.2, 0.14, 0.2), tuple(k_ - nr * 0.03), math.degrees(math.atan2(d.y, d.x)), G["gold"],
                            "ATR_圆厅拱券心石", width=0.02)
        kit.tag(o, float_ok=True)


def _wall_frame(A, G, wall, u0, u1, z0, z1, name):
    """墙面金线框（贴墙，出 1.6 cm）。wall: ('x', 墙内皮 x, 朝房间方向)。"""
    axis, pos, sg = wall
    t, dp = 0.035, 0.018

    def bx(cu, cz, su, sz):
        if axis == "x":
            o = kit.box((dp, su, sz), (pos + sg * dp / 2, cu, cz), None, G["gold"], name)
        else:
            o = kit.box((su, dp, sz), (cu, pos + sg * dp / 2, cz), None, G["gold"], name)
        kit.tag(o, float_ok=True)
    for inset in (0.0, 0.09):
        a, b, c, d = u0 + inset, u1 - inset, z0 + inset, z1 - inset
        tt = t if inset == 0 else 0.012
        bx((a + b) / 2, c, b - a, tt)
        bx((a + b) / 2, d, b - a, tt)
        bx(a, (c + d) / 2, tt, d - c)
        bx(b, (c + d) / 2, tt, d - c)


def walls_dress(A, G):
    A.grp("圆厅")
    E, W_, S, N = ("x", A.HX1 - 0.022, -1), ("x", A.HX0 + 0.022, 1), ("y", A.HY0 + 0.022, 1), ("y", A.HY1 - 0.022, -1)
    z0, z1 = A.F1 + 0.95, A.F1 + 3.55
    for wall, spans in ((E, [(9.2, 10.6), (12.4, 13.9), (15.5, 18.4)]), (W_, [(10.8, 12.9), (15.1, 18.4)]),
                        (S, [(2.3, 4.25), (-4.25, -2.3)]), (N, [(2.85, 3.75), (-3.75, -2.85)])):
        for u0, u1 in spans:
            _wall_frame(A, G, wall, u0, u1, z0, z1, "ATR_圆厅墙框")
    # 壁柱
    cap = F.B()
    g = (0.8, 0.66, 0.38)
    for k, a in enumerate((-55, 0, 55)):
        F.petal(cap, F.Rz(a) @ F.T(0.01, 0, 0), 0.24, 0.11, 78 if a == 0 else 70, -0.45, 0.3, g, g, 6, 3, None, rib=0.0)
    capme = cap.mesh("ATR_壁柱叶", G["gold"])
    for wall, us in ((E, [9.0, 10.78, 12.22, 14.05, 15.3, 18.65]), (W_, [5.35, 6.5, 10.55, 13.1, 14.85, 18.65]),
                     (S, [-6.65, -4.45, -2.05, 2.05, 4.45, 6.65]), (N, [-6.65, -3.95, -2.68, 2.68, 3.95, 6.65])):
        axis, pos, sg = wall
        for u in us:
            def at(d_, z):
                return (pos + sg * d_, u, z) if axis == "x" else (u, pos + sg * d_, z)
            dim = (lambda w, d_, h: (d_, w, h)) if axis == "x" else (lambda w, d_, h: (w, d_, h))
            for sz, z, m in ((dim(0.2, 0.03, A.CE1 - A.F1 - 0.5), A.F1 + 0.24, G["white"]),
                             (dim(0.28, 0.045, 0.24), A.F1, G["white"]),
                             (dim(0.28, 0.05, 0.07), A.CE1 - 0.27, G["gold"]),
                             (dim(0.3, 0.06, 0.08), A.CE1 - 0.09, G["gold"])):
                o = kit.beveled_box(sz, at(sz[0 if axis == "x" else 1] / 2, z), None, m, "ATR_圆厅壁柱",
                                    anchor="bottom", width=0.004)
                kit.tag(o, float_ok=True)
            o = bpy.data.objects.new("ATR_圆厅壁柱_金叶", capme)
            A.COLL.objects.link(o)
            o.location = at(0.015, A.CE1 - 0.34)
            o.rotation_euler = (0, 0, math.atan2(0 if axis == "x" else sg, sg if axis == "x" else 0))
            kit.tag(o, float_ok=True)
    A.grp("回廊")
    z0, z1 = A.F2 + 0.5, A.F2 + 2.95
    for wall, spans in ((E, [(6.6, 10.9), (13.2, 17.4)]), (W_, [(5.35, 6.9), (9.1, 10.9), (13.1, 14.4), (15.6, 17.3)]),
                        (S, [(-4.25, -1.8), (1.8, 4.25)]), (N, [(-6.6, -2.3), (2.3, 6.6)])):
        for u0, u1 in spans:
            _wall_frame(A, G, wall, u0, u1, z0, z1, "ATR_回廊墙框")


def ceilings(A, G, tex_dir):
    img = PT.fresco(os.path.join(tex_dir, "吊顶花天.png"))
    m = PT.tex_mat(img, "吊顶花天_ATR", rough=0.75, emit=0.06)
    bpy.context.view_layer.update()
    for name in ("ATR_圆厅吊顶", "ATR_回廊吊顶"):
        o = bpy.data.objects[name]
        o.data.materials.clear()
        o.data.materials.append(m)
        mw = o.matrix_world.copy()
        A.set_uv(o, lambda co, mw=mw: (((mw @ co).x - A.CX) / 13.8 + 0.5, ((mw @ co).y - A.CY) / 13.8 + 0.5))
    # 洞口和吊顶的金色线脚圈
    A.grp("圆厅")
    for z, room in ((A.CE1, "圆厅"), (A.CE2, "回廊")):
        A.grp(room)
        for r, rr in ((5.215, 0.03), (5.64, 0.022), (6.65, 0.026)):
            o = A.tube("ATR_%s顶金圈" % room, [A.pc(r, a, z - rr * 0.6) for a in np.arange(0, 360.01, 6)], rr, G["gold"],
                       seg=6)
            kit.tag(o, float_ok=True)


def floor_inlay(A, G):
    """大理石花形嵌花（3 mm，平的）。"""
    A.grp("圆厅")
    z0, z1 = A.F1 + 0.0002, A.F1 + 0.003

    def almond(a, r0, r1, hw, m, name, edge=True, z1_=z1):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        side = []
        for i in range(13):
            t = i / 12
            u = r0 + (r1 - r0) * t
            v = hw * math.sin(math.pi * t) ** 0.8 * (0.55 + 0.45 * t ** 0.5)
            side.append((u, v))
        loc = side + [(u, -v) for u, v in reversed(side[1:-1])]
        poly = [(A.CX + u * ca - v * sa, A.CY + u * sa + v * ca) for u, v in loc]
        o = kit.extrude_polygon(poly, z0, z1_, m, name=name)
        kit.tag(o, role="floor", room="F1_HALL")
        if edge:
            o = A.tube(name + "_铜边", [(x, y, z1_) for x, y in poly + poly[:1]], 0.009, G["brass"], seg=4)
            kit.tag(o, role="floor", room="F1_HALL", float_ok=True)
    for k in range(24):
        a = 15 * k
        if a in (0,):
            continue
        r1 = 5.08 if k % 2 == 0 else 4.5
        hw = 0.30 if k % 2 == 0 else 0.22
        if a in (15, 345):
            r1 = min(r1, 3.95)          # 让开电梯井
        almond(a, 3.3, r1, hw, G["rose_marble"] if k % 2 == 0 else G["green_marble"], "ATR_圆厅地花")
    for k in range(16):
        almond(22.5 * k + 11.25, 1.12, 2.35 if k % 2 == 0 else 1.9, 0.2 if k % 2 == 0 else 0.15,
               G["rose_marble"] if k % 2 == 0 else G["brass"], "ATR_圆厅地花内圈", edge=(k % 2 == 0), z1_=z1 + 0.0005)


# ================================================================ 网页 / 手机：换薄片
def make_cards(tex_dir):
    order = sorted(LIB)
    path = os.path.join(tex_dir, "花卡图集.png")
    UV.update(F.render_atlas([(k, LIB[k]) for k in order], path, cell=292, cols=7))
    MAT["card"] = F.card_mat(path, "花卡_ATR", emit=0.22)
    MAT["card_m"] = F.card_mat(path.replace(".png", "_手机.png"), "花卡手机_ATR", emit=0.25)
    PT.card_maps(path, MAT["card"])
    kit.log("花卡图集 %d 格" % len(order))


def _kind_of(key):
    return {"c": "clump", "f": "clump", "b": "clump", "g": "clump", "r": "raceme", "o": "spray"}[key[0]]


def _view_z(nt):
    """相机看过来的方向的竖直分量：>0 是从上往下看，<0 是从下往上看。和面的法线朝向无关。"""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Incoming"], sep.inputs[0])
    return sep.outputs["Z"]


def only_from_above(nt, alpha, target):
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.0
    nt.links.new(_view_z(nt), gt.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(alpha, mul.inputs[0])
    nt.links.new(gt.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], target)


def seen_from_below(m, above, below):
    """夹层里的花瓣是半透的：仰看时自发光调到 below，俯看还是 above。"""
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "LESS_THAN"
    lt.inputs[1].default_value = 0.0
    nt.links.new(_view_z(nt), lt.inputs[0])
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = below - above
    add.inputs[2].default_value = above
    nt.links.new(lt.outputs[0], add.inputs[0])
    nt.links.new(add.outputs[0], bs.inputs["Emission Strength"])


def web_swap(A):
    """高精花换成贴图薄片；眼前一圈再加低面真花瓣。"""
    cards = {k: F.card_mesh("ATR_花卡_%s" % k, UV[k], MAT["card"], _kind_of(k)) for k in LIB}
    for o, key, kind in REC:
        o.data = cards[key]
    for o in [o for o in bpy.data.objects if o.name.startswith(("ATR_踏步压花朵", "ATR_平台压花朵"))]:
        bpy.data.objects.remove(o, do_unlink=True)          # 网页版：花和影拍成图贴在夹层上
    fm = bpy.data.materials.get("压花夹层_ATR")
    if fm is not None:
        tx = fm.node_tree.nodes["压花贴图"]
        tx.image = bpy.data.images["ATR_压花图集"]
        fm.node_tree.links.new(tx.outputs["Alpha"], fm.node_tree.nodes.get("Principled BSDF").inputs["Alpha"])  # 网页认直连
        fm.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"].default_value = 0.18
    A.grp("花柱")
    rng = random.Random(77)
    lows = []
    for s in (0, 1, 2):
        st = F.STAGES[s]
        lows.append(F.rose(st, rng, True, 1.05).mesh("ATR_近花_玫瑰_%d" % s, MAT["petal"]))
        lows.append(F.hydrangea(st, rng, True, 0.072).mesh("ATR_近花_绣球_%d" % s, MAT["petal"]))
        lows.append(F.orchid(st, rng, True).mesh("ATR_近花_兰_%d" % s, MAT["petal"]))
    n = 0
    z = A.F1 + 0.62
    k = 0
    while z < 3.1:
        for j in range(6):
            th = k * 23 + 60 * j + rng.uniform(-14, 14)
            si = 0 if z < 1.5 else (1 if z < 2.4 else 2)
            me = lows[si * 3 + (j + k) % 3]
            o = bpy.data.objects.new("ATR_花柱近花", me)
            A.COLL.objects.link(o)
            o.location = A.pc(rng.uniform(0.855, 0.875), th, z + rng.uniform(-0.1, 0.1))
            o.rotation_euler = (F.Rz(th) @ F.Ry(rng.uniform(65, 105)) @ F.Rz(rng.uniform(0, 360))).to_euler()
            sc = 1.5 if (j + k) % 3 == 2 else 1.05
            o.scale = (sc, sc, sc)
            kit.tag(o, float_ok=True, label_zh="花柱里的花", module="ATR", level="F1")
            n += 1
        z += 0.2
        k += 1
    kit.log("网页版换薄片 %d 个，近处真花瓣 %d 朵" % (len(REC), n))


def mobile_swap(A):
    """手机版：图集减半；花团抽稀、放大一点，近花去掉。"""
    cards = {k: F.card_mesh("ATR_花卡手机_%s" % k, UV[k], MAT["card_m"], _kind_of(k)) for k in LIB}
    rng = random.Random(5)
    idx = {}
    gone = 0
    for o, key, kind in REC:
        idx[kind] = idx.get(kind, 0) + 1
        i = idx[kind]
        drop = ((kind == "clump" and i % 3 == 0) or (kind == "foliage" and i % 3 != 0) or (kind == "raceme" and i % 4 == 0)
                or (kind == "vine" and i % 2 == 0) or (kind == "bouquet" and i % 6 in (1, 3)) or
                (kind == "spray" and i % 2 == 0) or key[0] == "g" or (key[0] == "b" and i % 4 != 0))
        if drop:
            bpy.data.objects.remove(o, do_unlink=True)
            gone += 1
            continue
        o.data = cards[key]
        if kind in ("clump", "foliage"):
            o.scale = tuple(v * (1.12 if o.location.z < A.FC["z"][1] - 0.4 else 1.0) for v in o.scale)
    for o in bpy.data.objects:          # 手机版：宫殿小件不倒角
        if o.name.startswith(("ATR_圆厅壁柱", "ATR_圆厅拱券心石", "ATR_圆厅柱头_顶板")) and o.type == "MESH":
            o.modifiers.clear()
    for o in [o for o in bpy.data.objects if o.name.startswith("ATR_花柱近花")]:
        bpy.data.objects.remove(o, do_unlink=True)
    kit.log("手机版薄片：去掉 %d" % gone)


# ================================================================ 壁灯和补光
def _quiet(o, glossy=False):
    """灯本身不进镜头、不在玻璃里成像（不然就是一团团白斑）。"""
    o.visible_camera = False
    o.visible_transmission = False
    o.visible_glossy = glossy


def _smooth_path(pts, n):
    """过原来几个点的圆顺线（Catmull-Rom），每段分 n 节；两头和中间点位置不变。"""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    out.append(tuple(P[-2]))
    return out


def sconces(A, G):
    """两头烛台壁灯：12 根圆柱朝里一面 + 一、二层墙上金框中间。挂在 2.3 m 以上，够不着。"""
    flame = mat.paint("#FFE3AE", 0.4, name="烛火_ATR")
    b = flame.node_tree.nodes.get("Principled BSDF")
    b.inputs["Emission Color"].default_value = (1.0, 0.66, 0.3, 1)
    b.inputs["Emission Strength"].default_value = 9.0
    wax = mat.paint("#F4EBDA", 0.5, name="蜡烛_ATR")
    fl_me = None
    cr = A.AT["rotunda_columns"]
    spots = []          # (墙面点 x,y,z, 朝房间的单位向量 nx,ny, 组)
    R = cr["radius"] - cr["diameter"] / 2
    for i in range(cr["count"]):
        a = math.radians(cr["start_angle_deg"] + 360.0 / cr["count"] * i)
        spots.append((A.CX + R * math.cos(a), A.CY + R * math.sin(a), A.F1 + 2.45, -math.cos(a), -math.sin(a), "圆厅"))
    E, W_, S, N = A.HX1 - 0.022, A.HX0 + 0.022, A.HY0 + 0.022, A.HY1 - 0.022
    for x, y, nx, ny in ((E, 9.9, -1, 0), (E, 16.95, -1, 0), (W_, 11.85, 1, 0), (W_, 16.75, 1, 0),
                         (3.3, N, 0, -1), (-3.3, N, 0, -1), (3.27, S, 0, 1), (-3.27, S, 0, 1)):
        spots.append((x, y, A.F1 + 2.3, nx, ny, "圆厅"))
    for x, y, nx, ny in ((E, 8.75, -1, 0), (E, 15.3, -1, 0), (W_, 10.0, 1, 0), (W_, 13.75, 1, 0),
                         (4.45, N, 0, -1), (-4.45, N, 0, -1), (3.0, S, 0, 1), (-3.0, S, 0, 1)):
        spots.append((x, y, A.F2 + 1.75, nx, ny, "回廊"))
    for i, (x, y, z, nx, ny, gn) in enumerate(spots):
        A.grp(gn)
        ang = math.degrees(math.atan2(ny, nx))
        tx, ty = -ny, nx

        def q(out, side, dz):
            return (x + nx * out + tx * side, y + ny * out + ty * side, z + dz)
        o = kit.beveled_box((0.022, 0.1, 0.26), q(0.012, 0, 0), (0, 0, ang), G["gold"], "ATR_壁灯_底板", width=0.008)
        kit.tag(o, float_ok=True, label_zh="烛台壁灯")
        cups, waxes = [], []
        for s in (-1, 1):
            arm = A.tube("ATR_壁灯_弯臂", _smooth_path([q(0.02, 0, -0.07), q(0.085, s * 0.05, -0.135),
                                                       q(0.14, s * 0.11, -0.09), q(0.15, s * 0.135, 0.015)], 3),
                         0.008, G["gold"], seg=6)
            kit.tag(arm, float_ok=True)
            c = q(0.15, s * 0.135, 0)
            cups.append((c[0], c[1], z + 0.012, z + 0.03, 0.03))
            waxes.append((c[0], c[1], z + 0.03, z + 0.17, 0.012))
            pos = (c[0], c[1], z + 0.172)
            if fl_me is None:
                f = kit.lathe([(0, 0), (0.011, 0.012), (0.009, 0.028), (0, 0.058)], 10, pos, mat=flame,
                              name="ATR_壁灯_火苗")
                fl_me = f.data
            else:
                f = bpy.data.objects.new("ATR_壁灯_火苗", fl_me)
                A.COLL.objects.link(f)
                f.location = pos
            kit.tag(f, web_role="lamp", float_ok=True)
        dish = A.cyls("ATR_壁灯_蜡盘", cups, G["gold"], seg=48)
        dish.data.set_sharp_from_angle(angle=math.radians(46.0))
        AM.CYLS[dish.data.name] = [(x_, y_, z0_, z1_, r_) for x_, y_, z0_, z1_, r_ in cups]
        kit.tag(dish, float_ok=True)
        kit.tag(A.cyls("ATR_壁灯_蜡烛", waxes, wax, seg=8), float_ok=True)
        lt = kit.light("point", q(0.27, 0, 0.2), 8 if gn == "圆厅" else 6, 2600, size=0.07,
                       name="ATR_壁灯光_%d" % i, web_role="night_light")
        lt["x_bake_only"] = True
        _quiet(lt)
    kit.log("烛台壁灯 %d 盏" % len(spots))


def quiet_lamps():
    for o in bpy.data.objects:       # 踏步玻璃不挡光：里面封着的花才照得亮
        if o.type == "MESH" and o.name.startswith(("ATR_踏步玻璃", "ATR_楼梯平台")):
            o.visible_shadow = False
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.name.startswith("ATR_"):
            _quiet(o, glossy=not o.name.startswith(("ATR_花柱暖光", "ATR_轿厢灯光", "ATR_壁灯光")) and not o.get("x_bake_only"))

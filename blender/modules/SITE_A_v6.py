# -*- coding: utf-8 -*-
"""SITE_A 第 6 版的新几何（只用 numpy，不碰 bpy）：花拱缠藤和玫瑰、小路两边的真花丛、花头图集。
SITE_A_园.py 建模时调它；qa/R5/SITE_A/v6/改.py 直接改线上 glb 时也调它，两边同一份。
坐标是 Blender 的（z 朝上），uv 的 v 朝上。一份几何 = {料名: [顶点, 法线, uv, 三角]}。"""
import json
import math
import os
import random
import struct
import zlib
import numpy as np

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R, H0, NS = .76, 2.15, 24                     # 拱半径、起拱高、拱弯段数
POST = H0 - .04
LEN = 2 * POST + math.pi * R
# 爬藤贴图里叶子最密的一竖条、单朵花的方框（v 朝上）
VINE = {0: dict(col=(.365, .635), v=(.22, .84), bloom=[(.682, .850, .727, .898), (.643, .791, .695, .842),
                                                      (.647, .367, .688, .412), (.356, .236, .406, .295)]),
        1: dict(col=(.432, .708), v=(.24, .84), bloom=[(.432, .664, .492, .723), (.617, .898, .668, .947),
                                                      (.555, .904, .602, .959), (.295, .543, .359, .609)])}
BUD_UV = {0: (.704, .874), 1: (.462, .693)}
HEAD_MAT = "SITE_A_刺绣花头"
FLAT_MAT = "SITE_A_路边花团"           # 5 格横排：红粉白黄紫
PUFF_MAT = "SITE_A_花拱藤团"          # 毛边的花叶团（从爬藤贴图裁出来的，4 格横排：0 1 粉，2 3 白）


class Geo(dict):
    def quad(self, m, p, uv, n=None):
        P = np.asarray(p, float)
        if n is None:
            n = np.cross(P[1] - P[0], P[3] - P[0])
            n = n / (np.linalg.norm(n) + 1e-12)
            if n[2] < -1e-3:
                P, uv, n = P[[1, 0, 3, 2]], [uv[1], uv[0], uv[3], uv[2]], -n
        self.add(m, P, [n] * 4, uv, [(0, 1, 2), (0, 2, 3)])

    def add(self, m, v, n, uv, f):
        g = self.setdefault(m, [[], [], [], []])
        k = len(g[0])
        g[0] += [tuple(x) for x in v]
        g[1] += [tuple(x) for x in n]
        g[2] += [tuple(x) for x in uv]
        g[3] += [tuple(i + k for i in t) for t in f]

    def tris(self):
        return sum(len(g[3]) for g in self.values())


def unit(a):
    a = np.asarray(a, float)
    return a / (np.linalg.norm(a) + 1e-12)


# ---------------------------------------------------------------- 总图：花坛、花拱位置
def _pip(p, poly):
    x, y, c = p[0], p[1], False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _seg(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy + 1e-12)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def beds():
    P = json.load(open(os.path.join(ROOT, "00-设计", "master_plan.json"), encoding="utf-8"))["outdoor"]
    out = []
    for fb in P["flowerbeds"]:
        poly = [tuple(p) for p in fb["polygon"]]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
        poly = poly if area > 0 else poly[::-1]
        feat = tuple(fb["feature"]["location"])
        ips = []
        for ip in fb["inner_paths"]:
            a, b = np.array(ip["centerline"][0], float), np.array(ip["centerline"][-1], float)
            if np.linalg.norm(a - feat) > np.linalg.norm(b - feat):
                a, b = b, a
            d = unit(b - a)
            p = b.copy()
            for _ in range(400):
                if not _pip(p, poly):
                    break
                p = p + d * .05
            p = p + d * .1
            ips.append((tuple(a), tuple(p)))
        out.append(dict(id=fb["id"], poly=poly, feat=feat, inner_paths=ips))
    return out


def arch_spots():
    m = json.load(open(os.path.join(ROOT, "web", "media-plan.json"), encoding="utf-8"))
    pp = [(it["pos"][0], it["pos"][1]) for it in m["items"] if it.get("kind") == "pano" and it["pos"][2] < 4]
    out = []
    for bd in beds():
        F = np.array(bd["feat"])
        for k, ip in enumerate(bd["inner_paths"]):
            a, b = np.array(ip[0]), np.array(ip[-1])
            e, s = (b, a) if np.linalg.norm(b - F) > np.linalg.norm(a - F) else (a, b)
            d = unit(e - s)
            c = e - d * .55
            if min(math.hypot(c[0] - x, c[1] - y) for x, y in pp) < 3.6:
                continue
            out.append((bd["id"], k, (float(c[0]), float(c[1])), (float(d[0]), float(d[1]))))
    return out


# ---------------------------------------------------------------- 花拱
def path_at(c, d, dd, s):
    """拱杆上走了 s 米处：位置、切向、横向 e1（沿路）、e2（拱面里）。"""
    d3 = np.array([d[0], d[1], 0.0])
    nrm = np.array([-d[1], d[0], 0.0])
    o = np.array([c[0], c[1], 0.0]) + d3 * dd
    z = np.array([0.0, 0.0, 1.0])
    if s <= POST:
        P, T = o - nrm * R + z * (.04 + s), z
    elif s <= POST + math.pi * R:
        a = math.pi - (s - POST) / R
        P, T = o + nrm * (R * math.cos(a)) + z * (H0 + R * math.sin(a)), nrm * math.sin(a) - z * math.cos(a)
    else:
        P, T = o + nrm * R + z * (H0 - (s - POST - math.pi * R)), -z
    T = unit(T)
    e1 = d3
    e2 = unit(np.cross(T, e1))
    return P, T, e1, e2


def depths(j):
    return (-.2, .2)[j]


def tube(c, d, dd, lod):
    """铁杆：拱弯 24 段。电脑档方管，手机档三棱。"""
    mob = lod == "mob"
    ss = [0.0, POST] + [POST + math.pi * R * i / NS for i in range(1, NS)] + [POST + math.pi * R, LEN]
    nsd = 3 if mob else 4
    rad = .030 if mob else .031
    V, N, UV, F = [], [], [], []
    for i, s in enumerate(ss):
        P, T, e1, e2 = path_at(c, d, dd, s)
        for k in range(nsd):
            a = 2 * math.pi * (k + .5) / nsd
            n = e1 * math.cos(a) + e2 * math.sin(a)
            V.append(P + n * rad)
            N.append(n)
            UV.append((k / nsd, s))
    for i in range(len(ss) - 1):
        for k in range(nsd):
            a, b = i * nsd + k, i * nsd + (k + 1) % nsd
            F += [(a, b, b + nsd), (a, b + nsd, a + nsd)]
    V = np.array(V)
    # 让面朝外
    out = []
    for f in F:
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
        out.append(f if np.dot(n, N[f[0]] + N[f[1]] + N[f[2]]) >= 0 else (f[0], f[2], f[1]))
    g = Geo()
    g.add("铸铁_黑", V, N, UV, out)
    return g


def vine_arch(i, c, d, lod):
    """一座拱的藤：几条爬藤长片绕着两根杆拧，外面插大小不一的玫瑰和花苞、几撮探出来的叶。"""
    mob = lod == "mob"
    g = Geo()
    col = 1 if i % 3 == 0 else 0
    vm = "SITE_A_爬藤_%d" % col
    V = VINE[col]
    for j in range(2):
        rng = random.Random(900 + i * 7 + j)
        dd = depths(j)
        ribbons = 2 if mob else 3
        w = .40 if mob else .25
        nseg = 19 if mob else 40
        for k in range(ribbons):
            th0 = 2 * math.pi * k / ribbons + rng.uniform(-.3, .3) + j * .9
            for q in range(nseg):                   # 一小块一小块，互相压着、角度错开，边缘才不像布条
                sq = min(max(LEN * (q + .5 + rng.uniform(-.3, .3)) / nseg, .06), LEN - .06)
                P, T, e1, e2 = path_at(c, d, dd, sq)
                th = th0 + 1.7 * sq + rng.uniform(-.45, .45)
                n = e1 * math.cos(th) + e2 * math.sin(th)
                b = unit(np.cross(T, n))
                phi = rng.uniform(0, 6.283)          # 团是圆的，随便转
                ax = T * math.cos(phi) + b * math.sin(phi) + n * rng.uniform(-.3, .3)
                bx = b * math.cos(phi) - T * math.sin(phi) + n * rng.uniform(-.3, .3)
                hw = w * rng.uniform(.46, .68)
                hl = hw * rng.uniform(.9, 1.2)
                C = P + n * (.04 + rng.uniform(0, .045))
                g.add(PUFF_MAT, [C - ax * hl - bx * hw, C - ax * hl + bx * hw, C + ax * hl + bx * hw, C + ax * hl - bx * hw],
                      [n] * 4, puff_uv(2 * col + rng.randrange(2)), [(0, 1, 2), (0, 2, 3)])
        # 玫瑰：大小不一
        nb = 9 if mob else 46
        for m in range(nb):
            s = .25 + (LEN - .5) * (m + rng.random()) / nb
            P, T, e1, e2 = path_at(c, d, dd, s)
            th = rng.uniform(0, 6.283)
            if m % 3 == 0:                          # 三朵里一朵正朝小路
                th = 0.0 if j else math.pi
                th += rng.uniform(-.5, .5)
            n = e1 * math.cos(th) + e2 * math.sin(th)
            ctr = P + n * rng.uniform(.10, .165) + T * rng.uniform(-.06, .06)
            face = unit(n + np.array([rng.gauss(0, .35), rng.gauss(0, .35), rng.gauss(0, .3)]))
            r = rng.choice([.030, .040, .050, .058, .068, .074] if mob else [.030, .040, .050, .058, .068, .080]) * (1.08 if mob else 1.0)
            x = unit(np.cross(face, T if abs(np.dot(face, T)) < .9 else e1))
            y = np.cross(face, x)
            bu0, bv0, bu1, bv1 = rng.choice(V["bloom"])
            cu, cv, ru, rv = (bu0 + bu1) / 2, (bv0 + bv1) / 2, (bu1 - bu0) / 2, (bv1 - bv0) / 2
            spin = rng.uniform(0, 6.283)
            vs, ns, uv = [ctr - face * r * .3], [face], [(cu, cv)]
            for t in range(6):
                a = 2 * math.pi * t / 6 + spin
                rim = x * math.cos(a) + y * math.sin(a)
                vs.append(ctr + rim * r + face * r * .12)
                ns.append(unit(face + rim * .4))
                uv.append((cu + ru * math.cos(a), cv + rv * math.sin(a)))
            g.add(vm, vs, ns, uv, [(0, 1 + t, 1 + (t + 1) % 6) for t in range(6)])
        # 手机档：顺着杆两面包叶子，黑杆不露
        for m in range(22 if mob else 0):
            s = LEN * (m + .5) / 22
            P, T, e1, e2 = path_at(c, d, dd, s)
            th = rng.uniform(0, 6.283)
            for side_ in (0, math.pi):
                n = e1 * math.cos(th + side_) + e2 * math.sin(th + side_)
                bb = unit(np.cross(T, n))
                ctr = P + n * .04
                hl, hw = LEN / 22 * .72, rng.uniform(.085, .11)
                g.quad(HEAD_MAT, [ctr - T * hl - bb * hw, ctr - T * hl + bb * hw, ctr + T * hl + bb * hw,
                                  ctr + T * hl - bb * hw], tile_uv(6), n)
        # 花苞
        for m in range(0 if mob else 9):
            s = .35 + (LEN - .7) * (m + rng.random()) / 9
            P, T, e1, e2 = path_at(c, d, dd, s)
            th = rng.uniform(0, 6.283)
            n = e1 * math.cos(th) + e2 * math.sin(th)
            ctr = P + n * rng.uniform(.14, .2)
            ax = unit(n + np.array([0, 0, .8]))
            x = unit(np.cross(ax, e1 + e2 * .3))
            y = np.cross(ax, x)
            r = rng.uniform(.011, .016)
            vs = [ctr + ax * r * 2.2, ctr - ax * r, ctr + x * r, ctr + y * r, ctr - x * r, ctr - y * r]
            ns = [unit(v - ctr) for v in vs]
            bu, bv = BUD_UV[col]
            uv = [(bu + .004, bv), (bu - .004, bv), (bu, bv + .004), (bu, bv - .004), (bu + .003, bv + .003),
                  (bu - .003, bv - .003)]
            f = []
            for t in range(4):
                a, b = 2 + t, 2 + (t + 1) % 4
                f += [(0, a, b), (1, b, a)]
            g.add(vm, vs, ns, uv, f)
        # 探出来的叶
        for m in range(8 if mob else 40):
            s = .15 + (LEN - .3) * rng.random()
            P, T, e1, e2 = path_at(c, d, dd, s)
            th = rng.uniform(0, 6.283)
            n = e1 * math.cos(th) + e2 * math.sin(th)
            ctr = P + n * rng.uniform(.08, .17)
            face = unit(n + np.array([rng.gauss(0, .6), rng.gauss(0, .6), .4]))
            x = unit(np.cross(face, T if abs(np.dot(face, T)) < .9 else e1))
            y = np.cross(face, x)
            r = rng.uniform(.045, .07)
            a = rng.uniform(0, 6.283)
            x, y = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
            g.quad(HEAD_MAT, [ctr - x * r - y * r, ctr + x * r - y * r, ctr + x * r + y * r, ctr - x * r + y * r],
                   tile_uv(6), face)
    nrm, c2 = unit(np.array([-d[1], d[0], 0.0])), np.array(c, float)
    for G in g.values():                            # 走得通：离地 2.3 米以下不许伸进拱中间 1.12 米，也不许扎进地里
        for i, p in enumerate(G[0]):
            p = np.array(p, float)
            lat = float((p[:2] - c2) @ nrm[:2])
            if p[2] < 2.3 and abs(lat) < .56:
                p += nrm * (math.copysign(.56, lat) - lat)
            p[2] = max(p[2], .02)
            G[0][i] = tuple(p)
    return g


# ---------------------------------------------------------------- 小路两边的花丛
def tile_uv(i):
    """图集 4x2：0 紫三色堇枝 1 蓝白三色堇枝 2 勿忘我团 3 雏菊枝 4 叶座 5 单朵紫堇 6 一撮叶 7 单朵白堇"""
    u0, v1 = (i % 4) * .25, 1 - (i // 4) * .5
    return [(u0 + .004, v1 - .492), (u0 + .246, v1 - .492), (u0 + .246, v1 - .008), (u0 + .004, v1 - .008)]


BAND_IN, BAND_OUT = .66, 1.40


def band_points(bd, step):
    """路两边蓝紫花带里的落点（和 SITE_A_园.classify 的蓝紫区同一套条件）。"""
    rng = random.Random({"FB02": 1, "FB04": 3, "FB06": 5, "FB08": 7}.get(bd["id"], int(bd["id"][2:])) * 313)
    poly, feat, ips = bd["poly"], bd["feat"], bd["inner_paths"]
    edges = list(zip(poly, poly[1:] + poly[:1]))
    got, cell = [], {}

    def ok(p):
        if not _pip(p, poly) or min(_seg(p, a, b) for a, b in edges) < .46:
            return False
        dp = min(_seg(p, a, b) for a, b in ips)
        if dp < BAND_IN + .03 or dp > BAND_OUT:
            return False
        if math.hypot(p[0] - feat[0], p[1] - feat[1]) < 1.99:
            return False
        i, j = int(p[0] // step), int(p[1] // step)
        return not any((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < (step * .80) ** 2
                       for a in (-1, 0, 1) for b in (-1, 0, 1) for q in cell.get((i + a, j + b), ()))
    for a, b in ips:                                   # 随机撒点（不排行），撒到插不下为止
        a, b = np.array(a), np.array(b)
        d = unit(b - a)
        nrm = np.array([-d[1], d[0]])
        L = float(np.linalg.norm(b - a))
        for side in (-1, 1):
            for _ in range(int(L / step * 60)):
                p = a + d * rng.uniform(0, L) + nrm * side * rng.uniform(BAND_IN + .03, BAND_OUT)
                p = (float(p[0]), float(p[1]))
                if ok(p):
                    got.append(p)
                    cell.setdefault((int(p[0] // step), int(p[1] // step)), []).append(p)
    return got, rng


LOD = dict(web=dict(step=.215), mob=dict(step=.35))          # 丛与丛中心至少 step×0.8


def clumps(bd, lod, z=.12):
    mob = lod == "mob"
    pts, rng = band_points(bd, **LOD[lod])
    north = bd["id"] in ("FB05", "FB06", "FB07", "FB08")
    g = Geo()

    def flat(x, y, zz, r, tile, tilt, az):
        a = rng.uniform(0, 6.283)
        ex, ey = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        up = np.array([math.cos(az), math.sin(az), 0])
        ex = ex + np.array([0, 0, 1]) * (np.dot(ex, up) * tilt)
        ey = ey + np.array([0, 0, 1]) * (np.dot(ey, up) * tilt)
        c = np.array([x, y, zz])
        g.quad(HEAD_MAT, [c - ex * r - ey * r, c + ex * r - ey * r, c + ex * r + ey * r, c - ex * r + ey * r],
               tile_uv(tile))
    for x, y in pts:
        q = rng.random()
        if north:
            main, single = (2, 7) if q < .66 else ((1, 7) if q < .86 else (3, 7))
        else:
            main, single = (0, 5) if q < .7 else ((1, 7) if q < .86 else (3, 7))
        k = rng.uniform(.72, 1.3)
        zz = z + rng.uniform(-.012, .03)
        flat(x, y, zz + .012 + rng.uniform(0, .015), (.19 if mob else .138) * k, main if mob else 4, rng.uniform(-.12, .12),
             rng.uniform(0, 6.3))
        for t in range(1 if mob else 2):               # 手机档：底下一枝整花、上面再歪一枝
            a = rng.uniform(0, 6.283)
            o = rng.uniform(.13, .2) if mob else rng.uniform(.02, .06)      # 手机档：第二片挪开去填缝
            flat(x + o * math.cos(a), y + o * math.sin(a), zz + .048 + .03 * t + rng.uniform(0, .02),
                 (.15 if mob else .09) * k, main, rng.uniform(.1, .5), a + math.pi)
        if not mob:
            a = rng.uniform(0, 6.283)
            flat(x + .05 * math.cos(a), y + .05 * math.sin(a), zz + .085 + rng.uniform(0, .035),
                 .033 * k, single, rng.uniform(.2, .7), a + math.pi)                                  # 一张立着的叶，蹲下看有厚度
            a = rng.uniform(0, 6.283)
            ex = np.array([math.cos(a), math.sin(a), 0]) * .085
            c = np.array([x, y, zz - .015])
            g.quad(HEAD_MAT, [c - ex, c + ex, c + ex + (0, 0, .09), c - ex + (0, 0, .09)], tile_uv(6))
        if not mob and rng.random() < .6:                 # 丛缝里的碎叶，不露一块平底
            a = rng.uniform(0, 6.283)
            flat(x + .11 * math.cos(a), y + .11 * math.sin(a), z + .004 + rng.uniform(0, .012), .062, 6,
                 rng.uniform(.1, .45), a)
    if mob:                                     # 手机档花头大：探进小路的整朵往外挪，两边花头之间 ≥0.90 米
        V = g[HEAD_MAT][0]
        V2, _ = push_off(V, np.arange(len(V)) // 4, path_segs())
        g[HEAD_MAT][0] = [tuple(v) for v in V2]
    return g


def path_segs():
    return np.array([(a, b) for bd in beds() for a, b in bd["inner_paths"]], float)


def push_off(V, groups, segs, dmin=.46, zmax=.5):
    """贴地的小花离小路中线不到 dmin 的，整朵往外挪。V：n×3；groups：每个顶点属于哪一朵。返回 (新顶点, 挪了几朵次)。"""
    V = np.array(V, float)
    A, D = segs[:, 0], segs[:, 1] - segs[:, 0]
    moved = 0
    for _ in range(3):
        t = np.clip(((V[:, None, :2] - A) * D).sum(2) / (D * D).sum(1), 0, 1)
        off = V[:, None, :2] - A - t[..., None] * D
        d = np.hypot(off[..., 0], off[..., 1])
        j = d.argmin(1)
        dm = d[np.arange(len(V)), j]
        for gid in np.unique(groups[(dm < dmin) & (V[:, 2] < zmax)]):
            m = np.nonzero(groups == gid)[0]
            k = m[dm[m].argmin()]
            s, c = j[k], V[m, :2].mean(0)
            u = c - A[s] - np.clip((c - A[s]) @ D[s] / (D[s] @ D[s]), 0, 1) * D[s]
            V[m, :2] += u / (np.linalg.norm(u) + 1e-9) * (dmin - dm[k] + .004)
            moved += 1
    return V, moved


# ---------------------------------------------------------------- 花头图集
def _lin(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


class Canvas:
    def __init__(self, n):
        self.n = n
        self.a = np.zeros((n, n, 4), np.float32)

    def _box(self, cx, cy, r):
        x0, x1 = max(0, int(cx - r)), min(self.n, int(cx + r) + 2)
        y0, y1 = max(0, int(cy - r)), min(self.n, int(cy + r) + 2)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        return (slice(y0, y1), slice(x0, x1)), xx - cx, yy - cy

    def paint(self, sl, mask, rgb, shade=.0):
        a = self.a[sl]
        if shade:
            s = np.roll(mask, (6, 5), (0, 1)) & ~mask & (a[..., 3] > 0)
            a[..., :3][s] *= 1 - shade
        a[..., :3][mask] = rgb[mask] if rgb.ndim == 3 else rgb
        a[..., 3][mask] = 1

    def leaf(self, cx, cy, ang, L, W, col, rng):
        sl, x, y = self._box(cx, cy, L + 4)
        u = (x * math.cos(ang) + y * math.sin(ang)) / L
        v = -x * math.sin(ang) + y * math.cos(ang)
        hw = W / 2 * np.sin(np.clip(u, 0, 1) ** .72 * math.pi) * (1 + .06 * np.sin(u * 34))
        m = (u > 0) & (u < 1) & (np.abs(v) < hw)
        vn = np.abs(v) / (hw + 1e-3)
        sh = .72 + .42 * u + .1 * (v > 0) - .12 * vn
        rgb = col[None, None, :] * sh[..., None]
        vein = (np.abs(v) < 1.6) | ((np.abs(((u * 7 - vn * 1.6) % 1) - .5) < .06) & (vn < .85))
        rgb[vein] *= 1.32
        rgb *= (1 + (rng.random() - .5) * .18)
        self.paint(sl, m, np.clip(rgb, 0, 1), .28)

    def petal(self, cx, cy, ang, L, W, base, tip, blot=None, veins=True):
        sl, x, y = self._box(cx, cy, L * 1.1 + 4)
        u = (x * math.cos(ang) + y * math.sin(ang)) / L
        v = -x * math.sin(ang) + y * math.cos(ang)
        hw = W / 2 * np.sqrt(np.clip(1 - ((u - .58) / .46) ** 2, 0, 1)) * np.clip(.35 + u * 1.3, 0, 1)
        hw = hw * (1 + .045 * np.sin(np.arctan2(v, u * L) * 17))
        m = (u > 0) & (np.abs(v) < hw)
        t = np.clip(u, 0, 1)[..., None]
        rgb = base * (1 - t) + tip * t
        vn = v / (hw + 1e-3)
        rgb = rgb * (.9 + .22 * (1 - vn ** 2))[..., None] * (.82 + .3 * np.clip(u, 0, 1))[..., None]
        if veins:
            th = np.arctan2(v, u * L + 1)
            ln = (np.abs(np.sin(th * 13)) < .16) & (u < .72)
            rgb[ln] *= .78
        if blot is not None:
            edge = .52 + .09 * np.sin(np.arctan2(v, u * L) * 11)
            k = np.clip((edge - u) / .14, 0, 1)[..., None] * np.clip(1.3 - np.abs(vn) * 1.1, 0, 1)[..., None]
            rgb = rgb * (1 - k) + blot * k
        self.paint(sl, m, np.clip(rgb, 0, 1), .24)

    def disc(self, cx, cy, r, col, grain=0.0, rng=None):
        sl, x, y = self._box(cx, cy, r + 2)
        d = np.hypot(x, y)
        m = d < r
        rgb = col[None, None, :] * (1.1 - .35 * (d / r))[..., None]
        if grain:
            rgb = rgb * (1 + grain * np.sin(x * 2.1) * np.sin(y * 2.3))[..., None]
        self.paint(sl, m, np.clip(rgb, 0, 1))

    def pansy(self, cx, cy, r, kind, rng):
        base, tip, blot = {"violet": ("#4A1E9A", "#8E5CE8", "#140838"), "blue": ("#2438B8", "#7C9CFA", "#0E1450"),
                           "white": ("#D8D0F2", "#FCFAFF", "#3A1C78")}[kind]
        base, tip, blot = _lin(base), _lin(tip), _lin(blot)
        a = -math.pi / 2 + rng.uniform(-.5, .5)
        up = .82 if kind != "white" else 1.0
        for off in (-.55, .55):
            self.petal(cx, cy, a + off, r, r * 1.05, base * up, tip * up)
        for off in (-1.65, 1.65):
            self.petal(cx, cy, a + off, r * .9, r * .95, base, tip, blot)
        self.petal(cx, cy, a + math.pi, r * .98, r * 1.3, _lin("#B89CF0") if kind == "violet" else base, tip, blot)
        self.disc(cx, cy, r * .14, _lin("#FFC81E"), .25)
        self.disc(cx, cy, r * .05, _lin("#3A2A08"))

    def forget(self, cx, cy, r, rng):
        a0 = rng.uniform(0, 6.28)
        col = _lin(rng.choice(["#6FA8F4", "#5C92EC", "#8CC0FA", "#7BB0F2"]))
        for i in range(5):
            a = a0 + i * 1.2566
            self.petal(cx, cy, a, r, r * .95, col * .9, np.clip(col * 1.12, 0, 1), veins=False)
        self.disc(cx, cy, r * .3, _lin("#F8F4D8"))
        self.disc(cx, cy, r * .17, _lin("#F0B810"))

    def daisy(self, cx, cy, r, rng):
        a0 = rng.uniform(0, 6.28)
        for i in range(17):
            a = a0 + i * 6.283 / 17 + rng.uniform(-.08, .08)
            self.petal(cx, cy, a, r * rng.uniform(.9, 1.05), r * .3, _lin("#D8DCC8"), _lin("#FFFFFF"), veins=False)
        self.disc(cx, cy, r * .26, _lin("#F6B90A"), .35)


GREEN = ["#3D7A2A", "#4C8C30", "#336A24", "#5A9A38"]


def _down(c, n):
    """2 倍超采样缩回来，透明处按邻色补边。返回 (rgb, alpha)。"""
    a = c.a.reshape(n, 2, n, 2, 4)
    al = a[..., 3].mean((1, 3))
    rgb = (a[..., :3] * a[..., 3:]).sum((1, 3)) / np.maximum(a[..., 3].sum((1, 3))[..., None], 1e-6)
    has = al > .02
    for _ in range(12):
        acc, cnt = np.zeros_like(rgb), np.zeros(has.shape, np.float32)
        for sh in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            h2 = np.roll(has, sh, (0, 1))
            acc += np.roll(rgb, sh, (0, 1)) * h2[..., None]
            cnt += h2
        new = (~has) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][..., None]
        has |= new
    rgb[~has] = rgb[has].mean(0)
    return rgb, al


def puff_atlas(vines, n=256):
    """vines = [粉爬藤图, 白爬藤图]（浮点 RGBA，第一行是上沿）。返回 (n, 4n, 4)。
    每格：外面一圈叶，中间一团从藤图裁的花叶（不规则毛边），边上再压几片叶。"""
    out = np.zeros((n, 4 * n, 4), np.float32)
    S = n * 2
    h = S / 2
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rr, th = np.hypot(xx - h, yy - h), np.arctan2(yy - h, xx - h)
    for i in range(4):
        rng = random.Random(70 + i)
        V_, img = VINE[i // 2], vines[i // 2]
        H_, W_ = img.shape[:2]
        c = Canvas(S)

        def ring(cnt, r0, L, W):
            for k in range(cnt):
                a = k * 6.283 / cnt + rng.uniform(-.25, .25)
                c.leaf(h + r0 * S * math.cos(a), h + r0 * S * math.sin(a), a + rng.uniform(-.6, .6),
                       S * L * rng.uniform(.8, 1.15), S * W * rng.uniform(.85, 1.1), _lin(rng.choice(GREEN)), rng)
        ring(17, .2, .27, .15)
        side = (V_["col"][1] - V_["col"][0]) * W_
        x0 = V_["col"][0] * W_
        top, bot = (1 - V_["v"][1]) * H_, (1 - V_["v"][0]) * H_
        y0 = top + (bot - top - side) * (i % 2 * .7 + .15)
        sx = np.clip((x0 + (xx - h) / (.8 * S) * side + side / 2).astype(int), 0, W_ - 1)
        sy = np.clip((y0 + (yy - h) / (.8 * S) * side + side / 2).astype(int), 0, H_ - 1)
        crop = img[sy, sx]
        blob = S * (.33 + .035 * np.sin(5 * th + i) + .028 * np.sin(11 * th + 2 * i) + .018 * np.sin(23 * th))
        m = (rr < blob) & (crop[..., 3] > .5)
        c.a[..., :3][m] = crop[..., :3][m]
        c.a[..., 3][m] = 1
        for _ in range(9):
            a = rng.uniform(0, 6.283)
            c.leaf(h + .25 * S * math.cos(a), h + .25 * S * math.sin(a), a + rng.uniform(-1.0, 1.0),
                   S * rng.uniform(.13, .2), S * rng.uniform(.08, .11), _lin(rng.choice(GREEN)), rng)
        rgb, al = _down(c, n)
        out[:, i * n:(i + 1) * n, :3] = rgb
        out[:, i * n:(i + 1) * n, 3] = al
    return out


def puff_uv(i):
    u0 = i * .25
    return [(u0 + .004, .006), (u0 + .246, .006), (u0 + .246, .994), (u0 + .004, .994)]


def flat_atlas(grounds, n=256):
    """grounds = 红粉白黄紫五张花地图（浮点 RGBA）。返回 (n, 5n, 4)：每格一团同色毛边花，带一圈叶。"""
    out = np.zeros((n, 5 * n, 4), np.float32)
    S = n * 2
    h = S / 2
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rr, th = np.hypot(xx - h, yy - h), np.arctan2(yy - h, xx - h)
    for i, img in enumerate(grounds):
        rng = random.Random(90 + i)
        H_, W_ = img.shape[:2]
        c = Canvas(S)
        for k in range(16):
            a = k * 6.283 / 16 + rng.uniform(-.25, .25)
            c.leaf(h + .2 * S * math.cos(a), h + .2 * S * math.sin(a), a + rng.uniform(-.6, .6),
                   S * .27 * rng.uniform(.8, 1.1), S * .14, _lin(rng.choice(GREEN)), rng)
        side = W_ * .17                                  # 花地图一张 2 米，裁 0.34 米见方
        sx = ((W_ * .31 * (i + 1) + (xx - h) / S * side).astype(int)) % W_
        sy = ((H_ * .43 * (i + 1) + (yy - h) / S * side).astype(int)) % H_
        crop = img[sy, sx]
        blob = S * (.34 + .035 * np.sin(5 * th + i) + .028 * np.sin(11 * th + 2 * i) + .018 * np.sin(23 * th))
        m = (rr < blob) & (crop[..., 3] > .5)
        c.a[..., :3][m] = crop[..., :3][m]
        c.a[..., 3][m] = 1
        rgb, al = _down(c, n)
        out[:, i * n:(i + 1) * n, :3] = rgb
        out[:, i * n:(i + 1) * n, 3] = al
    return out


def flat_clumps(bd, tris_by_class, budget, size=(.085, .14), step=.2):
    """离小路 3 米内的平花地上架立体花团（同色）。tris_by_class = 5 个 (n,3,2) 的地面三角。先铺离路近的。"""
    rng = random.Random(int(bd["id"][2:]) * 977)
    poly, feat, ips = bd["poly"], bd["feat"], bd["inner_paths"]
    edges = list(zip(poly, poly[1:] + poly[:1]))
    T = [np.asarray(t, float).reshape(-1, 3, 2) for t in tris_by_class]

    def cls(p):
        for c, t in enumerate(T):
            if not len(t):
                continue
            a, b, cc = t[:, 0], t[:, 1], t[:, 2]
            s1 = (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[0] - a[:, 0])
            s2 = (cc[:, 0] - b[:, 0]) * (p[1] - b[:, 1]) - (cc[:, 1] - b[:, 1]) * (p[0] - b[:, 0])
            s3 = (a[:, 0] - cc[:, 0]) * (p[1] - cc[:, 1]) - (a[:, 1] - cc[:, 1]) * (p[0] - cc[:, 0])
            if (((s1 >= 0) & (s2 >= 0) & (s3 >= 0)) | ((s1 <= 0) & (s2 <= 0) & (s3 <= 0))).any():
                return c
        return None
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    got, cell = [], {}
    for _ in range(9000):
        p = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        dp = min(_seg(p, a, b) for a, b in ips)
        if dp < BAND_OUT + .08 or dp > 3.0 or not _pip(p, poly) or min(_seg(p, a, b) for a, b in edges) < .3:
            continue
        if math.hypot(p[0] - feat[0], p[1] - feat[1]) < 1.9:
            continue
        i, j = int(p[0] // step), int(p[1] // step)
        if any((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < step ** 2 for a in (-1, 0, 1) for b in (-1, 0, 1)
               for q in cell.get((i + a, j + b), ())):
            continue
        c = cls(p)
        if c is None:
            continue
        cell.setdefault((i, j), []).append(p)
        got.append((dp + rng.uniform(0, .5), p, c))
    got.sort()
    g = Geo()
    for _, (x, y), c in got[:budget]:
        a = rng.uniform(0, 6.283)
        r = rng.uniform(*size)
        ex = np.array([math.cos(a), math.sin(a), 0]) * r
        tilt = rng.uniform(.2, .75)
        ey = np.array([-math.sin(a) * math.cos(tilt), math.cos(a) * math.cos(tilt), math.sin(tilt)]) * r
        o = np.array([x, y, .175 + r * math.sin(tilt) * .6 + rng.uniform(0, .05)])
        u0 = c * .2
        g.quad(FLAT_MAT, [o - ex - ey, o + ex - ey, o + ex + ey, o - ex + ey],
               [(u0 + .003, .006), (u0 + .197, .006), (u0 + .197, .994), (u0 + .003, .994)])
    return g


def _lavender(n):
    """高的蓝紫花：下半截是绿叶，上半截才是花穗。"""
    S, rng = n * 2, random.Random(131)
    c = Canvas(S)

    def leaves(cnt, y0, y1, half):
        for _ in range(cnt):
            x = S * (.5 + rng.uniform(-half, half))
            c.leaf(x, S * rng.uniform(y0, y1), -math.pi / 2 + rng.uniform(-1.15, 1.15), S * rng.uniform(.12, .2),
                   S * rng.uniform(.05, .075), _lin(rng.choice(GREEN)), rng)
    leaves(110, .62, 1.0, .34)
    for i in range(23):                                   # 穗子稀一点、高低错开，穗与穗之间要透空
        bx = S * (.5 + rng.uniform(-.2, .2))
        tx, ty = S * (.12 + .76 * (i + rng.random()) / 23), S * rng.uniform(.06, .46)
        col = _lin(rng.choice(["#8A6BE0", "#9C82EE", "#7658CC", "#B29CF4", "#6E73E6"]))
        for k in range(90):
            t = k / 89
            c.disc(bx + (tx - bx) * t, S * .84 + (ty - S * .84) * t, S * .0042, _lin("#4C7A34"))
        for k in range(12):
            t = .6 + .4 * k / 11 + rng.uniform(-.012, .012)
            x, y = bx + (tx - bx) * t, S * .84 + (ty - S * .84) * t
            r = S * (.0125 - .005 * k / 11)
            for dx in (-.9, .9):
                if rng.random() < .85:
                    c.disc(x + dx * r + rng.uniform(-3, 3), y + rng.uniform(-5, 5), r, col * rng.uniform(.88, 1.18))
    leaves(80, .72, 1.02, .36)
    rgb, al = _down(c, n)
    return np.dstack([np.clip(rgb, 0, 1), al])


def fix_card_atlas(img):
    """花丛图集 4x4（浮点 RGBA，第一行是上沿）：每格左右和上边切成毛边，不露直边；薰衣草那格重画。"""
    n = img.shape[1] // 4
    out = img.copy()
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    side = n * (.03 + .014 * np.sin(yy * 61 / n) + .01 * np.sin(yy * 173 / n))
    top = n * (.03 + .014 * np.sin(xx * 67 / n) + .01 * np.sin(xx * 181 / n))
    keep = (np.minimum(xx, n - 1 - xx) > side) & (yy > top)
    for r in range(4):
        for c in range(4):
            t = out[r * n:(r + 1) * n, c * n:(c + 1) * n]
            if (r, c) == (2, 3):
                t[:] = _lavender(n)
            t[..., 3] *= keep
    return out


def card_keep(x, y):
    """三片一丛比两片费面：三丛留两丛，总面数不变。"""
    return (round(x / .1) * 7 + round(y / .1) * 13) % 3 != 0


def atlas(n=256):
    """返回 (2n, 4n, 4) 浮点图，第一行是图的上沿。"""
    out = np.zeros((2 * n, 4 * n, 4), np.float32)
    S = n * 2
    for i in range(8):
        rng = random.Random(40 + i)
        c = Canvas(S)
        h = S / 2

        def leaves(cnt, r0, L, W):
            for k in range(cnt):
                a = k * 6.283 / cnt + rng.uniform(-.3, .3)
                c.leaf(h + r0 * math.cos(a), h + r0 * math.sin(a), a + rng.uniform(-.3, .3), L * rng.uniform(.8, 1.1),
                       W * rng.uniform(.85, 1.1), _lin(rng.choice(GREEN)), rng)
        if i in (0, 1):
            leaves(11, S * .05, S * .42, S * .2)
            spots = [(0, -.2), (-.21, .1), (.2, .13), (.02, .04), (.17, -.19), (-.2, -.18), (.0, .26)]
            for k, (dx, dy) in enumerate(spots):
                kind = ("violet" if i == 0 else ("blue" if k % 3 else "white"))
                if i == 0 and k == 3:
                    kind = "blue"
                c.pansy(h + dx * S, h + dy * S, S * rng.uniform(.14, .175), kind, rng)
        elif i == 2:
            leaves(12, S * .06, S * .38, S * .14)
            for k in range(46):
                a, r = rng.uniform(0, 6.28), S * .38 * math.sqrt(rng.random())
                c.forget(h + r * math.cos(a), h + r * math.sin(a), S * rng.uniform(.048, .07), rng)
        elif i == 3:
            leaves(11, S * .05, S * .42, S * .13)
            for dx, dy in ((0, -.19), (-.2, .09), (.2, .1), (.02, .1), (.18, -.18), (-.19, -.17)):
                c.daisy(h + dx * S, h + dy * S, S * rng.uniform(.13, .16), rng)
        elif i == 4:
            leaves(13, S * .02, S * .47, S * .24)
            leaves(9, S * .02, S * .33, S * .2)
            leaves(6, S * .0, S * .2, S * .14)
        elif i == 6:
            for k in range(14):
                a, r = rng.uniform(0, 6.28), S * .2 * math.sqrt(rng.random())
                c.leaf(h + r * math.cos(a), h + r * math.sin(a), a + rng.uniform(-.8, .8), S * rng.uniform(.26, .36),
                       S * rng.uniform(.15, .2), _lin(rng.choice(GREEN)), rng)
        else:
            c.pansy(h, h, S * .46, "violet" if i == 5 else "white", rng)
        rgb, al = _down(c, n)
        y, x = (i // 4) * n, (i % 4) * n
        out[y:y + n, x:x + n, :3] = rgb
        out[y:y + n, x:x + n, 3] = al
    return out


def png_bytes(img):
    a = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)
    h, w = a.shape[:2]
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def atlas_png(path):
    with open(path + ".new", "wb") as f:
        f.write(png_bytes(atlas()))
    os.replace(path + ".new", path)
    return path


# ---------------------------------------------------------------- v6c：刺绣矮篱的侧墙、花地压暗露叶
HEDGE_SIDE = "SITE_A_矮篱侧叶"          # 黄杨叶面提亮一档，再带一点自发光：背光面不发黑
SIDE_GAIN, SIDE_GLOW = 1.7, .14


def _dp(P, tol):
    """折线抽稀（P 是 n×2，首尾点保留）。"""
    keep = np.zeros(len(P), bool)
    keep[0] = keep[-1] = True
    todo = [(0, len(P) - 1)]
    while todo:
        i, j = todo.pop()
        if j <= i + 1:
            continue
        d, q = P[j] - P[i], P[i + 1:j] - P[i]
        L = np.hypot(*d)
        e = np.hypot(q[:, 0], q[:, 1]) if L < 1e-9 else np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / L
        k = int(np.argmax(e))
        if e[k] > tol:
            keep[i + 1 + k] = True
            todo += [(i, i + 1 + k), (i + 1 + k, j)]
    return P[keep]


def outlines(mask):
    """透明蒙版（行 = v 从小到大）的边界圈，像素角坐标，里面在左手边。"""
    a = np.pad(mask, 1)
    nxt = {}
    for dj, di, s, e in ((-1, 0, (0, 0), (1, 0)), (0, 1, (1, 0), (1, 1)), (1, 0, (1, 1), (0, 1)), (0, -1, (0, 1), (0, 0))):
        j, i = np.nonzero(a & ~np.roll(a, (-dj, -di), (0, 1)))
        for x, y in zip((i - 1).tolist(), (j - 1).tolist()):
            nxt.setdefault((x + s[0], y + s[1]), []).append((x + e[0], y + e[1]))
    loops = []
    while nxt:
        start = p = next(iter(nxt))
        loop = [p]
        while p in nxt:
            q = nxt[p].pop()
            if not nxt[p]:
                del nxt[p]
            p = q
            loop.append(p)
            if p == start:
                break
        loops.append(np.array(loop, float))
    return loops


def _blur(a, r):
    """方框模糊：先把贴图毛边抹平，侧墙段数才少。"""
    for ax in (0, 1):
        c = np.cumsum(np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in (0, 1)], mode="edge"), axis=ax)
        n = a.shape[ax]
        a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, np.arange(n), axis=ax)) / (2 * r + 1)
    return a


def hedge_shape(alpha, uv2xy, tol=.065, min_len=.5):
    """刺绣贴图的透明边界 -> 抽稀过的圈（uv）和照这些圈重填的蒙版。顶面贴图和侧墙用同一套圈，边才对得齐。
    alpha：行 = v 从小到大；uv2xy 是 2×3：(x, y) = uv2xy @ (u, v, 1)。"""
    size = alpha.shape[0]
    k = max(1, size // 512)
    n = size // k
    small = _blur((alpha[:n * k, :n * k].reshape(n, k, n, k).mean((1, 3)) >= .5).astype(float), 2) >= .5
    M = np.asarray(uv2xy, float)
    inv = np.linalg.inv(M[:, :2])
    loops = []
    for loop in outlines(small):
        P = loop / n @ M[:, :2].T + M[:, 2]
        if np.hypot(*np.diff(P, axis=0).T).sum() < min_len:
            continue
        m = len(P) // 2
        S = np.concatenate([_dp(P[:m + 1], tol)[:-1], _dp(P[m:], tol)])
        loops.append((S - M[:, 2]) @ inv.T)
    A = np.concatenate([q[:-1] for q in loops])
    B = np.concatenate([q[1:] for q in loops])
    fill = np.zeros((size, size), np.float32)
    for row in range(size):                            # 奇偶填充，洞自然空出来
        y = (row + .5) / size
        c = (A[:, 1] > y) != (B[:, 1] > y)
        x = np.sort(A[c, 0] + (y - A[c, 1]) / (B[c, 1] - A[c, 1]) * (B[c, 0] - A[c, 0]))
        for a, b in zip(x[::2], x[1::2]):
            fill[row, max(0, int(np.ceil(a * size - .5))):max(0, int(np.ceil(b * size - .5)))] = 1
    return loops, fill


def hedge_walls(loops, uv2xy, z0, z1):
    """照圈立一圈绿叶侧墙。返回 {料: [...]}。"""
    M = np.asarray(uv2xy, float)
    flip = np.linalg.det(M[:, :2]) < 0              # 右边花坛是镜像的
    G = Geo()
    for loop in loops:
        P = loop @ M[:, :2].T + M[:, 2]
        if flip:
            P = P[::-1]
        s = 0.0
        for p, q in zip(P[:-1], P[1:]):
            d = q - p
            L = float(np.hypot(*d))
            if L < 1e-4:
                continue
            out = np.array((d[1], -d[0])) / L
            u0, u1, s = s / .5, (s + L) / .5, s + L
            G.quad(HEDGE_SIDE, [(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)],
                   [(u0, 0.0), (u1, 0.0), (u1, (z1 - z0) / .5), (u0, (z1 - z0) / .5)], unit((out[0], out[1], .55)))
    return G


def _wave(n, cell, rng):
    """能首尾相接的噪声。"""
    k = n // cell
    g = rng.random((k, k))
    x = np.arange(n) * k / n
    i = x.astype(int) % k
    f = x - np.floor(x)
    f = f * f * (3 - 2 * f)
    j = (i + 1) % k
    top = g[i][:, i] * (1 - f) + g[i][:, j] * f
    bot = g[j][:, i] * (1 - f) + g[j][:, j] * f
    return top * (1 - f[:, None]) + bot * f[:, None]


def press_leaf(img, leaf, dim=.76, cover=.34, seed=3):
    """花地贴图：花色压暗、叶子多露、不留透明洞。img、leaf 是 0..1 的 RGBA，同样朝向。"""
    n = img.shape[0]
    rng = np.random.default_rng(seed)
    w = _wave(n, max(1, n // 24), rng) * .6 + _wave(n, max(1, n // 64), rng) * .4
    ix = np.arange(n) * leaf.shape[0] // n
    g = leaf[ix][:, ix]
    m = (w < np.quantile(w, cover)) | (img[..., 3] < .5)
    rgb = np.where(m[..., None], g[..., :3] * .9, img[..., :3] * dim)
    return np.dstack([rgb, np.ones((n, img.shape[1]))])


# ---------------------------------------------------------------- v6d：一把真花（图集重画、三片外倾）、篱顶切面
CARD_H = [.46, .46, .46, .46, .48, .48, .48, .52, .24, .24, .28, .28, .22, .46, .48, .24]   # 和 SITE_A_园.TILE_H 同
# 格号 -> (样子, 花头数, 花头半宽, 花头半高)，按 512 像素一格
BUNCH = {0: ("rose", 46, 29, 25), 1: ("rose", 46, 29, 25), 2: ("rose", 46, 29, 25), 3: ("rose", 46, 29, 25),
         13: ("rose", 46, 29, 25), 4: ("tulip", 24, 21, 31), 5: ("tulip", 24, 21, 31), 6: ("tulip", 24, 21, 31),
         14: ("tulip", 24, 21, 31), 7: ("lav", 54, 0, 0), 8: ("low", 46, 21, 16), 9: ("low", 46, 21, 16),
         10: ("low", 48, 19, 15), 11: ("low", 56, 16, 13), 15: ("low", 46, 21, 16), 12: ("leaf", 0, 0, 0)}


def _lens(img, x0, y0, ang, L, W, col, bend=0.0):
    """从 (x0,y0) 朝 ang 长出一片尖叶（图像坐标，y 向下）。"""
    H, Wd = img.shape[:2]
    R = L + abs(bend) + W
    xa, xb = max(2, int(x0 - R)), min(Wd - 2, int(x0 + R) + 1)
    ya, yb = max(2, int(y0 - R)), min(H, int(y0 + R) + 1)
    if xa >= xb or ya >= yb:
        return
    yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
    ca, sa = math.cos(ang), math.sin(ang)
    u = ((xx - x0) * ca + (yy - y0) * sa) / L
    v = (-(xx - x0) * sa + (yy - y0) * ca - bend * u * u) / (W / 2)
    prof = np.maximum(np.sin(math.pi * np.clip(u, 0, 1)), 0) ** .75
    m = (u > 0) & (u < 1) & (np.abs(v) <= prof)
    shade = 1.06 - .28 * np.abs(v) + .22 * (np.abs(v) < .12) + .12 * (v > 0)
    img[ya:yb, xa:xb][m, :3] = np.clip(np.asarray(col) * shade[m][:, None], 0, 1)
    img[ya:yb, xa:xb][m, 3] = 1


def _stem(img, p0, p1, p2, w, col):
    n = int(math.hypot(p2[0] - p0[0], p2[1] - p0[1]) / 1.5) + 2
    H, Wd = img.shape[:2]
    r = int(w / 2 + 1)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    dot = xx * xx + yy * yy <= (w / 2) ** 2
    dy, dx = yy[dot], xx[dot]
    t = np.linspace(0, 1, n)[:, None]
    P = (1 - t) ** 2 * p0 + 2 * t * (1 - t) * p1 + t * t * p2
    X = np.clip(np.rint(P[:, 0]).astype(int)[:, None] + dx, 2, Wd - 3)
    Y = np.clip(np.rint(P[:, 1]).astype(int)[:, None] + dy, 2, H - 1)
    img[Y, X, :3] = col
    img[Y, X, 3] = 1


def _sprites(tile, rx, ry, rng, want=10):
    """从原来渲染的那一格里抠几朵单独的花头（非绿色的像素，套一个毛边椭圆）。"""
    r, g, b, a = (tile[..., k] for k in range(4))
    m = (a > .5) & ~((g > r * 1.04) & (g > b * 1.04)) & (np.maximum(np.maximum(r, g), b) > .12)
    H, W = m.shape
    S = np.zeros((H + 1, W + 1))
    S[1:, 1:] = m.cumsum(0).cumsum(1)
    hx, hy = max(3, int(rx * .75)), max(3, int(ry * .75))
    ys, xs = np.nonzero(m)
    ok = (ys >= ry) & (ys < H - ry) & (xs >= rx) & (xs < W - rx)
    ys, xs = ys[ok], xs[ok]
    if not len(ys):
        return []
    score = (S[ys + hy, xs + hx] - S[ys - hy, xs + hx] - S[ys + hy, xs - hx] + S[ys - hy, xs - hx]) / (4 * hx * hy)
    picked, out = [], []
    for k in np.argsort(-score + rng.random() * 0):
        y, x = int(ys[k]), int(xs[k])
        if score[k] < .3 or len(out) >= want:
            break
        if any(abs(x - q) < rx * 1.3 and abs(y - p) < ry * 1.3 for p, q in picked):
            continue
        picked.append((y, x))
        yy, xx = np.mgrid[-ry:ry, -rx:rx].astype(np.float32)
        ang = np.arctan2(yy / ry, xx / rx)
        edge = 1 + .09 * np.sin(ang * 5 + len(out)) + .06 * np.sin(ang * 9 + 2 * len(out))
        keep = ((xx / rx) ** 2 + (yy / ry) ** 2 <= edge) & m[y - ry:y + ry, x - rx:x + rx]
        s = tile[y - ry:y + ry, x - rx:x + rx].copy()
        s[..., 3] = keep
        out.append(s)
    return out


def _paste(img, s, cx, cy, k, flip, rim=False):
    h, w = s.shape[:2]
    nh, nw = max(2, int(h * k)), max(2, int(w * k))
    s = s[(np.arange(nh) * h // nh)][:, (np.arange(nw) * w // nw)]
    if flip:
        s = s[:, ::-1]
    H, W = img.shape[:2]
    x0 = min(max(int(cx - nw / 2), 3), W - 3 - nw)
    y0 = min(max(int(cy - nh / 2), 3), H - nh)
    m = s[..., 3] > .5
    if rim:                                                   # 花头描一圈深边，花瓣明暗拉开一点
        s = s.copy()
        mid = s[..., :3][m].mean(0) if m.any() else 0
        s[..., :3] = np.clip(mid + (s[..., :3] - mid) * 1.3, 0, 1)
        p = np.pad(m, 2)
        core = p[2:-2, 2:-2] & p[:-4, 2:-2] & p[4:, 2:-2] & p[2:-2, :-4] & p[2:-2, 4:]
        s[..., :3][m & ~core] *= .72
    img[y0:y0 + nh, x0:x0 + nw][m] = s[m]


def _bunch(ti, src, H, seed):
    kind, n, rx, ry = BUNCH[ti]
    rng = random.Random(seed)
    U = rng.uniform
    img = np.zeros((H, 512, 4), np.float32)
    a = src[..., 3] > .5
    gm = a & (src[..., 1] > src[..., 0] * 1.04) & (src[..., 1] > src[..., 2] * 1.04)
    greens = src[gm][:, :3] if gm.sum() > 50 else np.array([[.2, .36, .14]])
    lum = greens.sum(1)
    pal = [np.clip(greens[np.argsort(lum)[int(q * (len(lum) - 1))]] * 1.12, 0, 1) for q in (.3, .5, .68, .85)]
    green = lambda: pal[rng.randrange(len(pal))]
    root = lambda j=18: np.array((256 + U(-j, j), H - 2.0))
    heads = []
    order = list(range(n))
    rng.shuffle(order)
    for i in order:
        u = -1 + 2 * (i + U(.1, .9)) / max(n, 1)
        x = 256 + u * (256 - rx - 8) * U(.84, 1.0)
        if kind == "tulip":
            y = H * (.02 + .24 * u * u) + ry + rng.random() ** 1.5 * H * .34
        elif kind == "rose":
            y = H * (.02 + .26 * u * u) + ry + rng.random() ** 1.4 * H * .40
        else:
            y = H * (.02 + .30 * u * u) + ry + rng.random() ** 1.2 * H * .46
        heads.append(np.array((x, min(y, H * .8))))
    heads.sort(key=lambda p: -p[1] + U(-20, 20))
    heads.reverse()

    def stem_to(p, w):
        r0 = root()
        mid = np.array(((r0[0] + p[0]) / 2 - (p[0] - 256) * .14, (r0[1] + p[1]) / 2 + 6))
        _stem(img, r0, mid, p, w, pal[1] * .9)
        return r0, mid

    if kind == "lav":
        for _ in range(90):                                   # 灰绿细叶
            r0 = root(30)
            _lens(img, r0[0], r0[1], -math.pi / 2 + U(-1.15, 1.15), U(.2, .46) * H, U(8, 13),
                  np.array((.36, .47, .33)) * U(.8, 1.15), U(-25, 25))
        for i in range(n):
            ang = -math.pi / 2 + U(-.62, .62)
            r0 = root()
            L = U(.62, .99) * H
            tip = np.array((min(max(r0[0] + math.cos(ang) * L, 14), 498), max(r0[1] + math.sin(ang) * L, 10)))
            mid = (r0 + tip) / 2 + np.array((-(tip[0] - 256) * .16, 0))
            _stem(img, r0, mid, tip, 4, pal[1])
            base = np.array((.44, .32, .68)) * U(.82, 1.2)
            for k in range(16):
                t = 1 - k * .022
                p = (1 - t) ** 2 * r0 + 2 * t * (1 - t) * mid + t * t * tip
                for s in (-1, 1):
                    _lens(img, p[0], p[1], ang + s * U(.5, 1.0), U(10, 17) * (.6 + k / 30), U(7, 10),
                          np.clip(base * U(.85, 1.2), 0, 1))
    elif kind == "leaf":
        for _ in range(230):
            u = U(-1, 1)
            x, y = 256 + u * 200 + U(-20, 20), H - U(0, 1) * H * (.82 - .4 * u * u)
            k = max(0, (y - H * .6) / (H * .4))
            x = x + (256 - x) * k * .75
            _lens(img, x, y, -math.pi / 2 + u * .9 + U(-.8, .8), U(30, 52), U(16, 26), green())
    else:
        if kind == "tulip":
            for _ in range(24):                               # 长剑叶
                r0 = root(30)
                ang = -math.pi / 2 + U(-.72, .72)
                _lens(img, r0[0], r0[1], ang, U(.3, .68) * H, U(24, 38), green(), U(-30, 30))
        tips = []
        for p in heads:
            r0, mid = stem_to(p, 6 if kind != "low" else 4)
            tips.append((r0, mid, p))
        nleaf = dict(rose=250, tulip=10, low=190)[kind]
        for _ in range(nleaf):                                # 小叶顺着梗长，越靠根越收拢
            r0, mid, p = tips[rng.randrange(len(tips))]
            t = U(.1, .92 if kind != "tulip" else .4)
            q = (1 - t) ** 2 * r0 + 2 * t * (1 - t) * mid + t * t * p
            side = 1 if rng.random() < .5 else -1
            L, W = (U(28, 46), U(17, 27)) if kind == "rose" else (U(22, 38), U(12, 20))
            L *= .55 + .45 * min(1, t * 2.2)
            _lens(img, q[0], q[1], -math.pi / 2 + side * U(.35, 1.75), L, W, green())
        spr = _sprites(src, rx, ry, rng)
        ok = (a & ~gm)
        mean = src[ok][:, :3].mean(0) if ok.sum() else np.array((.9, .8, .3))
        for i, p in enumerate(heads):
            if spr:
                small = .8 if kind == "rose" else 1.0
                _paste(img, spr[rng.randrange(len(spr))], p[0], p[1], U(.82, 1.14) * small, rng.random() < .5, kind == "rose")
            else:
                for k in range(5):
                    _lens(img, p[0], p[1], k * 1.2566 + i, rx * 1.1, rx, mean * U(.85, 1.1))
    yy = np.arange(H, dtype=np.float32)
    t = np.clip((H - 1 - yy) / (H - 1) / .7, 0, 1)
    gain = .50 + (.50 if kind == "rose" else .64) * t * t * (3 - 2 * t)      # 根暗、花头亮；玫瑰不提过头，花瓣才有明暗
    img[..., :3] = np.clip(img[..., :3] * gain[:, None, None], 0, 1)
    img[:, :2, 3] = img[:, -2:, 3] = img[:2, :, 3] = 0
    fill = img[..., 3] > .5                                    # 透明处垫上邻近颜色，缩小后边不发黑
    rgb, have = img[..., :3].copy(), fill.copy()
    for r in (2, 6, 18, 60):
        w = _blur(fill.astype(float), r)
        add = ~have & (w > 1e-4)
        for k in range(3):
            c = _blur((img[..., k] * fill).astype(float), r)
            rgb[..., k][add] = c[add] / w[add]
        have |= add
    img[..., :3] = rgb
    return img


APEX = .45          # 卡片是下尖上宽的三角，尖插到地下 APEX 倍高；贴图最下面这一截全透明


def _vase(img, ti, ref=250, ripple=True):
    """整把花压进三角里：上面挪到地线以上，越往下收得越窄（不裁，边还是一朵朵参差的）。"""
    H = img.shape[0]
    low = int(round(H * APEX / (1 + APEX)))
    img = img[(np.arange(H - low) * H) // (H - low)]
    out = np.zeros((H, 512, 4), np.float32)
    out[..., :3] = img[..., :3].mean((0, 1))
    x = np.arange(512) - 255.5
    for r in range(H - low):
        s = 1 - r / H
        k = min(1.0, max(.05, (256 * s - 5) / ref * ((1 + .05 * math.sin(s * 37 + ti) + .03 * math.sin(s * 91)) if ripple else 1)))
        xs = np.rint(x / k + 255.5).astype(int)
        ok = (xs >= 0) & (xs < 512)
        out[r, ok] = img[r, xs[ok]]
    return out


# ---------------------------------------------------------------- v6e：郁金香、薰衣草用回 v6c 的画；玫瑰花头缩两成
OLD_TILES = {4: 250, 5: 250, 6: 250, 14: 250, 7: 205}   # 格号 -> 压进三角时按多宽的半幅算（像素）
ROSES = (0, 1, 2, 3, 13)


def _old(ti, box, H):
    """v6c 那一格原画（box 行数 = H，512 宽）：贴边被切掉一半的花头整朵去掉，两侧的叶子撕成参差，压进三角里。"""
    img = box.copy()
    r, g, b, a = (img[..., k] for k in range(4))
    green = (g > r * 1.04) & (g > b * 1.04)
    head = (a > .5) & ~green
    x = np.arange(512) - 255.5
    if ti != 7:
        hit = head & (np.abs(x) > 232)
        for _ in range(90):
            grow = hit.copy()
            grow[1:] |= hit[:-1]
            grow[:-1] |= hit[1:]
            grow[:, 1:] |= hit[:, :-1]
            grow[:, :-1] |= hit[:, 1:]
            grow &= head
            if (grow == hit).all():
                break
            hit = grow
        img[hit, 3] = 0
    rows = np.arange(H)[:, None]
    for side, ph in ((-1, 0.0), (1, 2.1)):                  # 左右各一条起伏的撕口，只撕叶子
        lim = 232 - 16 * np.sin(rows * .085 + ti + ph) - 11 * np.sin(rows * .23 + ph) - 8 * np.sin(rows * .57 + ti)
        img[..., 3][(x * side > lim) & green] = 0
    t = np.clip((H - 1 - rows[:, 0]) / (H - 1) / .7, 0, 1)
    img[..., :3] = np.clip(img[..., :3] * (.70 + .32 * t * t * (3 - 2 * t))[:, None, None], 0, 1)
    img[:, :2, 3] = img[:, -2:, 3] = img[:2, :, 3] = 0
    return img


def bouquet_atlas(src):
    """src：原花丛图集 4x4（0..1 RGBA，第一行是上沿，2048）。返回同样大小、每格一把散开的花。"""
    n = src.shape[0] // 4
    assert n == 512
    out = np.zeros_like(src, dtype=np.float32)
    old = fix_card_atlas(src)                               # v6c 的画（薰衣草是那时重画的小花穗）
    for ti in range(16):
        row, col = 3 - ti // 4, ti % 4
        H = int(round(n * CARD_H[ti] / .62))
        box = src[row * n + n - H:(row + 1) * n, col * n:(col + 1) * n]
        if ti in OLD_TILES:
            art = _vase(_old(ti, old[row * n + n - H:(row + 1) * n, col * n:(col + 1) * n], H), ti, OLD_TILES[ti], ripple=False)
            art[..., :3] = np.where(art[..., 3:] > .5, art[..., :3], art[..., :3][art[..., 3] > .5].mean(0))
        else:
            art = _vase(_bunch(ti, box, H, 700 + ti), ti)
        out[row * n + n - H:(row + 1) * n, col * n:(col + 1) * n] = art
    return out


def tepee(x, y, z, h, w, yaw):
    """三片一丛，往外倒 15..25 度、上宽下窄、在中间交叉；每丛高矮胖瘦转角都不一样。
    每片是个三角，返回三个角（下尖 右上 左上）；正反两面各贴一层（差 2 毫米），两面都按朝上受光。"""
    rnd = random.Random((int(round(x * 100)) * 73856093) ^ (int(round(y * 100)) * 19349663))
    U = rnd.uniform
    hf, wf = U(.86, 1.14), U(.86, 1.14)
    yaw += U(-.6, .6)
    out, o = [], np.array([x, y, z], float)
    for k in range(3):
        a = yaw + k * 2 * math.pi / 3 + U(-.16, .16)
        th = math.radians(U(15.5, 24.5))
        hk, wk = h * hf * U(.9, 1.08), w * wf * U(.93, 1.07)
        r = np.array([math.cos(a), math.sin(a), 0.0])
        t = np.array([-math.sin(a), math.cos(a), 0.0])
        b = o - r * wk * .21                       # 过中心再起，三片的花头盖住中间，从上看不空心
        top = b + r * hk * math.tan(th) + np.array([0, 0, hk])
        out.append([b - (top - b) * APEX, top + t * wk * .55, top - t * wk * .55])
    return out


def _area(P):
    x, y = P[:, 0], P[:, 1]
    return .5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _inside(p, P):
    q = np.roll(P, -1, 0)
    c = (P[:, 1] > p[1]) != (q[:, 1] > p[1])
    x = P[c, 0] + (p[1] - P[c, 1]) / (q[c, 1] - P[c, 1]) * (q[c, 0] - P[c, 0])
    return int((x > p[0]).sum()) % 2 == 1


def _cross(a, b, c):
    return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])


def _bridge(ring, hole):
    """把洞接到外圈上（Eberly 的办法）。"""
    m = int(np.argmax(hole[:, 0]))
    M = hole[m]
    a, b = ring, np.roll(ring, -1, 0)
    c = (a[:, 1] > M[1]) != (b[:, 1] > M[1])
    idx = np.nonzero(c)[0]
    x = a[idx, 0] + (M[1] - a[idx, 1]) / (b[idx, 1] - a[idx, 1]) * (b[idx, 0] - a[idx, 0])
    ok = x >= M[0] - 1e-9
    if not ok.any():
        return ring
    j = idx[ok][np.argmin(x[ok])]
    xi = x[ok].min()
    k = j if ring[j, 0] > ring[(j + 1) % len(ring), 0] else (j + 1) % len(ring)
    P, I = ring[k].copy(), np.array((xi, M[1]))
    tri = np.array((M, I, P))
    if _area(tri) < 0:
        tri = tri[::-1]
    refl = _cross(np.roll(ring, 1, 0), ring, np.roll(ring, -1, 0)) <= 0
    ins = refl.copy()
    for e in range(3):
        ins &= _cross(tri[e][None], tri[(e + 1) % 3][None], ring) >= -1e-12
    ins &= np.abs(ring - P).sum(1) > 1e-9
    if ins.any():
        cand = np.nonzero(ins)[0]
        d = ring[cand] - M
        k = int(cand[np.lexsort((np.hypot(*d.T), np.abs(np.arctan2(d[:, 1], d[:, 0]))))[0]])
    same = np.nonzero(np.abs(ring - ring[k]).sum(1) < 1e-9)[0]
    if len(same) > 1:                                          # 同一点接过桥：挑朝着洞的那一次
        for s in same:
            p0, p1, p2 = ring[s - 1], ring[s], ring[(s + 1) % len(ring)]
            l, r = _cross(p0, p1, M) > 0, _cross(p1, p2, M) > 0
            if (l and r) if _cross(p0, p1, p2) > 0 else (l or r):
                k = int(s)
                break
    return np.concatenate([ring[:k + 1], hole[m:], hole[:m + 1], ring[k:]])


def _ears(P):
    n = len(P)
    nxt, prv = list(range(1, n)) + [0], [n - 1] + list(range(n - 1))
    alive = np.ones(n, bool)
    out, i, left, miss = [], 0, n, 0
    while left > 3:
        a, c = prv[i], nxt[i]
        cr = float(_cross(P[a], P[i], P[c]))
        take = None
        if cr > 1e-12:
            tri = P[[a, i, c]]
            lo, hi = tri.min(0), tri.max(0)
            q = P[alive & (P[:, 0] >= lo[0]) & (P[:, 0] <= hi[0]) & (P[:, 1] >= lo[1]) & (P[:, 1] <= hi[1])]
            for v in tri:
                q = q[np.abs(q - v).sum(1) > 1e-9]
            hit = (_cross(tri[0], tri[1], q) >= -1e-12) & (_cross(tri[1], tri[2], q) >= -1e-12) & (_cross(tri[2], tri[0], q) >= -1e-12)
            take = not hit.any()
        elif abs(cr) <= 1e-12:
            take = False                                       # 共线点：直接去掉，不出三角
        force = miss > 2 * left
        if take is True or take is False and abs(cr) <= 1e-12 or force:
            if cr > 1e-12:
                out.append((a, i, c))
            nxt[a], prv[c] = c, a
            alive[i] = False
            left, miss, i = left - 1, 0, c
        else:
            miss, i = miss + 1, c
    a, c = prv[i], nxt[i]
    if float(_cross(P[a], P[i], P[c])) > 1e-12:
        out.append((a, i, c))
    return out


def triangulate(loops):
    """世界坐标的圈（不重复首点；外圈逆时针、洞顺时针）-> (三角顶点 m×3×2, 面积比)。"""
    loops = [np.asarray(q, float) for q in loops if len(q) >= 3]
    outer = sorted((q for q in loops if _area(q) > 0), key=_area)
    holes = [q for q in loops if _area(q) < 0]
    mine = [[] for _ in outer]
    for q in holes:
        d = q[1] - q[0]
        p = (q[0] + q[1]) / 2 + np.array((d[1], -d[0])) / (np.hypot(*d) + 1e-12) * 1e-6
        for k, o in enumerate(outer):
            if _area(o) > -_area(q) and _inside(p, o):
                mine[k].append(q)
                break
    tris, want = [], 0.0
    for o, hs in zip(outer, mine):
        ring = o
        for q in sorted(hs, key=lambda q: -q[:, 0].max()):
            ring = _bridge(ring, q)
        want += _area(o) + sum(_area(q) for q in hs)
        tris += [ring[list(t)] for t in _ears(ring)]
    T = np.array(tris)
    got = float(np.abs(_cross(T[:, 0], T[:, 1], T[:, 2])).sum()) / 2
    return T, got / max(want, 1e-9)

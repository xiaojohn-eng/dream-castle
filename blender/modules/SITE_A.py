# -*- coding: utf-8 -*-
"""
SITE_A.py —— 梦想城堡别墅 · 入口与前庭（第 5 版重做）

范围：总图 modules[SITE_A].zones（x -130~42、y -112~-4，扣掉游乐场和喷泉圆）。
内容：庄园锻铁大门（SITE_A_门.py）、白砖围墙和爬藤玫瑰、铺满花的法式刺绣花坛、花拱和花钵、
     林荫道和花带、车道、落客广场、正门平台。花草几何在 SITE_A_flora.py，撒花和网页花片在 SITE_A_园.py。
     网页贴图先跑 SITE_A_贴图.py。

跑法：python3 blender/run_blender.py blender/modules/SITE_A.py -- [--quick]（草稿写 blender/out/r5草稿/）
"""
import os
import sys
import math
import json
import time
import random

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402
import parts    # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib  # noqa: E402
F = importlib.import_module("SITE_A_flora")
GATE = importlib.import_module("SITE_A_门")
YUAN = importlib.import_module("SITE_A_园")
V6 = importlib.import_module("SITE_A_v6")

CODE = "SITE_A"
NAME_ZH = "入口与前庭"
OUT = os.path.join(ROOT, "blender", "out")
TEX = os.path.join(OUT, "SITE_A_tex")
QA = os.path.join(ROOT, "qa", "modules", CODE)
P = json.load(open(os.path.join(ROOT, "00-设计", "master_plan.json"), encoding="utf-8"))
OD = P["outdoor"]
FTN_C = (0.0, -46.0)
PLAY_RECT = (-112.0, -100.0, -42.0, -8.0)
FORE_RECT = (-36.0, -81.0, 36.0, -18.0)
WEB_TRI_BUDGET = 200000
MOB_TRI_BUDGET = 115000                        # 第 6c 版放开：手机档花坛立花和电脑档一套
RNG = random.Random(20261222)
FM = None
HEDGE_RUNS = []
TREES = []
TREE_DIM = []
DRAFT = os.path.join(OUT, "r5草稿")
HEDGE_PROF = [(-0.17, 0.0), (-0.182, 0.14), (-0.145, 0.255), (-0.06, 0.302), (0.06, 0.302), (0.145, 0.255),
              (0.182, 0.14), (0.17, 0.0)][::-1]
HEDGE_PROF_MOB = [(0.17, 0.0), (0.135, 0.3), (-0.135, 0.3), (-0.17, 0.0)]


T0 = time.time()


def log(s):
    print("[SITE_A %5.1fs] %s" % (time.time() - T0, s), flush=True)


# =========================================================================== 几何小工具
def area(poly):
    n = len(poly)
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))


def ccw(poly):
    poly = [tuple(p[:2]) for p in poly]
    return poly if area(poly) > 0 else poly[::-1]


def inset(poly, d):
    """逆时针多边形往里偏 d（斜接，夹角太尖时限幅）。"""
    n = len(poly)
    out = []
    for i in range(n):
        p0, p1, p2 = Vector(poly[i - 1] + (0,))[:2], Vector(poly[i] + (0,))[:2], Vector(poly[(i + 1) % n] + (0,))[:2]
        p0, p1, p2 = Vector((p0[0], p0[1])), Vector((p1[0], p1[1])), Vector((p2[0], p2[1]))
        e1 = (p1 - p0).normalized()
        e2 = (p2 - p1).normalized()
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        b = n1 + n2
        b = n1 if b.length < 1e-6 else b.normalized()
        c = max(b.dot(n1), 0.35)
        q = p1 + b * (d / c)
        out.append((q.x, q.y))
    return out


def densify(path, step, closed=False):
    pts = list(path) + ([path[0]] if closed else [])
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i][:2]), Vector(pts[i + 1][:2])
        L = (b - a).length
        n = max(1, int(math.ceil(L / step)))
        for k in range(n):
            q = a.lerp(b, k / n)
            out.append((q.x, q.y))
    if not closed:
        out.append(tuple(pts[-1][:2]))
    return out


def seg_dist(p, a, b):
    p, a, b = Vector(p[:2]), Vector(a[:2]), Vector(b[:2])
    ab = b - a
    t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (a + ab * t - p).length


def circle(c, r, n=48):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def strip_poly(cl, w):
    """折线中心线 → 宽 w 的带状多边形（斜接）。"""
    pts = [Vector((p[0], p[1])) for p in cl]
    n = len(pts)
    L, R = [], []
    for i in range(n):
        if i == 0:
            d = (pts[1] - pts[0]).normalized()
            nn = Vector((-d.y, d.x))
            off = nn * (w / 2)
        elif i == n - 1:
            d = (pts[-1] - pts[-2]).normalized()
            nn = Vector((-d.y, d.x))
            off = nn * (w / 2)
        else:
            d1 = (pts[i] - pts[i - 1]).normalized()
            d2 = (pts[i + 1] - pts[i]).normalized()
            n1 = Vector((-d1.y, d1.x))
            n2 = Vector((-d2.y, d2.x))
            b = (n1 + n2).normalized()
            off = b * (w / 2 / max(b.dot(n1), 0.3))
        L.append(pts[i] + off)
        R.append(pts[i] - off)
    poly = [(p.x, p.y) for p in L] + [(p.x, p.y) for p in reversed(R)]
    return ccw(poly)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# --- numpy 版
def np_pip(X, Y, poly):
    inside = np.zeros(X.shape, dtype=bool)
    n = len(poly)
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[(i + 1) % n]
        cond = ((yi > Y) != (yj > Y)) & (X < (xj - xi) * (Y - yi) / (yj - yi + 1e-12) + xi)
        inside ^= cond
    return inside


def np_seg_dist(X, Y, a, b):
    ax, ay = a[0], a[1]
    bx, by = b[0], b[1]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(L2, 1e-12), 0, 1)
    return np.hypot(ax + t * dx - X, ay + t * dy - Y)


def np_poly_edge_dist(X, Y, poly):
    d = np.full(X.shape, 1e9)
    n = len(poly)
    for i in range(n):
        d = np.minimum(d, np_seg_dist(X, Y, poly[i], poly[(i + 1) % n]))
    return d


def np_polyline_dist(X, Y, pl):
    d = np.full(X.shape, 1e9)
    for i in range(len(pl) - 1):
        d = np.minimum(d, np_seg_dist(X, Y, pl[i], pl[i + 1]))
    return d


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# =========================================================================== 场地硬边（地形起伏遮罩）
SVC_CL = [(-3.0, -104.0), (-122.0, -104.0), (-122.0, -4.0)]
HARD_LINES = [  # (折线, 半宽)
    ([(-6.15, -111.6), (4.35, -111.6)], 0.7),
    (OD["driveway"]["centerline"], 3.0),
    (SVC_CL, 1.75),
    ([(-4.5, -111.0), (-4.5, -84.0)], 1.0),
    ([(-4, -84), (-32, -84), (-39, -77), (-39, -20), (-32, -13), (-15, -12)], 1.5),
    ([(-129.0, -111.0), (42.0, -111.0)], 0.4),
    ([(-129.0, -111.0), (-129.0, -4.0)], 0.4),
    ([(42.0, -112.0), (42.0, -4.0)], 0.0),
    ([(-130.0, -4.0), (42.0, -4.0)], 0.0),
    ([(-130.0, -112.0), (42.0, -112.0)], 0.0),
    ([(-130.0, -112.0), (-130.0, -4.0)], 0.0),
    ([(-112, -100), (-42, -100), (-42, -8), (-112, -8), (-112, -100)], 0.0),
    ([(-36, -81), (36, -81), (36, -18), (-36, -18), (-36, -81)], 0.0),
    ([(-15, -18), (15, -18), (15, -6), (-15, -6), (-15, -18)], 0.0),
    ([(-6, -6), (6, -6), (6, -1.5), (-6, -1.5)], 0.0),
]


def np_dist_hard(X, Y):
    d = np.full(X.shape, 1e9)
    for pl, hw in HARD_LINES:
        d = np.minimum(d, np_polyline_dist(X, Y, pl) - hw)
    # 在硬质面里面给负值
    for poly in (rect(*FORE_RECT), rect(-15, -18, 15, -6), rect(*PLAY_RECT), rect(-20.5, -6.0, 20.5, -0.3)):
        d = np.where(np_pip(X, Y, poly), -1.0, d)
    return d


def np_terrain(X, Y):
    raw = (0.16 * np.sin(X / 13.0 + 0.7) * np.cos(Y / 17.0 - 0.3) + 0.11 * np.sin((X + Y) / 9.0 + 1.3)
           + 0.045 * np.sin(X / 3.1 + 0.4) * np.sin(Y / 3.7 + 1.1) + 0.02 * np.sin(X / 1.3) * np.cos(Y / 1.7))
    m = smoothstep(0.4, 6.0, np_dist_hard(X, Y))
    return m * (0.10 + raw * 0.85)


def terrain_z(x, y):
    return float(np_terrain(np.array([[x]]), np.array([[y]]))[0, 0])


ZONES = [z["polygon"] for z in plan.zones(CODE)]


def in_zone(x, y, tol=0.0):
    return any(plan.point_in_polygon((x, y), z, tol) for z in ZONES)


# =========================================================================== 贴图生成（numpy，写到 out/SITE_A_tex/）
def save_png(arr, path):
    """arr: (h, w, 4) float 0..1，第 0 行 = 图片底边（Blender 习惯）。"""
    h, w = arr.shape[:2]
    nm = os.path.basename(path)
    img = bpy.data.images.new(nm, w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def leaf_sprite():
    """从 boxwood_ball 素材里取 EZ-Tree 真叶片贴图（ash_color，带透明），缩成 128 px 精灵（预乘）。"""
    kit.place("boxwood_ball", (0, 0, -50), coll=None)   # 只为导入素材库；这个物体下面删掉
    img = None
    for im in bpy.data.images:
        if im.name.startswith("ash_color"):
            img = im
    if img is None:
        raise RuntimeError("没找到叶片贴图 ash_color")
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    f = w // 128
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4]
    s = pm.reshape(128, f, 128, f, 4).mean(axis=(1, 3))
    return s


def gen_foliage(path, sprite, size=1024):
    """密实黄杨叶面贴图（无缝），代表 0.6 m × 0.6 m 一块：三层真叶片精灵（深→浅）随机转角叠满。"""
    rng = np.random.default_rng(7)
    out = np.zeros((size, size, 3), dtype=np.float32)
    out[:] = (0.035, 0.06, 0.025)
    sa = sprite[..., 3]
    srgb = sprite[..., :3]
    for n, bright, tint in ((520, 0.42, (0.85, 1.0, 0.8)), (420, 0.68, (0.9, 1.0, 0.82)), (330, 0.95, (1.0, 1.0, 0.85))):
        for _ in range(n):
            cx, cy = rng.uniform(0, size, 2)
            ang = rng.uniform(0, 2 * math.pi)
            sc = rng.uniform(0.55, 0.95)
            half = int(64 * sc * 1.45) + 1
            jj, ii = np.mgrid[-half:half, -half:half]
            ca, sn = math.cos(ang), math.sin(ang)
            u = (ca * ii + sn * jj) / sc + 64
            v = (-sn * ii + ca * jj) / sc + 64
            ok = (u >= 0) & (u < 127) & (v >= 0) & (v < 127)
            ui = np.clip(u.astype(np.int32), 0, 127)
            vi = np.clip(v.astype(np.int32), 0, 127)
            al = sa[vi, ui] * ok
            col = srgb[vi, ui] / np.maximum(sa[vi, ui][..., None], 1e-3)
            k = rng.uniform(0.85, 1.12)
            col = col * bright * k * np.array(tint, dtype=np.float32)
            yy = (int(cy) + jj) % size
            xx = (int(cx) + ii) % size
            dst = out[yy, xx]
            out[yy, xx] = dst * (1 - al[..., None]) + col * al[..., None]
    rgba = np.concatenate([np.clip(out, 0, 1), np.ones((size, size, 1), np.float32)], axis=2)
    return save_png(rgba, path), out


def bed_raster_motifs(poly, feat, inner_paths, seed):
    """一块（左侧）花坛的刺绣花纹：返回 (曲线点列表, 半径) 和排除用的数据。"""
    rng = random.Random(seed)
    # 主方向：最长边
    best, ang = 0, 0
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L > best:
            best, ang = L, math.atan2(b[1] - a[1], b[0] - a[0])
    # 候选种子点
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    cand = []
    y = min(ys) + 0.25
    while y < max(ys):
        x = min(xs) + 0.25
        while x < max(xs):
            if plan.point_in_polygon((x, y), poly):
                de = min(seg_dist((x, y), poly[i], poly[(i + 1) % n]) for i in range(n))
                dp = min(seg_dist((x, y), ip[0], ip[-1]) for ip in inner_paths)
                df = math.hypot(x - feat[0], y - feat[1])
                if de > 3.0 and dp > 2.1 and df > 3.7:
                    cand.append((x, y))
            x += 0.5
        y += 0.5
    rng.shuffle(cand)
    seeds = []
    for c in cand:
        if all(math.hypot(c[0] - s[0], c[1] - s[1]) > 3.6 for s in seeds):
            seeds.append(c)
    curves = []

    def volute(c, a0, dirn, R, turns=1.2, k=0.5):
        T = turns * 2 * math.pi
        m = int(T * R / 0.02) + 12
        pts = []
        for i in range(m + 1):
            t = T * i / m
            r = R * math.exp(-k * t / math.pi)
            th = a0 + dirn * t
            pts.append((c[0] + r * math.cos(th), c[1] + r * math.sin(th)))
        return pts

    for i, s in enumerate(seeds):
        phi = ang + (math.pi / 2 if i % 3 == 2 else 0) + rng.uniform(-0.35, 0.35)
        L = rng.uniform(1.3, 1.7)
        R = rng.uniform(0.55, 0.72)
        u = Vector((math.cos(phi), math.sin(phi)))
        v = Vector((-u.y, u.x))
        S = Vector(s)
        c1, c2 = S - u * (L / 2), S + u * (L / 2)
        if i % 2 == 0:      # S 形双涡卷
            a1 = volute(c1, phi + math.pi / 2, 1, R)
            a2 = volute(c2, phi - math.pi / 2, 1, R)
            p0, p1 = c1 + v * R, c2 - v * R
        else:               # C 形（心形）双涡卷
            a1 = volute(c1, phi + math.pi / 2, 1, R)
            a2 = volute(c2, phi + math.pi / 2, -1, R)
            p0, p1 = c1 + v * R, c2 + v * R
        conn = []
        for k in range(41):
            t = k / 40
            q = p0.lerp(p1, t) + v * (0.25 * math.sin(math.pi * t) * (1 if i % 2 else 0.6))
            conn.append((q.x, q.y))
        curves += [a1, a2, conn]
        # 卷心小球
        curves.append([(c1.x, c1.y)])
        curves.append([(c2.x, c2.y)])
    return curves


CURVES = {}


def hi_hedges(bd, curves_left, sgn, coll_hi, hedge_m, dot_src):
    """第二版：高精刺绣花纹改成真矮绿篱——沿花纹曲线扫圆顶截面（宽 0.27、高 0.30），真黄杨叶面，
    顶点加 1~1.5 cm 随机起伏；内框线、日晷外环同样做；卷心小球用圆顶小丘。"""
    poly, F, ips = bd["poly"], bd["feat"], bd["inner_paths"]
    n = len(poly)
    rng = random.Random(sum(map(ord, bd["id"])))

    def de(p):
        return min(seg_dist(p, poly[i], poly[(i + 1) % n]) for i in range(n))

    def dp(p):
        return min(seg_dist(p, ip[0], ip[-1]) for ip in ips)

    def dfe(p):
        return math.hypot(p[0] - F[0], p[1] - F[1])
    prof = [(-0.135, 0.0), (0.135, 0.0), (0.14, 0.15), (0.12, 0.235), (0.07, 0.285), (0.0, 0.3), (-0.07, 0.285),
            (-0.12, 0.235), (-0.14, 0.15)]
    lines = []
    for cv in curves_left:
        pts = [(sgn * x, y) for x, y in cv]
        if len(pts) == 1:
            p = pts[0]
            if plan.point_in_polygon(p, poly) and de(p) > 1.85 and dp(p) > 1.05 and dfe(p) > 2.45:
                d = kit.dup(dot_src, (p[0], p[1], 0.05), rot_deg=rng.uniform(0, 360), name="SITE_A_花纹球_" + bd["id"],
                            coll=coll_hi)
                kit.tag(d, role="hedge")
            continue
        lines.append((densify(pts, 0.09), 0))
    lines.append((densify(inset(poly, 1.62), 0.09, closed=True), 1))
    lines.append((densify(circle(F, 2.2, 64), 0.09, closed=True), 2))

    def okmask(pts, kind):
        A = np.array(pts, dtype=np.float64)
        X, Y = A[:, 0:1], A[:, 1:2]
        dP = np.full(X.shape, 1e9)
        for ip in ips:
            dP = np.minimum(dP, np_seg_dist(X, Y, ip[0], ip[-1]))
        dF = np.hypot(X - F[0], Y - F[1])
        if kind == 1:
            return ((dP > 1.0) & (dF > 2.3))[:, 0]
        dE = np_poly_edge_dist(X, Y, poly)
        if kind == 2:
            return ((dP > 1.0) & (dE > 1.0))[:, 0]
        return (np_pip(X, Y, poly) & (dE > 1.85) & (dP > 1.05) & (dF > 2.45))[:, 0]
    k = 0
    for pts, kind in lines:
        run = []
        m = okmask(pts, kind)
        for p, good in zip(pts + [None], list(m) + [False]):
            if p is not None and good:
                run.append(p)
                continue
            if len(run) >= 4:
                HEDGE_RUNS.append(run)
                o = kit.sweep([(x, y, 0.05) for x, y in run], prof, closed=False, mat=None,
                              name="SITE_A_刺绣绿篱_%s_%d" % (bd["id"], k), coll=coll_hi, smooth_deg=60)
                me = o.data
                co = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get("co", co)
                co = co.reshape(-1, 3)
                up = co[:, 2] > 0.09
                jit = np.random.default_rng(k + len(run)).normal(0, 0.009, (len(co), 3)).astype(np.float32)
                jit[:, 2] *= 1.4
                co[up] += jit[up]
                me.vertices.foreach_set("co", co.ravel())
                me.update()
                mat.apply(o, hedge_m)
                kit.tag(o, role="hedge", label_zh="黄杨刺绣花纹", float_ok=True)
                k += 1
            run = []
    return k


def gen_fence(path):
    """围墙顶铸铁栏杆：1.2 m × 0.8 m 一张（横向无缝），黑铁 + 金色圆头矛尖。"""
    W, Hh = 768, 512
    s = 1.2 / W
    X, Z = np.meshgrid((np.arange(W) + 0.5) * s, (np.arange(Hh) + 0.5) * (0.8 / Hh))
    iron = np.zeros(X.shape, bool)
    gold = np.zeros(X.shape, bool)
    for z0, z1 in ((0.015, 0.045), (0.20, 0.225), (0.695, 0.725)):
        iron |= (Z > z0) & (Z < z1)
    bx = (X % 0.12) - 0.06
    iron |= (np.abs(bx) < 0.0085) & (Z > 0.015) & (Z < 0.74)
    gold |= (np.hypot(bx, Z - 0.752) < 0.016)
    tip = (Z > 0.752) & (Z < 0.79) & (np.abs(bx) < 0.012 * (0.79 - Z) / 0.038)
    gold |= tip
    # 下段卷草环
    cx = (X % 0.12) - 0.0
    for c in (0.0, 0.12):
        rr = np.hypot((X % 0.12) - c, Z - 0.125)
        iron |= (np.abs(rr - 0.048) < 0.0055) & (Z > 0.045) & (Z < 0.2)
    gold |= (np.hypot((X % 0.12) - 0.06, Z - 0.125) < 0.012)
    rgba = np.zeros((Hh, W, 4), np.float32)
    shade = 0.10 + 0.05 * np.cos(bx / 0.0085 * 1.2).clip(0, 1)
    rgba[..., 0] = np.where(gold, 0.78, shade)
    rgba[..., 1] = np.where(gold, 0.60, shade)
    rgba[..., 2] = np.where(gold, 0.26, shade * 1.05)
    rgba[..., 3] = (iron | gold).astype(np.float32)
    return save_png(rgba, path)


def gen_window(path):
    """透景窗铁艺：3.0 m × 1.92 m，拱形上框、立杆 + 圆头矛尖、下部卷草带、中间金色圆章。"""
    W, Hh = 1024, 656
    s = 3.0 / W
    X, Z = np.meshgrid((np.arange(W) + 0.5) * s, (np.arange(Hh) + 0.5) * (1.92 / Hh))
    ztop = 1.55 + 0.25 * np.sin(np.pi * np.clip(X / 3.0, 0, 1))
    iron = np.zeros(X.shape, bool)
    gold = np.zeros(X.shape, bool)
    iron |= ((X < 0.045) | (X > 2.955)) & (Z < 1.58)
    iron |= (Z < 0.045)
    iron |= (np.abs(Z - ztop) < 0.022)
    for z0 in (0.36, 0.42):
        iron |= (np.abs(Z - z0) < 0.012)
    bx = ((X - 0.045) % 0.12) - 0.06
    iron |= (np.abs(bx) < 0.009) & (Z < ztop + 0.02)
    gold |= (np.hypot(bx, Z - (ztop + 0.05)) < 0.016) & (X > 0.06) & (X < 2.94)
    gold |= (Z > ztop + 0.05) & (Z < ztop + 0.095) & (np.abs(bx) < 0.012 * (ztop + 0.095 - Z) / 0.045) & (X > 0.06) & (X < 2.94)
    rr = np.hypot(((X - 0.045) % 0.24) - 0.12, Z - 0.2)
    iron |= (np.abs(rr - 0.1) < 0.008) & (Z > 0.045) & (Z < 0.36)
    iron |= (np.abs(rr - 0.05) < 0.007) & (Z > 0.045) & (Z < 0.36)
    rm = np.hypot(X - 1.5, Z - 1.05)
    gold |= (np.abs(rm - 0.3) < 0.022) | (np.abs(rm - 0.18) < 0.014)
    ang = np.arctan2(Z - 1.05, X - 1.5)
    gold |= (rm < 0.18) & (np.abs(np.sin(4 * ang)) < 0.25) & (rm > 0.04)
    gold |= rm < 0.035
    iron &= ~(rm < 0.32)
    rgba = np.zeros((Hh, W, 4), np.float32)
    rgba[..., 0] = np.where(gold, 0.80, 0.11)
    rgba[..., 1] = np.where(gold, 0.62, 0.11)
    rgba[..., 2] = np.where(gold, 0.27, 0.12)
    rgba[..., 3] = (iron | gold).astype(np.float32)
    return save_png(rgba, path)


# =========================================================================== 材质
def _bsdf(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError("没有 BSDF：" + m.name)


def tinted(base, name, rgb):
    """共享材质的变体：原贴图不变，底色乘一个颜色（导出成 baseColorFactor）。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = mat.get(base).copy()
    m.name = name
    nt = m.node_tree
    b = _bsdf(m)
    lk = b.inputs["Base Color"].links
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[7].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    if lk:
        src = lk[0].from_socket
        nt.links.remove(lk[0])
        nt.links.new(src, mix.inputs[6])
    else:
        c = b.inputs["Base Color"].default_value
        mix.inputs[6].default_value = c
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


def tex_mat(name, img_path, tile_m=None, cutoff=None, rough=0.8, metallic=0.0, spec=0.3, tint=None):
    """自建贴图材质：tile_m 给了就按世界米铺（Mapping 缩放 → KHR_texture_transform）；cutoff 给了就做透明裁切。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = _bsdf(m)
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(img_path, check_existing=True)
    tx.interpolation = "Linear"
    if tile_m:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / tile_m, 1.0 / tile_m, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    if tint is None:
        nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    else:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = (tint, tint, tint, 1.0)
        nt.links.new(tx.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = spec
    if cutoff is not None:
        lt = nt.nodes.new("ShaderNodeMath")
        lt.operation = "LESS_THAN"
        lt.inputs[1].default_value = cutoff
        sb = nt.nodes.new("ShaderNodeMath")
        sb.operation = "SUBTRACT"
        sb.inputs[0].default_value = 1.0
        nt.links.new(tx.outputs["Alpha"], lt.inputs[0])
        nt.links.new(lt.outputs[0], sb.inputs[1])
        nt.links.new(sb.outputs[0], b.inputs["Alpha"])
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
        m.use_backface_culling = False
    return m


def lamp_glass():
    m = mat.lamp(4.0, 2700)
    return m


# =========================================================================== 网格小工具
def plate(poly_xy, z, name, m, uvf, coll=None, **tags):
    """单面水平薄板（多边形，可凹），uvf(x, y) -> (u, v)。"""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, y in poly_xy]
    f = bm.faces.new(vs)
    if f.normal.z < 0:
        f.normal_flip()
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp in f.loops:
        lp[uvl].uv = uvf(lp.vert.co.x, lp.vert.co.y)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


def vquad(p0, p1, z0, z1, name, m, u_per_m, u0=0.0, coll=None, **tags):
    """竖直四边形薄板（铁艺贴图用），u = 沿长度/周期，v = 0..1。"""
    bm = bmesh.new()
    a = bm.verts.new((p0[0], p0[1], z0))
    b = bm.verts.new((p1[0], p1[1], z0))
    c = bm.verts.new((p1[0], p1[1], z1))
    d = bm.verts.new((p0[0], p0[1], z1))
    f = bm.faces.new((a, b, c, d))
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    uvl = bm.loops.layers.uv.new("UVMap")
    uv = {a: (u0, 0), b: (u0 + L * u_per_m, 0), c: (u0 + L * u_per_m, 1), d: (u0, 1)}
    for lp in f.loops:
        lp[uvl].uv = uv[lp.vert]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


def decimated_copy(me, ratio, name):
    tmp = bpy.data.objects.new("_tmp_dec", me)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    nm = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    nm.name = name
    bpy.data.objects.remove(tmp, do_unlink=True)
    return nm


def asset_mesh(asset_id):
    """取素材库里合成好的网格（kit.place 首次会导入）。"""
    o = kit.place(asset_id, (0, 0, -60))
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    return me


def mesh_obj(name, me, loc, rot_deg=0.0, scale=1.0, coll=None, **tags):
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rot_deg))
    o.scale = (scale, scale, scale)
    kit.tag(o, **tags)
    return o


_BB = {}


def _mesh_bbox(me):
    if me.name not in _BB:
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        lo, hi = co.min(0), co.max(0)
        _BB[me.name] = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return _BB[me.name]


def orient_bbox_into_zone(o):
    """越界检查按物体包围盒 8 个角判断：花坛、边篱这类斜放的薄物体，轴向包围盒的角会落进喷泉圆。
    网格本身没出界，只把物体的局部坐标轴转个角度（顶点世界位置不变），让包围盒贴着形状。"""
    if o.type != "MESH" or o.data.users > 1:
        return False
    me = o.data
    me.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    co = np.empty(len(me.vertices) * 3, np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    for deg in range(5, 180, 5):
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        # 局部坐标 = 世界坐标转 -a
        lx = c * co[:, 0] + s * co[:, 1]
        ly = -s * co[:, 0] + c * co[:, 1]
        ok = True
        for X in (lx.min(), lx.max()):
            for Y in (ly.min(), ly.max()):
                wx, wy = c * X - s * Y, s * X + c * Y
                if not in_zone(wx, wy, 0.04):
                    ok = False
        if ok:
            R = Matrix.Rotation(a, 4, "Z")
            me.transform(R.inverted())
            o.matrix_world = R
            return True
    return False


def import_parts(path):
    """导入一个 glb，返回 [(网格, 相对矩阵)]，导入的物体删掉，网格留着做链接复制。"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    res = [(o.data, o.matrix_world.copy()) for o in new if o.type == "MESH"]
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    return res


# =========================================================================== 建模
def build_ground(coll):
    """起伏草地：直线网格（关键边线对齐），扣掉前庭和游乐场，不出本块范围。"""
    xs = set(np.round(np.arange(-130.0, 42.001, 1.5), 3).tolist())
    xs |= {-112.0, -42.0, -36.0, 36.0, 42.0, -84.5, -77.0, -130.0}
    ys = set(np.round(np.arange(-112.0, -3.999, 1.5), 3).tolist())
    ys |= {-112.0, -100.0, -81.0, -18.0, -8.0, -4.0}
    xs = sorted(x for x in xs if -130 <= x <= 42)
    ys = sorted(y for y in ys if -112 <= y <= -4)
    XX, YY = np.meshgrid(np.array(xs), np.array(ys))
    ZZ = np_terrain(XX, YY)
    bm = bmesh.new()
    vid = {}

    def V(i, j):
        k = (i, j)
        if k not in vid:
            vid[k] = bm.verts.new((xs[i], ys[j], float(ZZ[j, i])))
        return vid[k]
    nf = 0
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if FORE_RECT[0] < cx < FORE_RECT[2] and FORE_RECT[1] < cy < FORE_RECT[3]:
                continue
            if PLAY_RECT[0] < cx < PLAY_RECT[2] and PLAY_RECT[1] < cy < PLAY_RECT[3]:
                continue
            if not in_zone(cx, cy):
                continue
            bm.faces.new((V(i, j), V(i + 1, j), V(i + 1, j + 1), V(i, j + 1)))
            nf += 1
    me = bpy.data.meshes.new("SITE_A_草地起伏")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("SITE_A_草地起伏", me)
    kit._coll(coll).objects.link(o)
    mat.apply(o, "草坪")
    kit.uv_world_box(o)
    kit.tag(o, role="floor", level="SITE", collide=True, label_zh="草坪")
    log("草地 %d 格" % nf)
    global GROUND_BVH
    from mathutils.bvhtree import BVHTree
    GROUND_BVH = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])
    return o


GROUND_BVH = None


def ground_z(x, y):
    """草地网格真实高度（往下打射线），没打到就用解析式。"""
    if GROUND_BVH is not None:
        hit = GROUND_BVH.ray_cast(Vector((x, y, 5.0)), Vector((0, 0, -1)), 20.0)
        if hit[0] is not None:
            return hit[0].z
    return terrain_z(x, y)


def build_paving(coll):
    beige = tinted("石板铺地", "SITE_A_米黄石板", (1.0, 0.93, 0.80))
    beige_drive = tinted("石板铺地", "SITE_A_米黄透水石材", (1.0, 0.90, 0.74))
    gravel_dark = tinted("砾石路", "SITE_A_服务车道碎石", (0.78, 0.76, 0.72))
    objs = []

    def floor(poly, top, th, m, name, **tg):
        o = kit.polygon_floor(ccw(poly), top, th, None, name, coll)
        mat.apply(o, m)
        kit.uv_world_box(o)
        kit.tag(o, role="floor", level="SITE", collide=True, **tg)
        objs.append(o)
        return o
    # 前庭打底：浅色碎石（四条斜路、花坛四周的碎石带都在这层）
    floor(rect(*FORE_RECT), 0.012, 0.06, "砾石路", "SITE_A_前庭碎石底", label_zh="前庭碎石路")
    o = objs[-1]
    # 挖喷泉圆：重建带洞的
    bpy.data.objects.remove(o, do_unlink=True)
    objs.pop()
    o = kit.polygon_floor(ccw(rect(*FORE_RECT)), 0.012, 0.06, None, "SITE_A_前庭碎石底", coll,
                          holes=[circle(FTN_C, 11.0, 64)[::-1]])
    mat.apply(o, "砾石路")
    kit.uv_world_box(o)
    kit.tag(o, role="floor", level="SITE", collide=True, label_zh="前庭碎石路")
    objs.append(o)
    # 中轴、横轴（米黄石板）
    floor(rect(-2.5, -81.0, 2.5, -57.0 + 0.0), 0.03, 0.06, beige, "SITE_A_中轴大道南", label_zh="中轴大道")
    floor(rect(-2.5, -35.0, 2.5, -18.0), 0.03, 0.06, beige, "SITE_A_中轴大道北", label_zh="中轴大道")
    floor(rect(-36.0, -48.0, -11.0, -44.0), 0.03, 0.06, beige, "SITE_A_横轴西", label_zh="东西横轴")
    floor(rect(11.0, -48.0, 36.0, -44.0), 0.03, 0.06, beige, "SITE_A_横轴东", label_zh="东西横轴")
    o = kit.polygon_floor(ccw(circle(FTN_C, 14.0, 72)), 0.032, 0.06, None, "SITE_A_喷泉环路", coll,
                          holes=[circle(FTN_C, 11.5, 72)[::-1]])
    mat.apply(o, beige)
    kit.uv_world_box(o)
    kit.tag(o, role="floor", level="SITE", collide=True, label_zh="喷泉环路")
    objs.append(o)
    # 车道（东半边）、落客广场、正门平台
    floor(strip_poly(OD["driveway"]["centerline"], 6.0), 0.03, 0.09, beige_drive, "SITE_A_车道", label_zh="车道（只走东半边）")
    floor(rect(-15.0, -18.0, 15.0, -6.0), 0.03, 0.08, "石板铺地", "SITE_A_落客广场", label_zh="落客广场")
    floor(rect(-6.15, -112.0, 4.35, -111.0), 0.03, 0.08, beige_drive, "SITE_A_门下铺地", label_zh="大门下的石板路")
    floor(strip_poly([(-4.5, -111.0), (-4.5, -84.0)], 2.0), 0.036, 0.06, beige, "SITE_A_大门内人行道", label_zh="大门内人行道")
    floor(strip_poly([(-4, -84), (-32, -84), (-39, -77), (-39, -20), (-32, -13), (-15, -12)], 3.0), 0.025, 0.06,
          "砾石路", "SITE_A_西侧步行花径", label_zh="西侧步行花径")
    floor(strip_poly(SVC_CL, 3.5), 0.022, 0.06, gravel_dark, "SITE_A_服务车道南段", label_zh="服务车道")
    # 正门前缓坡平台：y -6 处 0.03，到 y -1.5 处 0.15（≈2.6%），再平铺到门洞里的墙皮 y -0.3（门底 +0.15，改动/E8）
    def zp(y):
        return 0.03 + (min(y, -1.5) + 6.0) / 4.5 * 0.12
    for nm, ys in (("SITE_A_正门平台", (-6.0, -4.0)), ("SITE_A_正门平台_北段", (-4.0, -1.5, -0.3))):
        bm = bmesh.new()
        sec = [(ys[0], -0.1)] + [(ys[-1], -0.1)] + [(y, zp(y)) for y in reversed(ys)]   # yz 截面，逆时针
        vl = [bm.verts.new((-6.0, y, z)) for y, z in sec]
        vr = [bm.verts.new((6.0, y, z)) for y, z in sec]
        n = len(sec)
        bm.faces.new(vl[::-1])
        bm.faces.new(vr)
        for i in range(n):
            bm.faces.new((vl[i], vl[(i + 1) % n], vr[(i + 1) % n], vr[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(nm, me)
        kit._coll(coll).objects.link(o)
        mat.apply(o, "石板铺地")
        kit.uv_world_box(o)
        kit.bevel(o, 0.004, 2)
        kit.tag(o, role="floor", level="SITE", collide=True, label_zh="正门前缓坡平台（无台阶）")
        if nm.endswith("北段"):
            o["x_zone_conflict"] = "总图 zones 北边只到 y=-4；总图改动 定平台全归 SITE_A（已知越界）"
        objs.append(o)
    # 南墙根（改动）：x -20.5~20.5、从落客广场北边 y -6 一直铺到外墙皮 y -0.3，不留 y=-4 接缝
    # 第四版（检查 P3-1）：南墙根跟着正门平台一起起坡（同一 y 同一高），平台两侧不再露三角坎
    for nm, x0, x1 in (("SITE_A_南墙根_西", -20.5, -6.0), ("SITE_A_南墙根_东", 6.0, 20.5)):
        ys = (-6.0, -4.0, -1.5, -0.3)
        bm = bmesh.new()
        sec = [(ys[0], -0.1)] + [(ys[-1], -0.1)] + [(y, zp(y)) for y in reversed(ys)]
        vl = [bm.verts.new((x0, y, z)) for y, z in sec]
        vr = [bm.verts.new((x1, y, z)) for y, z in sec]
        n = len(sec)
        bm.faces.new(vl[::-1])
        bm.faces.new(vr)
        for i in range(n):
            bm.faces.new((vl[i], vl[(i + 1) % n], vr[(i + 1) % n], vr[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(nm, me)
        kit._coll(coll).objects.link(o)
        mat.apply(o, "石板铺地")
        kit.uv_world_box(o)
        kit.tag(o, role="floor", level="SITE", collide=True, label_zh="城堡南墙根石板地（随正门平台起坡）")
        o["x_zone_conflict"] = "总图改动：南墙根 y -4 到外墙皮归 SITE_A（已知越界）"
        objs.append(o)
    # 石材路缘（中轴、横轴两侧，压在碎石上）
    curb_prof = [(-0.06, 0.0), (0.06, 0.0), (0.06, 0.05), (0.045, 0.065), (-0.045, 0.065), (-0.06, 0.05)]
    curbs = [[(-2.56, -80.9), (-2.56, -57.2)], [(2.56, -80.9), (2.56, -57.2)], [(-2.56, -34.8), (-2.56, -18.1)],
             [(2.56, -34.8), (2.56, -18.1)], [(-35.9, -48.06), (-11.2, -48.06)], [(-35.9, -43.94), (-11.2, -43.94)],
             [(11.2, -48.06), (35.9, -48.06)], [(11.2, -43.94), (35.9, -43.94)]]
    for i, c in enumerate(curbs):
        kit.sweep([(c[0][0], c[0][1], 0.0), (c[1][0], c[1][1], 0.0)], curb_prof, mat="石灰岩_光面",
                  name="SITE_A_路缘石_%d" % i, coll=coll)
    for r_ in (11.44, 14.06):
        pts = [(FTN_C[0] + r_ * math.cos(a), FTN_C[1] + r_ * math.sin(a), 0.0) for a in np.linspace(0, 2 * math.pi, 97)[:-1]]
        kit.sweep(pts, curb_prof, closed=True, mat="石灰岩_光面", name="SITE_A_环路路缘", coll=coll)
    return objs


def build_wall_and_gate(coll, mats):
    iron_m, win_m = mats["fence"], mats["window"]
    brick = brick_mat()
    g = parts.iron_gate(8.0, 4.3, lod="near", loc=(0.0, -111.0, 0.0), coll=coll, name="SITE_A_欧式大铁门",
                        label_zh="欧式大铁门（8 m，电动双开）")
    for ch in list(g.children):          # 门扇马上换掉，先让出 GATE_LEAF 名字
        if "扇" in ch.name:
            for sub in list(ch.children_recursive):
                bpy.data.objects.remove(sub, do_unlink=True)
            bpy.data.objects.remove(ch, do_unlink=True)
    # 砖柱 + 腰石 + 柱帽 + 小灯笼（链接复制）
    def src(size, name, m, bevel=0.0):
        o = kit.box(size, (0, 0, -40), None, m, name, coll, anchor="bottom")
        if bevel:
            kit.bevel(o, bevel, 1)
            kit.apply_modifiers(o)
        return o
    pier = src((0.6, 0.6, 2.55), "SITE_A_砖柱", brick, 0.006)
    plinth = src((0.72, 0.72, 0.34), "SITE_A_砖柱础", "石灰岩_光面", 0.014)
    cap = src((0.8, 0.8, 0.11), "SITE_A_柱帽", "石灰岩_光面", 0.016)
    cap2 = kit.lathe([(0, 0), (0.46, 0), (0.46, 0.02), (0.12, 0.13), (0, 0.13)], 4, (0, 0, -40), (0, 0, 45),
                     "石灰岩_光面", "SITE_A_柱帽二", coll, smooth_deg=1)
    band = src((0.68, 0.68, 0.1), "SITE_A_砖柱腰石", "石灰岩_光面")
    lbase = kit.box((0.22, 0.22, 0.05), (0, 0, -40), None, "漆金属_黑", "SITE_A_柱灯座", coll, anchor="bottom")
    lglass = kit.box((0.16, 0.16, 0.24), (0, 0, -40), None, None, "SITE_A_柱灯罩", coll, anchor="bottom")
    mat.apply(lglass, lamp_glass())
    ltop = kit.lathe([(0, 0), (0.15, 0), (0.15, 0.015), (0, 0.13)], 4, (0, 0, -40), (0, 0, 45), "漆金属_黑", "SITE_A_柱灯顶", coll)
    kit.tag(lglass, web_role="lamp", role="light")
    srcs = [pier, plinth, cap, cap2, band, lbase, lglass, ltop]

    def make_pier(x, y):
        kit.dup(plinth, (x, y, 0.0), name="SITE_A_砖柱础")
        kit.dup(pier, (x, y, 0.0), name="SITE_A_砖柱")
        kit.dup(band, (x, y, 1.50), name="SITE_A_砖柱腰石")
        kit.dup(cap, (x, y, 2.55), name="SITE_A_柱帽")
        o = kit.dup(cap2, (x, y, 2.66), rot_deg=(0, 0, 45), name="SITE_A_柱帽二")
        kit.dup(lbase, (x, y, 2.79), name="SITE_A_柱灯座")
        o = kit.dup(lglass, (x, y, 2.84), name="SITE_A_柱灯罩")
        kit.tag(o, float_ok=True)
        kit.dup(ltop, (x, y, 3.08), name="SITE_A_柱灯顶")

    def bay(p0, p1, window, idx):
        """两柱之间一跨：p0/p1 是柱外皮之间的墙段端点。"""
        a, b = Vector(p0), Vector(p1)
        L = (b - a).length
        d = (b - a).normalized()
        ang = math.degrees(math.atan2(d.y, d.x))

        def seg(s0, s1, h, nm):
            c = a + d * ((s0 + s1) / 2)
            o = kit.box((s1 - s0, 0.36, h), (c.x, c.y, 0.0), ang, brick, nm, coll, anchor="bottom")
            kit.uv_world_box(o)
            kit.tag(o, role="wall", collide=True, label_zh="白砖围墙")
            cp = kit.box((s1 - s0, 0.50, 0.10), (c.x, c.y, h), ang, "石灰岩_光面", nm + "_压顶", coll, anchor="bottom")
            kit.uv_world_box(cp)
            kit.tag(cp, role="wall")
        if window and L > 4.0:
            s0 = (L - 3.0) / 2
            seg(0, s0, 1.52, "SITE_A_围墙_%d_a" % idx)
            seg(s0 + 3.0, L, 1.52, "SITE_A_围墙_%d_b" % idx)
            seg(s0, s0 + 3.0, 0.40, "SITE_A_围墙_%d_窗台" % idx)
            vquad(tuple(a + d * s0), tuple(a + d * (s0 + 3.0)), 0.50, 2.4, "SITE_A_透景窗铁艺_%d" % idx, win_m, 1 / 3.0,
                  coll=coll, role="railing", float_ok=True, label_zh="铁艺透景窗", web_role="clip_skip")
            vquad(tuple(a), tuple(a + d * s0), 1.62, 2.4, "SITE_A_围墙铁艺_%d_a" % idx, iron_m, 1 / 1.2, coll=coll,
                  role="railing", float_ok=True)
            vquad(tuple(a + d * (s0 + 3.0)), tuple(b), 1.62, 2.4, "SITE_A_围墙铁艺_%d_b" % idx, iron_m, 1 / 1.2,
                  coll=coll, role="railing", float_ok=True)
        else:
            seg(0, L, 1.52, "SITE_A_围墙_%d" % idx)
            vquad(tuple(a), tuple(b), 1.62, 2.4, "SITE_A_围墙铁艺_%d" % idx, iron_m, 1 / 1.2, coll=coll,
                  role="railing", float_ok=True, label_zh="铸铁花饰压顶")

    idx = 0
    # 南墙西段：人行门柱 -6.15（石柱，另建），往西每 6 m 一柱，到西南角柱 -129
    piers_w = [-6.15 - 6.0 * k for k in range(0, 21)] + [-129.0]
    piers_w = sorted(set(round(x, 3) for x in piers_w if x >= -129.0), reverse=True)
    for x in piers_w[1:]:
        make_pier(x, -111.0)
    for k in range(len(piers_w) - 1):
        xa, xb = piers_w[k] - 0.3, piers_w[k + 1] + 0.3
        bay((xa, -111.0), (xb, -111.0), window=(k % 2 == 1), idx=idx)
        idx += 1
    # 南墙东段：东侧花窗石柱 6.15（另建），往东 10.35 起每 6 m，到 x=42（东边由 SITE_B 接）
    piers_e = [4.35 + 6.0 * k for k in range(1, 7)]
    for x in piers_e:
        make_pier(x, -111.0)
    xs = [6.45] + [v for x in piers_e for v in (x - 0.3, x + 0.3)] + [41.98]
    for k in range(0, len(xs), 2):
        bay((xs[k], -111.0), (xs[k + 1], -111.0), window=((k // 2) % 2 == 1), idx=idx)
        idx += 1
    # 西墙：角柱 (-129,-111) 往北每 6 m，到 y=-4（北边由 SITE_C 接）
    piers_n = [-111.0 + 6.0 * k for k in range(1, 18)]
    for y in piers_n:
        make_pier(-129.0, y)
    ys = [-110.7] + [v for y in piers_n for v in (y - 0.3, y + 0.3)] + [-4.02]
    for k in range(0, len(ys), 2):
        bay((-129.0, ys[k + 1]), (-129.0, ys[k]), window=((k // 2) % 2 == 1), idx=idx)
        idx += 1
    for s in srcs:
        bpy.data.objects.remove(s, do_unlink=True)
    log("围墙 %d 跨、砖柱 %d 根" % (idx, len(piers_w) + len(piers_e) + len(piers_n)))
    return g


def extend_to_edge(ip, poly, feat):
    """总图的花坛小径停在花坛里面约 1.5 m，没通到边；顺着方向延长到花坛边外 0.1 m，人能走进去。"""
    a, b = Vector(ip[0]), Vector(ip[-1])
    f = Vector(feat)
    if (a - f).length > (b - f).length:
        a, b = b, a
    d = (b - a).normalized()
    p = b.copy()
    for _ in range(400):
        if not plan.point_in_polygon((p.x, p.y), poly):
            break
        p += d * 0.05
    p += d * 0.1
    return [(a.x, a.y), (p.x, p.y)]


# =========================================================================== 第三版：凡尔赛式锻铁大门


GAPS = {}


def measure_gaps(emp, tag):
    """量门扇净缝：在几个高度上取 ±1.5 cm 一薄层，把门扇所有子物体落在这层的网格边和这层平面求交点的 x，
    排序后两段实体之间的空档就是净缝（边插值求交，不靠顶点疏密）。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    res = {}
    for zc in (0.4, 0.9, 1.5, 1.9, 2.6, 3.4, 3.9):
        segs = []
        for o in emp.children_recursive:
            if o.type != "MESH":
                continue
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = o.matrix_world
            co = [mw @ v.co for v in me.vertices]
            xs = []
            for e in me.edges:
                a, b = co[e.vertices[0]], co[e.vertices[1]]
                if (a.z - zc) * (b.z - zc) <= 0 and abs(a.z - b.z) > 1e-9:
                    s = (zc - a.z) / (b.z - a.z)
                    xs.append(a.x + (b.x - a.x) * s)
            ev.to_mesh_clear()
            if len(xs) >= 2:
                segs.append((min(xs), max(xs)))
        if not segs:
            continue
        segs.sort()
        merged = [list(segs[0])]
        for a, b in segs[1:]:
            if a <= merged[-1][1] + 1e-4:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        gaps = [merged[i + 1][0] - merged[i][1] for i in range(len(merged) - 1)]
        res["z=%.1f" % zc] = round(max(gaps), 3) if gaps else 0.0
    GAPS[tag] = res
    log("  量缝 %s：%s" % (tag, res))
    return res


def replace_gate(coll, coll_web, coll_hi):
    """第 5 版：只留构件库铁门的根节点和两盏灯；门扇、门柱、侧门换成本块自己的庄园锻铁门和石柱。"""
    root = bpy.data.objects.get("SITE_A_欧式大铁门")
    lamps = []
    for ch in list(root.children):
        if ch.name.startswith("SITE_A_欧式大铁门_门柱灯"):
            lamps.append(ch)
        else:
            for sub in list(ch.children_recursive):
                bpy.data.objects.remove(sub, do_unlink=True)
            bpy.data.objects.remove(ch, do_unlink=True)
    lw, _ = GATE.build(coll_web, "web")
    lh, _ = GATE.build(coll_hi, "hi", suffix="_高精")
    for e in lw:
        measure_gaps(e, "网页_" + e.name)
    for e in lh:
        measure_gaps(e, "高精_" + e.name)
    for c, lod, sfx in ((coll_web, "web", ""), (coll_hi, "hi", "_高精")):
        e = GATE.side_gates(c, lod, sfx)
        measure_gaps(e, lod + "_侧门")
        for x in (-4.37, 4.37):
            for o in GATE.stone_pier(c, x, lod, H=4.45, w=0.66):
                kit.tag(o, role="pier", collide=True)
        for x in (-6.15, 6.15):
            for o in GATE.stone_pier(c, x, lod, H=3.05, w=0.56, name="SITE_A_侧门石柱", urn_s=0.72):
                kit.tag(o, role="pier", collide=True)
    for ch in lamps:
        x = -4.37 if ch.matrix_world.translation.x < 0 else 4.37
        p = GATE.lamp_bracket(coll, x, 3.05, "web")
        ch.parent = root
        ch.matrix_parent_inverse = Matrix.Identity(4)
        ch.location = (p[0], p[1] - root.location.y, p[2])
    bpy.context.view_layer.update()
    for x in (-4.37, 4.37):
        for c, rose in ((coll_hi, True),):
            YUAN.put("rose:white", 1, x, -111.0, 4.86, 0.0, 0.95)
            YUAN.put("forget", 0, x, -111.0, 4.84, 1.0, 1.15)
    YUAN.cards("SITE_A_门柱瓮花", coll_web, [(x, -111.0, 4.84, 2, 0.3, 1.0) for x in (-4.37, 4.37)] +
               [(x, -111.0, 3.36, 1, 0.8, 0.7) for x in (-6.15, 6.15)], FM, 3, role="plant", float_ok=True)
    for x in (-6.15, 6.15):
        YUAN.put("rose:pink", 1, x, -111.0, 3.34, 0.0, 0.7)


def brick_mat():
    """第 5 版白砖：自己画的白砖 + 灰缝法线，0.9 m 一张。"""
    m = tex_mat("SITE_A_白砖", os.path.join(TEX, "SITE_A_白砖.png"), tile_m=0.9, rough=0.78, spec=0.3)
    nt = m.node_tree
    if not any(n.type == "NORMAL_MAP" for n in nt.nodes):
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(os.path.join(TEX, "SITE_A_白砖_法线.png"), check_existing=True)
        tx.image.colorspace_settings.name = "Non-Color"
        mp = [n for n in nt.nodes if n.type == "MAPPING"][0]
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tx.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], _bsdf(m).inputs["Normal"])
    return m


def bed_data():
    beds = []
    for fb in OD["flowerbeds"]:
        poly = ccw(fb["polygon"])
        ips = [extend_to_edge([tuple(p) for p in ip["centerline"]], poly, fb["feature"]["location"])
               for ip in fb["inner_paths"]]
        beds.append(dict(id=fb["id"], poly=poly, feat=tuple(fb["feature"]["location"]), kind=fb["feature"]["kind"],
                         inner_paths=ips, left=(sum(p[0] for p in poly) < 0)))
    return beds


def mirror_bed(bd):
    return dict(bd, poly=ccw([(-x, y) for x, y in bd["poly"]]), feat=(-bd["feat"][0], bd["feat"][1]),
                inner_paths=[[(-x, y) for x, y in ip] for ip in bd["inner_paths"]])


def hedge_runs(bd, d_in=0.3):
    """立体边篱的走线：花坛边往里 d_in，在两条小径出口处断开。返回开口折线列表。"""
    loop = inset(bd["poly"], d_in)
    exits = []
    for ip in bd["inner_paths"]:
        e = ip[-1] if math.hypot(ip[-1][0] - bd["feat"][0], ip[-1][1] - bd["feat"][1]) > \
            math.hypot(ip[0][0] - bd["feat"][0], ip[0][1] - bd["feat"][1]) else ip[0]
        exits.append((e, ip))
    pts = densify(loop, 1.5, closed=True)
    # 出口附近加密
    dense = []
    for p in pts:
        dense.append(p)
    pts2 = []
    n = len(dense)
    for i in range(n):
        a, b = dense[i], dense[(i + 1) % n]
        near = min(min(seg_dist(a, ip[0], ip[-1]), seg_dist(b, ip[0], ip[-1])) for _, ip in exits)
        if near < 1.6:
            pts2 += densify([a, b], 0.3)[:-1]
        else:
            pts2.append(a)
    keep = [min(seg_dist(p, ip[0], ip[-1]) for _, ip in exits) > 0.82 for p in pts2]
    if all(keep):
        return [pts2 + [pts2[0]]]
    # 从一个断点后开始，收集连续段
    n = len(pts2)
    start = keep.index(False)
    runs, cur = [], []
    for k in range(1, n + 1):
        i = (start + k) % n
        if keep[i]:
            cur.append(pts2[i])
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


BRO = {}


def broderie_tex(pid, bd, runs, fol_path):
    """网页版刺绣花纹：把左边花坛的曲线走线画成一张带透明的俯视贴图（左右花坛镜像共用）。"""
    xs, ys = [p[0] for p in bd["poly"]], [p[1] for p in bd["poly"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    S = 1024
    px, py = (x1 - x0) / S, (y1 - y0) / S
    D = np.full((S, S), 9.0, np.float32)
    for run in runs:
        pts = list(run[::2])
        if pts[-1] != run[-1]:
            pts.append(run[-1])
        for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
            i0, i1 = max(0, int((min(ax, bx) - .22 - x0) / px)), min(S, int((max(ax, bx) + .22 - x0) / px) + 1)
            j0, j1 = max(0, int((min(ay, by) - .22 - y0) / py)), min(S, int((max(ay, by) + .22 - y0) / py) + 1)
            if i1 <= i0 or j1 <= j0:
                continue
            X = x0 + (np.arange(i0, i1) + .5) * px
            Y = (y0 + (np.arange(j0, j1) + .5) * py)[:, None]
            dx, dy = bx - ax, by - ay
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            d = np.hypot(X - ax - t * dx, Y - ay - t * dy).astype(np.float32)
            D[j0:j1, i0:i1] = np.minimum(D[j0:j1, i0:i1], d)
    rng = np.random.default_rng(sum(map(ord, pid)))
    noise = np.repeat(np.repeat(rng.random((S // 2, S // 2)) - .5, 2, 0), 2, 1) * .085
    alpha = (D < .14 + noise).astype(np.float32)
    img = bpy.data.images.load(fol_path, check_existing=True)
    w, h = img.size
    fol = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(fol)
    fol = fol.reshape(h, w, 4)[..., :3]
    ui = (((x0 + (np.arange(S) + .5) * px) / .6 % 1.0) * w).astype(np.int32)
    vi = (((y0 + (np.arange(S) + .5) * py) / .6 % 1.0) * h).astype(np.int32)
    shade = 1.35 - .75 * np.clip(D / .16, 0, 1) ** 2
    rgb = np.clip(fol[vi[:, None], ui[None, :]] * shade[..., None], 0, 1)
    rgb[D > .25] = fol.reshape(-1, 3).mean(0)
    sx = 1.0 if bd["left"] else -1.0                # 圈按这一块花坛算，顶面贴图和侧墙都用它
    loops, alpha = V6.hedge_shape(alpha, ((sx * (x1 - x0), 0.0, sx * x0), (0.0, y1 - y0, y0)), tol=.085)
    BRO["圈", pid] = loops
    path = save_png(np.dstack([rgb, alpha]).astype(np.float32), os.path.join(TEX, "SITE_A_花纹绿篱_%s.png" % pid))
    BRO[pid] = (x0, x1, y0, y1, path)
    BRO["fol"] = fol_path


def hedge_side_mat(fol_path):
    """矮篱侧墙的叶子料。"""
    if V6.HEDGE_SIDE in bpy.data.materials:
        return bpy.data.materials[V6.HEDGE_SIDE]
    img = bpy.data.images.load(fol_path, check_existing=True)
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(img.size[1], img.size[0], 4)
    a[..., :3] = np.clip(a[..., :3] * V6.SIDE_GAIN, 0, 1)
    m = tex_mat(V6.HEDGE_SIDE, save_png(a, os.path.join(TEX, "SITE_A_矮篱侧叶.png")), tile_m=1.0, rough=0.85, spec=0.2)
    b = _bsdf(m)
    tx = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE")
    m.node_tree.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = V6.SIDE_GLOW
    return m


def broderie(coll, bd, pid, suffix="", zs=(.17, .215, .26)):
    """花坛上一层刺绣薄片（zs 最高那层）加一圈绿叶侧墙，看着是矮绿篱卷草。"""
    x0, x1, y0, y1, path = BRO[pid]
    top = tex_mat("SITE_A_花纹绿篱_%s" % pid, BRO["fol"], tile_m=.6, rough=0.85, spec=0.2)    # 顶面铺真小叶
    name = "SITE_A_刺绣绿篱网页_%s%s" % (bd["id"], suffix)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    z = zs[-1]                                      # 只留顶上一层；下面压暗的两层看着是一圈黑，换成绿叶侧墙
    sx = 1.0 if bd["left"] else -1.0
    M = np.array(((sx * (x1 - x0), 0.0, sx * x0), (0.0, y1 - y0, y0)))
    rings = [(q @ M[:, :2].T + M[:, 2])[::int(sx)][:-1] for q in BRO["圈", pid]]
    for tri in V6.triangulate(rings)[0]:            # 顶面按圈切出实面
        f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in tri])
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x / .5, lp.vert.co.y / .5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(top)
    # 侧墙：沿贴图的透明边界立一圈，料和黄杨叶面一样
    uv2xy = ((sx * (x1 - x0), 0.0, sx * x0), (0.0, y1 - y0, y0))
    P, _, UV, F = V6.hedge_walls(BRO["圈", pid], uv2xy, .1, z - .002)[V6.HEDGE_SIDE]
    verts = [tuple(v.co) for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    uvs = [tuple(d.uv) for d in me.uv_layers["UVMap"].data]
    n0, k0 = len(verts), len(faces)
    verts += [tuple(map(float, v)) for v in P]
    faces += [tuple(n0 + i for i in t) for t in F]
    uvs += [UV[i] for t in F for i in t]
    me2 = bpy.data.meshes.new(name)
    me2.from_pydata(verts, [], faces)
    me2.materials.append(top)
    me2.materials.append(hedge_side_mat(BRO["fol"]))
    me2.polygons.foreach_set("material_index", [0] * k0 + [1] * len(F))
    me2.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for u in uvs for c in u])
    me2.update()
    bpy.data.meshes.remove(me)
    me2.name = name
    o = bpy.data.objects.new(name, me2)
    kit._coll(coll).objects.link(o)
    kit.tag(o, role="hedge", float_ok=True, label_zh="黄杨刺绣花纹")


def build_beds(coll, coll_web, coll_hi, mats):
    hedge_m = mats["hedge"]
    dot_src = kit.lathe([(0, 0), (0.24, 0), (0.25, 0.08), (0.21, 0.2), (0.12, 0.28), (0, 0.3)], 16, (0, 0, -40), None,
                        None, "SITE_A_花纹球", coll_hi)
    mat.apply(dot_src, hedge_m)
    kit.uv_world_box(dot_src)
    prof = HEDGE_PROF
    # 日晷、石凳（各做一个，链接复制）
    sun_ped = kit.lathe([(0, 0), (0.36, 0), (0.36, 0.08), (0.3, 0.1), (0.3, 0.14), (0.2, 0.22), (0.15, 0.5), (0.17, 0.66),
                         (0.24, 0.74), (0.3, 0.78), (0.3, 0.86), (0, 0.86)], 28, (0, 0, -40), None, "石灰岩_光面",
                        "SITE_A_日晷石座", coll)
    kit.apply_modifiers(sun_ped)
    dial = kit.cylinder(0.27, 0.025, (0, 0, -40), None, "铜_旧绿", "SITE_A_日晷盘", coll, segments=40)
    gbm = bmesh.new()
    gv = [gbm.verts.new(p) for p in ((-0.2, -0.006, 0), (0.18, -0.006, 0), (-0.2, -0.006, 0.2),
                                     (-0.2, 0.006, 0), (0.18, 0.006, 0), (-0.2, 0.006, 0.2))]
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        gbm.faces.new([gv[i] for i in f])
    gme = bpy.data.meshes.new("SITE_A_日晷晷针")
    gbm.to_mesh(gme)
    gbm.free()
    gnom = bpy.data.objects.new("SITE_A_日晷晷针", gme)
    kit._coll(coll).objects.link(gnom)
    gnom.location = (0, 0, -40)
    mat.apply(gnom, "铜_旧绿")
    kit.uv_world_box(gnom)
    seat = kit.beveled_box((1.7, 0.46, 0.09), (0, 0, -40), None, "石灰岩_光面", "SITE_A_石凳面", coll, anchor="bottom",
                           width=0.012)
    kit.apply_modifiers(seat)
    leg = kit.beveled_box((0.16, 0.4, 0.36), (0, 0, -40), None, "石灰岩_光面", "SITE_A_石凳腿", coll, anchor="bottom",
                          width=0.01)
    kit.apply_modifiers(leg)
    srcs = [sun_ped, dial, gnom, seat, leg, dot_src]

    lod_data = {"web": {}, "mob": {}}
    for bd in bed_data():
        fid = bd["id"]
        base_id = {"FB02": "FB01", "FB04": "FB03", "FB06": "FB05", "FB08": "FB07"}.get(fid, fid)
        sgn = 1.0 if bd["left"] else -1.0
        o = kit.polygon_floor(bd["poly"], 0.05, 0.08, None, "SITE_A_花坛底_" + fid, coll)
        mat.apply(o, "泥土")
        kit.uv_world_box(o)
        kit.tag(o, role="floor", level="SITE", label_zh="法式刺绣花坛", x_bed=fid)
        o = kit.polygon_floor(ccw(inset(bd["poly"], 1.62)), 0.054, 0.02, None, "SITE_A_花坛碎砖_" + fid, coll)
        mat.apply(o, "泥土")
        kit.uv_world_box(o)
        kit.tag(o, role="floor", label_zh="花下的泥土")
        # 高精版：真矮绿篱（曲线段同时记下来给撒花避让和网页版用）
        HEDGE_RUNS[:] = []
        n_h = hi_hedges(bd, CURVES[base_id], sgn, coll_hi, hedge_m, dot_src)
        runs = [list(r) for r in HEDGE_RUNS]
        hedge_pts = [p for r in runs for p in r]
        if fid == base_id:
            broderie_tex(base_id, bd, runs, mats["fol_path"])
        broderie(coll_web, bd, base_id)
        lod_data.setdefault("runs", {})[fid] = runs
        # 边缘小石子
        edges = [densify(strip_poly(ip, 1.24), 0.05, closed=True) for ip in bd["inner_paths"]]
        edges.append(densify(circle(bd["feat"], 1.9, 120), 0.05, closed=True))
        pb = bmesh.new()
        for line in edges:
            for (px, py) in line:
                if RNG.random() > 0.45:
                    continue
                r = RNG.uniform(0.014, 0.03)
                cx, cy = px + RNG.uniform(-0.05, 0.05), py + RNG.uniform(-0.05, 0.05)
                bmesh.ops.create_icosphere(pb, subdivisions=1, radius=r, matrix=Matrix.Translation(
                    (cx, cy, 0.056 + r * 0.25)) @ Matrix.Diagonal((1.0, RNG.uniform(0.7, 1.0), 0.45, 1.0)))
        pme = bpy.data.meshes.new("SITE_A_小石子_" + fid)
        pb.to_mesh(pme)
        pb.free()
        po = bpy.data.objects.new("SITE_A_小石子_" + fid, pme)
        coll_hi.objects.link(po)
        mat.apply(po, "石灰岩_光面")
        kit.uv_world_box(po)
        kit.tag(po, float_ok=True, label_zh="小石子")
        # 立体边篱
        for i, run in enumerate(hedge_runs(bd)):
            h = edge_hedge(coll, run, "SITE_A_黄杨边篱_%s_%d" % (fid, i), prof, 0.8, mats["hedge_edge"])
            kit.tag(h, role="hedge", label_zh="黄杨矮篱", collide=True)
        sprigs(coll_web, hedge_runs(bd), "SITE_A_篱枝_" + fid, 0.3)
        rr = random.Random(fid)
        for run in hedge_runs(bd):
            for x, y in densify(run, 0.13):
                for _ in range(2):
                    a, off = rr.uniform(0, 6.28), rr.uniform(.03, .16)
                    YUAN.put("boxlight", rr.randrange(3), x + off * math.cos(a), y + off * math.sin(a),
                             .27 - off * .5, rr.uniform(0, 6.28), rr.uniform(.6, .95))
        # 小径（白碎石）和中心圆
        for ip in bd["inner_paths"]:
            o = kit.polygon_floor(strip_poly(ip, 1.2), 0.056, 0.03, None, "SITE_A_花坛小径_" + fid, coll)
            mat.apply(o, "砾石路")
            kit.uv_world_box(o)
            kit.tag(o, role="floor", label_zh="花坛里的小路")
        o = kit.polygon_floor(ccw(circle(bd["feat"], 1.85, 40)), 0.057, 0.03, None, "SITE_A_花坛圆心_" + fid, coll)
        mat.apply(o, "砾石路")
        kit.uv_world_box(o)
        kit.tag(o, role="floor")
        fx, fy = bd["feat"]
        if bd["kind"] == "日晷":
            kit.dup(sun_ped, (fx, fy, 0.057), name="SITE_A_日晷_" + fid)
            kit.dup(dial, (fx, fy, 0.917), name="SITE_A_日晷盘_" + fid)
            g = kit.dup(gnom, (fx, fy, 0.942), rot_deg=90, name="SITE_A_日晷针_" + fid)
            kit.tag(g, label_zh="日晷")
        else:
            for s in (-1, 1):
                ang = 90 if abs(fx) > 15 else 0
                dx, dy = (s * 1.05, 0) if ang == 90 else (0, s * 1.05)
                cx, cy = fx + dx, fy + dy
                for t in (-0.62, 0.62):
                    ox, oy = (0, t) if ang == 90 else (t, 0)
                    kit.dup(leg, (cx + ox, cy + oy, 0.057), rot_deg=ang, name="SITE_A_石凳腿_" + fid)
                st = kit.dup(seat, (cx, cy, 0.417), rot_deg=ang, name="SITE_A_石凳_" + fid)
                kit.tag(st, label_zh="小石凳")
        # 花
        n = YUAN.plant_bed(bd, coll_web, coll_hi, FM, hedge_pts, lod_data)
        YUAN.web_bed(fid, lod_data["web"][fid], coll_web, FM, "web")
        log("  %s 真绿篱 %d 段、高精花 %d 株、网页花丛卡 %d+%d" % (fid, n_h, n, len(lod_data["web"][fid]["cards"]),
                                                       len(lod_data["web"][fid]["edge"])))
    for s in srcs:
        bpy.data.objects.remove(s, do_unlink=True)
    # 改动：两条斜路南端缩到 (±33,-78)，端头一道矮黄杨篱收口，篱外到前庭角是草地
    for sx in (1.0, -1.0):
        d = Vector((sx * 0.7174, -0.6967))
        nrm = Vector((d.y, -d.x))
        c = Vector((sx * 33.0, -78.0))
        a, b = c - nrm * 1.45, c + nrm * 1.45
        h = kit.sweep([(a.x, a.y, 0.012), (b.x, b.y, 0.012)], prof, closed=False, mat=None,
                      name="SITE_A_斜路端头绿篱", coll=coll, smooth_deg=50)
        mat.apply(h, hedge_m)
        kit.tag(h, role="hedge", label_zh="斜路端头矮篱", collide=True)
        tri = [(sx * 30.08, -81.0), (sx * 36.0, -81.0), (sx * 36.0, -74.92)]
        o = kit.polygon_floor(ccw(tri), 0.022, 0.03, None, "SITE_A_斜路端头草地", coll)
        mat.apply(o, "草坪")
        kit.uv_world_box(o)
        kit.tag(o, role="floor", label_zh="草地")
    return lod_data


def build_arches_and_urns(coll, coll_web, coll_hi):
    """花坛小路口的铁花拱（爬藤玫瑰）和中轴四角的花钵。"""
    beds = bed_data()
    spots = YUAN.arch_spots(beds)
    for i, (fid, k, c, d) in enumerate(spots):
        pts = YUAN.arch(fid, k, c, d, coll, "web", FM, RNG)
        col = "pink" if i % 3 else "white"
        for j, (x, y, z) in enumerate(pts):
            YUAN.put("@c:" + col, j % 3, x, y, z, RNG.uniform(0, 6.28), RNG.uniform(0.75, 1.05))
    ped_src = kit.box((0.56, 0.56, 0.7), (0, 0, -40), None, "石灰岩_米白", "SITE_A_角钵座", coll, anchor="bottom")
    kit.bevel(ped_src, 0.02, 1)
    kit.apply_modifiers(ped_src)
    urn_cards = []
    for x, y in ((-3.15, -60.7), (3.15, -60.7), (-3.15, -31.3), (3.15, -31.3)):
        kit.dup(ped_src, (x, y, 0.05), name="SITE_A_角钵座")
        u = GATE.urn(coll, x, y, 0.75, 1.0, "web", "SITE_A_角钵")
        kit.tag(u, role="prop", label_zh="石花钵")
        YUAN.put("rose:pink", 2, x, y, 1.16, 0.0, 0.85)
        YUAN.put("pansy:white", 1, x, y, 1.17, 1.0, 1.2)
        urn_cards.append((x, y, 1.14, 1, 0.4, 0.95))
    bpy.data.objects.remove(ped_src, do_unlink=True)
    YUAN.cards("SITE_A_角钵花", coll_web, urn_cards, FM, 3, role="plant", float_ok=True)
    log("花拱 %d 座" % len(spots))


def build_props(coll, coll_web, coll_hi):
    # 林荫道椴树：网页用远景版，高精用全面数
    lod1 = import_parts(os.path.join(ROOT, "assets", "nature", "tree_ash_large", "tree_ash_large_lod1.glb"))
    rows = OD["allee"]["rows"]
    k = 0
    for row in rows:
        for (x, y) in row:
            if y < -105:
                y += 0.35                  # 最南一对往里挪一点：树冠不越过本块南边 y -112
            z = ground_z(x, y) - 0.005
            sc_t = 0.46 if y < -105 else 0.5        # 最南一对离墙近，树冠缩一点不出本块
            # 树冠靠近南墙：转角度让树冠包围盒不出本块（y ≥ -112）
            rot = RNG.uniform(0, 360)
            for tr in range(72):
                T = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Scale(sc_t, 4)
                ymin = min((T @ mw @ Vector(c)).y for me, mw in lod1 for c in _mesh_bbox(me))
                if ymin >= -111.95:
                    break
                rot += 5.0
            TREES.append((x, y, z, rot, sc_t))
            th = kit.place("tree_ash_large", (x, y, z), rot, sc_t, coll=coll_hi, name="SITE_A_椴树", label_zh="林荫道椴树")
            bpy.context.view_layer.update()
            if min((th.matrix_world @ Vector(c)).y for c in th.bound_box) < -111.95:
                for tr in range(72):
                    th.rotation_euler[2] += math.radians(5)
                    bpy.context.view_layer.update()
                    if min((th.matrix_world @ Vector(c)).y for c in th.bound_box) >= -111.95:
                        break
            k += 1
    pts = [(mw @ Vector(c)) for me, mw in lod1 for c in _mesh_bbox(me)]
    TREE_DIM[:] = [max(p.z for p in pts) * .5, (max(p.x for p in pts) - min(p.x for p in pts)) * .25,
                   next(me.materials[0] for me, mw in lod1 if "bark" in me.materials[0].name)]
    place_trees(coll_web, tree_protos("web", *TREE_DIM), TREES)
    log("椴树 %d 棵，高 %.1f m，冠半径 %.1f m" % (len(TREES), TREE_DIM[0], TREE_DIM[1]))
    # 路灯（复古灯柱）：网页用减面版
    lamp_full = asset_mesh("lamp_post_vintage")
    lamp_dec = decimated_copy(lamp_full, 0.26, "SITE_A_路灯_减面")
    lamps = [(-35.5, -71.0), (35.5, -71.0), (-35.5, -50.6), (35.5, -50.6), (-35.5, -24.0), (35.5, -24.0),
             (-14.4, -6.6), (14.4, -6.6)]
    for i, (x, y) in enumerate(lamps):
        rot = 90 if abs(x) > 30 else 0
        mesh_obj("SITE_A_路灯", lamp_dec, (x, y, 0.012 if abs(x) > 30 else 0.03), rot, 1.0, coll_web, label_zh="庭院灯柱",
                 asset="lamp_post_vintage")
        mesh_obj("SITE_A_路灯", lamp_full, (x, y, 0.012 if abs(x) > 30 else 0.03), rot, 1.0, coll_hi, label_zh="庭院灯柱",
                 asset="lamp_post_vintage")
        kit.light("point", (x, y, 2.75), 60, 2700, 0.06, name="SITE_A_路灯光", coll=coll, web_role="night_light")
    # 花钵（石座 + 花钵）：中轴两端
    urn_full = asset_mesh("garden_urn")
    urn_dec = decimated_copy(urn_full, 0.32, "SITE_A_花钵_减面")
    ped = kit.beveled_box((0.62, 0.62, 0.62), (0, 0, -40), None, "石灰岩_光面", "SITE_A_花钵石座", coll, anchor="bottom",
                          width=0.012)
    kit.apply_modifiers(ped)
    for (x, y) in ((-3.4, -80.5), (3.4, -80.5), (-3.4, -18.6), (3.4, -18.6)):
        kit.dup(ped, (x, y, 0.012), name="SITE_A_花钵石座")
        mesh_obj("SITE_A_花钵", urn_dec, (x, y, 0.632), 0, 1.0, coll_web, label_zh="花钵", asset="garden_urn")
        mesh_obj("SITE_A_花钵", urn_full, (x, y, 0.632), 0, 1.0, coll_hi, label_zh="花钵", asset="garden_urn")
    bpy.data.objects.remove(ped, do_unlink=True)
    # 长椅：横轴两侧面对面
    for x in (-30.0, -20.0, 20.0, 30.0):
        kit.place("bench_painted", (x, -44.32, 0.03), 0, 1.0, coll=coll, name="SITE_A_长椅", label_zh="长椅")
        kit.place("bench_painted", (x, -47.68, 0.03), 180, 1.0, coll=coll, name="SITE_A_长椅", label_zh="长椅")
    # 升降桩：落客广场西端 x=-15
    post = kit.cylinder(0.105, 0.68, (0, 0, -40), None, "不锈钢_拉丝", "SITE_A_升降桩", coll, segments=20)
    band = kit.cylinder(0.108, 0.05, (0, 0, -40), None, None, "SITE_A_升降桩反光带", coll, segments=20)
    mat.apply(band, mat.paint("#B8261E", 0.35, name="SITE_A_反光红"))
    ring = kit.cylinder(0.16, 0.012, (0, 0, -40), None, "不锈钢_拉丝", "SITE_A_升降桩底圈", coll, segments=20)
    for y in np.linspace(-17.0, -7.0, 7):
        if abs(y + 12.0) < 0.9:
            continue        # 中间留给西侧花径进广场
        kit.dup(ring, (-15.0, float(y), 0.03), name="SITE_A_升降桩底圈")
        o = kit.dup(post, (-15.0, float(y), 0.03), name="SITE_A_升降桩")
        kit.tag(o, label_zh="升降桩（挡车不挡人）")
        b2 = kit.dup(band, (-15.0, float(y), 0.55), name="SITE_A_升降桩反光带")
        kit.tag(b2, float_ok=True)
    for s in (post, band, ring):
        bpy.data.objects.remove(s, do_unlink=True)
    # 服务车道和游乐场之间的绿篱
    hm = bpy.data.materials["SITE_A_黄杨叶面"]
    for nm, p0, p1 in (("南", (-111.6, -101.1), (-42.0, -101.1)), ("西", (-113.0, -100.6), (-113.0, -8.0))):
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        cx, cy = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        ang = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        h = kit.box((L, 0.8, 1.2), (cx, cy, -0.05), ang, None, "SITE_A_隔离绿篱_" + nm, coll, anchor="bottom")
        kit.bevel(h, 0.12, 3)
        mat.apply(h, hm)
        kit.uv_world_box(h)
        kit.tag(h, role="hedge", label_zh="隔离绿篱", collide=True)




# =========================================================================== 检查图外景（不存 .blend、不导出）
def build_context():
    c = kit.collection("_SITE_A_检查图外景")
    kit.use(c)
    g = kit.box((600, 600, 0.1), (0, 0, -0.16), None, "草坪", "外景_草地", c, anchor="bottom")
    kit.uv_world_box(g)
    kit.box((400, 9, 0.1), (0, -125, -0.12), None, "沥青", "外景_园外道路", c, anchor="bottom")
    kit.box((400, 2.5, 0.12), (0, -119.2, -0.1), None, "石板铺地", "外景_园外人行道", c, anchor="bottom")
    # 城堡体块（只为看比例，SHELL 说明后换真模型）
    kit.box((48.6, 25.6, 9.15), (0, 12.5, 0), None, "石灰岩_米白", "外景_城堡体块", c, anchor="bottom")
    kit.box((8.6, 6.2, 18.0), (0, 1.9, 0), None, "石灰岩_米白", "外景_门楼塔", c, anchor="bottom")
    for x, y in ((-24, 0), (24, 0), (-24, 25), (24, 25)):
        kit.cylinder(3.8, 12.9, (x, y, 0), None, "石灰岩_米白", "外景_角塔", c, segments=16)
        kit.cylinder(4.1, 9.1, (x, y, 12.9), None, "板岩瓦_蓝灰", "外景_尖顶", c, segments=16, r_top=0.05)
    bm = bmesh.new()
    for x0, x1 in ((-24, 24),):
        v = [bm.verts.new(p) for p in ((x0, -0.3, 9.15), (x1, -0.3, 9.15), (x1, 25.3, 9.15), (x0, 25.3, 9.15),
                                      (x0, 12.5, 12.72), (x1, 12.5, 12.72))]
        bm.faces.new((v[0], v[1], v[5], v[4]))
        bm.faces.new((v[2], v[3], v[4], v[5]))
        bm.faces.new((v[1], v[2], v[5]))
        bm.faces.new((v[3], v[0], v[4]))
    me = bpy.data.meshes.new("外景_屋面")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("外景_屋面", me)
    c.objects.link(o)
    mat.apply(o, "板岩瓦_蓝灰")
    kit.uv_world_box(o)
    # 喷泉体块（只为看比例，FTN 说明后换真模型）
    kit.lathe([(0, 0), (9.0, 0), (9.0, 0.45), (8.7, 0.45), (8.7, 0.1), (0, 0.1)], 64, (0, -46, 0), None, "石灰岩_光面",
              "外景_喷泉池", c)
    kit.cylinder(8.7, 0.38, (0, -46, 0.0), None, "水_鱼池", "外景_喷泉水", c, segments=64)
    kit.lathe([(0, 0), (4.2, 0), (4.2, 1.6), (3.6, 1.8), (2.0, 2.0), (2.3, 3.4), (1.6, 3.6), (0.9, 3.8), (1.1, 5.0),
               (0.6, 5.2), (0.3, 6.4), (0.15, 7.0), (0, 7.0)], 48, (0, -46, 0), None, "石灰岩_光面", "外景_喷泉塔", c)
    return c


# =========================================================================== 主流程
def lighten_for_mobile(coll):
    """手机：不带法线、粗糙度图，颜色图减半。"""
    seen = set()
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m is None or m.name in seen or not m.use_nodes:
                continue
            seen.add(m.name)
            nt = m.node_tree
            b = _bsdf(m)
            for sock, val in (("Normal", None), ("Roughness", 0.8)):
                for lk in list(b.inputs[sock].links):
                    nt.links.remove(lk)
                if val is not None:
                    b.inputs[sock].default_value = val
    cols = set()
    for m in bpy.data.materials:
        if m.name in seen:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and n.outputs["Color"].links:
                    cols.add(n.image)
    for im in cols:
        w, h = im.size
        if w > 256 and h > 256:
            im.scale(w // 2, h // 2)


def main():
    global FM
    args = kit.parse_args([("code", CODE)])
    kit.reset_scene()
    os.makedirs(TEX, exist_ok=True)
    os.makedirs(QA, exist_ok=True)
    coll = kit.use(kit.collection(CODE))
    coll_web = kit.collection(CODE + "_网页", CODE)
    coll_hi = kit.collection(CODE + "_高精")

    # ---- 贴图和材质（花和砖的图由 SITE_A_贴图.py 先拍好）
    sprite = leaf_sprite()
    for o in list(bpy.data.objects):
        if o.name.startswith("boxwood_ball"):
            bpy.data.objects.remove(o, do_unlink=True)
    fol_path, fol_rgb = gen_foliage(os.path.join(TEX, "SITE_A_黄杨叶面.png"), sprite)
    beds = bed_data()
    left = [b for b in beds if b["left"]]
    left.sort(key=lambda b: b["id"])
    for q, bd in enumerate(left):
        CURVES[bd["id"]] = bed_raster_motifs(bd["poly"], bd["feat"], bd["inner_paths"], seed=31 + q)
    gen_fence(os.path.join(TEX, "SITE_A_围墙铁艺.png"))
    gen_window(os.path.join(TEX, "SITE_A_透景窗铁艺.png"))
    mats = dict(
        hedge=tex_mat("SITE_A_黄杨叶面", fol_path, tile_m=0.6, rough=0.85, spec=0.25),
        fence=tex_mat("SITE_A_围墙铁艺", os.path.join(TEX, "SITE_A_围墙铁艺.png"), cutoff=0.5, rough=0.45, metallic=0.6),
        window=tex_mat("SITE_A_透景窗铁艺", os.path.join(TEX, "SITE_A_透景窗铁艺.png"), cutoff=0.5, rough=0.45, metallic=0.6),
    )
    mats["fol_path"] = fol_path
    mats["hedge_edge"] = _vcol_mat("SITE_A_黄杨篱面", fol_path, 0.36)
    light = bpy.data.images.load(fol_path, check_existing=True)
    px = np.empty(light.size[0] * light.size[1] * 4, np.float32)
    light.pixels.foreach_get(px)
    px = px.reshape(light.size[1], light.size[0], 4)
    px[..., :3] = np.clip(px[..., :3] * np.array([1.9, 1.85, 1.5], np.float32), 0, 1)
    mats["ball"] = tex_mat("SITE_A_球树叶面", save_png(px, os.path.join(TEX, "SITE_A_球树叶面.png")), tile_m=0.4,
                           rough=0.8, spec=0.2)
    TREES[:] = []
    GATE.IRON = iron_mat()
    YUAN.H = globals()
    YUAN.FMATS = F.materials()
    FM = YUAN.flower_mats()
    for k, m in FM.items():
        brighten(m, 1.32 if k == "卡" else 1.14)
    vine_m = [tex_mat("SITE_A_爬藤_%d" % i, os.path.join(TEX, "SITE_A_爬藤_%d.png" % i), cutoff=0.45, rough=0.75,
                      spec=0.15) for i in range(2)]

    # ---- 建模
    kit.use(coll)
    build_ground(coll)
    build_paving(coll)
    build_wall_and_gate(coll, mats)
    replace_gate(coll, coll_web, coll_hi)
    lod_data = build_beds(coll, coll_web, coll_hi, mats)
    build_props(coll, coll_web, coll_hi)
    build_arches_and_urns(coll, coll_web, coll_hi)
    YUAN.arch_vines(coll_web, YUAN.arch_spots(bed_data()), "web")
    YUAN.band_clumps(coll_web, "web")
    YUAN.strips(coll_web, coll_hi, FM, lod_data)
    YUAN.web_strips(coll_web, FM, lod_data, "web")
    YUAN.border_soil_and_edge(coll, mats["hedge"], HEDGE_PROF)
    YUAN.topiary(coll_web, coll_hi, coll, mats["ball"])
    topiary_cards(coll_web, "web")
    YUAN.vine_cards(coll_web, vine_m, "web")
    for face, y in ((-1, -111.21), (1, -110.79)):
        for i, x in enumerate(YUAN.vine_spots()):
            if face > 0 and i % 2:
                continue
            col = "white" if i % 3 == 2 else "pink"
            YUAN.put("@v:" + col, i % 2, x, y, 0.0, 0.0 if face < 0 else math.pi, 1.1)
    n_inst, n_tri = YUAN.flush_scatter(coll_hi)
    hedge_fuzz([o for o in coll.objects if o.name.startswith(("SITE_A_黄杨边篱", "SITE_A_花带边篱",
                                                              "SITE_A_林荫花带边篱"))], coll_hi)
    lawn = fresh_grass()
    for o in coll.all_objects:
        if o.type == "MESH" and o.data.materials and o.data.materials[0] and o.data.materials[0].name == "草坪":
            o.data.materials[0] = lawn
    log("高精撒花 %d 棵（实例），合计三角 %d" % (n_inst, n_tri))
    kit.use(coll)

    # ---- 包围盒越界的斜放物体：转局部轴贴形
    bpy.context.view_layer.update()
    for item in kit.zone_check(coll, CODE)["outside"]:
        o = bpy.data.objects.get(item["name"])
        if o is None or o.get("x_zone_conflict"):
            continue
        log("  贴形包围盒 %s：%s" % (o.name, "好了" if orient_bbox_into_zone(o) else "没转成"))
    bpy.context.view_layer.update()

    complete_maps([coll, coll_hi])
    # ---- 标签、统计、检查
    kit.tag_all(coll, module=CODE, level="SITE")
    kit.tag_all(coll_hi, module=CODE, level="SITE")
    st = kit.stats(coll)
    st_hi = kit.stats(coll_hi)
    zc = kit.zone_check(coll, CODE)
    zc_hi = kit.zone_check(coll_hi, CODE)
    fl = kit.floating_check(coll)
    fl_hi = kit.floating_check(coll_hi)
    n_obj = len([o for o in bpy.data.objects])
    log("网页三角 %d，高精集合三角 %d；越界 %d/%d；悬空 %d/%d；全场物体 %d" % (
        st["tris_total"], st_hi["tris_total"], len(zc["outside"]), len(zc_hi["outside"]), len(fl), len(fl_hi), n_obj))
    for o in zc["outside"][:20]:
        log("  越界：%s" % o)
    for o in zc_hi["outside"][:10]:
        log("  越界(高精)：%s" % o)
    for o in fl[:20]:
        log("  悬空：%s" % o)
    for o in fl_hi[:10]:
        log("  悬空(高精)：%s" % o)

    # ---- 存 .blend（网页集合不参与渲染）
    coll_web.hide_render = True
    out_dir = DRAFT if args.quick or args.no_export else OUT
    os.makedirs(out_dir, exist_ok=True)
    kit.save_blend(os.path.join(out_dir, CODE + ".blend"))

    info = info_m = st_m = None
    at = bpy.data.images.get("亮_SITE_A_花丛图集.png")
    if at is not None and at.size[0] > 1024:
        at.scale(1024, 1024)
    if not args.no_export:
        # 贴图预算：一块最多 6 套 2K。铁件金属和花下泥土这四套很小或看不见，两档网页模型里缩到 1K
        for im in bpy.data.images:
            if im.name.startswith(("Metal009", "Metal046A", "Metal058B", "dirt_")) and max(im.size) > 1024:
                im.scale(1024, 1024)
        info = kit.export_glb(os.path.join(out_dir, CODE + ".glb"), coll, root=CODE)
        st_m = build_mobile(coll, coll_web, mats, lod_data, vine_m)
        complete_maps([coll])
        lighten_for_mobile(coll)
        info_m = kit.export_glb(os.path.join(out_dir, CODE + "-手机.glb"), coll, root=CODE)

    texs = {}
    for f in sorted(os.listdir(TEX)):
        if f.endswith(".png"):
            texs[f] = round(os.path.getsize(os.path.join(TEX, f)) / 1e6, 3)
    import resource
    res = dict(code=CODE, time=time.strftime("%Y-%m-%d %H:%M:%S"),
               tris_web_desktop=st["tris_total"], tris_web_desktop_unique=st["tris_unique"],
               tris_mobile=(st_m or {}).get("tris_total"), tris_hi_extra=st_hi["tris_total"],
               budget=dict(desktop=WEB_TRI_BUDGET, mobile=MOB_TRI_BUDGET),
               materials=st["materials"], n_materials=st["n_materials"], n_images=st["n_images"],
               lights=st["lights"], placeholders=st["placeholders"] + st_hi["placeholders"],
               zone_check=zc, zone_check_hi=zc_hi, floating=fl, floating_hi=fl_hi,
               own_textures_mb=texs, glb=info, glb_mobile=info_m, objects=n_obj,
               scatter_instances=n_inst, scatter_tris=n_tri,
               blend=os.path.join(out_dir, CODE + ".blend"), warnings=list(kit.WARNINGS), gate_gaps_m=GAPS,
               known_zone_conflicts=[o["name"] for o in zc["outside"]],
               peak_rss_gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2))
    with open(os.path.join(out_dir, CODE + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    log("本进程峰值内存 %.2f GB" % res["peak_rss_gb"])
    log("完成：网页 %d 三角，手机 %s，越界 %d，悬空 %d，替身 %d" % (
        st["tris_total"], (st_m or {}).get("tris_total"), len(zc["outside"]), len(fl), len(res["placeholders"])))


def _vcol_mat(name, img_path, tile_m):
    """贴图 × 顶点色：绿篱顶面有深有浅。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = tex_mat(name, img_path, tile_m=tile_m, rough=0.85, spec=0.2)
    nt = m.node_tree
    b = _bsdf(m)
    src = b.inputs["Base Color"].links[0].from_socket
    at = nt.nodes.new("ShaderNodeVertexColor")
    at.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(src, mix.inputs[6])
    nt.links.new(at.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


def edge_hedge(coll, run, name, prof, step, m, tips=(.05, .13, .24)):
    """花坛边的矮篱：圆头、两端收圆、表面起伏、顶面深浅不一。"""
    pts = densify(run, step)
    closed = math.dist(run[0], run[-1]) < .05
    ends = []
    if not closed:
        for k in (0, -1):
            e = Vector(run[k])
            t = (Vector(run[1 if k == 0 else -2]) - e).normalized()
            ends.append((e, t))
            L = (Vector(run[1 if k == 0 else -2]) - e).length
            add = [tuple(e + t * d) for d in tips if d < L * .6]
            pts = [tuple(e)] + add + pts[1:] if k == 0 else pts[:-1] + add[::-1] + [tuple(e)]
    ded = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, ded[-1]) > .02:
            ded.append(p)
    o = kit.sweep([(x, y, 0.05) for x, y in ded], prof, closed=False, profile_closed=False, mat=None, name=name,
                  coll=coll, smooth_deg=65)
    mat.apply(o, m)
    bpy.context.view_layer.update()
    me = o.data
    Mw = o.matrix_world
    Mi = Mw.inverted()
    rng = random.Random(len(name) * 131 + len(ded))
    cols = []
    for v in me.vertices:
        w = Mw @ v.co
        for e, t in ends:
            d = Vector((w.x, w.y)) - e
            s = d.dot(t)
            if s < .22 and d.length < .45:
                f = math.sqrt(max(min((s + .02) / .2, 1.0), .14))
                q = e + t * s + (d - t * s) * f
                w.x, w.y = q.x, q.y
                w.z = .05 + (w.z - .05) * f
        hi = max(0.0, min(1.0, (w.z - .05) / .3))
        if hi > .2:
            w.x += rng.gauss(0, .012)
            w.y += rng.gauss(0, .012)
            w.z += rng.gauss(0, .018)
        v.co = Mi @ w
        k = max(.45, min(1.0, (.62 + .3 * hi) * rng.gauss(1.0, .17)))
        cols += [k, k, k * .92, 1.0]
    me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", cols)
    me.update()
    return o


def leaf_cards(name, coll, items, m, top_half, **tags):
    """带透明边的叶片薄片。items=[(中心, 法向, 宽, 高, 打光法向)]，top_half=True 用黄杨小枝格。"""
    rng = random.Random(len(items) + len(name))
    V, Fc, UV, NR = [], [], [], []
    for c, n, w, h, ln in items:
        n = Vector(n).normalized()
        u = n.orthogonal().normalized()
        u.rotate(Matrix.Rotation(rng.uniform(-.5, .5) if top_half else rng.uniform(0, 6.28), 3, n))
        if top_half:                       # 小枝：下沿朝下
            u = n.cross(Vector((0, 0, 1)))
            u = Vector((1, 0, 0)) if u.length < 1e-4 else u.normalized()
        v = n.cross(u).normalized()
        if top_half and v.z < 0:
            v, u = -v, -u
        c = Vector(c)
        base = len(V)
        V += [c - u * w / 2 - v * h / 2, c + u * w / 2 - v * h / 2, c + u * w / 2 + v * h / 2, c - u * w / 2 + v * h / 2]
        u0, v0 = rng.choice((0.0, .5)), .5 if top_half else 0.0
        UV.append(((u0, v0), (u0 + .5, v0), (u0 + .5, v0 + .5), (u0, v0 + .5)))
        Fc.append((base, base + 1, base + 2, base + 3))
        NR += [Vector(ln).normalized()] * 4
    if not V:
        return None
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], Fc)
    uvl = me.uv_layers.new(name="UVMap")
    for p, uv in zip(me.polygons, UV):
        for li, t in zip(p.loop_indices, uv):
            uvl.data[li].uv = t
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(m)
    me.normals_split_custom_set_from_vertices(NR)
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


def leaf_mat():
    return tex_mat("SITE_A_叶片图集", os.path.join(TEX, "SITE_A_叶片图集.png"), cutoff=0.45, rough=0.7, spec=0.2)


def sprigs(coll, runs, name, spacing):
    """矮篱顶上、侧面伸出来的小枝叶。"""
    rng = random.Random(len(name) + len(runs))
    items = []
    for run in runs:
        for x, y in densify(run, spacing):
            off = rng.uniform(-.15, .15)
            a = rng.uniform(0, 6.28)
            px, py = x + off * math.cos(a), y + off * math.sin(a)
            z = .33 - (off / .15) ** 2 * .07 + rng.uniform(-.015, .02)
            n = (math.cos(a + 1.6), math.sin(a + 1.6), rng.uniform(-.15, .15))
            s = rng.uniform(.13, .19)
            items.append(((px, py, z), n, s, s * .9, (math.cos(a) * off * 4, math.sin(a) * off * 4, 1.0)))
    return leaf_cards(name, coll, items, leaf_mat(), True, role="hedge", float_ok=True, label_zh="黄杨嫩枝")


def tree_protos(lod, H, R, bark, seed=5):
    """椴树：低面树干和主枝 + 一团团带透明边的叶片薄片，轮廓透光。返回 (树干网格, 树冠网格)。"""
    rng = random.Random(seed)
    mob = lod == "mob"
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")

    def limb(path, radii, sides):
        rings = []
        for i, (p, r) in enumerate(zip(path, radii)):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            a = d.orthogonal().normalized() if abs(d.z) < .9 else Vector((1, 0, 0))
            a = (a - d * a.dot(d)).normalized()
            b = d.cross(a)
            rings.append([bm.verts.new(p + (a * math.cos(6.2832 * k / sides) + b * math.sin(6.2832 * k / sides)) * r)
                          for k in range(sides)])
        L = 0.0
        for i in range(len(rings) - 1):
            L1 = L + (path[i + 1] - path[i]).length
            for k in range(sides):
                f = bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
                f.smooth = True
                for lp, uv in zip(f.loops, ((k / sides * 1.5, L), ((k + 1) / sides * 1.5, L),
                                            ((k + 1) / sides * 1.5, L1), (k / sides * 1.5, L1))):
                    lp[uvl].uv = uv
            L = L1
    V = Vector
    limb([V((0, 0, -.05)), V((0, 0, .12)), V((0, 0, .26 * H)), V((0, 0, .44 * H))],
         [.21, .15, .125, .1], 5 if mob else 8)
    nl = 3 if mob else 7
    for i in range(nl):
        a = i * 6.2832 / nl + rng.uniform(-.3, .3)
        z0 = rng.uniform(.33, .43) * H
        end = V((math.cos(a) * R * rng.uniform(.5, .72), math.sin(a) * R * rng.uniform(.5, .72), rng.uniform(.6, .84) * H))
        mid = V((end.x * .42, end.y * .42, z0 + (end.z - z0) * .62))
        limb([V((0, 0, z0)), mid, end], [.075, .045, .016], 3 if mob else 4)
    me = bpy.data.meshes.new("SITE_A_椴树干_" + lod)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bark)
    C = Vector((0, 0, .66 * H))
    Rz = .34 * H
    ncl, per, size = (20, 5, R * .48) if mob else (42, 11, R * .30)
    items = []
    for i in range(ncl):
        z = 1 - 2 * (i + .5) / ncl
        a = i * 2.39996
        q = math.sqrt(1 - z * z)
        rr = rng.uniform(.62, .9) if i % 4 else rng.uniform(.25, .5)
        pc = C + Vector((q * math.cos(a) * R * rr, q * math.sin(a) * R * rr, z * Rz * rr))
        for k in range(per):
            p = pc + Vector((rng.gauss(0, R * .072), rng.gauss(0, R * .072), rng.gauss(0, R * .06)))
            out = p - C
            n = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, .7))) + out.normalized() * .8
            s = size * rng.uniform(.8, 1.2)
            items.append((p, n, s, s, (out.x / R, out.y / R, out.z / Rz + .55)))
    tmp = leaf_cards("SITE_A_椴树冠_" + lod, bpy.context.scene.collection, items, leaf_mat(), False)
    crown = tmp.data
    bpy.data.objects.remove(tmp, do_unlink=True)
    return me, crown


def place_trees(coll, protos, spots):
    trunk, crown = protos
    for x, y, z, rot, sc in spots:
        for j, me in enumerate((trunk, crown)):
            o = bpy.data.objects.new("SITE_A_椴树远景_%d" % j, me)
            kit._coll(coll).objects.link(o)
            o.location = (x, y, z)
            o.rotation_euler = (0, 0, math.radians(rot))
            o.scale = (sc / .5,) * 3
            kit.tag(o, label_zh="林荫道椴树", float_ok=True)


def topiary_cards(coll, lod):
    """修剪球树外面贴一层小枝叶，轮廓毛茸茸、看得见叶子。"""
    for side, x in (("西", -6.3), ("东", 6.3)):
        items = []
        for z, r in ((2.05, .68), (3.3, .42)):
            n = int((90 if lod != "mob" else 30) * r * r / .42) + 8
            s = .30 if lod != "mob" else .48
            for i in range(n):
                zz = 1 - 2 * (i + .5) / n
                a = i * 2.39996
                q = math.sqrt(1 - zz * zz)
                d = Vector((q * math.cos(a), q * math.sin(a), zz))
                p = Vector((x, -108.55, z)) + Vector((d.x * r, d.y * r, d.z * r * .92)) * 1.0
                items.append((p, d, s, s * .9, (d.x, d.y, d.z + .5)))
        leaf_cards("SITE_A_修剪树叶_%s%s" % (side, "_手机" if lod == "mob" else ""), coll, items, leaf_mat(), True,
                   role="plant", float_ok=True)


def normal_png(img, path, size, strength):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    lum = (a.reshape(h, w, 4)[..., :3] * np.array([.3, .6, .1], np.float32)).sum(2)
    f = max(1, w // size)
    lum = lum[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).mean((1, 3))
    gx = (np.roll(lum, -1, 1) - np.roll(lum, 1, 1)) * strength
    gy = (np.roll(lum, -1, 0) - np.roll(lum, 1, 0)) * strength
    n = np.dstack([-gx, -gy, np.ones_like(lum)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return save_png(np.dstack([n * .5 + .5, np.ones_like(lum)]).astype(np.float32), path)


def shared_maps():
    """叶花共用一张细法线、一张粗糙度图。"""
    fol = bpy.data.images.load(os.path.join(TEX, "SITE_A_黄杨叶面.png"), check_existing=True)
    n = normal_png(fol, os.path.join(TEX, "SITE_A_叶面法线.png"), 256, 1.6)
    rng = np.random.default_rng(3)
    a = np.repeat(np.repeat(rng.random((64, 64)), 4, 0), 4, 1) * .5 + rng.random((256, 256)) * .5
    g = (.56 + .28 * a).astype(np.float32)
    r = save_png(np.dstack([g, g, g, np.ones_like(g)]), os.path.join(TEX, "SITE_A_叶糙.png"))
    return n, r


def iron_mat():
    """锻铁漆面：墨绿黑漆，带刷痕颜色、细橘皮法线、粗糙度。"""
    rng = np.random.default_rng(21)

    def nz(k):
        r = rng.random((k, k)).astype(np.float32)
        return np.repeat(np.repeat(r, 256 // k, 0), 256 // k, 1) - .5
    v = nz(8) * .045 + nz(64) * .03 + nz(256) * .02
    rgb = np.clip(np.dstack([.075 + v * .8, .088 + v, .084 + v]), 0, 1)
    col = save_png(np.dstack([rgb, np.ones((256, 256))]).astype(np.float32), os.path.join(TEX, "SITE_A_锻铁漆.png"))
    m = tex_mat("SITE_A_锻铁漆", col, tile_m=0.5, rough=0.38, metallic=0.55, spec=0.4)
    img = bpy.data.images.load(col, check_existing=True)
    add_maps(m, normal_png(img, os.path.join(TEX, "SITE_A_锻铁漆_法线.png"), 256, 2.5), None)
    return m


def add_maps(m, npath, rpath):
    """给材质补法线图和粗糙度图（已经有的不动），跟颜色图用同一套铺法。"""
    nt = m.node_tree
    b = _bsdf(m)
    tx = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "法线" not in n.image.name
               and "糙" not in n.image.name), None)
    if tx is None:
        return
    vec = tx.inputs["Vector"].links[0].from_socket if tx.inputs["Vector"].links else None

    def node(path):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        if vec is not None:
            nt.links.new(vec, t.inputs["Vector"])
        return t
    if npath and not b.inputs["Normal"].links:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.6
        nt.links.new(node(npath).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if rpath and not b.inputs["Roughness"].links:
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(node(rpath).outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])


def complete_maps(colls):
    n, r = shared_maps()
    done = set()
    for c in colls:
        for o in c.all_objects:
            if o.type != "MESH":
                continue
            for m in o.data.materials:
                if m is None or m.name in done or not (m.name.startswith("SITE_A_") or m.name.startswith("bark")):
                    continue
                done.add(m.name)
                add_maps(m, n, r)
    log("补法线/粗糙度图：%d 个材质" % len(done))


def _fuzz_group(proto, density, top_only, seed):
    ng = bpy.data.node_groups.new("GN_篱叶_%s_%d" % (proto.name, int(density)), "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dp = N.new("GeometryNodeDistributePointsOnFaces")
    dp.inputs["Density"].default_value = density
    dp.inputs["Seed"].default_value = seed
    L.new(gi.outputs["Geometry"], dp.inputs["Mesh"])
    if top_only:
        nn = N.new("GeometryNodeInputNormal")
        sp = N.new("ShaderNodeSeparateXYZ")
        gt = N.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.55
        L.new(nn.outputs["Normal"], sp.inputs[0])
        L.new(sp.outputs["Z"], gt.inputs[0])
        L.new(gt.outputs[0], dp.inputs["Selection"])
    iop = N.new("GeometryNodeInstanceOnPoints")
    oi = N.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = proto
    oi.inputs["As Instance"].default_value = True
    L.new(dp.outputs["Points"], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(dp.outputs["Rotation"], iop.inputs["Rotation"])
    rv = N.new("FunctionNodeRandomValue")
    rv.data_type = "FLOAT_VECTOR"
    rv.inputs[0].default_value = (-.6, -.6, 0.0)
    rv.inputs[1].default_value = (.6, .6, 6.283)
    rot = N.new("GeometryNodeRotateInstances")
    L.new(iop.outputs["Instances"], rot.inputs["Instances"])
    L.new(rv.outputs[0], rot.inputs["Rotation"])
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT_VECTOR"
    rs.inputs[0].default_value = (.7, .7, .7)
    rs.inputs[1].default_value = (1.25, 1.25, 1.45)
    sc_ = N.new("GeometryNodeScaleInstances")
    L.new(rot.outputs["Instances"], sc_.inputs["Instances"])
    L.new(rs.outputs[0], sc_.inputs["Scale"])
    L.new(sc_.outputs["Instances"], go.inputs["Geometry"])
    return ng


def hedge_fuzz(objs, coll_hi):
    """高精版矮篱：表面长一层真小叶（深叶铺满，顶上再冒一层嫩芽）。"""
    protos = [(YUAN.proto("tuft:dark", 0), 170.0, False), (YUAN.proto("tuft:dark", 1), 90.0, False),
              (YUAN.proto("tuft:light", 0), 45.0, True)]
    groups = [_fuzz_group(p, d, t, 5 + i) for i, (p, d, t) in enumerate(protos)]
    bpy.context.view_layer.update()
    for h in objs:
        for i, ng in enumerate(groups):
            o = bpy.data.objects.new("SITE_A_篱叶_%s_%d" % (h.name[-6:], i), h.data)
            kit._coll(coll_hi).objects.link(o)
            o.matrix_world = h.matrix_world.copy()
            md = o.modifiers.new("叶", "NODES")
            md.node_group = ng
            kit.tag(o, float_ok=True)


def brighten(m, gain):
    """网页花片的图整体提亮一点（拍的时候带了阴影，进场景会显暗）。"""
    tx = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE")
    img = tx.image
    if img.name.startswith("亮_"):
        return
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    a[..., :3] = 1.0 - (1.0 - np.clip(a[..., :3] * gain, 0, 1)) * 0.97
    path = save_png(a, os.path.join(TEX, "亮_" + os.path.basename(bpy.path.abspath(img.filepath))))
    tx.image = bpy.data.images.load(path, check_existing=True)


def fresh_grass():
    """自动铺的真草取脚下地面的颜色，所以草坪贴图调鲜一点。"""
    base = mat.get("草坪")
    m = base.copy()
    m.name = "SITE_A_草坪"
    tx = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.outputs["Color"].links
              and n.image.colorspace_settings.name != "Non-Color")
    img = tx.image
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    a[..., :3] = np.clip(a[..., :3] * np.array([1.12, 1.38, 0.92], np.float32), 0, 1)
    tx.image = bpy.data.images.load(save_png(a, os.path.join(TEX, "SITE_A_草坪.png")), check_existing=True)
    return m


def build_mobile(coll, coll_web, mats, lod_data, vine_m):
    """手机版：同名、少面。花照样满（花地 + 十字花丛卡），石柱石凳换简形，绿篱少段。"""
    kill_pre = ("SITE_A_路灯", "SITE_A_花钵", "SITE_A_长椅", "SITE_A_柱灯", "SITE_A_路缘", "SITE_A_环路路缘",
                "SITE_A_升降桩底圈", "SITE_A_升降桩反光带", "SITE_A_日晷针", "SITE_A_日晷盘", "SITE_A_柱帽二",
                "SITE_A_砖柱础", "SITE_A_砖柱腰石", "SITE_A_花纹_", "SITE_A_刺绣绿篱网页", "SITE_A_花拱",
                "SITE_A_墙脚花带", "SITE_A_林荫花带_", "SITE_A_花拱藤花", "SITE_A_椴树远景", "SITE_A_篱枝",
                "SITE_A_修剪树叶", "SITE_A_刺绣花边")
    for o in [o for o in coll.all_objects if o.name.startswith(kill_pre)]:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    # 大盒子换 12 三角的简盒（同一网格共用者一起换）
    done = {}
    for o in list(coll.all_objects):
        if o.type != "MESH" or not o.name.startswith(("SITE_A_砖柱", "SITE_A_柱帽", "SITE_A_石凳", "SITE_A_角钵座")):
            continue
        me = o.data
        if me.name not in done:
            co = np.array([v.co[:] for v in me.vertices])
            lo, hi = co.min(0), co.max(0)
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            for v in bm.verts:
                for a in range(3):
                    v.co[a] = lo[a] if v.co[a] < 0 else hi[a]
            nm = bpy.data.meshes.new(me.name + "_手机")
            bm.to_mesh(nm)
            bm.free()
            for m in me.materials:
                nm.materials.append(m)
            tmp = bpy.data.objects.new("_tmp", nm)
            bpy.context.scene.collection.objects.link(tmp)
            kit.uv_world_box(tmp)
            bpy.data.objects.remove(tmp, do_unlink=True)
            done[me.name] = nm
        o.data = done[me.name]
    done = {}
    for o in list(coll.all_objects):
        if o.type == "MESH" and o.name.startswith(("SITE_A_日晷石座", "SITE_A_日晷_")):
            if o.data.name not in done:
                done[o.data.name] = decimated_copy(o.data, 0.25, o.data.name + "_手机")
            o.data = done[o.data.name]
    # 边篱少点
    for bd in bed_data():
        fid = bd["id"]
        for i, run in enumerate(hedge_runs(bd)):
            o = bpy.data.objects.get("SITE_A_黄杨边篱_%s_%d" % (fid, i))
            tmp = edge_hedge(coll, run, "_t", HEDGE_PROF_MOB, 3.0, mats["hedge_edge"], (.2,))
            bpy.context.view_layer.update()
            tmp.data.transform(tmp.matrix_world)
            tmp.data.transform(o.matrix_world.inverted())
            o.data = tmp.data
            bpy.data.objects.remove(tmp, do_unlink=True)
        broderie(coll_web, bd, {"FB02": "FB01", "FB04": "FB03", "FB06": "FB05", "FB08": "FB07"}.get(fid, fid),
                 "_手机", zs=(.19, .25))
        sprigs(coll_web, hedge_runs(bd), "SITE_A_篱枝_%s_手机" % fid, 0.95)
    place_trees(coll_web, tree_protos("mob", *TREE_DIM), TREES)
    topiary_cards(coll_web, "mob")
    # 大门、侧门、石柱换手机版
    for o in [o for o in coll.all_objects if o.name.startswith(("GATE_LEAF", "SITE_A_门楣", "SITE_A_人行小门",
                                                            "SITE_A_侧边花窗", "SITE_A_侧门花楣", "SITE_A_大门石柱",
                                                            "SITE_A_侧门石柱", "SITE_A_地插座"))]:
        if o.name not in bpy.data.objects:
            continue
        for ch in list(o.children_recursive):
            bpy.data.objects.remove(ch, do_unlink=True)
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    GATE.build(coll_web, "mob")
    GATE.side_gates(coll_web, "mob")
    for x, hh, ww, us in ((-4.37, 4.45, 0.66, 1.0), (4.37, 4.45, 0.66, 1.0), (-6.15, 3.05, 0.56, 0.72),
                          (6.15, 3.05, 0.56, 0.72)):
        for o in GATE.stone_pier(coll_web, x, "mob", H=hh, w=ww,
                                 name="SITE_A_大门石柱" if hh > 4 else "SITE_A_侧门石柱", urn_s=us):
            kit.tag(o, role="pier", collide=True)
    for fid, d in lod_data["mob"].items():
        if not fid.startswith("_"):
            w = lod_data["web"][fid]                  # 手机档立着的花和电脑档一套
            YUAN.web_bed(fid, dict(d, cards=w["cards"], edge=w["edge"]), coll_web, FM, "mob")
    spots = YUAN.arch_spots(bed_data())
    for fid, k, c, d in spots:
        YUAN.arch(fid, k, c, d, coll_web, "mob", FM, RNG)
    YUAN.arch_vines(coll_web, spots, "mob")
    YUAN.band_clumps(coll_web, "mob")
    YUAN.web_strips(coll_web, FM, lod_data, "web")          # 墙脚、林荫花带也一套
    ter = bpy.data.objects["SITE_A_草地起伏"]
    md = ter.modifiers.new("dec", "DECIMATE")
    md.ratio = 0.22
    kit.apply_modifiers(ter)
    for o in [o for o in coll.all_objects if o.name.startswith("SITE_A_角钵") and
              not o.name.startswith(("SITE_A_角钵座", "SITE_A_角钵花"))]:
        x, y, z = o.location
        bpy.data.objects.remove(o, do_unlink=True)
        kit.tag(GATE.urn(coll, x, y, z, 1.0, "mob", "SITE_A_角钵"), role="prop", label_zh="石花钵")
    for bd in bed_data():
        o = bpy.data.objects["SITE_A_花坛圆心_" + bd["id"]]
        tmp = kit.polygon_floor(ccw(circle(bd["feat"], 1.85, 16)), 0.057, 0.03, None, "_t", coll)
        mat.apply(tmp, "砾石路")
        kit.uv_world_box(tmp)
        bpy.context.view_layer.update()
        tmp.data.transform(o.matrix_world.inverted() @ tmp.matrix_world)
        o.data = tmp.data
        bpy.data.objects.remove(tmp, do_unlink=True)
    for o in [o for o in coll.all_objects if o.name.startswith("SITE_A_修剪树冠")]:
        md = o.modifiers.new("dec", "DECIMATE")
        md.ratio = 0.35
        kit.apply_modifiers(o)
    kit.tag_all(coll, module=CODE, level="SITE")
    st_m = kit.stats(coll)
    log("手机版三角 %d" % st_m["tris_total"])
    grp = {}
    for o in coll.all_objects:
        if o.type == "MESH":
            k = o.name.split(".")[0].rstrip("0123456789_")
            grp[k] = grp.get(k, 0) + sum(len(p.vertices) - 2 for p in o.data.polygons)
    for k, v in sorted(grp.items(), key=lambda x: -x[1])[:14]:
        log("   手机面数 %-28s %d" % (k, v))
    return st_m


main()



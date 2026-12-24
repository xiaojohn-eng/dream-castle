# -*- coding: utf-8 -*-
"""PLAY_carousel.py —— 双层旋转木马（第二主角）：雕花木马、彩画檐板、镜面中柱、扭纹立柱、灯泡。
会转的节点各自带 anim=spin（中心、轴、转速；马另带上下起伏）。"""
import math
import random

import bpy
from mathutils import Matrix, Vector

import kit
import PLAY_mb as P
from PLAY_mb import MB, TAU, V

RPM = 2.6
R_DECK = 3.0
R_EAVE = 3.22
DECK_Z = 0.29

COATS = {"白": ("#F6F1E6", "#E2B44A"), "棕": ("#9A5226", "#F3E2B8"), "黑": ("#2B2628", "#D9DCE2"),
         "奶": ("#E8C690", "#FFF6E2")}
SADDLES = [("#C3213A", "#1F4E8C"), ("#1F6E8C", "#C3213A"), ("#6B2D8F", "#D9467A"), ("#1E7A4C", "#C3213A")]


def mats():
    gold = P.paint("#D9A93C", 0.28, metallic=0.85, key="金漆")
    return dict(gold=gold, gold2=P.paint("#F1CE72", 0.35, metallic=0.6, key="浅金"),
                white=P.paint("#F4EEE0", 0.35, coat=0.3, key="象牙白"),
                red=P.paint("#B81F35", 0.35, coat=0.3, key="朱红"),
                teal=P.paint("#1F6E8C", 0.35, coat=0.3, key="孔雀蓝"),
                eye=P.paint("#120C0A", 0.1, key="眼黑"), hoof=P.paint("#3A2A20", 0.4, key="蹄褐"),
                pink=P.paint("#E9658F", 0.45, key="粉彩带"), blue=P.paint("#3C8AD6", 0.45, key="蓝彩带"),
                mirror=P.paint("#DCE4EA", 0.04, metallic=1.0, key="镜面"),
                bulb=P.glow("#FFD98A", 5.0, "暖白"))


# ------------------------------------------------------------------ 雕花木马
def ell_ring(c, t, w, h, k, squash_top=0.0):
    """垂直于 t 的椭圆圈：w=左右半宽，h=上下半高。"""
    t = Vector(t).normalized()
    side = Vector((0, 1, 0))
    up = t.cross(side)
    if up.z < 0:
        up = -up
    up.normalize()
    c = Vector(c)
    return [c + side * (w * math.cos(TAU * j / k)) + up * (h * math.sin(TAU * j / k)) for j in range(k)]


def spline(pts, sub):
    """Catmull-Rom 插值（给 (x,y,z,w,h) 这样的元组列）。"""
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
        for q in range(sub):
            t = q / sub
            out.append(tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(pts[-1])
    return out


def horse_loft(mb, ctrl, m, k, sub):
    s = spline(ctrl, sub)
    rings = []
    for i, p in enumerate(s):
        a = Vector(s[max(i - 1, 0)][:3])
        b = Vector(s[min(i + 1, len(s) - 1)][:3])
        rings.append(ell_ring(p[:3], b - a, max(0.008, p[3]), max(0.008, p[4]), k))
    mb.loft(rings, m, smooth=True, cap0=True, cap1=True)


def ribbon(mb, path, widths, m, side=(0, 1, 0)):
    s = Vector(side)
    P_ = [Vector(p) for p in path]
    for i in range(len(P_) - 1):
        a, b = P_[i], P_[i + 1]
        wa, wb = widths[i], widths[i + 1]
        mb.poly([a - s * wa, a + s * wa, b + s * wb, b - s * wb], m, smooth=True)


def make_horse(name, coat, sad, variant, lo=False):
    """局部：+X 朝前，z=0 在鞍座高度附近（立杆穿过原点）。variant 0 前腿收起 / 1 一腿前伸。"""
    M = mats()
    body = P.paint(COATS[coat][0], 0.24, coat=0.6, key="木马" + coat)
    mane = P.paint(COATS[coat][1], 0.32, metallic=0.35, key="鬃" + coat)
    s1 = P.paint(SADDLES[sad][0], 0.38, coat=0.2, key="鞍%d" % sad)
    mb = MB()
    k = 6 if lo else 8
    sub_ = 1 if lo else 2
    # 躯干（臀 → 胸）
    horse_loft(mb, [(-0.52, 0, 0.02, 0.03, 0.05), (-0.46, 0, 0.03, 0.12, 0.15), (-0.32, 0, 0.03, 0.172, 0.195),
                    (-0.13, 0, -0.01, 0.15, 0.165), (0.08, 0, -0.02, 0.148, 0.17), (0.24, 0, 0.01, 0.168, 0.205),
                    (0.37, 0, 0.02, 0.135, 0.18), (0.44, 0, 0.01, 0.05, 0.08)], body, k, sub_)
    # 颈：弓起
    horse_loft(mb, [(0.27, 0, 0.04, 0.105, 0.17), (0.39, 0, 0.19, 0.082, 0.14), (0.47, 0, 0.35, 0.064, 0.112),
                    (0.52, 0, 0.47, 0.055, 0.095), (0.56, 0, 0.52, 0.05, 0.07)], body, k, sub_)
    # 头：额 → 颊 → 鼻 → 口
    horse_loft(mb, [(0.49, 0, 0.555, 0.04, 0.05), (0.55, 0, 0.545, 0.075, 0.098), (0.625, 0, 0.485, 0.066, 0.09),
                    (0.70, 0, 0.415, 0.046, 0.062), (0.765, 0, 0.36, 0.043, 0.055), (0.80, 0, 0.325, 0.03, 0.036)],
               body, k, sub_)
    for sy in (-1, 1):
        mb.tube([(0.535, sy * 0.042, 0.61), (0.525, sy * 0.055, 0.68), (0.53, sy * 0.06, 0.73)], [0.028, 0.022, 0.003],
                body, 5 if lo else 7)
        if not lo:
            mb.ball((0.612, sy * 0.066, 0.53), (0.02, 0.012, 0.022), M["eye"], 6, 4)
            mb.ball((0.622, sy * 0.076, 0.54), 0.006, M["white"], 4, 2)
            mb.ball((0.795, sy * 0.026, 0.335), (0.012, 0.01, 0.014), M["eye"], 6, 4)
    # 四条腿：上臂 → 膝 → 管骨 → 蹄
    if variant == 0:
        legs = [((0.28, 1), [(0.28, -0.08), (0.45, -0.24), (0.37, -0.42)]),
                ((0.28, -1), [(0.28, -0.08), (0.52, -0.17), (0.55, -0.36)]),
                ((-0.33, 1), [(-0.33, -0.05), (-0.45, -0.29), (-0.60, -0.45)]),
                ((-0.33, -1), [(-0.33, -0.05), (-0.34, -0.31), (-0.48, -0.49)])]
    else:
        legs = [((0.28, 1), [(0.28, -0.08), (0.50, -0.21), (0.66, -0.34)]),
                ((0.28, -1), [(0.28, -0.08), (0.43, -0.28), (0.34, -0.43)]),
                ((-0.33, 1), [(-0.33, -0.05), (-0.50, -0.27), (-0.70, -0.38)]),
                ((-0.33, -1), [(-0.33, -0.05), (-0.37, -0.31), (-0.46, -0.50)])]
    for (x, sy), pts in legs:
        y = sy * 0.095
        a, b, c = [Vector((px, y, pz)) for px, pz in pts]
        d = (c - b).normalized()
        front = x > 0
        mb.tube([a + Vector((0, -sy * 0.02, 0.03)), a.lerp(b, 0.45), b - (b - a) * 0.08, b, b.lerp(c, 0.15), b.lerp(c, 0.7), c,
                 c + d * 0.035],
                [0.075 if front else 0.09, 0.052 if front else 0.062, 0.03, 0.038, 0.028, 0.022, 0.03, 0.026],
                body, 6 if lo else 7)
        mb.tube([c + d * 0.02, c + d * 0.085], [0.032, 0.045], M["gold"], 5 if lo else 6)
    # 鬃毛：一缕缕弯带（雕刻感）
    crest = [(0.56, 0.61), (0.51, 0.59), (0.47, 0.51), (0.43, 0.44), (0.38, 0.36), (0.32, 0.28), (0.25, 0.22)]
    nm = 5 if lo else 15
    for i in range(nm):
        t = i / (nm - 1) * (len(crest) - 1)
        j = min(int(t), len(crest) - 2)
        f = t - j
        x = crest[j][0] * (1 - f) + crest[j + 1][0] * f
        z = crest[j][1] * (1 - f) + crest[j + 1][1] * f
        sy = 1 if i % 2 else -1
        L = 0.17 + 0.05 * ((i * 3) % 4) / 3
        path = [(x + 0.01, sy * 0.008, z), (x - L * 0.22, sy * 0.05, z + 0.024), (x - L * 0.45, sy * 0.072, z - 0.012),
                (x - L * 0.55, sy * 0.08, z - 0.085), (x - L * 0.45, sy * 0.084, z - 0.14)]
        mb.tube(path, [0.022, 0.026, 0.02, 0.012, 0.002], mane, 3 if lo else 4)
    # 额前刘海
    for sy in (-0.022, 0.022):
        mb.tube([(0.54, sy, 0.65), (0.61, sy * 1.4, 0.63), (0.64, sy * 2.0, 0.58)], [0.018, 0.015, 0.002], mane, 4)
    # 尾：飘起
    for i in range(3 if lo else 7):
        a = (i - 3) * 0.022
        drop = 0.05 * (i % 3)
        mb.tube([(-0.49, a * 0.3, 0.07), (-0.64, a, 0.12 - drop * 0.3), (-0.75, a * 2.2, -0.02 - drop),
                 (-0.74, a * 2.6, -0.2 - drop), (-0.79, a * 2.4, -0.30 - drop)],
                [0.035, 0.038, 0.032, 0.022, 0.002], mane, 5)
    # 鞍褥、鞍、金边
    def wrap(xs, extra, a0, a1, m, nseg, uv=None):
        prof = {-0.32: (0.172, 0.195, 0.03), -0.22: (0.163, 0.182, 0.012), -0.13: (0.15, 0.165, -0.01),
                -0.03: (0.147, 0.166, -0.017), 0.08: (0.148, 0.17, -0.02), 0.16: (0.158, 0.188, -0.006),
                0.24: (0.168, 0.205, 0.01)}
        rings = []
        for x in xs:
            w, h, cz = prof[x]
            rings.append([Vector((x, (w + extra) * math.cos(a0 + (a1 - a0) * q / nseg),
                                  cz + (h + extra) * math.sin(a0 + (a1 - a0) * q / nseg))) for q in range(nseg + 1)])
        mb.loft(rings, m, smooth=True, closed=False, uv=uv)
        return rings

    r = wrap([-0.22, -0.13, -0.03, 0.08, 0.16], 0.01, math.radians(-42), math.radians(222), P.rides(), 6 if lo else 10,
             uv="blanket_a" if sad % 2 == 0 else "blanket_b")
    for ring in (r[0], r[-1]):
        mb.tube(ring, 0.011, M["gold"], 4, caps=False)
    if not lo:
        mb.tube([q[0] for q in r], 0.011, M["gold"], 4)
        mb.tube([q[-1] for q in r], 0.011, M["gold"], 4)
    r = wrap([-0.13, -0.03, 0.08], 0.028, math.radians(30), math.radians(150), s1, 6)
    mb.ball((-0.14, 0, 0.175), (0.035, 0.09, 0.04), s1, 7, 3)
    mb.ball((0.09, 0, 0.175), (0.03, 0.07, 0.05), s1, 7, 3)
    if not lo:
        # 胸带、玫瑰花饰、缰绳、笼头、头顶羽饰、脚蹬
        ring = [Vector((0.33 + 0.03 * math.sin(a), 0.156 * math.cos(a), 0.02 + 0.196 * math.sin(a)))
                for a in [math.radians(q) for q in range(-200, 25, 18)]]
        mb.tube(ring, 0.014, s1, 5)
        for a in (-175, -135, -90, -45, -5):
            a = math.radians(a)
            p = (0.33 + 0.03 * math.sin(a) + 0.008, 0.168 * math.cos(a), 0.02 + 0.208 * math.sin(a))
            mb.ball(p, 0.026, M["gold2"], 6, 3)
        for sy in (-1, 1):
            mb.tube([(0.77, sy * 0.05, 0.375), (0.66, sy * 0.075, 0.47), (0.56, sy * 0.082, 0.59), (0.52, sy * 0.06, 0.63)],
                    0.009, s1, 5)
            mb.tube([(0.74, sy * 0.05, 0.37), (0.55, sy * 0.13, 0.30), (0.30, sy * 0.14, 0.17), (0.10, sy * 0.07, 0.19)],
                    0.008, M["gold"], 4)
            mb.ball((0.66, sy * 0.08, 0.47), 0.018, M["gold2"], 5, 3)
            ribbon(mb, [(0.0, sy * 0.158, 0.11), (0.0, sy * 0.165, -0.05), (0.0, sy * 0.168, -0.17)], [0.012] * 3,
                   M["gold"], (1, 0, 0))
            mb.tube([(-0.035, sy * 0.172, -0.2), (0.0, sy * 0.175, -0.165), (0.035, sy * 0.172, -0.2),
                     (-0.035, sy * 0.172, -0.2)], 0.008, M["gold"], 4)
            # 耳后彩带
            ribbon(mb, [(0.51, sy * 0.065, 0.62), (0.40, sy * 0.12, 0.60), (0.31, sy * 0.13, 0.52), (0.21, sy * 0.15, 0.52)],
                   [0.012, 0.022, 0.018, 0.004], M["pink"] if sad % 2 == 0 else M["blue"], (0, 0.3, 1))
        for q, c in enumerate((M["red"], M["gold2"], M["teal"])):
            mb.tube([(0.53, 0, 0.62), (0.52 + (q - 1) * 0.04, (q - 1) * 0.03, 0.72),
                     (0.45 + (q - 1) * 0.04, (q - 1) * 0.07, 0.775)], [0.012, 0.028, 0.002], c, 5)
    return mb.build(name)


# ------------------------------------------------------------------ 整座木马
def twisted_pole(mb, x, y, z0, z1, r, m, m2, turns, lo):
    mb.tube([(x, y, z0), (x, y, z1)], r, m, 6 if lo else 8, caps=False)
    if lo:
        return
    n = int(turns * 4)
    mb.tube([(x + (r + 0.006) * math.cos(TAU * turns * i / n), y + (r + 0.006) * math.sin(TAU * turns * i / n),
              z0 + (z1 - z0) * i / n) for i in range(n + 1)], 0.01, m2, 3, caps=False)


def build(cx, cy, lo):
    M = mats()
    rd = P.rides()
    c = (cx, cy, 0.0)
    ctr = (cx, cy, 0.0)
    seg = 24 if lo else 40

    def pt(r, a, z):
        return Vector((cx + r * math.cos(a), cy + r * math.sin(a), z))

    # ---- 转台（底座台阶 + 木地板 + 金裙边）
    mb = MB()
    mb.lathe([(R_DECK + 0.16, 0.03), (R_DECK + 0.16, 0.19), (R_DECK, 0.19), (R_DECK, DECK_Z)], seg, M["red"], c, False)
    ns = 24
    for i in range(ns):
        a0, a1 = TAU * i / ns, TAU * (i + 1) / ns
        mb.poly([pt(0.8, a0, DECK_Z), pt(R_DECK, a0, DECK_Z), pt(R_DECK, a1, DECK_Z), pt(0.8, a1, DECK_Z)], rd,
                [P.uvr("wood", 0, 0), P.uvr("wood", 1, 0), P.uvr("wood", 1, 0.5), P.uvr("wood", 0, 0.5)])
        # 裙边花边
        mb.poly([pt(R_DECK + 0.005, a0, 0.21), pt(R_DECK + 0.005, a1, 0.21), pt(R_DECK + 0.005, a1, DECK_Z - 0.01),
                 pt(R_DECK + 0.005, a0, DECK_Z - 0.01)], rd,
                P.rect_uv("frieze", (i % 8) / 8, 0, (i % 8 + 1) / 8, 1))
    mb.tube([pt(R_DECK + 0.01, TAU * i / seg, DECK_Z) for i in range(seg + 1)], 0.025, M["gold"], 5, caps=False)
    deck = mb.build("PLAY_木马底盘", label_zh="小旋转木马", clickable=True, collide=True)
    P.spin(deck, ctr, rpm=RPM, label="小旋转木马", group="carousel", note="俯视逆时针，马头朝前")

    # ---- 中柱：八角鼓 + 镜面 + 金框 + 彩画
    mb = MB()
    mb.lathe([(1.0, DECK_Z), (1.0, DECK_Z + 0.22), (0.82, DECK_Z + 0.3)], 8, M["red"], c, False)
    for i in range(8):
        a0, a1 = TAU * i / 8, TAU * (i + 1) / 8
        p0, p1 = pt(0.8, a0, 0), pt(0.8, a1, 0)

        def q(u, z):
            v = p0.lerp(p1, u)
            return Vector((v.x, v.y, z))
        mb.poly([q(0, 0.7), q(1, 0.7), q(1, 2.3), q(0, 2.3)], M["white"])
        o = Vector((math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0)) * 0.006
        mb.poly([q(0.14, 0.84) + o, q(0.86, 0.84) + o, q(0.86, 2.14) + o, q(0.14, 2.14) + o], M["mirror"])
        mb.tube([q(0.14, 0.84) + o, q(0.86, 0.84) + o, q(0.86, 2.14) + o, q(0.5, 2.27) + o, q(0.14, 2.14) + o,
                 q(0.14, 0.84) + o], 0.022, M["gold"], 4, caps=False)
        mb.poly([q(0.03, 2.34) + o, q(0.97, 2.34) + o, q(0.97, 3.02) + o, q(0.03, 3.02) + o], rd,
                P.rect_uv("scene%d" % ((i + 3) % 8)))
        mb.poly([q(0, 2.3), q(1, 2.3), q(1, 3.08), q(0, 3.08)], M["teal"])
        twisted_pole(mb, p0.x, p0.y, 0.7, 3.1, 0.055, M["gold"], M["gold2"], 4, lo)
        mb.ball((p0.x, p0.y, 0.72), 0.085, M["gold"], 8, 5)
        mb.ball((p0.x, p0.y, 3.1), 0.09, M["gold"], 8, 5)
    mb.lathe([(0.88, 3.08), (0.95, 3.16), (0.86, 3.26)], 16, M["gold"], c)
    core = mb.build("PLAY_木马中柱", label_zh="小旋转木马", float_ok=True)
    P.spin(core, ctr, rpm=RPM, label="旋转木马中柱", group="carousel", note="俯视逆时针，马头朝前")

    # ---- 8 根外圈扭纹立柱 + 马杆
    mb = MB()
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        p = pt(2.88, a, 0)
        twisted_pole(mb, p.x, p.y, DECK_Z, 3.2, 0.05, M["white"], M["gold"], 5, lo)
        mb.lathe([(0.11, 0), (0.11, 0.05), (0.07, 0.11), (0.05, 0.16)], 8, M["gold"], (p.x, p.y, DECK_Z))
        mb.lathe([(0.05, 0), (0.08, 0.05), (0.13, 0.13), (0.13, 0.17)], 8, M["gold"], (p.x, p.y, 3.03))
        # 柱间拱形金卷草
        if not lo:
            a2 = TAU * (i + 1.5) / 8
            p2 = pt(2.88, a2, 0)
            path = []
            for q in range(9):
                t = q / 8
                v = p.lerp(p2, t)
                path.append((v.x, v.y, 2.88 + 0.28 * math.sin(math.pi * t)))
            mb.tube(path, 0.022, M["gold"], 4)
            for t in (0.12, 0.88):
                v = p.lerp(p2, t)
                mb.tube([(v.x, v.y, 2.99 + 0.09 * math.cos(u)) if False else
                         (v.x + 0.09 * math.sin(u) * (p2 - p).normalized().x,
                          v.y + 0.09 * math.sin(u) * (p2 - p).normalized().y, 3.06 + 0.09 * math.cos(u))
                         for u in [TAU * z / 10 for z in range(11)]], 0.012, M["gold"], 4, caps=False)
    horses = []
    for i in range(8):
        a = TAU * i / 8
        horses.append((2.32, a, "白棕奶黑"[i % 4], i % 4, i % 2, 0.14, (i % 2) * 180 + i * 10))
    for i in range(4):
        a = TAU * (i + 0.5) / 4 + 0.2
        horses.append((1.42, a, "奶白棕白"[i], (i + 2) % 4, (i + 1) % 2, 0.10, 90 + i * 90))
    for r, a, coat, sad, var, bob, ph in horses:
        t_ = math.radians(-7 if var else 4)          # 杆子在马脖子根，人坐在杆后面扶着
        d_ = (1.12 if r > 2 else 0.95) * (0.26 * math.cos(t_) + 0.2 * math.sin(t_))
        p = pt(r, a, 0) + Vector((-math.sin(a), math.cos(a), 0)) * d_
        twisted_pole(mb, p.x, p.y, DECK_Z, 3.45, 0.022, M["gold"], M["gold2"], 7, lo)
    poles = mb.build("PLAY_木马立杆", float_ok=True)
    P.spin(poles, ctr, rpm=RPM, label="木马立杆", group="carousel", note="俯视逆时针，马头朝前")

    # ---- 马（每匹自己一个节点、自己的网格，带起伏）
    cache = {}
    for n, (r, a, coat, sad, var, bob, ph) in enumerate(horses):
        key = (coat, sad, var)
        nm = "PLAY_木马_%s_%02d" % (coat, n + 1)
        if key in cache:
            o = kit.dup(cache[key], name=nm)
            o.data = cache[key].data.copy()      # 不合并实例：网页要按节点单独起伏
        else:
            o = make_horse(nm, coat, sad, var, lo)
            cache[key] = o
        scale = 1.12 if r > 2 else 0.95
        z = 1.16 + 0.06 * (n % 2)
        o.matrix_world = (Matrix.Translation(pt(r, a, z)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z")
                          @ Matrix.Rotation(math.radians(-7 if var else 4), 4, "Y") @ Matrix.Scale(scale, 4))
        kit.tag(o, float_ok=True, label_zh="木马")
        P.spin(o, ctr, rpm=RPM, bob=bob, period=3.2, phase=ph % 360, group="carousel", note="俯视逆时针，马头朝前")

    # ---- 一层檐：彩画板 + 扇贝垂边 + 灯泡
    mb = MB()
    nb = 16
    z0, z1 = 3.16, 3.66
    for i in range(nb):
        a0, a1 = TAU * i / nb, TAU * (i + 1) / nb
        sub = 2 if lo else 4
        for q in range(sub):
            b0, b1 = a0 + (a1 - a0) * q / sub, a0 + (a1 - a0) * (q + 1) / sub
            mb.poly([pt(R_EAVE, b0, z0), pt(R_EAVE, b1, z0), pt(R_EAVE, b1, z1), pt(R_EAVE, b0, z1)], rd,
                    P.rect_uv("scene%d" % (i % 8), q / sub, 0.02, (q + 1) / sub, 0.98))
        # 扇贝
        ns_ = 2
        for s in range(ns_):
            c0, c1 = a0 + (a1 - a0) * s / ns_, a0 + (a1 - a0) * (s + 1) / ns_
            arc = [pt(R_EAVE + 0.01, c0 + (c1 - c0) * t / 6, z0 - 0.02 - 0.17 * math.sin(math.pi * t / 6)) for t in range(7)]
            mb.poly([pt(R_EAVE + 0.01, c0, z0)] + arc[1:-1] + [pt(R_EAVE + 0.01, c1, z0)], M["red"] if (i + s) % 2 else M["white"])
            if not lo:
                mb.tube(arc, 0.014, M["gold"], 4, caps=False)
                mb.gem(tuple(pt(R_EAVE + 0.03, (c0 + c1) / 2, z0 - 0.21)), 0.028, M["bulb"])
        # 板间金框和徽饰
        p = pt(R_EAVE + 0.02, a0, 0)
        mb.box((p.x, p.y, (z0 + z1) / 2), (0.05, 0.09, z1 - z0 + 0.1), M["gold"], rz=a0)
        mb.ball(tuple(pt(R_EAVE + 0.05, a0, z1 + 0.02)), 0.075, M["gold2"], 8, 5)
        for k in range(1 if lo else 3):
            mb.gem(tuple(pt(R_EAVE + 0.075, a0, z0 + 0.08 + k * 0.17)), 0.03, M["bulb"])
    for zz in (z0, z1):
        mb.tube([pt(R_EAVE + 0.015, TAU * i / seg, zz) for i in range(seg + 1)], 0.035, M["gold"], 5, caps=False)
    if not lo:
        for i in range(96):
            mb.gem(tuple(pt(R_EAVE + 0.065, TAU * (i + 0.5) / 96, z1 + 0.005)), 0.026, M["bulb"])
    boards = mb.build("PLAY_木马檐板", float_ok=True)
    P.spin(boards, ctr, rpm=RPM, label="旋转木马檐板", group="carousel", note="俯视逆时针，马头朝前")

    # ---- 顶：下层条纹坡顶、二层鼓、上层尖顶、内顶
    mb = MB()

    def striped_cone(r0, zz0, r1, zz1, n, name, curve=0.0):
        steps = 4
        for i in range(n):
            a0, a1 = TAU * i / n, TAU * (i + 1) / n
            for s in range(steps):
                t0, t1 = s / steps, (s + 1) / steps

                def rz(t):
                    return r0 + (r1 - r0) * t, zz0 + (zz1 - zz0) * t - curve * math.sin(math.pi * t)
                ra, za = rz(t0)
                rb, zb = rz(t1)
                mb.poly([pt(ra, a0, za), pt(ra, a1, za), pt(rb, a1, zb), pt(rb, a0, zb)], rd,
                        P.rect_uv(name, (i % 4) / 8, t0, (i % 4) / 8 + 0.125, t1), smooth=False)
            if not lo:
                mb.tube([pt(r0 + (r1 - r0) * t / 5, a0, zz0 + (zz1 - zz0) * t / 5 - curve * math.sin(math.pi * t / 5) + 0.012)
                         for t in range(6)], 0.018, M["gold"], 4, caps=False)

    striped_cone(R_EAVE, z1, 1.62, 4.22, 32 if not lo else 16, "stripe_red", 0.08)
    # 内顶（仰看）
    for i in range(16):
        a0, a1 = TAU * i / 16, TAU * (i + 1) / 16
        mb.poly([pt(R_EAVE - 0.02, a1, z1 - 0.06), pt(R_EAVE - 0.02, a0, z1 - 0.06), pt(1.9, a0, 3.36), pt(1.9, a1, 3.36)], rd,
                P.rect_uv("scene%d" % (i % 8), 0.1, 0.1, 0.9, 0.9))
        mb.poly([pt(1.9, a1, 3.36), pt(1.9, a0, 3.36), pt(0.85, a0, 3.22), pt(0.85, a1, 3.22)],
                M["white"] if i % 2 else M["gold2"])
        mb.tube([pt(R_EAVE - 0.03, a0, z1 - 0.08), pt(1.9, a0, 3.33), pt(0.85, a0, 3.2)], 0.022, M["gold"], 4)
        if not lo:
            for rr, zz in ((2.55, 3.43), (1.9, 3.31)):
                mb.gem(tuple(pt(rr, a0, zz)), 0.035, M["bulb"])
    # 二层鼓
    nd = 16
    for i in range(nd):
        a0, a1 = TAU * i / nd, TAU * (i + 1) / nd
        mb.poly([pt(1.6, a0, 4.2), pt(1.6, a1, 4.2), pt(1.6, a1, 4.86), pt(1.6, a0, 4.86)], M["teal"])
        o = Vector((math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0))
        cen = (pt(1.6, a0, 4.53) + pt(1.6, a1, 4.53)) / 2 + o * 0.012
        side = (pt(1.6, a1, 0) - pt(1.6, a0, 0)).normalized()
        ov = [cen + side * (0.19 * math.cos(TAU * q / 12)) + Vector((0, 0, 0.25 * math.sin(TAU * q / 12))) for q in range(12)]
        if i % 2:
            mb.poly(ov, M["mirror"])
        else:
            mb.poly(ov, rd, [P.uvr("scene%d" % (i // 2 % 8), 0.5 + 0.34 * math.cos(TAU * q / 12),
                                   0.5 + 0.45 * math.sin(TAU * q / 12)) for q in range(12)])
        mb.tube(ov + [ov[0]], 0.022, M["gold"], 4, caps=False)
        if lo:
            p = pt(1.63, a0, 0)
            mb.tube([(p.x, p.y, 4.18), (p.x, p.y, 4.9)], 0.033, M["gold"], 6)
            mb.gem(tuple(pt(1.68, a0, 4.94)), 0.04, M["bulb"])
            continue
        big = [cen + o * 0.004 + side * (0.245 * math.cos(TAU * q / 8)) + Vector((0, 0, 0.3 * math.sin(TAU * q / 8)))
               for q in range(9)]
        mb.tube(big, 0.016, M["white"], 3, caps=False)            # 外圈白框
        sill = cen + Vector((0, 0, -0.3)) + o * 0.02
        mb.tube([sill - side * 0.17, sill + side * 0.17], 0.028, M["gold2"], 4)   # 窗台
        if i % 2:
            f = cen + o * 0.016
            mb.tube([f - side * 0.18, f + side * 0.18], 0.009, M["gold2"], 3, caps=False)
            mb.tube([f + Vector((0, 0, -0.24)), f + Vector((0, 0, 0.24))], 0.009, M["gold2"], 3, caps=False)
        p = pt(1.63, a0, 0)
        mb.tube([(p.x, p.y, 4.18), (p.x, p.y, 4.9)], 0.033, M["gold"], 6)
        mb.gem(tuple(pt(1.68, a0, 4.94)), 0.04, M["bulb"])
    mb.tube([pt(1.63, TAU * i / seg, 4.22) for i in range(seg + 1)], 0.045, M["gold"], 5, caps=False)
    mb.tube([pt(1.63, TAU * i / seg, 4.88) for i in range(seg + 1)], 0.045, M["gold"], 5, caps=False)
    # 上层尖顶（洋葱弧）
    striped_cone(1.92, 4.9, 0.16, 5.92, 24 if not lo else 12, "stripe_red", 0.16)
    for i in range(24):
        a0, a1 = TAU * i / 24, TAU * (i + 1) / 24
        arc = [pt(1.93, a0 + (a1 - a0) * t / 4, 4.9 - 0.14 * math.sin(math.pi * t / 4)) for t in range(5)]
        mb.poly([pt(1.93, a0, 4.9)] + arc[1:-1] + [pt(1.93, a1, 4.9)], M["white"] if i % 2 else M["red"])
        if not lo:
            mb.gem(tuple(pt(1.95, (a0 + a1) / 2, 4.73)), 0.03, M["bulb"])
    mb.lathe([(0.2, 5.9), (0.27, 6.02), (0.1, 6.14), (0.05, 6.2), (0.13, 6.3), (0.02, 6.44), (0.012, 6.8)], 12, M["gold"], c)
    mb.poly([(cx, cy, 6.78), (cx + 0.55, cy, 6.66), (cx, cy, 6.54)], M["pink"])
    top = mb.build("PLAY_木马顶棚", float_ok=True)
    P.spin(top, ctr, rpm=RPM, label="旋转木马顶棚", group="carousel", note="俯视逆时针，马头朝前")

    for dz, pw in ((2.7, 70),):
        kit.light("point", (cx, cy + 1.6, dz), pw, 2700, size=0.1, name="PLAY_木马灯", web_role="night_light")
    if not lo:
        for k in range(3):
            a = TAU * k / 3 + 0.5
            kit.light("point", tuple(pt(2.2, a, 3.0)), 25, 2500, size=0.08, name="PLAY_木马灯_%d" % k, web_role="night_light")
    return dict(center=(cx, cy), horses=len(horses))

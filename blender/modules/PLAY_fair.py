# -*- coding: utf-8 -*-
"""PLAY_fair.py —— 入口城堡门楼、售票亭、冰淇淋车、爆米花车、气球、阳伞桌椅、彩旗和灯串。"""
import math
import random

from mathutils import Matrix, Vector

import kit
import PLAY_mb as P
from PLAY_mb import MB, TAU
from PLAY_rides import fence, ring_path, ring_boxes

GATE_X = -50.2
GATE_Y = (-21.5, -14.2)


def pal():
    return dict(cream=P.paint("#F6EBD3", 0.7, key="城堡奶黄"), pink=P.paint("#EFA3B8", 0.55, key="城堡粉"),
                red=P.paint("#B81F35", 0.35, coat=0.3, key="朱红"), blue=P.paint("#2F6FB8", 0.4, coat=0.2, key="城堡蓝"),
                gold=P.paint("#D9A93C", 0.28, metallic=0.85, key="金漆"), white=P.paint("#FBF6EC", 0.3, coat=0.3, key="瓷白"),
                dark=P.paint("#2B3038", 0.6, key="车架黑"), wood=P.paint("#A8723F", 0.7, key="木台"),
                green=P.paint("#1F4A3A", 0.42, metallic=0.55, coat=0.2, key="铁花墨绿"),
                win=P.glow("#FFD9A0", 1.6, "窗光"), bulb=P.glow("#FFD98A", 5.0, "暖白"))


def balloon_bunch(mb, x, y, z, n, rnd, lo, tie_z):
    cols = ["#E8323C", "#FFC21F", "#2A86D8", "#F06AA0", "#3FAE5A", "#9B5BD0"]
    for i in range(n):
        a = rnd.uniform(0, TAU)
        r = rnd.uniform(0.0, 0.42) if i else 0.0
        p = (x + r * math.cos(a), y + r * math.sin(a), z + rnd.uniform(-0.3, 0.35) + (0.45 if i == 0 else 0))
        col = cols[(i + int(x)) % 6]
        m = P.paint(col, 0.12, coat=0.8, key="气球" + col.lstrip("#"))
        mb.ball(p, (0.19, 0.19, 0.235), m, 6 if lo else 8, 4 if lo else 5)
        mb.gem((p[0], p[1], p[2] - 0.25), 0.03, m)
        mb.tube([(p[0], p[1], p[2] - 0.25), (x, y, tie_z)], 0.004, pal()["dark"], 3, caps=False)


def turret(mb, x, y, lo, roof, flag):
    M = pal()
    seg = 10 if lo else 20
    mb.lathe([(0.58, 0), (0.58, 0.22), (0.47, 0.3), (0.45, 2.9), (0.55, 3.02), (0.6, 3.1), (0.6, 3.34), (0.5, 3.34)],
             seg, M["cream"], (x, y, 0.03), False)
    for z in (0.34, 1.55, 2.86):
        mb.lathe([(0.47, z), (0.49, z + 0.04), (0.47, z + 0.09)], seg, M["pink"], (x, y, 0.03))
    for i in range(8):
        a = TAU * i / 8
        mb.box((x + 0.55 * math.cos(a), y + 0.55 * math.sin(a), 3.47), (0.14, 0.24, 0.22), M["cream"], rz=a)
    mb.lathe([(0.68, 3.4), (0.5, 3.62), (0.28, 4.05), (0.11, 4.6), (0.0, 4.95)], seg, roof, (x, y, 0.03))
    mb.lathe([(0.69, 3.38), (0.7, 3.44), (0.66, 3.47)], seg, M["gold"], (x, y, 0.03))
    mb.tube([(x, y, 4.95), (x, y, 5.6)], 0.018, M["gold"], 5)
    mb.gem((x, y, 5.64), 0.07, M["gold"])
    mb.poly([(x, y, 5.56), (x, y + 0.55, 5.43), (x, y, 5.26)], flag)
    # 拱窗（朝东、朝南北）
    for a in (0.0, math.pi / 2, -math.pi / 2):
        o = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-math.sin(a), math.cos(a), 0))
        for z in (0.85, 2.05):
            c = Vector((x, y, z)) + o * 0.462
            arch = [c - s * 0.13, c + s * 0.13] + [c + s * (0.13 * math.cos(math.pi * q / 6)) +
                                                  Vector((0, 0, 0.3 + 0.13 * math.sin(math.pi * q / 6))) for q in range(7)]
            mb.poly(arch, M["win"])
            mb.tube(arch + [arch[0]], 0.02, M["gold"], 4, caps=False)


def gate_arch(lo):
    M = pal()
    rd = P.rides()
    rnd = random.Random(3)
    x = GATE_X
    y0, y1 = GATE_Y
    mb = MB()
    turret(mb, x, y0, lo, M["red"], M["blue"])
    turret(mb, x, y1, lo, M["blue"], M["red"])
    # 拱形横梁和招牌（两面）
    n = 10 if lo else 24

    def arch_z(t, base, rise):
        return base + rise * math.sin(math.pi * t)

    ya, yb = y0 + 0.5, y1 - 0.5
    for q in range(n):
        t0, t1 = q / n, (q + 1) / n
        a, b = ya + (yb - ya) * t0, ya + (yb - ya) * t1
        lo0, lo1 = arch_z(t0, 2.72, 0.62), arch_z(t1, 2.72, 0.62)
        hi0, hi1 = arch_z(t0, 3.42, 0.80), arch_z(t1, 3.42, 0.80)
        # 招牌贴图按 y 均分：东面读作从左到右（从东往西看，左手是南）
        mb.poly([(x + 0.07, a, lo0), (x + 0.07, b, lo1), (x + 0.07, b, hi1), (x + 0.07, a, hi0)], rd,
                [P.uvr("sign_park", t0, 0), P.uvr("sign_park", t1, 0), P.uvr("sign_park", t1, 1), P.uvr("sign_park", t0, 1)])
        mb.poly([(x - 0.07, b, lo1), (x - 0.07, a, lo0), (x - 0.07, a, hi0), (x - 0.07, b, hi1)], rd,
                [P.uvr("sign_park", 1 - t1, 0), P.uvr("sign_park", 1 - t0, 0), P.uvr("sign_park", 1 - t0, 1),
                 P.uvr("sign_park", 1 - t1, 1)])
    for base, rise in ((2.72, 0.62), (3.42, 0.80)):
        path = [(x, ya + (yb - ya) * q / n, arch_z(q / n, base, rise)) for q in range(n + 1)]
        mb.tube(path, 0.085, M["gold"], 5 if lo else 8)
        for q in range(1, 30 if not lo else 10):
            t = q / (30 if not lo else 10)
            mb.gem((x + 0.16, ya + (yb - ya) * t, arch_z(t, base, rise) + (0.02 if base > 3 else -0.02)), 0.04, M["bulb"])
    # 顶上的大星和卷草
    top = (x, (y0 + y1) / 2, 4.55)
    star = [Vector((x + 0.06, top[1] + (0.34 if q % 2 == 0 else 0.15) * math.sin(TAU * q / 10),
                    top[2] + (0.34 if q % 2 == 0 else 0.15) * math.cos(TAU * q / 10))) for q in range(10)]
    mb.poly(star[::-1], M["gold"])
    mb.poly([p - Vector((0.1, 0, 0)) for p in star], M["gold"])
    if not lo:
        for s in (-1, 1):
            mb.tube([(x, top[1] + s * (0.3 + 0.75 * t - 0.0), 4.34 - 0.1 * t + 0.16 * math.sin(3.6 * t)) for t in
                     [q / 10 for q in range(11)]], 0.035, M["gold"], 5)
    g = mb.build("PLAY_入口门楼", float_ok=True, label_zh="梦想游乐园", clickable=True)
    mb = MB()
    for yy, s in ((y0 - 0.45, -1), (y1 + 0.45, 1)):
        balloon_bunch(mb, x + 0.75, yy + s * 0.1, 2.55, 6 if lo else 9, rnd, lo, 0.9)
        mb.tube([(x + 0.75, yy + s * 0.1, 0.03), (x + 0.75, yy + s * 0.1, 0.92)], 0.03, M["gold"], 6)
        mb.box((x + 0.75, yy + s * 0.1, 0.09), (0.26, 0.26, 0.12), M["red"])
    mb.build("PLAY_气球", float_ok=True, label_zh="气球")
    return g


def scallop_roof(mb, c, r, z, h, n, stripe, lo, under=None):
    """条纹尖顶 + 扇贝垂边。"""
    M = pal()
    rd = P.rides()
    cx, cy = c
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1) / n
        p0 = Vector((cx + r * math.cos(a0), cy + r * math.sin(a0), z))
        p1 = Vector((cx + r * math.cos(a1), cy + r * math.sin(a1), z))
        apex = Vector((cx, cy, z + h))
        col = M["red"] if i % 2 == 0 else M["white"]
        mb.poly([p0, p1, apex], col)
        mid = (p0 + p1) / 2
        mb.poly([p0, p0.lerp(mid, 0.5) - Vector((0, 0, 0.14)), mid - Vector((0, 0, 0.18)),
                 p1.lerp(mid, 0.5) - Vector((0, 0, 0.14)), p1], col)
        if not lo:
            mb.tube([p0, apex], 0.012, M["gold"], 4, caps=False)
    mb.gem((cx, cy, z + h + 0.08), 0.1, M["gold"])


def sign_quad(mb, c, yaw, w, h, name):
    """朝 yaw 方向的招牌。"""
    M = pal()
    rd = P.rides()
    o = Vector((math.cos(yaw), math.sin(yaw), 0))
    s = Vector((-math.sin(yaw), math.cos(yaw), 0))
    c = Vector(c)
    u = Vector((0, 0, h / 2))
    f = c + o * 0.025
    mb.poly([f - s * (w / 2) - u, f + s * (w / 2) - u, f + s * (w / 2) + u, f - s * (w / 2) + u], rd, P.rect_uv(name))
    b = c - o * 0.01
    mb.poly([b + s * (w / 2) - u, b - s * (w / 2) - u, b - s * (w / 2) + u, b + s * (w / 2) + u], M["gold"])


def ticket_booth(x, y, yaw, lo):
    M = pal()
    mb = MB()
    ring = lambda r, z: [Vector((x + r * math.cos(yaw + TAU * (q + 0.5) / 6), y + r * math.sin(yaw + TAU * (q + 0.5) / 6), z))
                         for q in range(6)]
    mb.loft([ring(1.02, 0.03), ring(1.02, 0.18), ring(0.92, 0.2), ring(0.92, 1.05), ring(1.0, 1.1), ring(1.0, 1.18)],
            M["blue"], smooth=False)
    mb.poly(ring(1.0, 1.18), M["wood"])
    lo_r, hi_r = ring(0.9, 1.18), ring(0.9, 2.3)
    for q in range(6):
        mb.tube([lo_r[q], hi_r[q]], 0.05, M["gold"], 6)
        if q != 5:       # q=5→0 那一面是正面窗口（朝 yaw）
            mb.poly([lo_r[q], lo_r[(q + 1) % 6], hi_r[(q + 1) % 6], hi_r[q]], M["cream"])
    mb.poly([lo_r[5].lerp(hi_r[5], 0.82), lo_r[0].lerp(hi_r[0], 0.82), hi_r[0], hi_r[5]], M["pink"])
    back = ring(0.6, 1.18), ring(0.6, 2.2)
    mb.poly([back[0][2], back[0][3], back[1][3], back[1][2]], M["win"])
    mb.loft([ring(1.08, 2.3), ring(1.08, 2.42)], M["gold"], smooth=False)
    scallop_roof(mb, (x, y), 1.28, 2.42, 0.85, 12, "stripe_red", lo)
    o = Vector((math.cos(yaw), math.sin(yaw), 0))
    sign_quad(mb, Vector((x, y, 2.66)) + o * 1.12, yaw, 1.25, 0.3, "sign_ticket")
    # 前后两面都做出售票窗口、小台面和价目牌（两边都有人看）
    for turn in (0.0, math.pi):
        a = yaw + turn
        o = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-math.sin(a), math.cos(a), 0))
        at = lambda out, side, z: Vector((x, y, z)) + o * out + s * side
        if turn:                  # 后面原是整块米色板：开一扇拱窗
            mb.poly([at(0.79, -0.27, 1.34), at(0.79, 0.27, 1.34), at(0.79, 0.27, 1.82), at(0.79, -0.27, 1.82)], M["win"])
            mb.poly([at(0.79, 0.27, 1.82), at(0.79, 0.19, 1.94), at(0.79, 0.0, 2.0), at(0.79, -0.19, 1.94),
                     at(0.79, -0.27, 1.82)], M["win"])
        mb.tube([at(0.8, -0.3, 1.3), at(0.8, -0.3, 1.82), at(0.8, -0.21, 1.96), at(0.8, 0.0, 2.04), at(0.8, 0.21, 1.96),
                 at(0.8, 0.3, 1.82), at(0.8, 0.3, 1.3)], 0.026, M["gold"], 4 if lo else 6)
        for side in (-0.09, 0.09):
            mb.tube([at(0.8, side, 1.34), at(0.8, side, 1.97)], 0.009, M["gold"], 4, caps=False)
        mb.box(tuple(at(0.88, 0, 1.28)), (0.22, 0.76, 0.05), M["wood"], rz=a)
        mb.box(tuple(at(0.985, 0, 1.25)), (0.025, 0.78, 0.04), M["gold"], rz=a)
        sign_quad(mb, at(0.8, 0, 0.66), a, 0.66, 0.33, "sign_free")
        if not lo:
            mb.box(tuple(at(0.92, -0.22, 1.325)), (0.12, 0.16, 0.035), M["pink"], rz=a)      # 一叠票
            mb.ball(tuple(at(0.93, 0.2, 1.34)), (0.04, 0.04, 0.035), M["gold"], 8, 4)        # 铜铃
    if not lo:                    # 其余四面：金线框
        for q in (1, 2, 4, 5):
            a = yaw + TAU * q / 6
            o = Vector((math.cos(a), math.sin(a), 0))
            s = Vector((-math.sin(a), math.cos(a), 0))
            for out, z0, z1 in ((0.805, 0.34, 0.92), (0.788, 1.34, 2.12)):
                c = Vector((x, y, 0)) + o * out
                pts = [c + s * sd + Vector((0, 0, z)) for sd, z in ((-0.28, z0), (0.28, z0), (0.28, z1), (-0.28, z1), (-0.28, z0))]
                mb.tube(pts, 0.016, M["gold"], 3, caps=False)
    mb.build("PLAY_售票亭", float_ok=True, label_zh="售票处", clickable=True)


def wheel_(mb, c, axis_yaw, r, lo):
    M = pal()
    s = Vector((math.cos(axis_yaw), math.sin(axis_yaw), 0))
    t = Vector((-math.sin(axis_yaw), math.cos(axis_yaw), 0))
    c = Vector(c)
    n = 10 if lo else 20
    mb.tube([c + t * (r * math.cos(TAU * q / n)) + Vector((0, 0, r * math.sin(TAU * q / n))) for q in range(n + 1)],
            0.035, M["dark"], 5, caps=False)
    for q in range(8):
        mb.tube([c, c + t * (r * math.cos(TAU * q / 8)) + Vector((0, 0, r * math.sin(TAU * q / 8)))], 0.014, M["gold"], 4)
    mb.ball(tuple(c + s * 0.03), 0.06, M["gold"], 6, 4)


def ice_cart(x, y, yaw, lo, rnd):
    M = pal()
    rd = P.rides()
    mb = MB()
    o = Vector((math.cos(yaw), math.sin(yaw), 0))
    s = Vector((-math.sin(yaw), math.cos(yaw), 0))
    c = Vector((x, y, 0))
    mb.box((x, y, 0.72), (0.8, 1.45, 0.62), M["white"], rz=yaw)
    mb.box((x, y, 1.05), (0.86, 1.52, 0.06), M["gold"], rz=yaw)
    mb.box((x, y, 0.42), (0.84, 1.49, 0.05), M["pink"], rz=yaw)
    for q in range(10):
        a = -0.72 + 1.44 * q / 10
        p = c + o * 0.406 + s * (a + 0.072)
        mb.poly([p - s * 0.072 + Vector((0, 0, 0.45)), p + s * 0.072 + Vector((0, 0, 0.45)),
                 p + s * 0.072 + Vector((0, 0, 1.0)), p - s * 0.072 + Vector((0, 0, 1.0))], M["pink"] if q % 2 else M["white"])
    sign_quad(mb, c + o * 0.43 + Vector((0, 0, 0.74)), yaw, 1.05, 0.24, "sign_ice")
    for side in (-1, 1):
        wheel_(mb, c + s * (side * 0.82) + Vector((0, 0, 0.36)), yaw + math.pi / 2, 0.33, lo)
    # 冰淇淋球陈列
    flav = ["#F7B7C9", "#FFF0C2", "#B7E3C4", "#8A5A3C", "#F59A4A", "#C9B3EE"]
    wafer = P.paint("#D99A4E", 0.75, key="蛋筒")
    for q in range(6):
        p = c + s * (-0.55 + 0.22 * q) + o * 0.15 + Vector((0, 0, 1.08))
        mb.lathe([(0.012, 0), (0.07, 0.17)], 8, wafer, tuple(p))
        col = flav[q]
        m = P.paint(col, 0.5, key="球" + col.lstrip("#"))
        mb.ball(tuple(p + Vector((0, 0, 0.2))), 0.082, m, 8, 5, noise=0.06, seed=q)
        mb.ball(tuple(p + Vector((0, 0, 0.31))), 0.064, P.paint(flav[(q + 2) % 6], 0.5, key="球" + flav[(q + 2) % 6].lstrip("#")), 8, 5,
                noise=0.06, seed=q + 3)
    # 阳伞
    top = c - o * 0.2
    mb.tube([top + Vector((0, 0, 1.0)), top + Vector((0, 0, 2.55))], 0.025, M["gold"], 6)
    scallop_roof(mb, (top.x, top.y), 1.1, 2.3, 0.42, 12, "stripe_pink", lo)
    mb.tube([c - s * 0.75 + Vector((0, 0, 0.9)), c - s * 1.05 + Vector((0, 0, 1.0))], 0.022, M["gold"], 6)
    mb.build("PLAY_冰淇淋车", float_ok=True, label_zh="冰淇淋车", clickable=True)


def popcorn_cart(x, y, yaw, lo, rnd):
    M = pal()
    mb = MB()
    o = Vector((math.cos(yaw), math.sin(yaw), 0))
    s = Vector((-math.sin(yaw), math.cos(yaw), 0))
    c = Vector((x, y, 0))
    mb.box((x, y, 0.65), (0.75, 1.1, 0.6), M["red"], rz=yaw)
    mb.box((x, y, 0.98), (0.82, 1.18, 0.07), M["gold"], rz=yaw)
    for a in (-0.35, 0.35):
        for b in (-0.52, 0.52):
            p = c + o * a + s * b
            mb.tube([p + Vector((0, 0, 1.0)), p + Vector((0, 0, 1.85))], 0.028, M["gold"], 6)
    mb.box((x, y, 1.9), (0.82, 1.18, 0.1), M["red"], rz=yaw)
    mb.box((x, y, 1.98), (0.9, 1.26, 0.05), M["gold"], rz=yaw)
    scallop_roof(mb, (x, y), 0.62, 2.0, 0.34, 10, "stripe_red", lo)
    corn = [P.paint("#FFF1B8", 0.75, key="爆米花"), P.paint("#FFD96A", 0.75, key="爆米花黄")]
    for i in range(45 if lo else 160):
        a = rnd.uniform(-0.31, 0.31)
        b = rnd.uniform(-0.47, 0.47)
        hmax = 0.36 * max(0.15, 1 - (a / 0.36) ** 2) * max(0.15, 1 - (b / 0.55) ** 2)
        p = c + o * a + s * b + Vector((0, 0, 1.03 + rnd.uniform(0.0, hmax)))
        mb.gem(tuple(p), rnd.uniform(0.036, 0.056), corn[i % 2])
    sign_quad(mb, c + o * 0.40 + Vector((0, 0, 0.66)), yaw, 0.95, 0.24, "sign_pop")
    for side in (-1, 1):
        wheel_(mb, c + s * (side * 0.64) + Vector((0, 0, 0.3)), yaw + math.pi / 2, 0.27, lo)
    mb.build("PLAY_爆米花车", float_ok=True, label_zh="爆米花车", clickable=True)


def cafe_sets(spots, lo):
    """圆桌 + 两把椅 + 条纹阳伞。"""
    M = pal()
    mb = MB()
    for i, (x, y) in enumerate(spots):
        mb.lathe([(0.28, 0), (0.05, 0.04), (0.04, 0.68), (0.45, 0.7), (0.45, 0.74), (0.0, 0.74)], 10 if lo else 18,
                 M["white"], (x, y, 0.03))
        mb.tube([(x, y, 0.77), (x, y, 2.45)], 0.022, M["gold"], 6)
        scallop_roof(mb, (x, y), 1.05, 2.15, 0.42, 10, "stripe_red", lo)
        for s in (-1, 1):
            cx = x + s * 0.72
            if lo:
                mb.box((cx, y, 0.45), (0.4, 0.4, 0.05), M["blue"])
                mb.box((cx + s * 0.19, y, 0.72), (0.04, 0.4, 0.48), M["blue"])
                for dx in (-0.16, 0.16):
                    for dy in (-0.16, 0.16):
                        mb.tube([(cx + dx, y + dy, 0.03), (cx + dx, y + dy, 0.45)], 0.018, M["gold"], 4, caps=False)
                continue
            # 弯铁小圆椅：圆座面、拱形靠背、三根背条、外撇的细腿
            mb.lathe([(0.0, 0.445), (0.2, 0.445), (0.205, 0.475), (0.0, 0.485)], 10, M["blue"], (cx, y, 0.0))
            bx = cx + s * 0.17
            mb.tube([(bx, y - 0.14, 0.46), (bx + s * 0.05, y - 0.165, 0.74), (bx + s * 0.07, y - 0.09, 0.9),
                     (bx + s * 0.07, y + 0.09, 0.9), (bx + s * 0.05, y + 0.165, 0.74), (bx, y + 0.14, 0.46)],
                    0.017, M["blue"], 5, caps=False)
            for q in (-0.07, 0.0, 0.07):
                mb.tube([(bx + s * 0.01, y + q * 0.8, 0.48), (bx + s * 0.068, y + q, 0.89)], 0.009, M["blue"], 3, caps=False)
            for dx in (-1, 1):
                for dy in (-1, 1):
                    mb.tube([(cx + dx * 0.19, y + dy * 0.19, 0.03), (cx + dx * 0.11, y + dy * 0.11, 0.45)], 0.016, M["white"], 4,
                            caps=False)
    mb.build("PLAY_阳伞桌椅", float_ok=True, label_zh="阳伞座位")


def bunting(lo):
    """彩旗 + 灯串：灯杆之间拉线。"""
    M = pal()
    rnd = random.Random(9)
    flags = [P.paint(c, 0.6, key="旗" + c.lstrip("#")) for c in ("#E8323C", "#FFC21F", "#2A86D8", "#F06AA0", "#3FAE5A", "#FBF6EC")]
    for f in flags:
        f.use_backface_culling = False
    S = {k: (x, y) for k, x, y in (
        ("s0", -44.2, -22.9), ("s1", -52.6, -23.1), ("s2", -66.5, -23.1), ("s3", -79.0, -23.1), ("s4", -91.0, -23.1),
        ("s5", -103.0, -23.1), ("n0", -44.2, -13.0), ("n1", -52.0, -9.6), ("n2", -73.5, -9.6), ("n3", -87.0, -9.6),
        ("n4", -99.0, -9.6), ("w0", -44.3, -30.0), ("w1", -42.45, -44.0), ("w2", -42.45, -52.4), ("w3", -43.02, -79.9),
        ("w4", -43.2, -88.0))}
    lines = [("s1", "n1"), ("s0", "s1"), ("s1", "s2"), ("s2", "s3"), ("s3", "s4"), ("s4", "s5"),
             ("s2", "n2"), ("n2", "s3"), ("s3", "n3"), ("n3", "s4"), ("s4", "n4"), ("n4", "s5"), ("n2", "n3"), ("n3", "n4"),
             ("s0", "w0"), ("w0", "w1"), ("w1", "w2"), ("w3", "w4")]
    mb = MB()
    H = 3.95
    for k, (x, y) in S.items():
        mb.lathe([(0.13, 0), (0.13, 0.1), (0.055, 0.16), (0.04, H), (0.08, H + 0.04), (0.02, H + 0.12)], 6 if lo else 10,
                 M["green"], (x, y, 0.03))
        mb.gem((x, y, H + 0.22), 0.085, M["gold"])
    bulbs = [P.glow("#FFD98A", 5.0, "暖白"), P.glow("#FFD98A", 5.0, "暖白"), P.glow("#FF7FA8", 4.0, "粉"), P.glow("#7FD4FF", 4.0, "蓝")]
    for li, (a, b) in enumerate(lines):
        a, b = Vector((*S[a], H)), Vector((*S[b], H))
        L = (b - a).length
        ex = (b - a).normalized()

        def at(t, sag, dz):
            p = a.lerp(b, t)
            p.z += dz - sag * 4 * t * (1 - t)
            return p

        sag1, sag2 = min(0.7, 0.05 * L), min(0.9, 0.07 * L)
        n = max(4, int(L / 2.0)) if lo else max(6, int(L / 0.8))
        mb.tube([at(i / n, sag1, 0.0) for i in range(n + 1)], 0.006, M["dark"], 3, caps=False)
        if not lo:
            mb.tube([at(i / n, sag2, -0.02) for i in range(n + 1)], 0.006, M["dark"], 3, caps=False)
        nf = int(L / (1.2 if lo else 0.34))
        for i in range(1, nf):
            t = i / nf
            p = at(t, sag1, 0.0)
            w = 0.11 * (2.2 if lo else 1.0)
            tip = p - Vector((0, 0, 0.27 if not lo else 0.34)) + Vector((rnd.uniform(-0.02, 0.02), rnd.uniform(-0.02, 0.02), 0))
            mb.poly([p - ex * w, p + ex * w, tip], flags[(i + li) % 6])
        nb = int(L / (4.2 if lo else 1.05))
        for i in range(1, nb):
            p = at(i / nb, sag2, -0.02)
            mb.gem((p.x, p.y, p.z - 0.06), 0.052, bulbs[(i + li) % 4])
    mb.build("PLAY_彩旗灯串", float_ok=True, label_zh="彩旗灯串")


def chalk_patch(x, y, size, yaw):
    """孩子在广场上画的跳房子和爱心。"""
    m = P.tex_mat("粉笔画", "chalk.png", rough=0.95, alpha=True)
    c, s = math.cos(yaw), math.sin(yaw)
    h = size / 2
    pts = [(x + c * a - s * b, y + s * a + c * b, 0.052) for a, b in ((-h, -h), (h, -h), (h, h), (-h, h))]
    mb = MB()
    mb.poly(pts, m, [(0, 0), (1, 0), (1, 1), (0, 1)])
    o = mb.build("PLAY_粉笔画", float_ok=True, label_zh="粉笔画")
    kit.tag(o, x_ground=True)


def traces(spots, lo):
    """刚玩过的痕迹：桌上的爆米花和冰淇淋、长椅上的小熊和气球、果皮箱。手机版不放。"""
    if lo:
        return
    M = pal()
    mb = MB()
    cream = P.paint("#FFF1B8", 0.75, key="爆米花")
    pink = P.paint("#F48FB1", 0.6, key="冰淇淋粉")
    for i, (x, y) in enumerate(spots):
        a = i * 1.9
        px, py = x + 0.22 * math.cos(a), y + 0.22 * math.sin(a)
        mb.lathe([(0.0, 0.0), (0.055, 0.0), (0.08, 0.15)], 8, M["red"], (px, py, 0.77))
        for k in range(5):
            mb.gem((px + 0.035 * math.cos(k * 1.26), py + 0.035 * math.sin(k * 1.26), 0.93 + 0.012 * (k % 2)), 0.035, cream)
        qx, qy = x + 0.24 * math.cos(a + 2.6), y + 0.24 * math.sin(a + 2.6)
        mb.lathe([(0.0, 0.0), (0.045, 0.0), (0.062, 0.08)], 8, M["blue"], (qx, qy, 0.77))
        mb.ball((qx, qy, 0.875), 0.055, pink, 7, 4)
    mb.build("PLAY_桌上点心", float_ok=True, label_zh="爆米花和冰淇淋")
    # 长椅上忘下的小熊（脸朝南，看着旋转木马）
    kit.place("plush_teddy_brown", (-55.15, -13.88, 0.505), name="PLAY_长椅小熊", strict=True,
              label_zh="忘在长椅上的小熊", float_ok=True)
    mb = MB()
    mb.ball((-56.2, -13.6, 1.62), (0.17, 0.17, 0.205), P.paint("#FF5F95", 0.22, coat=0.6, key="气球粉"), 10, 7)
    mb.tube([(-56.3, -13.66, 0.86), (-56.24, -13.63, 1.15), (-56.2, -13.6, 1.42)], 0.005, M["white"], 3, caps=False)
    mb.build("PLAY_长椅气球", float_ok=True, label_zh="气球")
    mb = MB()
    green = P.paint("#2E5E3C", 0.45, key="果皮箱绿")
    for x, y in ((-52.3, -13.3), (-52.2, -23.4 + 1.0)):
        mb.lathe([(0.0, 0.0), (0.22, 0.0), (0.2, 0.06), (0.24, 0.62), (0.27, 0.66)], 12, green, (x, y, 0.03))
        mb.lathe([(0.27, 0.66), (0.25, 0.72), (0.12, 0.8), (0.0, 0.82)], 12, M["gold"], (x, y, 0.03))
    mb.build("PLAY_果皮箱", float_ok=True, label_zh="果皮箱")


def build(lo):
    rnd = random.Random(11)
    gate_arch(lo)
    P.collider("PLAY_碰撞_门楼", [((GATE_X, gy, 1.7), (1.25, 1.25, 3.4), 0.0) for gy in GATE_Y])
    P.collider("PLAY_碰撞_售票亭", [((-53.8, -11.7, 1.3), (1.8, 1.8, 2.6), math.radians(-25))])
    P.collider("PLAY_碰撞_冰淇淋车", [((-53.4, -21.4, 0.9), (1.0, 1.4, 1.8), math.radians(-30))])
    P.collider("PLAY_碰撞_爆米花车", [((-53.6, -14.6, 1.0), (1.0, 1.4, 2.0), math.radians(28))])
    ticket_booth(-53.8, -11.7, math.radians(-25), lo)
    ice_cart(-53.4, -21.4, math.radians(-30), lo, rnd)
    popcorn_cart(-53.6, -14.6, math.radians(28), lo, rnd)
    cafes = [(-49.5, -26.3), (-73.0, -26.2), (-86.0, -26.4), (-93.5, -21.9), (-108.0, -23.0)]
    cafe_sets(cafes, lo)
    traces(cafes, lo)
    chalk_patch(-52.4, -17.4, 1.7, math.radians(100))
    bunting(lo)
    mb = MB()
    for x, y, n in ((-55.2, -10.4, 7), (-42.48, -49.0, 7), (-43.2, -84.0, 6)):
        balloon_bunch(mb, x, y, 2.3, n if not lo else 4, rnd, lo, 0.95)
        mb.tube([(x, y, 0.03), (x, y, 0.97)], 0.03, pal()["gold"], 6)
    mb.build("PLAY_气球_路边", float_ok=True, label_zh="气球")
    mb = MB()
    ring_ = ring_path(-58.5, -19.5, 3.52, math.radians(-12), 1.6, 34)
    fence(mb, ring_, "#B81F35", lo, door=("PLAY_木马围栏门", (-58.5, -19.5), "旋转木马围栏门"))
    mb.build("PLAY_木马围栏", float_ok=True, label_zh="旋转木马围栏")
    P.collider("PLAY_碰撞_木马围栏", ring_boxes(ring_path(-58.5, -19.5, 3.52, math.radians(-12), 1.6, 7)))
    mb = MB()
    sign_quad(mb, (-55.0, -18.3, 1.42), math.radians(-6), 1.15, 0.26, "sign_carousel")
    mb.tube([(-55.02, -18.3, 0.03), (-55.02, -18.3, 1.3)], 0.035, pal()["gold"], 6)
    sign_quad(mb, (-66.2, -12.6, 1.42), math.radians(-20), 1.0, 0.24, "sign_cup")
    mb.tube([(-66.22, -12.6, 0.03), (-66.22, -12.6, 1.3)], 0.035, pal()["gold"], 6)
    mb.build("PLAY_项目招牌", float_ok=True, label_zh="项目招牌")

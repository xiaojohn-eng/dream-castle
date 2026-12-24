# -*- coding: utf-8 -*-
"""PLAY_garden.py —— 花草地、彩色广场、花坛、花海、小土丘、绿雕动物、小风车、迷你城堡、树。"""
import math
import random

from mathutils import Matrix, Vector

import kit
import plan
import PLAY_flowers as F
import PLAY_mb as P
from PLAY_mb import MB, TAU

GT = 0.03  # 地面顶
SIDE = ["tulip", "daisy_y", "rose", "lavender", "daisy_w", "hydrangea", "marigold", "mixed"]
TOP = {"tulip": "top_red", "daisy_y": "top_yellow", "rose": "top_pink", "lavender": "top_blue", "daisy_w": "top_pink",
       "hydrangea": "top_blue", "marigold": "top_yellow", "mixed": "top_red"}


def flat(poly, z, m, tile, name, **tags):
    """带平铺 UV 的地面多边形。"""
    tags.setdefault("x_ground", True)
    mb = MB()
    mb.poly([(x, y, z) for x, y in poly], m, [(x / tile, y / tile) for x, y in poly])
    o = mb.build(name)
    kit.tag(o, **tags)
    return o


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class Flora:
    """花丛实例：每种花一个源网格，其余链接复制。"""

    def __init__(self, lo, sea=False):
        self.lo = lo
        self.sea = sea
        self.src = {}
        self.n = 0
        self.rnd = random.Random(21)
        self.mute = False      # 砖花坛改铺刺绣花边：旧花不放了，随机数照走，别处的花位置不变

    far = None          # (x, y, d) -> 离轨道中心线是否够远

    def put(self, kind, x, y, z=GT, s=1.0):
        rnd = self.rnd
        rot = rnd.uniform(0, 360)
        sc = s * rnd.uniform(0.85, 1.18)
        if self.mute or (self.far and not self.far(x, y, 2.0 + 0.72 * sc)):
            return
        if kind not in self.src:
            o = P.clump_src("PLAY_花丛_" + ("海_" if self.sea else "") + kind, kind, 1.05, 0.62, TOP[kind] if self.sea else None,
                            0.72, tags=dict(float_ok=True), n_cross=1 if self.lo else (2 if self.sea else 3))
            self.src[kind] = o
            o.location = (x, y, z)
            o.rotation_euler = (0, 0, math.radians(rot))
            o.scale = (sc, sc, sc)
        else:
            kit.dup(self.src[kind], (x, y, z), rot_deg=rot, scale=sc)
        self.n += 1


def bed(mb, fl, x0, y0, x1, y1, kinds, lo, step=0.52, h=0.16, real=False):
    """砖边花坛 + 密花。"""
    brick = P.paint("#A4573C", 0.8, key="花坛砖")
    cap = P.paint("#E3D5B8", 0.75, key="花坛压顶")
    soil = P.paint("#3F2C1E", 0.95, key="花土")
    for (cx, cy, sx, sy) in (((x0 + x1) / 2, y0, x1 - x0 + 0.14, 0.14), ((x0 + x1) / 2, y1, x1 - x0 + 0.14, 0.14),
                             (x0, (y0 + y1) / 2, 0.14, y1 - y0 - 0.14), (x1, (y0 + y1) / 2, 0.14, y1 - y0 - 0.14)):
        mb.box((cx, cy, GT + h / 2), (sx, sy, h), brick)
        mb.box((cx, cy, GT + h + 0.02), (sx + 0.04, sy + 0.04, 0.045), cap)
    mb.poly([(x, y, GT + h - 0.04) for x, y in rect(x0, y0, x1, y1)], soil)
    st = step * (1.9 if lo else 1.0)
    if real:
        st = 0.42                 # 两档一样密
    nx = max(1, int((x1 - x0) / st))
    ny = 1 if real else max(1, int((y1 - y0) / st))
    rnd = fl.rnd
    for i in range(nx):
        for j in range(ny):
            x = x0 + (x1 - x0) * (i + 0.5) / nx + rnd.uniform(-0.08, 0.08)
            y = y0 + (y1 - y0) * (j + 0.5) / ny + rnd.uniform(-0.08, 0.08)
            kind = kinds[(i // 3 + j) % len(kinds)]
            tall = 1.0 if (ny < 2 or j == ny // 2) else 0.8
            fl.put(kind, x, y, GT + h - 0.05, (0.78 if lo else 0.62) * tall)


def round_bed(mb, fl, cx, cy, r, kinds, lo):
    brick = P.paint("#A4573C", 0.8, key="花坛砖")
    cap = P.paint("#E3D5B8", 0.75, key="花坛压顶")
    seg = 14 if lo else 24
    mb.lathe([(r + 0.07, 0), (r + 0.07, 0.18), (r - 0.07, 0.18), (r - 0.07, 0.12), (0, 0.12)], seg, brick, (cx, cy, GT), False)
    mb.tube([(cx + r * math.cos(TAU * i / seg), cy + r * math.sin(TAU * i / seg), GT + 0.2) for i in range(seg + 1)], 0.05, cap,
            4, caps=False)
    fl.put(kinds[0], cx, cy, GT + 0.14, 1.05)
    n = max(4, int(TAU * r * 0.65 / (0.5 if not lo else 0.9)))
    for i in range(n):
        a = TAU * i / n
        fl.put(kinds[1 + (i % (len(kinds) - 1))] if len(kinds) > 1 else kinds[0], cx + r * 0.65 * math.cos(a),
               cy + r * 0.65 * math.sin(a), GT + 0.12, 0.55)


# ------------------------------------------------------------------ 树
def tree_src(name, cell, lo, seed):
    rnd = random.Random(seed)
    mb = P.MB()
    bark = P.paint("#6B4A32", 0.95, key="树干")
    mb.tube([(0, 0, 0), (0.04, 0.02, 0.9), (-0.02, 0.01, 1.7), (0.03, -0.02, 2.3)], [0.19, 0.12, 0.09, 0.05], bark, 5 if lo else 8)
    a0 = seed * 1.3
    # 几团高低错开的叶簇，团与团之间留缺口
    clusters = [((0.05, 0.0, 3.25), 0.62, 0.48)]
    for i in range(5):
        a = a0 + TAU * i / 5 + rnd.uniform(-0.3, 0.3)
        r = rnd.uniform(0.62, 0.95)
        clusters.append(((r * math.cos(a), r * math.sin(a), 2.15 + 0.2 * i + rnd.uniform(-0.1, 0.1)),
                         rnd.uniform(0.38, 0.6), rnd.uniform(0.26, 0.4)))
    for c, rx, rz in clusters:
        mb.tube([(0, 0, c[2] - 0.8), (c[0], c[1], c[2] - 0.1)], [0.06, 0.015], bark, 3 if lo else 4)
        P.cross_crown(mb, c, rx, rz, cell, 11, rnd)
    return mb.build(name, float_ok=True)


def tall_src(lo):
    """背景大树：树干露出一截，冠高而不齐。"""
    rnd = random.Random(77)
    mb = P.MB()
    bark = P.paint("#6B4A32", 0.95, key="树干")
    mb.tube([(0, 0, 0), (0.03, 0.01, 1.3), (0.0, 0.0, 2.6)], [0.16, 0.11, 0.06], bark, 3 if lo else 6, caps=False)
    spots = [((0.0, 0.0, 3.35), 0.72, 0.6), ((0.55, 0.3, 2.72), 0.56, 0.46), ((-0.6, 0.1, 2.9), 0.56, 0.5),
             ((0.05, -0.55, 2.62), 0.52, 0.42), ((-0.15, 0.45, 3.72), 0.5, 0.46), ((0.3, -0.15, 4.1), 0.42, 0.42),
             ((-0.45, -0.4, 3.45), 0.46, 0.4)]
    for i, (c, rx, rz) in enumerate(spots):
        P.cross_crown(mb, c, rx, rz, "tree" if i % 3 else "leafball", 9, rnd)
    return mb.build("PLAY_大树", float_ok=True, label_zh="大树")


# ------------------------------------------------------------------ 绿雕
def topiary(kind, x, y, yaw, lo):
    mb = MB()
    seg, rg = (8, 5) if lo else (14, 9)
    M = Matrix.Translation((x, y, GT)) @ Matrix.Rotation(yaw, 4, "Z")
    B = lambda c, r, seed=0: P.leaf_blob(mb, c, r, seg, rg, 0.06, seed, M)
    eye = P.paint("#141010", 0.1, key="眼黑")
    white = P.paint("#FBF6EC", 0.3, coat=0.3, key="瓷白")
    pot = P.paint("#B5653A", 0.8, key="陶盆")
    bow = P.paint("#E9658F", 0.45, key="粉彩带")
    mb.lathe([(0.55, 0), (0.7, 0.34), (0.76, 0.36), (0.76, 0.44), (0.62, 0.44), (0, 0.4)], 8 if lo else 16, pot, (0, 0, 0), False,
             M=M)
    if kind == "rabbit":
        B((0, 0, 0.92), (0.56, 0.5, 0.56), 1)
        B((0.18, 0, 1.62), (0.36, 0.34, 0.34), 2)
        for s in (-1, 1):
            B((0.12, s * 0.17, 2.2), (0.09, 0.13, 0.42), 3 + s)
            B((0.45, s * 0.24, 0.62), (0.26, 0.14, 0.15), 5)
        B((-0.55, 0, 0.82), 0.19, 7)
        eyes, nose = [(0.5, s * 0.13, 1.72) for s in (-1, 1)], (0.55, 0, 1.6)
    elif kind == "elephant":
        B((-0.1, 0, 1.25), (0.82, 0.6, 0.62), 2)
        B((0.7, 0, 1.55), (0.42, 0.42, 0.44), 4)
        for s in (-1, 1):
            B((0.55, s * 0.5, 1.6), (0.12, 0.3, 0.4), 6 + s)
            for x_ in (-0.55, 0.32):
                B((x_, s * 0.33, 0.68), (0.2, 0.2, 0.34), 1)
        mb.tube([(1.02, 0, 1.45), (1.28, 0, 1.2), (1.35, 0, 0.88), (1.52, 0, 0.86), (1.62, 0, 1.0)],
                [0.16, 0.13, 0.1, 0.085, 0.06], P.paint("#3C7A2A", 0.9, key="绿雕深叶"), 8, M=M)
        for s in (-1, 1):
            mb.tube([(1.0, s * 0.17, 1.34), (1.24, s * 0.2, 1.17), (1.36, s * 0.2, 1.25)], [0.05, 0.035, 0.008], white, 6, M=M)
        eyes, nose = [(1.06, s * 0.22, 1.66) for s in (-1, 1)], None
    else:  # bear
        B((0, 0, 0.98), (0.56, 0.54, 0.62), 3)
        B((0.06, 0, 1.82), (0.44, 0.44, 0.4), 5)
        B((0.42, 0, 1.73), (0.17, 0.2, 0.15), 8)
        for s in (-1, 1):
            B((0.02, s * 0.33, 2.2), (0.11, 0.16, 0.16), 2)
            B((0.34, s * 0.48, 1.18), (0.2, 0.17, 0.3), 4)
            B((0.45, s * 0.33, 0.62), (0.34, 0.2, 0.19), 6)
        eyes, nose = [(0.45, s * 0.17, 1.92) for s in (-1, 1)], (0.6, 0, 1.76)
    for e in eyes:
        mb.ball(e, 0.055, white, 8, 5, M=M)
        mb.ball((e[0] + 0.04, e[1], e[2]), 0.032, eye, 6, 4, M=M)
    if nose:
        mb.ball(nose, (0.05, 0.065, 0.045), bow, 8, 5, M=M)
    mb.box((nose[0] - 0.08 if nose else 0.55, 0, 1.33 if kind != "elephant" else 2.02), (0.1, 0.3, 0.13), bow, M=M)
    return mb.build("PLAY_绿雕_" + {"rabbit": "兔子", "elephant": "大象", "bear": "小熊"}[kind], float_ok=True,
                    label_zh={"rabbit": "兔子绿雕", "elephant": "大象绿雕", "bear": "小熊绿雕"}[kind], clickable=True)


# ------------------------------------------------------------------ 小风车（叶片会转）
def windmill(i, x, y, yaw, lo, color):
    body = P.paint("#F6EBD3", 0.7, key="城堡奶黄")
    roof = P.paint(color, 0.4, coat=0.3, key="风车顶" + color.lstrip("#"))
    wood = P.paint("#A8723F", 0.7, key="木台")
    win = P.glow("#FFD9A0", 1.6, "窗光")
    mb = MB()
    seg = 8
    mb.lathe([(0.72, 0), (0.46, 1.75)], seg, body, (x, y, GT), False)
    mb.lathe([(0.56, 1.72), (0.3, 2.2), (0.0, 2.48)], seg, roof, (x, y, GT), False)
    o = Vector((math.cos(yaw), math.sin(yaw), 0))
    s = Vector((-math.sin(yaw), math.cos(yaw), 0))
    c = Vector((x, y, GT))
    joint = P.paint("#B99E72", 0.85, key="砖缝")
    for zz in (() if lo else (0.35, 0.72, 1.1, 1.45)):
        rr = 0.72 - (0.26 * zz / 1.75) + 0.008
        mb.tube([(x + rr * math.cos(TAU * (q + 0.0) / seg), y + rr * math.sin(TAU * q / seg), GT + zz) for q in range(seg + 1)],
                0.013, joint, 3, caps=False)
    for turn in (math.pi * 0.75, -math.pi * 0.75):
        oo = Vector((math.cos(yaw + turn), math.sin(yaw + turn), 0))
        ss = Vector((-math.sin(yaw + turn), math.cos(yaw + turn), 0))
        ww = c + oo * 0.6 + Vector((0, 0, 0.7))
        mb.poly([ww - ss * 0.1, ww + ss * 0.1, ww + ss * 0.1 - oo * 0.04 + Vector((0, 0, 0.22)),
                 ww - ss * 0.1 - oo * 0.04 + Vector((0, 0, 0.22))], win)
    mb.tube([c + Vector((0, 0, 2.44)), c + Vector((0, 0, 2.82))], 0.012, joint, 3)
    mb.poly([c + Vector((0, 0, 2.82)), c + s * 0.3 + Vector((0, 0, 2.74)), c + Vector((0, 0, 2.66))], roof)
    w = c + o * 0.585 + Vector((0, 0, 1.05))
    mb.poly([w - s * 0.1, w + s * 0.1, w + s * 0.1 + Vector((0, 0, 0.2)) - o * 0.045,
             w - s * 0.1 + Vector((0, 0, 0.2)) - o * 0.045], win)
    shrink = Matrix.Translation(c) @ Matrix.Scale(0.9, 4) @ Matrix.Translation(-c)
    mb.build("PLAY_小风车_%d" % i, float_ok=True, label_zh="小风车").data.transform(shrink)
    hub = c + o * 0.68 + Vector((0, 0, 1.9))
    axis = "x" if abs(o.x) > abs(o.y) else "y"
    mb = MB()
    sail = P.tex_mat("风车帆布", "s_cloth_c.jpg", rough=0.9, emit=0.14)      # 米白帆布，背光也看得见
    for k in range(4):
        a = TAU * k / 4 + 0.35
        d = s * math.cos(a) + Vector((0, 0, math.sin(a)))
        n = s * -math.sin(a) + Vector((0, 0, math.cos(a)))
        mb.tube([hub, hub + d * 1.1], 0.026, wood, 4)
        q = [hub + d * 0.25 + n * 0.02, hub + d * 1.08 + n * 0.02, hub + d * 1.08 + n * 0.32, hub + d * 0.25 + n * 0.32]
        mb.poly(q, sail, [(0, 0), (3.3, 0), (3.3, 1.2), (0, 1.2)])         # 只一张面，两面都看得见
        # 木条格子
        mb.tube([hub + d * 0.25 + n * 0.32, hub + d * 1.09 + n * 0.32], 0.014, wood, 3, caps=False)
        for u in ((1.08,) if lo else (0.25, 0.46, 0.66, 0.87, 1.08)):
            mb.tube([hub + d * u, hub + d * u + n * 0.33], 0.012, wood, 3, caps=False)
        if not lo:
            mb.tube([hub + d * 0.25 + n * 0.17, hub + d * 1.08 + n * 0.17], 0.01, wood, 3, caps=False)
    mb.ball(tuple(hub), 0.09, roof, 8, 5)
    bl = mb.build("PLAY_风车叶_%d" % i, float_ok=True, label_zh="风车叶片")
    bl.data.transform(shrink)
    P.spin(bl, shrink @ hub, axis=axis, rpm=8.0, group="windmill%d" % i)


# ------------------------------------------------------------------ 迷你城堡
def mini_castle(x, y, lo):
    cream = P.paint("#F6EBD3", 0.7, key="城堡奶黄")
    pink = P.paint("#EFA3B8", 0.55, key="城堡粉")
    roofs = [P.paint("#2F6FB8", 0.4, coat=0.2, key="城堡蓝"), P.paint("#B81F35", 0.35, coat=0.3, key="朱红")]
    gold = P.paint("#D9A93C", 0.28, metallic=0.85, key="金漆")
    win = P.glow("#FFD9A0", 1.6, "窗光")
    seg = 8 if lo else 16
    mb = MB()

    def tower(tx, ty, r, h, roof):
        mb.lathe([(r * 1.1, 0), (r, 0.2), (r, h), (r * 1.18, h + 0.1), (r * 1.18, h + 0.26)], seg, cream, (tx, ty, GT), False)
        mb.lathe([(r * 1.35, h + 0.24), (r * 0.8, h + 0.75), (0.0, h + 1.65)], seg, roof, (tx, ty, GT))
        mb.tube([(tx, ty, GT + h + 1.6), (tx, ty, GT + h + 2.05)], 0.015, gold, 4)
        joint = P.paint("#B99E72", 0.85, key="砖缝")
        for zz in (() if lo else (0.32, 0.52, 0.72, 0.92)):          # 砖缝圈
            ns = 8 if lo else 12
            mb.tube([(tx + (r + 0.012) * math.cos(TAU * q / ns), ty + (r + 0.012) * math.sin(TAU * q / ns), GT + h * zz)
                     for q in range(ns + 1)], 0.014, joint, 3, caps=False)
        if not lo:
            for a in (math.pi / 4, 3 * math.pi / 4, -math.pi / 4, -3 * math.pi / 4):
                o = Vector((math.cos(a), math.sin(a), 0))
                s = Vector((-math.sin(a), math.cos(a), 0)) * 0.07
                c = Vector((tx, ty, GT + h * 0.16)) + o * (r + 0.02)
                mb.poly([c - s, c + s, c + s + Vector((0, 0, 0.2)), c - s + Vector((0, 0, 0.2))], win)
        mb.poly([(tx, ty, GT + h + 2.02), (tx + 0.38, ty, GT + h + 1.92), (tx, ty, GT + h + 1.8)], pink)
        for a in (0, math.pi / 2, math.pi, -math.pi / 2):
            o = Vector((math.cos(a), math.sin(a), 0))
            s = Vector((-math.sin(a), math.cos(a), 0)) * 0.09
            c = Vector((tx, ty, GT + h * 0.55)) + o * (r + 0.012)
            mb.poly([c - s, c + s, c + s + Vector((0, 0, 0.26)), c + Vector((0, 0, 0.36)), c - s + Vector((0, 0, 0.26))], win)

    w, d = 2.2, 1.7
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        tower(x + sx * w, y + sy * d, 0.45, 1.8, roofs[i % 2])
    for (cx, cy, lx, ly) in ((x, y - d, 2 * w - 0.8, 0.24), (x, y + d, 2 * w - 0.8, 0.24), (x - w, y, 0.24, 2 * d - 0.8),
                             (x + w, y, 0.24, 2 * d - 0.8)):
        mb.box((cx, cy, GT + 0.55), (lx, ly, 1.1), cream)
        joint = P.paint("#B99E72", 0.85, key="砖缝")
        for zz in (() if lo else (0.3, 0.6, 0.9)):
            mb.box((cx, cy, GT + zz), (lx + 0.012, ly + 0.012, 0.025), joint)
        for k in (-1, 1) if lx > ly and not lo else ():          # 长墙两面各两扇亮窗
            for side_ in (-1, 1):
                c_ = Vector((cx + k * lx * 0.22, cy + side_ * (ly / 2 + 0.014), GT + 0.42))
                e = Vector((0.13, 0, 0))
                mb.poly([c_ - e, c_ + e, c_ + e + Vector((0, 0, 0.3)), c_ + Vector((0, 0, 0.45)), c_ - e + Vector((0, 0, 0.3))], win)
        n = int(max(lx, ly) / 0.42)
        for k in range(n):
            t = (k + 0.5) / n - 0.5
            mb.box((cx + (t * lx if lx > ly else 0), cy + (t * ly if ly > lx else 0), GT + 1.22),
                   (0.22 if lx > ly else 0.28, 0.28 if lx > ly else 0.22, 0.24), cream)
    tower(x, y, 0.82, 2.7, roofs[1])
    mb.ball((x + w + 0.13, y, GT + 0.62), (0.04, 0.22, 0.22), gold, 10, 6)          # 实墙上一枚金徽，不开门洞
    o = mb.build("PLAY_迷你城堡", float_ok=True, label_zh="迷你城堡", clickable=True)
    o.data.transform(Matrix.Translation((x, y, GT)) @ Matrix.Diagonal((0.8, 0.8, 0.6, 1.0)) @ Matrix.Translation((-x, -y, -GT)))


def mound(mb, cx, cy, r, h, lo):
    meadow = P.tex_mat("花草地", "meadow.png", rough=0.95)
    seg = 14 if lo else 28
    prof = [(r * k, h * (1 - k * k) ** 1.4) for k in (1.0, 0.85, 0.66, 0.44, 0.22)]
    prof.append((0.001, h))
    rings = []
    for rr, z in prof:
        rings.append([Vector((cx + rr * math.cos(TAU * j / seg), cy + rr * math.sin(TAU * j / seg), GT + z + 0.004))
                      for j in range(seg)])
    b = len(mb.f)
    mb.loft(rings, meadow, smooth=True)
    for i in range(b, len(mb.f)):
        mb.uv[i] = [(mb.v[k].x / 6.0, mb.v[k].y / 6.0) for k in mb.f[i]]


# ------------------------------------------------------------------ 总装
def build(cf, fence_poly, path_rects, lo):
    rnd = random.Random(5)
    meadow = P.tex_mat("花草地", "meadow.png", rough=0.95)
    plaza = P.tex_mat("广场铺装", "plaza.png", rough=0.82)
    g = flat(rect(-112.0, -100.0, -42.0, -8.0), GT, meadow, 6.0, "PLAY_草坪", role="floor", collide=True, label_zh="修剪草坪")
    flat(rect(-72.6, -22.95, -43.9, -8.4), GT + 0.016, plaza, 4.0, "PLAY_彩色广场", role="floor", collide=True, label_zh="彩色广场")
    for x0, y0, x1, y1 in path_rects:
        flat(rect(x0, y0, x1, y1), GT + 0.022, plaza, 4.0, "PLAY_园路", role="floor", collide=True, label_zh="园路")
    for poly in (rect(-102.0, -86.6, -50.0, -85.4), rect(-75.6, -85.4, -74.4, -78.0)):
        flat(poly, GT + 0.02, P.paint("#8A8172", 0.95, key="碎石"), 1.0, "PLAY_维修小路", role="floor", label_zh="维修小路")
    # 儿童器械软垫
    for nm, col, (xa, ya, xb, yb) in (("秋千", "#B6463B", (-108.4, -17.8, -99.6, -9.2)),
                                      ("滑梯塔", "#2E78B8", (-96.8, -20.8, -87.0, -10.2)),
                                      ("蹦床", "#B6463B", (-79.0, -22.5, -73.0, -16.5))):
        mb = MB()
        mb.box(((xa + xb) / 2, (ya + yb) / 2, GT + 0.009), (xb - xa, yb - ya, 0.018), P.paint(col, 0.92, key="垫" + col.lstrip("#")))
        o = mb.build("PLAY_跌落区_" + nm)
        kit.tag(o, role="floor", x_ground=True)
    mb = MB()          # 木马围栏里的一圈软垫（旧节点名保留）
    mb.lathe([(3.18, 0.0), (3.5, 0.0), (3.5, 0.02), (3.18, 0.02)], 24 if lo else 48, P.paint("#2E78B8", 0.92, key="垫2E78B8"),
             (-58.5, -19.5, GT), False)
    kit.tag(mb.build("PLAY_跌落区_木马"), role="floor", x_ground=True)
    # 轨下树皮带
    pts = cf["pts"]
    step = 6 if lo else 2
    path = [(p.x, p.y, GT + 0.004) for p in pts[::step]]
    o = kit.sweep(path, [(-0.8, 0.0), (0.8, 0.0), (0.8, 0.012), (-0.8, 0.012)], closed=True,
                  mat=P.paint("#6E4A2E", 0.95, key="树皮土"), name="PLAY_轨下树皮带")
    kit.tag(o, role="floor", label_zh="轨道下方树皮带", x_ground=True)

    def far(x, y, d):
        return min((p.x - x) ** 2 + (p.y - y) ** 2 for p in pts) >= d * d

    fl = Flora(lo)
    fl.far = far
    mb = MB()
    # ---- 花坛：入口两侧、主路两侧、北边、车站东边
    fl.mute = True
    bed(mb, fl, -51.9, -16.2, -45.0, -15.2, ["tulip", "daisy_w", "rose"], lo, real=True)
    bed(mb, fl, -50.0, -22.95, -45.4, -22.32, ["daisy_y", "lavender", "marigold"], lo, 0.42, real=True)
    for x0, x1, ks in ((-61.5, -53.5, ["rose", "daisy_w", "hydrangea"]), (-72.0, -63.5, ["daisy_y", "tulip", "mixed"]),
                       (-84.5, -74.0, ["lavender", "daisy_w", "rose"]), (-97.5, -87.5, ["marigold", "hydrangea", "daisy_y"])):
        bed(mb, fl, x0, -27.35, x1, -25.55, ks, lo)
    for x0, x1, ks in ((-51.0, -45.5, ["hydrangea", "rose", "daisy_w"]), (-60.0, -56.2, ["tulip", "daisy_y", "mixed"]),
                       (-72.0, -67.5, ["rose", "lavender", "daisy_w"]), (-106.0, -101.0, ["mixed", "daisy_y", "tulip"]),
                       (-86.0, -82.0, ["daisy_w", "marigold", "rose"])):
        bed(mb, fl, x0, -9.25, x1, -8.45, ks, lo, 0.46)
    for cx, cy, r, ks in ((-45.3, -11.0, 0.8, ["hydrangea", "daisy_w", "rose"]), (-45.3, -25.9, 0.75, ["rose", "daisy_y", "daisy_w"]),
                          (-55.6, -24.0 - 2.4, 0.01, ["mixed"]), (-64.0, -20.6, 0.95, ["tulip", "daisy_y", "daisy_w"]),
                          (-66.5, -9.9, 0.01, ["mixed"])):
        if r > 0.1:
            round_bed(mb, fl, cx, cy, r, ks, lo)
    for y in (-92.6, -89.0, -85.8):          # 原来两个在儿童区小路当中，挪到南头路外
        round_bed(mb, fl, -43.25, y, 0.62, ["rose", "daisy_w", "lavender"], lo)
    mb.build("PLAY_花坛边", float_ok=True, label_zh="花坛")
    fl.mute = False
    mats = {F.HEAD: P.tex_mat("刺绣花头", "花头图集.png", rough=0.85, alpha=True),
            F.FLOOR: P.tex_mat("刺绣花地", "花地叶.png", rough=0.9)}
    for grp, quads in F.cards("mob" if lo else "web").items():
        fm = MB()
        for mat, corners, uv in quads:
            fm.poly(corners, mats[mat], uv)
        fm.build("PLAY_刺绣花边_" + grp, float_ok=True, label_zh="花坛里的花", role="plant")
    # 4 块花境（圈里，离轨道 ≥2.2）
    beds = [(-72.5, -60.0), (-90.0, -70.0), (-68.0, -87.8), (-95.0, -57.0)]
    for i, (bx, by) in enumerate(beds):
        poly = [(bx + 3.0 * math.cos(a) * (1 + 0.12 * math.sin(3 * a + i)), by + 2.1 * math.sin(a))
                for a in [TAU * q / 18 for q in range(18)]]
        flat(poly, GT + 0.02, P.paint("#4A3220", 0.95, key="花土2"), 1.0, "PLAY_花境", role="floor", label_zh="花境")
        for c in kit.scatter_points(poly, 1.3 if lo else 0.68, seed=30 + i):
            if far(c[0], c[1], 2.3):
                d = math.hypot((c[0] - bx) / 3.0, (c[1] - by) / 2.1)
                kind = ("hydrangea" if d < 0.45 else ["rose", "daisy_y", "tulip", "lavender"][i] if d < 0.75 else "daisy_w")
                fl.put(kind, c[0], c[1], GT + 0.015, 0.95 - 0.35 * d)
    # ---- 小土丘
    mb = MB()
    mounds = [(-54.6, -47.0, 3.6, 1.1), (-73.0, -37.0, 2.3, 0.75), (-73.5, -66.5, 3.4, 1.2), (-88.0, -80.0, 4.6, 1.5),
              (-100.0, -66.0, 3.2, 1.0), (-55.0, -86.0, 4.0, 1.2)]
    mounds = [(x, y, r, h) for x, y, r, h in mounds if far(x, y, r + 2.0) and (x, y) != (-88.0, -80.0)]
    for m in mounds:
        mound(mb, *m, lo)
    mb.build("PLAY_小土丘", float_ok=True)

    def height(x, y):
        for mx, my, r, h in mounds:
            q = math.hypot(x - mx, y - my) / r
            if q < 1:
                return h * (1 - q * q) ** 1.4
        return 0.0

    # ---- 花海：一条条流动的彩色花带（连片花毯 + 高低花丛，带间留草径）
    BAND = ["rose", "daisy_y", "lavender", "daisy_w", "tulip", "marigold", "hydrangea", "mixed"]
    CARPET = {"rose": "pink", "daisy_y": "yellow", "lavender": "blue", "daisy_w": "white", "tulip": "red",
              "marigold": "yellow", "hydrangea": "blue", "mixed": "pink"}
    keep_clear = [(-72.5, -60.0), (-90.0, -70.0), (-68.0, -87.8), (-95.0, -57.0)]
    inner = kit.scatter_points(fence_poly, 0.8, seed=99, margin=0.6)
    xs_, ys_ = [p[0] for p in inner], [p[1] for p in inner]

    def inside(x, y):
        hit, n = False, len(fence_poly)
        for k in range(n):
            (ax, ay), (bx, by) = fence_poly[k][:2], fence_poly[(k + 1) % n][:2]
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                hit = not hit
        return hit

    def band(x, y):
        u = (x + 6.5 * math.sin(y * 0.085) + 2.2 * math.sin(y * 0.23 + 1.0)) / 5.2
        return int(math.floor(u)), u - math.floor(u)

    def allowed(x, y):
        if x > -48.6 and -76 < y < -55:
            return False
        if any(abs(x - bx) < 3.3 and abs(y - by) < 2.4 for bx, by in keep_clear):
            return False
        if (abs(y + 86) < 1.0 and -102 < x < -50) or (-75.8 < x < -74.2 and -86 < y < -78):
            return False
        return abs(x + 88) > 2.4 or abs(y + 80) > 2.0

    # 圈里几条弯弯的花间小土路（只给看、给园丁，游人进不来）
    TRAILS = [lambda x: -47.0 + 4.0 * math.sin(x / 9.0), lambda x: -67.0 + 4.5 * math.sin(x / 11.0 + 2.0),
              lambda x: -83.0 + 3.0 * math.sin(x / 8.0 + 1.0)]

    def on_trail(x, y, w):
        return -104.0 < x < -50.0 and any(abs(y - f_(x)) < w for f_ in TRAILS)

    c = 2.0 if lo else 0.8
    thin = {k: P.tex_mat("花毯稀_" + k, "carpet_%s_thin.png" % k, rough=0.9, alpha=True) for k in set(CARPET.values())}
    carpet = {k: P.tex_mat("花毯_" + k, "carpet_%s.png" % k, rough=0.9, alpha=True) for k in set(CARPET.values())}
    jit = {}

    def vert(i, j):
        if (i, j) not in jit:
            r_ = random.Random(i * 977 + j * 131)
            x, y = min(xs_) + i * c + r_.uniform(-0.28, 0.28), min(ys_) + j * c + r_.uniform(-0.28, 0.28)
            _, f = band(x, y)
            core = max(0.0, min(f, 0.8 - f) / 0.4) if f < 0.8 else 0.0
            jit[(i, j)] = (x, y, GT + height(x, y) + 0.03 + 0.17 * core + r_.uniform(-0.02, 0.11))
        return jit[(i, j)]

    cells = {}
    sea = Flora(lo, sea=True)
    sea.far = far
    cm = P.MB()
    ni, nj = int((max(xs_) - min(xs_)) / c) + 1, int((max(ys_) - min(ys_)) / c) + 1

    def quad(i, j):
        q = [vert(i, j), vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1)]
        x = sum(p[0] for p in q) / 4
        y = sum(p[1] for p in q) / 4
        if not inside(x, y) or not allowed(x, y) or on_trail(x, y, 0.62) or not all(far(p[0], p[1], 2.05) for p in q):
            return None
        return x, y, q

    for i in range(ni):
        for j in range(nj):
            r = quad(i, j)
            if r and band(r[0], r[1])[1] <= 0.8:
                cells[(i, j)] = (r[0], r[1], band(r[0], r[1])[0], r[2])
    NB = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
    for (i, j), (x, y, n_, q) in cells.items():
        col = CARPET[BAND[n_ % len(BAND)]]
        edge = any((i + a, j + b) not in cells for a, b in NB)
        uv = [(p[0] / 1.2, p[1] / 1.2) for p in q]
        cm.poly(q, (thin if edge else carpet)[col], uv)
    # 花块外面再撒一圈更稀的，和草混在一起
    ring = set((i + a, j + b) for i, j in cells for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) - set(cells)
    for i, j in (() if lo else sorted(ring)):
        r = quad(i, j)
        if not r or random.Random(i * 37 + j * 911).random() < 0.45:
            continue
        x, y, q = r
        low = [(p[0], p[1], GT + height(p[0], p[1]) + 0.022) for p in q]
        uv = [(p[0] / 1.2 + 0.5, p[1] / 1.2 + 0.5) for p in q]
        cm.poly(low, thin[CARPET[BAND[band(x, y)[0] % len(BAND)]]], uv)
    kit.tag(cm.build("PLAY_花毯"), float_ok=True, label_zh="花海", x_ground=True)
    if not lo:          # 花带边缘：几丛小花探出去
        for (i, j), (x, y, n_, q) in cells.items():
            for di, dj, a_, b_ in ((0, -1, 0, 1), (1, 0, 1, 2), (0, 1, 2, 3), (-1, 0, 3, 0)):
                if (i + di, j + dj) in cells or rnd.random() < 0.72:
                    continue
                t_ = rnd.uniform(0.2, 0.8)
                ex = q[a_][0] + (q[b_][0] - q[a_][0]) * t_ + di * rnd.uniform(0.0, 0.35)
                ey = q[a_][1] + (q[b_][1] - q[a_][1]) * t_ + dj * rnd.uniform(0.0, 0.35)
                if not on_trail(ex, ey, 0.6):
                    sea.put(BAND[n_ % len(BAND)], ex, ey, GT + height(ex, ey) - 0.05, rnd.uniform(0.3, 0.5))
    # 土路本身
    soil = P.paint("#A98A63", 0.95, key="花间土")
    pm = P.MB()
    for f_ in TRAILS:
        prev = None
        x = -104.0
        while x <= -50.0:
            y = f_(x)
            dy = (f_(x + 0.1) - f_(x - 0.1)) / 0.2
            k = 0.36 / math.hypot(1.0, dy)
            w = 1.0 + 0.22 * math.sin(x * 2.3)
            ok = inside(x, y) and allowed(x, y) and far(x, y, 0.0)
            cur = [(x + dy * k * w, y - k * w), (x - dy * k * w, y + k * w)] if ok else None
            if prev and cur:
                q = [prev[0], cur[0], cur[1], prev[1]]
                pm.poly([(a_, b_, GT + height(a_, b_) + 0.012) for a_, b_ in q], soil, [(a_, b_) for a_, b_ in q])
            prev = cur
            x += 1.6 if lo else 0.8
    kit.tag(pm.build("PLAY_花间土路"), float_ok=True, label_zh="花间小土路", x_ground=True, role="floor")
    spots = kit.scatter_points(fence_poly, 3.0 if lo else 1.36, seed=13, margin=0.7)
    for x, y in spots:
        x += rnd.uniform(-0.35, 0.35)
        y += rnd.uniform(-0.35, 0.35)
        n_, f = band(x, y)
        if f > 0.84 or not allowed(x, y) or on_trail(x, y, 0.8):
            continue
        kind = BAND[n_ % len(BAND)]
        sea.put(kind, x, y, GT + height(x, y) - 0.03, rnd.choice((0.5, 0.65, 0.8, 1.0, 1.25)))
    # 轨道外圈到外围栏的窄边也铺花
    for y in [v * (2.6 if lo else 1.25) for v in range(-80, -18)]:
        if -99 < y < -48:
            fl.put(SIDE[int(abs(y) // 4) % 8], -110.6 + rnd.uniform(-0.3, 0.3), y, GT, 0.85)
    for x in [v * (2.6 if lo else 1.25) for v in range(-88, -34)]:
        if -110 < x < -44:
            fl.put(SIDE[int(abs(x) // 4) % 8], x, -99.0 + rnd.uniform(-0.15, 0.15), GT, 0.7)
    # ---- 绿雕、风车、城堡
    for kind, x, y, yaw in (("rabbit", -73.0, -37.2, 0.35), ("elephant", -73.5, -66.5, 0.5), ("bear", -54.6, -47.0, 0.4)):
        if far(x, y, 4.2):
            topiary(kind, x, y, yaw, lo)
            for i in range(10 if not lo else 5):
                a = TAU * i / (10 if not lo else 5)
                fl.put("daisy_w" if i % 2 else "rose", x + 1.25 * math.cos(a), y + 1.25 * math.sin(a),
                       GT + height(x + 1.25 * math.cos(a), y + 1.25 * math.sin(a)) - 0.03, 0.7)
    i = 0
    for x, y, yaw, col in ((-52.5, -55.5, 0.0, "#2F6FB8"), (-77.0, -43.0, 0.0, "#B81F35"), (-100.0, -58.0, 0.0, "#2F6FB8"),
                           (-57.0, -84.0, math.pi / 2, "#B81F35"), (-102.0, -38.0, 0.0, "#B81F35")):
        if far(x, y, 4.2):
            i += 1
            windmill(i, x, y, yaw, lo, col)
    if far(-88.0, -80.0, 5.9):
        mini_castle(-88.0, -80.0, lo)
    # ---- 树：北边一排当背景，西边一排，圈里几棵
    srcs = {}
    cells = ["tree", "blossom", "leafball", "blossom"]
    tree_spots = [(x, -9.8, 0.82) for x in (-108.5, -97.5, -78.5, -70.0, -59.0, -46.8)]
    tree_spots += [(-75.0, -9.8, 0.9), (-90.0, -10.0, 0.95), (-109.5, -28.0, 1.0), (-108.0, -37.0, 1.15),
                   (-99.0, -40.0, 1.1), (-91.0, -35.0, 0.95), (-44.0, -34.0, 0.8), (-43.8, -96.0, 0.85)]
    for x, y in ((-55.0, -63.0), (-52.0, -78.0), (-97.0, -90.0), (-66.0, -54.0), (-100.0, -76.0), (-80.0, -90.0),
                 (-79.0, -54.0)):
        if far(x, y, 3.8):
            tree_spots.append((x, y, 1.05))
    for i, (x, y, s) in enumerate(tree_spots):
        cell = cells[i % 4]
        if cell not in srcs:
            o = tree_src("PLAY_树_" + cell, cell, lo, len(srcs) + 2)
            srcs[cell] = o
            o.location = (x, y, GT)
            o.scale = (s, s, s)
        else:
            kit.dup(srcs[cell], (x, y, GT), rot_deg=(i * 67) % 360, scale=s)
    # 北边和西边一排高树，给游乐场当背景（真游乐园后面总有大树）
    tall = tall_src(lo)
    back = [(-108.3, -10.4, 1.42), (-100.6, -10.5, 1.55), (-94.6, -10.3, 1.36), (-86.2, -10.5, 1.55),
            (-83.0, -10.3, 1.3), (-72.0, -10.5, 1.45), (-56.2, -10.4, 1.5), (-51.0, -10.3, 1.34),
            (-109.4, -19.5, 1.45), (-109.4, -45.0, 1.5)]
    if not lo:
        back += [(-109.4, -55.0, 1.35), (-109.4, -66.0, 1.55), (-109.4, -86.0, 1.4), (-109.4, -96.0, 1.5)]
    used = []
    for i, (x, y, s) in enumerate(back):
        if not far(x, y, 2.0 + 1.55 * s):
            continue
        if used:
            kit.dup(tall, (x, y, GT), rot_deg=(i * 97) % 360, scale=s)
        else:
            tall.location = (x, y, GT)
            tall.scale = (s, s, s)
        used.append((x, y))
    tree_spots += [(x, y, 1.0) for x, y in used]
    P.collider("PLAY_碰撞_大树干", [((x, y, 1.2), (0.45, 0.45, 2.4), 0.0) for x, y in used])
    pit = P.paint("#4A3220", 0.95, key="花土2")
    for x, y in ((-109.5, -28.0), (-99.0, -40.0)):
        d = kit.cylinder(1.3, 0.014, (x, y, GT + 0.002), None, pit, "PLAY_树池树皮", segments=20)
        kit.tag(d, role="floor")
    fl.n += sea.n
    return dict(clumps=fl.n, mounds=len(mounds), trees=len(tree_spots))

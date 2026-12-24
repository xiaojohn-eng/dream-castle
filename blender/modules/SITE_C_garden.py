# -*- coding: utf-8 -*-
"""SITE_C 第三版的花园部分：花丛、树、小品。由 SITE_C.py 调用。
出图（高精）放真花瓣的成片网格实例；网页放花/树贴图薄片（按分区合并成几个物体）。"""
import math
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

import kit
import mat
import SITE_C_flora as F

E = None                      # SITE_C.py 的模块（setup 时传入）
RNG = random.Random(5)
PATCH = {}                    # 名 -> (网格, 半径, 网页薄片[(格,dx,dy,dz,宽)])
TREE = {}                     # 名 -> (网格, 原高, 标签, 网页格号)
CARDS = {}                    # 分区 -> [(格,x,y,z,w,h,rot,档)]
TCARDS = {}                   # 树种 -> [(格,x,y,z,w,h,rot,档)]
COUNT = dict(patch=0, tree=0)
NEED = {}                     # 网页卡片计数（手机隔张取用）

TREE_TOP = 11.8
# 全景点（x, y, 主视方向；0=+y，90=+x）
PANO = [(0, 31, 180), (60, 55, 348.1), (-30, 32, 91.9), (84, 55, 270), (106, 55, 270), (100, 110, 204.8),
        (60, 55, 348.1)]
BUSY = []                     # 已占地：("r", x0,y0,x1,y1) 或 ("c", x,y,r)


def setup(env):
    global E
    E = env


def pano_ok(x, y, r=0.3, h=0.5):
    for px, py, hd in PANO:
        d = math.hypot(x - px, y - py)
        if d < 0.8 + r:
            return False
        if h > 1.2 and d < 3.0 + r:
            a = math.degrees(math.atan2(x - px, y - py))
            if abs((a - hd + 180) % 360 - 180) < 55:
                return False
    return True


def busy(x, y, r=0.0):
    for b in BUSY:
        if b[0] == "r":
            if b[1] - r < x < b[3] + r and b[2] - r < y < b[4] + r:
                return True
        elif math.hypot(x - b[1], y - b[2]) < b[3] + r:
            return True
    return False


def ok(x, y, r=0.4, h=0.5, path=True, taken=True):
    if not E.in_zone_r(x, y, r):
        return False
    if path and E.near_path(x, y, r * 0.7):
        return False
    if taken and busy(x, y, r * 0.5):
        return False
    return pano_ok(x, y, r, h)


# =========================================================================== 花丛网格
def _patch(name, picks, n, R, seed, smin=0.85, smax=1.15, ncard=3, cscale=1.25):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        a = i * 2.39996 + rng.uniform(-0.35, 0.35)
        r = R * math.sqrt((i + 0.45) / n)
        sp, cw = picks[i % len(picks)]
        items.append((sp, cw, math.cos(a) * r, math.sin(a) * r, rng.uniform(smin, smax)))
    me = F.patch_mesh("SITE_C_花丛_" + name, items, seed)
    cards = []
    step = max(1, len(items) // ncard)
    for it in items[::step][:ncard]:
        idx = F.card_index(it[0], it[1])
        cards.append((idx, it[2] * 1.05, it[3] * 1.05, F.CARD_CELLS[idx][2] * it[4] * cscale))
    PATCH[name] = (me, R, cards)


def _meadow(name, seed, R, grass_n, flowers, cells):
    me = F.meadow_mesh("SITE_C_花丛_" + name, seed, R, grass_n, flowers)
    rng = random.Random(seed)
    cards = [(c, rng.uniform(-R, R) * 0.45, rng.uniform(-R, R) * 0.45, s) for c, s in cells]
    PATCH[name] = (me, R, cards)


def _leaves(name, seed, kind):
    """垫底的叶丛：真花境大半是叶子，花只是一团团颜色。0 深绿宽叶 1 浅绿 2 灰绿 3 紫铜叶。"""
    rng = random.Random(seed)
    g = F.G()
    a0, a1 = [(F.GREEN, F.GREEN_D), (F.GREEN_L, F.GREEN), (F.GREEN_G, F.lin("#5E7A62")),
              (F.lin("#5A3540"), F.lin("#3F5A2C"))][kind]
    for i in range(5):
        a = i * 2.39996
        r = 0.55 * math.sqrt((i + 0.4) / 5)
        o = (math.cos(a) * r, math.sin(a) * r, 0.0)
        F.foliage(g, o, rng, 70, 0.3, 0.13, 0.15, 0.13, 0.085, F.mix(a0, a1, rng.random()), 0.45)
        if i % 2 == 0:
            F.sp_grass(g, (o[0] + 0.15, o[1], 0.0), rng, s=rng.uniform(0.55, 0.85), n=20)
    PATCH[name] = (g.mesh("SITE_C_花丛_" + name, F.mats()), 0.6, [("T15", 0.0, 0.0, 1.5)])


BANDS = [  # 长境颜色一段一段地变：后(高) / 中 / 前(低)
    ([("fox", "玫红"), ("delph", "白"), ("fox", "奶白")], [("peony", "粉"), ("rose", "粉"), ("cone", "玫红")],
     [("geranium", "玫红"), ("froth", "白"), ("tulip", "粉")]),
    ([("delph", "蓝"), ("delph", "紫"), ("delph", "蓝")], [("allium", "紫"), ("lupin", "紫"), ("daisy", "白")],
     [("lavender", "紫"), ("geranium", "淡紫"), ("froth", "白")]),
    ([("plume", ""), ("lupin", "黄"), ("lupin", "黄")], [("cone", "黄"), ("daisy", "黄"), ("rose", "杏")],
     [("froth", "黄"), ("tulip", "黄"), ("daisy", "黄")]),
    ([("fox", "奶白"), ("delph", "白"), ("fox", "玫红")], [("rose", "红"), ("cone", "玫红"), ("daisy", "白")],
     [("tulip", "红"), ("froth", "白"), ("poppy", "红")]),
]


def make_patches():
    for b, (back, mid, front) in enumerate(BANDS):
        for v in range(2):
            s = 300 + b * 10 + v
            _patch("长境后_%d_%d" % (b, v), back, 5, 0.62, s, 0.9, 1.12)
            _patch("长境中_%d_%d" % (b, v), mid, 5, 0.62, s + 3, 0.9, 1.1)
            _patch("长境前_%d_%d" % (b, v), front, 7, 0.6, s + 6, 0.85, 1.05)
    for v in range(4):
        _leaves("叶丛_%d" % v, 350 + v, v)
    for i, cw in enumerate(("红", "粉", "奶白", "杏")):
        for v in range(2):
            _patch("玫瑰_%d_%d" % (i, v), [("rose", cw)], 4, 0.55, 400 + i * 5 + v, 0.9, 1.15)
    for v in range(3):
        _patch("薰衣草_%d" % v, [("lavender", "紫")], 6, 0.55, 430 + v, 0.85, 1.15)
        _patch("蓝铃_%d" % v, [("bluebell", "蓝")], 14, 0.95, 440 + v, 0.8, 1.2, ncard=3, cscale=1.0)
        _patch("蕨_%d" % v, [("fern", ""), ("fern", ""), ("bluebell", "蓝")], 6, 0.9, 450 + v, 0.8, 1.2)
        _patch("郁金香_%d" % v, [("tulip", ("红", "黄", "粉")[v])], 8, 0.55, 460 + v, 0.85, 1.1)
    mf = [[("daisy", "白", 4), ("poppy", "红", 2), ("daisy", "黄", 2)],
          [("poppy", "蓝", 4), ("daisy", "白", 3), ("daisy", "黄", 2)],
          [("poppy", "红", 4), ("poppy", "蓝", 2), ("daisy", "白", 2)],
          [("daisy", "黄", 5), ("daisy", "白", 3)],
          [("daisy", "白", 2), ("daisy", "黄", 1)],
          [("poppy", "红", 1), ("daisy", "白", 5), ("poppy", "蓝", 3)]]
    cc = [(9, 0.75), (14, 0.75), (14, 0.75), (8, 0.7), (9, 0.6), (4, 0.6)]
    for v, fl in enumerate(mf):
        _meadow("草甸_%d" % v, 500 + v, 1.25, 16, fl, [cc[v], ("T13", 1.0)])


_ICOLL = {}


def inst(name, me, loc, rot=0.0, scale=1.0, coll=None, **tags):
    """合集实例（空物体）：出图和网格实例一样，细草脚本不把它展开成网格，显卡机内存省一大截。"""
    c = _ICOLL.get(me.name)
    if c is None:
        c = bpy.data.collections.new("SITE_C_库_" + me.name)
        c.objects.link(bpy.data.objects.new(me.name + "_源", me))
        _ICOLL[me.name] = c
    o = bpy.data.objects.new(name, None)
    o.instance_type, o.instance_collection = "COLLECTION", c
    o.empty_display_size = 0.2
    o.location, o.scale = loc, (scale, scale, scale)
    o.rotation_euler = (0, 0, math.radians(rot))
    kit._coll(coll).objects.link(o)
    if tags:
        kit.tag(o, **tags)
    return o


def place(name, x, y, z=0.0, rot=None, scale=1.0, zone="其他", label="花丛"):
    me, R, cards = PATCH[name]
    rot = RNG.uniform(0, 360) if rot is None else rot
    inst("SITE_C_花丛", me, (x, y, z), rot, scale, E.CUR["sc"], label_zh=label)
    COUNT["patch"] += 1
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    lst = CARDS.setdefault(zone, [])
    for k, (cell, dx, dy, size) in enumerate(cards):
        n = NEED.get(zone, 0)
        NEED[zone] = n + 1
        if isinstance(cell, str):                      # 树图集里的草丛格
            t = TCARDS.setdefault("草丛", [])
            t.append((int(cell[1:]), x + (dx * c - dy * s) * scale, y + (dx * s + dy * c) * scale, z - 0.04,
                      size * scale, size * scale * 0.75, RNG.uniform(0, 6.28), n % 6))
            continue
        lst.append((cell, x + (dx * c - dy * s) * scale, y + (dx * s + dy * c) * scale, z - 0.03, size * scale,
                    size * scale, RNG.uniform(0, 6.28), n % 6))


def card(zone, cell, x, y, z, w, h=None, rot=None, tree=False):
    n = NEED.get(zone, 0)
    NEED[zone] = n + 1
    d = TCARDS if tree else CARDS
    d.setdefault(zone, []).append((cell, x, y, z, w, h or w, RNG.uniform(0, 6.28) if rot is None else rot, n % 6))


# =========================================================================== 树
TCELL = dict(oak=0, ash=1, oak_m=2, birch=3, sakura=4, cypress=5, spruce=6, willow=7, maple=8, apple=9, pear=9)
C_VINE_R, C_VINE_P, C_WIST, C_TUFT, C_BELL, C_FERN = 10, 11, 12, 13, 14, 15
TFRAME = {}
TLABEL = dict(oak="大橡树", ash="椴树", oak_m="橡树", birch="白桦", sakura="樱花树", cypress="柏树", spruce="云杉",
              willow="垂柳", maple="红枫", apple="苹果树", pear="梨树")


def _tint_copy(me, name, rgb):
    m2 = me.copy()
    m2.name = name
    for i, m in enumerate(m2.materials):
        if m is None:
            continue
        nm = m.name.lower()
        if "bark" in nm or "trunk" in nm or "树皮" in m.name:
            continue
        m2.materials[i] = E.tinted(m, name + "_叶%d" % i, rgb)
    return m2


def make_trees():
    am = E.asset_mesh
    bark = mat.get("树皮")
    TREE["oak"] = am("tree_oak_large")
    TREE["ash"] = am("tree_ash_large")
    TREE["oak_m"] = am("tree_oak_medium")
    TREE["cypress"] = am("tree_cypress")
    TREE["sakura"] = am("tree_sakura")
    TREE["birch"] = E.TREE_HI["birch"]
    TREE["apple"] = E.TREE_HI["apple"]
    TREE["pear"] = E.TREE_HI["pear"]
    TREE["spruce"] = F.spruce_mesh("SITE_C_云杉", 3, 9.0, bark)
    TREE["willow"] = F.willow_mesh("SITE_C_垂柳", 4, 8.0, bark)
    TREE["maple"] = _tint_copy(TREE["oak_m"], "SITE_C_红枫", (1.55, 0.28, 0.30))
    for k, me in list(TREE.items()):
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        H = float(co[:, 2].max())
        W = 2.0 * float(np.percentile(np.hypot(co[:, 0], co[:, 1]), 99.5))
        TREE[k] = (me, H, W)


def put_tree(kind, x, y, z, coll_hi, label=None, scale=1.0, web=True, rot=None):
    me, H, W = TREE[kind]
    scale = min(scale, (TREE_TOP - z) / H)
    for _ in range(8):
        if E.in_zone_r(x, y, W * scale * 0.47) or not E.in_zone_r(x, y, 0.5):
            break
        scale *= 0.9
    rot = RNG.uniform(0, 360) if rot is None else rot
    o = E.mesh_obj("SITE_C_树_" + kind, me, (x, y, z), rot, scale, coll_hi, label_zh=label or TLABEL[kind])
    kit.tag(o, role="tree")
    COUNT["tree"] += 1
    if web:
        WTREES.setdefault(kind, []).append((x, y, z, scale, math.radians(rot)))
        fr = max(H, W) * 1.04
        card(kind, TCELL[kind], x, y, z - 0.03, fr * scale, fr * scale, rot=math.radians(rot), tree=True)
    return o


# =========================================================================== 长廊藤本玫瑰、紫藤
ARCH_SPAN, ARCH_H = 3.6, 2.6


def arch_path(cx, cy, step=None):
    path = [(cx - ARCH_SPAN / 2, cy, 0.0), (cx - ARCH_SPAN / 2, cy, ARCH_H - ARCH_SPAN / 2)]
    for k in range(1, 16):
        a = math.pi - math.pi * k / 16
        path.append((cx + ARCH_SPAN / 2 * math.cos(a), cy, ARCH_H - ARCH_SPAN / 2 + ARCH_SPAN / 2 * math.sin(a)))
    path += [(cx + ARCH_SPAN / 2, cy, ARCH_H - ARCH_SPAN / 2), (cx + ARCH_SPAN / 2, cy, 0.0)]
    pts = [Vector(p) for p in path]
    if not step:
        return pts
    out = []
    for a, b in zip(pts, pts[1:]):
        n = max(1, int((b - a).length / step))
        for k in range(n):
            out.append(a.lerp(b, k / n))
    out.append(pts[-1])
    return out


def _vine_mesh(name, cw, seed, path, nleaf, nbloom, spread=(0.2, 0.3, 0.2), down=0.0):
    rng = random.Random(seed)
    g = F.G()
    dark, mid = F.GREEN_D, F.GREEN
    L = len(path)
    for p in path:
        for _ in range(nleaf):
            q = p + Vector((rng.uniform(-1, 1) * spread[0], rng.uniform(-1, 1) * spread[1],
                            rng.uniform(-1, 1) * spread[2]))
            d = Vector((rng.uniform(-1, 1), rng.uniform(-0.3, 0.3), rng.uniform(-1, 1))).normalized()
            nm = Vector((rng.uniform(-0.6, 0.6), rng.choice((-1.0, 1.0)), rng.uniform(-0.1, 0.9)))   # 叶面朝走廊，平躺会看不见
            F.leaf(g, q, d, nm, rng.uniform(0.11, 0.16), rng.uniform(0.07, 0.095), 0.2,
                   F.mix(dark, mid, rng.random()), rng, nl=2)
    for i, p in enumerate(path):
        for _ in range(nbloom):
            off = Vector((rng.uniform(-1, 1) * spread[0] * 1.1, rng.uniform(-1, 1) * spread[1] * 1.15,
                          rng.uniform(-1, 1) * spread[2]))
            q = p + off
            axis = Vector((off.x, off.y * 2.0, off.z * 0.6 + 0.25))
            axis = axis.normalized() if axis.length > 1e-3 else F.UP
            F.bloom_rose(g, q, axis, rng.uniform(0.04, 0.062), cw, rng)
    return g.mesh(name, F.mats())


def make_vines():
    pts = [p for p in arch_path(0, 0, 0.11) if p.z > 0.45]
    PATCH["藤_红"] = _vine_mesh("SITE_C_藤本玫瑰_红", "红", 61, pts, 14, 2, (0.22, 0.3, 0.19))
    PATCH["藤_粉"] = _vine_mesh("SITE_C_藤本玫瑰_粉", "粉", 62, pts, 14, 2, (0.22, 0.3, 0.19))


def rose_arch(coll, coll_hi, cy, k):
    """铁架两根管 + 脚下石灰岩花箱 + 满藤玫瑰。"""
    cx = 0.0
    path = arch_path(cx, cy)
    tube = [(0.022 * math.cos(2 * math.pi * i / 8), 0.022 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    for dy in (-0.15, 0.15):
        o = kit.sweep([(p.x, p.y + dy, p.z) for p in path], tube, mat="铸铁_黑", name="SITE_C_玫瑰拱门铁架", coll=coll)
        kit.tag(o, role="railing", label_zh="玫瑰拱门")
    for sx in (-1, 1):
        x = cx + sx * ARCH_SPAN / 2
        b = kit.box((0.62, 0.72, 0.43), (x, cy, 0.0), None, "石灰岩_光面", "SITE_C_玫瑰拱花箱", coll, anchor="bottom")
        kit.tag(b, label_zh="玫瑰拱花箱", collide=True)
        s_ = kit.box((0.54, 0.64, 0.02), (x, cy, 0.43), None, "树皮覆盖土", "SITE_C_玫瑰拱箱土", coll, anchor="bottom")
        kit.tag(s_, float_ok=True)
    cw = "红" if k % 2 == 0 else "粉"
    for dy, ang, sc in ((0.0, 0, 1.0), (0.08, 180, 1.0), (-0.08, 0, 1.035)):     # 高精藤叠三层才算"满藤"
        o = E.mesh_obj("SITE_C_藤本玫瑰", PATCH["藤_" + cw], (cx, cy + dy, 0.0), ang, sc, coll_hi,
                       label_zh="藤本玫瑰", float_ok=True)
    for i, p in enumerate(arch_path(cx, cy, 0.34)):
        if p.z < 0.35:
            continue
        card("玫瑰长廊", C_VINE_R if (k + i // 6) % 2 == 0 else C_VINE_P, p.x, p.y + (0.1 if i % 2 else -0.1),
             p.z - 0.4, 0.82, rot=(0.25 if i % 2 else 1.82), tree=True)
    return o


def raceme_mesh(name, seed):
    """一挂紫藤（顶在 z 0.9，最低 0.15）。"""
    rng = random.Random(seed)
    g = F.G()
    cols = (F.lin("#8E6CC0"), F.lin("#B79BDC"), F.lin("#6F4FA8"), F.lin("#D9CBEE"))
    for _ in range(40):
        d = F.rdir(rng, -0.2, 0.5)
        p = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.9 - rng.uniform(0, 0.08)))
        F.leaf(g, p, d, F.UP, 0.16, 0.06, 0.3, F.mix(F.GREEN, F.GREEN_L, rng.random()), rng, nl=2)
    for _ in range(9):
        x, y = rng.uniform(-0.28, 0.28), rng.uniform(-0.28, 0.28)
        L = rng.uniform(0.38, 0.72)
        top = 0.87
        F.stem(g, Vector((x, y, top)), Vector((x, y, top - L * 0.6)), 0.003, F.STEM, segs=2)
        n = int(L / 0.017)
        for i in range(n):
            t = i / n
            R = 0.062 * (1 - t) + 0.012
            c = F.mix(cols[(i // 3) % 3], cols[3], max(0, 0.6 - t * 1.6))
            for j in range(4):
                a = rng.uniform(0, 6.28)
                rad = Vector((math.cos(a), math.sin(a), 0))
                q = Vector((x, y, top - L * t + rng.uniform(-0.022, 0.022)))
                F.petal(g, q + rad * R * rng.uniform(0.2, 0.9), rad * 0.6 - F.UP * rng.uniform(0.3, 1.0), rad + F.UP,
                        R * rng.uniform(0.45, 0.7), R * 0.5, 0.45, 0.7, c, F.mix(c, cols[3], 0.4), rng, nl=2)
    return g.mesh(name, F.mats())


# =========================================================================== 网页树冠：叶簇薄片一层套一层
LCELL = dict(oak=0, oak_m=0, ash=1, birch=2, sakura=3, spruce=4, cypress=4, willow=5, maple=6, apple=7, pear=7)
# 冠心高度比、横半径(占冠幅)、竖半径比、叶簇大小比、张数
CROWN = dict(oak=(0.66, 0.43, 0.27, 0.16, 78), oak_m=(0.66, 0.43, 0.27, 0.18, 70), ash=(0.66, 0.42, 0.29, 0.15, 72),
             birch=(0.66, 0.40, 0.30, 0.13, 60), sakura=(0.66, 0.45, 0.24, 0.21, 70), spruce=(0.55, 0.46, 0.45, 0.16, 66),
             cypress=(0.55, 0.46, 0.44, 0.13, 40), willow=(0.68, 0.45, 0.22, 0.19, 70), maple=(0.66, 0.43, 0.27, 0.18, 70),
             apple=(0.63, 0.43, 0.28, 0.21, 56), pear=(0.63, 0.43, 0.28, 0.21, 56))
WTREES = {}                   # 树种 -> [(x,y,z,缩放,转角)]
HEDGE_TOPS = []               # 迷宫绿篱段 (a, b, 高, 宽)：网页顶上铺叶簇


def hedge_top_mesh(m_leaf, mobile):
    rng = random.Random(9)
    u0, u1, v0, v1 = 0.001, 0.249, 0.502, 0.998        # 叶簇图集第 0 格
    verts, faces, uvs = [], [], []
    for a, b, h, w in HEDGE_TOPS:
        a, b = Vector(a), Vector(b)
        n = 1 if mobile else 4
        for i in range(n):
            p = a.lerp(b, (i + 0.5) / n)
            r = rng.uniform(0, 6.28)
            s = w * (1.75 if mobile else 1.3) / 2
            u = Vector((math.cos(r), math.sin(r))) * s
            v = Vector((-u.y, u.x))
            z = h + 0.035 + rng.uniform(-0.015, 0.03)
            tilt = rng.uniform(-0.06, 0.06)
            q = len(verts)
            verts += [(p.x - u.x - v.x, p.y - u.y - v.y, z - tilt), (p.x + u.x - v.x, p.y + u.y - v.y, z),
                      (p.x + u.x + v.x, p.y + u.y + v.y, z + tilt), (p.x - u.x + v.x, p.y - u.y + v.y, z)]
            faces.append((q, q + 1, q + 2, q + 3))
            uvs += [u0, v0, u1, v0, u1, v1, u0, v1]
    me = bpy.data.meshes.new("SITE_C_网页绿篱叶")
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array(uvs, np.float32))
    me.materials.append(m_leaf)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.update()
    me.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(verts))
    return me


def _cluster(name, seed, cols, L, W, n, extra=None):
    """一簇叶子（朝 -y 看，约 1×1 m），叶间留缝。"""
    rng = random.Random(seed)
    g = F.G()
    for i in range(9):
        a = rng.uniform(0, 6.28)
        F.stem(g, Vector((0, 0, 0.5)), Vector((0.42 * math.cos(a), 0, 0.5 + 0.42 * math.sin(a))), 0.008,
               F.lin("#4A3826"), sides=3, segs=2)
    for i in range(n):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.44
        p = Vector((r * math.cos(a), rng.uniform(-0.1, 0.1), 0.5 + r * math.sin(a)))
        d = Vector((math.cos(a) + rng.uniform(-0.8, 0.8), rng.uniform(-0.4, 0.2), math.sin(a) + rng.uniform(-0.8, 0.8)))
        col = F.mix(cols[0], cols[1], rng.random())
        F.leaf(g, p, d, Vector((0, -1, 0.3)), L * rng.uniform(0.75, 1.2), W * rng.uniform(0.8, 1.2), 0.15, col, rng, nl=3)
    if extra:
        extra(g, rng)
    return g.mesh(name, F.mats())


def _willow_cluster(name, seed):
    rng = random.Random(seed)
    g = F.G()
    for i in range(22):
        x = rng.uniform(-0.42, 0.42)
        top, bot = rng.uniform(0.82, 0.98), rng.uniform(0.02, 0.4)
        F.stem(g, Vector((x, 0, top)), Vector((x + rng.uniform(-0.05, 0.05), 0, bot)), 0.003, F.lin("#8A8B3A"), segs=3)
        col = F.mix(F.lin("#6C9632"), F.lin("#B4C858"), rng.random())
        z = top
        while z > bot:
            F.leaf(g, Vector((x + rng.uniform(-0.02, 0.02), 0, z)), Vector((rng.uniform(-0.7, 0.7), -0.1, -1)),
                   Vector((0, -1, 0)), 0.12, 0.026, 0.1, col, rng, nl=2)
            z -= 0.035
    return g.mesh(name, F.mats())


def _dots(cols, n, r):
    def f(g, rng):
        for i in range(n):
            a, rr = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.4
            c = Vector((rr * math.cos(a), -0.12, 0.5 + rr * math.sin(a)))
            F.floret(g, c, Vector((0, -1, 0.2)), r * rng.uniform(0.8, 1.2), rng.choice(cols), F.lin("#8A1E2A"), rng)
    return f


def _fruit(g, rng):
    bm = []
    for i in range(7):
        a, rr = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.34
        c = Vector((rr * math.cos(a), -0.14, 0.5 + rr * math.sin(a)))
        F.dome(g, c, Vector((0, -1, 0.15)), 0.035, 0.03, F.lin("#B3241C"), rng, sides=8)


def leaf_cells():
    lin = F.lin
    return [
        _cluster("lc_oak", 11, (lin("#35601F"), lin("#6C9436")), 0.13, 0.08, 210),
        _cluster("lc_ash", 12, (lin("#3E6B2C"), lin("#7DA046")), 0.14, 0.05, 260),
        _cluster("lc_birch", 13, (lin("#5E8B2E"), lin("#9CBF4C")), 0.085, 0.062, 300),
        _cluster("lc_sakura", 14, (lin("#6E8A44"), lin("#8FA85A")), 0.07, 0.04, 70,
                 _dots([lin("#F6C9D8"), lin("#FBE3EC"), lin("#F0AFC6")], 150, 0.04)),
        _cluster("lc_spruce", 15, (lin("#1C4022"), lin("#4A7C48")), 0.17, 0.022, 520),
        _willow_cluster("lc_willow", 16),
        _cluster("lc_maple", 17, (lin("#6E1418"), lin("#B73A24")), 0.12, 0.09, 220),
        _cluster("lc_apple", 18, (lin("#3C6A24"), lin("#77A03C")), 0.11, 0.07, 230, _fruit),
    ]


def _trunk(bm, uvl, c, H, r0, hc):
    def tube(a, b, ra, rb, n):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        L = (b - a).length
        ring = [[bm.verts.new(p + (u * math.cos(6.2832 * i / n) + v * math.sin(6.2832 * i / n)) * r)
                 for i in range(n)] for p, r in ((a, ra), (b, rb))]
        for i in range(n):
            f = bm.faces.new((ring[0][i], ring[0][(i + 1) % n], ring[1][(i + 1) % n], ring[1][i]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))):
                lp[uvl].uv = (uv[0] * 6.2832 * ra / n, uv[1] * L)
    top = Vector(c) + Vector((0, 0, H * (hc - 0.12)))
    tube(c, top, r0, r0 * 0.6, 7)
    for k in range(3):
        a = k * 2.1 + 0.4
        tip = Vector(c) + Vector((math.cos(a) * H * 0.16, math.sin(a) * H * 0.16, H * (hc + 0.08)))
        tube(top - Vector((0, 0, H * 0.06)), tip, r0 * 0.45, r0 * 0.12, 4)


def crown_trees(kind, items, m_leaf, m_bark, m_birch):
    """一个树种的所有树合成一个网格：树干（树皮贴图）+ 叶簇薄片里外两层。"""
    rng = random.Random(len(kind) * 17)
    me0, H0, W0 = TREE[kind]
    hc, rxk, rzk, csk, K = CROWN[kind]
    cell = LCELL[kind]
    r, c = divmod(cell, 4)
    u0, u1, v0, v1 = (c + 0.004) / 4, (c + 0.996) / 4, (1 - r + 0.004) / 2, (2 - r - 0.004) / 2
    verts, faces, uvs, nors = [], [], [], []
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for (x, y, z, sc, rot) in items:
        H, W = H0 * sc, W0 * sc
        rx, rz, cs = W * rxk, H * rzk, H * csk
        cz = z + H * hc
        _trunk(bm, uvl, (x, y, z - 0.05), H, max(0.09, H * 0.028), hc if kind != "spruce" else 0.8)
        for i in range(K):
            inner = i % 4 == 3
            a = i * 2.39996 + rot
            t = 1.0 - 2.0 * ((i + 0.5) / K)
            ring = math.sqrt(max(0.0, 1 - t * t))
            k = 0.55 if inner else rng.uniform(0.86, 1.05)
            if kind in ("spruce", "cypress"):
                zz = (i + 0.5) / K
                rr = rx * ((1 - zz) * 0.95 + 0.08 if kind == "spruce" else math.sin(math.pi * min(0.95, zz * 0.85 + 0.1)))
                d = Vector((math.cos(a), math.sin(a), 0.0))
                p = Vector((x, y, z + H * (0.14 + 0.84 * zz))) + d * rr * (0.45 if inner else 0.82)
                n = (d + Vector((0, 0, 0.9))).normalized()
                size = cs * (1.25 - 0.55 * zz)
            else:
                d = Vector((math.cos(a) * ring, math.sin(a) * ring, t))
                p = Vector((x + d.x * rx * k, y + d.y * rx * k, cz + d.z * rz * k))
                n = (d + Vector((rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(-.2, .7)))).normalized()
                size = cs * rng.uniform(0.8, 1.2)
            u = n.orthogonal().normalized()
            v = n.cross(u)
            roll = rng.uniform(0, 6.28)
            u, v = u * math.cos(roll) + v * math.sin(roll), v * math.cos(roll) - u * math.sin(roll)
            if kind == "willow" and i % 2 == 0:       # 垂条：竖着挂
                d2 = Vector((math.cos(a), math.sin(a), 0.0))
                u, v = d2.cross(Vector((0, 0, 1))), Vector((0, 0, 1))
                p = Vector((x, y, cz - H * 0.14)) + d2 * rx * rng.uniform(0.55, 1.0)
                size = H * 0.3
            h = size / 2
            if not E.in_zone_r(p.x, p.y, h * 1.2):
                continue
            q0 = len(verts)
            verts += [p - u * h - v * h, p + u * h - v * h, p + u * h + v * h, p - u * h + v * h]
            faces.append((q0, q0 + 1, q0 + 2, q0 + 3))
            uvs += [u0, v0, u1, v0, u1, v1, u0, v1]
            nn = (p - Vector((x, y, cz)))
            nn = (nn.normalized() + Vector((0, 0, 0.55))).normalized() if nn.length > 1e-3 else Vector((0, 0, 1))
            nors += [tuple(nn)] * 4
    name = "SITE_C_网页树_" + kind
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array(uvs, np.float32))
    me.materials.append(m_leaf)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.update()
    me.normals_split_custom_set_from_vertices(nors)
    tm = bpy.data.meshes.new(name + "_干")
    bm.to_mesh(tm)
    bm.free()
    tm.materials.append(m_birch if kind == "birch" else m_bark)
    return me, tm


# =========================================================================== 网页图集和薄片
def make_atlases(tex, work):
    f_png = os.path.join(tex, "SITE_C_花图集.png")
    t_png = os.path.join(tex, "SITE_C_树图集.png")
    l_png = os.path.join(tex, "SITE_C_叶簇图集.png")
    if not os.environ.get("SITE_C_ATLAS") and all(os.path.exists(x) for x in (f_png, t_png, l_png)):     # 图集沿用（重画要本机 EEVEE，设 SITE_C_ATLAS=1）
        return (F.card_material("SITE_C_花卡", f_png), F.card_material("SITE_C_树卡", t_png, 0.35),
                F.card_material("SITE_C_叶簇卡", l_png, 0.42))
    items = []
    for i, (sp, cw, s) in enumerate(F.CARD_CELLS):
        items.append((F.clump_mesh("card_%02d" % i, sp, cw, 500 + i), s, s))
    F.render_cards(items, f_png, 4, 4, 512, 512, work)
    cells = []
    for k in ("oak", "ash", "oak_m", "birch", "sakura", "cypress", "spruce", "willow", "maple", "apple"):
        me, H, W = TREE[k]
        fr = max(H, W) * 1.04
        cells.append((me, fr, fr))
    short = [Vector((x, 0.0, 0.42)) for x in np.linspace(-0.2, 0.2, 5)]
    cells.append((_vine_mesh("card_vr", "红", 71, short, 100, 3, (0.16, 0.2, 0.22)), 0.82, 0.82))
    cells.append((_vine_mesh("card_vp", "粉", 72, short, 100, 3, (0.16, 0.2, 0.22)), 0.82, 0.82))
    cells.append((raceme_mesh("card_wist", 9), 0.92, 0.92))
    cells.append((F.meadow_mesh("card_tuft", 77, 0.42, 9, [("daisy", "白", 1), ("poppy", "红", 1)]), 1.0, 1.0))
    cells.append((F.clump_mesh("card_bell", "bluebell", "蓝", 81), 0.6, 0.6))
    cells.append((PATCH["叶丛_0"][0], 1.7, 1.7))
    F.render_cards(cells, t_png, 4, 4, 512, 512, work)
    l_png = os.path.join(tex, "SITE_C_叶簇图集.png")
    F.render_cards([(me, 1.0, 1.0) for me in leaf_cells()], l_png, 4, 2, 512, 512, work)
    return (F.card_material("SITE_C_花卡", f_png), F.card_material("SITE_C_树卡", t_png, 0.35),
            F.card_material("SITE_C_叶簇卡", l_png, 0.42))


FAR_ZONES = ("草甸", "白桦林", "樱花林", "薰衣草田", "花结园", "切花园", "蝴蝶屋", "薰衣草带", "花岛")


def build_web(coll_web, mats_, mobile):
    for o in [o for o in coll_web.all_objects if o.get("x_card")]:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    mf, mt, ml = mats_
    tri = 0

    def off_e8(i):          # 压到正门平台的薄片不要
        x, y, h = i[1], i[2], i[4] / 2
        return not (-20.5 - h < x < 20.5 + h and -6.0 - h < y < -0.3 + h) and E.in_zone_r(x, y, h * 0.92)
    for d in (CARDS, TCARDS):
        for k in d:
            d[k] = [i for i in d[k] if off_e8(i)]
    for zone, items in sorted(CARDS.items()):
        it = [i[:7] for i in items if not mobile or i[7] == 0]
        far = mobile and zone.startswith(FAR_ZONES)
        if far:
            it = it[::2]
        if mobile:
            it = [(c, x, y, z, w * (1.9 if far else 1.55), h * (1.35 if far else 1.25), r) for c, x, y, z, w, h, r in it]
        if not it:
            continue
        planes = 1 if far else 2
        me = F.cards_mesh("SITE_C_网页花丛_" + zone, it, 4, 4, mf, planes=planes, seed=1)
        o = bpy.data.objects.new("SITE_C_网页花丛_" + zone, me)
        coll_web.objects.link(o)
        kit.tag(o, label_zh=zone, float_ok=True)
        o["x_card"] = True
        tri += len(it) * planes * 2
    for kind, items in sorted(TCARDS.items()):
        is_tree = kind in TCELL
        if is_tree and not mobile or mobile and kind in ("路边草", "草丛"):
            continue
        it = [i[:7] for i in items if not mobile or is_tree or kind == "玫瑰长廊" and i[7] % 2 == 0 or i[7] == 0]
        if not it:
            continue
        planes = (2 if mobile else 3) if is_tree else 2
        parts = [("", it)]
        if mobile and kind == "oak_m" and len(it) > 1:      # 上线版手机档有 oak_m 和 oak_m.001 两个名字
            parts = [("", it[::2]), (".001", it[1::2])]
        for suf, part in parts:
            nm = "SITE_C_网页树_" + kind + suf
            me = F.cards_mesh(nm, part, 4, 4, mt, planes=planes, seed=2)
            o = bpy.data.objects.new(nm, me)
            coll_web.objects.link(o)
            kit.tag(o, label_zh=TLABEL.get(kind, kind), float_ok=True)
            if is_tree:
                kit.tag(o, role="tree")
            o["x_card"] = True
            tri += len(part) * planes * 2
    if HEDGE_TOPS:
        me = hedge_top_mesh(ml, mobile)
        o = bpy.data.objects.new("SITE_C_网页绿篱叶", me)
        coll_web.objects.link(o)
        kit.tag(o, label_zh="迷宫绿篱", float_ok=True)
        o["x_card"] = True
        tri += len(me.polygons) * 2
    if not mobile:
        for kind, items in sorted(WTREES.items()):
            me, tm = crown_trees(kind, items, ml, mat.get("树皮"), E.M["birch"])
            for nm, mm in (("SITE_C_网页树_" + kind, me), ("SITE_C_网页树干_" + kind, tm)):
                o = bpy.data.objects.new(nm, mm)
                coll_web.objects.link(o)
                kit.tag(o, label_zh=TLABEL[kind], float_ok=True, role="tree")
                o["x_card"] = True
                tri += sum(len(p.vertices) - 2 for p in mm.polygons)
    return tri


# =========================================================================== 小工具
def _rect(x0, y0, x1, y1):
    BUSY.append(("r", x0, y0, x1, y1))


def _circ(x, y, r):
    BUSY.append(("c", x, y, r))


def _obj(name, me, coll, loc=(0, 0, 0), rot=0.0, **tags):
    return E.mesh_obj(name, me, loc, rot, 1.0, coll, **tags)


def _collider(coll, name, x, y, sx, sy, sz):
    c = kit.box((sx, sy, sz), (x, y, 0.0), None, None, "SITE_C_碰撞_" + name, coll, anchor="bottom")
    kit.tag(c, role="collider")
    c.hide_render = True


def _paint(name, hexc, rough=0.7):
    return bpy.data.materials.get(name) or mat.paint(hexc, rough, name=name)


def _text(name, txt, size, loc, rot, m, coll, **tags):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.extrude = txt, size, 0.0
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.resolution_u = 1
    o = bpy.data.objects.new("_txt", cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.curves.remove(cu)
    me.name = name
    me.materials.clear()
    me.materials.append(m)
    t = E.mesh_obj(name, me, loc, 0.0, 1.0, coll, **tags)
    t.rotation_euler = [math.radians(a) for a in rot]
    return t


def signboard(coll, x, y, face, txt, name="SITE_C_木牌"):
    """两根木桩 + 一块带字木牌。face = 字朝哪（'w' 西、's' 南）。"""
    wood = mat.get("白橡木")
    ink = _paint("SITE_C_牌字绿", "#2F5233")
    cream = _paint("SITE_C_牌面奶白", "#F3E9D0")
    along = (0, 1) if face == "w" else (1, 0)
    for s in (-0.34, 0.34):
        kit.box((0.07, 0.07, 0.95), (x + along[0] * s, y + along[1] * s, 0.0), None, wood, name + "桩", coll,
                anchor="bottom")
    size = (0.05, 0.92, 0.38) if face == "w" else (0.92, 0.05, 0.38)
    fx, fy = (x - 0.045, y) if face == "w" else (x, y - 0.045)
    o = kit.beveled_box(size, (fx, fy, 0.72), None, cream, name, coll, anchor="bottom")
    kit.tag(o, label_zh=txt + "的木牌", float_ok=True)     # 钉在两根桩上
    rot = (90, 0, -90) if face == "w" else (90, 0, 0)
    tx, ty = (fx - 0.032, fy) if face == "w" else (fx, fy - 0.032)
    _text(name + "字", txt, min(0.2, 0.8 / max(1, len(txt))), (tx, ty, 0.91), rot, ink, coll, float_ok=True)
    _collider(coll, name, x, y, 0.2 if face == "w" else 0.95, 0.95 if face == "w" else 0.2, 1.1)


def _sphere(bm, c, r, scale=(1, 1, 1), sub=2):
    M_ = Matrix.Translation(c) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, matrix=M_)


def _cloth(name, w, d, nx, ny, cols, m_list, loc, coll, wrinkle=0.012, rot=0.0, drape=None, seed=1, **tags):
    """有皱褶的格子布（两色棋盘）。drape(u,v)->(dx,dz) 让它搭在靠背上。"""
    rng = random.Random(seed)
    bm = bmesh.new()
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x, y = (u - 0.5) * w, (v - 0.5) * d
            z = math.sin(u * 17 + v * 5) * wrinkle * 0.6 + rng.uniform(-wrinkle, wrinkle) * 0.5 + wrinkle
            if drape:
                x, z2 = drape(u, v)
                z += z2
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            f.material_index = (i // cols[0] + j // cols[1]) % 2
            f.smooth = True
    o = E.mesh_from_bm(bm, name, m_list, coll, float_ok=True, **tags)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rot))
    return o


def _book(coll, loc, rot):
    cover = _paint("SITE_C_书皮红", "#A34A3A")
    page = _paint("SITE_C_书页", "#F5F0DF", 0.9)
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    x, y, z = loc
    for side in (-1, 1):
        dx = side * 0.08
        kit.box((0.165, 0.23, 0.008), (x + dx * c, y + dx * s, z + 0.012), (0, -side * 7, rot), cover, "SITE_C_书",
                coll)
        kit.box((0.15, 0.215, 0.016), (x + dx * 0.95 * c, y + dx * 0.95 * s, z + 0.026), (0, -side * 7, rot), page,
                "SITE_C_书页", coll)


# =========================================================================== 布局
def lawn_borders():
    """中轴两侧的草花长境：高中低三层，颜色一段一段地变。"""
    for side in (-1, 1):
        y, j = 32.6, 0
        while y < 50.2:
            b = int((y - 32.0) / 4.6) % 4
            for row, (nm, x0, h) in enumerate((("前", 2.85, 0.45), ("中", 4.05, 0.9), ("后", 5.45, 1.55))):
                x = side * (x0 + RNG.uniform(-0.12, 0.12))
                yy = y + (0.55 if row == 1 else 0.0) + RNG.uniform(-0.12, 0.12)
                if ok(x, yy, 0.35, h, taken=False):
                    place("长境%s_%d_%d" % (nm, b, (j + row) % 2), x, yy, 0.0, None, RNG.uniform(0.92, 1.1),
                          zone="长境西" if side < 0 else "长境东", label="草花长境")
            for x0, h in ((3.45, 0.4), (4.75, 0.4), (6.15, 0.4)):
                x = side * (x0 + RNG.uniform(-0.15, 0.15))
                yy = y + 0.5 + RNG.uniform(-0.2, 0.2)
                if ok(x, yy, 0.35, h, taken=False):
                    place("叶丛_%d" % RNG.choice((0, 0, 1, 1, 2, 3)), x, yy, 0.0, None, RNG.uniform(0.85, 1.15),
                          zone="长境西" if side < 0 else "长境东", label="叶丛")
            y += 1.05
            j += 1


def islands(coll):
    for k, (cx, cy) in enumerate(((-20.0, 34.8), (24.0, 34.8), (14.0, 46.5), (-30.5, 46.0))):
        if not E.in_zone_r(cx, cy, 2.0):
            continue
        o = kit.extrude_polygon(E.circle((cx, cy), 1.95, 24), -0.02, 0.018, "树皮覆盖土", "SITE_C_花岛_%d" % k, coll)
        kit.tag(o, role="floor", label_zh="草坪花岛")
        _circ(cx, cy, 2.4)
        z = "花岛"
        place("长境后_%d_0" % (k % 4), cx, cy, 0.0, None, 1.0, z, "草坪花岛")
        for i in range(6):
            a = i * math.pi / 3 + 0.3
            place("长境中_%d_%d" % ((k + i // 3) % 4, i % 2), cx + 1.0 * math.cos(a), cy + 1.0 * math.sin(a), 0.0,
                  None, 0.9, z, "草坪花岛")
        for i in range(11):
            a = i * 2 * math.pi / 11
            place("长境前_%d_%d" % (k % 4, i % 2), cx + 1.75 * math.cos(a), cy + 1.75 * math.sin(a), 0.0, None, 0.78, z,
                  "草坪花岛")


SWING_LOW = {}       # 秋千名 -> 手机档的简模网格


def _one_piece(name, parts, low, piv, coll, label):
    """会晃的几件并成一件（自己一份网格），原点放在吊点。low 是手机档要留的件（换成方盒）。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    T = Matrix.Translation(-Vector(piv))

    def build(objs, boxed, nm):
        mats, bm = [], bmesh.new()
        for o in objs:
            me = _box_like(o.data) if boxed else bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            me.transform(T @ o.matrix_world)
            slot = [mats.index(m) if m in mats else (mats.append(m) or len(mats) - 1) for m in me.materials]
            for p in me.polygons:
                p.material_index = slot[p.material_index] if slot else 0
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        out = bpy.data.meshes.new(nm)
        bm.to_mesh(out)
        bm.free()
        for m in mats:
            out.materials.append(m)
        return out

    hi, lo = build(parts, False, name), build(low, True, name + "_手机")
    lo.use_fake_user = True
    for o in parts:
        bpy.data.objects.remove(o, do_unlink=True)
    obj = bpy.data.objects.new(name, hi)
    kit._coll(coll).objects.link(obj)
    obj.location = piv
    kit.tag(obj, label_zh=label, float_ok=True)
    obj["x_pivot"] = [round(float(v), 3) for v in piv]
    SWING_LOW[obj.name] = lo
    return obj


def swing(coll, coll_hi):
    x, y = -24.5, 43.5
    wood, pale = mat.get("胡桃木_深"), mat.get("白橡木")
    cream, rose = _paint("SITE_C_坐垫奶白", "#E9DCC3", 0.95), _paint("SITE_C_坐垫玫红", "#C8667A", 0.95)
    for yy in (y - 1.05, y + 1.05):
        for sx in (-0.75, 0.75):
            E.beam3d((x + sx, yy, 0.0), (x, yy, 2.3), 0.09, wood, "SITE_C_秋千架", coll, float_ok=True)
    E.beam3d((x, y - 1.2, 2.3), (x, y + 1.2, 2.3), 0.11, wood, "SITE_C_秋千横梁", coll, float_ok=True)
    o = kit.beveled_box((0.62, 1.5, 0.07), (x, y, 0.45), None, pale, "SITE_C_秋千椅", coll, anchor="bottom")
    back = kit.box((0.06, 1.5, 0.55), (x - 0.34, y, 0.78), (0, -12, 0), pale, "SITE_C_秋千椅背", coll)
    pad = kit.beveled_box((0.52, 1.4, 0.09), (x + 0.02, y, 0.52), None, cream, "SITE_C_秋千坐垫", coll, anchor="bottom")
    pil = kit.beveled_box((0.16, 0.42, 0.36), (x - 0.22, y - 0.4, 0.61), (0, -14, 0), rose, "SITE_C_秋千靠垫", coll,
                    anchor="bottom")
    chains = [E.beam3d((x + sx, y + sy, 0.5), (x, y + sy, 2.28), 0.014, mat.get("铸铁_黑"), "SITE_C_秋千链", coll)
              for sx in (-0.3, 0.3) for sy in (-0.72, 0.72)]
    _one_piece("SITE_C_秋千椅", [o, back, pad, pil] + chains, [o, back, pad] + chains, (x, y, 2.3), coll, "秋千椅")
    blue, white = _paint("SITE_C_毯蓝", "#5E7F9E", 0.95), _paint("SITE_C_毯白", "#E8E4D8", 0.95)

    def dr(u, v):      # 毯子从椅背顶搭下来
        if u < 0.45:
            return (-0.43 + 0.05 * u, 0.55 + u / 0.45 * 0.5)
        t = (u - 0.45) / 0.55
        return (-0.37 + 0.42 * t, 1.07 - min(1.0, t * 2.2) * 0.43)
    _cloth("SITE_C_秋千毯", 1.0, 0.6, 14, 10, (3, 3), [blue, white], (x, y + 0.34, 0.01), coll_hi, 0.015, drape=dr)
    _book(coll_hi, (x + 0.08, y - 0.05, 0.615), 80)
    _collider(coll, "秋千", x, y, 1.6, 2.5, 1.2)
    _circ(x, y, 1.8)
    put_tree("sakura", x - 4.0, y + 2.6, 0.0, coll_hi, scale=1.05)
    _circ(x - 4.0, y + 2.6, 1.0)


def picnic(coll, coll_hi):
    x, y = -11.8, 43.0
    red, white = _paint("SITE_C_野餐红", "#B5453C", 0.95), _paint("SITE_C_野餐白", "#EFE8DA", 0.95)
    o = _cloth("SITE_C_野餐毯", 2.3, 1.9, 24, 20, (3, 3), [red, white], (x, y, 0.012), coll, 0.01, rot=18, seed=4)
    kit.tag(o, label_zh="草坪野餐角")
    wicker = _paint("SITE_C_藤编", "#A9804A", 0.85)
    kit.lathe([(0, 0), (0.2, 0), (0.25, 0.2), (0.24, 0.22), (0.21, 0.2), (0.17, 0.03), (0, 0.03)], 18,
              (x - 0.6, y + 0.35, 0.02), 0, wicker, "SITE_C_野餐篮", coll)
    h_ = kit.sweep([(x - 0.6 + 0.23 * math.cos(a), y + 0.35, 0.22 + 0.24 * math.sin(a)) for a in np.linspace(0, math.pi, 13)],
              [(0.014 * math.cos(t), 0.014 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]], mat=wicker,
              name="SITE_C_野餐篮把", coll=coll)
    kit.tag(h_, float_ok=True)
    plate = _paint("SITE_C_瓷盘", "#F4F1EA", 0.3)
    for dx, dy in ((0.15, -0.2), (0.55, 0.25)):
        kit.cylinder(0.13, 0.012, (x + dx, y + dy, 0.035), None, plate, "SITE_C_野餐盘", coll, segments=20)
    bm = bmesh.new()      # 咬过两口的苹果、一个整苹果、几颗草莓
    for k, (p, r) in enumerate((((x + 0.15, y - 0.2, 0.088), 0.045), ((x + 0.52, y + 0.28, 0.09), 0.047),
                                ((x - 0.1, y + 0.3, 0.075), 0.04))):
        _sphere(bm, p, r, (1, 1, 0.92), 3)
        if k == 0:
            c = Vector(p)
            for v in bm.verts:
                d = v.co - (c + Vector((0.045, 0, 0.012)))
                if d.length < 0.038 and (v.co - c).length < 0.06:
                    v.co = c + Vector((0.045, 0, 0.012)) + d.normalized() * 0.038
    E.mesh_from_bm(bm, "SITE_C_野餐苹果", [E.M["apple"]], coll, smooth=True, float_ok=True)
    bm = bmesh.new()
    for i in range(7):
        _sphere(bm, (x + 0.55 + RNG.uniform(-0.08, 0.08), y + 0.25 + RNG.uniform(-0.08, 0.08), 0.062), 0.018,
                (1, 1, 1.3), 2)
    E.mesh_from_bm(bm, "SITE_C_野餐草莓", [E.M["bloom_red"]], coll, smooth=True, float_ok=True)
    kit.lathe([(0, 0), (0.045, 0), (0.048, 0.18), (0.02, 0.23), (0.018, 0.28), (0, 0.28)], 14,
              (x - 0.3, y - 0.45, 0.02), 0, _paint("SITE_C_果汁瓶", "#D99A2B", 0.15), "SITE_C_野餐果汁", coll)
    _book(coll_hi, (x + 0.35, y - 0.5, 0.025), 34)
    kit.lathe([(0, 0), (0.17, 0), (0.19, 0.012), (0.09, 0.02), (0.085, 0.09), (0, 0.11)], 24, (x - 0.55, y - 0.3, 0.02),
              0, _paint("SITE_C_草帽", "#D9BE7C", 0.9), "SITE_C_野餐草帽", coll)
    _circ(x, y, 1.8)


def birdbath(coll):
    x, y = 13.0, 39.5
    stone = mat.get("石灰岩_光面")
    o = kit.lathe([(0, 0), (0.26, 0), (0.24, 0.08), (0.1, 0.16), (0.075, 0.6), (0.13, 0.72), (0.4, 0.8), (0.42, 0.87),
                   (0.36, 0.87), (0.3, 0.83), (0, 0.82)], 32, (x, y, 0), 0, stone, "SITE_C_鸟浴盆", coll)
    kit.tag(o, label_zh="鸟浴盆")
    kit.cylinder(0.33, 0.01, (x, y, 0.835), None, "玻璃_清", "SITE_C_鸟浴盆水", coll, segments=32)
    bm = bmesh.new()
    for a, col in ((0.4, 0), (2.7, 1)):
        c = Vector((x + 0.38 * math.cos(a), y + 0.38 * math.sin(a), 0.92))
        f = Vector((-math.cos(a), -math.sin(a), 0))
        _sphere(bm, c, 0.055, (1.1, 1.0, 0.9))
        _sphere(bm, c + f * 0.05 + Vector((0, 0, 0.055)), 0.033)
        _sphere(bm, c - f * 0.075 + Vector((0, 0, 0.015)), 0.028, (1.6, 0.6, 0.35))
        _sphere(bm, c + f * 0.09 + Vector((0, 0, 0.052)), 0.01, (1.4, 1, 0.8), 1)
    E.mesh_from_bm(bm, "SITE_C_小鸟", [_paint("SITE_C_知更鸟", "#B86A3C", 0.8)], coll, smooth=True, float_ok=True,
                   label_zh="小鸟")
    _collider(coll, "鸟浴盆", x, y, 0.85, 0.85, 0.9)
    _circ(x, y, 1.0)
    for i in range(9):
        a = i * 2 * math.pi / 9
        place("长境前_%d_%d" % (i % 3, i % 2), x + 0.85 * math.cos(a), y + 0.85 * math.sin(a), 0, None, 0.62, "花岛", "花")


def statue(coll):
    x, y = -8.6, 49.3
    stone = mat.get("石灰岩_光面")
    kit.beveled_box((0.62, 0.62, 0.12), (x, y, 0.0), None, stone, "SITE_C_石兔底座", coll, anchor="bottom")
    kit.beveled_box((0.46, 0.46, 0.55), (x, y, 0.12), None, stone, "SITE_C_石兔柱", coll, anchor="bottom")
    bm = bmesh.new()
    z = 0.67
    _sphere(bm, (x, y, z + 0.17), 0.17, (0.95, 1.15, 1.0), 3)
    _sphere(bm, (x, y - 0.13, z + 0.38), 0.1, (1, 1.1, 1), 3)
    for s in (-1, 1):
        _sphere(bm, (x + s * 0.05, y - 0.1, z + 0.55), 0.035, (0.9, 0.55, 3.0), 3)
        _sphere(bm, (x + s * 0.09, y - 0.12, z + 0.03), 0.05, (1, 1.5, 0.7))
    _sphere(bm, (x, y + 0.19, z + 0.12), 0.06)
    E.mesh_from_bm(bm, "SITE_C_石兔", [_paint("SITE_C_旧石", "#B9B4A4", 0.95)], coll, smooth=True, float_ok=True,
                   label_zh="石兔雕像")
    _collider(coll, "石兔", x, y, 0.65, 0.65, 1.4)
    _circ(x, y, 0.9)
    for i in range(7):
        a = i * 2 * math.pi / 7
        place("蓝铃_%d" % (i % 3), x + 0.7 * math.cos(a), y + 0.7 * math.sin(a), 0, None, 0.45, "花岛", "花")


def watering(coll):
    x, y = -7.4, 33.4
    zinc = _paint("SITE_C_锌皮壶", "#8FA3A8", 0.35)
    kit.lathe([(0, 0), (0.13, 0), (0.135, 0.27), (0.12, 0.27), (0.115, 0.03), (0, 0.03)], 20, (x, y, 0.0), 0, zinc,
              "SITE_C_洒水壶", coll)
    E.beam3d((x + 0.1, y, 0.07), (x + 0.36, y, 0.3), 0.035, zinc, "SITE_C_洒水壶嘴", coll, float_ok=True)
    h_ = kit.sweep([(x - 0.12 - 0.11 * math.sin(a), y, 0.08 + 0.2 * (1 - math.cos(a)) / 2) for a in np.linspace(0, math.pi, 9)],
              [(0.01 * math.cos(t), 0.01 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]], mat=zinc,
              name="SITE_C_洒水壶把", coll=coll)
    kit.tag(h_, float_ok=True)
    glove = _paint("SITE_C_手套黄", "#D1A23A", 0.95)
    for k, (dx, dy, r) in enumerate(((0.45, 0.25, 30), (0.55, 0.12, 62))):
        kit.beveled_box((0.13, 0.22, 0.035), (x + dx, y + dy, 0.008), r, glove, "SITE_C_园艺手套", coll, anchor="bottom")
    _circ(x, y, 0.8)


def lavender_strip():
    for y in (80.9, 82.4):
        x = -27.0
        while x <= 27.0:
            if abs(x) > 2.6 and ok(x, y, 0.4, 0.6, taken=False):
                place("薰衣草_%d" % RNG.randrange(3), x, y + RNG.uniform(-0.1, 0.1), 0, None, RNG.uniform(0.95, 1.2),
                      "薰衣草带", "薰衣草")
            x += 0.95


def rose_beds():
    for sx in (-1, 1):
        for bi, (ya, yb) in enumerate(((84.6, 91.25), (92.75, 99.4))):
            y, row = ya + 0.75, 0
            while y < yb - 0.6:
                ax = 4.2 + (0.5 if row % 2 else 0.0)
                while ax < 28.8:
                    x = sx * ax + RNG.uniform(-0.15, 0.15)
                    z = "玫瑰园西" if sx < 0 else "玫瑰园东"
                    if ax < 4.9:
                        place("薰衣草_%d" % RNG.randrange(3), x, y, 0.04, None, 0.8, z, "薰衣草")
                    else:
                        band = int((ax - 4.9) / 6.0)
                        col = (band + bi + (1 if sx > 0 else 0)) % 4
                        place("玫瑰_%d_%d" % (col, RNG.randrange(2)), x, y + RNG.uniform(-0.15, 0.15), 0.04, None,
                              RNG.uniform(0.9, 1.18), z, "玫瑰花丛")
                    if ax >= 4.9 and int(ax) % 2 == row % 2:
                        place("叶丛_%d" % RNG.choice((0, 0, 1, 2)), x + sx * 0.45, y + 0.45, 0.03, None,
                              RNG.uniform(0.7, 0.95), z, "叶丛")
                    ax += 1.0
                y += 0.95
                row += 1
    _rect(-30.0, 80.2, 30.0, 100.4)


def wisteria(coll, coll_hi):
    wood = mat.get("白橡木")
    xs = (31.0, 34.5, 38.0, 41.5)
    ya, yb = 29.45, 32.55
    for x in xs:
        for y in (ya, yb):
            o = kit.box((0.14, 0.14, 3.05), (x, y, 0.0), None, wood, "SITE_C_紫藤架立柱", coll, anchor="bottom")
            kit.tag(o, collide=True, label_zh="紫藤花廊")
            _collider(coll, "紫藤柱", x, y, 0.2, 0.2, 3.0)
    for y in (ya, yb):
        kit.box((11.1, 0.1, 0.18), (36.25, y, 3.05), None, wood, "SITE_C_紫藤架梁", coll, anchor="bottom")
    x = 30.9
    while x < 41.7:
        kit.box((0.08, 3.6, 0.1), (x, 31.0, 3.22), None, wood, "SITE_C_紫藤架椽", coll, anchor="bottom")
        x += 0.72
    mes = [raceme_mesh("SITE_C_紫藤挂_%d" % i, 90 + i) for i in range(3)]
    n = 0
    x = 31.1
    while x < 41.5:
        for y in (29.45, 30.25, 31.0, 31.75, 32.55):
            xx, yy = x + RNG.uniform(-0.2, 0.2), y + RNG.uniform(-0.18, 0.18)
            E.mesh_obj("SITE_C_紫藤花", mes[n % 3], (xx, yy, 2.3 + RNG.uniform(0.0, 0.08)), RNG.uniform(0, 360), 1.0,
                       coll_hi, label_zh="紫藤", float_ok=True)
            if n % 2 == 0 or y in (29.45, 32.55):
                card("紫藤", C_WIST, xx, yy, 2.3, 0.92, tree=True)
            n += 1
        x += 0.55
    _rect(30.4, 28.8, 42.2, 33.2)


def wood():
    g = E.GZ["GZ_WOOD"]["polygon"]
    cl = [(-30.0, 110.0), (30.0, 118.0), (70.0, 125.0)]
    i = 0
    for (x, y) in kit.scatter_points(g, 4.4, seed=21, margin=1.5):
        if E.pl_dist((x, y), cl) < 2.4 or not E.in_zone_r(x, y, 3.0):
            continue
        put_tree("birch", x, y, 0.0, E.CUR["hi"], scale=RNG.uniform(0.5, 0.68), web=(i % 4 != 3))
        i += 1
    for (x, y) in kit.scatter_points(rect_(-37.4, 104.6, 29.4, 135.4), 1.75, seed=23, margin=0.2):
        if E.pl_dist((x, y), cl) < 2.2 or not ok(x, y, 0.6, 0.8):
            continue
        r = RNG.random()
        if r < 0.45:
            nm = "蓝铃_%d" % RNG.randrange(3)
        elif r < 0.82:
            nm = "蕨_%d" % RNG.randrange(3)
        else:
            nm = "长境后_%d_%d" % (RNG.choice((0, 3)), RNG.randrange(2))
        place(nm, x, y, 0.012, None, RNG.uniform(0.8, 1.15), "白桦林西" if x < -4 else "白桦林东", "林下花")
    _rect(-38.0, 104.0, 30.0, 136.0)


def rect_(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def butterfly(coll_hi):
    beds = [(88.6, 35.6, 105.0, 50.0), (107.0, 35.6, 123.4, 50.0), (88.6, 64.0, 105.0, 74.4),
            (107.0, 64.0, 123.4, 74.4), (88.6, 51.0, 97.0, 56.0), (88.6, 58.0, 97.0, 63.0),
            (115.0, 51.0, 123.4, 56.0), (115.0, 58.0, 123.4, 63.0)]
    mix = ["长境中_1", "长境中_0", "长境中_2", "薰衣草", "长境前_1", "长境中_3", "长境前_0"]
    nb = 0
    for (x0, y0, x1, y1) in beds:
        for (x, y) in kit.scatter_points(rect_(x0, y0, x1, y1), 1.08, seed=int(x0 + y0), margin=0.45):
            if not ok(x, y, 0.45, 0.9, path=False, taken=False):
                continue
            k = mix[int((x + y * 0.6) / 3.0) % len(mix)]
            nm = k + "_%d" % RNG.randrange(3 if k == "薰衣草" else 2)
            place(nm, x, y, 0.015, None, RNG.uniform(0.85, 1.12), "蝴蝶园南" if y < 57 else "蝴蝶园北", "蝴蝶园花丛")
            if RNG.random() < 0.45:
                place("叶丛_%d" % RNG.randrange(3), x + 0.5, y + 0.5, 0.01, None, RNG.uniform(0.8, 1.1),
                      "蝴蝶园南" if y < 57 else "蝴蝶园北", "叶丛")
        for (x, y) in kit.scatter_points(rect_(x0, y0, x1, y1), 3.4, seed=int(x1 + y1), margin=1.0):
            if ok(x, y, 0.9, 1.6, path=False, taken=False):
                E.mesh_obj("SITE_C_醉鱼草", E.TREE_HI["buddleia"], (x, y, 0.015), RNG.uniform(0, 360),
                           RNG.uniform(0.85, 1.15), coll_hi, label_zh="醉鱼草（招蝴蝶）")
                card("蝴蝶园灌木", F.card_index("lupin", "紫"), x, y, 0.0, 1.9, 1.8)
                nb += 1
    for (x, y) in kit.scatter_points(rect_(100.7, 53.7, 111.3, 60.3), 0.85, seed=77, margin=0.2):
        if abs(x - 106) < 1.1 or abs(y - 57) < 0.9:
            continue
        place("长境前_%d_%d" % (RNG.randrange(3), RNG.randrange(2)), x, y, 0.05, None, 0.85, "蝴蝶屋", "花")
    _rect(87.5, 34.5, 124.5, 75.5)


def cherry_grove(coll_hi):
    pm = F.G()
    rng = random.Random(8)
    for i in range(240):
        a, r = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 2.6
        p = Vector((math.cos(a) * r, math.sin(a) * r, 0.012 + rng.uniform(0, 0.012)))
        d = Vector((math.cos(a * 7), math.sin(a * 7), 0.12))
        F.petal(pm, p, d, F.UP, 0.05, 0.042, 0.1, 0.25, F.lin("#F3C3D3"), F.lin("#FBE4EC"), rng, nl=2)
    carpet = pm.mesh("SITE_C_落樱", F.mats())
    n = 0
    y = 118.5
    while y < 135.0:
        x = 36.0 + (3.6 if n % 2 else 0.0)
        while x < 79.0:
            xx, yy = x + RNG.uniform(-1.2, 1.2), y + RNG.uniform(-1.0, 1.0)
            if ok(xx, yy, 2.2, 2.0):
                put_tree("sakura", xx, yy, 0.0, coll_hi, scale=RNG.uniform(0.9, 1.25))
                inst("SITE_C_落樱", carpet, (xx, yy, 0.0), RNG.uniform(0, 360), 1.0, E.CUR["sc"], label_zh="落樱")
            x += 7.0
        y += 6.4
        n += 1
    for (x, y) in kit.scatter_points(rect_(34.0, 114.0, 80.0, 136.0), 2.7, seed=55, margin=0.3):
        if ok(x, y, 0.6, 0.6):
            place("蓝铃_%d" % RNG.randrange(3) if RNG.random() < 0.5 else "郁金香_2", x, y, 0.0, None, 1.0, "樱花林",
                  "林下花")
    _rect(33.0, 113.0, 81.0, 137.0)


def lavender_field():
    x = 40.5
    k = 0
    while x < 79.8:
        y = 77.0
        while y < 86.6:
            if ok(x, y, 0.4, 0.6, taken=False):
                if k % 7 == 6:
                    place("长境前_2_%d" % RNG.randrange(2), x, y, 0, None, 1.0, "薰衣草田", "黄花带")
                else:
                    place("薰衣草_%d" % RNG.randrange(3), x + RNG.uniform(-0.08, 0.08), y, 0, None,
                          RNG.uniform(1.0, 1.25), "薰衣草田", "薰衣草田")
            y += 0.86
        x += 1.5
        k += 1
    _rect(39.5, 76.2, 80.8, 87.0)


def cut_flowers(coll):
    rows = ((-40.8, "郁金香_0"), (-39.2, "长境中_2_0"), (-37.6, "郁金香_1"), (-36.0, "长境后_1_1"))
    for i, (x, nm) in enumerate(rows):
        if not (E.in_zone_r(x, 40.5, 0.5) and E.in_zone_r(x, 51.5, 0.5)):
            continue
        o = kit.extrude_polygon(rect_(x - 0.5, 40.0, x + 0.5, 52.0), -0.02, 0.03, "树皮覆盖土", "SITE_C_切花畦_%d" % i, coll)
        kit.tag(o, role="floor", label_zh="切花园")
        y = 40.5
        while y < 51.8:
            place(nm, x + RNG.uniform(-0.1, 0.1), y, 0.02, None, 0.9, "切花园", "切花园")
            y += 0.8
    signboard(coll, -38.4, 38.6, "s", "切花园")
    _rect(-41.6, 38.0, -35.0, 52.6)


def knot_garden(coll, coll_hi, coll_web):
    kinds = [("郁金香_0", "长境前_0_0"), ("薰衣草_0", "长境前_2_0"), ("长境中_3_0", "长境前_3_1")]
    for k, (ya, yb) in enumerate(((-2.4, 3.6), (8.8, 16.6), (21.0, 27.8))):
        xa, xb = 30.2, 40.4
        if not all(E.in_zone_r(x, y, 0.3) for x in (xa, xb) for y in (ya, yb)):
            continue
        o = kit.extrude_polygon(rect_(xa, ya, xb, yb), -0.02, 0.02, "树皮覆盖土", "SITE_C_香草坛_%d" % k, coll)
        kit.tag(o, role="floor", label_zh="花结园")
        E.hedge_loop(rect_(xa + 0.15, ya + 0.15, xb - 0.15, yb - 0.15), 0.3, 0.38, "SITE_C_香草坛篱_%d" % k, coll_hi,
                     coll_web, E.M["box"], "花结园矮篱")
        xm, ym = (xa + xb) / 2, (ya + yb) / 2
        y = ya + 0.75
        while y < yb - 0.6:
            x = xa + 0.75
            while x < xb - 0.6:
                diag = abs(abs(x - xm) / (xb - xa) - abs(y - ym) / (yb - ya)) < 0.13
                if math.hypot(x - xm, y - ym) > 0.9:
                    place(kinds[k][0 if diag else 1], x, y, 0.02, None, 0.85 if diag else 0.78, "花结园", "花结园")
                x += 0.92
            y += 0.92
        kit.place("boxwood_ball", (xm, ym, 0.02), RNG.uniform(0, 360), 1.3, coll=coll_hi, name="SITE_C_花结园黄杨球")
        place("长境后_%d_0" % k, xm, ym + 0.75, 0.02, None, 0.8, "花结园", "花结园")
    _rect(27.5, -3.5, 41.8, 29.0)


def tree_belt(coll_hi):
    sp = ("spruce", "birch", "maple", "oak_m", "spruce", "willow", "oak", "spruce", "sakura")
    sc = dict(spruce=(0.95, 1.25), birch=(0.52, 0.64), maple=(0.8, 1.05), oak_m=(0.8, 1.05), willow=(0.95, 1.2),
              oak=(0.55, 0.7), sakura=(1.1, 1.4))
    pts = []
    pts += [(x, 133.6) for x in np.arange(-40.0, 126.0, 4.3)]
    pts += [(x, 129.2) for x in np.arange(82.0, 126.0, 5.2)]
    pts += [(125.0, y) for y in np.arange(33.0, 130.0, 4.2)]
    pts += [(-126.0, y) for y in np.arange(-1.0, 38.0, 4.4)]
    n = 0
    for i, (x, y) in enumerate(pts):
        x, y = float(x) + RNG.uniform(-1.0, 1.0), float(y) + RNG.uniform(-0.9, 0.9)
        if not E.in_zone_r(x, y, 1.0) or E.near_path(x, y, 1.0) or not pano_ok(x, y, 2.0, 3.0):
            continue
        k = sp[(i * 5 + i // 7) % len(sp)]
        s = RNG.uniform(*sc[k])
        me, H, W = TREE[k]
        rad = max(H, W) * 1.04 * min(s, TREE_TOP / H) / 2
        for _ in range(16):              # 树冠（网页薄片）不出本块：往里挪
            if E.in_zone_r(x, y, rad):
                break
            x += -0.5 if x > 60 else (0.5 if x < -110 else 0.0)
            y -= 0.5 if y > 100 else (-0.5 if y < 20 else 0.0)
        if not E.in_zone_r(x, y, min(rad, 3.0)):
            continue
        put_tree(k, x, y, 0.0, coll_hi, scale=s)
        _circ(x, y, 0.8)
        n += 1
    return n


MOWN = [(-121.0, 20.0), (-105.0, 12.0), (-89.0, 27.0), (-70.0, 16.0), (-55.0, 26.0), (-43.0, 21.0)]


def west_meadow(coll, coll_hi):
    for k, (x, y, s) in enumerate((("willow", (-108.0, 7.0), 1.3), ("willow", (-64.0, 31.0), 1.25),
                                   ("oak", (-96.0, 33.0), 0.62), ("maple", (-80.0, 3.0), 1.0),
                                   ("sakura", (-58.0, 6.0), 1.4), ("oak_m", (-112.0, 22.0), 1.0),
                                   ("birch", (-76.0, 33.0), 0.6), ("birch", (-72.5, 34.5), 0.55))):
        if E.in_zone_r(y[0], y[1], 2.0):
            put_tree(x, y[0], y[1], 0.0, coll_hi, scale=s)
            _circ(y[0], y[1], 1.2)
    for (x, y, r) in ((-77.0, 19.5, 200.0), (-102.0, 15.5, 20.0)):
        kit.place("bench_painted", (x, y, 0.0), r, coll=coll, name="SITE_C_草甸长凳", label_zh="长凳")
        _circ(x, y, 1.3)
    signboard(coll, -44.5, 23.2, "s", "野花草甸")


def treehouse_decor(coll, coll_hi):
    warm = E.emit_mat("SITE_C_灯串暖光", "#FFCF85", 2.4)
    wire = _paint("SITE_C_灯串线", "#2B2B22", 0.8)
    ring = [(0.006 * math.cos(t), 0.006 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 6)[:-1]]

    def cat(a, b, sag, n):
        a, b = Vector(a), Vector(b)
        return [a.lerp(b, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
    bm = bmesh.new()
    for a, b in (((104.0, 108.1, 5.2), (100.0, 110.0, 5.6)), ((100.0, 110.0, 5.6), (102.5, 121.0, 5.3)),
                 ((100.0, 110.0, 5.6), (96.7, 108.0, 5.15)), ((96.7, 108.0, 5.15), (96.7, 112.2, 5.15))):
        L = (Vector(b) - Vector(a)).length
        pts = cat(a, b, 0.22, max(6, int(L / 0.42)))
        o = kit.sweep([tuple(p) for p in pts], ring, mat=wire, name="SITE_C_树屋灯串线", coll=coll)
        kit.tag(o, float_ok=True)
        for p in pts[1:-1]:
            _sphere(bm, p - Vector((0, 0, 0.045)), 0.033, (1, 1, 1.25), 2)
    E.mesh_from_bm(bm, "SITE_C_树屋灯串", [warm], coll, smooth=True, float_ok=True, web_role="lamp", role="light",
                   label_zh="灯串")
    wood = mat.get("胡桃木_深")
    for px, py, z0, z1 in ((96.7, 108.0, 2.5, 5.18), (96.7, 112.2, 2.5, 5.18), (104.0, 108.1, 4.75, 5.22)):
        o = kit.box((0.05, 0.05, z1 - z0), (px, py, z0), None, wood, "SITE_C_树屋灯杆", coll, anchor="bottom")
        kit.tag(o, float_ok=True)
    cols = [_paint("SITE_C_旗红", "#C4473F"), _paint("SITE_C_旗黄", "#E0B13C"), _paint("SITE_C_旗蓝", "#4F83A8"),
            _paint("SITE_C_旗绿", "#6B9A55")]
    bm = bmesh.new()
    k = 0
    for a, b in (((102.9, 112.3, 5.2), (102.6, 120.3, 5.2)), ((101.2, 107.9, 5.05), (104.2, 107.9, 5.05))):
        pts = cat(a, b, 0.14, max(6, int((Vector(b) - Vector(a)).length / 0.3)))
        o = kit.sweep([tuple(p) for p in pts], ring, mat=wire, name="SITE_C_树屋小旗绳", coll=coll)
        kit.tag(o, float_ok=True)
        for p, q in zip(pts, pts[1:]):
            m = p.lerp(q, 0.5) - Vector((0, 0, 0.21))
            v = [bm.verts.new(p.lerp(q, 0.12)), bm.verts.new(p.lerp(q, 0.88)), bm.verts.new(m)]
            f = bm.faces.new(v)
            f.material_index = k % 4
            k += 1
    E.mesh_from_bm(bm, "SITE_C_树屋小旗", cols, coll, float_ok=True, label_zh="小旗")
    signboard(coll, 91.2, 111.4, "w", "树屋")


def _edge_mesh(name, seed):
    rng = random.Random(seed)
    g = F.G()
    for i in range(30):
        x = rng.uniform(-1.3, 1.3)
        y = rng.gauss(0.0, 0.09)
        F.sp_grass(g, (x, y, 0.0), rng, s=rng.uniform(0.22, 0.42), n=13)
    for i in range(5):
        F.floret(g, Vector((rng.uniform(-1.2, 1.2), rng.uniform(-0.2, 0.2), rng.uniform(0.05, 0.11))), F.UP, 0.022,
                 F.lin("#F4F2E8"), F.lin("#E3B000"), rng)
    return g.mesh(name, F.mats())


def path_edges():
    """路边参差的草和小雏菊，盖掉路面和草地一刀切的硬边。"""
    mes = [_edge_mesh("SITE_C_路边草_%d" % i, 600 + i) for i in range(4)]
    runs = [(r, w) for _, r, w in E.PATHS_BUILT]
    runs.append(([(-30.0, 110.0), (30.0, 118.0), (70.0, 125.0)], 2.2))
    n = 0
    for run, w in runs:
        acc = 0.0
        for a, b in zip(run, run[1:]):
            a, b = Vector(a), Vector(b)
            L = (b - a).length
            if L < 1e-3:
                continue
            d = (b - a) / L
            nn = Vector((-d.y, d.x))
            t = 1.3 - acc
            while t < L:
                for sg in (-1, 1):
                    p = a + d * t + nn * sg * (w / 2 + 0.08)
                    if E.in_zone_r(p.x, p.y, 1.3) and not E.near_path(p.x, p.y, -0.12) and not (abs(p.x) < 34 and p.y < 31):
                        inst("SITE_C_路边草", mes[n % 4], (p.x, p.y, 0.0),
                             math.degrees(math.atan2(d.y, d.x)) + (180 if n % 3 == 0 else 0), 1.0, E.CUR["sc"],
                             label_zh="路边草")
                        if n % 2 == 0:
                            card("路边草", C_TUFT, p.x, p.y, -0.05, 0.85, 0.5, tree=True)
                        n += 1
                t += 2.5
            acc = (acc + L) % 2.5
    return n


def layout(coll, coll_hi):
    _rect(-30.0, -6.0, 26.0, 31.0)          # 城堡和门前
    _rect(35.8, 32.8, 82.2, 77.2)           # 迷宫
    _rect(-41.5, 13.5, -26.5, 31.5)         # 宠物院
    _rect(-120.0, 27.0, -112.0, 33.0)       # 堆肥点
    lawn_borders()
    islands(coll)
    swing(coll, coll_hi)
    picnic(coll, coll_hi)
    birdbath(coll)
    statue(coll)
    watering(coll)
    lawn_play(coll, coll_hi)
    _rect(-34.0, 31.0, 34.0, 52.4)          # 中央大草坪保持修剪
    lavender_strip()
    rose_beds()
    wisteria(coll, coll_hi)
    wood()
    butterfly(coll_hi)
    cherry_grove(coll_hi)
    lavender_field()
    cut_flowers(coll)
    knot_garden(coll, coll_hi, E.CUR["web"])
    west_meadow(coll, coll_hi)
    print("[garden] 树带", tree_belt(coll_hi), flush=True)
    treehouse_decor(coll, coll_hi)
    signboard(coll, 37.0, 60.0, "w", "迷宫")
    signboard(coll, 103.4, 36.2, "s", "蝴蝶园")
    print("[garden] 路边草", path_edges(), flush=True)


def fill():
    """剩下的空草地铺野花草甸，不留光板。"""
    n = 0
    for (x, y) in kit.scatter_points(rect_(-127.0, -3.5, 127.0, 136.5), 2.75, seed=71, margin=0.1):
        if E.pl_dist((x, y), MOWN) < 1.5:
            continue
        if x < -118.5 and y < 40:
            continue
        if not ok(x, y, 1.45, 0.5):
            continue
        z = E.mound_h(x, y)
        place("草甸_%d" % RNG.randrange(6), x, y, max(0.0, z - 0.05), None, RNG.uniform(0.85, 1.2),
              "草甸西" if x < -40 else ("草甸中" if x < 60 else "草甸东"), "野花草甸")
        n += 1
    print("[garden] 草甸", n, "in_zone 泳池", E.in_zone(0, 68), "锦鲤池", E.in_zone(52, 100), flush=True)


def _scatter_nodes(lib):
    ng = bpy.data.node_groups.new("SITE_C_撒_" + lib.name, "GeometryNodeTree")
    for io in ("INPUT", "OUTPUT"):
        ng.interface.new_socket(name="Geometry", in_out=io, socket_type="NodeSocketGeometry")
    N, link = ng.nodes, ng.links.new
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.transform_space = "ORIGINAL"
    ci.inputs["Collection"].default_value = lib
    iop, join = N.new("GeometryNodeInstanceOnPoints"), N.new("GeometryNodeJoinGeometry")

    def attr(nm):
        a = N.new("GeometryNodeInputNamedAttribute")
        a.data_type = "FLOAT_VECTOR"
        a.inputs["Name"].default_value = nm
        return a.outputs["Attribute"]
    link(gi.outputs[0], iop.inputs["Points"])
    link(ci.outputs["Instances"], iop.inputs["Instance"])
    link(attr("rot"), iop.inputs["Rotation"])
    link(attr("scl"), iop.inputs["Scale"])
    link(gi.outputs[0], join.inputs[0])      # 点也带出去：外框才是整片的大小，出图挑远处小物时不会误删
    link(iop.outputs["Instances"], join.inputs[0])
    link(join.outputs[0], go.inputs[0])
    return ng


def pack_instances(colls):
    """同一种花的合集实例空物体 -> 一个点云 + 几何节点实例。画面一样，物体少几千个；铺草脚本见到节点修改器就跳过。"""
    buckets, groups = {}, {}
    for c in colls:
        for o in list(c.objects):
            if o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection:
                buckets.setdefault((c, o.instance_collection), []).append(o)
    total = 0
    for (c, lib), objs in buckets.items():
        if len(objs) < 3:
            continue
        name = "SITE_C_散布_" + lib.name.replace("SITE_C_库_", "").replace("SITE_C_", "")
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(o.location) for o in objs], [], [])
        for key, vals in (("rot", [v for o in objs for v in o.rotation_euler]),
                          ("scl", [v for o in objs for v in o.scale])):
            me.attributes.new(key, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", vals)
        ob = bpy.data.objects.new(name, me)
        c.objects.link(ob)
        md = ob.modifiers.new("散布", "NODES")
        md.node_group = groups.get(lib) or groups.setdefault(lib, _scatter_nodes(lib))
        kit.tag(ob, module="SITE_C", level="SITE", label_zh=objs[0].get("label_zh", "花丛"), float_ok=True)
        total += len(objs)
        bpy.data.batch_remove(objs)
    return total, len(groups)


def _box_like(me, skip=()):
    """同外框的 12 面以内方盒（世界尺度 UV）。skip 里写 "+z" "-z" 之类的面不要。"""
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    lo, hi = co.reshape(-1, 3).min(0), co.reshape(-1, 3).max(0)
    V = [(lo[0] if i & 1 == 0 else hi[0], lo[1] if i & 2 == 0 else hi[1], lo[2] if i & 4 == 0 else hi[2]) for i in range(8)]
    faces = {"-z": (0, 2, 3, 1), "+z": (4, 5, 7, 6), "-y": (0, 1, 5, 4), "+y": (2, 6, 7, 3),
             "-x": (0, 4, 6, 2), "+x": (1, 3, 7, 5)}
    keep = [f for k, f in faces.items() if k not in skip]
    nm = bpy.data.meshes.new(me.name + "_简")
    nm.from_pydata(V, [], keep)
    uv = nm.uv_layers.new(name="UVMap")
    for p in nm.polygons:
        ax = max(range(3), key=lambda k: abs(p.normal[k]))
        u, v = [k for k in range(3) if k != ax]
        for li in p.loop_indices:
            q = nm.vertices[nm.loops[li].vertex_index].co
            uv.data[li].uv = (q[u], q[v])
    for m in me.materials:
        nm.materials.append(m)
        break
    return nm


def _low_cloth(me, w, d, nx, ny):
    """粗格的格子布（手机档）。"""
    nm = bpy.data.meshes.new(me.name + "_简")
    V = [((i / nx - 0.5) * w, (j / ny - 0.5) * d, 0.012) for j in range(ny + 1) for i in range(nx + 1)]
    F_ = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
          for j in range(ny) for i in range(nx)]
    nm.from_pydata(V, [], F_)
    for m in me.materials:
        nm.materials.append(m)
    for p in nm.polygons:
        p.material_index = (p.index % nx + p.index // nx) % 2
    return nm


def mobile_reduce(coll):
    """手机档三角上限 27000：铁拱、长凳、绳子减面，小方件换无倒角盒，看不见的面去掉。节点名一个不删。"""
    dec = (("SITE_C_玫瑰拱门铁架", 0.24), ("SITE_C_栈道绳栏", 0.25), ("SITE_C_迷宫拱门架", 0.3), ("SITE_C_鸟浴盆", 0.35),
           ("SITE_C_草甸长凳", 0.28), ("SITE_C_草坡长凳", 0.28), ("SITE_C_吊桥下绳", 0.45), ("SITE_C_吊桥扶手绳", 0.45),
           ("SITE_C_凉亭穹顶", 0.45), ("SITE_C_堆肥堆", 0.45), ("SITE_C_树屋柱墩", 0.5), ("SITE_C_西花园草坡", 0.55),
           ("SITE_C_花岛", 0.45), ("SITE_C_游戏小屋汀步", 0.5))
    box = (("SITE_C_木牌", ()), 
           ("SITE_C_砖柱", ("-z", "+z")), ("SITE_C_柱帽", ("-z",)), ("SITE_C_吊桥木板", ("-z", "-x", "+x")),
           ("SITE_C_宠物院围栏柱", ("-z", "+z")), ("SITE_C_玫瑰拱箱土", ("-z", "-x", "+x", "-y", "+y")))
    done = {}

    def base(o):
        return o.name.split(".")[0]
    for o in coll.all_objects:       # 秋千整件换简模
        if o.name in SWING_LOW:
            o.data = SWING_LOW[o.name]
    for o in list(coll.all_objects):
        if o.type != "MESH" or o.get("x_card"):
            continue
        nm = base(o)
        r = next((r for p, r in dec if nm.startswith(p)), None)
        sk = next((s for p, s in box if nm == p), None)
        if o.data.name.startswith("SITE_C_绿篱段_薄板"):
            key = o.data
            if key not in done:
                bm = bmesh.new()
                bm.from_mesh(o.data)
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.x) > 0.9], context="FACES")
                bm.to_mesh(o.data)
                bm.free()
                done[key] = o.data
        elif r or sk is not None:
            key = o.data
            if key not in done:
                done[key] = E.decimated_copy(o.data, r, o.data.name + "_手机") if r else _box_like(o.data, sk)
            o.data = done[key]
            if sk is not None:
                o.modifiers.clear()      # 倒角是修改器，不清掉导出时又倒一遍
    for o in coll.all_objects:
        if o.type == "MESH" and base(o) == "SITE_C_野餐毯":
            o.data = _low_cloth(o.data, 2.3, 1.9, 8, 7)
    for o in coll.all_objects:       # 长凳共用网格会被导出成实例、丢名字：草坡那条单独一份
        if o.type == "MESH" and base(o) == "SITE_C_草坡长凳":
            o.data = o.data.copy()


SLIM = ("SITE_C_野餐苹果", "SITE_C_野餐草莓", "SITE_C_野餐盘", "SITE_C_野餐果汁", "SITE_C_野餐草帽", "SITE_C_野餐篮把",
        "SITE_C_书", "SITE_C_洒水壶", "SITE_C_园艺手套", "SITE_C_小鸟", "SITE_C_树屋小旗", "SITE_C_树屋灯串",
        "SITE_C_香草坛篱", "SITE_C_紫藤架椽", "SITE_C_石兔", "SITE_C_鸟浴盆水")


def mobile_slim(coll):
    for o in [o for o in coll.all_objects if o.name.split(".")[0].startswith(SLIM)]:
        bpy.data.objects.remove(o, do_unlink=True)
    low = None
    for o in list(coll.all_objects):
        if o.type == "MESH" and o.name.split(".")[0].startswith("SITE_C_凉亭柱"):
            if low is None:
                b = kit.cylinder(0.11, 2.55, (0, 0, -40), None, o.data.materials[0], "_简柱", coll, segments=10)
                low = b.data
                zmin = min(v.co.z for v in low.vertices)
                bpy.data.objects.remove(b, do_unlink=True)
            zb = o.location.z + min(v.co.z for v in o.data.vertices) * o.scale.z
            o.data = low
            o.location.z = zb - zmin
    bm = None
    for o in list(coll.all_objects):
        if o.type == "MESH" and o.name.startswith("SITE_C_木牌") and "字" in o.name:
            md = E.decimated_copy(o.data, 0.45, o.data.name + "_手机")
            o.data = md


# =========================================================================== 迷宫：有叶子的绿篱顶、绿拱门
def _fuzz_mesh(name, seed, L, w, h):
    """一段绿篱外面支出来的小叶子：顶上高低不齐，两侧稀一些。"""
    rng = random.Random(seed)
    g = F.G()
    cols = (F.lin("#3E6E24"), F.lin("#5F9236"), F.lin("#86B44A"))

    def add(p, d):
        F.leaf(g, p, d, d, rng.uniform(0.05, 0.085), rng.uniform(0.028, 0.042), 0.2, rng.choice(cols), rng, nl=2)
    for i in range(int(L * w * 300)):
        x, y = rng.uniform(-L / 2, L / 2), rng.uniform(-w / 2 - 0.02, w / 2 + 0.02)
        bump = 0.05 * math.sin(x * 7.3 + seed) * math.cos(y * 9.1) + 0.035 * math.sin(x * 17 + y * 11)
        add(Vector((x, y, h - 0.04 + bump + rng.uniform(-0.04, 0.05))), F.rdir(rng, -0.1, 1.0))
    for s in (-1, 1):
        for i in range(int(L * (h - 0.1) * 80)):
            x, z = rng.uniform(-L / 2, L / 2), rng.uniform(0.08, h - 0.02)
            d = Vector((rng.uniform(-0.8, 0.8), s, rng.uniform(-0.4, 0.8))).normalized()
            add(Vector((x, s * (w / 2 + rng.uniform(-0.03, 0.02)), z)), d)
    return g.mesh(name, F.mats())


def hedge_fuzz(runs, h, w, coll_sc):
    mes = [_fuzz_mesh("SITE_C_绿篱叶_%d" % i, 40 + i, 2.5, w, h) for i in range(3)]
    for k, (a, b) in enumerate(runs):
        a, b = Vector(a), Vector(b)
        m = (a + b) / 2
        ang = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
        inst("SITE_C_绿篱叶", mes[k % 3], (m.x, m.y, 0.0), ang + (180 if k % 2 else 0), 1.0, coll_sc, label_zh="绿篱叶")


def maze_gate(coll, coll_hi, x, ya, yb):
    """迷宫入口绿拱门：两根绿柱 + 半圆绿拱，缠几朵白玫瑰。孩子站在外面一眼看得见。"""
    ym, rad = (ya + yb) / 2, (yb - ya) / 2
    path = [Vector((x, ya, z)) for z in np.arange(0.12, 2.0, 0.09)]
    path += [Vector((x, ym - rad * math.cos(t), 2.0 + 0.75 * math.sin(t))) for t in np.linspace(0, math.pi, 34)]
    path += [Vector((x, yb, z)) for z in np.arange(2.0, 0.12, -0.09)]
    rng = random.Random(31)
    g = F.G()
    for p in path:
        for i in range(34):
            q = p + Vector((rng.uniform(-0.24, 0.24), rng.uniform(-0.2, 0.2), rng.uniform(-0.14, 0.14)))
            F.leaf(g, q, F.rdir(rng, -0.5, 0.8), F.UP, rng.uniform(0.07, 0.11), rng.uniform(0.04, 0.055), 0.2,
                   F.mix(F.lin("#2F5A1E"), F.lin("#74A540"), rng.random()), rng, nl=2)
    for i, p in enumerate(path):
        if i % 3 == 0:
            for sx in (-1, 1):
                q = p + Vector((sx * rng.uniform(0.18, 0.27), rng.uniform(-0.15, 0.15), rng.uniform(-0.1, 0.1)))
                F.bloom_rose(g, q, Vector((sx, 0, 0.35)).normalized(), rng.uniform(0.045, 0.065), "奶白", rng)
    E.mesh_obj("SITE_C_迷宫绿拱门", g.mesh("SITE_C_迷宫绿拱门", F.mats()), (0, 0, 0), 0, 1.0, coll_hi,
               label_zh="迷宫入口绿拱门", float_ok=True)
    tube = [(0.03 * math.cos(2 * math.pi * i / 6), 0.03 * math.sin(2 * math.pi * i / 6)) for i in range(6)]
    o = kit.sweep([tuple(p) for p in [Vector((x, ya, 0.0))] + path + [Vector((x, yb, 0.0))]], tube, mat=E.M["yew"],
                  name="SITE_C_迷宫拱门架", coll=coll)
    kit.tag(o, label_zh="迷宫入口绿拱门", float_ok=True)
    for i, p in enumerate(path[::4]):       # 网页：拱上贴叶簇
        card("迷宫拱门", C_VINE_P if i % 3 == 0 else C_VINE_R, p.x, p.y, p.z - 0.3, 0.62, rot=1.5708, tree=True)


# =========================================================================== 草坪上的玩处
def playhouse(coll, coll_hi):
    """孩子钻得进去的小木屋：敞着门、有窗、窗下花箱、红瓦顶。"""
    x, y = 22.0, 44.2
    w, d, h, rr = 2.3, 1.9, 1.55, 0.85
    wall, white = E.M["paint_cream"], mat.get("白橡木")
    mats4 = (wall, wall, white, white)
    x0, x1, y0, y1 = x - w / 2, x + w / 2, y - d / 2, y + d / 2
    sides = (((x0, y0), (x1, y0), [dict(offset=0.65, width=0.95, height=1.5, sill_wall=0.0),
                                    dict(offset=1.7, width=0.55, height=0.55, sill_wall=0.6)]),
             ((x1, y0), (x1, y1), [dict(offset=0.95, width=0.6, height=0.55, sill_wall=0.6)]),
             ((x1, y1), (x0, y1), []), ((x0, y1), (x0, y0), [dict(offset=0.95, width=0.6, height=0.55, sill_wall=0.6)]))
    for k, (a, b, ops) in enumerate(sides):
        o = kit.wall(a, b, 0.0, h, 0.07, ops, mats4, name="SITE_C_游戏小屋墙_%d" % k, coll=coll, extend=(0.035, -0.035))
        kit.tag(o, role="wall", collide=True, label_zh="游戏小木屋")
    kit.box((w - 0.14, d - 0.14, 0.03), (x, y, 0.0), None, white, "SITE_C_游戏小屋地板", coll, anchor="bottom")
    pitch = math.atan2(rr, w / 2)
    half = w / 2 + 0.22
    for s in (-1, 1):
        o = kit.box((half / math.cos(pitch), d + 0.36, 0.06), (x + s * half / 2, y, h + rr - half / 2 * math.tan(pitch) + 0.03),
                    (0, s * math.degrees(pitch), 0), E.M["roof_red"], "SITE_C_游戏小屋屋面", coll)
        kit.tag(o, role="roof", label_zh="游戏小木屋")
    for yy in (y0, y1):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((x0, yy, h), (x1, yy, h), (x, yy, h + rr))]
        bm.faces.new(vs)
        o = E.mesh_from_bm(bm, "SITE_C_游戏小屋山墙", [E.M["paint_blue"]], coll, float_ok=True)
        kit.uv_world_box(o)
    # 门扇开着靠在外墙、窗框、花箱
    kit.box((0.05, 0.95, 1.47), (x0 + 0.15, y0 - 0.515, 0.02), None, E.M["paint_blue"], "SITE_C_游戏小屋门", coll,
            anchor="bottom")
    wx = x0 + 1.7
    for dz in (0.6, 1.13):
        o = kit.box((0.66, 0.1, 0.04), (wx, y0, dz), None, E.M["paint_blue"], "SITE_C_游戏小屋窗框", coll, anchor="bottom")
        kit.tag(o, float_ok=True)
    for dx in (-0.3, 0.0, 0.3):
        kit.box((0.035, 0.06, 0.55), (wx + dx, y0, 0.6), None, E.M["paint_blue"], "SITE_C_游戏小屋窗棂", coll,
                anchor="bottom")
    kit.box((0.72, 0.18, 0.15), (wx, y0 - 0.13, 0.44), None, mat.get("胡桃木_深"), "SITE_C_游戏小屋花箱", coll, anchor="bottom")
    place("郁金香_2", wx, y0 - 0.13, 0.5, 0, 0.42, "花岛", "花")
    for i, (dx, dy) in enumerate(((-1.55, -0.7), (-1.6, 0.35), (1.55, -0.55), (1.6, 0.6), (0.5, 1.4), (-0.6, 1.4))):
        place("长境%s_%d_%d" % ("前" if i < 4 else "中", i % 4, i % 2), x + dx, y + dy, 0.0, None, 0.75, "花岛", "花")
    for i in range(4):
        o = kit.cylinder(0.19, 0.035, (x - 0.5 + 0.12 * (i % 2), y0 - 0.55 - i * 0.48, 0.0), None, "石灰岩_光面",
                         "SITE_C_游戏小屋汀步", coll, segments=14)
    _collider(coll, "游戏小屋_北", x, y1, w, 0.1, 2.3)
    for sx in (x0, x1):
        _collider(coll, "游戏小屋_侧", sx, y, 0.1, d, 2.3)
    signboard(coll, x + 1.95, y - 1.5, "s", "小木屋")
    _circ(x, y, 2.4)


def swing_frame(coll, coll_hi):
    """两个座位的秋千架。"""
    x, y = -17.6, 46.6
    wood, seat = mat.get("胡桃木_深"), E.M["roof_red"]
    for xx in (x - 1.7, x + 1.7):
        for dy in (-0.9, 0.9):
            E.beam3d((xx, y + dy, 0.0), (xx, y, 2.4), 0.1, wood, "SITE_C_秋千架腿", coll, float_ok=True)
        _collider(coll, "秋千架腿", xx, y, 0.2, 1.8, 2.4)
    E.beam3d((x - 1.85, y, 2.4), (x + 1.85, y, 2.4), 0.13, wood, "SITE_C_秋千架梁", coll, float_ok=True)
    rope = E.M["rope"]
    for k, sx in enumerate((x - 0.75, x + 0.75)):
        o = kit.beveled_box((0.55, 0.24, 0.05), (sx, y, 0.5), None, seat, "SITE_C_秋千板", coll, anchor="bottom")
        ropes = [E.beam3d((sx + dx, y, 0.54), (sx + dx, y, 2.36), 0.022, rope, "SITE_C_秋千绳", coll)
                 for dx in (-0.24, 0.24)]
        _one_piece("SITE_C_秋千板_%d" % (k + 1), [o] + ropes, [o] + ropes, (sx, y, 2.36), coll, "秋千架")
    _circ(x, y, 2.3)


def path_box(coll_hi):
    """后门大路两边的矮黄杨镶边（英式花境的样子），留两道口子进草坪。高 0.28，跨得过去。"""
    coll_web = bpy.data.collections["SITE_C_网页"]
    for x in (-2.25, 2.25):
        for ya, yb in ((32.6, 38.0), (39.4, 44.4), (45.8, 50.2)):
            E.hedge_both((x, ya), (x, yb), 0.3, 0.28, "SITE_C_路边黄杨篱", coll_hi, coll_web, E.M["box"], "路边黄杨镶边")


def lawn_play(coll, coll_hi):
    path_box(coll_hi)
    playhouse(coll, coll_hi)
    swing_frame(coll, coll_hi)
    for x, y, s in ((-13.6, 48.9, 0.9), (29.4, 47.6, 1.0), (17.6, 49.4, 0.85), (-31.0, 37.0, 0.9), (-9.8, 36.0, 0.7),
                    (30.0, 39.0, 0.8)):
        if E.in_zone_r(x, y, 1.0) and not E.near_path(x, y, 1.0) and pano_ok(x, y, 0.5, 2.0):
            put_tree("sakura", x, y, 0.0, coll_hi, "开花的树", scale=s)
            _circ(x, y, 0.8)
            for i in range(5):
                a = i * 1.2566
                place("蓝铃_%d" % (i % 3) if i % 2 else "郁金香_%d" % (i % 3), x + 0.8 * math.cos(a), y + 0.8 * math.sin(a),
                      0.0, None, 0.55, "花岛", "花")

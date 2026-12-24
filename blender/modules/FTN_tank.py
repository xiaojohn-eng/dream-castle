# -*- coding: utf-8 -*-
"""FTN 大鱼缸（第七版）：中间 18 m 抬成露出地面的大鱼墙（孩子站着平视），两头还是齐地的观鱼池（低头看）。"""
import math
import random

import bpy
import bmesh
from mathutils import Vector

import FTN_tex as T
import FTN_fish as FS
import FTN_garden as G
import FTN_reef as R

RX = 9.0                 # 抬高段半宽
HW = 1.62                # 抬高段水面
TOP = 1.78               # 抬高段亚克力顶
BEAM = 0.18


def boxes(F, name, parts, m):
    """几个长方体合成一个网格物体（保住原来的节点名）。"""
    bm = bmesh.new()
    for x0, x1, y0, y1, z0, z1 in parts:
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r["verts"]:
            v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0),
                           (z0 + z1) / 2 + v.co.z * (z1 - z0)))
    return F.mesh_obj(name, bm, m, 30.0)


# ------------------------------------------------------------ 珊瑚
def _cmat(F, hexc):
    nm = "FTN_珊瑚_" + hexc[1:]
    m = bpy.data.materials.get(nm)
    if m:
        return m
    m = F.P(hexc, 0.55).copy()
    m.name = nm
    bs = F._bsdf(m)
    col = bs.inputs["Base Color"].default_value
    bs.inputs["Emission Color"].default_value = col[:]
    bs.inputs["Emission Strength"].default_value = 0.16
    return m


def coral(F, name, kind, hexc, seed, lod=0):
    rr = random.Random(seed)
    bm = bmesh.new()
    less = (0, 1, 2)[lod]

    def seg(p, q, r0, r1, n=5):
        F.cyl_bm(bm, tuple(p), tuple(q), r0 * (1 + 0.5 * lod), r1 * (1 + 0.5 * lod), n if not lod else 3)

    def branch(p, d, ln, r, depth, flat=False):
        q = p + d * ln
        seg(p, q, r, r * 0.72)
        if depth == 0:
            if not lod:
                F.ellipsoid(bm, tuple(q), (r * 0.9, r * 0.9, r * 0.9), 5, 3)
            return
        for i in range(2 if depth > 1 else 3):
            nd = d + Vector((rr.uniform(-0.75, 0.75), 0.0 if flat else rr.uniform(-0.75, 0.75), rr.uniform(0.05, 0.6)))
            branch(q, nd.normalized(), ln * rr.uniform(0.66, 0.85), r * 0.72, depth - 1, flat)
    if kind == "branch":
        for i in range(3):
            branch(Vector((rr.uniform(-0.08, 0.08), rr.uniform(-0.08, 0.08), 0)),
                   Vector((rr.uniform(-0.4, 0.4), rr.uniform(-0.4, 0.4), 1)).normalized(), 0.17 * (1 + 0.3 * less), 0.035, 3 - less)
    elif kind == "fan":
        for i in range(3):
            branch(Vector((0, 0, 0)), Vector((-0.55 + 0.55 * i, 0, 1)).normalized(), 0.19 * (1 + 0.3 * less), 0.022, 4 - less, True)
    elif kind == "tube":
        for i in range((8, 6, 3)[lod]):
            a = rr.uniform(0, 6.28)
            rad = rr.uniform(0.0, 0.17)
            h, r = rr.uniform(0.16, 0.5), rr.uniform(0.035, 0.065)
            p = Vector((rad * math.cos(a), rad * math.sin(a), 0))
            q = p + Vector((rr.uniform(-0.08, 0.08), rr.uniform(-0.08, 0.08), h))
            res = bmesh.ops.create_cone(bm, cap_ends=False, segments=(8, 5, 3)[lod], radius1=r * 0.7, radius2=r, depth=(q - p).length)
            M = Vector((0, 0, 1)).rotation_difference((q - p).normalized()).to_matrix().to_4x4()
            M.translation = (p + q) / 2
            bmesh.ops.transform(bm, matrix=M, verts=res["verts"])
    elif kind == "anemone":
        F.ellipsoid(bm, (0, 0, 0.05), (0.2, 0.2, 0.09), (10, 6, 5)[lod], (5, 4, 3)[lod])
        for i in range((46, 14, 6)[lod]):
            a = rr.uniform(0, 6.28)
            rad = math.sqrt(rr.random()) * 0.18
            p = Vector((rad * math.cos(a), rad * math.sin(a), 0.08))
            mid = p + Vector((p.x * 0.5 + rr.uniform(-0.03, 0.03), p.y * 0.5 + rr.uniform(-0.03, 0.03), 0.11))
            q = mid + Vector((p.x * 0.55 + rr.uniform(-0.05, 0.05), p.y * 0.55 + rr.uniform(-0.05, 0.05), 0.07))
            seg(p, mid, 0.017, 0.012, 4)
            seg(mid, q, 0.012, 0.016, 4)
    elif kind == "brain":
        v = F.ellipsoid(bm, (0, 0, 0.1), (0.3, 0.27, 0.22), (26, 10, 6)[lod], (14, 7, 4)[lod])
        for x in v:
            x.co.z = max(x.co.z, 0.0)
            if x.co.z > 0.01:
                a_ = math.atan2(x.co.y, x.co.x)
                k = 1 + 0.17 * math.sin(11 * a_ + 3.2 * math.sin(17 * x.co.z)) + 0.07 * math.sin(31 * x.co.z + 4 * a_)
                x.co.x *= k
                x.co.y *= k
                x.co.z *= 1 + 0.12 * math.sin(7 * a_ + 25 * x.co.x)
    else:                      # plate：层层叠叠的盘珊瑚
        seg(Vector((0, 0, 0)), Vector((0, 0, 0.3)), 0.06, 0.04, 7)
        for i, (dz, r) in enumerate(((0.1, 0.3), (0.21, 0.23), (0.31, 0.16))):
            res = bmesh.ops.create_cone(bm, cap_ends=not lod, segments=(18, 9, 6)[lod], radius1=r * 0.25, radius2=r, depth=0.045)
            ox, oy = rr.uniform(-0.09, 0.09), rr.uniform(-0.09, 0.09)
            for vv in res["verts"]:
                a = math.atan2(vv.co.y, vv.co.x)
                wob = 1 + 0.12 * math.sin(5 * a + i)
                vv.co = Vector((vv.co.x * wob + ox, vv.co.y * wob + oy, vv.co.z + dz + 0.02 * math.sin(3 * a)))
    o = F.mesh_obj(name, bm, _cmat(F, hexc), 60)
    o.data["ftn_proto"] = "coral|%s|%s|%d" % (kind, hexc, seed)
    return o


def bubbles(F, name, x, y, z0, z1, seed):
    rr = random.Random(seed)
    bm = bmesh.new()
    z = z0
    while z < z1:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rr.uniform(0.012, 0.028), matrix=__import__(
            "mathutils").Matrix.Translation((x + rr.gauss(0, 0.05), y + rr.gauss(0, 0.04), z)))
        z += rr.uniform(0.04, 0.12)
    m = F.own_mat("FTN_气泡", (0.9, 0.97, 1.0), 0.02, 0.0, 1.1, None, None, 0.45)
    bs = F._bsdf(m)
    bs.inputs["Emission Color"].default_value = (0.8, 0.95, 1.0, 1.0)
    bs.inputs["Emission Strength"].default_value = 0.5
    o = F.mesh_obj(name, bm, m, 80)
    F.tg(o, float_ok=True)
    return o


def starfish(F, name, hexc, seed):
    rr = random.Random(seed)
    bm = bmesh.new()
    mid = bm.verts.new((0, 0, 0.05))
    ring = []
    for i in range(10):
        a = math.pi * i / 5
        r = (0.19 if i % 2 == 0 else 0.065) * rr.uniform(0.9, 1.1)
        ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), 0.012 if i % 2 == 0 else 0.028)))
    for i in range(10):
        bm.faces.new((mid, ring[i], ring[(i + 1) % 10]))
    return F.mesh_obj(name, bm, _cmat(F, hexc), 60)


# ------------------------------------------------------------ 主体
def build(F):
    kit, tg, ZW, TF = F.kit, F.tg, F.ZW, F.TANK_FLOOR
    x0, x1, y0, y1 = F.POOL
    rng = random.Random(909)
    kit.use(kit.collection("FTN_泳池", F.CODE))
    mos, stone = F.M_MOSAIC, F.M_STONE
    F.bx("FTN_鱼缸_下槽座", -15.0, 15.0, 71.85, 72.45, TF - 0.17, ZW - 1.6, mos)
    glass = F.own_mat("FTN_亚克力", (0.72, 0.92, 1.0), 0.0, 0.0, 1.49, None, "glass", 0.075)
    acr = boxes(F, "FTN_鱼缸_亚克力墙", [(-15.0, -RX, 72.0, 72.3, ZW - 1.7, 0.1), (-RX, RX, 72.0, 72.3, ZW - 1.7, TOP),
                                     (RX, 15.0, 72.0, 72.3, ZW - 1.7, 0.1)], glass)
    tg(acr, role="glass", web_role="glass", label_zh="超白亚克力整板（长 30 m，中间 18 m 抬到 1.8 m 高，上下嵌槽）",
       clickable=True, collide=True, x_note="泳池和鱼缸水不相通")
    o = boxes(F, "FTN_鱼缸_北观景墙", [(-RX, RX, 76.3, 76.5, -0.06, TOP)], glass)
    tg(o, role="glass", web_role="glass", label_zh="鱼缸北面观景墙（站在走道上平视看鱼）", clickable=True, collide=True)
    o = boxes(F, "FTN_鱼缸_隔水墙", [(-RX - 0.18, -RX, 72.3, 76.3, TF, TOP), (RX, RX + 0.18, 72.3, 76.3, TF, TOP)], glass)
    tg(o, role="glass", web_role="glass", label_zh="鱼缸端头玻璃墙", collide=True)
    for yy in ((71.93, 72.0), (72.3, 72.37)):
        F.bx("FTN_鱼缸_下嵌槽压条", -15.0, 15.0, yy[0], yy[1], ZW - 1.6, ZW - 1.52, F.m_channel())
        F.bx("FTN_鱼缸_上嵌槽压条", -15.0, 15.0, yy[0], yy[1], -0.06, 0.0, F.m_channel())
    # 上口梁：两头齐地 0.42 高，中间架在玻璃顶上
    o = boxes(F, "FTN_鱼缸_上口压梁", [
        (-15.45, -RX - 0.18, 71.85, 72.45, 0.0, 0.42), (RX + 0.18, 15.45, 71.85, 72.45, 0.0, 0.42),
        (-RX - 0.3, RX + 0.3, 71.88, 72.42, TOP, TOP + BEAM), (-RX - 0.3, RX + 0.3, 76.2, 76.62, TOP, TOP + BEAM),
        (-RX - 0.3, -RX + 0.06, 72.42, 76.2, TOP, TOP + BEAM), (RX - 0.06, RX + 0.3, 72.42, 76.2, TOP, TOP + BEAM)], T.m_marble())
    kit.bevel(o, 0.015, 2)
    tg(o, label_zh="鱼缸上口石梁（压住亚克力）", collide=True)
    # 北面石座、金属立挺（抬高段的框）
    F.bx("FTN_鱼缸_观景墙石座", -RX - 0.3, RX + 0.3, 76.5, 76.6, 0.02, 0.13, T.m_marble(), 0.01)
    mull = None
    for xx in (-RX - 0.09, RX + 0.09):
        w = 0.2 if abs(xx) > 8 else 0.07
        o = F.bx("FTN_鱼缸_观景墙立挺", xx - w / 2, xx + w / 2, 76.47, 76.55, 0.02, TOP, F.m_channel(), 0.006)
    F.bx("FTN_鱼缸_底板", -15.45, 15.45, 72.0, 76.6, TF - 0.17, TF, mos)
    bk = F.P("#1F6F98", 0.6).copy()
    bk.name = "FTN_鱼缸内壁蓝"
    F._bsdf(bk).inputs["Emission Color"].default_value = (0.02, 0.18, 0.3, 1.0)
    F._bsdf(bk).inputs["Emission Strength"].default_value = 0.6
    F.bx("FTN_鱼缸_后墙", -15.45, 15.45, 76.3, 76.6, TF - 0.17, -0.06, bk)
    F.bx("FTN_鱼缸_东端墙", 15.0, 15.45, 72.3, 76.3, TF - 0.17, -0.06, bk)
    F.bx("FTN_鱼缸_西端墙", -15.45, -15.0, 72.3, 76.3, TF - 0.17, -0.06, bk)
    o = F.bx("FTN_鱼缸_白沙", -15.0, 15.0, 72.3, 76.3, TF, TF + 0.08, R.caustic_sand())
    tg(o, role="floor", label_zh="鱼缸白沙")
    # 抬高段中间的蓝色背景墙（上亮下深，带光柱），两面都看得见
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for yy, flip in ((74.30, False), (74.42, True)):
        a, b = -RX + 0.02, RX - 0.02
        vs = [bm.verts.new(p) for p in ((a, yy, TF), (b, yy, TF), (b, yy, HW - 0.04), (a, yy, HW - 0.04))]
        f = bm.faces.new(vs if not flip else vs[::-1])
        for l in f.loops:
            l[uvl].uv = ((l.vert.co.x - a) / 4.5, (l.vert.co.z - TF) / (HW - 0.04 - TF) * 0.985 + 0.007)
    spine = G.raw_obj(F, "FTN_鱼缸_蓝背景墙", bm, T.m_tankblue_far())
    tg(spine, label_zh="鱼缸中间的造景背景墙")
    # 水体
    o = F.bx("POOL_WATER", x0 + 0.005, x1 - 0.005, y0 + 0.005, 71.995, ZW - 0.03, ZW, F.water_variant(F.M_W_POOL))
    F.water(o, "有鱼的大泳池（30×14 m，恒温）", "pool")
    o = boxes(F, "FISHPOOL_WATER", [(-14.995, -RX - 0.19, 72.305, 76.295, ZW - 0.03, ZW),
                                    (-RX + 0.005, RX - 0.005, 72.305, 76.295, HW - 0.02, HW),
                                    (RX + 0.19, 14.995, 72.305, 76.295, ZW - 0.03, ZW)],
              F.water_variant(F.M_W_POND))
    F.water(o, "大鱼缸（长 30 m，锦鲤和热带鱼）", "aquarium")

    # ---- 造景：礁石墙、珊瑚、软珊瑚、光束（FTN_reef）+ 水草、气泡、海星
    kit.use(kit.collection("FTN_鱼缸造景", "FTN_泳池"))
    zf = TF + 0.06
    R.reef(F, rng)
    weed = F.seaweed_proto("FTN_鱼缸_水草丛", 12, 0.6, 1.5, 0.3, F.P("#4E9E3C", 0.55), wid=(0.08, 0.14))
    weed2 = F.seaweed_proto("FTN_鱼缸_水草丛_浅", 10, 0.4, 1.0, 0.25, F.P("#8CCB45", 0.55), wid=(0.07, 0.12))
    for i in range(40):
        north = i % 3 != 0
        xx = rng.uniform(-RX + 0.3, RX - 0.3) if i < 30 else rng.choice((-1, 1)) * rng.uniform(9.6, 14.6)
        yy = rng.uniform(74.5, 76.15) if north else rng.uniform(72.5, 74.2)
        pr = weed if i % 2 == 0 else weed2
        if i < 2:
            pr.location = (xx, yy, zf)
        else:
            kit.dup(pr, (xx, yy, zf), rng.uniform(0, 360), rng.uniform(0.8, 1.3))
    for i, x in enumerate((-6.4, -1.9, 3.1, 7.2)):
        bubbles(F, "FTN_鱼缸_气泡_%d" % (i + 1), x, 74.65, zf + 0.3, HW - 0.1, 30 + i)
        bubbles(F, "FTN_鱼缸_气泡_南_%d" % (i + 1), x + 1.3, 74.1, zf + 0.3, HW - 0.1, 60 + i)

    # ---- 鱼
    def rect(a, b, c, d):
        return [(a, c), (b, c), (b, d), (a, d)]
    north = rect(-RX + 0.9, RX - 0.9, 75.0, 75.75)
    south = rect(-RX + 0.9, RX - 0.9, 72.85, 73.6)
    zn, zs = (0.2, 1.35), (-1.3, 1.3)
    wing_w, wing_e = rect(-14.5, -RX - 0.7, 72.8, 75.8), rect(RX + 0.7, 14.5, 72.8, 75.8)
    zwing = (TF + 0.4, ZW - 0.22)
    koi_at = [(wing_w, zwing)] * 5 + [(wing_e, zwing)] * 5 + [(south, zs)] * 2 + [(north, (0.15, 0.6))] * 2
    for i, (poly, zr) in enumerate(koi_at):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        zz = rng.uniform(zr[0], zr[1]) if poly not in (wing_w, wing_e) else rng.uniform(-0.75, -0.35)
        F.fish("koi", (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)), zz), rng.uniform(0, 360), "koi",
               poly, zr, "鱼缸里的锦鲤", "FISHPOOL_WATER", scale=rng.uniform(0.75, 1.15))
    plan_ = [("blue_tang", -5.6, 75.35, 1.0, 6, 0.30, north, zn), ("yellow_tang", -1.4, 75.45, 0.55, 6, 0.27, north, zn),
             ("anthias", 2.6, 75.25, 1.15, 7, 0.24, north, zn), ("damsel", 6.0, 75.4, 0.7, 7, 0.23, north, zn),
             ("butterflyfish", -5.0, 73.2, 0.3, 6, 0.30, south, zs), ("gramma", -0.8, 73.1, -0.5, 7, 0.24, south, zs),
             ("discus", 3.4, 73.25, 0.8, 5, 0.34, south, zs), ("angelfish", 6.6, 73.2, -0.2, 5, 0.34, south, zs)]
    for i, (sp, x, y, z, n_, L, poly, zr) in enumerate(plan_):
        FS.school(F, "FTN_鱼缸_热带鱼群_%d" % (i + 1), sp, (x, y, z), n_, L, poly, zr, 60 + i)
    fin = None
    for o in list(kit.collection("FTN_鱼缸造景").objects):      # 鱼鳍半透明
        if o.name.endswith("_鳍"):
            if fin is None:
                fin = o.data.materials[0].copy()
                fin.name = "FTN_鱼鳍_透"
                bs = F._bsdf(fin)
                for l in list(bs.inputs["Alpha"].links):
                    fin.node_tree.links.remove(l)
                bs.inputs["Alpha"].default_value = 0.6
                fin.surface_render_method = "BLENDED"
            o.data.materials[0] = fin
    R.sea_life(F, rng)
    protos = {"clown": FS.baked_asset(F, "fish_clown", 0.30), "goldfish": FS.baked_asset(F, "goldfish_ryukin", 0.40),
              "comet": FS.baked_asset(F, "goldfish_comet", 0.46), "betta": FS.baked_asset(F, "fish_betta", 0.30),
              "angel_big": FS.one(F, "_angel", "angelfish", 0.55, 5), "discus_big": FS.one(F, "_discus", "discus", 0.46, 6),
              "tang_big": FS.one(F, "_tang", "blue_tang", 0.48, 7)}
    zh = {"clown": "小丑鱼", "goldfish": "琉金金鱼", "comet": "彗星金鱼", "betta": "斗鱼", "angel_big": "神仙鱼",
          "discus_big": "七彩神仙鱼", "tang_big": "蓝倒吊"}
    singles = [("clown", -3.3, 0.45), ("clown", -2.8, 0.68), ("clown", 1.0, 0.35), ("clown", 1.6, 0.55),
               ("goldfish", -7.0, 0.45), ("goldfish", 0.2, 0.95), ("goldfish", 4.4, 0.4), ("comet", -4.3, 0.3),
               ("comet", 3.6, 1.2), ("betta", -0.3, 0.42), ("betta", 5.1, 1.05), ("angel_big", -2.0, 1.02),
               ("angel_big", 7.3, 0.9), ("discus_big", 0.9, 0.78), ("tang_big", -6.2, 0.55)]
    for i, (key, x, z) in enumerate(singles):
        FS.add(F, protos[key], (x, rng.uniform(75.05, 75.95), z), rng.choice((90, -90)) + rng.uniform(-22, 22), key,
               north, zn, "鱼缸里的" + zh[key], "FISHPOOL_WATER")
    for i, (key, x, z) in enumerate((("clown", -6.0, -1.0), ("clown", 2.0, -0.9), ("goldfish", -2.6, 0.9),
                                     ("comet", 5.0, -0.6), ("angel_big", -7.4, 0.2), ("tang_big", 1.4, 0.5))):
        FS.add(F, protos[key], (x, rng.uniform(72.6, 73.5), z), rng.choice((90, -90)) + rng.uniform(-22, 22), key,
               south, zs, "鱼缸里的" + zh[key], "FISHPOOL_WATER")
    for p in protos.values():
        bpy.data.objects.remove(p, do_unlink=True)
    # 沙地上的海星和小卵石
    star = [starfish(F, "FTN_鱼缸_海星_%d" % i, c, 40 + i) for i, c in enumerate(("#FF6A2B", "#E8364F", "#7C5CFF"))]
    sp_ = G.Placer(F)
    for i in range(16):
        x = rng.uniform(-14.5, 14.5)
        yy = rng.choice((rng.uniform(75.5, 76.15), rng.uniform(72.45, 73.2)))
        sp_.put(star[i % 3], None, (x, yy, TF + 0.085), rng.uniform(0, 360), rng.uniform(0.8, 1.5))
    low = G.rock_low(F)
    for i in range(70):
        x = rng.uniform(-14.8, 14.8)
        yy = rng.uniform(72.4, 76.2)
        w = rng.uniform(0.1, 0.34)
        sp_.put(low[i % len(low)], "FTN_鱼缸_卵石", (x, yy, TF + 0.06), rng.uniform(0, 360), (w, w * 0.75, w * 0.5))

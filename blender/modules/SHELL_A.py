# -*- coding: utf-8 -*-
"""
SHELL_A.py —— 梦想城堡别墅 · 外壳·墙板洞与塔身（第 2 版第 1 波，照 _template.py 抄）

范围：建模说明书 2.1 + 总图改动–E3（优先于总图）。
  - 照 walls 表出墙（exterior/interior/glass/parapet/weir/pool_wall；virtual 不建；屋顶玻璃亭四面玻璃墙归 ATR 不建）
  - 照 openings 表开洞（rect/arch/round），窗台从完成面量，用 plan.py 的 sill_wall（改动）
  - 结构板顶 = floor_z − 0.03；屋面结构板顶 9.15
  - 四座 16 边角塔、两座 12 边楼梯塔（墙厚 0.3，改动）9.15 以上塔身；门楼塔垛口护墙、四个小角塔塔身
  - 楼梯塔（30 步）和门楼塔里的螺旋石梯
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SHELL_A.py" -- [--no-render]
产物：blender/out/SHELL_A.blend / .glb / -手机.glb / -碰撞.glb / .stats.json / .自查.json；检查图 qa/modules/SHELL_A/
"""
import os
import sys
import math
import json

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy     # noqa: E402
import bmesh   # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
import kit     # noqa: E402
import mat     # noqa: E402,F401
import plan    # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import SHELL_A_石墙 as sq  # noqa: E402

CODE = "SHELL_A"
NAME_ZH = "外壳·墙板洞与塔身"
P = CODE + "_"

STONE, SMOOTH, PLASTER = "石灰岩_米白", "石灰岩_光面", "灰泥_白"
GLASS, STEEL = "玻璃_清", "漆金属_黑"
OUTDOOR = {"outside", "RF_DECK_S", "RF_DECK_W", "RF_DECK_E", "RF_POOLDECK"}
FAMILY = {"exterior": "ext", "parapet": "ext", "pool_wall": "pool", "weir": "pool", "interior": "int", "glass": "glass"}
LABEL = {"exterior": "外墙", "interior": "内墙", "parapet": "女儿墙", "pool_wall": "泳池池壁", "weir": "泳池溢水堰",
         "glass": "玻璃隔墙"}
BEV = {"ext": 0.02, "pool": 0.02, "int": 0.01, "glass": 0.0}   # 各类墙的倒角宽
STAIR_TOWER_T = 0.3          # 改动：楼梯塔墙厚 0.3（外半径 2.5 不变，内皮 2.2）
DEV = []                     # 和总图不一样、或需要别的块知道的地方
SKIPPED = []
COLL = []                    # 碰撞体原料
QA_LAMPS = []


def dev(s):
    DEV.append(s)
    kit.log("说明：" + s)


FIX = {"open_edges_before": 0, "open_edges_after": 0, "objs_fixed": [], "degenerate_before": 0,
       "degenerate_after": 0}


def close_mesh(obj):
    """检查 P3-3：合并重点、把开口边补成面（烘焙光照不漏光），记前后开口边数。"""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bnd = [e for e in bm.edges if e.is_boundary]
    n0 = len(bnd)
    if bnd:
        bmesh.ops.holes_fill(bm, edges=bnd, sides=0)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])   # 补出来的细缝面多是零面积
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    n1 = sum(1 for e in bm.edges if e.is_boundary)
    bm.to_mesh(me)
    bm.free()
    me.update()
    FIX["open_edges_before"] += n0
    FIX["open_edges_after"] += n1
    if n0:
        FIX["objs_fixed"].append("%s:%d→%d" % (obj.name, n0, n1))
    return obj


REVEAL_UV = {"faces": 0}


def level_grain_uv(obj, mat_index=None):
    """检查 P3-1：石灰岩_光面 贴图里纹路是横的；洞口侧壁这类竖直窄面原来的 UV 方向各面不一，纹路竖着走像木纹。
    把竖直面重铺成 u = 沿面水平方向的米数、v = 高度（米），纹路一律横走；同一套图片，网页版也照样导出。"""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    n = 0
    for f in bm.faces:
        if mat_index is not None and f.material_index != mat_index:
            continue
        nz = f.normal
        if abs(nz.z) > 0.5:
            continue
        th = Vector((-nz.y, nz.x, 0.0))
        if th.length < 1e-6:
            continue
        th.normalize()
        for lp in f.loops:
            co = obj.matrix_world @ lp.vert.co
            lp[uvl].uv = (co.dot(th), co.z)
        n += 1
    bm.to_mesh(me)
    bm.free()
    REVEAL_UV["faces"] += n


def bev_flat(obj, width, seg):
    """倒角 + 平面着色：墙面开洞后三角化出细长三角，平滑法线会在拱窗顶拉出一道黑纹，墙一律平面着色。"""
    close_mesh(obj)
    level_grain_uv(obj, mat_index=2)                    # 洞口侧边和墙顶（kit.wall 材质槽 2 = 石灰岩_光面）
    kit.bevel(obj, width, seg)
    for m in list(obj.modifiers):
        if m.type == "WEIGHTED_NORMAL":
            obj.modifiers.remove(m)
    me = obj.data
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    for p in me.polygons:
        p.use_smooth = False
    for m in obj.modifiers:
        if m.type == "BEVEL" and hasattr(m, "harden_normals"):
            m.harden_normals = False
    return obj


def is_stair_tower_wall(w):
    return any("STAIR" in r for r in (w.get("rooms") or []))


E5_PARAPET = {"WRF_011": dict(z=(9.15, 11.65), t=0.4)}     # 改动：按女儿墙建
E6_ROOF = {"WRF_012", "WRF_013", "WRF_014"}                  # 改动：池壁、溢水堰归 ROOF
E11_GLASS_TOP = 13.95                                         # 改动：屋顶玻璃亭玻璃墙顶
TURRET_TOP = 20.0                                             # 改动：小角塔塔身墙顶
ZONE_TOP, ZONE_OUT = 20.0, 0.5                                # 改动/E7：越界自查上限 20.0、外凸余量 0.5
ZONE_BOTTOM = -0.55                                           # 改动：电梯底坑坑底板底
E18_HOLE = ((25.056, -1.580), 0.9)
E35_HOLE = ((-23.052, -1.202), 0.636)
H14_WALLS = {"WF1_134"}                                        # 加防撞条的玻璃隔墙
H14_BANDS = ((0.90, 1.00), (1.45, 1.55))                       # 离完成面，和 SHELL_B 第三版一致
H14_LOG = []
GATE_RING = ((-2.4, 2.0), 1.63)                                # ROOF 梯井护栏圈                         # 改动 / T_SW 滑梯穿二层板                            # 改动：T_SE 秘密基地小旋梯洞
ELEV_PIT_Z = -0.35                                            # 改动：坑底
STREAKS = []                                                  # 外窗雨痕贴片的原料（只进高精版）
# 米白石材贴图（3 m 一张）里每一皮的竖缝位置（米，从左量；皮从上往下数，每皮 0.6 m），照 AO 图量的
STONE_JOINTS = [[0.582, 1.475, 2.36], [0.132, 1.025, 1.907], [0.512, 0.807, 1.70, 2.60],
                [0.338, 1.04, 1.405, 2.174], [0.016, 0.877, 1.778]]


def wall_kind(w):
    return "parapet" if w["id"] in E5_PARAPET else w["kind"]


def wall_t(w):
    if w["id"] in E5_PARAPET:
        return E5_PARAPET[w["id"]]["t"]
    if w["kind"] == "exterior" and is_stair_tower_wall(w):
        return STAIR_TOWER_T
    return float(w["thickness"])


def wall_z(w):
    """内墙、玻璃隔墙落到结构板顶（floor_z−0.03），一层内墙顶收到二层结构板顶，免得悬空和层间重叠闪烁。
    屋顶玻璃亭玻璃墙：底 = 玻璃亭完成面 −0.03（下面有收边梁托着），顶 13.95（改动）。"""
    if w["id"] in E5_PARAPET:
        return E5_PARAPET[w["id"]]["z"]
    z0, z1 = float(w["z"][0]), float(w["z"][1])
    if w["kind"] in ("interior", "glass") and w["level"] in ("F1", "F2"):
        z0 = plan.floor_z(w["level"]) - 0.03
        if w["level"] == "F1":
            z1 = plan.floor_z("F2") - 0.03
    if w["kind"] == "glass" and w["level"] == "RF":
        z0, z1 = plan.floor_z("RF") - 0.03, E11_GLASS_TOP
    return z0, z1


def _key(p):
    return (round(p[0], 3), round(p[1], 3))


def joint_ext(walls):
    """墙角搭接：同类同厚的两段墙在端点相接时，各自延长到外角点再缩 1 mm（外角严丝合缝，
    端头面藏进另一段墙里，90° 角也不会共面闪烁）；直线相接、T 形和十字接头不延长。"""
    idx = {}
    for w in walls:
        for e, p in ((0, w["p0"]), (1, w["p1"])):
            idx.setdefault((w["level"], _key(p)), []).append((w, e))
    out = {}
    for w in walls:
        t = wall_t(w)
        res = []
        for e, p in ((0, w["p0"]), (1, w["p1"])):
            q = w["p1"] if e == 0 else w["p0"]
            u1 = Vector((q[0] - p[0], q[1] - p[1])).normalized()
            parts = [(w2, e2) for (w2, e2) in idx[(w["level"], _key(p))]
                     if w2 is not w and FAMILY.get(wall_kind(w2)) == FAMILY.get(wall_kind(w))]
            same = [x for x in parts if abs(wall_t(x[0]) - t) < 1e-6]
            val = 0.0

            def _u(x):
                w2, e2 = x
                p2 = w2["p0"] if e2 == 0 else w2["p1"]
                q2 = w2["p1"] if e2 == 0 else w2["p0"]
                return Vector((q2[0] - p2[0], q2[1] - p2[1])).normalized()
            straight = [x for x in same if u1.dot(_u(x)) < -math.cos(math.radians(3.0))]
            if straight:
                # 一条直线上的相邻两段：各自多搭一个倒角宽度，端头倒角藏进对方墙里，立面不留竖缝
                val = BEV.get(FAMILY.get(wall_kind(w)), 0.0)
            elif len(same) == 1 or (not same and len(parts) == 1):
                w2, e2 = (same or parts)[0]
                t2 = wall_t(w2)                           # 不同厚的两段（如 0.4 女儿墙接 0.3 女儿墙）也补齐外角
                u2 = _u((w2, e2))
                phi = math.acos(max(-1.0, min(1.0, u1.dot(u2))))
                th = math.pi - phi
                if th > math.radians(3.0):
                    val = (t2 / 2) / math.sin(th) - (t / 2) / math.tan(th) - 0.001
                    val = max(0.0, min(val, 1.0))
            res.append(val)
        out[w["id"]] = tuple(res)
    return out


F2OUT = None


def left_is_inside(w, t):
    n = w["normal"]
    mx, my = (w["p0"][0] + w["p1"][0]) / 2, (w["p0"][1] + w["p1"][1]) / 2
    ins = [r for r in (w.get("rooms") or []) if r not in OUTDOOR]
    d = t / 2 + 0.3
    pl = (mx + n[0] * d, my + n[1] * d)
    pr = (mx - n[0] * d, my - n[1] * d)
    if ins:
        rl = plan.room_at(list(pl), w["level"])
        rr = plan.room_at(list(pr), w["level"])
        if rl and rl["id"] in ins:
            return True
        if rr and rr["id"] in ins:
            return False
    return plan.point_in_polygon(pl, F2OUT)


def wall_openings(w, z0):
    """总图洞口 → kit.wall 洞口。sill_wall 从这段墙底量（改动）。墙底落到结构板顶的（比完成面低 0.03）
    门洞直接开到墙底（面层从门口穿过去），门头高度不变。"""
    out = []
    for o in plan.openings(wall_id=w["id"]):
        h = float(o["height"])
        if h <= 0:
            continue
        sill = float(o.get("sill", 0) or 0)
        sw = float(o["base_z"]) + sill - z0
        shape = o.get("shape") if o.get("shape") in ("rect", "arch", "round") else (
            "arch" if o["kind"] == "arch" else "rect")
        if sill <= 1e-6 and 0 < sw <= 0.031:
            if shape != "round":
                h += sw
            sw = 0.0
        out.append(dict(id=o["id"], offset=float(o["center_offset"]), width=float(o["width"]), height=h,
                        sill_wall=sw, shape=shape, kind=o["kind"]))
    return out


# =========================================================================== 墙
def build_glass_wall(w, t, z0, z1, ops, room, rooms):
    name = P + "玻璃墙_" + w["id"]
    rf = w["level"] == "RF"
    label = "屋顶玻璃亭玻璃墙" if rf else "玻璃隔墙"
    STEEL = "黄铜_拉丝" if rf else globals()["STEEL"]   # 玻璃亭配金色穹顶肋：细黄铜框
    pane = kit.wall(w["p0"], w["p1"], z0, z1, 0.024, ops, GLASS, name)
    kit.tag(pane, role="glass", level=w["level"], room=room, collide=True, label_zh=label,
            x_wall=w["id"], x_kind="glass", x_rooms=",".join(rooms))
    p0, p1 = Vector((w["p0"][0], w["p0"][1], 0)), Vector((w["p1"][0], w["p1"][1], 0))
    d = p1 - p0
    L = d.length
    d.normalize()
    ang = math.degrees(math.atan2(d.y, d.x))
    H = z1 - z0
    fw = 0.05 if rf else 0.07
    if rf:                                               # 玻璃墙下的收边梁：屋面结构板 9.15 → 10.32，托住玻璃
        kb = kit.box((L + 0.3, 0.3, z0 - 9.15), tuple(p0 + d * (L / 2) + Vector((0, 0, 9.15))), ang, PLASTER,
                     name + "_托梁", anchor="bottom")
        kit.tag(kb, role="wall", level="RF", room=room, collide=True, label_zh="玻璃亭玻璃墙托梁", x_wall=w["id"])
        COLL.append(("box", tuple(p0 + d * (L / 2) + Vector((0, 0, 9.15))), (L + 0.3, 0.3, z0 - 9.15), ang))
    parts = []
    for zc in (z0 + 0.04, z1 - 0.04):        # 上下框
        parts.append(kit.box((L, t, 0.08), tuple(p0 + d * (L / 2) + Vector((0, 0, zc))), ang, STEEL, name + "_横框"))
    spans = [(o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2, o) for o in ops]
    pos = []
    n = max(1, int(round(L / 1.5)))
    for i in range(n + 1):
        s = L * i / n
        if any(a - 0.1 < s < b + 0.1 for a, b, _ in spans):
            continue
        pos.append(s)
    for a, b, o in spans:
        pos += [a - fw / 2, b + fw / 2]
        top = z0 + o["sill_wall"] + o["height"]
        parts.append(kit.box((b - a, t, 0.06), tuple(p0 + d * ((a + b) / 2) + Vector((0, 0, top + 0.03))), ang,
                             STEEL, name + "_门头框"))
    src = None
    for s in pos:
        s = min(max(s, fw / 2), L - fw / 2)
        loc = tuple(p0 + d * s + Vector((0, 0, z0 + H / 2)))
        if src is None:
            src = kit.box((fw, t, H), loc, ang, STEEL, name + "_竖梃")
            parts.append(src)
        else:
            parts.append(kit.dup(src, loc, ang))
    for o in parts:
        kit.tag(o, role="wall", level=w["level"], room=room, label_zh=label + "框", x_wall=w["id"])
    if w["id"] in H14_WALLS:
        # 两道磨砂白防撞条，做法和材质照 SHELL_B 第三版（防撞贴_磨砂白、厚 3 mm、离完成面 0.90–1.00、1.45–1.55）。
        # 隔墙两边都是孩子活动的房间（打闹区和宠物间），两面都贴；门洞 OF1_085 的玻璃门扇归 SHELL_B，那段不贴
        band = mat.paint("#F3F6F6", 0.55, name="防撞贴_磨砂白")
        nl = Vector((-d.y, d.x, 0))
        free, a = [], 0.0
        for a_, b_, _ in sorted(spans, key=lambda z: z[0]):
            if a_ > a:
                free.append((a, a_))
            a = max(a, b_)
        if L > a:
            free.append((a, L))
        base = plan.floor_z(w["level"])
        for zb0, zb1 in H14_BANDS:
            for fa, fb in free:
                for sg in (1, -1):
                    c = p0 + d * ((fa + fb) / 2) + nl * (sg * (0.012 + 0.0015)) + Vector((0, 0, base + (zb0 + zb1) / 2))
                    ob = kit.box((fb - fa, 0.003, zb1 - zb0), tuple(c), ang, band, P + "防撞条_" + w["id"])
                    kit.tag(ob, role="glass", level=w["level"], room=room, label_zh="玻璃防撞条", x_wall=w["id"])
                    H14_LOG.append(dict(wall=w["id"], s=[round(fa, 3), round(fb, 3)], side=sg,
                                        z=[round(base + zb0, 3), round(base + zb1, 3)],
                                        p=[round(c.x, 3), round(c.y, 3), round(c.z, 3)], n=[nl.x * sg, nl.y * sg]))
        dev("照 SHELL_B 第三版做法：一层玻璃隔墙 %s 两面各贴两道防撞条「防撞贴_磨砂白」（常数色，不加贴图），"
            "厚 3 mm，离完成面 0.90–1.00、1.45–1.55（绝对高 %.2f–%.2f、%.2f–%.2f），宽 = 门洞两边各段玻璃全宽，"
            "竖梃压在上面；门洞 OF1_085 那段不贴（门扇归 SHELL_B，已加）；碰撞版不加" % (
                w["id"], base + 0.90, base + 1.00, base + 1.45, base + 1.55))


def build_walls():
    walls = []
    for w in plan.walls():
        if w["kind"] == "virtual":
            continue
        if w["id"] in E6_ROOF:
            SKIPPED.append("%s（%s，改动 改归 ROOF）" % (w["id"], LABEL.get(w["kind"], w["kind"])))
            continue
        walls.append(w)
    ext = joint_ext(walls)
    nst = 0
    for w in walls:
        k = wall_kind(w)
        t = wall_t(w)
        if abs(t - float(w["thickness"])) > 1e-6:
            nst += 1
        z0, z1 = wall_z(w)
        ops = wall_openings(w, z0)
        rooms = w.get("rooms") or []
        ins = [r for r in rooms if r not in OUTDOOR]
        room = ins[0] if ins else (rooms[0] if rooms else None)
        if k == "glass":
            build_glass_wall(w, t, z0, z1, ops, room, rooms)
            COLL.append(("wall", w["p0"], w["p1"], z0, z1, 0.1, ops, (0.0, 0.0)))
            continue
        if k in ("interior", "pool_wall", "weir"):
            mats = (PLASTER,) * 4
        elif k == "parapet":
            mats = (STONE, STONE, SMOOTH, STONE)
        elif len(ins) == 2:
            mats = (PLASTER, PLASTER, SMOOTH, PLASTER)
        elif not ins:
            mats = (STONE, STONE, SMOOTH, STONE)
        else:
            li = left_is_inside(w, t)
            mats = (PLASTER, STONE, SMOOTH, STONE) if li else (STONE, PLASTER, SMOOTH, STONE)
            if k == "exterior":
                STREAKS.append((w, t, li, ops, z0))
        name = P + "墙_" + w["id"]
        if w["id"] in E34_WALLS:                         # 改动：景箱洞内的段墙顶降到 3.60
            build_e34_wall(w, k, t, z0, z1, ops, mats, name, ext[w["id"]], room, rooms)
            continue
        try:
            obj = kit.wall(w["p0"], w["p1"], z0, z1, t, ops, mats, name, extend=ext[w["id"]])
        except ValueError as e:
            kit.warn("墙 %s 开洞失败：%s" % (w["id"], e))
            dev("墙 %s 开洞失败，先建成无洞墙：%s" % (w["id"], e))
            obj = kit.wall(w["p0"], w["p1"], z0, z1, t, [], mats, name, extend=ext[w["id"]])
        if k == "interior":
            bev_flat(obj, 0.01, 1)
        else:
            bev_flat(obj, 0.02, 2)
        kit.tag(obj, role="wall", level=w["level"], room=room, collide=True, label_zh=LABEL.get(k, "墙"),
                x_wall=w["id"], x_kind=k, x_rooms=",".join(rooms), x_ops=",".join(o["id"] for o in ops))
        COLL.append(("wall", w["p0"], w["p1"], z0, z1, t, ops, ext[w["id"]]))
    if nst:
        dev("楼梯塔外墙 %d 段墙厚按改动 用 0.3（墙表写 0.6），中线不动，外皮半径 2.5、内皮 2.2"
            "（另含 WRF_011 按 改 0.4）" % nst)
    dev("改动：WRF_011 按女儿墙建，z 9.15–11.65、厚 0.4；改动：WRF_012/013/014（池壁、溢水堰）不建，归 ROOF")
    dev("改动：屋顶玻璃亭 4 段玻璃墙 WRF_020/026/027/029 建到 13.95（底 10.32），2.4 cm 玻璃 + 5 cm 细黄铜竖框"
        "（约 1.5 m 一根）和上下框、门头框；玻璃下面加 0.3 厚托梁 9.15–10.32；4 樘玻璃门只开洞，门扇归 SHELL_B")
    dev("内墙、玻璃隔墙墙底落到结构板顶（floor_z−0.03，比墙表 z0 低 0.03）；一层内墙顶收到 4.92（二层结构板顶）。"
        "落地门洞开到墙底，面层从门口穿过；月洞门 OF2_151 圆心随墙底低 0.03")
    kit.log("墙 %d 段" % len(walls))


E34_WALLS = {"WF1_121", "WF1_124", "WF1_136", "WF1_137", "WF1_145"}
E34_TOP = 3.60
# 二层板景箱洞多边形（= F2_RAIN 房间向里缩 0.35，和二层板开的洞是同一个）
E34_POLY = [(-12.35, 13.35), (-12.35, 24.65), (-20.15, 24.65), (-20.15, 21.15), (-23.65, 21.15), (-23.65, 13.35)]
E34_LOG = []
RAYS = []
GATE_CHECK = {}


def _seg_cuts(p0, p1, poly):
    """墙中线 p0→p1 和多边形边的交点，返回沿墙的距离（米），含两端。"""
    a, b = Vector((p0[0], p0[1])), Vector((p1[0], p1[1]))
    d = b - a
    L = d.length
    out = [0.0, L]
    n = len(poly)
    for i in range(n):
        c, e = Vector(poly[i]), Vector(poly[(i + 1) % n])
        f = e - c
        den = d.x * f.y - d.y * f.x
        if abs(den) < 1e-12:
            continue
        w0 = c - a
        tt = (w0.x * f.y - w0.y * f.x) / den
        uu = (w0.x * d.y - w0.y * d.x) / den
        if -1e-9 <= tt <= 1 + 1e-9 and -1e-9 <= uu <= 1 + 1e-9:
            out.append(min(max(tt, 0.0), 1.0) * L)
    out = sorted(set(round(x, 6) for x in out))
    return out, L


def build_e34_wall(w, k, t, z0, z1, ops, mats, name, ext, room, rooms):
    """按景箱洞多边形把墙切成几段：洞内段墙顶 3.60（托 RAIN 景箱底板 3.60–3.75），洞外段照旧到 z1。
    切点两边各多搭 1 cm（= 内墙倒角宽），倒角藏进对方，墙面不留缝。洞口跨切点就报错。"""
    cuts, L = _seg_cuts(w["p0"], w["p1"], E34_POLY)
    p0 = Vector((w["p0"][0], w["p0"][1], 0))
    d = (Vector((w["p1"][0], w["p1"][1], 0)) - p0) / L
    pieces = []
    for sa, sb in zip(cuts, cuts[1:]):
        if sb - sa < 1e-4:
            continue
        m = p0 + d * ((sa + sb) / 2)
        ins = plan.point_in_polygon((m.x, m.y), E34_POLY, 0)
        if pieces and pieces[-1][2] == ins:
            pieces[-1] = (pieces[-1][0], sb, ins)
        else:
            pieces.append((sa, sb, ins))
    bev = BEV["int"] if k == "interior" else BEV["ext"]
    for i, (sa, sb, ins) in enumerate(pieces):
        e0 = ext[0] if i == 0 else bev
        e1 = ext[1] if i == len(pieces) - 1 else bev
        zt = E34_TOP if ins else z1
        pops = []
        for o in ops:
            a_, b_ = o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2
            if b_ <= sa or a_ >= sb:
                continue
            if a_ < sa - 1e-6 or b_ > sb + 1e-6:
                raise ValueError("洞口 %s 跨了切点" % o["id"])
            q = dict(o)
            q["offset"] = o["offset"] - sa
            pops.append(q)
        pa, pb = p0 + d * sa, p0 + d * sb
        nm = name + ("_洞内" if ins else "_洞外")
        obj = kit.wall((pa.x, pa.y), (pb.x, pb.y), z0, zt, t, pops, mats, nm, extend=(e0, e1))
        if k == "interior":
            bev_flat(obj, 0.01, 1)
        else:
            bev_flat(obj, 0.02, 2)
        kit.tag(obj, role="wall", level=w["level"], room=room, collide=True, label_zh=LABEL.get(k, "墙"),
                x_wall=w["id"], x_kind=k, x_rooms=",".join(rooms), x_ops=",".join(o["id"] for o in pops),
                x_part="景箱洞内（顶 3.60）" if ins else "景箱洞外")
        COLL.append(("wall", (pa.x, pa.y), (pb.x, pb.y), z0, zt, t, pops, (e0, e1)))
        E34_LOG.append(dict(wall=w["id"], s=[round(sa, 3), round(sb, 3)], inside=ins, top=zt,
                            p=[[round(pa.x, 3), round(pa.y, 3)], [round(pb.x, 3), round(pb.y, 3)]],
                            spans=[[o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2] for o in pops]))


def ray_hit(origin, direction, accept, dist=100.0):
    """沿方向打射线，跳过不接受的物体，返回 (命中点, 物体名) 或 None。"""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    org = Vector(origin)
    dv = Vector(direction).normalized()
    left = dist
    for _ in range(80):
        hit, loc, nrm, idx, ob, mtx = sc.ray_cast(dg, org, dv, distance=left)
        if not hit:
            return None
        o = ob.original if ob is not None else None
        if o is not None and accept(o):
            return loc, o.name
        left -= (loc - org).length + 1e-4
        org = loc + dv * 1e-4
        if left <= 0:
            return None
    return None


def e34_e35_rays(tag, accept):
    """射线自核：洞内墙顶 3.60（上面空、下面有墙），洞外墙到 4.92；滑梯洞从上往下打得穿。"""
    res = []
    for it in E34_LOG:
        (x0, y0), (x1, y1) = it["p"]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        # 检查点取这段墙上避开洞口的最长一截的中点（碰撞体在门洞处整段断开）
        free, a = [], 0.0
        for s0_, s1_ in sorted(it.get("spans") or []):
            if s0_ > a:
                free.append((a, s0_))
            a = max(a, s1_)
        if ln > a:
            free.append((a, ln))
        fa, fb = max(free, key=lambda z: z[1] - z[0])
        sm_ = (fa + fb) / 2
        mx, my = x0 + dx / ln * sm_, y0 + dy / ln * sm_
        nx, ny = -dy / ln, dx / ln
        side = (mx + nx * 0.5, my + ny * 0.5)
        h42 = ray_hit((side[0], side[1], 4.2), (-nx, -ny, 0), accept, 0.9)
        h34 = ray_hit((side[0], side[1], 3.4), (-nx, -ny, 0), accept, 0.9)
        if it["inside"]:
            dn = ray_hit((mx, my, 4.5), (0, 0, -1), accept)
            ztop = round(dn[0].z, 3) if dn else None
            ok = (dn is not None and abs(dn[0].z - E34_TOP) < 0.006 and h42 is None and h34 is not None)
            res.append(dict(stage=tag, wall=it["wall"], at=[round(mx, 2), round(my, 2)], part="洞内",
                            top_hit=ztop, hit_4_2=h42 is not None, hit_3_4=h34 is not None, ok=ok))
        else:
            ok = h42 is not None and h34 is not None
            res.append(dict(stage=tag, wall=it["wall"], at=[round(mx, 2), round(my, 2)], part="洞外",
                            hit_4_2=h42 is not None, hit_3_4=h34 is not None, ok=ok))
    (cx, cy), r = E35_HOLE
    dn = ray_hit((cx, cy, 6.0), (0, 0, -1), accept)
    zc = round(dn[0].z, 3) if dn else None
    res.append(dict(stage=tag, check="滑梯洞圆心往下", hit_z=zc, ok=dn is not None and dn[0].z < 4.6))
    for a in range(0, 360, 45):
        px, py = cx + (r - 0.03) * math.cos(math.radians(a)), cy + (r - 0.03) * math.sin(math.radians(a))
        d2 = ray_hit((px, py, 6.0), (0, 0, -1), accept)
        res.append(dict(stage=tag, check="滑梯洞内圈 %d°" % a, hit_z=round(d2[0].z, 3) if d2 else None,
                        ok=d2 is not None and d2[0].z < 4.6))
    px, py = cx + (r + 0.05), cy
    d3 = ray_hit((px, py, 6.0), (0, 0, -1), accept)
    res.append(dict(stage=tag, check="滑梯洞外 5 cm", hit_z=round(d3[0].z, 3) if d3 else None,
                    ok=d3 is not None and abs(d3[0].z - 4.92) < 0.006))
    bad = [x for x in res if not x["ok"]]
    kit.log("射线自核（%s）：%d 条，不过 %d" % (tag, len(res), len(bad)))
    for x in bad:
        print("射线不过：", x)
    return res


def h14_rays(tag, accept):
    """防撞条射线自核：每段每面在条中高横打，先打到的是防撞条；两条之间 1.30 高横打，先打到的是玻璃。"""
    res = []
    for it in H14_LOG:
        x0, y0, z = it["p"]
        nx, ny = it["n"]
        pane = P + "玻璃墙_" + it["wall"]
        half = (it["s"][1] - it["s"][0]) / 2
        h = hm = None
        org = (x0 + nx * 0.5, y0 + ny * 0.5)
        for k in (0.0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05):     # 避开竖梃：挑 1.30 高先打到玻璃本身的一处
            if abs(k) > half - 0.1:
                continue
            ox, oy = x0 + ny * k + nx * 0.5, y0 - nx * k + ny * 0.5
            hm = ray_hit((ox, oy, 1.30), (-nx, -ny, 0), accept, 0.8)
            if hm is not None and hm[1] == pane:
                org = (ox, oy)
                h = ray_hit((ox, oy, z), (-nx, -ny, 0), accept, 0.8)
                break
        ok = (h is not None and "防撞条" in h[1] and hm is not None and hm[1] == pane)
        res.append(dict(stage=tag, check="防撞条", wall=it["wall"], s=it["s"], side=it["side"], z=it["z"],
                        hit=h[1] if h else None, dist=round((Vector((org[0], org[1], z)) - h[0]).length, 4) if h else None,
                        hit_1_30=hm[1] if hm else None, ok=ok))
    bad = [x for x in res if not x["ok"]]
    kit.log("防撞条射线（%s）：%d 条，不过 %d" % (tag, len(res), len(bad)))
    for x in bad:
        print("防撞条射线不过：", x)
    return res


def gate_stair_check():
    """门楼塔石梯谁冒出观星台面 18.00。踏步顶要 ≤ 台面；出台面的中柱、扶手、立杆都要在 ROOF 梯井护栏圈里。"""
    (cx, cy), rr = GATE_RING
    deck = 18.0
    dg = bpy.context.evaluated_depsgraph_get()
    out = dict(deck=deck, ring=[cx, cy, rr])
    parts = {}
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith(P + "石梯_门楼塔"):
            continue
        me = o.evaluated_get(dg).to_mesh()
        mw = o.matrix_world
        for v in me.vertices:
            q = mw @ v.co
            r = math.hypot(q.x - cx, q.y - cy)
            if o.name == P + "石梯_门楼塔":
                key = "中柱" if r <= 0.16 else "踏步"
            elif "扶手" in o.name:
                key = "扶手"
            else:
                key = "栏杆立杆"
            pz = parts.setdefault(key, dict(top=-1e9, r_max_above_deck=0.0, n_above=0))
            pz["top"] = max(pz["top"], q.z)
            if q.z > deck + 1e-6:
                pz["n_above"] += 1
                pz["r_max_above_deck"] = max(pz["r_max_above_deck"], r)
        o.evaluated_get(dg).to_mesh_clear()
    for k, v in parts.items():
        v["top"] = round(v["top"], 3)
        v["r_max_above_deck"] = round(v["r_max_above_deck"], 3)
        v["in_ring"] = v["r_max_above_deck"] <= rr
    out["parts"] = parts
    out["tread_ok"] = parts.get("踏步", {}).get("top", 99) <= deck + 1e-6
    out["ring_ok"] = all(v["in_ring"] for v in parts.values())
    kit.log("门楼梯核查：%s" % json.dumps(out, ensure_ascii=False))
    return out


def e34_audit():
    """一层墙里还有没有别的墙穿过景箱洞多边形（应只有 5 段）。"""
    other = []
    for w in plan.walls("F1"):
        if w["kind"] == "virtual" or w["id"] in E34_WALLS:
            continue
        cuts, L = _seg_cuts(w["p0"], w["p1"], E34_POLY)
        for sa, sb in zip(cuts, cuts[1:]):
            s = (sa + sb) / 2
            x = w["p0"][0] + (w["p1"][0] - w["p0"][0]) * s / L
            y = w["p0"][1] + (w["p1"][1] - w["p0"][1]) * s / L
            if sb - sa > 1e-3 and plan.point_in_polygon((x, y), E34_POLY, -0.01):
                other.append(w["id"])
                break
    return other


# =========================================================================== 门楼塔底石拱门洞（门廊）
def build_porch():
    g = [t for t in plan.towers() if t["id"] == "T_GATE"][0]
    pc = g["porch"]
    aw, ah = float(pc["arch_width"]), float(pc["arch_height"])
    t = 0.6
    e = t / 2 - 0.001
    front = kit.wall((-4.3, -1.2), (4.3, -1.2), 0.0, 4.95, t,
                     [dict(id="门廊石拱", offset=4.3, width=aw, height=ah, sill_wall=0.0, shape="arch")],
                     (PLASTER, STONE, SMOOTH, STONE), P + "门廊_正面石拱墙", extend=(e, e))
    # 从 p0 看 p1（向东）左手 = 北 = 门廊里面
    sides = [kit.wall((-4.3, 0.0), (-4.3, -1.2), 0.0, 4.95, t, [], (STONE, STONE, SMOOTH, STONE),
                      P + "门廊_西侧墙", extend=(0.0, e)),
             kit.wall((4.3, -1.2), (4.3, 0.0), 0.0, 4.95, t, [], (STONE, STONE, SMOOTH, STONE),
                      P + "门廊_东侧墙", extend=(e, 0.0))]
    for o in [front] + sides:
        bev_flat(o, 0.02, 2)
        kit.tag(o, role="wall", level="F1", room="F1_FOYER", collide=True, label_zh="门楼塔底石拱门洞",
                x_kind="porch")
    fl = kit.extrude_polygon([(-4.0, -1.5), (4.0, -1.5), (4.0, -0.3), (-4.0, -0.3)], 0.0, 0.15, SMOOTH,
                             P + "门廊_石地面")
    kit.tag(fl, role="floor", level="F1", label_zh="门廊石地面", collide=True)
    COLL.append(("wall", (-4.3, -1.2), (4.3, -1.2), 0.0, 4.95, t,
                 [dict(offset=4.3, width=aw, height=ah, sill_wall=0.0)], (e, e)))
    COLL.append(("wall", (-4.3, 0.0), (-4.3, -1.2), 0.0, 4.95, t, [], (0, e)))
    COLL.append(("wall", (4.3, -1.2), (4.3, 0.0), 0.0, 4.95, t, [], (e, 0)))
    COLL.append(("slab", [(-4.0, -1.5), (4.0, -1.5), (4.0, -0.3), (-4.0, -0.3)], 0.0, 0.15, []))
    dev("门楼塔底门廊（墙表里没有）按 towers.T_GATE.porch 建：正面 0.6 厚石拱墙（拱 %.1f×%.1f）、两侧墙、"
        "石地面顶 0.15（门廊在 SHELL_A 第 5 块范围）" % (aw, ah))


# =========================================================================== 楼板
def circle(c, r, n=64):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def sector(c, r0, r1, a0, a1, step=5.0):
    n = max(2, int(math.ceil((a1 - a0) / step)))
    angs = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    outer = [(c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a)) for a in angs]
    inner = [(c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a)) for a in reversed(angs)]
    return outer + inner


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def inset(poly, d):
    a = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
            for i in range(len(poly)))
    if a < 0:
        poly = poly[::-1]
    out = []
    n = len(poly)
    for i in range(n):
        pp, p, pn = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e1 = (p - pp).normalized()
        e2 = (pn - p).normalized()
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        k = d / (1 + n1.dot(n2))
        q = p + (n1 + n2) * k
        out.append((q.x, q.y))
    return out


def slab(poly, z0, z1, name, level, label, holes=None, m=PLASTER):
    o = kit.extrude_polygon(poly, z0, z1, m, P + name, holes=holes or None)
    close_mesh(o)
    kit.tag(o, role="floor", level=level, collide=True, label_zh=label)
    COLL.append(("slab", poly, z0, z1, holes or []))
    return o


STAIR_E = dict(c=(26.7, 12.0), cw=False, a0=220.0, hole=(10.0, 150.0), door=15.0)
STAIR_W = dict(c=(-26.7, 12.0), cw=True, a0=320.0, hole=(30.0, 170.0), door=165.0)
GATE_STAIR = dict(c=(-2.4, 2.0), r_in=0.15, r_out=1.5, a0=-90.0, step=22.5)


def build_slabs():
    b = plan.building()
    lo = b["level_outlines"]
    fz1, fz2 = plan.floor_z("F1"), plan.floor_z("F2")
    rs = float(plan.level("RF").get("structure_z", 9.15))
    atr = b["atrium"]
    ac, ar = atr["center"], float(atr["radius"])
    el = b["elevator"]
    ex, ey = el["center"]
    sw_, sd_ = el["size"]
    slab(lo["F1"], 0.0, fz1 - 0.03, "楼板_F1", "F1", "一层结构板",
         [rect(ex - sw_ / 2, ey - sd_ / 2, ex + sw_ / 2, ey + sd_ / 2)])
    # 改动：电梯底坑 1.8×1.8，坑底 −0.35，0.2 厚混凝土坑壁（缓冲器、导轨底座归 ATR）
    conc = mat.paint("#8E8B85", 0.85, name=P + "混凝土_坑壁")
    zb = ELEV_PIT_Z - 0.2
    specs = [((sw_, sd_, 0.2), (ex, ey, zb))]
    for dx, dy, sx, sy in ((0, sd_ / 2 + 0.1, sw_ + 0.4, 0.2), (0, -sd_ / 2 - 0.1, sw_ + 0.4, 0.2),
                           (sw_ / 2 + 0.1, 0, 0.2, sd_), (-sw_ / 2 - 0.1, 0, 0.2, sd_)):
        specs.append(((sx, sy, 0.0 - zb), (ex + dx, ey + dy, zb)))
    for i, (size, loc) in enumerate(specs):
        o = kit.box(size, loc, 0, conc, P + ("电梯底坑_坑底" if i == 0 else "电梯底坑_坑壁"), anchor="bottom")
        kit.tag(o, role="floor" if i == 0 else "wall", level="F1", room="F1_HALL", collide=True,
                label_zh="电梯底坑" + ("坑底" if i == 0 else "坑壁"))
        COLL.append(("box", loc, size, 0.0))
    dev("改动：一层结构板在电梯井 (%.1f, %.1f) 开 %.1f×%.1f 底坑，坑底面 %.2f（0.2 厚坑底板），0.2 厚混凝土坑壁到板底 0.0；"
        "坑壁用常数色混凝土，不加贴图套" % (ex, ey, sw_, sd_, ELEV_PIT_Z))
    rain = [r for r in plan.rooms() if r["id"] == "F2_RAIN"][0]
    holes2 = [circle(ac, ar, 72),
              sector(STAIR_E["c"], 1.0, 2.2, *STAIR_E["hole"]),
              sector(STAIR_W["c"], 1.0, 2.2, *STAIR_W["hole"]),
              inset(rain["polygon"], 0.35),
              circle(E35_HOLE[0], E35_HOLE[1], 40)]
    dev("改动：二层结构板（4.62–4.92）在西南塔 T_SW 开滑梯圆洞，圆心 (%.3f, %.3f)、半径 %.3f"
        "（照 F1B.stats.json 的 x_slide_hole：管外半径 0.586 + 0.05）" % (E35_HOLE[0][0], E35_HOLE[0][1], E35_HOLE[1]))
    slab(lo["F2"], fz2 - 0.03 - 0.30, fz2 - 0.03, "楼板_F2", "F2", "二层结构板", holes2)
    dev("二层结构板在雨林玻璃地板房 F2_RAIN 开洞（房间多边形向里缩 0.35），给 RAIN 的玻璃地板和 +3.75~+4.95 景箱留位")
    dev("二层结构板在两座楼梯塔里开扇形梯井（东 10°–150°、西 30°–170°，半径 1.0–2.2），其余是二层落脚平台")
    rl = b.get("rooflights") or []
    holes_r = [circle(ac, ar, 72), rect(-4.0, -0.9, 4.0, 4.7), circle(E18_HOLE[0], E18_HOLE[1], 32)]
    dev("改动：屋面结构板（顶 9.15）在东南角塔 T_SE 里开 r=%.1f 圆洞，圆心 (%.3f, %.3f)，给 KID 的秘密基地小旋梯"
        % (E18_HOLE[1], E18_HOLE[0][0], E18_HOLE[0][1]))
    for r in rl:
        xs = [p[0] for p in r["polygon"]]
        ys = [p[1] for p in r["polygon"]]
        holes_r.append(rect(min(xs), min(ys), max(xs), max(ys)))
    slab(lo["F2"], rs - 0.30, rs, "楼板_屋面结构", "RF", "屋面结构板（顶 9.15）", holes_r)
    dev("屋面结构板顶 9.15（levels.RF.structure_z），范围 = 二层外墙中线轮廓；开中庭圆洞 r%.1f、琴房采光井、门楼塔内腔；"
        "9.15 以上 1.2 m 架空层和 10.35 平台面归 ROOF/ATR" % ar)
    # 中庭圆洞在屋面层的架空层收边圈（结构反梁），顶 10.32 = 玻璃亭完成面 −0.03
    ring = kit.extrude_polygon(circle(ac, ar + 0.3, 72), rs, plan.floor_z("RF") - 0.03, PLASTER,
                               P + "中庭洞口反梁圈", holes=[circle(ac, ar, 72)])
    kit.tag(ring, role="wall", level="RF", collide=True, label_zh="中庭洞口收边圈")
    COLL.append(("slab", circle(ac, ar + 0.3, 72), rs, plan.floor_z("RF") - 0.03, [circle(ac, ar, 72)]))
    dev("中庭圆洞屋面层加一圈 0.3 厚收边反梁（9.15–10.32），把 1.2 m 架空层的洞口边封住")
    # 门楼塔内：屋顶层钟房楼板、塔顶观星台楼板（都开螺旋梯井）
    gp = rect(-4.3, -1.2, 4.3, 5.0)
    gh = [circle(GATE_STAIR["c"], GATE_STAIR["r_out"] + 0.05, 48)]
    fr = plan.floor_z("RF")
    slab(gp, fr - 0.33, fr - 0.03, "楼板_门楼塔钟房", "RF", "门楼塔钟房楼板", gh)
    slab(gp, 18.0 - 0.33, 18.0 - 0.03, "楼板_门楼塔观星台", "RF", "门楼塔顶观星台结构板", gh)
    # 泳池更衣间屋顶板
    slab(rect(8.0, 5.0, 14.0, 11.0), 13.05, 13.35, "屋顶板_泳池更衣间", "RF", "泳池更衣间屋顶板")


# =========================================================================== 塔身（9.15 以上）
def build_towers():
    rs = float(plan.level("RF").get("structure_z", 9.15))
    for t in plan.towers():
        if t.get("kind") != "round":
            continue
        c = t["center"]
        sides = int(t["sides"])
        R = float(t["radius"])
        z0, z1 = rs, float(t["wall_top_z"])
        th = STAIR_TOWER_T if "STAIR" in t["id"] else float(plan.building()["exterior_wall_thickness"])
        vs = [(c[0] + R * math.cos(2 * math.pi * k / sides), c[1] + R * math.sin(2 * math.pi * k / sides))
              for k in range(sides)]
        turn = 2 * math.pi / sides
        e = (th / 2) * math.tan(turn / 2) - 0.001
        uw = t.get("upper_windows")
        room = (t.get("rooms") or [None])[-1]
        for k in range(sides):
            p0, p1 = vs[k], vs[(k + 1) % sides]
            L = math.dist(p0, p1)
            ops = []
            if uw and k % max(1, sides // int(uw["count"])) == 0:
                ops = [dict(id="%s_上窗%02d" % (t["id"], k), offset=L / 2, width=float(uw["width"]),
                            height=float(uw["z"][1]) - float(uw["z"][0]), sill_wall=float(uw["z"][0]) - z0,
                            shape="arch")]
            o = kit.wall(p0, p1, z0, z1, th, ops, (PLASTER, STONE, SMOOTH, STONE),
                         P + "塔身_%s_%02d" % (t["id"], k), extend=(e, e))
            bev_flat(o, 0.02, 2)
            kit.tag(o, role="wall", level="RF", room=room, collide=True, label_zh=t["name_zh"] + "塔身",
                    x_tower=t["id"], x_ops=",".join(x["id"] for x in ops))
            COLL.append(("wall", p0, p1, z0, z1, th, ops, (e, e)))
    dev("角塔、楼梯塔 9.15 以上塔身照 towers 建（墙表只到 9.15）：角塔 16 边中线半径 3.5、墙顶 12.9，"
        "每隔一边开 1 个上窗洞（宽 0.6、z 9.6–11.4、半圆拱，共 8 个）；楼梯塔 12 边、墙顶 12.0、墙厚 0.3")


def build_gate_top():
    """门楼塔顶：垛口护墙（实墙到 18.9，垛齿到 19.3）+ 四个小角塔塔身（挑出托座 11.0 起，墙顶 19.3）。"""
    g = [t for t in plan.towers() if t["id"] == "T_GATE"][0]
    deck = float(g.get("deck_z", 18.0))
    top = deck + float(g.get("parapet_h", 1.3))
    solid_top = top - 0.4
    C = [(-4.3, -1.2), (4.3, -1.2), (4.3, 5.0), (-4.3, 5.0)]
    pt = 0.45
    src = None
    for i in range(4):
        a, b = Vector(C[i] + (0,)), Vector(C[(i + 1) % 4] + (0,))
        d = b - a
        L = d.length
        d.normalize()
        nout = Vector((d.y, -d.x, 0))            # 逆时针走，右手 = 外
        ang = math.degrees(math.atan2(d.y, d.x))
        s0, s1 = 0.6, L - 0.6
        run = s1 - s0
        mid = a + d * ((s0 + s1) / 2) + nout * (0.3 - pt / 2)
        pw = kit.beveled_box((run, pt, solid_top - deck), tuple(mid + Vector((0, 0, deck))), ang, STONE,
                             P + "门楼塔_垛口护墙_%d" % i, anchor="bottom", width=0.015)
        kit.tag(pw, role="wall", level="RF", room="RF_GATE", collide=True, label_zh="门楼塔顶垛口护墙")
        COLL.append(("box", tuple(mid + Vector((0, 0, deck))), (run, pt, top - deck), ang))
        u_ = 0.3 - pt / 2                                   # 护墙中线离塔边
        for s_, e_ in ((-u_ - pt / 2, 0.6), (L - 0.6, L + u_ + pt / 2)):     # v5b：两头补到墙角
            q = a + d * ((s_ + e_) / 2) + nout * u_
            CORNERS.append(((e_ - s_, pt, top - deck), (q.x, q.y, deck), ang))
        nm = int((run + 0.45) / 1.05)
        tot = nm * 0.6 + (nm - 1) * 0.45
        for j in range(nm):
            s = s0 + (run - tot) / 2 + 0.3 + j * 1.05
            loc = tuple(a + d * s + nout * (0.3 - pt / 2) + Vector((0, 0, solid_top)))
            if src is None:
                src = kit.beveled_box((0.6, pt, top - solid_top), loc, ang, STONE, P + "门楼塔_垛齿",
                                      anchor="bottom", width=0.015)
                m = src
            else:
                m = kit.dup(src, loc, ang)
            kit.tag(m, role="wall", level="RF", room="RF_GATE", label_zh="垛齿")
    for i, tu in enumerate(g.get("turrets") or []):
        r = float(tu["radius"])
        # 改动：托座 13.0–14.0，塔身 14.0–20.0；尖顶 20.0 以上归 SHELL_B
        prof = [(0.0, 0.0), (0.3, 0.0), (0.42, 0.2), (r * 0.8, 0.7), (r, 1.0), (r, TURRET_TOP - 13.0),
                (0.0, TURRET_TOP - 13.0)]
        o = kit.lathe(prof, 32, (tu["center"][0], tu["center"][1], 13.0), mat=STONE, name=P + "门楼塔_小角塔_%d" % i)
        kit.bevel(o, 0.015, 1)
        kit.tag(o, role="wall_mounted", level="RF", room="RF_GATE", label_zh="门楼塔小角塔塔身",
                x_tower="T_GATE_turret_%d" % i)
        o["float_ok"] = True
    COLL.append(("fence", P + "碰撞_护墙角", list(CORNERS)))
    CORNERS.clear()
    dev("门楼塔顶垛口护墙：0.45 厚，实墙 %.1f–%.1f，垛齿到 %.1f（宽 0.6、缺口 0.45）。缺口底只高出观星台 0.9 m，"
        "孩子会爬：ROOF 在垛口内侧要加 ≥1.1 m 透明护栏" % (deck, solid_top, top))
    dev("改动：门楼塔四个小角塔挑出式，托座 13.0–14.0（从半径 0.3 收到 0.9），塔身 14.0–%.1f，半径 0.9，"
        "圆心照 towers.T_GATE.turrets；SHELL_B 尖顶底面放在 %.1f" % (TURRET_TOP, TURRET_TOP))


# =========================================================================== 螺旋石梯
def add_tread(bm, c, r0, r1, a0, a1, zb, zt):
    n = max(1, int(math.ceil(abs(a1 - a0) / math.radians(5.0))))
    angs = [a0 + (a1 - a0) * i / n for i in range(n + 1)]

    def V(r, a, z):
        return bm.verts.new((c[0] + r * math.cos(a), c[1] + r * math.sin(a), z))
    it = [V(r0, a, zt) for a in angs]
    ot = [V(r1, a, zt) for a in angs]
    ib = [V(r0, a, zb) for a in angs]
    ob = [V(r1, a, zb) for a in angs]
    for i in range(n):
        bm.faces.new((it[i], ot[i], ot[i + 1], it[i + 1]))
        bm.faces.new((ib[i], ib[i + 1], ob[i + 1], ob[i]))
        bm.faces.new((ot[i], ob[i], ob[i + 1], ot[i + 1]))
        bm.faces.new((it[i], it[i + 1], ib[i + 1], ib[i]))
    bm.faces.new((it[0], ib[0], ob[0], ot[0]))
    bm.faces.new((it[n], ot[n], ob[n], ib[n]))


def add_cyl(bm, c, r, z0, z1, n):
    bot = [bm.verts.new((c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n), z0))
           for i in range(n)]
    top = [bm.verts.new((c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n), z1))
           for i in range(n)]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))


def spiral(name, c, r_in, r_out, a0, step, cw, base, risers, newel_top, level, room, label, rail="wall",
           exits=(), top_guard=False):
    sg = -1.0 if cw else 1.0
    bm = bmesh.new()
    tops = []
    cum = 0.0
    for k in range(len(risers) - 1):
        cum += risers[k]
        zt = base + cum
        a_s = math.radians(a0 + sg * (k * step - 2.0))     # 每步往后压 2°，搭在下一步上（石梯的做法）
        a_e = math.radians(a0 + sg * (k + 1) * step)
        lo_, hi_ = sorted((a_s, a_e))
        zb = base - 0.03 if k == 0 else zt - risers[k] - 0.06
        add_tread(bm, c, max(0.0, r_in - 0.05), r_out, lo_, hi_, zb, zt)
        tops.append(zt)
    add_cyl(bm, c, r_in, base - 0.03, newel_top, 48 if r_in > 0.5 else 16)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = kit._from_bm(P + name, bm, None, m=SMOOTH)
    level_grain_uv(obj)                                  # 踢面、中柱的光面石纹路横走
    kit.bevel(obj, 0.012, 2 if rail == "wall" else 1)
    # 检查 P3-2：门楼梯中柱细、内圈踏步短，倒角会压出零面积面 → 只对门楼梯把倒角烘进网格再删退化面
    # （楼梯塔石梯检查量过 0 个，保留修改器，手机版照旧去倒角）
    dg = bpy.context.evaluated_depsgraph_get()
    if rail != "wall":
        bpy.context.view_layer.update()
        ev = obj.evaluated_get(dg).data
        FIX["degenerate_before"] += sum(1 for p in ev.polygons if p.area < 1e-9)
        kit.apply_modifiers(obj)
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
        bad = [f for f in bm.faces if f.calc_area() < 1e-9]
        if bad:
            bmesh.ops.delete(bm, geom=bad, context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.update()
        FIX["degenerate_after"] += sum(1 for p in me.polygons if p.area < 1e-9)
    kit.tag(obj, role="stair", level=level, room=room, collide=True, label_zh=label,
            x_risers=len(risers), x_riser_h=round(risers[0], 4))
    # 扶手。靠墙的：沿踏步中线 +0.9。外侧空的（门楼塔）：v5b 高 1.20（离每级踏面 ≥1.11），立杆净空 ≤0.09，出口空开
    n = len(tops)
    rr = r_out - 0.08 if rail == "wall" else r_out - 0.05
    H = 0.9 if rail == "wall" else 1.20

    def rz(f):
        cidx = min(max(f - 0.5, 0.0), n - 1.0)          # 踏步中点处高度 = 该步顶面，中间线性插值，扶手是连续坡
        k0 = int(math.floor(cidx))
        k1 = min(n - 1, k0 + 1)
        return tops[k0] + (tops[k1] - tops[k0]) * (cidx - k0) + H

    def pt(f, z):
        a = math.radians(a0 + sg * f * step)
        return (c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), z)

    def 出口(f):
        ang = (a0 + sg * f * step) % 360.0
        tk = tops[min(int(f), n - 1)]
        return any(abs(tk - z0) <= tol and lo <= ang <= hi for z0, tol, lo, hi in exits)

    prof = [(0.025 * math.cos(2 * math.pi * i / 8), 0.025 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    M = n * (2 if rail == "wall" else 8)
    runs, cur, cuts = [], [], []
    for i in range(M + 1):
        f = i / M * n                                   # 0..n 步（连续）
        if 出口(f):
            if cur:
                runs.append(cur)
                cuts.append((i - 1) / M * n)
                cur = []
            elif runs and not cur:
                pass
            continue
        if not cur and runs:
            cuts.append(f)
        cur.append(pt(f, rz(f)))
    if cur:
        runs.append(cur)
    pieces = [kit.sweep(pa, prof, mat=STEEL, name=P + name + "_扶手") for pa in runs if len(pa) > 1]
    hr = pieces[0]
    if len(pieces) > 1:                                  # 几段扶手合成一件，名字不变
        bm = bmesh.new()
        for o in pieces:
            me = o.data.copy()
            me.transform(Matrix.Translation(o.location - hr.location))
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        bm.to_mesh(hr.data)
        bm.free()
        for o in pieces[1:]:
            bpy.data.objects.remove(o, do_unlink=True)
    hr.name = P + name + "_扶手"
    kit.tag(hr, role="wall_mounted" if rail == "wall" else "railing", level=level, room=room, label_zh="石梯扶手",
            x_lod="high" if rail == "wall" else "all")
    hr["float_ok"] = True
    if rail == "free":                                     # 门楼梯外侧是空的：加立杆
        nb = int(math.ceil(rr * math.radians(step) / 0.10))     # 每步根数：中距 ≤0.10，净空 ≤0.082
        src = None

        def 杆(x, y, z0, z1, nm="_栏杆立杆"):
            nonlocal src
            if src is None:
                src = kit.cylinder(0.009, 1.0, (x, y, z0), mat=STEEL, name=P + name + "_栏杆立杆", segments=8)
                b = src
            else:
                b = kit.dup(src, (x, y, z0))
            b.scale = (1.0, 1.0, z1 - z0)
            kit.tag(b, role="railing", level=level, room=room, label_zh="石梯栏杆立杆", x_lod="all")
            b["float_ok"] = True

        for i in range(n * nb):
            f = (i + 0.5) / nb
            if 出口(f):
                continue
            x, y, z = pt(f, rz(f))
            杆(x, y, tops[min(int(f), n - 1)], z)
        for f in cuts:                                     # 出口两边各一根端柱
            f = min(max(f, 0.01), n - 0.01)
            x, y, z = pt(f, rz(f))
            z0 = tops[min(int(f), n - 1)]
            o = kit.cylinder(0.022, z - z0 + 0.06, (x, y, z0), mat=STEEL, name=P + name + "_栏杆端柱", segments=10)
            kit.tag(o, role="railing", level=level, room=room, label_zh="石梯栏杆端柱")
            o["float_ok"] = True
        fence_col = []
        for run in runs:                                    # 碰撞：6 厘米实心板沿扶手一级一级跟着升，出口和扶手断口一样
            ks = list(range(0, len(run) - 1, 4)) + [len(run) - 1]
            for i0, i1 in zip(ks, ks[1:]):
                (x0, y0, za), (x1, y1, zb) = run[i0], run[i1]
                z0 = min(za, zb) - H - 0.05
                fence_col.append(((math.hypot(x1 - x0, y1 - y0) + 0.02, 0.06, max(za, zb) - z0), ((x0 + x1) / 2, (y0 + y1) / 2, z0),
                                  math.degrees(math.atan2(y1 - y0, x1 - x0))))
        if top_guard:
            # 末级踏步停在 67.5°，再往前是 2.9 m 空，观星台的梯口门（45–100°）有一半开在空上、出口只剩 0.6 m。
            # 补一块和台面平的梯顶平台到 100°（接 ROOF 梯井护栏），护栏放在平台尽头。
            d0, d1 = a0 + sg * n * step, a0 + sg * n * step + sg * 32.5      # 67.5° → 100°
            z1 = top_guard - 0.03                               # 观星台楼面
            r_o = rr + 0.13                                     # 盖到楼板洞边
            bm = bmesh.new()
            lo_, hi_ = sorted((math.radians(d0), math.radians(d1)))
            add_tread(bm, c, max(0.0, r_in - 0.05), r_o, lo_, hi_, z1 - 0.15, z1)
            bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            pf = kit._from_bm(P + name + "_顶平台", bm, None, m=SMOOTH)
            level_grain_uv(pf)
            kit.tag(pf, role="stair", level=level, room=room, collide=True, label_zh="梯顶平台")
            pf["float_ok"] = True
            rm = (r_in + r_o) / 2
            boxes = []
            for i in range(6):                                  # 平台碰撞
                am = math.radians(d0 + (d1 - d0) * (i + 0.5) / 6)
                boxes.append(((r_o - r_in, r_o * math.radians(32.5) / 6 + 0.02, 0.15),
                              (c[0] + rm * math.cos(am), c[1] + rm * math.sin(am), z1 - 0.15), math.degrees(am)))
            COLL.append(("fence", P + "碰撞_梯顶平台", boxes))
            a = math.radians(d1)
            ux, uy = math.cos(a), math.sin(a)
            bx_, by_ = sg * uy * 0.025, -sg * ux * 0.025        # 往梯子这边退 2.5 cm
            top_h = top_guard + 1.15 - z1
            r_a, r_b = r_in + 0.07, rr + 0.14
            m = int(math.ceil((r_b - r_a) / 0.095))
            for i in range(m + 1):
                r = r_a + (r_b - r_a) * i / m
                杆(c[0] + r * ux + bx_, c[1] + r * uy + by_, z1, z1 + top_h)
            o = kit.sweep([(c[0] + r * ux + bx_, c[1] + r * uy + by_, z1 + top_h) for r in (r_in - 0.02, rr + 0.18)],
                          prof, mat=STEEL, name=P + name + "_顶端栏杆")
            kit.tag(o, role="railing", level=level, room=room, label_zh="梯顶护栏")
            o["float_ok"] = True
            rm2 = (r_in + rr + 0.18) / 2
            fence_col.append(((rr + 0.18 - r_in, 0.06, top_h), (c[0] + rm2 * ux + bx_, c[1] + rm2 * uy + by_, z1),
                              math.degrees(a)))
        COLL.append(("fence", P + "碰撞_护栏_门楼塔梯", fence_col))
    COLL.append(("ramp", c, r_in, r_out, a0, step, cw, base, tops))
    return obj


CORNERS = []


def gate_links(c, fr, deck, col):
    """门楼梯出口两边：梯子扶手的断头接到 ROOF 梯井护栏（r1.62，钟房开口 163–285°，观星台 45–100°）的端柱，中间不留空。"""
    ring = [(0.022 * math.cos(2 * math.pi * i / 8), 0.022 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    low = [(0.012 * math.cos(2 * math.pi * i / 6), 0.012 * math.sin(2 * math.pi * i / 6)) for i in range(6)]
    at = lambda r, d: (c[0] + r * math.cos(math.radians(d)), c[1] + r * math.sin(math.radians(d)))
    arc = lambda r, a, b: [at(r, a + (b - a) * i / 6) for i in range(7)]
    paths = [(fr, arc(1.62, 163, 188) + [at(1.45, 191)]), (fr, [at(1.45, 242)] + arc(1.62, 245, 285)),
             (deck, [at(1.45, 42), at(1.62, 45)])]
    src = None
    for k, (z, pl) in enumerate(paths):
        made = [kit.sweep([(x, y, z + 1.15) for x, y in pl], ring, mat=STEEL, name=P + "门楼梯口接栏_扶手%d" % k),
                kit.sweep([(x, y, z + 0.06) for x, y in pl], low, mat=STEEL, name=P + "门楼梯口接栏_下档%d" % k)]
        for (x0, y0), (x1, y1) in zip(pl, pl[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            col.append(((ln + 0.02, 0.06, 1.15), ((x0 + x1) / 2, (y0 + y1) / 2, z), math.degrees(math.atan2(y1 - y0, x1 - x0))))
            m = max(1, int(math.ceil(ln / 0.095)))
            for i in range(m + 1):
                at_ = (x0 + (x1 - x0) * i / m, y0 + (y1 - y0) * i / m, z)
                if src is None:
                    src = kit.cylinder(0.008, 1.15, at_, mat=STEEL, name=P + "门楼梯口接栏_立杆", segments=8)
                    made.append(src)
                else:
                    made.append(kit.dup(src, at_))
        for o in made:
            kit.tag(o, role="railing", level="RF", room="RF_GATE", label_zh="门楼梯口护栏")
            o["float_ok"] = True


def landing_guard(c, th, side, fz, who):
    """楼梯塔二层平台尽头的铁护栏：从中柱（r1.05）到塔内壁，高 1.15（离完成面），立杆净空 ≤0.09。side=平台在 th 的哪一侧。"""
    a = math.radians(th)
    ux, uy = math.cos(a), math.sin(a)
    ox, oy = -uy * side * 0.03, ux * side * 0.03
    at = lambda r, z: (c[0] + r * ux + ox, c[1] + r * uy + oy, z)
    z0, z1 = fz - 0.03, fz + 1.15
    src, made = None, []
    for i in range(11):
        r = 1.12 + (2.11 - 1.12) * i / 10
        if src is None:
            src = kit.cylinder(0.009, z1 - z0, at(r, z0), mat=STEEL, name=P + who + "梯塔平台护栏_立杆", segments=8)
            o = src
        else:
            o = kit.dup(src, at(r, z0))
        made.append(o)
    ring = [(0.025 * math.cos(2 * math.pi * i / 8), 0.025 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    sq_ = [(-0.014, -0.014), (0.014, -0.014), (0.014, 0.014), (-0.014, 0.014)]
    made.append(kit.sweep([at(1.03, z1), at(2.15, z1)], ring, mat=STEEL, name=P + who + "梯塔平台护栏_扶手"))
    made.append(kit.sweep([at(1.03, fz + 0.09), at(2.15, fz + 0.09)], sq_, mat=STEEL, name=P + who + "梯塔平台护栏_下档"))
    for o in made:
        kit.tag(o, role="railing", level="F2", room="F2_STAIR_" + ("E" if who == "东" else "W"),
                label_zh=who + "楼梯塔平台护栏")
        o["float_ok"] = True
    rm = 1.59
    COLL.append(("fence", P + "碰撞_护栏_" + who + "塔二层", [((1.12, 0.06, 1.18), (c[0] + rm * ux + ox, c[1] + rm * uy + oy, fz - 0.03), th)]))


def build_stairs():
    fz1, fz2 = plan.floor_z("F1"), plan.floor_z("F2")
    for t in plan.towers():
        if "STAIR" not in t["id"] or not t.get("stair"):
            continue
        s = t["stair"]
        S = STAIR_E if t["id"].endswith("E") else STAIR_W
        n = int(s["risers"])
        rh = (fz2 - fz1) / n
        spiral("石梯_" + t["id"], s["center"], float(s["r_inner"]), float(s["r_outer"]), S["a0"],
               float(s["deg_per_tread"]), S["cw"], fz1, [rh] * n, plan.level("RF").get("structure_z", 9.15) - 0.30,
               "F1", t["rooms"][0], t["name_zh"] + "螺旋石梯", rail="wall")
    dev("楼梯塔石梯：30 步、踏高 %.3f、每步 10°、中柱半径 1.05、外半径 2.2（改动）；东塔逆时针从 220° 起、"
        "西塔顺时针从 320° 起，二层在 150°–220°（东）/ −40°–30°（西）落到二层门口；一层外门头顶上方净高约 2.2 m" % (
            (fz2 - fz1) / 30))
    # v5b：两座楼梯塔二层平台朝梯井那一头加护栏（下面 2.2 m 多）
    for S, th, side in ((STAIR_E, STAIR_E["hole"][0], -1.0), (STAIR_W, STAIR_W["hole"][1], 1.0)):
        landing_guard(S["c"], th, side, fz2, "东" if S is STAIR_E else "西")
    g = [t for t in plan.towers() if t["id"] == "T_GATE"][0]
    st = g["stair"]
    fr = plan.floor_z("RF")
    deck = float(g.get("deck_z", 18.0))
    n1 = int(round((fr - fz2) / 0.18))
    n2 = int(round((deck - fr) / 0.18))
    risers = [(fr - fz2) / n1] * n1 + [(deck - fr) / n2] * n2
    spiral("石梯_门楼塔", st["center"], float(st["r_inner"]), float(st["r_outer"]), GATE_STAIR["a0"],
           GATE_STAIR["step"], False, fz2, risers, deck + 0.95, "F2", "F2_GATE", "门楼塔螺旋石梯", rail="free",
           # 出口（踏面高, 容差, 起度, 止度）：钟房 192–240°（弧长 1.21 m），观星台末圈 45° 起（1.14 m）
           exits=((fr, 0.6, 192.0, 240.0), (deck, 0.6, 45.0, 91.0)), top_guard=deck)
    gate_links(GATE_STAIR["c"], fr, deck,
               next(it[2] for it in COLL if it[0] == "fence" and it[1].endswith("护栏_门楼塔梯")))
    dev("门楼塔螺旋石梯：中心 (-2.4, 2.0)、中柱 0.15、外半径 1.5、每步 22.5°（总图没给），二层 4.95 → 屋顶层 10.35"
        "（%d 步）→ 观星台 18.0（%d 步）；外侧黑铁扶手和立杆；钟房和观星台楼板开圆梯井 r1.55，井边护栏归 ROOF" % (n1, n2))


# =========================================================================== 碰撞体（另导一份）
def build_collider(cc):
    kit.use(cc)
    n = 0
    for it in COLL:
        if it[0] == "wall":
            _, p0, p1, z0, z1, t, ops, ext = it
            p0v, p1v = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
            d = p1v - p0v
            L = d.length
            d.normalize()
            ang = math.degrees(math.atan2(d.y, d.x))
            # v5b：门底高于墙底的门（屋顶层墙从 9.15 起、门从 10.35 起：ORF_191、ORF_195）也要挖洞
            raised = [o for o in ops if o.get("kind") == "door" and float(o.get("sill_wall", 0)) > 0.2
                      and float(o["height"]) >= 1.8]
            gaps = sorted((o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2) for o in ops
                          if o in raised or (float(o.get("sill_wall", 0)) <= 0.2 and float(o["height"]) >= 1.8))
            a = -ext[0]
            pieces = []
            for g0, g1 in gaps:
                if g0 > a + 0.01:
                    pieces.append((a, g0))
                a = max(a, g1)
            if L + ext[1] > a + 0.01:
                pieces.append((a, L + ext[1]))
            if raised:                                   # 合成一件（件号不变），门洞上下补齐，和看得见的墙一样
                parts_ = [(s0, s1, z0, z1) for s0, s1 in pieces]
                for o_ in raised:
                    g0, g1 = o_["offset"] - o_["width"] / 2, o_["offset"] + o_["width"] / 2
                    zs, zt = z0 + float(o_["sill_wall"]), z0 + float(o_["sill_wall"]) + float(o_["height"])
                    parts_ += [(g0, g1, z0, zs - 0.01)] + ([(g0, g1, zt, z1)] if z1 - zt > 0.02 else [])
                bm = bmesh.new()
                for s0, s1, za, zb in parts_:
                    c = p0v + d * ((s0 + s1) / 2)
                    hx, hy = (s1 - s0) / 2, max(t, 0.1) / 2
                    v = [bm.verts.new((c.x + d.x * dx - d.y * dy, c.y + d.y * dx + d.x * dy, z))
                         for z in (za, zb) for dx, dy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
                    for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                        bm.faces.new([v[k] for k in q])
                o = kit._from_bm(P + "碰撞_墙", bm, cc, uv=False)
                kit.tag(o, role="collider")
                n += 1
                continue
            for s0, s1 in pieces:
                c = p0v + d * ((s0 + s1) / 2)
                o = kit.box((s1 - s0, max(t, 0.1), z1 - z0), (c.x, c.y, (z0 + z1) / 2), ang, None, P + "碰撞_墙")
                kit.tag(o, role="collider")
                n += 1
        elif it[0] == "box":
            _, loc, size, ang = it
            o = kit.box(size, loc, ang, None, P + "碰撞_护墙", anchor="bottom")
            kit.tag(o, role="collider")
            n += 1
        elif it[0] == "fence":                    # v5b 栏杆碰撞：一组薄盒合成一件
            _, nm, boxes = it
            bm = bmesh.new()
            for (lx, ly, lz), (x, y, z), deg in boxes:
                ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg))
                v = [bm.verts.new((x + dx * ca - dy * sa, y + dx * sa + dy * ca, z + dz))
                     for dz in (0, lz) for dx, dy in ((-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2))]
                for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                    bm.faces.new([v[k] for k in q])
            o = kit._from_bm(nm, bm, cc, uv=False)
            kit.tag(o, role="collider")
            n += 1
        elif it[0] == "slab":
            _, poly, z0, z1, holes = it
            o = kit.extrude_polygon(poly, z0, z1, None, P + "碰撞_楼板", holes=holes or None)
            kit.tag(o, role="collider")
            n += 1
        elif it[0] == "ramp":                     # 石梯换成螺旋坡面
            _, c, r_in, r_out, a0, step, cw, base, tops = it
            sg = -1.0 if cw else 1.0
            bm = bmesh.new()
            vs = []
            for k in range(len(tops) + 1):
                z = base if k == 0 else tops[k - 1]
                a = math.radians(a0 + sg * k * step)
                vs.append((bm.verts.new((c[0] + r_in * math.cos(a), c[1] + r_in * math.sin(a), z)),
                           bm.verts.new((c[0] + r_out * math.cos(a), c[1] + r_out * math.sin(a), z))))
            for k in range(len(vs) - 1):
                bm.faces.new((vs[k][0], vs[k][1], vs[k + 1][1], vs[k + 1][0]))
            o = kit._from_bm(P + "碰撞_石梯坡面", bm, cc, uv=False)
            kit.tag(o, role="collider")
            n += 1
    return n


# =========================================================================== 自查：越界（改动）
def zone_selfcheck(coll):
    b = plan.building()
    allow = [plan.building()["footprint"], rect(-4.65, -1.55, 4.65, 5.35)]
    for t in plan.towers():
        if t.get("kind") == "round":
            allow.append(circle(t["center"], float(t.get("outer_radius", t["radius"] + 0.3)) + 0.03, 64))
        for tu in t.get("turrets") or []:
            allow.append(circle(tu["center"], float(tu["radius"]) + 0.02, 48))
    strict = 0
    bad = []
    pool_extra = []
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        out = 0
        nv = 0
        for v in o.data.vertices:                  # 按网格顶点查（斜墙的包围盒空角会误报）
            p = mw @ v.co
            nv += 1
            ok = ZONE_BOTTOM - 0.02 <= p.z <= ZONE_TOP + 0.02 and any(plan.point_in_polygon((p.x, p.y), poly, ZONE_OUT)
                                                          for poly in allow)
            out += 0 if ok else 1
            if ok and not any(plan.point_in_polygon((p.x, p.y), poly, 0.05) for poly in allow):
                strict += 1                        # 落在 0.5 m 余量里的顶点（只记数）
        if out:
            (pool_extra if o.get("x_kind") in ("pool_wall", "weir") else bad).append(
                dict(name=o.name, verts_out=out, of=nv))
    return dict(rule="城堡外皮多边形 footprint + 所有塔（角塔、楼梯塔外皮、门楼塔外皮、小角塔外皮），z 0–%.1f，"
                     "外凸余量 %.1f m（改动/E6/E7），按网格顶点查" % (ZONE_TOP, ZONE_OUT),
                outside=bad, pool_overhang=pool_extra, verts_in_margin_only=strict)


# =========================================================================== 石墙近看（只进高精版 .blend 和效果图）
def _sock(node, ident, out=False):
    for s in (node.outputs if out else node.inputs):
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def _mix(nt, blend, a, b, fac):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend
    if isinstance(fac, (int, float)):
        _sock(m, "Factor_Float").default_value = fac
    else:
        nt.links.new(fac, _sock(m, "Factor_Float"))
    for ident, v in (("A_Color", a), ("B_Color", b)):
        if isinstance(v, tuple):
            _sock(m, ident).default_value = v
        else:
            nt.links.new(v, _sock(m, ident))
    return _sock(m, "Result_Color", out=True)


def _math(nt, op, a, b=None, clamp=False):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[0]


def make_tint_image(out_dir):
    """逐块色差图：照米白石材贴图的砌法（5 皮 × 每皮 3–4 块，竖缝位置照 AO 量），每块一个乘色
    （明暗 ±5%，冷暖 ±1.5%），最近邻采样，块边落在灰缝里。"""
    import numpy as np
    import random
    N = 512
    rng = random.Random(20261222)
    tint = []
    for joints in STONE_JOINTS:
        row = []
        for _ in joints:
            t = 0.95 + 0.10 * rng.random()
            h = (rng.random() - 0.5) * 0.03
            row.append((t * (1 + h), t, t * (1 - h)))
        tint.append(row)
    px = np.ones((N, N, 4), dtype=np.float32)
    u = (np.arange(N) + 0.5) / N * 3.0
    for r in range(N):                                    # Blender 像素第 0 行在图底
        v = (r + 0.5) / N
        ri = min(4, int((1.0 - v) * 5))
        js = np.array(STONE_JOINTS[ri])
        bi = (u[:, None] >= js[None, :]).sum(axis=1) % len(js)   # 最后一块跨图边接回第一块
        cols = np.array(tint[ri], dtype=np.float32)[bi]
        px[r, :, :3] = cols
    img = bpy.data.images.new(P + "石块色差", N, N, alpha=False)
    img.pixels.foreach_set(px.ravel())
    os.makedirs(out_dir, exist_ok=True)
    img.filepath_raw = os.path.join(out_dir, "石块色差_3m.png")
    img.file_format = "PNG"
    img.save()
    img.colorspace_settings.name = "Non-Color"
    return img


def stone_variant(tint_img):
    """米白石材的近看副本（不改共享材质）：底色 × 逐块色差 × 墙脚 0.5 m 内淡潮痕。"""
    base = mat.get(STONE)
    m = base.copy()
    m.name = P + "石灰岩_米白_近看"
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bc = bsdf.inputs["Base Color"]
    src = bc.links[0].from_socket
    # 找喂底色的那张贴图的坐标（Mapping 输出，带 1/3 m 缩放）
    seen, todo, vec = set(), [bc.links[0].from_node], None
    while todo and vec is None:
        n = todo.pop(0)
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == "TEX_IMAGE" and n.inputs["Vector"].links:
            vec = n.inputs["Vector"].links[0].from_socket
            break
        for s in n.inputs:
            for lk in s.links:
                todo.append(lk.from_node)
    if vec is None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / 3.0, 1 / 3.0, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        vec = mp.outputs["Vector"]
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = tint_img
    tx.interpolation = "Closest"
    tx.extension = "REPEAT"
    nt.links.new(vec, tx.inputs["Vector"])
    col = _mix(nt, "MULTIPLY", src, tx.outputs["Color"], 1.0)
    # 墙脚潮痕：离地 0.5 m 内，越低越重，最多暗约 12%、略偏灰绿，带一点不均匀
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    h = _math(nt, "SUBTRACT", 1.0, _math(nt, "DIVIDE", sep.outputs["Z"], 0.5), clamp=True)
    h = _math(nt, "POWER", h, 1.6)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.5
    nz.inputs["Detail"].default_value = 4.0
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    k = _math(nt, "MULTIPLY", h, _math(nt, "ADD", _math(nt, "MULTIPLY", nz.outputs["Fac"], 0.8), 0.6))
    k = _math(nt, "MULTIPLY", k, 1.0, clamp=True)
    col = _mix(nt, "MULTIPLY", col, (0.82, 0.85, 0.79, 1.0), k)
    nt.links.new(col, bc)
    return base, m


def smooth_rotated():
    """检查 P3-1：石灰岩_光面 的纹路在洞口侧壁上竖着走、像木纹 → 本块用一个副本，贴图坐标转 90°，纹路横走。
    同一套图片，不加贴图套；导出成 KHR_texture_transform 的 rotation。"""
    base = mat.get(SMOOTH)
    m = base.copy()
    m.name = P + "石灰岩_光面_横纹"
    n = 0
    for nd in m.node_tree.nodes:
        if nd.type == "MAPPING":
            r = nd.inputs["Rotation"].default_value
            nd.inputs["Rotation"].default_value = (r[0], r[1], r[2] + math.pi / 2)
            n += 1
    dev("检查 P3-1：洞口侧壁、墙顶、门廊地面、石梯用的 石灰岩_光面 换成本块副本「石灰岩_光面_横纹」：同一套图片，"
        "贴图坐标转 90°（%d 个 Mapping 节点），纹路横走，不加贴图套" % n)
    return base, m


def swap_material(coll, old, new):
    n = 0
    for me in {o.data for o in coll.all_objects if o.type == "MESH"}:
        for i, x in enumerate(me.materials):
            if x == old:
                me.materials[i] = new
                n += 1
    return n


def streak_material():
    m = bpy.data.materials.new(P + "窗下雨痕")
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    df = nt.nodes.new("ShaderNodeBsdfDiffuse")
    df.inputs["Color"].default_value = (0.20, 0.19, 0.17, 1.0)
    mx = nt.nodes.new("ShaderNodeMixShader")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs[0])
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (18.0, 1.2, 1.0)        # 横向密、竖向拉长 = 竖条
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    s = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", nz.outputs["Fac"], 0.40), 4.0, clamp=True)
    fade = _math(nt, "POWER", sep.outputs["Y"], 1.4)                 # 窗台下最重，往下淡出
    edge = _math(nt, "POWER", _math(nt, "SINE", _math(nt, "MULTIPLY", sep.outputs["X"], math.pi)), 0.6)
    f = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", s, fade), _math(nt, "MULTIPLY", edge, 0.35), clamp=True)
    nt.links.new(f, mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(df.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def build_streaks(coll):
    """外墙每扇窗下贴一片透明雨痕贴片（离外墙皮 4 mm）。第 5 版起用自制雨痕图，网页桌面档也带；手机档去掉。"""
    sm = sq.stain_material()
    n = 0
    for w, t, li, ops, z0 in STREAKS:
        p0 = Vector((w["p0"][0], w["p0"][1], 0))
        d = Vector((w["p1"][0], w["p1"][1], 0)) - p0
        d.normalize()
        nl = Vector((-d.y, d.x, 0))
        nout = -nl if li else nl
        for o in ops:
            if o["kind"] != "window":
                continue
            ztop = z0 + o["sill_wall"] - 0.01
            zbot = max(0.05, ztop - 1.25)
            if ztop - zbot < 0.25:
                continue
            c = p0 + d * o["offset"] + nout * (t / 2 + 0.004)
            wd = o["width"] + 0.22
            pts = [c + d * sx * wd / 2 + Vector((0, 0, z)) for sx, z in ((-1, zbot), (1, zbot), (1, ztop), (-1, ztop))]
            k = (n * 3) % 4
            u0, u1 = k / 4 + 0.004, (k + 1) / 4 - 0.004
            uvs = [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]
            if not li:
                pts = [pts[1], pts[0], pts[3], pts[2]]
            ob = sq.quad(P + "窗下雨痕_" + o["id"], [tuple(x) for x in pts], uvs, sm, coll)
            kit.tag(ob, role="wall_mounted", level=w["level"], label_zh="窗下雨痕", x_lod="high")
            ob["float_ok"] = True
            n += 1
    dev("第 5 版：%d 扇外窗下各贴一片透明雨痕（自制图 512²，高 1.25 m，宽出窗洞各 0.11 m），网页桌面档带、手机档去掉" % n)
    return n


# =========================================================================== 主程序
def main():
    global F2OUT
    args = kit.parse_args([("code", CODE)])
    kit.reset_scene()
    coll = kit.use(kit.collection(CODE))
    F2OUT = plan.building()["level_outlines"]["F2"]
    build_walls()
    build_porch()
    build_slabs()
    build_towers()
    build_gate_top()
    build_stairs()
    others = e34_audit()
    dev("改动：一层内墙 WF1_121/124/136/137/145 按二层板景箱洞多边形切段，洞内段墙顶 3.60（托 RAIN 景箱底板），"
        "洞外段照旧到 4.92；切成 %d 段：%s。别的一层墙穿洞多边形的：%s" % (
            len(E34_LOG), "；".join("%s %s %s–%s 顶 %.2f" % (x["wall"], "洞内" if x["inside"] else "洞外",
                                                             x["s"][0], x["s"][1], x["top"]) for x in E34_LOG),
            "、".join(others) if others else "没有"))
    is_vis = lambda o: o.name.startswith(P) and "碰撞" not in o.name and o.get("x_lod") != "render_only"
    RAYS.extend(e34_e35_rays("桌面", is_vis))
    RAYS.extend(h14_rays("桌面", is_vis))
    GATE_CHECK.update(gate_stair_check())
    ce = STAIR_E["c"]
    a1, a2 = math.radians(185), math.radians(250)
    views = [
        ("正立面全景", (0, -40, 1.7), (0, 5, 7), 24.0),
        ("东立面_楼梯塔", (45, 12, 6), (0, 12, 6), 24.0),
        ("北立面", (0, 60, 8), (0, 12, 7), 24.0),
        ("近景_门楼石拱门洞", (2.5, -10.0, 1.6), (0, -0.5, 3.2), 24.0),
        ("近景_西南角塔窗洞", (-13.0, -11.0, 2.0), (-24.0, 0.0, 6.5), 28.0),
        ("近景_东楼梯塔石梯", (ce[0] + 1.6 * math.cos(a1), ce[1] + 1.6 * math.sin(a1), 1.5),
         (ce[0] + 1.6 * math.cos(a2), ce[1] + 1.6 * math.sin(a2), 1.3), 14.0),
        ("鸟瞰_楼板内墙", (38, -40, 42), (0, 12, 3), 24.0),
        ("近景_东北角塔上段", (31.5, 32.5, 8.0), (24.0, 25.0, 11.0), 35.0),
        ("近景_门楼塔螺旋梯", (2.8, 4.2, 6.6), (-2.4, 2.0, 7.6), 16.0),
        ("近景_屋顶玻璃亭与女儿墙", (-16.0, 30.0, 16.0), (-2.0, 14.0, 11.0), 24.0),
        ("近景_墙脚潮痕与窗下雨痕", (-9.0, -6.0, 1.6), (-10.5, -0.3, 2.2), 28.0),
        ("近景_电梯底坑", (6.8, 9.2, 1.7), (4.2, 12.0, -0.2), 24.0),
        ("近景_东南角塔秘密基地圆洞", (23.6, 1.2, 12.6), (25.056, -1.58, 9.1), 18.0),
        ("近景_景箱洞下内墙降到3.60", (-15.0, 13.2, 1.7), (-19.0, 19.0, 3.4), 20.0),
        ("近景_西南塔滑梯圆洞", (-22.2, 0.6, 7.2), (-23.052, -1.202, 4.8), 20.0),
        ("近景_一层玻璃隔墙WF1_134防撞条", (-16.5, 8.6, 1.45), (-19.5, 12.0, 1.3), 24.0),
    ]
    # 高精版：石墙近看材质 + 雨痕贴片
    out_dir = getattr(args, "out", None) or os.path.join(ROOT, "blender", "out")
    n_rot = REVEAL_UV["faces"]
    dev("检查 P3-1：石灰岩_光面 贴图里纹路本是横的；洞口侧壁、墙端、塔窗侧壁、石梯踢面和中柱等 %d 个竖直面重铺 UV"
        "（u = 沿面水平方向米数，v = 高度），纹路一律横走；同一套图片，网页版同样生效，贴图套数不变" % n_rot)
    dev("检查 P3-2：三座螺旋石梯把倒角烘进网格后删退化面：零面积面 %d → %d；检查 P3-3：墙、楼板建完先合并重点、"
        "把开口边补面：开口边 %d → %d（%d 个物体）" % (FIX["degenerate_before"], FIX["degenerate_after"],
                                                FIX["open_edges_before"], FIX["open_edges_after"],
                                                len(FIX["objs_fixed"])))
    nswap, n_faces = sq.apply_stone(coll, mat.get(STONE), sq.plan_rounds())
    dev("第 5 版：外墙换成自制「城堡石墙」贴图（2048² 底色 + 1024² 法线；横向 6 m 一循环，竖向按离地高度 0–10 m 整张对应："
        "逐块深浅、灰缝、墙脚返潮、檐口和腰线下的水渍阴影都画在图里），换 %d 个材质槽、重铺 %d 个面；屋里那一面仍是原来的灰泥，没动" % (nswap, n_faces))
    n_streak = build_streaks(coll)
    # 换文件一次换完：finish 只出图并把统计写进临时目录；正式产物先写「.新」临时名，脚本外核过再换名
    tmp = os.path.join(out_dir, "_tmp_" + CODE)
    want_export = not args.no_export
    args.out, args.no_export = tmp, True
    st = kit.finish(CODE, coll, args, views=views)
    args.out = out_dir
    sq.pack_all()
    kit.save_blend(os.path.join(out_dir, CODE + ".新.blend"))
    # 网页版：换回共享材质、删掉只给效果图的贴片
    for o in list(coll.all_objects):
        if o.get("x_lod") == "render_only":
            bpy.data.objects.remove(o, do_unlink=True)
    sd = kit.stats(coll)
    rep = dict(code=CODE, time=st.get("time"), plan_sha8="f432984a", tris_desktop=sd["tris_total"],
               tris_desktop_unique=sd["tris_unique"], materials=sd["materials"], n_images_web=sd["n_images"],
               near_material_slots=nswap, streak_decals=n_streak, smooth_rotated_slots=n_rot, mesh_fix=FIX,
               zone_selfcheck=zone_selfcheck(coll), kit_zone_outside=len(st["zone_check"].get("outside") or []),
               floating=st["floating"], notes=DEV, skipped=SKIPPED, warnings=st.get("warnings"))
    # 网页版导出前量一遍（倒角求值后）：开口边、零面积面
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ob_open, n_open, n_deg = [], 0, 0
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(o.evaluated_get(dg).data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
        k1 = sum(1 for e in bm.edges if e.is_boundary)
        k2 = sum(1 for f in bm.faces if f.calc_area() < 1e-9)
        bm.free()
        n_open += k1
        n_deg += k2
        if k1 or k2:
            ob_open.append("%s:开口边%d,零面积面%d" % (o.name, k1, k2))
    rep["web_mesh_check"] = dict(open_edges=n_open, degenerate_faces=n_deg, objects=ob_open[:40])
    kit.log("导出前网格检查：开口边 %d，零面积面 %d，涉及 %d 个物体" % (n_open, n_deg, len(ob_open)))
    if want_export:
        st["glb"] = rep["glb_desktop"] = kit.export_glb(os.path.join(out_dir, CODE + ".新.glb"), coll, root=CODE)
    # ---- 手机版：去掉倒角修改器和扶手栏杆
    for o in list(coll.all_objects):
        if o.get("x_lod") == "high":
            bpy.data.objects.remove(o, do_unlink=True)
    for o in coll.all_objects:
        for m in list(o.modifiers):
            if m.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(m)
    sm = kit.stats(coll)
    rep["tris_mobile"] = sm["tris_total"]
    RAYS.extend(e34_e35_rays("手机", is_vis))
    RAYS.extend(h14_rays("手机", is_vis))
    if want_export:
        rep["glb_mobile"] = kit.export_glb(os.path.join(out_dir, CODE + "-手机.新.glb"), coll, root=CODE)
    # ---- 碰撞体
    cc = kit.collection(P + "碰撞")
    rep["collider_objects"] = build_collider(cc)
    rep["tris_collider"] = kit.stats(cc)["tris_total"]
    # 碰撞体和可见模型有重合面：核碰撞体时先把可见模型那组排除出视图层，核完放回
    lc = next(x for x in bpy.context.view_layer.layer_collection.children if x.collection == coll)
    lc.exclude = True
    bpy.context.view_layer.update()
    RAYS.extend(e34_e35_rays("碰撞", lambda o: "碰撞" in o.name))
    lc.exclude = False
    bpy.context.view_layer.update()
    rep["rays"] = RAYS
    rep["rays_fail"] = sum(1 for x in RAYS if not x["ok"])
    rep["e34_pieces"] = E34_LOG
    rep["h14_bands"] = H14_LOG
    rep["gate_stair_check"] = GATE_CHECK
    if want_export:
        rep["glb_collider"] = kit.export_glb(os.path.join(out_dir, CODE + "-碰撞.新.glb"), cc, lights=False,
                                             anim=False, root=P + "COLLIDER")
    st["blend"] = os.path.join(out_dir, CODE + ".blend")
    st["web_stats"] = sd
    with open(os.path.join(out_dir, CODE + ".stats.新.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out_dir, CODE + ".自查.新.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    kit.log("自查：桌面 %d 三角（贴图 %d 张），手机 %d，碰撞 %d；近看材质槽 %d，雨痕贴片 %d；自查越界 %d，悬空 %d" % (
        rep["tris_desktop"], rep["n_images_web"], rep["tris_mobile"], rep["tris_collider"], nswap, n_streak,
        len(rep["zone_selfcheck"]["outside"]), len(rep["floating"])))
    if rep["zone_selfcheck"]["outside"]:
        print("自查越界：", [x["name"] for x in rep["zone_selfcheck"]["outside"]][:30])
    if rep["floating"]:
        print("悬空：", rep["floating"][:30])

main()

# -*- coding: utf-8 -*-
"""
F1B.py —— 梦想城堡别墅 · 一层·儿童组（第 2 版建模，第 3 波）

范围：儿童打闹区 F1_PLAY、西南塔·攀爬滑梯塔 F1_TSW、室内小森林·宠物角 F1_PETS、玩具收纳间 F1_TOYS、
     儿童卫生间 F1_WC3、家庭影音室 F1_MEDIA、西北塔·故事塔 F1_TNW、西楼梯塔底层 F1_STAIR_W。
只做：面层地面（0.03）、墙面饰面（0.02，按总图洞口开洞）、吊顶、软包、家具、灯、植物动物摆放。
墙、门窗洞、门窗框扇（含宠物门、玻璃隔墙）、楼梯塔石梯归 SHELL_A/SHELL_B。
宠物角、影音室吊顶 3.55（景箱下方，改动/E32），洞口顶留 2 cm 收口，气窗板归 SHELL_B。
检查图用 kit.room_preview 生成一层这片墙窗，不载外壳 glb。
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/F1B.py" -- [--quick] [--no-render] [--no-export]
"""
import json
import math
import os
import random
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bmesh  # noqa: E402
import bpy    # noqa: E402
import kit    # noqa: E402
import mat    # noqa: E402
import parts  # noqa: E402
import plan   # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import F1B_kit as K    # noqa: E402
import F1B_play
import F1B_game        # noqa: E402
import F1B_forest      # noqa: E402
import F1B_tex         # noqa: E402
import F1B_extras      # noqa: E402

CODE = "F1B"
NAME_ZH = "一层·儿童组"
F = 0.15          # 一层完成面
C = 4.55          # 一层吊顶底
CL = 3.55         # 景箱下方吊顶底（宠物角、影音室）
FT = 0.02         # 墙面饰面厚
ROOM_IDS = ["F1_PLAY", "F1_TSW", "F1_PETS", "F1_TOYS", "F1_WC3", "F1_MEDIA", "F1_TNW", "F1_STAIR_W"]
LOWC = ("F1_PETS", "F1_MEDIA")
ROOT_COLL = None
TEXDIR = os.path.join(ROOT, "blender", "out", "F1B_tex")
RNG = random.Random(20261222)
SLIDE_HOLE = {}
CLIMB_INFO = {}
TREEHOUSE = {}
INFO_PLAY = {}
PM = {}           # 自建常数色材质


def ceil_of(r):
    return CL if r in LOWC else C


def M(n):
    if isinstance(n, bpy.types.Material):
        return n
    if n in PM:
        return PM[n]
    return mat.get(n)


def emit_mat(name, hexc, strength):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes.get("Principled BSDF")
    c = mat.hex2lin(hexc)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = strength
    return m


def build_materials():
    P = PM
    P["墙白"] = mat.paint("#F3EFE7", 0.6, name="F1B_暖白墙漆")
    P["垫_鼠尾草绿"] = mat.paint("#A9C2AE", 0.75, name="F1B_软包_鼠尾草绿")
    P["垫_雾蓝"] = mat.paint("#9DB6CC", 0.75, name="F1B_软包_雾蓝")
    P["垫_奶油"] = mat.paint("#F0E6D3", 0.75, name="F1B_软包_奶油")
    P["垫_芥末黄"] = mat.paint("#E5C47A", 0.75, name="F1B_软包_芥末黄")
    P["垫_珊瑚"] = mat.paint("#E7A08A", 0.75, name="F1B_软包_珊瑚")
    P["垫_灰蓝"] = mat.paint("#7E95A9", 0.7, name="F1B_软包_灰蓝")
    P["跑道"] = mat.paint("#D9876E", 0.85, name="F1B_软垫跑道")
    P["线白"] = mat.paint("#F6F3EC", 0.6, name="F1B_跑道线")
    P["不锈钢"] = mat.paint("#CDD1D6", 0.22, name="F1B_不锈钢滑梯", metallic=1.0)
    P["绳"] = mat.paint("#D8C8A8", 0.9, name="F1B_麻绳网")
    P["攀岩板"] = mat.paint("#E2CFA8", 0.6, name="F1B_桦木攀岩板")
    P["软木"] = mat.paint("#B88C5E", 0.85, name="F1B_软木地面")
    P["软木地垫"] = mat.paint("#CDB596", 0.9, name="F1B_软木橡胶软垫")
    P["垫缝"] = mat.paint("#A99476", 0.95, name="F1B_软垫拼缝")
    P["防滑石材"] = mat.paint("#D3CDC2", 0.7, name="F1B_防滑哑光石材")
    P["柜白"] = mat.paint("#F2EDE4", 0.45, name="F1B_白漆柜")
    P["橡木"] = mat.paint("#C9A579", 0.55, name="F1B_浅橡木")
    P["胡桃"] = mat.paint("#5B3F2B", 0.5, name="F1B_胡桃木")
    P["标签"] = mat.paint("#FBFAF5", 0.5, name="F1B_标签白")
    P["影音墙"] = mat.paint("#1E2A4C", 0.95, name="F1B_深蓝丝绒墙")
    P["影音地毯"] = mat.paint("#283048", 1.0, name="F1B_深蓝地毯")
    P["影音座"] = mat.paint("#8C8174", 0.95, name="F1B_灰褐丝绒座")
    P["遮光帘"] = mat.paint("#1A2340", 0.95, name="F1B_深蓝遮光帘")
    P["屏幕"] = mat.paint("#0B0D12", 0.15, name="F1B_幕布黑")
    P["黑框"] = mat.paint("#16171A", 0.5, name="F1B_黑框")
    P["故事墙"] = mat.paint("#F2E6D2", 0.7, name="F1B_故事塔暖墙")
    P["故事地毯"] = mat.paint("#B9785E", 1.0, name="F1B_故事塔地毯")
    P["地毯圆"] = mat.paint("#E7D9BE", 1.0, name="F1B_圆地毯")
    P["宠物墙"] = mat.paint("#E4E6DB", 0.7, name="F1B_宠物角墙漆")
    P["树干"] = mat.paint("#E6E0D4", 0.75, name="F1B_白桦树干")
    P["剑麻"] = mat.paint("#C5AA82", 0.95, name="F1B_剑麻绳")
    P["猫垫"] = mat.paint("#E9DFCB", 0.9, name="F1B_猫爬架垫")
    P["瓷砖"] = mat.paint("#EEF0EC", 0.35, name="F1B_防滑瓷砖白")
    P["砖缝"] = mat.paint("#B7BBB6", 0.9, name="F1B_砖缝")
    P["薄荷砖"] = mat.paint("#CFE7E0", 0.3, name="F1B_薄荷墙砖")
    P["卫浴墙"] = mat.paint("#F5F2EA", 0.6, name="F1B_卫生间墙漆")
    P["陶瓷"] = mat.paint("#F7F7F4", 0.15, name="F1B_白陶瓷")
    P["吊顶"] = M("灰泥_白")
    P["布灯罩"] = mat.paint("#F4EBDC", 0.9, name="F1B_亚麻灯罩")
    P["灯带"] = emit_mat("F1B_暖光灯带", "#FFD39A", 4.0)
    P["星"] = emit_mat("F1B_星空光纤", "#F4F1FF", 12.0)
    P["补光"] = emit_mat("F1B_植物补光", "#FBEFFF", 9.0)
    P["灯面"] = emit_mat("F1B_筒灯面", "#FFF1DC", 6.0)
    P["树干2"] = mat.paint("#7B5B43", 0.85, name="F1B_树屋树干")
    P["屋顶"] = mat.paint("#9A4E3A", 0.7, name="F1B_树屋红屋顶")
    P["木栈道"] = mat.paint("#A87D55", 0.75, name="F1B_木栈道")
    P["踏步石"] = mat.paint("#B9B4A8", 0.85, name="F1B_踏步石")
    P["水草背板"] = mat.paint("#24463B", 0.8, name="F1B_鱼缸水草背板")
    P["植草盘土"] = mat.paint("#4E3B2B", 1.0, name="F1B_草盘土")
    for i, c in enumerate(("#7A2A2A", "#2F4A3A", "#24324F", "#C8B48A", "#5A3A28", "#9A5A3C")):
        P["书%d" % i] = mat.paint(c, 0.6, name="F1B_书脊_%d" % i)
    for i, c in enumerate(("#E25B4C", "#F2C14E", "#4E9AD6", "#69BE7B", "#F09BB9", "#F7F4EE")):
        P["球%d" % i] = mat.plastic(c, name="F1B_海洋球_%d" % i)
    for i, c in enumerate(("#C9DCEB", "#EBC9C0", "#CFE3CF", "#EFE1B5", "#D9CDE6")):
        P["收纳%d" % i] = mat.paint(c, 0.95, name="F1B_收纳筐布_%d" % i)


# ------------------------------------------------------------------ 小工具
def mk_mesh(name, verts, faces, m, coll=None, smooth=False, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    (coll or ROOT_COLL).objects.link(o)
    me.materials.append(M(m))
    for p in me.polygons:
        p.use_smooth = smooth
    if uvs is None:
        kit.uv_world_box(o)
    else:
        uvl = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for li in p.loop_indices:
                uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    return o


def cuboids(name, boxes, m, coll=None):
    """一堆小方块合成一个网格。boxes: [(cx,cy,cz, sx,sy,sz, yaw_deg)]，世界坐标、中心点。"""
    vs, fs = [], []
    for (cx, cy, cz, sx, sy, sz, yaw) in boxes:
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        b = len(vs)
        for dz in (-sz / 2, sz / 2):
            for (dx, dy) in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
                vs.append((cx + dx * c - dy * s, cy + dx * s + dy * c, cz + dz))
        fs += [(b, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7), (b, b + 1, b + 5, b + 4),
               (b + 1, b + 2, b + 6, b + 5), (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7)]
    if not boxes:
        return None
    return mk_mesh(name, vs, fs, m, coll)


def seg_box(name, p, q, r, m, coll=None):
    """两点之间的细方杆（绳、管）：截面 2r×2r。返回 cuboid 参数（不建物体）。"""
    dx, dy, dz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    return (p, q, r, L)


def rods(name, segs, r, m, coll=None, sides=6, smooth=True):
    """很多根圆杆合成一个网格：segs = [(p, q)]。"""
    vs, fs = [], []
    for (p, q) in segs:
        d = [q[i] - p[i] for i in range(3)]
        L = math.sqrt(sum(v * v for v in d))
        if L < 1e-6:
            continue
        d = [v / L for v in d]
        a = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
        e1 = (d[1] * a[2] - d[2] * a[1], d[2] * a[0] - d[0] * a[2], d[0] * a[1] - d[1] * a[0])
        n1 = math.sqrt(sum(v * v for v in e1))
        e1 = [v / n1 for v in e1]
        e2 = (d[1] * e1[2] - d[2] * e1[1], d[2] * e1[0] - d[0] * e1[2], d[0] * e1[1] - d[1] * e1[0])
        b = len(vs)
        for P0 in (p, q):
            for k in range(sides):
                t = 2 * math.pi * k / sides
                vs.append(tuple(P0[i] + r * (math.cos(t) * e1[i] + math.sin(t) * e2[i]) for i in range(3)))
        for k in range(sides):
            k2 = (k + 1) % sides
            fs.append((b + k, b + k2, b + sides + k2, b + sides + k))
    if not fs:
        return None
    return mk_mesh(name, vs, fs, m, coll, smooth=smooth)


def icosphere_mesh(name, r, sub=1):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def src_obj(name, me, m):
    """实例源物体：放在 z=-50（最后删掉，只留链接复制）。"""
    o = bpy.data.objects.new(name, me)
    ROOT_COLL.objects.link(o)
    me.materials.append(M(m))
    o.location = (0, 0, -50)
    kit.uv_world_box(o)
    return o


def lowpoly(hi_name, lo_obj, web=False):
    me = lo_obj.data
    bpy.data.objects.remove(lo_obj, do_unlink=True)
    (F1B_game.WEB_ME if web else F1B_game.MOBILE_ME)[hi_name] = me


def yaw_of(u):
    return math.degrees(math.atan2(u[1], u[0]))


def tg(o, room, label=None, **kw):
    if o is None:
        return o
    d = dict(room=room, level="F1")
    if label:
        d["label_zh"] = label
    d.update(kw)
    kit.tag(o, **d)
    return o


def bbox_soft(size, loc, rot, m, name, room, label=None, w=0.02, seg=3, **kw):
    o = kit.beveled_box(size, loc, rot, mat=M(m), name=name, anchor="bottom", width=w, segments=seg)
    return tg(o, room, label, **kw)


def place(aid, loc, rot=0, scale=1, room=None, label=None, **kw):
    o = kit.place(aid, loc, rot, scale, name="F1B_" + aid, **kw)
    if o is not None:
        tg(o, room, label)
    return o


# ------------------------------------------------------------------ 房间墙面（按总图墙自动找面）
FACES = {}
_OPS = {}
_WALLS = []


def wall_ops(wid):
    if wid not in _OPS:
        _OPS[wid] = plan.openings(wall_id=wid)
    return _OPS[wid]


def faces_of(rid):
    """房间各面：结构内皮直线段 A→B（u 方向、n 内法线），带本墙洞口（s = 洞口中心离 A 的距离）。"""
    if rid in FACES:
        return FACES[rid]
    if not _WALLS:
        _WALLS.extend(plan.walls_fixed("F1"))
    poly = [(float(p[0]), float(p[1])) for p in plan.room(rid)["polygon"]]
    a2 = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
             for i in range(len(poly)))
    if a2 < 0:
        poly = poly[::-1]
    subs = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 1e-6:
            continue
        u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        nin = (-u[1], u[0])
        iv = []
        for w in _WALLS:
            a, b = w["p0"], w["p1"]
            da = (a[0] - p[0]) * nin[0] + (a[1] - p[1]) * nin[1]
            db = (b[0] - p[0]) * nin[0] + (b[1] - p[1]) * nin[1]
            if abs(da) > 0.03 or abs(db) > 0.03:
                continue
            ta = (a[0] - p[0]) * u[0] + (a[1] - p[1]) * u[1]
            tb = (b[0] - p[0]) * u[0] + (b[1] - p[1]) * u[1]
            t0, t1 = max(0.0, min(ta, tb)), min(L, max(ta, tb))
            if t1 - t0 > 0.05:
                iv.append((t0, t1, w))
        iv.sort(key=lambda z: z[0])
        res, cur = [], 0.0
        for t0, t1, w in iv:
            if t0 > cur + 0.02:
                res.append((cur, t0, None))
            t0 = max(t0, cur)
            if t1 - t0 > 0.02:
                res.append((t0, t1, w))
                cur = t1
        if cur < L - 0.02:
            res.append((cur, L, None))
        for t0, t1, w in res:
            subs.append(dict(P=(p[0] + u[0] * t0, p[1] + u[1] * t0), Q=(p[0] + u[0] * t1, p[1] + u[1] * t1),
                             u=u, n=nin, w=w, th=float(w["thickness"]) if w else 0.2))
    m = len(subs)
    st, en, rfx = [None] * m, [None] * m, [False] * m
    for i in range(m):
        j = (i + 1) % m
        si, sj = subs[i], subs[j]
        di, dj = si["th"] / 2, sj["th"] / 2
        pi = (si["P"][0] + si["n"][0] * di, si["P"][1] + si["n"][1] * di)
        pj = (sj["P"][0] + sj["n"][0] * dj, sj["P"][1] + sj["n"][1] * dj)
        ui, uj = si["u"], sj["u"]
        cr = ui[0] * uj[1] - ui[1] * uj[0]
        if abs(cr) < 1e-4:
            en[i] = (si["Q"][0] + si["n"][0] * di, si["Q"][1] + si["n"][1] * di)
            st[j] = pj
        else:
            dx, dy = pj[0] - pi[0], pj[1] - pi[1]
            t = (dx * uj[1] - dy * uj[0]) / cr
            X = (pi[0] + ui[0] * t, pi[1] + ui[1] * t)
            en[i] = X
            st[j] = X
            if cr < 0:
                rfx[i] = True
    faces = []
    for i, s in enumerate(subs):
        A, B = st[i], en[i]
        L = math.hypot(B[0] - A[0], B[1] - A[1])
        if L < 0.05:
            continue
        u = s["u"]
        ops = []
        if s["w"]:
            for o in wall_ops(s["w"]["id"]):
                c = o["center"]
                sc = (c[0] - A[0]) * u[0] + (c[1] - A[1]) * u[1]
                pp = (c[0] - A[0]) * s["n"][0] + (c[1] - A[1]) * s["n"][1]
                if -0.05 < sc < L + 0.05 and abs(pp) < 0.8:
                    k = o.get("kind") or "window"
                    ops.append(dict(id=o["id"], s=sc, w=float(o["width"]), h=float(o["height"]),
                                    sill=float(o.get("sill") or 0.0), kind=k,
                                    shape="arch" if (o.get("shape") == "arch" or k == "arch") else "rect"))
        ops.sort(key=lambda q: q["s"])
        faces.append(dict(rid=rid, A=A, B=B, u=u, n=s["n"], L=L, th=s["th"],
                          wid=s["w"]["id"] if s["w"] else None,
                          glass=bool(s["w"] and s["w"]["kind"] == "glass"),
                          ops=ops, rfx_end=rfx[i], rfx_start=rfx[i - 1]))
    FACES[rid] = faces
    return faces


def pt(f, s, off=0.0):
    return (f["A"][0] + f["u"][0] * s + f["n"][0] * off, f["A"][1] + f["u"][1] * s + f["n"][1] * off)


def face_by_wall(rid, wid):
    for f in faces_of(rid):
        if f["wid"] == wid:
            return f
    raise KeyError("%s 没有墙 %s" % (rid, wid))


def is_door(o):
    return o["sill"] < 0.05


def free_spans(f, margin=0.03, door_margin=None, window_too=True):
    """面上不碰洞口的区段 [(s0, s1)]。"""
    cuts = []
    for o in f["ops"]:
        if is_door(o) or window_too:
            mg = door_margin if (door_margin is not None and is_door(o)) else margin
            cuts.append((o["s"] - o["w"] / 2 - mg, o["s"] + o["w"] / 2 + mg))
    cuts.sort()
    res, cur = [], 0.0
    for c0, c1 in cuts:
        if c0 > cur:
            res.append((cur, min(c0, f["L"])))
        cur = max(cur, c1)
    if cur < f["L"]:
        res.append((cur, f["L"]))
    return [(a, b) for a, b in res if b - a > 0.12]


def floors():
    fin = {"F1_PLAY": "软木", "F1_TSW": "软木地垫", "F1_PETS": "树皮覆盖土", "F1_TOYS": "软木",
           "F1_WC3": "瓷砖", "F1_MEDIA": "影音地毯", "F1_TNW": "故事地毯", "F1_STAIR_W": "防滑石材"}
    for r in ROOM_IDS:
        rr = plan.room(r)
        holes = None
        if r == "F1_STAIR_W":
            st = plan.tower("T_STAIR_W")["stair"]
            holes = [plan.circle_polygon(st["center"], float(st["r_inner"]) - 0.02, 24)]
        fl = kit.polygon_floor(rr["polygon"], F, 0.03, mat=M(fin[r]), name="F1B_地面_" + r, holes=holes)
        tg(fl, r, rr.get("name_zh", r) + "地面", role="floor", collide=True)
    # 卫生间地砖缝（0.3 m 砖）
    bx = []
    x0, x1, y0, y1 = -12.9, -7.1, 16.1, 18.9
    x = x0 + 0.3
    while x < x1 - 0.05:
        bx.append((x, (y0 + y1) / 2, F + 0.0006, 0.004, y1 - y0, 0.001, 0))
        x += 0.3
    y = y0 + 0.3
    while y < y1 - 0.05:
        bx.append(((x0 + x1) / 2, y, F + 0.0006, x1 - x0, 0.004, 0.001, 0))
        y += 0.3
    tg(cuboids("F1B_卫生间砖缝", bx, "砖缝"), "F1_WC3", role="floor")
    # 打闹区（第二遍）：软木底上铺 1 m 拼接软垫，垫间留 2 cm 软木缝，四色错拼；四周留 0.35 m 软木边
    poly = plan.room("F1_PLAY")["polygon"]
    tiles = {k: [] for k in ("垫_鼠尾草绿", "垫_奶油", "垫_雾蓝", "垫_芥末黄")}
    order = ["垫_奶油", "垫_鼠尾草绿", "垫_奶油", "垫_雾蓝", "垫_奶油", "垫_芥末黄"]
    x0, x1, y0, y1 = -23.7 + 0.35, -7.1 - 0.35, 0.3 + 0.35, 11.94 - 0.35
    i = 0
    y = y0
    while y + 1.0 <= y1 + 1e-6:
        x = x0
        j = 0
        while x + 1.0 <= x1 + 1e-6:
            cx, cy = x + 0.5, y + 0.5
            ok = all(plan.point_in_polygon((cx + dx, cy + dy), poly) for dx in (-0.5, 0.5) for dy in (-0.5, 0.5))
            a = F1B_game.ARENA
            in_arena = a[0] + 0.5 <= cx <= a[1] - 0.5 and a[2] + 0.5 <= cy <= a[3] - 0.5
            if ok and not in_arena and not (cx < -20.05 and cy < 3.95):
                tiles[order[(i * 3 + j * 2 + (i * j) % 3) % 6]].append((cx, cy, F + 0.012, 0.98, 0.98, 0.024, 0))
            x += 1.0
            j += 1
        y += 1.0
        i += 1
    tm = F1B_play.tile_mats()
    for k, b in tiles.items():
        o = cuboids("F1B_拼接软垫_" + k, b, tm[k])
        if o:
            kit.bevel(o, 0.006, 1)
            tg(o, "F1_PLAY", "拼接软垫", role="floor", collide=True)


BOX_X0, BOX_X1, BOX_Y0, BOX_Y1 = -23.65, -12.35, 13.35, 24.65   # 二层景箱洞（F2_RAIN 缩 0.35，改动）


def in_box(x, y):
    return BOX_X0 < x < BOX_X1 and BOX_Y0 < y < BOX_Y1 and not (x < -20.15 and y > 21.15)


# 玩具间、儿童卫生间西边 0.65 m 一条在景箱洞下：吊顶 3.55，其余 4.55
SPLIT = {
    "F1_TOYS": ([(-13.0, 13.35), (-12.35, 13.35), (-12.35, 16.0), (-13.0, 16.0)],
                [(-13.0, 12.0), (-7.0, 12.0), (-7.0, 16.0), (-12.35, 16.0), (-12.35, 13.35), (-13.0, 13.35)]),
    "F1_WC3": ([(-13.0, 16.0), (-12.35, 16.0), (-12.35, 19.0), (-13.0, 19.0)],
               [(-12.35, 16.0), (-7.0, 16.0), (-7.0, 19.0), (-12.35, 19.0)]),
}


def ceilings():
    for r in ROOM_IDS:
        if r == "F1_STAIR_W":
            continue      # 楼梯塔通高到二层，不做吊顶
        rr = plan.room(r)
        if r in SPLIT:
            lo, hi = SPLIT[r]
            tg(kit.polygon_floor(lo, CL + 0.02, 0.02, mat=M("吊顶"), name="F1B_吊顶低_" + r), r, role="ceiling")
            tg(kit.polygon_floor(hi, C + 0.02, 0.02, mat=M("吊顶"), name="F1B_吊顶_" + r), r, role="ceiling")
            continue
        z = ceil_of(r)
        c = kit.polygon_floor(rr["polygon"], z + 0.02, 0.02, mat=M("影音墙" if r == "F1_MEDIA" else "吊顶"),
                              name="F1B_吊顶_" + r)
        tg(c, r, role="ceiling")
    # 跌级立面（3.57~4.55）：x=-12.35 一道（y 13.35~19），y=13.35 一小段（x -13~-12.35）
    sof = [(-12.35 + 0.01, 14.675, (CL + 0.02 + C) / 2, 0.02, 2.65, C - CL - 0.02, 0),
           (-12.35 + 0.01, 17.5, (CL + 0.02 + C) / 2, 0.02, 2.8, C - CL - 0.02, 0),
           (-12.675, 13.35 - 0.01, (CL + 0.02 + C) / 2, 0.65, 0.02, C - CL - 0.02, 0)]
    tg(cuboids("F1B_吊顶跌级_玩具间卫生间", sof[:1] + sof[2:], "吊顶"), "F1_TOYS", role="ceiling")
    tg(cuboids("F1B_吊顶跌级_卫生间", sof[1:2], "吊顶"), "F1_WC3", role="ceiling")


WALL_MAT = {"F1_PLAY": "墙白", "F1_TSW": "墙白", "F1_PETS": "宠物墙", "F1_TOYS": "墙白", "F1_WC3": "卫浴墙",
            "F1_MEDIA": "影音墙", "F1_TNW": "故事墙"}


def wall_finishes():
    for r in ROOM_IDS:
        if r == "F1_STAIR_W":
            continue      # 楼梯塔保持石墙（SHELL_A）
        for i, f in enumerate(faces_of(r)):
            if f["glass"]:
                continue
            cuts = [0.0, f["L"]]
            if r in SPLIT:
                for k, v in ((0, BOX_X1), (1, BOX_Y0)):
                    if abs(f["u"][k]) > 1e-6:
                        s = (v - f["A"][k]) / f["u"][k]
                        if 0.05 < s < f["L"] - 0.05:
                            cuts.append(s)
            cuts.sort()
            for j, (sa, sb) in enumerate(zip(cuts[:-1], cuts[1:])):
                mp = pt(f, (sa + sb) / 2, 0.1)
                zc = CL if (r in LOWC or (r in SPLIT and in_box(mp[0], mp[1]))) else C
                sub = dict(f)
                sub["A"] = pt(f, sa, 0)
                sub["L"] = sb - sa
                sub["ops"] = [dict(o, s=o["s"] - sa) for o in f["ops"] if sa <= o["s"] <= sb]
                wall_piece(r, sub, zc, "%d_%d" % (i, j))


def cut_arch(o, m, cx=-22.25, half=1.2, top=3.2, y0=3.0, y1=3.75):
    """从 o 上切掉拱门 OF1_087 那一块（x=cx±half，地面到拱顶）。"""
    spring = F + top - half
    pts = [(cx - half, F - 0.05), (cx + half, F - 0.05)]
    pts += [(cx + half * math.cos(math.pi * i / 32), spring + half * math.sin(math.pi * i / 32)) for i in range(33)]
    n = len(pts)
    vs = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
    fs = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    fs += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    knife = mk_mesh("F1B_门洞刀", vs, fs, m)
    md = o.modifiers.new("门洞", "BOOLEAN")
    md.operation, md.solver, md.object = "DIFFERENCE", "EXACT", knife
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.remove(md)
    old, name = o.data, o.data.name
    o.data = me
    bpy.data.meshes.remove(old)
    me.name = name
    bpy.data.objects.remove(knife, do_unlink=True)


def wall_piece(r, f, zc, tag_):
    if True:
        if True:
            opl = []
            for o in f["ops"]:
                w, h, sl = o["w"], o["h"], o["sill"]
                half = min(w / 2, o["s"] - 0.01, f["L"] - o["s"] - 0.01)
                if half < 0.05:
                    continue
                if sl + h > zc - F - 0.02:
                    h = zc - F - 0.02 - sl        # 洞口顶高过吊顶，饰面留 2 cm 收口
                if h < 0.1:
                    continue
                shape = o["shape"]
                if shape == "arch" and h < half + 0.05:
                    shape = "rect"
                opl.append(dict(offset=o["s"], width=2 * half, height=h, sill_wall=sl, shape=shape))
            p0, p1 = pt(f, 0, FT / 2), pt(f, f["L"], FT / 2)
            o = kit.wall(p0, p1, F, zc, FT, opl, mat=M(WALL_MAT[r]), name="F1B_墙饰面_%s_%s" % (r, tag_))
            if r == "F1_TSW" and tag_ in ("2_0", "3_0"):   # 塔这一侧的墙皮伸进了通打闹区的拱门
                cut_arch(o, M(WALL_MAT[r]))
            tg(o, r, role="wall", x_finish="墙面饰面 0.02")


def skirtings():
    for r in ("F1_PETS", "F1_TOYS", "F1_TNW"):
        rr = plan.room(r)
        cx, cy = rr["_centroid"]
        for i, f in enumerate(faces_of(r)):
            if f["glass"]:
                continue
            for s0, s1 in free_spans(f, 0.02, window_too=False):
                q0, q1 = pt(f, s0, FT), pt(f, s1, FT)
                sk = parts.skirting([(q0[0], q0[1], F), (q1[0], q1[1], F)], center=(cx, cy),
                                    name="F1B_踢脚_%s_%d" % (r, i), room=r)
                tg(sk, r, float_ok=True)


# ------------------------------------------------------------------ 软包墙裙、包角
PAD_CYCLE = ["垫_鼠尾草绿", "垫_奶油", "垫_雾蓝", "垫_奶油"]


def wall_padding(r, top=1.05):
    k = 0
    for i, f in enumerate(faces_of(r)):
        if f["glass"]:
            continue
        cuts = []
        for o in f["ops"]:
            if is_door(o):
                cuts.append((o["s"] - o["w"] / 2 - 0.12, o["s"] + o["w"] / 2 + 0.12, 0.0))
            elif o["sill"] < top + 0.05:
                cuts.append((o["s"] - o["w"] / 2 - 0.02, o["s"] + o["w"] / 2 + 0.02, o["sill"] - 0.04))
        if f["rfx_end"]:
            cuts.append((f["L"] - 0.3, f["L"] + 1, 0.0))
        if f["rfx_start"]:
            cuts.append((-1, 0.3, 0.0))
        if r == "F1_TSW" and i == 3:                       # 墙裙东头收到 x ≤ -23.50，让出拱门
            cuts.append((-1, 0.57, 0.0))
        bps = sorted(set([0.0, f["L"]] + [min(max(c[0], 0.0), f["L"]) for c in cuts] +
                         [min(max(c[1], 0.0), f["L"]) for c in cuts]))
        segs = []
        for a, b in zip(bps[:-1], bps[1:]):
            if b - a < 1e-3:
                continue
            m_ = (a + b) / 2
            t = top
            for c0, c1, ct in cuts:
                if c0 <= m_ <= c1:
                    t = min(t, ct)
            if segs and abs(segs[-1][2] - t) < 1e-6 and abs(segs[-1][1] - a) < 1e-6:
                segs[-1] = (segs[-1][0], b, t)
            else:
                segs.append((a, b, t))
        for a, b, t in segs:
            if b - a < 0.15 or t < 0.2:
                continue
            nseg = max(1, int(round((b - a) / 1.0)))
            pw = (b - a) / nseg
            for j in range(nseg):
                s = a + pw * (j + 0.5)
                c = pt(f, s, FT + 0.025)
                bbox_soft((pw - 0.012, 0.05, t - 0.005), (c[0], c[1], F), yaw_of(f["u"]),
                          PAD_CYCLE[k % 4], "F1B_软包墙裙_%s_%d_%d" % (r, i, j), r, None, w=0.015, seg=2,
                          role="wall_mounted")
                k += 1


def corner_guards(r, h=1.6):
    fs = faces_of(r)
    boxes = []
    for i, f in enumerate(fs):
        g = fs[(i + 1) % len(fs)]
        if f["rfx_end"] and not f["glass"] and not g["glass"]:
            X = f["B"]
            ui, uj = f["u"], g["u"]
            a = pt(f, f["L"] - 0.095, FT + 0.02)
            boxes.append((a[0], a[1], F + h / 2, 0.31, 0.04, h, yaw_of(ui)))
            b = (X[0] + uj[0] * 0.095 + g["n"][0] * (FT + 0.02), X[1] + uj[1] * 0.095 + g["n"][1] * (FT + 0.02))
            boxes.append((b[0], b[1], F + h / 2, 0.31, 0.04, h, yaw_of(uj)))
        if f["glass"]:
            continue
        for o in f["ops"]:
            if not is_door(o):
                continue
            hh = min(o["h"] - 0.05, h)
            for sg in (-1, 1):
                se = o["s"] + sg * o["w"] / 2
                c = pt(f, se + sg * 0.055, FT + 0.02)
                boxes.append((c[0], c[1], F + hh / 2, 0.11, 0.04, hh, yaw_of(f["u"])))
                d0, d1 = FT + 0.04, -(f["th"] / 2) + 0.01
                c2 = pt(f, se - sg * 0.02, (d0 + d1) / 2)
                boxes.append((c2[0], c2[1], F + hh / 2, 0.04, d0 - d1, hh, yaw_of(f["u"])))
    o = cuboids("F1B_柱角门边包软_" + r, boxes, "垫_珊瑚")
    if o:
        kit.bevel(o, 0.008, 2)
        tg(o, r, "柱角门边防撞软包", role="wall_mounted")


# ------------------------------------------------------------------ 城堡壁画（程序画，一张图）
def paint_mural(path, W=3200, H=768):
    import numpy as np
    rng = np.random.default_rng(7)
    A = W / H
    Y = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    X = np.linspace(0.0, A, W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)

    def hx(h):
        return np.array([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)], np.float32)

    def over(img, mask, col, a=1.0):
        m = np.clip(mask, 0, 1)[..., None] * a
        img[:] = img * (1 - m) + col * m

    img = np.zeros((H, W, 3), np.float32)
    t = np.clip((Y - 0.3) / 0.7, 0, 1)[..., None]
    img[:] = hx("#EEF4EC") * (1 - t) + hx("#8DC0E3") * t
    # 太阳
    over(img, np.exp(-(((X - 0.55) ** 2 + (Y - 0.86) ** 2) / 0.004)), hx("#FFF3C8"), 0.9)
    # 云
    for (cx, cy, s) in ((0.9, 0.86, 1.0), (1.9, 0.9, 0.8), (3.3, 0.88, 1.1), (3.95, 0.8, 0.7), (2.6, 0.74, 0.6)):
        m = np.zeros_like(X)
        for (dx, dy, r) in ((0, 0, 0.09), (0.09, 0.02, 0.07), (-0.09, 0.0, 0.065), (0.04, 0.05, 0.07), (-0.04, 0.045, 0.06)):
            m = m + np.exp(-(((X - cx - dx * s) ** 2) / (r * s) ** 2 + ((Y - cy - dy * s) ** 2) / (0.7 * r * s) ** 2))
        over(img, np.clip(m * 1.3, 0, 1), hx("#FFFFFF"), 0.9)
    # 彩虹（淡）
    rr = np.sqrt((X - 2.1) ** 2 + ((Y + 0.55) * 1.0) ** 2)
    for k, c in enumerate(("#E58A7E", "#F0B77A", "#F3DC8A", "#A9D59A", "#8EC2E2", "#B4A2D8")):
        r0 = 1.62 - k * 0.028
        over(img, ((rr < r0) & (rr > r0 - 0.028)).astype(np.float32), hx(c), 0.38)
    # 热气球
    for (bx, by, c) in ((0.38, 0.78, "#E8705E"), (3.72, 0.9, "#F2C14E")):
        over(img, (((X - bx) / 0.05) ** 2 + ((Y - by) / 0.065) ** 2 < 1).astype(np.float32), hx(c))
        over(img, ((np.abs(X - bx) < 0.012) & (Y > by - 0.105) & (Y < by - 0.085)).astype(np.float32), hx("#8A5A3A"))
    # 远山、中山、近草地
    h1 = 0.40 + 0.06 * np.sin(X * 1.7 + 0.5) + 0.03 * np.sin(X * 4.1)
    over(img, (Y < h1).astype(np.float32), hx("#B9D5A6"))
    h2 = 0.28 + 0.05 * np.sin(X * 1.3 + 2.0) + 0.025 * np.sin(X * 3.7 + 1.0)
    over(img, (Y < h2).astype(np.float32), hx("#93C283"))

    def castle(cx, base, s, wall="#F3E8D2", shade="#DCCCB0", roof="#4F6FA8"):
        body = (np.abs(X - cx) < 0.28 * s) & (Y > base) & (Y < base + 0.30 * s)
        over(img, body.astype(np.float32), hx(wall))
        over(img, ((X > cx + 0.12 * s) & body).astype(np.float32), hx(shade), 0.5)
        # 城垛
        for k in range(-6, 7):
            over(img, ((np.abs(X - (cx + k * 0.045 * s)) < 0.012 * s) & (Y > base + 0.30 * s) &
                       (Y < base + 0.33 * s)).astype(np.float32), hx(wall))
        for (tx, tw, th, rh) in ((-0.30, 0.07, 0.48, 0.16), (0.30, 0.07, 0.48, 0.16), (0.0, 0.10, 0.62, 0.22),
                                 (-0.14, 0.05, 0.42, 0.12), (0.14, 0.05, 0.42, 0.12)):
            x0 = cx + tx * s
            tower = (np.abs(X - x0) < tw * s) & (Y > base) & (Y < base + th * s)
            over(img, tower.astype(np.float32), hx(wall))
            over(img, ((X > x0 + tw * 0.3 * s) & tower).astype(np.float32), hx(shade), 0.45)
            yb = base + th * s
            cone = (Y > yb) & (Y < yb + rh * s) & (np.abs(X - x0) < (tw * 1.25 * s) * (1 - (Y - yb) / (rh * s)))
            over(img, cone.astype(np.float32), hx(roof))
            over(img, ((np.abs(X - x0) < 0.004 * s + 0.002) & (Y > yb + rh * s) & (Y < yb + rh * s + 0.06 * s)).astype(np.float32), hx("#6B5A44"))
            over(img, ((X > x0) & (X < x0 + 0.05 * s) & (Y > yb + rh * s + 0.03 * s) & (Y < yb + rh * s + 0.06 * s)).astype(np.float32), hx("#E2574C"))
            # 塔窗
            over(img, ((np.abs(X - x0) < 0.018 * s) & (Y > base + th * s * 0.62) & (Y < base + th * s * 0.74)).astype(np.float32), hx("#40517A"))
        # 城门
        dr = ((np.abs(X - cx) < 0.06 * s) & (Y > base) & (Y < base + 0.10 * s)) | \
             ((((X - cx) / (0.06 * s)) ** 2 + ((Y - base - 0.10 * s) / (0.06 * s)) ** 2) < 1)
        over(img, dr.astype(np.float32), hx("#7A5536"))
        for k in (-0.2, -0.1, 0.1, 0.2):
            over(img, ((np.abs(X - (cx + k * s)) < 0.016 * s) & (Y > base + 0.16 * s) & (Y < base + 0.23 * s)).astype(np.float32), hx("#40517A"))

    castle(1.40, 0.30, 0.55)
    castle(2.80, 0.12, 1.0)
    h3 = 0.13 + 0.03 * np.sin(X * 2.2) + 0.015 * np.sin(X * 6.0 + 1)
    over(img, (Y < h3).astype(np.float32), hx("#78AF6E"))
    # 树
    for tx in (0.12, 0.42, 0.62, 1.95, 2.15, 3.55, 3.75, 4.05):
        ty = 0.17 + 0.03 * math.sin(tx * 2.2)
        sc = 0.8 + 0.4 * ((tx * 7.3) % 1)
        over(img, ((np.abs(X - tx) < 0.012 * sc) & (Y > ty - 0.02) & (Y < ty + 0.12 * sc)).astype(np.float32), hx("#7B5B3E"))
        over(img, ((((X - tx) / (0.07 * sc)) ** 2 + ((Y - ty - 0.15 * sc) / (0.09 * sc)) ** 2) < 1).astype(np.float32), hx("#4E8B57"))
        over(img, ((((X - tx + 0.02 * sc) / (0.04 * sc)) ** 2 + ((Y - ty - 0.18 * sc) / (0.05 * sc)) ** 2) < 1).astype(np.float32), hx("#6BA86E"), 0.7)
    # 小花
    pts = rng.random((420, 2))
    cols = [hx(c) for c in ("#F4D35E", "#F7F1E8", "#EE8E8A", "#C7A4E0")]
    for k, (u, v) in enumerate(pts):
        px, py = int(u * (W - 1)), int((1 - v * 0.12) * (H - 1))
        img[max(0, py - 2):py + 2, max(0, px - 2):px + 2] = cols[k % 4]
    # 水彩纸感
    nz = (np.sin(X * 23.0 + np.sin(Y * 17.0) * 2) * np.sin(Y * 31.0 + X * 3) * 0.018)[..., None]
    img[:] = np.clip(img * (1 + nz), 0, 1)
    px = np.ones((H, W, 4), np.float32)
    px[..., :3] = img[::-1]
    im = bpy.data.images.new("F1B_城堡壁画", W, H, alpha=False)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = path
    im.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = 88
    im.save()
    bpy.data.images.remove(im)
    return path


def mural():
    os.makedirs(TEXDIR, exist_ok=True)
    p = paint_mural(os.path.join(TEXDIR, "城堡壁画.jpg"))
    img = bpy.data.images.load(p)
    m = bpy.data.materials.new("F1B_城堡壁画")
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    f = face_by_wall("F1_PLAY", "WF1_014")
    z0, z1 = F + 1.06, 4.45
    L = f["L"]
    wins = [(o["s"] - o["w"] / 2 - 0.05, o["s"] + o["w"] / 2 + 0.05, F + o["sill"] + o["h"] + 0.05) for o in f["ops"]]
    rects = []
    ztop_cut = max(w[2] for w in wins) if wins else z0
    rects.append((0.0, L, ztop_cut, z1))
    cur = 0.0
    for a, b_, _ in sorted(wins):
        if a > cur:
            rects.append((cur, a, z0, ztop_cut))
        cur = b_
    if cur < L:
        rects.append((cur, L, z0, ztop_cut))
    vs, fs, uv = [], [], []
    for (s0, s1, za, zb) in rects:
        b0 = len(vs)
        for (s, z) in ((s0, za), (s1, za), (s1, zb), (s0, zb)):
            p_ = pt(f, s, FT + 0.003)
            vs.append((p_[0], p_[1], z))
            uv.append((s / L, (z - z0) / (z1 - z0)))
        fs.append((b0, b0 + 1, b0 + 2, b0 + 3))
    o = mk_mesh("F1B_城堡壁画", vs, fs, m, uvs=uv)
    tg(o, "F1_PLAY", "整面城堡壁画", role="wall_mounted")


# ------------------------------------------------------------------ 打闹区
def play_room():
    R = "F1_PLAY"
    h = sys.modules[__name__]
    wall_padding(R)
    corner_guards(R)
    F1B_play.mural(h)
    # 攀岩墙：滑梯塔那面短墙（x=-20.4，朝东）
    f = face_by_wall(R, "WF1_141")
    s0, s1 = 0.15, f["L"] - 0.15
    c = pt(f, (s0 + s1) / 2, FT + 0.025)
    board = kit.box((s1 - s0, 0.04, 2.75), (c[0], c[1], F + 0.12), yaw_of(f["u"]), M("攀岩板"), "F1B_攀岩墙板",
                    anchor="bottom")
    kit.bevel(board, 0.006, 2)
    tg(board, R, "儿童攀岩墙", role="wall_mounted", clickable=True)
    hold_src = []
    for i in range(6):
        hold_src.append(src_obj("F1B_岩点源_%d" % i, hold_mesh("F1B_岩点网格_%d" % i, i, 8), "球%d" % i))
        lowpoly("F1B_岩点网格_%d" % i, src_obj("F1B_岩点低源_%d" % i, hold_mesh("F1B_岩点低_%d" % i, i, 4,
                ((0.0, 0.062), (0.072, 0.082), (0.115, 0.032))), "球%d" % i))
    for k in range(46):
        s = s0 + 0.2 + RNG.random() * (s1 - s0 - 0.4)
        z = F + 0.35 + RNG.random() * 2.35
        p_ = pt(f, s, FT + 0.044)
        sc = 0.85 + RNG.random() * 0.4
        o = kit.dup(hold_src[k % 6], (p_[0], p_[1], z), (RNG.random() * 360, 0, math.degrees(math.atan2(f["n"][1], f["n"][0]))),
                    (sc, sc, sc), name="F1B_岩点")
        tg(o, R, role="wall_mounted")
    c = pt(f, f["L"] / 2, FT + 0.85)
    bbox_soft((f["L"] - 0.2, 1.6, 0.3), (c[0], c[1], F), yaw_of(f["u"]), "垫_灰蓝", "F1B_攀岩保护垫", R, "攀岩保护垫",
              w=0.04)
    # 软垫跑道（圆角环形）
    a = F1B_game.ARENA
    track(R, ((a[0] + a[1]) / 2, (a[2] + a[3]) / 2), a[1] - a[0], a[3] - a[2], F1B_game.LANE, rad=0.35, top=F1B_game.TOP)
    # 绳网攀爬架
    net_gym(R, (-21.3, -16.9), (7.7, 10.8))
    # 第二遍：滑梯从塔里穿拱门滑进打闹区，出口前 2 m 缓冲垫在打闹区（y 3.45~5.45），前方 6.5 m 无玻璃无柱
    bbox_soft((1.3, 2.0, 0.25), (-22.5, 4.45, F), 0, "垫_珊瑚", "F1B_滑梯出口缓冲垫", R, "滑梯出口 2 m 缓冲垫",
              w=0.05, collide=True)
    # 地上散的玩具
    for (aid, x, y, rot, sc) in (("toy_football", -17.9, 4.8, 30, 0.55), ("plush_unicorn", -20.9, 11.35, 120, 1.0),
                                 ("plush_teddy_brown", -12.2, 11.45, 200, 1.0), ("plush_elephant", -17.75, 6.9, 60, 1.0)):
        dz = {"toy_football": 0.024, "plush_elephant": 0.14}.get(aid, 0.0)     # v4c：熊和独角兽落地，象站在黄垫上
        place(aid, (x, y, F + dz), rot, sc, R, "玩具")
    # 家长软长凳（两拱门之间的东墙）
    xm = -7.1 - 0.05 - 0.25
    bbox_soft((0.5, 2.0, 0.32), (xm, 5.35, F), 0, "橡木", "F1B_家长凳_座框", R, "家长软长凳", w=0.01)
    bbox_soft((0.5, 2.0, 0.12), (xm, 5.35, F + 0.32), 0, "垫_芥末黄", "F1B_家长凳_坐垫", R, None, w=0.03)
    for k in range(3):
        bbox_soft((0.14, 0.55, 0.4), (-7.1 - 0.05 - 0.09, 4.65 + k * 0.7, F + 0.44), 0, "垫_奶油", "F1B_家长凳_靠包",
                  R, None, w=0.05, seg=3, role="wall_mounted")
    # 玻璃隔墙防撞贴和横档
    glass_safety()
    # 吊灯（亚麻鼓形）
    for (x, y) in ((-19.0, 2.2), (-13.8, 4.2), (-9.4, 3.0), (-18.8, 9.3), (-12.3, 7.8), (-9.4, 10.2)):
        drum_pendant(R, x, y, C, 0.75, 3.55)
    INFO_PLAY.update(F1B_play.build(h))
    INFO_PLAY["game"] = F1B_game.build(h)
    v4c_fix()


def v4c_fix():
    """v4c 检查小补。枕头和散球的源在 F1B_game.py，这里照成件上的数改。"""
    for k, drop in {7: 0.060, 8: 0.046, 9: 0.051, 10: 0.044, 17: 0.038, 18: 0.055, 19: 0.029, 20: 0.062}.items():
        bpy.data.objects["F1B_枕头_%02d" % k].location.z -= drop
    for nm, xy in (("F1B_抱球_27", (-14.35, 0.60)), ("F1B_抱球_28", (-14.05, 0.70))):
        bpy.data.objects[nm].location.xy = xy
    for i in range(1, 31):
        o = bpy.data.objects["F1B_抱球_%02d" % i]
        mats = o.data.materials[0]
        o.data = F1B_game.ball_mesh(o.name + "_圆", 0.1, 3, mats)          # 320 面
        low = F1B_game.ball_mesh(o.name + "_圆_低", 0.1, 3, mats)
        low.use_fake_user = True
        F1B_game.MOBILE[o.name] = low
    for i in (1, 2, 5, 6, 8, 9):                                             # v4d：陷进城堡垫子 3.8 厘米，抬起来
        bpy.data.objects["F1B_抱球_%02d" % i].location.z += 0.04
    for i, xy in ((16, (-13.02, 3.06)), (19, (-13.133, 4.192)), (20, (-13.04, 4.49))):   # v4d：和小球插在一起，挪开
        bpy.data.objects["F1B_抱球_%02d" % i].location.xy = xy


def hold_mesh(name, seed, na, prof=None):
    """攀岩点：从板面凸出约 11 厘米的蘑菇头，头比根大，手指扣得住。轴向 +X。"""
    rr = random.Random(900 + seed)
    prof = prof or [(0.0, 0.062), (0.04, 0.052), (0.072, 0.082), (0.098, 0.07), (0.115, 0.032)]
    vs, fs = [], []
    for h_, r_ in prof:
        for i in range(na):
            a = 2 * math.pi * i / na
            q = r_ * (1 + rr.uniform(-0.16, 0.16) * (h_ > 0.03))
            vs.append((h_, q * math.cos(a), q * math.sin(a) * 0.8))
    for j in range(len(prof) - 1):
        for i in range(na):
            k = (i + 1) % na
            fs.append((j * na + i, j * na + k, (j + 1) * na + k, (j + 1) * na + i))
    tip = len(vs)
    vs.append((0.12, 0.0, 0.0))
    fs += [((len(prof) - 1) * na + i, (len(prof) - 1) * na + (i + 1) % na, tip) for i in range(na)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return me


def rrect(cx, cy, w, d, r, n=6):
    pts = []
    for (qx, qy, a0) in ((cx + w / 2 - r, cy + d / 2 - r, 0), (cx - w / 2 + r, cy + d / 2 - r, 90),
                         (cx - w / 2 + r, cy - d / 2 + r, 180), (cx + w / 2 - r, cy - d / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((qx + r * math.cos(a), qy + r * math.sin(a)))
    return pts


def track(R, ctr, w, d, lane, rad=1.6, top=F + 0.04):
    cx, cy = ctr
    outer = rrect(cx, cy, w, d, rad)
    inner = rrect(cx, cy, w - 2 * lane, d - 2 * lane, max(0.002, rad - lane))
    o = kit.extrude_polygon(outer, F, top, M("跑道"), "F1B_软垫跑道", holes=[inner])
    kit.bevel(o, 0.012, 2)
    tg(o, R, "软垫跑道", collide=True, clickable=True, x_bounce=True)
    mid_o = rrect(cx, cy, w - lane + 0.025, d - lane + 0.025, max(0.02, rad - lane / 2 + 0.0125))
    mid_i = rrect(cx, cy, w - lane - 0.025, d - lane - 0.025, max(0.01, rad - lane / 2 - 0.0125))
    tg(kit.extrude_polygon(mid_o, top, top + 0.002, M("线白"), "F1B_跑道分道线", holes=[mid_i]), R, float_ok=True)


def net_gym(R, xr, yr):
    x0, x1 = xr
    y0, y1 = yr
    H = 2.6
    zn = F + 1.25
    posts = []
    for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        p = kit.box((0.18, 0.18, H), (x, y, F), 0, M("垫_奶油"), "F1B_绳网架立柱", anchor="bottom")
        kit.bevel(p, 0.03, 3)
        tg(p, R, "绳网攀爬架", collide=True)
    beams = []
    for (a, b) in (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))):
        for z in (F + H - 0.08, zn):
            beams.append(((a[0], a[1], z), (b[0], b[1], z)))
    tg(rods("F1B_绳网架横梁", beams, 0.06, "垫_芥末黄", sides=10), R, float_ok=True)
    # 第三版：走网、护网绳中距 0.10（绳径 0.022，净距 0.078 ≤ 0.09），横竖都一样
    SP = 0.10
    ropes = []
    x = x0 + SP
    while x < x1 - 0.05:
        ropes.append(((x, y0, zn), (x, y1, zn)))
        x += SP
    y = y0 + SP
    while y < y1 - 0.05:
        ropes.append(((x0, y, zn), (x1, y, zn)))
        y += SP
    # 斜坡网（南侧上网）
    ys, zs = y0 - 1.3, F + 0.05
    for k in range(8):                                     # 竖绳 8 根：中距 0.271，净缝 0.249，防卡头
        xx = x0 + 0.3 + 1.9 * k / 7
        ropes.append(((xx, ys, zs), (xx, y0, zn)))
    for k in range(8):                                     # 横绳 8 根：净缝 0.23，踩得上（每级升 0.17）
        t = k / 7
        yy, zz = ys + (y0 - ys) * t, zs + (zn - zs) * t
        ropes.append(((x0 + 0.3, yy, zz), (x0 + 2.2, yy, zz)))
    # 侧面安全网（四周立面，第三版南面也围上，只留斜坡网上来的口 x0+0.3~x0+2.2）
    ztop = F + H - 0.08
    sides = [((x0, y1), (x1, y1)), ((x1, y0), (x1, y1)), ((x0, y0), (x0, y1)),
             ((x0 + 2.2, y0), (x1, y0)), ((x0, y0), (x0 + 0.3, y0))]
    for (a, b) in sides:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / SP)))
        for k in range(1, n):
            t = k / n
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            ropes.append(((p[0], p[1], zn), (p[0], p[1], ztop)))
        z = zn + SP
        while z < ztop - 0.03:
            ropes.append(((a[0], a[1], z), (b[0], b[1], z)))
            z += SP
    o = rods("F1B_绳网", ropes, 0.011, "绳", sides=5)
    lowpoly(o.data.name, rods("F1B_绳网_低", ropes, 0.011, "绳", sides=3))
    tg(o, R, "绳网（绳中距 0.10，净距 0.078）", float_ok=True, x_nodec=True)
    W_, D_ = x1 - x0 + 0.6, y1 - y0 + 1.6
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - 0.5
    for k, (dx, dy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        bbox_soft((W_ / 2 - 0.02, D_ / 2 - 0.02, 0.14), (mx + dx * W_ / 4, my + dy * D_ / 4, F), 0,
                  ("垫_珊瑚", "垫_芥末黄", "垫_雾蓝", "垫_鼠尾草绿")[k], "F1B_绳网下彩色保护垫", R, "彩色保护垫", w=0.03)


def glass_safety():
    """玻璃隔墙 WF1_134（y=12，玻璃 0.024 厚）两侧：防撞贴（两道磨砂带 + 圆点）和 0.9 m 横档。"""
    door = [o for o in wall_ops("WF1_134")]
    gaps = [(o["center"][0] - o["width"] / 2 - 0.08, o["center"][0] + o["width"] / 2 + 0.08) for o in door]
    spans = []
    cur = -23.85
    for a, b in sorted(gaps):
        spans.append((cur, a))
        cur = b
    spans.append((cur, -13.15))
    for side, room in ((-1, "F1_PLAY"), (1, "F1_PETS")):
        yg = 12.0 + side * 0.0135
        bands, dots, bar, brk = [], [], [], []
        for a, b in spans:
            for zc in (F + 0.95, F + 1.5):
                bands.append(((a + b) / 2, yg, zc, b - a, 0.001, 0.06, 0))
            x = a + 0.15
            while x < b - 0.1:
                dots.append((x, yg, F + 1.25, 0.07, 0.001, 0.07, 45))
                x += 0.3
            bar.append(((a + 0.05, 12.0 + side * 0.07, F + 0.9), (b - 0.05, 12.0 + side * 0.07, F + 0.9)))
            x = a + 0.15
            while x < b:
                brk.append(((x, 12.0 + side * 0.0125, F + 0.9), (x, 12.0 + side * 0.07, F + 0.9)))
                x += 1.1
            brk.append(((b - 0.15, 12.0 + side * 0.0125, F + 0.9), (b - 0.15, 12.0 + side * 0.07, F + 0.9)))
        tg(cuboids("F1B_玻璃防撞贴_" + room, bands + dots, "玻璃_磨砂"), room, "玻璃防撞贴", role="wall_mounted")
        tg(rods("F1B_玻璃横档_" + room, bar, 0.02, "漆金属_白", sides=12), room, "玻璃墙防撞横档（0.9 m）",
           role="wall_mounted")
        tg(rods("F1B_横档托架_" + room, brk, 0.012, "漆金属_白", sides=8), room, role="wall_mounted")


def linen_shade_mat():
    """亚麻灯罩：看得见的粗布纹（横竖纱、粗节），里面透一点暖光。"""
    m = bpy.data.materials.get("F1B_亚麻灯罩_透光")
    if m is not None:
        return m
    import numpy as np
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    n = 40
    u, v = xx / S * n, yy / S * n
    weave = np.where((np.floor(u) + np.floor(v)) % 2 > 0, np.sin(np.pi * (u % 1.0)), np.sin(np.pi * (v % 1.0)))
    su = K.vnoise(S, 2, S / n, 11)[:, :1] * np.ones((1, S), np.float32)
    sv = K.vnoise(2, S, S / n, 12)[:1, :] * np.ones((S, 1), np.float32)
    a = 0.72 + 0.22 * weave + 0.34 * (su - 0.5) + 0.2 * (sv - 0.5) + 0.12 * (K.fbm(S, S, 90, 13) - 0.5)
    col = np.clip(K.hx("#E9D6B0")[None, None, :] * a[..., None], 0, 1)
    m = K.img_mat("F1B_亚麻灯罩_透光", K.save_img("亚麻灯罩", col, "JPEG", 90), size_m=(0.42, 0.42), rough=0.95,
                  emit=0.28, spec=0.1)
    return m


def drum_pendant(R, x, y, zc, dia, z_shade):
    sh = kit.cylinder(dia / 2, 0.32, (x, y, z_shade), 0, linen_shade_mat(), "F1B_鼓形吊灯罩", segments=32, cap=False)
    kit.uv_world_box(sh, mode="auto")
    tg(sh, R, "亚麻鼓形吊灯", role="hanging")
    trim = []
    for zz in (z_shade + 0.008, z_shade + 0.312):
        pts = [(x + (dia / 2 + 0.004) * math.cos(2 * math.pi * i / 24), y + (dia / 2 + 0.004) * math.sin(2 * math.pi * i / 24), zz)
               for i in range(25)]
        trim += list(zip(pts[:-1], pts[1:]))
    tg(rods("F1B_吊灯包边", trim, 0.011, "胡桃", sides=4), R, role="hanging")
    dif = kit.cylinder(dia / 2 - 0.01, 0.005, (x, y, z_shade + 0.02), 0,
                       K.flat_mat("F1B_吊灯散光面", "#FFE6C2", 0.6, emit=1.6), "F1B_吊灯散光板", segments=24)
    tg(dif, R, role="hanging")
    cord = kit.cylinder(0.006, zc - z_shade - 0.32, (x, y, z_shade + 0.32), 0, M("黑框"), "F1B_吊灯线", segments=6)
    tg(cord, R, role="hanging")
    kit.light("point", (x, y, z_shade + 0.12), 110, 2700, size=0.15, name="F1B_吊灯光", room=R)


# ------------------------------------------------------------------ 滑梯塔
def slide_tower():
    R = "F1_TSW"
    wall_padding(R)
    corner_guards(R)
    cx, cy, Rh = -23.5, -0.2, 1.1
    z_top, z_exit = 4.95 - 0.28, 1.25     # 管口上沿齐二层完成面 4.95；螺旋在 1.25 收尾接直段
    turns = 1.25
    n = 100
    samples = []
    th0 = -turns * 2 * math.pi
    for i in range(n + 1):
        t = i / n
        th = th0 * (1 - t)
        z = z_top + (z_exit - z_top) * t
        samples.append(((cx + Rh * math.cos(th), cy + Rh * math.sin(th), z), (math.cos(th), math.sin(th))))
    # 第二遍：直段穿拱门滑进打闹区（y 到 3.35），前 2.8 m 从 1.25 缓降到 0.47，最后一段近平
    Ls = 3.35 - cy
    for k in range(1, 19):
        d = Ls * k / 18
        t = min(1.0, d / 2.8)
        z = z_exit + (0.47 - z_exit) * (3 * t * t - 2 * t * t * t) - 0.02 * max(0.0, d - 2.8) / (Ls - 2.8)
        samples.append(((cx + Rh, cy + d, z), (1.0, 0.0)))
    prof = [(-0.53, 0.28), (-0.53, 0.05), (-0.48, 0.0), (0.28, 0.0), (0.33, 0.05), (0.33, 0.28), (0.35, 0.28),
            (0.35, 0.03), (0.30, -0.02), (-0.50, -0.02), (-0.55, 0.03), (-0.55, 0.28)]
    vs, fs = [], []
    m = len(prof)
    for (c, lat) in samples:
        for (u, h) in prof:
            vs.append((c[0] + lat[0] * u, c[1] + lat[1] * u, c[2] + h))
    for i in range(len(samples) - 1):
        for k in range(m):
            k2 = (k + 1) % m
            a, b = i * m + k, i * m + k2
            fs.append((a, a + m, b + m, b))
    fs.append(tuple(range(m - 1, -1, -1)))
    last = (len(samples) - 1) * m
    fs.append(tuple(last + k for k in range(m)))
    sl = mk_mesh("F1B_螺旋滑梯", vs, fs, "不锈钢", smooth=True)
    low_s = samples[:-1:3] + [samples[-1]]
    lvs, lfs = [], []
    for (c, lat) in low_s:
        for (u, h) in prof:
            lvs.append((c[0] + lat[0] * u, c[1] + lat[1] * u, c[2] + h))
    for i in range(len(low_s) - 1):
        for k in range(m):
            k2 = (k + 1) % m
            a, b = i * m + k, i * m + k2
            lfs.append((a, a + m, b + m, b))
    lfs.append(tuple(range(m - 1, -1, -1)))
    lfs.append(tuple((len(low_s) - 1) * m + k for k in range(m)))
    lowpoly(sl.data.name, mk_mesh("F1B_螺旋滑梯_低", lvs, lfs, "不锈钢", smooth=True))
    tg(sl, R, "螺旋滑梯（从二楼滑下）", clickable=True, collide=True, float_ok=True, x_nodec=True,
       x_note="管口在二层完成面 4.95 和 F2L 出发台对接；整根一体，内壁光滑无接缝")
    # 穿二层楼板段（z 4.62~4.92）的包络圆：SHELL_A 开洞半径 = 外半径 + 0.05
    pts = [(v[0], v[1]) for v in vs if 4.62 <= v[2] <= 4.92]
    if pts:
        x0_, x1_ = min(p[0] for p in pts), max(p[0] for p in pts)
        y0_, y1_ = min(p[1] for p in pts), max(p[1] for p in pts)
        hc = ((x0_ + x1_) / 2, (y0_ + y1_) / 2)
        hr = max(math.hypot(p[0] - hc[0], p[1] - hc[1]) for p in pts)
        SLIDE_HOLE.update(center=[round(hc[0], 3), round(hc[1], 3)], r_outer=round(hr, 3),
                          hole_r=round(hr + 0.05, 3), z=[4.62, 4.92])
        kit.log("滑梯穿板段包络：圆心 (%.3f, %.3f) 外半径 %.3f" % (hc[0], hc[1], hr))
    pole = kit.cylinder(0.09, C - F - 0.005, (cx, cy, F), 0, M("不锈钢"), "F1B_滑梯中柱", segments=20)
    tg(pole, R, collide=True)
    arms = []
    for (c, lat) in samples[:n + 1:8]:
        arms.append(((cx, cy, c[2] - 0.03), (c[0] + lat[0] * 0.2, c[1] + lat[1] * 0.2, c[2] - 0.03)))
    ex = samples[-1][0]
    legs = []
    for (c, lat) in samples[n + 4::4]:
        for sx in (-0.45, 0.25):
            legs.append(((c[0] + sx, c[1], F), (c[0] + sx, c[1], c[2] - 0.03)))
    tg(rods("F1B_滑梯支撑", arms + legs, 0.025, "不锈钢", sides=10), R, float_ok=True)
    # 出口前 2 m 缓冲垫在打闹区（play_room 里建），塔里直段下铺软垫
    bbox_soft((1.2, 3.0, 0.08), (ex[0], 1.75, F), 0, "垫_灰蓝", "F1B_滑梯直段下软垫", R, None, w=0.02)
    # 攀爬网（塔西半圈，离墙 0.25）
    tc = plan.tower("T_SW")["center"]
    rn = 2.95
    a0, a1 = math.radians(128), math.radians(242)
    nv = int((a1 - a0) * rn / 0.25)
    ropes, frame = [], []
    # 第三版（检查 P1-2）：改成低位横向攀爬网。落区软垫顶 F+0.30；落脚绳 F+0.55、F+0.75，扶手 F+0.90
    # → 最高落脚离垫面 0.45，扶手离垫面 0.60，每段摔落 ≤ 0.6
    MAT_T = 0.30
    zb, zt = F + MAT_T + 0.02, F + 0.90
    nr = int(math.ceil((a1 - a0) * rn / 0.10))             # 竖绳中距 ≤0.10：净缝 ≤0.08，卡不住头
    for k in range(nr + 1):
        a = a0 + (a1 - a0) * k / nr
        p = (tc[0] + rn * math.cos(a), tc[1] + rn * math.sin(a))
        ropes.append(((p[0], p[1], zb), (p[0], p[1], zt)))
    for z in (F + 0.55, F + 0.75):
        for k in range(nv):
            aa, ab = a0 + (a1 - a0) * k / nv, a0 + (a1 - a0) * (k + 1) / nv
            ropes.append(((tc[0] + rn * math.cos(aa), tc[1] + rn * math.sin(aa), z),
                          (tc[0] + rn * math.cos(ab), tc[1] + rn * math.sin(ab), z)))
    CLIMB_INFO.update(foot_top=round(0.75, 2), rail=round(0.90, 2), mat_top=MAT_T, mat_t=MAT_T,
                      fall_foot=round(0.75 - MAT_T, 2), fall_rail=round(0.90 - MAT_T, 2))
    for zz in (zb, zt):
        for k in range(nv):
            aa, ab = a0 + (a1 - a0) * k / nv, a0 + (a1 - a0) * (k + 1) / nv
            frame.append(((tc[0] + rn * math.cos(aa), tc[1] + rn * math.sin(aa), zz),
                          (tc[0] + rn * math.cos(ab), tc[1] + rn * math.sin(ab), zz)))
    for a in (a0, (a0 + a1) / 2, a1):
        p = (tc[0] + rn * math.cos(a), tc[1] + rn * math.sin(a))
        q = (tc[0] + 3.18 * math.cos(a), tc[1] + 3.18 * math.sin(a))
        frame.append(((p[0], p[1], zt), (q[0], q[1], zt)))
        frame.append(((p[0], p[1], F), (p[0], p[1], zb)))
    ni_ = rods("F1B_塔内攀爬网", ropes, 0.012, "绳", sides=5)
    tg(ni_, R, "低位横向攀爬网（扶手 0.90）", float_ok=True, x_nodec=True)
    lowpoly(ni_.data.name, rods("F1B_塔内攀爬网_低", ropes, 0.012, "绳", sides=3))
    fr_ = rods("F1B_攀爬网框", frame, 0.03, "橡木", sides=8)
    tg(fr_, R, float_ok=True, x_nodec=True)
    lowpoly(fr_.data.name, rods("F1B_攀爬网框_低", frame, 0.03, "橡木", sides=4))
    # 落区软垫：厚 0.30，从网往里铺到 r 1.45（网前 1.5 m），两头沿弧各多铺 1.5 m（约 29°）
    ext = math.degrees(1.5 / rn)
    b0, b1 = math.radians(128 - ext), math.radians(242 + ext)
    n = 40
    outer = [(tc[0] + 3.12 * math.cos(b0 + (b1 - b0) * k / n), tc[1] + 3.12 * math.sin(b0 + (b1 - b0) * k / n))
             for k in range(n + 1)]
    inner = [(tc[0] + 1.45 * math.cos(b1 - (b1 - b0) * k / n), tc[1] + 1.45 * math.sin(b1 - (b1 - b0) * k / n))
             for k in range(n + 1)]
    mt = kit.extrude_polygon(outer + inner, F, F + MAT_T, M("垫_鼠尾草绿"), "F1B_攀爬网落区软垫")
    kit.bevel(mt, 0.03, 2)
    tg(mt, R, "攀爬网落区软垫（厚 0.30，网前铺满 1.5 m）", collide=True)
    CLIMB_INFO.update(mat_r=[1.45, 3.12], mat_deg=[round(128 - ext, 1), round(242 + ext, 1)])
    drum_pendant(R, -24.2, 0.8, C, 0.6, 3.75)


# ------------------------------------------------------------------ 宠物角
def downlight(R, x, y, zc, w=60):
    d = kit.cylinder(0.08, 0.004, (x, y, zc - 0.004), 0, M("灯面"), "F1B_筒灯", segments=20)
    tg(d, R, role="light")
    kit.light("spot", (x, y, zc - 0.02), w, 3000, size=0.05, name="F1B_筒灯光", room=R, target=(x, y, 0), spot_deg=70)


def boardwalk(R, path, w, name="F1B_木栈道"):
    """木栈道：沿折线铺横板（宽 0.13、缝 0.02、厚 0.035），下面两根龙骨；板顶 F+0.08。"""
    planks, beams = [], []
    for (a, b) in zip(path[:-1], path[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        yaw = math.degrees(math.atan2(uy, ux))
        n = int(L / 0.15)
        for k in range(n + 1):
            s = min(L, k * 0.15 + 0.075)
            planks.append((a[0] + ux * s, a[1] + uy * s, F + 0.0625, 0.13, w, 0.035, yaw))
        for off in (-w * 0.32, w * 0.32):
            beams.append(((a[0] + b[0]) / 2 - uy * off, (a[1] + b[1]) / 2 + ux * off, F + 0.0225, L, 0.08, 0.045, yaw))
    o = cuboids(name, planks, "木栈道")
    kit.bevel(o, 0.004, 1)
    tg(o, R, "木栈道", collide=True)
    tg(cuboids(name + "_龙骨", beams, "胡桃"), R)


def cat_tree(R, x, y):
    """第二遍：树屋样子的猫爬架——粗树干带树根、木平台、红顶小树屋、小梯子，顶上常春藤当树冠。"""
    # v3b：树干截到 1.95（屋脊高），上面不留能踩的东西
    tr = kit.cylinder(0.16, 1.95, (x, y, F), 0, M("树干2"), "F1B_树屋树干", segments=20, r_top=0.12)
    tg(tr, R, "树屋猫爬架", clickable=True, collide=True)
    tg(kit.cylinder(0.175, 0.8, (x, y, F), 0, M("剑麻"), "F1B_剑麻抓柱", segments=20), R)
    roots = []
    for a in (20, 110, 200, 290):
        ar = math.radians(a)
        roots.append(((x + 0.12 * math.cos(ar), y + 0.12 * math.sin(ar), F + 0.35),
                      (x + 0.5 * math.cos(ar), y + 0.5 * math.sin(ar), F + 0.02)))
    tg(rods("F1B_树屋树根", roots, 0.06, "树干2", sides=8), R)
    br = []
    # v3b：2.35、2.75 两层猫平台删掉（东墙是苔藓墙、南面是玻璃隔墙，挂不出离站面 ≥1.0 m 的墙上跳台）
    for k, (a, z, r) in enumerate(((20, 0.7, 0.24), (250, 0.4, 0.22))):
        px, py = x + 0.45 * math.cos(math.radians(a)), y + 0.45 * math.sin(math.radians(a))
        p = kit.cylinder(r, 0.05, (px, py, F + z), 0, M("橡木"), "F1B_树屋平台_%d" % k, segments=20)
        kit.bevel(p, 0.012, 2)
        tg(p, R, float_ok=True)
        tg(kit.cylinder(r - 0.02, 0.04, (px, py, F + z + 0.05), 0, M("猫垫"), "F1B_树屋平台垫_%d" % k, segments=20), R,
           float_ok=True)
        br.append(((x, y, F + z - 0.3), (px, py, F + z)))
    tg(rods("F1B_树屋树枝", br, 0.045, "树干2", sides=8), R, float_ok=True)
    # 小树屋（第三版：梯子能上的大平台从 1.55 降到 1.15，≤1.2）
    ZD = 1.15
    hx, hy = x + 0.5 * math.cos(math.radians(130)), y + 0.5 * math.sin(math.radians(130))
    dk = kit.cylinder(0.42, 0.05, (hx, hy, F + ZD), 0, M("橡木"), "F1B_树屋大平台", segments=24)
    tg(dk, R, "树屋平台（离地 1.15）", float_ok=True)
    br2 = [((x, y, F + ZD - 0.35), (hx, hy, F + ZD))]
    tg(rods("F1B_树屋撑", br2, 0.05, "树干2", sides=8), R, float_ok=True)
    hs = kit.box((0.5, 0.45, 0.4), (hx, hy, F + ZD + 0.05), 15, M("橡木"), "F1B_树屋小屋", anchor="bottom")
    kit.bevel(hs, 0.01, 2)
    tg(hs, R, "树屋", float_ok=True)
    c, s = math.cos(math.radians(15)), math.sin(math.radians(15))
    vs = []
    for (dx, dy, dz) in ((-0.3, -0.27, 0), (0.3, -0.27, 0), (0, -0.27, 0.28), (-0.3, 0.27, 0), (0.3, 0.27, 0), (0, 0.27, 0.28)):
        vs.append((hx + dx * c - dy * s, hy + dx * s + dy * c, F + ZD + 0.45 + dz))
    roof = mk_mesh("F1B_树屋屋顶", vs, [(0, 1, 2), (3, 5, 4), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)], "屋顶")
    tg(roof, R, float_ok=True)
    door = kit.cylinder(0.11, 0.01, (hx, hy - 0.226, F + ZD + 0.2), (90, 0, 15), M("黑框"), "F1B_树屋圆门",
                        segments=16)
    tg(door, R, float_ok=True)
    # 小梯子（地面到 1.55 平台）
    lx, ly = hx - 0.3, hy - 0.45
    lad = [((lx, ly, F), (lx, ly + 0.25, F + ZD + 0.05)), ((lx + 0.3, ly, F), (lx + 0.3, ly + 0.25, F + ZD + 0.05))]
    for k in range(1, 5):
        t = k / 5
        lad.append(((lx, ly + 0.25 * t, F + (ZD + 0.05) * t), (lx + 0.3, ly + 0.25 * t, F + (ZD + 0.05) * t)))
    tg(rods("F1B_树屋梯子", lad, 0.018, "橡木", sides=6), R, float_ok=True)
    # v3b：大平台护栏——沿 r 0.40 一圈竖杆（中距 0.10，杆径 0.024，净距 0.076），栏顶离平台面 0.72，只留梯子口
    zt = F + ZD + 0.05
    rr = 0.40
    # 梯子中线 x = hx-0.15，从护栏圈南边穿进来：口开在梯子穿圈处 ±28°（口宽约 0.39，梯宽 0.30）
    la = math.degrees(math.atan2(-math.sqrt(rr * rr - 0.15 * 0.15), (lx + 0.15) - hx)) % 360
    gap0, gap1 = la - 28, la + 28
    n = int(2 * math.pi * rr / 0.10)
    posts, rail = [], []
    angs = []
    for k in range(n):
        a = 360.0 * k / n
        d = (a - gap0) % 360
        if d <= (gap1 - gap0):
            continue
        angs.append(a)
        px, py = hx + rr * math.cos(math.radians(a)), hy + rr * math.sin(math.radians(a))
        posts.append(((px, py, zt), (px, py, zt + 0.72)))
    for a0_, a1_ in zip(angs[:-1], angs[1:]):
        if a1_ - a0_ > 360.0 / n + 1e-6:
            continue
        for zz in (zt + 0.72, zt + 0.02):
            rail.append(((hx + rr * math.cos(math.radians(a0_)), hy + rr * math.sin(math.radians(a0_)), zz),
                         (hx + rr * math.cos(math.radians(a1_)), hy + rr * math.sin(math.radians(a1_)), zz)))
    tg(rods("F1B_树屋护栏竖杆", posts, 0.012, "橡木", sides=6), R, "树屋平台护栏（栏顶离平台 0.72，净距 0.076）",
       float_ok=True, x_nodec=True)
    rl_ = rods("F1B_树屋护栏扶手", rail, 0.02, "橡木", sides=8)
    tg(rl_, R, float_ok=True, x_nodec=True)
    lowpoly(rl_.data.name, rods("F1B_树屋护栏扶手_低", rail, 0.02, "橡木", sides=4))
    TREEHOUSE.update(deck_top=round(zt, 3), deck_above_floor=round(zt - F, 3), rail_top_above_deck=0.72,
                     post_spacing=round(2 * math.pi * rr / n, 3), post_clear=round(2 * math.pi * rr / n - 0.024, 3),
                     gap_deg=[round(gap0 % 360, 1), round(gap1 % 360, 1)], roof_slope_deg=round(math.degrees(math.atan2(0.28, 0.3)), 1),
                     roof_eave=round(F + ZD + 0.45, 3), roof_ridge=round(F + ZD + 0.73, 3), trunk_top=round(F + 1.95, 3),
                     cat_shelves_above_deck="删除（原 2.35、2.75）")
    # 猫坐在大平台上（护栏里）
    c1 = place("cat_grey", (hx + 0.2, hy + 0.2, zt), 30, 1.0, R, "灰猫", anim="animal", x_species="cat")
    if c1 is not None:
        kit.tag(c1, float_ok=True)


# ------------------------------------------------------------------ 玩具收纳间
def toys_room():
    R = "F1_TOYS"
    xw = -13.0 + 0.1 + FT
    y0, y1 = 12.1 + 0.05, 15.9 - 0.05
    D, H = 0.42, 2.4
    cols, rows = 6, 5
    cw = (y1 - y0) / cols
    rh = H / rows
    bx = [(xw + D / 2, (y0 + y1) / 2, F + 0.01, D, y1 - y0, 0.02, 0),
          (xw + D / 2, (y0 + y1) / 2, F + H, D, y1 - y0, 0.03, 0),
          (xw + 0.01, (y0 + y1) / 2, F + H / 2, 0.02, y1 - y0, H, 0)]
    for i in range(cols + 1):
        bx.append((xw + D / 2, y0 + i * cw, F + H / 2, D, 0.025, H, 0))
    for j in range(1, rows):
        bx.append((xw + D / 2, (y0 + y1) / 2, F + j * rh, D, y1 - y0, 0.025, 0))
    tg(cuboids("F1B_整墙玩具柜", bx, "柜白"), R, "整墙带标签的玩具柜", clickable=True, collide=True)
    bins, labels, icons = {i: [] for i in range(5)}, [], {i: [] for i in range(4)}
    for i in range(cols):
        for j in range(3):
            yc = y0 + (i + 0.5) * cw
            zc = F + j * rh + 0.02
            bins[(i + j) % 5].append((xw + D / 2 + 0.03, yc, zc + (rh - 0.08) / 2, D - 0.06, cw - 0.06, rh - 0.08, 0))
            labels.append((xw + D + 0.002, yc, zc + rh * 0.62, 0.004, 0.14, 0.07, 0))
            icons[(i * 3 + j) % 4].append((xw + D + 0.0045, yc - 0.035, zc + rh * 0.62, 0.002, 0.035, 0.035, 0))
    for k, b in bins.items():
        o = cuboids("F1B_收纳筐_%d" % k, b, "收纳%d" % k)
        kit.bevel(o, 0.012, 2)
        tg(o, R, "玩具收纳筐")
    tg(cuboids("F1B_收纳标签", labels, "标签"), R, "收纳标签", role="wall_mounted")
    for k, b in icons.items():
        tg(cuboids("F1B_标签图标_%d" % k, b, "球%d" % k), R, role="wall_mounted")
    # 上两层摆玩偶
    ups = ["plush_teddy_brown", "plush_unicorn", "plush_elephant", "books_encyclopedia", "plush_teddy_brown",
           "plush_unicorn", "toy_football", "plush_elephant", "books_encyclopedia", "plush_unicorn", "plush_teddy_brown",
           "plush_elephant"]
    k = 0
    for j in (3, 4):
        for i in range(cols):
            aid = ups[k % len(ups)]
            k += 1
            place(aid, (xw + D / 2, y0 + (i + 0.5) * cw, F + j * rh + 0.013), 90 if aid == "books_encyclopedia" else -90,
                  0.9 if aid != "toy_football" else 0.6, R)
    # 北墙矮柜（门两边）
    for (a, b) in ((-12.88, -10.6), (-9.4, -7.12)):
        o = kit.box((b - a, 0.4, 0.6), ((a + b) / 2, 15.9 - FT - 0.2, F), 0, M("柜白"), "F1B_矮柜", anchor="bottom")
        kit.bevel(o, 0.008, 2)
        tg(o, R, "矮玩具柜")
        tg(kit.box((b - a - 0.04, 0.38, 0.06), ((a + b) / 2, 15.9 - FT - 0.2, F + 0.6), 0, M("垫_芥末黄"), "F1B_矮柜坐垫",
                   anchor="bottom"), R)
    # 游戏桌和小凳
    tb = kit.cylinder(0.5, 0.035, (-9.4, 13.9, F + 0.5), 0, M("橡木"), "F1B_游戏桌面", segments=40)
    kit.bevel(tb, 0.008, 2)
    tg(tb, R, "儿童游戏桌", float_ok=True)
    tg(rods("F1B_游戏桌腿", [((-9.4 + 0.3 * math.cos(a), 13.9 + 0.3 * math.sin(a), F),
                               (-9.4 + 0.3 * math.cos(a), 13.9 + 0.3 * math.sin(a), F + 0.5))
                              for a in (0.8, 2.37, 3.94, 5.5)], 0.025, "柜白", sides=10), R)
    for k, a in enumerate((0.3, 1.9, 3.5, 5.0)):
        s = kit.cylinder(0.16, 0.3, (-9.4 + 0.78 * math.cos(a), 13.9 + 0.78 * math.sin(a), F), 0,
                         M(("垫_雾蓝", "垫_珊瑚", "垫_鼠尾草绿", "垫_芥末黄")[k]), "F1B_小圆凳", segments=24)
        kit.bevel(s, 0.03, 2)
        tg(s, R, "小圆凳")
    rug = kit.cylinder(1.35, 0.008, (-9.4, 13.9, F), 0, M("地毯圆"), "F1B_圆地毯", segments=48)
    tg(rug, R, "圆地毯")
    place("rocking_horse", (-11.4, 14.9, F), 0, 0.9, R, "摇摇木马")
    place("plush_teddy_brown", (-9.4, 13.9, F + 0.535), 30, 0.8, R)
    drum_pendant(R, -10.0, 14.0, C, 0.6, 3.6)


# ------------------------------------------------------------------ 儿童卫生间
def wc_room():
    R = "F1_WC3"
    yb = 18.9 - FT
    # 薄荷色墙砖墙裙 1.2 m（北墙、东墙）
    tile = [((-10.0, yb - 0.004, F + 0.6, 5.8, 0.008, 1.2, 0)), (-7.1 - FT - 0.004, 17.5, F + 0.6, 0.008, 2.8, 1.2, 0)]
    tg(cuboids("F1B_墙砖", tile, "薄荷砖"), R, role="wall_mounted")
    # 矮洗手台（台面 0.55，两个盆）
    x0, x1 = -12.7, -10.5
    v = kit.box((x1 - x0, 0.5, 0.48), ((x0 + x1) / 2, yb - 0.25, F + 0.04), 0, M("橡木"), "F1B_矮洗手台柜",
                anchor="bottom")
    kit.bevel(v, 0.01, 2)
    tg(v, R, "儿童矮洗手台", clickable=True, float_ok=True)
    tg(kit.box((x1 - x0, 0.48, 0.04), ((x0 + x1) / 2, yb - 0.25, F), 0, M("黑框"), "F1B_洗手台踢脚", anchor="bottom"), R)
    tg(kit.box((x1 - x0 + 0.02, 0.52, 0.03), ((x0 + x1) / 2, yb - 0.26, F + 0.52), 0, M("台面_石材白"), "F1B_洗手台面",
               anchor="bottom"), R)
    for xb in (x0 + 0.55, x1 - 0.55):
        b = kit.lathe([(0, 0), (0.17, 0), (0.2, 0.1), (0.21, 0.12), (0.19, 0.12), (0.16, 0.02), (0, 0.02)], 32,
                      (xb, yb - 0.25, F + 0.55), 0, M("陶瓷"), "F1B_台上盆")
        tg(b, R, "洗手盆")
        tp = rods("F1B_水龙头", [((xb, yb - 0.06, F + 0.55), (xb, yb - 0.06, F + 0.78)),
                                  ((xb, yb - 0.06, F + 0.78), (xb, yb - 0.17, F + 0.76))], 0.014, "不锈钢", sides=10)
        tg(tp, R, float_ok=True)
        st = kit.box((0.4, 0.3, 0.2), (xb, yb - 0.75, F), 0, M("垫_珊瑚"), "F1B_踏步凳", anchor="bottom")
        kit.bevel(st, 0.02, 2)
        tg(st, R, "踏步凳")
    mr = kit.box((x1 - x0 - 0.2, 0.01, 0.7), ((x0 + x1) / 2, yb - 0.006, F + 0.85), 0, M("镜面"), "F1B_镜子",
                 anchor="bottom")
    tg(mr, R, "镜子", role="wall_mounted")
    # 小马桶 + 隔板
    place("toilet_modern", (-7.6, 17.6, F), 90, 0.82, R, "儿童小马桶")
    pt_ = kit.box((1.2, 0.04, 1.5), (-7.72, 16.85, F + 0.15), 0, M("垫_雾蓝"), "F1B_马桶隔板", anchor="bottom")
    kit.bevel(pt_, 0.01, 2)
    tg(pt_, R, "隔板")
    tg(rods("F1B_隔板脚", [((-8.2, 16.85, F), (-8.2, 16.85, F + 0.15)), ((-7.25, 16.85, F), (-7.25, 16.85, F + 0.15))],
            0.02, "不锈钢", sides=8), R)
    st = kit.box((0.4, 0.3, 0.18), (-8.0, 17.6, F), 0, M("垫_鼠尾草绿"), "F1B_马桶踏步凳", anchor="bottom")
    kit.bevel(st, 0.02, 2)
    tg(st, R, "踏步凳")
    # 挂钩毛巾
    for k, x in enumerate((-9.8, -9.4, -9.0, -8.6)):
        tg(kit.cylinder(0.035, 0.03, (x, yb - 0.03, F + 1.1), (90, 0, 0), M(("球0", "球1", "球2", "球3")[k]),
                        "F1B_圆挂钩", segments=16), R, role="wall_mounted")
        tw = kit.box((0.26, 0.03, 0.45), (x, yb - 0.05, F + 0.62), 0, M(("垫_雾蓝", "垫_珊瑚", "垫_鼠尾草绿", "垫_芥末黄")[k]),
                     "F1B_毛巾", anchor="bottom")
        kit.bevel(tw, 0.01, 2)
        tg(tw, R, role="wall_mounted")
    place("toy_rubber_duck", (-11.6, yb - 0.28, F + 0.55), 200, 0.6, R)
    downlight(R, -11.6, 17.6, C, 80)
    downlight(R, -8.6, 17.6, C, 60)


# ------------------------------------------------------------------ 影音室
def media_room():
    R = "F1_MEDIA"
    ys = 19.0 + 0.1 + FT
    xc = -17.65
    # 幕布 + 黑框
    tg(kit.box((3.12, 0.05, 1.82), (xc, ys + 0.025, F + 0.69), 0, M("黑框"), "F1B_幕布框", anchor="bottom"), R,
       role="wall_mounted")
    tg(kit.box((3.0, 0.01, 1.69), (xc, ys + 0.055, F + 0.755), 0, M("屏幕"), "F1B_幕布", anchor="bottom"), R, "影音幕布",
       role="wall_mounted", clickable=True)
    con = kit.box((2.6, 0.45, 0.48), (xc, ys + 0.25, F), 0, M("胡桃"), "F1B_影音柜", anchor="bottom")
    kit.bevel(con, 0.01, 2)
    tg(con, R, "影音柜")
    for x in (xc - 2.0, xc + 2.0):
        sp = kit.box((0.28, 0.32, 1.15), (x, ys + 0.3, F), 0, M("胡桃"), "F1B_落地音箱", anchor="bottom")
        kit.bevel(sp, 0.01, 2)
        tg(sp, R, "落地音箱")
        tg(kit.box((0.24, 0.01, 1.0), (x, ys + 0.465, F + 0.1), 0, M("黑框"), "F1B_音箱网罩", anchor="bottom"), R, float_ok=True)
    # 阶梯：后排台 0.45
    plat = kit.box((7.6, 2.1, 0.45), (-16.45, 24.68 - 1.05, F), 0, M("影音地毯"), "F1B_阶梯台", anchor="bottom")
    tg(plat, R, "阶梯座台", collide=True)
    stp = kit.box((7.6, 0.3, 0.22), (-16.45, 24.68 - 2.1 - 0.15, F), 0, M("影音地毯"), "F1B_阶梯踏步", anchor="bottom")
    tg(stp, R, collide=True)
    tg(kit.box((7.6, 0.02, 0.012), (-16.45, 24.68 - 2.1 - 0.29, F + 0.2), 0, M("灯带"), "F1B_踏步灯带", anchor="bottom"),
       R, role="light")
    tg(kit.box((7.6, 0.02, 0.012), (-16.45, 24.68 - 2.11, F + 0.43), 0, M("灯带"), "F1B_台口灯带", anchor="bottom"), R,
       role="light")
    sofa_row(R, xc + 0.2, 21.75, F, 4.4, "前排阶梯沙发")
    sofa_row(R, -16.6, 24.05, F + 0.45, 5.0, "后排阶梯沙发")
    for x in (xc + 0.2 - 2.5, xc + 0.2 + 2.5):
        st = kit.cylinder(0.22, 0.5, (x, 21.75, F), 0, M("胡桃"), "F1B_边几", segments=28)
        kit.bevel(st, 0.01, 2)
        tg(st, R, "边几")
    # 地毯
    tg(kit.box((5.0, 2.2, 0.012), (xc, 20.9, F), 0, M("地毯圆"), "F1B_影音前地毯", anchor="bottom"), R, "地毯")
    # 遮光帘（轨道在 3.55 吊顶下，放下挡满整扇窗）
    for f in faces_of(R):
        for o in f["ops"]:
            if o["kind"] != "window":
                continue
            w = o["w"] + 0.5
            c = pt(f, o["s"], FT + 0.12)
            rail = kit.box((w + 0.1, 0.05, 0.04), (c[0], c[1], CL - 0.04), yaw_of(f["u"]), M("黑框"), "F1B_帘轨",
                           anchor="bottom")
            tg(rail, R, "遮光帘轨", role="wall_mounted")
            curtain(R, f, o["s"], w, FT + 0.12, F + 0.01, CL - 0.05)
    # 星空顶（光纤点）
    rr = plan.room(R)
    poly = rr["polygon"]
    vs, fs = [], []
    for k in range(420):
        for _ in range(30):
            x = RNG.uniform(-23.4, -11.9)
            y = RNG.uniform(19.4, 24.4)
            if plan.point_in_polygon((x, y), poly) and not (x < -20.2 and y > 21.2):
                break
        s = RNG.choice((0.006, 0.008, 0.01, 0.014, 0.02))
        b = len(vs)
        z = CL - 0.001
        vs += [(x - s, y - s, z), (x - s, y + s, z), (x + s, y + s, z), (x + s, y - s, z)]
        fs.append((b, b + 1, b + 2, b + 3))
    tg(mk_mesh("F1B_星空顶", vs, fs, "星"), R, "星空顶灯", role="ceiling")
    for (x, y) in ((-21.5, 20.2), (-15.0, 20.3), (-13.0, 23.0), (-19.0, 23.0)):
        downlight(R, x, y, CL, 25)
    # 壁灯（侧墙低位暖光）
    for (x, y, rot) in ((-11.6 - FT - 0.05, 20.2, 180), (-11.6 - FT - 0.05, 23.8, 180)):
        sc = kit.box((0.06, 0.25, 0.12), (x, y, F + 1.6), rot, M("黄铜_拉丝"), "F1B_影音壁灯", anchor="bottom")
        tg(sc, R, "壁灯", role="wall_mounted")
        kit.light("point", (x - 0.12, y, F + 1.65), 15, 2700, size=0.05, name="F1B_壁灯光", room=R)


def sofa_row(R, xc, yc, z0, L, label):
    """面朝南（看幕布）的长沙发：座深 1.0，背在北边。"""
    base = kit.box((L, 0.95, 0.22), (xc, yc, z0), 0, M("影音座"), "F1B_沙发底座", anchor="bottom")
    kit.bevel(base, 0.03, 3)
    tg(base, R, label, clickable=True, collide=True)
    n = int(round(L / 0.9))
    w = (L - 0.4) / n
    for k in range(n):
        x = xc - L / 2 + 0.2 + w * (k + 0.5)
        sc = kit.box((w - 0.02, 0.72, 0.2), (x, yc - 0.08, z0 + 0.22), 0, M("影音座"), "F1B_沙发坐垫", anchor="bottom")
        kit.bevel(sc, 0.05, 3)
        tg(sc, R)
        bk = kit.box((w - 0.02, 0.22, 0.5), (x, yc + 0.34, z0 + 0.22), -0, M("影音座"), "F1B_沙发靠背", anchor="bottom")
        kit.bevel(bk, 0.06, 3)
        tg(bk, R)
    for sx in (-1, 1):
        a = kit.box((0.2, 0.95, 0.62), (xc + sx * (L / 2 - 0.1), yc, z0), 0, M("影音座"), "F1B_沙发扶手", anchor="bottom")
        kit.bevel(a, 0.06, 3)
        tg(a, R)
    for k in range(2):
        p = kit.box((0.45, 0.14, 0.4), (xc - L / 2 + 0.7 + k * (L - 1.4), yc + 0.15, z0 + 0.42), 15 * (1 - 2 * k),
                    M(("垫_芥末黄", "垫_雾蓝")[k]), "F1B_抱枕", anchor="bottom")
        kit.bevel(p, 0.06, 3)
        tg(p, R)


def curtain(R, f, s, w, off, z0, z1, folds=None):
    folds = folds or max(6, int(w / 0.12))
    nx = folds * 4
    vs, fs = [], []
    for i in range(nx + 1):
        t = i / nx
        ss = s - w / 2 + w * t
        amp = 0.045 * math.sin(t * folds * 2 * math.pi)
        p0 = pt(f, ss, off + amp)
        vs.append((p0[0], p0[1], z0))
        vs.append((p0[0], p0[1], z1))
    for i in range(nx):
        a = 2 * i
        fs.append((a, a + 2, a + 3, a + 1))
    o = mk_mesh("F1B_遮光帘", vs, fs, "遮光帘", smooth=True)
    tg(o, R, "遮光帘（放下）", role="hanging")


# ------------------------------------------------------------------ 故事塔
def story_tower():
    R = "F1_TNW"
    k = 0
    books = {i: [] for i in range(6)}
    shelves, seats, cush = [], [], []
    for i, f in enumerate(faces_of(R)):
        if f["glass"]:
            continue
        wins = [o for o in f["ops"] if not is_door(o)]
        if wins:
            # 窗下软垫窗台座（座高 0.45），座下书格
            L = f["L"] - 0.06
            c = pt(f, f["L"] / 2, FT + 0.28)
            seats.append((c[0], c[1], F + 0.21, L, 0.54, 0.42, yaw_of(f["u"])))
            cc = pt(f, f["L"] / 2, FT + 0.3)
            o = kit.box((L - 0.02, 0.56, 0.12), (cc[0], cc[1], F + 0.42), yaw_of(f["u"]), M("垫_珊瑚" if k % 2 else "垫_雾蓝"),
                        "F1B_窗台软垫", anchor="bottom")
            kit.bevel(o, 0.04, 3)
            tg(o, R, "窗台软垫")
            pc = pt(f, f["L"] / 2 + 0.25, FT + 0.12)
            p = kit.box((0.42, 0.14, 0.36), (pc[0], pc[1], F + 0.54), yaw_of(f["u"]) + 8, M("垫_奶油"), "F1B_窗台靠包",
                        anchor="bottom")
            kit.bevel(p, 0.06, 3)
            tg(p, R)
            k += 1
            continue
        for s0, s1 in free_spans(f, 0.05, door_margin=0.08):
            Ls = s1 - s0
            if Ls < 0.4:
                continue
            c = pt(f, (s0 + s1) / 2, FT + 0.18)
            yaw = yaw_of(f["u"])
            shelves.append((c[0], c[1], F + 1.2, Ls, 0.36, 2.4, yaw))
            for j in range(6):
                zb = F + 0.05 + j * 0.39
                # 书一格一格摆（宽 0.05–0.09，高 0.2–0.31）
                ss = s0 + 0.04
                while ss < s1 - 0.08:
                    bw = RNG.uniform(0.04, 0.085)
                    bh = RNG.uniform(0.2, 0.31)
                    p_ = pt(f, ss + bw / 2, FT + 0.2)
                    books[RNG.randrange(6)].append((p_[0], p_[1], zb + 0.018 + bh / 2, bw - 0.004, 0.24, bh, yaw))
                    ss += bw
                    if RNG.random() < 0.06:
                        ss += 0.12
    shell = []
    for (cx, cy, cz, L, D, H, yaw) in shelves:
        a = math.radians(yaw)
        ux, uy = math.cos(a), math.sin(a)
        nx, ny = -uy, ux
        shell.append((cx - nx * (D / 2 - 0.01), cy - ny * (D / 2 - 0.01), cz, L, 0.02, H, yaw))
        for j in range(7):
            shell.append((cx, cy, F + 0.025 + j * 0.39, L, D, 0.025, yaw))
        for sg in (-1, 1):
            shell.append((cx + ux * sg * (L / 2 - 0.0125), cy + uy * sg * (L / 2 - 0.0125), cz, 0.025, D, H, yaw))
    tg(cuboids("F1B_故事塔书架", shell, "橡木"), R, "一圈书架", clickable=True, collide=True)
    tg(cuboids("F1B_窗台座", seats, "柜白"), R, "窗台座", collide=True)
    for i, b in books.items():
        if b:
            tg(cuboids("F1B_书_%d" % i, b, "书%d" % i), R, float_ok=True)
    tc = plan.tower("T_NW")["center"]
    cx, cy = tc[0] + 0.3, tc[1] - 0.3
    tg(kit.cylinder(1.5, 0.01, (cx, cy, F), 0, M("地毯圆"), "F1B_故事塔圆地毯", segments=48), R, "圆地毯")
    for k, a in enumerate((30, 150, 270)):
        x, y = cx + 0.85 * math.cos(math.radians(a)), cy + 0.85 * math.sin(math.radians(a))
        bb = kit.lathe([(0, 0), (0.33, 0.01), (0.4, 0.16), (0.35, 0.36), (0.2, 0.48), (0, 0.5)], 24, (x, y, F + 0.01), 0,
                       M(("垫_芥末黄", "垫_鼠尾草绿", "垫_珊瑚")[k]), "F1B_懒人沙发")
        tg(bb, R, "懒人沙发豆袋")
    t = kit.cylinder(0.32, 0.03, (cx, cy, F + 0.36), 0, M("橡木"), "F1B_小圆桌", segments=32)
    kit.bevel(t, 0.006, 2)
    tg(t, R, "小圆桌", float_ok=True)
    tg(kit.cylinder(0.05, 0.35, (cx, cy, F + 0.01), 0, M("橡木"), "F1B_小圆桌腿", segments=12), R)
    place("books_encyclopedia", (cx, cy, F + 0.39), 20, 0.7, R)
    place("plush_teddy_brown", (cx + 0.85 * math.cos(math.radians(150)), cy + 0.85 * math.sin(math.radians(150)), F + 0.4),
          -30, 0.9, R)
    place("floorlamp_1", (cx + 1.2, cy + 1.0, F), 220, 1.0, R, "落地阅读灯")
    kit.light("point", (cx + 1.2, cy + 1.0, F + 1.45), 40, 2700, size=0.08, name="F1B_阅读灯光", room=R)
    # 星星灯笼吊灯
    lan = kit.lathe([(0, 0), (0.25, 0.05), (0.32, 0.3), (0.25, 0.55), (0, 0.6)], 12, (tc[0], tc[1], 3.2), 0,
                    M("布灯罩"), "F1B_星星灯笼")
    tg(lan, R, "灯笼吊灯", role="hanging")
    tg(kit.cylinder(0.006, C - 3.8, (tc[0], tc[1], 3.8), 0, M("黑框"), "F1B_灯笼吊线", segments=6), R, role="hanging")
    kit.light("point", (tc[0], tc[1], 3.45), 120, 2800, size=0.2, name="F1B_灯笼光", room=R)


def stair_w():
    R = "F1_STAIR_W"
    sc = kit.cylinder(0.08, 0.3, (-24.3, 11.0 + 0.05, F + 2.2), 0, M("铸铁_黑"), "F1B_楼梯塔壁灯", segments=12)
    tg(sc, R, "壁灯", role="wall_mounted")
    kit.light("point", (-24.3, 11.25, F + 2.3), 40, 2700, size=0.05, name="F1B_楼梯塔灯光", room=R)


# ------------------------------------------------------------------ 出图上下文
def build_context():
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    kit.room_preview(level="F1", bbox=[-30.0, -4.0, -6.0, 29.0])
    kit.box((120, 120, 0.1), (-15, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
    return "room_preview(F1, x -30~-6, y -4~29)"


VIEWS = [
    ("01_儿童打闹区", (-8.5, 10.5, 1.6), (-20, 3, 1.5), 18, "day", 0.6),
    ("02_室内小森林宠物角", (-13.9, 18.1, 1.6), (-21, 14, 1.2), 18, "day", 0.6),
    ("15_近景_树屋猫爬架", (-17.7, 15.7, 1.75), (-15.6, 13.8, 1.3), 22, "day", 0.7),
    ("03_近景_滑梯塔出口", (-21.8, 6.4, 1.4), (-23.2, 0.2, 1.4), 18, "day", 0.8),
    ("04_近景_球池攀岩墙", (-11.0, 5.5, 1.5), (-18.5, 1.8, 1.0), 20, "day", 0.6),
    ("05_打闹区看玻璃墙绳网", (-10.5, 2.0, 1.5), (-19, 10.5, 1.4), 18, "day", 0.6),
    ("06_影音室", (-12.6, 24.2, 1.6), (-19.5, 19.6, 1.2), 16, "day", 1.2),
    ("07_故事塔", (-21.2, 22.3, 1.5), (-25.5, 26.5, 1.2), 16, "day", 0.8),
    ("08_玩具收纳间", (-7.6, 15.4, 1.5), (-12.8, 13.0, 1.2), 16, "day", 0.8),
    ("09_儿童卫生间", (-9.2, 16.3, 1.45), (-12.2, 18.6, 0.75), 14, "day", 0.8),
    ("10_近景_鱼缸墙猫爬架", (-14.9, 14.4, 1.3), (-18.6, 18.6, 1.15), 20, "day", 0.7),
    ("11_近景_苔藓墙蕨类", (-17.5, 13.2, 1.5), (-13.2, 16.0, 1.4), 18, "day", 0.7),
    ("12_小森林反打看苔藓墙鱼缸", (-22.9, 12.6, 1.6), (-14.0, 17.2, 1.3), 18, "day", 0.6),
    ("13_近景_绳网走道", (-15.4, 6.4, 2.2), (-19.4, 9.6, 1.6), 18, "day", 0.6),
    ("14_攀爬塔和落区软垫", (-21.3, 2.9, 1.9), (-26.4, -0.4, 0.5), 16, "day", 0.8),
]


def render_views(args):
    sc = bpy.context.scene
    out = []
    qa = os.path.join(ROOT, "qa", "modules", CODE)
    only = getattr(args, "views", "all")
    for (nm, loc, tgt, lens, world, expo) in VIEWS:
        if only != "all" and nm[:2] not in only.split(","):
            continue
        sc.view_settings.exposure = expo
        p = kit.qa_render(os.path.join(qa, nm + ".png"), loc, tgt, lens, world=world, samples=16 if args.quick else 48)
        out.append(p)
        if args.quick:
            break
    sc.view_settings.exposure = 0.0
    if only == "all" or "01" in only.split(","):
        p = compare_grid(["01_儿童打闹区", "02_室内小森林宠物角"])
        if p:
            out.append(p)
    return out


def compare_grid(names):
    """一二版对比：每行一个机位，左 v1（qa/_v1）右 v2，拼成一张。"""
    import numpy as np
    qa = os.path.join(ROOT, "qa", "modules", CODE)
    rows = []
    for nm in names:
        pa, pb = os.path.join(qa, "_v1", nm + ".png"), os.path.join(qa, nm + ".png")
        if not (os.path.exists(pa) and os.path.exists(pb)):
            return None
        ims = [bpy.data.images.load(pa), bpy.data.images.load(pb)]
        arr = []
        for im in ims:
            w, h = im.size
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            arr.append(a.reshape(h, w, 4))
            bpy.data.images.remove(im)
        sep = np.ones((arr[0].shape[0], 10, 4), np.float32)
        rows.append(np.concatenate([arr[0], sep, arr[1]], axis=1))
    gap = np.ones((10, rows[0].shape[1], 4), np.float32)
    full = rows[0]
    for r in rows[1:]:
        full = np.concatenate([r, gap, full], axis=0)   # 图像像素自下而上：后来的行放下面
    h, w = full.shape[:2]
    out = bpy.data.images.new("F1B_一二版对比", w, h, alpha=True)
    out.pixels.foreach_set(full.ravel())
    p = os.path.join(qa, "对比_一二版_左v1右v2.png")
    out.filepath_raw = p
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    return p


ROUGH_FIX = ("book_encyclopedia_set_01_paper", "potted_plant_01_leaves", "potted_plant_01_pot", "potted_plant_02_pot",
             "potted_plant_02_leaves")


def fine_wood(coll):
    """鱼缸柜、吊环架的木纹缩到三分之一，走近不糊；圆木的纹顺着长向。"""
    done = set()
    for o in kit._objs(coll):
        if o.type != "MESH" or not o.name.startswith(("F1B_鱼缸墙_底柜", "F1B_鱼缸墙_上柜", "F1B_鱼缸墙_隔板", "F1B_吊环架")):
            continue
        uvl = o.data.uv_layers.active
        if uvl is None or o.data.name in done:
            continue
        done.add(o.data.name)
        turn = o.name.startswith("F1B_吊环架腿")          # v4c：横梁不转，纹顺长边
        for d in uvl.data:
            u, v = d.uv
            d.uv = (v * 3, u * 3) if turn else (u * 3, v * 3)


def fix_rough_metal():
    """这 5 个素材材质的金属度接的是「分通道蓝 → 乘 0 的数学节点 → 金属度」，
    glTF 导出器认不出这条路，打包粗糙金属图时把图源丢了（glb 里贴图槽没有 source）。
    粗糙度照旧接素材原图（分通道绿），只断开金属度那条线，金属度设常数 0（素材 metallicFactor 本来就是 0）。
    粗糙度原图不在的，删图节点、粗糙度改常数 0.6。"""
    n = 0
    for m in bpy.data.materials:
        if m.name.split(".")[0] not in ROUGH_FIX or not m.node_tree:
            continue
        nt = m.node_tree
        for nd in nt.nodes:
            if nd.type != "BSDF_PRINCIPLED":
                continue
            for lk in list(nd.inputs["Metallic"].links):
                nt.links.remove(lk)
            nd.inputs["Metallic"].default_value = 0.0
            ok = False
            for lk in nd.inputs["Roughness"].links:
                src = lk.from_node
                if src.type == "SEPARATE_COLOR":
                    src = src.inputs[0].links[0].from_node if src.inputs[0].links else None
                ok = bool(src is not None and src.type == "TEX_IMAGE" and src.image is not None
                          and (src.image.packed_file or os.path.exists(bpy.path.abspath(src.image.filepath))))
            if not ok:
                for lk in list(nd.inputs["Roughness"].links):
                    nt.links.remove(lk)
                nd.inputs["Roughness"].default_value = 0.6
            n += 1
        for nd in list(nt.nodes):        # 断开后没人用的数学节点、图节点删掉
            if nd.type in ("MATH", "TEX_IMAGE", "SEPARATE_COLOR") and not any(o_.links for o_ in nd.outputs):
                nt.nodes.remove(nd)
    kit.log("粗糙金属接线修了 %d 个材质" % n)


def decimate(coll, pick, suffix):
    seen = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        if any(md.type == "ARMATURE" for md in o.modifiers) or (o.parent and o.parent.type == "ARMATURE"):
            continue
        me = o.data
        if o.get("x_nodec"):         # 第三版：绳网、攀爬网、滑梯不减面（减了绳子会断、滑梯会塌）
            seen.setdefault(me.name, None)
            continue
        t = sum(len(p.vertices) - 2 for p in me.polygons)
        if me.name in seen:
            if seen[me.name] is not None:
                o.data = seen[me.name]
            continue
        ratio = pick(o, t)
        if ratio is None:
            seen[me.name] = None
            continue
        tmp = bpy.data.objects.new("tmp_dec", me)
        bpy.context.scene.collection.objects.link(tmp)
        md = tmp.modifiers.new("dec", "DECIMATE")
        md.ratio = ratio
        md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        new.name = me.name + suffix
        bpy.data.objects.remove(tmp, do_unlink=True)
        seen[me.name] = new
        seen[new.name] = new        # 共用网格只减一次（新网格名也记进 seen，后面的使用者不再减）
        for q in [q for q in bpy.data.objects if q.data is me]:
            q.data = new
    return len([v for v in seen.values() if v is not None])


def thin_balls(coll, keep, scale=1.0):
    """海洋球只留 keep 个以内（先删下面两层），留下的放大 scale 倍盖住缝。返回删掉几个。"""
    balls = [o for o in kit._objs(coll) if o.type == "MESH" and o.name.startswith("F1B_海洋球")]
    top = sorted([o for o in balls if "_2层" in o.name], key=lambda o: (round(o.location.y, 2), o.location.x))
    if len(top) > keep:
        top = [top[int(i * len(top) / keep)] for i in range(keep)]
    stay = set(o.name for o in top)
    n = 0
    for o in balls:
        if o.name not in stay:
            bpy.data.objects.remove(o, do_unlink=True)
            n += 1
    # 不再放大留下的：出件工具会把件数补回高精版那么多，放大的只会比高精版大（“多面”坏件、叶子出墙）
    return n


def fit_budget(coll, target, suffix, min_tris=300):
    """按预算循环减面：每轮把 ≥min_tris 面的网格按比例再减，最多 4 轮（x_nodec 的不减）。"""
    t = kit.stats(coll)["tris_total"]
    for it in range(6):
        if t <= target:
            break
        f = max(0.35, target / t * 0.92)
        decimate(coll, lambda o, tt: f if tt >= min_tris else None, "%s%d" % (suffix, it))
        t = kit.stats(coll)["tris_total"]
        kit.log("%s 第 %d 轮减面后 %d" % (suffix, it + 1, t))
    return t


def last_thin(coll, cap, frac, sc):
    """还超预算就再稀一遍叶子，最多两遍。"""
    for _ in range(2):
        t = kit.stats(coll)["tris_total"]
        if t <= cap:
            return
        thin_foliage(coll, {k: (frac, sc) for k in THIN_PHONE})
        kit.log("叶子再稀一遍（超预算 %d）" % (t - cap))


def shrink_small(coll, cap):
    """手机档还超：从小件往大件减面（只减面不删件，名字不丢）。墙地顶和会玩的件不碰。"""
    skip = ("F1B_地面", "F1B_吊顶", "F1B_墙", "F1B_踢脚", "F1B_软包墙裙", "F1B_苔藓地被", "F1B_森林壁画")
    for i, (dim, ratio) in enumerate(((0.3, 0.4), (0.6, 0.45), (1.0, 0.55), (2.0, 0.6), (9.0, 0.7))):
        t = kit.stats(coll)["tris_total"]
        if t <= cap:
            return
        bpy.context.view_layer.update()
        decimate(coll, lambda o, tt: ratio if tt >= 20 and max(o.dimensions) < dim and not o.name.startswith(skip)
                 and not o.get("x_grab") and not o.get("x_bounce") else None, "_手机小%d" % i)
        kit.log("手机小件减面 第 %d 档后 %d" % (i + 1, kit.stats(coll)["tris_total"]))


def top_meshes(coll, n=12):
    agg = {}
    for o in kit._objs(coll):
        if o.type == "MESH":
            t = sum(len(p.vertices) - 2 for p in o.data.polygons)
            key = o.name.split(".")[0]
            agg[key] = agg.get(key, 0) + t
    return sorted(agg.items(), key=lambda kv: -kv[1])[:n]


def thin_foliage(coll, table):
    """按名字前缀隔几个留一个，留下的放大补缝（手机档用）。返回删掉几个。"""
    groups = {}
    for o in kit._objs(coll):
        k = o.name.split(".")[0]
        if k in table:
            groups.setdefault(k, []).append(o)
    n = 0
    for k, objs in groups.items():
        frac, sc = table[k]
        acc = 0.0
        for o in sorted(objs, key=lambda o: o.name):
            acc += frac
            if acc >= 1.0 - 1e-9:
                acc -= 1.0                                # 留下的不放大，道理同 thin_balls
            else:
                bpy.data.objects.remove(o, do_unlink=True)
                n += 1
    return n


# 网页档先稀一遍叶子（留几成，放大几倍）
THIN_W = {"F1B_爆米花粒": (0.5, 1.25), "F1B_缸石": (0.6, 1.2), "F1B_树冠叶": (0.48, 1.36), "F1B_地叶": (0.4, 1.45), "F1B_地苔团": (0.45, 1.4), "F1B_地花": (0.45, 1.25),
          "F1B_地蕨": (0.55, 1.2), "F1B_墙苔团": (0.55, 1.3), "F1B_墙蕨": (0.65, 1.18), "F1B_墙花": (0.5, 1.2),
          "F1B_矮灌木": (0.55, 1.22), "F1B_藤叶": (0.5, 1.28), "F1B_小鱼群": (0.55, 1.12), "F1B_干草": (0.45, 1.25),
          "F1B_草盘草": (0.55, 1.22), "F1B_丘上草": (0.5, 1.22)}
# 手机档最后要留的样子（相对高精）
THIN_PHONE = {"F1B_树冠叶": (0.16, 2.1), "F1B_地叶": (0.1, 2.1), "F1B_地苔团": (0.12, 2.0), "F1B_地花": (0.1, 1.7),
              "F1B_地蕨": (0.14, 1.8), "F1B_墙苔团": (0.15, 2.0), "F1B_墙蕨": (0.2, 1.6), "F1B_墙花": (0.12, 1.6),
              "F1B_矮灌木": (0.18, 1.7), "F1B_藤叶": (0.14, 1.75), "F1B_小鱼群": (0.16, 1.35), "F1B_干草": (0.12, 1.6),
              "F1B_草盘草": (0.18, 1.6), "F1B_丘上草": (0.14, 1.6), "F1B_花槽蕨": (0.5, 1.3), "F1B_花槽叶": (0.4, 1.4),
              "F1B_花槽花": (0.3, 1.4), "F1B_水草": (0.22, 1.5), "F1B_垂藤": (0.35, 1.0), "F1B_吊盆藤": (0.67, 1.0),
              "F1B_蝴蝶": (0.5, 1.2), "F1B_小蘑菇": (0.6, 1.0), "F1B_缸石": (0.45, 1.3), "F1B_串灯泡": (0.5, 1.3),
              "F1B_爆米花粒": (0.2, 1.8), "F1B_芭蕉叶": (0.7, 1.15), "F1B_散尾葵叶": (0.55, 1.2)}


def is_skinned(o):
    return any(md.type == "ARMATURE" for md in o.modifiers) or bool(o.parent and o.parent.type == "ARMATURE")


def is_fish(o):
    while o is not None:
        if o.get("anim") == "fish":
            return True
        o = o.parent
    return False


def decimate_skin(coll, ratio, min_tris, suffix, fish=None):
    """带骨骼的小动物也减面（骨骼和动作不动，权重跟着网格走）。"""
    done, n = {}, 0
    for o in list(kit._objs(coll)):
        if o.type != "MESH" or not is_skinned(o) or o.data.shape_keys:
            continue
        me = o.data
        if me.name in done:
            o.data = done[me.name]
            continue
        r_, mt = (fish, 150) if fish and is_fish(o) else (ratio, min_tris)
        if sum(len(p.vertices) - 2 for p in me.polygons) < mt:
            continue
        tmp = bpy.data.objects.new("tmp_skin", me)
        bpy.context.scene.collection.objects.link(tmp)
        md = tmp.modifiers.new("dec", "DECIMATE")
        md.ratio = r_
        md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new_ = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        new_.name = me.name + suffix
        bpy.data.objects.remove(tmp, do_unlink=True)
        done[me.name] = done[new_.name] = new_
        o.data = new_
        n += 1
    return n


def web_version(coll):
    def pick(o, t):
        if o.get("asset") and t > 1000:
            return 0.3
        if t > 2500:
            return 0.45
        return None
    for o in kit._objs(coll):
        for md in getattr(o, "modifiers", []):
            if md.type == "BEVEL" and md.segments > 2:
                md.segments = 2
    F1B_game.use_web()
    decimate(coll, lambda o, t: 0.6 if o.name.startswith(("F1B_地苔团", "F1B_墙苔团", "F1B_树上苔")) else None, "_网页苔")
    nb = thin_balls(coll, 320, 1.1)
    nf = thin_foliage(coll, THIN_W)
    ns = decimate_skin(coll, 0.35, 600, "_网页骨", fish=0.18)
    kit.log("网页版：去掉海洋球 %d 个、叶子 %d 个，动物减面 %d 个，减面网格 %d 个" % (nb, nf, ns, decimate(coll, pick, "_网页")))
    fit_budget(coll, 195000, "_网页再减", min_tris=150)
    last_thin(coll, 196000, 0.8, 1.1)


def mobile_version(coll):
    swapped = F1B_game.use_mobile()
    removed = thin_balls(coll, 50, 1.95)
    rel = {}
    for k, (f, s) in THIN_PHONE.items():
        f0, s0 = THIN_W.get(k, (1.0, 1.0))
        rel[k] = (min(1.0, f / f0), s / s0)
    removed += thin_foliage(coll, rel)
    # 带骨骼的鱼不减面（约 3.3 万三角）：手机版去掉，网页按约定用占位小鱼
    def kill(o):
        for ch in list(o.children):
            kill(ch)
        bpy.data.objects.remove(o, do_unlink=True)
    for o in list(kit._objs(coll)):
        try:
            if o.get("anim") == "fish" and (o.parent is None or o.parent.get("anim") != "fish"):
                kill(o)
                removed += 1
        except ReferenceError:
            pass
    for o in list(kit._objs(coll)):
        if o.type != "MESH":
            continue
        nm = o.name
        if nm.startswith(("F1B_书_", "F1B_星空顶", "F1B_标签图标", "F1B_卫生间砖缝", "F1B_横档托架", "F1B_软垫拼缝",
                          "F1B_宠物角石材缝", "F1B_小脚印", "F1B_蜡笔", "F1B_小火车轮", "F1B_地上书页", "F1B_泡泡贴",
                          "F1B_吊灯包边", "F1B_爆米花粒")):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)
    decimate(coll, lambda o, t: 0.35 if o.name.startswith("F1B_壁画软") else None, "_手机画")
    ns = decimate_skin(coll, 0.25, 200, "_手机骨")
    n = decimate(coll, lambda o, t: (0.15 if t > 3000 else 0.3) if t >= 160 else (0.55 if t >= 90 else None), "_手机")
    kit.log("手机版：换低面游戏件 %d 个，去掉 %d 个小件，减面动物 %d、网格 %d 个" % (swapped, removed, ns, n))
    fit_budget(coll, 45000, "_手机再减", min_tris=80)
    last_thin(coll, 46000, 0.75, 1.12)
    shrink_small(coll, 36900)


# ------------------------------------------------------------------ 主程序
def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("ronly", "0")])
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    K.ROOT_COLL[0] = ROOT_COLL
    build_materials()
    floors()
    ceilings()
    wall_finishes()
    skirtings()
    play_room()
    slide_tower()
    INFO_PLAY["forest"] = F1B_forest.build(sys.modules[__name__])
    toys_room()
    wc_room()
    media_room()
    story_tower()
    stair_w()
    F1B_extras.build(sys.modules[__name__])
    for o in list(ROOT_COLL.all_objects):
        if o.location.z < -10:
            bpy.data.objects.remove(o, do_unlink=True)
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F1")
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"
    F1B_game.tag_game(ROOT_COLL)
    st_tex = F1B_tex.apply(ROOT_COLL)
    fine_wood(ROOT_COLL)
    fix_rough_metal()
    user_no_render = getattr(args, "no_render", False)
    args.no_render = True
    if args.ronly == "1":
        build_context()
        render_views(args)
        return
    user_no_export = getattr(args, "no_export", False)
    args.no_export = True
    st = kit.finish(CODE, ROOT_COLL, args)
    st["x_slide_hole"] = SLIDE_HOLE
    st["x_climb_net"] = CLIMB_INFO
    st["x_treehouse"] = TREEHOUSE
    st["x_play"] = INFO_PLAY
    st["x_game"] = F1B_game.INFO
    st["x_texture_pass"] = st_tex
    tox = []
    for o in bpy.data.objects:
        a = str(o.get("asset") or "") + " " + o.name
        if ("monstera" in a or "rf_ivy" in a) and not o.name.startswith("LIB_") and o.users_collection and \
                not any(c.name == "_素材库" for c in o.users_collection):
            tox.append(o.name)
    st["x_toxic_check"] = dict(found=tox, note="高精版场景里龟背竹/常春藤物体（不含隐藏素材库）")
    kit.log("有毒植物核查：%d 个 %s" % (len(tox), tox[:5]))
    st["tris_total_hi"] = st.get("tris_total")
    st["tris_unique_hi"] = st.get("tris_unique")
    renders = []
    if not user_no_render:
        st["x_context"] = build_context()
        renders = render_views(args)
    st["renders"] = renders
    if not user_no_export:
        kit.clear_preview()
        for c in list(bpy.data.collections):
            if c.name == "上下文_检查图用":
                for o in list(c.objects):
                    bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.collections.remove(c)
        web_version(ROOT_COLL)
        winfo = kit.export_glb(os.path.join(args.out, CODE + ".glb"), ROOT_COLL, root=CODE,
                               image_format="WEBP")
        sw = kit.stats(ROOT_COLL)
        st["x_top_web"] = top_meshes(ROOT_COLL)
        st["tris_total"] = sw["tris_total"]
        st["tris_unique"] = sw["tris_unique"]
        st["n_images"] = sw.get("n_images")
        st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], glb=winfo)
        kit.log("网页版三角形 %d（去重 %d）" % (sw["tris_total"], sw["tris_unique"]))
        mobile_version(ROOT_COLL)
        F1B_tex.mobile_strip(ROOT_COLL)
        info = kit.export_glb(os.path.join(args.out, CODE + "-手机.glb"), ROOT_COLL, root=CODE,
                              image_format="WEBP")
        sm = kit.stats(ROOT_COLL)
        st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
        kit.log("手机版三角形 %d（去重 %d）" % (sm["tris_total"], sm["tris_unique"]))
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    st["x_peak_rss_mb"] = round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)
    kit.log("本进程峰值内存 %.1f MB" % st["x_peak_rss_mb"])
    p = os.path.join(args.out, CODE + ".stats.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("F1B 完成：三角 %s，越界 %d，悬空 %d，替身 %d" % (st.get("tris_total"), len(st["zone_check"].get("outside") or []),
                                               len(st.get("floating") or []), len(st.get("placeholders") or [])))


main()

# -*- coding: utf-8 -*-
"""
F2L.py —— 梦想城堡别墅 · 二层左手·琴房画室与门楼（第 2 版建模，改动 排第 4 波）

范围（11 间）：门楼二层楼梯厅 F2_GATE、绘本角 F2_FRONT_W、全家照片廊 F2_FRONT_E、琴房 F2_PIANO、画室 F2_ART、
     西南塔滑梯出发台 F2_TSW、西走廊 F2_CORR_W、西楼梯塔 F2_STAIR_W、二层公共卫生间 F2_WC、杂物间 F2_STORE、
     积木手工室 F2_CRAFT。
只做：面层地面（0.03）、墙面饰面（0.02）、吊顶、线脚、装饰门套、家具、灯、摆件、门楼梯扶手装饰和梯口儿童门禁、
     滑梯出发台的入口小门 / 洞口护栏 / 橡胶软垫（改动）。
墙、门窗洞、门窗框扇、玻璃墙、石梯踏步归 SHELL_A/SHELL_B；滑梯管整根归 F1B。检查图用 kit.room_preview 生成墙窗。
通用小工具照抄 F2RA.py（只读抄写，没有 import 别人的脚本）。
贴图只用 2 套：木地板_浅（琴房、绘本角、照片廊、西走廊地板）、白大理石（门楼楼梯厅地面、卫生间台面）；
其余全用常数色；素材自带贴图只留在高精 .blend 里，网页版换成按贴图平均色的常数材质。

三步分开跑（每步一个 Blender 进程，≤4 GB）：
  建模：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/F2L.py" -- --stage build
  出图：... -- --stage render --views 01,02,03   （每次 ≤4 张）
  导出：... -- --stage export
产物：blender/out/F2L.blend .glb F2L-手机.glb F2L.stats.json；检查图 qa/modules/F2L/
"""
import json
import math
import os
import random
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy   # noqa: E402
import kit   # noqa: E402
import mat   # noqa: E402
import parts  # noqa: E402
import plan  # noqa: E402

CODE = "F2L"
NAME_ZH = "二层左手·琴房画室与门楼"
F = 4.95          # 二层完成面
C = 8.75          # 二层吊顶底
FT = 0.02         # 墙面饰面厚
ROOT_COLL = None
ROOMS = ["F2_GATE", "F2_FRONT_W", "F2_FRONT_E", "F2_PIANO", "F2_ART", "F2_TSW", "F2_CORR_W", "F2_STAIR_W",
         "F2_WC", "F2_STORE", "F2_CRAFT"]
TEX_OK = ("木地板_浅", "白大理石", "F2L_图集")   # 本块 3 套贴图：2 套材质库 + 1 张图集（改动准）
# 改动 / 第 3 版F1B 滑梯管穿二层板包络。以 F1B.stats.json 的 x_slide_hole 为准；
# 读不到时用的数：圆心 (−23.052, −1.202)、外半径 0.586、SHELL_A 开洞 0.636
SLIDE_SRC = "转 F1B 更新"
SLIDE_HOLE_C = (-23.052, -1.202)
SLIDE_TUBE_R = 0.586
SLIDE_HOLE_R = 0.636                   # 面层开洞 = SHELL_A 楼板开洞半径
try:
    _sh = json.load(open(os.path.join(ROOT, "blender", "out", "F1B.stats.json"), encoding="utf-8")).get("x_slide_hole")
    if _sh and _sh.get("center") and _sh.get("hole_r"):
        SLIDE_HOLE_C = tuple(_sh["center"])
        SLIDE_TUBE_R = float(_sh.get("r_outer", SLIDE_TUBE_R))
        SLIDE_HOLE_R = float(_sh["hole_r"])
        SLIDE_SRC = "F1B.stats.json x_slide_hole"
except Exception:      # noqa: BLE001
    pass
SLIDE_MOUTH = (-23.5, -1.3)            # 管口（槽起点）中心，往 +X 滑（F1B.py：螺旋起点 θ=−90°）
GATE_STAIR_C = (-2.4, 2.0)             # 门楼螺旋梯（SHELL_A：a0=-90°、每步 22.5°、逆时针、踏高 0.18、外半径 1.5）
STAIR_W_C = (-26.7, 12.0)
ROOFLIGHT = (-13.5, 6.5, -9.5, 8.5)    # 琴房采光井 2×4


def M(n):
    return mat.get(n)


PAL = {}


def pm(key, hexc, rough=0.6, metallic=0.0, coat=0.0):
    """本块常数色材质（不带贴图）。"""
    if key not in PAL:
        PAL[key] = mat.paint(hexc, rough, name="F2L_" + key, metallic=metallic, coat=coat)
    return PAL[key]


def emissive(key, hexc, strength=3.0):
    if key in PAL:
        return PAL[key]
    m = bpy.data.materials.new("F2L_" + key)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    h = hexc.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    bs.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
    bs.inputs["Emission Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
    bs.inputs["Emission Strength"].default_value = strength
    PAL[key] = m
    return m


def build_materials():
    pm("吊顶白", "#F7F5F0", 0.9)
    pm("墙暖白", "#F1EBDF", 0.8)
    pm("墙石白", "#EAE4D8", 0.75)
    pm("琴房墙布", "#E6DCCB", 0.95)
    pm("吸音护墙", "#F2EDE2", 0.55)
    pm("画室墙", "#F4F1EA", 0.85)
    pm("绘本墙", "#F3E6CF", 0.85)
    pm("照片墙", "#E9E2D6", 0.85)
    pm("走廊墙", "#EFE8DA", 0.8)
    pm("瓷砖墙", "#EEF0EC", 0.25, coat=0.4)
    pm("杂物墙", "#E8E6E0", 0.85)
    pm("积木墙", "#EAF1F4", 0.85)
    pm("环氧地坪", "#D8D7D2", 0.28, coat=0.6)
    pm("环氧地坪灰", "#BEBDB8", 0.35, coat=0.5)
    pm("橡胶软垫", "#5E9DA8", 0.92)
    pm("橡胶软垫缝", "#3F6E76", 0.95)
    pm("软木", "#B98A5E", 0.92)
    pm("防滑石材", "#BDB6AA", 0.8)
    pm("防滑地砖", "#E2E0DA", 0.75)
    pm("砖缝", "#BFBAB2", 0.9)
    pm("白漆钢琴", "#F6F4EF", 0.08, coat=1.0)
    pm("黑键", "#141414", 0.25, coat=0.6)
    pm("黄铜", "#C9A24A", 0.28, metallic=1.0)
    pm("黑铁", "#2A2826", 0.45, metallic=0.7)
    pm("不锈钢", "#C9CDD2", 0.25, metallic=1.0)
    pm("白板", "#FAFBFA", 0.08, coat=1.0)
    pm("白板框", "#B8BCC0", 0.3, metallic=0.8)
    pm("橡木家具", "#B68A5C", 0.5, coat=0.2)
    pm("胡桃木", "#5A3925", 0.35, coat=0.4)
    pm("白漆木", "#F3F0EA", 0.45)
    pm("隔板灰", "#9EA7AE", 0.35)
    pm("隔板白", "#EDEDEA", 0.3)
    pm("陶瓷白", "#F6F4EF", 0.12, coat=1.0)
    pm("镜面", "#DDE3E6", 0.02, metallic=1.0)
    pm("纸箱", "#C29A66", 0.9)
    pm("纸箱深", "#A97E4D", 0.9)
    pm("胶带", "#D9C9A6", 0.6)
    pm("收纳箱白", "#E8EAE8", 0.4)
    pm("收纳箱蓝", "#8FB4CF", 0.4)
    pm("层架钢", "#6A6E72", 0.45, metallic=0.6)
    pm("层板", "#D7D2C8", 0.6)
    pm("行李箱红", "#B23A3A", 0.35, coat=0.3)
    pm("行李箱蓝", "#2F4F6F", 0.35, coat=0.3)
    pm("行李箱银", "#B9BEC4", 0.3, metallic=0.6)
    pm("被子", "#E9E1D2", 0.95)
    pm("被子蓝", "#AFC3D6", 0.95)
    pm("软垫米", "#E8DCC6", 0.95)
    pm("软垫绿", "#9FB89A", 0.95)
    pm("软垫粉", "#EBC3C3", 0.95)
    pm("软垫黄", "#F0D58A", 0.95)
    pm("地毯米", "#E2D6C0", 0.98)
    pm("地毯蓝", "#9DB2C6", 0.98)
    pm("地毯红", "#9C4B45", 0.98)
    pm("灯罩", "#F3E9D6", 0.8)
    pm("叶绿", "#476B32", 0.55)
    pm("陶土", "#B5683F", 0.75)
    pm("陶泥", "#9C7356", 0.9)
    pm("相框金", "#B8923F", 0.3, metallic=0.9)
    pm("相框黑", "#1E1E1E", 0.4)
    pm("相框白", "#F3F1EC", 0.4)
    pm("纸白", "#F7F5EF", 0.9)
    pm("帘香槟", "#D8C6A2", 0.85)
    pm("铭牌绿", "#2E8B57", 0.5)
    for k, h in (("红", "#D93B30"), ("橙", "#F29A3C"), ("黄", "#F6D44B"), ("绿", "#4FAE5A"), ("蓝", "#2F7BD0"),
                 ("天蓝", "#7CC5EA"), ("紫", "#8E5CC4"), ("粉", "#F08FB2"), ("白", "#F5F5F2"), ("黑", "#2B2B2B")):
        pm("彩" + k, h, 0.35, coat=0.3)
    for i, h in enumerate(("#7A2F2B", "#2F4A6B", "#3F5E3A", "#C9B48A", "#8C5A7A", "#E9E1D0", "#B7764B", "#4B4B55")):
        pm("书%d" % i, h, 0.6)
    for i, h in enumerate(("#E86A5A", "#F2B84B", "#6BBF8A", "#5AA6E0", "#B48ADB", "#F4A3C0", "#7FD1C8", "#F7E07A")):
        pm("绘本%d" % i, h, 0.5)
    for th, hx in (("动物", "#D66040"), ("星星", "#1E2C60"), ("城堡", "#7850AA"), ("花", "#46965A"), ("海", "#1E5AA0")):
        pm("绘本脊_" + th, hx, 0.5)      # v4b：绘本书身（书脊、书边）颜色和封面边框一致
    for i, h in enumerate(("#8DB3C9", "#C9B48A", "#7FA37A", "#D9A27E", "#A7B7D8", "#E3C7A5")):
        pm("风景%d" % i, h, 0.45)
    emissive("灯泡", "#FFE7B8", 4.0)
    emissive("绿灯", "#39E27A", 3.0)
    emissive("出口绿", "#2FCB6B", 2.5)


# ------------------------------------------------------------------ 小工具（照抄 F2RA）
def mk_mesh(name, verts, faces, m, coll=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    (coll or ROOT_COLL).objects.link(o)
    me.materials.append(m if isinstance(m, bpy.types.Material) else M(m))
    for p in me.polygons:
        p.use_smooth = smooth
    kit.uv_world_box(o)
    return o


def cuboids(name, boxes, m, coll=None):
    """boxes: [(cx,cy,cz, sx,sy,sz, yaw_deg)] 世界坐标，合成一个网格。"""
    vs, fs = [], []
    for (cx, cy, cz, sx, sy, sz, yaw) in boxes:
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        b = len(vs)
        for dz in (-sz / 2, sz / 2):
            for (dx, dy) in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)):
                vs.append((cx + dx * c - dy * s, cy + dx * s + dy * c, cz + dz))
        fs += [(b, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7), (b, b + 1, b + 5, b + 4),
               (b + 1, b + 2, b + 6, b + 5), (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7)]
    return mk_mesh(name, vs, fs, m, coll)


def face_frame(n):
    rot = parts.yaw_for_outward(n[0], n[1])
    t = (round(math.cos(math.radians(rot)), 6), round(math.sin(math.radians(rot)), 6))
    return rot, t


def P(pa, t, n, s, off=0.0):
    return (pa[0] + t[0] * s + n[0] * off, pa[1] + t[1] * s + n[1] * off)


def free_intervals(L, ops, margin, cond=lambda q: True, extra=()):
    cuts = [(q[1] - q[2] / 2 - margin, q[1] + q[2] / 2 + margin) for q in ops if cond(q)] + list(extra)
    cuts.sort()
    res, cur = [], 0.0
    for c0, c1 in cuts:
        if c0 > cur:
            res.append((cur, min(c0, L)))
        cur = max(cur, c1)
    if cur < L:
        res.append((cur, L))
    return [(s0, s1) for s0, s1 in res if s1 - s0 > 0.12]


def tg(o, room, label=None, **kw):
    kw.setdefault("float_ok", True)
    if label:
        kw["label_zh"] = label
    kit.tag(o, room=room, **kw)
    return o


def bbox_(size, loc, rot, m, name, room, label=None, width=0.008, anchor="bottom", **kw):
    o = kit.beveled_box(size, loc, rot, m, name, anchor=anchor, width=width)
    return tg(o, room, label, **kw)


def facing_rot(phi_deg):
    """素材正面是 -Y：让正面朝 phi（世界角度）要转多少。"""
    return phi_deg + 90.0


def join(objs, name):
    objs = [o for o in objs if o is not None]
    for o in objs:
        kit.apply_modifiers(o)
    with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.object.join()
    o = objs[0]
    o.name = name
    o.data.name = name
    # 几何换到世界坐标、原点归零（源物体复制时 loc 就是摆放点）
    bpy.context.view_layer.update()
    o.data.transform(o.matrix_world)
    from mathutils import Matrix
    o.matrix_world = Matrix.Identity(4)
    return o


def world_bbox(o):
    bpy.context.view_layer.update()
    from mathutils import Vector
    pts = []
    objs = [o] + list(o.children_recursive)
    for q in objs:
        if q.type != "MESH":
            continue
        for c in q.bound_box:
            pts.append(q.matrix_world @ Vector(c))
    if not pts:
        return None
    return ([min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)])


def place(asset, loc, rot=0.0, room=None, label=None, top=None, scale=1.0, **kw):
    """摆素材；按包围盒把底落到 loc.z（top 给了就把顶挂到 top）。"""
    o = kit.place(asset, (loc[0], loc[1], loc[2]), rot, scale, name="F2L_" + (label or asset), **kw)
    bb = world_bbox(o)
    if bb:
        dz = (top - bb[1][2]) if top is not None else (loc[2] - bb[0][2])
        if abs(dz) > 1e-4:
            o.location.z += dz
    kit.tag(o, room=room, label_zh=label or asset)
    if top is not None:
        kit.tag(o, role="hanging")
    return o


def recolor(o, pick):
    """素材换色：pick(材质) 返回新材质或 None。整棵层级都换。"""
    for q in [o] + list(o.children_recursive):
        if q.type != "MESH":
            continue
        for i, m in enumerate(q.data.materials):
            nm = pick(m)
            if nm is not None:
                q.data.materials[i] = nm


def _lum(m):
    if not m or not m.node_tree:
        return 1.0
    bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bs:
        return 1.0
    c = bs.inputs["Base Color"].default_value
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def annulus(name, c, r0, r1, a0, a1, z0, z1, m, n=48):
    """环形扇面（角度 a0→a1 逆时针，度），r0=0 时为扇形实心。"""
    vs, fs = [], []
    steps = max(2, int(n * abs(a1 - a0) / 360.0))
    full = abs(abs(a1 - a0) - 360.0) < 1e-6
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        ca, sa = math.cos(a), math.sin(a)
        for r in (r0, r1):
            for z in (z0, z1):
                vs.append((c[0] + r * ca, c[1] + r * sa, z))
    seg = steps if not full else steps
    for i in range(seg):
        b, d = 4 * i, 4 * (i + 1)
        # 顺序：0 内下、1 内上、2 外下、3 外上
        fs.append((b + 1, b + 3, d + 3, d + 1))       # 顶
        fs.append((b + 0, d + 0, d + 2, b + 2))       # 底
        fs.append((b + 2, d + 2, d + 3, b + 3))       # 外
        if r0 > 0:
            fs.append((b + 0, b + 1, d + 1, d + 0))   # 内
    if not full:
        e = 4 * steps
        fs.append((0, 2, 3, 1))
        fs.append((e + 0, e + 1, e + 3, e + 2))
    o = mk_mesh(name, vs, fs, m)
    if full:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    return o


def circle(c, r, n=48):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def tube_prof(r, n=8):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


# ------------------------------------------------------------------ 房间结构面（照总图墙中线 + 墙厚算）
WALLS = []
FACES = {}
OPS = {}
IB = {}


def _signed_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) / 2


def edge_walls(a, b):
    """和这条房间边共线的墙：[(墙, s0, s1)]，s 是沿 a→b 的距离。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    out = []
    for w in WALLS:
        ok = True
        ss = []
        for p in (w["p0"], w["p1"]):
            rx, ry = p[0] - a[0], p[1] - a[1]
            if abs(rx * (-uy) + ry * ux) > 0.08:
                ok = False
            ss.append(rx * ux + ry * uy)
        if not ok:
            continue
        s0, s1 = max(min(ss), 0), min(max(ss), L)
        if s1 - s0 > 0.05:
            out.append((w, s0, s1))
    return out


def edge_thick(a, b):
    ws = [w for (w, s0, s1) in edge_walls(a, b) if w["kind"] != "glass"]
    if not ws:
        gl = [w for (w, s0, s1) in edge_walls(a, b)]
        return max(float(w["thickness"]) for w in gl) if gl else None
    return max(float(w["thickness"]) for w in ws)


def _isect(p, u, q, v):
    cr = u[0] * v[1] - u[1] * v[0]
    if abs(cr) < 1e-6:
        return None
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / cr
    return (p[0] + u[0] * t, p[1] + u[1] * t)


NOWALL = []


def build_faces():
    WALLS.extend(plan.walls_fixed("F2"))
    for rid in ROOMS:
        poly = [tuple(p[:2]) for p in plan.room(rid)["polygon"]]
        if _signed_area(poly) < 0:
            poly.reverse()
        n = len(poly)
        lines = []
        glass = []
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            th = edge_thick(a, b)
            if th is None:
                NOWALL.append((rid, i))
                th = 0.0
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            nn = (-u[1], u[0])
            lines.append(((a[0] + nn[0] * th / 2, a[1] + nn[1] * th / 2), u, nn))
            glass.append([(s0, s1) for (w, s0, s1) in edge_walls(a, b) if w["kind"] == "glass"])
        fv = []
        for i in range(n):
            l0, l1 = lines[i - 1], lines[i]
            p = _isect(l0[0], l0[1], l1[0], l1[1]) or l1[0]
            fv.append(p)
        faces = []
        for i in range(n):
            faces.append(("e%02d" % i, fv[i], fv[(i + 1) % n], lines[i][2], (rid, i) in NOWALL, glass[i]))
        FACES[rid] = (fv, faces)
        OPS[rid] = {o["id"]: o for o in plan.openings(room_id=rid)}
        xs = [p[0] for p in fv]
        ys = [p[1] for p in fv]
        IB[rid] = (min(xs) + FT, min(ys) + FT, max(xs) - FT, max(ys) - FT)
    if NOWALL:
        kit.log("没有墙的房间边（不做饰面）：%s" % NOWALL)


def face_ops(rid, a, b, n):
    """这面墙上的本房间洞口：[(id, s, 宽, 高, 窗台, 形状, 原洞口, 被截)]。"""
    rot, t = face_frame(n)
    pa, pb = (a, b) if (b[0] - a[0]) * t[0] + (b[1] - a[1]) * t[1] > 0 else (b, a)
    L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    out = []
    for oid, o in OPS[rid].items():
        cx, cy = o["center"][0], o["center"][1]
        perp = (cx - pa[0]) * n[0] + (cy - pa[1]) * n[1]
        if abs(perp) > 0.45:
            continue
        s = (cx - pa[0]) * t[0] + (cy - pa[1]) * t[1]
        if s < 0 or s > L:
            continue
        w = float(o["width"])
        s0, s1 = max(0.03, s - w / 2), min(L - 0.03, s + w / 2)
        clipped = (s0 > s - w / 2 + 1e-6) or (s1 < s + w / 2 - 1e-6)
        if s1 - s0 < 0.2:
            continue
        shape = o.get("shape") or ("arch" if o["kind"] == "arch" else "rect")
        if clipped:
            shape = "rect"
        out.append((oid, (s0 + s1) / 2, s1 - s0, float(o["height"]), float(o.get("sill") or 0.0), shape, o, clipped))
    return pa, pb, L, rot, t, sorted(out, key=lambda q: q[1])


def glass_spans(a, b, pa, L, t, gl):
    """玻璃墙在这面上的区间（换到 pa 起算的 s）。"""
    out = []
    flip = (pa[0] - a[0]) ** 2 + (pa[1] - a[1]) ** 2 > 1e-8
    Lab = math.hypot(b[0] - a[0], b[1] - a[1])
    for (s0, s1) in gl:
        if flip:
            s0, s1 = Lab - s1, Lab - s0
        out.append((s0 * L / Lab - 0.02, s1 * L / Lab + 0.02))
    return out


def room_center(rid):
    return plan.polygon_centroid(FACES[rid][0])


def _inset(poly, d):
    n = len(poly)
    lines = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nn = (-u[1], u[0])
        lines.append(((a[0] + nn[0] * d, a[1] + nn[1] * d), u))
    out = []
    for i in range(n):
        l0, l1 = lines[i - 1], lines[i]
        out.append(_isect(l0[0], l0[1], l1[0], l1[1]) or l1[0])
    return out


# ------------------------------------------------------------------ 公共：地面、饰面、吊顶、线脚、门套
WALL_MAT = {}
FLOOR_MAT = {"F2_GATE": "白大理石", "F2_FRONT_W": "木地板_浅", "F2_FRONT_E": "木地板_浅", "F2_PIANO": "木地板_浅",
             "F2_ART": "环氧地坪", "F2_TSW": "橡胶软垫", "F2_CORR_W": "木地板_浅", "F2_STAIR_W": "防滑石材",
             "F2_WC": "防滑地砖", "F2_STORE": "环氧地坪灰", "F2_CRAFT": "软木"}
FLOOR_LABEL = {"F2_GATE": "白色大理石地面", "F2_FRONT_W": "橡木地板", "F2_FRONT_E": "橡木地板", "F2_PIANO": "橡木地板",
               "F2_ART": "耐污环氧地坪", "F2_TSW": "橡胶软垫地面", "F2_CORR_W": "橡木地板",
               "F2_STAIR_W": "防滑石材平台", "F2_WC": "防滑瓷砖地面", "F2_STORE": "环氧地坪", "F2_CRAFT": "软木地面"}


def fmat(r):
    k = FLOOR_MAT[r]
    return k if k in TEX_OK else PAL[k]


def floors():
    for r in ROOMS:
        fv = FACES[r][0]
        if r == "F2_STAIR_W":
            # 西楼梯塔：二层落脚平台 = 结构板（扇形梯井 30°–170° 以外）；最后一步踏步 20°–30° 顶 4.95 归 SHELL_A
            fl = annulus("F2L_地面_F2_STAIR_W", STAIR_W_C, 1.05, 2.2 - 0.005, 170.0, 380.0, F - 0.03, F, PAL["防滑石材"], 64)
            th = kit.box((0.62, 1.3, 0.03), (-24.33, 12.0, F - 0.03), None, PAL["防滑石材"], "F2L_门槛_OF2_158",
                         anchor="bottom")
            kit.tag(th, role="floor", room=r, label_zh="防火门门槛石")
        elif r == "F2_TSW":
            fl = kit.polygon_floor(fv, F, 0.03, mat=fmat(r), name="F2L_地面_" + r,
                                   holes=[circle(SLIDE_HOLE_C, SLIDE_HOLE_R, 40)])
        else:
            fl = kit.polygon_floor(fv, F, 0.03, mat=fmat(r), name="F2L_地面_" + r)
        kit.tag(fl, role="floor", room=r, level="F2", collide=True, label_zh=FLOOR_LABEL[r],
                x_finish=plan.room(r)["floor_finish"])
    # 本块两侧都归自己的门洞：铺过墙厚
    for oid, rid in (("OF2_161", "F2_GATE"), ("OF2_163", "F2_GATE"), ("OF2_148", "F2_ART"), ("OF2_149", "F2_TSW")):
        o = plan.opening(oid)
        cx, cy = o["center"][0], o["center"][1]
        w = float(o["width"])
        horiz = abs(math.sin(math.radians(o["angle_deg"]))) < 0.5
        sx, sy = (w, 0.62) if horiz else (0.62, w)
        m = "白大理石" if rid == "F2_GATE" else PAL["防滑石材"]
        th = kit.box((sx, sy, 0.03), (cx, cy, F - 0.03), None, m, "F2L_门槛_" + oid, anchor="bottom")
        kit.tag(th, role="floor", room=rid, label_zh="门槛石")


def grout(r, step, mname, label, z=F + 0.0006, w=0.004):
    x0, y0, x1, y1 = IB[r]
    bx = []
    x = x0 + step
    while x < x1 - 0.05:
        bx.append((x, (y0 + y1) / 2, z, w, y1 - y0, 0.0012, 0))
        x += step
    y = y0 + step
    while y < y1 - 0.05:
        bx.append(((x0 + x1) / 2, y, z, x1 - x0, w, 0.0012, 0))
        y += step
    o = cuboids("F2L_缝_" + r, bx, PAL[mname])
    kit.tag(o, role="floor", room=r, label_zh=label)
    return o


def ceilings():
    for r in ROOMS:
        fv = FACES[r][0]
        if r == "F2_STAIR_W":
            c = annulus("F2L_吊顶_" + r, STAIR_W_C, 1.07, 2.195, 0.0, 360.0, C, C + 0.02, PAL["吊顶白"], 64)
        else:
            holes = None
            if r == "F2_GATE":
                holes = [circle(GATE_STAIR_C, 1.56, 48)]
            elif r == "F2_PIANO":
                x0, y0, x1, y1 = ROOFLIGHT
                holes = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]
            c = kit.polygon_floor(fv, C + 0.02, 0.02, mat=PAL["吊顶白"], name="F2L_吊顶_" + r, holes=holes)
        kit.tag(c, role="ceiling", room=r, level="F2")


def medallion(x, y, room, r=0.45):
    o = kit.lathe([(0, 0), (r, 0), (r * 0.92, -0.025), (r * 0.6, -0.035), (r * 0.25, -0.05), (0, -0.055)], 32,
                  (x, y, C), None, PAL["吊顶白"], "F2L_灯盘_" + room)
    tg(o, room, "吊顶灯盘", role="ceiling")


def wall_finishes(skip=()):
    for r in ROOMS:
        if r in skip:
            continue
        m = WALL_MAT[r]
        for fn, a, b, n, nowall, gl in FACES[r][1]:
            if nowall:
                continue
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            if L < 0.15:
                continue
            gs = glass_spans(a, b, pa, L, t, gl)
            segs = free_intervals(L, [], 0.0, extra=gs) if gs else [(0.0, L)]
            for k, (s0, s1) in enumerate(segs):
                p0 = P(pa, t, n, s0, FT / 2)
                p1 = P(pa, t, n, s1, FT / 2)
                opl = [dict(offset=s - s0, width=w, height=h, sill_wall=sl, shape=("arch" if sh == "arch" else "rect"))
                       for (_, s, w, h, sl, sh, _o, _c) in ops if s0 < s < s1]
                try:
                    o = kit.wall(p0, p1, F, C, FT, opl, mat=m, name="F2L_墙饰面_%s_%s_%d" % (r, fn, k),
                                 extend=(0.01 if s0 < 0.01 else 0, 0.01 if s1 > L - 0.01 else 0))
                except Exception as e:      # noqa: BLE001
                    kit.warn("墙饰面 %s %s 没建成：%s" % (r, fn, e))
                    continue
                kit.tag(o, role="wall", room=r, level="F2", x_finish="墙面饰面 0.02")


def crowns_skirtings(no_skirt=(), no_crown=()):
    for r in ROOMS:
        fv = FACES[r][0]
        cx, cy = room_center(r)
        if r not in no_crown:
            path = _inset(fv, FT)
            cr = parts.crown([(p[0], p[1], C) for p in path] + [(path[0][0], path[0][1], C)], center=(cx, cy),
                             name="F2L_顶角线_" + r, room=r)
            kit.tag(cr, float_ok=True)
        if r in no_skirt:
            continue
        for fn, a, b, n, nowall, gl in FACES[r][1]:
            if nowall:
                continue
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            gs = glass_spans(a, b, pa, L, t, gl)
            off = FT + (0.012 if r == "F2_CORR_W" or (r == "F2_ART" and n[0] >= -0.9) else 0.0)
            for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 0.05, extra=gs):
                q0 = P(pa, t, n, s0, off)
                q1 = P(pa, t, n, s1, off)
                sk = parts.skirting([(q0[0], q0[1], F), (q1[0], q1[1], F)], center=(cx, cy),
                                    name="F2L_踢脚_%s_%s" % (r, fn), room=r)
                kit.tag(sk, float_ok=True)


def trims(skip_ops=("OF2_157",)):
    """只做门洞、拱洞的装饰门套（窗套、玻璃墙归 SHELL_B）。"""
    for r in ROOMS:
        if r == "F2_STAIR_W":
            continue
        for fn, a, b, n, nowall, gl in FACES[r][1]:
            if nowall:
                continue
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for (oid, s, w, h, sl, sh, o, clipped) in ops:
                if clipped or sl > 0.05 or oid in skip_ops:
                    continue
                p = P(pa, t, n, s, FT)
                cs = parts.casing(w, h, arch=(sh == "arch"), wall_t=0.24, both_sides=False,
                                  loc=(p[0], p[1], F), rot_deg=rot, name="F2L_门套_%s_%s" % (r, oid), room=r)
                kit.tag(cs, float_ok=True, label_zh="装饰门套")


def wainscots(r, h=0.9, panel_w=0.6, label="护墙板", m=None):
    kw = {} if m is None else {"mat_name": m}
    for fn, a, b, n, nowall, gl in FACES[r][1]:
        if nowall:
            continue
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        gs = glass_spans(a, b, pa, L, t, gl)
        for s0, s1 in free_intervals(L, ops, 0.1, cond=lambda q: q[4] < h + 0.02, extra=gs):
            q = P(pa, t, n, s0, FT)
            ws = parts.wainscot(s1 - s0, h, panel_w=panel_w, loc=(q[0], q[1], F), rot_deg=rot,
                                name="F2L_护墙板_%s_%s" % (r, fn), room=r, **kw)
            kit.tag(ws, float_ok=True, label_zh=label)
        for (oid, s, w, hh, sl, sh, o, cl) in ops:
            if 0.3 < sl < h + 0.02:
                q = P(pa, t, n, s - w / 2 - 0.02, FT)
                ws = parts.wainscot(w + 0.04, sl - 0.04, panel_w=w / 2 + 0.02, loc=(q[0], q[1], F), rot_deg=rot,
                                    name="F2L_窗下护墙板_%s" % oid, room=r, **kw)
                kit.tag(ws, float_ok=True, label_zh=label)


def curtains(r, oid, m, label):
    for fn, a, b, n, nowall, gl in FACES[r][1]:
        if nowall:
            continue
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for (o_id, s, w, h, sl, sh, o, cl) in ops:
            if o_id != oid:
                continue
            top = min(F + sl + h + 0.18, C - 0.12)
            off = FT + 0.13
            q = P(pa, t, n, s, off)
            rod = kit.cylinder(0.014, w + 1.0, (q[0] - t[0] * (w / 2 + 0.5), q[1] - t[1] * (w / 2 + 0.5), top),
                               (0, 90, rot), PAL["黄铜"], "F2L_帘杆_" + oid, segments=10)
            tg(rod, r, "窗帘杆", role="wall_mounted")
            pw = 0.45
            for sg in (-1, 1):
                sc = s + sg * (w / 2 + pw / 2 - 0.05)
                vs, fs = [], []
                nx = 18
                for i in range(nx + 1):
                    u = i / nx
                    ss = sc - pw / 2 + pw * u
                    wave = 0.05 * math.sin(u * math.pi * 9)
                    pt = P(pa, t, n, ss, off + wave)
                    vs.append((pt[0], pt[1], F + 0.015))
                    vs.append((pt[0], pt[1], top - 0.03))
                for i in range(nx):
                    fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
                cu = mk_mesh("F2L_窗帘_%s_%d" % (oid, sg), vs, fs, m)
                tg(cu, r, label, role="wall_mounted")


# ------------------------------------------------------------------ 共用小件（源物体 + 链接复制）
SRC = {}


def _hide_src(o):
    o.location.z -= 50
    return o


def D(key, loc, rot=0, room=None, label=None, **kw):
    o = kit.dup(SRC[key], (loc[0], loc[1], loc[2]), rot)
    return tg(o, room, label, **kw)


def build_sources():
    # 吊灯：黄铜杆 + 乳白玻璃罩（原点 = 吊顶面，往下挂 0.9）
    rod = kit.cylinder(0.008, 0.75, (0, 0, -0.75), None, PAL["黄铜"], "杆", segments=8)
    cup = kit.cylinder(0.06, 0.03, (0, 0, -0.03), None, PAL["黄铜"], "吸顶盘", segments=16)
    sh = kit.lathe([(0.0, -0.98), (0.12, -0.95), (0.19, -0.86), (0.2, -0.80), (0.05, -0.75), (0.0, -0.75)], 24,
                   (0, 0, 0), None, PAL["灯罩"], "罩")
    SRC["吊灯"] = _hide_src(join([rod, cup, sh], "F2L_src_吊灯"))
    # 壁灯（原点 = 墙面，朝 -Y 伸出）
    pl = kit.cylinder(0.05, 0.012, (0, 0, 0), (90, 0, 0), PAL["黄铜"], "壁灯底", segments=16)
    arm = kit.box((0.015, 0.16, 0.015), (0, -0.08, 0.0), None, PAL["黄铜"], "壁灯臂")
    s2 = kit.lathe([(0.07, 0.0), (0.045, 0.12)], 16, (0, -0.16, 0.0), None, PAL["灯罩"], "壁灯罩")
    SRC["壁灯"] = _hide_src(join([pl, arm, s2], "F2L_src_壁灯"))
    # 吸顶平板灯（原点 = 吊顶面）
    SRC["平板灯"] = _hide_src(join([kit.box((0.6, 0.6, 0.03), (0, 0, -0.03), None, PAL["白漆木"], "灯框"),
                                    kit.box((0.56, 0.56, 0.004), (0, 0, -0.034), None, PAL["灯泡"], "发光面")],
                                   "F2L_src_平板灯"))
    # 书（一本，竖放，原点底面中心）
    SRC["绘本"] = None
    # 相框（挂墙，原点 = 墙面底边中点，朝 -Y）
    for key, w, h, fm in (("框大", 0.7, 0.55, "相框金"), ("框中", 0.5, 0.4, "相框白"), ("框小", 0.32, 0.42, "相框黑")):
        fr = kit.beveled_box((w, 0.03, h), (0, -0.015, 0), None, PAL[fm], "框", anchor="bottom", width=0.004)
        mt = kit.box((w - 0.08, 0.004, h - 0.08), (0, -0.031, 0.04), None, PAL["纸白"], "卡纸", anchor="bottom")
        SRC[key] = _hide_src(join([fr, mt], "F2L_src_" + key))
    # 盆栽（陶盆 + 一丛宽叶）
    pot = kit.lathe([(0, 0), (0.16, 0), (0.21, 0.36), (0.22, 0.38), (0.0, 0.38)], 40, (0, 0, 0), None,
                    PAL["陶瓷白"], "盆")
    vs, fs = [], []
    rnd = random.Random(3)
    for i in range(22):
        a = rnd.uniform(0, 2 * math.pi)
        el = rnd.uniform(35, 75)
        L = rnd.uniform(0.35, 0.65)
        w = L * 0.32
        ca, sa = math.cos(a), math.sin(a)
        b = len(vs)
        for k in range(5):
            u = k / 4
            r_ = L * u * math.cos(math.radians(el))
            z = 0.36 + L * u * math.sin(math.radians(el)) - 0.25 * L * u * u
            hw = w * math.sin(math.pi * min(0.95, max(0.05, u))) * 0.5
            cx, cy = r_ * ca, r_ * sa
            vs.append((cx - sa * hw, cy + ca * hw, z + 0.02 * u))
            vs.append((cx + sa * hw, cy - ca * hw, z + 0.02 * u))
        for k in range(4):
            fs.append((b + 2 * k, b + 2 * k + 1, b + 2 * k + 3, b + 2 * k + 2))
    lv = mk_mesh("叶丛", vs, fs, PAL["叶绿"])
    SRC["绿植"] = _hide_src(join([pot, lv], "F2L_src_绿植"))
    # 儿童小凳（原点底面中心）
    legs = []
    for dx in (-0.13, 0.13):
        for dy in (-0.13, 0.13):
            legs.append(kit.cylinder(0.018, 0.32, (dx, dy, 0), None, PAL["橡木家具"], "凳腿", segments=8))
    seat = kit.beveled_box((0.34, 0.34, 0.03), (0, 0, 0.32), None, PAL["橡木家具"], "凳面", anchor="bottom",
                           width=0.008)
    SRC["小凳"] = _hide_src(join(legs + [seat], "F2L_src_小凳"))
    # 高凳（画室，原点底面中心）
    legs = []
    for dx in (-0.15, 0.15):
        for dy in (-0.15, 0.15):
            legs.append(kit.cylinder(0.018, 0.6, (dx, dy, 0), None, PAL["橡木家具"], "凳腿", segments=8))
    seat = kit.cylinder(0.19, 0.035, (0, 0, 0.6), None, PAL["橡木家具"], "凳面", segments=40)
    ring = kit.box((0.32, 0.02, 0.02), (0, 0, 0.25), None, PAL["橡木家具"], "脚踏")
    SRC["高凳"] = _hide_src(join(legs + [seat, ring], "F2L_src_高凳"))
    # 颜料罐（原点底面中心；每种颜色一个源）
    for k in ("红", "橙", "黄", "绿", "蓝", "紫", "粉", "白"):
        jar = kit.cylinder(0.045, 0.1, (0, 0, 0), None, PAL["彩" + k], "罐", segments=14)
        lid = kit.cylinder(0.047, 0.02, (0, 0, 0.1), None, PAL["彩白"], "盖", segments=14)
        SRC["颜料" + k] = _hide_src(join([jar, lid], "F2L_src_颜料" + k))
    # 笔筒 + 画笔
    cup = kit.cylinder(0.05, 0.12, (0, 0, 0), None, PAL["陶瓷白"], "笔筒", segments=14, cap=True)
    brushes = []
    rnd = random.Random(5)
    for i in range(7):
        a = i * 0.9
        x, y = 0.025 * math.cos(a), 0.025 * math.sin(a)
        b = kit.cylinder(0.004, 0.26, (x, y, 0.02), (rnd.uniform(-8, 8), rnd.uniform(-8, 8), 0), PAL["橡木家具"], "笔杆",
                         segments=5)
        tip = kit.cylinder(0.006, 0.03, (x * 1.4, y * 1.4, 0.28), None,
                           PAL["彩" + ("红", "蓝", "黄", "绿", "黑", "紫", "橙")[i]], "笔头", segments=5, r_top=0.002)
        brushes += [b, tip]
    SRC["笔筒"] = _hide_src(join([cup] + brushes, "F2L_src_笔筒"))
    # 积木小砖（2×4，原点底面中心；每色一个源）
    for k in ("红", "黄", "蓝", "绿", "白", "橙"):
        body = kit.box((0.032, 0.016, 0.0096), (0, 0, 0), None, PAL["彩" + k], "砖", anchor="bottom")
        studs = [kit.cylinder(0.0024, 0.0017, (-0.012 + 0.008 * i, -0.004 + 0.008 * j, 0.0096), None, PAL["彩" + k],
                              "凸点", segments=6) for i in range(4) for j in range(2)]
        SRC["砖" + k] = _hide_src(join([body] + studs, "F2L_src_砖" + k))
    # 纸箱（原点底面中心；三种大小）
    for key, (sx, sy, sz) in (("箱大", (0.6, 0.45, 0.45)), ("箱中", (0.45, 0.35, 0.35)), ("箱小", (0.35, 0.28, 0.25))):
        bx = kit.beveled_box((sx, sy, sz), (0, 0, 0), None, PAL["纸箱"], "箱", anchor="bottom", width=0.006)
        tp = kit.box((0.06, sy + 0.004, 0.002), (0, 0, sz), None, PAL["胶带"], "胶带", anchor="bottom")
        SRC[key] = _hide_src(join([bx, tp], "F2L_src_" + key))
    # 收纳箱（带盖塑料箱）
    for key, mk in (("收纳白", "收纳箱白"), ("收纳蓝", "收纳箱蓝")):
        bx = kit.beveled_box((0.55, 0.38, 0.3), (0, 0, 0), None, PAL[mk], "箱", anchor="bottom", width=0.015)
        lid = kit.beveled_box((0.58, 0.41, 0.03), (0, 0, 0.3), None, PAL[mk], "盖", anchor="bottom", width=0.01)
        SRC[key] = _hide_src(join([bx, lid], "F2L_src_" + key))
    # 第二遍：路易十六式听琴椅（白漆框、凹槽锥腿、椭圆靠背、淡蓝灰丝绒软垫；原点底面中心，正面朝 -Y）
    wf, fab = pm("路易白框", "#F4F1EA", 0.35, coat=0.3), pm("路易丝绒", "#C3CFD9", 0.9)
    leg_p = [(0, 0), (0.016, 0), (0.019, 0.04), (0.024, 0.3), (0.028, 0.34), (0.03, 0.4), (0.0, 0.4)]
    ps = []
    for dx in (-0.21, 0.21):
        for dy in (-0.19, 0.19):
            ps.append(kit.lathe(leg_p, 12, (dx, dy, 0), None, wf, "椅腿"))
    ps.append(kit.beveled_box((0.5, 0.46, 0.06), (0, 0, 0.4), None, wf, "座框", anchor="bottom", width=0.012))
    ps.append(kit.beveled_box((0.46, 0.42, 0.07), (0, -0.01, 0.45), None, fab, "座垫", anchor="bottom", width=0.03))
    for dx in (-0.2, 0.2):
        ps.append(kit.cylinder(0.022, 0.5, (dx, 0.2, 0.46), (-6, 0, 0), wf, "后腿柱", segments=10))
    ov = kit.cylinder(0.2, 0.035, (0, 0.23, 0.76), (90 - 6, 0, 0), wf, "椭圆靠背框", segments=28)
    ps.append(ov)
    ib = kit.cylinder(0.165, 0.02, (0, 0.205, 0.76), (90 - 6, 0, 0), fab, "靠背软包", segments=28)
    ps.append(ib)
    ch = join(ps, "F2L_src_路易椅")
    # 靠背压成竖椭圆（宽 0.4、高 0.5）：只拉靠背那段的 z
    for v in ch.data.vertices:
        if v.co.z > 0.55 and v.co.y > 0.12:
            v.co.z = 0.76 + (v.co.z - 0.76) * 1.25
    ch.data.update()
    SRC["路易椅"] = _hide_src(ch)
    # 路易十六式小长沙发（宽 1.4）
    ps = []
    for dx in (-0.64, 0.0, 0.64):
        for dy in (-0.24, 0.24):
            ps.append(kit.lathe(leg_p, 12, (dx, dy, 0), None, wf, "沙发腿"))
    ps.append(kit.beveled_box((1.4, 0.6, 0.07), (0, 0, 0.38), None, wf, "沙发座框", anchor="bottom", width=0.012))
    ps.append(kit.beveled_box((1.34, 0.55, 0.1), (0, -0.01, 0.44), None, fab, "沙发座垫", anchor="bottom",
                              width=0.04))
    ps.append(kit.beveled_box((1.4, 0.06, 0.5), (0, 0.27, 0.48), None, wf, "沙发靠背框", anchor="bottom", width=0.015))
    ps.append(kit.beveled_box((1.26, 0.04, 0.38), (0, 0.235, 0.53), None, fab, "沙发靠背软包", anchor="bottom",
                              width=0.015))
    for dx in (-0.68, 0.68):
        ps.append(kit.beveled_box((0.06, 0.5, 0.24), (dx, 0.0, 0.45), None, wf, "沙发扶手", anchor="bottom",
                                  width=0.012))
        ps.append(kit.beveled_box((0.07, 0.42, 0.05), (dx, -0.02, 0.69), None, fab, "扶手软垫", anchor="bottom",
                                  width=0.02))
    for dx in (-0.4, 0.4):
        ps.append(kit.beveled_box((0.38, 0.14, 0.34), (dx, 0.15, 0.54), (-12, 0, 0), PAL["软垫米"], "靠枕",
                                  anchor="bottom", width=0.05))
    SRC["长沙发"] = _hide_src(join(ps, "F2L_src_长沙发"))
    # 一大瓶花：白瓷高瓶 + 绣球花团、玫瑰、叶子（原点瓶底）
    ps = [kit.lathe([(0, 0), (0.12, 0), (0.17, 0.12), (0.16, 0.34), (0.09, 0.5), (0.1, 0.56), (0.0, 0.56)], 28, (0, 0, 0),
                    None, PAL["陶瓷白"], "高瓶")]
    rnd = random.Random(17)
    for i in range(26):
        a = i * 2.399
        rr = 0.05 + 0.26 * math.sqrt(i / 26)
        x, y = rr * math.cos(a), rr * math.sin(a)
        zt = 0.95 + 0.25 * (1 - rr / 0.31) + rnd.uniform(-0.04, 0.04)
        ps.append(kit.cylinder(0.004, zt - 0.5, (x * 0.25, y * 0.25, 0.5), (y * 40, -x * 40, 0), PAL["叶绿"], "茎",
                               segments=5))
        col = ("软垫粉", "纸白", "彩粉", "地毯蓝", "软垫粉")[i % 5]
        big = i % 3 == 0
        ps.append(kit.lathe([(0, 0), ((0.08 if big else 0.045), 0.02), ((0.09 if big else 0.05), 0.06),
                             ((0.06 if big else 0.035), 0.1), (0, 0.11)], 10, (x, y, zt - 0.04), None, PAL[col], "花团"))
    for i in range(14):
        a = i * 0.9
        ps.append(kit.box((0.16, 0.06, 0.004), (0.2 * math.cos(a), 0.2 * math.sin(a), 0.78), (0, -30, math.degrees(a)),
                          PAL["叶绿"], "叶"))
    SRC["大瓶花"] = _hide_src(join(ps, "F2L_src_大瓶花"))
    # 马桶隔间门把手 / 占用指示
    SRC["指示"] = _hide_src(join([kit.box((0.08, 0.012, 0.03), (0, 0, 0), None, PAL["不锈钢"], "锁"),
                                  kit.box((0.03, 0.014, 0.012), (0, 0, 0.0), None, PAL["绿灯"], "绿")],
                                 "F2L_src_指示"))


def books_row(x0, y0, z, dirdeg, length, room, name, depth=0.2, hmin=0.18, hmax=0.27, seed=1, pal="书"):
    rnd = random.Random(seed)
    groups = {}
    s = 0.0
    c, sn = math.cos(math.radians(dirdeg)), math.sin(math.radians(dirdeg))
    while s < length - 0.03:
        th = rnd.uniform(0.012, 0.04)
        h = rnd.uniform(hmin, hmax)
        k = rnd.randrange(8)
        cx, cy = x0 + c * (s + th / 2), y0 + sn * (s + th / 2)
        groups.setdefault(k, []).append((cx, cy, z + h / 2, th, depth, h, dirdeg))
        s += th + 0.002
    for k, bx in groups.items():
        o = cuboids("%s_%d" % (name, k), bx, PAL["%s%d" % (pal, k)])
        tg(o, room, "书")


def music_cabinet(room, xa, xb, yface):
    """乐谱柜：白漆书柜贴北墙（墙面 yface），5 层，摆琴谱、书和几本平放的谱集。"""
    d, H = 0.38, 2.2
    yc = yface - d / 2
    cx, W = (xa + xb) / 2, xb - xa
    bx = [(cx, yc, F + 0.05, W, d, 0.1, 0), (cx, yc, F + H - 0.02, W + 0.06, d + 0.03, 0.04, 0),
          (cx, yface - 0.008, F + H / 2, W, 0.016, H, 0)]
    for x in (xa + 0.015, xb - 0.015, cx):
        bx.append((x, yc, F + H / 2, 0.03, d, H, 0))
    levels = [0.1, 0.52, 0.94, 1.36, 1.78]
    for z in levels[1:]:
        bx.append((cx, yc, F + z, W, d, 0.022, 0))
    tg(cuboids("F2L_乐谱柜", bx, PAL["白漆木"]), room, "乐谱柜（琴谱和书）", clickable=True, float_ok=False)
    for k, z in enumerate(levels):
        zz = F + z + (0.011 if k else 0.05)
        for half, (s0, s1) in enumerate(((xa + 0.04, cx - 0.03), (cx + 0.03, xb - 0.04))):
            if (k + half) % 3 == 2:      # 有的格放平放的谱集一摞
                pile = [((s0 + s1) / 2, yc, zz + 0.015 + 0.03 * j, 0.32, 0.25, 0.028, 4 * j) for j in range(4)]
                tg(cuboids("F2L_谱集摞_%d_%d" % (k, half), pile, PAL["书%d" % ((k + half) % 8)]), room, "谱集")
                continue
            books_row(s0, yc, zz, 0.0, s1 - s0 - 0.05, room, "F2L_乐谱书_%d_%d" % (k, half), depth=0.26,
                      hmin=0.24, hmax=0.33, seed=60 + k * 2 + half)


def oil_painting(room, key, fn, wall_pt, phi, w, z0):
    """墙上油画：真图做画布（贴图 0–1 铺满），外加描金画框和画灯。phi = 画面朝向。"""
    path = os.path.join(ROOT, "blender", "out", "F2L_tex", fn)
    img = bpy.data.images.load(path, check_existing=True)
    h = w * img.size[1] / max(1, img.size[0])
    m = bpy.data.materials.new("F2L_油画_" + key)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.55
    n = (math.cos(math.radians(phi)), math.sin(math.radians(phi)))
    u = (-n[1], n[0])
    off = FT + 0.045
    c = (wall_pt[0] + n[0] * off, wall_pt[1] + n[1] * off)
    vs = [(c[0] + u[0] * s * w / 2, c[1] + u[1] * s * w / 2, z0 + t * h) for (s, t) in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
    me = bpy.data.meshes.new("F2L_油画布_" + key)
    me.from_pydata(vs, [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for li, (uu, vv) in zip(range(4), ((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[li].uv = (uu, vv)
    me.materials.append(m)
    o = bpy.data.objects.new("F2L_油画布_" + key, me)
    ROOT_COLL.objects.link(o)
    tg(o, room, "油画《%s》（莫奈，公有领域）" % key, role="wall_mounted", clickable=True, x_atlas=key)
    fw, fd = 0.09, 0.07
    yaw = phi + 90
    cz = z0 + h / 2
    bx = []
    for s in (-1, 1):
        p = (c[0] + u[0] * s * (w / 2 + fw / 2) - n[0] * 0.01, c[1] + u[1] * s * (w / 2 + fw / 2) - n[1] * 0.01)
        bx.append((p[0], p[1], cz, fw, fd, h + 2 * fw, yaw))
        q = (c[0] - n[0] * 0.01, c[1] - n[1] * 0.01)
        bx.append((q[0], q[1], cz + s * (h / 2 + fw / 2), w + 2 * fw, fd, fw, yaw))
    fr = cuboids("F2L_油画框_" + key, bx, PAL["相框金"])
    kit.bevel(fr, 0.012, 2)
    tg(fr, room, "描金画框", role="wall_mounted")
    lamp = kit.cylinder(0.018, w * 0.6, (c[0] + n[0] * 0.12 - u[0] * w * 0.3, c[1] + n[1] * 0.12 - u[1] * w * 0.3,
                                         z0 + h + fw + 0.12), (0, 90, yaw), PAL["黄铜"], "F2L_画灯_" + key, segments=10)
    lx, ly, lz = c[0] + n[0] * 0.12, c[1] + n[1] * 0.12, z0 + h + fw + 0.12
    wx, wy = c[0] - n[0] * 0.125, c[1] - n[1] * 0.125
    lamp = join([lamp, kit.box((0.09, 0.012, 0.07), (wx, wy, lz + 0.03), (0, 0, yaw), PAL["黄铜"], "座"),
                 tube("臂", [(wx, wy, lz + 0.03), (c[0], c[1], lz + 0.07), (lx, ly, lz)], 0.008, "黄铜", 6)], lamp.name)
    tg(lamp, room, "画灯", role="wall_mounted")
    kit.light("spot", (c[0] + n[0] * 0.35, c[1] + n[1] * 0.35, z0 + h + 0.3), 30, 2800, size=0.03, spot_deg=55,
              target=(c[0], c[1], cz), name="F2L_油画灯光_" + key, room=room)


IMG_MAT = {}


def img_plane(name, rel, c, u, v, w, h, room, label, atlas=None):
    """贴图平面：c 中心，u 横轴（画面从左到右）、v 竖轴（从下到上），图铺满（UV 0–1）。高精版每张图一个材质。"""
    if rel not in IMG_MAT:
        img = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", rel), check_existing=True)
        m = bpy.data.materials.new("F2L_图_" + os.path.basename(rel))
        bs = m.node_tree.nodes.get("Principled BSDF")
        tx = m.node_tree.nodes.new("ShaderNodeTexImage")
        tx.image = img
        m.node_tree.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.85
        IMG_MAT[rel] = m
    vs = [tuple(c[i] + su * w / 2 * u[i] + sv * h / 2 * v[i] for i in range(3))
          for (su, sv) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    me = bpy.data.meshes.new("F2L_" + name)
    me.from_pydata(vs, [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for li, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[li].uv = q
    me.materials.append(IMG_MAT[rel])
    o = bpy.data.objects.new("F2L_" + name, me)
    ROOT_COLL.objects.link(o)
    tg(o, room, label, role="wall_mounted", x_atlas=atlas)
    return o


BOOKS = {}
BOOK_KEYS = ("动物", "星星", "城堡", "花", "海")


def _books_meta():
    if not BOOKS:
        BOOKS.update(json.load(open(os.path.join(ROOT, "blender", "out", "F2L_tex", "books", "books.json"),
                                    encoding="utf-8")))
    return BOOKS


def picture_book(name, base, rot, t, w, h, theme, flip, room, label="绘本（插图封面）"):
    """v4b：一本绘本。base = 书底边中心，rot = Euler XYZ（弧度）；本地 +x 是封面朝向、+y 横向、+z 书高。
    书身一块（书脊色），封面一张贴图平面（高精用 books/cover_*.png，网页版走图集 book_<主题>）；flip = 封面左右翻。"""
    from mathutils import Euler, Vector
    R = Euler(rot, "XYZ").to_matrix()
    B = Vector(base)
    vs = [tuple(B + R @ Vector((sx * t / 2, sy * w / 2, z))) for z in (0.0, h)
          for (sx, sy) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    body = mk_mesh(name + "_书身", vs, fs, PAL["绘本脊_" + theme])
    tg(body, room, label)
    c = tuple(B + R @ Vector((t / 2 + 0.0008, 0, h / 2)))
    cv = img_plane(name[4:] + "_封面", _books_meta()["book_" + theme]["file"], c, tuple(R @ Vector((0, 1, 0))),
                   tuple(R @ Vector((0, 0, 1))), w - 0.004, h - 0.004, room, label, atlas="book_" + theme)
    if flip:
        for lp in cv.data.uv_layers["UVMap"].data:
            lp.uv = (1.0 - lp.uv[0], lp.uv[1])
    return body, cv


def book_stack(name, cx, cy, z0, books, room, rnd, jit=14, turn=0.3):
    """平放的一摞绘本（封面朝上），books = [(t, w, h)]，每本转一点角度（jit 度；turn 是横过来放的概率）。"""
    z = z0
    for i, (t, w, h) in enumerate(books):
        yaw = rnd.uniform(-jit, jit) + (90 if rnd.random() < turn else 0)
        Rz = math.radians(yaw)
        bx, by = cx + h / 2 * math.cos(Rz), cy + h / 2 * math.sin(Rz)
        picture_book("%s_%d" % (name, i), (bx, by, z + t / 2), (0.0, -math.pi / 2, Rz), t, w, h,
                     rnd.choice(BOOK_KEYS), rnd.random() < 0.5, room, "绘本（平放）")
        z += t


def fabric_mat(key):
    """v4b：豆袋布面。高精：布纹图（books/fabric_*.png）每个面铺一遍 + 凹凸 + 绒感；网页版换图集 布_黄 / 布_绿。"""
    if key in PAL:
        return PAL[key]
    img = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", _books_meta()[key]["file"]),
                               check_existing=True)
    m = bpy.data.materials.new("F2L_" + key)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.7
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(tx.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["Roughness"].default_value = 0.92
    if "Sheen Weight" in bs.inputs:
        bs.inputs["Sheen Weight"].default_value = 0.6
    PAL[key] = m
    return m


SCONCE_FIX = []


def quad(p, u, v, w, h, rot_deg):
    """墙面上的小方片（胶带）：p 中心，在 u-v 平面里转 rot_deg。"""
    t = math.radians(rot_deg)
    a = tuple(math.cos(t) * u[i] + math.sin(t) * v[i] for i in range(3))
    b = tuple(-math.sin(t) * u[i] + math.cos(t) * v[i] for i in range(3))
    return [tuple(p[i] + su * w / 2 * a[i] + sv * h / 2 * b[i] for i in range(3))
            for (su, sv) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def apply_atlas(coll, img_name):
    """网页版：两幅莫奈 + 孩子画都换成同一张图集材质，UV 换到图集里自己那一格。"""
    kj = json.load(open(os.path.join(ROOT, "blender", "out", "F2L_tex", "kids", "kids.json"), encoding="utf-8"))
    rects, S = kj["atlas_rects_px"], float(kj["atlas_size"])
    img = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", img_name), check_existing=True)
    m = bpy.data.materials.get("F2L_图集") or bpy.data.materials.new("F2L_图集")
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None) or nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    if not bs.inputs["Base Color"].is_linked:
        nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.8
    n = 0
    for o in kit._objs(coll):
        key = o.get("x_atlas")
        if o.type != "MESH" or not key or key not in rects:
            continue
        x0, y0, w, h = rects[key]
        if not o.get("x_atlas_done"):
            for lp in o.data.uv_layers["UVMap"].data:
                uu, vv = lp.uv
                lp.uv = ((x0 + uu * w) / S, 1.0 - (y0 + (1.0 - vv) * h) / S)
            o["x_atlas_done"] = True
        o.data.materials[0] = m
        n += 1
    kit.log("图集 %s：%d 个平面换上图集" % (img_name, n))
    return n


def lamp_pendant(x, y, room, power=60, kelvin=2900, drop=None):
    o = D("吊灯", (x, y, C), 0, room, "吊灯", role="hanging")
    kit.light("point", (x, y, C - 0.9), power, kelvin, size=0.08, name="F2L_吊灯光_%s_%.1f_%.1f" % (room, x, y),
              room=room)
    return o


def sconce(p, phi, room, power=20):
    """壁灯：p = 墙面点，phi = 灯从墙面伸出的世界方向（度）。"""
    o = D("壁灯", (p[0], p[1], F + 1.95), facing_rot(phi), room, "壁灯", role="wall_mounted")
    # v4b（合装 A11：壁灯埋进墙 0.08–0.14）：素材原点不在灯座背面。按网格顶点量灯座背面离墙面多远，整盏推到贴墙
    bpy.context.view_layer.update()
    nx, ny = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    mn = None
    for q in [o] + list(o.children_recursive):
        if q.type != "MESH":
            continue
        mw = q.matrix_world
        for v in q.data.vertices:
            w_ = mw @ v.co
            d = (w_.x - p[0]) * nx + (w_.y - p[1]) * ny
            mn = d if mn is None else min(mn, d)
    if mn is not None and abs(mn) > 0.001:
        o.location.x -= (mn - 0.001) * nx
        o.location.y -= (mn - 0.001) * ny
        SCONCE_FIX.append(dict(room=room, p=[round(p[0], 2), round(p[1], 2)], moved=round(-(mn - 0.001), 3)))
    lx, ly = p[0] + 0.2 * math.cos(math.radians(phi)), p[1] + 0.2 * math.sin(math.radians(phi))
    kit.light("point", (lx, ly, F + 2.05), power, 2800, size=0.04, name="F2L_壁灯光_%s_%.1f_%.1f" % (room, p[0], p[1]),
              room=room)
    return o


# ------------------------------------------------------------------ 琴房
def piano_room():
    r = "F2_PIANO"
    x0, y0, x1, y1 = IB[r]
    # 吸音护墙板：法式线脚高护墙（到 2.4 m），上面吸音墙布
    wainscots(r, h=2.4, panel_w=0.95, label="吸音护墙板（法式线脚）", m=PAL["吸音护墙"])
    # 采光井：吊顶开洞 8.75 → 9.15 井壁白色衬板 + 井口一圈线脚
    rx0, ry0, rx1, ry1 = ROOFLIGHT
    lin = []
    for (cx, cy, sx, sy) in (((rx0 + rx1) / 2, ry0 + 0.01, rx1 - rx0, 0.02), ((rx0 + rx1) / 2, ry1 - 0.01, rx1 - rx0, 0.02),
                             (rx0 + 0.01, (ry0 + ry1) / 2, 0.02, ry1 - ry0 - 0.04),
                             (rx1 - 0.01, (ry0 + ry1) / 2, 0.02, ry1 - ry0 - 0.04)):
        lin.append((cx, cy, C + 0.2, sx, sy, 0.4, 0))
    o = cuboids("F2L_采光井井壁", lin, PAL["吊顶白"])
    tg(o, r, "采光井井壁（2×4 m）", role="ceiling")
    rim = parts.crown([(rx0 - 0.0, ry0, C), (rx1, ry0, C), (rx1, ry1, C), (rx0, ry1, C), (rx0, ry0, C)],
                      center=(rx0 - 5, ry0 - 5), name="F2L_采光井口线脚", room=r)
    tg(rim, r, "采光井口线脚", role="ceiling")
    # 天光：采光井里一盏冷白聚光往下打（模拟洒下的天光）
    kit.light("spot", ((rx0 + rx1) / 2, (ry0 + ry1) / 2, 9.1), 900, 6200, size=1.2, spot_deg=70, blend=0.8,
              target=((rx0 + rx1) / 2, (ry0 + ry1) / 2, F), name="F2L_采光井天光", room=r)
    # 白色三角钢琴：键盘朝西，琴身在天光下
    pc = (-11.35, 7.5)
    pno = place("piano_grand", (pc[0], pc[1], F), facing_rot(180), r, "白色三角钢琴", clickable=True, collide=True)
    keep = ("key", "ivory", "metal", "brass", "gold", "chrome", "string", "pedal", "black", "felt", "steel")
    names = sorted({m.name for q in [pno] + list(pno.children_recursive) if q.type == "MESH"
                    for m in q.data.materials if m})
    kit.log("钢琴素材材质：%s" % names)
    # 素材只有 base（琴身木纹）和 remainder（琴盖、琴腿、细件）两个材质：都换成白色钢琴漆
    # 已知问题：键盘也在 remainder 里分不开，黑键随之成白色（说明页写明）
    recolor(pno, lambda m: PAL["白漆钢琴"] if m else None)
    bb = world_bbox(pno)
    kx = bb[0][0] if bb else pc[0] - 1.0
    stl = place("piano_stool", (kx - 0.45, pc[1], F), facing_rot(0), r, "琴凳", collide=True)
    # 第二遍：钢琴上打开的琴谱 + 一盏黄铜琴灯（琴盖合着，琴谱立在键盘后的谱架位）
    if bb:
        zt = bb[1][2]
        sx = bb[0][0] + 0.42
        for k, dy in enumerate((-0.14, 0.14)):
            pg = kit.box((0.004, 0.27, 0.34), (sx, pc[1] + dy, F + 0.98), (0, -12, 4 if k else -4), PAL["纸白"],
                         "F2L_钢琴上琴谱_%d" % k, anchor="bottom")
            tg(pg, r, "打开的琴谱")
        notes = []
        for k in range(2):
            for j in range(6):
                notes.append((sx - 0.004, pc[1] + (-0.14 if k == 0 else 0.14), F + 1.05 + 0.045 * j, 0.002, 0.22, 0.004,
                              0))
        tg(cuboids("F2L_琴谱五线谱", notes, PAL["黑键"]), r, "琴谱上的谱线")
        lx, ly = bb[0][0] + 0.95, pc[1] + 0.55
        lb = kit.cylinder(0.07, 0.02, (lx, ly, zt), None, PAL["黄铜"], "F2L_琴灯底座", segments=20)
        la = kit.cylinder(0.008, 0.32, (lx, ly, zt + 0.02), None, PAL["黄铜"], "F2L_琴灯杆", segments=8)
        lh = kit.cylinder(0.05, 0.36, (lx - 0.18, ly, zt + 0.34), (0, 90, 0), PAL["黄铜"], "F2L_琴灯罩", segments=16,
                          r_top=0.05)
        tg(join([lb, la, lh], "F2L_钢琴琴灯"), r, "黄铜琴灯")
        kit.light("point", (lx - 0.2, ly, zt + 0.28), 8, 2700, size=0.03, name="F2L_琴灯光", room=r)
    # 第二遍：听琴座——路易十六白框软垫椅 6 把 + 小长沙发，围成半圈对着钢琴
    for i, a in enumerate((-155, -132, -112, -68, -48, -25)):
        rr = 3.4
        x, y = pc[0] + rr * math.cos(math.radians(a)), pc[1] + rr * math.sin(math.radians(a))
        D("路易椅", (x, y, F), facing_rot(a + 180), r, "路易十六式听琴椅", collide=True, float_ok=False)
    sx_, sy_ = pc[0], pc[1] - 3.75
    D("长沙发", (sx_, sy_, F), facing_rot(90), r, "路易十六式小长沙发", collide=True, clickable=True, float_ok=False)
    rug = kit.cylinder(2.3, 0.012, (pc[0], pc[1] - 3.0, F), None, PAL["地毯米"], "F2L_听琴区椭圆地毯", segments=64)
    rug.scale = (1.0, 0.55, 1.0)
    tg(rug, r, "听琴区地毯", role="floor")
    D("绿植", (x0 + 0.45, y0 + 0.45, F), 0, r, "盆栽")
    # 第三遍：大瓶花换素材库真花——高边几 + 陶瓷花瓶 + 绣球（shrub_hydrangea 缩成一捧插在瓶口）
    st_ = place("side_table_tall_01", (x1 - 0.42, 4.0, F), 0, r, "高边几", collide=True)
    sb = world_bbox(st_)
    vz = sb[1][2] if sb else F + 0.7
    vs_ = place("vase_ceramic_03", (x1 - 0.42, 4.0, vz), 0, r, "陶瓷花瓶")
    vb = world_bbox(vs_)
    fl = place("shrub_hydrangea", (x1 - 0.42, 4.0, vz), 0, r, "绣球花（插在瓶里）")
    fb = world_bbox(fl)
    if vb and fb:
        s = 0.45 / max(fb[1][0] - fb[0][0], fb[1][1] - fb[0][1])
        fl.scale = tuple(c * s for c in fl.scale)
        bpy.context.view_layer.update()
        fb = world_bbox(fl)
        vh = vb[1][2] - vb[0][2]
        fl.location.x += (vb[0][0] + vb[1][0]) / 2 - (fb[0][0] + fb[1][0]) / 2
        fl.location.y += (vb[0][1] + vb[1][1]) / 2 - (fb[0][1] + fb[1][1]) / 2
        fl.location.z += (vb[1][2] - 0.3 * vh) - fb[0][2]
        kit.log("真花：瓶高 %.2f，绣球缩放 %.3f" % (vh, s))
    kit.tag(fl, float_ok=True, x_note="花茎插在瓶口里，下面是空的瓶腔，悬空检查跳过")
    # 第三遍：钢琴下一块浅色法式地毯（米白底、浅金边、四角小花饰，不抢眼）
    rx, ry = pc[0] + 0.1, pc[1]
    rg = kit.beveled_box((2.9, 2.2, 0.01), (rx, ry, F), None, pm("法式地毯底", "#F1EADC", 0.98), "F2L_钢琴下法式地毯",
                         anchor="bottom", width=0.004)
    tg(rg, r, "钢琴下浅色法式地毯", role="floor")
    bd = []
    for (cx_, cy_, sx_, sy_) in ((rx, ry - 0.98, 2.6, 0.05), (rx, ry + 0.98, 2.6, 0.05), (rx - 1.3, ry, 0.05, 1.96),
                                 (rx + 1.3, ry, 0.05, 1.96)):
        bd.append((cx_, cy_, F + 0.0105, sx_, sy_, 0.001, 0))
    for sxs in (-1, 1):
        for sys_ in (-1, 1):
            bd.append((rx + sxs * 1.12, ry + sys_ * 0.8, F + 0.0105, 0.16, 0.16, 0.001, 45))
    bd.append((rx, ry, F + 0.0105, 0.5, 0.5, 0.001, 45))
    tg(cuboids("F2L_法式地毯花边", bd, pm("法式地毯花边", "#D8C39A", 0.95)), r, "地毯花边", role="floor")
    # 谱架两个、大提琴（东北角靠墙）、竖琴（西墙）
    place("musicstand_1", (-13.0, 9.6, F), facing_rot(-75), r, "谱架")
    place("musicstand_2", (-9.4, 10.0, F), facing_rot(-105), r, "谱架")
    place("cello", (x1 - 0.35, y1 - 0.5, F), facing_rot(-135), r, "大提琴")
    place("harp", (x0 + 0.6, 7.1, F), facing_rot(0), r, "竖琴")
    # 乐谱柜（北墙，白漆，5 层：琴谱和书）
    music_cabinet(r, -15.45, -13.25, y1)
    # 墙上两幅公有领域油画（莫奈）：西墙护墙板上方
    for key, fn, yc, w in (("睡莲", "monet_water_lilies_1906.jpg", 4.0, 1.0),
                           ("日出印象", "monet_impression_sunrise.jpg", 7.05, 1.15)):
        oil_painting(r, key, fn, (x0, yc), 0.0, w, F + 2.5)
    # 水晶吊灯（采光井南边）+ 壁灯
    place("chandelier_01", (-11.5, 3.2, C), 0, r, "水晶吊灯", top=C)
    kit.light("point", (-11.5, 3.2, C - 1.0), 120, 2800, size=0.15, name="F2L_琴房吊灯光", room=r)
    medallion(-11.5, 3.2, r, 0.55)
    for y in (2.5, 5.5, 8.5):
        sconce((x0, y), 0, r)
    for y in (2.5, 5.5):
        sconce((x1, y), 180, r)
    curtains(r, "OF2_118", PAL["帘香槟"], "窗帘")
    curtains(r, "OF2_119", PAL["帘香槟"], "窗帘")
    # 隔声门：门扇归外壳，本块门套内侧加一圈黑色隔声密封条
    o = plan.opening("OF2_167")
    seal = kit.box((0.02, 1.62, 0.02), (x1 - 0.002, 8.0, F + 2.61), None, PAL["黑键"], "F2L_隔声门密封条")
    tg(seal, r, "隔声门密封条", role="wall_mounted")


# ------------------------------------------------------------------ 画室
def doodles(xf, y0, y1, z0, z1, room):
    """整面可擦写墙上的涂鸦（孩子画的太阳、房子、花、彩虹、星星、小人不画脸）。"""
    prof = tube_prof(0.006, 6)
    xd = xf - 0.008          # 白板面往房间里 8 mm（画在白板面上）

    def stroke(pts, col, nm):
        p3 = [(xd, y, z) for (y, z) in pts]
        o = kit.sweep(p3, prof, mat=PAL["彩" + col], name="F2L_涂鸦_" + nm)
        tg(o, room, "孩子的涂鸦", role="wall_mounted")

    # 太阳
    cy_, cz_ = y0 + 1.2, z1 - 0.45
    stroke([(cy_ + 0.25 * math.cos(2 * math.pi * i / 24), cz_ + 0.25 * math.sin(2 * math.pi * i / 24)) for i in range(25)],
           "橙", "太阳")
    for i in range(10):
        a = 2 * math.pi * i / 10
        stroke([(cy_ + 0.32 * math.cos(a), cz_ + 0.32 * math.sin(a)), (cy_ + 0.45 * math.cos(a), cz_ + 0.45 * math.sin(a))],
               "黄", "光芒%d" % i)
    # 城堡房子
    hy, hz = y0 + 3.2, z0 + 0.15
    stroke([(hy, hz), (hy + 1.0, hz), (hy + 1.0, hz + 0.7), (hy + 0.5, hz + 1.1), (hy, hz + 0.7), (hy, hz)], "蓝", "房子")
    stroke([(hy + 0.38, hz), (hy + 0.38, hz + 0.35), (hy + 0.62, hz + 0.35), (hy + 0.62, hz)], "红", "门")
    stroke([(hy + 1.0, hz + 0.7), (hy + 1.0, hz + 1.25), (hy + 1.12, hz + 1.25), (hy + 1.12, hz + 1.1)], "紫", "塔")
    # 彩虹
    ry, rz = y0 + 6.0, z0 + 0.4
    for k, col in enumerate(("红", "橙", "黄", "绿", "蓝", "紫")):
        rr = 0.95 - k * 0.07
        stroke([(ry + rr * math.cos(math.pi * i / 20), rz + rr * math.sin(math.pi * i / 20)) for i in range(21)],
               col, "彩虹%d" % k)
    # 花
    fy, fz = y0 + 8.2, z0 + 0.1
    stroke([(fy, fz), (fy + 0.05, fz + 0.6)], "绿", "花茎")
    stroke([(fy + 0.05 + 0.15 * math.cos(2 * math.pi * i / 16) + 0.05 * math.cos(10 * math.pi * i / 16),
             fz + 0.72 + 0.15 * math.sin(2 * math.pi * i / 16) + 0.05 * math.sin(10 * math.pi * i / 16)) for i in range(17)],
           "粉", "花朵")
    # 星星
    for k, (sy_, sz_) in enumerate(((y0 + 2.4, z1 - 0.3), (y0 + 5.2, z1 - 0.25), (y0 + 9.0, z1 - 0.35))):
        pts = []
        for i in range(11):
            a = math.pi / 2 + i * math.pi / 5
            rr = 0.14 if i % 2 == 0 else 0.06
            pts.append((sy_ + rr * math.cos(a), sz_ + rr * math.sin(a)))
        stroke(pts, "黄", "星%d" % k)
    # 名字一样的小写字母不写；写数字 1 2 3
    stroke([(y0 + 7.6, z1 - 0.2), (y0 + 7.6, z1 - 0.55)], "黑", "数字1")


KID_COLS = ("红", "橙", "黄", "绿", "蓝", "天蓝", "紫", "粉", "黑")


def kid_drawing(acc, rnd, place_box, w=0.3, h=0.4):
    """一张孩子画：天、草地、太阳和房子/花/树/彩虹中的一样。place_box(u, v, du, dv, col) 把画纸局部坐标
    （u 横、v 竖，原点画纸中心）放成世界小块，收进 acc[颜色]。"""
    def b(u, v, du, dv, col):
        acc.setdefault(col, []).append(place_box(u, v, du, dv))
    b(0, h / 2 - 0.05, w - 0.03, 0.07, "天蓝")
    b(0, -h / 2 + 0.035, w - 0.03, 0.04, "绿")
    b(rnd.uniform(0.04, 0.09), h / 2 - 0.09, 0.05, 0.05, "黄")
    k = rnd.randrange(4)
    if k == 0:                                   # 房子
        b(-0.03, -0.07, 0.12, 0.1, "红")
        b(-0.03, 0.0, 0.14, 0.035, "紫")
        b(-0.03, -0.09, 0.03, 0.05, "黄")
    elif k == 1:                                 # 花
        b(0.0, -0.08, 0.008, 0.1, "绿")
        for du, dv in ((0, 0.0), (0.03, -0.02), (-0.03, -0.02), (0.0, -0.04)):
            b(du, dv, 0.03, 0.03, rnd.choice(("粉", "红", "紫", "橙")))
    elif k == 2:                                 # 树
        b(-0.02, -0.1, 0.02, 0.08, "橙")
        b(-0.02, -0.02, 0.1, 0.1, "绿")
    else:                                        # 彩虹（拱形：每道色带是顶上一横 + 两边两竖，外圈红、里圈紫）
        for i, col in enumerate(("红", "橙", "黄", "绿", "蓝", "紫")):
            half = 0.11 - i * 0.014
            top = 0.04 - i * 0.012
            b(0.0, top, 2 * half, 0.01, col)
            for s in (-1, 1):
                b(s * (half - 0.005), top - (top + 0.13) / 2, 0.01, top + 0.13, col)
    if rnd.random() < 0.5:                       # 小人（简笔，不画脸）
        b(0.09, -0.08, 0.008, 0.07, "黑")
        b(0.09, -0.04, 0.03, 0.03, rnd.choice(KID_COLS[:8]))


def art_v2(r, x0, y0, x1, y1):
    """第二遍：画室一面墙挂满孩子的画、晾陶罐架、颜料画笔收纳架、挂钩和小罩衣、长桌上多摊几张画。"""
    rnd = random.Random(77)
    # 第三遍：孩子画换成 PIL 画的真图（F2L_孩子画.py 出的 32 张，每张不同），按真纸大小挂
    kj = json.load(open(os.path.join(ROOT, "blender", "out", "F2L_tex", "kids", "kids.json"), encoding="utf-8"))
    wall = [it for it in kj["items"] if it["where"] == "wall"]
    table = [it for it in kj["items"] if it["where"] == "table"]
    th = edge_thick((-20.5, 0.0), (-20.5, 3.5)) or 0.2
    xf = -20.5 + th / 2 + FT
    ya, yb = y0 + 0.22, 3.5 - 0.1 - FT - 0.15
    pegs, pins, tapes = [], [], []
    k_out = [0]

    def wall_sheet(it, yc, zc, tilt, how):
        k_out[0] += 1
        x = xf + 0.006 + 0.0016 * k_out[0]                     # 后贴的压在前面
        t = math.radians(tilt)
        u, v = (0.0, math.cos(t), math.sin(t)), (0.0, -math.sin(t), math.cos(t))
        w, h = it["w"], it["h"]
        img_plane("孩子画_" + it["file"][:-4], os.path.join("kids", it["file"]), (x, yc, zc), u, v, w, h, r,
                  "孩子的画（%s，%s）" % (it["theme"], it["tool"]), atlas=it["file"])
        for su, sv in ((-1, 1), (1, 1), (-1, -1), (1, -1)):
            p = (x + 0.0012, yc + su * (w / 2 - 0.012) * u[1] + sv * (h / 2 - 0.012) * v[1],
                 zc + su * (w / 2 - 0.012) * u[2] + sv * (h / 2 - 0.012) * v[2])
            if how == "胶带":
                tapes.append(quad(p, u, v, 0.05, 0.02, su * sv * 45))
            elif how == "图钉" and sv == 1:
                pins.append((p[0] + 0.004, p[1], p[2], 0.008, 0.014, 0.014, 0))
        if how == "夹子":
            for su in (-0.3, 0.3):
                pegs.append((x + 0.007, yc + su * w, zc + h / 2 + 0.008, 0.012, 0.012, 0.05, 0))

    # 上面两根晾画绳（木夹子），下面两排用胶带、图钉贴，略歪、有几张叠着
    rows = [("夹子", F + 3.25), ("夹子", F + 2.62), ("胶带", F + 1.78), ("图钉", F + 1.2), ("胶带", F + 0.62)]
    qi = 0
    for how, zr in rows:
        if how == "夹子":
            rope = kit.cylinder(0.004, yb - ya + 0.2, (xf + 0.03, ya - 0.1, zr), (-90, 0, 0), PAL["纸白"], "F2L_晾画绳",
                                segments=6)
            tg(rope, r, "晾画绳", role="wall_mounted")
            for hk in (ya - 0.1, yb + 0.1):
                tg(kit.cylinder(0.008, 0.03, (xf, hk, zr), (0, 90, 0), PAL["不锈钢"], "F2L_绳钩", segments=8), r,
                   role="wall_mounted")
        y = ya
        while qi < len(wall):
            it = wall[qi]
            gap = rnd.uniform(-0.07, 0.02) if how != "夹子" else rnd.uniform(0.01, 0.04)
            if y + it["w"] > yb + 0.02:
                break
            yc = y + it["w"] / 2
            if how == "夹子":
                zc = zr - it["h"] / 2 - 0.012
                tilt = rnd.uniform(-2.0, 2.0)
            else:
                zc = zr + rnd.uniform(-0.08, 0.08)
                tilt = rnd.uniform(-4.0, 4.0)
            wall_sheet(it, yc, zc, tilt, how if how != "胶带" or rnd.random() < 0.7 else "图钉")
            y += it["w"] + gap
            qi += 1
    kit.log("孩子画墙：挂了 %d / %d 张" % (qi, len(wall)))
    if pegs:
        tg(cuboids("F2L_孩子画夹子", pegs, PAL["橡木家具"]), r, "木夹子", role="wall_mounted")
    if pins:
        tg(cuboids("F2L_孩子画图钉", pins, PAL["彩红"]), r, "图钉", role="wall_mounted")
    if tapes:
        vs, fs = [], []
        for q in tapes:
            b = len(vs)
            vs += q
            fs.append((b, b + 1, b + 2, b + 3))
        tg(mk_mesh("F2L_美纹胶带", vs, fs, pm("美纹胶带", "#E9DDB0", 0.7)), r, "美纹胶带", role="wall_mounted")
    # 长桌上摊着 6 张（一张没画完，旁边一盒蜡笔和几支散着的）
    tx, ty = -20.0, 6.2
    for i, (it, (dx, dy, a)) in enumerate(zip(table, ((-0.95, 0.05, 6), (-0.5, -0.3, -10), (0.2, 0.28, 4),
                                                       (0.55, -0.3, 12), (0.95, 0.15, -7), (-0.05, -0.12, 18)))):
        cz = F + 0.743 + 0.0005 * i
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        img_plane("孩子画_" + it["file"][:-4], os.path.join("kids", it["file"]), (tx + dx, ty + dy, cz), (ca, sa, 0.0),
                  (-sa, ca, 0.0), it["w"], it["h"], r,
                  "孩子的画（%s%s）" % (it["theme"], "，没画完" if it["unfinished"] else ""), atlas=it["file"])
        if it["unfinished"]:
            bxc = (tx + dx + 0.32 * ca, ty + dy + 0.32 * sa - 0.12)
            box = kit.beveled_box((0.16, 0.1, 0.02), (bxc[0], bxc[1], F + 0.74), a, PAL["彩黄"], "F2L_蜡笔盒",
                                  anchor="bottom", width=0.003)
            tg(box, r, "一盒蜡笔")
            for j, col in enumerate(("红", "蓝", "绿", "黄", "紫", "橙")):
                ang = a + rnd.uniform(-60, 60)
                cr_ = kit.cylinder(0.0045, 0.08, (bxc[0] - 0.1 + 0.035 * j, bxc[1] + 0.09 + 0.01 * j, F + 0.7445),
                                   (0, 90, ang), PAL["彩" + col], "F2L_蜡笔_%d" % j, segments=8)
                tg(cr_, r, "蜡笔")
    # ③ 晾陶罐架（南墙、滑梯塔墙和南窗之间）：木架 4 层，摆晾着的陶罐、陶碗、小泥塑
    # 第四版：挪到南窗 OF2_092 东边，离窗边 ≥0.38（原来离窗边只 0.2，木架能爬）
    sx, sy, sw, sd = -16.62, y0 + 0.2, 0.9, 0.36
    bx = []
    for z in (0.05, 0.45, 0.85, 1.25, 1.62):
        bx.append((sx, sy, F + z, sw, sd, 0.025, 0))
    for dx in (-sw / 2 + 0.02, sw / 2 - 0.02):
        for dy in (-sd / 2 + 0.02, sd / 2 - 0.02):
            bx.append((sx + dx, sy + dy, F + 0.82, 0.035, 0.035, 1.64, 0))
    tg(cuboids("F2L_晾陶罐架", bx, PAL["橡木家具"]), r, "晾陶罐架", clickable=True, float_ok=False)
    for k, z in enumerate((0.0625, 0.4625, 0.8625, 1.2625)):
        for j in range(4):
            s = rnd.uniform(0.7, 1.15)
            x = sx - sw / 2 + 0.14 + j * (sw - 0.28) / 3
            prof = ([(0, 0), (0.05 * s, 0), (0.07 * s, 0.06 * s), (0.04 * s, 0.13 * s), (0.045 * s, 0.15 * s), (0, 0.15 * s)]
                    if (j + k) % 3 else [(0, 0), (0.04 * s, 0), (0.08 * s, 0.05 * s), (0.085 * s, 0.06 * s), (0, 0.06 * s)])
            m = PAL["陶泥"] if (j + k) % 2 else PAL["陶土"]
            v = kit.lathe(prof, 16, (x, sy + rnd.uniform(-0.05, 0.05), F + z + 0.0125), None, m,
                          "F2L_晾的陶罐_%d_%d" % (k, j))
            tg(v, r, "晾着的陶罐")
    # ④ 颜料画笔收纳架（西墙两窗之间）：软木钉板 + 3 层窄板，摆颜料罐和笔筒
    wy0, wy1 = 6.35, 8.15
    pb = kit.beveled_box((0.02, wy1 - wy0, 1.1), (x0 + 0.01, (wy0 + wy1) / 2, F + 0.75), None, PAL["软木"],
                         "F2L_颜料架钉板", anchor="bottom", width=0.004)
    tg(pb, r, "颜料画笔收纳架（钉板）", role="wall_mounted")
    ks = ("红", "橙", "黄", "绿", "蓝", "紫", "粉", "白")
    for k, z in enumerate((0.9, 1.25, 1.6)):
        sh = kit.box((0.16, wy1 - wy0 - 0.1, 0.022), (x0 + 0.1, (wy0 + wy1) / 2, F + z), None, PAL["白漆木"],
                     "F2L_颜料架板_%d" % k, anchor="bottom")
        tg(sh, r, "颜料架隔板", role="wall_mounted")
        lip = kit.box((0.012, wy1 - wy0 - 0.1, 0.04), (x0 + 0.174, (wy0 + wy1) / 2, F + z), None, PAL["白漆木"],
                      "F2L_颜料架挡条_%d" % k, anchor="bottom")
        tg(lip, r, role="wall_mounted")
        y = wy0 + 0.14
        while y < wy1 - 0.12:
            if k == 2 and int((y - wy0) / 0.11) % 4 == 0:
                D("笔筒", (x0 + 0.09, y, F + z + 0.022), 0, r, "笔筒和画笔")
            else:
                D("颜料" + rnd.choice(ks), (x0 + 0.09, y, F + z + 0.022), rnd.uniform(0, 90), r, "颜料罐")
            y += 0.11
    # ⑤ 挂衣钩和小罩衣（西墙南段，门边）
    hy0, hy1 = 3.62 + 0.08, 4.5
    rail = kit.beveled_box((0.03, hy1 - hy0, 0.09), (x0 + 0.015, (hy0 + hy1) / 2, F + 1.25), None, PAL["橡木家具"],
                           "F2L_挂衣板", anchor="bottom", width=0.005)
    tg(rail, r, "挂衣钩板", role="wall_mounted")
    for i, col in enumerate(("黄", "天蓝", "粉")):
        y = hy0 + 0.13 + i * (hy1 - hy0 - 0.26) / 2
        hk = kit.cylinder(0.008, 0.07, (x0 + 0.03, y, F + 1.3), (0, 90, 0), PAL["黄铜"], "F2L_挂钩_%d" % i, segments=8)
        tg(hk, r, "挂钩", role="wall_mounted")
        sm = kit.beveled_box((0.03, 0.34, 0.5), (x0 + 0.06, y, F + 0.8), (0, 4, rnd.uniform(-3, 3)), PAL["彩" + col],
                             "F2L_小罩衣_%d" % i, anchor="bottom", width=0.012)
        tg(sm, r, "孩子的小罩衣", role="hanging")
        sp = [(x0 + 0.078, y + rnd.uniform(-0.12, 0.12), F + rnd.uniform(0.9, 1.2), 0.002, rnd.uniform(0.02, 0.05),
               rnd.uniform(0.02, 0.05), 0) for _ in range(5)]
        tg(cuboids("F2L_罩衣颜料点_%d" % i, sp, PAL["彩" + rnd.choice(("红", "蓝", "绿", "紫"))]), r, "罩衣上的颜料点",
           role="hanging")


def art_room():
    r = "F2_ART"
    x0, y0, x1, y1 = IB[r]
    # 整面可擦写墙：东墙（和琴房隔墙）
    bx0 = x1
    wy1 = 4.6                                   # 北段让给 4×2.2 的大画布
    wb = kit.box((0.012, wy1 - y0 - 0.3, 2.3), (bx0 - 0.006, (y0 + 0.3 + wy1) / 2, F + 0.3), None, PAL["白板"],
                 "F2L_可擦写墙", anchor="bottom")
    tg(wb, r, "整面可擦写墙", role="wall_mounted", clickable=True)
    frame = []
    L = wy1 - y0 - 0.3
    wc = (y0 + 0.3 + wy1) / 2
    for (cy, cz, sy, sz) in ((wc, F + 0.3, L + 0.06, 0.03), (wc, F + 2.6, L + 0.06, 0.03),
                             (y0 + 0.3, F + 1.45, 0.03, 2.33), (wy1, F + 1.45, 0.03, 2.33)):
        frame.append((bx0 - 0.015, cy, cz, 0.03, sy, sz, 0))
    tg(cuboids("F2L_可擦写墙边框", frame, PAL["白板框"]), r, "白板铝边框", role="wall_mounted")
    tray = kit.box((0.08, L, 0.02), (bx0 - 0.04, wc, F + 0.28), None, PAL["白板框"], "F2L_笔槽",
                   anchor="bottom")
    tg(tray, r, "白板笔槽", role="wall_mounted")
    doodles(bx0 - 0.012, y0 + 0.3, wy1, F + 0.4, F + 2.5, r)
    # 画架三个：西窗前两个面朝东，南窗前一个面朝北
    D("高凳", (x0 + 1.5, 9.85, F), 0, r, "画凳", float_ok=False)
    D("高凳", (x0 + 1.3, 5.3, F), 20, r, "画凳", float_ok=False)
    D("高凳", (-18.95, y0 + 1.75, F), 0, r, "画凳", float_ok=False)
    # 大手工桌（中间）+ 颜料、笔筒、画纸、调色板
    tx, ty = -20.0, 6.2
    top = kit.beveled_box((2.4, 1.1, 0.04), (tx, ty, F + 0.7), None, PAL["橡木家具"], "F2L_画室大桌_桌面",
                          anchor="bottom", width=0.006)
    tg(top, r, "画室大桌", clickable=True, collide=True, float_ok=False)
    for dx in (-1.1, 1.1):
        for dy in (-0.45, 0.45):
            lg = kit.box((0.06, 0.06, 0.7), (tx + dx, ty + dy, F), None, PAL["橡木家具"], "F2L_画室大桌_腿",
                         anchor="bottom")
            tg(lg, r, float_ok=False)
    zt = F + 0.74
    for i, k in enumerate(("红", "黄", "蓝", "绿", "白", "紫")):
        D("颜料" + k, (tx - 0.8 + 0.12 * i, ty + 0.35, zt), 0, r, "颜料罐")
    D("笔筒", (tx + 0.9, ty + 0.3, zt), 0, r, "笔筒和画笔")
    for i, (dx, dy, a) in enumerate(((-0.4, -0.2, 8), (0.2, -0.15, -5), (0.6, 0.1, 15))):
        p = kit.box((0.42, 0.3, 0.002), (tx + dx, ty + dy, zt), a, PAL["纸白"], "F2L_画纸%d" % i, anchor="bottom")
        tg(p, r, "画纸")
    pal_ = kit.cylinder(0.14, 0.006, (tx - 0.2, ty + 0.15, zt), None, PAL["橡木家具"], "F2L_调色板", segments=20)
    tg(pal_, r, "调色板")
    blobs = []
    for i, k in enumerate(("红", "黄", "蓝", "绿", "白")):
        a = i * 1.1
        blobs.append(kit.cylinder(0.022, 0.006, (tx - 0.2 + 0.09 * math.cos(a), ty + 0.15 + 0.09 * math.sin(a), zt + 0.006),
                                  None, PAL["彩" + k], "颜料点", segments=8))
    tg(join(blobs, "F2L_调色板颜料"), r, "调色板上的颜料")
    for i, (dx, dy) in enumerate(((-0.8, -0.85), (0.0, -0.85), (0.8, -0.85), (-0.4, 0.85), (0.3, 0.85))):
        D("高凳", (tx + dx, ty + dy, F), 15 * i, r, "高凳", float_ok=False)
    # 陶艺桌：拉坯机 + 泥坯 + 水桶 + 架子上晾的陶罐（第二遍挪到东南角，检查图机位看得见）
    px, py = -17.05, 2.05
    pt = kit.beveled_box((1.4, 0.8, 0.04), (px, py, F + 0.72), None, PAL["橡木家具"], "F2L_陶艺桌_桌面",
                         anchor="bottom", width=0.006)
    tg(pt, r, "陶艺桌", clickable=True, collide=True, float_ok=False)
    for dx in (-0.62, 0.62):
        for dy in (-0.32, 0.32):
            tg(kit.box((0.06, 0.06, 0.72), (px + dx, py + dy, F), None, PAL["橡木家具"], "F2L_陶艺桌_腿",
                       anchor="bottom"), r, float_ok=False)
    zt2 = F + 0.76
    wh = kit.lathe([(0, 0), (0.22, 0), (0.24, 0.04), (0.2, 0.09), (0.16, 0.09), (0.16, 0.06), (0.0, 0.06)], 40,
                   (px - 0.3, py, zt2), None, PAL["彩白"], "F2L_拉坯机")
    tg(wh, r, "拉坯机")
    clay = kit.lathe([(0, 0), (0.07, 0), (0.09, 0.05), (0.075, 0.12), (0.05, 0.15), (0.055, 0.17), (0.0, 0.17)], 40,
                     (px - 0.3, py, zt2 + 0.06), None, PAL["陶泥"], "F2L_泥坯")
    tg(clay, r, "拉坯中的泥坯")
    for i, (dx, s) in enumerate(((0.15, 1.0), (0.35, 0.8), (0.5, 1.2))):
        v = kit.lathe([(0, 0), (0.05 * s, 0), (0.07 * s, 0.06 * s), (0.04 * s, 0.13 * s), (0.045 * s, 0.15 * s),
                       (0.0, 0.15 * s)], 20, (px + dx, py + 0.15, zt2), None, PAL["陶土"], "F2L_陶罐%d" % i)
        tg(v, r, "孩子做的陶罐")
    bucket = kit.lathe([(0, 0), (0.12, 0), (0.14, 0.25), (0.0, 0.25)], 20, (px - 0.2, py - 0.68, F), None,
                       PAL["彩蓝"], "F2L_水桶")
    tg(bucket, r, "水桶", float_ok=False)
    D("高凳", (px - 0.3, py + 0.65, F), 10, r, "陶艺凳", float_ok=False)
    art_v2(r, x0, y0, x1, y1)
    # 颜料柜（北墙，门西边）：开放层板 + 颜料罐 + 笔筒
    sx0, sx1 = x0 + 0.2, -22.2
    sw = sx1 - sx0
    sd = 0.4
    cyy = y1 - sd / 2
    boxes = [((sx0 + sx1) / 2, cyy, F + 0.02, sw, sd, 0.04, 0)]
    for zz in (0.45, 0.9, 1.35, 1.8):
        boxes.append(((sx0 + sx1) / 2, cyy, F + zz, sw, sd, 0.025, 0))
    for xx in (sx0 + 0.015, sx1 - 0.015, (sx0 + sx1) / 2):
        boxes.append((xx, cyy, F + 0.91, 0.03, sd, 1.82, 0))
    tg(cuboids("F2L_颜料柜", boxes, PAL["白漆木"]), r, "颜料柜", clickable=True)
    rnd = random.Random(11)
    ks = ("红", "橙", "黄", "绿", "蓝", "紫", "粉", "白")
    for zz in (0.4625, 0.9125, 1.3625):
        x = sx0 + 0.12
        while x < sx1 - 0.1:
            if abs(x - (sx0 + sx1) / 2) > 0.08:
                D("颜料" + rnd.choice(ks), (x, cyy + rnd.uniform(-0.08, 0.08), F + zz), rnd.uniform(0, 90), r, "颜料罐")
            x += 0.12
    D("笔筒", (sx0 + 0.3, cyy, F + 1.8125), 0, r, "笔筒和画笔")
    D("笔筒", (sx1 - 0.3, cyy, F + 1.8125), 40, r, "笔筒和画笔")
    # 晾画架（北墙门东边）：一排夹着的画
    dx0, dx1 = -18.9, x1 - 2.4
    for i in range(int((dx1 - dx0) / 0.5)):
        x = dx0 + 0.25 + 0.5 * i
        pp = kit.box((0.4, 0.004, 0.3), (x, y1 - 0.08, F + 1.58), rnd.uniform(-3, 3), PAL["风景%d" % (i % 6)],
                     "F2L_晾的画%d" % i, anchor="bottom")
        tg(pp, r, "孩子的画", role="hanging")
    # 地上的颜料点（环氧地坪耐污，看得出常用）
    sp = []
    for i in range(14):
        x, y = rnd.uniform(-22.5, -17.5), rnd.uniform(4.5, 8.5)
        sp.append(kit.cylinder(rnd.uniform(0.015, 0.05), 0.0012, (x, y, F), None, PAL["彩" + rnd.choice(ks)], "点",
                               segments=10))
    tg(join(sp, "F2L_地上颜料点"), r, "地上的颜料点", role="floor")
    # 灯
    for (x, y) in ((-21.5, 8.5), (-18.5, 8.5), (-21.5, 5.5), (-18.5, 5.5), (-18.3, 2.0)):
        lamp_pendant(x, y, r, 55, 4000)
    D("绿植", (-20.05, y0 + 0.35, F), 0, r, "盆栽")


# ------------------------------------------------------------------ 西南塔滑梯出发台（改动）
def slide_tower():
    r = "F2_TSW"
    hc, hr = SLIDE_HOLE_C, SLIDE_HOLE_R
    # 橡胶软垫：1 m 方块缝
    fv = FACES[r][0]
    xs = [p[0] for p in fv]
    ys = [p[1] for p in fv]
    bx = []
    x = math.floor(min(xs)) + 1
    while x < max(xs):
        for (yy0, yy1) in _span_y(fv, x):
            for (a, b) in _cut(yy0 + 0.03, yy1 - 0.03, hc[1], hr + 0.02, abs(x - hc[0]) < hr + 0.02, x, hc):
                bx.append((x, (a + b) / 2, F + 0.0006, 0.008, b - a, 0.0012, 0))
        x += 1.0
    y = math.floor(min(ys)) + 1
    while y < max(ys):
        for (xx0, xx1) in _span_x(fv, y):
            for (a, b) in _cut(xx0 + 0.03, xx1 - 0.03, hc[0], hr + 0.02, abs(y - hc[1]) < hr + 0.02, y, (hc[1], hc[0])):
                bx.append(((a + b) / 2, y, F + 0.0006, b - a, 0.008, 0.0012, 0))
        y += 1.0
    tg(cuboids("F2L_软垫缝", bx, PAL["橡胶软垫缝"]), r, "橡胶软垫拼缝", role="floor")
    # 洞口一圈护栏：半径 0.85、顶 1.15（≥1.1），西边留 0.6 m 入口（小拱门 + 横杆）
    R = 0.85
    gap = math.degrees(2 * math.asin(0.32 / R))          # 入口净宽约 0.6
    a0, a1 = 180 + gap / 2, 180 - gap / 2 + 360
    n = 28
    arc = [(hc[0] + R * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            hc[1] + R * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    for zz, rad, nm in ((1.15, 0.025, "扶手"), (0.6, 0.012, "中横杆"), (0.12, 0.012, "底横杆")):
        o = kit.sweep([(p[0], p[1], F + zz) for p in arc], tube_prof(rad, 10), mat=PAL["黄铜" if zz > 1 else "不锈钢"],
                      name="F2L_滑梯洞护栏_" + nm)
        tg(o, r, "滑梯洞口护栏（高 1.15 m）", role="railing")
    post = None
    for i in range(0, n + 1, 2):
        p = arc[i]
        if post is None:
            post = kit.cylinder(0.02, 1.15, (p[0], p[1], F), None, PAL["不锈钢"], "F2L_护栏立柱", segments=10)
            tg(post, r, "护栏立柱", role="railing")
        else:
            D_obj(post, (p[0], p[1], F), r)
    # 竖向密栏（间距约 0.09，防钻）
    bal = None
    m = 60
    for i in range(m + 1):
        a = math.radians(a0 + (a1 - a0) * i / m)
        p = (hc[0] + R * math.cos(a), hc[1] + R * math.sin(a))
        if bal is None:
            bal = kit.cylinder(0.008, 1.0, (p[0], p[1], F + 0.12), None, PAL["不锈钢"], "F2L_护栏竖杆", segments=6)
            tg(bal, r, "护栏竖杆", role="railing")
        else:
            D_obj(bal, (p[0], p[1], F + 0.12), r)
    # 入口小拱门：两根门柱 + 半圆拱 + 抓手横杆 + 「一次一人」牌
    pl = (hc[0] + R * math.cos(math.radians(a0)), hc[1] + R * math.sin(math.radians(a0)))
    pr = (hc[0] + R * math.cos(math.radians(a1)), hc[1] + R * math.sin(math.radians(a1)))
    xg = (pl[0] + pr[0]) / 2
    for i, p in enumerate((pl, pr)):
        o = kit.cylinder(0.045, 1.7, (p[0], p[1], F), None, PAL["彩蓝"], "F2L_入口门柱%d" % i, segments=16)
        tg(o, r, "入口小拱门门柱", role="railing")
    w2 = abs(pr[1] - pl[1]) / 2
    yc = (pl[1] + pr[1]) / 2
    arch = [(xg, yc + w2 * math.cos(math.pi * i / 16), F + 1.7 + w2 * math.sin(math.pi * i / 16)) for i in range(17)]
    o = kit.sweep(arch, tube_prof(0.045, 12), mat=PAL["彩蓝"], name="F2L_入口拱")
    tg(o, r, "入口小拱门（一次只进一人）", role="railing", clickable=True)
    bar = kit.cylinder(0.022, 2 * w2, (xg, yc - w2, F + 1.25), (-90, 0, 0), PAL["彩黄"], "F2L_入口抓手横杆", segments=12)
    tg(bar, r, "抓手横杆（抓住坐进滑梯）", role="railing")
    zs = F + 1.7 + w2 + 0.045 + 0.09          # 牌子坐在拱顶上
    sign = kit.box((0.32, 0.02, 0.18), (xg, yc, zs), (0, 0, 90), PAL["彩黄"], "F2L_一次一人牌")
    tg(sign, r, "「一次一人」提示牌", role="wall_mounted")
    for k, dy in enumerate((-0.07, 0.07)):
        dot = kit.cylinder(0.035, 0.004, (xg - 0.012, yc + dy, zs), (0, -90, 0), PAL["彩红"],
                           "F2L_牌上小人%d" % k, segments=12)
        tg(dot, r, "提示牌图标", role="wall_mounted")
    # 管口垫圈：洞口边一圈软胶护边（盖住楼板洞口边，和 F1B 管口在 4.95 齐平）
    ring = annulus("F2L_洞口软胶护边", hc, hr, hr + 0.06, 0, 360, F - 0.03, F + 0.008, PAL["彩黄"], 40)
    tg(ring, r, "滑梯洞口软胶护边", role="floor")
    # 墙上软包护墙（1.2 m 高，防撞）：沿塔墙一圈，门和窗下不做
    for fn, a, b, nn, nowall, gl in FACES[r][1]:
        if nowall:
            continue
        pa, pb, L, rot, t, ops = face_ops(r, a, b, nn)
        for s0, s1 in free_intervals(L, ops, 0.05, cond=lambda q: q[4] < 0.05):
            q0 = P(pa, t, nn, (s0 + s1) / 2, FT + 0.025)
            pad = kit.beveled_box((s1 - s0 - 0.02, 0.05, 0.78), (q0[0], q0[1], F + 0.08), rot, PAL["软垫黄"],
                                  "F2L_软包护墙_%s" % fn, anchor="bottom", width=0.015)
            tg(pad, r, "软包护墙", role="wall_mounted")
    # 门边鞋凳和小挂钩
    sb = kit.beveled_box((0.9, 0.35, 0.4), (-21.1, 2.95, F), None, PAL["橡木家具"], "F2L_鞋凳", anchor="bottom",
                         width=0.01)
    tg(sb, r, "鞋凳", float_ok=False)
    # 灯
    lamp_pendant(-24.0, 1.4, r, 60, 3500)
    lamp_pendant(-22.2, -1.6, r, 50, 3500)
    kit.light("point", (hc[0], hc[1], F + 2.2), 25, 3500, size=0.05, name="F2L_洞口补光", room=r)


def D_obj(src, loc, room):
    o = kit.dup(src, loc)
    return tg(o, room)


def _span_y(poly, x):
    ys = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[0] - x) * (b[0] - x) < 0:
            t = (x - a[0]) / (b[0] - a[0])
            ys.append(a[1] + t * (b[1] - a[1]))
    ys.sort()
    return [(ys[i], ys[i + 1]) for i in range(0, len(ys) - 1, 2)]


def _span_x(poly, y):
    xs = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] - y) * (b[1] - y) < 0:
            t = (y - a[1]) / (b[1] - a[1])
            xs.append(a[0] + t * (b[0] - a[0]))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]


def _cut(s0, s1, c, r, hit, line, cc):
    """线段 [s0,s1] 去掉和圆（洞）相交的那段。"""
    if not hit:
        return [(s0, s1)]
    d = abs(line - cc[0])
    h = math.sqrt(max(0.0, r * r - d * d))
    out = []
    if c - h > s0 + 0.05:
        out.append((s0, c - h))
    if c + h < s1 - 0.05:
        out.append((c + h, s1))
    return out


# ------------------------------------------------------------------ 西走廊、西楼梯塔
def corridor():
    r = "F2_CORR_W"
    x0, y0, x1, y1 = IB[r]
    yg = 13.0 - 0.06       # 玻璃墙内皮
    # 看雨林长凳两条（面朝北、软垫）
    # 0 号整张往东挪 0.9（-17.0 → -16.1），让开雨林房玻璃门（x -18.75..-17.25）
    for i, cx in enumerate((-16.1, -21.3)):
        L = 2.0 if i == 0 else 1.6
        sb = kit.beveled_box((L, 0.42, 0.06), (cx, yg - 0.3, F + 0.38), None, PAL["橡木家具"], "F2L_看雨林长凳_%d" % i,
                             anchor="bottom", width=0.008)
        tg(sb, r, "看雨林的长凳", clickable=True, collide=True, float_ok=False)
        for dx in (-L / 2 + 0.08, L / 2 - 0.08):
            lg = kit.box((0.06, 0.36, 0.38), (cx + dx, yg - 0.3, F), None, PAL["橡木家具"], "F2L_长凳腿_%d" % i,
                         anchor="bottom")
            tg(lg, r, float_ok=False)
        cu = kit.beveled_box((L - 0.06, 0.4, 0.07), (cx, yg - 0.3, F + 0.44), None, PAL["软垫绿"], "F2L_长凳软垫_%d" % i,
                             anchor="bottom", width=0.025)
        tg(cu, r, "长凳软垫")
        bk = kit.box((L, 0.04, 0.40), (cx, yg - 0.49, F + 0.44), None, PAL["橡木家具"], "F2L_长凳靠板_%d" % i,
                     anchor="bottom")
        tg(bk, r, "长凳靠板", float_ok=False)
        NOMERGE.add(bk.name)
        for k in range(2):
            pw = kit.beveled_box((0.4, 0.14, 0.32), (cx - L / 4 + k * L / 2, yg - 0.34, F + 0.52), (10, 0, 0),
                                 PAL["软垫黄" if k else "软垫粉"], "F2L_靠垫_%d_%d" % (i, k), anchor="bottom", width=0.05)
            tg(pw, r, "靠垫")
    # 南墙：孩子的画（框）
    rnd = random.Random(21)
    for i, x in enumerate((-22.6, -18.0, -16.4, -14.8, -13.2, -11.6, -10.0, -8.4)):
        if abs(x - (-20.0)) < 1.0:
            continue
        key = ("框中", "框小", "框大")[i % 3]
        D(key, (x, y0, F + 1.2), 180, r, "孩子的画（画框）", role="wall_mounted").scale = (1.3, 1.0, 1.3)
        pic = kit.box((0.22, 0.003, 0.24), (x, y0 + 0.035, F + 1.3 + 0.05 * (i % 2)), None, PAL["风景%d" % (i % 6)],
                      "F2L_画芯_%d" % i, anchor="bottom")
        tg(pic, r, "孩子的画", role="wall_mounted")
    for x in (-22.0, -15.5, -9.5):
        sconce((x, y0), 90, r, 18)
    for x in (-21.5, -17.5, -13.5, -9.5):
        lamp_pendant(x, (y0 + y1) / 2, r, 35, 2900)
    # 防火门「安全出口」指示灯（走廊一侧，西楼梯塔防火门上方）
    ex = kit.box((0.02, 0.34, 0.14), (x0 + 0.01, 12.0, F + 2.62), None, PAL["出口绿"], "F2L_安全出口灯", anchor="bottom")
    tg(ex, r, "安全出口指示灯", role="wall_mounted")


def stair_tower():
    r = "F2_STAIR_W"
    c = STAIR_W_C
    # 塔里只做平台、吊顶、灯（踏步、扶手归 SHELL_A；塔墙是石墙，不另贴饰面，免得压住踏步）
    # v4b（合装 A11：F2L.1#8 埋进 WF2_059 0.076）：塔墙是 30° 一段的折线墙（中线半径 2.35、厚 0.6），
    # 读 SHELL_A.glb 量得段中央内表面离圆心 2.12；原 200° 那盏按圆半径 2.2 放进了墙里，290° 那盏在窗洞（280–290° 没墙）。
    # 改放 195°、255° 两段墙的正中（平墙面），灯座贴墙（sconce 里再按网格顶点贴一次）
    for a in (195, 255):
        p = (c[0] + 2.12 * math.cos(math.radians(a)), c[1] + 2.12 * math.sin(math.radians(a)))
        sconce(p, a + 180, r, 22)
    kit.light("point", (c[0] + 1.6, c[1] - 0.2, C - 0.4), 40, 3000, size=0.05, name="F2L_楼梯塔顶光", room=r)


# ------------------------------------------------------------------ 卫生间
def toilet_room():
    r = "F2_WC"
    x0, y0, x1, y1 = IB[r]
    grout(r, 0.3, "砖缝", "防滑砖缝")
    # 墙面瓷砖：1.4 m 高腰线（细缝）
    # 无障碍间：南边 x0..-8.6、y0..14.8；隔墙用 0.1 厚轻质墙（到吊顶）
    ya = 14.8
    xa = -8.6
    pw = []
    # 推拉门后面开真门洞（净宽 0.96、净高 2.05）：西段、东段、门头各一块
    da, db, dh = -10.08, -9.12, 2.05
    pw.append(((x0 + da) / 2, ya, F + (C - F) / 2, da - x0, 0.1, C - F, 0))
    pw.append(((db + xa) / 2, ya, F + (C - F) / 2, xa - db, 0.1, C - F, 0))
    pw.append(((da + db) / 2, ya, F + (dh + C - F) / 2, db - da, 0.1, C - F - dh, 0))
    pw.append((xa, (y0 + ya) / 2, F + (C - F) / 2, 0.1, ya - y0, C - F, 0))
    o = cuboids("F2L_无障碍间隔墙", pw, PAL["瓷砖墙"])
    tg(o, r, "无障碍间隔墙", role="wall")
    # 推拉门挂在隔墙北面（过道一侧）
    door = kit.beveled_box((1.04, 0.04, 2.1), (-9.6, ya + 0.08, F), None, PAL["橡木家具"], "F2L_无障碍间滑门",
                           anchor="bottom", width=0.006)
    tg(door, r, "无障碍间推拉门", anim="door", clickable=True, x_move="slide", x_slide_dir="x", x_slide_dist=-1.0,
       x_slide_note_zh="往西滑 1 米，贴着隔墙；全开后门洞净宽 0.96")
    trk = kit.box((2.1, 0.05, 0.05), (-10.1, ya + 0.08, F + 2.15), None, PAL["不锈钢"], "F2L_滑门导轨", anchor="bottom")
    tg(trk, r, "滑门导轨", role="wall_mounted")
    hd = kit.box((0.03, 0.03, 0.3), (-9.2, ya + 0.115, F + 0.85), None, PAL["不锈钢"], "F2L_滑门拉手", anchor="bottom")
    tg(hd, r, "拉手", role="wall_mounted")
    bpy.context.view_layer.update()
    mw = hd.matrix_world.copy()
    hd.parent = door            # 拉手跟着门走
    hd.matrix_world = mw
    sg = kit.cylinder(0.08, 0.005, (-10.4, ya + 0.05, F + 1.5), (-90, 0, 0), PAL["彩蓝"], "F2L_无障碍标识", segments=20)
    tg(sg, r, "无障碍标识", role="wall_mounted")
    place("toilet_modern", (x0 + 0.5, y0 + 0.4, F), facing_rot(90), r, "无障碍马桶", collide=True)
    # 扶手：马桶边 L 形 + 折叠扶手
    gb = [(x0 + 0.04, y0 + 0.3, F + 0.75), (x0 + 0.04, y0 + 1.2, F + 0.75), (x0 + 0.04, y0 + 1.2, F + 1.5)]
    tg(kit.sweep(gb, tube_prof(0.018, 10), mat=PAL["不锈钢"], name="F2L_无障碍扶手L"), r, "L 形安全扶手",
       role="wall_mounted")
    tg(kit.sweep([(x0 + 0.85, y0 + 0.05, F + 0.75), (x0 + 0.85, y0 + 0.7, F + 0.75)], tube_prof(0.018, 10),
                 mat=PAL["不锈钢"], name="F2L_折叠扶手"), r, "折叠扶手", role="wall_mounted")
    place("basin_stand", (-9.4, y0 + 0.3, F), facing_rot(90), r, "无障碍洗手盆", collide=True)
    mr = kit.box((0.6, 0.012, 0.8), (-9.4, y0 + 0.01, F + 1.0), None, PAL["镜面"], "F2L_无障碍镜", anchor="bottom")
    tg(mr, r, "镜子", role="wall_mounted")
    # 两个隔间：西墙边北部，x0..-10.4，y 15.0–16.0、16.0–17.0（门朝东）
    xc = -10.4
    cub = []
    for yy in (15.0, 16.0):
        cub.append(((x0 + xc) / 2, yy, F + 0.15 + 1.0, xc - x0, 0.025, 2.0, 0))
    o = cuboids("F2L_隔间隔板", cub, PAL["隔板灰"])
    tg(o, r, "隔间隔板（抗倍特板）", role="wall")
    for k, yy in enumerate((15.5, 16.5)):
        dr = kit.beveled_box((0.025, 0.95, 2.0), (xc, yy, F + 0.15), None, PAL["隔板灰"], "F2L_隔间门_%d" % k,
                             anchor="bottom", width=0.004)
        tg(dr, r, "隔间门", anim="door", clickable=True)
        D("指示", (xc + 0.02, yy - 0.3, F + 1.0), 90, r, "门锁有人无人指示", role="wall_mounted")
        place("toilet_modern", (x0 + 0.42, yy, F), facing_rot(0), r, "马桶", collide=True)
        tp = kit.cylinder(0.06, 0.1, (x0 + 0.1, yy + 0.32, F + 0.7), (90, 0, 0), PAL["纸白"], "F2L_卷纸_%d" % k,
                          segments=12)
        tg(tp, r, "卷纸", role="wall_mounted")
    # 隔间顶横梁（隔板顶连杆）
    rail = kit.box((0.04, 2.0, 0.04), (xc, 16.0, F + 2.17), None, PAL["不锈钢"], "F2L_隔间顶梁", anchor="bottom")
    tg(rail, r, "隔间顶横杆", role="wall_mounted")
    # 洗手台（北墙东段）：白大理石台面 + 两个盆 + 镜子
    cx0, cx1 = -10.1, x1 - 0.2
    ct = kit.beveled_box((cx1 - cx0, 0.55, 0.04), ((cx0 + cx1) / 2, y1 - 0.275, F + 0.82), None, "白大理石",
                         "F2L_洗手台面", anchor="bottom", width=0.006)
    tg(ct, r, "大理石洗手台", clickable=True, float_ok=False)
    cab = kit.beveled_box((cx1 - cx0, 0.5, 0.7), ((cx0 + cx1) / 2, y1 - 0.27, F + 0.12), None, PAL["白漆木"],
                          "F2L_洗手台柜", anchor="bottom", width=0.006)
    tg(cab, r, "台下柜", float_ok=False)
    tk = kit.box((cx1 - cx0 - 0.04, 0.45, 0.12), ((cx0 + cx1) / 2, y1 - 0.3, F), None, PAL["瓷砖墙"], "F2L_洗手台踢脚",
                 anchor="bottom")
    tg(tk, r, float_ok=False)
    for k in range(2):
        bx = cx0 + (cx1 - cx0) * (k + 0.5) / 2
        bowl = kit.lathe([(0.0, 0.0), (0.16, 0.0), (0.2, 0.12), (0.21, 0.14), (0.19, 0.14), (0.15, 0.03), (0.0, 0.03)],
                         28, (bx, y1 - 0.3, F + 0.86), None, PAL["陶瓷白"], "F2L_台上盆_%d" % k)
        tg(bowl, r, "台上盆")
        tap = kit.sweep([(bx, y1 - 0.05, F + 0.86), (bx, y1 - 0.05, F + 1.12), (bx, y1 - 0.2, F + 1.12)],
                        tube_prof(0.012, 8), mat=PAL["不锈钢"], name="F2L_龙头_%d" % k)
        tg(tap, r, "龙头")
        mr = kit.beveled_box((0.7, 0.02, 0.9), (bx, y1 - 0.01, F + 1.2), None, PAL["镜面"], "F2L_镜子_%d" % k,
                             anchor="bottom", width=0.01)
        tg(mr, r, "镜子", role="wall_mounted")
        sconce((bx, y1), -90, r, 15)
    # 儿童踏凳
    st = kit.beveled_box((0.4, 0.3, 0.22), (cx0 + 0.6, y1 - 0.75, F), None, PAL["彩天蓝"], "F2L_儿童踏凳",
                         anchor="bottom", width=0.02)
    tg(st, r, "儿童洗手踏凳", float_ok=False)
    for (x, y) in ((-8.0, 15.8), (-10.5, 13.9)):
        o = D("平板灯", (x, y, C), 0, r, "吸顶灯", role="ceiling")
        kit.light("point", (x, y, C - 0.25), 45, 4000, size=0.2, name="F2L_卫生间灯_%.1f" % x, room=r)
    o = D("平板灯", (-11.2, 16.0, C), 0, r, "吸顶灯", role="ceiling")
    kit.light("point", (-11.2, 16.0, C - 0.25), 30, 4000, size=0.2, name="F2L_隔间灯", room=r)


# ------------------------------------------------------------------ 杂物间
def store_room():
    r = "F2_STORE"
    x0, y0, x1, y1 = IB[r]
    rnd = random.Random(31)
    H = C - F - 0.15            # 通顶层架（离吊顶 0.15）

    def rack(ax, ay, L, d, rot, nm):
        """通顶钢层架：沿 rot 方向长 L、深 d；6 层板。返回层板高度。"""
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        bxs, sh = [], []
        levels = [0.12, 0.75, 1.35, 1.95, 2.55, 3.15]
        nb = max(2, int(round(L / 1.2)) + 1)
        for i in range(nb):
            u = i / (nb - 1) * (L - 0.04) - (L - 0.04) / 2
            for v in (-d / 2 + 0.02, d / 2 - 0.02):
                bxs.append((ax + u * c - v * s, ay + u * s + v * c, F + H / 2, 0.035, 0.035, H, rot))
        for z in levels:
            sh.append((ax, ay, F + z, L, d, 0.025, rot))
        tg(cuboids("F2L_层架立柱_" + nm, bxs, PAL["层架钢"]), r, "通顶层架", float_ok=False)
        tg(cuboids("F2L_层架层板_" + nm, sh, PAL["层板"]), r, "通顶层架层板（架在立柱上）")
        return levels

    d = 0.55
    # 西墙一整排（y0..y1）、北墙一排（x0+d..x1-0.9）
    lv = rack(x0 + d / 2 + 0.02, (y0 + y1) / 2, y1 - y0 - 0.1, d, 90, "西")
    lv2 = rack((x0 + d + 0.1 + x1 - 0.3) / 2, y1 - d / 2 - 0.02, (x1 - 0.3) - (x0 + d + 0.1), d, 0, "北")
    keys = ("箱大", "箱中", "箱小", "收纳白", "收纳蓝")
    for z in lv[:-1]:
        y = y0 + 0.4
        while y < y1 - 0.4:
            k = rnd.choice(keys)
            D(k, (x0 + d / 2 + 0.02, y, F + z + 0.0125), 90 + rnd.uniform(-4, 4), r, "杂物箱")
            y += 0.68
    for z in lv2[:-1]:
        x = x0 + d + 0.5
        while x < x1 - 0.7:
            k = rnd.choice(keys)
            D(k, (x, y1 - d / 2 - 0.02, F + z + 0.0125), rnd.uniform(-4, 4), r, "杂物箱")
            x += 0.68
    # 顶层放被子卷
    for i in range(4):
        q = kit.beveled_box((0.6, 0.45, 0.25), (x0 + d / 2 + 0.02, y0 + 0.6 + i * 0.9, F + lv[-1] + 0.0125), 90,
                            PAL["被子" if i % 2 else "被子蓝"], "F2L_换季被子_%d" % i, anchor="bottom", width=0.08)
        tg(q, r, "换季被子（收纳袋）")
    # 地上：行李箱、堆着的纸箱、圣诞树纸箱、折叠梯、电风扇（换季）
    for i, (x, y, k, a) in enumerate(((-10.75, 17.55, "行李箱红", 10), (-10.2, 17.5, "行李箱蓝", -5),
                                      (-9.65, 17.55, "行李箱银", 3))):
        h = (0.68, 0.6, 0.55)[i]
        # v4c（合装第一段清单：行李箱离地 6 cm）：箱身直接落地；原来的轮子只在一侧、托不住箱身，去掉
        bdy = kit.beveled_box((0.45, 0.27, h), (x, y, F), a, PAL[k], "F2L_行李箱_%d" % i, anchor="bottom",
                              width=0.04)
        tg(bdy, r, "行李箱", clickable=True, float_ok=False)
        hd = kit.box((0.2, 0.025, 0.25), (x, y, F + h), a, PAL["黑铁"], "F2L_拉杆_%d" % i, anchor="bottom")
        tg(hd, r, "拉杆")
    stack = ((-9.6, 19.6, "箱大", 0), (-9.6, 19.6, "箱中", 0.45), (-9.6, 19.6, "箱小", 0.8), (-8.95, 19.7, "箱大", 0),
             (-8.95, 19.7, "箱大", 0.45), (-10.3, 18.6, "箱中", 0), (-8.3, 19.5, "收纳蓝", 0), (-8.3, 19.5, "收纳白", 0.33))
    for (x, y, k, z) in stack:
        D(k, (x, y, F + z), rnd.uniform(-8, 8), r, "堆着的杂物箱", float_ok=False)
    tree = kit.beveled_box((0.3, 0.3, 1.5), (-7.7, 20.3, F), 8, PAL["纸箱深"], "F2L_圣诞树纸箱", anchor="bottom",
                           width=0.006)
    tg(tree, r, "圣诞树纸箱（换季）", float_ok=False)
    fan_base = kit.cylinder(0.16, 0.03, (-10.85, 19.0, F), None, PAL["彩白"], "F2L_风扇底座", segments=40)
    fan_pole = kit.cylinder(0.015, 1.0, (-10.85, 19.0, F + 0.03), None, PAL["彩白"], "F2L_风扇杆", segments=16)
    fan_head = kit.lathe([(0.0, 0.0), (0.22, 0.02), (0.22, 0.1), (0.0, 0.12)], 40, (-10.85, 19.0, F + 1.03),
                         (90, 0, 0), PAL["彩白"], "F2L_风扇罩")
    tg(join([fan_base, fan_pole, fan_head], "F2L_落地扇"), r, "落地扇（换季收着）", float_ok=False)
    # 折叠梯（靠墙）
    lad = []
    for dx in (-0.22, 0.22):
        lad.append(kit.box((0.04, 0.03, 1.8), (x1 - 0.25 + dx, y0 + 0.2, F + 0.9), (8, 0, 0), PAL["不锈钢"], "梯腿"))
    for k in range(5):
        lad.append(kit.box((0.44, 0.08, 0.02), (x1 - 0.25, y0 + 0.2 - 0.04 - 0.06 * k * 0.3, F + 0.35 + 0.33 * k),
                           (8, 0, 0), PAL["不锈钢"], "梯级"))
    tg(join(lad, "F2L_折叠梯"), r, "折叠梯")
    for (x, y) in ((-9.5, 18.4), (-9.5, 20.0)):
        D("平板灯", (x, y, C), 0, r, "吸顶灯", role="ceiling")
        kit.light("point", (x, y, C - 0.25), 45, 4000, size=0.2, name="F2L_杂物间灯_%.1f" % y, room=r)


# ------------------------------------------------------------------ 积木手工室
def brick_model(x, y, z, room, kind, seed):
    """展示架上的积木作品：按真实砖块尺寸（0.008 m 一格）堆出小房子 / 塔 / 小车。"""
    rnd = random.Random(seed)
    bx = {}
    if kind == "房子":
        for lvl in range(6):
            for (dx, dy) in ((-0.048, 0), (0.0, 0), (0.048, 0)):
                bx.setdefault("红" if lvl < 4 else "白", []).append((x + dx + (lvl % 2) * 0.016, y + dy, z + 0.0048 + lvl * 0.0096,
                                                                    0.032 * 1.5, 0.064, 0.0096, 0))
        for lvl in range(4):
            w = 0.16 - lvl * 0.035
            bx.setdefault("蓝", []).append((x + 0.016, y, z + 0.0624 + lvl * 0.0096, w, 0.07, 0.0096, 0))
    elif kind == "塔":
        for lvl in range(14):
            bx.setdefault(rnd.choice(("黄", "红", "蓝", "绿")), []).append((x, y, z + 0.0048 + lvl * 0.0096,
                                                                          0.048, 0.048, 0.0096, lvl * 15))
    else:
        bx.setdefault("蓝", []).append((x, y, z + 0.012, 0.13, 0.064, 0.012, 0))
        bx.setdefault("白", []).append((x - 0.01, y, z + 0.03, 0.07, 0.06, 0.024, 0))
        for dx in (-0.045, 0.045):
            for dy in (-0.036, 0.036):
                bx.setdefault("黑", []).append((x + dx, y + dy, z + 0.009, 0.024, 0.01, 0.018, 0))
    for k, b in bx.items():
        tg(cuboids("F2L_积木作品_%s_%s_%.2f_%.2f" % (kind, k, x, y), b, PAL["彩" + k]), room, "积木作品（%s）" % kind)


def craft_room():
    r = "F2_CRAFT"
    x0, y0, x1, y1 = IB[r]
    # 大拼搭桌（白桌面 + 拼搭底板）
    tx, ty = -9.6, 22.9
    top = kit.beveled_box((2.4, 1.2, 0.04), (tx, ty, F + 0.6), None, PAL["白漆木"], "F2L_拼搭桌_桌面",
                          anchor="bottom", width=0.008)
    tg(top, r, "大拼搭桌", clickable=True, collide=True, float_ok=False)
    for dx in (-1.1, 1.1):
        for dy in (-0.5, 0.5):
            tg(kit.box((0.06, 0.06, 0.6), (tx + dx, ty + dy, F), None, PAL["橡木家具"], "F2L_拼搭桌_腿",
                       anchor="bottom"), r, float_ok=False)
    zt = F + 0.64
    for i, (dx, k) in enumerate(((-0.7, "绿"), (0.0, "天蓝"), (0.7, "白"))):
        bp = kit.box((0.38, 0.38, 0.004), (tx + dx, ty, zt), 5 * i, PAL["彩" + k], "F2L_拼搭底板_%d" % i, anchor="bottom")
        tg(bp, r, "积木底板")
    rnd = random.Random(41)
    for i in range(40):
        k = rnd.choice(("红", "黄", "蓝", "绿", "白", "橙"))
        bx_, by_ = tx + rnd.uniform(-1.1, 1.1), ty + rnd.uniform(-0.55, 0.55)
        if abs(bx_ + 10.56) < 0.34 and abs(by_ - 22.82) < 0.25:
            bx_ += 1.0
        D("砖" + k, (bx_, by_, zt + (0.004 if i < 12 else 0.0)), rnd.uniform(0, 180), r, "积木砖")
    brick_model(tx + 0.72, ty + 0.28, zt + 0.004, r, "房子", 1)
    brick_model(tx + 0.0, ty, zt + 0.004, r, "塔", 2)
    for i, (dx, dy, a) in enumerate(((-0.8, -0.9, 0), (0.0, -0.9, 10), (0.8, -0.9, -8), (-0.4, 0.9, 5), (0.5, 0.9, 0))):
        D("小凳", (tx + dx, ty + dy, F), a, r, "儿童凳", float_ok=False)
    # 作品展示墙（西墙）：4 层浮板 + 作品
    for k, z in enumerate((0.9, 1.25, 1.6, 1.95)):
        sh = kit.beveled_box((0.22, y1 - y0 - 0.6, 0.025), (x0 + 0.11, (y0 + y1) / 2, F + z), None, PAL["白漆木"],
                             "F2L_展示浮板_%d" % k, anchor="bottom", width=0.004)
        tg(sh, r, "作品展示墙", role="wall_mounted")
        for j in range(5):
            y = y0 + 0.6 + j * (y1 - y0 - 1.25) / 4       # v4b：最北一件离窗墙 ≥0.6（合装 A8 量到 0.59）
            brick_model(x0 + 0.11, y, F + z + 0.025, r, ("房子", "塔", "车")[(j + k) % 3], 10 * k + j)
    # 分格收纳（南墙）：4×3 格 + 彩色抽屉
    cx0, cx1 = x0 + 0.5, x1 - 0.6
    W = cx1 - cx0
    cy0 = y0
    frm = [((cx0 + cx1) / 2, cy0 + 0.2, F + 0.02, W, 0.4, 0.04, 0), ((cx0 + cx1) / 2, cy0 + 0.2, F + 1.18, W, 0.4, 0.04, 0)]
    for k in range(1, 3):
        frm.append(((cx0 + cx1) / 2, cy0 + 0.2, F + 0.02 + k * 0.38, W, 0.4, 0.02, 0))
    for k in range(5):
        frm.append((cx0 + 0.01 + k * (W - 0.02) / 4, cy0 + 0.2, F + 0.6, 0.02, 0.4, 1.16, 0))
    tg(cuboids("F2L_分格收纳柜", frm, PAL["白漆木"]), r, "分格收纳柜", clickable=True, float_ok=False)
    cols = ("红", "黄", "蓝", "绿", "橙", "天蓝", "紫", "粉", "红", "绿", "黄", "蓝")
    bins = {}
    for i in range(4):
        for j in range(3):
            x = cx0 + (i + 0.5) * (W - 0.02) / 4 + 0.01
            z = F + 0.06 + j * 0.38
            bins.setdefault(cols[i * 3 + j], []).append((x, cy0 + 0.22, z + 0.15, (W - 0.02) / 4 - 0.05, 0.36, 0.3, 0))
    for k, b in bins.items():
        tg(cuboids("F2L_收纳抽屉_" + k, b, PAL["彩" + k]), r, "积木分类抽屉")
    # 软木墙板（东墙门北边）贴设计图纸
    cb = kit.beveled_box((0.02, 1.1, 0.9), (x1 - 0.01, 24.2, F + 1.2), None, PAL["软木"], "F2L_软木板", anchor="bottom",
                         width=0.004)
    tg(cb, r, "软木钉板", role="wall_mounted")
    for i in range(3):
        p = kit.box((0.003, 0.21, 0.29), (x1 - 0.022, 23.85 + 0.33 * i, F + 1.3 + 0.25 * (i % 2)), None, PAL["纸白"],
                    "F2L_图纸_%d" % i, anchor="bottom")
        tg(p, r, "设计图纸", role="wall_mounted")
    D("绿植", (x1 - 0.23, y1 - 0.45, F), 0, r, "盆栽")
    for (x, y) in ((-10.4, 22.9), (-8.8, 22.9)):
        lamp_pendant(x, y, r, 50, 4000)
    curtains(r, "OF2_093", PAL["彩天蓝"], "窗帘")


# ------------------------------------------------------------------ 门楼二层楼梯厅、绘本角、照片廊
def gate_hall():
    r = "F2_GATE"
    x0, y0, x1, y1 = IB[r]
    c = GATE_STAIR_C
    # 扶手装饰：梯口黄铜望柱（车花柱身 + 球形柱头），在第一步前 -98°
    a = math.radians(-98.0)
    nx, ny = c[0] + 1.4 * math.cos(a), c[1] + 1.4 * math.sin(a)
    prof = [(0, 0), (0.09, 0), (0.09, 0.08), (0.06, 0.12), (0.045, 0.2), (0.05, 0.5), (0.04, 0.85), (0.055, 0.9),
            (0.06, 0.95), (0.03, 0.98), (0.0, 0.98)]
    np_ = kit.lathe(prof, 24, (nx, ny, F), None, PAL["黄铜"], "F2L_梯口望柱")
    tg(np_, r, "梯口黄铜望柱", float_ok=False)
    ball = kit.lathe([(0, 0), (0.03, 0.0), (0.06, 0.04), (0.065, 0.08), (0.05, 0.12), (0.0, 0.14)], 20,
                     (nx, ny, F + 0.98), None, PAL["黄铜"], "F2L_望柱球顶")
    tg(ball, r, "望柱球形柱头")
    # 外壳栏杆立杆上的黄铜套环（k 为偶数的立杆，只做到 9.15 以下）
    ring_src = None
    for k in range(0, 18, 2):
        ang = math.radians(-90.0 + (k + 0.5) * 22.5)
        p = (c[0] + 1.45 * math.cos(ang), c[1] + 1.45 * math.sin(ang))
        z = F + 0.18 * (k + 1) + 0.45
        if z + 0.06 > 9.1:
            break
        if ring_src is None:
            ring_src = kit.lathe([(0.016, 0), (0.028, 0.01), (0.03, 0.03), (0.028, 0.05), (0.016, 0.06)], 16,
                                 (p[0], p[1], z), None, PAL["黄铜"], "F2L_立杆黄铜套环")
            tg(ring_src, r, "栏杆黄铜套环")
        else:
            D_obj(ring_src, (p[0], p[1], z), r)
    # 儿童门禁：梯口径向小门（0.9 高、竖杆 9 cm）+ 外侧弧形护栏到第 4 步 + 密码锁
    ag = math.radians(-96.0)
    gpts = [(c[0] + rr * math.cos(ag), c[1] + rr * math.sin(ag)) for rr in (0.2, 1.33)]
    gx, gy = (gpts[0][0] + gpts[1][0]) / 2, (gpts[0][1] + gpts[1][1]) / 2
    glen = 1.13
    gyaw = math.degrees(ag)
    frame = []
    frame.append((gx, gy, F + 0.06, glen, 0.03, 0.03, gyaw))
    frame.append((gx, gy, F + 1.11, glen, 0.03, 0.03, gyaw))
    for k in range(int(glen / 0.09) + 1):
        u = -glen / 2 + k * glen / int(glen / 0.09)
        frame.append((gx + u * math.cos(ag), gy + u * math.sin(ag), F + 0.585, 0.018, 0.018, 1.03, gyaw))
    gate = cuboids("F2L_梯口儿童门", frame, PAL["白漆木"])
    tg(gate, r, "梯口儿童门禁（小门）", anim="door", clickable=True, collide=True,
       x_hinge=[round(gpts[0][0], 3), round(gpts[0][1], 3)])
    for k, p in enumerate(gpts):
        po = kit.box((0.05, 0.05, 1.15), (p[0], p[1], F), gyaw, PAL["白漆木"], "F2L_儿童门门柱_%d" % k, anchor="bottom")
        tg(po, r, "儿童门门柱", float_ok=False)
    kp = kit.box((0.07, 0.03, 0.11), (gpts[1][0], gpts[1][1] - 0.04, F + 0.98), gyaw, PAL["黑键"], "F2L_儿童门密码锁")
    tg(kp, r, "儿童门密码锁（大人按密码开）", role="wall_mounted")
    led = kit.box((0.02, 0.005, 0.01), (gpts[1][0], gpts[1][1] - 0.056, F + 1.02), gyaw, PAL["绿灯"], "F2L_门禁灯")
    tg(led, r, "门禁指示灯", role="wall_mounted")
    arc = [(c[0] + 1.58 * math.cos(math.radians(t)), c[1] + 1.58 * math.sin(math.radians(t))) for t in
           range(-96, 1, 8)]
    for zz, nm in ((1.11, "顶"), (0.06, "底")):
        o = kit.sweep([(p[0], p[1], F + zz) for p in arc], tube_prof(0.015, 8), mat=PAL["白漆木"],
                      name="F2L_梯侧护栏_" + nm)
        tg(o, r, "梯侧儿童护栏", role="railing")
    bsrc = None
    for t in range(-93, 1, 3):
        p = (c[0] + 1.58 * math.cos(math.radians(t)), c[1] + 1.58 * math.sin(math.radians(t)))
        if bsrc is None:
            bsrc = kit.box((0.016, 0.016, 1.04), (p[0], p[1], F + 0.06), None, PAL["白漆木"], "F2L_梯侧护栏竖杆",
                           anchor="bottom")
            tg(bsrc, r, "梯侧护栏竖杆", role="railing")
        else:
            D_obj(bsrc, (p[0], p[1], F + 0.06), r)
    # 门外头到护栏起点之间原来空 0.2：补一小段
    ca, sa = math.cos(ag), math.sin(ag)
    link = [(c[0] + 1.455 * ca, c[1] + 1.455 * sa, F + zz, 0.25, 0.03, 0.03, gyaw) for zz in (0.06, 1.11)]
    link += [(c[0] + rr * ca, c[1] + rr * sa, F + 0.585, 0.018, 0.018, 1.03, gyaw) for rr in (1.41, 1.50, 1.575)]
    lk = cuboids("F2L_梯侧护栏_接段", link, PAL["白漆木"])
    tg(lk, r, "梯侧儿童护栏", role="railing")
    NOMERGE.add(lk.name)
    # 东侧：玄关桌 + 镜子 + 花瓶；落地钟
    con = place("classic_console_01", (x1 - 0.25, 0.4, F), facing_rot(180), r, "玄关桌", collide=True)
    cb = world_bbox(con)
    mir = place("ornate_mirror_01", (x1 - 0.05, 0.4, F + 1.05), facing_rot(180), r, "雕花镜")
    kit.tag(mir, role="wall_mounted")
    place("vase_ceramic_02", (x1 - 0.25, 0.15, (cb[1][2] if cb else F + 0.8)), 0, r, "花瓶")
    place("grandfather_clock_01", (x1 - 0.3, 4.3, F), facing_rot(180), r, "落地钟", collide=True)
    # 落地门两侧：窗帘、盆栽
    curtains(r, "OF2_096", PAL["帘香槟"], "落地门窗帘")
    D("绿植", (-1.4, y0 + 0.35, F), 0, r, "盆栽")
    D("绿植", (1.4, y0 + 0.35, F), 60, r, "盆栽")
    # 圆地毯（大理石上）
    rg = kit.cylinder(1.1, 0.012, (1.5, 2.0, F), None, PAL["地毯红"], "F2L_楼梯厅圆地毯", segments=48)
    tg(rg, r, "圆地毯", role="floor")
    # 灯：灯笼吊灯 + 壁灯
    place("lantern_chandelier_01", (1.4, 2.0, C), 0, r, "灯笼吊灯", top=C)
    kit.light("point", (1.4, 2.0, C - 1.0), 120, 2800, size=0.12, name="F2L_楼梯厅吊灯光", room=r)
    medallion(1.4, 2.0, r, 0.5)
    for y in (0.6, 4.2):
        sconce((x0, y), 0, r)
    # 绘本角：窗边软垫座、绘本墙、懒人沙发
    rw = "F2_FRONT_W"
    a0, b0, a1, b1 = IB[rw]
    # 第四版（检查 P1-1 / ）：窗边座不再贴窗。OF2_095 窗台 0.5，窗前 0.6 m 内不放能站的东西；
    # 软座改成离窗墙 0.6 m 起的独立软座（面朝窗看外面），靠垫放在背后（北边）。
    sx0, sx1 = a0 + 0.25, a1 - 0.1
    sy = b0 + 0.6 + 0.3
    seat = kit.beveled_box((sx1 - sx0, 0.6, 0.38), ((sx0 + sx1) / 2, sy, F), None, PAL["白漆木"],
                           "F2L_看书软座", anchor="bottom", width=0.01)
    tg(seat, rw, "看书软座（离窗 0.6 m，下面是绘本抽屉）", clickable=True, float_ok=False,
       x_note="窗前 0.6 m 内不放能站的家具")
    cu = kit.beveled_box((sx1 - sx0 - 0.04, 0.58, 0.09), ((sx0 + sx1) / 2, sy, F + 0.38), None, PAL["软垫粉"],
                         "F2L_看书软座软垫", anchor="bottom", width=0.035)
    tg(cu, rw, "软座软垫")
    for k in range(3):
        pw = kit.beveled_box((0.4, 0.14, 0.36), (sx0 + 0.35 + k * (sx1 - sx0 - 0.7) / 2, sy + 0.22, F + 0.47), (12, 0, 0),
                             PAL[("软垫黄", "软垫绿", "软垫米")[k]], "F2L_窗边靠垫_%d" % k, anchor="bottom", width=0.05)
        tg(pw, rw, "靠垫")
    for k, z in enumerate((0.25, 0.6, 0.95, 1.3)):
        ld = kit.beveled_box((0.12, b1 - b0 - 1.2, 0.02), (a0 + 0.06, (b0 + b1) / 2 + 0.3, F + z), None, PAL["白漆木"],
                             "F2L_绘本架_%d" % k, anchor="bottom", width=0.003)
        tg(ld, rw, "绘本架（封面朝外）", role="wall_mounted")
        lip = kit.box((0.015, b1 - b0 - 1.2, 0.06), (a0 + 0.115, (b0 + b1) / 2 + 0.3, F + z), None, PAL["白漆木"],
                      "F2L_绘本架挡条_%d" % k, anchor="bottom")
        tg(lip, rw, role="wall_mounted")
        # v4b：真绘本（插图封面，有厚度）。封面朝外靠墙斜放（顶靠墙），高矮不一；隔几本有一本侧歪靠在左边那本上；
        # 每层尽头平放一摞小开本纸板书（窄架子只放得下小开本）
        rnd = random.Random(50 + k)
        y = b0 + 0.95
        n, last = 0, None
        yend = b1 - 0.62
        while True:
            h = rnd.uniform(0.19, 0.30)
            w = h * rnd.uniform(0.7, 0.82)
            t = rnd.uniform(0.008, 0.016)
            if y + w > yend:
                break
            th = rnd.choice([q for q in BOOK_KEYS if q != last])
            last = th
            if n > 0 and rnd.random() < 0.22:
                side = math.radians(rnd.uniform(6, 11))      # 侧歪：以左下角为支点，顶靠到左边那本前面
                xb, tilt = a0 + 0.078, math.radians(4)
                base = (xb, y + w / 2 * math.cos(side), F + z + 0.02 + w / 2 * math.sin(side))
            else:
                side, xb = 0.0, a0 + 0.056
                tilt = math.asin(min(0.35, max(0.04, (xb - a0 - t / 2 - 0.004) / h)))
                base = (xb, y + w / 2, F + z + 0.02)
            picture_book("F2L_绘本_%d_%d" % (k, n), base, (side, -tilt, 0.0), t, w, h, th, rnd.random() < 0.5, rw,
                         "绘本（封面朝外）")
            y += w + rnd.uniform(0.012, 0.045)
            n += 1
        book_stack("F2L_绘本_%d_平放" % k, a0 + 0.053, b1 - 0.52, F + z + 0.02,
                   [(0.018, 0.088, 0.1), (0.016, 0.085, 0.11), (0.02, 0.088, 0.105)][:2 + k % 2], rw, rnd, jit=4, turn=1.0)
    # v4b：豆袋去折面：轮廓 10 点、一圈 32 段，光滑着色；布纹每个面铺一遍（网页版走图集 布_黄 / 布_绿，不减面）
    prof = [(0, 0), (0.30, 0.0), (0.355, 0.03), (0.385, 0.09), (0.38, 0.17), (0.35, 0.25), (0.30, 0.32), (0.22, 0.385),
            (0.12, 0.428), (0.0, 0.44)]
    for k, (x, y, key) in enumerate(((a0 + 1.6, b0 + 1.8, "布_黄"), (a0 + 1.35, b0 + 2.6, "布_绿"))):
        bb = kit.lathe(prof, 32, (x, y, F), None, fabric_mat(key), "F2L_懒人沙发_%d" % k)
        bb.scale = (1.0, 0.9, 1.0)
        me = bb.data
        for p in me.polygons:
            p.use_smooth = True
        if "UVMap" not in me.uv_layers:
            if len(me.uv_layers):
                me.uv_layers[0].name = "UVMap"
            else:
                me.uv_layers.new(name="UVMap")
        uvl = me.uv_layers["UVMap"]
        for p in me.polygons:
            qs = ((0, 0), (1, 0), (1, 1), (0, 1)) if p.loop_total == 4 else ((0, 0), (1, 0), (0.5, 1))
            for j, li in enumerate(p.loop_indices):
                uvl.data[li].uv = qs[j % len(qs)]
        tg(bb, rw, "懒人沙发（布面）", float_ok=False, x_atlas=key)
    book_stack("F2L_地上绘本堆_毯", a0 + 2.25, b0 + 1.45, F + 0.012,
               [(0.012, 0.24, 0.3), (0.01, 0.22, 0.28), (0.012, 0.2, 0.26)], rw, random.Random(77))
    rug = kit.cylinder(0.85, 0.012, (a0 + 1.35, b0 + 2.2, F), None, PAL["地毯米"], "F2L_绘本角地毯", segments=40)
    tg(rug, rw, "绘本角圆地毯", role="floor")
    place("floorlamp_1", (a0 + 0.3, b0 + 0.35, F), 0, rw, "落地灯")
    kit.light("point", (a0 + 0.3, b0 + 0.35, F + 1.5), 30, 2700, size=0.08, name="F2L_绘本角落地灯光", room=rw)
    book_stack("F2L_地上绘本堆", a0 + 0.45, b1 - 0.4, F, [(0.012, 0.22, 0.29), (0.014, 0.24, 0.3), (0.01, 0.2, 0.25),
                                                       (0.012, 0.21, 0.27)], rw, random.Random(9))
    lamp_pendant((a0 + a1) / 2, (b0 + b1) / 2, rw, 30, 2800)
    # 照片廊：东墙沙龙式挂法（照片里是风景、建筑、孩子画的画，没有人脸和名字）+ 画灯 + 长凳
    re_ = "F2_FRONT_E"
    a0, b0, a1, b1 = IB[re_]
    xs = a1
    grid = ((0.9, 1.55, "框大"), (1.7, 1.75, "框中"), (1.7, 1.2, "框小"), (2.5, 1.55, "框大"), (3.3, 1.75, "框小"),
            (3.3, 1.2, "框中"), (4.1, 1.55, "框大"), (0.9, 2.3, "框小"), (2.5, 2.3, "框中"), (4.1, 2.3, "框小"))
    for i, (yy, zz, key) in enumerate(grid):
        y = b0 + yy * (b1 - b0) / 5.0
        D(key, (xs, y, F + zz - 0.25), -90, re_, "家庭画廊里的画（只有画，没有人脸和名字）", role="wall_mounted")
        w, h = {"框大": (0.7, 0.55), "框中": (0.5, 0.4), "框小": (0.32, 0.42)}[key]
        pic = kit.box((0.003, w - 0.16, h - 0.16), (xs - 0.034, y, F + zz - 0.25 + 0.08),
                      None, PAL["风景%d" % (i % 6)], "F2L_照片_%d" % i, anchor="bottom")
        tg(pic, re_, "家庭画廊里的画", role="wall_mounted")
    for y in (b0 + 1.0, b0 + 2.5, b0 + 4.0):
        pl = kit.cylinder(0.018, 0.45, (xs - 0.05, y - 0.225, F + 2.55), (-90, 0, 0), PAL["黄铜"],
                          "F2L_画灯", segments=10)
        pl = join([pl, kit.box((0.012, 0.09, 0.07), (xs - 0.006, y, F + 2.59), None, PAL["黄铜"], "座"),
                   tube("臂", [(xs - 0.006, y, F + 2.59), (xs - 0.035, y, F + 2.61), (xs - 0.05, y, F + 2.55)],
                        0.008, "黄铜", 6)], pl.name)
        tg(pl, re_, "画灯", role="wall_mounted")
        kit.light("spot", (xs - 0.25, y, F + 2.7), 25, 2800, size=0.03, spot_deg=50, target=(xs, y, F + 1.6),
                  name="F2L_画灯光_%.1f" % y, room=re_)
    place("bench_painted", (a0 + 0.6, (b0 + b1) / 2, F), facing_rot(0), re_, "看照片的长凳", collide=True)
    lamp_pendant((a0 + a1) / 2, (b0 + b1) / 2, re_, 30, 2800)
    D("绿植", (a1 - 0.3, b0 + 1.1, F), 0, re_, "盆栽")


# ------------------------------------------------------------------ 检查图
def build_context():
    kit.room_preview(ROOMS + ["F2_RAIN", "F2_GALLERY"], ceiling=False)
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    kit.box((200, 200, 0.1), (-10, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
    # 门楼螺旋石梯示意（照 SHELL_A.py 的参数：a0=−90°、每步 22.5°、逆时针、踏高 0.18、中柱 0.15、外半径 1.5）
    # 只给检查图看踏步和本块望柱、儿童门、套环的关系；不导出、不进统计
    stone = pm("ctx_石梯", "#D9D3C7", 0.5)
    for k in range(22):
        zt = F + 0.18 * (k + 1)
        if zt > C:
            break
        a0 = -90.0 + k * 22.5 - 2.0
        o = annulus("ctx_石梯踏步_%d" % k, GATE_STAIR_C, 0.1, 1.5, a0, a0 + 24.5, zt - 0.24 if k else F - 0.03, zt,
                    stone, 8)
        for cc in list(o.users_collection):
            cc.objects.unlink(o)
        c.objects.link(o)
    col = kit.cylinder(0.15, C - F, (GATE_STAIR_C[0], GATE_STAIR_C[1], F), None, stone, "ctx_石梯中柱", coll=c)
    return "room_preview(本块 11 间 + 雨林房、回廊；不画吊顶参考面，吊顶用本块自己的) + 门楼石梯示意"


VIEWS = [
    ("01_琴房", (-7.9, 10.1, 6.5), (-13, 2, 6), 18, "day", 0.6),
    ("02_画室", (-16.9, 10.1, 6.5), (-21, 4, 6), 18, "day", 0.6),
    ("03_滑梯出发台", (-21.3, 2.9, F + 1.7), (-23.3, -1.2, F + 0.6), 16, "day", 0.8),
    ("04_积木手工室", (-7.5, 21.6, F + 1.6), (-10.5, 23.6, F + 0.8), 16, "day", 0.8),
    ("05_西走廊看雨林", (-13.6, 11.35, F + 1.45), (-19.5, 13.8, F + 0.7), 16, "day", 0.8),
    ("06_门楼楼梯厅", (3.6, -0.6, F + 1.7), (-1.8, 3.0, F + 1.3), 16, "day", 0.8),
    ("07_近景_卫生间", (-7.4, 16.7, F + 1.6), (-11.0, 14.2, F + 0.8), 14, "day", 0.8),
    ("08_近景_杂物间", (-7.4, 17.4, F + 1.7), (-11.2, 20.4, F + 1.0), 14, "day", 0.8),
    ("09_近景_照片廊", (4.6, 0.45, F + 1.6), (7.0, 3.4, F + 1.5), 16, "day", 0.8),
    ("10_近景_绘本角", (-4.55, 4.7, F + 1.5), (-6.7, 0.9, F + 0.7), 16, "day", 0.8),
    ("11_近景_乐谱柜和钢琴", (-11.0, 4.2, F + 1.6), (-12.6, 10.6, F + 1.2), 16, "day", 0.8),
    ("12_近景_孩子画墙和陶艺", (-17.3, 4.6, F + 1.5), (-20.4, 1.4, F + 1.4), 16, "day", 0.8),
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
    sc.view_settings.exposure = 0.0
    return out


# ------------------------------------------------------------------ 网页版：贴图只留 2 套（照抄 F2RA）
def _base(n):
    return n.split(".")[0]


def _img_nodes(m):
    if not m or not m.node_tree:
        return []
    return [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]


def flatten_textures(coll):
    """素材自带的贴图（不在 TEX_OK 里的）换成常数色：底色取贴图平均色，粗糙度取原值。"""
    import numpy as np
    cache = {}
    n_sw = 0
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for i, m in enumerate(o.data.materials):
            if not m or _base(m.name) in TEX_OK or not _img_nodes(m):
                continue
            if m.name not in cache:
                bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                col = (0.6, 0.6, 0.6)
                rough = 0.6
                metal = 0.0
                if bs:
                    bc = bs.inputs["Base Color"]
                    col = tuple(bc.default_value[:3])
                    if bc.is_linked:
                        src = bc.links[0].from_node
                        img = getattr(src, "image", None)
                        if img is None:
                            for nd in m.node_tree.nodes:
                                if nd.type == "TEX_IMAGE" and nd.image and nd.image.colorspace_settings.name.lower().startswith("srgb"):
                                    img = nd.image
                                    break
                        if img is not None and img.size[0] > 0:
                            try:
                                a = np.empty(img.size[0] * img.size[1] * img.channels, dtype=np.float32)
                                img.pixels.foreach_get(a)
                                a = a.reshape(-1, img.channels)[::7]
                                mc = a[:, :3].mean(axis=0)
                                col = tuple(float(c) for c in mc)
                                if img.colorspace_settings.name.lower().startswith("srgb"):
                                    col = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in col)
                            except Exception as e:       # noqa: BLE001
                                kit.warn("取平均色失败 %s：%s" % (m.name, e))
                    if not bs.inputs["Roughness"].is_linked:
                        rough = bs.inputs["Roughness"].default_value
                    if not bs.inputs["Metallic"].is_linked:
                        metal = bs.inputs["Metallic"].default_value
                nm_ = bpy.data.materials.new("F2L_网页_" + _base(m.name))
                b2 = nm_.node_tree.nodes.get("Principled BSDF")
                b2.inputs["Base Color"].default_value = (col[0], col[1], col[2], 1.0)
                b2.inputs["Roughness"].default_value = rough
                b2.inputs["Metallic"].default_value = metal
                cache[m.name] = nm_
            o.data.materials[i] = cache[m.name]
            n_sw += 1
    kit.log("网页版：素材贴图换常数色 %d 个材质（%d 处）" % (len(cache), n_sw))
    return sorted(cache)


def drop_ao(coll):
    """网页版：本块 2 套贴图的 AO 图不单独导出（ORM 里不带 AO）—— 只在导出进程里换成去掉 AO 的副本。"""
    done = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for i, m in enumerate(o.data.materials):
            if not m or _base(m.name) not in TEX_OK:
                continue
            if m.name not in done:
                m2 = m.copy()
                m2.name = m.name + "_网页"
                rm = [n for n in m2.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and
                      ("_ao" in n.image.name.lower() or "occlusion" in n.image.name.lower())]
                for n in rm:
                    m2.node_tree.nodes.remove(n)
                done[m.name] = (m2, len(rm))
            o.data.materials[i] = done[m.name][0]
    kit.log("网页版：去掉 AO 图 %s" % {k: v[1] for k, v in done.items()})


def images_used(coll):
    imgs = set()
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            for n in _img_nodes(m):
                imgs.add(n.image.name)
    return sorted(imgs)


def web_version(coll, asset_ratio=0.3, own_ratio=0.5):
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)

    def pick(o, t):
        if o.name in NODEC:
            return None
        if o.get("x_atlas"):             # v4b：图集件（豆袋每面一格布纹）不减面，减了 UV 会乱
            return None
        if o.get("asset") and t > 15000:
            return asset_ratio * 0.5
        if o.get("asset") and t > 1000:
            return asset_ratio
        if t > 4000:
            return own_ratio * 0.7
        if t > 300:
            return own_ratio
        return None
    n = decimate(coll, pick, "_网页")
    kit.log("网页版：减面网格 %d 个" % n)


def merge_small(coll):
    """网页版：同一房间、同一材质、同一用途（role/collide）、不可点、不带动画、不是素材也不是实例的网格合成一个。
    节点和图元少了，glb 的 JSON 头小很多。高精 .blend 不动（只在导出进程里做）。"""
    from mathutils import Vector
    bpy.context.view_layer.update()
    groups = {}
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.users != 1 or len(o.data.materials) != 1 or not o.data.materials[0]:
            continue
        if o.get("clickable") or o.get("anim") or o.get("asset") or o.get("web_role") or o.name in NOMERGE:
            continue
        if o.parent is not None and o.parent.get("anim"):       # 挂在门上的拉手跟着门走，不并
            continue
        if str(o.get("x_atlas") or "").startswith("布_"):      # v4b：豆袋不合并（保住不减面的标记）
            continue
        key = (o.get("room") or "", o.data.materials[0].name, bool(o.get("collide")), o.get("role") or "")
        groups.setdefault(key, []).append(o)
    # v4b（合装 A8 第六节）：合并件的包围盒不许压到低窗窗前区。真件都不在区里（高精 扫过）时，那是合并造出来的假象
    # （如画室「陶泥」把窗东边晾罐架上的罐子和陶艺桌上的泥连成一个盒）：压到就按最大空档一分为二，直到不压为止。
    zones = [z["zone"] for z in h38_scan(coll)]

    def _cen(o, ax):
        return sum((o.matrix_world @ Vector(c))[ax] for c in o.bound_box) / 8.0

    def _bb(objs):
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        return ([min(p_[i] for p_ in pts) for i in range(3)], [max(p_[i] for p_ in pts) for i in range(3)])

    def _hits(bb):
        if bb[0][2] - F > 0.3 or bb[1][2] - F <= 0.3:
            return False
        return any(not (bb[1][0] < z[0] or bb[0][0] > z[2] or bb[1][1] < z[1] or bb[0][1] > z[3]) for z in zones)

    def _split(objs):
        if len(objs) < 2 or not _hits(_bb(objs)):
            return [objs]
        bb = _bb(objs)
        ax = 0 if bb[1][0] - bb[0][0] >= bb[1][1] - bb[0][1] else 1
        cs = sorted(objs, key=lambda o: _cen(o, ax))
        cen = [_cen(o, ax) for o in cs]
        k = max(range(1, len(cs)), key=lambda i: cen[i] - cen[i - 1])
        return _split(cs[:k]) + _split(cs[k:])

    n_in, n_out, n_split = 0, 0, 0
    for (room, mname, col, role), objs0 in groups.items():
        parts = [objs0] if role in SKIP_ROLES else _split(objs0)
        if len(parts) > 1:
            n_split += 1
            kit.log("网页版合并：%s %s 包围盒压到低窗窗前区，拆成 %d 份" % (room, mname, len(parts)))
        for pi, objs in enumerate(parts):
            if len(objs) < 2:
                continue
            for o in objs:
                mw = o.matrix_world.copy()
                o.parent = None
                o.matrix_world = mw
            drop = all(o.data.name.startswith(("F2L_绘本_", "F2L_地上绘本堆")) and o.data.name.endswith("_书身")
                       for o in objs)   # v4b：全是绘本书身的合并件（手机版只留封面）
            name = "F2L_合并_%s_%s%s%s" % (room or "无房间", mname.replace("F2L_", ""), ("_" + role) if role else "",
                                         ("_%d" % pi) if len(parts) > 1 else "")
            j = join(objs, name)
            for k in list(j.keys()):
                if k not in ("module", "level"):
                    del j[k]
            kit.tag(j, room=room or None, label_zh="合并的小件（网页版）", collide=bool(col) or None, role=role or None,
                    float_ok=True)
            if drop:
                j["x_mobile_drop"] = True      # 手机版去掉绘本书身（合并后名字不再以 F2L_绘本_ 开头），封面留着
            n_in += len(objs)
            n_out += 1
    # 子物体都并走了的构件空物体（parts 的根）删掉
    n_e = 0
    for o in list(kit._objs(coll)):
        if o.type == "EMPTY" and not o.children:
            bpy.data.objects.remove(o, do_unlink=True)
            n_e += 1
    kit.log("网页版：%d 个小件合成 %d 个网格，删空构件根 %d 个，为窗前区拆开 %d 组" % (n_in, n_out, n_e, n_split))
    return dict(merged_in=n_in, merged_out=n_out, empties_removed=n_e, split_for_window=n_split)


MOBILE_DROP = ("F2L_src_砖", "F2L_积木作品", "F2L_src_颜料", "F2L_src_笔筒", "F2L_绘本_", "F2L_涂鸦_光芒", "F2L_缝_",
               "F2L_软垫缝", "F2L_地上颜料点", "F2L_调色板颜料", "F2L_立杆黄铜套环", "F2L_护栏竖杆", "F2L_梯侧护栏竖杆",
               "F2L_画芯_", "F2L_照片_", "F2L_细_", "F2L_src_指示", "F2L_晾的画", "F2L_图纸_", "F2L_地上绘本堆", "F2L_靠垫_",
               "F2L_窗边靠垫", "F2L_src_箱小", "F2L_陶罐", "F2L_牌上小人")


SKIP_ROLES = ("wall_mounted", "hanging", "ceiling", "floor", "trim", "wall", "railing", "light", "sun")


def craft_near(coll, scan):
    """v4b（合装 A11）：手工室「彩绿」「彩红」件逐个量离 OF2_093 窗墙多远、底多高、在不在窗洞左右 0.3 m 内。"""
    z = next(q for q in scan if q["opening"] == "OF2_093")
    zx0, zy0, zx1, zy1 = z["zone"]
    out = []
    for o in kit._objs(coll):
        if o.type != "MESH" or o.get("room") != "F2_CRAFT" or not o.data.materials:
            continue
        if not any(m and m.name in ("F2L_彩绿", "F2L_彩红") for m in o.data.materials):
            continue
        bb = world_bbox(o)
        out.append(dict(name=o.name, label=o.get("label_zh"), x=[round(bb[0][0], 2), round(bb[1][0], 2)],
                        to_wall=round(zy1 - bb[1][1], 2), bottom=round(bb[0][2] - F, 2), top=round(bb[1][2] - F, 2),
                        in_zone_x=not (bb[1][0] < zx0 or bb[0][0] > zx1)))
    out.sort(key=lambda d: d["to_wall"])
    for d in out[:6]:
        kit.log("手工室彩件 %s %s 离窗墙 %.2f 底 %.2f 顶 %.2f 窗前横向在区内 %s" % (d["name"], d["label"], d["to_wall"],
                                                                     d["bottom"], d["top"], d["in_zone_x"]))
    return out


def h38_scan(coll):
    """窗台 <0.9 的窗前 0.6 m（沿墙两边各放宽 0.3）内，顶高 >0.3 的落地物体逐个列出。"""
    out = []
    objs = [o for o in kit._objs(coll) if o.type in ("MESH", "EMPTY") and not o.parent]
    bbs = {}
    for o in objs:
        if (o.get("role") or "") in SKIP_ROLES:
            continue
        bb = world_bbox(o)
        if bb:
            bbs[o.name] = (o, bb)
    for r in ROOMS:
        for fn, a, b, n, nowall, gl in FACES[r][1]:
            if nowall:
                continue
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for (oid, s, w, h, sl, sh, o_, cl) in ops:
                if o_["kind"] not in ("window",) or sl >= 0.9:
                    continue
                corners = [P(pa, t, n, s - w / 2 - 0.3, FT), P(pa, t, n, s + w / 2 + 0.3, FT),
                           P(pa, t, n, s + w / 2 + 0.3, FT + 0.6), P(pa, t, n, s - w / 2 - 0.3, FT + 0.6)]
                zx0, zx1 = min(c[0] for c in corners), max(c[0] for c in corners)
                zy0, zy1 = min(c[1] for c in corners), max(c[1] for c in corners)
                hits = []
                for nm, (o, bb) in bbs.items():
                    if bb[1][0] < zx0 or bb[0][0] > zx1 or bb[1][1] < zy0 or bb[0][1] > zy1:
                        continue
                    top = bb[1][2] - F
                    if top <= 0.3 or bb[0][2] - F > 0.3:
                        continue
                    hits.append(dict(name=nm, label=o.get("label_zh"), top=round(top, 2)))
                out.append(dict(room=r, opening=oid, sill=sl, width=w, zone=[round(zx0, 2), round(zy0, 2),
                                                                           round(zx1, 2), round(zy1, 2)], hits=hits))
    for z in out:
        kit.log("H38 %s %s 窗台 %.2f：%s" % (z["room"], z["opening"], z["sill"],
                                          [(h["label"], h["top"]) for h in z["hits"]] or "窗前 0.6 m 内没有高 >0.3 的落地件"))
    return out


# 第四版（检查 P2-1）：手机版主角件少减或不减。钢琴、谱架、琴凳不再减（≥ 网页的 15%），水晶吊灯、带画画架按 0.67（≈5%）
MOBILE_KEEP = {"LIB_piano_grand": None, "LIB_musicstand_1": 0.67, "LIB_musicstand_2": 0.67,
               "LIB_chandelier_01": 0.67, "LIB_easel_painted": 0.67}


def _mob_ratio(o, t):
    if o.name in NODEC:
        return None
    if o.get("x_atlas"):
        return None
    if any(m and m.name.startswith("F2L_图集") for m in o.data.materials):
        return None        # v4b：图集平面（绘本封面、孩子画，合并后一件几百个三角）不减，减了画会缺一大半
    base = o.data.name.split("_网页")[0]
    if base in MOBILE_KEEP:
        return MOBILE_KEEP[base]
    return (0.15 if t > 1500 else 0.3) if t >= 80 else None      # 其余件各降一档，给主角件腾预算


def mobile_version(coll):
    for o in kit._objs(coll):
        if o.name in LITE:
            o.data = LITE[o.name]
    removed = 0
    for o in list(kit._objs(coll)):
        if o.type == "MESH" and (o.data.name.startswith(MOBILE_DROP) or o.get("x_mobile_drop")):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)
    # v4b：手机版豆袋的布纹格太小（512 图集里每面 30 像素）看不出，UV 全收到布纹格中心（= 平均色），然后照常减面
    for o in kit._objs(coll):
        if o.type == "MESH" and str(o.get("x_atlas") or "").startswith("布_"):
            uvl = o.data.uv_layers["UVMap"].data
            cu = sum(lp.uv[0] for lp in uvl) / len(uvl)
            cv = sum(lp.uv[1] for lp in uvl) / len(uvl)
            for lp in uvl:
                lp.uv = (cu, cv)
            del o["x_atlas"]
    n = decimate(coll, _mob_ratio, "_手机")
    kit.log("手机版：去掉 %d 个小件，减面网格 %d 个" % (removed, n))


def decimate(coll, pick, suffix):
    seen = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        me = o.data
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
        seen[new.name] = new      # 换过的使用者再遇到时不再减一遍（F2RB 查出的毛病，转）
        for q in [q for q in bpy.data.objects if q.data is me]:
            q.data = new
    return len([v for v in seen.values() if v is not None])


def tri_report(coll, tag, top=40):
    agg = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        t = sum(len(p.vertices) - 2 for p in o.data.polygons)
        a = agg.setdefault(o.data.name, [0, 0])
        a[0] += 1
        a[1] += t
    rows = sorted(agg.items(), key=lambda kv: -kv[1][1])[:top]
    kit.log("三角形排行（%s）：" % tag + "；".join("%s×%d=%d" % (k, v[0], v[1]) for k, v in rows))


def peak_mb():
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


# ------------------------------------------------------------------ 主程序
def build_all():
    build_materials()
    v5_materials()
    game_materials()
    build_faces()
    WALL_MAT.update({"F2_GATE": PAL["墙石白"], "F2_FRONT_W": PAL["绘本墙"], "F2_FRONT_E": PAL["照片墙"],
                     "F2_PIANO": PAL["琴房墙布"], "F2_ART": PAL["画室墙"], "F2_TSW": PAL["墙暖白"],
                     "F2_CORR_W": PAL["走廊墙"], "F2_STAIR_W": PAL["墙石白"], "F2_WC": PAL["瓷砖墙"],
                     "F2_STORE": PAL["杂物墙"], "F2_CRAFT": PAL["积木墙"]})
    build_sources()
    floors()
    grout("F2_GATE", 0.8, "砖缝", "大理石拼缝", w=0.002)
    ceilings()
    wall_finishes(skip=("F2_STAIR_W",))
    crowns_skirtings(no_skirt=("F2_PIANO", "F2_TSW", "F2_STAIR_W", "F2_WC"), no_crown=("F2_STAIR_W", "F2_CORR_W"))
    trims()
    piano_room()
    record_player()
    floor_piano()
    drum_kit()
    art_room()
    art_extra()
    art_more()
    easels()
    big_canvas()
    paint_set()
    slide_tower()
    corridor()
    stair_tower()
    toilet_room()
    store_room()
    craft_room()
    brick_castle()
    gate_hall()
    pictures()
    v5_web_extra()
    corridor_more()
    game_instruments()
    brackets()
    game_flags()
    for o in list(ROOT_COLL.all_objects):
        if o.location.z < -10 and o.name.startswith("F2L_src_"):
            bpy.data.objects.remove(o, do_unlink=True)
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F2")
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"


def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("stage", "build"), ("web_asset", "0.3"),
                           ("web_own", "0.5")])
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    globals()["LOD"] = "web" if args.stage == "export" else "hi"
    build_all()
    stp = os.path.join(args.out, CODE + ".stats.json")
    if args.stage == "render":
        build_context()
        # 检查图（EEVEE）：小灯不投影，免得阴影缓冲溢出出怪光斑；只在出图进程里改，存盘的 .blend 不动
        n_ns = 0
        for o in bpy.data.objects:
            if o.type == "LIGHT" and o.data.type in ("POINT", "SPOT") and "采光井" not in o.name:
                o.data.use_shadow = False
                n_ns += 1
        kit.log("检查图：%d 盏小灯关投影" % n_ns)
        rs = render_views(args)
        kit.log("出图 %d 张：%s；峰值 %.1f MB" % (len(rs), rs, peak_mb()))
        if os.path.exists(stp):
            st = json.load(open(stp, encoding="utf-8"))
            st.setdefault("renders", [])
            st["renders"] = sorted(set(st["renders"]) | set(rs))
            st["x_peak_rss_mb_render_" + args.views.replace(",", "_")] = peak_mb()
            json.dump(st, open(stp, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        return
    tri_report(ROOT_COLL, "高精")
    if args.stage == "build":
        texture_all(ROOT_COLL)
        args.no_render = True
        args.no_export = True
        st = kit.finish(CODE, ROOT_COLL, args, ground_z=F)
        st["tris_total_hi"] = st.get("tris_total")
        st["tris_unique_hi"] = st.get("tris_unique")
        st["images_hi"] = images_used(ROOT_COLL)
        st["x_peak_rss_mb_build"] = peak_mb()
        st["x_slide_hole_used"] = dict(center=list(SLIDE_HOLE_C), tube_r=SLIDE_TUBE_R, hole_r=SLIDE_HOLE_R,
                                       mouth=list(SLIDE_MOUTH), source=SLIDE_SRC)
        st["x_nowall_edges"] = NOWALL
        st["x_h38_scan"] = h38_scan(ROOT_COLL)
        st["x_v4b_sconce_fix"] = SCONCE_FIX
        st["x_v4b_craft_near_OF2_093"] = craft_near(ROOT_COLL, st["x_h38_scan"])
        with open(stp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1, default=str)
        print("F2L 建模完成：三角 %s（去重 %s），越界 %d，悬空 %d，替身 %d，峰值 %.1f MB" % (
            st.get("tris_total"), st.get("tris_unique"), len(st["zone_check"].get("outside") or []),
            len(st.get("floating") or []), len(st.get("placeholders") or []), st["x_peak_rss_mb_build"]))
        if st["zone_check"].get("outside"):
            print("越界物体：", [o["name"] for o in st["zone_check"]["outside"]][:30])
        if st.get("floating"):
            print("悬空物体：", st["floating"][:30])
        print("高精版贴图：", st["images_hi"])
        print("警告：", (st.get("warnings") or [])[:30])
        return
    # export
    st = json.load(open(stp, encoding="utf-8")) if os.path.exists(stp) else {}
    st["x_atlas_planes"] = apply_atlas(ROOT_COLL, "atlas_1024.png")
    st["x_flattened_materials"] = flatten_textures(ROOT_COLL)
    drop_ao(ROOT_COLL)
    web_version(ROOT_COLL, float(args.web_asset), float(args.web_own))
    uv_norm(ROOT_COLL)
    st["x_web_merge"] = merge_small(ROOT_COLL)
    st["x_v5_pbr"] = texture_all(ROOT_COLL)
    shrink_lib(ROOT_COLL, 1024)
    st["x_h38_scan_web"] = h38_scan(ROOT_COLL)
    st["x_web_ratio"] = dict(asset=float(args.web_asset), own=float(args.web_own))
    st["images_web"] = images_used(ROOT_COLL)
    # 贴图用 JPEG：check_glb（node 里的 three）读不了 WEBP；网页压缩时统一转 KTX2，源格式不影响网页大小
    winfo = kit.export_glb(os.path.join(args.out, CODE + ".glb"), ROOT_COLL, root=CODE,
                           image_format="JPEG")
    sw = kit.stats(ROOT_COLL)
    tri_report(ROOT_COLL, "网页")
    st["tris_total"] = sw["tris_total"]
    st["tris_unique"] = sw["tris_unique"]
    st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], glb=winfo)
    mobile_version(ROOT_COLL)
    a512 = bpy.data.images.load(os.path.join(ROOT, "blender", "out", "F2L_tex", "atlas_512.png"), check_existing=True)
    for m_ in bpy.data.materials:
        if m_.name.startswith("F2L_图集") and m_.node_tree:
            for nd in m_.node_tree.nodes:
                if nd.type == "TEX_IMAGE":
                    nd.image = a512
    mobile_mats(ROOT_COLL)
    box_uv(ROOT_COLL)
    shrink_lib(ROOT_COLL, 512)
    info = kit.export_glb(os.path.join(args.out, CODE + "-手机.glb"), ROOT_COLL, root=CODE,
                          image_format="JPEG")
    sm = kit.stats(ROOT_COLL)
    st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
    st["x_peak_rss_mb_export"] = peak_mb()
    with open(stp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("F2L 导出完成：网页三角 %d，手机三角 %d，网页贴图 %s，峰值 %.1f MB" % (
        sw["tris_total"], sm["tris_total"], st["images_web"], st["x_peak_rss_mb_export"]))


_v5 = os.path.join(ROOT, "blender", "modules", "F2L_v5.py")
exec(compile(open(_v5, encoding="utf-8").read(), _v5, "exec"), globals())
_v6 = os.path.join(ROOT, "blender", "modules", "F2L_v6.py")
exec(compile(open(_v6, encoding="utf-8").read(), _v6, "exec"), globals())
main()

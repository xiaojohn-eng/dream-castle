# -*- coding: utf-8 -*-
"""
F2RA.py —— 梦想城堡别墅 · 二层·主卧套房与妹妹房（第 2 版建模，改动 排第 4 波）

范围：妹妹卫生间 F2_SISTER_BATH、妹妹房 F2_SISTER、主卧衣帽间 F2_MASTER_CLOSET、爸爸妈妈主卧 F2_MASTER、
     东北塔·主卧圆形浴室 F2_MASTER_TOWER。
只做：面层地面（0.03）、墙面饰面（0.02）、吊顶、线脚、装饰门套、家具、灯、摆件、妹妹房窗内防攀爬护栏。
墙、门窗洞、门窗框扇、阳台和栏杆归 SHELL_A/SHELL_B。检查图用 kit.room_preview 生成墙窗（不载外壳 glb）。
通用小工具照抄 F1A.py（只读抄写，没有 import 别人的脚本）。
第 5 版：大面积料子全部带颜色、法线、粗糙度图（assets/r5/F2RA，F2RA_tex.py 自己生成）；
素材自带贴图缩小后带进网页版，手机版贴图再减半、只留底色。

三步分开跑（每步一个 Blender 进程，≤4 GB）：
  建模：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/F2RA.py" -- --stage build
  出图：... -- --stage render --views 01,02,03,04   （每次 ≤4 张）
  导出：... -- --stage export
产物：blender/out/F2RA.blend .glb F2RA-手机.glb F2RA.stats.json；检查图 qa/modules/F2RA/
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import F2RA_r5 as R5   # noqa: E402  第 5 版：带纹理的料子和新构件

CODE = "F2RA"
NAME_ZH = "二层·主卧套房与妹妹房"
F = 4.95          # 二层完成面
C = 8.75          # 二层吊顶底
FT = 0.02         # 墙面饰面厚
WO = 0.05         # 家具背离结构面（让开饰面和护墙板）
ROOT_COLL = None
ROOMS = ["F2_SISTER_BATH", "F2_SISTER", "F2_MASTER_CLOSET", "F2_MASTER", "F2_MASTER_TOWER"]
TEX_OK = ("木地板_浅", "白大理石", "fancy_picture_frame_01_canvas")   # 本块贴图：木地板一整套 + 大理石底色 + 油画底色
COLOR_ONLY = ("白大理石", "fancy_picture_frame_01_canvas")              # 网页版只留底色图（法线、粗糙换常数）
TOWER_C = (24.0, 25.0)                  # 东北塔圆心
TOWER_RI = 3.5 * math.cos(math.radians(11.25)) - 0.3   # 塔内墙面（16 边形内切）半径 ≈3.133
STOOL_TOWER = (21.1, 24.95)             # v3：圆浴室小凳挪到洗手台北头（洗手台 y 22.35–24.65）


def M(n):
    if n == "白大理石" and "大理石" in PAL:
        return PAL["大理石"]
    return mat.get(n)


PAL = {}


def pm(key, hexc, rough=0.6, metallic=0.0, coat=0.0):
    """本块常数色材质（不带贴图）。"""
    if key not in PAL:
        PAL[key] = mat.paint(hexc, rough, name="F2RA_" + key, metallic=metallic, coat=coat)
    return PAL[key]


def emissive(key, hexc, strength=3.0):
    if key in PAL:
        return PAL[key]
    m = bpy.data.materials.new("F2RA_" + key)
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
    pm("香槟丝绸墙布", "#E3D1AF", 0.42)
    pm("奶油白护墙漆", "#F1EADB", 0.4)
    pm("衣帽间墙", "#EFE6D6", 0.8)
    pm("浴室墙", "#EADFCB", 0.6)
    pm("淡粉墙", "#F5DCDD", 0.85)
    pm("奶白", "#FBF6EE", 0.5)
    pm("粉瓷砖", "#F6E1E2", 0.18, coat=0.5)
    pm("防滑地砖", "#EDE6E1", 0.75)
    pm("砖缝", "#CFC6C0", 0.9)
    pm("吊顶白", "#F7F5F0", 0.9)
    pm("胡桃木", "#5A3925", 0.35, coat=0.4)
    pm("胡桃木_浅", "#7A5136", 0.4, coat=0.3)
    pm("凡尔赛框条", "#A88257", 0.45)
    pm("金饰", "#C9A24A", 0.28, metallic=1.0)
    pm("镀铬", "#DADBDD", 0.1, metallic=1.0)
    pm("香槟丝绒", "#CDB48C", 0.85)
    pm("床品白", "#F5F2EB", 0.9)
    pm("床品米", "#E9DFCC", 0.9)
    pm("毯子玫瑰灰", "#B98F87", 0.95)
    pm("纱帐", "#F3EEE4", 0.9)
    pm("窗帘香槟", "#D8C6A2", 0.85)
    pm("窗帘粉", "#F0C9CF", 0.85)
    pm("拖鞋粉", "#E7B9B9", 0.95)
    pm("炉膛黑", "#1C1917", 0.9)
    pm("铸铁", "#2A2826", 0.5, metallic=0.6)
    pm("木柴", "#6B4A30", 0.9)
    pm("灯罩", "#F3E9D6", 0.8)
    pm("陶瓷白", "#F6F4EF", 0.12, coat=1.0)
    pm("相片", "#9DB4A2", 0.4)
    pm("相片2", "#C9B7A0", 0.4)
    pm("叶绿", "#476B32", 0.55)
    pm("叶绿2", "#5E8A3A", 0.55)
    pm("茎", "#5A6B34", 0.7)
    pm("陶盆", "#B5683F", 0.75)
    pm("玫瑰粉", "#E5A3AE", 0.7)
    pm("玫瑰白", "#F4EBDD", 0.7)
    pm("花瓶白", "#F2EFEA", 0.15, coat=1.0)
    pm("毛巾白", "#F4F2EC", 0.95)
    pm("毛巾灰", "#C9C2B7", 0.95)
    pm("磨砂玻璃", "#E8ECEC", 0.35)
    pm("粉色", "#F2C3CB", 0.8)
    pm("粉深", "#E59AAA", 0.8)
    pm("帐篷粉", "#F4CDD3", 0.9)
    pm("帐篷白", "#FBF4EE", 0.9)
    pm("地毯粉", "#F1D3D6", 0.98)
    pm("地毯米", "#E8DCC6", 0.98)
    pm("护栏白", "#F4F2EE", 0.35, metallic=0.3)
    pm("藤编", "#B08A57", 0.85)
    pm("书脊", "#7A2F2B", 0.6)
    for k, h in (("红", "#E5534B"), ("橙", "#F29A3C"), ("黄", "#F6D44B"), ("绿", "#7CC36B"), ("蓝", "#5AA6E0"),
                 ("靛", "#5C6BC8"), ("紫", "#A374CF")):
        pm("彩虹" + k, h, 0.6)
    for i, h in enumerate(("#7A2F2B", "#2F4A6B", "#3F5E3A", "#C9B48A", "#8C5A7A", "#E9E1D0", "#B7764B", "#4B4B55")):
        pm("书%d" % i, h, 0.6)
    for i, h in enumerate(("#F1EDE4", "#C9B79C", "#6E7F94", "#2F2F33", "#B8A1A8", "#8D6E58", "#DCCFBE", "#4C5D4A")):
        pm("衣%d" % i, h, 0.9)
    pm("纱帘白", "#F7F4EE", 0.9)
    pm("白漆木", "#F6F2EA", 0.4)
    pm("毛绒地毯", "#F3DDE0", 1.0)
    pm("屋顶粉", "#E8A0AE", 0.6)
    pm("薄荷", "#BFE3D3", 0.6)
    pm("天蓝", "#BFD9EE", 0.6)
    for k in ("帐篷粉", "纱帐", "窗帘香槟", "窗帘粉", "纱帘白"):
        PAL[k].use_backface_culling = False
    pm("画天", "#9FC2DA", 0.5)
    pm("画地", "#7E9A5C", 0.5)
    pm("鞋1", "#2B2B30", 0.4)
    pm("鞋2", "#8C5A3C", 0.4)
    pm("鞋3", "#D9B8A8", 0.4)
    emissive("火焰", "#FF6A10", 1.6)        # v3：调低，免得过曝成白条
    emissive("火焰芯", "#FFC24A", 2.4)
    pm("火屏网", "#2E2B28", 0.45, metallic=0.7)
    emissive("灯泡", "#FFE7B8", 4.0)
    emissive("星灯", "#FFE9A8", 2.5)


# ------------------------------------------------------------------ 小工具（照抄 F1A）
def mk_mesh(name, verts, faces, m, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    (coll or ROOT_COLL).objects.link(o)
    me.materials.append(m if isinstance(m, bpy.types.Material) else M(m))
    for p in me.polygons:
        p.use_smooth = False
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


def TR(x0, y0, rot):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return lambda lx, ly: (x0 + lx * c - ly * s, y0 + lx * s + ly * c)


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


# ------------------------------------------------------------------ 房间结构面（照总图墙中线 + 墙厚算）
WALLS = []
FACES = {}
OPS = {}


def _signed_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) / 2


def edge_thick(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    best = None
    for w in WALLS:
        ok = True
        ss = []
        for p in (w["p0"], w["p1"]):
            rx, ry = p[0] - a[0], p[1] - a[1]
            if abs(rx * (-uy) + ry * ux) > 0.03:
                ok = False
            ss.append(rx * ux + ry * uy)
        if not ok:
            continue
        ov = min(max(ss), L) - max(min(ss), 0)
        if ov > 0.05:
            best = max(best or 0, float(w["thickness"]))
    return best or 0.2


def _isect(p, u, q, v):
    cr = u[0] * v[1] - u[1] * v[0]
    if abs(cr) < 1e-6:
        return None
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / cr
    return (p[0] + u[0] * t, p[1] + u[1] * t)


def build_faces():
    WALLS.extend(plan.walls_fixed("F2"))
    for rid in ROOMS:
        poly = [tuple(p[:2]) for p in plan.room(rid)["polygon"]]
        if _signed_area(poly) < 0:
            poly.reverse()
        n = len(poly)
        lines = []
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            th = edge_thick(a, b)
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            nn = (-u[1], u[0])
            lines.append(((a[0] + nn[0] * th / 2, a[1] + nn[1] * th / 2), u, nn))
        fv = []
        for i in range(n):
            l0, l1 = lines[i - 1], lines[i]
            p = _isect(l0[0], l0[1], l1[0], l1[1]) or l1[0]
            fv.append(p)
        faces = []
        for i in range(n):
            faces.append(("e%02d" % i, fv[i], fv[(i + 1) % n], lines[i][2]))
        FACES[rid] = (fv, faces)
        OPS[rid] = {o["id"]: o for o in plan.openings(room_id=rid)}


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
FLOOR_MAT = {"F2_SISTER_BATH": None, "F2_SISTER": "木地板_浅", "F2_MASTER_CLOSET": "木地板_浅",
             "F2_MASTER": "木地板_浅", "F2_MASTER_TOWER": "白大理石"}
FLOOR_LABEL = {"F2_SISTER_BATH": "防滑瓷砖地面", "F2_SISTER": "橡木地板", "F2_MASTER_CLOSET": "橡木地板",
               "F2_MASTER": "橡木凡尔赛拼花地板", "F2_MASTER_TOWER": "防滑大理石地面（哑光面）"}


def floors():
    for r in ROOMS:
        fv = FACES[r][0]
        m = {"木地板_浅": PAL["橡木地板"], "白大理石": PAL["大理石"], None: PAL["防滑地砖"]}[FLOOR_MAT[r]]
        fl = kit.polygon_floor(fv, F, 0.03, mat=m, name="F2RA_地面_" + r)
        kit.tag(fl, role="floor", room=r, level="F2", collide=True, label_zh=FLOOR_LABEL[r],
                x_finish=plan.room(r)["floor_finish"])
    # 门洞地面接缝：本块两侧都归自己的门/拱（衣帽间门、妹妹卫生间门、浴室拱门）铺过墙厚
    for oid, rid, m in (("OF2_177", "F2_MASTER", "木地板_浅"), ("OF2_181", "F2_SISTER", "木地板_浅"),
                        ("OF2_178", "F2_MASTER_TOWER", "白大理石")):
        o = plan.opening(oid)
        cx, cy = o["center"][0], o["center"][1]
        w = float(o["width"])
        horiz = abs(math.sin(math.radians(o["angle_deg"]))) < 0.5
        sx, sy = (w, 0.2) if horiz else (0.2, w)
        th = kit.box((sx, sy, 0.03), (cx, cy, F - 0.03), None, {"木地板_浅": PAL["橡木地板"], "白大理石": PAL["大理石"]}[m],
                     "F2RA_门槛_" + oid, anchor="bottom")
        kit.tag(th, role="floor", room=rid, label_zh="门槛石/地板过门")


def sister_bath_grout():
    """妹妹卫生间防滑砖：30 cm 砖缝（常数色细条，不用贴图）。"""
    fv = FACES["F2_SISTER_BATH"][0]
    xs = [p[0] for p in fv]
    ys = [p[1] for p in fv]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    bx = []
    x = x0 + 0.3
    while x < x1 - 0.05:
        bx.append((x, (y0 + y1) / 2, F + 0.0006, 0.004, y1 - y0, 0.0012, 0))
        x += 0.3
    y = y0 + 0.3
    while y < y1 - 0.05:
        bx.append(((x0 + x1) / 2, y, F + 0.0006, x1 - x0, 0.004, 0.0012, 0))
        y += 0.3
    o = cuboids("F2RA_妹妹卫生间砖缝", bx, PAL["砖缝"])
    kit.tag(o, role="floor", room="F2_SISTER_BATH", label_zh="防滑砖缝")


def versailles():
    """主卧凡尔赛拼花：1.0 m 方格边框条 + 每格对角交叉条（常数色深一档的橡木条压在橡木地板上）。"""
    r = "F2_MASTER"
    fv = _inset(FACES[r][0], 0.04)
    cell = 1.0
    xs = [p[0] for p in fv]
    ys = [p[1] for p in fv]
    x0, y0 = min(xs), min(ys)
    nx = int((max(xs) - x0) / cell)
    ny = int((max(ys) - y0) / cell)
    cells = []
    for i in range(nx):
        for j in range(ny):
            ax, ay = x0 + i * cell, y0 + j * cell
            if all(plan.point_in_polygon(c, fv) for c in ((ax, ay), (ax + cell, ay), (ax, ay + cell),
                                                          (ax + cell, ay + cell))):
                cells.append((ax, ay))
    edges = set()
    for ax, ay in cells:
        for e in (("h", round(ax, 3), round(ay, 3)), ("h", round(ax, 3), round(ay + cell, 3)),
                  ("v", round(ax, 3), round(ay, 3)), ("v", round(ax + cell, 3), round(ay, 3))):
            edges.add(e)
    bx = []
    for k, ex, ey in edges:
        if k == "h":
            bx.append((ex + cell / 2, ey, F + 0.00075, cell + 0.05, 0.05, 0.0015, 0))
        else:
            bx.append((ex, ey + cell / 2, F + 0.00075, 0.05, cell + 0.05, 0.0015, 0))
    d = []
    for ax, ay in cells:
        for a in (45, -45):
            d.append((ax + cell / 2, ay + cell / 2, F + 0.0005, cell * 1.414 - 0.07, 0.03, 0.001, a))
    o = cuboids("F2RA_凡尔赛拼花框条", bx, PAL["凡尔赛框条"])
    o2 = cuboids("F2RA_凡尔赛拼花交叉条", d, PAL["凡尔赛框条"])
    for q in (o, o2):
        kit.tag(q, role="floor", room=r, label_zh="凡尔赛拼花")
    kit.log("凡尔赛拼花 %d 格" % len(cells))


def ceilings():
    for r in ROOMS:
        fv = FACES[r][0]
        c = kit.polygon_floor(fv, C + 0.02, 0.02, mat=PAL["吊顶白"], name="F2RA_吊顶_" + r)
        kit.tag(c, role="ceiling", room=r, level="F2")


def medallion(x, y, room, r=0.45):
    o = kit.lathe([(0, 0), (r, 0), (r * 0.92, -0.025), (r * 0.6, -0.035), (r * 0.25, -0.05), (0, -0.055)], 32,
                  (x, y, C), None, PAL["奶白"], "F2RA_灯盘_" + room)
    tg(o, room, "吊顶灯盘", role="ceiling")


def wall_finishes():
    for r in ROOMS:
        m = WALL_MAT[r]
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            if L < 0.15:
                continue
            p0 = P(pa, t, n, 0, FT / 2)
            p1 = P(pa, t, n, L, FT / 2)
            opl = [dict(offset=s, width=w, height=h, sill_wall=sl, shape=("arch" if sh == "arch" else "rect"))
                   for (_, s, w, h, sl, sh, _o, _c) in ops]
            try:
                o = kit.wall(p0, p1, F, C, FT, opl, mat=m, name="F2RA_墙饰面_%s_%s" % (r, fn), extend=(0.01, 0.01))
            except Exception as e:      # noqa: BLE001
                kit.warn("墙饰面 %s %s 没建成：%s" % (r, fn, e))
                continue
            kit.tag(o, role="wall", room=r, level="F2", x_finish="墙面饰面 0.02")


def crowns_skirtings(no_skirt=()):
    for r in ROOMS:
        fv = FACES[r][0]
        cx, cy = room_center(r)
        path = _inset(fv, FT)
        cr = parts.crown([(p[0], p[1], C) for p in path] + [(path[0][0], path[0][1], C)], center=(cx, cy),
                         name="F2RA_顶角线_" + r, room=r)
        kit.tag(cr, float_ok=True)
        if r in no_skirt:
            continue
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 0.05):
                q0 = P(pa, t, n, s0, FT)
                q1 = P(pa, t, n, s1, FT)
                sk = parts.skirting([(q0[0], q0[1], F), (q1[0], q1[1], F)], center=(cx, cy),
                                    name="F2RA_踢脚_%s_%s" % (r, fn), room=r)
                kit.tag(sk, float_ok=True)


def trims():
    """只做门洞的装饰门套（窗套归 SHELL_B）。"""
    for r in ROOMS:
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for (oid, s, w, h, sl, sh, o, clipped) in ops:
                if clipped or sl > 0.05:
                    continue
                p = P(pa, t, n, s, FT)
                cs = parts.casing(w, h, arch=(sh == "arch"), wall_t=0.24, both_sides=False,
                                  loc=(p[0], p[1], F), rot_deg=rot, name="F2RA_门套_%s_%s" % (r, oid), room=r)
                kit.tag(cs, float_ok=True, label_zh="装饰门套")


def wainscots(r, h=0.9, panel_w=0.6, label="奶油白护墙板"):
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for s0, s1 in free_intervals(L, ops, 0.1, cond=lambda q: q[4] < h + 0.02):
            q = P(pa, t, n, s0, FT)
            ws = parts.wainscot(s1 - s0, h, panel_w=panel_w, loc=(q[0], q[1], F), rot_deg=rot,
                                name="F2RA_护墙板_%s_%s" % (r, fn), room=r)
            kit.tag(ws, float_ok=True, label_zh=label)
        for (oid, s, w, hh, sl, sh, o, cl) in ops:
            if 0.3 < sl < h + 0.02:
                q = P(pa, t, n, s - w / 2 - 0.02, FT)
                ws = parts.wainscot(w + 0.04, sl - 0.04, panel_w=w / 2 + 0.02, loc=(q[0], q[1], F), rot_deg=rot,
                                    name="F2RA_窗下护墙板_%s" % oid, room=r)
                kit.tag(ws, float_ok=True, label_zh=label)


def curtains(r, oid, m, label, sides=(-1, 1), sheer=None):
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for (o_id, s, w, h, sl, sh, o, cl) in ops:
            if o_id != oid:
                continue
            top = min(F + sl + h + 0.18, C - 0.12)
            off = FT + 0.13
            if sheer is not None:
                vs, fs = [], []
                nx = 36
                for i in range(nx + 1):
                    u = i / nx
                    ss = s - w / 2 - 0.05 + (w + 0.1) * u
                    pt = P(pa, t, n, ss, FT + 0.07 + 0.02 * math.sin(u * math.pi * 18))
                    vs.append((pt[0], pt[1], F + 0.02))
                    vs.append((pt[0], pt[1], top - 0.04))
                for i in range(nx):
                    fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
                tg(mk_mesh("F2RA_纱帘_%s" % oid, vs, fs, sheer), r, "白纱帘", role="wall_mounted")
            rl = w + 1.2 if tuple(sides) == (-1, 1) else w / 2 + 0.9     # 只挂西半幅时帘杆也只到洞口中间偏东
            q = P(pa, t, n, s - w / 2 - 0.6, off)
            rod = kit.cylinder(0.014, rl, (q[0], q[1], top), (0, 90, rot), PAL["金饰"], "F2RA_帘杆_" + oid, segments=10)
            tg(rod, r, "窗帘杆", role="wall_mounted")
            pw = 0.55
            for sg in sides:
                sc = s + sg * (w / 2 + pw / 2 - 0.05)
                vs, fs = [], []
                nx = 20
                for i in range(nx + 1):
                    u = i / nx
                    ss = sc - pw / 2 + pw * u
                    wave = 0.055 * math.sin(u * math.pi * 10)
                    pt = P(pa, t, n, ss, off + wave)
                    vs.append((pt[0], pt[1], F + 0.015))
                    vs.append((pt[0], pt[1], top - 0.03))
                for i in range(nx):
                    fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
                cu = mk_mesh("F2RA_窗帘_%s_%d" % (oid, sg), vs, fs, m)
                tg(cu, r, label, role="wall_mounted")
                tb = P(pa, t, n, sc, off + 0.04)
                tie = kit.box((pw * 0.7, 0.05, 0.05), (tb[0], tb[1], F + 1.0), rot, PAL["金饰"], "F2RA_帘带_" + oid)
                tg(tie, r, "窗帘绑带", role="wall_mounted")


def curtains_v1(r, oid, m, label):
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for (o_id, s, w, h, sl, sh, o, cl) in ops:
            if o_id != oid:
                continue
            top = min(F + sl + h + 0.18, C - 0.12)
            off = FT + 0.13
            q = P(pa, t, n, s, off)
            rod = kit.cylinder(0.014, w + 1.2, (q[0] - t[0] * (w / 2 + 0.6), q[1] - t[1] * (w / 2 + 0.6), top),
                               (0, 90, rot), PAL["金饰"], "F2RA_帘杆_" + oid, segments=10)
            tg(rod, r, "窗帘杆", role="wall_mounted")
            pw = 0.55
            for sg in (-1, 1):
                sc = s + sg * (w / 2 + pw / 2 - 0.05)
                vs, fs = [], []
                nx = 20
                for i in range(nx + 1):
                    u = i / nx
                    ss = sc - pw / 2 + pw * u
                    wave = 0.055 * math.sin(u * math.pi * 10)
                    pt = P(pa, t, n, ss, off + wave)
                    vs.append((pt[0], pt[1], F + 0.015))
                    vs.append((pt[0], pt[1], top - 0.03))
                for i in range(nx):
                    fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
                cu = mk_mesh("F2RA_窗帘_%s_%d" % (oid, sg), vs, fs, m)
                tg(cu, r, label, role="wall_mounted")
                tb = P(pa, t, n, sc, off + 0.04)
                tie = kit.box((pw * 0.7, 0.05, 0.05), (tb[0], tb[1], F + 1.0), rot, PAL["金饰"], "F2RA_帘带_" + oid)
                tg(tie, r, "窗帘绑带", role="wall_mounted")


# ------------------------------------------------------------------ 共用小件（源物体 + 链接复制）
SRC = {}
FP = {}          # v3：壁炉安全复量用的点（炉口、炉床前沿、火屏、壁灯）


def _hide_src(o):
    o.location.z -= 50
    return o


def D(key, loc, rot=0, room=None, label=None, **kw):
    o = kit.dup(SRC[key], (loc[0], loc[1], loc[2]), rot)
    return tg(o, room, label, **kw)


def build_sources():
    # 花：花瓶 + 玫瑰
    vase = kit.lathe([(0, 0), (0.055, 0), (0.075, 0.05), (0.07, 0.13), (0.045, 0.2), (0.05, 0.23), (0.0, 0.23)], 12,
                     (0, 0, 0), None, PAL["花瓶白"], "F2RA_src_花瓶")
    parts_ = [vase]
    rnd = random.Random(7)
    for i in range(9):
        a = i * 2.399
        rr = 0.02 + 0.05 * math.sqrt(i / 9)
        x, y = rr * math.cos(a), rr * math.sin(a)
        zt = 0.36 + rnd.uniform(-0.03, 0.03)
        st = kit.cylinder(0.003, zt - 0.2, (x * 0.4, y * 0.4, 0.2), None, PAL["茎"], "茎", segments=3)
        st.rotation_euler = (y * 3.0, -x * 3.0, 0)
        parts_ += [st] + R5.rose("花头", (x, y, zt), 0.038, PAL["玫瑰粉" if i % 3 else "玫瑰白"], (x * 5, y * 5, 1), i)
    for i in range(5):
        a = i * 1.26
        lf = kit.box((0.06, 0.025, 0.004), (0.06 * math.cos(a), 0.06 * math.sin(a), 0.33), (0, 25, math.degrees(a)),
                     PAL["叶绿"], "叶")
        parts_.append(lf)
    SRC["花"] = _hide_src(join(parts_, "F2RA_src_花束"))
    # 绿植（浴室）：陶盆 + 一丛宽叶
    pot = kit.lathe([(0, 0), (0.16, 0), (0.21, 0.36), (0.22, 0.38), (0.0, 0.38)], 20, (0, 0, 0), None,
                    PAL["花瓶白"], "盆")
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
    lv = mk_mesh("叶丛", vs, fs, PAL["叶绿2"])
    SRC["绿植"] = _hide_src(join([pot, lv], "F2RA_src_绿植"))
    # 相框（不放人脸、名字：放风景色块）
    fr = kit.beveled_box((0.18, 0.02, 0.23), (0, 0, 0), None, PAL["金饰"], "框", anchor="bottom", width=0.004)
    ph = kit.box((0.14, 0.004, 0.18), (0, -0.011, 0.025), None, PAL["相片"], "相片", anchor="bottom")
    leg = kit.box((0.02, 0.1, 0.16), (0, 0.06, 0), (-20, 0, 0), PAL["金饰"], "撑脚", anchor="bottom")
    SRC["相框"] = _hide_src(join([fr, ph, leg], "F2RA_src_相框"))
    # 台灯
    base = kit.lathe([(0, 0), (0.08, 0), (0.09, 0.03), (0.11, 0.14), (0.08, 0.26), (0.02, 0.3), (0.012, 0.42),
                      (0.0, 0.42)], 20, (0, 0, 0), None, PAL["陶瓷白"], "灯座")
    shade = kit.lathe([(0.16, 0.36), (0.1, 0.58)], 24, (0, 0, 0), None, PAL["灯罩"], "灯罩")
    SRC["台灯"] = _hide_src(join([base, shade], "F2RA_src_台灯"))
    # 书一摞（3 本）
    bx = [(0, 0, 0.0175, 0.24, 0.17, 0.035, 0), (0.005, 0.0, 0.05, 0.22, 0.155, 0.03, 8),
          (-0.004, 0.003, 0.0775, 0.2, 0.14, 0.025, -6)]
    SRC["书摞"] = _hide_src(cuboids("F2RA_src_书摞", bx, PAL["书脊"]))
    # 拖鞋一双
    sl = []
    for dx in (-0.065, 0.065):
        s_ = kit.lathe([(0, 0), (0.05, 0.0), (0.05, 0.02), (0.035, 0.045), (0.0, 0.05)], 12, (dx, 0, 0), None,
                       PAL["拖鞋粉"], "拖鞋")
        s_.scale = (1.0, 2.6, 1.0)
        sl.append(s_)
    SRC["拖鞋"] = _hide_src(join(sl, "F2RA_src_拖鞋"))
    # 壁灯（黄铜臂 + 小灯罩）
    pl = kit.cylinder(0.05, 0.012, (0, 0, 0), (90, 0, 0), PAL["金饰"], "壁灯底", segments=16)
    arm = kit.box((0.015, 0.16, 0.015), (0, 0, 0.0), None, PAL["金饰"], "壁灯臂")
    for v in arm.data.vertices:          # 灯臂原点放在底盘中心（不带旋转），顶点挪到 y −0.08，位置和原来一样
        v.co.y -= 0.08
    sh = kit.lathe([(0.07, 0.0), (0.045, 0.12)], 16, (0, -0.16, 0.0), None, PAL["灯罩"], "壁灯罩")
    # join 以第一个物体为主体；原先第一个是转了 90° 的底盘，kit.dup(rot_deg=数) 会把这 90° 盖掉，壁灯成竖棍
    SRC["壁灯"] = _hide_src(join([arm, pl, sh], "F2RA_src_壁灯"))
    # 叠好的毛巾
    SRC["毛巾叠"] = _hide_src(cuboids("F2RA_src_毛巾叠", [(0, 0, 0.03, 0.34, 0.24, 0.06, 0),
                                                         (0, 0, 0.09, 0.33, 0.235, 0.06, 2)], PAL["毛巾白"]))
    # 衣架上的衣服（一件）
    SRC["衣"] = None


def join(objs, name):
    objs = [o for o in objs if o is not None]
    for o in objs:
        kit.apply_modifiers(o)
    with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.object.join()
    objs[0].name = name
    objs[0].data.name = name
    return objs[0]


def books_row(x0, y0, z, dirdeg, length, room, name, depth=0.2, hmin=0.18, hmax=0.27, seed=1, lean_end=True):
    """一排书：沿 dirdeg 方向从 (x0,y0) 排 length 长；每种颜色合成一个网格。"""
    rnd = random.Random(seed)
    groups = {}
    s = 0.0
    c, sn = math.cos(math.radians(dirdeg)), math.sin(math.radians(dirdeg))
    while s < length - 0.03:
        th = rnd.uniform(0.022, 0.045)
        h = rnd.uniform(hmin, hmax)
        k = rnd.randrange(8)
        cx, cy = x0 + c * (s + th / 2), y0 + sn * (s + th / 2)
        groups.setdefault(k, []).append((cx, cy, z + h / 2, th, depth, h, dirdeg))
        s += th + 0.002
    for k, bx in groups.items():
        o = cuboids("%s_%d" % (name, k), bx, PAL["书%d" % k])
        tg(o, room, "书")


# ------------------------------------------------------------------ 主卧
def master():
    r = "F2_MASTER"
    xw = 16.1 + WO               # 西墙家具背
    # 四柱床：床头靠西墙，床中心 y=18.9
    yc, L, W = 18.9, 2.25, 1.95
    x0 = xw
    x1 = x0 + L
    postp = [(0, 0), (0.07, 0), (0.07, 0.12), (0.05, 0.16), (0.045, 0.55), (0.06, 0.6), (0.045, 0.66),
             (0.04, 1.6), (0.05, 1.65), (0.038, 1.7), (0.035, 2.3), (0.05, 2.33), (0.0, 2.42)]
    p = kit.lathe(postp, 16, (x0 + 0.06, yc - W / 2 + 0.06, F), None, PAL["胡桃木"], "F2RA_床柱")
    tg(p, r, "四柱床床柱", float_ok=False)
    for (px, py) in ((x0 + 0.06, yc + W / 2 - 0.06), (x1 - 0.06, yc - W / 2 + 0.06), (x1 - 0.06, yc + W / 2 - 0.06)):
        o = kit.dup(p, (px, py, F))
        tg(o, r, "四柱床床柱", float_ok=False)
    rails = [((x0 + x1) / 2, yc - W / 2 + 0.06, F + 2.28, L - 0.1, 0.06, 0.08, 0),
             ((x0 + x1) / 2, yc + W / 2 - 0.06, F + 2.28, L - 0.1, 0.06, 0.08, 0),
             (x0 + 0.06, yc, F + 2.28, 0.06, W - 0.1, 0.08, 0), (x1 - 0.06, yc, F + 2.28, 0.06, W - 0.1, 0.08, 0),
             ((x0 + x1) / 2, yc - W / 2 + 0.06, F + 0.32, L - 0.12, 0.05, 0.18, 0),
             ((x0 + x1) / 2, yc + W / 2 - 0.06, F + 0.32, L - 0.12, 0.05, 0.18, 0)]
    tg(cuboids("F2RA_床架横梁", rails, PAL["胡桃木"]), r, "四柱床床架")
    # 床头软包 + 床尾板
    hb = bbox_((0.08, W - 0.18, 1.25), (x0 + 0.08, yc, F + 0.45), None, PAL["香槟丝绒"], "F2RA_床头软包", r,
               "床头软包", width=0.03)
    bbox_((0.05, W - 0.14, 0.12), (x0 + 0.07, yc, F + 1.7), None, PAL["胡桃木"], "F2RA_床头顶帽", r, "床头")
    bbox_((0.06, W - 0.14, 0.5), (x1 - 0.06, yc, F + 0.15), None, PAL["胡桃木"], "F2RA_床尾板", r, "床尾板",
          width=0.012)
    bbox_((L - 0.2, W - 0.16, 0.08), ((x0 + x1) / 2, yc, F + 0.36), None, PAL["胡桃木"], "F2RA_床板", r, "床板",
          width=0.005)
    bbox_((2.0, 1.8, 0.26), (x0 + 0.12 + 1.0, yc, F + 0.44), None, PAL["床品白"], "F2RA_床垫", r, "床垫",
          width=0.05, collide=True, clickable=True)
    # 被子（盖下面 2/3，往两边垂一点）+ 翻边
    zt = F + 0.70
    bbox_((1.45, 1.9, 0.06), (x0 + 0.12 + 1.27, yc, zt - 0.005), None, PAL["床品米"], "F2RA_被子", r, "被子",
          width=0.03)
    for sg in (-1, 1):
        bbox_((1.45, 0.04, 0.3), (x0 + 0.12 + 1.27, yc + sg * 0.95, zt - 0.3), None, PAL["床品米"],
              "F2RA_被子垂边_%d" % sg, r, "被子", width=0.015)
    bbox_((0.25, 1.92, 0.07), (x0 + 0.12 + 0.63, yc, zt - 0.005), None, PAL["床品白"], "F2RA_被子翻边", r,
          "被子翻边", width=0.03)
    # 床尾搭毯：盖在床尾上 + 垂下来
    bbox_((0.5, 2.0, 0.025), (x1 - 0.42, yc, zt + 0.055), None, PAL["毯子玫瑰灰"], "F2RA_床尾毯", r, "床尾搭毯",
          width=0.01)
    bbox_((0.025, 2.0, 0.38), (x0 + 0.12 + 2.0 + 0.015, yc, F + 0.4), None, PAL["毯子玫瑰灰"], "F2RA_床尾毯垂", r,
          "床尾搭毯", width=0.01)
    # 枕头：两只大枕靠床头斜放 + 两只小方枕
    for sg in (-1, 1):
        o = kit.beveled_box((0.18, 0.72, 0.5), (x0 + 0.28, yc + sg * 0.42, zt), (0, -18, 0), PAL["床品白"],
                            "F2RA_大枕_%d" % sg, anchor="bottom", width=0.07)
        tg(o, r, "枕头")
        o = kit.beveled_box((0.14, 0.5, 0.36), (x0 + 0.45, yc + sg * 0.3, zt), (0, -14, 0), PAL["香槟丝绒"],
                            "F2RA_靠枕_%d" % sg, anchor="bottom", width=0.06)
        tg(o, r, "靠枕")
    # 床幔：床头两柱挂纱帐 + 顶上一层纱
    for sg in (-1, 1):
        vs, fs = [], []
        for i in range(9):
            u = i / 8
            yy = yc + sg * (W / 2 - 0.02) - sg * 0.0
            xx = x0 + 0.02 + 0.5 * u
            wv = 0.03 * math.sin(u * math.pi * 6)
            vs.append((xx, yy + sg * wv, F + 0.3))
            vs.append((xx, yy + sg * wv, F + 2.24))
        for i in range(8):
            fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        tg(mk_mesh("F2RA_床幔_%d" % sg, vs, fs, PAL["纱帐"]), r, "床幔纱帐", role="hanging")
    tg(kit.box((L - 0.1, W - 0.1, 0.01), ((x0 + x1) / 2, yc, F + 2.33), None, PAL["纱帐"], "F2RA_床顶纱",
               anchor="bottom"), r, "床顶纱帐", role="hanging")
    # 床头柜 + 台灯 + 书 + 眼镜位
    for sg, ny in ((-1, yc - W / 2 - 0.34), (1, yc + W / 2 + 0.34)):
        kit.place("nightstand_classic", (xw + 0.215, ny, F), facing_rot(0), room=r, label_zh="床头柜", collide=True)
        D("台灯", (xw + 0.2, ny, F + 0.7), 0, r, "床头台灯")
        kit.light("point", (xw + 0.2, ny, F + 1.18), 12, 2700, size=0.06, name="F2RA_光_床头灯_%d" % sg, room=r)
    D("书摞", (xw + 0.3, yc + W / 2 + 0.36, F + 0.7), 20, r, "床头的书")
    o = kit.box((0.22, 0.16, 0.025), (xw + 0.32, yc - W / 2 - 0.3, F + 0.7), 75, PAL["书2"], "F2RA_床头书_摊开",
                anchor="bottom")
    tg(o, r, "床头的书")
    D("相框", (xw + 0.1, yc - W / 2 - 0.42, F + 0.7), facing_rot(0) - 15, r, "相框（风景照）")
    D("拖鞋", (x0 + 0.95, yc - W / 2 - 0.25, F + 0.012), 95, r, "拖鞋")
    D("拖鞋", (x0 + 1.05, yc + W / 2 + 0.22, F + 0.012), 80, r, "拖鞋")
    # 床下大地毯 + 床尾凳
    rug = kit.beveled_box((2.6, 3.3, 0.012), (x0 + 1.95, yc, F), None, PAL["地毯米"], "F2RA_床下地毯",
                          anchor="bottom", width=0.004)
    tg(rug, r, "羊毛地毯", float_ok=False, role="floor")
    bench((x1 + 0.4, yc), 90, r)
    # 壁炉：西墙北段，中心 y=23.0
    fy = 23.0
    fx = 16.1 + FT
    bw, fd = 1.8, 0.42
    body = [(fx + fd / 2, fy - bw / 2 + 0.14, F + 0.6, fd, 0.28, 1.2, 0), (fx + fd / 2, fy + bw / 2 - 0.14, F + 0.6, fd,
                                                                         0.28, 1.2, 0),
            (fx + fd / 2, fy, F + 1.04, fd, bw - 0.5, 0.32, 0)]
    o = cuboids("F2RA_壁炉大理石框", body, M("白大理石"))
    kit.bevel(o, 0.006)
    tg(o, r, "大理石壁炉", float_ok=False, collide=True, clickable=True)
    bbox_((fd + 0.1, bw + 0.16, 0.06), (fx + (fd + 0.1) / 2, fy, F + 1.2), None, M("白大理石"), "F2RA_壁炉台面", r,
          "壁炉台面", width=0.01)
    inner = [(fx + 0.01, fy, F + 0.44, 0.02, bw - 0.56, 0.88, 0), (fx + 0.17, fy - (bw - 0.56) / 2 + 0.01, F + 0.44,
                                                                    0.32, 0.02, 0.88, 0),
             (fx + 0.17, fy + (bw - 0.56) / 2 - 0.01, F + 0.44, 0.32, 0.02, 0.88, 0),
             (fx + 0.17, fy, F + 0.87, 0.32, bw - 0.56, 0.02, 0)]
    tg(cuboids("F2RA_炉膛", inner, PAL["炉膛黑"]), r, "炉膛")
    bbox_((0.95, bw + 0.3, 0.04), (fx + 0.475, fy, F), None, M("白大理石"), "F2RA_壁炉炉床", r, "壁炉炉床石",
          float_ok=False)
    tg(kit.box((0.3, 0.9, 0.02), (fx + 0.17, fy, F + 0.04), None, PAL["铸铁"], "F2RA_柴架", anchor="bottom"), r,
       "铸铁柴架")
    for i, (dy, dz, a) in enumerate(((-0.18, 0.06, 0), (0.15, 0.06, 0), (0.0, 0.13, 8))):
        lg = kit.cylinder(0.055, 0.6, (fx + 0.12, fy + dy - 0.3, F + dz + 0.055), (90 + a, 0, 0) if False else
                          (-90, 0, a), PAL["木柴"], "F2RA_木柴_%d" % i, segments=10)
        tg(lg, r, "木柴")
    fl = []
    for i in range(5):
        dy = -0.2 + i * 0.1
        fl.append((fx + 0.15, fy + dy, F + 0.3, 0.01, 0.08, 0.22 + 0.06 * (i % 2), 0))
    tg(cuboids("F2RA_火焰", fl, PAL["火焰"]), r, "炉火")
    kit.light("point", (fx + 0.3, fy, F + 0.35), 45, 1800, size=0.2, name="F2RA_光_炉火", room=r)
    # 壁炉上方：金框镜子 + 两只烛台 + 座钟 + 相框
    mx = fx + 0.012
    tg(kit.box((0.04, 1.2, 1.3), (mx + 0.01, fy, F + 1.5), None, PAL["金饰"], "F2RA_壁炉镜框", anchor="bottom"), r,
       "壁炉上方金框镜", role="wall_mounted")
    tg(kit.box((0.01, 1.04, 1.14), (mx + 0.032, fy, F + 1.58), None, M("镜面"), "F2RA_壁炉镜面", anchor="bottom"), r,
       "镜面", role="wall_mounted")
    kit.place("mantel_clock_01", (fx + 0.2, fy, F + 1.26), facing_rot(0), room=r, label_zh="座钟")
    D("相框", (fx + 0.2, fy - 0.62, F + 1.26), facing_rot(0) + 10, r, "相框（风景照）")
    D("花", (fx + 0.2, fy + 0.6, F + 1.26), 0, r, "鲜花")
    # 起居角：两把扶手椅对着壁炉 + 小圆桌 + 落地灯 + 波斯地毯
    kit.place("rug_persian", (17.82, fy, F), 90, room=r, label_zh="波斯地毯")
    for (cx, cy) in ((18.3, 22.3), (18.3, 23.7)):
        phi = math.degrees(math.atan2(fy - cy, (fx + 0.5) - cx))
        kit.place("armchair_01", (cx, cy, F + 0.01), facing_rot(phi), room=r, label_zh="扶手椅", collide=True,
                  clickable=True)
    tx, ty = 18.95, fy
    t1 = kit.lathe([(0.16, 0), (0.18, 0.02), (0.03, 0.06), (0.025, 0.62), (0.05, 0.66), (0, 0.66)], 20,
                   (tx, ty, F + 0.01), None, PAL["胡桃木"], "F2RA_小圆桌腿")
    tg(t1, r, "小圆桌", float_ok=False)
    t2 = kit.cylinder(0.3, 0.03, (tx, ty, F + 0.67), None, M("白大理石"), "F2RA_小圆桌面", segments=36)
    tg(t2, r, "小圆桌", collide=True)
    o = kit.box((0.22, 0.16, 0.03), (tx - 0.05, ty - 0.08, F + 0.7), 30, PAL["书1"], "F2RA_小圆桌书", anchor="bottom")
    tg(o, r, "书")
    cup = kit.lathe([(0, 0), (0.035, 0), (0.045, 0.07), (0.0, 0.07)], 12, (tx + 0.1, ty + 0.1, F + 0.7), None,
                    PAL["陶瓷白"], "F2RA_茶杯")
    tg(cup, r, "茶杯")
    kit.place("floorlamp_1", (18.95, 21.75, F), 0, room=r, label_zh="落地灯")
    kit.light("point", (18.95, 21.75, F + 1.45), 20, 2700, size=0.08, name="F2RA_光_落地灯", room=r)
    # 东墙两窗之间：写字台 + 椅子 + 花 + 相框
    dx_, dy_ = 24.0 - 0.3 - WO, 17.25
    top = bbox_((0.56, 1.2, 0.035), (dx_ - 0.28, dy_, F + 0.74), None, PAL["胡桃木"], "F2RA_写字台面", r, "写字台",
                collide=True)
    bbox_((0.5, 1.12, 0.1), (dx_ - 0.28, dy_, F + 0.64), None, PAL["胡桃木_浅"], "F2RA_写字台抽屉", r, "写字台")
    lg = kit.cylinder(0.025, 0.64, (dx_ - 0.05, dy_ - 0.55, F), None, PAL["胡桃木"], "F2RA_写字台腿", segments=10,
                      r_top=0.018)
    tg(lg, r, "写字台", float_ok=False)
    for (ax, ay) in ((dx_ - 0.51, dy_ - 0.55), (dx_ - 0.05, dy_ + 0.55), (dx_ - 0.51, dy_ + 0.55)):
        tg(kit.dup(lg, (ax, ay, F)), r, "写字台", float_ok=False)
    D("花", (dx_ - 0.2, dy_ + 0.4, F + 0.775), 0, r, "鲜花")
    D("相框", (dx_ - 0.12, dy_ - 0.35, F + 0.775), facing_rot(180) + 20, r, "相框（风景照）")
    D("台灯", (dx_ - 0.2, dy_ - 0.05, F + 0.775), 0, r, "台灯")
    chair_simple((dx_ - 0.95, dy_), 0, r, PAL["香槟丝绒"], "写字椅")
    # 南侧门厅：长凳在东窗下、大绿植、挂画
    bench((23.35, 15.125), 90, r)
    D("绿植", (20.05, 13.55, F), 0, r, "大绿植", float_ok=False)
    art = kit.box((0.035, 0.9, 0.7), (19.6 + FT + 0.02, 15.95 - 0.0, F + 1.35), None, PAL["金饰"], "F2RA_挂画框",
                  anchor="bottom")
    tg(art, r, "挂画（风景油画）", role="wall_mounted")
    tg(kit.box((0.01, 0.8, 0.3), (19.6 + FT + 0.04, 15.95, F + 1.7), None, PAL["画天"], "F2RA_挂画天空",
               anchor="bottom"), r, "挂画（花园风景）", role="wall_mounted")
    tg(kit.box((0.01, 0.8, 0.3), (19.6 + FT + 0.04, 15.95, F + 1.4), None, PAL["画地"], "F2RA_挂画草地",
               anchor="bottom"), r, "挂画（花园风景）", role="wall_mounted")
    # 吊灯 + 灯盘 + 壁灯
    medallion(20.0, 19.0, r, 0.55)
    kit.place("chandelier_01", (20.0, 19.0, C - 0.86), 0, room=r, label_zh="水晶吊灯", role="hanging")
    kit.light("point", (20.0, 19.0, C - 0.75), 110, 2800, size=0.2, name="F2RA_光_主卧吊灯", room=r)
    medallion(21.65, 15.0, r, 0.35)
    kit.place("chandelier_03", (21.65, 15.0, C - 0.68), 0, scale=0.6, room=r, label_zh="小吊灯", role="hanging")
    kit.light("point", (21.65, 15.0, C - 0.6), 45, 2800, size=0.1, name="F2RA_光_主卧门厅", room=r)
    for y_ in (22.15, 23.85):
        D("壁灯", (16.1 + FT + 0.006, y_, F + 1.95), 90, r, "壁灯", role="wall_mounted")
    # 窗帘
    for oid in ("OF2_109", "OF2_110", "OF2_111"):
        curtains(r, oid, PAL["窗帘香槟"], "香槟色丝绸窗帘")


# ------------------------------------------------------------------ 主卧 v2：床头靠东墙两窗之间（落在窗 OF2_111 前），壁炉在北墙落地门东侧
# 2.13 主机位 (20.5,14,6.5)→(18,23,6.2) 只看得到 x≥19.5 一带和北墙东段，所以床和壁炉都挪进这片。
def painting(loc, rot, scale, room, label):
    """真油画：Poly Haven fancy_picture_frame_01（CC0）自带的风景油画画布 + 雕花框。"""
    o = kit.place("frame_fancy_01", loc, rot, scale=scale, room=room, label_zh=label, role="wall_mounted",
                  float_ok=True, clickable=True)
    return o


def master_v2():
    r = "F2_MASTER"
    # v4：床头从东墙（正挡窗 OF2_111，窗台 0.5）搬回西墙（无窗），床朝东
    xh = 16.1 + WO                    # 床头（西墙内）
    yc, L, W = 19.6, 2.25, 1.95

    def X(d):
        return xh + d
    postp = [(0, 0), (0.07, 0), (0.07, 0.12), (0.05, 0.16), (0.045, 0.55), (0.06, 0.6), (0.045, 0.66),
             (0.04, 1.6), (0.05, 1.65), (0.038, 1.7), (0.035, 2.3), (0.05, 2.33), (0.0, 2.42)]
    p = kit.lathe(postp, 16, (X(0.06), yc - W / 2 + 0.06, F), None, PAL["胡桃木"], "F2RA_床柱")
    tg(p, r, "四柱床床柱", float_ok=False)
    for (px, py) in ((X(0.06), yc + W / 2 - 0.06), (X(L - 0.06), yc - W / 2 + 0.06), (X(L - 0.06), yc + W / 2 - 0.06)):
        tg(kit.dup(p, (px, py, F)), r, "四柱床床柱", float_ok=False)
    xm = X(L / 2)
    rails = [(xm, yc - W / 2 + 0.06, F + 2.28, L - 0.1, 0.06, 0.08, 0), (xm, yc + W / 2 - 0.06, F + 2.28, L - 0.1, 0.06, 0.08, 0),
             (X(0.06), yc, F + 2.28, 0.06, W - 0.1, 0.08, 0), (X(L - 0.06), yc, F + 2.28, 0.06, W - 0.1, 0.08, 0),
             (xm, yc - W / 2 + 0.06, F + 0.32, L - 0.12, 0.05, 0.18, 0), (xm, yc + W / 2 - 0.06, F + 0.32, L - 0.12, 0.05, 0.18, 0)]
    tg(cuboids("F2RA_床架横梁", rails, PAL["胡桃木"]), r, "四柱床床架")
    # 床头：扣钉软包 + 胡桃木拱框
    R5.tufted_headboard(X(0.105), yc, W - 0.2, 0.42, 1.6, 1.92, r)
    bbox_((0.06, W - 0.14, 0.5), (X(L - 0.06), yc, F + 0.15), None, PAL["胡桃木"], "F2RA_床尾板", r, "床尾板", width=0.012)
    bbox_((L - 0.2, W - 0.16, 0.08), (xm, yc, F + 0.36), None, PAL["胡桃木"], "F2RA_床板", r, "床板", width=0.005)
    bbox_((2.0, 1.8, 0.26), (X(0.16 + 1.0), yc, F + 0.44), None, PAL["床品白"], "F2RA_床垫", r, "床垫", width=0.05,
          collide=True, clickable=True)
    zt = F + 0.70
    R5.master_bedding(xh, yc, r)
    # 帷幔：床头两柱垂纱 + 床尾两柱厚帷幔挽起 + 顶上褶边帘头 + 顶纱
    for sg in (-1, 1):
        vs, fs = [], []
        for i in range(13):
            u = i / 12
            xx = X(0.03 + 0.55 * u)
            wv = 0.035 * math.sin(u * math.pi * 8)
            vs.append((xx, yc + sg * (W / 2 - 0.02 + wv), F + 0.25))
            vs.append((xx, yc + sg * (W / 2 - 0.02 + wv), F + 2.24))
        for i in range(12):
            fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        tg(mk_mesh("F2RA_床头纱帐_%d" % sg, vs, fs, PAL["纱帐"]), r, "床头纱帐", role="hanging")
        dr = kit.lathe([(0.16, 0.0), (0.1, 0.6), (0.06, 1.05), (0.09, 1.3), (0.14, 2.2)], 14,
                       (X(L - 0.06) - 0.02, yc + sg * (W / 2 - 0.02), F + 0.02), None, PAL["香槟丝绒"], "F2RA_床尾帷幔_%d" % sg)
        tg(dr, r, "床尾挽起的帷幔", float_ok=False)
        tg(kit.cylinder(0.075, 0.06, (X(L - 0.06) - 0.02, yc + sg * (W / 2 - 0.02), F + 1.02), None, PAL["金饰"],
                        "F2RA_帷幔绑带_%d" % sg, segments=14), r, "帷幔绑带")
    val = []
    for (pa, pb) in (((X(0), yc - W / 2), (X(L), yc - W / 2)), ((X(0), yc + W / 2), (X(L), yc + W / 2)),
                     ((X(L), yc - W / 2), (X(L), yc + W / 2))):
        vs, fs = [], []
        n = 28
        for i in range(n + 1):
            u = i / n
            x = pa[0] + (pb[0] - pa[0]) * u
            y = pa[1] + (pb[1] - pa[1]) * u
            off = 0.025 * math.sin(u * math.pi * n / 2)
            ox = off if pa[0] == pb[0] else 0
            oy = off if pa[1] == pb[1] else 0
            vs.append((x + ox, y + oy, F + 2.06))
            vs.append((x + ox, y + oy, F + 2.34))
        for i in range(n):
            fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        val.append(mk_mesh("F2RA_帘头", vs, fs, PAL["香槟丝绒"]))
    tg(join(val, "F2RA_床顶褶边帘头"), r, "床顶褶边帘头", role="hanging")
    tg(kit.box((L - 0.1, W - 0.1, 0.01), (xm, yc, F + 2.33), None, PAL["纱帐"], "F2RA_床顶纱", anchor="bottom"), r,
       "床顶纱帐", role="hanging")
    # 床头柜 + 台灯 + 书 + 相框 + 花 + 拖鞋
    for sg in (-1, 1):
        ny = yc + sg * (W / 2 + 0.34)
        kit.place("nightstand_classic", (X(0.215), ny, F), facing_rot(0), room=r, label_zh="床头柜", collide=True)
        D("台灯", (X(0.12), ny + sg * 0.1, F + 0.7), 0, r, "床头台灯")
        kit.light("point", (X(0.12), ny + sg * 0.1, F + 1.18), 12, 2700, size=0.06, name="F2RA_光_床头灯_%d" % sg, room=r)
    D("书摞", (X(0.32), yc + W / 2 + 0.3, F + 0.7), 20, r, "床头的书")
    R5.open_book("F2RA_床头书_摊开", (X(L + 0.42), yc + 0.08, F + 0.49), 90, PAL["图纸"], PAL["丝绒玫瑰灰"], r,
                 "摊开的画册（孩子画的城堡）", w=0.17, d=0.24)
    R5.gift(X(0.31), yc - W / 2 - 0.36, F + 0.7, r)
    D("花", (X(0.14), yc - W / 2 - 0.22, F + 0.7), 0, r, "床头鲜花")
    D("相框", (X(0.1), yc + W / 2 + 0.5, F + 0.7), facing_rot(0) + 15, r, "相框（风景照）")
    D("拖鞋", (X(1.0), yc - W / 2 - 0.25, F + 0.03), 85, r, "拖鞋")
    D("拖鞋", (X(1.1), yc + W / 2 + 0.24, F + 0.03), 100, r, "拖鞋")
    # 床下厚地毯（带边框）+ 床尾凳 + 凳上一摞书
    rx_ = X(1.75)
    o_ = kit.beveled_box((3.0, 3.0, 0.022), (rx_, yc, F), None, PAL["丝绒玫瑰灰"], "F2RA_床下地毯边", anchor="bottom",
                         width=0.008)
    tg(o_, r, "厚羊毛地毯", float_ok=False, role="floor")
    o_ = kit.beveled_box((2.7, 2.7, 0.026), (rx_, yc, F), None, PAL["地毯主卧"], "F2RA_床下地毯", anchor="bottom",
                         width=0.01)
    R5.planar_uv(o_, rx_, yc, 2.7, 2.7)
    tg(o_, r, "手织花纹厚地毯", float_ok=False, role="floor")
    bench((X(L + 0.42), yc), 90, r, "床尾软包凳")
    R5.bench_shawl(X(L + 0.42), yc, r)
    D("书摞", (X(L + 0.42), yc + 0.38, F + 0.49), 80, r, "书")
    # 壁炉：北墙落地门东侧，面朝南
    fireplace((19.755, 24.7 - FT), 180.0, r)          # v3：居中在门套 19.13 和东墙面 20.38 之间
    # 起居角：两把扶手椅对着炉火 + 小圆桌 + 落地灯 + 波斯地毯
    kit.place("rug_persian", (19.3, 23.0, F), 0, scale=0.84, room=r, label_zh="波斯地毯")   # v3：离炉床 ≥0.3
    for (cx, cy) in ((18.6, 23.25), (19.95, 22.55)):
        phi = math.degrees(math.atan2(24.2 - cy, 19.78 - cx))
        kit.place("armchair_01", (cx, cy, F + 0.01), facing_rot(phi), room=r, label_zh="扶手椅", collide=True,
                  clickable=True)
    tx, ty = 19.05, 22.4
    tg(kit.lathe([(0.16, 0), (0.18, 0.02), (0.03, 0.06), (0.025, 0.62), (0.05, 0.66), (0, 0.66)], 20, (tx, ty, F + 0.01),
                 None, PAL["胡桃木"], "F2RA_小圆桌腿"), r, "小圆桌", float_ok=False)
    tg(kit.cylinder(0.28, 0.03, (tx, ty, F + 0.67), None, M("白大理石"), "F2RA_小圆桌面", segments=36), r, "小圆桌",
       collide=True)
    tg(kit.box((0.22, 0.16, 0.03), (tx - 0.05, ty - 0.06, F + 0.7), 30, PAL["书1"], "F2RA_小圆桌书", anchor="bottom"), r, "书")
    tg(kit.lathe([(0, 0), (0.035, 0), (0.045, 0.07), (0.0, 0.07)], 12, (tx + 0.1, ty + 0.1, F + 0.7), None,
                 PAL["陶瓷白"], "F2RA_茶杯"), r, "茶杯")
    tg(kit.dup(SRC["花"], (tx + 0.12, ty - 0.12, F + 0.7), 0, 0.7), r, "小花瓶")
    kit.place("floorlamp_1", (17.15, 24.3, F), 0, room=r, label_zh="落地灯")
    kit.light("point", (17.15, 24.3, F + 1.45), 20, 2700, size=0.08, name="F2RA_光_落地灯", room=r)
    # 东墙两窗之间（床南侧）：写字台
    dx_, dy_ = 24.0 - 0.3 - WO, 17.25          # v4：居中在两窗之间，离两窗洞各 0.775
    bbox_((0.56, 1.1, 0.035), (dx_ - 0.28, dy_, F + 0.74), None, PAL["胡桃木"], "F2RA_写字台面", r, "写字台", collide=True)
    bbox_((0.5, 1.02, 0.1), (dx_ - 0.28, dy_, F + 0.64), None, PAL["胡桃木_浅"], "F2RA_写字台抽屉", r, "写字台")
    lg = kit.cylinder(0.025, 0.64, (dx_ - 0.05, dy_ - 0.5, F), None, PAL["胡桃木"], "F2RA_写字台腿", segments=10, r_top=0.018)
    tg(lg, r, "写字台", float_ok=False)
    for (ax, ay) in ((dx_ - 0.51, dy_ - 0.5), (dx_ - 0.05, dy_ + 0.5), (dx_ - 0.51, dy_ + 0.5)):
        tg(kit.dup(lg, (ax, ay, F)), r, "写字台", float_ok=False)
    D("花", (dx_ - 0.2, dy_ + 0.35, F + 0.775), 0, r, "鲜花")
    D("台灯", (dx_ - 0.2, dy_ - 0.3, F + 0.775), 0, r, "台灯")
    D("书摞", (dx_ - 0.3, dy_, F + 0.775), 10, r, "书")
    chair_simple((dx_ - 0.95, dy_), 0, r, PAL["香槟丝绒"], "写字椅")
    # v4：五斗柜挪到衣帽间北墙的主卧一面（y 16.6，无窗），朝北；油画挂在它上方
    yd = 16.5 + 0.1 + FT
    kit.place("dresser_vintage", (17.35, yd + WO + 0.5, F), facing_rot(90), room=r, label_zh="复古五斗柜", collide=True)
    D("花", (16.95, yd + 0.4, F + 1.09), 0, r, "鲜花")
    D("相框", (17.75, yd + 0.35, F + 1.09), facing_rot(90), r, "相框（风景照）")
    R5.dresser_top(17.35, yd + 0.55, R5.top_z(17.35, yd + 0.55, F + 2.0, F + 1.09), r)
    painting((17.35, yd + 0.025, F + 1.45), 180, 2.0, r, "油画（风景）")
    bk = cuboids("F2RA_主卧书柜", [(16.1 + WO + 0.2, 22.6, F + 1.1, 0.4, 2.0, 2.2, 0)], PAL["胡桃木"])
    kit.bevel(bk, 0.008)
    tg(bk, r, "胡桃木书柜", float_ok=False, collide=True, x_note="顶部用防倾倒带固定在墙上")
    anti_tip(16.1 + FT, 22.6, F + 2.2, 0, r, 1.0)
    for i, zz in enumerate((0.15, 0.55, 0.95, 1.35, 1.75)):
        tg(kit.box((0.36, 1.9, 0.02), (16.1 + WO + 0.22, 22.6, F + zz), None, PAL["胡桃木_浅"], "F2RA_书柜层板",
                   anchor="bottom"), r, "书柜层板")
        books_row(16.1 + WO + 0.32, 21.7, F + zz + 0.02, 90, 1.75, r, "F2RA_书柜书_%d" % i, depth=0.22, seed=30 + i)
    # 南侧门厅：油画（主机位左前景）、窗下长凳、大绿植
    painting((19.6 + FT + 0.02, 15.9, F + 1.25), 90, 1.7, r, "油画（风景）")
    bench((19.6 + FT + 0.25, 15.95), 90, r, "软包长凳")      # v4：从窗 OF2_110 下挪到门厅西墙
    D("绿植", (20.05, 13.55, F), 0, r, "大绿植", float_ok=False)
    D("绿植", (23.35, 21.1, F), 30, r, "绿植", float_ok=False)
    # 吊灯 + 壁灯
    medallion(20.3, 19.4, r, 0.55)
    kit.place("chandelier_01", (20.3, 19.4, C - 0.86), 0, room=r, label_zh="水晶吊灯", role="hanging")
    kit.light("point", (20.3, 19.4, C - 0.75), 110, 2800, size=0.2, name="F2RA_光_主卧吊灯", room=r)
    medallion(21.65, 15.0, r, 0.35)
    kit.place("chandelier_03", (21.65, 15.0, C - 0.68), 0, scale=0.6, room=r, label_zh="小吊灯", role="hanging")
    kit.light("point", (21.65, 15.0, C - 0.6), 45, 2800, size=0.1, name="F2RA_光_主卧门厅", room=r)
    # 窗帘 + 纱帘（落地门东侧靠壁炉，只挂西半幅）
    curtains(r, "OF2_109", PAL["窗帘香槟"], "香槟色丝绸窗帘", sides=(-1,), sheer=None)   # v3：落地门紧挨壁炉，不挂纱帘
    for oid in ("OF2_110", "OF2_111"):
        curtains(r, oid, PAL["窗帘香槟"], "香槟色丝绸窗帘", sheer=PAL["纱帘白"])


def fireplace(c, rot, r):
    """壁炉：c = 墙面（饰面）上的中心点，rot = 朝房间的方向角 - 90（局部 +y 朝房间）。"""
    # v3：缩窄到 1.0 m（门套 x 19.13 到东墙面 20.38 只有 1.25 m），玻璃封闭式燃气壁炉，炉前落地金属火屏
    T = TR(c[0], c[1], rot)
    yaw = rot
    bw, fd = 1.0, 0.4
    ow, oh = 0.6, 0.6                       # 炉口宽、高（玻璃门）
    FP["炉口"] = (T(-ow / 2, fd), T(ow / 2, fd))

    def B(u, v, z, su, sv, sz):
        x, y = T(u, v)
        return (x, y, z, su, sv, sz, yaw)
    leg = (bw - ow) / 2
    body = [B(-bw / 2 + leg / 2, fd / 2, F + 0.55, leg, fd, 1.1), B(bw / 2 - leg / 2, fd / 2, F + 0.55, leg, fd, 1.1),
            B(0, fd / 2, F + (oh + 1.1) / 2, ow, fd, 1.1 - oh)]
    o = cuboids("F2RA_壁炉大理石框", body, M("白大理石"))
    kit.bevel(o, 0.006)
    tg(o, r, "大理石壁炉（玻璃封闭式燃气炉）", float_ok=False, collide=True, clickable=True,
       x_note="玻璃封闭式燃气壁炉，炉口有钢化玻璃门，前面落地金属火屏")
    x, y = T(0, (fd + 0.06) / 2)
    bbox_((bw + 0.14, fd + 0.06, 0.06), (x, y, F + 1.1), yaw, M("白大理石"), "F2RA_壁炉台面", r, "壁炉台面", width=0.01)
    inner = [B(0, 0.01, F + oh / 2, ow, 0.02, oh), B(-ow / 2 + 0.01, fd * 0.5, F + oh / 2, 0.02, fd * 0.96, oh),
             B(ow / 2 - 0.01, fd * 0.5, F + oh / 2, 0.02, fd * 0.96, oh), B(0, fd * 0.5, F + oh - 0.01, ow, fd * 0.96, 0.02)]
    tg(cuboids("F2RA_炉膛", inner, PAL["炉膛黑"]), r, "炉膛（黑色内胆）")
    # 炉口钢化玻璃门 + 黑框
    x, y = T(0, fd - 0.01)
    tg(kit.box((ow, 0.008, oh), (x, y, F), yaw, M("玻璃_清"), "F2RA_壁炉玻璃门", anchor="bottom"), r, "壁炉钢化玻璃门",
       role="glass", float_ok=False)
    gf = [B(0, fd, F + oh - 0.015, ow + 0.04, 0.02, 0.03), B(0, fd, F + 0.015, ow + 0.04, 0.02, 0.03),
          B(-ow / 2 - 0.005, fd, F + oh / 2, 0.03, 0.02, oh), B(ow / 2 + 0.005, fd, F + oh / 2, 0.03, 0.02, oh)]
    tg(cuboids("F2RA_壁炉玻璃门框", gf, PAL["铸铁"]), r, "玻璃门框")
    # 陶瓷假柴 + 燃烧盘（燃气炉里的）
    x, y = T(0, fd * 0.5)
    tg(kit.box((ow - 0.08, fd * 0.6, 0.03), (x, y, F), yaw, PAL["铸铁"], "F2RA_燃烧盘", anchor="bottom"), r, "燃烧盘")
    for i, (du, dz) in enumerate(((-0.1, 0.06), (0.1, 0.06), (0.0, 0.12))):
        x, y = T(du - 0.2, fd * 0.45)
        lg = kit.cylinder(0.04, 0.4, (x, y, F + dz), (0, 90, yaw + (6 if i == 2 else 0)), PAL["木柴"],
                          "F2RA_陶瓷假柴_%d" % i, segments=10)
        tg(lg, r, "陶瓷假柴")
    # 火焰形发光片：外焰橙、内焰黄（两层叠出橙色渐变），泪滴形
    for layer, (key, sc, dv) in enumerate((("火焰", 1.0, 0.0), ("火焰芯", 0.55, -0.012))):
        vs, fs = [], []
        for k, (du, hh) in enumerate(((-0.17, 0.2), (-0.08, 0.27), (0.02, 0.31), (0.11, 0.25), (0.19, 0.18))):
            b = len(vs)
            ctr = T(du, fd * 0.5 + dv)
            n = 10
            vs.append((ctr[0], ctr[1], F + 0.1))
            for j in range(n + 1):
                a = math.pi * j / n
                wv = 0.045 * sc * math.sin(a) * (1.0 - 0.5 * j / n)
                zz = F + 0.1 + hh * sc * (1 - math.cos(a)) / 2 * 1.0
                p = T(du - wv * (1 if j < n / 2 else -1), fd * 0.5 + dv)
                vs.append((p[0], p[1], zz))
            vs.append((ctr[0], ctr[1], F + 0.1 + hh * sc * 1.05))
            for j in range(n):
                fs.append((b, b + 1 + j, b + 2 + j))
        o = mk_mesh("F2RA_火焰形发光片_%d" % layer, vs, fs, PAL[key])
        PAL[key].use_backface_culling = False
        tg(o, r, "炉火（火焰形发光片）")
    x, y = T(0, fd + 0.05)                  # v3：灯放到玻璃门外一点、调到 6 W，炉膛里不再照成一片白
    kit.light("point", (x, y, F + 0.3), 6, 1900, size=0.15, name="F2RA_光_炉火", room=r)
    x, y = T(0, 0.35)
    bbox_((bw + 0.1, 0.7, 0.04), (x, y, F), yaw, M("白大理石"), "F2RA_壁炉炉床", r, "壁炉炉床石", float_ok=False)
    FP["炉床前沿"] = T(0, 0.7)
    # 落地金属火屏：三折，中间 0.64 宽带小门，两翼各 0.22 斜收；总宽 1.06，高 0.74，黑铁框 + 网面
    sv = fd + 0.17                          # 火屏离炉口 0.17 m，站在炉床上
    hs = 0.74
    frame, bars = [], []
    pts = [(-0.53, sv - 0.14), (-0.32, sv), (0.32, sv), (0.53, sv - 0.14)]
    for a_, b_ in zip(pts, pts[1:]):
        pa, pb = T(*a_), T(*b_)
        L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        ang = math.degrees(math.atan2(pb[1] - pa[1], pb[0] - pa[0]))
        mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
        for zz in (F + 0.06, F + hs - 0.012):
            frame.append((mx, my, zz, L, 0.018, 0.024, ang))
        for p_ in (pa, pb):
            frame.append((p_[0], p_[1], F + 0.04 + hs / 2, 0.022, 0.022, hs - 0.04, 0))
        k = max(2, int(L / 0.045))
        for i in range(1, k):
            u = i / k
            bars.append((pa[0] + (pb[0] - pa[0]) * u, pa[1] + (pb[1] - pa[1]) * u, F + 0.06 + (hs - 0.08) / 2,
                         0.006, 0.006, hs - 0.08, 0))
    for p_ in pts:
        q_ = T(*p_)
        frame.append((q_[0], q_[1], F + 0.02, 0.06, 0.06, 0.04, 0))
    # 中间小门：门缝 + 小把手
    dpa, dpb = T(-0.16, sv + 0.012), T(0.16, sv + 0.012)
    frame.append(((dpa[0] + dpb[0]) / 2, (dpa[1] + dpb[1]) / 2, F + 0.38, 0.33, 0.01, 0.012, yaw))
    for p_ in (dpa, dpb):
        frame.append((p_[0], p_[1], F + 0.22, 0.012, 0.01, 0.33, 0))
    hp = T(0.12, sv + 0.03)
    frame.append((hp[0], hp[1], F + 0.3, 0.02, 0.03, 0.05, 0))
    fs_ = cuboids("F2RA_火屏框", frame, PAL["铸铁"])
    tg(fs_, r, "落地金属火屏（三折，带小门）", float_ok=False, collide=True, clickable=True,
       x_note="宽 1.06 m、高 0.74 m，网面，离炉口 0.17 m，中间小门添柴看火用")
    tg(cuboids("F2RA_火屏网", bars, PAL["火屏网"]), r, "火屏网面", float_ok=True)
    FP["火屏"] = (T(-0.53, sv - 0.14), T(0.53, sv - 0.14), T(0, sv))
    # 上方金框镜、座钟、烛台、花、相框
    x, y = T(0, 0.02)
    tg(kit.box((0.8, 0.04, 1.2), (x, y, F + 1.4), yaw, PAL["金饰"], "F2RA_壁炉镜框", anchor="bottom"), r, "壁炉上方金框镜",
       role="wall_mounted")
    x, y = T(0, 0.042)
    tg(kit.box((0.68, 0.01, 1.06), (x, y, F + 1.47), yaw, M("镜面"), "F2RA_壁炉镜面", anchor="bottom"), r, "镜面",
       role="wall_mounted")
    x, y = T(0, 0.2)
    kit.place("mantel_clock_01", (x, y, F + 1.16), facing_rot(yaw + 90), room=r, label_zh="座钟")
    x, y = T(-0.42, 0.2)
    D("花", (x, y, F + 1.16), 0, r, "鲜花")
    x, y = T(0.42, 0.2)
    D("相框", (x, y, F + 1.16), facing_rot(yaw + 90) - 10, r, "相框（风景照）")
    for du in (-0.24, 0.24):
        x, y = T(du, 0.22)
        tg(kit.lathe([(0, 0), (0.04, 0), (0.012, 0.03), (0.01, 0.2), (0.03, 0.22), (0.012, 0.22), (0.012, 0.32),
                      (0, 0.32)], 12, (x, y, F + 1.16), None, PAL["金饰"], "F2RA_烛台"), r, "黄铜烛台")
    for dv in (-1, 1):
        x, y = T(dv * 0.52, 0.01)
        D("壁灯", (x, y, F + 1.9), yaw - 180, r, "壁灯", role="wall_mounted")
        FP.setdefault("壁灯", []).append((x, y))


def anti_tip(xw, yc, ztop, rot, room, half):
    """高柜防倾倒件：柜顶后沿两条金属带，一头压在柜顶、一头折上墙用螺钉固定。xw = 墙面（饰面）x，柜在 +x 一侧。"""
    bx = []
    for dy in (-half * 0.7, half * 0.7):
        bx.append((xw + 0.06, yc + dy, ztop + 0.003, 0.12, 0.03, 0.006, 0))        # 压在柜顶的一段
        bx.append((xw + 0.003, yc + dy, ztop + 0.05, 0.006, 0.03, 0.1, 0))          # 折上墙的一段
        bx.append((xw + 0.008, yc + dy, ztop + 0.085, 0.008, 0.014, 0.014, 0))      # 墙上螺钉头
    o = cuboids("F2RA_防倾倒带", bx, PAL["镀铬"])
    tg(o, room, "防倾倒带（柜顶固定在墙上）", role="wall_mounted", x_note="顶部用防倾倒带固定在墙上")
    return o


def chair_simple(loc, phi, room, fab, label):
    """软包单椅：正面朝 phi。"""
    T = TR(loc[0], loc[1], phi)
    rot = phi
    parts_ = []
    for lx, ly in ((0.2, 0.2), (0.2, -0.2), (-0.2, 0.2), (-0.2, -0.2)):
        x, y = T(lx, ly)
        parts_.append(kit.cylinder(0.018, 0.44, (x, y, F), None, PAL["胡桃木"], "椅腿", segments=8, r_top=0.014))
    seat = kit.beveled_box((0.48, 0.48, 0.08), (loc[0], loc[1], F + 0.44), rot, fab, "椅面", anchor="bottom",
                           width=0.025)
    bx, by = T(-0.22, 0)
    back = kit.beveled_box((0.06, 0.44, 0.5), (bx, by, F + 0.52), rot, fab, "椅背", anchor="bottom", width=0.025)
    o = join(parts_ + [seat, back], "F2RA_%s" % label)
    tg(o, room, label, float_ok=False, collide=True)
    return o


def bench(loc, rot, room, label="软包长凳"):
    T = TR(loc[0], loc[1], rot)
    parts_ = []
    for lx in (-0.5, 0.5):
        for ly in (-0.15, 0.15):
            x, y = T(lx, ly)
            parts_.append(kit.cylinder(0.02, 0.4, (x, y, F), None, PAL["金饰"], "凳腿", segments=8))
    parts_.append(kit.beveled_box((1.15, 0.4, 0.09), (loc[0], loc[1], F + 0.4), rot, PAL["香槟丝绒"], "凳面",
                                  anchor="bottom", width=0.03))
    o = join(parts_, "F2RA_长凳")
    tg(o, room, label, float_ok=False, collide=True)


# ------------------------------------------------------------------ 衣帽间
def closet():
    r = "F2_MASTER_CLOSET"
    xw, ys, yn, xe = 16.1 + FT, 13.1 + FT, 16.4 - FT, 19.4 - FT
    H = 2.45
    dpt = 0.6
    # 西墙：开放式衣柜（4 格：挂衣 2、层板 1、长衣 1）
    def run(x0, y0, along, length, inward, bays, name):
        """along/inward 是单位向量；bays = [种类, ...]。"""
        ax, ay = along
        nx_, ny_ = inward
        bw = length / len(bays)
        boxes = []
        rot = math.degrees(math.atan2(ay, ax))
        def Q(s, d):
            return (x0 + ax * s + nx_ * d, y0 + ay * s + ny_ * d)
        # 背板、顶板、底座、竖板
        c = Q(length / 2, 0.01)
        boxes.append((c[0], c[1], F + H / 2, length, 0.02, H, rot))
        c = Q(length / 2, dpt / 2)
        boxes.append((c[0], c[1], F + H - 0.02, length, dpt, 0.04, rot))
        boxes.append((c[0], c[1], F + 0.05, length, dpt - 0.04, 0.1, rot))
        for i in range(len(bays) + 1):
            c = Q(i * bw if 0 < i < len(bays) else (0.015 if i == 0 else length - 0.015), dpt / 2)
            boxes.append((c[0], c[1], F + H / 2, 0.03, dpt, H, rot + 0))
        carc = cuboids("F2RA_衣柜柜体_" + name, boxes, PAL["胡桃木"])
        tg(carc, r, "胡桃木衣柜", float_ok=False, collide=True, clickable=True)
        crown = cuboids("F2RA_衣柜顶线_" + name, [(Q(length / 2, dpt / 2 + 0.02)[0], Q(length / 2, dpt / 2 + 0.02)[1],
                                               F + H + 0.03, length, dpt + 0.06, 0.06, rot)], PAL["胡桃木_浅"])
        tg(crown, r, "衣柜顶线")
        rnd = random.Random(len(name))
        rnd2 = random.Random(1000 + len(name))      # 只管形状，不动上面的颜色和尺寸序列
        hang = []
        shelf, rods, clothes, shoes, doors = [], [], {}, {}, []
        for i, kind in enumerate(bays):
            s0 = i * bw + 0.03
            s1 = (i + 1) * bw - 0.03
            sm = (s0 + s1) / 2
            # 鞋架（底部两层板上的鞋，关门的格不放）
            for lvl, zz in enumerate((0.14, 0.34) if kind != "门" else ()):
                c = Q(sm, dpt / 2)
                shelf.append((c[0], c[1], F + zz, s1 - s0, dpt - 0.06, 0.02, rot))
                s = s0 + 0.04
                while s + 0.22 < s1:
                    c1 = Q(s + 0.05, dpt * 0.52)
                    c2 = Q(s + 0.15, dpt * 0.52)
                    k_ = rnd.randrange(3)
                    for cc in (c1, c2):
                        shoes.setdefault(k_, []).append(R5.shoe((cc[0], cc[1], F + zz + 0.01), rot, rnd2))
                    s += 0.26
            if kind in ("挂", "长"):
                zr = F + (1.95 if kind == "长" else 1.85)
                c = Q(sm, dpt / 2)
                rods.append((c[0], c[1], zr, s1 - s0, 0.025, 0.025, rot))
                c = Q(sm, dpt / 2)
                shelf.append((c[0], c[1], zr + 0.16, s1 - s0, dpt - 0.06, 0.025, rot))
                n = int((s1 - s0 - 0.08) / 0.07)
                for j in range(n):
                    s = s0 + 0.06 + j * 0.07
                    hh = (1.25 if kind == "长" else 0.85) * rnd.uniform(0.85, 1.05)
                    c = Q(s, dpt / 2)
                    col = rnd.randrange(8)
                    clothes.setdefault(col, []).append(R5.garment((c[0], c[1], zr - 0.03), rot, hh, rnd2))
                    hang.append((c[0], c[1], zr, rot))
            elif kind == "板":
                for zz in (0.75, 1.1, 1.45, 1.8, 2.1):
                    c = Q(sm, dpt / 2)
                    shelf.append((c[0], c[1], F + zz, s1 - s0, dpt - 0.06, 0.02, rot))
                    s = s0 + 0.05
                    while s + 0.28 < s1:
                        col = rnd.randrange(8)
                        cc = Q(s + 0.14, dpt * 0.5)
                        nst = rnd.randint(2, 4)
                        for q in range(nst):
                            clothes.setdefault(col, []).append(R5.folded((cc[0], cc[1], F + zz + 0.01 + 0.045 * q + 0.0225),
                                                                         rot, rnd2))
                        s += 0.32
            elif kind == "门":
                for sg in (-1, 1):
                    c = Q(sm + sg * (s1 - s0) / 4, dpt + 0.012)
                    doors.append((c[0], c[1], F + 0.12 + (H - 0.16) / 2, (s1 - s0) / 2 - 0.006, 0.024, H - 0.2, rot))
        tg(cuboids("F2RA_衣柜层板_" + name, shelf, PAL["胡桃木_浅"]), r, "衣柜层板")
        if rods:
            tg(cuboids("F2RA_挂衣杆_" + name, rods, PAL["金饰"]), r, "黄铜挂衣杆")
        for k_, bx in shoes.items():
            o = R5.merged("F2RA_鞋_%s_%d" % (name, k_), bx, PAL["鞋%d" % (k_ + 1)], True)
            tg(o, r, "鞋子")
        for col, bx in clothes.items():
            tg(R5.merged("F2RA_衣服_%s_%d" % (name, col), bx, PAL["衣%d" % col]), r, "挂着和叠好的衣服")
        R5.hangers("F2RA_衣架_" + name, hang, r)
        if doors:
            d = cuboids("F2RA_衣柜门_" + name, doors, PAL["胡桃木"])
            kit.bevel(d, 0.004)
            tg(d, r, "胡桃木柜门")
    run(xw + 0.0, ys + 0.01, (0, 1), yn - ys - 0.02, (1, 0), ["挂", "挂", "板", "长"], "西")
    run(xe - 0.01, ys, (-1, 0), xe - xw - dpt - 0.04, (0, 1), ["门", "板", "门", "门"], "南")
    # 北墙：梳妆台 + 镜子 + 凳
    mx = 17.75
    bbox_((1.2, 0.5, 0.04), (mx, yn - WO - 0.22, F + 0.74), None, M("白大理石"), "F2RA_梳妆台面", r, "梳妆台",
          collide=True, clickable=True)
    bbox_((1.16, 0.46, 0.16), (mx, yn - WO - 0.22, F + 0.58), None, PAL["胡桃木"], "F2RA_梳妆台抽屉", r, "梳妆台")
    for sx in (-0.55, 0.55):
        for sy in (-0.19, 0.19):
            tg(kit.cylinder(0.022, 0.58, (mx + sx, yn - WO - 0.22 + sy, F), None, PAL["胡桃木"], "F2RA_梳妆台腿",
                            segments=10, r_top=0.016), r, "梳妆台", float_ok=False)
    tg(kit.box((1.0, 0.04, 1.0), (mx, yn - 0.01, F + 1.0), None, PAL["金饰"], "F2RA_梳妆镜框", anchor="bottom"), r,
       "梳妆镜", role="wall_mounted")
    tg(kit.box((0.9, 0.01, 0.9), (mx, yn - 0.035, F + 1.05), None, M("镜面"), "F2RA_梳妆镜面", anchor="bottom"), r,
       "梳妆镜", role="wall_mounted")
    for i, (px, h_, col) in enumerate(((-0.4, 0.12, "粉色"), (-0.3, 0.09, "金饰"), (0.35, 0.1, "花瓶白"))):
        tg(kit.cylinder(0.03, h_, (mx + px, yn - WO - 0.25, F + 0.78), None, PAL[col], "F2RA_香水瓶_%d" % i,
                        segments=10), r, "香水瓶")
    bbox_((0.24, 0.16, 0.1), (mx + 0.05, yn - WO - 0.22, F + 0.78), None, PAL["香槟丝绒"], "F2RA_首饰盒", r, "首饰盒",
          width=0.01)
    D("花", (mx + 0.5, yn - WO - 0.2, F + 0.78), 0, r, "鲜花")
    st = kit.lathe([(0, 0), (0.2, 0), (0.21, 0.36), (0.22, 0.44), (0.0, 0.47)], 36, (mx, yn - 0.30, F), None,
                   PAL["香槟丝绒"], "F2RA_梳妆凳")
    tg(st, r, "梳妆凳", float_ok=False, collide=True)
    # 中间圆形软凳 + 穿衣镜 + 灯
    ot = kit.lathe([(0, 0), (0.42, 0), (0.45, 0.04), (0.45, 0.38), (0.42, 0.44), (0.0, 0.45)], 36,
                   (17.95, 14.55, F + 0.012), None, PAL["毯子玫瑰灰"], "F2RA_圆软凳")
    tg(ot, r, "圆形软凳", float_ok=False, collide=True)
    rg = kit.cylinder(0.95, 0.012, (17.95, 14.55, F), None, PAL["地毯米"], "F2RA_衣帽间圆地毯", segments=40)
    tg(rg, r, "圆地毯", float_ok=False, role="floor")
    tg(kit.box((0.04, 0.7, 1.75), (xe - 0.02, 15.85, F + 0.15), None, PAL["金饰"], "F2RA_穿衣镜框", anchor="bottom"),
       r, "穿衣镜", role="wall_mounted")
    tg(kit.box((0.01, 0.6, 1.65), (xe - 0.045, 15.85, F + 0.2), None, M("镜面"), "F2RA_穿衣镜面", anchor="bottom"), r,
       "穿衣镜", role="wall_mounted")
    medallion(17.9, 14.85, r, 0.35)
    kit.place("chandelier_03", (17.9, 14.85, C - 0.68), 0, scale=0.6, room=r, label_zh="小水晶吊灯", role="hanging")
    kit.light("point", (17.9, 14.85, C - 0.6), 50, 3000, size=0.1, name="F2RA_光_衣帽间", room=r)
    R5.downlight("F2RA_衣柜筒灯", 17.0, 15.0, r)
    kit.light("point", (17.0, 15.0, C - 0.08), 15, 3000, size=0.06, name="F2RA_光_衣柜", room=r)


# ------------------------------------------------------------------ 东北塔圆形浴室
def polar(ang, rr):
    return (TOWER_C[0] + rr * math.cos(math.radians(ang)), TOWER_C[1] + rr * math.sin(math.radians(ang)))


def tower_bath():
    r = "F2_MASTER_TOWER"
    # 独立浴缸：正对 11.25° 的弧形窗，长边沿切线
    tx, ty = polar(11.25, 2.05)
    tub = kit.place("bathtub_freestanding", (tx, ty, F), 101.25, room=r, label_zh="独立浴缸", collide=True, clickable=True)
    # 浴缸托盘：书 + 蜡烛
    tr_ = kit.box((0.86, 0.16, 0.02), (tx, ty, F + 0.575), 11.25, PAL["胡桃木_浅"], "F2RA_浴缸托盘", anchor="bottom")
    tg(tr_, r, "浴缸托盘")
    for i, d_ in enumerate((-0.2, 0.15)):
        x, y = tx + d_ * math.cos(math.radians(11.25)), ty + d_ * math.sin(math.radians(11.25))
        tg(kit.cylinder(0.035, 0.08, (x, y, F + 0.595), None, PAL["玫瑰白"], "F2RA_蜡烛_%d" % i, segments=12), r,
           "蜡烛")
    # 小凳 + 叠好的浴巾（v3：从浴缸边窗下挪到洗手台北头，孩子不能踩凳上窗）
    sx, sy = STOOL_TOWER
    tg(kit.lathe([(0, 0), (0.17, 0), (0.12, 0.05), (0.08, 0.4), (0.19, 0.43), (0.0, 0.45)], 20, (sx, sy, F), None,
                 M("白大理石"), "F2RA_洗手台边小凳"), r, "大理石小凳（洗手台边）", float_ok=False)
    D("毛巾叠", (sx, sy, F + 0.45), -12, r, "叠好的浴巾")
    bm = kit.beveled_box((1.15, 0.68, 0.045), polar(11.25, 1.28) + (F,), 101.25, PAL["毛巾粉"], "F2RA_浴垫",
                         anchor="bottom", width=0.018)
    tg(bm, r, "厚浴垫", float_ok=False, role="floor")
    R5.bath_corner(polar(44, 2.3), 44 + 180, polar(-9, 1.42), r)
    # 双洗手台：西墙 x=20.5 内侧
    xw = 20.5 + 0.1 + FT
    y0, y1 = 22.35, 24.65
    yc = (y0 + y1) / 2
    cab = bbox_((0.56, y1 - y0, 0.78), (xw + 0.03 + 0.28, yc, F + 0.08), None, PAL["胡桃木"], "F2RA_洗手台柜", r,
                "胡桃木双洗手台", width=0.008, float_ok=True, collide=True, clickable=True)
    bbox_((0.5, y1 - y0 - 0.06, 0.08), (xw + 0.03 + 0.27, yc, F), None, PAL["胡桃木_浅"], "F2RA_洗手台踢脚", r,
          "洗手台", float_ok=False)
    doors = []
    for i in range(4):
        dy = y0 + 0.03 + (i + 0.5) * (y1 - y0 - 0.06) / 4
        doors.append((xw + 0.6, dy, F + 0.47, 0.02, (y1 - y0 - 0.06) / 4 - 0.01, 0.7, 0))
    d = cuboids("F2RA_洗手台柜门", doors, PAL["胡桃木_浅"])
    kit.bevel(d, 0.004)
    tg(d, r, "柜门")
    bys = (22.9, 23.65)      # v6：斜墙从 y=23.954 起，右镜框右边停在 23.95
    holes = [[(xw + 0.33 + 0.2 * math.cos(a * math.pi / 12), by + 0.16 * math.sin(a * math.pi / 12)) for a in range(24)]
             for by in bys]
    top = kit.extrude_polygon([(xw + 0.0, y0 - 0.03), (xw + 0.64, y0 - 0.03), (xw + 0.64, y1 + 0.03),
                               (xw + 0.0, y1 + 0.03)], F + 0.86, F + 0.89, M("白大理石"), "F2RA_洗手台面", holes=holes)
    tg(top, r, "大理石台面", collide=True)
    for i, by in enumerate(bys):
        bs = kit.lathe([(0.0, 0.0), (0.12, 0.0), (0.18, 0.06), (0.2, 0.14), (0.21, 0.15), (0.0, 0.15)], 24,
                       (xw + 0.33, by, F + 0.74), None, PAL["陶瓷白"], "F2RA_台盆_%d" % i)
        bs.scale = (1.0, 0.8, 1.0)
        tg(bs, r, "台盆")
        fp = kit.cylinder(0.018, 0.25, (xw + 0.08, by, F + 0.89), None, PAL["金饰"], "F2RA_龙头_%d" % i, segments=10)
        tg(fp, r, "黄铜龙头")
        sp = kit.box((0.16, 0.025, 0.025), (xw + 0.16, by, F + 1.12), None, PAL["金饰"], "F2RA_龙头嘴_%d" % i)
        tg(sp, r, "黄铜龙头")
        # 拱顶金框镜
        fr = kit.extrude_polygon([(s, t) for s, t in kit.arch_outline(0.6, 1.05, 12, "arch", 0.0)], 0, 0.03,
                                 PAL["金饰"], "F2RA_镜框_%d" % i)
        fr.rotation_euler = (math.radians(90), 0, math.radians(90))
        fr.location = (xw + 0.0, by, F + 1.2 + 0.525)
        tg(fr, r, "拱顶金框镜", role="wall_mounted")
        mi = kit.extrude_polygon([(s, t) for s, t in kit.arch_outline(0.52, 0.95, 12, "arch", 0.0)], 0, 0.006,
                                 M("镜面"), "F2RA_镜面_%d" % i)
        mi.rotation_euler = (math.radians(90), 0, math.radians(90))
        mi.location = (xw + 0.032, by, F + 1.25 + 0.475)
        tg(mi, r, "镜子", role="wall_mounted")
    D("壁灯", (xw + 0.006, 23.275, F + 1.9), 90, r, "壁灯", role="wall_mounted")
    D("壁灯", (xw + 0.006, y0 - 0.12, F + 1.9), 90, r, "壁灯", role="wall_mounted")
    # 合装小修（第七件，检查-v4 P2-1）：这只在斜墙段 e12 上，饰面从 (20.598, 23.954) 斜到 (21.051, 26.232)；
    # 原按直墙 x = xw 放，灯座埋进斜墙 0.08–0.10。改成灯座背面贴斜墙面外 0.006，朝向跟斜墙法向（yaw 90 − 11.25°）
    yl = y1 - 0.1
    ex, ey = 21.051 - 20.598, 26.232 - 23.954
    ln = math.hypot(ex, ey)
    nx, ny = ey / ln, -ex / ln                        # 斜墙朝屋里的法向
    xs = 20.598 + (yl - 23.954) * ex / ey             # 斜墙面在 yl 处的 x
    D("壁灯", (xs + 0.028 * nx, yl + 0.028 * ny, F + 1.9), 90 + math.degrees(math.atan2(ny, nx)), r, "壁灯",   # 墙板厚 0.02
      role="wall_mounted")   # v4（A11）：原 y1+0.12 伸进北外墙转角
    D("花", (xw + 0.15, 23.275, F + 0.89), 0, r, "鲜花")
    tg(kit.cylinder(0.04, 0.16, (xw + 0.12, 24.1, F + 0.89), None, PAL["玫瑰白"], "F2RA_香皂瓶", segments=10), r,
       "洗手液")
    tg(kit.cylinder(0.04, 0.16, (xw + 0.12, yc + 0.3, F + 0.89), None, PAL["玫瑰白"], "F2RA_香皂瓶2", segments=10),
       r, "洗手液")
    # 马桶：西南角（拱门西侧墙后），朝东；和洗手台之间一道磨砂玻璃隔断。从主卧穿过拱门看不到
    kit.place("toilet_modern", (xw + 0.03 + 0.384, 21.6 + FT + 0.03 + 0.2165 + 0.04, F), facing_rot(0), room=r,
              label_zh="马桶", collide=True)
    gp = kit.box((0.85, 0.02, 1.6), (xw + 0.425, 22.30, F), None, PAL["磨砂玻璃"], "F2RA_磨砂隔断", anchor="bottom")
    tg(gp, r, "磨砂玻璃隔断", float_ok=False, role="glass")
    tg(kit.cylinder(0.06, 0.1, (xw + 0.01, 21.6 + FT + 0.55, F + 0.7), (0, 90, 0), PAL["金饰"], "F2RA_塔纸巾架",
                    segments=12), r, "纸巾架", role="wall_mounted")
    # 123.75° 的无窗墙段：软包长凳 + 叠好的浴袍
    bx_, by_ = polar(123.75, TOWER_RI - 0.32)
    bench((bx_, by_), 33.75, r)
    D("毛巾叠", (bx_, by_, F + 0.49), 33.75, r, "叠好的浴袍")
    # 墙下段大理石护墙（离地 0.85，窗台 0.9 以下）
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 0.85):
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.008)
            o = kit.box((s1 - s0, 0.016, 0.85), (q[0], q[1], F), rot, M("白大理石"), "F2RA_大理石护墙_%s" % fn,
                        anchor="bottom")
            tg(o, r, "大理石护墙", role="wall")
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.02)
            o = kit.box((s1 - s0, 0.03, 0.03), (q[0], q[1], F + 0.85), rot, PAL["金饰"], "F2RA_护墙压条_%s" % fn,
                        anchor="bottom")
            tg(o, r, "黄铜压条", role="wall_mounted")
    # 毛巾架：-56.25° 的无窗墙段，落地式黄铜架 + 浴巾
    ang = -56.25
    cx_, cy_ = polar(ang, TOWER_RI - 0.16)
    td = ang + 90
    T = TR(cx_, cy_, td)
    rk = []
    for lx in (-0.32, 0.32):
        x, y = T(lx, 0)
        rk.append(kit.cylinder(0.014, 1.1, (x, y, F), None, PAL["金饰"], "架柱", segments=10))
        rk.append(kit.box((0.06, 0.3, 0.02), (x, y, F), td, PAL["金饰"], "架脚", anchor="bottom"))
    for zz in (0.55, 0.85, 1.08):
        x, y = T(-0.32, 0)
        rk.append(kit.cylinder(0.01, 0.64, (x, y, F + zz), (0, 90, td), PAL["金饰"], "横杆", segments=8))
    rack = join(rk, "F2RA_毛巾架")
    tg(rack, r, "黄铜毛巾架", float_ok=False)
    tw = []
    for zz, hgt, k in ((0.85, 0.55, "毛巾白"), (1.08, 0.4, "毛巾灰")):
        for side in (-1, 1):
            x, y = T(0, side * 0.02)
            tw.append((x, y, F + zz - hgt / 2, 0.55, 0.012, hgt, td))
    tg(cuboids("F2RA_搭着的浴巾", tw, PAL["毛巾白"]), r, "浴巾")
    # 绿植两盆
    D("绿植", polar(33.75, TOWER_RI - 0.4) + (F,), 0, r, "绿植", float_ok=False)
    D("绿植", polar(168.75, TOWER_RI - 0.45) + (F,), 40, r, "绿植", float_ok=False)
    D("绿植", polar(-101.25, TOWER_RI - 0.35) + (F,), 80, r, "绿植", float_ok=False)
    # 吊灯
    medallion(24.0, 25.0, r, 0.5)
    kit.place("chandelier_01", (24.0, 25.0, C - 0.73), 0, scale=0.85, room=r, label_zh="水晶吊灯", role="hanging")
    kit.light("point", (24.0, 25.0, C - 0.75), 80, 2900, size=0.2, name="F2RA_光_圆形浴室", room=r)
    kit.light("point", (21.3, yc, F + 2.0), 15, 3000, size=0.1, name="F2RA_光_洗手台", room=r)
    R5.tub_water(tub, r)


# ------------------------------------------------------------------ 妹妹卫生间
def sister_bath():
    r = "F2_SISTER_BATH"
    x0, x1, y0, y1 = 13.5 + 0.1 + FT, 16.0 - 0.1 - FT, 13.0 + 0.1 + FT, 17.6 - 0.1 - FT
    # 淋浴：南端，低挡水石 + 玻璃隔断 + 顶喷 + 手持
    ys = 14.35
    tg(kit.box((x1 - x0, 0.06, 0.04), ((x0 + x1) / 2, ys, F), None, M("白大理石"), "F2RA_挡水条", anchor="bottom"), r,
       "淋浴挡水条", float_ok=False)
    tray = kit.box((x1 - x0, ys - y0 - 0.03, 0.012), ((x0 + x1) / 2, (y0 + ys - 0.03) / 2, F), None,
                   PAL["防滑地砖"], "F2RA_淋浴地面", anchor="bottom")
    tg(tray, r, "淋浴区防滑地面", float_ok=False, role="floor")
    gl = kit.box((1.3, 0.012, 1.95), (x0 + 0.65, ys + 0.01, F + 0.04), None, M("玻璃_清"), "F2RA_淋浴玻璃",
                 anchor="bottom")
    tg(gl, r, "淋浴玻璃隔断", float_ok=False, role="glass")
    tg(kit.box((1.3, 0.03, 0.03), (x0 + 0.65, ys + 0.01, F + 1.99), None, PAL["镀铬"], "F2RA_淋浴玻璃顶框",
               anchor="bottom"), r, "玻璃框", role="wall_mounted")
    sx = (x0 + x1) / 2
    tg(kit.cylinder(0.012, 0.32, (sx, y0 + 0.01, F + 2.05), (-90, 0, 0), PAL["镀铬"], "F2RA_淋浴臂", segments=8), r,
       "淋浴臂", role="wall_mounted")
    tg(kit.cylinder(0.11, 0.015, (sx, y0 + 0.32, F + 2.03), None, PAL["镀铬"], "F2RA_顶喷", segments=24), r, "顶喷花洒",
       role="wall_mounted")
    tg(kit.box((0.08, 0.04, 0.22), (sx + 0.4, y0 + 0.02, F + 0.95), None, PAL["镀铬"], "F2RA_淋浴龙头",
               anchor="bottom"), r, "淋浴龙头（恒温）", role="wall_mounted")
    tg(kit.box((0.35, 0.1, 0.02), (sx - 0.5, y0 + 0.05, F + 1.0), None, PAL["镀铬"], "F2RA_淋浴置物架",
               anchor="bottom"), r, "置物架", role="wall_mounted")
    tg(kit.cylinder(0.035, 0.18, (sx - 0.6, y0 + 0.05, F + 1.02), None, PAL["粉深"], "F2RA_洗发水", segments=10), r,
       "洗发水", float_ok=True)
    # 墙下段粉色瓷砖（1.2 m，四面，门洞让开）
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for s0, s1 in free_intervals(L, ops, 0.06, cond=lambda q: q[4] < 1.2):
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.004)
            o = kit.box((s1 - s0, 0.008, 1.2), (q[0], q[1], F), rot, PAL["粉瓷砖"], "F2RA_墙砖_%s" % fn,
                        anchor="bottom")
            tg(o, r, "粉色釉面墙砖", role="wall")
    # 马桶：西墙，朝东
    kit.place("toilet_modern", (x0 + 0.03 + 0.384, 15.35, F), facing_rot(0), room=r, label_zh="马桶", collide=True)
    tg(kit.cylinder(0.06, 0.1, (x0 + 0.03, 15.85, F + 0.7), (0, 90, 0), PAL["镀铬"], "F2RA_纸巾架", segments=12), r,
       "纸巾架", role="wall_mounted")
    # 矮洗手台（东墙，台面 0.62）+ 小踏凳
    vy = 16.3
    bbox_((0.46, 0.8, 0.5), (x1 - 0.23 - 0.01, vy, F + 0.08), None, PAL["奶白"], "F2RA_矮洗手台柜", r, "矮洗手台",
          collide=True, clickable=True, float_ok=True)
    bbox_((0.42, 0.76, 0.08), (x1 - 0.22, vy, F), None, PAL["粉深"], "F2RA_矮洗手台踢脚", r, "矮洗手台", float_ok=False)
    for sg in (-1, 1):
        bbox_((0.02, 0.37, 0.44), (x1 - 0.47, vy + sg * 0.19, F + 0.11), None, PAL["粉色"], "F2RA_矮台柜门_%d" % sg, r,
              "柜门")
    hole = [[(x1 - 0.24 + 0.15 * math.cos(a * math.pi / 12), vy + 0.18 * math.sin(a * math.pi / 12)) for a in range(24)]]
    tp = kit.extrude_polygon([(x1 - 0.5, vy - 0.42), (x1 - 0.0, vy - 0.42), (x1 - 0.0, vy + 0.42), (x1 - 0.5, vy + 0.42)],
                             F + 0.58, F + 0.61, M("白大理石"), "F2RA_矮洗手台面", holes=hole)
    tg(tp, r, "矮洗手台面（离地 0.61 m）", collide=True)
    bs = kit.lathe([(0.0, 0.0), (0.09, 0.0), (0.15, 0.06), (0.17, 0.13), (0.0, 0.13)], 24, (x1 - 0.24, vy, F + 0.48),
                   None, PAL["陶瓷白"], "F2RA_妹妹台盆")
    bs.scale = (0.9, 1.06, 1.0)
    tg(bs, r, "台盆")
    tg(kit.cylinder(0.015, 0.18, (x1 - 0.05, vy, F + 0.61), None, PAL["镀铬"], "F2RA_妹妹龙头", segments=10), r, "龙头")
    tg(kit.box((0.12, 0.022, 0.022), (x1 - 0.1, vy, F + 0.77), None, PAL["镀铬"], "F2RA_妹妹龙头嘴"), r, "龙头")
    st = []
    st.append(kit.beveled_box((0.4, 0.34, 0.12), (x1 - 0.82, vy, F), None, PAL["粉深"], "踏凳下", anchor="bottom",
                              width=0.02))
    st.append(kit.beveled_box((0.2, 0.34, 0.12), (x1 - 0.72, vy, F + 0.12), None, PAL["粉深"], "踏凳上", anchor="bottom",
                              width=0.02))
    tg(join(st, "F2RA_小踏凳"), r, "两级小踏凳", float_ok=False, collide=True)
    # 圆镜（粉框）、小黄鸭、牙刷杯、毛巾环
    mr = kit.cylinder(0.3, 0.03, (x1 - 0.005, vy, F + 1.25), (0, -90, 0), PAL["粉色"], "F2RA_圆镜框", segments=36)
    tg(mr, r, "圆镜（低装，孩子够得着）", role="wall_mounted")
    mi = kit.cylinder(0.26, 0.006, (x1 - 0.035, vy, F + 1.25), (0, -90, 0), M("镜面"), "F2RA_圆镜面", segments=36)
    tg(mi, r, "镜子", role="wall_mounted")
    kit.place("toy_rubber_duck", (x1 - 0.15, vy - 0.32, F + 0.61), facing_rot(180), scale=0.5, room=r,
              label_zh="小黄鸭")
    tg(kit.cylinder(0.035, 0.1, (x1 - 0.1, vy + 0.33, F + 0.61), None, PAL["粉深"], "F2RA_牙刷杯", segments=12), r,
       "牙刷杯")
    ring = kit.lathe([(0.1, 0.0), (0.11, 0.01), (0.1, 0.02), (0.09, 0.01)], 20, (x0 + 0.03, 16.9, F + 1.0),
                     (0, 90, 0), PAL["镀铬"], "F2RA_毛巾环")
    tg(ring, r, "毛巾环", role="wall_mounted")
    tg(kit.box((0.02, 0.45, 0.55), (x0 + 0.06, 16.9, F + 0.45), None, PAL["粉色"], "F2RA_小毛巾", anchor="bottom"), r,
       "粉色毛巾", role="wall_mounted")
    for i, (hy, col) in enumerate(((15.95, "粉色"), (16.15, "毛巾白"))):
        tg(kit.box((0.02, 0.18, 0.4), (x0 + 0.04, hy, F + 0.8), None, PAL[col], "F2RA_挂钩毛巾_%d" % i,
                   anchor="bottom"), r, "挂钩上的小毛巾", role="wall_mounted")
    mat_ = kit.beveled_box((0.7, 0.45, 0.012), (x1 - 0.9, vy - 0.0, F), None, PAL["粉色"], "F2RA_浴室垫",
                           anchor="bottom", width=0.005)
    tg(mat_, r, "防滑地垫", float_ok=False, role="floor")
    kit.place("toy_rubber_duck", (x0 + 0.5, y0 + 0.4, F + 0.012), facing_rot(60), scale=0.6, room=r,
              label_zh="小黄鸭（淋浴角）")
    medallion((x0 + x1) / 2, 15.6, r, 0.25)
    fl = kit.lathe([(0.22, 0.0), (0.2, -0.05), (0.12, -0.09), (0.0, -0.1)], 24, ((x0 + x1) / 2, 15.6, C), None,
                   PAL["灯罩"], "F2RA_吸顶灯")
    tg(fl, r, "吸顶灯", role="light")
    kit.light("point", ((x0 + x1) / 2, 15.6, C - 0.25), 45, 3200, size=0.15, name="F2RA_光_妹妹卫生间", room=r)
    R5.downlight("F2RA_淋浴筒灯", sx, y0 + 0.5, r)
    kit.light("point", (sx, y0 + 0.5, C - 0.08), 15, 3500, size=0.06, name="F2RA_光_淋浴", room=r)


# ------------------------------------------------------------------ 妹妹房
def sister_room():
    r = "F2_SISTER"
    x0, x1, y0, y1 = 11.5 + 0.1 + FT, 16.0 - 0.1 - FT, 17.6 + 0.1 + FT, 25.0 - 0.3 - FT
    # 窗内防攀爬护栏：OF2_127（窗台 0.5）—— 护栏顶 = 完成面 +1.10，竖杆净距 ≤0.09
    o = plan.opening("OF2_127")
    wx0, wx1 = o["center"][0] - o["width"] / 2 - 0.06, o["center"][0] + o["width"] / 2 + 0.06
    gy = y1 - 0.09
    rails = [((wx0 + wx1) / 2, gy, F + 1.08, wx1 - wx0, 0.03, 0.04, 0), ((wx0 + wx1) / 2, gy, F + 0.52,
                                                                       wx1 - wx0, 0.025, 0.03, 0),
             (wx0 + 0.015, gy, F + 0.8, 0.03, 0.03, 0.6, 0), (wx1 - 0.015, gy, F + 0.8, 0.03, 0.03, 0.6, 0)]
    gr = cuboids("F2RA_窗内防攀爬护栏", rails, PAL["护栏白"])
    tg(gr, r, "窗内防攀爬护栏（顶离地 1.10 m）", role="railing", x_note="竖杆净距 0.07 m；窗扇另装限位器（开启 ≤10 cm，归 SHELL_B）")
    bar = kit.cylinder(0.008, 0.54, (wx0 + 0.08, gy, F + 0.535), None, PAL["护栏白"], "F2RA_护栏竖杆", segments=6)
    tg(bar, r, "护栏竖杆", role="railing")
    xx = wx0 + 0.08 + 0.086
    while xx < wx1 - 0.05:
        tg(kit.dup(bar, (xx, gy, F + 0.535)), r, "护栏竖杆", role="railing")
        xx += 0.086
    for sg in (-1, 1):
        bk = kit.box((0.03, 0.08, 0.03), (wx0 + 0.015 if sg < 0 else wx1 - 0.015, gy + 0.045, F + 1.08), None,
                     PAL["护栏白"], "F2RA_护栏墙码_%d" % sg)
        tg(bk, r, "护栏墙码", role="wall_mounted")
    curtains(r, "OF2_127", PAL["窗帘粉"], "粉色窗帘")
    # 第 6 版：纱帐小床（东墙，离窗洞 0.83 m）+ 地上玩的帆布小帐篷（东墙南段，口朝西）
    bx0, bx1 = x1 - 1.02, x1 - 0.02
    by0, by1 = y1 - 2.77, y1 - 0.77      # 往南挪 0.75：站在床上也靠不到矮窗
    R5.canopy_bed(bx0, bx1, by0, by1, r)
    before = set(bpy.context.scene.objects)
    R5.play_tent(x1 - 0.88, x1 - 0.02, 18.56, 19.62, r)
    R5.turn_group([o for o in bpy.context.scene.objects if o not in before], (x1 - 0.45, 19.09), (x1 - 0.56, 19.08), 90)
    kit.place("plush_llama", (bx0 + 0.27, by1 - 0.78, F + 0.46), facing_rot(-80), room=r, label_zh="羊驼玩偶")
    kit.place("plush_frog", (bx1 - 0.3, by0 + 0.55, F + 0.48), facing_rot(-110), scale=0.8, room=r, label_zh="青蛙玩偶")
    # 彩虹身高墙：西墙 y≈20.9，尺 0.3~1.8 m；上方彩虹拱
    wxp = x0 + 0.004
    rx = x0 + 0.045             # 身高尺立在护墙板外面
    ry = 21.4
    cols = ["红", "橙", "黄", "绿", "蓝", "靛", "紫"]
    for i, k in enumerate(cols):
        z0_ = F + 0.3 + i * 0.2143
        o = kit.box((0.02, 0.26, 0.2143), (rx, ry, z0_), None, PAL["彩虹" + k], "F2RA_身高尺_%s" % k,
                    anchor="bottom")
        tg(o, r, "彩虹身高尺", role="wall_mounted")
    ticks = []
    for i in range(16):
        z_ = F + 0.3 + i * 0.1
        ln = 0.12 if i % 5 == 0 else 0.06
        ticks.append((rx + 0.011, ry - 0.13 + ln / 2, z_, 0.003, ln, 0.008, 0))
    tg(cuboids("F2RA_身高刻度", ticks, PAL["奶白"]), r, "身高刻度（每 10 cm）", role="wall_mounted")
    stars = [(rx + 0.012, ry + 0.16, F + h, 0.004, 0.05, 0.05, 45) for h in (0.86, 0.97, 1.05, 1.12)]
    tg(cuboids("F2RA_身高记号", stars, PAL["彩虹黄"]), r, "量身高的小星星记号", role="wall_mounted")
    vs, fs = [], []
    cz = F + 1.95
    seg = 24
    for k, ck in enumerate(cols[:6]):
        ro, ri = 1.0 - k * 0.09, 1.0 - (k + 1) * 0.09
        vs2, fs2 = [], []
        for i in range(seg + 1):
            a = math.pi * i / seg
            vs2.append((wxp, ry + ro * math.cos(a), cz + ro * math.sin(a)))
            vs2.append((wxp, ry + ri * math.cos(a), cz + ri * math.sin(a)))
        for i in range(seg):
            fs2.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        tg(mk_mesh("F2RA_彩虹_%s" % ck, vs2, fs2, PAL["彩虹" + ck]), r, "彩虹墙", role="wall_mounted")
    for sg in (-1, 1):
        for dx_, dz_, rr in ((0.0, 0.0, 0.17), (0.18, 0.05, 0.13), (-0.16, 0.04, 0.12)):
            cl = kit.cylinder(rr, 0.01, (wxp, ry + sg * 0.75 + dx_, cz + 0.02 + dz_), (0, 90, 0), PAL["奶白"],
                              "F2RA_云朵", segments=16)
            tg(cl, r, "云朵", role="wall_mounted")
    # 小书架（正面展示）在西墙北段 + 书 + 玩偶
    sy0 = 23.2
    x0 = x0 + 0.04              # 靠墙家具让开护墙板
    car = cuboids("F2RA_小书架体", [(x0 + 0.01, sy0 + 0.45, F + 0.43, 0.02, 0.9, 0.86, 0),
                                  (x0 + 0.15, sy0 + 0.01, F + 0.43, 0.3, 0.02, 0.86, 0),
                                  (x0 + 0.15, sy0 + 0.89, F + 0.43, 0.3, 0.02, 0.86, 0),
                                  (x0 + 0.15, sy0 + 0.45, F + 0.85, 0.3, 0.9, 0.02, 0),
                                  (x0 + 0.15, sy0 + 0.45, F + 0.04, 0.3, 0.9, 0.08, 0)], PAL["奶白"])
    tg(car, r, "小书架", float_ok=False, collide=True, clickable=True, x_note="背板用角码固定在墙上")
    ledges = []
    for zz in (0.08, 0.36, 0.62):
        ledges.append((x0 + 0.27, sy0 + 0.45, F + zz + 0.04, 0.02, 0.86, 0.08, 0))
        ledges.append((x0 + 0.15, sy0 + 0.45, F + zz + 0.005, 0.26, 0.86, 0.01, 0))
    tg(cuboids("F2RA_小书架挡条", ledges, PAL["粉色"]), r, "小书架")
    for i, zz in enumerate((0.09, 0.37, 0.63)):
        books_row(x0 + 0.18, sy0 + 0.06, F + zz, 90, 0.78, r, "F2RA_童书_%d" % i, depth=0.16, hmin=0.17, hmax=0.24,
                  seed=10 + i)
    kit.place("plush_elephant", (x0 + 0.16, sy0 + 0.25, F + 0.86), facing_rot(0), room=r, label_zh="大象玩偶")
    kit.place("plush_cat_mocha", (x0 + 0.16, sy0 + 0.65, F + 0.86), facing_rot(0), room=r, label_zh="小猫玩偶")
    # 衣柜（西墙南段）：两扇门能开，里面挂小衣服、摆小帽子
    wy0 = 18.95
    R5.sister_wardrobe(x0, wy0, r)
    anti_tip(x0 - 0.04, wy0 + 0.6, F + 2.1, 0, r, 0.5)          # x0 前面已让开护墙板 0.04，墙面在 x0 - 0.04
    # 书桌 + 椅子（东墙中段）
    # 白漆小木书桌 + 白漆小木椅（v2 换掉塑料学生桌椅）
    dxc, dyc, dh = x1 - 0.3, 20.2, 0.62
    bbox_((0.56, 1.0, 0.03), (dxc, dyc, F + dh - 0.03), None, PAL["白漆木"], "F2RA_小书桌面", r, "白漆小书桌",
          collide=True, clickable=True)
    bbox_((0.5, 0.94, 0.1), (dxc, dyc, F + dh - 0.13), None, PAL["白漆木"], "F2RA_小书桌抽屉", r, "白漆小书桌")
    tg(kit.box((0.012, 0.4, 0.06), (dxc - 0.255, dyc, F + dh - 0.1), None, PAL["粉色"], "F2RA_小书桌抽屉面",
               anchor="bottom"), r, "抽屉")
    lg = kit.cylinder(0.022, dh - 0.03, (dxc - 0.24, dyc - 0.46, F), None, PAL["白漆木"], "F2RA_小书桌腿", segments=10,
                      r_top=0.016)
    tg(lg, r, "白漆小书桌", float_ok=False)
    for (ax, ay) in ((dxc + 0.24, dyc - 0.46), (dxc - 0.24, dyc + 0.46), (dxc + 0.24, dyc + 0.46)):
        tg(kit.dup(lg, (ax, ay, F)), r, "白漆小书桌", float_ok=False)
    cx_, cy_ = dxc - 0.62, dyc
    cp = []
    for lx, ly in ((0.15, 0.15), (0.15, -0.15), (-0.15, 0.15), (-0.15, -0.15)):
        cp.append(kit.cylinder(0.016, 0.34, (cx_ + lx, cy_ + ly, F), None, PAL["白漆木"], "椅腿", segments=8, r_top=0.013))
    cp.append(kit.beveled_box((0.36, 0.36, 0.03), (cx_, cy_, F + 0.34), None, PAL["白漆木"], "椅面", anchor="bottom",
                              width=0.01))
    for ly in (-0.15, 0.15):
        cp.append(kit.cylinder(0.014, 0.42, (cx_ - 0.16, cy_ + ly, F + 0.37), None, PAL["白漆木"], "背柱", segments=8))
    for ly in (-0.08, 0.0, 0.08):
        cp.append(kit.cylinder(0.008, 0.3, (cx_ - 0.16, cy_ + ly, F + 0.37), None, PAL["白漆木"], "背条", segments=6))
    cp.append(kit.beveled_box((0.03, 0.36, 0.07), (cx_ - 0.16, cy_, F + 0.72), None, PAL["白漆木"], "背顶",
                              anchor="bottom", width=0.01))
    cp.append(kit.beveled_box((0.3, 0.3, 0.035), (cx_, cy_, F + 0.37), None, PAL["粉色"], "坐垫", anchor="bottom",
                              width=0.012))
    tg(join(cp, "F2RA_白漆小木椅"), r, "白漆小木椅", float_ok=False, collide=True)
    tg(kit.dup(SRC["台灯"], (dxc + 0.1, dyc + 0.32, F + dh), 0, 0.6), r, "小台灯")
    D("花", (dxc + 0.12, dyc - 0.32, F + dh), 0, r, "小花瓶")
    R5.open_book("F2RA_画本", (dxc - 0.05, dyc, F + dh), -86, PAL["图纸"], PAL["粉色"], r, "画到一半的画本", w=0.14, d=0.2)
    for i, (px, col) in enumerate(((-0.1, "彩虹红"), (-0.06, "彩虹蓝"), (-0.02, "彩虹黄"))):
        tg(kit.cylinder(0.005, 0.14, (dxc + px, dyc + 0.12, F + dh + 0.012), (0, 90, 20), PAL[col], "F2RA_蜡笔_%d" % i,
                        segments=6), r, "蜡笔")
    # 毛绒厚圆地毯（圆鼓边，3 cm 厚）
    rg = kit.lathe([(0, 0), (1.05, 0), (1.08, 0.012), (1.07, 0.026), (1.03, 0.032), (0.0, 0.032)], 48, (13.55, 21.3, F),
                   None, PAL["地毯妹妹"], "F2RA_妹妹毛绒地毯")
    R5.planar_uv(rg, 13.55, 21.3, 2.18, 2.18)
    tg(rg, r, "花朵厚圆地毯", float_ok=False, role="floor")
    # 玩具箱靠南墙两扇门中间（离矮窗远）：背面 y=17.845，盖开 95° 时不进护墙板
    before = set(bpy.context.scene.objects)
    lid = R5.toy_chest(13.6, 18.205, r)
    R5.turn_group([o for o in bpy.context.scene.objects if o not in before], (13.6, 18.025), (13.6, 18.025), 180)
    lid["x_open_deg"] = 95      # 转了半圈，掀盖方向跟着反过来
    kit.place("plush_bear_orange", (12.66, y1 - 0.24, F), facing_rot(-20), room=r, label_zh="橙色小熊（靠着玩具箱）")
    kit.place("plush_elephant", (13.4, 21.7, F + 0.032), facing_rot(-120), room=r, label_zh="大象玩偶")
    kit.place("plush_sheep", (13.9, 20.9, F + 0.032), facing_rot(-160), scale=0.8, room=r, label_zh="小羊玩偶")
    # 玩偶屋：西墙身高尺北边，正面朝东（开放式两层，坡屋顶，小家具）
    R5.castle_dollhouse(x0 + 0.03, 22.4, r)
    R5.tea_party(13.45, 23.25, r)
    R5.dresses(x0 - 0.04, [20.42, 20.72, 21.02], r)
    R5.open_book("F2RA_地毯上的画书", (12.9, 20.72, F + 0.033), -62, PAL["图纸"], PAL["粉色"], r, "翻开的画书")
    for i, (cx_, cy_, a_, col) in enumerate(((13.16, 20.62, 20, "红"), (13.22, 20.74, 66, "蓝"), (13.12, 20.55, -35, "黄"))):
        tg(kit.cylinder(0.007, 0.11, (cx_, cy_, F + 0.04), (0, 90, a_), PAL["彩虹" + col], "F2RA_地毯蜡笔_%d" % i, segments=6),
           r, "散在地毯上的蜡笔")
    fz = kit.lathe([(0, 0), (0.36, 0), (0.38, 0.008), (0.35, 0.016), (0, 0.018)], 28, (14.55, 22.6, F), None,
                   PAL["羊羔绒粉"], "F2RA_床边小绒毯")
    fz.scale = (0.8, 1.25, 1.0)
    tg(fz, r, "床边小绒毯", float_ok=False, role="floor")
    # 墙上搁板摆绘本（封面朝外）：西墙身高尺和书架之间、彩虹下面
    ledge_y0, ledge_y1 = 23.1, 24.3       # 第 5 版：挪到小书架上方（原处让给城堡娃娃屋）
    groups = {}
    rnd = random.Random(77)
    for zz in (1.38, 1.72):
        tg(kit.beveled_box((0.12, ledge_y1 - ledge_y0, 0.025), (x0 + 0.06, (ledge_y0 + ledge_y1) / 2, F + zz), None,
                           PAL["奶白"], "F2RA_绘本搁板", anchor="bottom", width=0.005), r, "绘本搁板", role="wall_mounted")
        tg(kit.box((0.012, ledge_y1 - ledge_y0, 0.05), (x0 + 0.115, (ledge_y0 + ledge_y1) / 2, F + zz + 0.025), None,
                   PAL["粉色"], "F2RA_绘本挡条", anchor="bottom"), r, "绘本搁板", role="wall_mounted")
        y = ledge_y0 + 0.05
        while y < ledge_y1 - 0.22:
            w_ = rnd.uniform(0.18, 0.26)
            h_ = rnd.uniform(0.2, 0.27)
            k = rnd.choice(("红", "橙", "黄", "绿", "蓝", "紫"))
            groups.setdefault(k, []).append((x0 + 0.07, y + w_ / 2, F + zz + 0.025 + h_ / 2, 0.015, w_, h_, 0))
            y += w_ + 0.02
    for k, bx in groups.items():
        tg(cuboids("F2RA_绘本_%s" % k, bx, PAL["彩虹" + k]), r, "绘本（封面朝外）", role="wall_mounted")
    # 吸顶灯（花朵形）+ 主灯
    medallion(13.75, 21.2, r, 0.35)
    fl = kit.lathe([(0.3, 0.0), (0.28, -0.06), (0.18, -0.12), (0.0, -0.13)], 32, (13.75, 21.2, C), None, PAL["灯罩"],
                   "F2RA_妹妹吸顶灯")
    tg(fl, r, "吸顶灯", role="light")
    tg(R5.flower("F2RA_妹妹花瓣灯罩", (13.75, 21.2, C - 0.03), 0.46, PAL["瓷粉"], PAL["花心"], (0, 0, -1), 8, 0.22, 4), r,
       "花朵吊顶灯", role="light")
    kit.light("point", (13.75, 21.2, C - 0.35), 65, 3000, size=0.2, name="F2RA_光_妹妹房", room=r)
    R5.flower_lamp("F2RA_妹妹花灯_东", (x1, 21.25, F + 1.65), (-1, 0, 0), r, 1.0, 8, light_name="F2RA_光_妹妹房南")
    R5.flower_lamp("F2RA_妹妹花灯_西", (12.15, y1, F + 1.8), (0, -1, 0), r, 0.9, 5)


def dollhouse(p, r):
    """玩偶屋：背靠西墙，正面朝东敞开；两层三间，坡屋顶，小窗，小家具。p = 背板外侧 (x, y 中心)。"""
    x0, yc = p
    W, Dp, H = 0.72, 0.34, 0.62
    y0, y1 = yc - W / 2, yc + W / 2
    sh = [(x0 + 0.01, yc, F + H / 2, 0.02, W, H, 0), (x0 + Dp / 2, y0 + 0.01, F + H / 2, Dp, 0.02, H, 0),
          (x0 + Dp / 2, y1 - 0.01, F + H / 2, Dp, 0.02, H, 0), (x0 + Dp / 2, yc, F + 0.02, Dp, W, 0.04, 0),
          (x0 + Dp / 2, yc, F + 0.32, Dp, W, 0.02, 0), (x0 + Dp / 2, yc, F + H - 0.01, Dp, W, 0.02, 0),
          (x0 + Dp / 2, yc + 0.06, F + 0.18, Dp, 0.015, 0.28, 0)]
    body = cuboids("F2RA_玩偶屋墙板", sh, PAL["白漆木"])
    tg(body, r, "玩偶屋", float_ok=False, collide=True, clickable=True)
    # 坡屋顶两片
    for sg in (-1, 1):
        o = kit.box((Dp + 0.04, W / 2 * 1.25, 0.02), (x0 + Dp / 2, yc + sg * W / 4, F + H + 0.11), (-sg * 30, 0, 0),
                    PAL["屋顶粉"], "F2RA_玩偶屋屋顶_%d" % sg)
        tg(o, r, "玩偶屋屋顶")
    gable = mk_mesh("F2RA_玩偶屋山墙", [(x0 + 0.01, y0, F + H), (x0 + 0.01, y1, F + H), (x0 + 0.01, yc, F + H + 0.21)],
                    [(0, 1, 2)], PAL["白漆木"])
    tg(gable, r, "玩偶屋")
    # 墙纸色块（每间一种）、小窗、小家具
    pap = [(x0 + 0.022, yc - 0.15, F + 0.18, 0.004, 0.4, 0.26, 0), (x0 + 0.022, yc + 0.21, F + 0.18, 0.004, 0.27, 0.26, 0)]
    tg(cuboids("F2RA_玩偶屋墙纸1", pap, PAL["薄荷"]), r, "玩偶屋墙纸")
    tg(cuboids("F2RA_玩偶屋墙纸2", [(x0 + 0.022, yc, F + 0.47, 0.004, W - 0.06, 0.26, 0)], PAL["天蓝"]), r, "玩偶屋墙纸")
    fur = [(x0 + 0.12, yc - 0.2, F + 0.08, 0.1, 0.16, 0.08, 0), (x0 + 0.15, yc - 0.02, F + 0.07, 0.08, 0.08, 0.06, 0),
           (x0 + 0.1, yc + 0.22, F + 0.1, 0.12, 0.1, 0.12, 0), (x0 + 0.15, yc - 0.15, F + 0.37, 0.18, 0.22, 0.05, 0),
           (x0 + 0.12, yc + 0.2, F + 0.39, 0.06, 0.12, 0.1, 0)]
    tg(cuboids("F2RA_玩偶屋小家具", fur, PAL["粉深"]), r, "玩偶屋小家具")
    tg(kit.box((0.004, 0.1, 0.1), (x0 + 0.023, yc + 0.05, F + 0.5), None, PAL["灯罩"], "F2RA_玩偶屋小窗",
               anchor="center"), r, "玩偶屋小窗")


def closet_extras():
    """衣帽间 v2：手袋、帽盒、浴袍、地上一双鞋、洗衣篮、软凳上的围巾。"""
    r = "F2_MASTER_CLOSET"
    xw, ys = 16.1 + FT, 13.1 + FT
    bags = [(xw + 0.3, 13.35 + i * 0.3, F + 2.115, 0.14, 0.24, 0.18, 0) for i in range(3)]
    for i, bx in enumerate(bags):
        o = cuboids("F2RA_手袋_%d" % i, [bx], PAL["衣%d" % (i * 3 % 8)])
        kit.bevel(o, 0.02)
        tg(o, r, "手袋")
    for i, y in enumerate((14.6, 15.0)):
        tg(kit.cylinder(0.17, 0.18, (xw + 0.3, y, F + 2.51), None, PAL["粉色" if i else "奶白"], "F2RA_帽盒_%d" % i,
                        segments=24), r, "帽盒", float_ok=True)
    rnd = random.Random(5)
    o = R5.merged("F2RA_地上的高跟鞋", [R5.shoe((18.75, 15.35, F + 0.012), 20, rnd), R5.shoe((18.88, 15.38, F + 0.012), 26, rnd)],
                  PAL["鞋2"], True)
    tg(o, r, "一双鞋")
    tg(kit.lathe([(0, 0), (0.2, 0), (0.23, 0.45), (0.0, 0.45)], 20, (19.05, 13.95, F), None, PAL["藤编"], "F2RA_洗衣篮"),
       r, "藤编洗衣篮", float_ok=False)
    tg(kit.box((0.6, 0.18, 0.02), (17.95, 14.55, F + 0.469), 30, PAL["衣1"], "F2RA_软凳上的围巾", anchor="bottom"), r, "围巾")


def tower_extras():
    """圆形浴室 v2：洗手台前小地毯、卷毛巾篮、浴缸边地上的蜡烛和书、托盘香薰、小凳上的花。"""
    r = "F2_MASTER_TOWER"
    xw = 20.5 + 0.1 + FT
    tg(kit.beveled_box((0.6, 1.6, 0.012), (xw + 0.95, 23.5, F), None, PAL["毛巾灰"], "F2RA_洗手台前地垫", anchor="bottom",
                       width=0.005), r, "洗手台前地垫", float_ok=False, role="floor")
    bx_, by_ = polar(-30, 2.2)
    tg(kit.lathe([(0, 0), (0.18, 0), (0.2, 0.26), (0.0, 0.26)], 20, (bx_, by_, F), None, PAL["藤编"], "F2RA_毛巾篮"), r,
       "卷毛巾篮", float_ok=False)
    for i in range(5):
        a = i * 1.257
        tg(kit.cylinder(0.05, 0.3, (bx_ + 0.1 * math.cos(a), by_ + 0.1 * math.sin(a), F + 0.04), None,
                        PAL["毛巾白" if i % 2 else "毛巾灰"], "F2RA_卷毛巾_%d" % i, segments=10), r, "卷好的毛巾")
    cx_, cy_ = polar(28, 1.55)
    for i, (dx, dy, h) in enumerate(((0, 0, 0.18), (0.09, 0.04, 0.12), (0.03, 0.1, 0.09))):
        tg(kit.cylinder(0.04, h, (cx_ + dx, cy_ + dy, F), None, PAL["玫瑰白"], "F2RA_地上蜡烛_%d" % i, segments=12), r,
           "蜡烛", float_ok=False)
    tg(kit.box((0.24, 0.17, 0.03), (cx_ - 0.2, cy_ - 0.1, F), 20, PAL["书5"], "F2RA_浴缸边的书", anchor="bottom"), r, "书",
       float_ok=False)
    sx, sy = STOOL_TOWER
    tg(kit.dup(SRC["花"], (sx + 0.05, sy + 0.08, F + 0.57), 0, 0.6), r, "小花瓶")
    tg(kit.box((0.3, 0.16, 0.015), (xw + 0.3, 23.25, F + 0.89), 0, PAL["金饰"], "F2RA_香薰托盘", anchor="bottom"), r, "香薰托盘")
    for i, dy in enumerate((-0.05, 0.05)):
        tg(kit.cylinder(0.025, 0.12 + 0.03 * i, (xw + 0.3, 23.25 + dy, F + 0.905), None, PAL["粉色" if i else "花瓶白"],
                        "F2RA_香水_%d" % i, segments=10), r, "香水瓶")


# ------------------------------------------------------------------ 检查图
def build_context():
    kit.room_preview(ROOMS)
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    kit.box((200, 200, 0.1), (15, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
    return "room_preview(本块 5 间)"


VIEWS = [
    ("01_爸爸妈妈主卧", (20.5, 14.0, 6.5), (18, 23, 6.2), 18, "day", 0.9),
    ("02_妹妹房", (15.0, 18.6, 6.5), (12.5, 24, 5.8), 18, "day", 0.9),
    ("03_衣帽间", (19.1, 16.2, F + 1.6), (16.6, 13.4, F + 1.0), 16, "day", 1.2),
    ("04_圆形浴室", (21.6, 22.0, F + 1.6), (26.0, 26.0, F + 0.9), 16, "day", 0.9),
    ("07_壁炉近景", (18.75, 22.55, F + 1.35), (19.76, 24.35, F + 0.6), 22, "day", 0.9),
    ("08_主卧全景", (23.2, 16.05, F + 1.65), (17.3, 21.2, F + 0.9), 16, "day", 0.9),   # v4：床搬到西墙，从东南看
    ("05_妹妹卫生间",(14.75, 17.35, F + 1.6), (14.6, 13.3, F + 0.8), 16, "day", 0.3),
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


# ------------------------------------------------------------------ 网页版：贴图只留 2 套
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
            if not m or _base(m.name) in TEX_OK or m.name.startswith("F2RA_T_") or not _img_nodes(m):
                continue
            if not str(o.get("asset") or "").startswith(("chandelier", "mantel_clock")):
                continue                       # 第 5 版：素材贴图缩小后带走，只有吊灯和座钟换纯色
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
                nm_ = bpy.data.materials.new("F2RA_网页_" + _base(m.name))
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
                      ("_ao" in n.image.name.lower() or "occlusion" in n.image.name.lower() or
                       (_base(m.name) in COLOR_ONLY and not n.image.colorspace_settings.name.lower().startswith("srgb")))]
                for n in rm:
                    m2.node_tree.nodes.remove(n)
                done[m.name] = (m2, len(rm))
            o.data.materials[i] = done[m.name][0]
    kit.log("网页版：去掉 AO 图 %s" % {k: v[1] for k, v in done.items()})


def strip_uv(coll):
    """网页版：每个网格只留第一套 UV（合并物体会带进多套同名不同的 UV，导出后每套都占体积）。"""
    n = 0
    seen = set()
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name in seen:
            continue
        seen.add(o.data.name)
        uvs = o.data.uv_layers
        if not any(_img_nodes(m) for m in o.data.materials):      # 纯色网格不要 UV（导出时 UV 不在 0–1 不量化，占体积）
            while len(uvs):
                uvs.remove(uvs[0])
                n += 1
            continue
        while len(uvs) > 1:
            uvs.remove(uvs[len(uvs) - 1])
            n += 1
        if len(uvs) == 1:
            uvs[0].active = True
            uvs[0].active_render = True
    kit.log("网页版：删多余 UV %d 套" % n)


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
        if str(o.get("asset") or "").startswith("chandelier"):
            return None                       # v6：吊灯两档都用原件，减面后灯罩有棱有豁口
        if str(o.get("asset") or "").startswith("mantel_clock"):
            return asset_ratio * 0.75
        if str(o.get("asset") or "").startswith("plush_"):
            return asset_ratio * 0.92
        if o.name.startswith("F2RA_src_花束") or str(o.get("asset") or "").startswith("bathtub"):
            return None                       # v6：花瓶、浴缸减面会碎（缸沿裂开），用原件
        if o.get("asset") and t > 15000:
            return asset_ratio * 0.4
        if o.get("asset") and t > 1000:
            return asset_ratio
        if t > 4000:
            return own_ratio * 0.7
        if t > 300:
            return own_ratio
        return None
    n = decimate(coll, pick, "_网页")
    kit.log("网页版：减面网格 %d 个" % n)


def mobile_version(coll):
    removed = 0
    for o in list(kit._objs(coll)):
        if o.type == "MESH" and o.data.name.startswith(("F2RA_凡尔赛拼花交叉条", "F2RA_书", "F2RA_童书", "F2RA_衣服",
                                                         "F2RA_鞋_", "F2RA_小彩旗", "F2RA_星星灯串", "F2RA_身高刻度",
                                                         "F2RA_身高记号",  "F2RA_蜡烛",
                                                         "F2RA_妹妹卫生间砖缝", "F2RA_src_相框", "F2RA_src_书摞",
                                                         "F2RA_src_拖鞋", "F2RA_帘带", "F2RA_护栏墙码", "F2RA_云朵",
                                                         "F2RA_绘本", "F2RA_三角彩旗", "F2RA_src_小灯泡", "F2RA_卷毛巾",
                                                         "F2RA_地上蜡烛", "F2RA_玩偶屋小家具",
                                                         "F2RA_纱帘", "F2RA_帐篷荷叶边", "F2RA_手袋", "F2RA_烛台",
                                                         "F2RA_衣架", "F2RA_城堡塔窗", "F2RA_城堡小钢琴浴缸", "F2RA_小毯流苏",
                                                         "F2RA_浴缸花瓣", "F2RA_床头软包扣子")) \
                or str(o.get("asset") or "") == "mantel_clock_01":      # v3：手机版去掉座钟（减到 3.6% 成黑块）
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)

    def mpick(o, t):
        if o.data.name.startswith(("F2RA_src_花束", "F2RA_src_绿植", "F2RA_床顶褶边帘头", "F2RA_床头软包")) \
                or str(o.get("asset") or "").startswith(("bathtub", "chandelier")):
            return None                       # v6：手机档也不减；大花盆、帘头、床头软包跟电脑档一样
        return (0.2 if t > 1500 else 0.3) if t >= 80 else None
    n = decimate(coll, mpick, "_手机")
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
        seen[new.name] = new        # 共用网格只减一次（新网格名也记进 seen，后面的使用者不再减）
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


def fire_check():
    """v3 复量：可燃物、火屏到炉口（玻璃门那条线段）的水平最近距离，地毯离炉床前沿。按网格真顶点量。"""
    bpy.context.view_layer.update()
    (ax, ay), (bx_, by_) = FP["炉口"]

    def seg_d(px, py):
        vx, vy = bx_ - ax, by_ - ay
        u = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
        return math.hypot(px - (ax + u * vx), py - (ay + u * vy))

    def mind(prefixes, zmax=None):
        best, who = None, None
        for o in kit._objs(ROOT_COLL):
            if o.type != "MESH" or not o.name.startswith(prefixes):
                continue
            mw = o.matrix_world
            for v in o.data.vertices:
                w = mw @ v.co
                if zmax is not None and w.z > zmax:
                    continue
                d = seg_d(w.x, w.y)
                if best is None or d < best:
                    best, who = d, o.name
        return (round(best, 3) if best is not None else None), who
    res = {}
    res["火屏到炉口_最近"] = mind(("F2RA_火屏框", "F2RA_火屏网"))
    res["纱帘到炉口"] = mind(("F2RA_纱帘",))
    res["窗帘到炉口"] = mind(("F2RA_窗帘",))
    res["床帷幔到炉口"] = mind(("F2RA_床头纱帐", "F2RA_床尾帷幔", "F2RA_床顶褶边帘头"))
    res["扶手椅到炉口"] = mind(("armchair_01",))
    hy = FP["炉床前沿"][1]
    rug = next((o for o in kit._objs(ROOT_COLL) if o.get("asset") == "rug_persian"), None)
    if rug is not None:
        ys = [(rug.matrix_world @ v.co).y for v in rug.data.vertices]
        res["波斯地毯离炉床前沿"] = round(hy - max(ys), 3)
    ws = []
    for (x, y) in FP.get("壁灯", []):
        ws.append(dict(x=round(x, 3), y=round(y, 3), 离门套=round(x - 0.05 - 19.13, 3), 离东墙面=round(20.38 - (x + 0.05), 3)))
    res["壁灯"] = ws
    fx = [FP["炉口"][0][0], FP["炉口"][1][0]]
    res["炉口_x"] = [round(min(fx), 3), round(max(fx), 3)]
    kit.log("壁炉复量：%s" % res)
    return res


H38_SKIP = ("wall", "floor", "ceiling", "wall_mounted", "glass", "hanging", "light", "trim", "railing")


def h38_check():
    """v4：本块各房间所有窗台 <0.9 的窗（含落地门）逐个量。窗前区 = 洞口宽度内、墙面往里 0.6 m；
    家具 = 顶 > 完成面 +0.3 且底 ≤ 完成面 +0.35 的物体（照合装第一段清单的挑法）。也记离洞口最近的这类家具（含侧边）。"""
    bpy.context.view_layer.update()
    res = []
    seen = set()
    for rid in ROOMS:
        for o in plan.openings(room_id=rid):
            if o["id"] in seen:
                continue
            seen.add(o["id"])
            sill = float(o.get("sill") or 0.0)
            if sill >= 0.9 - 1e-6:
                continue
            cx, cy = o["center"][0], o["center"][1]
            a = math.radians(o["angle_deg"])
            ux, uy = math.cos(a), math.sin(a)
            nx, ny = -uy, ux
            rc = room_center(rid)
            if (rc[0] - cx) * nx + (rc[1] - cy) * ny < 0:
                nx, ny = -nx, -ny
            face = edge_thick((cx - ux, cy - uy), (cx + ux, cy + uy)) / 2 + FT
            w2 = float(o["width"]) / 2
            if o.get("kind") in ("door", "arch") and o.get("side_rooms", {}).get("right") is not None:
                continue                                     # 室内门不算窗
            hits, near = [], None
            for ob in kit._objs(ROOT_COLL):
                if ob.type != "MESH" or ob.get("role") in H38_SKIP or ob.name.startswith("F2RA_src_"):
                    continue
                mw = ob.matrix_world
                vs = [mw @ v.co for v in ob.data.vertices]
                if not vs:
                    continue
                zb, zt = min(v.z for v in vs), max(v.z for v in vs)
                if not (zt > F + 0.3 and zb <= F + 0.35):
                    continue
                best = None
                infront = None
                for v in vs:
                    du = (v.x - cx) * ux + (v.y - cy) * uy
                    dv = (v.x - cx) * nx + (v.y - cy) * ny - face
                    if dv < -0.05:
                        continue
                    lat = max(0.0, abs(du) - w2)
                    d = math.hypot(lat, max(0.0, dv))
                    best = d if best is None else min(best, d)
                    if lat == 0.0 and dv <= 0.6:
                        infront = dv if infront is None else min(infront, dv)
                if infront is not None:
                    hits.append(dict(物体=ob.name, 名称=ob.get("label_zh"), 离墙面=round(infront, 3), 高=round(zt - F, 2)))
                if best is not None and (near is None or best < near["距离"]):
                    near = dict(物体=ob.name, 名称=ob.get("label_zh"), 距离=round(best, 3), 高=round(zt - F, 2))
            res.append(dict(洞口=o["id"], 房间=rid, 类=o.get("kind"), 窗台=sill, 窗前0_6内能踩家具=hits, 最近的高于0_3家具=near))
    kit.log("逐窗：%s" % res)
    return res


def peak_mb():
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


# ------------------------------------------------------------------ 主程序
GAME = {}


def build_all():
    build_materials()
    R5.bind(globals())
    R5.materials()
    build_faces()
    WALL_MAT.update({"F2_MASTER": PAL["香槟丝绸墙布"], "F2_MASTER_CLOSET": PAL["衣帽间墙"],
                          "F2_MASTER_TOWER": PAL["浴室墙"], "F2_SISTER": PAL["淡粉墙"], "F2_SISTER_BATH": PAL["淡粉墙"]})
    build_sources()
    floors()
    sister_bath_grout()
    versailles()
    ceilings()
    wall_finishes()
    crowns_skirtings(no_skirt=("F2_MASTER", "F2_SISTER", "F2_SISTER_BATH"))
    trims()
    wainscots("F2_MASTER", h=0.9, panel_w=0.6, label="奶油白护墙板")
    wainscots("F2_SISTER", h=0.9, panel_w=0.5, label="奶白护墙板")
    master_v2()           # v1 布置 master() 留在文件里作对照，不再调用
    closet()
    closet_extras()
    tower_bath()
    tower_extras()
    sister_bath()
    sister_room()
    for o in list(ROOT_COLL.all_objects):
        if o.location.z < -10 and o.name.startswith("F2RA_src_"):
            bpy.data.objects.remove(o, do_unlink=True)
    R5.paint_trim(ROOT_COLL)
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F2")
    bpy.context.view_layer.update()
    GAME["nodes"] = R5.game_nodes(ROOT_COLL)
    GAME["path"] = [R5.path_check(ROOT_COLL, "F2_SISTER", ["F2RA_帐篷床座", "F2RA_妹妹衣柜", "F2RA_玩具箱", "F2RA_玩偶屋墙板",
                                                          "F2RA_茶会小圆桌", "F2RA_帐篷软垫", "F2RA_小书架体", "F2RA_小书桌面"]),
                    R5.path_check(ROOT_COLL, "F2_MASTER", ["F2RA_床垫", "F2RA_主卧书柜", "F2RA_写字台面", "F2RA_小圆桌面"])]
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"


def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("stage", "build"), ("web_asset", "0.18"),
                           ("web_own", "0.42"), ("open", "0")])
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    build_all()
    if str(args.open) == "1":                      # 只为看样：门和盖子按 x_open_deg 打开
        for o in kit._objs(ROOT_COLL):
            if o.get("x_open_deg") is not None:
                i_ = 0 if o.get("x_open_axis") == "x" else 2
                o.rotation_euler[i_] += math.radians(o["x_open_deg"])
    stp = os.path.join(ROOT, "blender", "out", CODE + ".stats.json")
    if args.stage == "render":
        build_context()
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
        args.no_render = True
        args.no_export = True
        st = kit.finish(CODE, ROOT_COLL, args, ground_z=F)
        st["tris_total_hi"] = st.get("tris_total")
        st["tris_unique_hi"] = st.get("tris_unique")
        st["images_hi"] = images_used(ROOT_COLL)
        st["x_fire_check"] = fire_check()
        st["x_h38"] = h38_check()
        st["x_game_nodes"] = GAME.get("nodes")
        st["x_path_check"] = GAME.get("path")
        st["x_peak_rss_mb_build"] = peak_mb()
        with open(stp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1, default=str)
        print("F2RA 建模完成：三角 %s（去重 %s），越界 %d，悬空 %d，替身 %d，峰值 %.1f MB" % (
            st.get("tris_total"), st.get("tris_unique"), len(st["zone_check"].get("outside") or []),
            len(st.get("floating") or []), len(st.get("placeholders") or []), st["x_peak_rss_mb_build"]))
        if st["zone_check"].get("outside"):
            print("越界物体：", [o["name"] for o in st["zone_check"]["outside"]][:30])
        if st.get("floating"):
            print("悬空物体：", st["floating"][:30])
        print("高精版贴图：", st["images_hi"])
        return
    # export
    st = json.load(open(stp, encoding="utf-8")) if os.path.exists(stp) else {}
    st["x_flattened_materials"] = flatten_textures(ROOT_COLL)
    R5.shrink_asset_textures(ROOT_COLL)
    drop_ao(ROOT_COLL)
    web_version(ROOT_COLL, float(args.web_asset), float(args.web_own))
    strip_uv(ROOT_COLL)
    st["images_web"] = images_used(ROOT_COLL)
    winfo = kit.export_glb(os.path.join(ROOT, "blender", "out", CODE + ".glb"), ROOT_COLL, root=CODE,
                           image_format="WEBP")
    # 读回专用：同一网页版，贴图存 JPEG/PNG（库里 check_glb.mjs 在 node 里读不了 WEBP 和 meshopt）
    kit.export_glb(os.path.join(ROOT, "blender", "out", "F2RA_压缩", CODE + "-读回用.glb"), ROOT_COLL, root=CODE)
    sw = kit.stats(ROOT_COLL)
    tri_report(ROOT_COLL, "网页")
    st["tris_total"] = sw["tris_total"]
    st["tris_unique"] = sw["tris_unique"]
    st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], glb=winfo)
    mobile_version(ROOT_COLL)
    R5.mobile_textures(ROOT_COLL)
    info = kit.export_glb(os.path.join(ROOT, "blender", "out", CODE + "-手机.glb"), ROOT_COLL, root=CODE,
                          image_format="WEBP")
    kit.export_glb(os.path.join(ROOT, "blender", "out", "F2RA_压缩", CODE + "-手机-读回用.glb"), ROOT_COLL, root=CODE)
    sm = kit.stats(ROOT_COLL)
    st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
    st["x_peak_rss_mb_export"] = peak_mb()
    with open(stp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("F2RA 导出完成：网页三角 %d，手机三角 %d，网页贴图 %s，峰值 %.1f MB" % (
        sw["tris_total"], sm["tris_total"], st["images_web"], st["x_peak_rss_mb_export"]))


main()

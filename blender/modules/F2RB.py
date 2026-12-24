# -*- coding: utf-8 -*-
"""
F2RB.py —— 梦想城堡别墅 · 二层·老人房客房与走廊（第 5 版：料子带纹理、两间长辈房重做，v6）

范围（11 间）：后起居角 F2_REAR、外公外婆房 F2_GP1、外公外婆卫生间 F2_GP1_BATH、南小过道 F2_PASS_S、
客房 F2_GUEST、客房卫生间 F2_GUEST_BATH、东走廊 F2_CORR_E、东楼梯塔 F2_STAIR_E（只做饰面）、
爷爷奶奶卫生间 F2_GP2_BATH、北小过道 F2_PASS_N、爷爷奶奶房 F2_GP2。
只做：面层地面（0.03）、墙面饰面（0.02）、吊顶、线脚、装饰门套、家具、灯、摆件；改动 月洞门走廊一侧灰砖框。
墙、门窗洞、门窗框扇、楼梯塔螺旋石梯归 SHELL_A/SHELL_B。检查图用 kit.room_preview 生成墙窗（不载外壳 glb）。
通用小工具照抄 F2RA.py（只读抄写，没有 import 别人的脚本）。
贴图：地板、卫生间台面用材质库；墙纸、砖、地毯、布、木纹、画、福字、象棋、门牌由 F2RB_tex.py 生成到
assets/r5/F2RB/（来源见那里的 来源.json）。颜色用乘色染（一张底纹染多种色）。素材自带贴图保留，导出时缩小。
先跑一次贴图：python3 "ROOT/blender/modules/F2RB_tex.py"
无障碍卫浴数字照 GB 55019-2021 第 3.1.7、3.1.8、3.1.10、3.1.11 条，量得的数写进 stats 的 x_gb55019。

三步分开跑（每步一个 Blender 进程，≤4 GB）：
  建模：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/F2RB.py" -- --stage build
  出图：... -- --stage render --views 01,02,03   （每次 ≤4 张）
  导出：... -- --stage export
产物：blender/out/F2RB.blend .glb F2RB-手机.glb F2RB.stats.json；检查图 qa/modules/F2RB/
"""
import json
import math
import re
import os
import random
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bmesh  # noqa: E402
import bpy   # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.geometry import tessellate_polygon  # noqa: E402
import kit   # noqa: E402
import mat   # noqa: E402
import parts  # noqa: E402
import plan  # noqa: E402

CODE = "F2RB"
NAME_ZH = "二层·老人房客房与走廊"
F = 4.95          # 二层完成面
C = 8.75          # 二层吊顶底
FT = 0.02         # 墙面饰面厚
WO = 0.05         # 家具背离结构面（让开饰面和护墙板）
ROOT_COLL = None
ROOMS = ["F2_REAR", "F2_GP1", "F2_GP1_BATH", "F2_PASS_S", "F2_GUEST", "F2_GUEST_BATH", "F2_CORR_E",
         "F2_GP2_BATH", "F2_PASS_N", "F2_GP2"]          # 东楼梯塔 F2_STAIR_E 单独做（圆塔）
ALL_ROOMS = ROOMS + ["F2_STAIR_E"]
STAIR_C = (26.7, 12.0)                  # 东楼梯塔圆心
STAIR_RI = 2.2                          # 塔内皮半径（改动/E10：墙厚 0.3）
MOON_X, MOON_Z = 19.5, 5.92             # 改动 月洞门圆心
GB = {}                                 # 无障碍量得的数


def M(n):
    return mat.get(n)


PAL = {}


def emissive(key, hexc, strength=3.0):
    if key in PAL:
        return PAL[key]
    m = bpy.data.materials.new("F2RB_" + key)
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
    pm("暖白护墙", "#EFE2CC", 0.45)
    pm("暖白墙", "#F1E6D4", 0.85)
    pm("客房灰蓝墙", "#D3DBDD", 0.85)
    pm("过道墙", "#EFE5D3", 0.85)
    pm("起居墙", "#ECDFC7", 0.85)
    pm("浴室墙砖", "#EEE4D6", 0.25, coat=0.3)
    pm("浴室腰线", "#B9A68A", 0.3)
    pm("浴室下墙砖", "#D9CBB6", 0.3, coat=0.3)
    pm("防滑地砖", "#DCD0C0", 0.8)
    pm("开衫灰蓝", "#5E7286", 0.98)
    pm("毛巾架", "#C9CBCD", 0.25, metallic=1.0)
    pm("藤编", "#B08A57", 0.85)
    pm("砖缝", "#BDB3A8", 0.9)
    pm("地板缝", "#6E5238", 0.9)
    pm("防滑石材", "#CFC6B6", 0.85)
    pm("塔内石灰", "#E8DFCF", 0.9)
    pm("吊顶白", "#F7F5F0", 0.9)
    pm("月洞门灰砖", "#7C8084", 0.85)
    pm("胡桃木", "#5A3925", 0.35, coat=0.4)
    pm("橡木", "#A97C50", 0.45, coat=0.2)
    pm("白漆木", "#F4F1EA", 0.4)
    pm("床头软包", "#D9C9AE", 0.9)
    pm("大理石白", "#EEECE8", 0.18, coat=0.6)
    pm("胡桃木_浅", "#7A5136", 0.4, coat=0.3)
    pm("床垫", "#ECE7DE", 0.9)
    pm("床头软包蓝", "#AFBCC4", 0.9)
    pm("床品白", "#F5F2EB", 0.9)
    pm("床品米", "#E9DFCC", 0.9)
    pm("床品蓝灰", "#B9C4C9", 0.9)
    pm("毯子燕麦", "#CDBB9C", 0.95)
    pm("毯子豆沙", "#B98F87", 0.95)
    pm("开衫酒红", "#7E3B3B", 0.98)
    pm("开衫燕麦", "#C7B391", 0.98)
    pm("窗帘米", "#E3D6BD", 0.85)
    pm("窗帘灰蓝", "#C5CDD0", 0.85)
    pm("浴帘", "#DDE3E3", 0.7)
    pm("金饰", "#C9A24A", 0.28, metallic=1.0)
    pm("镀铬", "#DADBDD", 0.1, metallic=1.0)
    pm("不锈钢拉丝", "#BFC1C3", 0.3, metallic=1.0)
    pm("抓杆白", "#EDEBE6", 0.35, coat=0.3)
    pm("镜子", "#E8ECEE", 0.03, metallic=1.0)
    pm("陶瓷白", "#F6F4EF", 0.12, coat=1.0)
    pm("灯罩", "#F3E9D6", 0.8)
    pm("呼叫红", "#C8302C", 0.4)
    pm("面板白", "#F4F2EC", 0.5)
    pm("柚木", "#8A5A35", 0.6)
    pm("排水盖", "#55575A", 0.4, metallic=0.8)
    pm("玻璃_淋浴", "#DDE8E8", 0.05)
    pm("叶绿", "#476B32", 0.55)
    pm("叶绿2", "#5E8A3A", 0.55)
    pm("茎", "#5A6B34", 0.7)
    pm("陶盆", "#B5683F", 0.75)
    pm("花瓶白", "#F2EFEA", 0.15, coat=1.0)
    pm("毛巾白", "#F4F2EC", 0.95)
    pm("毛巾灰蓝", "#AEBBC2", 0.95)
    pm("保温杯红", "#9E2F2F", 0.35, coat=0.5)
    pm("保温杯绿", "#3E6B5A", 0.35, coat=0.5)
    pm("镜框黑", "#262321", 0.4)
    pm("镜片", "#DDE6E8", 0.05)
    pm("纸白", "#F7F3EA", 0.9)
    pm("相框黑", "#2B2826", 0.45)
    pm("相框白", "#F2EFE8", 0.45)
    pm("相框橡木", "#A2774C", 0.45)
    pm("卡纸", "#FAF7F0", 0.9)
    pm("软垫", "#D8CDB8", 0.95)
    pm("软垫边", "#B6A88E", 0.95)
    pm("地毯", "#C9B79A", 0.98)
    pm("地毯边", "#8C6E57", 0.98)
    pm("出口绿", "#1E8B4B", 0.4)
    for i, h in enumerate(("#7A2F2B", "#2F4A6B", "#3F5E3A", "#C9B48A", "#8C5A7A", "#E9E1D0", "#B7764B", "#4B4B55")):
        pm("书%d" % i, h, 0.6)
    for i, h in enumerate(("#B98F87", "#8FA3A8", "#D6C08A", "#7F8F6A", "#C77F5E", "#E9E1D0", "#6E7F94", "#A7849A")):
        pm("靠垫%d" % i, h, 0.95)
    # 照片墙里的画面颜色（不放真人脸和名字：风景、城堡、动物、孩子画的画）
    for k, h in (("天蓝", "#9EC6E3"), ("天暖", "#F2D4A8"), ("远山", "#7E97A8"), ("山绿", "#6E9A55"), ("草绿", "#8DB860"),
                 ("湖蓝", "#4F86A8"), ("太阳", "#F4C542"), ("城堡灰", "#B8B2A8"), ("城堡蓝", "#4E6A93"), ("夕红", "#E07B5A"),
                 ("雪白", "#F4F6F7"), ("羊驼白", "#EFE6D6"), ("鹿棕", "#A9704A"), ("黑点", "#2A2522"), ("蜡笔红", "#E2463F"),
                 ("蜡笔橙", "#F29A3C"), ("蜡笔黄", "#F6D44B"), ("蜡笔绿", "#5DB35A"), ("蜡笔蓝", "#4A90D9"),
                 ("蜡笔紫", "#9B6BC9"), ("蜡笔粉", "#F2A0B8"), ("屋顶", "#B5533C"), ("树干", "#7A5332")):
        pm("画" + k, h, 0.7)
    for k_ in ("墙纸_竹", "墙纸_花", "墙纸_缎", "毛毡绿", "皮棕"):
        pm(k_, "#C9B79A")
    for k_, h_, r_ in (("青花蓝", "#2F4F8F", 0.15), ("花心黄", "#E8B73A", 0.6), ("花粉", "#E89BB0", 0.7),
                       ("花黄", "#F2C94C", 0.7), ("花紫", "#9B7BC4", 0.7), ("果红", "#B8352C", 0.35), ("果橙", "#E8902C", 0.45),
                       ("果黄", "#E8C24A", 0.45), ("泥土", "#4A3526", 0.95), ("墨", "#1A1816", 0.3), ("砚石", "#34363A", 0.45),
                       ("漆黑", "#141414", 0.18), ("茶汤", "#8A5A22", 0.1), ("藏蓝漆", "#23395D", 0.25), ("可可", "#4E2E1E", 0.2),
                       ("饼干", "#C8944E", 0.85)):
        pm(k_, h_, r_, coat=(0.5 if r_ < 0.3 else 0.0))
    emissive("灯泡", "#FFE7B8", 4.0)
    emissive("灯带", "#FFB35C", 2.2)
    emissive("脚灯", "#FFD9A0", 1.6)
    emissive("出口灯", "#33D17A", 2.5)
    emissive("筒灯", "#FFF1D6", 3.0)
    emissive("呼叫灯", "#FF5A4A", 1.0)


# ------------------------------------------------------------------ 小工具（照抄 F2RA）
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


def recalc(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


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


def cyl(p0, p1, r, m, name, seg=12, cap=True):
    """两点之间的圆管（抓杆、帘杆、拉绳）。"""
    a, b = Vector(p0), Vector(p1)
    d = b - a
    L = d.length
    z = d.normalized()
    x = z.orthogonal().normalized()
    y = z.cross(x)
    vs, fs = [], []
    for k in (0, 1):
        c = a if k == 0 else b
        for i in range(seg):
            ang = 2 * math.pi * i / seg
            v = c + x * (r * math.cos(ang)) + y * (r * math.sin(ang))
            vs.append(tuple(v))
    for i in range(seg):
        j = (i + 1) % seg
        fs.append((i, j, seg + j, seg + i))
    if cap:
        fs.append(tuple(range(seg))[::-1])
        fs.append(tuple(range(seg, 2 * seg)))
    o = mk_mesh(name, vs, fs, m)
    recalc(o)
    for p in o.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    return o


def plane_extrude(poly, pa, t, n, off0, off1, m, name):
    """墙面内的平面多边形 poly=[(s,z)…]（可凹）沿墙法线从 off0 拉到 off1。"""
    pts = []
    for q in poly:
        if not pts or abs(q[0] - pts[-1][0]) > 1e-7 or abs(q[1] - pts[-1][1]) > 1e-7:
            pts.append((float(q[0]), float(q[1])))
    if abs(pts[0][0] - pts[-1][0]) < 1e-7 and abs(pts[0][1] - pts[-1][1]) < 1e-7:
        pts.pop()
    tris = tessellate_polygon([[Vector((x, y, 0)) for x, y in pts]])
    N = len(pts)

    def W(s, z, off):
        q = P(pa, t, n, s, off)
        return (q[0], q[1], z)
    vs = [W(s, z, off0) for s, z in pts] + [W(s, z, off1) for s, z in pts]
    fs = []
    for a, b, c in tris:
        fs.append((a, b, c))
        fs.append((N + c, N + b, N + a))
    for i in range(N):
        j = (i + 1) % N
        fs.append((i, j, N + j, N + i))
    o = mk_mesh(name, vs, fs, m)
    recalc(o)
    return o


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
    kit.log("房间净面：" + "；".join("%s %s" % (r, [(round(p[0], 2), round(p[1], 2)) for p in FACES[r][0]])
                                 for r in ROOMS))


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
        shape = "arch" if o["kind"] == "arch" else ("round" if oid == "OF2_151" else "rect")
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


def find_face(rid, n_want):
    """按法线方向找房间的一面墙（n_want 如 (0,1) = 朝北的面，即南墙）。"""
    for fn, a, b, n in FACES[rid][1]:
        if abs(n[0] - n_want[0]) < 0.01 and abs(n[1] - n_want[1]) < 0.01:
            return face_ops(rid, a, b, n) + (n,)
    raise RuntimeError("找不到 %s 法线 %s 的墙" % (rid, n_want))


# ------------------------------------------------------------------ 公共：地面、饰面、吊顶、线脚、门套
WALL_MAT = {}
FLOOR_MAT = {"F2_REAR": None, "F2_GP1": "木地板_浅", "F2_GP1_BATH": "防滑地砖", "F2_PASS_S": "木地板_浅",
             "F2_GUEST": "木地板_浅", "F2_GUEST_BATH": "防滑地砖", "F2_CORR_E": "木地板_浅",
             "F2_GP2_BATH": "防滑地砖", "F2_PASS_N": "木地板_浅", "F2_GP2": "木地板_浅"}
FLOOR_LABEL = {"F2_REAR": "橡木人字拼地板", "F2_GP1": "防滑木纹地板（哑光防滑面）",
               "F2_GP1_BATH": "防滑瓷砖地面（平地淋浴，无高差）", "F2_PASS_S": "橡木地板", "F2_GUEST": "橡木地板",
               "F2_GUEST_BATH": "防滑瓷砖地面", "F2_CORR_E": "橡木地板",
               "F2_GP2_BATH": "防滑瓷砖地面（平地淋浴，无高差）", "F2_PASS_N": "橡木地板",
               "F2_GP2": "防滑木纹地板（哑光防滑面）"}

# 门洞过门地面：(洞口, 归哪间, 材质, 从墙中线铺到哪)："full" = 两侧都是本块，铺满墙厚；"half" = 只铺本块这一半
DOOR_STRIPS = [("OF2_165", "F2_GP1", "木地板_浅", "half"), ("OF2_166", "F2_GP2", "木地板_浅", "half"),
               ("OF2_171", "F2_GP1_BATH", "防滑地砖", "full"), ("OF2_172", "F2_GP2_BATH", "防滑地砖", "full"),
               ("OF2_154", "F2_PASS_S", "木地板_浅", "full"), ("OF2_153", "F2_PASS_N", "木地板_浅", "full"),
               ("OF2_174", "F2_GUEST", "木地板_浅", "full"), ("OF2_173", "F2_GUEST_BATH", "防滑地砖", "full"),
               ("OF2_150", "F2_CORR_E", "木地板_浅", "half"), ("OF2_168", "F2_REAR", "木地板_浅", "half"),
               ("OF2_159", "F2_REAR", "木地板_浅", "half"), ("OF2_179", "F2_PASS_N", "木地板_浅", "half"),
               ("OF2_152", "F2_CORR_E", "木地板_浅", "half"), ("OF2_151", "F2_CORR_E", "木地板_浅", "half"),
               ("OF2_155", "F2_CORR_E", "木地板_浅", "fire")]


def floors():
    for r in ROOMS:
        fv = FACES[r][0]
        if r == "F2_REAR":
            continue                       # 人字拼单独做
        key = FLOOR_MAT[r]
        m = PAL[key] if key in PAL else key
        fl = kit.polygon_floor(fv, F, 0.03, mat=m, name="F2RB_地面_" + r)
        kit.tag(fl, role="floor", room=r, level="F2", collide=True, label_zh=FLOOR_LABEL[r],
                x_finish=plan.room(r)["floor_finish"])
    # 门洞过门：和两侧地面齐平（老人房、卫生间都无门槛）
    for oid, rid, key, mode in DOOR_STRIPS:
        o = plan.opening(oid)
        cx, cy = o["center"][0], o["center"][1]
        w = float(o["width"])
        horiz = abs(math.sin(math.radians(o["angle_deg"]))) < 0.5      # 墙沿 x 走
        wall = plan.wall(o["wall"])
        th = float(wall["thickness"])
        m = PAL[key] if key in PAL else key
        rc = plan.polygon_centroid(plan.room(rid)["polygon"])
        if mode == "full":
            d0, d1 = -th / 2, th / 2
        elif mode == "fire":                          # 防火门：走廊这一半（x 23.9–24.0），塔那一半跟塔平台
            d0, d1 = -th / 2, 0.0
        else:
            sg = 1 if ((rc[1] - cy) if horiz else (rc[0] - cx)) > 0 else -1
            d0, d1 = (0.0, th / 2) if sg > 0 else (-th / 2, 0.0)
        if horiz:
            box = (w, d1 - d0, 0.03)
            ctr = (cx, cy + (d0 + d1) / 2, F - 0.03)
        else:
            box = (d1 - d0, w, 0.03)
            ctr = (cx + (d0 + d1) / 2, cy, F - 0.03)
        if oid == "OF2_151":                     # 月洞门落地平底：宽按圆和地面交点（±0.243），这里铺满洞宽下的那段
            box = (2 * math.sqrt(1.0 - (MOON_Z - F) ** 2), box[1], 0.03)
        b = kit.box(box, ctr, None, m, "F2RB_过门_" + oid, anchor="bottom")
        kit.tag(b, role="floor", room=rid, label_zh="门洞过门地面（齐平无门槛）")


def bath_grout(r, step=0.3):
    fv = FACES[r][0]
    xs = [p[0] for p in fv]
    ys = [p[1] for p in fv]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    bx = []
    x = x0 + step
    while x < x1 - 0.05:
        bx.append((x, (y0 + y1) / 2, F + 0.0006, 0.004, y1 - y0, 0.0012, 0))
        x += step
    y = y0 + step
    while y < y1 - 0.05:
        bx.append(((x0 + x1) / 2, y, F + 0.0006, x1 - x0, 0.004, 0.0012, 0))
        y += step
    o = cuboids("F2RB_砖缝_" + r, bx, PAL["砖缝"])
    kit.tag(o, role="floor", room=r, label_zh="防滑砖缝")


def _clip_rect(poly, x0, y0, x1, y1):
    def clip(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            ia, ib = inside(a), inside(b)
            if ib:
                if not ia:
                    out.append(inter(a, b))
                out.append(b)
            elif ia:
                out.append(inter(a, b))
        return out

    def ix(xc):
        return lambda a, b: (xc, a[1] + (b[1] - a[1]) * (xc - a[0]) / (b[0] - a[0]))

    def iy(yc):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (yc - a[1]) / (b[1] - a[1]), yc)
    p = poly
    for ins, it in ((lambda q: q[0] >= x0, ix(x0)), (lambda q: q[0] <= x1, ix(x1)),
                    (lambda q: q[1] >= y0, iy(y0)), (lambda q: q[1] <= y1, iy(y1))):
        if not p:
            return []
        p = clip(p, ins, it)
    return p


def herringbone():
    """后起居角橡木人字拼：0.6×0.1 m 板，45° 人字（每块板单独一张面，纹理顺板长）。"""
    r = "F2_REAR"
    fv = FACES[r][0]
    xs = [p[0] for p in fv]
    ys = [p[1] for p in fv]
    X0, X1, Y0, Y1 = min(xs), max(xs), min(ys), max(ys)
    base = kit.polygon_floor(fv, F - 0.0015, 0.0285, mat=PAL["地板缝"], name="F2RB_地面底_F2_REAR")
    kit.tag(base, role="floor", room=r, level="F2", collide=True, label_zh="人字拼底层")
    a, b, gap = 0.6, 0.1, 0.0025
    c45 = math.sqrt(0.5)
    cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2

    def W(u, v):        # 人字坐标 → 世界（转 45°）
        return (cx + (u - v) * c45, cy + (u + v) * c45)
    R = math.hypot(X1 - X0, Y1 - Y0) / 2 + 1.0
    vs, fs, uvs = [], [], []
    rnd = random.Random(11)
    kmax = int(2 * R / b) + 2
    mmax = int(2 * R / a) + 2
    for m_ in range(-mmax, mmax + 1):
        ou, ov = m_ * a, -m_ * a
        for k in range(-kmax, kmax + 1):
            for kind in ("H", "V"):
                if kind == "H":
                    u0, u1, v0, v1 = k * b, k * b + a, k * b, k * b + b
                else:
                    u0, u1, v0, v1 = k * b - b, k * b, k * b, k * b + a
                u0 += ou + gap / 2
                u1 += ou - gap / 2
                v0 += ov + gap / 2
                v1 += ov - gap / 2
                cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
                wc = W(cu, cv)
                if abs(wc[0] - cx) > (X1 - X0) / 2 + 0.5 or abs(wc[1] - cy) > (Y1 - Y0) / 2 + 0.5:
                    continue
                quad = [W(u0, v0), W(u1, v0), W(u1, v1), W(u0, v1)]
                cp = _clip_rect(quad, X0, Y0, X1, Y1)
                if len(cp) < 3:
                    continue
                du, dv = rnd.uniform(0, 3), rnd.uniform(0, 3)
                bi = len(vs)
                for (x, y) in cp:
                    # 反算人字坐标，纹理顺板长
                    uu = ((x - cx) + (y - cy)) * c45
                    vv = ((y - cy) - (x - cx)) * c45
                    vs.append((x, y, F))
                    uvs.append(((uu if kind == "H" else vv) + du, (vv if kind == "H" else uu) + dv))
                fs.append(tuple(range(bi, bi + len(cp))))
    me = bpy.data.meshes.new("F2RB_人字拼")
    me.from_pydata(vs, [], fs)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    o = bpy.data.objects.new("F2RB_人字拼", me)
    ROOT_COLL.objects.link(o)
    me.materials.append(M("木地板_浅"))
    for p_ in me.polygons:
        p_.use_smooth = False
    kit.tag(o, role="floor", room=r, level="F2", collide=True, label_zh=FLOOR_LABEL[r], x_finish="橡木人字拼")
    kit.log("人字拼 %d 块板" % len(fs))


def ceilings():
    for r in ROOMS:
        fv = FACES[r][0]
        c = kit.polygon_floor(fv, C + 0.02, 0.02, mat=PAL["吊顶白"], name="F2RB_吊顶_" + r)
        kit.tag(c, role="ceiling", room=r, level="F2")


def moon_finish(r, pa, pb, L, rot, t, ops, n):
    """东走廊南墙（有月洞门）的饰面：底边按门洞轮廓开口的整块平面；月洞门开 r=1.18 的圆口（被灰砖框盖住）。"""
    outline = [(0.0, F)]
    for (oid, s, w, h, sl, sh, o, cl) in ops:
        if oid == "OF2_151":
            sc = s
            ro = 1.18
            dz = F - MOON_Z
            a_l = math.degrees(math.atan2(dz, -math.sqrt(ro * ro - dz * dz)))
            a_l = a_l + 360 if a_l < 0 else a_l          # 约 235°
            a_r = 180 - a_l                                # 约 -55°
            K = 48
            for i in range(K + 1):
                ang = math.radians(a_l + (a_r - a_l) * i / K)
                outline.append((sc + ro * math.cos(ang), MOON_Z + ro * math.sin(ang)))
        else:
            outline += [(s - w / 2, F), (s - w / 2, F + h), (s + w / 2, F + h), (s + w / 2, F)]
    outline += [(L, F), (L, C), (0.0, C)]
    o = plane_extrude(outline, pa, t, n, 0.0, FT, WALL_MAT[r], "F2RB_墙饰面_%s_月洞门面" % r)
    kit.tag(o, role="wall", room=r, level="F2", x_finish="墙面饰面 0.02")


def wall_finishes():
    for r in ROOMS:
        m = WALL_MAT[r]
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            if L < 0.15:
                continue
            if any(q[0] == "OF2_151" for q in ops):
                moon_finish(r, pa, pb, L, rot, t, ops, n)
                continue
            p0 = P(pa, t, n, 0, FT / 2)
            p1 = P(pa, t, n, L, FT / 2)
            opl = [dict(offset=s, width=w, height=h, sill_wall=sl, shape=("arch" if sh == "arch" else "rect"))
                   for (_, s, w, h, sl, sh, _o, _c) in ops]
            try:
                o = kit.wall(p0, p1, F, C, FT, opl, mat=m, name="F2RB_墙饰面_%s_%s" % (r, fn), extend=(0.01, 0.01))
            except Exception as e:      # noqa: BLE001
                kit.warn("墙饰面 %s %s 没建成：%s" % (r, fn, e))
                continue
            kit.tag(o, role="wall", room=r, level="F2", x_finish="墙面饰面 0.02")


def bath_tile_band(r):
    """卫生间墙砖到 1.2 m 处的一条腰线（常数色细条）。"""
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 1.25):
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.004)
            o = kit.box((s1 - s0, 0.008, 0.05), (q[0], q[1], F + 1.2), rot, PAL["浴室腰线"], "F2RB_腰线_%s_%s" % (r, fn),
                        anchor="bottom")
            tg(o, r, "墙砖腰线", role="wall_mounted")
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.002)
            o = kit.box((s1 - s0, 0.004, 1.2), (q[0], q[1], F), rot, PAL["浴室下墙砖"], "F2RB_下墙砖_%s_%s" % (r, fn),
                        anchor="bottom")
            tg(o, r, "下半截暖米色墙砖", role="wall_mounted")


def crowns_skirtings(no_skirt=(), no_crown=()):
    for r in ROOMS:
        fv = FACES[r][0]
        cx, cy = room_center(r)
        path = _inset(fv, FT)
        if r not in no_crown:
            cr = parts.crown([(p[0], p[1], C) for p in path] + [(path[0][0], path[0][1], C)], center=(cx, cy),
                             name="F2RB_顶角线_" + r, room=r)
            kit.tag(cr, float_ok=True)
        if r in no_skirt:
            continue
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 0.05):
                q0 = P(pa, t, n, s0, FT)
                q1 = P(pa, t, n, s1, FT)
                sk = parts.skirting([(q0[0], q0[1], F), (q1[0], q1[1], F)], center=(cx, cy),
                                    name="F2RB_踢脚_%s_%s" % (r, fn), room=r)
                kit.tag(sk, float_ok=True)


def trims():
    """只做门洞的装饰门套（窗套归 SHELL_B）；月洞门不做门套（灰砖框另做）。"""
    for r in ROOMS:
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for (oid, s, w, h, sl, sh, o, clipped) in ops:
                if clipped or sl > 0.05 or oid == "OF2_151":
                    continue
                p = P(pa, t, n, s, FT)
                cs = parts.casing(w, h, arch=(sh == "arch"), wall_t=0.24, both_sides=False,
                                  loc=(p[0], p[1], F), rot_deg=rot, name="F2RB_门套_%s_%s" % (r, oid), room=r)
                kit.tag(cs, float_ok=True, label_zh="装饰门套")


def wainscots(r, h=0.9, panel_w=0.6, label="护墙板", m=None, skip=()):
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        extra = []
        for oid in skip:
            for q in ops:
                if q[0] == oid:
                    extra.append((q[1] - 1.3, q[1] + 1.3))
        for s0, s1 in free_intervals(L, ops, 0.1, cond=lambda q: q[4] < h + 0.02 and q[0] not in skip, extra=extra):
            q = P(pa, t, n, s0, FT)
            kw = {} if m is None else {"mat_name": m}
            ws = parts.wainscot(s1 - s0, h, panel_w=panel_w, loc=(q[0], q[1], F), rot_deg=rot,
                                name="F2RB_护墙板_%s_%s_%d" % (r, fn, int(s0 * 100)), room=r, **kw)
            kit.tag(ws, float_ok=True, label_zh=label)
        for (oid, s, w, hh, sl, sh, o, cl) in ops:
            if 0.3 < sl < h + 0.02:
                q = P(pa, t, n, s - w / 2 - 0.02, FT)
                kw = {} if m is None else {"mat_name": m}
                ws = parts.wainscot(w + 0.04, sl - 0.04, panel_w=w / 2 + 0.02, loc=(q[0], q[1], F), rot_deg=rot,
                                    name="F2RB_窗下护墙板_%s" % oid, room=r, **kw)
                kit.tag(ws, float_ok=True, label_zh=label)


SRC = {}
DUP_N = {}
SHORT = {"F2_REAR": "起居角", "F2_GP1": "GP1", "F2_GP2": "GP2", "F2_GUEST": "客房", "F2_CORR_E": "走廊", "F2_PASS_S": "南过道",
         "F2_PASS_N": "北过道", "F2_GP1_BATH": "GP1卫", "F2_GP2_BATH": "GP2卫", "F2_GUEST_BATH": "客卫", "F2_STAIR_E": "楼梯塔"}


def _hide_src(o):
    o.location.z -= 50
    return o


def D(key, loc, rot=0, room=None, label=None, **kw):
    o = kit.dup(SRC[key], (loc[0], loc[1], loc[2]), rot)
    if room:                                   # 每件一个节点，名字认得出
        base = "F2RB_%s_%s" % (SHORT.get(room, room), key)
        DUP_N[base] = DUP_N.get(base, 0) + 1
        o.name = base if DUP_N[base] == 1 else "%s_%d" % (base, DUP_N[base])
    return tg(o, room, label, **kw)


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


def ring(r0, r1, h, name, m, seg=16):
    return kit.lathe([(r0, 0), (r1, 0), (r1, h), (r0, h), (r0, 0)], seg, (0, 0, 0), None, m, name)


def build_sources():
    # 绿植：陶盆 + 一丛宽叶（照抄 F2RA 的做法）
    pot = kit.lathe([(0, 0), (0.16, 0), (0.21, 0.36), (0.22, 0.38), (0.0, 0.38)], 40, (0, 0, 0), None,
                    PAL["陶盆"], "盆")
    vs, fs = [], []
    rnd = random.Random(3)
    for i in range(24):
        a = rnd.uniform(0, 2 * math.pi)
        el = rnd.uniform(35, 75)
        L = rnd.uniform(0.4, 0.75)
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
    SRC["绿植"] = _hide_src(join([pot, lv], "F2RB_src_绿植"))
    # 小绿植（桌面、窗台）
    pot2 = kit.lathe([(0, 0), (0.06, 0), (0.075, 0.12), (0.0, 0.12)], 16, (0, 0, 0), None, PAL["花瓶白"], "小盆")
    vs, fs = [], []
    rnd = random.Random(5)
    for i in range(12):
        a = rnd.uniform(0, 2 * math.pi)
        el = rnd.uniform(30, 80)
        L = rnd.uniform(0.12, 0.22)
        ca, sa = math.cos(a), math.sin(a)
        b = len(vs)
        for k in range(4):
            u = k / 3
            r_ = L * u * math.cos(math.radians(el))
            z = 0.11 + L * u * math.sin(math.radians(el)) - 0.1 * L * u * u
            hw = L * 0.2 * math.sin(math.pi * min(0.95, max(0.05, u)))
            vs.append((r_ * ca - sa * hw, r_ * sa + ca * hw, z))
            vs.append((r_ * ca + sa * hw, r_ * sa - ca * hw, z))
        for k in range(3):
            fs.append((b + 2 * k, b + 2 * k + 1, b + 2 * k + 3, b + 2 * k + 2))
    lv2 = mk_mesh("小叶", vs, fs, PAL["叶绿"])
    SRC["小绿植"] = _hide_src(join([pot2, lv2], "F2RB_src_小绿植"))
    # 台灯（陶瓷座 + 布罩）
    base = kit.lathe([(0, 0), (0.08, 0), (0.09, 0.03), (0.11, 0.14), (0.08, 0.26), (0.02, 0.3), (0.012, 0.42),
                      (0.0, 0.42)], 36, (0, 0, 0), None, PAL["陶瓷白"], "灯座")
    shade = kit.lathe([(0.16, 0.36), (0.1, 0.58)], 48, (0, 0, 0), None, PAL["灯罩"], "灯罩")
    SRC["台灯"] = _hide_src(join([base, shade], "F2RB_src_台灯"))
    # 书一摞（3 本）
    bx = [(0, 0, 0.0175, 0.24, 0.17, 0.035, 0), (0.005, 0.0, 0.05, 0.22, 0.155, 0.03, 8),
          (-0.004, 0.003, 0.0775, 0.2, 0.14, 0.025, -6)]
    SRC["书摞"] = _hide_src(cuboids("F2RB_src_书摞", bx, PAL["书0"]))
    # 保温杯（两种颜色）
    for key, mk in (("保温杯红", "保温杯红"), ("保温杯绿", "保温杯绿")):
        body = kit.lathe([(0, 0), (0.033, 0), (0.036, 0.01), (0.036, 0.17), (0.033, 0.175), (0.0, 0.175)], 20,
                         (0, 0, 0), None, PAL[mk], "杯身")
        band = ring(0.0365, 0.0372, 0.012, "杯箍", PAL["不锈钢拉丝"], 20)
        band.location.z = 0.165
        lid = kit.lathe([(0, 0.175), (0.034, 0.175), (0.035, 0.215), (0.03, 0.225), (0.0, 0.228)], 20,
                        (0, 0, 0), None, PAL["不锈钢拉丝"], "杯盖")
        SRC[key] = _hide_src(join([body, band, lid], "F2RB_src_" + key))
    # 老花镜（折好平放）：两片镜片 + 镜框 + 鼻梁 + 折起的镜腿
    pcs = []
    for dx in (-0.031, 0.031):
        fr = ring(0.0215, 0.025, 0.004, "镜圈", PAL["镜框黑"], 16)
        fr.location = (dx, 0, 0)
        ln = kit.cylinder(0.0215, 0.002, (dx, 0, 0.001), None, PAL["镜片"], "镜片", segments=16)
        pcs += [fr, ln]
    br = kit.box((0.014, 0.004, 0.003), (0, 0.008, 0.002), None, PAL["镜框黑"], "鼻梁")
    t1 = kit.box((0.115, 0.003, 0.003), (0.0, 0.03, 0.006), 3, PAL["镜框黑"], "镜腿1")
    t2 = kit.box((0.115, 0.003, 0.003), (0.0, 0.034, 0.0095), -3, PAL["镜框黑"], "镜腿2")
    SRC["老花镜"] = _hide_src(join(pcs + [br, t1, t2], "F2RB_src_老花镜"))
    # 水杯
    SRC["水杯"] = _hide_src(kit.lathe([(0, 0), (0.035, 0), (0.04, 0.11), (0.037, 0.11), (0.032, 0.004), (0, 0.004)],
                                      16, (0, 0, 0), None, M("玻璃_清"), "F2RB_src_水杯"))
    # 壁灯（黄铜臂 + 小灯罩）
    pl = kit.cylinder(0.05, 0.012, (0, 0, 0), (90, 0, 0), PAL["金饰"], "壁灯底", segments=16)
    arm = kit.box((0.015, 0.16, 0.015), (0, -0.08, 0.0), None, PAL["金饰"], "壁灯臂")
    sh = kit.lathe([(0.0, 0.0), (0.07, 0.0), (0.045, 0.12), (0.0, 0.12)], 16, (0, -0.16, 0.0), None, PAL["灯罩"], "壁灯罩")
    SRC["壁灯"] = _hide_src(join([arm, pl, sh], "F2RB_src_壁灯"))   # 主体用不带旋转的灯臂，复制时旋转才不被覆盖
    # 第五版（合装 A11）：原点挪到灯座背面中心（局部 +y 最大处），放置点就是墙面，灯座不再埋进墙
    _sc = SRC["壁灯"]
    _ymax = max(v.co.y for v in _sc.data.vertices)
    for v in _sc.data.vertices:
        v.co.y -= _ymax
    # 叠好的毛巾
    SRC["毛巾叠"] = _hide_src(cuboids("F2RB_src_毛巾叠", [(0, 0, 0.03, 0.34, 0.24, 0.06, 0),
                                                         (0, 0, 0.09, 0.33, 0.235, 0.06, 2)], PAL["毛巾白"]))
    # 吸顶灯（奶白灯罩 + 金边），原点 = 灯顶贴吊顶
    dome = kit.lathe([(0.0, -0.13), (0.12, -0.12), (0.2, -0.07), (0.22, -0.02), (0.0, -0.02)], 40, (0, 0, 0), None,
                     PAL["灯罩"], "灯罩")
    rim = kit.lathe([(0.23, -0.025), (0.24, 0.0), (0.0, 0.0), (0.0, -0.02), (0.23, -0.025)], 40, (0, 0, 0), None,
                    PAL["金饰"], "金边")
    glow = kit.lathe([(0.0, -0.135), (0.1, -0.125), (0.0, -0.125)], 40, (0, 0, 0), None, PAL["灯泡"], "发光")
    for o_ in (dome, rim, glow):
        o_.data.name = o_.name
    SRC["吸顶灯"] = _hide_src(join([dome, rim, glow], "F2RB_src_吸顶灯"))
    # 筒灯（嵌入）
    SRC["筒灯"] = _hide_src(join([ring(0.06, 0.075, 0.006, "筒灯圈", PAL["面板白"], 12),
                                  kit.cylinder(0.06, 0.003, (0, 0, 0.002), None, PAL["筒灯"], "筒灯面", segments=12)],
                                 "F2RB_src_筒灯"))
    # 灯笼吊灯（起居角）：顶盘 + 吊杆 + 六角灯笼
    cap = kit.cylinder(0.08, 0.02, (0, 0, -0.02), None, PAL["金饰"], "吊盘", segments=16)
    rod = kit.cylinder(0.008, 0.9, (0, 0, -0.92), None, PAL["金饰"], "吊杆", segments=8)
    lant = kit.lathe([(0.0, -1.42), (0.12, -1.4), (0.2, -1.3), (0.2, -1.02), (0.12, -0.95), (0.03, -0.92),
                      (0.0, -0.92)], 6, (0, 0, 0), None, PAL["灯罩"], "灯笼")
    bulb = kit.lathe([(0.0, -1.28), (0.05, -1.22), (0.0, -1.12)], 10, (0, 0, 0), None, PAL["灯泡"], "灯泡")
    SRC["灯笼吊灯"] = _hide_src(join([cap, rod, lant, bulb], "F2RB_src_灯笼吊灯"))
    # 第三遍：低多边形程序盆栽换素材库真植物
    for k_ in ("绿植", "小绿植"):
        bpy.data.objects.remove(SRC[k_], do_unlink=True)
    SRC["绿植"] = kit.place("pot_plant_b", (0, 0, -50), 0, 1.15, name="F2RB_src_绿植")
    SRC["小绿植"] = kit.place("pot_succulent", (0, 0, -50), 0, 1.0, name="F2RB_src_小绿植")


def books_row(x0, y0, z, dirdeg, length, room, name, depth=0.2, hmin=0.18, hmax=0.27, seed=1, each=False):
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
        if rnd.random() < 0.08:
            s += rnd.uniform(0.04, 0.12)
    for k, bx in groups.items():
        if each:                               # 能拿的书：一本一个节点
            for i, b in enumerate(bx):
                o = cuboids("%s_%d" % (name, k) if i == 0 else "%s_%d_%d" % (name, k, i + 1), [b], PAL["书%d" % k])
                tg(o, room, "书", clickable=True)
            continue
        o = cuboids("%s_%d" % (name, k), bx, PAL["书%d" % k])
        tg(o, room, "书")


def ceiling_light(x, y, room, power=60, label="吸顶灯", k=2700):
    D("吸顶灯", (x, y, C), 0, room, label, role="ceiling")
    kit.light("point", (x, y, C - 0.35), power, k, size=0.12, name="F2RB_灯_%s_%.1f_%.1f" % (room, x, y), room=room)


# ------------------------------------------------------------------ 家具
def drape(name, X, yc, lx0, lx1, hw, ztop, zbot, m, nl=16, fold=0.018, foot=True, freq=11.0, phase=0.0):
    """搭下来的布（被子、搭毯）：顶面盖在 lx0–lx1、半宽 hw，两侧垂到 zbot，带竖褶；foot=True 时床尾也垂下。"""
    side = []
    ns = 6
    for k in range(ns):                         # 侧边从下往上
        t = k / (ns - 1)
        side.append((hw + 0.028 * (1 - t) ** 1.5, zbot + (ztop - 0.035 - zbot) * t, 1 - t))
    side.append((hw - 0.012, ztop - 0.01, 0.0))
    # 截面：左侧（-y）从下到上、顶面、右侧（+y）从上到下
    prof =[(-a, z, h) for (a, z, h) in side] + [(-hw + 0.06 + (2 * hw - 0.12) * j / 7, ztop + 0.006 * math.sin(j * 1.3), 0.0)
                                                for j in range(8)] + [(a, z, h) for (a, z, h) in reversed(side)]
    rows = []
    for i in range(nl):
        u = i / (nl - 1)
        rows.append((lx0 + (lx1 - lx0) * u, 0.0))
    if foot:
        for j, tj in enumerate((0.25, 0.55, 0.8, 1.0)):
            rows.append((lx1 + 0.012 + 0.016 * tj, tj))
    vs, fs = [], []
    for (lx, tj) in rows:
        for (ly, z, hang) in prof:
            s_ = 1 if ly > 0 else -1
            dly = fold * math.sin(lx * freq + phase + (0 if ly > 0 else 1.7)) * hang      # 侧边竖褶
            zz = z
            llx = lx
            if tj > 0:                                                               # 床尾垂下，角上往外包住
                top_pt = hang == 0 and z >= ztop - 0.02
                frac = 1.0 if top_pt else (1.0 - hang)
                llx = lx1 + (lx - lx1) * frac
                if top_pt:
                    zz = ztop - (ztop - zbot + 0.02) * tj
                    ly = ly * (1.0 + (0.028 / hw) * tj * abs(ly) / hw)
                    llx += 0.006 * math.sin(ly * 9.0 + phase) * tj
            vs.append((X(llx), yc + ly + s_ * dly, F + zz))
    w = len(prof)
    for i in range(len(rows) - 1):
        for j in range(w - 1):
            a = i * w + j
            fs.append((a, a + 1, a + w + 1, a + w))
    o = mk_mesh(name, vs, fs, m)
    for p_ in o.data.polygons:
        p_.use_smooth = True
    return o


def turned_leg(x, y, h, name, top_r=0.032):
    """车木腿 / 床头柱：底细、中段直、顶端收头。"""
    prof = [(0.0, 0.0), (0.022, 0.0), (0.024, 0.03), (0.02, 0.06), (0.027, 0.1), (top_r, 0.16), (top_r, h - 0.06),
            (top_r + 0.006, h - 0.04), (top_r - 0.004, h - 0.02), (top_r * 0.6, h), (0.0, h + 0.012)]
    return kit.lathe(prof, 12, (x, y, F), None, PAL["胡桃木_浅"], name)


def pillow_mesh(name, X, yc, lx, zc, Lx, Ly, h, tilt_deg, m, dent=0.035):
    """有厚度、边缘收薄、中间有压痕的枕头。局部 x 沿床长、y 横向、z 向上；绕 y 转 tilt_deg（立起来斜靠床头用）。"""
    nx, ny = 8, 10
    ca, sa = math.cos(math.radians(tilt_deg)), math.sin(math.radians(tilt_deg))
    vs, fs = [], []
    for side in (1, -1):                      # 上面、下面
        for i in range(nx + 1):
            u = -1 + 2 * i / nx
            for j in range(ny + 1):
                v = -1 + 2 * j / ny
                f = max(0.0, (1 - abs(u) ** 2.5)) ** 0.55 * max(0.0, (1 - abs(v) ** 2.5)) ** 0.55
                z = side * h / 2 * f
                if side > 0:
                    z -= dent * math.exp(-(u * u * 2.2 + v * v * 1.4) / 0.35) * f      # 中间压痕
                x = u * Lx / 2
                y = v * Ly / 2
                x2, z2 = x * ca + z * sa, -x * sa + z * ca
                vs.append((X(lx + x2), yc + y, F + zc + z2))
    w = ny + 1
    off = (nx + 1) * w
    for i in range(nx):
        for j in range(ny):
            a = i * w + j
            fs.append((a, a + w, a + w + 1, a + 1))
            b = off + a
            fs.append((b, b + 1, b + w + 1, b + w))
    o = mk_mesh(name, vs, fs, m)
    recalc(o)
    for p_ in o.data.polygons:
        p_.use_smooth = True
    return o


def single_bed(hx, yc, dirx, room, name, width=0.96, length=2.08, head_m="床头软包", duvet="床品白", throw="毯子燕麦",
               pillow2="床品米", phase=0.0):
    """单人床（第三遍：床品加棉麻布纹、被面细褶、枕头压痕、搭毯华夫格）：车木床头柱 + 软包床头 + 上下横档；
    侧帮 + 床尾横档 + 车木床脚；圆角床垫；被子两侧垂褶 + 床尾垂片；两个枕头（一平放、一斜靠床头）；床尾搭毯。
    床头贴 x=hx 的墙，床往 dirx（-1 西 / +1 东）伸。两张中间放共用床头柜 = 可合可分的双床。"""
    def X(lx):
        return hx + dirx * lx
    W = width
    objs = []
    for sg in (-1, 1):
        objs.append(turned_leg(X(0.04), yc + sg * (W / 2 - 0.01), 1.12, name + "_床头柱", top_r=0.034))
    objs.append(bbox_((0.06, W - 0.04, 0.08), (X(0.04), yc, F + 0.98), 0, PAL["胡桃木_浅"], name + "_床头顶档", room,
                      width=0.012))
    objs.append(bbox_((0.05, W - 0.04, 0.07), (X(0.04), yc, F + 0.3), 0, PAL["胡桃木_浅"], name + "_床头下档", room))
    objs.append(bbox_((0.07, W - 0.1, 0.6), (X(0.055), yc, F + 0.375), 0, PAL[head_m], name + "_床头软包", room,
                      width=0.03))
    for k in range(3):
        for zz in (0.55, 0.78):
            b = kit.lathe([(0.0, 0.0), (0.012, 0.0), (0.0, 0.01)], 8, (X(0.09), yc + (k - 1) * (W - 0.2) / 2.5, F + zz),
                          (0, 90 * dirx, 0), PAL["床头软包"], "拉扣")
            objs.append(b)
    for sg in (-1, 1):
        objs.append(bbox_((length - 0.1, 0.04, 0.15), (X(0.07 + (length - 0.1) / 2), yc + sg * (W / 2 - 0.02), F + 0.21),
                          0, PAL["胡桃木_浅"], name + "_侧帮", room, width=0.006))
        objs.append(turned_leg(X(length - 0.03), yc + sg * (W / 2 - 0.02), 0.38, name + "_床脚", top_r=0.03))
    objs.append(bbox_((0.04, W - 0.02, 0.15), (X(length - 0.03), yc, F + 0.21), 0, PAL["胡桃木_浅"], name + "_床尾横档",
                      room, width=0.006))
    objs.append(kit.beveled_box((length - 0.1, W - 0.03, 0.22), (X(0.07 + (length - 0.1) / 2), yc, F + 0.36), None,
                                FB("床垫"), name + "_床垫", anchor="bottom", width=0.06, segments=3))
    objs.append(kit.beveled_box((0.2, W + 0.01, 0.05), (X(0.78), yc, F + 0.575), None, FB("床品米"), name + "_翻边",
                                anchor="bottom", width=0.022, segments=3))
    # 两个枕头：平放的那个中间有压痕；斜靠床头的立起来（绕 y 转 78°）
    tg(pillow_mesh(name + "_枕头1", X, yc, 0.5, 0.645, 0.44, W - 0.2, 0.15, 0.0, FB("床品白"), dent=0.035), room, "枕头",
       clickable=True)
    tg(pillow_mesh(name + "_枕头2", X, yc, 0.2, 0.79, 0.44, W - 0.26, 0.13, 78.0, FB(pillow2), dent=0.02), room, "靠着床头的枕头",
       clickable=True)
    bed = join(objs, name)
    tg(bed, room, "单人床（两张中间放共用床头柜，可合可分）", clickable=True, collide=True, float_ok=False)
    # 被子：两侧垂褶；高精版加细分 + 云噪声位移出细褶（网页版导出前去掉这两个修改器）
    hw_ = (W - 0.03) / 2 + 0.012
    dv = drape(name + "_被子", X, yc, 0.78, length - 0.004, hw_, 0.6, 0.34, FB(duvet), foot=False, phase=phase)
    tg(dv, room, "被子（棉麻布纹，两侧垂褶）")
    sub = dv.modifiers.new("细分", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    tex = bpy.data.textures.get("F2RB_被面细褶") or bpy.data.textures.new("F2RB_被面细褶", "CLOUDS")
    tex.noise_scale = 0.05
    tex.noise_depth = 2
    dsp = dv.modifiers.new("细褶", "DISPLACE")
    dsp.texture = tex
    dsp.texture_coords = "GLOBAL"
    dsp.strength = 0.016
    dsp.mid_level = 0.5
    fl = kit.beveled_box((0.03, 2 * hw_ + 0.05, 0.27), (X(length + 0.005), yc, F + 0.34), None, FB(duvet), name + "_被子床尾",
                         anchor="bottom", width=0.014, segments=3)
    tg(fl, room, "被子床尾垂片")
    # 床尾搭毯 + 华夫格（凸起的细格条，间距 3 cm）
    th = drape(name + "_搭毯", X, yc, length - 0.6, length - 0.2, (W - 0.03) / 2 + 0.03, 0.628, 0.42, FB(throw), nl=8,
               fold=0.012, foot=False, freq=19.0, phase=phase + 1.0)
    grid = []
    hwt = (W - 0.03) / 2 - 0.04
    lx_a, lx_b = length - 0.58, length - 0.22
    zt = F + 0.634
    k = 0
    while lx_a + 0.03 * k <= lx_b:
        grid.append((X(lx_a + 0.03 * k), yc, zt - 0.002, 0.005, 2 * hwt, 0.005, 0))
        k += 1
    k = 0
    while -hwt + 0.03 * k <= hwt:
        grid.append((X((lx_a + lx_b) / 2), yc - hwt + 0.03 * k, zt - 0.002, lx_b - lx_a, 0.005, 0.005, 0))
        k += 1
    wf = cuboids(name + "_搭毯华夫格", grid, FB(throw))
    th = join([th, wf], name + "_搭毯")
    tg(th, room, "床尾搭毯（华夫格纹）")
    strips = []
    for sg in (-1, 1):
        strips.append(kit.box((length - 0.3, 0.012, 0.008), (X(0.07 + (length - 0.1) / 2), yc + sg * (W / 2 - 0.05), F + 0.205),
                              None, PAL["灯带"], name + "_灯带"))
    st = join(strips, name + "_起夜灯带")
    tg(st, room, "床边起夜灯带（感应，琥珀色低亮）", role="light")
    return bed


def chair_with_cardigan(x, y, phi, room, name, knit="开衫酒红"):
    """木椅（座高 0.46）+ 搭在椅背上的开衫。phi = 椅子正面朝向（度）。"""
    T = TR(x, y, phi)
    objs = []
    objs.append(bbox_((0.44, 0.44, 0.04), (x, y, F + 0.42), phi, PAL["橡木"], name + "_座", room))
    for lx, ly in ((0.19, 0.19), (0.19, -0.19), (-0.19, 0.19), (-0.19, -0.19)):
        h = 0.42 if lx > 0 else 0.92
        p = T(lx, ly)
        objs.append(bbox_((0.035, 0.035, h), (p[0], p[1], F), phi, PAL["橡木"], name + "_腿", room, width=0.004))
    p = T(-0.19, 0)
    objs.append(bbox_((0.035, 0.42, 0.07), (p[0], p[1], F + 0.85), phi, PAL["橡木"], name + "_搭脑", room))
    for ly in (-0.1, 0.0, 0.1):
        q = T(-0.19, ly)
        objs.append(bbox_((0.02, 0.03, 0.36), (q[0], q[1], F + 0.49), phi, PAL["橡木"], name + "_背条", room, width=0.003))
    ch = join(objs, name)
    tg(ch, room, "木椅", clickable=True, collide=True, float_ok=False)
    # 开衫：从椅背前面垂下、翻过搭脑、后面垂下，两只袖子在后面
    # 只搭住椅背上半：前片短（领口和门襟翻在前面），后片长；宽度两边收窄成肩线
    prof = [(-0.165, 0.76), (-0.168, 0.82), (-0.172, 0.88), (-0.18, 0.92), (-0.19, 0.938), (-0.205, 0.935),
            (-0.222, 0.905), (-0.234, 0.82), (-0.242, 0.70), (-0.246, 0.60), (-0.244, 0.52)]
    vs, fs = [], []
    ny = 11
    for i, (lx, lz) in enumerate(prof):
        half = 0.15 if i < 7 else 0.15 + 0.03 * (i - 6) / 4      # 后片下摆略宽
        for j in range(ny):
            u = j / (ny - 1)
            ly = -half + 2 * half * u
            wob = 0.008 * math.sin(j * 1.9 + i * 1.1) if i not in (3, 4, 5) else 0.0
            sag = 0.03 * math.sin(math.pi * u) if i >= 8 else 0.0     # 下摆中间垂一点
            q = T(lx + wob, ly)
            vs.append((q[0], q[1], F + lz - sag))
    for i in range(len(prof) - 1):
        for j in range(ny - 1):
            a = i * ny + j
            fs.append((a, a + 1, a + ny + 1, a + ny))
    cg = mk_mesh(name + "_开衫", vs, fs, PAL[knit])
    sl = []
    for k, ly in enumerate((-0.15, 0.15)):       # 两只袖子从肩头垂下，一只略往外搭
        p0 = T(-0.215, ly)
        p1 = T(-0.25, ly * 1.25)
        p2 = T(-0.255 - 0.03 * k, ly * 1.35)
        sl.append(cyl((p0[0], p0[1], F + 0.92), (p1[0], p1[1], F + 0.72), 0.04, PAL[knit], "袖上", seg=8))
        sl.append(cyl((p1[0], p1[1], F + 0.72), (p2[0], p2[1], F + 0.46), 0.034, PAL[knit], "袖下", seg=8))
    for z in (0.79, 0.84, 0.89):                # 门襟纽扣
        b = T(-0.163, 0.0)
        sl.append(kit.cylinder(0.008, 0.004, (b[0], b[1], F + z), (0, 90, phi), PAL["卡纸"], "纽扣", segments=8))
    cg = join([cg] + sl, name + "_开衫")
    tg(cg, room, "搭在椅背上的开衫", clickable=True)


def desk(x, y, phi, room, name, L=1.1, Dp=0.55):
    """写字桌：桌面 + 抽屉 + 四条细腿，正面朝 phi。"""
    T = TR(x, y, phi)
    objs = [bbox_((Dp, L, 0.035), (x, y, F + 0.715), phi, PAL["胡桃木"], name + "_桌面", room)]
    p = T(-0.02, 0)
    objs.append(bbox_((Dp - 0.08, L - 0.1, 0.12), (p[0], p[1], F + 0.595), phi, PAL["胡桃木"], name + "_抽屉", room))
    for ly in (-0.25, 0.25):
        q = T(Dp / 2 - 0.035, ly)
        objs.append(bbox_((0.01, 0.12, 0.02), (q[0], q[1], F + 0.645), phi, PAL["金饰"], name + "_拉手", room, width=0.003))
    for lx, ly in ((Dp / 2 - 0.04, L / 2 - 0.04), (Dp / 2 - 0.04, -L / 2 + 0.04), (-Dp / 2 + 0.04, L / 2 - 0.04),
                   (-Dp / 2 + 0.04, -L / 2 + 0.04)):
        q = T(lx, ly)
        objs.append(bbox_((0.04, 0.04, 0.595), (q[0], q[1], F), phi, PAL["胡桃木"], name + "_腿", room, width=0.004))
    d = join(objs, name)
    tg(d, room, "写字桌", clickable=True, collide=True, float_ok=False)
    return d


def call_button(rid, face_n, s, room, name, z_btn=0.5, cord=True):
    """紧急呼叫：红色按钮（坐着够得到）+ 红色拉绳垂到离地 0.10（倒地够得到）。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    q = P(pa, t, n, s, FT + 0.012)
    pl = kit.box((0.09, 0.024, 0.12), (q[0], q[1], F + z_btn - 0.06), rot, PAL["面板白"], name + "_面板", anchor="bottom")
    q2 = P(pa, t, n, s, FT + 0.03)
    bt = kit.cylinder(0.022, 0.014, (q2[0], q2[1], F + z_btn + 0.01), (90, 0, rot), PAL["呼叫红"], name + "_按钮", segments=16)
    objs = [pl, bt]
    if cord:
        q3 = P(pa, t, n, s, FT + 0.035)
        objs.append(cyl((q3[0], q3[1], F + z_btn - 0.06), (q3[0], q3[1], F + 0.14), 0.004, PAL["呼叫红"], "拉绳", seg=8))
        tri = kit.box((0.06, 0.008, 0.05), (q3[0], q3[1], F + 0.10), rot, PAL["呼叫红"], "拉环", anchor="bottom")
        objs.append(tri)
    o = join(objs, name)
    tg(o, room, "紧急呼叫按钮（按钮离地 %.2f，拉绳末端离地 0.10）" % z_btn, role="wall_mounted", clickable=True)
    return o


def wall_box(rid, face_n, s, off, size, z0, m, name, label, room=None, **kw):
    """贴某面墙放一个盒子：size=(沿墙, 离墙深, 高)，off=离结构面的距离（盒子背面）。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    q = P(pa, t, n, s, off + size[1] / 2)
    o = kit.beveled_box(size, (q[0], q[1], z0), rot, m, name, anchor="bottom", width=0.005)
    return tg(o, room or rid, label, **kw)


def wpt(rid, face_n, s, off, z):
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    q = P(pa, t, n, s, off)
    return (q[0], q[1], z)


def S(rid, face_n, w):
    """世界坐标 w（墙沿 x 走时是 x，沿 y 走时是 y）→ 这面墙上的 s。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    return (w - pa[0]) / t[0] if abs(t[0]) > 0.5 else (w - pa[1]) / t[1]


# ------------------------------------------------------------------ 卫生间
def toilet(rid, face_n, s, name, accessible=True):
    """挂墙坐便器 + 隐藏水箱墙；座圈顶 = 0.45。返回（坐便器前沿离墙, 轴线方向）。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    room = rid
    # 隐藏水箱假墙（瓷砖面）+ 大冲水面板（高 1.0，单手可按）
    q = P(pa, t, n, s, FT + 0.09)
    box = kit.beveled_box((0.62, 0.18, 1.12), (q[0], q[1], F), rot, PAL["浴室墙砖"], name + "_水箱墙", anchor="bottom", width=0.006)
    tg(box, room, "隐藏水箱假墙", role="wall_mounted")
    q = P(pa, t, n, s, FT + 0.18 + 0.006)
    fp = kit.beveled_box((0.26, 0.012, 0.17), (q[0], q[1], F + 0.92), rot, PAL["镀铬"], name + "_冲水面板", anchor="bottom",
                         width=0.003)
    tg(fp, room, "冲水面板（大按键，单手可按）", role="wall_mounted")
    # 坐便器：椭圆碗 + 座圈
    back = FT + 0.18
    q = P(pa, t, n, s, back + 0.3)
    bowl = kit.lathe([(0.0, 0.0), (0.11, 0.0), (0.15, 0.05), (0.19, 0.2), (0.2, 0.33), (0.18, 0.37), (0.0, 0.37)], 24,
                     (q[0], q[1], F + 0.04), (0, 0, rot), PAL["陶瓷白"], name + "_碗")
    bowl.scale = (1.0, 1.45, 1.0)
    seat = kit.lathe([(0.12, 0.0), (0.2, 0.0), (0.205, 0.02), (0.19, 0.04), (0.12, 0.04), (0.12, 0.0)], 24,
                     (q[0], q[1], F + 0.41), (0, 0, rot), PAL["陶瓷白"], name + "_座圈")
    seat.scale = (1.0, 1.45, 1.0)
    neck = kit.beveled_box((0.3, 0.2, 0.28), (P(pa, t, n, s, back + 0.1)[0], P(pa, t, n, s, back + 0.1)[1], F + 0.12),
                           rot, PAL["陶瓷白"], name + "_挂墙颈", anchor="bottom", width=0.03)
    o = join([bowl, seat, neck], name)
    tg(o, room, "挂墙坐便器（座高 0.45）", clickable=True, collide=True)
    front = back + 0.3 + 0.2 * 1.45
    return pa, t, n, rot, front


def grab_bars_toilet(rid, face_n, s, side_face_n, name, front, toilet_seat=0.45):
    """GB 55019 3.1.8：靠墙一侧 L 形抓杆，另一侧（轮椅接近）可上翻水平抓杆。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    room = rid
    zb = toilet_seat + 0.30                     # 抓杆高出座圈 0.30（规范 0.25–0.35）
    d = 0.035                                   # 直径 35 mm（规范 30–40）
    clr = 0.045                                 # 内侧离墙 45 mm（规范 ≥40）
    # 侧墙（L 形抓杆所在）
    spa, spb, sL, srot, st, sops, sn = find_face(rid, side_face_n)
    # 侧墙到坐便器轴线的距离
    ax = P(pa, t, n, s, 0)
    dist_axis = (ax[0] - spa[0]) * sn[0] + (ax[1] - spa[1]) * sn[1] - FT
    yoff = FT + clr + d / 2                     # 抓杆中心离结构面
    # L 杆在侧墙上：沿坐便器轴线方向（n）从后墙 0.2 到前沿 +0.2
    ss = (ax[0] - spa[0]) * st[0] + (ax[1] - spa[1]) * st[1]     # 坐便器后墙交线在侧墙上的位置
    # 侧墙上沿 st 的方向是否和后墙法线 n 同向
    sgn = 1 if (st[0] * n[0] + st[1] * n[1]) > 0 else -1
    h0 = ss + sgn * (FT + 0.2)
    h1 = ss + sgn * (front + 0.2)               # 竖杆在坐便器前端 +0.20（规范 0.15–0.25）
    p0 = P(spa, st, sn, h0, yoff)
    p1 = P(spa, st, sn, h1, yoff)
    objs = [cyl((p0[0], p0[1], F + zb), (p1[0], p1[1], F + zb), d / 2, PAL["抓杆白"], "L杆横"),
            cyl((p1[0], p1[1], F + zb), (p1[0], p1[1], F + 1.50), d / 2, PAL["抓杆白"], "L杆竖")]
    for (pp, zz) in ((p0, zb), (p1, 1.50)):
        w0 = P(spa, st, sn, (h0 if pp is p0 else h1), FT)
        w1 = P(spa, st, sn, (h0 if pp is p0 else h1), yoff)
        objs.append(cyl((w0[0], w0[1], F + zz), (w1[0], w1[1], F + zz), 0.012, PAL["抓杆白"], "L杆支脚"))
        objs.append(cyl((w0[0], w0[1], F + zz), (w0[0] + sn[0] * 0.008, w0[1] + sn[1] * 0.008, F + zz), 0.035,
                        PAL["抓杆白"], "L杆底座"))
    lbar = join(objs, name + "_L形抓杆")
    tg(lbar, room, "L 形安全抓杆（横杆高出座圈 0.30，竖杆顶离地 1.50）", role="wall_mounted", clickable=True)
    # 上翻抓杆：装在水箱假墙上，在轴线的另一侧（远离侧墙），离轴线 0.38
    pside = P(pa, t, n, s + 0.38, 0)
    dside = (pside[0] - spa[0]) * sn[0] + (pside[1] - spa[1]) * sn[1]
    s_sw = s + 0.38 if dside > dist_axis else s - 0.38
    a0 = P(pa, t, n, s_sw, FT + 0.18)
    a1 = P(pa, t, n, s_sw, FT + 0.18 + 0.78)
    objs = [cyl((a0[0], a0[1], F + zb), (a1[0], a1[1], F + zb), d / 2, PAL["抓杆白"], "上翻杆上"),
            cyl((a0[0], a0[1], F + zb - 0.09), (a1[0], a1[1], F + zb - 0.09), d / 2, PAL["抓杆白"], "上翻杆下"),
            cyl((a1[0], a1[1], F + zb - 0.09), (a1[0], a1[1], F + zb), d / 2, PAL["抓杆白"], "上翻杆端")]
    bp = P(pa, t, n, s_sw, FT + 0.10)
    objs.append(kit.beveled_box((0.09, 0.20, 0.2), (bp[0], bp[1], F + zb - 0.14), rot, PAL["不锈钢拉丝"], "上翻杆座",
                                anchor="bottom", width=0.005))
    sw = join(objs, name + "_上翻抓杆")
    tg(sw, room, "可上翻水平安全抓杆（轮椅接近一侧，高出座圈 0.30，长 0.78）", role="wall_mounted", clickable=True)
    # 取纸器：侧前方（L 杆一侧墙上，坐便器前沿附近，离地 0.70）
    tp = P(spa, st, sn, ss + sgn * (front + 0.08), FT + 0.06)
    holder = kit.cylinder(0.055, 0.11, (tp[0] - st[0] * 0.055, tp[1] - st[1] * 0.055, F + 0.62), (0, 90, srot),
                          PAL["毛巾白"], name + "_卷纸")
    tg(holder, room, "取纸器（坐便器侧前方）", role="wall_mounted")
    GB.setdefault(rid, {}).update({
        "座圈顶离地": toilet_seat, "两侧抓杆高出座圈": round(zb - toilet_seat, 3), "抓杆直径": d,
        "抓杆内侧离墙净距": clr, "L杆横杆长": round(abs(h1 - h0), 3), "L杆竖杆在坐便器前端外": 0.2,
        "L杆竖杆顶离地": 1.50, "上翻杆长": 0.78, "坐便器轴线离侧墙饰面": round(dist_axis, 3),
        "坐便器前沿离后墙饰面": round(front - FT, 3)})
    return ss, sgn, spa, st, sn


def accessible_bath(rid, far_n, door_n, toilet_wall_n, shower_side_n, label):
    """老人无障碍卫生间（GP1/GP2 两间同一套）：far_n = 坐便器后墙朝向（法线）。
    东墙放坐便器（背靠东墙），淋浴在远墙和西墙的角落，洗手盆在西墙靠门。"""
    room = rid
    fv = FACES[rid][0]
    xs = [p[0] for p in fv]
    ys = [p[1] for p in fv]
    X0, X1, Y0, Y1 = min(xs) + FT, max(xs) - FT, min(ys) + FT, max(ys) - FT
    far_y = Y1 if far_n[1] < 0 else Y0           # 远墙（离门最远）饰面线
    sy = -1 if far_n[1] < 0 else 1               # 从远墙往门走的方向
    # 1) 坐便器：背靠东墙，轴线离远墙 0.45
    pa, pb, L, rot, t, ops, n = find_face(rid, toilet_wall_n)
    y_axis = far_y + sy * 0.45
    s_t = (y_axis - pa[1]) / t[1]
    toilet(rid, toilet_wall_n, s_t, "F2RB_%s_坐便器" % rid)
    front = FT + 0.18 + 0.3 + 0.2 * 1.45
    side_n = (0.0, far_n[1])                     # 远墙（L 杆）
    ss, sgn, spa, st, sn = grab_bars_toilet(rid, toilet_wall_n, s_t, side_n, "F2RB_%s" % rid, front)
    # 呼叫：坐便器旁远墙上（离东墙 0.75，离地 0.50 按钮 + 拉绳到 0.10）
    call_button(rid, side_n, ss + sgn * 0.6, room, "F2RB_%s_呼叫_坐便器" % rid, z_btn=0.5)
    wall_box(rid, side_n, ss + sgn * 0.32, FT, (0.12, 0.012, 0.06), F + 0.27, PAL["脚灯"], "F2RB_%s_马桶脚灯" % rid,
             "马桶旁夜灯（离地 0.30）", role="light")
    lp_ = wpt(rid, side_n, ss + sgn * 0.32, FT + 0.08, F + 0.3)
    kit.light("point", lp_, 2, 2400, size=0.08, name="F2RB_%s_马桶脚灯光" % rid, room=room)
    # 2) 平地淋浴：西墙 × 远墙角，1.6 × 1.6
    sx0, sx1 = X0, X0 + 1.6
    sy_near = far_y + sy * 1.6
    # 线性地漏（贴西墙）
    yl0, yl1 = sorted((far_y + sy * 0.08, sy_near - sy * 0.08))
    dr = kit.box((0.08, yl1 - yl0, 0.003), (X0 + 0.12, (yl0 + yl1) / 2, F - 0.001), None, PAL["排水盖"], "F2RB_%s_线性地漏" % rid,
                 anchor="bottom")
    tg(dr, room, "线性地漏（平地淋浴，无挡水坎）", role="floor")
    # 淋浴坐台：西墙上，靠远墙，折叠式柚木条
    wf_n = (1.0, 0.0)                            # 西墙（法线朝东）
    pa2, pb2, L2, rot2, t2, ops2, n2 = find_face(rid, wf_n)
    seat_c = far_y + sy * (0.04 + 0.26)          # 坐台中心离远墙 0.30，宽 0.52
    s_seat = (seat_c - pa2[1]) / t2[1]
    objs = []
    for k in range(4):
        lx = FT + 0.03 + 0.105 * k + 0.05
        q = P(pa2, t2, n2, s_seat, lx)
        objs.append(kit.beveled_box((0.52, 0.085, 0.025), (q[0], q[1], F + 0.425), rot2, PAL["柚木"], "坐台条",
                                    anchor="bottom", width=0.004))
    for ds in (-0.22, 0.22):
        q = P(pa2, t2, n2, s_seat + ds, FT + 0.22)
        objs.append(kit.box((0.025, 0.42, 0.03), (q[0], q[1], F + 0.395), rot2, PAL["不锈钢拉丝"], "坐台托臂", anchor="bottom"))
        q = P(pa2, t2, n2, s_seat + ds, FT + 0.01)
        objs.append(kit.box((0.04, 0.02, 0.2), (q[0], q[1], F + 0.27), rot2, PAL["不锈钢拉丝"], "坐台底座", anchor="bottom"))
    seat = join(objs, "F2RB_%s_淋浴坐台" % rid)
    tg(seat, room, "折叠淋浴坐台（高 0.45、深 0.45、宽 0.52）", clickable=True, role="wall_mounted")
    # L 形抓杆：远墙上横杆高 0.72，竖杆在坐台前端（离西墙 0.47+0.03），顶 1.50
    pa3, pb3, L3, rot3, t3, ops3, n3 = find_face(rid, side_n)
    sgn3 = 1 if t3[0] > 0 else -1               # 沿远墙往东
    s_w = (X0 - pa3[0]) / t3[0]
    yoff = FT + 0.045 + 0.0175
    pA = P(pa3, t3, n3, s_w + sgn3 * 0.12, yoff)
    pB = P(pa3, t3, n3, s_w + sgn3 * 0.88, yoff)
    xv = s_w + sgn3 * 0.5
    pV = P(pa3, t3, n3, xv, yoff)
    objs = [cyl((pA[0], pA[1], F + 0.72), (pB[0], pB[1], F + 0.72), 0.0175, PAL["抓杆白"], "淋浴L横"),
            cyl((pV[0], pV[1], F + 0.72), (pV[0], pV[1], F + 1.50), 0.0175, PAL["抓杆白"], "淋浴L竖")]
    for (sv, zz) in ((s_w + sgn3 * 0.12, 0.72), (s_w + sgn3 * 0.88, 0.72), (xv, 1.50)):
        w0 = P(pa3, t3, n3, sv, FT)
        w1 = P(pa3, t3, n3, sv, yoff)
        objs.append(cyl((w0[0], w0[1], F + zz), (w1[0], w1[1], F + zz), 0.012, PAL["抓杆白"], "支脚"))
    lb = join(objs, "F2RB_%s_淋浴L形抓杆" % rid)
    tg(lb, room, "淋浴 L 形抓杆（横杆离地 0.72、长 0.76，竖杆在坐台前端，顶离地 1.50）", role="wall_mounted", clickable=True)
    # 淋浴开关（西墙，离地 0.95）+ 手持花洒升降杆（支架最高 1.15）
    s_mix =(far_y + sy * 1.05 - pa2[1]) / t2[1]
    q = P(pa2, t2, n2, s_mix, FT + 0.01)
    mx = [kit.cylinder(0.075, 0.012, (q[0], q[1], F + 0.95), (90, 0, rot2), PAL["镀铬"], "混水面板", segments=20)]
    q = P(pa2, t2, n2, s_mix, FT + 0.05)
    mx.append(kit.box((0.02, 0.07, 0.02), (q[0], q[1], F + 0.94), rot2, PAL["镀铬"], "杠杆把手", anchor="bottom"))
    s_bar = (far_y + sy * 0.78 - pa2[1]) / t2[1]
    b0 = P(pa2, t2, n2, s_bar, FT + 0.05)
    mx.append(cyl((b0[0], b0[1], F + 0.7), (b0[0], b0[1], F + 1.22), 0.012, PAL["镀铬"], "升降杆"))
    for zz in (0.7, 1.22):
        w0 = P(pa2, t2, n2, s_bar, FT)
        mx.append(cyl((w0[0], w0[1], F + zz), (b0[0], b0[1], F + zz), 0.01, PAL["镀铬"], "升降杆座"))
    hb = P(pa2, t2, n2, s_bar, FT + 0.09)
    mx.append(cyl((b0[0], b0[1], F + 1.15), (hb[0], hb[1], F + 1.15), 0.015, PAL["镀铬"], "花洒支架"))
    mx.append(cyl((hb[0], hb[1], F + 1.02), (hb[0], hb[1], F + 1.22), 0.016, PAL["镀铬"], "手持花洒柄"))
    mx.append(kit.cylinder(0.045, 0.03, (hb[0], hb[1], F + 1.22), None, PAL["镀铬"], "花洒头", segments=16))
    # 软管（垂下一弯，长约 1.5 m）
    hp = []
    for i in range(9):
        u = i / 8
        q0 = P(pa2, t2, n2, s_bar + (s_mix - s_bar) * u, FT + 0.09 - 0.06 * u)
        hp.append((q0[0], q0[1], F + 1.02 - 0.55 * math.sin(math.pi * u) * 1.0 + (0.95 - 1.02) * u))
    for i in range(8):
        mx.append(cyl(hp[i], hp[i + 1], 0.007, PAL["镀铬"], "软管", seg=6))
    sh = join(mx, "F2RB_%s_淋浴龙头" % rid)
    tg(sh, room, "淋浴开关（离地 0.95）+ 手持花洒（支架 1.15，软管 1.5 m）", role="wall_mounted", clickable=True)
    # 呼叫：淋浴坐台旁西墙
    call_button(rid, wf_n, (far_y + sy * 0.75 - pa2[1]) / t2[1], room, "F2RB_%s_呼叫_淋浴" % rid, z_btn=0.5)
    # 浴帘：L 形吊轨（东边 x=sx1、门这边 y=sy_near）+ 拉到角落的浴帘
    zr = F + 2.1
    rp = [(X0, sy_near, zr), (sx1, sy_near, zr), (sx1, far_y, zr)]
    rails = [cyl(rp[0], rp[1], 0.012, PAL["不锈钢拉丝"], "帘轨"), cyl(rp[1], rp[2], 0.012, PAL["不锈钢拉丝"], "帘轨")]
    for p in rp[1:]:
        rails.append(cyl(p, (p[0], p[1], C), 0.008, PAL["不锈钢拉丝"], "吊杆"))
    rl = join(rails, "F2RB_%s_浴帘轨" % rid)
    tg(rl, room, "浴帘吊轨", role="hanging")
    vs, fs = [], []
    nx = 40
    for i in range(nx + 1):
        u = i / nx
        x = X0 + 0.04 + 0.62 * u
        wave = 0.04 * math.sin(u * math.pi * 9)
        vs.append((x, sy_near + wave, F + 0.03))
        vs.append((x, sy_near + wave, zr - 0.04))
    for i in range(nx):
        fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    cu = mk_mesh("F2RB_%s_浴帘" % rid, vs, fs, PAL["浴帘"])
    tg(cu, room, "浴帘（入口用活动门帘，GB 55019 3.3.1）", role="hanging")
    # 3) 洗手盆：西墙靠门，台面 0.78，下面空着（容膝）
    near_y = (Y0 if sy < 0 else Y1)
    yb = near_y - sy * 0.95                       # 盆中心离门这边墙 0.95（龙头离侧墙 ≥0.55）
    s_b = (yb - pa2[1]) / t2[1]
    q = P(pa2, t2, n2, s_b, FT + 0.25)
    basin = kit.beveled_box((0.62, 0.5, 0.13), (q[0], q[1], F + 0.65), rot2, PAL["陶瓷白"], "盆体", anchor="bottom", width=0.03)
    q = P(pa2, t2, n2, s_b, FT + 0.27)
    bowl = kit.lathe([(0.0, 0.0), (0.16, 0.005), (0.2, 0.06), (0.0, 0.06)], 20, (q[0], q[1], F + 0.725), (0, 0, rot2),
                     PAL["面板白"], "盆槽")
    bowl.scale = (1.3, 0.85, 1.0)
    q = P(pa2, t2, n2, s_b, FT + 0.06)
    fau = [kit.cylinder(0.022, 0.16, (q[0], q[1], F + 0.78), None, PAL["镀铬"], "龙头", segments=12)]
    q2 = P(pa2, t2, n2, s_b, FT + 0.14)
    fau.append(cyl((q[0], q[1], F + 0.93), (q2[0], q2[1], F + 0.9), 0.012, PAL["镀铬"], "出水嘴"))
    q3 = P(pa2, t2, n2, s_b + 0.07, FT + 0.08)
    fau.append(cyl((q[0], q[1], F + 0.9), (q3[0], q3[1], F + 0.95), 0.008, PAL["镀铬"], "长杠杆"))
    q4 = P(pa2, t2, n2, s_b, FT + 0.2)
    fau.append(cyl((q4[0], q4[1], F + 0.65), (q4[0], q4[1], F + 0.5), 0.02, PAL["镀铬"], "存水弯"))
    fau.append(cyl((q4[0], q4[1], F + 0.5), (P(pa2, t2, n2, s_b, FT)[0], P(pa2, t2, n2, s_b, FT)[1], F + 0.5), 0.02, PAL["镀铬"],
                   "排水管"))
    bs = join([basin, bowl] + fau, "F2RB_%s_洗手盆" % rid)
    tg(bs, room, "无障碍洗手盆（台面 0.78，下面容膝高 0.65，杠杆龙头）", clickable=True, collide=True)
    # 镜子：底离地 0.95
    mr = wall_box(rid, wf_n, s_b, FT, (0.66, 0.025, 0.95), F + 0.93, PAL["相框橡木"], "F2RB_%s_镜框" % rid, "镜框",
                  role="wall_mounted")
    q = P(pa2, t2, n2, s_b, FT + 0.026)
    gl = kit.box((0.58, 0.003, 0.87), (q[0], q[1], F + 0.97), rot2, PAL["镜子"], "F2RB_%s_镜子" % rid, anchor="bottom")
    tg(gl, room, "镜子（反光面底离地 0.97）", role="wall_mounted")
    q = P(pa2, t2, n2, s_b, FT + 0.04)
    bl = [kit.beveled_box((0.62, 0.08, 0.06), (q[0], q[1], F + 1.95), rot2, PAL["镀铬"], "镜前灯壳", anchor="bottom",
                          width=0.01)]
    q = P(pa2, t2, n2, s_b, FT + 0.081)
    bl.append(kit.box((0.56, 0.003, 0.035), (q[0], q[1], F + 1.962), rot2, PAL["筒灯"], "镜前灯面", anchor="bottom"))
    tg(join(bl, "F2RB_%s_镜前灯" % rid), room, "镜前灯", role="wall_mounted")
    # 低位毛巾杆（1.00）、低位挂钩（1.15）、低位搁物板（1.10）
    s_tw = (near_y - sy * 1.85 - pa2[1]) / t2[1]
    tb0 = P(pa2, t2, n2, s_tw - 0.28, FT + 0.07)
    tb1 = P(pa2, t2, n2, s_tw + 0.28, FT + 0.07)
    tw = [cyl((tb0[0], tb0[1], F + 1.0), (tb1[0], tb1[1], F + 1.0), 0.012, PAL["镀铬"], "毛巾杆")]
    for p_ in (tb0, tb1):
        w_ = P(pa2, t2, n2, s_tw + (-0.28 if p_ is tb0 else 0.28), FT)
        tw.append(cyl((w_[0], w_[1], F + 1.0), (p_[0], p_[1], F + 1.0), 0.01, PAL["镀铬"], "杆座"))
    twb = join(tw, "F2RB_%s_毛巾杆" % rid)
    tg(twb, room, "低位毛巾杆（离地 1.00）", role="wall_mounted")
    q = P(pa2, t2, n2, s_tw, FT + 0.075)
    towel = kit.beveled_box((0.36, 0.05, 0.42), (q[0], q[1], F + 0.6), rot2, PAL["毛巾白"], "F2RB_%s_毛巾" % rid,
                            anchor="bottom", width=0.02)
    tg(towel, room, "搭在杆上的毛巾", role="wall_mounted")
    # 门边墙：电热毛巾架（离地 0.25–1.00）；东南角藤编脏衣篮；坐便器这面墙挂一幅花园画
    dpa, dpb, dL, drot, dt, dops, dn = find_face(rid, door_n)
    s_hw = S(rid, door_n, X1 - 0.95)
    hw = []
    for zz in (0.3, 0.45, 0.6, 0.75, 0.9):
        a_ = P(dpa, dt, dn, s_hw - 0.25, FT + 0.06)
        b_ = P(dpa, dt, dn, s_hw + 0.25, FT + 0.06)
        hw.append(cyl((a_[0], a_[1], F + zz), (b_[0], b_[1], F + zz), 0.011, PAL["毛巾架"], "横管", seg=8))
    for ds in (-0.25, 0.25):
        a_ = P(dpa, dt, dn, s_hw + ds, FT + 0.06)
        hw.append(cyl((a_[0], a_[1], F + 0.25), (a_[0], a_[1], F + 1.0), 0.016, PAL["毛巾架"], "竖管", seg=10))
        w_ = P(dpa, dt, dn, s_hw + ds, FT)
        for zz in (0.35, 0.9):
            hw.append(cyl((w_[0], w_[1], F + zz), (a_[0], a_[1], F + zz), 0.01, PAL["毛巾架"], "墙座", seg=8))
    tg(join(hw, "F2RB_%s_电热毛巾架" % rid), room, "电热毛巾架（低位，离地 0.25–1.00）", role="wall_mounted")
    q = P(dpa, dt, dn, s_hw, FT + 0.085)
    tw2 = kit.beveled_box((0.36, 0.045, 0.32), (q[0], q[1], F + 0.6), drot, PAL["毛巾白"], "F2RB_%s_浴巾" % rid,
                          anchor="bottom", width=0.016)
    tg(tw2, room, "浴巾", role="wall_mounted")
    bk = kit.lathe([(0.0, 0.0), (0.17, 0.0), (0.2, 0.45), (0.205, 0.46), (0.19, 0.46), (0.16, 0.02), (0.0, 0.02)], 40,
                   (X1 - 0.26, near_y - sy * 0.3, F), None, PAL["藤编"], "F2RB_%s_脏衣篮" % rid)
    tg(bk, room, "藤编脏衣篮", collide=True, float_ok=False)
    wall_photo(rid, toilet_wall_n, S(rid, toilet_wall_n, near_y - sy * 2.05), F + 1.65, 0.4, 0.5, "花园",
               frame="相框白", seed=71 if sy < 0 else 72)
    shelf = wall_box(rid, toilet_wall_n, (near_y - sy * 0.9 - pa[1]) / t[1], FT, (0.6, 0.22, 0.025), F + 1.10, PAL["柚木"],
                     "F2RB_%s_搁物板" % rid, "低位搁物板（离地 1.10）", role="wall_mounted")
    sp = wpt(rid, toilet_wall_n, (near_y - sy * 0.75 - pa[1]) / t[1], FT + 0.12, F + 1.125)
    D("毛巾叠", sp, rot, room, "叠好的毛巾")
    D("小绿植", wpt(rid, toilet_wall_n, (near_y - sy * 1.08 - pa[1]) / t[1], FT + 0.12, F + 1.125), 0, room, "小绿植")
    # 低位挂钩 + 灯开关（1.0）
    hk = wpt(rid, door_n, (X0 + 0.25 - find_face(rid, door_n)[0][0]) / find_face(rid, door_n)[4][0], FT + 0.03, F + 1.15)
    hook = kit.box((0.03, 0.05, 0.06), hk, None, PAL["镀铬"], "F2RB_%s_挂钩" % rid, anchor="bottom")
    tg(hook, room, "低位挂衣钩（离地 1.15）", role="wall_mounted")
    sw_ = wall_box(rid, door_n, (X1 - 0.35 - find_face(rid, door_n)[0][0]) / find_face(rid, door_n)[4][0], FT,
                   (0.086, 0.012, 0.086), F + 0.957, PAL["面板白"], "F2RB_%s_开关" % rid, "灯开关（离地 1.00）", role="wall_mounted")
    # 吸顶防水灯 + 淋浴筒灯
    cx_, cy_ = (X0 + X1) / 2, (Y0 + Y1) / 2
    ceiling_light(cx_ + 0.3, cy_, room, 45, "防水吸顶灯", 3500)
    D("筒灯", ((sx0 + sx1) / 2, (far_y + sy_near) / 2, C - 0.006), 0, room, "淋浴筒灯", role="ceiling")
    # 起夜脚灯：门边墙上离地 0.3
    ft = wall_box(rid, door_n, (X0 + 0.6 - find_face(rid, door_n)[0][0]) / find_face(rid, door_n)[4][0], FT,
                  (0.12, 0.012, 0.06), F + 0.27, PAL["脚灯"], "F2RB_%s_脚灯" % rid, "起夜脚灯（离地 0.30）", role="light")
    GB.setdefault(rid, {}).update({
        "淋浴坐台高": 0.45, "淋浴坐台深": 0.44, "淋浴坐台宽": 0.52,
        "淋浴L杆横杆离地": 0.72, "淋浴L杆横杆长": 0.76, "淋浴L杆竖杆顶离地": 1.50,
        "淋浴开关离地": 0.95, "花洒支架最高离地": 1.15, "软管长": "约 1.5",
        "洗手盆台面离地": 0.78, "洗手盆下容膝高": 0.65, "龙头中心离侧墙": round(0.95, 2), "镜子底离地": 0.97,
        "低位毛巾杆": 1.00, "低位挂钩": 1.15, "低位搁物板": 1.10, "灯开关": 1.00,
        "呼叫按钮离地": 0.50, "呼叫拉绳末端离地": 0.10, "淋浴区": "1.60×1.60 平地、线性地漏",
        "轮椅回转圆": "直径 1.50 留空（门、坐便器、淋浴帘之间）"})


def guest_bath():
    rid = "F2_GUEST_BATH"
    room = rid
    X0, X1, Y0, Y1 = 13.6 + FT, 15.9 - FT, 6.6 + FT, 10.9 - FT
    # 淋浴：北端 1.25 m，玻璃隔断
    ys = Y1 - 1.25
    g = kit.box((1.3, 0.01, 2.0), (X0 + 0.65, ys, F + 0.02), None, M("玻璃_清"), "F2RB_客卫_淋浴玻璃", anchor="bottom")
    tg(g, room, "淋浴玻璃隔断", role="glass")
    pr = [cyl((X0, ys, F + 2.0), (X0 + 1.3, ys, F + 2.0), 0.01, PAL["镀铬"], "玻璃顶夹"),
          cyl((X0 + 1.3, ys, F + 2.0), (X0 + 1.3, Y1, F + 2.0), 0.01, PAL["镀铬"], "撑杆")]
    tg(join(pr, "F2RB_客卫_玻璃夹"), room, "玻璃夹和撑杆", role="wall_mounted")
    dr = kit.box((X1 - X0 - 0.1, 0.06, 0.003), ((X0 + X1) / 2, Y1 - 0.12, F - 0.001), None, PAL["排水盖"], "F2RB_客卫_地漏",
                 anchor="bottom")
    tg(dr, room, "线性地漏", role="floor")
    rain = [cyl(((X0 + X1) / 2, Y1, F + 2.15), ((X0 + X1) / 2, Y1 - 0.35, F + 2.15), 0.012, PAL["镀铬"], "顶喷臂"),
            kit.cylinder(0.12, 0.012, ((X0 + X1) / 2, Y1 - 0.35, F + 2.13), None, PAL["镀铬"], "顶喷", segments=24),
            kit.cylinder(0.06, 0.012, ((X0 + X1) / 2, Y1, F + 1.0), (90, 0, 0), PAL["镀铬"], "混水阀", segments=16)]
    tg(join(rain, "F2RB_客卫_花洒"), room, "顶喷花洒", role="wall_mounted")
    # 坐便器（东墙）
    toilet(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), 8.55), "F2RB_客卫_坐便器", accessible=False)
    # 洗手台（西墙）：胡桃木柜 + 白大理石台面 + 台上盆
    pa, pb, L, rot, t, ops, n = find_face(rid, (1.0, 0.0))
    s_v = (7.55 - pa[1]) / t[1]
    q = P(pa, t, n, s_v, FT + 0.26)
    cab = kit.beveled_box((0.85, 0.5, 0.55), (q[0], q[1], F + 0.15), rot, PAL["胡桃木"], "F2RB_客卫_浴室柜", anchor="bottom",
                          width=0.006)
    tg(cab, room, "浴室柜（悬挂）", clickable=True)
    top = kit.beveled_box((0.9, 0.52, 0.03), (q[0], q[1], F + 0.7), rot, PAL["大理石白"], "F2RB_客卫_台面", anchor="bottom", width=0.004)
    tg(top, room, "白大理石台面")
    q2 = P(pa, t, n, s_v, FT + 0.3)
    bw = kit.lathe([(0.0, 0.0), (0.15, 0.0), (0.2, 0.12), (0.19, 0.125), (0.14, 0.01), (0.0, 0.01)], 24,
                   (q2[0], q2[1], F + 0.73), None, PAL["陶瓷白"], "F2RB_客卫_台上盆")
    tg(bw, room, "台上盆")
    q3 = P(pa, t, n, s_v, FT + 0.06)
    fa = [kit.cylinder(0.018, 0.22, (q3[0], q3[1], F + 0.73), None, PAL["金饰"], "龙头", segments=12)]
    q4 = P(pa, t, n, s_v, FT + 0.2)
    fa.append(cyl((q3[0], q3[1], F + 0.94), (q4[0], q4[1], F + 0.92), 0.01, PAL["金饰"], "出水嘴"))
    tg(join(fa, "F2RB_客卫_龙头"), room, "龙头")
    for i, gap in enumerate((0.27, -0.27)):
        q5 = P(pa, t, n, s_v + gap, FT + 0.05)
        pump = kit.lathe([(0, 0), (0.03, 0), (0.03, 0.14), (0.012, 0.16), (0.006, 0.19), (0, 0.19)], 12,
                         (q5[0], q5[1], F + 0.73), None, PAL["花瓶白"], "F2RB_客卫_洗手液_%d" % i)
        tg(pump, room, "洗手液瓶")
    mr = wall_box(rid, (1.0, 0.0), s_v, FT, (0.7, 0.03, 0.95), F + 1.0, PAL["金饰"], "F2RB_客卫_镜框", "金边镜框",
                  role="wall_mounted")
    q6 = P(pa, t, n, s_v, FT + 0.031)
    gl = kit.box((0.64, 0.003, 0.89), (q6[0], q6[1], F + 1.03), rot, PAL["镜子"], "F2RB_客卫_镜子", anchor="bottom")
    tg(gl, room, "镜子", role="wall_mounted")
    for gap in (-0.48, 0.48):
        D("壁灯", wpt(rid, (1.0, 0.0), s_v + gap, FT + 0.001, F + 1.75), rot, room, "镜前壁灯", role="wall_mounted")
    # 小凳上放毛巾、绿植、地垫
    D("毛巾叠", (13.86, 8.75, F + 0.42), 90, room, "毛巾")
    stool = kit.beveled_box((0.36, 0.36, 0.42), (13.86, 8.75, F), None, PAL["柚木"], "F2RB_客卫_小凳", anchor="bottom", width=0.01)
    tg(stool, room, "柚木小凳", collide=True, float_ok=False)
    D("小绿植", wpt(rid, (1.0, 0.0), s_v - 0.33, FT + 0.35, F + 0.73), 0, room, "小绿植")
    mat_ = kit.beveled_box((0.7, 0.45, 0.012), (14.6, 9.0, F), None, PAL["毛巾灰蓝"], "F2RB_客卫_地垫", anchor="bottom", width=0.005)
    tg(mat_, room, "防滑地垫")
    ceiling_light(14.75, 8.3, room, 40, "防水吸顶灯", 3500)
    D("筒灯", ((X0 + X1) / 2, Y1 - 0.6, C - 0.006), 0, room, "淋浴筒灯", role="ceiling")


# ------------------------------------------------------------------ 老人房
def elder_room(rid, head_x, bed_y, ns_y, win_n, label_who):
    """两间老人房共用：床头贴东墙（x=head_x），两张单人床中间放一只共用床头柜和台灯（可合可分），床边起夜灯带。
    ns_y = 共用床头柜中心 y。"""
    room = rid
    for i, yc in enumerate(bed_y):
        single_bed(head_x - FT - 0.01, yc, -1, room, "F2RB_%s_单人床%d" % (rid, i + 1),
                   duvet=("床品白" if i == 0 else "床品米"), throw=("毯子燕麦" if i == 0 else "毯子豆沙"),
                   pillow2=("床品米" if i == 0 else "床品白"), phase=1.3 * i)
    kit.light("point", (head_x - 1.0, ns_y, F + 0.08), 3, 2200, size=0.3, name="F2RB_%s_起夜灯带光" % rid, room=room)
    x = head_x - FT - 0.03 - 0.212
    nightstand(x, ns_y, 180, "F2RB_%s_共用床头柜" % rid, room, "两床共用的床头柜", h=0.70, w=0.56, d=0.42, wood="胡桃木")
    D("台灯", (x + 0.09, ns_y + 0.03, F + 0.7), 0, room, "床头台灯")
    kit.light("point", (x + 0.09, ns_y + 0.03, F + 1.2), 10, 2700, size=0.08, name="F2RB_%s_台灯光" % rid, room=room)
    # 床头柜上：书 + 老花镜、保温杯
    D("书摞", (x - 0.08, ns_y - 0.15, F + 0.7), 85, room, "床头的书")
    D("老花镜", (x - 0.07, ns_y - 0.15, F + 0.7 + 0.1025), 70, room, "老花镜（折好放在书上）", clickable=True)
    D("保温杯红", (x - 0.12, ns_y + 0.17, F + 0.7), 0, room, "保温杯", clickable=True)
    # 床头墙上：呼叫按钮（躺着够得到，离地 0.85），在共用床头柜正上方
    # 放在床和床头柜之间的空当里（台灯挡不着，按钮前 0.30 m 空），两张床各一个
    for i, yc in enumerate(bed_y):
        sg = -1.0 if yc < ns_y else 1.0
        yy = ((yc - sg * 0.48) + (ns_y + sg * 0.28)) / 2
        call_button(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), yy), room,
                    "F2RB_%s_床头呼叫%s" % (rid, "" if i == 0 else "_2"), z_btn=0.85, cord=True)


# ------------------------------------------------------------------ 走廊、过道
def moon_gate_corridor():
    """改动：月洞门走廊一侧灰砖框（C 形环 r 1.0/1.18，圆心 x 19.5、z 5.92，厚 0.03，#7C8084）+ 洞口内衬走廊这半。"""
    rid = "F2_CORR_E"
    pa, pb, L, rot, t, ops, n = find_face(rid, (0.0, 1.0))
    sc = (MOON_X - pa[0]) / t[0]
    ri, ro = 1.0, 1.18
    dz = F - MOON_Z

    def ang(r):
        a = math.degrees(math.atan2(dz, -math.sqrt(r * r - dz * dz)))
        return a + 360 if a < 0 else a
    a_li, a_lo = ang(ri), ang(ro)
    K = 64

    def arc(r, a0, a1):
        return [(sc + r * math.cos(math.radians(a0 + (a1 - a0) * i / K)), MOON_Z + r * math.sin(math.radians(a0 + (a1 - a0) * i / K)))
                for i in range(K + 1)]
    ring_ = arc(ro, a_lo, 180 - a_lo) + list(reversed(arc(ri, a_li, 180 - a_li)))
    o = plane_extrude(ring_, pa, t, n, FT, FT + 0.03, PAL["月洞门灰砖"], "F2RB_月洞门灰砖框_走廊侧")
    tg(o, rid, "月洞门灰砖框（走廊一侧，改动）", role="trim", clickable=True)
    # 洞口内衬：从墙中线（y 11.0）到走廊饰面（y 11.12），半径 1.0−0.012
    th_half = 0.1 + FT
    pts = arc(ri - 0.012, a_li, 180 - a_li)
    vs, fs = [], []
    for (s, z) in pts:
        q0 = P(pa, t, n, s, -0.1)
        q1 = P(pa, t, n, s, FT)
        vs += [(q0[0], q0[1], z), (q1[0], q1[1], z)]
    for i in range(len(pts) - 1):
        fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    li = mk_mesh("F2RB_月洞门内衬_走廊半", vs, fs, PAL["月洞门灰砖"])
    tg(li, rid, "月洞门洞口内衬（走廊这一半）", role="trim")
    GB["月洞门"] = {"内半径": ri, "外半径": ro, "圆心x": MOON_X, "圆心z": MOON_Z, "厚": 0.03,
                 "颜色": "#7C8084", "面": "y 11.12–11.15（走廊饰面外）", "内衬": "y 11.00–11.12"}


def passages():
    for rid, yy, kind, fn_, seed in (("F2_PASS_S", 8.75, "孩子画", (-1.0, 0.0), 61), ("F2_PASS_N", 15.3, "动物", (-1.0, 0.0), 62)):
        room = rid
        pa, pb, L, rot, t, ops, n = find_face(rid, fn_)
        s_c = (yy - pa[1]) / t[1]
        q = P(pa, t, n, s_c, FT + 0.03 + 0.15)
        con = [kit.beveled_box((0.9, 0.3, 0.035), (q[0], q[1], F + 0.78), rot, PAL["白漆木"], "台面", anchor="bottom", width=0.004),
               kit.beveled_box((0.86, 0.26, 0.12), (q[0], q[1], F + 0.66), rot, PAL["白漆木"], "抽屉", anchor="bottom", width=0.004)]
        for ds in (-0.41, 0.41):
            for dd in (0.03, 0.27):
                q2 = P(pa, t, n, s_c + ds, FT + 0.03 + dd)
                con.append(kit.beveled_box((0.035, 0.035, 0.66), (q2[0], q2[1], F), rot, PAL["白漆木"], "腿", anchor="bottom",
                                           width=0.004))
        tg(join(con, "F2RB_%s_条案" % rid), room, "小条案", clickable=True, collide=True, float_ok=False)
        D("小绿植", (q[0], q[1] - 0.25, F + 0.815), 0, room, "小绿植")
        D("台灯", (q[0], q[1] + 0.25, F + 0.815), 0, room, "台灯")
        kit.light("point", (q[0], q[1] + 0.25, F + 1.25), 8, 2700, size=0.08, name="F2RB_%s_台灯光" % rid, room=room)
        wall_photo(rid, fn_, s_c, F + 1.75, 0.6, 0.75, kind, frame="相框白", seed=seed)
        ceiling_light(12.5, yy, room, 35, "吸顶灯")
        fz = find_face(rid, (1.0, 0.0))
        ft = wall_box(rid, (1.0, 0.0), (yy - fz[0][1]) / fz[4][1], FT, (0.12, 0.012, 0.06), F + 0.27, PAL["脚灯"],
                      "F2RB_%s_脚灯" % rid, "起夜脚灯（离地 0.30）", role="light")


# ------------------------------------------------------------------ 后起居角
def rear_lounge():
    rid = "F2_REAR"
    room = rid
    X0, X1, Y0, Y1 = -6.9 + FT, 6.9 - FT, 19.1 + FT, 24.7 - FT
    # 1) 靠墙长软垫（第四版安全补丁，检查 P1-1）：长凳在三扇北窗下断开，只留两段窗间实墙；
    #    每段离窗洞边 ≥0.55 m（窗帘落地也不碰），窗前 0.6 m 内不放能站的东西。凳面 0.42 + 软垫 0.08 = 0.50。
    dep = 0.55
    yb = Y1 - dep / 2
    BENCH_SEGS = [(-4.08, -1.42), (1.42, 4.08)]
    for si, (xb0, xb1) in enumerate(BENCH_SEGS):
        objs = [bbox_((xb1 - xb0, dep - 0.06, 0.08), ((xb0 + xb1) / 2, yb + 0.03, F), 0, PAL["白漆木"], "踢脚", room),
                 bbox_((xb1 - xb0, dep, 0.31), ((xb0 + xb1) / 2, yb, F + 0.08), 0, PAL["白漆木"], "柜身", room),
                 bbox_((xb1 - xb0 + 0.04, dep + 0.03, 0.035), ((xb0 + xb1) / 2, yb - 0.015, F + 0.385), 0, PAL["白漆木"],
                       "凳面", room)]
        nb = 4
        bw = (xb1 - xb0) / nb
        for i in range(nb):
            cx = xb0 + bw * (i + 0.5)
            objs.append(bbox_((bw - 0.06, 0.015, 0.22), (cx, Y1 - dep - 0.006, F + 0.125), 0, PAL["白漆木"], "柜门板", room,
                              width=0.004))
            objs.append(bbox_((0.06, 0.012, 0.012), (cx, Y1 - dep - 0.018, F + 0.3), 0, PAL["金饰"], "拉手", room, width=0.002))
        tg(join(objs, "F2RB_起居角_窗台长凳_%s" % ("西", "东")[si]), room, "靠墙长凳（只在窗间实墙前；下面是储物柜）",
           clickable=True, collide=True, float_ok=False)
    for si, (a, b) in enumerate(BENCH_SEGS):
        cush = []
        cush.append(bbox_((b - a - 0.02, dep - 0.02, 0.08), ((a + b) / 2, yb - 0.01, F + 0.42), 0, PAL["软垫"], "长软垫", room,
                          width=0.03))
        cush.append(bbox_((b - a - 0.04, 0.012, 0.012), ((a + b) / 2, Y1 - dep - 0.005, F + 0.46), 0, PAL["软垫边"], "滚边",
                          room, width=0.004))
        tg(join(cush, "F2RB_起居角_长窗台软垫_%s" % ("西", "东")[si]), room, "靠墙长软垫（靠实墙，不在窗下）", clickable=True)
    # 靠垫：只放在两段长凳上，斜靠实墙
    rnd = random.Random(9)
    pil = {}
    for si, (a, b) in enumerate(BENCH_SEGS):
        for k in range(6):
            x = a + 0.3 + (b - a - 0.6) * k / 5
            pil.setdefault((si, rnd.randrange(8)), []).append((x, rnd.uniform(-12, 12)))
    for k, lst in pil.items():
        for i, (x, yaw) in enumerate(lst):
            nm_ = "F2RB_起居角_靠垫_%s_%d" % (("西", "东")[k[0]], k[1])
            p = kit.beveled_box((0.4, 0.13, 0.4), (x, Y1 - 0.17, F + 0.5), (-14, 0, yaw), PAL["靠垫%d" % k[1]],
                                nm_ if i == 0 else "%s_%d" % (nm_, i + 1), anchor="bottom", width=0.05)
            tg(p, room, "靠垫", clickable=True)
    # 长凳上的书、毯子
    D("书摞", (-2.0, yb, F + 0.5), 20, room, "书")
    thr = bbox_((0.6, 0.45, 0.05), (2.75, yb, F + 0.5), 8, PAL["毯子燕麦"], "F2RB_起居角_叠好的毯子", room, "叠好的毯子", width=0.015)
    # 窗帘：落地（窗下不再有软垫）
    for oid in ("OF2_124", "OF2_125", "OF2_126"):
        curtains(rid, oid, PAL["窗帘米"], "米色窗帘")
    # 2) 家庭起居：地毯、沙发、两把扶手椅、圆茶几、落地灯
    rug("F2RB_起居角_地毯", 0.0, 21.75, 3.7, 2.7, 0, "rug_rear", room, "短绒地毯（四边压平，不翘边）", collide=True)
    kit.place("sofa_02", (0.0, 20.55, F + 0.012), facing_rot(90), name="F2RB_起居角_沙发", room=room, label_zh="三人沙发",
              clickable=True, collide=True)
    kit.place("coffee_table_round_01", (0.0, 22.05, F + 0.012), 0, name="F2RB_起居角_圆茶几", room=room, label_zh="圆茶几",
              clickable=True, collide=True)
    for sx, ph in ((-1.95, 0), (1.95, 180)):
        kit.place("armchair_01", (sx, 21.95, F + 0.012), facing_rot(ph), name="F2RB_起居角_扶手椅_%s" % ("西" if sx < 0 else "东"),
                  room=room, label_zh="扶手椅", clickable=True, collide=True)
    D("书摞", (0.31, 22.08, F + 0.503), 30, room, "茶几上的书")
    D("小绿植", (-0.33, 22.1, F + 0.503), 0, room, "小绿植")
    D("保温杯红", (0.25, 21.83, F + 0.503), 0, room, "保温杯")
    kit.place("floorlamp_1", (1.4, 20.35, F), 0, name="F2RB_起居角_落地灯", room=room, label_zh="落地灯", collide=True)
    kit.light("point", (1.4, 20.35, F + 1.5), 15, 2700, size=0.1, name="F2RB_起居角_落地灯光", room=room)
    # 3) 东墙嵌墙书柜 + 西边拼图桌
    bx0, bx1 = 19.7, 23.85
    xs = X1 - 0.36
    shelves = [bbox_((0.36, bx1 - bx0, 0.06), (xs + 0.18, (bx0 + bx1) / 2, F), 0, PAL["白漆木"], "柜底", room),
               bbox_((0.02, bx1 - bx0, 2.4), (X1 - 0.01, (bx0 + bx1) / 2, F), 0, PAL["白漆木"], "背板", room)]
    for yy in (bx0 + 0.015, bx1 - 0.015, (bx0 + bx1) / 2):
        shelves.append(bbox_((0.36, 0.03, 2.4), (xs + 0.18, yy, F), 0, PAL["白漆木"], "侧板", room))
    for k in range(6):
        shelves.append(bbox_((0.34, bx1 - bx0, 0.025), (xs + 0.17, (bx0 + bx1) / 2, F + 0.06 + 0.4 * k), 0, PAL["白漆木"], "层板",
                             room))
    shelves.append(bbox_((0.4, bx1 - bx0 + 0.06, 0.06), (xs + 0.18, (bx0 + bx1) / 2, F + 2.4), 0, PAL["白漆木"], "顶线", room))
    tg(join(shelves, "F2RB_起居角_书柜"), room, "嵌墙书柜", clickable=True, collide=True, float_ok=False)
    br = cuboids("F2RB_起居角_书柜_防倒角码", [(X1 - dx_, yy_, F + zz_, lx_, 0.05, hz_, 0) for yy_ in (bx0 + 0.4, bx1 - 0.4)
                                             for dx_, zz_, lx_, hz_ in ((0.06, 2.464, 0.12, 0.007), (0.004, 2.495, 0.008, 0.07))],
                 PAL["不锈钢拉丝"])
    tg(br, room, "书柜防倒角码（连到墙）", role="wall_mounted")
    for k in range(1, 6):
        for half, (y0_, y1_) in enumerate(((bx0 + 0.03, (bx0 + bx1) / 2 - 0.015), ((bx0 + bx1) / 2 + 0.015, bx1 - 0.03))):
            if (k + half) % 3 == 0:
                D("小绿植", (xs + 0.18, (y0_ + y1_) / 2, F + 0.06 + 0.4 * (k - 1) + 0.025), 0, room, "小绿植")
                continue
            books_row(xs + 0.19, y0_, F + 0.06 + 0.4 * (k - 1) + 0.025, 90, (y1_ - y0_) * 0.85, room,
                      "F2RB_起居角_书_%d_%d" % (k, half), depth=0.2, hmin=0.2, hmax=0.31, seed=k * 7 + half)
    # 拼图桌（西边）：圆桌 + 两把木椅 + 拼了一半的城堡拼图
    tx, ty = -4.6, 21.6
    tb = [kit.cylinder(0.5, 0.035, (tx, ty, F + 0.715), None, PAL["橡木"], "桌面", segments=64),
          kit.lathe([(0.0, 0.0), (0.22, 0.0), (0.2, 0.04), (0.05, 0.1), (0.04, 0.6), (0.06, 0.715), (0.0, 0.715)], 48,
                    (tx, ty, F), None, PAL["橡木"], "桌腿")]
    tg(join(tb, "F2RB_起居角_圆桌"), room, "拼图圆桌", clickable=True, collide=True, float_ok=False)
    pz = []
    rnd = random.Random(4)
    for i in range(9):
        for j in range(6):
            if (i + j) % 4 == 3 and rnd.random() < 0.7:
                continue
            pz.append((tx - 0.27 + i * 0.06, ty - 0.15 + j * 0.06, F + 0.751, 0.058, 0.058, 0.002, 0))
    keys = ["画天蓝", "画城堡灰", "画草绿", "画城堡蓝"]
    for kk in range(4):
        sub = [b for idx, b in enumerate(pz) if idx % 4 == kk]
        if sub:
            tg(cuboids("F2RB_起居角_拼图_%d" % kk, sub, PAL[keys[kk]]), room, "拼了一半的城堡拼图")
    chair_with_cardigan(tx - 0.75, ty, 0, room, "F2RB_起居角_木椅西", knit="开衫燕麦")
    D("绿植", (X0 + 0.5, Y0 + 0.5, F), 0, room, "绿植", collide=True)
    D("绿植", (X1 - 0.75, Y0 + 0.45, F), 0, room, "绿植", collide=True)
    # 灯：三盏灯笼吊灯（各对一扇窗）
    for x in (-4.0, 0.0, 4.0):
        D("灯笼吊灯", (x, 22.2, C), 0, room, "灯笼吊灯", role="hanging")
        kit.light("point", (x, 22.2, C - 1.2), 45, 2700, size=0.12, name="F2RB_起居角_吊灯光_%.0f" % x, room=room)
    wall_photo(rid, (0.0, 1.0), S(rid, (0.0, 1.0), -4.6), F + 1.9, 1.2, 0.8, "城堡", frame="金饰", seed=51)
    wall_photo(rid, (0.0, 1.0), S(rid, (0.0, 1.0), 4.6), F + 1.9, 1.2, 0.8, "风景", frame="金饰", seed=52)
    sm_ = wall_quad(rid, (0.0, 1.0), S(rid, (0.0, 1.0), -4.6), F + 1.9, 1.13, 0.73, FT + 0.027, art_mat("starmap"),
                    "F2RB_起居角_星图", (0.0, 0.177, 1.0, 0.823))
    tg(sm_, room, "星图（认星星用）", role="wall_mounted", clickable=True)
    rear_lounge_extra(room)


# ------------------------------------------------------------------ 东楼梯塔（只做饰面）
def stair_tower():
    rid = "F2_STAIR_E"
    room = rid
    cx, cy = STAIR_C
    R = STAIR_RI - FT
    # 平台面层：外壳二层板在塔里开扇形梯井（10°–150°，r 1.0–2.2），其余是落脚平台
    pts = []
    door_dy = 0.6
    a_up = 180 - math.degrees(math.asin(door_dy / R))
    a_dn = 180 + math.degrees(math.asin(door_dy / R))
    K = 48
    for i in range(K + 1):                                      # a_dn → 370°（外圈逆时针）
        a = math.radians(a_dn + (370 - a_dn) * i / K)
        pts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    for i in range(K + 1):                                      # 内圈 r 1.06：370° → 150°（倒着走）
        a = math.radians(370 - (370 - 150) * i / K)
        pts.append((cx + 1.06 * math.cos(a), cy + 1.06 * math.sin(a)))
    for i in range(6):
        a = math.radians(150 + (a_up - 150) * i / 5)
        pts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    pts += [(24.0, cy + door_dy), (24.0, cy - door_dy)]
    fl = kit.polygon_floor(pts, F, 0.03, mat=PAL["防滑石材"], name="F2RB_地面_F2_STAIR_E")
    kit.tag(fl, role="floor", room=rid, level="F2", collide=True, label_zh="防滑石材平台面层",
            x_finish="防滑石材（避开梯井 10°–150°、中柱 r 1.05）")
    # 塔内墙面石灰饰面：环形，窗洞和门洞处留口
    ops = []
    for o in plan.openings(room_id=rid):
        a = math.degrees(math.atan2(o["center"][1] - cy, o["center"][0] - cx)) % 360
        half = math.degrees(float(o["width"]) / 2 / STAIR_RI) + 1.0
        z0 = F + float(o.get("sill") or 0.0)
        ops.append((a - half, a + half, z0, z0 + float(o["height"])))
    N = 96
    vs, fs = [], []
    zt = 9.15

    def add_q(a0, a1, z0, z1):
        b = len(vs)
        for (a, z) in ((a0, z0), (a1, z0), (a1, z1), (a0, z1)):
            vs.append((cx + R * math.cos(math.radians(a)), cy + R * math.sin(math.radians(a)), z))
        fs.append((b, b + 3, b + 2, b + 1))
    for i in range(N):
        a0, a1 = 360 * i / N, 360 * (i + 1) / N
        am = (a0 + a1) / 2
        cut = None
        for (o0, o1, z0, z1) in ops:
            if (am - o0) % 360 < (o1 - o0):
                cut = (z0, z1)
        if cut is None:
            add_q(a0, a1, F, zt)
        else:
            if cut[0] > F + 0.01:
                add_q(a0, a1, F, cut[0])
            if cut[1] < zt - 0.01:
                add_q(a0, a1, cut[1], zt)
    wl = mk_mesh("F2RB_塔内墙面饰面", vs, fs, PAL["塔内石灰"])
    tg(wl, room, "塔内石灰墙面饰面（贴内皮 0.02）", role="wall", float_ok=True)
    # 两盏壁灯 + 点光
    # 第五版（合装 A11）：外壳塔内墙是 12 段直墙（段中 15°+30°k，内角点 r 2.214，段中平面距圆心 2.214·cos15° = 2.139），
    # 灯放在 255°、315° 两段的正中，灯座背面贴外壳墙面（+1 mm）
    d_flat = 2.214 * math.cos(math.radians(15.0)) - 0.001
    for a in (255.0, 315.0):
        x, y = cx + d_flat * math.cos(math.radians(a)), cy + d_flat * math.sin(math.radians(a))
        D("壁灯", (x, y, F + 2.1), a + 90 + 180, room, "塔内壁灯", role="wall_mounted")
    kit.light("point", (cx - 1.2, cy - 0.6, F + 2.4), 30, 2700, size=0.1, name="F2RB_楼梯塔灯", room=room)


# ------------------------------------------------------------------ 检查图
def _in_poly(x, y, poly):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i][:2], poly[i - 1][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            c = not c
    return c


def window_front_check():
    """第五版：本块每间的窗，窗台 <0.9 的逐个量窗前区（沿墙 = 窗宽两侧各加 0.3，进深 = 墙内皮往屋里 0.6）里，
    有没有「底 ≤ 楼面 + 0.35、顶 > 楼面 + 0.3」的东西（能站上去）。按网格顶点落在区里算，不按包围盒。"""
    bpy.context.view_layer.update()
    skip_roles = ("wall", "ceiling", "light", "trim", "wall_mounted", "hanging", "floor", "glass")
    dg = bpy.context.evaluated_depsgraph_get()
    obs = []
    for ob in kit._objs(ROOT_COLL):
        if ob.type != "MESH" or ob.get("role") in skip_roles or "窗帘" in str(ob.get("label_zh", "")):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        vs = [ob.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        if not vs:
            continue
        zb = min(v.z for v in vs)
        if zb > F + 0.35:
            continue
        obs.append((ob.name, zb, vs))
    out = []
    seen = set()
    for rid in ALL_ROOMS:
        poly = FACES[rid][0] if rid in FACES else None
        for o in plan.openings(room_id=rid):
            oid = o["id"]
            if oid in seen or o.get("kind") in ("door", "arch") or o.get("sill") is None:
                continue
            sill = float(o.get("sill") or 0.0)
            if sill <= 0.05 or sill >= 0.9:
                continue
            seen.add(oid)
            cx_, cy_ = float(o["center"][0]), float(o["center"][1])
            nx, ny = float(o["normal"][0]), float(o["normal"][1])
            t_ = float(o.get("wall_thickness") or 0.3)
            if rid == "F2_STAIR_E" or poly is None:
                sgn = -1.0 if (STAIR_C[0] - cx_) * nx + (STAIR_C[1] - cy_) * ny < 0 else 1.0
            else:
                sgn = 1.0 if _in_poly(cx_ + nx * (t_ / 2 + 0.3), cy_ + ny * (t_ / 2 + 0.3), poly) else -1.0
            inx, iny = nx * sgn, ny * sgn                       # 朝屋里
            tx, ty = -iny, inx
            fx, fy = cx_ + inx * t_ / 2, cy_ + iny * t_ / 2      # 墙内皮中点
            hw = float(o["width"]) / 2 + 0.3
            hits = []
            for nm, zb, vs in obs:
                top = None
                for v in vs:
                    du = (v.x - fx) * tx + (v.y - fy) * ty
                    dn = (v.x - fx) * inx + (v.y - fy) * iny
                    if abs(du) <= hw and 0.0 <= dn <= 0.6 and v.z > F + 0.3:
                        top = max(top or 0.0, v.z)
                if top is not None:
                    hits.append([nm, round(top - F, 3)])
            near = []
            for nm, zb, vs in obs:
                hz = max(v.z for v in vs)
                if hz <= F + 0.3:
                    continue
                dmin = min(max(0.0, (v.x - fx) * inx + (v.y - fy) * iny) for v in vs
                           if abs((v.x - fx) * tx + (v.y - fy) * ty) <= hw and v.z > F + 0.3) \
                    if any(abs((v.x - fx) * tx + (v.y - fy) * ty) <= hw and v.z > F + 0.3 for v in vs) else None
                if dmin is not None and dmin < 1.5:
                    near.append([nm, round(dmin, 2), round(hz - F, 2)])
            near.sort(key=lambda q: q[1])
            out.append({"窗": oid, "房间": rid, "窗台": sill, "窗宽": float(o["width"]),
                        "高过0.3的东西": hits, "最近的高件(名,离内皮,高)": near[:3]})
    GB["低窗前0.6m"] = out
    kit.log("低窗前 0.6 m 量得：" + "；".join("%s(%s,台%.2f) %d 件 %s 最近 %s" % (
        r["窗"], r["房间"], r["窗台"], len(r["高过0.3的东西"]), r["高过0.3的东西"], r["最近的高件(名,离内皮,高)"][:2]) for r in out))


def build_context():
    kit.room_preview(ALL_ROOMS)
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    kit.box((200, 200, 0.1), (10, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
    return "room_preview(本块 11 间)"


VIEWS = [
    ("01_外公外婆房", (11.0, 0.75, 6.5), (8, 5, 6), 16, "day", 0.9),
    ("01b_外公外婆房_双床", (8.6, 0.75, F + 1.6), (11.5, 3.1, F + 0.55), 18, "day", 0.9),
    ("02_东走廊", (20.0, 12.0, 6.5), (8, 12, 6.5), 18, "day", 1.3),
    ("03_爷爷奶奶房", (7.6, 18.2, F + 1.6), (10.6, 24.2, F + 0.9), 16, "day", 0.9),
    ("04_外公外婆卫生间", (10.75, 6.8, F + 1.65), (8.3, 10.4, F + 0.8), 14, "day", 1.1),
    ("05_后起居角", (2.6, 19.3, F + 1.6), (-1.5, 24.6, F + 0.9), 16, "day", 0.9),
    ("06_月洞门走廊侧", (16.6, 12.75, F + 1.5), (19.5, 11.1, F + 1.05), 20, "day", 1.3),
    ("07_东楼梯塔饰面", (25.0, 11.2, F + 1.7), (27.9, 13.0, F + 1.0), 13, "day", 1.3),
    ("08_客房", (12.4, 6.1, F + 1.6), (15.4, 2.2, F + 0.8), 16, "day", 0.9),
    ("09_爷爷奶奶卫生间", (10.75, 17.2, F + 1.65), (8.3, 13.6, F + 0.8), 14, "day", 1.1),
    ("10_客房卫生间", (14.75, 6.75, F + 1.6), (14.6, 10.6, F + 0.9), 14, "day", 1.1),
    ("11_北小过道", (12.5, 13.2, F + 1.6), (12.9, 17.3, F + 1.0), 16, "day", 1.1),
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


LEAF = []


def leafify(m, bs):
    """叶片材质（带透明）：网页版只留底色+透明这一张图，法线、粗糙、金属的贴图断开用常数。"""
    for inp in ("Normal", "Roughness", "Metallic"):
        for l_ in list(bs.inputs[inp].links):
            m.node_tree.links.remove(l_)
    bs.inputs["Roughness"].default_value = 0.55
    bs.inputs["Metallic"].default_value = 0.0
    if m.name not in LEAF:
        LEAF.append(m.name)


def _scale_to(img, edge):
    w, h = img.size[0], img.size[1]
    if w <= 0 or max(w, h) <= edge:
        return False
    k = edge / max(w, h)
    img.scale(max(4, int(round(w * k / 4)) * 4), max(4, int(round(h * k / 4)) * 4))
    return True


def shrink_textures(coll):
    """网页版贴图尺寸：地板 1K；本块自己的底纹和画保持生成时大小（≤1K）；素材自带贴图 512。叶片走 leafify。"""
    done, sizes = set(), {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or not _img_nodes(m):
                continue
            bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bs is not None and bs.inputs["Alpha"].is_linked:
                leafify(m, bs)
            own = m.name.startswith("F2RB_")
            floor = _base(m.name) == "木地板_浅"
            for n in _img_nodes(m):
                if n.image.name in done or not n.outputs["Color"].is_linked:
                    continue
                done.add(n.image.name)
                _scale_to(n.image, 1024 if (own or floor) else 512)
                sizes[n.image.name] = [n.image.size[0], n.image.size[1]]
    kit.log("网页版贴图 %d 张" % len(sizes))
    return sizes


def phone_textures(coll):
    """手机版：去掉法线、粗糙度贴图（用常数），颜色图边长减半（最小 256）。"""
    mats, done = set(), set()
    for o in kit._objs(coll):
        if o.type == "MESH":
            mats |= {m for m in o.data.materials if m and _img_nodes(m)}
    for m in mats:
        bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bs is None:
            continue
        for inp, val in (("Normal", None), ("Roughness", 0.75)):
            ls = list(bs.inputs[inp].links)
            for l_ in ls:
                m.node_tree.links.remove(l_)
            if ls and val is not None:
                bs.inputs[inp].default_value = val
    for m in mats:
        for n in _img_nodes(m):
            if n.outputs["Color"].is_linked and n.image.name not in done:
                done.add(n.image.name)
                _scale_to(n.image, max(256, max(n.image.size) // 2))
    kit.log("手机版贴图 %d 张" % len(done))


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
            if md.type in ("BEVEL", "WEIGHTED_NORMAL", "SUBSURF", "DISPLACE"):
                o.modifiers.remove(md)

    def pick(o, t):
        if o.data.name.startswith(NO_DEC):
            return None
        if o.get("asset") == "pot_succulent":
            return 0.06
        if o.get("asset") == "pot_plant_b":
            return 0.12
        if o.get("asset") == "rf_monstera":
            return 0.5
        if o.get("asset") and t > 1000:
            return asset_ratio
        if t > 4000:
            return own_ratio * 0.7
        if t > 300:
            return own_ratio
        return None
    n = decimate(coll, pick, "_网页")
    kit.log("网页版：减面网格 %d 个" % n)
    strip_uv(coll)


def strip_uv(coll):
    """没贴图的网格去掉 UV（世界米制 UV 超出 [0,1]，压缩时没法量化，白占体积）。"""
    done, n = set(), 0
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name in done:
            continue
        done.add(o.data.name)
        if any(_img_nodes(m) for m in o.data.materials if m):
            continue
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
            n += 1
    kit.log("网页版：去掉无贴图网格的 UV 层 %d 个" % n)


MOBILE_DROP = ("LIB_pot_succulent", "F2RB_起居角_书_",
               "F2RB_起居角_拼图", "F2RB_帘带", "F2RB_砖缝", "F2RB_腰线", "F2RB_src_小绿植",
               "F2RB_GP1_笔筒", "F2RB_GP1_毛笔", "F2RB_GP1_镇纸", "F2RB_GP2_针插剪刀")
NO_DEC = ("F2RB_GP1_对联", "F2RB_GP2_棋子", "F2RB_走廊_门牌", "F2RB_照片墙画面", "F2RB_GP1_福字", "F2RB_GP1_挂轴", "F2RB_GP2_绣片",
          "F2RB_GP2_报纸", "F2RB_走廊_园林花窗",
          "F2RB_GP2_棋凳", "F2RB_GP1_边几", "F2RB_GP2_边几", "F2RB_客房_果盘", "F2RB_走廊_花台", "F2RB_起居角_圆桌",
          "F2RB_GP1_画缸", "F2RB_起居角_坐垫", "F2RB_起居角_沙发靠垫", "F2RB_src_台灯", "F2RB_src_吸顶灯",
          "F2RB_GP2_毛线篮", "F2RB_GP2_绣绷", "F2RB_F2_GP1_BATH_脏衣篮", "F2RB_F2_GP2_BATH_脏衣篮")


def mobile_version(coll):
    removed = 0
    for o in list(kit._objs(coll)):
        if o.type == "MESH" and o.data.name.startswith(MOBILE_DROP):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL", "SUBSURF", "DISPLACE"):
                o.modifiers.remove(md)
    def pick_m(o, t):
        if t < 64 or o.data.name.startswith(NO_DEC):
            return None
        r = 0.2 if t > 1500 else 0.3
        r = max(r, 0.103 * HI_TRIS.get(o.data.name, t) / t)     # 检查 P2-1：手机比例对高精 ≥0.1（减面取整会少一点，留 3% 余量）
        if "电热毛巾架" in o.data.name:
            r = max(r, 0.115 * HI_TRIS.get(o.data.name, t) / t)     # 细管子件取整多掉一点，单独多留
        return None if r >= 0.999 else r
    for o in list(kit._objs(coll)):        # 手机版起居角两盆大绿植和客房一盆不摆（不能拿、不能坐），手机三角才能持平
        if o.name.startswith(("F2RB_起居角_绿植", "F2RB_客房_绿植")):
            bpy.data.objects.remove(o, do_unlink=True)
    n = decimate(coll, pick_m, "_手机")
    seen_ = set()
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name in seen_:
            continue
        seen_.add(o.data.name)
        t_ = sum(len(p.vertices) - 2 for p in o.data.polygons)
        hi = HI_TRIS.get(o.data.name, t_)
        if hi > 0 and t_ / hi < 0.1:
            MOBILE_LOW.append([o.data.name, hi, t_, round(t_ / hi, 3)])
    kit.log("手机版：去掉 %d 个小件，减面网格 %d 个" % (removed, n))


HI_TRIS = {}      # 减面后网格名 → 高精三角（手机比例按它算）
MOBILE_LOW = []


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
        HI_TRIS[new.name] = HI_TRIS.get(me.name, t)
        bpy.data.objects.remove(tmp, do_unlink=True)
        seen[me.name] = new
        seen[new.name] = new        # 共用网格只减一次（F2RA 原写法会对后面的使用者再减一遍）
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


# ===== 第 5 版：材料、花纹、画、家具 =====
TEXD = os.path.join(ROOT, "assets", "r5", "F2RB")
TX = json.load(open(os.path.join(TEXD, "贴图表.json"), encoding="utf-8"))
ART = {}


def _limg(fn, color):
    im = bpy.data.images.load(os.path.join(TEXD, fn), check_existing=True)
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def _lin3(hexc):
    h = hexc.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]


def tmat(name, tex, tint=None, rough=None, coat=0.0, metallic=0.0, glow=0.0, nstr=1.0, size=None, sheen=0.0):
    """带颜色图 / 法线图 / 粗糙度图的料。颜色图 × 乘色（导出成 glTF baseColorFactor），UV 按米铺。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    d = TX[tex]
    sz = size or d["size_m"]
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / sz[0], 1.0 / sz[1], 1.0)
    L.new(tc.outputs["UV"], mp.inputs["Vector"])

    def node(fn, color):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _limg(fn, color)
        L.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n
    col = node(d["color"], True)
    if tint:
        lt = _lin3(tint)
        mean = d.get("mean_lin") or 0.8
        fac = [min(1.0, c / mean) for c in lt]
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        ins = {i.identifier: i for i in mx.inputs}
        ins["Factor_Float"].default_value = 1.0
        L.new(col.outputs["Color"], ins["A_Color"])
        ins["B_Color"].default_value = (fac[0], fac[1], fac[2], 1.0)
        L.new(next(o for o in mx.outputs if o.identifier == "Result_Color"), bs.inputs["Base Color"])
    else:
        L.new(col.outputs["Color"], bs.inputs["Base Color"])
    r = d.get("rough_val", 0.8) if rough is None else rough
    bs.inputs["Roughness"].default_value = r
    if d.get("rough") and rough is None:
        L.new(node(d["rough"], False).outputs["Color"], bs.inputs["Roughness"])
    if d.get("normal"):
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        L.new(node(d["normal"], False).outputs["Color"], nm.inputs["Color"])
        L.new(nm.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["Metallic"].default_value = metallic
    if coat:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = 0.15
    if sheen:
        bs.inputs["Sheen Weight"].default_value = sheen
    if glow:
        lt = _lin3(tint or "#F3E9D6")
        bs.inputs["Emission Color"].default_value = (lt[0], lt[1], lt[2], 1.0)
        bs.inputs["Emission Strength"].default_value = glow
    return m


# PAL 键 → (底纹, 颜色, 额外参数)
SPEC = {
    "暖白护墙": ("paintwood", "#EBDCC2", {}), "白漆木": ("paintwood", "#F1EDE4", {}),
    "暖白墙": ("plaster", "#EFE3CF", {}), "客房灰蓝墙": ("wp_stripe", None, {}), "过道墙": ("plaster", "#EDE1CA", {}),
    "起居墙": ("wp_stars", None, {}), "墙纸_竹": ("wp_bamboo", None, {}), "墙纸_花": ("wp_floral", None, {}),
    "墙纸_缎": ("wp_damask", None, {}), "吊顶白": ("plaster", "#F6F3EC", {}), "塔内石灰": ("plaster", "#E8DFCF", {}),
    "浴室墙砖": ("tile_wall", None, {}), "浴室下墙砖": ("tile_low", None, {}), "浴室腰线": ("paintwood", "#B9A68A", {"rough": 0.3}),
    "防滑地砖": ("tile_floor", None, {}), "防滑石材": ("tile_floor", None, {}), "月洞门灰砖": ("brick_grey", None, {}),
    "胡桃木": ("walnut", "#8A6246", {"coat": 0.35}), "胡桃木_浅": ("walnut", "#B08566", {"coat": 0.25}),
    "橡木": ("oak", "#D2B08C", {"coat": 0.15}), "柚木": ("oak", "#A87B54", {}), "相框橡木": ("oak", "#BE9670", {"coat": 0.3}),
    "藤编": ("rattan", "#C69A62", {}), "陶盆": ("plaster", "#B5683F", {"nstr": 1.4}),
    "床头软包": ("linen", "#D9C9AE", {}), "床头软包蓝": ("linen", "#8FA8B8", {}), "床垫": ("linen", "#ECE7DE", {}),
    "床品白": ("linen", "#F3EFE6", {}), "床品米": ("linen", "#E6D8BD", {}), "床品蓝灰": ("linen", "#9DB0BC", {}),
    "毯子燕麦": ("knit", "#D2BF9E", {}), "毯子豆沙": ("knit", "#C08A80", {}), "开衫酒红": ("knit", "#8A3C3C", {}),
    "开衫燕麦": ("knit", "#CDB894", {}), "开衫灰蓝": ("knit", "#64798F", {}),
    "窗帘米": ("linen", "#E4D2B0", {"nstr": 1.2}), "窗帘灰蓝": ("linen", "#A9BCC4", {"nstr": 1.2}),
    "浴帘": ("linen", "#DDE3E3", {}), "毛巾白": ("knit", "#F1EEE6", {}), "毛巾灰蓝": ("knit", "#A5B5BD", {}),
    "软垫": ("linen", "#C9B48E", {}), "软垫边": ("linen", "#8E7354", {}), "地毯": ("knit", "#C9B79A", {}),
    "地毯边": ("knit", "#8C6E57", {}), "灯罩": ("linen", "#F3E4C4", {"glow": 0.7}), "纸白": ("paper", "#F4EEDF", {}),
    "卡纸": ("paper", "#F8F4EA", {}), "大理石白": ("marble", None, {"rough": 0.18, "coat": 0.4}),
    "毛毡绿": ("knit", "#3F5E4E", {}), "皮棕": ("leather", "#8A5636", {}),
}
for _i, _h in enumerate(("#7A2F2B", "#2F4A6B", "#3F5E3A", "#C9B48A", "#8C5A7A", "#E9E1D0", "#B7764B", "#4B4B55")):
    SPEC["书%d" % _i] = ("linen", _h, {"rough": 0.6})
for _i, _h in enumerate(("#B98F87", "#8FA3A8", "#D6C08A", "#7F8F6A", "#C77F5E", "#E9E1D0", "#6E7F94", "#A7849A")):
    SPEC["靠垫%d" % _i] = ("linen", _h, {})


def pm(key, hexc, rough=0.6, metallic=0.0, coat=0.0):
    """本块材质：SPEC 里的用带花纹的料，其余（小金属件、陶瓷、玻璃等）用常数色。"""
    if key not in PAL:
        if key in SPEC:
            tex, tint, kw = SPEC[key]
            PAL[key] = tmat("F2RB_" + key, tex, tint, **kw)
        else:
            PAL[key] = mat.paint(hexc, rough, name="F2RB_" + key, metallic=metallic, coat=coat)
    return PAL[key]


def art_mat(key, rough=0.8, glow=0.0):
    nm = "F2RB_画_" + key
    if nm not in ART:
        ART[nm] = tmat(nm, key, None, rough=rough, size=[1, 1])
    return ART[nm]


# ---------- 小几何 ----------
def quad(name, pts, m, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [tuple(range(len(pts)))])
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    for li, loop in enumerate(me.loops):
        uvl.data[li].uv = uv[loop.vertex_index]
    o = bpy.data.objects.new(name, me)
    ROOT_COLL.objects.link(o)
    me.materials.append(m)
    return o


def flat(name, cx, cy, z, w, d, rot, m, rect=(0, 0, 1, 1), nx=1, ny=1, curl=0.0):
    """平放的纸 / 布面：局部 x 宽 w、y 深 d，图的上边朝局部 +y。curl>0 时右下角微微翘起。"""
    T = TR(cx, cy, rot)
    u0, v0, u1, v1 = rect
    vs, fs, uvs = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            a, b = i / nx, j / ny
            p = T(-w / 2 + w * a, -d / 2 + d * b)
            lift = curl * max(0.0, a + (1 - b) - 1.3) ** 2 * 3
            vs.append((p[0], p[1], z + lift))
            uvs.append((u0 + (u1 - u0) * a, v0 + (v1 - v0) * b))
    for j in range(ny):
        for i in range(nx):
            k = j * (nx + 1) + i
            fs.append((k, k + 1, k + nx + 2, k + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    for li, loop in enumerate(me.loops):
        uvl.data[li].uv = uvs[loop.vertex_index]
    o = bpy.data.objects.new(name, me)
    ROOT_COLL.objects.link(o)
    me.materials.append(m)
    return o


def rug(name, cx, cy, w, d, rot, key, room, label="地毯（四边压平，不翘边）", z=None, rep=None, collide=False):
    """地毯：厚 1.2 cm，四边斜压下去（不翘边），整块花纹一张图；rep=米 时沿长边重复铺。"""
    z = F if z is None else z
    T = TR(cx, cy, rot)
    m = art_mat(key, rough=0.97)
    e, t = 0.02, 0.012
    out_ = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    inn = [(-w / 2 + e, -d / 2 + e), (w / 2 - e, -d / 2 + e), (w / 2 - e, d / 2 - e), (-w / 2 + e, d / 2 - e)]
    vs = [(*T(*p), z + 0.001) for p in out_] + [(*T(*p), z + t) for p in inn]
    fs = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    loc = out_ + inn
    for li, loop in enumerate(me.loops):
        lx, ly = loc[loop.vertex_index]
        u = (lx + w / 2) / (rep or w)
        uvl.data[li].uv = (u, (ly + d / 2) / d)
    o = bpy.data.objects.new(name, me)
    ROOT_COLL.objects.link(o)
    me.materials.append(m)
    if collide:
        kit.tag(o, room=room, label_zh=label, collide=True, float_ok=True)
    else:
        kit.tag(o, room=room, label_zh=label, float_ok=True)
    return o


def rod(p0, p1, r, m, name="杆", seg=8):
    return cyl(p0, p1, r, m, name, seg=seg)


def turned(profile, x, y, z, m, name, seg=16):
    return kit.lathe(profile, seg, (x, y, z), None, m, name)


def ball(x, y, z, r, m, name, seg=10, squash=1.0):
    prof = [(r * math.sin(math.pi * i / 7), r * squash * (1 - math.cos(math.pi * i / 7))) for i in range(8)]
    prof[0] = (0.0, 0.0)
    prof[-1] = (0.0, 2 * r * squash)
    o = turned(prof, x, y, z, m, name, seg)
    for p_ in o.data.polygons:
        p_.use_smooth = True
    return o


def vase(x, y, z, h, name, base="花瓶白", band="青花蓝"):
    r = h * 0.3
    v = turned([(0, 0), (r * 0.55, 0), (r, h * 0.3), (r * 0.9, h * 0.6), (r * 0.35, h * 0.8), (r * 0.5, h), (r * 0.4, h)],
               x, y, z, PAL[base], name, 14)
    b = turned([(r * 1.01, 0.0), (r * 1.01, h * 0.08), (r * 0.97, h * 0.16)], x, y, z + h * 0.3, PAL[band], name + "_花带", 14)
    return [v, b]


def blooms(x, y, z, spread, name, colors, n=7, seed=1, stem=0.14):
    """一小束花：细茎 + 弯瓣小花头 + 几片叶。"""
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        a, q = rnd.uniform(0, 6.28), rnd.uniform(0.15, 1.0) * spread
        top = (x + q * math.cos(a), y + q * math.sin(a), z + stem * rnd.uniform(0.7, 1.25))
        out.append(rod((x, y, z), top, 0.0025, PAL["茎"], "茎", 4))
        col = PAL[colors[i % len(colors)]]
        R = rnd.uniform(0.022, 0.032)
        vs, fs = [(top[0], top[1], top[2])], []
        for k in range(5):
            b = 2 * math.pi * k / 5 + a
            for db, rr, dz in ((-0.45, 0.75, 0.008), (0.0, 1.0, 0.014), (0.45, 0.75, 0.008)):
                vs.append((top[0] + R * rr * math.cos(b + db), top[1] + R * rr * math.sin(b + db), top[2] + dz))
            s0 = 1 + 3 * k
            fs.append((0, s0, s0 + 1, s0 + 2))
        out.append(mk_mesh("花头", vs, fs, col))
        out.append(ball(top[0], top[1], top[2], 0.006, PAL["花心黄"], "花心", 6))
    for i in range(n + 2):
        a = rnd.uniform(0, 6.28)
        L, W = spread * rnd.uniform(0.7, 1.2), 0.022
        ca, sa = math.cos(a), math.sin(a)
        zz = z + rnd.uniform(0.01, stem * 0.45)
        vs = [(x, y, zz), (x + ca * L * 0.5 - sa * W, y + sa * L * 0.5 + ca * W, zz + 0.03),
              (x + ca * L, y + sa * L, zz + 0.015), (x + ca * L * 0.5 + sa * W, y + sa * L * 0.5 - ca * W, zz + 0.03)]
        out.append(mk_mesh("叶", vs, [(0, 1, 2, 3)], PAL["叶绿2"]))
    return out


def flower_pot(x, y, z, name, room, colors, seed, label="窗台上的花"):
    objs = [turned([(0, 0), (0.05, 0), (0.07, 0.1), (0.078, 0.102), (0.078, 0.118), (0.064, 0.118), (0.06, 0.1)],
                   x, y, z, PAL["陶盆"], name + "_盆", 14),
            kit.cylinder(0.062, 0.004, (x, y, z + 0.098), None, PAL["泥土"], "土", segments=14)]
    objs += blooms(x, y, z + 0.1, 0.085, name, colors, n=6, seed=seed, stem=0.1)
    o = join(objs, name)
    tg(o, room, label)
    return o


def teapot(x, y, z, rot, name, room):
    T = TR(x, y, rot)
    objs = [turned([(0, 0), (0.045, 0), (0.078, 0.028), (0.082, 0.058), (0.062, 0.096), (0.038, 0.104), (0.0, 0.104)],
                   x, y, z, PAL["花瓶白"], "壶身", 18),
            turned([(0.083, 0.0), (0.0835, 0.012), (0.081, 0.022)], x, y, z + 0.045, PAL["青花蓝"], "壶花带", 18),
            turned([(0, 0.0), (0.04, 0.0), (0.034, 0.012), (0.008, 0.018), (0.012, 0.03), (0.0, 0.036)], x, y, z + 0.103,
                   PAL["花瓶白"], "壶盖", 14)]
    for a, b, r in (((0.072, 0, 0.038), (0.112, 0, 0.07), 0.015), ((0.112, 0, 0.07), (0.128, 0, 0.098), 0.01)):
        p, q = T(a[0], a[1]), T(b[0], b[1])
        objs.append(rod((p[0], p[1], z + a[2]), (q[0], q[1], z + b[2]), r, PAL["花瓶白"], "壶嘴", 8))
    arc = [(-0.07, 0.085), (-0.108, 0.09), (-0.125, 0.062), (-0.11, 0.032), (-0.072, 0.026)]
    for i in range(len(arc) - 1):
        p, q = T(arc[i][0], 0), T(arc[i + 1][0], 0)
        objs.append(rod((p[0], p[1], z + arc[i][1]), (q[0], q[1], z + arc[i + 1][1]), 0.008, PAL["花瓶白"], "壶把", 8))
    o = join(objs, name)
    tg(o, room, "青花茶壶", clickable=True)
    return o


def teacup(x, y, z, name, room, full=True):
    objs = [turned([(0, 0.0), (0.05, 0.0), (0.056, 0.006), (0.0, 0.006)], x, y, z, PAL["花瓶白"], "茶托", 36),
            turned([(0, 0.006), (0.018, 0.006), (0.031, 0.05), (0.027, 0.05), (0.016, 0.014), (0, 0.014)], x, y, z,
                   PAL["花瓶白"], "杯", 36),
            turned([(0.0312, 0.0), (0.0318, 0.008)], x, y, z + 0.038, PAL["青花蓝"], "杯边", 36)]
    if full:
        objs.append(kit.cylinder(0.025, 0.002, (x, y, z + 0.038), None, PAL["茶汤"], "茶", segments=36))
    tg(join(objs, name), room, "茶杯")


N_FRUIT = [0]


def fruit_bowl(x, y, z, name, room):
    objs = [turned([(0, 0), (0.06, 0), (0.07, 0.015), (0.145, 0.065), (0.138, 0.07), (0.06, 0.028), (0.0, 0.028)],
                   x, y, z, PAL["花瓶白"], "果盘", 40)]
    for (dx, dy, dz, r, c) in ((-0.05, -0.02, 0.03, 0.042, "果红"), (0.045, -0.035, 0.03, 0.04, "果橙"),
                               (0.02, 0.05, 0.03, 0.043, "果黄"), (-0.005, 0.005, 0.085, 0.038, "果红")):
        fr_ = [ball(x + dx, y + dy, z + dz, r, PAL[c], "果", 10, 0.92),
               rod((x + dx, y + dy, z + dz + r * 1.75), (x + dx + 0.008, y + dy, z + dz + r * 2.2), 0.003, PAL["茎"], "柄", 4)]
        N_FRUIT[0] += 1
        tg(join(fr_, "F2RB_客房_水果%d" % N_FRUIT[0]), room, "水果", clickable=True)
    o = join(objs, name)
    tg(o, room, "果盘", clickable=True)
    return o


def bed_rail(x0, x1, y, room, name):
    """床边扶手：两根立柱落地、上下两道横杆。"""
    objs = []
    for x in (x0, x1):
        objs.append(rod((x, y, F), (x, y, F + 0.84), 0.018, PAL["抓杆白"], "立柱", 10))
        objs.append(kit.cylinder(0.045, 0.012, (x, y, F), None, PAL["抓杆白"], "底座", segments=12))
        objs.append(ball(x, y, F + 0.822, 0.022, PAL["抓杆白"], "圆头", 10))
    objs.append(rod((x0, y, F + 0.82), (x1, y, F + 0.82), 0.019, PAL["橡木"], "扶手", 10))
    objs.append(rod((x0, y, F + 0.52), (x1, y, F + 0.52), 0.012, PAL["抓杆白"], "中杆", 8))
    o = join(objs, name)
    tg(o, room, "床边扶手（高 0.84）", clickable=True, collide=True, float_ok=False)


def rattan_chair(x, y, phi, name, room, label):
    """藤椅：藤编靠背弯成半圈、圆边扶手、布坐垫。phi = 正面朝向。"""
    T = TR(x, y, phi)
    W = lambda lx, ly, z: (*T(lx, ly), F + z)
    objs = []
    for lx, ly in ((0.24, 0.26), (0.24, -0.26), (-0.22, 0.22), (-0.22, -0.22)):
        objs.append(rod(W(lx * 1.06, ly * 1.06, 0.0), W(lx, ly, 0.40), 0.022, PAL["藤编"], "腿", 8))
    n = 14

    def arc(i, r, z):
        a = math.radians(70 + 220 * i / n)           # 从左前绕过背后到右前
        return W(0.02 + r * math.cos(a) * 1.0, r * math.sin(a), z)
    tops = [0.66 + 0.34 * max(0.0, math.sin(math.pi * i / n)) ** 3 for i in range(n + 1)]
    for r in (0.325, 0.305):
        vs, fs = [], []
        for i in range(n + 1):
            vs.append(arc(i, r, 0.40))
            vs.append(arc(i, r + 0.02, tops[i]))
        for i in range(n):
            f = (2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1)
            fs.append(f if r > 0.31 else f[::-1])
        objs.append(mk_mesh("靠背", vs, fs, PAL["藤编"]))
    for i in range(n):
        objs.append(rod(arc(i, 0.335, tops[i]), arc(i + 1, 0.335, tops[i + 1]), 0.024, PAL["藤编"], "扶手圈", 8))
    for i in (0, n):
        objs.append(rod(arc(i, 0.33, 0.40), arc(i, 0.33, tops[i]), 0.022, PAL["藤编"], "扶手柱", 8))
    objs.append(turned([(0, 0.0), (0.29, 0.0), (0.31, 0.02), (0.29, 0.04), (0, 0.04)], *W(0.02, 0, 0.38), PAL["藤编"], "座圈", 20))
    cu = turned([(0, 0.0), (0.24, 0.0), (0.27, 0.035), (0.24, 0.07), (0, 0.08)], *W(0.03, 0, 0.415), PAL["靠垫3"], "坐垫", 20)
    objs.append(cu)
    q = W(-0.19, 0, 0.60)
    objs.append(kit.beveled_box((0.09, 0.36, 0.3), q, (0, -12, phi), PAL["靠垫2"], "腰靠", width=0.04, segments=2))
    o = join(objs, name)
    tg(o, room, label, clickable=True, collide=True, float_ok=False)
    return o


def stool(x, y, name, room, cush="靠垫0"):
    objs = [turned([(0, 0.0), (0.165, 0.0), (0.175, 0.025), (0.165, 0.05), (0, 0.05)], x, y, F + 0.34, PAL["胡桃木"], "面", 48),
            turned([(0, 0.0), (0.15, 0.0), (0.155, 0.02), (0.12, 0.04), (0, 0.045)], x, y, F + 0.388, PAL[cush], "垫", 48)]
    for a in range(4):
        c, s = math.cos(a * math.pi / 2 + 0.78), math.sin(a * math.pi / 2 + 0.78)
        objs.append(rod((x + c * 0.15, y + s * 0.15, F), (x + c * 0.1, y + s * 0.1, F + 0.35), 0.018, PAL["胡桃木"], "腿", 8))
    o = join(objs, name)
    tg(o, room, "小圆凳", clickable=True, collide=True, float_ok=False)


def low_table(x, y, r, h, name, room, label, m="胡桃木"):
    objs = [turned([(0, 0.0), (r - 0.012, 0.0), (r, 0.012), (r - 0.004, 0.035), (0, 0.035)], x, y, F + h - 0.035, PAL[m], "面", 48),
            turned([(r - 0.05, 0.0), (r - 0.04, 0.05), (r - 0.06, 0.05)], x, y, F + h - 0.085, PAL[m], "束腰", 48)]
    for a in range(4):
        c, s = math.cos(a * math.pi / 2 + 0.78), math.sin(a * math.pi / 2 + 0.78)
        pts = [(r - 0.06, h - 0.05), (r - 0.03, h * 0.55), (r - 0.09, h * 0.2), (r - 0.05, 0.0)]
        for i in range(len(pts) - 1):
            objs.append(rod((x + c * pts[i][0], y + s * pts[i][0], F + pts[i][1]),
                            (x + c * pts[i + 1][0], y + s * pts[i + 1][0], F + pts[i + 1][1]), 0.019, PAL[m], "弯腿", 8))
    o = join(objs, name)
    tg(o, room, label, collide=True, clickable=True, float_ok=False)
    return o


def brush(p_tip, p_end, name="笔"):
    a, b = Vector(p_tip), Vector(p_end)
    d = (b - a).normalized()
    return [rod(tuple(a), tuple(a + d * 0.018), 0.004, PAL["墨"], name, 6),
            rod(tuple(a + d * 0.018), tuple(a + d * 0.04), 0.0065, PAL["墨"], name, 6),
            rod(tuple(a + d * 0.04), tuple(b), 0.0055, PAL["藤编"], name, 6)]


def calligraphy_set(cx, cy, z, room):
    """书桌上的文房：毛毡、写了一半的福字、镇纸、砚台、笔、笔筒、卷轴。桌子靠西墙，人坐东边朝西写。"""
    R = 90                                  # 图的上边朝西
    felt = kit.beveled_box((0.56, 0.66, 0.004), (cx + 0.04, cy, z), None, PAL["毛毡绿"], "F2RB_GP1_书画毡", anchor="bottom",
                           width=0.001)
    tg(felt, room, "写字的毛毡")
    fu = flat("F2RB_GP1_福字", cx + 0.04, cy - 0.01, z + 0.0055, 0.42, 0.42, R, art_mat("fu"), nx=4, ny=4, curl=0.03)
    tg(fu, room, "写了一半的福字（红纸黑字）", clickable=True)
    sh = flat("F2RB_GP1_宣纸", cx + 0.0, cy + 0.01, z + 0.0046, 0.52, 0.48, R + 6, PAL["纸白"])
    tg(sh, room, "垫在下面的宣纸")
    zz = z + 0.006
    w = []
    for dx, dy, L, rr in ((-0.19, -0.01, 0.34, 0), (0.0, 0.285, 0.0, 0)):
        if L:
            w.append(kit.beveled_box((0.028, L, 0.022), (cx + 0.04 + dx - 0.02, cy + dy, zz), None, PAL["胡桃木"], "镇纸",
                                     anchor="bottom", width=0.006))
    tg(join(w, "F2RB_GP1_镇纸"), room, "镇纸")
    ix, iy = cx + 0.1, cy + 0.43
    ink = [kit.beveled_box((0.16, 0.12, 0.035), (ix, iy, z), None, PAL["砚石"], "砚", anchor="bottom", width=0.008),
           kit.cylinder(0.042, 0.003, (ix - 0.012, iy, z + 0.035), None, PAL["墨"], "墨池", segments=20),
           kit.beveled_box((0.1, 0.028, 0.018), (ix + 0.11, iy + 0.02, z), 24, PAL["墨"], "墨锭", anchor="bottom", width=0.003)]
    tg(join(ink, "F2RB_GP1_砚台"), room, "砚台和墨锭", clickable=True)
    bs = brush((cx + 0.11, cy + 0.14, z + 0.012), (ix + 0.04, iy - 0.03, z + 0.075))
    tg(join(bs, "F2RB_GP1_毛笔"), room, "搁下的毛笔", clickable=True)
    bx, by = cx - 0.17, cy + 0.5
    hold = [turned([(0, 0), (0.05, 0), (0.052, 0.13), (0.045, 0.13), (0.043, 0.01), (0, 0.01)], bx, by, z, PAL["花瓶白"], "笔筒", 18),
            turned([(0.0525, 0.0), (0.053, 0.035)], bx, by, z + 0.04, PAL["青花蓝"], "笔筒花", 18)]
    rnd = random.Random(6)
    for i in range(5):
        a = i * 1.26
        hold += brush((bx + 0.055 * math.cos(a), by + 0.055 * math.sin(a), z + 0.3 + rnd.uniform(-0.03, 0.02)),
                      (bx + 0.012 * math.cos(a), by + 0.012 * math.sin(a), z + 0.02))
    tg(join(hold, "F2RB_GP1_笔筒"), room, "青花笔筒和毛笔")


def scroll_jar(x, y, room):
    """画缸：青花大瓷缸里插着几轴画。"""
    objs = [turned([(0, 0), (0.09, 0), (0.125, 0.1), (0.13, 0.26), (0.11, 0.38), (0.12, 0.42), (0.105, 0.42), (0.098, 0.38),
                    (0.11, 0.12), (0, 0.04)], x, y, F, PAL["花瓶白"], "缸", 48),
            turned([(0.1315, 0.0), (0.132, 0.09)], x, y, F + 0.15, PAL["青花蓝"], "缸花", 48)]
    rnd = random.Random(9)
    for i in range(5):
        a = i * 1.26 + 0.3
        top = (x + 0.11 * math.cos(a), y + 0.11 * math.sin(a), F + rnd.uniform(0.62, 0.78))
        bot = (x - 0.03 * math.cos(a), y - 0.03 * math.sin(a), F + 0.06)
        objs.append(rod(bot, top, 0.022, PAL["纸白"], "卷", 10))
        d = (Vector(top) - Vector(bot)).normalized()
        objs.append(rod(top, tuple(Vector(top) + d * 0.035), 0.01, PAL["胡桃木"], "轴头", 8))
    o = join(objs, "F2RB_GP1_画缸")
    tg(o, room, "画缸（插着几轴画）", clickable=True, collide=True, float_ok=False)


def wall_quad(rid, face_n, s, zc, w, h, off, m, name, rect=(0, 0, 1, 1)):
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    c = P(pa, t, n, s, off)
    r = (-n[1], n[0])
    u0, v0, u1, v1 = rect
    pts = [(c[0] - r[0] * w / 2, c[1] - r[1] * w / 2, zc - h / 2), (c[0] + r[0] * w / 2, c[1] + r[1] * w / 2, zc - h / 2),
           (c[0] + r[0] * w / 2, c[1] + r[1] * w / 2, zc + h / 2), (c[0] - r[0] * w / 2, c[1] - r[1] * w / 2, zc + h / 2)]
    return quad(name, pts, m, ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))


def hanging_scroll(rid, face_n, s, zc, w, h, name, room):
    """挂轴：绫边 + 山水画 + 上下木轴。"""
    mt = wall_quad(rid, face_n, s, zc, w + 0.1, h + 0.22, FT + 0.012, tmat("F2RB_绫边", "linen", "#8E9A86"), name + "_绫")
    pic = wall_quad(rid, face_n, s, zc, w, h, FT + 0.015, art_mat("shanshui"), name + "_画")
    tg(mt, room, "山水挂轴", role="wall_mounted")
    tg(pic, room, "山水画（山、松、小亭、小船）", role="wall_mounted", clickable=True)
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    objs = []
    for zz, rr in ((zc + h / 2 + 0.12, 0.014), (zc - h / 2 - 0.13, 0.022)):
        a, b = P(pa, t, n, s - w / 2 - 0.09, FT + 0.022), P(pa, t, n, s + w / 2 + 0.09, FT + 0.022)
        objs.append(rod((a[0], a[1], zz), (b[0], b[1], zz), rr, PAL["胡桃木"], "轴", 10))
    tg(join(objs, name + "_轴"), room, "画轴", role="wall_mounted")


def shelf_bogu(rid, face_n, s, name, room):
    """矮博古架（高 1.15）：格子里放青花瓶、线装书、小盆景。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    W_, D_, H = 0.9, 0.26, 1.15

    def at(ds, dd):
        return P(pa, t, n, s + ds, FT + 0.03 + dd)
    objs = []

    def bd(ds, dd, z, sx, sy, sz, m="胡桃木"):
        q = at(ds, dd)
        objs.append(kit.beveled_box((sx, sy, sz), (q[0], q[1], F + z), rot, PAL[m], "板", anchor="bottom", width=0.004))
    for ds in (-W_ / 2 + 0.015, W_ / 2 - 0.015):
        bd(ds, D_ / 2, 0.0, 0.03, D_, H)
    for z in (0.08, 0.42, 0.78, H - 0.03):
        bd(0, D_ / 2, z, W_ - 0.06, D_, 0.028)
    bd(0, 0.006, 0.08, W_ - 0.06, 0.012, H - 0.1, "胡桃木_浅")
    bd(-0.08, D_ / 2, 0.45, 0.022, D_ - 0.02, 0.33)
    bd(0.14, D_ / 2, 0.81, 0.022, D_ - 0.02, 0.31)
    for ds, z, h in ((-0.27, 0.448, 0.24), (0.3, 0.808, 0.2), (-0.12, 0.808, 0.16), (0.2, 0.108, 0.27)):
        q = at(ds, D_ / 2)
        objs += vase(q[0], q[1], F + z, h, "瓶")
    for k, (ds, z) in enumerate(((0.12, 0.448), (-0.24, 0.108))):
        for i in range(4):
            bd(ds + (0 if k else 0.0), D_ / 2, z + i * 0.036, 0.22 - i * 0.012, 0.17, 0.032, "书%d" % ((i * 3 + k) % 8))
    q = at(-0.24, D_ / 2)
    objs.append(turned([(0, 0), (0.09, 0), (0.1, 0.04), (0.08, 0.04)], q[0], q[1], F + 0.808, PAL["砚石"], "盆景盆", 14))
    objs.append(rod((q[0], q[1], F + 0.84), (q[0] + 0.03, q[1], F + 0.94), 0.012, PAL["胡桃木_浅"], "干", 7))
    for dx, dz, r in ((0.04, 0.93, 0.055), (-0.03, 0.9, 0.04), (0.07, 0.99, 0.035)):
        objs.append(ball(q[0] + dx, q[1], F + dz, r, PAL["叶绿"], "松针团", 10, 0.55))
    o = join(objs, name)
    tg(o, room, "矮博古架（瓷瓶、线装书、小盆景）", collide=True, clickable=True, float_ok=False)


def xiangqi(cx, cy, z, rot, room):
    """下到一半的象棋：棋盘 0.44×0.49，子按真实落点摆，旁边两颗吃掉的。"""
    bd = kit.beveled_box((0.47, 0.52, 0.022), (cx, cy, z), rot, PAL["橡木"], "F2RB_GP2_棋盘", anchor="bottom", width=0.004)
    top = flat("F2RB_GP2_棋盘面", cx, cy, z + 0.0225, 0.45, 0.50, rot, art_mat("xiangqi_board", rough=0.45))
    tg(bd, room, "象棋盘")
    tg(top, room, "象棋盘面（楚河汉界）", clickable=True)
    T = TR(cx, cy, rot)
    m = art_mat("xiangqi_pieces", rough=0.4)
    pos = [(0, 0, 0), (1, 2, 1), (2, 0, 2), (3, 0, 3), (4, 0, 4), (5, 0, 3), (7, 2, 5), (8, 1, 0), (0, 3, 6), (2, 4, 6),
           (6, 3, 6), (8, 3, 6), (2, 2, 1),
           (0, 9, 8), (1, 7, 13), (2, 9, 11), (3, 9, 12), (4, 9, 13 - 0), (5, 9, 12), (6, 7, 9), (8, 9, 8), (0, 6, 7),
           (2, 6, 7), (4, 5, 7), (7, 7, 13), (6, 9, 10)]
    pos[17] = (4, 9, 12)
    off = [(-0.268, -0.12, 0), (-0.272, -0.07, 7), (0.268, 0.1, 9)]

    def disc(px, py, pz, idx, ang):
        r, h, n = 0.0205, 0.012, 9
        cu, cv = (idx % 7 + 0.5) / 7, 1 - (idx // 7 + 0.5) / 2
        vs = []
        for zz in (pz, pz + h):
            for i in range(n):
                a = 2 * math.pi * i / n + ang
                vs.append((px + r * math.cos(a), py + r * math.sin(a), zz))
        fs = [tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        me = bpy.data.meshes.new("子")
        me.from_pydata(vs, [], fs)
        me.update()
        uvl = me.uv_layers.new(name="UVMap")
        base = math.radians(rot) if idx < 7 else math.radians(rot + 180)
        for p_ in me.polygons:
            for li in p_.loop_indices:
                vi = me.loops[li].vertex_index
                v = vs[vi]
                dx, dy = v[0] - px, v[1] - py
                lx = dx * math.cos(base) + dy * math.sin(base)
                ly = -dx * math.sin(base) + dy * math.cos(base)
                if p_.index == 0:
                    uvl.data[li].uv = (cu + lx / r * 0.46 / 7, cv + ly / r * 0.46 / 2)
                else:
                    uvl.data[li].uv = (cu + 0.47 / 7 * (1 if vi < n else 0.9), cv + 0.46 / 2 * (vi % 2) * 0.1)
        o = bpy.data.objects.new("子", me)
        ROOT_COLL.objects.link(o)
        me.materials.append(m)
        return o
    rnd = random.Random(8)
    ps = []
    for col, row, idx in pos:
        lx = -0.225 + 0.45 * (50 + col * 100) / 900
        ly = 0.25 - 0.50 * (50 + row * 100) / 1000
        p = T(lx + rnd.uniform(-0.002, 0.002), ly + rnd.uniform(-0.002, 0.002))
        ps.append(disc(p[0], p[1], z + 0.023, idx, rnd.uniform(-0.1, 0.1)))
    for lx, ly, idx in off:
        p = T(lx, ly)
        ps.append(disc(p[0], p[1], z, idx, rnd.uniform(-1, 1)))
    for i, o in enumerate(ps):                 # 一个子一个节点
        o.name = "F2RB_GP2_棋子" if i == 0 else "F2RB_GP2_棋子_%02d" % (i + 1)
        o.data.name = o.name
        tg(o, room, "象棋子（下到一半，吃掉的放在盘边）" if i == 0 else "象棋子", clickable=True)


def yarn_basket(x, y, room):
    objs = [turned([(0, 0), (0.15, 0), (0.19, 0.06), (0.205, 0.17), (0.215, 0.185), (0.19, 0.19), (0.17, 0.05), (0, 0.04)],
                   x, y, F, PAL["藤编"], "篮", 48)]
    for i, (dx, dy, dz, r, c) in enumerate(((-0.07, -0.03, 0.06, 0.07, "开衫酒红"), (0.075, -0.035, 0.06, 0.065, "开衫灰蓝"),
                                             (0.0, 0.08, 0.06, 0.068, "毯子燕麦"), (0.01, -0.01, 0.15, 0.055, "毯子豆沙"))):
        yb = [ball(x + dx, y + dy, F + dz, r, PAL[c], "线球", 14)]
        for k in range(2):
            pts = []
            for j in range(9):
                a = -1.3 + 2.6 * j / 8
                ax = k * 1.7 + i
                pts.append((x + dx + r * 1.02 * math.cos(a) * math.cos(ax), y + dy + r * 1.02 * math.cos(a) * math.sin(ax),
                            F + dz + r + r * 1.02 * math.sin(a)))
            for j in range(8):
                yb.append(rod(pts[j], pts[j + 1], 0.0035, PAL[c], "线", 4))
        tg(join(yb, "F2RB_GP2_毛线球%d" % (i + 1)), "F2_GP2", "毛线球", clickable=True)
    for a, b in (((-0.12, 0.05, 0.1), (0.1, -0.06, 0.34)), ((0.12, 0.06, 0.11), (-0.09, -0.05, 0.33))):
        objs.append(rod((x + a[0], y + a[1], F + a[2]), (x + b[0], y + b[1], F + b[2]), 0.0045, PAL["橡木"], "毛衣针", 6))
        objs.append(ball(x + b[0], y + b[1], F + b[2] - 0.008, 0.01, PAL["胡桃木"], "针帽", 8))
    o = join(objs, "F2RB_GP2_毛线篮")
    tg(o, room, "毛线篮（线球和毛衣针）", clickable=True, collide=True, float_ok=False)


def sewing_machine(cx, cy, z, room):
    """老式缝纫机：黑漆机身、金花纹、手轮、线轴；布正缝到一半。机头朝 -y。"""
    k, g = PAL["漆黑"], PAL["金饰"]
    objs = [kit.beveled_box((0.19, 0.44, 0.028), (cx, cy, z), None, k, "底板", anchor="bottom", width=0.008),
            kit.beveled_box((0.075, 0.085, 0.2), (cx, cy + 0.15, z + 0.028), None, k, "立柱", anchor="bottom", width=0.028, segments=3),
            kit.beveled_box((0.07, 0.34, 0.072), (cx, cy + 0.02, z + 0.19), None, k, "机臂", anchor="bottom", width=0.032, segments=3),
            kit.beveled_box((0.08, 0.075, 0.13), (cx, cy - 0.15, z + 0.132), None, k, "机头", anchor="bottom", width=0.028, segments=3),
            rod((cx, cy - 0.15, z + 0.132), (cx, cy - 0.15, z + 0.036), 0.0035, PAL["镀铬"], "针杆", 6),
            kit.box((0.035, 0.055, 0.008), (cx, cy - 0.15, z + 0.032), None, PAL["镀铬"], "压脚", anchor="bottom"),
            rod((cx, cy + 0.205, z + 0.2), (cx, cy + 0.235, z + 0.2), 0.012, PAL["镀铬"], "轮轴", 8)]
    for i in range(20):
        a0, a1 = 2 * math.pi * i / 20, 2 * math.pi * (i + 1) / 20
        objs.append(rod((cx + 0.068 * math.cos(a0), cy + 0.235, z + 0.2 + 0.068 * math.sin(a0)),
                        (cx + 0.068 * math.cos(a1), cy + 0.235, z + 0.2 + 0.068 * math.sin(a1)), 0.01, k, "手轮", 6))
    for i in range(5):
        a = 2 * math.pi * i / 5
        objs.append(rod((cx, cy + 0.235, z + 0.2), (cx + 0.066 * math.cos(a), cy + 0.235, z + 0.2 + 0.066 * math.sin(a)), 0.005,
                        g, "辐条", 5))
    for dy, zz, ln in ((0.02, 0.225, 0.26), (0.02, 0.21, 0.2)):
        objs.append(kit.box((0.002, ln, 0.005), (cx + 0.036, cy + dy, z + zz), None, g, "金线", anchor="bottom"))
    for dy in (-0.11, -0.02, 0.05):
        objs.append(ball(cx + 0.036, cy + dy, z + 0.228, 0.009, g, "金花", 8))
    for dy, c in ((0.05, "果红"), (0.1, "开衫灰蓝")):
        objs.append(rod((cx, cy + dy, z + 0.262), (cx, cy + dy, z + 0.27), 0.022, PAL["橡木"], "线轴底", 10))
        objs.append(rod((cx, cy + dy, z + 0.27), (cx, cy + dy, z + 0.315), 0.017, PAL[c], "线", 10))
        objs.append(rod((cx, cy + dy, z + 0.315), (cx, cy + dy, z + 0.323), 0.022, PAL["橡木"], "线轴顶", 10))
    o = join(objs, "F2RB_GP2_缝纫机")
    tg(o, room, "老式缝纫机", clickable=True, collide=True)
    cloth = tmat("F2RB_花布", "wp_floral", None, size=[0.45, 0.45])
    cl = flat("F2RB_GP2_花布", cx + 0.02, cy - 0.2, z + 0.03, 0.34, 0.3, 8, cloth, nx=6, ny=4)
    for v in cl.data.vertices:
        if v.co.x > cx + 0.13:
            v.co.z -= min(0.2, (v.co.x - cx - 0.13) * 1.8)
        v.co.z += 0.008 * math.sin(v.co.y * 40) * (1 if v.co.x < cx - 0.05 else 0)
    tg(cl, room, "正在缝的花布")
    extra = [ball(cx + 0.14, cy + 0.36, z, 0.04, PAL["果红"], "针插", 12, 0.75)]
    for i in range(7):
        a = i * 0.9
        extra.append(rod((cx + 0.14 + 0.018 * math.cos(a), cy + 0.36 + 0.018 * math.sin(a), z + 0.052),
                         (cx + 0.14 + 0.036 * math.cos(a), cy + 0.36 + 0.036 * math.sin(a), z + 0.085), 0.0012, PAL["镀铬"], "针", 4))
        extra.append(ball(cx + 0.14 + 0.036 * math.cos(a), cy + 0.36 + 0.036 * math.sin(a), z + 0.082, 0.005,
                          PAL["青花蓝"], "针头", 6))
    for a, b in (((0.02, -0.42), (0.13, -0.35)), ((0.13, -0.42), (0.02, -0.35))):
        extra.append(rod((cx + a[0], cy + a[1], z + 0.006), (cx + b[0], cy + b[1], z + 0.006), 0.004, PAL["镀铬"], "剪刀", 6))
    tg(join(extra, "F2RB_GP2_针插剪刀"), room, "针插和剪刀（在桌子里侧）")


def treadle(cx, cy, room):
    k = PAL["漆黑"]
    objs = []
    for dy in (-0.33, 0.33):
        for a, b in (((-0.2, 0.02), (0.17, 0.57)), ((0.2, 0.02), (-0.17, 0.57))):
            objs.append(rod((cx + a[0], cy + dy, F + a[1]), (cx + b[0], cy + dy, F + b[1]), 0.014, k, "铁架", 8))
    objs.append(rod((cx, cy - 0.33, F + 0.3), (cx, cy + 0.33, F + 0.3), 0.01, k, "横轴", 8))
    objs.append(kit.beveled_box((0.22, 0.34, 0.016), (cx + 0.02, cy - 0.05, F + 0.09), (0, 8, 0), k, "踏板", width=0.004))
    for i in range(16):
        a0, a1 = 2 * math.pi * i / 16, 2 * math.pi * (i + 1) / 16
        objs.append(rod((cx + 0.14 * math.cos(a0), cy + 0.27, F + 0.3 + 0.14 * math.sin(a0)),
                        (cx + 0.14 * math.cos(a1), cy + 0.27, F + 0.3 + 0.14 * math.sin(a1)), 0.012, k, "大轮", 6))
    o = join(objs, "F2RB_GP2_缝纫机踏板")
    tg(o, room, "缝纫机铁踏板架", collide=True)


def hoops(rid, face_n, s0, zc, room):
    for i, (ds, dz, r, rect) in enumerate(((0.0, 0.05, 0.19, (0.05, 0.05, 0.45, 0.45)), (0.46, -0.14, 0.14, (0.5, 0.3, 0.8, 0.6)),
                                            (0.44, 0.22, 0.11, (0.2, 0.55, 0.45, 0.8)))):
        pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
        c = P(pa, t, n, s0 + ds, FT + 0.012)
        rv = (-n[1], n[0])
        N = 40
        pts, uvs = [], []
        for k in range(N):
            a = 2 * math.pi * k / N
            pts.append((c[0] + rv[0] * r * math.cos(a), c[1] + rv[1] * r * math.cos(a), zc + dz + r * math.sin(a)))
            uvs.append(((rect[0] + rect[2]) / 2 + (rect[2] - rect[0]) / 2 * math.cos(a),
                        (rect[1] + rect[3]) / 2 + (rect[3] - rect[1]) / 2 * math.sin(a)))
        disc = quad("F2RB_GP2_绣片%d" % i, pts, tmat("F2RB_绣片", "wp_floral", None, size=[1, 1]), uvs)
        tg(disc, room, "手工刺绣绷（绣的小花）", role="wall_mounted")
        ring_ = [rod(pts[k], pts[(k + 1) % N], 0.011, PAL["橡木"], "绷圈", 6) for k in range(N)]
        ring_.append(kit.box((0.02, 0.02, 0.03), (pts[N // 4][0], pts[N // 4][1], pts[N // 4][2]), rot, PAL["金饰"], "旋钮"))
        tg(join(ring_, "F2RB_GP2_绣绷%d" % i), room, "绣绷", role="wall_mounted")


def sill(xc, y, width, room, name):
    o = kit.beveled_box((width, 0.19, 0.028), (xc, y, F + 0.5), None, PAL["胡桃木_浅"], name, anchor="bottom", width=0.006)
    tg(o, room, "窗台板", role="trim")


# ---------- 窗帘、床品、画 ----------
def FB(key):
    return PAL[key]


def curtains(r, oid, m, label, bottom=None):
    """落地窗帘：上面打褶、腰里束一下、下面散开；加一条波浪帘头。"""
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for (o_id, s, w, h, sl, sh, o, cl) in ops:
            if o_id != oid:
                continue
            top = min(F + sl + h + 0.18, C - 0.12)
            zb = F + 0.015 if bottom is None else bottom
            off = FT + 0.12
            q = P(pa, t, n, s, off)
            rd = cyl((q[0] - t[0] * (w / 2 + 0.6), q[1] - t[1] * (w / 2 + 0.6), top),
                     (q[0] + t[0] * (w / 2 + 0.6), q[1] + t[1] * (w / 2 + 0.6), top), 0.014, PAL["金饰"],
                     "F2RB_帘杆_" + oid, seg=8)
            tg(rd, r, "窗帘杆", role="wall_mounted")
            pw = 0.55
            tz = max(zb + 0.4, F + 1.0)
            zs = [zb, zb + 0.3, tz - 0.16, tz, tz + 0.22, (tz + top) / 2, top - 0.03]
            wid = [1.0, 0.92, 0.66, 0.5, 0.68, 0.9, 1.0]
            for sg in (-1, 1):
                sc = s + sg * (w / 2 + pw / 2 - 0.05)
                edge = sc + sg * pw / 2
                vs, fs = [], []
                nx, nz = 18, len(zs)
                for i in range(nx + 1):
                    u = i / nx
                    for j in range(nz):
                        ss = edge - sg * pw * wid[j] * (1 - u)
                        wave = (0.05 + 0.012 * (j % 2)) * math.sin(u * math.pi * 9 + 0.6 * sg + j * 0.25)
                        pt = P(pa, t, n, ss, off + wave * (0.55 + 0.45 * wid[j]))
                        vs.append((pt[0], pt[1], zs[j]))
                for i in range(nx):
                    for j in range(nz - 1):
                        k = i * nz + j
                        fs.append((k, k + nz, k + nz + 1, k + 1))
                cu = mk_mesh("F2RB_窗帘_%s_%d" % (oid, sg), vs, fs, m)
                for p_ in cu.data.polygons:
                    p_.use_smooth = True
                tg(cu, r, label, role="wall_mounted")
                tb = P(pa, t, n, edge - sg * pw * 0.26, off + 0.01)
                tie = kit.box((pw * 0.54, 0.14, 0.045), (tb[0], tb[1], tz), rot, PAL["金饰"], "F2RB_帘带_%s_%d" % (oid, sg))
                tg(tie, r, "窗帘绑带", role="wall_mounted")
            vs, fs = [], []
            nv = 40
            for i in range(nv + 1):
                u = i / nv
                ss = s - w / 2 - 0.55 + (w + 1.1) * u
                pt = P(pa, t, n, ss, off + 0.085 + 0.014 * math.sin(u * math.pi * 30))
                drop = 0.2 + 0.07 * abs(math.sin(u * math.pi * 5))
                vs.append((pt[0], pt[1], top + 0.04))
                vs.append((pt[0], pt[1], top - drop))
            for i in range(nv):
                fs.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
            vl = mk_mesh("F2RB_帘头_" + oid, vs, fs, m)
            tg(vl, r, "波浪帘头", role="wall_mounted")


LEGACY_PIC = ["卡纸", "画城堡灰", "画城堡蓝", "画夕红", "画天暖", "画天蓝", "画太阳", "画屋顶", "画山绿", "画树干", "画湖蓝",
              "画羊驼白", "画草绿", "画蜡笔橙", "画蜡笔粉", "画蜡笔紫", "画蜡笔红", "画蜡笔绿", "画蜡笔蓝", "画蜡笔黄",
              "画远山", "画雪白", "画鹿棕", "画黑点"]
PICS = []
GAL = {"风景": (0, 10), "城堡": (1, 11), "花园": (2, 13), "动物": (3, 4, 14), "孩子画": (7, 12), "雪山": (10, 0), "海": (6, 15)}


def wall_photo(rid, face_n, s, zc, w, h, kind, frame="相框橡木", off_extra=0.0, seed=0, cell=None, nm_s=None):
    """家庭画廊的一幅画：木框 + 卡纸 + 画（只画风景、城堡、动物、花、孩子画；不放真人脸和名字）。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    fw = 0.035
    off0 = FT + off_extra
    q = P(pa, t, n, s, off0 + 0.012)
    fr = bbox_((w + 2 * fw, 0.024, h + 2 * fw), (q[0], q[1], zc - h / 2 - fw), rot, PAL[frame],
               "F2RB_画框_%s_%d" % (rid, int((s if nm_s is None else nm_s) * 100)), rid, "相框", width=0.008, role="wall_mounted")
    PICS.append(wall_quad(rid, face_n, s, zc, w, h, off0 + 0.0248, PAL["卡纸"], "卡纸"))
    m = 0.035
    c = GAL[kind][seed % len(GAL[kind])] if cell is None else cell
    u0, v1 = (c % 4) / 4, 1 - (c // 4) / 4
    iw, ih = w - 2 * m, h - 2 * m
    cw = 0.25 * min(1.0, iw / ih)
    ch = 0.25 * min(1.0, ih / iw)
    cu, cv = u0 + 0.125, v1 - 0.125
    PICS.append(wall_quad(rid, face_n, s, zc, iw, ih, off0 + 0.0256, art_mat("gallery", rough=0.55), "画",
                          (cu - cw / 2 + 0.001, cv - ch / 2 + 0.001, cu + cw / 2 - 0.001, cv + ch / 2 - 0.001)))
    return fr


def flush_decals(room_of):
    """画合并成原来那批节点名（网页按名字认）；每组一张卡纸或一张画。"""
    mats = {}
    for o in PICS:
        mats.setdefault(o.data.materials[0].name, []).append(o)
    groups = []
    keys = list(mats)
    pools = {k: list(mats[k]) for k in keys}
    nk = len(LEGACY_PIC)
    paper = [k for k in keys if k != "F2RB_画_gallery"][0]
    pics = pools["F2RB_画_gallery"]
    groups.append((LEGACY_PIC[0], pools[paper]))
    for i in range(1, nk):
        sub = pics[i - 1::nk - 1]
        if sub:
            groups.append((LEGACY_PIC[i], sub))
    for key, objs in groups:
        o = join(objs, "F2RB_照片墙画面_" + key)
        tg(o, room_of, "家庭画廊的画（风景、城堡、动物、花、孩子画）", role="wall_mounted")
    PICS.clear()


# ---------- 房间 ----------
def elder_gp1():
    rid = "F2_GP1"
    room = rid
    # 净面 x 7.1–11.9, y 0.3–6.4；南窗 x 8.45–10.05；西门 y 5.2–6.3；北墙卫生间门 x 8.75–9.75
    elder_room(rid, 11.9, (1.86, 3.92), 2.89, (0, 1), "外公外婆")
    wardrobe(10.95, 6.4 - FT - 0.03 - 0.296, 270, "F2RB_GP1_衣柜", room, "胡桃木衣柜", "胡桃木_竖")
    # 大书桌（西墙）：书画
    dx = 7.1 + FT + 0.03 + 0.36
    desk(dx, 2.9, 0, room, "F2RB_GP1_写字桌", L=1.55, Dp=0.72)
    calligraphy_set(dx - 0.02, 2.8, F + 0.7505, room)
    chair_with_cardigan(8.0, 2.82, 180, room, "F2RB_GP1_木椅", knit="开衫灰蓝")
    D("台灯", (7.3, 2.25, F + 0.75), 0, room, "台灯")
    kit.light("point", (7.42, 2.62, F + 1.25), 8, 2700, size=0.08, name="F2RB_GP1_桌灯光", room=room)
    books_row(7.22, 3.58, F + 0.75, 0, 0.25, room, "F2RB_GP1_桌上书", depth=0.17, hmin=0.17, hmax=0.24, seed=4, each=True)
    hanging_scroll(rid, (1.0, 0.0), S(rid, (1.0, 0.0), 2.9), F + 1.93, 0.56, 1.12, "F2RB_GP1_挂轴", room)
    for k_, yy_ in enumerate((3.4, 2.4)):          # 对联：面朝画，右手边是上联
        c_ = wall_quad(rid, (1.0, 0.0), S(rid, (1.0, 0.0), yy_), F + 1.93, 0.17, 1.02, FT + 0.014, art_mat("couplet"),
                       "F2RB_GP1_对联%d" % k_, (0.5 * k_, 0.0, 0.5 * k_ + 0.5, 1.0))
        tg(c_, room, "对联（%s）" % ("茶香入座春风暖", "墨韵盈窗岁月长")[k_], role="wall_mounted")
        for zz_ in (F + 1.93 + 0.52, F + 1.93 - 0.52):
            tg(rod((7.1 + FT + 0.022, yy_ - 0.11, zz_), (7.1 + FT + 0.022, yy_ + 0.11, zz_), 0.012, PAL["胡桃木"],
                   "F2RB_GP1_对联轴%d_%d" % (k_, zz_ > F + 2)), room, "画轴", role="wall_mounted")
    shelf_bogu(rid, (1.0, 0.0), S(rid, (1.0, 0.0), 4.45), "F2RB_GP1_博古架", room)
    for k_, yy_ in enumerate((4.74, 5.18)):        # 进门正对面的东墙也挂一副字
        c_ = wall_quad(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), yy_), F + 1.72, 0.17, 1.02, FT + 0.014, art_mat("couplet"),
                       "F2RB_GP1_对联东%d" % k_, (0.5 * k_, 0.0, 0.5 * k_ + 0.5, 1.0))
        tg(c_, room, "字轴（%s）" % ("茶香入座春风暖", "墨韵盈窗岁月长")[k_], role="wall_mounted")
        for zz_ in (F + 1.72 + 0.52, F + 1.72 - 0.52):
            tg(rod((11.9 - FT - 0.022, yy_ - 0.11, zz_), (11.9 - FT - 0.022, yy_ + 0.11, zz_), 0.012, PAL["胡桃木"],
                   "F2RB_GP1_对联东轴%d_%d" % (k_, zz_ > F + 2)), room, "画轴", role="wall_mounted")
    # 喝茶角：藤椅 + 弯腿小茶几（窗前 0.6 m 空着）
    rattan_chair(7.58, 1.2, 0, "F2RB_GP1_扶手椅", room, "藤椅")
    tx, ty = 8.62, 1.86
    low_table(tx, ty, 0.31, 0.52, "F2RB_GP1_边几", room, "茶几")
    z = F + 0.52
    tray = kit.beveled_box((0.4, 0.32, 0.016), (tx, ty, z), 12, PAL["胡桃木_浅"], "F2RB_GP1_茶盘", anchor="bottom", width=0.006)
    tg(tray, room, "茶盘")
    teapot(tx - 0.03, ty + 0.035, z + 0.016, 200, "F2RB_GP1_茶壶", room)
    teacup(tx + 0.11, ty - 0.07, z + 0.016, "F2RB_GP1_茶杯1", room)
    teacup(tx - 0.13, ty - 0.09, z + 0.016, "F2RB_GP1_茶杯2", room)
    teacup(tx + 0.13, ty + 0.08, z + 0.016, "F2RB_GP1_茶杯3", room, full=False)
    ob = [flat("书页", 7.68, 2.31, F + 0.756, 0.3, 0.2, 100, art_mat("bookpage"), nx=2)]
    ob.append(kit.beveled_box((0.21, 0.31, 0.004), (7.68, 2.31, F + 0.7505), 10, PAL["书0"], "书皮", anchor="bottom", width=0.001))
    tg(join(ob, "F2RB_GP1_打开的书"), room, "打开的书")
    D("老花镜", (7.68, 2.3, F + 0.758), 70, room, "老花镜", clickable=True)
    D("书摞", (7.28, 4.3, F + 1.15), 10, room, "书")
    D("保温杯绿", (7.74, 3.52, F + 0.75), 0, room, "保温杯", clickable=True)
    scroll_jar(7.36, 1.9, room)
    # 窗台兰花
    sill(9.25, 0.245, 1.66, room, "F2RB_GP1_窗台板")
    for i, xx in enumerate((8.72, 9.78)):
        kit.place("rf_orchid", (xx, 0.25, F + 0.66), 40 + 140 * i, 0.55, name="F2RB_GP1_兰花%d" % i, room=room,
                  label_zh="窗台兰花", float_ok=True)
        objs = [turned([(0, 0), (0.06, 0), (0.078, 0.14), (0.066, 0.14), (0.06, 0.12), (0, 0.12)], xx, 0.25, F + 0.528,
                       PAL["花瓶白"], "盆", 16),
                turned([(0.07, 0.0), (0.0745, 0.035)], xx, 0.25, F + 0.59, PAL["青花蓝"], "盆花带", 16)]
        tg(join(objs, "F2RB_GP1_兰花盆%d" % i), room, "青花兰花盆")
    D("绿植", (7.45, 0.56, F), 0, room, "绿植（龟背竹）", collide=True).scale = (0.55, 0.55, 0.55)
    curtains(rid, "OF2_097", PAL["窗帘米"], "米色窗帘")
    kit.place("wall_clock_01", (7.95, 6.4 - FT - 0.03, F + 1.95), facing_rot(270), name="F2RB_GP1_挂钟", room=room,
              label_zh="挂钟（大字盘）", role="wall_mounted", float_ok=True)
    wall_photo(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), 1.25), F + 1.85, 0.5, 0.65, "花园", frame="相框橡木", seed=22, cell=5, nm_s=0.955)
    wall_photo(rid, (0.0, -1.0), S(rid, (0.0, -1.0), 7.9), F + 1.35, 0.45, 0.35, "孩子画", frame="相框白", seed=23)
    wall_photo(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), 2.885), F + 1.75, 0.9, 0.6, "风景", frame="相框橡木", seed=21)
    rug("F2RB_GP1_地毯", 8.85, 2.35, 1.9, 2.7, 0, "rug_gp1", room)
    bed_rail(11.05, 11.62, 1.30, room, "F2RB_GP1_床边扶手1")
    bed_rail(11.05, 11.62, 4.49, room, "F2RB_GP1_床边扶手2")
    for i, xx in enumerate((10.2, 8.3)):
        fz = find_face(rid, (0.0, -1.0))
        wall_box(rid, (0.0, -1.0), (xx - fz[0][0]) / fz[4][0], FT, (0.12, 0.012, 0.06), F + 0.27, PAL["脚灯"],
                 "F2RB_GP1_脚灯%d" % i, "起夜脚灯（离地 0.30）", role="light")
    kit.light("point", (9.25, 6.1, F + 0.3), 2, 2400, size=0.1, name="F2RB_GP1_脚灯光", room=room)
    ceiling_light(9.5, 3.35, room, 70, "吸顶灯")


def chair_back_blanket(chair, room):
    """毛毯搭在摇椅靠背上：按椅子网格最高处量出靠背的位置和走向，毯子前后垂下，带流苏。"""
    bpy.context.view_layer.update()
    pts = []
    stack = [chair]
    while stack:
        o = stack.pop()
        stack += list(o.children)
        if o.type == "MESH":
            pts += [o.matrix_world @ v.co for v in o.data.vertices]
    zmax = max(p.z for p in pts)
    top = [p for p in pts if p.z > zmax - 0.07]
    cx_ = sum(p.x for p in top) / len(top)
    cy_ = sum(p.y for p in top) / len(top)
    ox, oy = chair.matrix_world.translation.x, chair.matrix_world.translation.y
    fx, fy = ox - cx_, oy - cy_
    l = math.hypot(fx, fy) or 1
    fx, fy = fx / l, fy / l                      # 靠背 → 座面
    sx, sy = -fy, fx
    prof = [(0.17, -0.40), (0.14, -0.30), (0.10, -0.18), (0.07, -0.06), (0.035, 0.012), (-0.015, 0.02), (-0.055, -0.02),
            (-0.075, -0.14), (-0.085, -0.3), (-0.09, -0.44)]
    ny = 10
    vs, fs = [], []
    for i, (d, dz) in enumerate(prof):
        for j in range(ny + 1):
            u = j / ny - 0.5
            wob = 0.012 * math.sin(j * 1.7 + i * 0.9) * (1 if i not in (4, 5) else 0.2)
            skew = -0.07 * u if i > 6 else 0.05 * u
            vs.append((cx_ + fx * (d + wob) + sx * u * 0.52, cy_ + fy * (d + wob) + sy * u * 0.52, zmax + dz + skew))
    for i in range(len(prof) - 1):
        for j in range(ny):
            k = i * (ny + 1) + j
            fs.append((k, k + 1, k + ny + 2, k + ny + 1))
    bl = mk_mesh("毯", vs, fs, PAL["毯子豆沙"])
    for p_ in bl.data.polygons:
        p_.use_smooth = True
    objs = [bl]
    for i in (0, len(prof) - 1):
        for j in range(ny * 2 + 1):
            k = i * (ny + 1) + j // 2
            a = Vector(vs[k])
            if j % 2 and j // 2 < ny:
                a = (a + Vector(vs[k + 1])) / 2
            objs.append(rod(tuple(a), (a.x + 0.006 * math.sin(j), a.y, a.z - 0.055), 0.003, PAL["毯子燕麦"], "穗", 4))
    for zz in (2, 8):
        for j in range(ny):
            a, b = Vector(vs[zz * (ny + 1) + j]), Vector(vs[zz * (ny + 1) + j + 1])
            off = Vector((fx, fy, 0)) * (0.004 if zz < 5 else -0.004)
            objs.append(rod(tuple(a + off), tuple(b + off), 0.006, PAL["毯子燕麦"], "条纹", 4))
    o = join(objs, "F2RB_GP2_摇椅毯")
    tg(o, room, "搭在摇椅上的毛毯", clickable=True)


def elder_gp2():
    rid = "F2_GP2"
    room = rid
    # 净面 x 7.1–11.4, y 17.7–24.7；北窗 x 8.45–10.05；西门 y 17.75–18.85；南墙卫生间门 x 8.75–9.75
    elder_room(rid, 11.4, (19.80, 21.82), 20.81, (0, -1), "爷爷奶奶")
    wardrobe(7.1 + FT + 0.03 + 0.296, 20.4, 0, "F2RB_GP2_衣柜", room, "胡桃木衣柜", "胡桃木_竖")
    dx = 7.1 + FT + 0.03 + 0.29
    desk(dx, 22.35, 0, room, "F2RB_GP2_写字桌", L=1.15, Dp=0.58)
    sewing_machine(dx - 0.02, 22.3, F + 0.75, room)
    treadle(dx, 22.35, room)
    chair_with_cardigan(7.86, 22.3, 180, room, "F2RB_GP2_木椅", knit="开衫酒红")
    D("台灯", (7.34, 22.82, F + 0.75), 0, room, "台灯")
    D("书摞", (7.3, 21.92, F + 0.75), -12, room, "书")
    D("保温杯绿", (7.64, 22.86, F + 0.75), 0, room, "保温杯", clickable=True)
    kit.light("point", (7.42, 22.72, F + 1.25), 8, 2700, size=0.08, name="F2RB_GP2_桌灯光", room=room)
    # 北窗边：摇椅搭毯 + 下到一半的象棋 + 毛线篮
    ch = kit.place("rocking_chair_01", (9.95, 23.70, F), facing_rot(172), name="F2RB_GP2_摇椅", room=room,
                   label_zh="看花园的摇椅", clickable=True, collide=True)
    chair_back_blanket(ch, room)
    tx, ty = 8.92, 23.72
    objs = [kit.beveled_box((0.66, 0.66, 0.03), (tx, ty, F + 0.47), None, PAL["胡桃木"], "面", anchor="bottom", width=0.01),
            kit.beveled_box((0.56, 0.56, 0.06), (tx, ty, F + 0.41), None, PAL["胡桃木"], "束腰", anchor="bottom", width=0.006)]
    for ax in (-0.27, 0.27):
        for ay in (-0.27, 0.27):
            objs.append(turned([(0, 0), (0.02, 0), (0.026, 0.06), (0.018, 0.1), (0.03, 0.38), (0.028, 0.41), (0, 0.41)],
                               tx + ax, ty + ay, F, PAL["胡桃木"], "腿", 10))
    tg(join(objs, "F2RB_GP2_棋桌"), room, "棋桌", collide=True, clickable=True, float_ok=False)
    xiangqi(tx, ty, F + 0.5, 90, room)
    stool(8.28, 23.74, "F2RB_GP2_棋凳", room)
    yarn_basket(10.72, 23.62, room)
    low_table(10.85, 24.2, 0.27, 0.55, "F2RB_GP2_边几", room, "边几", "胡桃木_浅")
    z = F + 0.55
    np_ = flat("F2RB_GP2_报纸", 10.76, 24.13, z + 0.004, 0.27, 0.36, 24, art_mat("newspaper"), nx=4, ny=4, curl=0.05)
    tg(np_, room, "看到一半的报纸", clickable=True)
    D("老花镜", (10.78, 24.08, z + 0.006), 100, room, "放在报纸上的老花镜", clickable=True)
    D("保温杯红", (10.82, 24.4, z), 0, room, "保温杯")
    D("书摞", (11.0, 24.29, z), 30, room, "书")
    # 窗台几盆花
    sill(9.25, 24.755, 1.66, room, "F2RB_GP2_窗台板")
    for i, (xx, cols) in enumerate(((8.66, ("果红", "花粉")), (9.25, ("花黄", "纸白")), (9.84, ("花紫", "花粉")))):
        flower_pot(xx, 24.75, F + 0.528, "F2RB_GP2_窗台花%d" % i, room, cols, 30 + i)
    D("绿植", (7.65, 24.1, F), 0, room, "绿植", collide=True)
    curtains(rid, "OF2_098", PAL["窗帘米"], "米色窗帘")
    wall_photo(rid, (1.0, 0.0), S(rid, (1.0, 0.0), 23.45), F + 1.85, 0.6, 0.46, "风景", frame="相框橡木", seed=31, cell=2, nm_s=4.645)
    wall_photo(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), 20.81), F + 1.75, 1.0, 0.65, "雪山", frame="相框橡木", seed=32, nm_s=3.715)
    hoops(rid, (1.0, 0.0), S(rid, (1.0, 0.0), 22.1), F + 1.72, room)
    rug("F2RB_GP2_地毯", 8.95, 22.6, 2.0, 2.5, 0, "rug_gp2", room)
    bed_rail(10.55, 11.12, 19.24, room, "F2RB_GP2_床边扶手1")
    bed_rail(10.55, 11.12, 22.38, room, "F2RB_GP2_床边扶手2")
    for i, xx in enumerate((10.0, 8.2)):
        fz = find_face(rid, (0.0, 1.0))
        wall_box(rid, (0.0, 1.0), (xx - fz[0][0]) / fz[4][0], FT, (0.12, 0.012, 0.06), F + 0.27, PAL["脚灯"],
                 "F2RB_GP2_脚灯%d" % i, "起夜脚灯（离地 0.30）", role="light")
    kit.light("point", (9.25, 18.0, F + 0.3), 2, 2400, size=0.1, name="F2RB_GP2_脚灯光", room=room)
    ceiling_light(9.25, 21.2, room, 70, "吸顶灯")


def guest_room():
    rid = "F2_GUEST"
    room = rid
    # 净面 x 12.1–15.9, y 0.3–6.4；南窗 x 12.95–14.55；北门 12.3–13.2 / 14.3–15.2
    hx = 15.9 - FT - 0.01
    yc, Wd, Ln = 3.3, 1.6, 2.1

    def X(lx):
        return hx - lx
    objs = [bbox_((0.07, Wd + 0.16, 1.3), (X(0.035), yc, F), 0, PAL["白漆木"], "床头框", room, width=0.02)]
    for k in range(5):
        yy = yc + (k - 2) * (Wd - 0.04) / 5
        objs.append(bbox_((0.08, (Wd - 0.06) / 5, 0.74), (X(0.1), yy, F + 0.48), 0, PAL["床头软包蓝"], "软包条", room, width=0.032))
    for sg in (-1, 1):
        objs.append(bbox_((Ln - 0.1, 0.05, 0.2), (X(0.06 + (Ln - 0.1) / 2), yc + sg * (Wd / 2 - 0.025), F + 0.14), 0,
                          PAL["白漆木"], "侧帮", room))
        for lx in (0.1, Ln - 0.07):
            objs.append(turned([(0, 0), (0.025, 0), (0.042, 0.1), (0.035, 0.14), (0, 0.14)], X(lx), yc + sg * (Wd / 2 - 0.06), F,
                               PAL["白漆木"], "床脚", 10))
    objs.append(kit.beveled_box((Ln - 0.1, Wd - 0.04, 0.24), (X(0.07 + (Ln - 0.1) / 2), yc, F + 0.3), None, PAL["床垫"],
                                "床垫", anchor="bottom", width=0.07, segments=3))
    dv = drape("被子", X, yc, 0.62, Ln - 0.02, Wd / 2 + 0.015, 0.6, 0.3, PAL["床品白"], nl=18, foot=True, freq=9.0)
    objs.append(dv)
    objs.append(kit.beveled_box((0.2, Wd + 0.05, 0.055), (X(0.66), yc, F + 0.575), None, PAL["床品米"], "翻边",
                                anchor="bottom", width=0.025, segments=3))
    for k_, ly in enumerate((-0.38, 0.38)):
        tg(pillow_mesh("F2RB_客房_枕头%d" % (k_ + 1), X, yc + ly, 0.36, 0.69, 0.44, 0.68, 0.17, 26.0, PAL["床品白"], dent=0.02),
           room, "枕头", clickable=True)
        tg(pillow_mesh("F2RB_客房_靠枕%d" % (k_ + 1), X, yc + ly * 0.55, 0.56, 0.72, 0.36, 0.42, 0.13, 55.0, PAL["床品蓝灰"],
                       dent=0.01), room, "小靠枕", clickable=True)
    bed = join(objs, "F2RB_客房_双人床")
    tg(bed, room, "客房双人床（1.6 m）", clickable=True, collide=True, float_ok=False)
    run = drape("F2RB_客房_床尾巾", X, yc, Ln - 0.55, Ln - 0.2, Wd / 2 + 0.035, 0.625, 0.36, PAL["毯子燕麦"], nl=6, foot=False,
                freq=17.0)
    tg(run, room, "床尾毛巾毯")
    for j, y in enumerate((yc - Wd / 2 - 0.34, yc + Wd / 2 + 0.34)):
        x = hx - 0.03 - 0.255
        nightstand(x, y, 180, "F2RB_客房_床头柜%d" % (j + 1), room, "床头柜", h=0.616, w=0.50, d=0.50, wood="白漆木")
        D("台灯", (x + 0.05, y, F + 0.616), 0, room, "床头台灯")
        kit.light("point", (x, y, F + 1.15), 8, 2700, size=0.08, name="F2RB_客房_台灯光%d" % (j + 1), room=room)
    nx_, ny_ = hx - 0.42, yc + Wd / 2 + 0.34
    card = [quad("卡", [(nx_, ny_ - 0.09, F + 0.618), (nx_, ny_ + 0.09, F + 0.618), (nx_ + 0.05, ny_ + 0.09, F + 0.748),
                        (nx_ + 0.05, ny_ - 0.09, F + 0.748)], art_mat("welcome"), ((1, 0), (0, 0), (0, 1), (1, 1))),
            quad("卡背", [(nx_ + 0.1, ny_ - 0.09, F + 0.618), (nx_ + 0.05, ny_ - 0.09, F + 0.748),
                        (nx_ + 0.05, ny_ + 0.09, F + 0.748), (nx_ + 0.1, ny_ + 0.09, F + 0.618)], PAL["卡纸"])]
    tg(join(card, "F2RB_客房_欢迎卡"), room, "欢迎卡片", clickable=True)
    D("小绿植", (hx - 0.3, yc - Wd / 2 - 0.2, F + 0.616), 0, room, "小绿植")
    # 床尾凳：两件叠好的浴袍和腰带
    bx = X(Ln + 0.22)
    bench = [kit.beveled_box((0.34, 0.90, 0.12), (bx, yc, F + 0.34), None, PAL["床品蓝灰"], "凳面", anchor="bottom", width=0.045,
                             segments=3)]
    for lx in (-0.12, 0.12):
        for ly in (-0.39, 0.39):
            bench.append(turned([(0, 0), (0.014, 0), (0.028, 0.3), (0.024, 0.34), (0, 0.34)], bx + lx, yc + ly, F,
                                PAL["白漆木"], "凳腿", 10))
    tg(join(bench, "F2RB_客房_床尾凳"), room, "床尾凳", clickable=True, collide=True, float_ok=False)
    for k, dy in enumerate((-0.27, 0.27)):
        rb = []
        for i, (sx, sy) in enumerate(((0.34, 0.42), (0.33, 0.4), (0.3, 0.36))):
            rb.append(kit.beveled_box((sx, sy, 0.042), (bx, yc + dy, F + 0.46 + i * 0.04), None, PAL["毛巾白"], "袍",
                                      anchor="bottom", width=0.019, segments=2))
        rb.append(kit.beveled_box((0.34, 0.06, 0.014), (bx, yc + dy, F + 0.578), None, PAL["毛巾灰蓝"], "腰带", anchor="bottom",
                                  width=0.005))
        rb.append(ball(bx - 0.02, yc + dy, F + 0.585, 0.024, PAL["毛巾灰蓝"], "结", 8, 0.6))
        tg(join(rb, "F2RB_客房_浴袍%d" % k), room, "叠好的浴袍", clickable=True)
    for k, (sx_, sy_) in enumerate(((13.8, 1.95), (13.8, 4.62))):
        sl = []
        for dy in (-0.07, 0.07):
            sl.append(kit.beveled_box((0.27, 0.11, 0.022), (sx_, sy_ + dy, F + 0.012), 8 * (k * 2 - 1), PAL["毛巾白"], "底",
                                      anchor="bottom", width=0.01))
            sl.append(kit.beveled_box((0.12, 0.115, 0.055), (sx_ + 0.05, sy_ + dy, F + 0.03), 8 * (k * 2 - 1), PAL["毛巾灰蓝"],
                                      "面", anchor="bottom", width=0.028, segments=2))
        tg(join(sl, "F2RB_客房_拖鞋%d" % k), room, "客用拖鞋")
    wardrobe(12.1 + FT + 0.03 + 0.296, 5.0, 0, "F2RB_客房_衣柜", room, "白色衣柜", "白漆木")
    kit.place("green_chair_01", (12.5, 1.38, F), facing_rot(0), name="F2RB_客房_单椅", room=room, label_zh="单椅（离窗 ≥0.6）",
              clickable=True, collide=True)
    low_table(12.36, 0.80, 0.22, 0.55, "F2RB_客房_果盘桌", room, "小圆桌", "胡桃木_浅")
    fruit_bowl(12.36, 0.80, F + 0.55, "F2RB_客房_果盘", room)
    D("绿植", (15.45, 0.85, F), 0, room, "绿植", collide=True)
    curtains(rid, "OF2_099", PAL["窗帘灰蓝"], "灰蓝窗帘")
    wall_photo(rid, (-1.0, 0.0), S(rid, (-1.0, 0.0), yc), F + 1.95, 0.9, 0.6, "城堡", frame="相框白", seed=41)
    wall_photo(rid, (1.0, 0.0), S(rid, (1.0, 0.0), 2.6), F + 1.75, 0.5, 0.65, "动物", frame="相框白", seed=43, cell=4)
    rug("F2RB_客房_地毯", 13.75, 3.3, 1.9, 2.8, 0, "rug_guest", room)
    ceiling_light(14.0, 3.35, room, 60, "吸顶灯")


def plaque(rid, face_n, s, idx, who, r=0.13, at=None):
    """门旁小牌：圆木牌 + 图案，牌心离地 1.2 m。at=(墙面点, 法线) 用在别块的墙上（回廊）。"""
    zc = F + 1.2
    if at is None:
        pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
        b0 = P(pa, t, n, s, FT)
    else:
        b0, n = at
    c = (b0[0] + n[0] * 0.03, b0[1] + n[1] * 0.03)
    rv = (-n[1], n[0])
    N = 36
    if idx < 6:
        cu, cv, ku, kv, m = (idx % 3 + 0.5) / 3, 1 - (idx // 3 + 0.5) / 2, 0.478 / 3, 0.478 / 2, "plaques"
    else:
        cu, cv, ku, kv, m = 0.5, 0.5, 0.478, 0.478, "plaque_case"
    pts, uvs = [], []
    for k in range(N):
        a = 2 * math.pi * k / N
        pts.append((c[0] + rv[0] * r * math.cos(a), c[1] + rv[1] * r * math.cos(a), zc + r * math.sin(a)))
        uvs.append((cu + math.cos(a) * ku, cv + math.sin(a) * kv))
    back = [quad("牌面", pts, art_mat(m, rough=0.4), uvs)]
    for k in range(N):
        back.append(quad("边", [(pts[k][0] - n[0] * 0.03, pts[k][1] - n[1] * 0.03, pts[k][2]),
                               (pts[(k + 1) % N][0] - n[0] * 0.03, pts[(k + 1) % N][1] - n[1] * 0.03, pts[(k + 1) % N][2]),
                               pts[(k + 1) % N], pts[k]], PAL["胡桃木"], ((0, 0), (0.1, 0), (0.1, 0.03), (0, 0.03))))
    back.append(rod((c[0], c[1], zc + r), (c[0], c[1], zc + r + 0.05), 0.004, PAL["金饰"], "挂绳", 6))
    back.append(ball(c[0], c[1], zc + r + 0.04, 0.014, PAL["金饰"], "钉", 8))
    o = join(back, "F2RB_走廊_门牌_%s" % PLQ[idx])
    tg(o, rid, "%s的小门牌（画着%s）" % (who, PLQ[idx]), role="wall_mounted", clickable=True)


PLQ = ["小兔", "天鹅", "兰花", "毛线球", "小亭子", "小帆船", "小皮箱"]


def flower_stand(rid, face_n, s, name, cols, seed):
    pa, pb, L, rot, t, ops, n = find_face(rid, face_n)
    q = P(pa, t, n, s, FT + 0.03 + 0.13)
    objs = [turned([(0, 0), (0.12, 0), (0.12, 0.025), (0.035, 0.05), (0.028, 0.35), (0.04, 0.4), (0.025, 0.62), (0.13, 0.66),
                    (0.135, 0.69), (0, 0.69)], q[0], q[1], F, PAL["胡桃木"], "花台", 48)]
    objs += vase(q[0], q[1], F + 0.69, 0.24, "瓶")
    objs += blooms(q[0], q[1], F + 0.91, 0.11, name, cols, n=8, seed=seed, stem=0.13)
    o = join(objs, name)
    tg(o, rid, "花台和鲜花", collide=True, clickable=True, float_ok=False)


def corridor():
    rid = "F2_CORR_E"
    room = rid
    seq = ["风景", "城堡", "动物", "孩子画", "雪山", "海", "花园", "动物", "孩子画", "城堡"] * 8
    random.Random(17).shuffle(seq)
    kinds = seq
    frames = ["相框橡木", "相框黑", "相框白", "金饰", "相框橡木", "相框白"]
    rnd = random.Random(7)
    cnt = 0
    moved, MOVE_X = [], (14.4, 16.65, 17.5, 18.3, 13.7, 15.2)
    NUDGE = {(1.0, 35): -0.36, (1.0, 110): -0.25, (1.0, 180): -0.15, (1.0, 245): -0.10, (-1.0, 649): 0.17}
    for fn_ in ((0.0, 1.0), (0.0, -1.0)):
        pa, pb, L, rot, t, ops, n = find_face(rid, fn_)
        ex = []
        for q in ops:
            if q[0] == "OF2_151":
                ex.append((q[1] - 1.45, q[1] + 1.45))
        for s0, s1 in free_intervals(L, ops, 0.25, extra=ex):
            if s1 - s0 < 0.6:
                continue
            s = s0 + 0.1
            col = 0
            while s < s1 - 0.4:
                ws, hs = [], []
                for _ in range(2):
                    if rnd.random() < 0.3:
                        ws.append(rnd.choice((0.3, 0.35)))
                        hs.append(rnd.choice((0.42, 0.45)))
                    else:
                        ws.append(rnd.choice((0.4, 0.5, 0.6, 0.45)))
                        hs.append(rnd.choice((0.3, 0.35, 0.4)))
                wm = max(ws)
                if s + wm > s1 - 0.1:
                    break
                for row in (0, 1):
                    k = kinds[cnt % len(kinds)]
                    fr = frames[(cnt * 7 + col) % len(frames)]
                    zc = F + (2.05 if row == 0 else 1.42) + rnd.uniform(-0.03, 0.03)
                    sp, nm_s = s + wm / 2, None
                    if fn_[1] < 0 and 18.55 < P(pa, t, n, sp, 0)[0] < 20.45:       # 让给花窗
                        nm_s, sp = sp, (MOVE_X[len(moved)] - pa[0]) / t[0]
                        moved.append(1)
                        zc = F + 2.68
                    dx_ = NUDGE.get((fn_[1], int(sp * 100))) if nm_s is None else None
                    if dx_:
                        nm_s, sp = sp, sp + dx_ / t[0]
                    wall_photo(rid, fn_, sp, zc, ws[row], hs[row], k, frame=fr, seed=100 + cnt, nm_s=nm_s)
                    cnt += 1
                    col += 1
                s += wm + 0.25
    kit.log("家庭画廊 %d 幅" % cnt)
    GB["照片墙幅数"] = cnt
    for x in (8.2, 10.4, 12.5, 14.6, 16.8, 18.0, 21.0, 23.0):
        D("筒灯", (x, 12.0, C - 0.006), 0, room, "走廊筒灯", role="ceiling")
    for x in (8.8, 12.5, 16.5, 21.5):
        kit.light("point", (x, 12.0, C - 0.3), 40, 2800, size=0.1, name="F2RB_走廊灯_%.1f" % x, room=room)
    ex = kit.beveled_box((0.03, 0.36, 0.15), (23.9 - FT - 0.03, 12.0, F + 2.5), None, PAL["面板白"], "F2RB_走廊_出口灯盒",
                         anchor="bottom", width=0.004)
    ex2 = kit.box((0.004, 0.32, 0.11), (23.9 - FT - 0.047, 12.0, F + 2.52), None, PAL["出口灯"], "F2RB_走廊_出口灯面",
                  anchor="bottom")
    tg(join([ex, ex2], "F2RB_走廊_安全出口灯"), room, "安全出口指示灯（尽端防火门进东楼梯塔）", role="wall_mounted")
    pa, pb, L, rot, t, ops, n = find_face(rid, (0.0, -1.0))
    s_c = (8.3 - pa[0]) / t[0]
    q = P(pa, t, n, s_c, FT + 0.03 + 0.15)
    con = [kit.beveled_box((0.9, 0.3, 0.03), (q[0], q[1], F + 0.78), rot, PAL["大理石白"], "台面", anchor="bottom", width=0.004)]
    for ds in (-0.4, 0.4):
        for dd in (0.03, 0.27):
            q2 = P(pa, t, n, s_c + ds, FT + 0.03 + dd)
            con.append(turned([(0, 0), (0.012, 0), (0.024, 0.7), (0.018, 0.78), (0, 0.78)], q2[0], q2[1], F, PAL["金饰"], "腿", 8))
    tg(join(con, "F2RB_走廊_条案"), room, "走廊小条案（深 0.30）", clickable=True, collide=True, float_ok=False)
    D("小绿植", (q[0] - 0.25, q[1], F + 0.81), 0, room, "小绿植")
    D("书摞", (q[0] + 0.2, q[1], F + 0.81), 5, room, "相册")
    garden_window(rid, MOON_X)
    narrow_table(rid, MOON_X)
    bonsai(MOON_X - 0.06, find_face(rid, (0.0, -1.0))[0][1] - FT - 0.03 - 0.14, F + 0.62, room)
    # 长地毯（花纹沿长边接着铺）
    rug("F2RB_走廊_长地毯", 15.6, 12.0, 15.6, 0.82, 0, "runner", room, "走廊长地毯（两头压平，不翘边）", rep=1.6)

    def face_s(fn_, x):
        pa, pb, L, rot, t, ops, n = find_face(rid, fn_)
        return (x - pa[0]) / t[0]
    # 门牌：牌心离地 1.2 m，各挂在自己的门边，和画框离开 ≥0.05 m
    plaque(rid, (0.0, -1.0), face_s((0.0, -1.0), 13.3), 0, "妹妹")
    plaque(rid, (0.0, -1.0), face_s((0.0, -1.0), 20.7), 1, "爸爸妈妈")
    plaque(rid, (0.0, 1.0), face_s((0.0, 1.0), 18.17), 4, "孩子房")
    plaque(rid, (0.0, 1.0), face_s((0.0, 1.0), 23.65), 5, "东楼梯塔", r=0.12)
    gx = 7.0 - 0.1 - FT                    # 回廊东墙的墙面（两间老人房的门在这面墙上）
    plaque("F2_GALLERY", None, 0, 2, "外公外婆", r=0.12, at=((gx, 6.44), (-1.0, 0.0)))
    plaque("F2_GALLERY", None, 0, 3, "爷爷奶奶", r=0.12, at=((gx, 17.59), (-1.0, 0.0)))
    plaque("F2_PASS_S", (0.0, 1.0), S("F2_PASS_S", (0.0, 1.0), 12.0), 6, "客房")
    for i, (fn_, x, cols) in enumerate((((0.0, 1.0), 10.9, ("花粉", "纸白")), ((0.0, -1.0), 17.6, ("果红", "花黄")),
                                        ((0.0, 1.0), 22.6, ("花紫", "纸白")))):
        flower_stand(rid, fn_, face_s(fn_, x), "F2RB_走廊_花台%d" % i, cols, 50 + i)
    for i, (fn_, x) in enumerate((((0.0, 1.0), 9.6), ((0.0, -1.0), 11.0), ((0.0, 1.0), 16.0), ((0.0, -1.0), 16.0),
                                  ((0.0, -1.0), 23.0))):
        pa, pb, L, rot, t, ops, n = find_face(rid, fn_)
        q = P(pa, t, n, face_s(fn_, x), FT + 0.001)
        D("壁灯", (q[0], q[1], F + 2.45), rot, room, "走廊壁灯", role="wall_mounted")
        g = P(pa, t, n, face_s(fn_, x), FT + 0.13)
        kit.light("point", (g[0], g[1], F + 2.5), 6, 2700, size=0.04, name="F2RB_走廊_壁灯光_%d" % i, room=room)


def surface_z(x, y, top, default):
    """从 top 往下打一条线，量出这一点最上面的面多高（放靠垫、毯子用）。"""
    bpy.context.view_layer.update()
    hit = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((x, y, top)), Vector((0, 0, -1)))
    z = hit[1].z if hit[0] else default
    kit.log("座面高 %.2f,%.2f → %.3f" % (x, y, z))
    return z


def sofa_cushions(room, spec):
    """三个圆边鼓鼓的靠垫：底边落在座面上，背面贴着靠背（离 4 mm），不扎进沙发、不骑扶手。"""
    z0 = surface_z(0.0, 20.68, F + 0.6, F + 0.40) + 0.002
    made = []
    for k, (x, yaw, c) in enumerate(spec):
        o = pillow_mesh("F2RB_起居角_沙发靠垫%d" % k, lambda lx: lx, 0.0, 0.0, -F, 0.37, 0.40, 0.15, 0.0, PAL[c], dent=0.0)
        o.data.transform(Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, 0), (0, 0, 0, 1))))      # 宽→x 厚→y 高→z
        o.data.transform(Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(14), 4, "X"))
        zmin = min(v.co.z for v in o.data.vertices)
        o.data.transform(Matrix.Translation((x, 20.55, z0 - zmin)))
        tg(o, room, "靠垫")
        made.append(o)
    for o in made:
        o.hide_set(True)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in made:
        need = None
        for v in o.data.vertices:
            if v.co.z < z0 + 0.06:
                continue
            hit = bpy.context.scene.ray_cast(dg, Vector((v.co.x, 21.2, v.co.z)), Vector((0, -1, 0)), distance=1.1)
            if hit[0]:
                d = hit[1].y - v.co.y
                need = d if need is None else max(need, d)
        if need is not None:
            o.data.transform(Matrix.Translation((0, need + 0.004, 0)))
        kit.log("%s 靠靠背挪 %.3f" % (o.name, (need or 0) + 0.004))
    for o in made:
        o.hide_set(False)
    bpy.context.view_layer.update()


def rear_lounge_extra(room):
    """看星星的一家人：星图、望远镜、毯子、靠垫、热可可和饼干、翻开的书。"""
    sofa_cushions(room, ((-0.44, 9, "靠垫0"), (0.44, -9, "靠垫1"), (0.0, -3, "靠垫2")))
    z = surface_z(0.40, 20.77, F + 0.6, F + 0.40)
    th = [kit.beveled_box((0.34, 0.44, 0.045), (0.40, 20.765, z - 0.003), 97, PAL["毯子豆沙"], "毯", anchor="bottom", width=0.02,
                          segments=3),
          kit.beveled_box((0.32, 0.42, 0.04), (0.405, 20.765, z + 0.038), 93, PAL["毯子豆沙"], "毯", anchor="bottom", width=0.019,
                          segments=3),
          kit.beveled_box((0.325, 0.06, 0.006), (0.265, 20.758, z + 0.074), 93, PAL["毯子燕麦"], "条", anchor="bottom",
                          width=0.002)]
    tg(join(th, "F2RB_起居角_沙发毯"), room, "叠在沙发上的针织毯")
    z = F + 0.503
    tray = kit.beveled_box((0.42, 0.28, 0.018), (0.02, 22.27, z), -8, PAL["橡木"], "F2RB_起居角_托盘", anchor="bottom", width=0.006)
    tg(tray, room, "托盘")
    cups = []
    for dx, dy, c in ((-0.11, 0.02, "果红"), (0.0, -0.05, "开衫灰蓝")):
        cups.append(turned([(0, 0), (0.034, 0), (0.04, 0.085), (0.034, 0.085), (0.03, 0.01), (0, 0.01)], 0.02 + dx, 22.27 + dy,
                           z + 0.018, PAL[c], "杯", 14))
        cups.append(kit.cylinder(0.032, 0.002, (0.02 + dx, 22.27 + dy, z + 0.092), None, PAL["可可"], "可可", segments=14))
    for i in range(5):
        cups.append(kit.cylinder(0.03, 0.012, (0.11 + 0.028 * (i % 2), 22.23 + 0.022 * i, z + 0.018 + 0.006 * (i % 3)), None,
                                 PAL["饼干"], "饼干", segments=12))
    tg(join(cups[0:2], "F2RB_起居角_热可可"), room, "一杯热可可", clickable=True)
    tg(join(cups[2:4], "F2RB_起居角_热可可_2"), room, "一杯热可可", clickable=True)
    tg(join(cups[4:], "F2RB_起居角_饼干"), room, "小饼干", clickable=True)
    bk = [flat("书页", -0.06, 21.86, z + 0.012, 0.36, 0.24, 15, art_mat("bookpage"), nx=2)]
    bk.append(kit.beveled_box((0.38, 0.26, 0.008), (-0.06, 21.86, z), 15, PAL["书1"], "书皮", anchor="bottom", width=0.002))
    tg(join(bk, "F2RB_起居角_翻开的星星书"), room, "翻开的书", clickable=True)
    # 望远镜（离窗前墙 0.8 m 以上）
    tx, ty = -5.75, 23.35
    objs = []
    for a in (0.3, 2.4, 4.5):
        objs.append(rod((tx + 0.34 * math.cos(a), ty + 0.34 * math.sin(a), F), (tx, ty, F + 0.92), 0.016, PAL["胡桃木"], "脚", 8))
    objs.append(ball(tx, ty, F + 0.9, 0.035, PAL["金饰"], "云台", 10))
    a, b = Vector((tx + 0.12, ty - 0.3, F + 0.82)), Vector((tx - 0.1, ty + 0.3, F + 1.14))
    d = (b - a).normalized()
    objs.append(rod(tuple(a + d * 0.08), tuple(b - d * 0.06), 0.045, PAL["藏蓝漆"], "镜筒", 16))
    for p0, p1, r in ((a, a + d * 0.09, 0.02), (b - d * 0.07, b, 0.056), (a + d * 0.3, a + d * 0.33, 0.05)):
        objs.append(rod(tuple(p0), tuple(p1), r, PAL["金饰"], "铜圈", 16))
    o = join(objs, "F2RB_起居角_望远镜")
    tg(o, room, "看星星的望远镜", clickable=True, collide=True, float_ok=False)
    for i, (x, y) in enumerate(((-2.75, 22.45), (2.75, 22.45))):
        cu = [turned([(0, 0.0), (0.24, 0.0), (0.3, 0.07), (0.25, 0.17), (0.1, 0.2), (0, 0.17)], x, y - 0.95, F,
                     PAL["靠垫%d" % (3 + i * 3)], "懒人垫", 48)]
        tg(join(cu, "F2RB_起居角_坐垫%d" % i), room, "地上的圆坐垫", collide=True)


# ------------------------------------------------------------------ 第 5 版：花窗、盆景、能开的柜子、底部原点
def garden_window(rid, xc):
    """正对月洞门的园林花窗：八角灰砖框 + 木花格 + 后面透光的竹影纸 + 几竿细竹。墙后是主卧，不开洞，做在墙面上（厚 9 cm）。"""
    pa, pb, L, rot, t, ops, n = find_face(rid, (0.0, -1.0))
    sc = (xc - pa[0]) / t[0]
    zc, hw, hh, cut = F + 1.52, 0.54, 0.50, 0.21

    def octa(a, b, c):
        return [(a, -(b - c)), (a, b - c), (a - c, b), (-(a - c), b), (-a, b - c), (-a, -(b - c)), (-(a - c), -b), (a - c, -b)]

    def W(ds, dz, off):
        q = P(pa, t, n, sc + ds, off)
        return (q[0], q[1], zc + dz)

    def bar(p0, p1, wd, o1, m):
        (x0, y0), (x1, y1) = p0, p1
        d = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        px, py, ex, ey = -uy * wd / 2, ux * wd / 2, ux * wd * 0.3, uy * wd * 0.3
        poly = [(x0 - ex + px, y0 - ey + py), (x1 + ex + px, y1 + ey + py), (x1 + ex - px, y1 + ey - py),
                (x0 - ex - px, y0 - ey - py)]
        return plane_extrude([(sc + a, zc + b) for a, b in poly], pa, t, n, FT + 0.048, o1, m, "格")

    def ring_(a, b, c, wd, o1, m):
        q = octa(a, b, c)
        return [bar(q[i], q[(i + 1) % 8], wd, o1 + 0.0003 * (i % 2), m) for i in range(8)]

    wood = PAL["胡桃木"]
    objs = []
    outer, inner = octa(hw + 0.11, hh + 0.11, cut + 0.046), octa(hw, hh, cut)
    for i in range(8):                                   # 灰砖框（和月洞门一个砖）
        j = (i + 1) % 8
        poly = [outer[i], outer[j], inner[j], inner[i]]
        objs.append(plane_extrude([(sc + a, zc + b) for a, b in poly], pa, t, n, FT, FT + 0.088, PAL["月洞门灰砖"], "砖"))
    m = art_mat("bamboo_win", rough=0.9)
    bs = m.node_tree.nodes.get("Principled BSDF")
    tex = next(nd for nd in m.node_tree.nodes if nd.type == "TEX_IMAGE")
    m.node_tree.links.new(tex.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.45
    face = quad("透光纸", [W(a, b, FT + 0.006) for a, b in inner], m, [((a + hw) / (2 * hw), (b + hh) / (2 * hh)) for a, b in inner])
    face.data.update()
    if face.data.polygons[0].normal.y > 0:
        face.data.flip_normals()
    objs.append(face)
    green, green2, stemc = pm("竹叶", "#3F6338", 0.6), pm("竹叶浅", "#5F8446", 0.6), pm("竹青", "#6C8A48", 0.45)
    rnd = random.Random(77)
    stems = [(-0.37, 0.05), (-0.27, -0.02), (0.36, -0.06)]
    for ds, lean in stems:
        a, b = (ds, -hh + 0.01), (ds + lean, hh - 0.08)
        objs.append(rod(W(a[0], a[1], FT + 0.026), W(b[0], b[1], FT + 0.026), 0.011, stemc, "竿", 8))
        for k in range(1, 4):
            u = k / 4
            x_, z_ = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
            objs.append(rod(W(x_, z_ - 0.006, FT + 0.026), W(x_, z_ + 0.006, FT + 0.026), 0.0145, stemc, "节", 8))
    vs, fs, vs2, fs2 = [], [], [], []
    n_leaf = 0
    while n_leaf < 64:
        ds, lean = stems[rnd.randrange(3)]
        u = rnd.uniform(0.25, 1.0)
        x_ = ds + lean * u + rnd.uniform(-0.14, 0.14)
        z_ = -hh + (2 * hh - 0.09) * u + rnd.uniform(-0.05, 0.05)
        ang = -math.pi / 2 + rnd.choice((-1, 1)) * rnd.uniform(0.25, 1.15)
        L_, w_ = rnd.uniform(0.08, 0.15), 0.013
        tip = (x_ + L_ * math.cos(ang), z_ + L_ * math.sin(ang))
        if any(abs(px) > hw - 0.03 or abs(pz) > hh - 0.03 or abs(px) + abs(pz) > hw + hh - cut - 0.04
               for px, pz in ((x_, z_), tip)):
            continue
        n_leaf += 1
        mid = ((x_ + tip[0]) / 2, (z_ + tip[1]) / 2)
        px, pz = -math.sin(ang) * w_, math.cos(ang) * w_
        off = FT + rnd.uniform(0.022, 0.044)
        V, Fc = (vs, fs) if n_leaf % 2 else (vs2, fs2)
        k0 = len(V)
        V += [W(x_, z_, off), W(mid[0] + px, mid[1] + pz, off), W(tip[0], tip[1], off), W(mid[0] - px, mid[1] - pz, off)]
        Fc.append((k0, k0 + 1, k0 + 2, k0 + 3))
    for V, Fc, mm in ((vs, fs, green), (vs2, fs2, green2)):
        o = mk_mesh("叶", V, Fc, mm)
        recalc(o)
        if o.data.polygons[0].normal.y > 0:
            o.data.flip_normals()
        objs.append(o)
    objs += ring_(hw - 0.012, hh - 0.012, cut - 0.004, 0.028, FT + 0.078, wood)
    a2, b2, c2 = hw * 0.70, hh * 0.70, cut * 0.70
    objs += ring_(a2, b2, c2, 0.018, FT + 0.072, wood)
    q1, q2 = octa(hw - 0.012, hh - 0.012, cut - 0.004), octa(a2, b2, c2)
    for i in range(8):
        j = (i + 1) % 8
        objs.append(bar(((q1[i][0] + q1[j][0]) / 2, (q1[i][1] + q1[j][1]) / 2),
                        ((q2[i][0] + q2[j][0]) / 2, (q2[i][1] + q2[j][1]) / 2), 0.016, FT + 0.068, wood))
    di = [(0, hh * 0.40), (hw * 0.40, 0), (0, -hh * 0.40), (-hw * 0.40, 0)]
    for i in range(4):
        objs.append(bar(di[i], di[(i + 1) % 4], 0.018, FT + 0.070 + 0.0003 * (i % 2), wood))
    for p0, p1 in zip(di, [(0, b2), (a2, 0), (0, -b2), (-a2, 0)]):
        objs.append(bar(p0, p1, 0.016, FT + 0.066, wood))
    o = join(objs, "F2RB_走廊_园林花窗")
    tg(o, rid, "园林花窗（窗里有竹影，正对孩子房月洞门）", role="wall_mounted", clickable=True)
    GB["花窗"] = {"中心x": xc, "离地": [round(zc - hh - 0.11 - F, 2), round(zc + hh + 0.11 - F, 2)], "宽": round(2 * hw + 0.22, 2)}


def narrow_table(rid, xc):
    d, w, h = 0.28, 1.04, 0.62
    yw = find_face(rid, (0.0, -1.0))[0][1]
    y = yw - FT - 0.03 - d / 2
    boxes = [(xc, y, F + h - 0.018, w, d, 0.036, 0), (xc, y - d / 2 + 0.035, F + h - 0.07, w - 0.14, 0.018, 0.07, 0),
             (xc, y + d / 2 - 0.035, F + h - 0.07, w - 0.14, 0.018, 0.07, 0)]
    boxes += [(xc + sg * (w / 2 - 0.07), y, F + h - 0.07, 0.018, d - 0.07, 0.07, 0) for sg in (-1, 1)]
    boxes += [(xc + sg * (w / 2 - 0.012), y, F + h + 0.008, 0.024, d, 0.018, 0) for sg in (-1, 1)]     # 翘头
    objs = [cuboids("F2RB_走廊_窄几", boxes, PAL["胡桃木"])]
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(turned([(0, 0.0), (0.028, 0.0), (0.016, 0.035), (0.019, 0.4), (0.025, h - 0.036), (0, h - 0.036)],
                               xc + sx * (w / 2 - 0.07), y + sy * (d / 2 - 0.035), F, PAL["胡桃木"], "腿", 10))
        objs.append(rod((xc + sx * (w / 2 - 0.07), y - d / 2 + 0.035, F + 0.14), (xc + sx * (w / 2 - 0.07), y + d / 2 - 0.035, F + 0.14),
                        0.011, PAL["胡桃木"], "横档", 8))
    o = join(objs, "F2RB_走廊_窄几")
    tg(o, rid, "花窗下的窄几（深 0.28）", clickable=True, collide=True, float_ok=False)
    GB["走廊净宽_窄几处"] = round((y - d / 2) - (find_face(rid, (0.0, 1.0))[0][1] + FT + 0.03), 2)


def bonsai(x, y, z, room):
    pot, soil = pm("紫砂", "#6E4136", 0.45), pm("泥土", "#3A2A1E", 0.95)
    moss, bark = pm("苔绿", "#55702F", 0.95), pm("树皮", "#59412F", 0.9)
    l1, l2, core = pm("松叶", "#38592B", 0.7), pm("松叶浅", "#5B7E37", 0.7), pm("松叶芯", "#2A431F", 0.9)
    stone = pm("山石", "#8D8B82", 0.85)
    objs = [kit.beveled_box((0.36, 0.19, 0.062), (x, y, z + 0.014), None, pot, "盆", anchor="bottom", width=0.016),
            kit.beveled_box((0.385, 0.215, 0.016), (x, y, z + 0.072), None, pot, "盆沿", anchor="bottom", width=0.006),
            cuboids("土", [(x + sx * 0.13, y + sy * 0.065, z + 0.008, 0.045, 0.03, 0.016, 0) for sx in (-1, 1) for sy in (-1, 1)], pot),
            cuboids("土面", [(x, y, z + 0.0895, 0.35, 0.18, 0.003, 0)], soil)]
    rnd = random.Random(31)
    for _ in range(9):
        objs.append(ball(x + rnd.uniform(-0.14, 0.14), y + rnd.uniform(-0.06, 0.06), z + 0.083, rnd.uniform(0.018, 0.034), moss, "苔",
                         8, 0.4))
    objs.append(ball(x + 0.11, y - 0.035, z + 0.085, 0.032, stone, "石", 6, 0.85))
    B = (x - 0.04, y, z + 0.088)
    W = lambda p: (B[0] + p[0], B[1] + p[1], B[2] + p[2])
    trunk = [(0.02, 0, 0.0), (-0.005, 0.005, 0.06), (-0.055, 0.01, 0.11), (-0.04, 0, 0.175), (0.02, -0.01, 0.22), (0.07, 0, 0.26)]
    rad = [0.028, 0.022, 0.018, 0.014, 0.011, 0.008]
    for i in range(len(trunk) - 1):
        objs.append(rod(W(trunk[i]), W(trunk[i + 1]), (rad[i] + rad[i + 1]) / 2, bark, "干", 8))
        objs.append(ball(W(trunk[i + 1])[0], W(trunk[i + 1])[1], W(trunk[i + 1])[2] - rad[i + 1], rad[i + 1], bark, "节", 8))
    for a, b in ((trunk[2], (-0.135, 0.0, 0.135)), (trunk[3], (0.075, 0.015, 0.165)), (trunk[4], (-0.05, -0.02, 0.265))):
        objs.append(rod(W(a), W(b), 0.0075, bark, "枝", 6))
    pads = [((-0.145, 0.0, 0.155), 0.095), ((0.095, 0.015, 0.18), 0.085), ((-0.06, -0.02, 0.28), 0.075), ((0.085, 0.0, 0.285), 0.09)]
    vs, fs, vs2, fs2 = [], [], [], []
    for (c, r) in pads:
        p = W(c)
        objs.append(ball(p[0], p[1], p[2] - r * 0.16, r * 0.62, core, "芯", 10, 0.3))
        for k in range(90):
            while True:
                ux, uy, uz = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)
                if ux * ux + uy * uy + uz * uz <= 1:
                    break
            q = (p[0] + ux * r, p[1] + uy * r * 0.7, p[2] + uz * r * 0.3)
            a = rnd.uniform(0, 2 * math.pi)
            lx, ly, tz = math.cos(a) * 0.017, math.sin(a) * 0.017, rnd.uniform(-0.008, 0.008)
            V, Fc = (vs, fs) if uz > 0.1 else (vs2, fs2)
            k0 = len(V)
            V += [(q[0] - lx, q[1] - ly, q[2] - tz), (q[0] + ly * 0.35, q[1] - lx * 0.35, q[2] + 0.003),
                  (q[0] + lx, q[1] + ly, q[2] + tz), (q[0] - ly * 0.35, q[1] + lx * 0.35, q[2] + 0.003)]
            Fc.append((k0, k0 + 1, k0 + 2, k0 + 3))
    objs.append(mk_mesh("针叶", vs, fs, l2))
    objs.append(mk_mesh("针叶暗", vs2, fs2, l1))
    o = join(objs, "F2RB_走廊_盆景")
    tg(o, room, "盆景小松", clickable=True)


def wardrobe(x, y, phi, name, room, label, wood):
    """衣柜 0.99×0.59×2.0：两扇门各是一个节点（原点在合页边，x_open_deg），里面有挂着的衣服和叠好的毛巾。phi=正面朝向。"""
    if wood == "胡桃木_竖" and wood not in PAL:
        PAL[wood] = tmat("F2RB_胡桃木_竖", "oak", "#80583B", coat=0.3)
    m, brass = PAL[wood], PAL["金饰"]

    def bb(size, loc, mm=m, w=0.006, nm="板"):
        return kit.beveled_box(size, loc, None, mm, nm, width=w)
    objs = [cuboids(name, [(0, 0, 0.11, 0.99, 0.59, 0.06, 0), (-0.48, 0, 1.02, 0.03, 0.58, 1.78, 0),
                           (0.48, 0, 1.02, 0.03, 0.58, 1.78, 0), (0, 0.283, 1.02, 0.93, 0.012, 1.78, 0),
                           (0, 0, 0.35, 0.93, 0.56, 0.022, 0), (0, 0.015, 1.64, 0.93, 0.52, 0.022, 0)], m)]
    objs += [bb((0.93, 0.024, 0.18), (0, -0.28, 0.245), w=0.008), bb((0.86, 0.012, 0.11), (0, -0.292, 0.245), w=0.005),
             bb((1.02, 0.61, 0.035), (0, 0, 1.925)), bb((1.06, 0.635, 0.045), (0, -0.005, 1.965), w=0.02),
             bb((0.46, 0.028, 0.05), (0, -0.305, 2.012), w=0.022), bb((0.93, 0.024, 0.04), (0, -0.28, 1.892))]
    for sx in (-1, 1):
        objs.append(ball(sx * 0.22, -0.31, 0.228, 0.017, brass, "钮", 10))
        for sy in (-1, 1):
            objs.append(turned([(0, 0), (0.03, 0), (0.045, 0.03), (0.026, 0.065), (0.032, 0.08), (0, 0.08)], sx * 0.44, sy * 0.24, 0,
                               m, "脚", 12))
    objs.append(rod((-0.465, 0.02, 1.55), (0.465, 0.02, 1.55), 0.012, brass, "挂杆", 8))
    for i, (cx, col, zb) in enumerate(((-0.24, "开衫灰蓝", 0.74), (-0.02, "开衫燕麦", 0.62), (0.21, "毯子豆沙", 0.82))):
        prof = [(-0.21, 1.42), (-0.05, 1.5), (0.05, 1.5), (0.21, 1.42), (0.175, zb), (-0.175, zb)]
        vs = [(cx + dx, py, pz) for dx in (-0.035, 0.035) for py, pz in prof]
        k = len(prof)
        fs = [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)]
        g = mk_mesh("衣", vs, fs, PAL[col])
        recalc(g)
        objs.append(g)
        objs.append(rod((cx, 0, 1.5), (cx, 0.02, 1.565), 0.004, brass, "钩", 6))
    objs += [bb((0.3, 0.36, 0.07), (-0.22, 0.02, 1.69), PAL["毛巾白"], 0.02), bb((0.3, 0.36, 0.06), (-0.22, 0.02, 1.755), PAL["床品蓝灰"], 0.02),
             bb((0.34, 0.34, 0.13), (0.2, 0.02, 1.72), PAL["藤编"], 0.015)]
    c = join(objs, name)
    yaw = math.radians(phi + 90)
    c.location = (x, y, F)
    c.rotation_euler = (0, 0, yaw)
    tg(c, room, label, clickable=True, collide=True, float_ok=False)
    br = cuboids(name + "_防倒角码", [(sx_, yy_, zz_, 0.05, ly_, hz_, 0) for sx_ in (-0.35, 0.35)
                                     for yy_, zz_, ly_, hz_ in ((0.29, 1.991, 0.07, 0.007), (0.322, 2.022, 0.006, 0.07))], PAL["不锈钢拉丝"])
    br.location, br.rotation_euler = (x, y, F), (0, 0, yaw)
    tg(br, room, "衣柜防倒角码（连到墙）", role="wall_mounted")
    bpy.context.view_layer.update()
    w, h = 0.462, 1.51
    for side, sg, hx, deg in (("左", 1, -0.466, -100), ("右", -1, 0.466, 100)):
        X = lambda v: sg * v
        parts = [cuboids(name + "_门" + side, [(X(0.033), 0.014, h / 2, 0.066, 0.028, h, 0), (X(w - 0.033), 0.014, h / 2, 0.066, 0.028, h, 0)], m)]
        for zz, hh in ((0.04, 0.08), (0.6, 0.09), (h - 0.04, 0.08)):
            parts.append(bb((w - 0.13, 0.028, hh), (X(w / 2), 0.014, zz), w=0.004))
        for z0, z1 in ((0.08, 0.555), (0.645, h - 0.08)):
            parts.append(bb((w - 0.13, 0.012, z1 - z0), (X(w / 2), 0.022, (z0 + z1) / 2), w=0.002))
            parts.append(bb((w - 0.21, 0.016, z1 - z0 - 0.09), (X(w / 2), 0.012, (z0 + z1) / 2), w=0.012))
        parts.append(ball(X(w - 0.036), -0.02, 0.72, 0.018, brass, "拉手", 10))
        parts.append(bb((0.02, 0.006, 0.09), (X(w - 0.036), -0.003, 0.66), brass, 0.002))
        d = join(parts, name + "_门" + side)
        d.location = c.matrix_world @ Vector((hx, -0.296, 0.36))
        d.rotation_euler = (0, 0, yaw)
        tg(d, room, "衣柜%s门" % side, role="door", anim="door", x_open_deg=deg, x_open_axis="y", clickable=True)


def nightstand(x, y, phi, name, room, label, h, w, d, wood):
    """床头柜：抽屉是单独节点（原点在抽屉面下沿正中，x_move="slide"，沿本地 +X 拉出）。"""
    m, brass = PAL[wood], PAL["金饰"]
    objs = [cuboids(name, [(0, 0, h - 0.014, w, d, 0.028, 0), (-w / 2 + 0.012, 0, h - 0.105, 0.024, d - 0.02, 0.16, 0),
                           (w / 2 - 0.012, 0, h - 0.105, 0.024, d - 0.02, 0.16, 0), (0, d / 2 - 0.012, h - 0.105, w - 0.048, 0.012, 0.16, 0),
                           (0, 0, h - 0.195, w - 0.02, d - 0.02, 0.018, 0), (0, 0, 0.17, w - 0.06, d - 0.05, 0.02, 0)], m)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(turned([(0, 0), (0.014, 0), (0.022, 0.06), (0.02, h - 0.22), (0.026, h - 0.19), (0.026, h - 0.028), (0, h - 0.028)],
                               sx * (w / 2 - 0.03), sy * (d / 2 - 0.03), 0, m, "腿", 10))
    c = join(objs, name)
    yaw = math.radians(phi + 90)
    c.location = (x, y, F)
    c.rotation_euler = (0, 0, yaw)
    tg(c, room, label, clickable=True, collide=True, float_ok=False)
    bpy.context.view_layer.update()
    wd, dp = w - 0.06, d - 0.08
    yb = 0.018 + dp / 2
    parts = [cuboids(name + "_抽屉", [(0, 0.009, 0.078, wd, 0.018, 0.14, 0), (0, yb, 0.022, wd - 0.04, dp, 0.008, 0),
                                      (-wd / 2 + 0.024, yb, 0.06, 0.008, dp, 0.08, 0), (wd / 2 - 0.024, yb, 0.06, 0.008, dp, 0.08, 0),
                                      (0, 0.018 + dp, 0.06, wd - 0.04, 0.008, 0.08, 0)], m),
             kit.beveled_box((wd - 0.07, 0.008, 0.09), (0, -0.003, 0.078), None, m, "面线", width=0.003),
             ball(0, -0.022, 0.064, 0.015, brass, "钮", 10)]
    o = join(parts, name + "_抽屉")
    o.location = c.matrix_world @ Vector((0, -d / 2 - 0.001, h - 0.186))
    o.rotation_euler = (0, 0, yaw)
    tg(o, room, "床头柜抽屉", x_open_dist=round(min(0.22, dp - 0.08), 2), clickable=True)


REBASE = re.compile(r"(木椅|扶手椅|摇椅|棋凳|单椅|床尾凳|沙发|坐垫|靠垫|软垫|单人床\d$|双人床|枕头|靠枕|_台灯(_\d+)?$|书摞|_书(_\d+)*$|桌上书|打开的书|翻开的|"
                    r"保温杯|水杯|茶杯|茶壶|茶盘|老花镜|报纸|果盘|水果|毛线|热可可|饼干|托盘|浴袍|拖鞋|欢迎卡|棋子|棋盘$|棋桌|兰花|窗台花|绿植|"
                    r"望远镜|毛巾叠|叠好的毯子|盆景|窄几|条案|边几|圆茶几|圆桌|写字桌|床头柜\d?$|衣柜$|花台)")


GRAB = re.compile(r"(枕头|靠枕|靠垫|保温杯|水杯|茶杯|茶壶|茶盘|老花镜|书摞|桌上书|打开的书|翻开的|报纸|水果|毛线球|热可可|饼干|托盘|浴袍|"
                  r"拖鞋|欢迎卡|棋子|窗台花|叠好的毯子|毛巾叠|沙发毯)")
SIT = re.compile(r"(木椅(西)?$|扶手椅|摇椅$|棋凳|单椅|床尾凳|起居角_沙发$|坐垫\d$|长窗台软垫)")
BOUNCE = re.compile(r"(单人床\d$|_双人床$)")
LAMP = re.compile(r"(_台灯(_\d+)?$|落地灯$|_吸顶灯(_\d+)?$|_灯笼吊灯(_\d+)?$|_壁灯(_\d+)?$)")


def game_tags():
    """接口约定第四节：能抱的 x_grab、能坐的 x_sit、能蹦的 x_bounce、能开关的灯 x_switch；这些各用自己的一份网格。"""
    n = {"x_grab": 0, "x_sit": 0, "x_bounce": 0, "x_switch": 0}
    for o in list(kit._objs(ROOT_COLL)):
        if o.type != "MESH":
            continue
        for key, rx, val in (("x_grab", GRAB, True), ("x_sit", SIT, True), ("x_bounce", BOUNCE, True), ("x_switch", LAMP, "lamp")):
            if rx.search(o.name):
                if o.data.users > 1:
                    o.data = o.data.copy()
                o[key] = val
                n[key] += 1
                break
    GB["游戏键"] = n
    kit.log("游戏键 %s" % n)


def rebase_origins():
    """会拿会坐会推的东西：原点搬到自己底部正中。几何在世界里一动不动。"""
    bpy.context.view_layer.update()
    mine = [o for o in kit._objs(ROOT_COLL) if o.type == "MESH" and o.parent is None and not o.children]
    want = [o for o in mine if REBASE.search(o.name) and not re.search(r"_(门左|门右|抽屉)$", o.name)]
    mats = {o.name: o.matrix_world.copy() for o in mine}
    users = {}
    for o in mine:
        users.setdefault(o.data.name, []).append(o)
    done = set()
    for o in want:
        me = o.data
        if me.name in done:
            continue
        done.add(me.name)
        mw = mats[o.name]
        pts = [mw @ v.co for v in me.vertices]
        c = Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2, (min(p.y for p in pts) + max(p.y for p in pts)) / 2,
                    min(p.z for p in pts)))
        dlt = mw.inverted() @ c
        me.transform(Matrix.Translation(-dlt))
        for q in users[me.name]:
            q.location = mats[q.name] @ dlt
    bpy.context.view_layer.update()
    GB["底部原点件数"] = len(want)
    kit.log("原点搬到底部正中 %d 件" % len(want))


# ------------------------------------------------------------------ 主程序
def build_all():
    build_materials()
    build_faces()
    WALL_MAT.update({"F2_REAR": PAL["起居墙"], "F2_GP1": PAL["墙纸_竹"], "F2_GP2": PAL["墙纸_花"],
                     "F2_GP1_BATH": PAL["浴室墙砖"], "F2_GP2_BATH": PAL["浴室墙砖"], "F2_GUEST_BATH": PAL["浴室墙砖"],
                     "F2_GUEST": PAL["客房灰蓝墙"], "F2_PASS_S": PAL["过道墙"], "F2_PASS_N": PAL["过道墙"],
                     "F2_CORR_E": PAL["墙纸_缎"]})
    build_sources()
    floors()
    herringbone()
    for r in ("F2_GP1_BATH", "F2_GP2_BATH", "F2_GUEST_BATH"):
        bath_grout(r)
        bath_tile_band(r)
    ceilings()
    wall_finishes()
    crowns_skirtings(no_skirt=("F2_GP1", "F2_GP2", "F2_GUEST", "F2_CORR_E", "F2_REAR", "F2_GP1_BATH", "F2_GP2_BATH",
                               "F2_GUEST_BATH"),
                     no_crown=("F2_GP1_BATH", "F2_GP2_BATH", "F2_GUEST_BATH"))
    trims()
    wainscots("F2_GP1", h=1.0, panel_w=0.6, label="暖白护墙板", m=PAL["暖白护墙"])
    wainscots("F2_GP2", h=1.0, panel_w=0.6, label="暖白护墙板", m=PAL["暖白护墙"])
    wainscots("F2_GUEST", h=0.9, panel_w=0.55, label="白色护墙板")
    wainscots("F2_CORR_E", h=0.9, panel_w=0.6, label="走廊护墙板", skip=("OF2_151",))
    wainscots("F2_REAR", h=0.9, panel_w=0.6, label="护墙板")
    elder_gp1()
    elder_gp2()
    accessible_bath("F2_GP1_BATH", (0.0, -1.0), (0.0, 1.0), (-1.0, 0.0), (1.0, 0.0), "外公外婆卫生间")
    accessible_bath("F2_GP2_BATH", (0.0, 1.0), (0.0, -1.0), (-1.0, 0.0), (1.0, 0.0), "爷爷奶奶卫生间")
    guest_room()
    guest_bath()
    corridor()
    moon_gate_corridor()
    passages()
    rear_lounge()
    flush_decals("F2_CORR_E")
    stair_tower()
    for o in list(ROOT_COLL.all_objects):
        if (o.location.z < -10 and o.name.startswith("F2RB_src_")) or o.name.startswith("F2RB_占位"):
            bpy.data.objects.remove(o, do_unlink=True)
    rebase_origins()
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F2")
    game_tags()
    window_front_check()
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"


def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("stage", "build"), ("web_asset", "0.15"),
                           ("web_own", "0.35")])
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    build_all()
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
        st["x_peak_rss_mb_build"] = peak_mb()
        st["x_gb55019"] = GB
        with open(stp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1, default=str)
        print("F2RB 建模完成：三角 %s（去重 %s），越界 %d，悬空 %d，替身 %d，峰值 %.1f MB" % (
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
    st["x_web_images"] = shrink_textures(ROOT_COLL)
    st["x_leaf_materials"] = list(LEAF)
    web_version(ROOT_COLL, float(args.web_asset), float(args.web_own))
    st["images_web"] = images_used(ROOT_COLL)
    winfo = kit.export_glb(os.path.join(ROOT, "blender", "out", CODE + ".glb"), ROOT_COLL, root=CODE,
                           image_format="AUTO")
    sw = kit.stats(ROOT_COLL)
    tri_report(ROOT_COLL, "网页")
    st["tris_total"] = sw["tris_total"]
    st["tris_unique"] = sw["tris_unique"]
    st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], glb=winfo)
    mobile_version(ROOT_COLL)
    phone_textures(ROOT_COLL)
    info = kit.export_glb(os.path.join(ROOT, "blender", "out", CODE + "-手机.glb"), ROOT_COLL, root=CODE,
                          image_format="AUTO")
    sm = kit.stats(ROOT_COLL)
    st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
    st["x_mobile_low_ratio"] = MOBILE_LOW
    st["x_peak_rss_mb_export"] = peak_mb()
    with open(stp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("F2RB 导出完成：网页三角 %d，手机三角 %d，网页贴图 %s，峰值 %.1f MB" % (
        sw["tris_total"], sm["tris_total"], st["images_web"], st["x_peak_rss_mb_export"]))


main()

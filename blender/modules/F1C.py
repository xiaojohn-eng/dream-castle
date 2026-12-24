# -*- coding: utf-8 -*-
"""
F1C.py —— 梦想城堡别墅 · 一层·中轴组（第 2 版建模，第 2 波）

范围：玄关门厅 F1_FOYER、门厅西段 F1_FOYER_W、门厅东段 F1_FOYER_E、客厅（花园大沙龙）F1_LIVING、
     花园阳光房 F1_SUN、客卫前室 F1_WC1_V、一层客用卫生间 F1_WC1。
只做：面层地面（0.03）、墙面饰面（0.02，贴结构面，按总图洞口开洞）、吊顶、线脚、装饰门套/拱券、家具、灯。
墙、门窗洞、门窗框扇归 SHELL_A/SHELL_B；检查图载入 SHELL_A.glb、SHELL_B.glb、ATR.glb 在完整房间里出（不导出）。
产物：blender/out/F1C.blend .glb F1C-手机.glb F1C.stats.json；检查图 qa/modules/F1C/
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/F1C.py" -- [--quick] [--no-render]
"""
import json
import math
import os
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy   # noqa: E402
from mathutils import Matrix, Vector   # noqa: E402
import kit   # noqa: E402
import mat   # noqa: E402
import parts  # noqa: E402
import plan  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import F1C_r5 as r5   # noqa: E402

CODE = "F1C"
NAME_ZH = "一层·中轴组"
F = 0.15          # 一层完成面
C = 4.55          # 一层吊顶底
FT = 0.02         # 墙面饰面厚
ROOT_COLL = None

# 各房间结构面（墙中线按总图，内墙 0.2、外墙 0.6）
ROOMS = {
    "F1_FOYER":   (-4.2, 4.2, 0.3, 4.9),
    "F1_FOYER_W": (-6.9, -4.4, 0.3, 4.9),
    "F1_FOYER_E": (4.4, 6.9, 0.3, 4.9),
    "F1_LIVING":  (-11.4, 11.4, 19.1, 24.7),
    "F1_SUN":     (11.6, 15.9, 19.1, 24.7),
    "F1_WC1_V":   (7.1, 10.9, 14.1, 15.1),
    "F1_WC1":     (7.1, 10.9, 15.3, 18.9),
}


def M(n):
    return mat.get(n)


BLUE = None   # 浅灰蓝护墙板漆（build_materials 里建）
RATTAN = None
CREAM = None


FIRE = None
BOOKS = []
WOODW = None
SHEER = None
PA积木LD = None
DRAPE = None


def emit_mat(name, rgb, strength):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Emission Color"].default_value = (*rgb, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


def build_materials():
    global BLUE, RATTAN, CREAM, FIRE, BOOKS
    BLUE = mat.paint("#AEBCC6", 0.42, name="F1C_浅灰蓝护墙板漆")
    RATTAN = mat.paint("#9C7442", 0.8, name="F1C_藤编")
    CREAM = mat.paint("#EFE7D8", 0.45, name="F1C_奶白柜漆")
    FIRE = emit_mat("F1C_电火焰", (1.0, 0.42, 0.12), 6.0)
    global WOODW, SHEER, PA积木LD, DRAPE
    WOODW = mat.paint("#F1ECE2", 0.38, name="F1C_路易白漆框")
    PA积木LD = mat.paint("#D9C8A2", 0.7, name="F1C_淡金布面")
    DRAPE = mat.paint("#D2C4A6", 0.8, name="F1C_香槟色丝绒帘")
    SHEER = bpy.data.materials.new("F1C_白纱")
    b = SHEER.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.95, 0.94, 0.91, 1)
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Alpha"].default_value = 0.4
    SHEER.surface_render_method = "DITHERED"
    BOOKS = [mat.paint(c, 0.6, name="F1C_书脊_%d" % i) for i, c in
             enumerate(("#7A2A2A", "#2F4A3A", "#24324F", "#C8B48A", "#5A3A28"))]

    # 第 5 版：换成带纹理的料
    class _Host:
        def __getattr__(self, k):
            return globals()[k]
    r5.setup(_Host())
    BLUE, CREAM, WOODW, RATTAN = r5.T["蓝漆"], r5.T["奶柜"], r5.T["白框"], r5.T["藤"]
    PA积木LD = DRAPE = r5.T["丝绒金"]
    b.inputs["Alpha"].default_value = 0.28        # 白纱更透：窗子要真透光


# ------------------------------------------------------------------ 小工具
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
    """一堆轴对齐/带转角的小方块合成一个网格。boxes: [(cx,cy,cz, sx,sy,sz, yaw_deg)]，世界坐标。"""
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


def face_frame(n):
    """内法线 n → (rot_deg, 切向 t)。构件 -Y 朝 n，本地 +X = t。"""
    rot = parts.yaw_for_outward(n[0], n[1])
    t = (round(math.cos(math.radians(rot)), 6), round(math.sin(math.radians(rot)), 6))
    return rot, t


def faces_of(room):
    x0, x1, y0, y1 = ROOMS[room]
    # (名, 线上点 a, 线上点 b, 内法线)；南北面全长，东西面两头让出饰面厚
    return [
        ("S", (x0, y0), (x1, y0), (0, 1)),
        ("N", (x0, y1), (x1, y1), (0, -1)),
        ("W", (x0, y0 + FT), (x0, y1 - FT), (1, 0)),
        ("E", (x1, y0 + FT), (x1, y1 - FT), (-1, 0)),
    ]


OPS = {}


def load_openings():
    seen = {}
    for r in ROOMS:
        for o in plan.openings(room_id=r):
            seen[o["id"]] = o
    OPS.update(seen)


def face_ops(a, b, n):
    """落在这面墙上的洞口：[(id, 沿 t 的中心坐标 s, 宽, 高, 窗台, 形状, 原洞口)]，s 从 p0 起算。"""
    rot, t = face_frame(n)
    pa, pb = (a, b) if (b[0] - a[0]) * t[0] + (b[1] - a[1]) * t[1] > 0 else (b, a)
    L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    out = []
    for oid, o in OPS.items():
        cx, cy = o["center"][0], o["center"][1]
        perp = (cx - pa[0]) * n[0] + (cy - pa[1]) * n[1]
        if abs(perp) > 0.45:
            continue
        s = (cx - pa[0]) * t[0] + (cy - pa[1]) * t[1]
        if s < 0 or s > L:
            continue
        shape = o.get("shape") or "rect"
        out.append((oid, s, float(o["width"]), float(o["height"]), float(o.get("sill") or 0.0), shape, o))
    return pa, pb, L, rot, t, sorted(out, key=lambda q: q[1])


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


def P(pa, t, n, s, off=0.0):
    return (pa[0] + t[0] * s + n[0] * off, pa[1] + t[1] * s + n[1] * off)


# ------------------------------------------------------------------ 公共：地面、饰面、吊顶、线脚
def floors():
    for r in ROOMS:
        rr = plan.room(r)
        m = mat.finish(rr["floor_finish"])
        if r == "F1_FOYER":
            m = r5.T["门厅地"]
        elif r == "F1_SUN":
            m = r5.T["陶砖"]
        fl = kit.polygon_floor(rr["polygon"], F, 0.03, mat=m, name="F1C_地面_" + r)
        kit.tag(fl, role="floor", room=r, level="F1", collide=True, label_zh=rr.get("name_zh", r) + "地面")
        if r in ("F1_FOYER", "F1_SUN"):
            x0, x1, y0, y1 = ROOMS[r]
            sx, sy = (x1 - x0, y1 - y0) if r == "F1_FOYER" else (1.0, 1.0)
            me = fl.data
            lay = me.uv_layers.active or me.uv_layers.new(name="UVMap")
            for lp in me.loops:
                co = me.vertices[lp.vertex_index].co
                lay.data[lp.index].uv = ((co.x + fl.location.x - x0) / sx, (co.y + fl.location.y - y0) / sy)


def ceilings():
    for r, (x0, x1, y0, y1) in ROOMS.items():
        poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        c = kit.polygon_floor(poly, C + 0.02, 0.02, mat=M("灰泥_白"), name="F1C_吊顶_" + r)
        kit.tag(c, role="ceiling", room=r, level="F1")


WALL_MAT = {
    "F1_FOYER": "石灰岩_米白", "F1_FOYER_W": "乳胶漆_米白", "F1_FOYER_E": "乳胶漆_米白",
    "F1_LIVING": None, "F1_SUN": "灰泥_白", "F1_WC1_V": "石灰岩_光面", "F1_WC1": "石灰岩_光面",
}


def wall_finishes():
    for r in ROOMS:
        if r == "F1_LIVING":
            m = r5.T["蓝墙"]
        elif r.startswith("F1_FOYER"):
            m = r5.T["暖墙"]
        else:
            m = M(WALL_MAT[r])
        for fn, a, b, n in faces_of(r):
            pa, pb, L, rot, t, ops = face_ops(a, b, n)
            p0 = P(pa, t, n, 0, FT / 2)
            p1 = P(pa, t, n, L, FT / 2)
            opl = [dict(offset=s, width=w, height=h, sill_wall=sl, shape=("arch" if sh == "arch" else "rect"))
                   for (_, s, w, h, sl, sh, _o) in ops]
            o = kit.wall(p0, p1, F, C, FT, opl, mat=m, name="F1C_墙饰面_%s_%s" % (r, fn))
            kit.tag(o, role="wall", room=r, level="F1", x_finish="墙面饰面 0.02")


def crowns_skirtings():
    for r, (x0, x1, y0, y1) in ROOMS.items():
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if r != "F1_FOYER":
            path = [(x0 + FT, y0 + FT, C), (x1 - FT, y0 + FT, C), (x1 - FT, y1 - FT, C), (x0 + FT, y1 - FT, C),
                    (x0 + FT, y0 + FT, C)]
            cr = parts.crown(path, center=(cx, cy), name="F1C_顶角线_" + r, room=r)
            kit.tag(cr, float_ok=True)
        if r in ("F1_LIVING", "F1_WC1", "F1_WC1_V"):
            continue   # 客厅踢脚在护墙板里；卫生间石材墙不另做踢脚
        mname = "白大理石" if r.startswith("F1_FOYER") else None
        for fn, a, b, n in faces_of(r):
            pa, pb, L, rot, t, ops = face_ops(a, b, n)
            for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 0.05):
                q0 = P(pa, t, n, s0, FT)
                q1 = P(pa, t, n, s1, FT)
                kw = dict(center=(cx, cy), name="F1C_踢脚_%s_%s" % (r, fn), room=r)
                if mname:
                    kw["mat_name"] = mname
                sk = parts.skirting([(q0[0], q0[1], F), (q1[0], q1[1], F)], **kw)
                kit.tag(sk, float_ok=True)


def trims():
    """装饰门套 / 石拱券：本块各房间自己那一面。门厅三段用石拱券+石门垛，其余用室内套线。"""
    for r in ROOMS:
        stone = r.startswith("F1_FOYER")
        for fn, a, b, n in faces_of(r):
            pa, pb, L, rot, t, ops = face_ops(a, b, n)
            for (oid, s, w, h, sl, sh, o) in ops:
                p = P(pa, t, n, s, FT)
                z = F + sl
                if stone and sh == "arch":
                    spring = z + h - w / 2
                    pq = P(pa, t, n, s, FT + 0.06)     # 拱环占本地 y 0..depth（往墙里），原点挪到饰面外 0.06
                    ar = parts.stone_arch(w, 0.3, 0.06, loc=(pq[0], pq[1], spring), rot_deg=rot,
                                          name="F1C_拱券_%s_%s" % (r, oid), room=r)
                    kit.tag(ar, float_ok=True, label_zh="石拱券")
                    jb = []
                    for sg in (-1, 1):
                        q = P(pa, t, n, s + sg * (w / 2 + 0.15), FT + 0.03)
                        jb.append((q[0], q[1], F + (spring - F) / 2, 0.3, 0.06, spring - F, rot))
                    j = cuboids("F1C_拱垛石_%s_%s" % (r, oid), jb, M("石灰岩_光面"))
                    kit.tag(j, role="trim", room=r, float_ok=True, label_zh="拱券墙垛")
                else:
                    cs = parts.casing(w, h, arch=(sh == "arch"), wall_t=0.24, both_sides=False,
                                      loc=(p[0], p[1], z), rot_deg=rot, name="F1C_门窗套_%s_%s" % (r, oid), room=r)
                    kit.tag(cs, float_ok=True)
                    if sl > 0.3:   # 窗台板
                        q = P(pa, t, n, s, FT + 0.06)
                        sb = kit.beveled_box((w + 0.16, 0.14, 0.035), (q[0], q[1], z - 0.035), rot, M("白大理石"),
                                             "F1C_窗台板_%s" % oid, anchor="bottom", width=0.006)
                        kit.tag(sb, role="trim", room=r, float_ok=True)


def curtains(r, oid, w, h, sl, pa, t, n, s, rot, salon=False):
    """一对落地窗帘 + 黄铜帘杆。salon=True（客厅）：香槟金丝绒厚帘 + 整幅白纱帘。"""
    if salon:
        top = min(F + sl + h + 0.25, C - 0.12)
        vs, fs = [], []
        nx = 10
        ww = w * 0.24 + 0.12
        for sg in (-1, 1):
            base = len(vs)
            sc0 = s + sg * (w / 2 + 0.12 - ww / 2)
            for i in range(nx + 1):
                u = i / nx
                pt = P(pa, t, n, sc0 - ww / 2 + ww * u, FT + 0.08 + 0.028 * math.sin(u * math.pi * 7))
                vs.append((pt[0], pt[1], F + 0.02))
                vs.append((pt[0], pt[1], top - 0.03))
            for i in range(nx):
                fs.append((base + 2 * i, base + 2 * i + 2, base + 2 * i + 3, base + 2 * i + 1))
        sh_ = mk_mesh("F1C_纱帘_" + oid, vs, fs, SHEER)
        kit.tag(sh_, role="wall_mounted", room=r, float_ok=True, label_zh="白纱帘")
    top = F + sl + h + 0.18
    if top > C - 0.12:
        top = C - 0.12
    off = FT + 0.13
    q = P(pa, t, n, s, off)
    rod = kit.cylinder(0.014, w + 1.3, (q[0] - t[0] * (w / 2 + 0.65), q[1] - t[1] * (w / 2 + 0.65), top),
                       (0, 90, rot), M("黄铜_拉丝"), "F1C_帘杆_" + oid, segments=10)
    kit.tag(rod, role="wall_mounted", room=r, float_ok=True)
    pw = 0.78 if salon else 0.62
    for sg in (-1, 1):
        sc = s + sg * (w / 2 + pw / 2 - 0.02)
        vs, fs = [], []
        nx = 17 if salon else 13
        zs = (F + 0.015, F + 0.55, F + 1.05, F + 1.5, top - 0.03) if salon else (F + 0.015, top - 0.03)
        ks = (0.86, 0.66, 0.40, 0.66, 1.0) if salon else (1.0, 1.0)        # 1.05 m 处用绑带收腰
        for i in range(nx + 1):
            u = i / nx
            wave = (0.06 if salon else 0.045) * math.sin(u * math.pi * (8 if salon else 6))
            for zz, k in zip(zs, ks):
                edge = sc + sg * pw / 2                                     # 收腰时向外墙一侧靠
                ss = edge + ((sc - pw / 2 + pw * u) - edge) * k
                pt = P(pa, t, n, ss, off + wave * (0.5 + 0.5 * k))
                vs.append((pt[0], pt[1], zz))
        m_ = len(zs)
        for i in range(nx):
            for j in range(m_ - 1):
                a = i * m_ + j
                fs.append((a, a + m_, a + m_ + 1, a + 1))
        cu = mk_mesh("F1C_窗帘_%s_%d" % (oid, sg), vs, fs, DRAPE if salon else r5.T["亚麻米"])
        for p_ in cu.data.polygons:
            p_.use_smooth = True
        kit.tag(cu, role="wall_mounted", room=r, float_ok=True, label_zh="丝绒厚窗帘" if salon else "亚麻窗帘")
        if salon:
            tb = P(pa, t, n, sc + sg * pw * 0.3, off + 0.02)
            tie = kit.box((pw * 0.42, 0.11, 0.05), (tb[0], tb[1], F + 1.05), rot, r5.T["金"], "F1C_帘绑带")
            kit.tag(tie, role="wall_mounted", room=r, float_ok=True)


# ------------------------------------------------------------------ 灯
def crystal_mesh():
    r, h = 0.018, 0.045
    vs = [(0, 0, 0), (0, 0, -h * 2), (r, 0, -h), (-r, 0, -h), (0, r, -h), (0, -r, -h)]
    fs = [(0, 2, 4), (0, 4, 3), (0, 3, 5), (0, 5, 2), (1, 4, 2), (1, 3, 4), (1, 5, 3), (1, 2, 5)]
    o = mk_mesh("F1C_水晶坠", vs, fs, M("玻璃_清"))
    o.location = (0, 0, -50)
    return o


CRYSTAL = None
BULB = None


def chandelier(x, y, r, room, drop=0.9, arms=8, power=60, name="水晶吊灯", tiers=1):
    """法式水晶吊灯：吊杆、灯盘、S 形灯臂、蜡烛灯头、水晶坠；tiers=2 时上面再加一层小灯圈，下层灯臂之间挂水晶垂链。"""
    if tiers >= 2:
        return chandelier2(x, y, r, room, drop, arms, power, name)
    global CRYSTAL, BULB
    if CRYSTAL is None:
        CRYSTAL = crystal_mesh()
        BULB = kit.lathe([(0, 0), (0.012, 0.008), (0.016, 0.03), (0.01, 0.05), (0, 0.065)], 10, (0, 0, -50), None,
                         M("灯泡_暖白"), "F1C_烛泡")
    zt = C
    zr = C - drop          # 灯圈高度
    objs = []
    objs.append(kit.lathe([(0, 0), (0.09, 0), (0.08, -0.05), (0.015, -0.07), (0, -0.07)], 24, (x, y, zt), None,
                          M("金属_金色_亮"), "F1C_灯_吊盘"))
    objs.append(kit.cylinder(0.01, drop - 0.3, (x, y, zr + 0.3), None, M("金属_金色_亮"), "F1C_灯_吊杆", segments=8))
    prof = [(0, 0), (0.05, 0.0), (0.07, 0.06), (0.03, 0.12), (0.06, 0.2), (0.03, 0.3), (0, 0.3)]
    objs.append(kit.lathe(prof, 20, (x, y, zr - 0.12), None, M("金属_金色_亮"), "F1C_灯_灯柱"))
    rr = 0.012
    tor = [(r + rr * math.cos(a), rr * math.sin(a)) for a in [i * math.pi / 4 for i in range(9)]]
    objs.append(kit.lathe(tor, 40, (x, y, zr), None, M("金属_金色_亮"), "F1C_灯_灯圈"))
    gm = M("金属_金色_亮")
    sec = [(0.006 * math.cos(q), 0.006 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    objs.append(kit.cylinder(0.008, 0.13, (x, y, zr - 0.235), None, gm, "F1C_灯_下杆", segments=12))
    for zz_, rr_, k_ in ((zr, r, 8), (zr - 0.125, r * 0.6, 6), (zr - 0.215, r * 0.3, 4)):
        if rr_ < r:
            objs.append(kit.lathe([(rr_ + 0.005 * math.cos(i * math.pi / 4), 0.005 * math.sin(i * math.pi / 4))
                                   for i in range(9)], 40, (x, y, zz_), None, gm, "F1C_灯_内圈"))
        for i in range(k_):
            c_, s_ = math.cos(2 * math.pi * i / k_), math.sin(2 * math.pi * i / k_)
            objs.append(kit.sweep([(x, y, zz_ + 0.02), (x + 0.45 * rr_ * c_, y + 0.45 * rr_ * s_, zz_ - 0.025),
                                   (x + 0.75 * rr_ * c_, y + 0.75 * rr_ * s_, zz_ - 0.018),
                                   (x + rr_ * c_, y + rr_ * s_, zz_)], sec, mat=gm, name="F1C_灯_臂"))
    for i in range(arms):
        a = 2 * math.pi * i / arms
        px, py = x + r * math.cos(a), y + r * math.sin(a)
        objs.append(kit.cylinder(0.022, 0.03, (px, py, zr + 0.01), None, M("金属_金色_亮"), "F1C_灯_托盘", segments=10,
                                 r_top=0.03))
        objs.append(kit.cylinder(0.012, 0.09, (px, py, zr + 0.04), None, M("灯罩_暖白"), "F1C_灯_蜡烛", segments=8))
    body = join(objs, "F1C_%s_%s" % (name, room))
    kit.tag(body, role="hanging", room=room, float_ok=True, label_zh=name, clickable=True)
    for i in range(arms):
        a = 2 * math.pi * i / arms
        b = kit.dup(BULB, (x + r * math.cos(a), y + r * math.sin(a), zr + 0.13))
        kit.tag(b, role="light", float_ok=True)
    nc = int(max(12, r * 60))
    for ring_r, zz, k in ((r + 0.02, zr - 0.01, nc), (r * 0.6, zr - 0.13, int(nc * 0.7)), (r * 0.3, zr - 0.22, 8)):
        for i in range(k):
            a = 2 * math.pi * (i + 0.5) / k
            cdup = kit.dup(CRYSTAL, (x + ring_r * math.cos(a), y + ring_r * math.sin(a), zz))
            kit.tag(cdup, role="hanging", float_ok=True)
    kit.light("point", (x, y, zr + 0.08), power, 2700, size=0.15, name="F1C_光_" + name + "_" + room, room=room)


def chandelier2(x, y, r, room, drop, arms, power, name):
    global CRYSTAL, BULB
    if CRYSTAL is None:
        CRYSTAL = crystal_mesh()
        BULB = kit.lathe([(0, 0), (0.012, 0.008), (0.016, 0.03), (0.01, 0.05), (0, 0.065)], 10, (0, 0, -50), None,
                         M("灯泡_暖白"), "F1C_烛泡")
    G = M("金属_金色_亮")
    zr = C - drop
    z2 = zr + 0.34
    r2 = r * 0.55
    a2 = max(4, arms // 2)
    objs = [kit.lathe([(0, 0), (0.11, 0), (0.1, -0.06), (0.02, -0.08), (0, -0.08)], 24, (x, y, C), None, G, "a"),
            kit.cylinder(0.01, C - z2 - 0.2, (x, y, z2 + 0.2), None, G, "b", segments=8)]
    col = [(0, 0), (0.04, 0.0), (0.09, 0.05), (0.05, 0.12), (0.035, 0.22), (0.07, 0.3), (0.04, 0.38), (0.03, 0.5),
           (0.06, 0.56), (0.025, 0.66), (0, 0.66)]
    objs.append(kit.lathe(col, 20, (x, y, zr - 0.2), None, G, "c"))
    objs.append(kit.lathe([(0, 0), (0.06, 0.02), (0.03, 0.1), (0, 0.12)], 16, (x, y, zr - 0.32), None, G, "d"))
    circ = [(0.009 * math.cos(q), 0.009 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    cand = []
    for (rr, zz, k, off) in ((r, zr, arms, 0.0), (r2, z2, a2, math.pi / a2)):
        for i in range(k):
            a = 2 * math.pi * i / k + off
            ca, sa = math.cos(a), math.sin(a)
            path = [(x + 0.06 * ca, y + 0.06 * sa, zz + 0.1), (x + 0.4 * rr * ca, y + 0.4 * rr * sa, zz - 0.08),
                    (x + 0.8 * rr * ca, y + 0.8 * rr * sa, zz - 0.06), (x + rr * ca, y + rr * sa, zz)]
            objs.append(kit.sweep(path, circ, mat=G, name="e"))
            px, py = x + rr * ca, y + rr * sa
            objs.append(kit.cylinder(0.022, 0.03, (px, py, zz + 0.0), None, G, "f", segments=10, r_top=0.032))
            objs.append(kit.cylinder(0.012, 0.1, (px, py, zz + 0.03), None, M("灯罩_暖白"), "g", segments=8))
            cand.append((px, py, zz + 0.13))
    body = join(objs, "F1C_%s_%s" % (name, room))
    kit.tag(body, role="hanging", room=room, float_ok=True, label_zh=name, clickable=True)
    for p in cand:
        kit.tag(kit.dup(BULB, p), role="light", float_ok=True)
    # 水晶：下层灯臂之间的垂链、灯柱周围两圈、底部一串
    for i in range(arms):
        a0 = 2 * math.pi * i / arms
        a1 = 2 * math.pi * (i + 1) / arms
        for k in range(1, 6):
            u = k / 6
            a = a0 + (a1 - a0) * u
            rr = r * (0.93 + 0.07 * math.cos(math.pi * (u - 0.5)))
            zz = zr - 0.03 - 0.12 * math.sin(math.pi * u)
            kit.tag(kit.dup(CRYSTAL, (x + rr * math.cos(a), y + rr * math.sin(a), zz)), role="hanging", float_ok=True)
        kit.tag(kit.dup(CRYSTAL, (x + r * math.cos(a0), y + r * math.sin(a0), zr - 0.02)), role="hanging",
                float_ok=True)
    for ring_r, zz, k in ((r * 0.45, zr - 0.16, 14), (r2 * 0.8, z2 - 0.06, 10), (0.08, zr - 0.3, 6)):
        for i in range(k):
            a = 2 * math.pi * (i + 0.5) / k
            kit.tag(kit.dup(CRYSTAL, (x + ring_r * math.cos(a), y + ring_r * math.sin(a), zz)), role="hanging",
                    float_ok=True)
    for k in range(4):
        kit.tag(kit.dup(CRYSTAL, (x, y, zr - 0.42 - k * 0.09)), role="hanging", float_ok=True)
    kit.light("point", (x, y, zr + 0.1), power, 2700, size=0.2, name="F1C_光_" + name + "_" + room, room=room)
    kit.light("point", (x, y, z2 + 0.1), power * 0.4, 2700, size=0.12, name="F1C_光_" + name + "上层_" + room, room=room)


def flush_light(x, y, room, power=25):
    o = kit.lathe([(0, 0), (0.2, 0), (0.19, -0.04), (0.12, -0.11), (0, -0.12)], 40, (x, y, C), None,
                  M("玻璃_磨砂"), "F1C_吸顶灯_" + room)
    rim = kit.lathe([(0.205, 0.0), (0.205, -0.02), (0.19, -0.02), (0.19, 0)], 40, (x, y, C), None,
                    M("黄铜_拉丝"), "F1C_吸顶灯圈_" + room)
    kit.tag(o, role="light", room=room, float_ok=True, label_zh="吸顶灯")
    kit.tag(rim, role="hanging", room=room, float_ok=True)
    kit.light("point", (x, y, C - 0.2), power, 2900, size=0.12, name="F1C_光_吸顶_" + room, room=room)


def sconce(x, y, z, rot, room, name):
    back = kit.beveled_box((0.1, 0.02, 0.16), (x, y, z), rot, M("黄铜_拉丝"), "F1C_壁灯座_" + name, width=0.004)
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    nx, ny = s, -c           # 本地 -Y 方向的世界向量
    shade = kit.cylinder(0.06, 0.13, (x + nx * 0.11, y + ny * 0.11, z + 0.02), None, M("灯罩_暖白"),
                         "F1C_壁灯罩_" + name, segments=20, r_top=0.045)
    arm = kit.box((0.015, 0.1, 0.015), (x + nx * 0.06, y + ny * 0.06, z), rot, M("黄铜_拉丝"), "F1C_壁灯臂_" + name)
    for o in (back, shade, arm):
        kit.tag(o, role="wall_mounted", room=room, float_ok=True)
    kit.light("point", (x + nx * 0.11, y + ny * 0.11, z + 0.08), 8, 2700, size=0.05, name="F1C_光_壁灯_" + name,
              room=room)


# ------------------------------------------------------------------ 门厅三段
def _lift_cross_beams(o):
    """井字梁两个方向的底面原来同高（会闪）：沿 X 走的那一向整根梁底抬 2 mm。"""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    seen, n = set(), 0
    for v0 in bm.verts:
        if v0.index in seen:
            continue
        seen.add(v0.index)
        isle, todo = [v0], [v0]
        while todo:
            v = todo.pop()
            for e in v.link_edges:
                q = e.other_vert(v)
                if q.index not in seen:
                    seen.add(q.index)
                    isle.append(q)
                    todo.append(q)
        lo = [min(v.co[i] for v in isle) for i in range(3)]
        hi = [max(v.co[i] for v in isle) for i in range(3)]
        if hi[0] - lo[0] > 8.0 and hi[1] - lo[1] < 0.4 and hi[2] - lo[2] > 0.1:
            for v in isle:
                if v.co.z < lo[2] + 0.009:
                    v.co.z += 0.002
            n += 1
    bm.to_mesh(o.data)
    bm.free()
    kit.log("藻井：抬了 %d 根横梁的底" % n)


def foyer():
    r = "F1_FOYER"
    # 地面中心拼花：整幅大理石拼花在地面贴图里，这里是嵌在石面上的铜圈、铜星和白心
    cx, cy = 0.0, 2.6
    ring = kit.extrude_polygon(plan.circle_polygon((cx, cy), 1.632, 72), F, F + 0.0015, r5.T["黄铜"],
                               "F1C_门厅拼花圆环", holes=[plan.circle_polygon((cx, cy), 1.608, 72)])
    star = []
    for i in range(32):
        a = math.pi / 2 + i * math.pi / 16
        rr = (0.17 if i % 4 == 0 else 0.11) if i % 2 == 0 else 0.05
        star.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    st = kit.extrude_polygon(star, F, F + 0.0015, r5.T["黄铜"], "F1C_门厅拼花星")
    dot = kit.extrude_polygon(plan.circle_polygon((cx, cy), 0.045, 24), F + 0.0005, F + 0.0022, M("白大理石"),
                              "F1C_门厅拼花心")
    for o in (ring, st, dot):
        kit.tag(o, role="floor", room=r, label_zh="大理石拼花")
    # 方格藻井（石膏）
    cf = parts.coffered_ceiling(8.36, 4.56, 1.39, 0.2, 0.18, loc=(0, 2.6, C), name="F1C_门厅藻井", room=r,
                                mat_name="灰泥_白")
    kit.tag(cf, float_ok=True)
    _lift_cross_beams(cf)
    # 正门两侧壁柱
    for sx in (-1.75, 1.75):
        pl = parts.pilaster(C - F, 0.42, 0.1, loc=(sx, 0.3 + FT, F), rot_deg=180, name="F1C_门厅壁柱", room=r)
        kit.tag(pl, float_ok=True)
    chandelier(0.0, 2.6, 0.46, r, drop=1.0, arms=10, power=45, name="门厅水晶小吊灯")
    # 西侧：玄关桌 + 镜 + 花；东侧：巴洛克椅 + 小圆几 + 盆栽
    kit.place("classic_console_01", (-2.75, 0.3 + FT + 0.3, F), 180, label_zh="玄关桌", room=r, clickable=True,
              collide=True)
    mirror(-2.75, 0.3 + FT, F + 1.25, 0.9, 1.15, 180, r, "玄关镜")
    vase_flowers(-2.75, 0.62, F + 0.949, r, "玄关花")
    kit.place("chair_baroque", (2.75, 0.75, F), 180, label_zh="换鞋椅", room=r, clickable=True, collide=True)
    kit.place("rf_calathea", (3.75, 0.7, F), 0, label_zh="竹芋", room=r)
    for x in (-2.75, 2.75):
        sconce(x - 0.9 if x < 0 else x + 0.0, 0.3 + FT + 0.01, F + 2.3, 180, r, "门厅%+.1f" % x)
    # 第 5 版：花桌大瓶鲜花（西北）、衣帽架挂全家外套和小雨衣（东北）、伞桶、护墙裙、两幅画
    r5.foyer_flower_table(-2.92, 3.62, r)
    spawn = bpy.data.objects.new("F1C_出生点", None)          # 门厅正中 4×4 米空地：小人在这里出生、集合
    ROOT_COLL.objects.link(spawn)
    spawn.location = (0.0, 2.6, F)
    kit.tag(spawn, room=r, label_zh="小人出生点", x_spawn=1, x_size=4, float_ok=True)
    r5.hall_stand(3.13, 4.9 - FT, r)
    r5.umbrella_stand(2.17, 0.58, r)
    x0, x1, y0, y1 = ROOMS[r]
    dado, rail = [], []
    for fn, a, b, n in faces_of(r):
        pa, pb, L, rot, t, ops = face_ops(a, b, n)
        extra = []
        if fn == "S":
            extra = [((px - 0.23 - pa[0]) * t[0], (px + 0.23 - pa[0]) * t[0]) for px in (-1.75, 1.75)]
            extra = [(min(q), max(q)) for q in extra]
        for s0, s1 in free_intervals(L, ops, 0.31, cond=lambda q: q[4] < 1.0, extra=extra):
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.009)
            dado.append((q[0], q[1], F + 0.535, s1 - s0, 0.018, 0.83, rot))
            q = P(pa, t, n, (s0 + s1) / 2, FT + 0.022)
            rail.append((q[0], q[1], F + 0.97, s1 - s0, 0.044, 0.04, rot))
    for nm_, bx_, m_ in (("F1C_门厅护墙裙", dado, M("白大理石")), ("F1C_门厅护墙裙压线", rail, r5.T["金"])):
        o = cuboids(nm_, bx_, m_)
        kit.tag(o, role="trim", room=r, float_ok=True, label_zh="大理石护墙裙")
    r5.wall_frames(-4.05, -2.2, y1 - FT, -1, F + 1.12, F + 3.75, r, r5.T["金"], "F1C_门厅线框西北", sw=0.03)
    for xa, xb, tag_ in ((-4.05, -2.12, "西南"), (2.12, 4.05, "东南")):
        r5.wall_frames(xa, xb, y0 + FT, 1, F + 2.75, F + 3.75, r, r5.T["金"], "F1C_门厅线框" + tag_, sw=0.03)
    r5.painting(-3.12, y1 - FT, -1, F + 2.6, 1.25, 0.86, 0, r, "城堡风景画")
    r5.painting(2.78, y0 + FT, 1, F + 1.82, 0.9, 0.66, 1, r, "天鹅湖风景画")


def mirror(x, y_face, z0, w, h, rot, room, name):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    nx, ny = s, -c
    fr = kit.beveled_box((w, 0.05, h), (x + nx * 0.025, y_face + ny * 0.025, z0), rot, M("金属_金色"),
                         "F1C_镜框_" + name, anchor="bottom", width=0.012)
    gl = kit.box((w - 0.14, 0.006, h - 0.14), (x + nx * 0.053, y_face + ny * 0.053, z0 + 0.07), rot, M("镜面"),
                 "F1C_镜面_" + name, anchor="bottom")
    for o in (fr, gl):
        kit.tag(o, role="wall_mounted", room=room, float_ok=True, label_zh=name)
    return fr


def mirror_x(x_face, y, z0, w, h, nxs, room, name):
    rot = parts.yaw_for_outward(nxs, 0)
    fr = kit.beveled_box((w, 0.05, h), (x_face + nxs * 0.025, y, z0), rot, M("金属_金色"), "F1C_镜框_" + name,
                         anchor="bottom", width=0.012)
    gl = kit.box((w - 0.14, 0.006, h - 0.14), (x_face + nxs * 0.053, y, z0 + 0.07), rot, M("镜面"),
                 "F1C_镜面_" + name, anchor="bottom")
    for o in (fr, gl):
        kit.tag(o, role="wall_mounted", room=room, float_ok=True, label_zh=name)


def _vase_profile():
    """白瓷花瓶：圆底角、圆肚、收颈、翻圆口；相邻两段折角不超过 10°。"""
    P = [(0.0, 0.0), (0.03, 0.0)]
    for i in range(9):
        t = math.radians(-90 + 55 * i / 8)
        P.append((0.05 + 0.02 * math.cos(t), 0.02 + 0.02 * math.sin(t)))
    K = [(0.0550, -0.0060), P[-1], (0.092, 0.040), (0.109, 0.079), (0.113, 0.118), (0.106, 0.158), (0.091, 0.198),
         (0.076, 0.230), (0.069, 0.258), (0.070, 0.283), (0.076, 0.299), (0.081, 0.310)]
    for i in range(1, len(K) - 2):
        p0, p1, p2, p3 = K[i - 1], K[i], K[i + 1], K[i + 2]
        for k in range(1, 7):
            t = k / 6
            P.append(tuple(0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                  + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    h0 = math.atan2(P[-1][1] - P[-2][1], P[-1][0] - P[-2][0])
    h1, R = math.radians(262), 0.0048
    cx, cy = P[-1][0] + R * math.cos(h0 + math.pi / 2), P[-1][1] + R * math.sin(h0 + math.pi / 2)
    for i in range(1, 25):
        h = h0 + (h1 - h0) * i / 24
        P.append((cx + R * math.cos(h - math.pi / 2), cy + R * math.sin(h - math.pi / 2)))
    P.append((P[-1][0] - 0.004, P[-1][1] - 0.028))
    return P


def vase_flowers(x, y, z, room, name, scale=0.32):
    v = kit.lathe(_vase_profile(), 48, (x, y, z), None, r5.T["瓷"], "F1C_花瓶_" + name)
    kit.tag(v, room=room, label_zh="花瓶")
    fl = kit.place("shrub_hydrangea", (x, y, z + 0.22), 0, scale=scale, label_zh="绣球插花", room=room)
    kit.tag(fl, float_ok=True)
    r5.prop([v], [fl], room=room, label_zh="花瓶", x_grab=True)


def wardrobe(x0, x1, y_back, room, side):
    """嵌墙衣柜（到顶）：奶白漆柜体，下柜 4 门 + 上柜 4 门，凸镶板、黄铜圆把手；柜前沿朝南（-Y）。"""
    d = 0.56
    w = x1 - x0
    xc = (x0 + x1) / 2
    yf = y_back - d
    H = C - F - 0.02
    cn = "F1C_衣柜_柜体_" + side
    ym = y_back - d / 2
    ps = [kit.box((w, d, 0.118), (xc, ym, F), None, CREAM, cn, anchor="bottom")]
    for sx_, sy_, sz_, px_, py_, pz_ in (
            (w, 0.02, H - 0.118, xc, y_back - 0.01, F + 0.118),
            (0.022, d - 0.02, H - 0.118, x0 + 0.011, ym - 0.01, F + 0.118),
            (0.022, d - 0.02, H - 0.118, x1 - 0.011, ym - 0.01, F + 0.118),
            (w - 0.044, d - 0.02, 0.03, xc, ym - 0.01, F + H - 0.03),
            (w - 0.044, d - 0.02, 0.026, xc, ym - 0.01, F + 2.417),
            (0.022, d - 0.04, 2.30, xc, ym, F + 0.118),
            ((w - 0.066) / 2, d - 0.05, 0.022, xc + w / 4, ym, F + 0.66),
            ((w - 0.066) / 2, d - 0.05, 0.022, xc + w / 4, ym, F + 1.20),
            ((w - 0.066) / 2, d - 0.05, 0.022, xc + w / 4, ym, F + 1.78),
            ((w - 0.066) / 2, d - 0.05, 0.022, xc - w / 4, ym, F + 2.02),
            (w - 0.044, d - 0.05, 0.022, xc, ym, F + 3.38)):
        ps.append(kit.box((sx_, sy_, sz_), (px_, py_, pz_), None, CREAM, "板", anchor="bottom"))
    ps.append(kit.cylinder(0.014, (w - 0.066) / 2, (x0 + 0.022, ym, F + 1.86), (0, 90, 0), M("黄铜_拉丝"), "杆",
                           segments=20))
    car = join(ps, cn)
    kit.tag(car, room=room, label_zh="嵌墙衣柜", clickable=True, collide=True)
    plinth = kit.box((w - 0.02, 0.04, 0.1), (xc, yf - 0.0, F), None, M("胡桃木_深"), "F1C_衣柜_踢脚_" + side,
                     anchor="bottom")
    kit.tag(plinth, room=room)
    n = 4
    dw = (w - 0.06) / n
    tiers = [(F + 0.12, 2.3), (F + 0.12 + 2.32, H - 2.46)]
    num = 0 if side == "西" else 8
    for (zb, h) in tiers:
        for i in range(n):
            x = x0 + 0.03 + dw * (i + 0.5)
            num += 1
            nm = "F1C_衣柜门_%02d" % num
            left = i % 2 == 0                      # 合页在西边、把手在东边；两两对开
            pan = kit.beveled_box((dw - 0.008, 0.024, h - 0.008), (x, yf - 0.012, zb), None, CREAM, nm,
                                  anchor="bottom", width=0.004)
            core = kit.beveled_box((dw - 0.17, 0.012, h - 0.22), (x, yf - 0.03, zb + 0.11), None, CREAM, "F1C_门芯",
                                   anchor="bottom", width=0.01)
            kz = zb + (1.05 if h > 2 else 0.18)
            kx = x + (dw / 2 - 0.08) * (1 if left else -1)
            knob = kit.cylinder(0.016, 0.03, (kx, yf - 0.024, kz), (90, 0, 0), M("黄铜_拉丝"), "F1C_门钮", segments=24)
            door = join([pan, core, knob], nm)
            # 原点挪到合页边的底（门最前沿那条线上，开 90° 时两扇不打架）
            hinge = Vector((x - (dw - 0.008) / 2 if left else x + (dw - 0.008) / 2, yf - 0.036, zb))
            door.data.transform(Matrix.Translation(door.location - hinge))
            door.location = hinge
            kit.tag(door, room=room, label_zh="衣柜门", role="door", anim="door", clickable=True, float_ok=True,
                    x_open_deg=-90 if left else 90, x_hinge_axis="z")
    cr = kit.beveled_box((w, 0.06, 0.06), (xc, yf - 0.01, C - 0.07), None, CREAM, "F1C_衣柜顶线_" + side,
                         anchor="bottom", width=0.01)
    kit.tag(cr, room=room, float_ok=True)


def shoe_bench(xc, y_back, room, side):
    """窗下换鞋凳：白漆框 + 浅蓝亚麻坐垫 + 下层鞋架和几双鞋。"""
    w, d = 1.45, 0.42
    y = y_back + d / 2
    parts_ = []
    parts_.append(kit.beveled_box((w, d, 0.04), (xc, y, F + 0.38), None, CREAM, "F1C_换鞋凳_面", anchor="bottom",
                                  width=0.006))
    for sx in (-1, 1):
        parts_.append(kit.beveled_box((0.04, d, 0.38), (xc + sx * (w / 2 - 0.02), y, F), None, CREAM,
                                      "F1C_换鞋凳_侧", anchor="bottom", width=0.004))
    parts_.append(kit.box((w - 0.08, d - 0.04, 0.02), (xc, y, F + 0.1), None, CREAM, "F1C_换鞋凳_鞋架",
                          anchor="bottom"))
    bench = join(parts_, "F1C_换鞋凳_" + side)
    kit.tag(bench, room=room, label_zh="换鞋凳", clickable=True, collide=True)
    cu = kit.beveled_box((w - 0.06, d - 0.04, 0.07), (xc, y, F + 0.42), None, M("亚麻布_浅蓝"), "F1C_换鞋凳_坐垫_" + side,
                         anchor="bottom", width=0.025, segments=3)
    r5.prop([cu], room=room, label_zh="换鞋凳坐垫", x_sit=True, x_bounce=True, collide=True)
    for i, dx in enumerate((-0.45, 0.0, 0.45)):
        for sx in (-0.06, 0.06):
            sh = kit.beveled_box((0.09, 0.26, 0.07), (xc + dx + sx, y + 0.02, F + 0.12),
                                 None, M("皮革_棕") if i != 1 else M("塑料_粉"), "F1C_鞋", anchor="bottom", width=0.02)
            kit.tag(sh, room=room, float_ok=True)
    # 墙上挂钩条
    return bench


def safety_gate(xg, y0, y1, room):
    """西墙 3.0 m 拱门处 0.9 m 矮栅门：两根门柱 + 两扇对开门扇（竖杆间距 8 cm，净缝 5.8 cm；离地 8 cm）。
    门扇单独成对象、原点在铰链轴上（anim=gate，绕本地 Z 转），网页可开合。"""
    posts = cuboids("F1C_矮栅门_门柱", [(xg, y0 + 0.03, F + 0.475, 0.06, 0.06, 0.95, 0),
                                       (xg, y1 - 0.03, F + 0.475, 0.06, 0.06, 0.95, 0)], M("漆_白_半光"))
    kit.tag(posts, room=room, label_zh="矮栅门门柱", collide=True)
    L = (y1 - y0 - 0.12) / 2 - 0.005
    for k, (hy, yaw) in enumerate(((y0 + 0.06, 90), (y1 - 0.06, -90))):
        bx = [(L / 2, 0, 0.1, L, 0.035, 0.04, 0), (L / 2, 0, 0.87, L, 0.035, 0.06, 0),
              (0.02, 0, 0.485, 0.04, 0.035, 0.81, 0), (L - 0.02, 0, 0.485, 0.04, 0.035, 0.81, 0)]
        nb = int((L - 0.08) / 0.08)
        sp = (L - 0.04) / (nb + 1)
        for i in range(nb):
            bx.append((0.04 + sp * (i + 1) - 0.0, 0, 0.485, 0.022, 0.022, 0.74, 0))
        leaf = cuboids("F1C_矮栅门_门扇%d" % (k + 1), bx, M("漆_白_半光"))
        if k == 0:
            first = leaf
        # 网格在本地（铰链轴原点）：mk_mesh 建在世界原点，直接设位置和转角
        leaf.location = (xg, hy, F)
        leaf.rotation_euler = (0, 0, math.radians(yaw))
        kit.uv_world_box(leaf)
        kit.tag(leaf, room=room, label_zh="防幼儿矮栅门", anim="gate", x_hinge_axis="z", clickable=True, collide=True,
                float_ok=True, x_note="高 0.9 m，竖杆净缝 5.8 cm，离地 8 cm；双开，带上锁扣")
    latch = kit.box((0.05, 0.06, 0.08), (xg, (y0 + y1) / 2, F + 0.8), None, M("黄铜_拉丝"), "F1C_矮栅门_锁扣")
    kit.tag(latch, room=room, float_ok=True)
    r5.adopt(first, [latch])


def foyer_wings():
    for room, side, xs in (("F1_FOYER_W", "西", -1), ("F1_FOYER_E", "东", 1)):
        x0, x1, y0, y1 = ROOMS[room]
        wardrobe(x0 + FT, x1 - FT, y1 - FT, room, side)
        shoe_bench(xs * 5.5, y0 + FT, room, side)
        flush_light((x0 + x1) / 2, 2.4, room, 25)
        # 窗下靠墙的矮鞋柜
        xc = (x0 + 0.33) if xs < 0 else (x1 - 0.33)
        sc = kit.beveled_box((0.5, 0.34, 0.95), (xc, y0 + FT + 0.37, F), None, CREAM,
                             "F1C_鞋柜_" + side, anchor="bottom", width=0.006)
        kit.tag(sc, room=room, label_zh="鞋柜", collide=True)
        # 挂钩条（窗另一侧墙面）
        hx = (x1 - 0.2) if xs < 0 else (x0 + 0.2)
        rail = kit.beveled_box((0.24, 0.02, 0.1), (hx, y0 + FT + 0.01, F + 1.65), None, M("胡桃木_深"),
                               "F1C_挂钩板_" + side, anchor="bottom", width=0.004)
        kit.tag(rail, room=room, float_ok=True, role="wall_mounted")
        for dx in (-0.06, 0.06):
            hk = kit.cylinder(0.008, 0.07, (hx + dx, y0 + FT + 0.02, F + 1.7), (-90, 0, 0), M("黄铜_拉丝"), "F1C_挂钩")
            kit.tag(hk, float_ok=True, role="wall_mounted")
        # 外窗窗帘
        for fn, a, b, n in faces_of(room):
            if fn != "S":
                continue
            pa, pb, L, rot, t, ops = face_ops(a, b, n)
            for (oid, s, w, h, sl, sh, o) in ops:
                if o["kind"] == "window":
                    curtains(room, oid, w, h, sl, pa, t, n, s, rot)
    x0, x1, y0, y1 = ROOMS["F1_FOYER_W"]
    safety_gate(x0 + FT + 0.05, 1.0, 4.0, "F1_FOYER_W")


# ------------------------------------------------------------------ 客厅
def living_walls():
    r = "F1_LIVING"
    fire = (4.75, 1.0)      # 壁炉中心 x、半宽（南墙，护墙板让开）
    for fn, a, b, n in faces_of(r):
        pa, pb, L, rot, t, ops = face_ops(a, b, n)
        extra = []
        if fn == "S":
            s_f = (fire[0] - pa[0]) * t[0]
            extra = [(s_f - 1.05, s_f + 1.05)]
        for s0, s1 in free_intervals(L, ops, 0.12, cond=lambda q: q[4] < 0.95, extra=extra):
            q = P(pa, t, n, s0, FT)
            ws = parts.wainscot(s1 - s0, 0.95, panel_w=0.62, loc=(q[0], q[1], F), rot_deg=rot,
                                name="F1C_护墙板_%s" % fn, room=r)
            kit.tag(ws, float_ok=True, label_zh="浅灰蓝护墙板")
        # 上部镶板框
        bx = []
        ext2 = []
        if fn == "S":
            ext2 = [(s_f - 0.85, s_f + 0.85)]
        for s0, s1 in free_intervals(L, ops, 0.14, extra=ext2):
            Lf = s1 - s0
            if Lf < 0.5:
                continue
            k = max(1, int(round(Lf / 1.35)))
            g = 0.22
            pw = (Lf - g * (k + 1)) / k
            if pw < 0.3:
                continue
            for i in range(k):
                c0 = s0 + g + i * (pw + g)
                zb, zt = F + 1.3, C - 0.42
                sw = 0.045
                for (sa, sb_, za, zb2) in ((c0, c0 + pw, zb, zb + sw), (c0, c0 + pw, zt - sw, zt),
                                           (c0, c0 + sw, zb, zt), (c0 + pw - sw, c0 + pw, zb, zt)):
                    q = P(pa, t, n, (sa + sb_) / 2, FT + 0.009)
                    bx.append((q[0], q[1], (za + zb2) / 2, sb_ - sa, 0.018, zb2 - za, rot))
        if bx:
            o = cuboids("F1C_镶板框_%s" % fn, bx, WOODW)
            kit.tag(o, role="trim", room=r, float_ok=True, label_zh="护墙镶板线")
        # 外窗、落地门窗帘
        if fn == "N":
            for (oid, s, w, h, sl, sh, o) in ops:
                curtains(r, oid, w, h, sl, pa, t, n, s, rot, salon=True)
    # 护墙板换成浅灰蓝漆（护墙板网格只在客厅用）
    done = set()
    for o in kit._objs(ROOT_COLL):
        if o.type == "MESH" and o.name.startswith("F1C_护墙板") and o.data.name not in done:
            done.add(o.data.name)
            for i, m in enumerate(o.data.materials):
                if m and (m.name.startswith("漆_白") or "白" in m.name):
                    o.data.materials[i] = BLUE


def fireplace(xc, ys, room):
    """白色大理石电壁炉（路易十五式简化）：炉床、两侧炉腿、炉额、壁炉台；炉膛黑色，电火焰发光条和木柴；上方金框镜。"""
    W = M("白大理石")
    ps = []
    ps.append(kit.beveled_box((2.0, 0.5, 0.04), (xc, ys + 0.25, F), None, W, "a", anchor="bottom", width=0.008))
    for sx in (-1, 1):
        ps.append(kit.beveled_box((0.26, 0.32, 1.0), (xc + sx * 0.72, ys + 0.16, F + 0.04), None, W, "b",
                                  anchor="bottom", width=0.012))
        ps.append(kit.beveled_box((0.32, 0.36, 0.08), (xc + sx * 0.72, ys + 0.18, F + 0.04), None, W, "b2",
                                  anchor="bottom", width=0.01))
    ps.append(kit.beveled_box((1.7, 0.3, 0.24), (xc, ys + 0.15, F + 1.04), None, W, "c", anchor="bottom", width=0.012))
    ps.append(kit.beveled_box((1.98, 0.4, 0.06), (xc, ys + 0.2, F + 1.28), None, W, "d", anchor="bottom", width=0.015))
    ps.append(kit.beveled_box((0.5, 0.05, 0.12), (xc, ys + 0.31, F + 1.1), None, W, "e", anchor="bottom", width=0.02))
    body = join(ps, "F1C_白色大理石电壁炉")
    kit.tag(body, room=room, label_zh="白色大理石电壁炉", clickable=True, collide=True)
    box_ = cuboids("F1C_壁炉炉膛", [(xc, ys + 0.02, F + 0.54, 1.18, 0.04, 1.0, 0),
                                  (xc - 0.6, ys + 0.15, F + 0.54, 0.04, 0.26, 1.0, 0),
                                  (xc + 0.6, ys + 0.15, F + 0.54, 0.04, 0.26, 1.0, 0),
                                  (xc, ys + 0.15, F + 1.03, 1.18, 0.26, 0.02, 0)], M("铸铁_黑"))
    kit.tag(box_, room=room, float_ok=True)
    b = r5.mark()
    r5.fire(xc, ys, room)
    flames = [o for o in r5.made(b) if o.name.startswith(("F1C_电壁炉火苗", "F1C_电壁炉火床"))]
    gl = kit.box((1.12, 0.008, 0.96), (xc, ys + 0.3, F + 0.05), None, M("玻璃_清"), "F1C_电壁炉玻璃",
                 anchor="bottom")
    kit.tag(gl, room=room, role="glass")
    b = r5.mark()
    kit.light("point", (xc, ys + 0.06, F + 0.3), 12, 1800, size=0.05, name="F1C_光_壁炉火", room=room)
    r5.switch("F1C_壁炉火_开关", flames + r5.made(b), (xc, ys + 0.17, F + 0.04), room, "壁炉火（开关）", "fire")
    mirror(xc, ys, F + 1.42, 1.3, 1.55, 180, room, "壁炉镜")
    for sx in (-1, 1):
        cs = kit.lathe([(0, 0), (0.06, 0), (0.05, 0.02), (0.015, 0.05), (0.012, 0.2), (0.03, 0.22), (0.01, 0.24),
                        (0.01, 0.32), (0, 0.32)], 16, (xc + sx * 0.78, ys + 0.2, F + 1.34), None, M("黄铜_拉丝"),
                       "F1C_壁炉台烛台")
        kit.tag(cs, room=room)
    vase_flowers(xc + 0.35, ys + 0.22, F + 1.34, room, "壁炉台", scale=0.22)


def living_furniture():
    r = "F1_LIVING"
    ys = 19.1 + FT
    fireplace(4.75, ys, r)
    r5.fire_screen(4.75, ys + 0.92, ys + 0.02, r)          # 离火苗前沿约 0.66 m
    r5.log_basket(7.98, 19.42, r)                     # 离护栏 ≥1.2 m
    LIN, BLU, GLD, ROSE, FLO = r5.T["亚麻米"], r5.T["亚麻蓝"], r5.T["丝绒金"], r5.T["丝绒玫"], r5.T["印花"]
    GRN = r5.T["丝绒绿"]

    def pil(sx, sy, rot, D, px, m, size=0.44, back=0.31, roll=0.0, z=0.50):
        q = TR(sx, sy, rot)(px, D / 2 - back)
        r5.pillow(q[0], q[1], F + z, rot, size, m, r, tilt=-18, roll=roll)

    def thr(sx, sy, rot, L, D, m, side=1, seed=0):
        r5.throw_on(TR(sx, sy, rot), rot, side * (L / 2 - 0.06), D, F + 0.672, m, r, seed)

    # ==== 壁炉会客区（东）：两张三人沙发对放、两把扶手椅、大茶几（跳棋下到一半）、花纹地毯
    r5.rug(4.75, 21.98, 3.6, 3.1, r, "会客区厚地毯", yaw=90)
    r5.upholstered(3.06, 21.91, 90, 2.0, 0.86, LIN, "会客区三人沙发西", r, dent_seat=0)
    for px, pm, rl in ((-0.62, FLO, 6), (0.04, ROSE, -5), (0.64, GLD, 3)):
        pil(3.06, 21.91, 90, 0.86, px, pm, roll=rl)
    thr(3.06, 21.91, 90, 2.0, 0.86, r5.T["针织玫"], 1, 1)
    r5.upholstered(6.44, 21.91, -90, 2.0, 0.86, LIN, "会客区三人沙发东", r, dent_seat=2)
    for px, pm, rl in ((-0.64, ROSE, -4), (-0.05, BLU, 7), (0.62, FLO, -3)):
        pil(6.44, 21.91, -90, 0.86, px, pm, roll=rl)
    for x, rot in ((4.05, 12), (5.45, -12)):
        r5.upholstered(x, 23.25, rot, 0.78, 0.74, BLU, "会客区扶手椅", r)
        pil(x, 23.25, rot, 0.74, 0.0, FLO, size=0.34, back=0.30)
    louis_table(4.75, 21.55, 90, 1.3, 0.72, 0.44, r, "会客区大茶几")
    zt = F + 0.44
    b = r5.mark()
    r5.cookie_plate(4.6, 21.08, zt, r)
    bite = max((o for o in r5.made(b) if o.name.split(".")[0] == "F1C_曲奇"), key=lambda o: o.location.x)
    plate = [o for o in r5.made(b) if o is not bite]
    r5.prop(plate, room=r, label_zh="一盘曲奇", x_grab=True, float_ok=True, clickable=True)
    r5.prop([bite], room=r, label_zh="咬了一口的曲奇", x_grab=True, float_ok=True)
    b = r5.mark()
    r5.teacup(4.99, 20.99, zt, r)
    r5.grab(b, r, "茶杯")
    b = r5.mark()
    r5.chinese_checkers(4.74, 21.53, zt, r)
    r5.grab(b, r, "跳棋", skip=("F1C_弹珠",))
    b = r5.mark()
    r5.open_book(4.66, 22.0, zt, 98, r)
    r5.grab(b, r, "翻开的故事书")
    vase_flowers(4.98, 22.09, zt, r, "会客区大茶几花", scale=0.2)
    gueridon(2.95, 23.25, r, "沙发边几", lamp=True)
    gueridon(6.45, 23.25, r, "沙发边几", lamp=False, flowers=True)
    floor_lamp(7.0, 23.25, r, "会客区落地灯")
    gueridon(7.42, 19.44, r, "唱片机小桌")
    r5.record_player(7.42, 19.44, F + 0.63, r)
    # ==== 花园会客区（中西）：玫瑰丝绒沙发朝北看花园、两把扶手椅、小茶几
    r5.rug(-4.9, 22.05, 3.4, 2.4, r, "花园会客区地毯")
    r5.upholstered(-4.9, 20.51, 180, 2.1, 0.9, ROSE, "花园丝绒沙发", r, dent_seat=1)
    for px, pm, rl in ((-0.66, FLO, 5), (0.0, BLU, -6), (0.66, FLO, -4)):
        pil(-4.9, 20.51, 180, 0.9, px, pm, roll=rl)
    thr(-4.9, 20.51, 180, 2.1, 0.9, r5.T["针织奶"], -1, 2)
    for x, rot in ((-5.72, 12), (-4.08, -12)):
        r5.upholstered(x, 23.25, rot, 0.78, 0.74, LIN, "花园扶手椅", r)
        pil(x, 23.25, rot, 0.74, 0.0, ROSE, size=0.34, back=0.30)
    louis_table(-4.9, 22.15, 0, 1.15, 0.68, 0.44, r, "花园小茶几")
    for i, box_ in enumerate(((-5.22, 22.2, zt + 0.02, 0.3, 0.22, 0.04, 8), (-5.22, 22.2, zt + 0.055, 0.26, 0.2, 0.03, -5))):
        bk = cuboids("F1C_茶几书", [box_], BOOKS[2 + i])
        bk = r5.prop([bk], room=r, label_zh="书", x_grab=True, float_ok=True)
        if i == 0:
            low = bk
        else:
            r5.adopt(low, [bk])
    tray = kit.lathe([(0, 0), (0.17, 0), (0.18, 0.03), (0.17, 0.03), (0.16, 0.006), (0, 0.006)], 32,
                     (-4.6, 22.17, zt), None, r5.T["金"], "F1C_托盘")
    tray = r5.prop([tray], room=r, label_zh="托盘", x_grab=True)
    b = r5.mark()
    r5.urn(-4.6, 22.17, zt + 0.006, r, "F1C_茶几小花瓶", 0.5)
    r5.bouquet(-4.6, 22.17, zt + 0.17, 0.15, 0.17, 9, 8, r, seed=8, scale=0.8)
    r5.adopt(tray, [r5.grab(b, r, "花瓶")])
    b = r5.mark()
    r5.teacup(-5.02, 21.98, zt, r)
    r5.grab(b, r, "茶杯")
    r5.fruit_bowl(-4.93, 22.27, zt, r)
    floor_lamp(-6.38, 20.41, r, "花园沙发落地灯")
    # ==== 阅读角（西）：一整面书墙、墨绿丝绒高背椅、落地灯、小边几、脚凳、地毯
    bookcase(-11.32, -7.1, ys, r)
    r5.rug(-9.5, 22.55, 2.6, 1.8, r, "阅读角地毯", yaw=90)
    r5.upholstered(-9.75, 22.9, 35, 0.82, 0.8, GRN, "阅读角高背扶手椅", r, back_h=1.2, wing=True)
    pil(-9.75, 22.9, 35, 0.8, 0.0, FLO, size=0.36, back=0.30)
    thr(-9.75, 22.9, 35, 0.82, 0.8, r5.T["针织奶"], 1, 3)
    gueridon(-10.45, 23.5, r, "阅读角小边几", lamp=False, books=True)
    floor_lamp(-11.0, 24.2, r, "阅读角落地灯")
    ot = r5.cushion("F1C_脚凳垫", 0.55, 0.42, 0.17, GLD, (-9.2, 22.05, F + 0.26), (0, 0, 35), r=0.06, bulge=0.025)
    ob = louis_legs(-9.2, 22.05, 35, 0.5, 0.36, 0.26, "F1C_脚凳腿")
    ob = r5.prop([ob], room=r, label_zh="脚凳", x_grab=True, x_sit=True, collide=True)
    ot = r5.prop([ot], room=r, label_zh="脚凳", x_sit=True, x_bounce=True, float_ok=True)
    r5.adopt(ob, [ot])
    # ==== 落地门茶座：小圆桌 + 两把椅子，看花园喝茶
    tea_table(-2.5, 23.45, r)
    for x, rot in ((-3.25, 90), (-1.75, -90)):
        r5.upholstered(x, 23.45, rot, 0.5, 0.5, BLU, "茶座椅", r, back_h=0.98, arm=False)
    # ==== 西段南墙：路易十六抽屉柜 + 大绿植
    commode(-5.5, ys, r)
    kit.place("rf_monstera", (-6.65, 19.75, F), 0, scale=0.75, label_zh="龟背竹", room=r)
    kit.place("pot_pachira", (-3.15, 19.85, F), 0, scale=0.85, label_zh="发财树", room=r)
    # ==== 东端：路易十六边桌 + 镜子 + 插花，窗边大绿植
    console_table(9.25, ys, r)
    # 合装小修 A10：原 (10.85, 24.2) 叶子插进北墙（内皮 y 24.70）0.29、东边 WF1_118 墙（x 11.40–11.60）0.10
    # → 往屋里挪 0.32、往西让 0.14，叶子包围盒离两道墙都 ≥0.02
    kit.place("pot_pachira", (10.71, 23.88, F), 0, label_zh="发财树", room=r)
    # ==== 墙上自己画的风景油画
    for x, z, w, h, cell, lab in ((-5.5, 2.05, 1.25, 0.86, 2, "城堡湖景画"), (7.2, 2.1, 1.0, 0.72, 3, "秋天风景画"),
                                  (-3.45, 2.0, 0.78, 0.6, 1, "天鹅湖风景画"), (2.9, 2.05, 0.46, 0.62, 0, "城堡小画")):
        r5.painting(x, ys + 0.022, 1, F + z, w, h, cell, r, lab)
    # ==== 壁灯（成对）
    for x in (3.45, 6.05, -6.55, -4.45, 8.35, 10.15):
        louis_sconce(x, ys, F + 2.15, r)
    # ---- 中轴：圆桌 + 插花
    tb = []
    tb.append(kit.lathe([(0, 0), (0.32, 0), (0.3, 0.05), (0.12, 0.1), (0.07, 0.2), (0.09, 0.4), (0.06, 0.6),
                         (0.1, 0.68), (0.0, 0.7)], 32, (0, 21.9, F), None, M("金属_金色"), "a"))
    tb.append(kit.cylinder(0.65, 0.045, (0, 21.9, F + 0.7), None, M("白大理石"), "b", segments=48))
    t = join(tb, "F1C_客厅中轴圆桌")
    kit.tag(t, room=r, label_zh="大理石圆桌", clickable=True, collide=True)
    vase_flowers(0, 21.9, F + 0.745, r, "圆桌插花", scale=0.45)
    # ---- 多层水晶吊灯 + 灯盘石膏圆花（会客区、中轴、阅读/茶座之间）
    for x in (-6.5, 0.0, 4.75):
        ro = kit.lathe([(0, 0), (0.5, 0), (0.47, -0.02), (0.34, -0.035), (0.14, -0.05), (0, -0.055)], 40,
                       (x, 21.9, C), None, M("灰泥_白"), "F1C_灯盘圆花")
        kit.tag(ro, role="ceiling", room=r, float_ok=True)
        chandelier(x, 21.9, 0.5, r, drop=1.3, arms=10, power=70, name="客厅多层水晶吊灯", tiers=2)


# ------------------------------------------------------------------ 客厅第二遍：路易十六式家具（自做，统一白漆框 + 米白/灰蓝/淡金布面）
def TR(x0, y0, rot):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return lambda lx, ly: (x0 + lx * c - ly * s, y0 + lx * s + ly * c)


def louis_legs(x, y, rot, L, D, h, name, n_mid=False):
    """路易十六收分圆腿（白漆 + 金色箍），合成一个物体。"""
    tr = TR(x, y, rot)
    ps = []
    xs = [-L / 2 + 0.05, L / 2 - 0.05] + ([0.0] if n_mid else [])
    for lx in xs:
        for ly in (-D / 2 + 0.05, D / 2 - 0.05):
            p = tr(lx, ly)
            ps.append(kit.cylinder(0.016, h, (p[0], p[1], F), None, WOODW, "l", segments=10, r_top=0.028))
            ps.append(kit.cylinder(0.024, 0.025, (p[0], p[1], F + h - 0.07), None, M("金属_金色"), "k", segments=10))
    return join(ps, name)


def louis_table(x, y, rot, L, D, h, room, label, decor=False):
    tr = TR(x, y, rot)
    ps = [louis_legs(x, y, rot, L - 0.06, D - 0.06, h - 0.04, "legs")]
    p = tr(0, 0)
    ps.append(kit.beveled_box((L - 0.04, D - 0.04, 0.08), (p[0], p[1], F + h - 0.12), rot, WOODW, "apron",
                              anchor="bottom", width=0.01))
    ps.append(kit.beveled_box((L - 0.02, D - 0.02, 0.015), (p[0], p[1], F + h - 0.07), rot, M("金属_金色"), "gilt",
                              anchor="bottom", width=0.004))
    ps.append(kit.beveled_box((L, D, 0.04), (p[0], p[1], F + h - 0.04), rot, M("白大理石"), "top", anchor="bottom",
                              width=0.01))
    o = join(ps, "F1C_" + label)
    kit.tag(o, room=room, label_zh=label, clickable=True, collide=True)
    if decor:
        zt = F + h
        bk = cuboids("F1C_茶几书", [(x - 0.25, y - 0.12, zt + 0.02, 0.3, 0.22, 0.04, rot + 8),
                                   (x - 0.25, y - 0.12, zt + 0.055, 0.26, 0.2, 0.03, rot - 5)], BOOKS[2])
        kit.tag(bk, room=room, float_ok=True)
        tray = kit.lathe([(0, 0), (0.17, 0), (0.18, 0.03), (0.17, 0.03), (0.16, 0.006), (0, 0.006)], 32,
                         (x + 0.15, y + 0.12, zt), None, M("金属_金色"), "F1C_托盘")
        kit.tag(tray, room=room)
        vase_flowers(x + 0.15, y + 0.12, zt + 0.006, room, label + "花", scale=0.3)
    return o


def gueridon(x, y, room, label, lamp=False, flowers=False, books=False):
    """小圆边几：白漆三弯小腿简化为收分柱 + 大理石圆面。"""
    ps = [kit.lathe([(0, 0), (0.17, 0), (0.15, 0.03), (0.04, 0.08), (0.03, 0.3), (0.05, 0.5), (0.03, 0.58), (0, 0.6)],
                    20, (x, y, F), None, WOODW, "a"),
          kit.cylinder(0.27, 0.03, (x, y, F + 0.6), None, M("白大理石"), "b", segments=36)]
    o = join(ps, "F1C_" + label)
    kit.tag(o, room=room, label_zh=label, collide=True)
    if lamp:
        lamp_book(x, y, F + 0.63, room)
    if flowers:
        vase_flowers(x, y, F + 0.63, room, label + "花", scale=0.28)
    if books:
        for i, box_ in enumerate(((x, y, F + 0.65, 0.22, 0.16, 0.04, 10), (x, y, F + 0.685, 0.2, 0.15, 0.03, -6))):
            bk = cuboids("F1C_边几书", [box_], BOOKS[i])
            bk = r5.prop([bk], room=room, label_zh="书", x_grab=True, float_ok=True)
            if i == 0:
                low = bk
            else:
                r5.adopt(low, [bk])
        cup = kit.lathe([(0, 0), (0.03, 0), (0.04, 0.07), (0.037, 0.07), (0.027, 0.005), (0, 0.005)], 24,
                        (x + 0.12, y - 0.05, F + 0.63), None, r5.T["瓷"], "F1C_茶杯")
        r5.prop([cup], room=room, label_zh="茶杯", x_grab=True)


def floor_lamp(x, y, room, label):
    ps = [kit.lathe([(0, 0), (0.16, 0), (0.15, 0.03), (0.04, 0.07), (0.018, 0.12), (0.018, 1.3), (0.03, 1.33),
                     (0, 1.34)], 36, (x, y, F), None, M("金属_金色"), "a")]
    o = join(ps, "F1C_" + label)
    kit.tag(o, room=room, label_zh=label, collide=True)
    sh = kit.cylinder(0.24, 0.32, (x, y, F + 1.3), None, M("灯罩_暖白"), "F1C_落地灯罩", segments=36, r_top=0.17,
                      cap=False)
    sh.data = sh.data.copy()          # 要单独认得的件各用各的网格
    kit.tag(sh, room=room, role="light", float_ok=True, x_switch="lamp", clickable=True)
    b = r5.mark()
    kit.light("point", (x, y, F + 1.42), 18, 2600, size=0.08, name="F1C_光_" + label, room=room)
    r5.adopt(sh, r5.made(b))


def tea_table(x, y, room):
    ps = [kit.lathe([(0, 0), (0.24, 0), (0.22, 0.03), (0.06, 0.08), (0.04, 0.4), (0.07, 0.68), (0, 0.7)], 24,
                    (x, y, F), None, WOODW, "a"),
          kit.cylinder(0.4, 0.035, (x, y, F + 0.7), None, M("白大理石"), "b", segments=40)]
    o = join(ps, "F1C_茶座小圆桌")
    kit.tag(o, room=room, label_zh="茶座小圆桌", collide=True, clickable=True)
    zt = F + 0.735
    tp = kit.lathe(r5.smooth_prof([(0, 0), (0.05, 0), (0.075, 0.05), (0.065, 0.11), (0.03, 0.13), (0.035, 0.15), (0, 0.16)], 2, 2), 32,
                   (x, y + 0.08, zt), None, r5.T["瓷"], "F1C_茶壶")
    r5.prop([tp], room=room, label_zh="茶壶", x_grab=True)
    for dx in (-0.2, 0.2):
        sc_ = kit.cylinder(0.07, 0.008, (x + dx, y - 0.06, zt), None, r5.T["瓷"], "F1C_茶碟", segments=24)
        cp = kit.lathe([(0, 0), (0.025, 0), (0.042, 0.055), (0.039, 0.055), (0.022, 0.004), (0, 0.004)], 24,
                       (x + dx, y - 0.06, zt + 0.008), None, r5.T["瓷"], "F1C_茶杯")
        sn = r5.prop([sc_], room=room, label_zh="茶碟", x_grab=True)
        r5.adopt(sn, [r5.prop([cp], room=room, label_zh="茶杯", x_grab=True)])
    vase_flowers(x - 0.05, y + 0.22, zt, room, "茶座花", scale=0.18)


def bookcase(x0, x1, ys, room):
    """嵌墙书柜：白漆柜体、灰蓝背板、下柜两层门、上部四层开放隔板摆满书、顶部线脚。"""
    w = x1 - x0
    d = 0.4
    H = 3.05
    yc = ys + d / 2
    bays = max(3, int(round(w / 0.88)))
    bw = (w - 0.04 * (bays + 1)) / bays
    wb = [(x0 + 0.02, yc, F + H / 2, 0.04, d, H, 0), (x1 - 0.02, yc, F + H / 2, 0.04, d, H, 0),
          ((x0 + x1) / 2, yc, F + H - 0.03, w, d, 0.06, 0), ((x0 + x1) / 2, yc + 0.01, F + 0.05, w, d - 0.02, 0.1, 0),
          ((x0 + x1) / 2, yc, F + 0.9, w + 0.04, d + 0.04, 0.04, 0),
          ((x0 + x1) / 2, yc - 0.01, F + H + 0.04, w + 0.12, d + 0.08, 0.08, 0)]
    for i in range(1, bays):
        wb.append((x0 + 0.02 + i * (bw + 0.04), yc, F + H / 2, 0.04, d, H, 0))
    shelves = [F + 1.4, F + 1.9, F + 2.4]
    for z in shelves:
        wb.append(((x0 + x1) / 2, yc, z, w, d - 0.02, 0.03, 0))
    # 下柜门（每格两扇，凸板）
    for i in range(bays):
        cx = x0 + 0.04 + bw / 2 + i * (bw + 0.04)
        for sx in (-1, 1):
            wb.append((cx + sx * bw / 4, ys + d + 0.005, F + 0.5, bw / 2 - 0.01, 0.02, 0.7, 0))
            wb.append((cx + sx * bw / 4, ys + d + 0.02, F + 0.5, bw / 2 - 0.12, 0.012, 0.5, 0))
    car = cuboids("F1C_嵌墙书柜", wb, WOODW)
    kit.uv_world_box(car)
    kit.tag(car, room=room, label_zh="嵌墙书柜", collide=True, clickable=True)
    back = cuboids("F1C_书柜背板", [((x0 + x1) / 2, ys + 0.01, F + 0.92 + (H - 0.95) / 2, w - 0.08, 0.02, H - 0.95, 0)],
                   BLUE)
    kit.tag(back, room=room, float_ok=True)
    kn = []
    for i in range(bays):
        cx = x0 + 0.04 + bw / 2 + i * (bw + 0.04)
        for sx in (-1, 1):
            kn.append((cx + sx * 0.04, ys + d + 0.03, F + 0.62, 0.02, 0.02, 0.02, 0))
    k = cuboids("F1C_书柜把手", kn, M("金属_金色"))
    kit.tag(k, room=room, float_ok=True)
    import random
    rnd = random.Random(7)
    rows = {i: [] for i in range(len(BOOKS))}
    levels = [F + 0.92] + [z + 0.015 for z in shelves]
    for li, z in enumerate(levels):
        for i in range(bays):
            bx0 = x0 + 0.04 + i * (bw + 0.04) + 0.02
            bx1 = bx0 + bw - 0.04
            cx = bx0
            gap_at = rnd.uniform(bx0 + 0.15, bx1 - 0.25) if (li + i) % 3 == 0 else None
            while cx < bx1 - 0.03:
                if gap_at and gap_at < cx < gap_at + 0.2:
                    cx += 0.2
                    continue
                t = rnd.uniform(0.022, 0.05)
                hb = rnd.uniform(0.2, 0.3)
                c = rnd.randrange(len(BOOKS))
                rows[c].append((cx + t / 2, ys + d - 0.13, z + 0.02 + hb / 2, t, rnd.uniform(0.17, 0.23), hb, 0))
                cx += t + 0.002
    for c, bx in rows.items():
        if bx:
            o = cuboids("F1C_书_%d" % c, bx, r5.T["书脊"])
            book_uv(o, len(bx), rnd)
            kit.tag(o, room=room, label_zh="书", float_ok=True)
    vase_flowers(x0 + 0.04 + bw * 1.5 + 0.04, ys + 0.2, F + 2.43, room, "书柜花瓶", scale=0.18)


def book_uv(o, n, rnd):
    """每本书 6 个面的 UV 落到书脊图集的一栏（32 栏）：朝外的书脊面整栏铺满。"""
    me = o.data
    lay = me.uv_layers.active
    for b in range(n):
        col = rnd.randrange(32)
        for k in range(6):
            poly = me.polygons[b * 6 + k]
            cos = [me.vertices[me.loops[li].vertex_index].co for li in poly.loop_indices]
            xs_, zs_ = [c.x for c in cos], [c.z for c in cos]
            ys_ = [c.y for c in cos]
            a = max(xs_) - min(xs_)
            for li, c in zip(poly.loop_indices, cos):
                u = (c.x - min(xs_)) / a if a > 1e-5 else (c.y - min(ys_)) / max(max(ys_) - min(ys_), 1e-5)
                hgt = max(zs_) - min(zs_)
                v = (c.z - min(zs_)) / hgt if hgt > 1e-5 else 0.5
                lay.data[li].uv = ((col + 0.04 + 0.92 * u) / 32.0, v)


def commode(x, ys, room):
    """路易十六抽屉柜：白漆柜体、三层抽屉、金色把手、大理石台面、收分腿；上面一对烛台、插花。"""
    L, D, H = 1.4, 0.5, 0.88
    y = ys + D / 2
    ps = [louis_legs(x, y, 0, L - 0.04, D - 0.06, 0.18, "legs")]
    ps.append(kit.beveled_box((L, D, H - 0.22), (x, y, F + 0.16), None, WOODW, "body", anchor="bottom", width=0.012))
    ps.append(kit.beveled_box((L + 0.04, D + 0.03, 0.035), (x, y + 0.01, F + H - 0.06), None, M("白大理石"), "top",
                              anchor="bottom", width=0.008))
    o = join(ps, "F1C_路易十六抽屉柜")
    kit.tag(o, room=room, label_zh="抽屉柜", collide=True, clickable=True)
    dr, kn = [], []
    for k in range(3):
        zc = F + 0.27 + k * 0.2
        dr.append((x, ys + D + 0.006, zc, L - 0.1, 0.012, 0.17, 0))
        for sx in (-0.35, 0.35):
            kn.append((x + sx, ys + D + 0.022, zc, 0.07, 0.015, 0.02, 0))
    kit.tag(cuboids("F1C_抽屉面", dr, WOODW), room=room, float_ok=True)
    kit.tag(cuboids("F1C_抽屉把手", kn, M("金属_金色")), room=room, float_ok=True)
    zt = F + H - 0.025
    for sx in (-0.5, 0.5):
        cs = kit.lathe([(0, 0), (0.06, 0), (0.05, 0.02), (0.015, 0.05), (0.012, 0.22), (0.03, 0.24), (0.01, 0.26),
                        (0.01, 0.34), (0, 0.34)], 16, (x + sx, ys + 0.25, zt), None, M("金属_金色"), "F1C_烛台")
        kit.tag(cs, room=room)
    vase_flowers(x, ys + 0.25, zt, room, "抽屉柜花", scale=0.3)


def console_table(x, ys, room):
    L, D, h = 1.3, 0.42, 0.86
    louis_table(x, ys + D / 2 + 0.01, 0, L, D, h, room, "东端边桌")
    mirror(x, ys, F + 1.15, 1.0, 1.45, 180, room, "边桌镜")
    zt = F + h
    vase_flowers(x - 0.35, ys + 0.22, zt, room, "边桌花", scale=0.26)
    lamp_book(x + 0.4, ys + 0.22, zt, room)


def louis_sconce(x, ys, z, room):
    """路易式双头烛台壁灯：金色背板、两只弯臂、白蜡烛灯头加小灯罩。"""
    G = M("金属_金色")
    ps = [kit.beveled_box((0.09, 0.03, 0.28), (x, ys + 0.015, z - 0.14), None, G, "a", anchor="bottom", width=0.008)]
    circ = [(0.008 * math.cos(q), 0.008 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    for sx in (-1, 1):
        ps.append(kit.sweep([(x, ys + 0.03, z - 0.05), (x + sx * 0.08, ys + 0.12, z - 0.08),
                             (x + sx * 0.14, ys + 0.13, z)], circ, mat=G, name="b"))
        ps.append(kit.cylinder(0.012, 0.08, (x + sx * 0.14, ys + 0.13, z), None, M("灯罩_暖白"), "c", segments=8))
    o = join(ps, "F1C_路易式壁灯")
    kit.tag(o, room=room, role="wall_mounted", float_ok=True, label_zh="壁灯")
    for sx in (-1, 1):
        sh = kit.cylinder(0.055, 0.09, (x + sx * 0.14, ys + 0.13, z + 0.07), None, M("灯罩_暖白"), "F1C_壁灯小罩",
                          segments=16, r_top=0.035, cap=False)
        kit.tag(sh, room=room, role="light", float_ok=True)
    kit.light("point", (x, ys + 0.14, z + 0.12), 7, 2600, size=0.05, name="F1C_光_路易壁灯", room=room)


def fill_books(shelf, x, y, room):
    """射线从上往下打书架，找出每层隔板面，摆一排书（几种书脊色，高矮厚薄不一）。"""
    import random
    from mathutils import Vector
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    hits = []
    org = Vector((x, y, F + 2.0))
    for _ in range(20):
        h, loc, nrm, i, ob, m = sc.ray_cast(dg, org, Vector((0, 0, -1)), distance=3.0)
        if not h or loc.z < F + 0.02:
            break
        if ob is not None and ob.original.name == shelf.name and nrm.z > 0.8:
            hits.append(loc.z)
        org = loc - Vector((0, 0, 0.002))
    hits = sorted(set(round(z, 3) for z in hits))
    rnd = random.Random(len(hits) * 7 + int(x * 10))
    rows = {i: [] for i in range(len(BOOKS))}
    n = 0
    for k, z in enumerate(hits):
        above = [q for q in hits if q > z + 0.05]
        clear = (min(above) - z) if above else 0.32
        if clear < 0.2 or z > F + 1.5:
            continue
        cx = x - 0.47
        while cx < x + 0.4:
            t = rnd.uniform(0.022, 0.05)
            hb = min(clear - 0.03, rnd.uniform(0.19, 0.27))
            c = rnd.randrange(len(BOOKS))
            rows[c].append((cx + t / 2, y + 0.01, z + hb / 2, t, rnd.uniform(0.16, 0.22), hb, 0))
            cx += t + 0.002
            n += 1
            if rnd.random() < 0.08:
                cx += 0.12
    for c, bx in rows.items():
        if bx:
            o = cuboids("F1C_书_%d" % c, bx, BOOKS[c])
            kit.tag(o, room=room, label_zh="书", float_ok=True)
    kit.log("书架隔板 %s，摆书 %d 本" % (hits, n))


def lamp_book(x, y, z, room):
    lp = kit.lathe([(0, 0), (0.08, 0), (0.06, 0.02), (0.02, 0.05), (0.025, 0.25), (0.012, 0.3), (0, 0.3)], 36,
                   (x, y, z), None, M("台面_石材白"), "F1C_台灯座")
    sh = kit.cylinder(0.15, 0.2, (x, y, z + 0.28), None, M("灯罩_暖白"), "F1C_台灯罩", segments=36, r_top=0.1, cap=False)
    kit.tag(lp, room=room)
    sh.data = sh.data.copy()          # 要单独认得的件各用各的网格
    kit.tag(sh, room=room, float_ok=True, role="light", x_switch="lamp", clickable=True)
    b = r5.mark()
    kit.light("point", (x, y, z + 0.38), 6, 2700, size=0.05, name="F1C_光_台灯", room=room)
    r5.adopt(sh, r5.made(b))


# ------------------------------------------------------------------ 阳光房
class _Weave:
    """藤编件：圆藤杆和扁藤条攒进一个网格。UV：u 沿藤走的方向（米），v 绕截面（米）。"""
    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def tube(self, pts, r, sides=8, closed=False):
        P = [Vector(p) for p in pts]
        n, b = len(P), len(self.v)
        us, acc, a = [], 0.0, None
        for i, p in enumerate(P):
            t = (P[(i + 1) % n] - P[i - 1]) if closed else (P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
            t.normalize()
            ref = a if a is not None else (Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0)))
            a = (ref - t * ref.dot(t)).normalized()
            c = t.cross(a)
            if i:
                acc += (p - P[i - 1]).length
            us.append(acc)
            for k in range(sides):
                q = 2 * math.pi * k / sides
                self.v.append(tuple(p + (a * math.cos(q) + c * math.sin(q)) * r))
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            ui, uj = us[i], us[j] if j else us[i] + (P[0] - P[i]).length
            for k in range(sides):
                k2 = (k + 1) % sides
                self.f.append((b + i * sides + k, b + i * sides + k2, b + j * sides + k2, b + j * sides + k))
                v0, v1 = 2 * math.pi * r * k / sides, 2 * math.pi * r * (k + 1) / sides
                self.uv.append([(ui, v0), (ui, v1), (uj, v1), (uj, v0)])
        if not closed:
            for i, rev in ((0, True), (n - 1, False)):
                idx = [b + i * sides + k for k in range(sides)]
                if rev:
                    idx.reverse()
                self.f.append(tuple(idx))
                self.uv.append([(self.v[q][0], self.v[q][1]) for q in idx])

    def strip(self, pts, nrms, wd=0.012, th=0.005):
        n, b = len(pts), len(self.v)
        us, acc = [], 0.0
        for i, (p, nv) in enumerate(zip(pts, nrms)):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            w = nv.cross(t).normalized()
            if i:
                acc += (p - pts[i - 1]).length
            us.append(acc)
            for dn, dw in ((1, -1), (1, 1), (-1, 1), (-1, -1)):
                self.v.append(tuple(p + nv * (dn * th / 2) + w * (dw * wd / 2)))
        vs = (0.0, wd, wd + th, 2 * wd + th, 2 * wd + 2 * th)
        for i in range(n - 1):
            for k in range(4):
                k2 = (k + 1) % 4
                self.f.append((b + i * 4 + k, b + (i + 1) * 4 + k, b + (i + 1) * 4 + k2, b + i * 4 + k2))
                self.uv.append([(us[i], vs[k]), (us[i + 1], vs[k]), (us[i + 1], vs[k + 1]), (us[i], vs[k + 1])])
        for idx in ([b, b + 1, b + 2, b + 3], [b + n * 4 - 1, b + n * 4 - 2, b + n * 4 - 3, b + n * 4 - 4]):
            self.f.append(tuple(idx))
            self.uv.append([(0, 0), (th, 0), (th, wd), (0, wd)])

    def weave(self, S, L, z0, ztop, closed=False, pitch=0.0155, sp=0.045, amp=0.0092):
        """S(s, z) -> (点, 朝外法线)，s∈[0, L]。经杆每 sp 一根；纬条一行一行里外穿，行间露编缝。"""
        n = max(2, int(round(L / sp)))
        if closed and n % 2:
            n += 1
        d = L / n
        for i in range(n if closed else n + 1):
            s = i * d
            zt = ztop(s)
            if zt - z0 > 0.03:
                self.tube([S(s, z0 + (zt - z0) * k / 6)[0] for k in range(7)], 0.0062, 6)
        row, z = 0, z0 + 0.008
        while True:
            got = []
            for k in range(2 * n + 1):
                s = k * d / 2
                if z <= ztop(s) - 0.007:
                    p, nv = S(s, z)
                    got.append((p + nv * (amp * math.cos(math.pi * s / d + math.pi * row)), nv))
                elif got:
                    break
            if not got:
                break
            if len(got) > 2:
                self.strip([q[0] for q in got], [q[1] for q in got])
            row, z = row + 1, z + pitch

    def make(self, name, loc=(0, 0, 0)):
        o = r5.obj(name, self.v, self.f, r5.T["蜜藤"], self.uv, smooth=True, loc=loc)
        o.data.set_sharp_from_angle(angle=math.radians(40))
        return o


def _ring(r, z, n=48):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for k in range(n)]


def _soft(o, seed):
    """软垫：面上起伏，四角往里扯几道褶。"""
    from mathutils import noise
    me = o.data
    me.update()
    ns = [v.normal.copy() for v in me.vertices]
    hx = max(abs(v.co.x) for v in me.vertices) or 1.0
    hy = max(abs(v.co.y) for v in me.vertices) or 1.0
    top = max(v.co.z for v in me.vertices) or 1.0
    for v, nv in zip(me.vertices, ns):
        p = v.co.copy()
        d = 0.0045 * noise.noise(Vector((p.x * 13 + seed, p.y * 13, p.z * 13)))
        u, w = p.x / hx, p.y / hy
        for a, b, k in ((1, 1, 1.0), (-1, 1, 0.8), (1, -1, 0.7), (-1, -1, 0.9)):
            along = min(0.75, max(0.0, (a * u + b * w) / 2 - 0.2))
            off = (u * b - w * a) / 1.414 + 0.04 * math.sin(9 * (u * a + w * b) + seed)
            d -= 0.012 * k * along * math.exp(-(off / 0.075) ** 2)
        v.co = p + nv * d * min(1.0, p.z / (0.35 * top))


def rattan_chair():
    """蜜色藤椅：四根圆藤腿通到扶手和椅背顶沿，座下和靠背一根根编。靠背朝本地 +Y。"""
    w = _Weave()
    rad = math.radians

    def top(deg):
        t = min(1.0, abs(deg - 90) / 110)
        return 0.62 + 0.30 * (1 - t * t)

    def wall_r(z):
        return 0.355 + 0.09 * max(0.0, min(1.0, (z - 0.38) / 0.54)) ** 0.8

    def around(r, deg, z):
        nv = Vector((math.cos(rad(deg)), math.sin(rad(deg)), 0))
        return nv * r + Vector((0, 0, z)), nv
    w.tube(_ring(0.355, 0.36), 0.022, 8, closed=True)
    w.tube(_ring(0.350, 0.25), 0.014, 8, closed=True)
    w.tube(_ring(0.345, 0.09), 0.012, 6, closed=True)
    w.weave(lambda s, z: around(0.350, s / 0.350 * 180 / math.pi, z), 2 * math.pi * 0.350, 0.25, lambda s: 0.36,
            closed=True)
    L = 0.40 * rad(220)
    ang = lambda s: -20 + 220 * s / L
    w.weave(lambda s, z: around(wall_r(z), ang(s), z), L, 0.385, lambda s: top(ang(s)) - 0.012)
    rim = [around(wall_r(top(a)), a, top(a))[0] for a in range(-20, 201, 5)]
    w.tube(rim, 0.026, 10)
    w.tube(rim[:3], 0.032, 10)                       # 扶手头上缠藤
    w.tube(rim[-3:], 0.032, 10)
    for a in (-20, 50, 130, 200):
        zt = top(a)
        pts = [around(0.385, a, 0.0)[0], around(0.362, a, 0.18)[0], around(0.357, a, 0.36)[0]]
        pts += [around(wall_r(z) + 0.012, a, z)[0] for z in (0.36 + (zt - 0.36) * k / 5 for k in range(1, 6))]
        w.tube(pts, 0.022, 8)
        w.tube([pts[1] + Vector((0, 0, d)) for d in (0.045, 0.085)], 0.028, 8)
    ch = w.make("F1C_藤编椅_源")
    seat = kit.lathe([(0, 0.345), (0.335, 0.345), (0.345, 0.357), (0.33, 0.37), (0, 0.37)], 48, (0, 0, 0), None,
                     r5.T["蜜藤"], "a")
    ch = join([ch, seat], "F1C_藤编椅_源")
    ch.name = ch.data.name = "F1C_藤编椅"
    return ch


def rattan_table(x, y):
    """收腰编藤底座 + 藤圈 + 圆边玻璃面（玻璃底和藤件不共面）。"""
    w = _Weave()
    R = 0.22

    def S(s, z):
        a = s / R
        r = 0.17 + (0.085 if z < 0.2 else 0.12) * ((z - 0.2) / 0.2) ** 2
        nv = Vector((math.cos(a), math.sin(a), 0))
        return nv * r + Vector((0, 0, z)), nv
    w.weave(S, 2 * math.pi * R, 0.025, lambda s: 0.39, closed=True)
    w.tube(_ring(0.262, 0.02), 0.018, 8, closed=True)
    w.tube(_ring(0.180, 0.20), 0.012, 6, closed=True)
    w.tube(_ring(0.300, 0.402), 0.018, 10, closed=True)
    w.tube([(-0.29, 0, 0.402), (0.29, 0, 0.402)], 0.009, 8)
    w.tube([(0, -0.29, 0.397), (0, 0.29, 0.397)], 0.009, 8)
    base = w.make("F1C_藤编圆桌", (x, y, F))
    glass = kit.lathe([(0, 0.421), (0.374, 0.421), (0.381, 0.424), (0.381, 0.429), (0.374, 0.432), (0, 0.432)], 64,
                      (x, y, F), None, M("玻璃_清"), "b")
    return join([base, glass], "F1C_藤编圆桌")


def rattan_loveseat(x, y):
    """双人藤椅：靠南墙，面朝北；圆藤骨架 + 编面。原点在底面中心。"""
    w = _Weave()
    V = Vector

    def loop(z, x1=0.66, y0=-0.27, y1=0.33, c=0.05):
        pts = []
        for cx, cy, a0 in ((x1 - c, y1 - c, 0), (-x1 + c, y1 - c, 90), (-x1 + c, y0 + c, 180), (x1 - c, y0 + c, 270)):
            pts += [(cx + c * math.cos(math.radians(a0 + 30 * k)), cy + c * math.sin(math.radians(a0 + 30 * k)), z)
                    for k in range(4)]
        return pts
    w.tube(loop(0.385), 0.022, 8, closed=True)
    w.tube(loop(0.25), 0.014, 8, closed=True)
    w.tube(loop(0.09), 0.012, 6, closed=True)
    back_y = lambda z: -0.26 - 0.06 * (z - 0.4) / 0.5
    back_top = lambda s: 0.82 + 0.10 * (1 - ((s - 0.66) / 0.66) ** 2)
    w.weave(lambda s, z: (V((-0.66 + s, back_y(z), z)), V((0, 1, 0))), 1.32, 0.40, lambda s: back_top(s) - 0.012)
    w.tube([(-0.66 + 1.32 * k / 24, back_y(back_top(1.32 * k / 24)), back_top(1.32 * k / 24)) for k in range(25)],
           0.024, 10)
    w.weave(lambda s, z: (V((-0.66 + s, 0.33, z)), V((0, 1, 0))), 1.32, 0.25, lambda s: 0.385)
    for sx in (-1, 1):
        X = 0.66 * sx
        w.weave(lambda s, z, X=X, sx=sx: (V((X, -0.27 + s, z)), V((sx, 0, 0))), 0.60, 0.25, lambda s: 0.385)
        w.weave(lambda s, z, X=X, sx=sx: (V((X, -0.27 + s, z)), V((sx, 0, 0))), 0.60, 0.41, lambda s: 0.625)
        w.tube([(X, -0.30, 0.0), (X, -0.28, 0.40), (X, back_y(0.66), 0.66), (X, back_y(0.82), 0.83)], 0.022, 8)
        w.tube([(X, 0.33, 0.0), (X, 0.33, 0.40), (X, 0.33, 0.62)], 0.022, 8)
        arm = [(X, back_y(0.66), 0.665), (X, -0.12, 0.652), (X, 0.08, 0.645), (X, 0.26, 0.645), (X, 0.325, 0.635),
               (X, 0.345, 0.605)]
        w.tube(arm, 0.028, 10)
        w.tube([(X, 0.33, z) for z in (0.555, 0.60)], 0.029, 8)
    lv = w.make("F1C_藤编双人椅", (x, y, F))
    seat = kit.beveled_box((1.30, 0.58, 0.028), (x, y + 0.03, F + 0.365), None, r5.T["蜜藤"], "a", anchor="bottom",
                           width=0.006)
    return join([lv, seat], "F1C_藤编双人椅")


def sunroom():
    r = "F1_SUN"
    x0, x1, y0, y1 = ROOMS[r]
    src = rattan_chair()
    for i, (x, y, rot) in enumerate(((12.55, 22.2, 90), (14.95, 22.2, -90), (14.9, 23.6, 160))):
        if i == 0:
            o = src
            o.location = (x, y, F)
            o.rotation_euler = (0, 0, math.radians(rot))
        else:
            o = kit.dup(src, (x, y, F), rot)
        kit.tag(o, room=r, label_zh="藤编椅", collide=True)
        q = TR(x, y, rot)
        cu = r5.cushion("F1C_藤编椅坐垫", 0.52, 0.50, 0.11, r5.T["亚麻米"], (*q(0, -0.02), F + 0.37), (0, 0, rot), r=0.05,
                        bulge=0.025, n=12)
        _soft(cu, 3.1 + i)
        r5.prop([cu], room=r, label_zh="藤编椅坐垫", x_sit=True, x_bounce=True, collide=True, float_ok=True)
        cu2 = r5.cushion("F1C_藤编椅靠垫", 0.46, 0.34, 0.13, r5.T["印花"], (*q(0, 0.31), F + 0.62), (78, 0, rot), r=0.05,
                         pinch=0.6, n=12)
        _soft(cu2, 7.3 + i)
        r5.prop([cu2], room=r, label_zh="藤编椅靠垫", collide=True, float_ok=True)
    # 藤编小圆桌（玻璃面）
    t = rattan_table(13.75, 22.2)
    kit.tag(t, room=r, label_zh="藤编玻璃圆桌", collide=True)
    tea = kit.lathe(r5.smooth_prof([(0, 0), (0.05, 0), (0.07, 0.05), (0.06, 0.1), (0.03, 0.12), (0, 0.13)], 2, 1), 32,
                    (13.65, 22.2, F + 0.432), None, r5.T["瓷"], "F1C_茶壶")
    r5.prop([tea], room=r, label_zh="茶壶", x_grab=True)
    # 藤编双人椅靠南墙
    lv = rattan_loveseat(13.75, y0 + FT + 0.37)
    kit.tag(lv, room=r, label_zh="藤编双人椅", collide=True, clickable=True)
    cs = r5.cushion("F1C_双人椅坐垫", 1.18, 0.55, 0.12, r5.T["亚麻米"], (13.75, y0 + FT + 0.42, F + 0.4), r=0.05,
                    bulge=0.025, dent=(-0.28, 0.0, 0.16, 0.02), n=14)
    _soft(cs, 11.0)
    r5.prop([cs], room=r, label_zh="藤编双人椅坐垫", x_sit=True, x_bounce=True, collide=True, float_ok=True)   # 底面鼓进藤座 2.5 cm
    for dx in (-0.3, 0.3):
        p = r5.cushion("F1C_双人椅靠垫", 0.42, 0.40, 0.15, r5.T["印花"], (13.75 + dx, y0 + FT + 0.30, F + 0.71), (102, 0, dx * 20),
                       r=0.03, pinch=0.85, n=12)
        _soft(p, 13.0 + dx)
        r5.prop([p], room=r, label_zh="抱枕", x_grab=True, float_ok=True)
    # 绿植
    kit.place("rf_monstera", (15.2, 19.9, F), 200, scale=0.65, label_zh="龟背竹", room=r)
    # 合装小修 A10：原 (12.05, 24.25) 叶子插进北墙（内皮 y 24.70）0.30、西边 WF1_118 墙（x 11.40–11.60）0.18
    # → 往屋里挪 0.37、往东让 0.22，叶子包围盒离两道墙都 ≥0.02
    kit.place("pot_pachira", (12.27, 23.88, F), 0, label_zh="发财树", room=r)
    kit.place("rf_calathea", (12.05, 19.6, F), 0, label_zh="竹芋", room=r)
    stand = kit.lathe([(0, 0), (0.18, 0), (0.15, 0.04), (0.05, 0.1), (0.04, 0.55), (0.16, 0.6), (0.17, 0.62),
                       (0, 0.62)], 24, (15.25, 19.8, F), None, M("铸铁_黑"), "F1C_花架")
    kit.tag(stand, room=r)
    kit.place("rf_fern", (15.25, 19.8, F + 0.62), 0, scale=0.7, label_zh="蕨类", room=r)
    # 陶土砖缝（30 cm 方砖，8 mm 灰缝，略高出砖面 1 mm）
    gx = []
    k = 0
    xx = x0 + 0.3
    while xx < x1 - 0.05:
        gx.append((xx, (y0 + y1) / 2, F + 0.0006, 0.008, y1 - y0, 0.0012, 0))
        xx += 0.3
    yy = y0 + 0.3
    while yy < y1 - 0.05:
        gx.append(((x0 + x1) / 2, yy, F + 0.0006, x1 - x0, 0.008, 0.0012, 0))
        yy += 0.3
    gr = cuboids("F1C_阳光房砖缝", gx, r5.painted("#9C8373", 0.9, "F1C_砖缝"))
    kit.tag(gr, role="floor", room=r, label_zh="陶土砖缝")
    r5.painting_x(x1 - FT, 22.2, -1, F + 1.62, 0.9, 0.66, 1, r, "花园湖景画")
    r5.lemon_tree(15.35, 21.0, r, 0.95)
    for x_, y_ in ((13.58, 22.02), (13.97, 22.36)):
        b = r5.mark()
        r5.teacup(x_, y_, F + 0.432, r)
        r5.grab(b, r, "茶杯")
    b = r5.mark()
    r5.urn(13.9, 22.1, F + 0.432, r, "F1C_阳光房小花瓶", 0.42)
    r5.bouquet(13.9, 22.1, F + 0.57, 0.12, 0.15, 8, 7, r, seed=5, scale=0.7)
    r5.grab(b, r, "花瓶")
    r5.rug(13.75, 21.55, 2.0, 1.5, r, "阳光房小地毯")
    # 木梁吊顶 + 吊挂常春藤
    bm = []
    for y in (20.0, 21.4, 22.8, 24.2):
        bm.append((13.75, y, C - 0.1, x1 - x0, 0.14, 0.2, 0))
    be = cuboids("F1C_阳光房木梁", bm, M("白橡木"))
    kit.tag(be, role="ceiling", room=r, float_ok=True, label_zh="木梁")
    for x, y in ((12.4, 21.4), (15.1, 22.8)):
        hp = kit.lathe([(0, 0), (0.1, 0), (0.13, 0.16), (0.12, 0.17), (0, 0.17)], 20, (x, y, C - 1.0), None,
                       mat.finish("陶土砖"), "F1C_吊盆")
        kit.tag(hp, role="hanging", room=r, float_ok=True)
        rope = kit.cylinder(0.004, 0.83, (x, y, C - 0.83), None, M("亚麻布_本色"), "F1C_吊绳", segments=6)
        kit.tag(rope, role="hanging", float_ok=True)
        iv = kit.place("rf_fern", (x, y, C - 0.86), 0, scale=0.5, label_zh="吊盆蕨", room=r)
        kit.tag(iv, role="hanging", float_ok=True)
    w = _Weave()
    shade_r = lambda z: 0.25 - 0.205 * (z / 0.2) ** 1.7
    w.weave(lambda s, z: (Vector((shade_r(z) * math.cos(s / 0.18), shade_r(z) * math.sin(s / 0.18), z)),
                          Vector((math.cos(s / 0.18), math.sin(s / 0.18), 0))), 2 * math.pi * 0.18, 0.012,
            lambda s: 0.2, closed=True)
    w.tube(_ring(0.25, 0.008), 0.012, 8, closed=True)
    w.tube(_ring(0.045, 0.2, 24), 0.011, 8, closed=True)
    w.tube([(-0.045, 0, 0.2), (0.045, 0, 0.2)], 0.006, 6)
    lt = w.make("F1C_藤编吊灯", (13.75, 22.2, C - 0.7))
    kit.tag(lt, role="hanging", room=r, float_ok=True, label_zh="藤编吊灯")
    cd = kit.cylinder(0.006, 0.5, (13.75, 22.2, C - 0.5), None, M("铸铁_黑"), "F1C_吊灯线", segments=6)
    kit.tag(cd, role="hanging", float_ok=True)
    kit.light("point", (13.75, 22.2, C - 0.72), 30, 2700, size=0.1, name="F1C_光_阳光房", room=r)
    for fn, a, b, n in faces_of(r):
        if fn == "N":
            pa, pb, L, rot, t, ops = face_ops(a, b, n)
            for (oid, s, w, h, sl, sh, o) in ops:
                curtains(r, oid, w, h, sl, pa, t, n, s, rot)


# ------------------------------------------------------------------ 客卫
def toilets():
    rv, rw = "F1_WC1_V", "F1_WC1"
    kit.place("basin_marble", (10.62, 14.6, F), -90, label_zh="大理石洗手台", room=rv, clickable=True, collide=True)
    mirror_x(10.9 - FT, 14.6, F + 1.05, 0.62, 0.9, -1, rv, "洗手台镜")
    for dy in (-0.42, 0.42):
        sconce(10.9 - FT - 0.01, 14.6 + dy, F + 1.6, parts.yaw_for_outward(-1, 0), rv, "前室%+.1f" % dy)
    flush_light(9.0, 14.6, rv, 15)
    tw = kit.cylinder(0.08, 0.012, (7.5, 15.1 - FT - 0.03, F + 1.2), (90, 0, 0), M("黄铜_拉丝"), "F1C_毛巾环",
                      segments=16)
    kit.tag(tw, role="wall_mounted", float_ok=True, room=rv)
    # 客卫：马桶、黄铜扶手（L 形 + 活动扶手）、纸巾架、毛巾架、小凳、绿植、画
    kit.place("toilet_modern", (7.62, 18.9 - FT - 0.39, F), 0, label_zh="马桶", room=rw, clickable=True, collide=True)
    circ = [(0.017 * math.cos(a), 0.017 * math.sin(a)) for a in [i * math.pi / 6 for i in range(12)]]
    g1 = kit.sweep([(7.1 + FT + 0.06, 17.55, F + 0.7), (7.1 + FT + 0.06, 18.75, F + 0.7),
                    (7.1 + FT + 0.06, 18.75, F + 1.45)], circ, mat=M("黄铜_拉丝"), name="F1C_扶手_L形")
    g2 = kit.sweep([(8.12, 18.9 - FT, F + 0.75), (8.12, 18.15, F + 0.75)], circ, mat=M("黄铜_拉丝"),
                   name="F1C_扶手_活动")
    sup = cuboids("F1C_扶手座", [(7.1 + FT + 0.03, 17.55, F + 0.7, 0.06, 0.07, 0.07, 0),
                                 (7.1 + FT + 0.03, 18.75, F + 1.45, 0.06, 0.07, 0.07, 0),
                                 (8.12, 18.9 - FT - 0.03, F + 0.75, 0.08, 0.06, 0.12, 0)], M("黄铜_拉丝"))
    for o in (g1, g2, sup):
        kit.tag(o, role="wall_mounted", room=rw, float_ok=True, label_zh="黄铜扶手")
    ph = kit.cylinder(0.055, 0.12, (7.1 + FT + 0.07, 17.95, F + 0.62), (0, 90, 0), M("塑料_白"),
                      "F1C_卷纸", segments=16)
    kit.tag(ph, role="wall_mounted", room=rw, float_ok=True)
    # 石材洗手台（客卫里第二个洗手处，靠东墙）+ 镜
    vt = kit.beveled_box((0.55, 1.2, 0.06), (10.9 - FT - 0.275, 17.1, F + 0.82), None, M("台面_石材白"),
                         "F1C_客卫台面", anchor="bottom", width=0.01)
    cab = kit.beveled_box((0.5, 1.15, 0.62), (10.9 - FT - 0.25, 17.1, F + 0.2), None, M("胡桃木_深"), "F1C_客卫台下柜",
                          anchor="bottom", width=0.006)
    kit.tag(cab, room=rw, float_ok=True, role="wall_mounted", label_zh="挂墙台下柜")
    kit.tag(vt, room=rw, float_ok=True, role="wall_mounted", label_zh="石材台面")
    bowl = kit.lathe([(0, 0), (0.05, 0), (0.17, 0.08), (0.18, 0.13), (0.16, 0.13), (0.04, 0.02), (0, 0.02)], 32,
                     (10.9 - FT - 0.27, 17.1, F + 0.88), None, M("台面_石材白"), "F1C_台上盆")
    kit.tag(bowl, room=rw)
    tap = kit.sweep([(10.9 - FT - 0.03, 17.1, F + 0.88), (10.9 - FT - 0.03, 17.1, F + 1.12),
                     (10.9 - FT - 0.2, 17.1, F + 1.12), (10.9 - FT - 0.2, 17.1, F + 1.06)],
                    [(0.012 * math.cos(a), 0.012 * math.sin(a)) for a in [i * math.pi / 4 for i in range(8)]],
                    mat=M("黄铜_拉丝"), name="F1C_黄铜龙头")
    kit.tag(tap, room=rw, float_ok=True)
    mirror_x(10.9 - FT, 17.1, F + 1.2, 0.8, 1.0, -1, rw, "客卫镜")
    for dy in (-0.55, 0.55):
        sconce(10.9 - FT - 0.01, 17.1 + dy, F + 1.75, parts.yaw_for_outward(-1, 0), rw, "客卫%+.1f" % dy)
    tr = kit.sweep([(9.55, 18.9 - FT, F + 1.1), (9.55, 18.8, F + 1.1), (10.25, 18.8, F + 1.1), (10.25, 18.9 - FT, F + 1.1)],
                   circ, mat=M("黄铜_拉丝"), name="F1C_毛巾杆")
    kit.tag(tr, role="wall_mounted", room=rw, float_ok=True)
    tl = r5.cushion("F1C_挂毛巾", 0.6, 0.045, 0.52, r5.T["毛巾"], (9.9, 18.79, F + 0.62), r=0.02, n=4)
    kit.tag(tl, role="wall_mounted", room=rw, float_ok=True)
    r5.towel_stack(10.62, 16.72, F + 0.88, rw, yaw=90)
    b = r5.mark()
    r5.urn(10.66, 17.56, F + 0.88, rw, "F1C_客卫小花瓶", 0.45)
    r5.bouquet(10.66, 17.56, F + 1.03, 0.11, 0.14, 7, 6, rw, seed=11, scale=0.62)
    r5.grab(b, rw, "花瓶")
    r5.step_stool(10.02, 17.1, rw)
    seat = kit.lathe([(0.105, 0.0), (0.155, 0.0), (0.16, 0.012), (0.15, 0.026), (0.112, 0.026), (0.102, 0.012), (0.105, 0.0)],
                     28, (8.55, 18.9 - FT - 0.03, F + 0.62), (90, 0, 0), r5.painted("#8FC4E8", 0.25, "F1C_儿童圈蓝"),
                     "F1C_儿童马桶圈")
    kit.tag(seat, room=rw, role="wall_mounted", float_ok=True, label_zh="孩子用的马桶圈", clickable=True)
    hook = kit.cylinder(0.012, 0.06, (8.55, 18.9 - FT, F + 0.775), (90, 0, 0), M("黄铜_拉丝"), "F1C_马桶圈挂钩", segments=10)
    kit.tag(hook, room=rw, role="wall_mounted", float_ok=True)
    kit.place("rf_fern", (9.85, 15.95, F), 0, scale=0.7, label_zh="蕨类", room=rw)
    r5.painting(9.05, 18.9 - FT, -1, F + 1.72, 0.5, 0.4, 1, rw, "小画")
    flush_light(9.0, 17.1, rw, 25)


# ------------------------------------------------------------------ 检查图上下文、手机版
def build_context():
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    # 不载外壳 glb（嵌大贴图，上次出图进程约 8.3 GB），改用 kit.room_preview 生成一层这片的墙窗
    kit.room_preview(level="F1", bbox=[-22.0, -2.0, 22.0, 26.0])
    srcs = ["room_preview(F1, x -22~22, y -2~26)"]
    g = kit.box((200, 200, 0.1), (0, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
    return ",".join(srcs)


VIEWS = [
    ("01_客厅", (-10.5, 19.9, 1.6), (6, 23, 1.5), 18, "day", 0.9),
    ("02_进门右手看餐厅", (0, 0.9, 1.6), (6, 3, 1.6), 20, "day", 0.9),
    ("03_进门正前方看旋转楼梯", (0, 0.9, 1.6), (0, 12, 3.0), 20, "day", 0.9),
    ("04_进门左手看矮栅门打闹区", (0, 0.9, 1.6), (-6, 3, 1.3), 20, "day", 0.9),
    ("05_近景_壁炉沙发", (4.75, 24.2, 1.5), (4.75, 19.3, 1.2), 22, "day", 0.9),
    ("06_近景_西段衣柜换鞋凳", (-4.9, 0.8, 1.6), (-6.3, 4.3, 1.4), 18, "day", 0.9),
    ("07_阳光房", (11.9, 19.5, 1.6), (15.2, 24.2, 1.0), 18, "day", 0.9),
    ("08_客卫", (8.0, 15.35, 1.6), (9.8, 18.6, 0.9), 16, "day", 0.9),
    ("09_客厅夜景", (10.8, 20.0, 1.6), (-4, 23, 1.6), 18, "night", 1.6),
    ("10_客厅会客区", (8.6, 23.9, 1.55), (3.6, 20.3, 0.9), 20, "day", 0.9),
    ("11_客厅阅读角", (-6.6, 21.2, 1.5), (-10.3, 23.2, 1.1), 20, "day", 0.9),
    ("12_客厅落地门茶座", (-0.8, 21.2, 1.5), (-4.2, 24.0, 0.9), 20, "day", 0.9),
    ("13_客厅会客区夜景", (8.6, 23.9, 1.55), (3.6, 20.3, 0.9), 20, "night", 1.6),
    ("14_近景_北窗发财树", (11.45, 20.6, 1.7), (11.45, 24.6, 1.1), 18, "day", 0.9),   # 合装小修 A10
]


def compare(nm):
    """v1（_v1 目录）和本版同机位图左右拼一张：左 v1、右 v2。"""
    import numpy as np
    qa = os.path.join(ROOT, "qa", "modules", CODE)
    pa, pb = os.path.join(qa, "_v1", nm + ".png"), os.path.join(qa, nm + ".png")
    if not (os.path.exists(pa) and os.path.exists(pb)):
        return None
    ia, ib = bpy.data.images.load(pa), bpy.data.images.load(pb)
    w, h = ia.size
    a = np.empty(w * h * 4, np.float32)
    b = np.empty(w * h * 4, np.float32)
    ia.pixels.foreach_get(a)
    ib.pixels.foreach_get(b)
    a = a.reshape(h, w, 4)
    b = b.reshape(h, w, 4)
    sep = np.ones((h, 8, 4), np.float32)
    c = np.concatenate([a, sep, b], axis=1)
    out = bpy.data.images.new("cmp_" + nm, w * 2 + 8, h, alpha=True)
    out.pixels.foreach_set(c.ravel())
    p = os.path.join(qa, "对比_%s_左v1右v2.png" % nm)
    out.filepath_raw = p
    out.file_format = "PNG"
    out.save()
    for im in (ia, ib, out):
        bpy.data.images.remove(im)
    return p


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
    for nm in ("01_客厅", "05_近景_壁炉沙发", "09_客厅夜景"):
        p = compare(nm)
        if p:
            out.append(p)
    return out


WHOLE = ("F1C_藤编", "F1C_双人椅", "F1C_花瓶", "F1C_衣柜门", "F1C_吸顶灯", "F1C_台灯", "F1C_落地灯", "F1C_会客区落地灯",
         "F1C_花园沙发落地灯", "F1C_阅读角落地灯", "F1C_伞桶", "F1C_果盘", "F1C_茶碟", "F1C_茶杯", "F1C_壁灯罩", "chair_baroque",
         "F1C_茶壶", "F1C_门厅大花瓶", "F1C_茶几小花瓶", "F1C_客卫小花瓶", "F1C_阳光房小花瓶")


def _whole(o):
    return o.name.startswith(WHOLE)


def _whole_tris(coll):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in kit._objs(coll)
               if o.type == "MESH" and _whole(o))


def mobile_version(coll):
    """手机版：去掉水晶坠、镶板框、鞋；去倒角；网格再减面（>3000 面到 30%，其余 45%）。"""
    removed = 0
    strip_books(coll, False)
    for o in list(kit._objs(coll)):
        nm = o.data.name if o.type == "MESH" else ""
        half = o.type == "MESH" and nm.startswith(("F1C_花源_", "F1C_炭块", "F1C_柠檬", "F1C_弹珠", "F1C_水晶坠", "F1C_烛泡")) and (hash_i(o.name) % 2 == 0)
        if o.type == "MESH" and (half or nm.startswith("F1C_水晶坠") or o.name.startswith(
                ("F1C_镶板框", "F1C_鞋", "F1C_阳光房砖缝", "F1C_地毯流苏", "F1C_搭毯流苏", "F1C_扣子", "F1C_帘绑带", "F1C_门厅线框", "F1C_炭块", "F1C_备用木柴"))):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)
    # 比例乘 0.85 压回手机预算 34800；共用网格至少留网页版的 0.32
    # （网页版素材已减到 0.33，0.33×0.32 ≈ 0.106，对高精仍 ≥10%）；还超就只再减非共用件
    cnt = _mesh_users(coll)

    def pick(o, t):
        if t < 160 or _whole(o):
            return None
        r = (0.15 if t > 3000 else 0.26) * 0.85
        return max(r, 0.32) if cnt.get(o.data.name, 0) >= 2 else r
    n = decimate(coll, pick, "_手机")
    for it in range(6):
        tot = kit.stats(coll)["tris_total"] - _whole_tris(coll)
        if tot <= MOBILE_TRI:
            break
        cnt = _mesh_users(coll)
        red = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in kit._objs(coll)
                  if o.type == "MESH" and cnt.get(o.data.name, 0) < 2 and len(o.data.polygons) >= 30 and not _whole(o))
        f = max(0.3, min(0.95, 1.0 - (tot - MOBILE_TRI) * 1.5 / max(red, 1)))
        k = decimate(coll, lambda o, t, f=f, cnt=cnt: f if t >= 60 and cnt.get(o.data.name, 0) < 2 and not _whole(o) else None,
                     "_手机再减%d" % it)
        kit.log("手机版超预算 %d > %d：非共用件（≥60 面，共 %d 三角）再减到 %.2f（%d 个）" % (tot, MOBILE_TRI, red, f, k))
    kit.log("手机版：去掉 %d 个小件，减面网格 %d 个" % (removed, n))


MOBILE_TRI = 34800      # 总图 F1C 手机预算


def hash_i(name):
    tail = name.rsplit(".", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def _mesh_users(coll):
    cnt = {}
    for o in kit._objs(coll):
        if o.type == "MESH":
            cnt[o.data.name] = cnt.get(o.data.name, 0) + 1
    return cnt


def strip_books(coll, keep_top):
    """书只留看得见的面（书脊面朝北；网页版再留顶面）：贴图照旧，三角省三分之二以上。"""
    import bmesh
    for o in kit._objs(coll):
        if o.type != "MESH" or not o.name.startswith("F1C_书_"):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.normal_update()
        dead = [f for f in bm.faces if not (f.normal.y > 0.5 or (keep_top and f.normal.z > 0.5))]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data)
        bm.free()


WEB_TRI, WEB_MIN = 134000, 140     # 计划 4.1：F1C 电脑版 ≤135000


def _flat(o):
    return o.name.startswith(("F1C_地面", "F1C_墙", "F1C_吊顶", "F1C_踢脚", "F1C_门窗套", "F1C_护墙", "构件_", "F1C_门厅护墙", "F1C_门厅拼花", "F1C_地毯"))


def web_version(coll):
    """网页版（桌面）：素材大网格减到 40%，自建 >4000 面的网格减到 55%；高精版 .blend 已先存，不受影响。"""
    def pick(o, t):
        if _whole(o):
            return None
        if o.get("asset") and t > 1000:
            return 0.33
        if t > 2500:
            return 0.5
        return None
    strip_books(coll, True)
    n = decimate(coll, pick, "_网页")
    kit.log("网页版：减面网格 %d 个" % n)
    size = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    for it in range(4):                                   # 超预算就再减：只减摆件家具，墙地顶不动
        tot = kit.stats(coll)["tris_total"] - _whole_tris(coll)
        if tot <= WEB_TRI:
            break
        red = sum(size(o) for o in kit._objs(coll) if o.type == "MESH" and not _flat(o) and not _whole(o) and size(o) >= WEB_MIN)
        f = max(0.5, min(0.95, 1.0 - (tot - WEB_TRI) * 1.15 / max(red, 1)))
        k = decimate(coll, lambda o, t, f=f: f if t >= WEB_MIN and not _flat(o) and not _whole(o) else None, "_网页再减%d" % it)
        kit.log("网页版超预算 %d > %d：≥%d 面的摆件家具共 %d 三角，再减到 %.2f（%d 个）" % (tot, WEB_TRI, WEB_MIN, red, f, k))


def fix_frame_rough():
    """画框素材 fancy_picture_frame_01 的粗糙度贴图导出 WEBP 时丢了图源（glb 里贴图槽没有 source）。
    在源头断开这张贴图，粗糙度改常数 0.45（金漆木框的半光），底色和法线贴图照旧；画布材质不动。"""
    n = 0
    for m in bpy.data.materials:
        if m.name.split(".")[0] != "fancy_picture_frame_01" or not m.node_tree:
            continue
        for nd in m.node_tree.nodes:
            if nd.type != "BSDF_PRINCIPLED":
                continue
            for key in ("Roughness", "Metallic"):
                sock = nd.inputs[key]
                for lk in list(sock.links):
                    m.node_tree.links.remove(lk)
                    n += 1
            nd.inputs["Roughness"].default_value = 0.45
            nd.inputs["Metallic"].default_value = 0.0
    for m in bpy.data.materials:            # 断开后没人用的粗糙度贴图节点一起删，导出器不会再带空槽
        if m.name.split(".")[0] != "fancy_picture_frame_01" or not m.node_tree:
            continue
        for nd in list(m.node_tree.nodes):
            if nd.type in ("TEX_IMAGE", "SEPARATE_COLOR", "SEPRGB") and not any(o_.links for o_ in nd.outputs):
                m.node_tree.nodes.remove(nd)
    kit.log("画框粗糙度贴图断开 %d 处，改常数 0.45" % n)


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


# ------------------------------------------------------------------ 主程序
def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("ronly", "0")])
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    build_materials()
    load_openings()
    floors()
    ceilings()
    wall_finishes()
    crowns_skirtings()
    trims()
    foyer()
    foyer_wings()
    living_walls()
    living_furniture()
    sunroom()
    toilets()
    # 水晶坠、烛泡的源物体放在 z=-50（实例共用网格），删掉源物体只留实例
    for o in list(ROOT_COLL.all_objects):
        if o.location.z < -10:
            bpy.data.objects.remove(o, do_unlink=True)
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F1")
    fix_frame_rough()
    # 素材自带混合透明 → 抖动透明（EEVEE、网页排序稳）
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"
    r5.texturize_flat(ROOT_COLL)
    out_dir = getattr(args, "out", None) or os.path.join(ROOT, "blender", "out")
    user_no_render = getattr(args, "no_render", False)
    args.no_render = True
    if args.ronly == "1":
        build_context()
        render_views(args)
        return
    user_no_export = getattr(args, "no_export", False)
    args.no_export = True            # finish 只存高精 .blend、统计、越界、悬空；网页版减面后自己导
    st = kit.finish(CODE, ROOT_COLL, args)
    st["tris_total_hi"] = st.get("tris_total")
    st["tris_unique_hi"] = st.get("tris_unique")
    st["x_tex_hi"] = r5.textured_share(ROOT_COLL)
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
        r5.shrink_textures(ROOT_COLL, 1.0)
        st["x_tex_web"] = r5.textured_share(ROOT_COLL)
        winfo = kit.export_glb(os.path.join(out_dir, CODE + ".glb"), ROOT_COLL, root=CODE,
                               image_format="WEBP")
        sw = kit.stats(ROOT_COLL)
        st["tris_total"] = sw["tris_total"]
        st["tris_unique"] = sw["tris_unique"]
        st["n_images"] = sw.get("n_images")
        st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], glb=winfo)
        kit.log("网页版三角形 %d（去重 %d）" % (sw["tris_total"], sw["tris_unique"]))
        mobile_version(ROOT_COLL)
        r5.shrink_textures(ROOT_COLL, 0.5)
        r5.strip_maps(ROOT_COLL)
        info = kit.export_glb(os.path.join(out_dir, CODE + "-手机.glb"), ROOT_COLL, root=CODE,
                              image_format="WEBP")
        sm = kit.stats(ROOT_COLL)
        st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
        kit.log("手机版三角形 %d（去重 %d）" % (sm["tris_total"], sm["tris_unique"]))
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    st["x_peak_rss_mb"] = round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)
    kit.log("本进程峰值内存 %.1f MB" % st["x_peak_rss_mb"])
    p = os.path.join(out_dir, CODE + ".stats.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("F1C 完成：三角 %s，越界 %d，悬空 %d，替身 %d" % (st.get("tris_total"), len(st["zone_check"].get("outside") or []),
                                               len(st.get("floating") or []), len(st.get("placeholders") or [])))


main()

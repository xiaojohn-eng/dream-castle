# -*- coding: utf-8 -*-
"""
F1A.py —— 梦想城堡别墅 · 一层·餐厨组（第 2 版建模，第 3 波）

范围：餐厅 F1_DINING、东南塔早餐圆厅 F1_TSE、备餐间 F1_SERVERY、备餐储藏间（冷库）F1_PANTRY、厨房 F1_KITCHEN、
     后门厅·洗衣·洗爪 F1_MUD、花园卫生间 F1_WC2、东北塔花园茶室 F1_TNE、东楼梯塔底层 F1_STAIR_E。
只做：面层地面（0.03）、墙面饰面（0.02，贴结构面，按总图洞口开洞）、吊顶、线脚、装饰门套、家具、灯、摆件。
墙、门窗洞、门窗框扇归 SHELL_A/SHELL_B；楼梯塔石梯归 SHELL_A。检查图用 kit.room_preview 生成墙窗（不载外壳 glb）。
做法照抄 F1C.py 的小工具（只读抄写，没有 import 别人的脚本）。
产物：blender/out/F1A.blend .glb F1A-手机.glb F1A.stats.json；检查图 qa/modules/F1A/
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/F1A.py" -- [--quick] [--no-render] [--views 01,02]
"""
import json
import math
import os
import sys

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy   # noqa: E402
import kit   # noqa: E402
import mat   # noqa: E402
import parts  # noqa: E402
import plan  # noqa: E402

CODE = "F1A"
NAME_ZH = "一层·餐厨组"
F = 0.15          # 一层完成面
C = 4.55          # 一层吊顶底
FT = 0.02         # 墙面饰面厚
ROOT_COLL = None
ROOMS = ["F1_DINING", "F1_TSE", "F1_SERVERY", "F1_PANTRY", "F1_KITCHEN", "F1_MUD", "F1_WC2", "F1_TNE"]
STAIR = "F1_STAIR_E"


def M(n):
    return mat.get(n)


CREAM = WALLC = BUTTER = SAGE = COPPER = BRONZE = NAVY = BLACKGLASS = CERAMIC = WOODW = DRAPE = None
OAKSEAT = WICKER = KRAFT = CHAIRFAB = None
COLORS = {}


def build_materials():
    global CREAM, WALLC, BUTTER, SAGE, COPPER, BRONZE, NAVY, BLACKGLASS, CERAMIC, WOODW, DRAPE, OAKSEAT, WICKER, KRAFT
    CREAM = mat.paint("#EEE5D1", 0.42, name="F1A_奶油白护墙漆")
    WALLC = mat.paint("#F4EEE2", 0.85, name="F1A_奶白墙面", plaster=True)
    BUTTER = mat.paint("#F2E5C2", 0.85, name="F1A_黄油色墙面", plaster=True)
    SAGE = mat.paint("#CDD6C3", 0.85, name="F1A_鼠尾草绿墙面", plaster=True)
    COPPER = mat.paint("#B8693D", 0.26, name="F1A_紫铜_亮", metallic=1.0)
    BRONZE = mat.paint("#8E6A3C", 0.34, name="F1A_古铜", metallic=1.0)
    NAVY = mat.paint("#243553", 0.22, name="F1A_法式灶珐琅蓝", coat=0.6)
    BLACKGLASS = mat.paint("#0C0C0E", 0.06, name="F1A_黑晶玻璃面", coat=1.0)
    CERAMIC = mat.paint("#F5F3EE", 0.12, name="F1A_白陶瓷", coat=1.0)
    WOODW = mat.paint("#F1ECE2", 0.38, name="F1A_路易白漆框")
    DRAPE = mat.paint("#D6C7A8", 0.85, name="F1A_香槟色丝绒帘")
    global CHAIRFAB
    CHAIRFAB = mat.paint("#CDB892", 0.9, name="F1A_椅面香槟布")
    OAKSEAT = M("白橡木")
    WICKER = mat.paint("#A57B45", 0.85, name="F1A_藤编")
    KRAFT = mat.paint("#B89466", 0.8, name="F1A_牛皮纸盒")
    for k, (h, r) in {"黄": ("#E8B92E", 0.5), "红": ("#C23B2E", 0.5), "橄榄": ("#5E6B3A", 0.6), "藏青": ("#26324A", 0.6),
                      "苹果红": ("#B5281F", 0.35), "苹果绿": ("#8DB13A", 0.4), "柠檬": ("#EFD33A", 0.4),
                      "橙": ("#E8862A", 0.4), "梨": ("#C9C25A", 0.45), "面包": ("#C98B47", 0.7),
                      "意面": ("#E9CF86", 0.7), "豆": ("#7A4A2A", 0.6), "米": ("#EFEDE6", 0.8), "番茄": ("#C8331F", 0.4),
                      "胡萝卜": ("#E37A1E", 0.6), "叶绿": ("#4F7A2E", 0.6), "土豆": ("#B99467", 0.85),
                      "毛巾白": ("#F2F0EA", 0.95), "毛巾蓝": ("#7E9CB8", 0.95), "狗垫": ("#8A6E57", 0.95),
                      "黑板": ("#2C3530", 0.9), "粉笔": ("#F4F1E6", 0.9), "橡木本色": ("#B38B5D", 0.55),
                      "冷库白": ("#E9ECEE", 0.35), "果汁": ("#F0A030", 0.1), "牛奶": ("#F7F5EE", 0.3),
                      "蜡": ("#F4EBD8", 0.6), "椰棕": ("#8C6A44", 0.95), "蓝白瓷": ("#3B5C9A", 0.2),
                      "陶盆": ("#B5683F", 0.75), "黄麻": ("#C7B28A", 0.95), "玫瑰灰": ("#C7A3A0", 0.9)}.items():
        COLORS[k] = mat.paint(h, r, name="F1A_" + k)


# ------------------------------------------------------------------ 小工具（照抄 F1C）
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


def src_at(o):
    """把源物体挪到 z=-50（只给链接复制用，最后删掉源物体）。"""
    o.location.z -= 50
    return o


def D(src, loc, rot=0, **tags):
    o = kit.dup(src, (loc[0], loc[1], loc[2]), rot)
    tags.setdefault("float_ok", True)
    kit.tag(o, **tags)
    return o


def rrect(x0, y0, x1, y1, r, n=10):
    """圆角矩形（逆时针）。"""
    pts = []
    for (cx, cy, a0) in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def potato_sack(x, y, rz, seed):
    """鼓肚、扎口、翻边的土豆麻袋，口里露几个土豆。占地和原来的方块一样（0.38×0.30×0.45）。"""
    S = 40
    lv = ((0.0, 0.78), (0.012, 0.88), (0.07, 0.96), (0.22, 0.99), (0.42, 0.95), (0.60, 0.87), (0.73, 0.70), (0.80, 0.46),
          (0.835, 0.34), (0.87, 0.34), (0.93, 0.50), (0.985, 0.60), (1.0, 0.56), (0.97, 0.46), (0.90, 0.34))
    vs, fs = [], []
    for j, (h, k) in enumerate(lv):
        for i in range(S):
            a = i / S * math.tau
            c, s = math.cos(a), math.sin(a)
            w = 1 + 0.035 * math.sin(a * 7 + h * 11 + seed * 2) * min(1.0, h * 2) + 0.025 * math.sin(a * 3 - h * 19 + seed)
            if 0.82 < h < 0.89:
                w = 1 + 0.03 * math.sin(a * 13)
            px = math.copysign(abs(c) ** 0.8, c) * 0.19 * k * w * 0.97
            py = math.copysign(abs(s) ** 0.8, s) * 0.15 * k * w * 0.97
            sag = 0.012 * math.sin(a * 5 + seed) if h > 0.9 else 0.0
            vs.append((px, py, h * 0.44 + sag))
    for j in range(len(lv) - 1):
        for i in range(S):
            a, b = j * S + i, j * S + (i + 1) % S
            fs.append((a, b, b + S, a + S))
    fs.append(tuple(range(S))[::-1])
    fs.append(tuple(range((len(lv) - 1) * S, len(lv) * S)))
    body = mk_mesh("sack", vs, fs, M("亚麻布_本色"))
    for p in body.data.polygons:
        p.use_smooth = True
    kit.uv_world_box(body)
    rope = mat.paint("#6E5332", 0.9, name="F1A_麻绳")
    circ = [(0.0065 * math.cos(q), 0.0065 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    neck = [(0.19 * 0.34 * 0.99 * math.copysign(abs(math.cos(a)) ** 0.8, math.cos(a)),
             0.15 * 0.34 * 0.99 * math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a)), 0.851 * 0.44) for a in [i / 24 * math.tau for i in range(24)]]
    ps = [body, kit.sweep(neck, circ, closed=True, mat=rope, name="rope"),
          kit.sweep([(0.0, -0.052, 0.375), (0.012, -0.078, 0.35), (0.02, -0.098, 0.30)], circ, mat=rope, name="tail")]
    spud = mat.paint("#B08D57", 0.8, name="F1A_土豆皮")
    for n, (dx, dy, dz, tilt) in enumerate(((0.0, 0.0, 0.0, 70), (0.045, 0.01, -0.006, 40), (-0.045, -0.006, -0.008, 110), (0.012, -0.028, -0.012, 85),
                                             (-0.018, 0.03, -0.01, 55))):
        ps.append(kit.lathe([(0, -0.032), (0.018, -0.027), (0.028, -0.008), (0.027, 0.012), (0.017, 0.028), (0, 0.032)], 14,
                            (dx, dy, 0.415 + dz), (tilt, 15 * n, 40 * n), spud, "spud"))
    o = join(ps, "F1A_麻袋")
    bpy.context.view_layer.update()
    o.data.transform(o.matrix_world)
    o.matrix_world = o.matrix_world.__class__.Identity(4)
    o.location, o.rotation_euler = (x, y, F), (0, 0, math.radians(rz))
    return o


def slab_hole(x0, y0, x1, y1, z, t, hole, m, name, room, label=None):
    """带洞台面（水槽从洞里看得见）。hole = 多边形点列。"""
    o = kit.extrude_polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z, z + t, m, name, holes=[hole])
    kit.bevel(o, 0.003, 2)      # v3：台面直角磨 3 毫米小圆边
    kit.tag(o, room=room, label_zh=label or "大理石台面", collide=True)
    return o


# ------------------------------------------------------------------ 房间结构面（照总图墙中线 + 墙厚算）
WALLS = []
FACES = {}      # room -> (face_poly, [(名, a, b, n)])
OPS = {}        # room -> {id: op}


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
    WALLS.extend(plan.walls("F1"))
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
    OPS[STAIR] = {o["id"]: o for o in plan.openings(room_id=STAIR)}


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
    fv = FACES[rid][0]
    return plan.polygon_centroid(fv)


# ------------------------------------------------------------------ 公共：地面、饰面、吊顶、线脚、门套
WALL_MAT = {}


def floors():
    for r in ROOMS + [STAIR]:
        rr = plan.room(r)
        m = mat.finish(rr["floor_finish"])
        fl = kit.polygon_floor(rr["polygon"], F, 0.03, mat=m, name="F1A_地面_" + r)
        kit.tag(fl, role="floor", room=r, level="F1", collide=True, label_zh=rr.get("name_zh", r) + "地面",
                x_finish=rr["floor_finish"])


def versailles():
    """餐厅凡尔赛拼花：1.1 m 方格的边框条 + 每格对角交叉条（库里没有凡尔赛贴图，用浅白橡木条压在人字拼上）。"""
    r = "F1_DINING"
    cell = 1.1
    bx = []
    x0, x1, y0, y1, xc, yc = 7.12, 23.68, 0.32, 8.88, 20.38, 3.62    # (xc,yc) = 东南塔角让出的角
    x = x0
    while x <= x1 + 1e-6:
        ya = yc if x > xc else y0
        bx.append((x, (ya + y1) / 2, F + 0.00075, 0.06, y1 - ya, 0.0015, 0))
        x += cell
    y = y0
    while y <= y1 + 1e-6:
        xb = x1 if y > yc else xc
        bx.append(((x0 + xb) / 2, y, F + 0.00075, xb - x0, 0.06, 0.0015, 0))
        y += cell
    d = []
    x = x0
    while x + cell <= x1 + 1e-6:
        y = y0
        while y + cell <= y1 + 1e-6:
            if not (x + cell > xc and y < yc):
                for a in (45, -45):
                    d.append((x + cell / 2, y + cell / 2, F + 0.0005, cell * 1.414 - 0.08, 0.035, 0.001, a))
            y += cell
        x += cell
    o = cuboids("F1A_凡尔赛拼花框条", bx, M("白橡木"))
    o2 = cuboids("F1A_凡尔赛拼花交叉条", d, M("白橡木"))
    for q in (o, o2):
        kit.tag(q, role="floor", room=r, label_zh="凡尔赛拼花")


def ceilings():
    for r in ROOMS:
        fv = FACES[r][0]
        c = kit.polygon_floor(fv, C + 0.02, 0.02, mat=M("灰泥_白"), name="F1A_吊顶_" + r)
        kit.tag(c, role="ceiling", room=r, level="F1")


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
                o = kit.wall(p0, p1, F, C, FT, opl, mat=m, name="F1A_墙饰面_%s_%s" % (r, fn))
            except Exception as e:      # noqa: BLE001
                kit.warn("墙饰面 %s %s 没建成：%s" % (r, fn, e))
                continue
            kit.tag(o, role="wall", room=r, level="F1", x_finish="墙面饰面 0.02")


def crowns_skirtings(no_skirt=()):
    for r in ROOMS:
        fv = FACES[r][0]
        cx, cy = room_center(r)
        path = [(p[0], p[1], C) for p in fv]
        # 顶角线贴饰面：往里收 FT
        sh = []
        for i, p in enumerate(fv):
            sh.append((p[0] + (cx - p[0]) * 0.0, p[1] + (cy - p[1]) * 0.0, C))
        path = _inset(fv, FT)
        cr = parts.crown([(p[0], p[1], C) for p in path] + [(path[0][0], path[0][1], C)], center=(cx, cy),
                         name="F1A_顶角线_" + r, room=r)
        kit.tag(cr, float_ok=True)
        if r in no_skirt:
            continue
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for s0, s1 in free_intervals(L, ops, 0.02, cond=lambda q: q[4] < 0.05):
                q0 = P(pa, t, n, s0, FT)
                q1 = P(pa, t, n, s1, FT)
                sk = parts.skirting([(q0[0], q0[1], F), (q1[0], q1[1], F)], center=(cx, cy),
                                    name="F1A_踢脚_%s_%s" % (r, fn), room=r)
                kit.tag(sk, float_ok=True)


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


def trims():
    for r in ROOMS:
        for fn, a, b, n in FACES[r][1]:
            pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
            for (oid, s, w, h, sl, sh, o, clipped) in ops:
                if clipped:
                    continue
                p = P(pa, t, n, s, FT)
                z = F + sl
                cs = parts.casing(w, h, arch=(sh == "arch"), wall_t=0.24, both_sides=False,
                                  loc=(p[0], p[1], z), rot_deg=rot, name="F1A_门窗套_%s_%s" % (r, oid), room=r)
                kit.tag(cs, float_ok=True)
                if sl > 0.3:
                    q = P(pa, t, n, s, FT + 0.06)
                    sb = kit.beveled_box((w + 0.16, 0.14, 0.035), (q[0], q[1], z - 0.035), rot, M("白大理石"),
                                         "F1A_窗台板_%s" % oid, anchor="bottom", width=0.006)
                    kit.tag(sb, role="trim", room=r, float_ok=True)


def wainscots(r, h=0.95, under_win=True, panel_w=0.6, upper=False, label="奶油白护墙板"):
    """护墙板：门洞让开；窗下做矮护墙板；upper=True 时上部加镶板框（法式 boiserie）。"""
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for s0, s1 in free_intervals(L, ops, 0.1, cond=lambda q: q[4] < h + 0.02):
            q = P(pa, t, n, s0, FT)
            ws = parts.wainscot(s1 - s0, h, panel_w=panel_w, loc=(q[0], q[1], F), rot_deg=rot,
                                name="F1A_护墙板_%s_%s" % (r, fn), room=r)
            kit.tag(ws, float_ok=True, label_zh=label)
        if under_win:
            for (oid, s, w, hh, sl, sh, o, cl) in ops:
                if 0.3 < sl < h + 0.02:
                    q = P(pa, t, n, s - w / 2 - 0.02, FT)
                    ws = parts.wainscot(w + 0.04, sl - 0.04, panel_w=w / 2 + 0.02, loc=(q[0], q[1], F), rot_deg=rot,
                                        name="F1A_窗下护墙板_%s" % oid, room=r)
                    kit.tag(ws, float_ok=True, label_zh=label)
        if upper:
            bx = []
            for s0, s1 in free_intervals(L, ops, 0.16):
                Lf = s1 - s0
                if Lf < 0.6:
                    continue
                k = max(1, int(round(Lf / 1.3)))
                g = 0.22
                pw = (Lf - g * (k + 1)) / k
                if pw < 0.3:
                    continue
                for i in range(k):
                    c0 = s0 + g + i * (pw + g)
                    zb, zt = F + h + 0.3, C - 0.45
                    sw = 0.045
                    for (sa, sb_, za, zb2) in ((c0, c0 + pw, zb, zb + sw), (c0, c0 + pw, zt - sw, zt),
                                               (c0, c0 + sw, zb, zt), (c0 + pw - sw, c0 + pw, zb, zt)):
                        q = P(pa, t, n, (sa + sb_) / 2, FT + 0.009)
                        bx.append((q[0], q[1], (za + zb2) / 2, sb_ - sa, 0.018, zb2 - za, rot))
            if bx:
                o = cuboids("F1A_镶板框_%s_%s" % (r, fn), bx, CREAM)
                kit.tag(o, role="trim", room=r, float_ok=True, label_zh="护墙镶板线")


def recolor_wainscot():
    done = set()
    for o in kit._objs(ROOT_COLL):
        if o.type == "MESH" and o.name.startswith(("F1A_护墙板", "F1A_窗下护墙板")) and o.data.name not in done:
            done.add(o.data.name)
            for i, m in enumerate(o.data.materials):
                if m and (m.name.startswith("漆_白") or "白" in m.name):
                    o.data.materials[i] = CREAM


def curtains(r, oid, w, h, sl, pa, t, n, s, rot, m):
    top = min(F + sl + h + 0.18, C - 0.12)
    off = FT + 0.13
    q = P(pa, t, n, s, off)
    rod = kit.cylinder(0.014, w + 1.2, (q[0] - t[0] * (w / 2 + 0.6), q[1] - t[1] * (w / 2 + 0.6), top),
                       (0, 90, rot), M("黄铜_拉丝"), "F1A_帘杆_" + oid, segments=10)
    kit.tag(rod, role="wall_mounted", room=r, float_ok=True)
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
        cu = mk_mesh("F1A_窗帘_%s_%d" % (oid, sg), vs, fs, m)
        kit.tag(cu, role="wall_mounted", room=r, float_ok=True, label_zh="丝绒窗帘")
        # 帘带：窗帘中腰收一下
        tb = P(pa, t, n, sc, off + 0.04)
        tie = kit.box((pw * 0.7, 0.05, 0.05), (tb[0], tb[1], F + 1.0), rot, M("黄铜_拉丝"), "F1A_帘带_" + oid)
        kit.tag(tie, role="wall_mounted", room=r, float_ok=True)


# ------------------------------------------------------------------ 灯
CRYSTAL = BULB = None


def _bulb_srcs():
    global CRYSTAL, BULB
    if BULB is None:
        r, h = 0.016, 0.04
        vs = [(0, 0, 0), (0, 0, -h * 2), (r, 0, -h), (-r, 0, -h), (0, r, -h), (0, -r, -h)]
        fs = [(0, 2, 4), (0, 4, 3), (0, 3, 5), (0, 5, 2), (1, 4, 2), (1, 3, 4), (1, 5, 3), (1, 2, 5)]
        CRYSTAL = mk_mesh("F1A_铜灯水晶坠", vs, fs, M("玻璃_清"))
        CRYSTAL.location = (0, 0, -50)
        BULB = kit.lathe([(0, 0), (0.012, 0.008), (0.016, 0.03), (0.01, 0.05), (0, 0.065)], 10, (0, 0, -50), None,
                         M("灯泡_暖白"), "F1A_烛泡")


def copper_chandelier(x, y, r, room, drop, arms, power, name, metal=None, crystals=True):
    """铜质大吊灯：吊盘、吊杆、车削灯柱、两层 S 形灯臂、烛台灯头、少量水晶坠。"""
    _bulb_srcs()
    G = metal or BRONZE
    zr = C - drop
    z2 = zr + 0.36
    r2 = r * 0.55
    a2 = max(4, arms // 2)
    objs = [kit.lathe([(0, 0), (0.12, 0), (0.11, -0.06), (0.02, -0.09), (0, -0.09)], 24, (x, y, C), None, G, "a"),
            kit.cylinder(0.012, C - zr - 0.44, (x, y, zr + 0.44), None, G, "b", segments=12),
            kit.lathe([(0, -0.024), (0.04, -0.024), (0.072, -0.008), (0.072, 0.012), (0.03, 0.03), (0, 0.03)], 40, (x, y, zr + 0.46), None, G, "hub")]
    col = [(0, 0), (0.045, 0.0), (0.1, 0.05), (0.055, 0.12), (0.04, 0.22), (0.08, 0.3), (0.045, 0.38), (0.035, 0.5),
           (0.07, 0.56), (0.03, 0.66), (0, 0.66)]
    objs.append(kit.lathe(col, 20, (x, y, zr - 0.2), None, G, "c"))
    objs.append(kit.lathe([(0, 0), (0.07, 0.02), (0.035, 0.11), (0, 0.13)], 16, (x, y, zr - 0.33), None, G, "d"))
    rr_ = 0.014
    tor = [(r * 0.98 + rr_ * math.cos(q), rr_ * math.sin(q)) for q in [i * math.pi / 4 for i in range(9)]]
    objs.append(kit.lathe(tor, 72, (x, y, zr - 0.05), None, G, "ring"))
    circ = [(0.01 * math.cos(q), 0.01 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    cand = []
    for (rr, zz, k, off) in ((r, zr, arms, 0.0), (r2, z2, a2, math.pi / a2)):
        for i in range(k):
            a = 2 * math.pi * i / k + off
            ca, sa = math.cos(a), math.sin(a)
            path = [(x + 0.06 * ca, y + 0.06 * sa, zz + 0.1), (x + 0.4 * rr * ca, y + 0.4 * rr * sa, zz - 0.09),
                    (x + 0.8 * rr * ca, y + 0.8 * rr * sa, zz - 0.07), (x + rr * ca, y + rr * sa, zz)]
            objs.append(kit.sweep(path, circ, mat=G, name="e"))
            px, py = x + rr * ca, y + rr * sa
            objs.append(kit.cylinder(0.024, 0.03, (px, py, zz), None, G, "f", segments=10, r_top=0.036))
            objs.append(kit.cylinder(0.013, 0.11, (px, py, zz + 0.03), None, COLORS["蜡"], "g", segments=8))
            cand.append((px, py, zz + 0.14))
    cry = []
    if crystals:
        for i in range(arms):
            a0 = 2 * math.pi * i / arms
            a1 = 2 * math.pi * (i + 1) / arms
            for k in range(1, 5):
                u = k / 5
                a = a0 + (a1 - a0) * u
                cry.append((x + r * 0.98 * math.cos(a), y + r * 0.98 * math.sin(a), zr - 0.07 - 0.1 * math.sin(math.pi * u)))
    for (px, py, pz) in cry:      # v3：每颗坠子一根细铜丝，从灯圈垂下来
        objs.append(kit.cylinder(0.0016, zr - 0.05 - pz, (px, py, pz), None, G, "w", segments=5))
    body = join(objs, "F1A_%s_%s_%.1f" % (name, room, x))
    kit.tag(body, role="hanging", room=room, float_ok=True, label_zh=name, clickable=True)
    for p in cand:
        kit.tag(kit.dup(BULB, p), role="light", float_ok=True)
    for p in cry:
        kit.tag(kit.dup(CRYSTAL, p), role="hanging", float_ok=True)
    kit.light("point", (x, y, zr + 0.12), power, 2700, size=0.25, name="F1A_光_%s_%.1f" % (name, x), room=room)
    kit.light("point", (x, y, z2 + 0.12), power * 0.35, 2700, size=0.15, name="F1A_光_%s上层_%.1f" % (name, x), room=room)


def medallion(x, y, room, r=0.5):
    ro = kit.lathe([(0, 0), (r, 0), (r - 0.03, -0.02), (r * 0.68, -0.035), (r * 0.28, -0.05), (0, -0.055)], 40,
                   (x, y, C), None, M("灰泥_白"), "F1A_灯盘圆花")
    kit.tag(ro, role="ceiling", room=room, float_ok=True)


def flush_light(x, y, room, power=25, name=""):
    o = kit.lathe([(0, 0), (0.2, 0), (0.19, -0.04), (0.12, -0.11), (0, -0.12)], 32, (x, y, C), None,
                  M("玻璃_磨砂"), "F1A_吸顶灯_" + room)
    rim = kit.lathe([(0.205, 0.0), (0.205, -0.02), (0.19, -0.02), (0.19, 0)], 32, (x, y, C), None,
                    M("黄铜_拉丝"), "F1A_吸顶灯圈_" + room)
    kit.tag(o, role="light", room=room, float_ok=True, label_zh="吸顶灯")
    kit.tag(rim, role="hanging", room=room, float_ok=True)
    kit.light("point", (x, y, C - 0.2), power, 2900, size=0.12, name="F1A_光_吸顶_%s%s" % (room, name), room=room)


def pendant(x, y, z_bot, room, name, power=20, metal=None):
    """厨房岛台灯笼吊灯：铜罩 + 玻璃灯笼 + 吊杆。"""
    G = metal or COPPER
    ps = [kit.cylinder(0.008, C - z_bot - 0.36, (x, y, z_bot + 0.36), None, G, "a", segments=8),
          kit.lathe([(0, 0), (0.17, 0), (0.16, 0.02), (0.06, 0.08), (0.015, 0.1), (0, 0.1)], 24, (x, y, z_bot + 0.3), None,
                    G, "b"),
          kit.cylinder(0.13, 0.015, (x, y, z_bot), None, G, "c", segments=24),
          kit.lathe([(0, 0), (0.035, 0), (0.035, 0.06), (0, 0.06)], 12, (x, y, C - 0.06), None, G, "d")]
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        ps.append(kit.cylinder(0.006, 0.29, (x + 0.125 * math.cos(a), y + 0.125 * math.sin(a), z_bot + 0.012), None,
                               G, "e", segments=6))
    ps.append(kit.cylinder(0.008, 0.09, (x, y, z_bot + 0.22), None, G, "stem", segments=8))
    body = join(ps, "F1A_" + name)
    kit.tag(body, role="hanging", room=room, float_ok=True, label_zh=name, clickable=True)
    gl = kit.cylinder(0.12, 0.29, (x, y, z_bot + 0.012), None, M("玻璃_清"), "F1A_灯笼玻璃", segments=24, cap=False)
    kit.tag(gl, role="glass", room=room, float_ok=True)
    bl = kit.lathe([(0, 0), (0.03, 0.02), (0.035, 0.06), (0.02, 0.1), (0, 0.11)], 12, (x, y, z_bot + 0.12), None,
                   M("灯泡_暖白"), "F1A_灯笼灯泡")
    kit.tag(bl, role="light", room=room, float_ok=True)
    kit.light("point", (x, y, z_bot + 0.18), power, 2700, size=0.06, name="F1A_光_" + name, room=room)


def sconce(x, y, z, rot, room, name, metal=None):
    G = metal or M("黄铜_拉丝")
    back = kit.beveled_box((0.1, 0.02, 0.16), (x, y, z), rot, G, "F1A_壁灯座_" + name, width=0.004)
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    nx, ny = s, -c
    shade = kit.cylinder(0.06, 0.13, (x + nx * 0.11, y + ny * 0.11, z + 0.02), None, M("灯罩_暖白"),
                         "F1A_壁灯罩_" + name, segments=20, r_top=0.045)
    arm = kit.box((0.015, 0.1, 0.015), (x + nx * 0.06, y + ny * 0.06, z), rot, G, "F1A_壁灯臂_" + name)
    for o in (back, shade, arm):
        kit.tag(o, role="wall_mounted", room=room, float_ok=True)
    kit.light("point", (x + nx * 0.11, y + ny * 0.11, z + 0.08), 8, 2700, size=0.05, name="F1A_光_壁灯_" + name,
              room=room)


def mirror(x, y, z0, w, h, rot, room, name, frame_mat=None):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    nx, ny = s, -c
    fr = kit.beveled_box((w, 0.05, h), (x + nx * 0.025, y + ny * 0.025, z0), rot, frame_mat or M("金属_金色"),
                         "F1A_镜框_" + name, anchor="bottom", width=0.012)
    gl = kit.box((w - 0.14, 0.006, h - 0.14), (x + nx * 0.053, y + ny * 0.053, z0 + 0.07), rot, M("镜面"),
                 "F1A_镜面_" + name, anchor="bottom")
    for o in (fr, gl):
        kit.tag(o, role="wall_mounted", room=room, float_ok=True, label_zh=name)


def vase_flowers(x, y, z, room, name, scale=0.32, vmat=None):
    v = kit.lathe([(0, 0), (0.07, 0), (0.1, 0.06), (0.11, 0.15), (0.07, 0.25), (0.08, 0.3), (0.075, 0.3)], 28,
                  (x, y, z), None, vmat or CERAMIC, "F1A_花瓶_" + name)
    kit.tag(v, room=room, label_zh="花瓶")
    fl = kit.place("shrub_hydrangea", (x, y, z + 0.22), 0, scale=scale, label_zh="绣球插花", room=room)
    kit.tag(fl, float_ok=True)


def potted(asset, x, y, room, label, scale=1.0, r=0.22, h=0.38, rot=0):
    """没带盆的植物素材：先做一个陶盆（盆里一层土），植物种在盆口。"""
    pt = kit.lathe([(0, 0), (r * 0.72, 0), (r, h * 0.9), (r * 1.08, h * 0.92), (r * 1.08, h), (r * 0.96, h), (r * 0.9, h * 0.9),
                    (0, h * 0.9)], 28, (x, y, F), None, COLORS["陶盆"], "F1A_花盆")
    kit.tag(pt, room=room, label_zh="花盆", collide=True)
    o = kit.place(asset, (x, y, F + h * 0.9), rot, scale=scale, label_zh=label, room=room)
    kit.tag(o, float_ok=True)
    return o


# ------------------------------------------------------------------ 家具小件
def louis_legs(x, y, rot, L, D_, h, name, n_mid=False, m=None):
    tr = TR(x, y, rot)
    ps = []
    xs = [-L / 2 + 0.05, L / 2 - 0.05] + ([0.0] if n_mid else [])
    for lx in xs:
        for ly in (-D_ / 2 + 0.05, D_ / 2 - 0.05):
            p = tr(lx, ly)
            ps.append(kit.cylinder(0.016, h, (p[0], p[1], F), None, m or WOODW, "l", segments=10, r_top=0.028))
            ps.append(kit.cylinder(0.024, 0.025, (p[0], p[1], F + h - 0.07), None, M("金属_金色"), "k", segments=10))
    return join(ps, name)


def louis_seat(x, y, rot, L, D_, fab, label, room, back_h=0.95, arm=True, pillows=()):
    tr = TR(x, y, rot)
    ps = [louis_legs(x, y, rot, L, D_, 0.28, "legs", n_mid=L > 1.4)]
    p = tr(0, 0)
    ps.append(kit.beveled_box((L, D_, 0.1), (p[0], p[1], F + 0.27), rot, WOODW, "rail", anchor="bottom", width=0.015))
    p = tr(0, -0.03)
    ps.append(kit.beveled_box((L - 0.1, D_ - 0.16, 0.13), (p[0], p[1], F + 0.36), rot, fab, "seat", anchor="bottom",
                              width=0.045, segments=3))
    yb = D_ / 2 - 0.06
    p = tr(0, yb)
    ps.append(kit.beveled_box((L - 0.1, 0.09, back_h - 0.44), (p[0], p[1], F + 0.4), rot, fab, "back",
                              anchor="bottom", width=0.035, segments=3))
    circ = [(0.022 * math.cos(q), 0.022 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    hx = L / 2 - 0.03
    path = [(-hx, yb, F + 0.38), (-hx, yb, F + back_h - 0.12), (-hx + 0.12, yb, F + back_h), (hx - 0.12, yb, F + back_h),
            (hx, yb, F + back_h - 0.12), (hx, yb, F + 0.38)]
    ps.append(kit.sweep([(*tr(px, py), pz) for (px, py, pz) in path], circ, mat=WOODW, name="frame"))
    if arm:
        for sx in (-1, 1):
            ax = sx * (L / 2 - 0.045)
            pf, pb = tr(ax, -D_ / 2 + 0.07), tr(ax, yb)
            ps.append(kit.sweep([(pf[0], pf[1], F + 0.36), (pf[0], pf[1], F + 0.64), (pb[0], pb[1], F + 0.66)], circ,
                                mat=WOODW, name="armrail"))
            p = tr(ax, -0.02)
            ps.append(kit.beveled_box((0.07, D_ - 0.24, 0.24), (p[0], p[1], F + 0.38), rot, fab, "armpad",
                                      anchor="bottom", width=0.02))
    o = join(ps, "F1A_%s" % label)
    if room:
        kit.tag(o, room=room, label_zh=label, clickable=True, collide=True)
    for (px, pm) in pillows:
        p = tr(px, yb - 0.12)
        pl = kit.beveled_box((0.38, 0.12, 0.38), (p[0], p[1], F + 0.46), (-14, 0, rot), pm, "F1A_抱枕",
                             anchor="bottom", width=0.05, segments=3)
        kit.tag(pl, room=room, label_zh="抱枕", float_ok=True)
    return o


CHAIR_SRC = {}


def chair_src(fab, key, back_h=1.0):
    """路易式餐椅源物体：在原点建好，原点挪到椅子底面中心，再藏到 z=-50；之后 dup 成实例。"""
    if key in CHAIR_SRC:
        return CHAIR_SRC[key]
    from mathutils import Matrix, Vector
    o = louis_seat(0.0, 0.0, 0, 0.5, 0.52, fab, "餐椅源_" + key, None, back_h=back_h, arm=False)
    d = o.location - Vector((0, 0, F))
    o.data.transform(Matrix.Translation(d))
    o.location = (0, 0, -50)
    CHAIR_SRC[key] = o
    return o


def chair(x, y, rot, key, fab, room, label="餐椅", back_h=1.0):
    o = kit.dup(chair_src(fab, key, back_h), (x, y, F), rot)
    kit.tag(o, room=room, label_zh=label, collide=True)
    return o


def round_table(x, y, room, label, r=0.6, h=0.76, top_mat=None, base_mat=None):
    ps = [kit.lathe([(0, 0), (0.3, 0), (0.28, 0.04), (0.1, 0.1), (0.06, 0.25), (0.09, 0.45), (0.06, h - 0.1),
                     (0.12, h - 0.05), (0.0, h - 0.04)], 32, (x, y, F), None, base_mat or WOODW, "a"),
          kit.cylinder(r, 0.04, (x, y, F + h - 0.04), None, top_mat or M("白大理石"), "b", segments=56)]
    o = join(ps, "F1A_" + label)
    kit.tag(o, room=room, label_zh=label, clickable=True, collide=True)
    return F + h


def cup_saucer(x, y, z, room):
    sc_ = kit.cylinder(0.07, 0.008, (x, y, z), None, CERAMIC, "F1A_茶碟", segments=20)
    cp = kit.lathe([(0, 0), (0.025, 0), (0.042, 0.055), (0.039, 0.055), (0.022, 0.004), (0, 0.004)], 16,
                   (x, y, z + 0.008), None, CERAMIC, "F1A_茶杯")
    for o in (sc_, cp):
        kit.tag(o, room=room, float_ok=True)


def teapot(x, y, z, room, m=None):
    tp = kit.lathe([(0, 0), (0.05, 0), (0.075, 0.05), (0.065, 0.11), (0.03, 0.13), (0.035, 0.15), (0, 0.16)], 20,
                   (x, y, z), None, m or CERAMIC, "F1A_茶壶")
    sp = kit.cylinder(0.012, 0.09, (x + 0.06, y, z + 0.05), (0, 55, 0), m or CERAMIC, "F1A_壶嘴", segments=8)
    for o in (tp, sp):
        kit.tag(o, room=room, float_ok=True)


FRUIT_SRC = {}


def fruit(kind, x, y, z, room, s=1.0):
    if kind not in FRUIT_SRC:
        r = {"苹果红": 0.04, "苹果绿": 0.04, "柠檬": 0.032, "橙": 0.042, "梨": 0.036, "番茄": 0.035}[kind]
        prof = [(0, 0)] + [(r * math.sin(math.pi * k / 8), r * (1 - math.cos(math.pi * k / 8))) for k in range(1, 8)] + [(0, 2 * r)]
        if kind == "梨":
            prof = [(0, 0), (0.025, 0.005), (0.036, 0.025), (0.03, 0.05), (0.018, 0.07), (0.012, 0.085), (0, 0.09)]
        o = kit.lathe(prof, 8, (0, 0, -50), None, COLORS[kind], "F1A_水果_" + kind)
        FRUIT_SRC[kind] = o
    o = kit.dup(FRUIT_SRC[kind], (x, y, z), (0, 0, (x * 997 + y * 131) % 360), scale=s)
    kit.tag(o, room=room, float_ok=True)
    return o


def fruit_bowl(x, y, z, room, r=0.16, kinds=("苹果红", "橙", "柠檬", "苹果绿", "梨"), m=None):
    b = kit.lathe([(0, 0), (0.06, 0), (r * 0.9, 0.05), (r, 0.075), (r - 0.008, 0.075), (r * 0.88, 0.052), (0.05, 0.008),
                   (0, 0.008)], 28, (x, y, z), None, m or CERAMIC, "F1A_果盘")
    kit.tag(b, room=room, label_zh="水果盘", float_ok=True)
    pts = [(0, 0), (0.06, 0.03), (-0.06, 0.02), (0.02, -0.065), (-0.04, -0.05), (0.075, -0.04)]
    for i, (dx, dy) in enumerate(pts):
        fruit(kinds[i % len(kinds)], x + dx * r / 0.16, y + dy * r / 0.16, z + 0.012, room)
    fruit(kinds[0], x + 0.01, y + 0.005, z + 0.07, room)


def books_row(x0, y, z, n, rot, room, name, depth=0.18):
    tr = TR(x0, y, rot)
    bx = []
    cur = 0.0
    cols = [COLORS["藏青"], COLORS["红"], COLORS["橄榄"], KRAFT]
    groups = {i: [] for i in range(4)}
    for i in range(n):
        th = 0.025 + 0.012 * ((i * 7) % 3)
        hh = 0.2 + 0.04 * ((i * 5) % 3)
        p = tr(cur + th / 2, 0)
        groups[i % 4].append((p[0], p[1], z + hh / 2, th, depth, hh, rot))
        cur += th + 0.002
    for k, g in groups.items():
        if g:
            o = cuboids("F1A_书_%s_%d" % (name, k), g, cols[k])
            kit.tag(o, room=room, float_ok=True)
    return cur


# ------------------------------------------------------------------ 柜子
KNOB = None


def cab_run(x, y, rot, L, D_, h, room, name, body=None, top=None, doors="door", toe=True, label=None, top_t=0.04,
            overhang=0.02):
    """柜子：踢脚凹口、柜身、门板（两扇一组，带金色拉手）、台面。原点在柜体中心、底面；前面朝本地 -Y。返回台面顶高。"""
    global KNOB
    if KNOB is None:
        KNOB = kit.lathe([(0, 0), (0.012, 0.0), (0.008, 0.012), (0.016, 0.024), (0, 0.028)], 6, (0, 0, -50), (90, 0, 0),
                         M("黄铜_拉丝"), "F1A_柜拉手")
    body = body or CREAM
    tr = TR(x, y, rot)
    ps = []
    tk = 0.1 if toe else 0.0
    if toe:
        p = tr(0, 0.04)
        ps.append(kit.box((L - 0.02, D_ - 0.1, tk), (p[0], p[1], F), rot, M("胡桃木_深") if body is CREAM else body, "tk",
                          anchor="bottom"))
    hb = h - tk - (top_t if top else 0)
    p = tr(0, 0.01)
    ps.append(kit.box((L, D_ - 0.02, hb), (p[0], p[1], F + tk), rot, body, "body", anchor="bottom"))
    if doors:
        nd = max(1, int(round(L / 0.5)))
        dw = L / nd
        bx = []
        for i in range(nd):
            lx = -L / 2 + dw * (i + 0.5)
            p = tr(lx, -D_ / 2 + 0.005)
            if doors == "drawer":
                for k in range(3):
                    dh = (hb - 0.04) / 3
                    bx.append((p[0], p[1], F + tk + 0.02 + dh * (k + 0.5), dw - 0.008, 0.02, dh - 0.008, rot))
            else:
                bx.append((p[0], p[1], F + tk + hb / 2, dw - 0.008, 0.02, hb - 0.016, rot))
        dr = cuboids("F1A_门板_" + name, bx, body)
        kit.bevel(dr, 0.004)
        ps.append(dr)
    o = join(ps, "F1A_" + name)
    kit.tag(o, room=room, label_zh=label or name, collide=True, clickable=bool(label))
    if doors:
        nd = max(1, int(round(L / 0.5)))
        dw = L / nd
        for i in range(nd):
            lx = -L / 2 + dw * (i + 0.5)
            if doors == "drawer":
                for k in range(3):
                    dh = (hb - 0.04) / 3
                    p = tr(lx, -D_ / 2 - 0.006)
                    kit.tag(kit.dup(KNOB, (p[0], p[1], F + tk + 0.02 + dh * (k + 0.5)), (90, 0, rot)), room=room,
                            float_ok=True)
            else:
                sx = 0.35 if i % 2 == 0 else -0.35
                p = tr(lx + sx * dw * (1 if nd > 1 else 0), -D_ / 2 - 0.006)
                kit.tag(kit.dup(KNOB, (p[0], p[1], F + tk + hb * 0.78), (90, 0, rot)), room=room, float_ok=True)
    zt = F + h
    if top:
        p = tr(0, -overhang / 2)
        t = kit.beveled_box((L + 0.02, D_ + overhang, top_t), (p[0], p[1], zt - top_t), rot, top, "F1A_台面_" + name,
                            anchor="bottom", width=0.006)
        kit.tag(t, room=room, label_zh="大理石台面" if top is not None else "台面", collide=True)
    return zt


def wall_cab(x, y, rot, L, D_, z0, h, room, name, glass=True, body=None):
    """吊柜：柜身 + 玻璃门（能看见里面的盘子杯子）+ 顶线。原点在柜体中心，z0 = 柜底。"""
    body = body or CREAM
    tr = TR(x, y, rot)
    ps = []
    p = tr(0, 0.0)
    ps.append(kit.box((L, D_, 0.02), (p[0], p[1], z0), rot, body, "b0", anchor="bottom"))
    ps.append(kit.box((L, D_, 0.02), (p[0], p[1], z0 + h - 0.02), rot, body, "b1", anchor="bottom"))
    ps.append(kit.box((L, D_, 0.018), (p[0], p[1], z0 + h / 2), rot, body, "sh", anchor="bottom"))
    for lx in (-L / 2 + 0.01, L / 2 - 0.01):
        p = tr(lx, 0)
        ps.append(kit.box((0.02, D_, h), (p[0], p[1], z0), rot, body, "s", anchor="bottom"))
    p = tr(0, D_ / 2 - 0.01)
    ps.append(kit.box((L, 0.02, h), (p[0], p[1], z0), rot, body, "back", anchor="bottom"))
    p = tr(0, -0.02)
    ps.append(kit.beveled_box((L + 0.06, D_ + 0.06, 0.06), (p[0], p[1], z0 + h), rot, body, "crown", anchor="bottom",
                              width=0.012))
    nd = max(1, int(round(L / 0.5)))
    dw = L / nd
    bx = []
    for i in range(nd):
        lx = -L / 2 + dw * (i + 0.5)
        p = tr(lx, -D_ / 2 - 0.01)
        if glass:
            for (ox, oz, sx, sz) in ((0, 0.025, dw - 0.01, 0.05), (0, h - 0.025, dw - 0.01, 0.05),
                                     (-dw / 2 + 0.03, h / 2, 0.05, h), (dw / 2 - 0.03, h / 2, 0.05, h),
                                     (0, h / 2, dw - 0.01, 0.025)):
                q = tr(lx + ox, -D_ / 2 - 0.01)
                bx.append((q[0], q[1], z0 + oz, sx, 0.022, sz, rot))
        else:
            bx.append((p[0], p[1], z0 + h / 2, dw - 0.008, 0.022, h - 0.01, rot))
    ps.append(cuboids("fr", bx, body))
    o = join(ps, "F1A_吊柜_" + name)
    kit.tag(o, room=room, label_zh="吊柜", role="wall_mounted", float_ok=True)
    if glass:
        p = tr(0, -D_ / 2 - 0.012)
        g = kit.box((L - 0.04, 0.004, h - 0.04), (p[0], p[1], z0 + 0.02), rot, M("玻璃_清"), "F1A_吊柜玻璃_" + name,
                    anchor="bottom")
        kit.tag(g, room=room, role="glass", float_ok=True)
        # 里面的盘子、杯子
        plates = []
        n = int(L / 0.24)
        for i in range(n):
            q = tr(-L / 2 + 0.12 + i * 0.24, D_ / 2 - 0.06)
            plates.append(q)
        for (q0, q1) in plates:
            pl = kit.cylinder(0.11, 0.012, (q0, q1, z0 + 0.13), (75, 0, rot), CERAMIC, "F1A_柜中盘", segments=20)
            kit.tag(pl, room=room, float_ok=True)
        for i in range(n):
            q = tr(-L / 2 + 0.12 + i * 0.24, -0.02)
            gl = kit.lathe([(0, 0), (0.035, 0), (0.035, 0.01), (0.006, 0.02), (0.006, 0.09), (0.04, 0.12), (0.042, 0.2),
                            (0.038, 0.2), (0, 0.13)], 24, (q[0], q[1], z0 + h / 2 + 0.018), None, M("玻璃_清"),
                           "F1A_柜中酒杯")
            kit.tag(gl, room=room, float_ok=True, role="glass")


# ------------------------------------------------------------------ 餐厅
SETTING = None


def place_setting_src():
    global SETTING
    ps = [kit.cylinder(0.155, 0.008, (0, 0, -50), None, COPPER, "a", segments=24),
          kit.lathe([(0, 0), (0.1, 0), (0.135, 0.012), (0.14, 0.018), (0.13, 0.016), (0.1, 0.006), (0, 0.006)], 24,
                    (0, 0, -50 + 0.008), None, CERAMIC, "b"),
          kit.beveled_box((0.11, 0.16, 0.02), (0, 0.0, -50 + 0.022), (0, 0, 12), M("亚麻布_本色"), "c", anchor="bottom",
                          width=0.006),
          kit.box((0.018, 0.19, 0.004), (-0.19, 0, -50), None, M("不锈钢_拉丝"), "fork", anchor="bottom"),
          kit.box((0.016, 0.21, 0.004), (0.19, 0, -50), None, M("不锈钢_拉丝"), "knife", anchor="bottom"),
          kit.box((0.014, 0.16, 0.004), (0.22, 0, -50), None, M("不锈钢_拉丝"), "spoon", anchor="bottom"),
          kit.lathe([(0, 0), (0.035, 0), (0.035, 0.008), (0.005, 0.02), (0.005, 0.1), (0.04, 0.13), (0.044, 0.21),
                     (0.04, 0.21), (0, 0.14)], 10, (0.17, 0.2, -50), None, M("玻璃_清"), "wine"),
          kit.lathe([(0, 0), (0.033, 0), (0.037, 0.11), (0.034, 0.11), (0, 0.006)], 10, (0.08, 0.23, -50), None,
                    M("玻璃_清"), "water")]
    SETTING = join(ps, "F1A_餐位一套")
    return SETTING


def candelabra(x, y, z, room, name):
    """五头黄铜烛台：车削底座和立柱，四个弯臂托烛。"""
    G = M("黄铜_拉丝")
    ps = [kit.lathe([(0, 0), (0.09, 0), (0.085, 0.02), (0.03, 0.05), (0.02, 0.15), (0.035, 0.18), (0.015, 0.3),
                     (0.03, 0.34), (0, 0.35)], 20, (x, y, z), None, G, "a")]
    circ = [(0.006 * math.cos(q), 0.006 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    tips = [(x, y, z + 0.35)]
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        ca, sa = math.cos(a), math.sin(a)
        path = [(x, y, z + 0.26), (x + 0.08 * ca, y + 0.08 * sa, z + 0.24), (x + 0.14 * ca, y + 0.14 * sa, z + 0.27),
                (x + 0.15 * ca, y + 0.15 * sa, z + 0.3)]
        ps.append(kit.sweep(path, circ, mat=G, name="arm"))
        ps.append(kit.cylinder(0.02, 0.02, (path[-1][0], path[-1][1], z + 0.3), None, G, "cup", segments=10))
        tips.append((path[-1][0], path[-1][1], z + 0.32))
    o = join(ps, "F1A_" + name)
    kit.tag(o, room=room, label_zh="黄铜烛台", clickable=True, float_ok=True)
    for (px, py, pz) in tips:
        cd = kit.cylinder(0.011, 0.16, (px, py, pz), None, COLORS["蜡"], "F1A_蜡烛", segments=8)
        fl = kit.lathe([(0, 0), (0.007, 0.006), (0.005, 0.018), (0, 0.028)], 8, (px, py, pz + 0.162), None,
                       M("灯泡_暖白"), "F1A_烛火")
        kit.tag(cd, room=room, float_ok=True)
        kit.tag(fl, room=room, role="light", float_ok=True)
    kit.light("point", (x, y, z + 0.52), 6, 1900, size=0.05, name="F1A_光_烛台_" + name, room=room)


def dining():
    r = "F1_DINING"
    cx, cy = 13.75, 4.6
    TL, TD, TH = 5.4, 1.3, 0.76
    kit.place("rug_persian", (cx, cy, F), 0, scale=2.3, label_zh="餐桌下大地毯", room=r)
    # 长餐桌：胡桃木桌面、裙板、8 条车削腿、亚麻桌旗
    ps = [kit.bevel(kit.extrude_polygon(rrect(cx - TL / 2, cy - TD / 2, cx + TL / 2, cy + TD / 2, 0.06), F + TH - 0.05, F + TH,
                                        M("胡桃木_深"), "top"), 0.01, 3),
          kit.box((TL - 0.2, TD - 0.2, 0.1), (cx, cy, F + TH - 0.15), None, M("胡桃木_深"), "apron", anchor="bottom")]
    leg = [(0, 0), (0.045, 0), (0.05, 0.06), (0.035, 0.12), (0.03, 0.3), (0.05, 0.42), (0.03, 0.5), (0.032, 0.6),
           (0.045, 0.61), (0, 0.61)]
    for lx in (-2.5, -0.85, 0.85, 2.5):
        for ly in (-0.5, 0.5):
            ps.append(kit.lathe(leg, 14, (cx + lx, cy + ly, F), None, M("胡桃木_深"), "leg"))
    t = join(ps, "F1A_十四人长餐桌")
    kit.tag(t, room=r, label_zh="14 人长餐桌", clickable=True, collide=True)
    zt = F + TH
    run = kit.box((TL - 0.7, 0.42, 0.004), (cx, cy, zt), None, M("亚麻布_本色"), "F1A_桌旗", anchor="bottom")
    kit.tag(run, room=r, label_zh="亚麻桌旗", float_ok=True)
    # 14 把椅子 + 14 套餐具
    place_setting_src()
    xs = [-2.25, -1.35, -0.45, 0.45, 1.35, 2.25]
    for lx in xs:
        for sy, rot in ((-1, 180), (1, 0)):
            chair(cx + lx, cy + sy * 0.98, rot, "餐厅", CHAIRFAB, r)
            D(SETTING, (cx + lx, cy + sy * 0.43, zt + 0.004), (0 if sy < 0 else 180), room=r)
    for sx, rot in ((-1, 90), (1, -90)):
        chair(cx + sx * (TL / 2 + 0.38), cy, rot, "主位", CHAIRFAB, r, label="主位餐椅", back_h=1.12)
        D(SETTING, (cx + sx * (TL / 2 - 0.25), cy, zt + 0.004), (-90 if sx < 0 else 90), room=r)
    # 桌上：两座烛台、中间插花、面包篮、水壶、果盘
    for dx in (-1.2, 1.2):
        candelabra(cx + dx, cy, zt + 0.004, r, "餐桌烛台%+.0f" % dx)
    vase_flowers(cx, cy, zt + 0.004, r, "餐桌中心花", scale=0.42)
    for dx in (-0.6, 0.6):
        vase_flowers(cx + dx * 3.2, cy, zt + 0.004, r, "餐桌小花%+.0f" % dx, scale=0.22)
    fruit_bowl(cx - 0.55, cy + 0.05, zt + 0.004, r)
    bread = kit.lathe([(0, 0), (0.1, 0), (0.14, 0.05), (0.15, 0.08), (0.14, 0.08), (0.12, 0.04), (0, 0.01)], 20,
                      (cx + 0.6, cy - 0.05, zt + 0.004), None, WICKER, "F1A_面包篮")
    kit.tag(bread, room=r, label_zh="面包篮", float_ok=True)
    for i, (dx, dy) in enumerate(((-0.05, 0.0), (0.05, 0.03), (0.0, -0.05))):
        b = kit.beveled_box((0.16, 0.07, 0.06), (cx + 0.6 + dx, cy - 0.05 + dy, zt + 0.03), (0, 0, 20 * i), COLORS["面包"],
                            "F1A_面包", anchor="bottom", width=0.025, segments=3)
        kit.tag(b, room=r, float_ok=True)
    jug = kit.lathe([(0, 0), (0.06, 0), (0.07, 0.08), (0.05, 0.2), (0.055, 0.26), (0, 0.24)], 20,
                    (cx + 1.75, cy + 0.12, zt + 0.004), None, M("玻璃_清"), "F1A_玻璃水瓶")
    kit.tag(jug, room=r, role="glass", float_ok=True)
    # 两盏铜质大吊灯 + 灯盘圆花
    for dx in (-1.3, 1.3):
        medallion(cx + dx, cy, r, 0.6)
        copper_chandelier(cx + dx, cy, 0.58, r, drop=1.35, arms=10, power=75, name="铜质大吊灯")
    # 北墙：路易式餐边柜 + 大镜子 + 一对台灯 + 盘子 + 花
    ys = 8.9 - FT
    zt2 = cab_run(cx, ys - 0.28, 0, 2.6, 0.55, 0.92, r, "餐边柜", body=CREAM, top=M("白大理石"), doors="door",
                  label="餐边柜")
    mirror(cx, ys, F + 1.4, 1.7, 1.4, 0, r, "餐边柜镜", frame_mat=M("金属_金色"))
    for dx in (-1.0, 1.0):
        bl = kit.lathe([(0, 0), (0.08, 0), (0.1, 0.06), (0.12, 0.18), (0.07, 0.3), (0.02, 0.33), (0.02, 0.42),
                        (0, 0.42)], 24, (cx + dx, ys - 0.25, zt2), None, CERAMIC, "F1A_餐边柜台灯座")
        sh = kit.cylinder(0.17, 0.24, (cx + dx, ys - 0.25, zt2 + 0.4), None, M("灯罩_暖白"), "F1A_餐边柜灯罩",
                          segments=24, r_top=0.12, cap=False)
        kit.tag(bl, room=r, float_ok=True, label_zh="台灯")
        kit.tag(sh, room=r, float_ok=True, role="light")
        kit.light("point", (cx + dx, ys - 0.25, zt2 + 0.52), 10, 2600, size=0.06, name="F1A_光_餐边柜台灯%+.0f" % dx, room=r)
    vase_flowers(cx + 0.35, ys - 0.25, zt2, r, "餐边柜花", scale=0.3)
    for i in range(6):
        pl = kit.cylinder(0.13, 0.012, (cx - 0.4, ys - 0.27, zt2 + i * 0.013), None, CERAMIC, "F1A_叠盘", segments=24)
        kit.tag(pl, room=r, float_ok=True)
    tray = kit.box((0.45, 0.3, 0.012), (cx + 0.0, ys - 0.25, zt2), None, M("不锈钢_拉丝"), "F1A_银托盘", anchor="bottom")
    kit.tag(tray, room=r, float_ok=True)
    for i in range(5):
        D_ = kit.lathe([(0, 0), (0.033, 0), (0.033, 0.008), (0.005, 0.02), (0.005, 0.1), (0.04, 0.13), (0.044, 0.21),
                        (0.04, 0.21), (0, 0.14)], 24, (cx - 0.15 + 0.075 * i, ys - 0.25 + (0.06 if i % 2 else -0.05),
                                                     zt2 + 0.012), None, M("玻璃_清"), "F1A_托盘酒杯")
        kit.tag(D_, room=r, role="glass", float_ok=True)
    for dx in (-1.55, 1.55):
        sconce(cx + dx, ys, F + 2.3, 0, r, "餐边柜%+.0f" % dx)
    # 南墙两窗之间：两只复古玻璃餐具柜
    for x in (11.5, 16.0):
        kit.place("vintage_cabinet_01", (x, 0.3 + FT + 0.29, F), 180, scale=0.85, label_zh="玻璃餐具柜", room=r,
                  clickable=True, collide=True)
    # 落地钟（北墙东端）、东南角大画、西南角绿植
    kit.place("grandfather_clock_01", (21.2, ys - 0.23, F), 0, label_zh="落地钟", room=r, clickable=True, collide=True)
    f = kit.place("frame_fancy_01", (20.4 - FT - 0.02, 1.95, F + 1.5), -90, scale=2.4, label_zh="油画（花园风景）",
                  room=r)
    kit.tag(f, role="wall_mounted", float_ok=True)
    kit.place("pot_plant_b", (7.62, 0.72, F), 0, scale=0.8, label_zh="盆栽", room=r)
    # 西墙两拱门之间一盏壁灯
    sconce(7.1 + FT, 4.6, F + 2.3, parts.yaw_for_outward(1, 0), r, "餐厅西墙")


def dining_walls():
    r = "F1_DINING"
    wainscots(r, h=0.95, under_win=True, panel_w=0.62, upper=True)
    for fn, a, b, n in FACES[r][1]:
        pa, pb, L, rot, t, ops = face_ops(r, a, b, n)
        for (oid, s, w, h, sl, sh, o, cl) in ops:
            if o["kind"] == "window":
                curtains(r, oid, w, h, sl, pa, t, n, s, rot, DRAPE)


# ------------------------------------------------------------------ 东南塔早餐圆厅
def breakfast():
    r = "F1_TSE"
    x, y = 24.15, -0.15
    zt = round_table(x, y, r, "早餐圆桌", r=0.62, top_mat=M("白大理石"))
    for k, a in enumerate((90, 180, 270, 0)):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        chair(x + 0.88 * ca, y + 0.88 * sa, a - 90, "早餐", M("亚麻布_浅蓝"), r, label="早餐椅", back_h=0.95)
    # 早餐：牛角包、咖啡、橙汁、果盘、报纸
    for i, a in enumerate((90, 200, 320)):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        px, py = x + 0.36 * ca, y + 0.36 * sa
        pl = kit.cylinder(0.11, 0.01, (px, py, zt), None, CERAMIC, "F1A_早餐盘", segments=24)
        kit.tag(pl, room=r, float_ok=True)
        kit.place("croissant", (px, py, zt + 0.01), a, label_zh="牛角包", room=r)
        cup_saucer(px + 0.15 * math.cos(math.radians(a + 60)), py + 0.15 * math.sin(math.radians(a + 60)), zt, r)
    fruit_bowl(x, y, zt, r, r=0.14)
    j = kit.lathe([(0, 0), (0.055, 0), (0.06, 0.18), (0.045, 0.22), (0.05, 0.24), (0, 0.23)], 20,
                  (x - 0.2, y + 0.12, zt), None, M("玻璃_清"), "F1A_果汁壶")
    jj = kit.cylinder(0.052, 0.15, (x - 0.2, y + 0.12, zt + 0.005), None, COLORS["果汁"], "F1A_橙汁", segments=20)
    kit.tag(j, room=r, role="glass", float_ok=True)
    kit.tag(jj, room=r, float_ok=True)
    np_ = kit.box((0.3, 0.42, 0.01), (x + 0.22, y - 0.3, zt), (0, 0, 17), COLORS["米"], "F1A_报纸", anchor="bottom")
    kit.tag(np_, room=r, float_ok=True, label_zh="报纸")
    # 灯笼吊灯
    lc = kit.place("lantern_chandelier_01", (x, y, C - 0.95), 0, label_zh="灯笼吊灯", room=r)
    kit.tag(lc, role="hanging", float_ok=True)
    kit.light("point", (x, y, C - 0.6), 35, 2700, size=0.12, name="F1A_光_早餐吊灯", room=r)
    medallion(x, y, r, 0.35)
    # 西墙（矩形段）咖啡边柜：电水壶、杯子
    sx = 20.5 + 0.1 + FT
    kit.place("wooden_table_03", (sx + 0.29, 1.75, F), 90, label_zh="咖啡边柜", room=r, collide=True)
    push_back(kit.place("kettle_electric", (sx + 0.3, 1.35, F + 0.83), 90, label_zh="电水壶", room=r), "-x", sx + 0.04)   # H28
    for i in range(3):
        cup_saucer(sx + 0.3, 1.75 + i * 0.17, F + 0.83, r)
    vase_flowers(sx + 0.28, 2.2, F + 0.83, r, "早餐边柜花", scale=0.22)
    f = kit.place("frame_fancy_01", (sx + 0.015, 1.75, F + 1.55), 90, scale=1.4, label_zh="小画", room=r)
    kit.tag(f, role="wall_mounted", float_ok=True)
    kit.place("pot_plant_a", (21.05, 0.35, F), 0, scale=0.8, label_zh="盆栽", room=r)
    potted("rf_fern", 25.9, 1.4, r, "蕨类", scale=0.45, r=0.2, h=0.4)
    rug = kit.cylinder(1.35, 0.008, (x, y, F), None, COLORS["黄麻"], "F1A_早餐圆地毯", segments=48)
    kit.tag(rug, room=r, label_zh="黄麻圆地毯", role="floor")


# ------------------------------------------------------------------ 东北塔花园茶室
def tearoom():
    r = "F1_TNE"
    x, y = 24.25, 25.35
    kit.place("rug_persian", (x, y, F), 90, scale=1.2, label_zh="茶室地毯", room=r)
    zt = round_table(x, y, r, "下午茶圆桌", r=0.42, h=0.68)
    louis_seat(x - 0.95, y - 0.05, 90, 0.72, 0.7, COLORS["玫瑰灰"], "茶室扶手椅", r,
               pillows=((0.0, M("亚麻布_浅蓝")),))
    louis_seat(x + 0.95, y - 0.05, -90, 0.72, 0.7, COLORS["玫瑰灰"], "茶室扶手椅", r,
               pillows=((0.0, M("亚麻布_浅蓝")),))
    louis_seat(x, y + 1.15, 0, 1.4, 0.78, M("亚麻布_本色"), "茶室小沙发", r,
               pillows=((-0.35, M("天鹅绒_香槟金")), (0.35, M("亚麻布_浅蓝"))))
    teapot(x - 0.12, y + 0.08, zt, r, m=COLORS["蓝白瓷"])
    for a in (200, 340):
        cup_saucer(x + 0.27 * math.cos(math.radians(a)), y + 0.27 * math.sin(math.radians(a)), zt, r)
    # 三层点心架 + 蛋糕
    G = M("黄铜_拉丝")
    ps = [kit.cylinder(0.006, 0.36, (x + 0.15, y + 0.12, zt), None, G, "a", segments=8)]
    for k, rr in enumerate((0.13, 0.1, 0.075)):
        ps.append(kit.cylinder(rr, 0.006, (x + 0.15, y + 0.12, zt + 0.01 + k * 0.12), None, CERAMIC, "p", segments=24))
    st = join(ps, "F1A_三层点心架")
    kit.tag(st, room=r, label_zh="三层点心架", float_ok=True)
    for k in range(3):
        for i in range(4 - k):
            a = i * 2 * math.pi / (4 - k)
            m = COLORS["面包"] if k != 1 else COLORS["苹果红"]
            b = kit.beveled_box((0.04, 0.04, 0.025), (x + 0.15 + 0.06 * math.cos(a) * (1 - k * 0.25),
                                                      y + 0.12 + 0.06 * math.sin(a) * (1 - k * 0.25),
                                                      zt + 0.016 + k * 0.12), None, m, "F1A_小点心", anchor="bottom",
                                width=0.01)
            kit.tag(b, room=r, float_ok=True)
    kit.place("cake_strawberry", (x - 0.05, y - 0.2, zt), 0, scale=0.8, label_zh="草莓蛋糕", room=r)
    # 边几 + 兰花、落地灯、书
    ps = [kit.lathe([(0, 0), (0.15, 0), (0.13, 0.03), (0.04, 0.08), (0.03, 0.5), (0, 0.52)], 20, (x - 1.55, y + 0.75, F),
                    None, WOODW, "a"),
          kit.cylinder(0.24, 0.03, (x - 1.55, y + 0.75, F + 0.52), None, M("白大理石"), "b", segments=32)]
    sd = join(ps, "F1A_茶室边几")
    kit.tag(sd, room=r, label_zh="边几", collide=True)
    kit.place("rf_orchid", (x - 1.55, y + 0.75, F + 0.55), 0, label_zh="兰花", room=r)
    books_row(x - 1.5, y + 0.6, F + 0.55, 3, 0, r, "茶室边几书", depth=0.15)
    fl = kit.lathe([(0, 0), (0.16, 0), (0.15, 0.03), (0.04, 0.07), (0.018, 0.12), (0.018, 1.3), (0.03, 1.33), (0, 1.34)],
                   48, (x + 1.6, y + 0.9, F), None, M("黄铜_拉丝"), "F1A_茶室落地灯")
    kit.tag(fl, room=r, label_zh="落地灯", collide=True)
    sh = kit.cylinder(0.22, 0.3, (x + 1.6, y + 0.9, F + 1.3), None, M("灯罩_暖白"), "F1A_落地灯罩", segments=28,
                      r_top=0.16, cap=False)
    kit.tag(sh, room=r, role="light", float_ok=True)
    kit.light("point", (x + 1.6, y + 0.9, F + 1.42), 16, 2600, size=0.08, name="F1A_光_茶室落地灯", room=r)
    # 水晶小吊灯（借 F1C 的样子，用黄铜）
    medallion(x, y, r, 0.35)
    copper_chandelier(x, y, 0.36, r, drop=1.1, arms=6, power=35, name="茶室小吊灯", metal=M("金属_金色_亮"))
    kit.place("pot_plant_a", (21.1, 22.2, F), 0, scale=0.75, label_zh="盆栽", room=r)
    potted("rf_monstera", 25.9, 23.9, r, "龟背竹", scale=0.55, r=0.24, h=0.42, rot=30)


# ------------------------------------------------------------------ 厨房
KX0, KX1, KY0, KY1 = 15.1 + FT, 23.7 - FT, 9.1 + FT, 15.9 - FT


def french_range(x, y, room):
    """法式电炉灶（全电，不用燃气）：珐琅蓝炉身 + 黄铜扶手杆 + 三扇烤箱门 + 黑晶电磁炉面 5 个炉圈 + 旋钮。前面朝 -Y。"""
    W_, D_, H_ = 1.6, 0.7, 0.92
    G = M("黄铜_拉丝")
    ps = [kit.box((W_, D_ - 0.02, 0.08), (x, y + 0.01, F), None, M("铸铁_黑"), "plinth", anchor="bottom"),
          kit.beveled_box((W_, D_ - 0.02, H_ - 0.12), (x, y + 0.01, F + 0.08), None, NAVY, "body", anchor="bottom",
                          width=0.01),
          kit.beveled_box((W_ + 0.02, D_, 0.04), (x, y, F + H_ - 0.04), None, M("不锈钢_拉丝"), "top", anchor="bottom",
                          width=0.006)]
    for (lx, w) in ((-0.48, 0.58), (0.12, 0.58), (0.6, 0.34)):
        ps.append(kit.beveled_box((w, 0.03, 0.5), (x + lx, y - D_ / 2 - 0.005, F + 0.14), None, NAVY, "door",
                                  anchor="bottom", width=0.012))
        ps.append(kit.box((w - 0.16, 0.012, 0.22), (x + lx, y - D_ / 2 - 0.02, F + 0.3), None, BLACKGLASS, "win",
                          anchor="bottom"))
    # 扶手杆
    ps.append(kit.cylinder(0.014, W_ - 0.06, (x - W_ / 2 + 0.03, y - D_ / 2 - 0.09, F + 0.74), (0, 90, 0), G, "rail",
                           segments=12))
    for lx in (-W_ / 2 + 0.06, W_ / 2 - 0.06):
        ps.append(kit.box((0.02, 0.1, 0.02), (x + lx, y - D_ / 2 - 0.045, F + 0.74), None, G, "bk"))
    # 旋钮
    for i in range(7):
        lx = -0.66 + i * 0.22
        ps.append(kit.cylinder(0.025, 0.03, (x + lx, y - D_ / 2 - 0.0, F + 0.83), (90, 0, 0), G, "knob", segments=14))
    # 黑晶面板 + 炉圈
    ps.append(kit.box((W_ - 0.12, D_ - 0.12, 0.006), (x, y, F + H_), None, BLACKGLASS, "glass", anchor="bottom"))
    o = join(ps, "F1A_法式电炉灶")
    kit.tag(o, room=room, label_zh="法式电炉灶（全电）", clickable=True, collide=True)
    # 旋钮一排加透明儿童护盖（翻盖式，大人掀开才能拧）
    gd = kit.beveled_box((1.52, 0.06, 0.085), (x, y - D_ / 2 - 0.032, F + 0.79), None, M("玻璃_清"), "F1A_旋钮儿童护盖",
                         anchor="bottom", width=0.006)
    kit.tag(gd, room=room, role="glass", float_ok=True, label_zh="炉灶旋钮儿童护盖")
    for (lx, ly, rr) in ((-0.5, -0.12, 0.11), (-0.5, 0.15, 0.08), (0.0, 0.0, 0.14), (0.5, -0.12, 0.09), (0.5, 0.15, 0.1)):
        ring = kit.lathe([(rr, 0), (rr + 0.006, 0), (rr + 0.006, 0.001), (rr, 0.001)], 32, (x + lx, y + ly, F + H_ + 0.006),
                         None, mat.paint("#5A5A60", 0.3, name="F1A_炉圈线"), "F1A_炉圈")
        kit.tag(ring, room=room, float_ok=True)
    # 炉上：搪瓷锅、铜煎锅
    kit.place("pot_enamel", (x - 0.5, y - 0.1, F + H_ + 0.006), 0, label_zh="搪瓷锅", room=room)
    kit.place("pan_brass", (x + 0.48, y - 0.12, F + H_ + 0.006), 30, label_zh="铜煎锅", room=room)


def hood(x, ys, room):
    """灶台上方的石膏罩烟机：梯形罩身 + 铜色檐口线 + 通顶烟道。"""
    zb = F + 1.75
    poly_bot = [(-0.95, 0.0), (0.95, 0.0), (0.95, -0.62), (-0.95, -0.62)]
    vs, fs = [], []
    top = [(-0.55, 0.0), (0.55, 0.0), (0.55, -0.38), (-0.55, -0.38)]
    for (px, py) in poly_bot:
        vs.append((x + px, ys + py, zb))
    for (px, py) in top:
        vs.append((x + px, ys + py, zb + 0.75))
    fs = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 3, 2, 1)]
    h = mk_mesh("F1A_罩烟机", vs, fs, CREAM)
    kit.tag(h, room=room, label_zh="罩烟机", role="wall_mounted", float_ok=True)
    ch = kit.box((1.1, 0.38, C - zb - 0.75), (x, ys - 0.19, zb + 0.75), None, CREAM, "F1A_烟道", anchor="bottom")
    kit.tag(ch, room=room, role="wall_mounted", float_ok=True)
    band = kit.box((1.94, 0.64, 0.09), (x, ys - 0.31, zb - 0.005), None, COPPER, "F1A_罩烟机铜边", anchor="bottom")
    kit.tag(band, room=room, role="wall_mounted", float_ok=True)
    kit.light("spot", (x, ys - 0.3, zb - 0.02), 20, 3000, target=(x, ys - 0.35, F), spot_deg=70,
              name="F1A_光_罩烟机", room=room)


def pot_rack(x, y, room):
    """铜锅挂架：长方形铜管框（四根链吊顶），挂 S 钩、汤锅、煎锅、长柄勺。"""
    z = F + 2.25
    L, W = 1.6, 0.6
    circ = [(0.014 * math.cos(q), 0.014 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    path = [(x - L / 2, y - W / 2, z), (x + L / 2, y - W / 2, z), (x + L / 2, y + W / 2, z), (x - L / 2, y + W / 2, z)]
    fr = kit.sweep(path, circ, closed=True, mat=COPPER, name="F1A_铜锅挂架")
    kit.tag(fr, room=room, role="hanging", float_ok=True, label_zh="铜锅挂架", clickable=True)
    bar = kit.cylinder(0.012, L, (x - L / 2, y, z), (0, 90, 0), COPPER, "F1A_挂架中杆", segments=8)
    kit.tag(bar, room=room, role="hanging", float_ok=True)
    for (cx_, cy_) in ((x - L / 2, y - W / 2), (x + L / 2, y - W / 2), (x + L / 2, y + W / 2), (x - L / 2, y + W / 2)):
        ch = kit.cylinder(0.005, C - z, (cx_, cy_, z), None, M("铸铁_黑"), "F1A_挂架吊链", segments=6)
        kit.tag(ch, room=room, role="hanging", float_ok=True)
    # 锅的源物体
    # 源物体：第一个子件（挂钩）原点 = 挂点 (0,0,-50)，锅往下挂
    def hk():
        return kit.box((0.012, 0.012, 0.05), (0, 0, -50 - 0.05), None, M("铸铁_黑"), "hook", anchor="bottom")
    pot = join([hk(),
                kit.lathe([(0, 0), (0.1, 0), (0.105, 0.01), (0.105, 0.12), (0.112, 0.125), (0.1, 0.125), (0.095, 0.012),
                           (0, 0.012)], 24, (0, 0.0, -50 - 0.36), (90, 0, 0), COPPER, "a"),
                kit.box((0.022, 0.012, 0.26), (0, -0.006, -50 - 0.26), None, M("黄铜_拉丝"), "h", anchor="bottom")],
               "F1A_挂锅")
    pan = join([hk(),
                kit.lathe([(0, 0), (0.13, 0), (0.14, 0.012), (0.145, 0.05), (0.137, 0.05), (0.13, 0.014), (0, 0.012)], 28,
                          (0, 0.0, -50 - 0.46), (90, 0, 0), COPPER, "a"),
                kit.box((0.025, 0.012, 0.3), (0, -0.006, -50 - 0.31), None, M("黄铜_拉丝"), "h", anchor="bottom")],
               "F1A_挂煎锅")
    ladle = join([hk(),
                  kit.box((0.016, 0.006, 0.32), (0, 0, -50 - 0.34), None, M("不锈钢_拉丝"), "a", anchor="bottom"),
                  kit.lathe([(0, 0), (0.035, 0.0), (0.045, 0.03), (0.04, 0.03), (0, 0.006)], 14, (0, 0, -50 - 0.4), None,
                            M("不锈钢_拉丝"), "b")], "F1A_挂勺")
    for i, lx in enumerate((-0.65, -0.35, -0.05, 0.25, 0.55)):
        src = (pot, pan, ladle, pan, pot)[i]
        for sy in (-1, 1):
            o = kit.dup(src, (x + lx + (0.08 if sy > 0 else 0), y + sy * W / 2, z), 0 if sy < 0 else 180)
            kit.tag(o, room=room, role="hanging", float_ok=True, label_zh="铜锅")


def stool(x, y, seat_h, room, name, rot=0, r=0.19):
    ps = [kit.cylinder(r, 0.05, (x, y, F + seat_h - 0.05), None, OAKSEAT, "seat", segments=48)]
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4 + math.radians(rot)
        ps.append(kit.cylinder(0.016, seat_h - 0.05, (x + (r - 0.04) * math.cos(a), y + (r - 0.04) * math.sin(a), F),
                               None, M("铸铁_黑"), "leg", segments=8, r_top=0.014))
    tor = [(r - 0.03 + 0.008 * math.cos(q), 0.008 * math.sin(q)) for q in [k * math.pi / 3 for k in range(7)]]
    ps.append(kit.lathe(tor, 48, (x, y, F + seat_h * 0.33), None, M("铸铁_黑"), "ring"))
    o = join(ps, "F1A_" + name)
    kit.tag(o, room=room, label_zh=name, collide=True)
    return o


def kitchen():
    r = "F1_KITCHEN"
    # ---- 中岛：奶油白柜体 + 白大理石台面；西端一段降低（给孩子坐着帮忙）
    iy = 12.6
    zt = cab_run(19.125, iy + 0.12, 180, 2.45, 0.75, 0.9, r, "中岛柜体", body=CREAM, top=None, doors="drawer")
    cab_run(20.675, iy + 0.12, 180, 0.65, 0.75, 0.7, r, "中岛水槽柜", body=CREAM, top=None, doors="door")
    for sy in (-1, 1):
        pn = kit.box((0.65, 0.02, 0.2), (20.675, iy + 0.12 + sy * 0.365, F + 0.7), None, CREAM, "F1A_中岛水槽柜面板",
                     anchor="bottom")
        kit.tag(pn, room=r, float_ok=True)
    top = kit.extrude_polygon(rrect(17.88, iy - 0.54, 21.02, iy + 0.54, 0.045), zt, zt + 0.04, M("白大理石"), "F1A_中岛台面",
                              holes=[plan.circle_polygon((20.6, iy + 0.25), 0.2, 48)])      # 洞比水槽内壁大一点，石头边藏在铜沿底下
    kit.tag(top, room=r, label_zh="大理石中岛", collide=True)
    kit.tag(top, clickable=True)
    zk = F + 0.66
    low = [kit.bevel(kit.extrude_polygon(rrect(16.9, iy - 0.5, 17.9, iy + 0.5, 0.045), zk - 0.04, zk, M("白大理石"), "t"), 0.006, 2)]
    for (lx, ly) in ((-0.44, -0.44), (-0.44, 0.44)):
        low.append(kit.lathe([(0, 0), (0.035, 0), (0.04, 0.05), (0.03, 0.15), (0.028, 0.5), (0.038, 0.56), (0, 0.62)], 12,
                             (17.4 + lx, iy + ly, F), None, CREAM, "leg"))
    low.append(kit.box((0.06, 0.8, 0.12), (17.9 - 0.03, iy, zk - 0.16), None, CREAM, "apron", anchor="bottom"))
    lo = join(low, "F1A_中岛降低段")
    kit.tag(lo, room=r, label_zh="中岛降低段（孩子坐着帮忙）", clickable=True, collide=True)
    # 降低段上：孩子的擀面杖、面团、饼干模、小围裙
    dough = kit.beveled_box((0.36, 0.3, 0.012), (17.35, iy - 0.05, zk), (0, 0, 8), M("白橡木"), "F1A_儿童面板",
                            anchor="bottom", width=0.004)
    dd = kit.lathe([(0, 0), (0.09, 0), (0.1, 0.01), (0.08, 0.025), (0, 0.028)], 20, (17.35, iy - 0.05, zk + 0.012), None,
                   COLORS["意面"], "F1A_面团")
    rp = kit.cylinder(0.022, 0.32, (17.15, iy + 0.2, zk + 0.022), (0, 90, 15), OAKSEAT, "F1A_擀面杖", segments=12)
    for o in (dough, dd, rp):
        kit.tag(o, room=r, float_ok=True, label_zh="孩子做饼干")
    for i in range(3):
        ck = kit.cylinder(0.03, 0.006, (17.55 + 0.07 * i, iy + 0.18, zk), None, COLORS["面包"], "F1A_饼干", segments=12)
        kit.tag(ck, room=r, float_ok=True)
    # 中岛上：砧板、菜、果篮、木碗、备菜水槽
    kit.place("cutting_board", (19.0, iy - 0.1, zt + 0.04), 0, label_zh="砧板", room=r)
    for i, (dx, k) in enumerate(((-0.12, "番茄"), (-0.02, "番茄"), (0.1, "柠檬"))):
        fruit(k, 19.0 + dx, iy - 0.1, zt + 0.07, r)
    for i in range(3):
        cr = kit.cylinder(0.014, 0.16, (19.25 + 0.03 * i, iy + 0.02, zt + 0.055), (0, 90, 70 + 8 * i), COLORS["胡萝卜"],
                          "F1A_胡萝卜", segments=8, r_top=0.004)
        kit.tag(cr, room=r, float_ok=True)
    bk = kit.lathe([(0, 0), (0.13, 0), (0.17, 0.12), (0.165, 0.12), (0.125, 0.012), (0, 0.012)], 24,
                   (20.15, iy + 0.2, zt + 0.04), None, WICKER, "F1A_果篮")
    kit.tag(bk, room=r, label_zh="水果篮", float_ok=True)
    for i, (dx, dy) in enumerate(((0, 0), (0.07, 0.04), (-0.07, 0.03), (0.03, -0.07), (-0.05, -0.05))):
        fruit(("苹果红", "苹果绿", "橙", "梨", "苹果红")[i], 20.15 + dx, iy + 0.2 + dy, zt + 0.055, r)
    sink = kit.lathe([(0, 0), (0.18, 0), (0.2, 0.15), (0.21, 0.155), (0.195, 0.155), (0.175, 0.012), (0, 0.012)], 48,
                     (20.6, iy + 0.25, zt + 0.041 - 0.155), None, COPPER, "F1A_中岛铜水槽")
    kit.tag(sink, room=r, float_ok=True, label_zh="备菜铜水槽")
    circ = [(0.012 * math.cos(q), 0.012 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    fc = kit.sweep([(20.6, iy + 0.48, zt + 0.04), (20.6, iy + 0.48, zt + 0.38), (20.6, iy + 0.36, zt + 0.42),
                    (20.6, iy + 0.28, zt + 0.32)], circ, mat=M("黄铜_拉丝"), name="F1A_中岛龙头")
    kit.tag(fc, room=r, float_ok=True)
    # 吧凳：3 张高凳 + 2 张孩子矮凳
    for x in (18.55, 19.45, 20.35):
        stool(x, iy - 0.85, 0.66, r, "岛台吧凳")
    for x in (17.15, 17.65):
        stool(x, iy - 0.8, 0.42, r, "孩子矮凳", r=0.16)
    pot_rack(19.45, iy, r)
    for x in (17.4, 21.15):
        pendant(x, iy, F + 1.9, r, "岛台灯笼吊灯%.0f" % x)
    # ---- 北墙：法式电炉灶 + 罩烟机 + 两侧柜 + 吊柜；门东侧咖啡台；东北角冰箱
    french_range(17.6, KY1 - 0.35, r)
    hood(17.6, KY1, r)
    zc = cab_run((KX0 + 16.78) / 2, KY1 - 0.32, 0, 16.78 - KX0, 0.63, 0.92, r, "北墙西柜", top=M("白大理石"))
    cab_run((18.42 + 19.3) / 2, KY1 - 0.32, 0, 19.3 - 18.42, 0.63, 0.92, r, "北墙灶东柜", top=M("白大理石"))
    tile = kit.box((19.3 - KX0, 0.012, 0.85), ((KX0 + 19.3) / 2, KY1 - 0.006, zc), None, M("瓷砖_卫生间白"),
                   "F1A_灶台墙砖", anchor="bottom")
    kit.tag(tile, room=r, role="wall_mounted", float_ok=True, label_zh="白瓷砖挡水墙")
    wall_cab((KX0 + 16.6) / 2, KY1 - 0.18, 0, 16.6 - KX0 - 0.02, 0.34, F + 1.75, 0.95, r, "北墙西")
    # 炉边：油瓶、调料罐、木勺罐；刀挂到灶东墙上的磁吸刀条（刀尖离地 ≥1.5 m，孩子够不着）
    ys_ = KY1 - 0.012                      # 白瓷砖挡水墙表面
    blk = kit.beveled_box((0.5, 0.018, 0.045), (18.93, ys_ - 0.009, F + 1.66), None, M("铸铁_黑"), "F1A_磁吸刀条",
                          anchor="bottom", width=0.004)
    kit.tag(blk, room=r, role="wall_mounted", float_ok=True, label_zh="磁吸刀条（离地 1.5 m 以上）")
    for i, (bw, bh) in enumerate(((0.045, 0.2), (0.035, 0.16), (0.03, 0.13), (0.05, 0.18))):
        xk = 18.75 + 0.12 * i
        kb = kit.box((bw, 0.003, bh), (xk, ys_ - 0.02, F + 1.705 - bh), None, M("不锈钢_拉丝"), "F1A_刀身",
                     anchor="bottom")
        kit.tag(kb, room=r, role="wall_mounted", float_ok=True)
        kh = kit.box((0.022, 0.02, 0.1), (xk, ys_ - 0.02, F + 1.705), None, M("铸铁_黑"), "F1A_刀柄", anchor="bottom")
        kit.tag(kh, room=r, role="wall_mounted", float_ok=True)
    crock = kit.lathe([(0, 0), (0.07, 0), (0.075, 0.16), (0.07, 0.16), (0.065, 0.01), (0, 0.01)], 20,
                      (16.25, KY1 - 0.3, zc), None, CERAMIC, "F1A_勺罐")
    kit.tag(crock, room=r, float_ok=True)
    for i in range(4):
        a = i * math.pi / 2
        sp = kit.cylinder(0.008, 0.3, (16.25 + 0.025 * math.cos(a), KY1 - 0.3 + 0.025 * math.sin(a), zc + 0.01),
                          (8 * math.cos(a), 8 * math.sin(a), 0), OAKSEAT, "F1A_木勺", segments=6)
        kit.tag(sp, room=r, float_ok=True)
    for i, (m, hh) in enumerate(((M("玻璃_彩色_绿"), 0.28), (M("玻璃_彩色_琥珀"), 0.24), (M("玻璃_清"), 0.2))):
        b = kit.lathe([(0, 0), (0.035, 0), (0.035, hh * 0.7), (0.012, hh * 0.85), (0.012, hh), (0, hh)], 14,
                      (18.6 + 0.08 * i, KY1 - 0.18, zc), None, m, "F1A_油瓶")
        kit.tag(b, room=r, float_ok=True, role="glass")
    # 门东：咖啡台 + 吊柜 + 电水壶 + 咖啡机
    zc2 = cab_run((20.72 + 22.5) / 2, KY1 - 0.32, 0, 22.5 - 20.72, 0.63, 0.92, r, "咖啡台", top=M("白大理石"))
    wall_cab((20.72 + 22.5) / 2, KY1 - 0.18, 0, 22.5 - 20.72 - 0.02, 0.34, F + 1.6, 0.95, r, "咖啡台")
    push_back(kit.place("kettle_electric", (21.0, KY1 - 0.3, zc2), 0, label_zh="电水壶", room=r), "+y", KY1 - 0.04)   # 靠墙放
    cm = [kit.beveled_box((0.3, 0.36, 0.38), (21.6, KY1 - 0.3, zc2), None, M("不锈钢_拉丝"), "a", anchor="bottom",
                          width=0.02),
          kit.box((0.2, 0.05, 0.03), (21.6, KY1 - 0.5, zc2 + 0.25), None, M("铸铁_黑"), "b", anchor="bottom"),
          kit.box((0.22, 0.16, 0.012), (21.6, KY1 - 0.44, zc2), None, M("铸铁_黑"), "c", anchor="bottom")]
    cmo = join(cm, "F1A_咖啡机")
    kit.tag(cmo, room=r, label_zh="咖啡机", float_ok=True)
    cup_saucer(21.6, KY1 - 0.46, zc2 + 0.012, r)
    for i in range(3):
        jar = kit.lathe([(0, 0), (0.06, 0), (0.06, 0.18), (0.05, 0.2), (0.0, 0.2)], 16, (22.05 + 0.13 * i, KY1 - 0.15, zc2),
                        None, CERAMIC, "F1A_储物罐")
        kit.tag(jar, room=r, float_ok=True)
    # 冰箱 + 冰箱上孩子的画
    kit.place("fridge_frenchdoor", (23.08, KY1 - 0.32, F), 0, label_zh="对开门冰箱", room=r, collide=True,
              clickable=True)
    for i, (dx, dz, m) in enumerate(((-0.2, 1.3, COLORS["黄"]), (0.15, 1.45, COLORS["苹果绿"]), (-0.1, 1.05, COLORS["橙"]))):
        pp = kit.box((0.2, 0.003, 0.26), (23.08 + dx, KY1 - 0.32 - 0.31, F + dz), (0, 0, 4 * (i - 1)), m,
                     "F1A_冰箱上的画", anchor="bottom")
        kit.tag(pp, room=r, float_ok=True, role="wall_mounted", label_zh="孩子画的画")
    # ---- 东墙：两窗之间水槽柜 + 开放搁板；两窗下靠窗软座
    ex = KX1 - 0.32
    cab_run(ex, (10.975 + 11.8) / 2, -90, 0.825, 0.63, 0.88, r, "东墙水槽柜南", top=None)
    cab_run(ex, 12.25, -90, 0.9, 0.63, 0.6, r, "东墙水槽下柜", top=None)
    cab_run(ex, (12.7 + 13.525) / 2, -90, 0.825, 0.63, 0.88, r, "东墙水槽柜北", top=None)
    zs = F + 0.92
    slab_hole(ex - 0.33, 12.25 - 1.285, KX1, 12.25 + 1.285, zs - 0.04, 0.04,
              [(ex - 0.27, 11.84), (ex + 0.25, 11.84), (ex + 0.25, 12.66), (ex - 0.27, 12.66)], M("白大理石"),
              "F1A_水槽台面", r)
    sk = kit.extrude_polygon([(ex - 0.29, 11.82), (ex + 0.27, 11.82), (ex + 0.27, 12.68), (ex - 0.29, 12.68)],
                             zs - 0.28, zs - 0.04, CERAMIC, "a",
                             holes=[[(ex - 0.25, 11.86), (ex + 0.23, 11.86), (ex + 0.23, 12.64), (ex - 0.25, 12.64)]])
    fs = [sk, kit.box((0.5, 0.8, 0.02), (ex - 0.01, 12.25, zs - 0.28), None, CERAMIC, "b", anchor="bottom"),
          kit.box((0.03, 0.86, 0.3), (ex - 0.33, 12.25, zs - 0.31), None, CERAMIC, "apron", anchor="bottom")]
    fso = join(fs, "F1A_陶瓷围裙水槽")
    kit.tag(fso, room=r, label_zh="陶瓷围裙水槽", float_ok=True)
    br = kit.sweep([(KX1 - 0.04, 12.25, zs), (KX1 - 0.04, 12.25, zs + 0.32), (KX1 - 0.2, 12.25, zs + 0.36),
                    (KX1 - 0.32, 12.25, zs + 0.28)], circ, mat=M("黄铜_拉丝"), name="F1A_桥式龙头")
    kit.tag(br, room=r, float_ok=True, label_zh="黄铜桥式龙头")
    tile2 = kit.box((0.012, 2.55, 0.62), (KX1 - 0.006, 12.25, zs), None, M("瓷砖_卫生间白"), "F1A_水槽墙砖",
                    anchor="bottom")
    kit.tag(tile2, room=r, role="wall_mounted", float_ok=True)
    for zz in (F + 1.62, F + 2.02):
        sh = kit.beveled_box((0.3, 2.3, 0.04), (KX1 - 0.15, 12.25, zz), None, M("白橡木"), "F1A_开放搁板",
                             anchor="bottom", width=0.006)
        kit.tag(sh, room=r, role="wall_mounted", float_ok=True, label_zh="开放搁板")
        for i in range(8):
            yy = 11.25 + i * 0.28
            if i % 3 == 0:
                bowl = kit.lathe([(0, 0), (0.05, 0), (0.09, 0.07), (0.085, 0.07), (0.045, 0.006), (0, 0.006)], 18,
                                 (KX1 - 0.16, yy, zz + 0.04), None, CERAMIC, "F1A_搁板碗")
                kit.tag(bowl, room=r, float_ok=True)
            elif i % 3 == 1:
                pl = kit.cylinder(0.12, 0.012, (KX1 - 0.07, yy, zz + 0.04), (0, 75, 0), CERAMIC, "F1A_搁板立盘",
                                  segments=20)
                kit.tag(pl, room=r, float_ok=True)
            else:
                jar = kit.lathe([(0, 0), (0.045, 0), (0.045, 0.16), (0.03, 0.18), (0.0, 0.18)], 14,
                                (KX1 - 0.15, yy, zz + 0.04), None, M("玻璃_清"), "F1A_玻璃罐")
                kit.tag(jar, room=r, float_ok=True, role="glass")
    sc = kit.place("pot_succulent", (KX1 - 0.15, 13.35, F + 2.06), 0, label_zh="多肉", room=r)
    kit.tag(sc, float_ok=True)
    for (yc, lab) in ((10.0, "靠窗软座"), (14.5, "靠窗软座")):
        cab_run(KX1 - 0.25, yc, -90, 1.45, 0.5, 0.42, r, "靠窗软座柜%.0f" % yc, body=CREAM, top=None, doors="door")
        cu = kit.beveled_box((1.43, 0.48, 0.08), (KX1 - 0.25, yc, F + 0.42), (0, 0, 90), M("亚麻布_浅蓝"),
                             "F1A_软座垫", anchor="bottom", width=0.03, segments=3)
        kit.tag(cu, room=r, label_zh=lab, float_ok=True)
        for dy in (-0.45, 0.45):
            pl = kit.beveled_box((0.38, 0.12, 0.36), (KX1 - 0.1, yc + dy, F + 0.5), (-12, 0, -90), M("天鹅绒_香槟金"),
                                 "F1A_软座靠垫", anchor="bottom", width=0.05, segments=3)
            kit.tag(pl, room=r, float_ok=True)
    kit.place("pot_succulent", (KX1 - 0.12, 9.7, F + 0.6), 0, label_zh="窗台香草", room=r)
    # ---- 西墙：高柜嵌两台烤箱（南）、碗碟架（北）
    wx = KX0 + 0.33
    cab_run(wx, 9.82, 90, 1.25, 0.65, 2.4, r, "烤箱高柜", body=CREAM, top=None, doors="door", label="烤箱高柜")
    for zz in (F + 0.9, F + 1.55):
        ov = kit.place("oven_builtin", (KX0 + 0.40, 9.82, zz), 90, label_zh="嵌入式烤箱", room=r)
        kit.tag(ov, float_ok=True)
    # 去牌子：门下沿那行厂牌字（white255255255 槽）换成门面底色。字补在门面的洞里，删了会露洞；两台共用一份网格
    for o in [ov] + list(ov.children_recursive):
        mats = getattr(o.data, "materials", [])
        槽 = {m.name.split(".")[0]: (i, m) for i, m in enumerate(mats) if m}
        if "white255255255" in 槽 and "black150150160" in 槽:
            mats[槽["white255255255"][0]] = 槽["black150150160"][1]
    cab_run(KX0 + 0.27, 14.25, 90, 1.9, 0.5, 0.9, r, "碗碟柜下柜", top=M("白橡木"))
    dr = []
    for zz in (F + 1.4, F + 1.75, F + 2.1, F + 2.45):
        dr.append((KX0 + 0.13, 14.25, zz, 0.24, 1.9, 0.025, 0))
    dr += [(KX0 + 0.13, 13.3 + 0.01, F + 1.85, 0.24, 0.02, 1.0, 0), (KX0 + 0.13, 15.2 - 0.01, F + 1.85, 0.24, 0.02, 1.0, 0),
           (KX0 + 0.13, 14.25, F + 2.5, 0.3, 1.96, 0.06, 0)]
    dro = cuboids("F1A_碗碟架", dr, CREAM)
    kit.tag(dro, room=r, role="wall_mounted", float_ok=True, label_zh="碗碟架")
    for zz in (F + 1.425, F + 1.775, F + 2.125):
        for i in range(6):
            pl = kit.cylinder(0.12, 0.012, (KX0 + 0.06, 13.55 + i * 0.28, zz + 0.012), (0, 75, 0), COLORS["蓝白瓷"],
                              "F1A_蓝白瓷盘", segments=20)
            kit.tag(pl, room=r, float_ok=True)
    kit.place("pot_enamel", (KX0 + 0.27, 13.8, F + 0.9), 90, label_zh="搪瓷锅", room=r)
    fruit_bowl(KX0 + 0.27, 14.6, F + 0.9, r, r=0.14, m=COLORS["蓝白瓷"])
    # ---- 南墙：留言黑板 + 矮柜（门西）、食谱书架（门东）
    zl = cab_run(17.0, KY0 + 0.23, 180, 2.4, 0.45, 0.9, r, "南墙矮柜", top=M("白大理石"))
    bb = kit.beveled_box((1.6, 0.025, 0.9), (17.0, KY0 + 0.04, F + 1.45), (0, 0, 180), COLORS["黑板"], "F1A_留言黑板",
                         anchor="bottom", width=0.006)
    bf = kit.beveled_box((1.7, 0.035, 1.0), (17.0, KY0 + 0.01, F + 1.4), (0, 0, 180), OAKSEAT, "F1A_黑板框",
                         anchor="bottom", width=0.006)
    kit.tag(bb, room=r, role="wall_mounted", float_ok=True, label_zh="家里的留言黑板")
    kit.tag(bf, room=r, role="wall_mounted", float_ok=True)
    chalk = cuboids("F1A_粉笔字", [(16.6 + 0.12 * i, KY0 + 0.054, F + 1.95 - 0.12 * (i % 3), 0.08, 0.002, 0.012, 0)
                                for i in range(7)], COLORS["粉笔"])
    kit.tag(chalk, room=r, role="wall_mounted", float_ok=True)
    push_back(kit.place("microwave_vintage", (16.3, KY0 + 0.25, zl), 180, label_zh="微波炉", room=r), "-y", KY0 + 0.03)   # H28
    kit.place("basket_wicker_01", (17.5, KY0 + 0.25, zl), 180, label_zh="藤编篮", room=r)
    kit.place("bookshelf_display_01", (21.7, KY0 + 0.2, F), 180, label_zh="食谱书架", room=r, collide=True)
    # 天花灯
    for (x, y) in ((16.8, 10.3), (22.1, 10.3), (16.8, 14.7), (22.1, 14.7)):
        flush_light(x, y, r, 22, "%.0f_%.0f" % (x, y))
    wcl = kit.place("wall_clock_01", (19.5, KY0 + 0.03, F + 3.3), 180, label_zh="挂钟", room=r)
    kit.tag(wcl, role="wall_mounted", float_ok=True)


# ------------------------------------------------------------------ 备餐间
def servery():
    r = "F1_SERVERY"
    X0, X1, Y0, Y1 = 7.1 + FT, 11.0 - 0.1 - FT, 9.1 + FT, 14.0 - 0.1 - FT
    zt = cab_run((X0 + X1) / 2, Y1 - 0.3, 0, X1 - X0, 0.6, 0.92, r, "备餐台", body=WOODW, top=M("白大理石"),
                 doors="door", label="白色备餐柜")
    wall_cab((X0 + X1) / 2, Y1 - 0.18, 0, X1 - X0 - 0.02, 0.34, F + 1.55, 1.1, r, "备餐间", body=WOODW)
    tile = kit.box((X1 - X0, 0.012, 0.6), ((X0 + X1) / 2, Y1 - 0.006, zt), None, M("瓷砖_卫生间白"), "F1A_备餐墙砖",
                   anchor="bottom")
    kit.tag(tile, room=r, role="wall_mounted", float_ok=True)
    # 台面：叠盘、餐巾、玻璃罩蛋糕、托盘酒杯、温菜锅
    for k in range(3):
        for i in range(7):
            pl = kit.cylinder(0.13, 0.012, (X0 + 0.45 + 0.3 * k, Y1 - 0.3, zt + 0.013 * i), None, CERAMIC, "F1A_备餐叠盘",
                              segments=24)
            kit.tag(pl, room=r, float_ok=True)
    nap = cuboids("F1A_叠餐巾", [(X0 + 1.5, Y1 - 0.3, zt + 0.01 + 0.02 * i, 0.22, 0.22, 0.018, 3 * i) for i in range(5)],
                  M("亚麻布_本色"))
    kit.tag(nap, room=r, float_ok=True)
    stand = kit.lathe([(0, 0), (0.07, 0), (0.03, 0.03), (0.025, 0.1), (0.15, 0.11), (0.15, 0.12), (0, 0.12)], 48,
                      (X0 + 2.3, Y1 - 0.3, zt), None, CERAMIC, "F1A_蛋糕台")
    cake = kit.cylinder(0.11, 0.09, (X0 + 2.3, Y1 - 0.3, zt + 0.12), None, COLORS["蜡"], "F1A_奶油蛋糕", segments=48)
    dome = kit.lathe([(0.14, 0), (0.14, 0.12), (0.11, 0.2), (0.04, 0.24), (0.015, 0.26), (0, 0.27)], 48,
                     (X0 + 2.3, Y1 - 0.3, zt + 0.12), None, M("玻璃_清"), "F1A_玻璃罩")
    for o in (stand, cake):
        kit.tag(o, room=r, float_ok=True, label_zh="玻璃罩蛋糕")
    kit.tag(dome, room=r, float_ok=True, role="glass")
    ch = [kit.box((0.5, 0.32, 0.01), (X0 + 3.1, Y1 - 0.3, zt), None, M("不锈钢_拉丝"), "a", anchor="bottom"),
          kit.lathe([(0, 0), (0.14, 0), (0.15, 0.08), (0.12, 0.1), (0.03, 0.12), (0, 0.13)], 24, (X0 + 3.1, Y1 - 0.3, zt + 0.06),
                    None, M("不锈钢_拉丝"), "b")]
    cho = join(ch, "F1A_保温餐锅")
    kit.tag(cho, room=r, float_ok=True, label_zh="保温餐锅")
    # 西南角白色高餐具柜（门西侧）
    cab_run(X0 + 0.23, (Y0 + 10.75) / 2, 90, 10.75 - Y0, 0.45, 2.3, r, "备餐高柜", body=WOODW, top=None, doors="door",
            label="白色餐具高柜")
    # 东南：窄上菜桌（往餐厅端菜）
    ps = [kit.beveled_box((1.4, 0.5, 0.04), (X1 - 0.3, 10.0, F + 0.86), (0, 0, 90), M("白大理石"), "t", anchor="bottom",
                          width=0.008)]
    ps.append(louis_legs(X1 - 0.3, 10.0, 90, 1.36, 0.46, 0.86, "legs"))
    st_ = join(ps, "F1A_上菜桌")
    kit.tag(st_, room=r, label_zh="上菜桌", collide=True, clickable=True)
    for i in range(4):
        g = kit.lathe([(0, 0), (0.035, 0), (0.035, 0.008), (0.005, 0.02), (0.005, 0.1), (0.04, 0.13), (0.044, 0.21),
                       (0.04, 0.21), (0, 0.14)], 24, (X1 - 0.3, 9.6 + 0.12 * i, F + 0.9), None, M("玻璃_清"), "F1A_上菜桌酒杯")
        kit.tag(g, room=r, role="glass", float_ok=True)
    fruit_bowl(X1 - 0.3, 10.4, F + 0.9, r, r=0.15)
    flush_light((X0 + X1) / 2, (Y0 + Y1) / 2, r, 28)


# ------------------------------------------------------------------ 备餐储藏间（冷库 + 通顶食品架）
def pantry():
    r = "F1_PANTRY"
    X0, X1, Y0, Y1 = 11.0 + 0.1 + FT, 15.0 - 0.1 - FT, 9.1 + FT, 16.0 - 0.1 - FT
    # 步入式冷库（南端）
    cy1 = 10.85
    ch = 2.6
    W_ = M("不锈钢_拉丝")
    pan = [(X0 + 0.04, (Y0 + cy1) / 2, F + ch / 2, 0.08, cy1 - Y0, ch, 0),
           (X1 - 0.04, (Y0 + cy1) / 2, F + ch / 2, 0.08, cy1 - Y0, ch, 0),
           ((X0 + X1) / 2, (Y0 + cy1) / 2, F + ch - 0.04, X1 - X0, cy1 - Y0, 0.08, 0),
           ((X0 + 12.5) / 2, cy1 - 0.04, F + ch / 2, 12.5 - X0, 0.08, ch, 0),
           ((13.5 + X1) / 2, cy1 - 0.04, F + ch / 2, X1 - 13.5, 0.08, ch, 0),
           (13.0, cy1 - 0.04, F + 2.3 + 0.15, 1.0, 0.08, 0.3, 0)]
    cr = cuboids("F1A_步入式冷库", pan, COLORS["冷库白"])
    kit.bevel(cr, 0.006)
    kit.tag(cr, room=r, label_zh="步入式冷库", clickable=True, collide=True)
    dr = kit.beveled_box((0.98, 0.1, 2.28), (13.0, cy1 - 0.03, F + 0.01), None, W_, "F1A_冷库门", anchor="bottom",
                         width=0.01)
    kit.tag(dr, room=r, label_zh="冷库门", float_ok=True)
    hd = kit.box((0.05, 0.08, 0.4), (13.38, cy1 - 0.13, F + 0.95), None, M("黄铜_拉丝"), "F1A_冷库门把手", anchor="bottom")
    win = kit.box((0.3, 0.012, 0.4), (13.0, cy1 - 0.085, F + 1.45), None, M("玻璃_磨砂"), "F1A_冷库门窗", anchor="bottom")
    disp = kit.box((0.16, 0.012, 0.07), (13.75, cy1 - 0.085, F + 1.75), None, mat.paint("#6FE07A", 0.3, name="F1A_温度屏"),
                   "F1A_冷库温度屏", anchor="bottom")
    for o in (hd, win, disp):
        kit.tag(o, room=r, float_ok=True)
    # 通顶食品架（西墙、东墙、北墙两段），带滑轨梯
    Ht = C - 0.04 - F
    racks = [("西", X0 + 0.2, (12.15 + Y1) / 2, 90, Y1 - 12.15), ("东", X1 - 0.2, (13.25 + Y1) / 2, -90, Y1 - 13.25),
             ("北西", (X0 + 0.45 + 12.4) / 2, Y1 - 0.2, 0, 12.4 - X0 - 0.45),
             ("北东", (13.6 + X1 - 0.45) / 2, Y1 - 0.2, 0, X1 - 0.45 - 13.6)]
    JARS = []
    for (k, m) in ((0, "意面"), (1, "豆"), (2, "米")):
        j = join([kit.lathe([(0, 0), (0.05, 0), (0.05, 0.2), (0.04, 0.22), (0, 0.22)], 8, (0, 0, -50), None, M("玻璃_清"),
                            "a"),
                  kit.cylinder(0.046, 0.15, (0, 0, -50 + 0.005), None, COLORS[m], "b", segments=8),
                  kit.cylinder(0.042, 0.02, (0, 0, -50 + 0.22), None, OAKSEAT, "c", segments=8)], "F1A_储物玻璃罐_" + m)
        JARS.append(j)
    BOX = [kit.box((0.3, 0.3, 0.22), (0, 0, -50), None, KRAFT, "F1A_储物纸箱", anchor="bottom"),
           kit.box((0.34, 0.3, 0.2), (0, 0, -50), None, WICKER, "F1A_储物藤筐", anchor="bottom")]
    for b in BOX:
        kit.apply_modifiers(b)
    for (nm, x, y, rot, L) in racks:
        tr = TR(x, y, rot)
        bx = []
        ns = 9
        for i in range(ns + 1):
            zz = F + 0.12 + i * (Ht - 0.15) / ns
            p = tr(0, 0)
            bx.append((p[0], p[1], zz, L, 0.4, 0.025, rot))
        nu = max(2, int(L / 0.9) + 1)
        for i in range(nu):
            p = tr(-L / 2 + 0.02 + (L - 0.04) * i / (nu - 1), 0)
            bx.append((p[0], p[1], F + Ht / 2, 0.035, 0.42, Ht, rot))
        o = cuboids("F1A_通顶食品架_" + nm, bx, M("白橡木"))
        kit.tag(o, room=r, label_zh="通顶食品架", collide=True)
        for i in range(ns):
            zz = F + 0.12 + i * (Ht - 0.15) / ns + 0.0125
            n_ = int((L - 0.1) / 0.16)
            for j in range(n_):
                lx = -L / 2 + 0.1 + j * 0.16
                p = tr(lx, 0.02)
                h_ = (i * 7 + j * 3) % 11
                if i == 0 or i >= 5:
                    if j % 3 == 0:
                        kit.tag(kit.dup(BOX[(i + j) % 2], (p[0], p[1], zz), rot), room=r, float_ok=True)
                elif h_ < 5 and 1 <= i <= 3:
                    kit.tag(kit.dup(JARS[(i + j) % 3], (p[0], p[1], zz), rot), room=r, float_ok=True)
                elif h_ < 8 and j % 3 == 0:
                    kit.tag(kit.dup(BOX[(i + j) % 2], (p[0], p[1], zz), rot), room=r, float_ok=True)
    # 滑轨梯（西墙食品架）
    rail = kit.cylinder(0.015, Y1 - 12.15, (X0 + 0.45, 12.15, F + 3.3), (-90, 0, 0), M("黄铜_拉丝"), "F1A_梯子滑轨",
                        segments=10)
    kit.tag(rail, room=r, role="wall_mounted", float_ok=True)
    lad = []
    xb, xt, zt_ = X0 + 1.0, X0 + 0.47, F + 3.3
    ang = math.degrees(math.atan2(xb - xt, zt_ - F))
    Lr = math.hypot(xb - xt, zt_ - F)
    for sy in (-0.22, 0.22):
        lad.append(kit.box((0.05, 0.05, Lr), ((xb + xt) / 2, 14.2 + sy, (F + zt_) / 2), (0, -ang, 0), OAKSEAT, "rail"))
    for k in range(10):
        u = (k + 0.6) / 10.6
        lad.append(kit.box((0.04, 0.44, 0.03), (xb + (xt - xb) * u, 14.2, F + (zt_ - F) * u), None, OAKSEAT, "rung"))
    hc = [(0.006 * math.cos(q), 0.006 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    for sy in (-0.22, 0.22):
        rx, rz, yy = X0 + 0.45, F + 3.3, 14.2 + sy
        arc = [(rx + 0.022 * math.cos(math.radians(a)), yy, rz + 0.022 * math.sin(math.radians(a))) for a in range(-20, 221, 30)]
        lad.append(kit.sweep([(xt + 0.042, yy, rz - 0.13), (xt + 0.04, yy, rz - 0.04)] + arc, hc, mat=M("黄铜_拉丝"), name="hook"))
        for dz in (-0.12, -0.07):
            lad.append(kit.cylinder(0.008, 0.008, (xt + 0.04, yy, rz + dz), (0, 90, 0), M("黄铜_拉丝"), "rivet", segments=10))
    lo = join(lad, "F1A_滑轨梯")
    kit.tag(lo, room=r, label_zh="滑轨梯", clickable=True)
    # 地上：土豆麻袋、蔬菜筐
    for i, (x, y) in enumerate(((X1 - 0.35, 11.4), (X1 - 0.35, 12.0))):
        sk = potato_sack(x, y, 10 * i, i)
        kit.tag(sk, room=r, label_zh="土豆麻袋", collide=True)
    crate = kit.beveled_box((0.5, 0.36, 0.22), (X0 + 0.35, 11.3, F), None, M("白橡木"), "F1A_蔬菜筐", anchor="bottom",
                            width=0.006)
    kit.tag(crate, room=r, label_zh="蔬菜筐", collide=True)
    for i in range(6):
        fruit(("番茄", "土豆" if False else "橙", "番茄", "柠檬", "苹果绿", "番茄")[i], X0 + 0.2 + 0.06 * i, 11.3 + 0.05 * (i % 2),
              F + 0.22, r)
    flush_light((X0 + X1) / 2, 12.6, r, 22, "a")
    flush_light((X0 + X1) / 2, 14.6, r, 22, "b")


# ------------------------------------------------------------------ 后门厅·洗衣·洗爪
def mudroom():
    r = "F1_MUD"
    XE = 23.7 - FT
    YS = 16.0 + 0.1 + FT
    YN = 21.5 - 0.1 - FT
    # 门垫
    mt = kit.beveled_box((0.8, 1.3, 0.012), (XE - 0.55, 18.75, F), None, COLORS["椰棕"], "F1A_后门椰棕垫", anchor="bottom",
                         width=0.004)
    kit.tag(mt, room=r, label_zh="门垫", float_ok=True)
    # 北墙：换鞋凳（下格放藤筐）+ 挂钩板 + 搁板 + 雨衣
    bx0, bx1 = 19.0, 21.45
    bc = (bx0 + bx1) / 2
    cb = [(bc, YN - 0.21, F + 0.035, bx1 - bx0, 0.4, 0.07, 0), (bc, YN - 0.01, F + 0.21, bx1 - bx0, 0.02, 0.42, 0)]
    for i in range(5):
        xx = bx0 + 0.01 + i * (bx1 - bx0 - 0.02) / 4
        cb.append((xx, YN - 0.21, F + 0.21, 0.02, 0.4, 0.42, 0))
    bench = [cuboids("a", cb, CREAM),
             kit.beveled_box((bx1 - bx0 + 0.04, 0.46, 0.045), (bc, YN - 0.23, F + 0.42), None, M("白橡木"), "b",
                             anchor="bottom", width=0.008)]
    bo = join(bench, "F1A_换鞋凳")
    kit.tag(bo, room=r, label_zh="换鞋凳", clickable=True, collide=True)
    for i in range(4):
        x = bx0 + 0.32 + i * 0.6
        bkt = kit.beveled_box((0.5, 0.34, 0.26), (x, YN - 0.22, F + 0.07), None, WICKER, "F1A_鞋筐", anchor="bottom",
                              width=0.02)
        kit.tag(bkt, room=r, label_zh="鞋筐", float_ok=True)
    board = kit.beveled_box((bx1 - bx0, 0.025, 0.22), (bc, YN - 0.012, F + 1.55), None, CREAM, "F1A_挂钩板",
                            anchor="bottom", width=0.005)
    shelf = kit.beveled_box((bx1 - bx0 + 0.04, 0.3, 0.035), (bc, YN - 0.15, F + 1.95), None, M("白橡木"), "F1A_门厅搁板",
                            anchor="bottom", width=0.006)
    for o in (board, shelf):
        kit.tag(o, room=r, role="wall_mounted", float_ok=True)
    for i in range(6):
        x = bx0 + 0.2 + i * 0.41
        hk = kit.cylinder(0.01, 0.08, (x, YN - 0.025, F + 1.66), (90, 0, 0), M("黄铜_拉丝"), "F1A_挂钩", segments=8)
        kit.tag(hk, room=r, role="wall_mounted", float_ok=True)
    # 雨衣：两件大人（藏青、橄榄）两件孩子（黄、红）
    for i, (k, s) in enumerate((("藏青", 1.0), ("黄", 0.7), ("红", 0.7), ("橄榄", 1.0))):
        x = bx0 + 0.2 + (i + 1) * 0.41
        hh = 0.95 * s
        coat = [kit.beveled_box((0.42 * s, 0.13, hh), (x, YN - 0.1, F + 1.66 - hh), None, COLORS[k], "a",
                                anchor="bottom", width=0.04, segments=3),
                kit.beveled_box((0.22 * s, 0.16, 0.2 * s), (x, YN - 0.1, F + 1.62 - 0.04), None, COLORS[k], "hood",
                                anchor="bottom", width=0.05, segments=3)]
        co = join(coat, "F1A_雨衣_" + k)
        kit.tag(co, room=r, role="wall_mounted", float_ok=True, label_zh="雨衣")
    # 雨靴（凳前）
    boot = join([kit.beveled_box((0.1, 0.26, 0.06), (0, 0.04, -50), None, COLORS["黄"], "a", anchor="bottom", width=0.025),
                 kit.cylinder(0.055, 0.28, (0, -0.04, -50), None, COLORS["黄"], "b", segments=14)], "F1A_雨靴源")
    for i, (x, k, s) in enumerate(((19.3, "黄", 0.7), (19.45, "黄", 0.7), (20.5, "橄榄", 1.0), (20.65, "橄榄", 1.0),
                                   (21.0, "红", 0.7), (21.15, "红", 0.7))):
        o = kit.dup(boot, (x, YN - 0.62, F), 8 * (i % 2 * 2 - 1), scale=s)
        if k != "黄":
            o.data = o.data.copy()
            o.data.materials[0] = COLORS[k]
        kit.tag(o, room=r, label_zh="雨靴", float_ok=True)
    # 搁板上：草帽、篮子
    hat = kit.lathe([(0, 0), (0.2, 0), (0.2, 0.01), (0.1, 0.02), (0.095, 0.1), (0, 0.11)], 24, (bc - 0.6, YN - 0.15, F + 1.985),
                    None, WICKER, "F1A_草帽")
    kit.tag(hat, room=r, float_ok=True, label_zh="草帽")
    gb = kit.beveled_box((0.4, 0.26, 0.18), (bc + 0.5, YN - 0.15, F + 1.985), None, WICKER, "F1A_手套篮",
                         anchor="bottom", width=0.02)
    kit.tag(gb, room=r, label_zh="手套篮", float_ok=True)
    # 凳上：刚摘的菜篮
    vb = kit.lathe([(0, 0), (0.16, 0), (0.2, 0.14), (0.195, 0.14), (0.155, 0.012), (0, 0.012)], 24, (bx0 + 0.45, YN - 0.24,
                                                                                                F + 0.465), None,
                   WICKER, "F1A_菜篮")
    kit.tag(vb, room=r, label_zh="菜园刚摘的菜", float_ok=True)
    for i, (dx, dy, k) in enumerate(((0, 0, "番茄"), (0.06, 0.04, "番茄"), (-0.07, 0.03, "苹果绿"), (0.03, -0.07, "柠檬"))):
        fruit(k, bx0 + 0.45 + dx, YN - 0.24 + dy, F + 0.48, r)
    for i in range(3):
        cr = kit.cylinder(0.016, 0.18, (bx0 + 0.42 + 0.04 * i, YN - 0.2, F + 0.52), (0, 70, 30 * i), COLORS["胡萝卜"],
                          "F1A_菜篮胡萝卜", segments=8, r_top=0.004)
        kit.tag(cr, room=r, float_ok=True)
    # 小狗洗爪池（东南角，靠南墙）
    wx0, wx1 = 22.2, XE
    wc = (wx0 + wx1) / 2
    tub = kit.extrude_polygon([(wx0, YS), (wx1, YS), (wx1, YS + 0.8), (wx0, YS + 0.8)], F, F + 0.55, M("瓷砖_卫生间白"),
                              "F1A_洗爪池", holes=[[(wx0 + 0.08, YS + 0.08), (wx1 - 0.08, YS + 0.08), (wx1 - 0.08, YS + 0.72),
                                                     (wx0 + 0.08, YS + 0.72)]])
    kit.tag(tub, room=r, label_zh="小狗洗爪池", clickable=True, collide=True)
    bot = kit.box((wx1 - wx0 - 0.16, 0.64, 0.03), (wc, YS + 0.4, F + 0.2), None, M("不锈钢_拉丝"), "F1A_洗爪池底",
                  anchor="bottom")
    kit.tag(bot, room=r, float_ok=True)
    rim = kit.extrude_polygon([(wx0 - 0.02, YS), (wx1, YS), (wx1, YS + 0.82), (wx0 - 0.02, YS + 0.82)], F + 0.55, F + 0.58,
                              M("白大理石"), "F1A_洗爪池沿",
                              holes=[[(wx0 + 0.08, YS + 0.08), (wx1 - 0.08, YS + 0.08), (wx1 - 0.08, YS + 0.72),
                                      (wx0 + 0.08, YS + 0.72)]])
    kit.tag(rim, room=r, float_ok=True)
    step = kit.beveled_box((0.5, 0.36, 0.22), (wx0 - 0.3, YS + 0.45, F), None, M("白橡木"), "F1A_小狗踏步",
                           anchor="bottom", width=0.01)
    kit.tag(step, room=r, label_zh="小狗踏步", collide=True)
    tw = kit.box((wx1 - wx0, 0.012, 1.0), (wc, YS + 0.006, F + 0.55), None, M("瓷砖_卫生间白"), "F1A_洗爪池墙砖",
                 anchor="bottom")
    kit.tag(tw, room=r, role="wall_mounted", float_ok=True)
    sh = [kit.cylinder(0.012, 0.6, (wc + 0.3, YS + 0.05, F + 0.75), None, M("不锈钢_拉丝"), "bar", segments=8),
          kit.lathe([(0, 0), (0.04, 0), (0.035, 0.05), (0.012, 0.08), (0.012, 0.2), (0, 0.2)], 14, (wc + 0.3, YS + 0.12, F + 1.2),
                    (180, 0, 0), M("不锈钢_拉丝"), "head"),
          kit.box((0.06, 0.04, 0.12), (wc - 0.2, YS + 0.03, F + 0.85), None, M("不锈钢_拉丝"), "tap", anchor="bottom")]
    sho = join(sh, "F1A_洗爪池手持花洒")
    kit.tag(sho, room=r, role="wall_mounted", float_ok=True, label_zh="手持花洒")
    for i, k in enumerate(("毛巾蓝", "毛巾白")):
        t = kit.beveled_box((0.36, 0.05, 0.5), (wx0 - 0.35 - 0.42 * i, YS + 0.03, F + 0.95), None, COLORS[k], "F1A_狗毛巾",
                            anchor="bottom", width=0.015)
        kit.tag(t, room=r, role="wall_mounted", float_ok=True, label_zh="擦狗毛巾")
    rail = kit.cylinder(0.01, 0.9, (wx0 - 0.98, YS + 0.05, F + 1.45), (0, 90, 0), M("黄铜_拉丝"), "F1A_毛巾杆", segments=8)
    kit.tag(rail, room=r, role="wall_mounted", float_ok=True)
    for i in range(2):
        b = kit.lathe([(0, 0), (0.03, 0), (0.03, 0.14), (0.012, 0.17), (0, 0.17)], 12, (wx1 - 0.15 - 0.08 * i, YS + 0.77, F + 0.58),
                      None, COLORS["毛巾蓝" if i else "苹果绿"], "F1A_狗沐浴露")
        kit.tag(b, room=r, float_ok=True)
    # 狗窝 + 小狗
    bed = kit.lathe([(0, 0), (0.42, 0), (0.45, 0.05), (0.46, 0.16), (0.4, 0.2), (0.36, 0.14), (0.34, 0.07), (0, 0.07)], 32,
                    (21.15, 17.65, F), None, COLORS["狗垫"], "F1A_狗窝")
    kit.tag(bed, room=r, label_zh="小狗的窝", clickable=True, collide=True)
    dog = kit.place("dog_beagle", (21.15, 17.65, F + 0.07), 160, label_zh="小狗（比格）", room=r)
    bowl = kit.lathe([(0, 0), (0.08, 0), (0.1, 0.06), (0.09, 0.06), (0.07, 0.01), (0, 0.01)], 20, (21.25, 16.5, F), None,
                     M("不锈钢_拉丝"), "F1A_狗碗")
    kit.tag(bowl, room=r, label_zh="狗碗", float_ok=True)
    # 伞桶 + 伞（门北侧）
    ub = kit.lathe([(0, 0), (0.12, 0), (0.13, 0.55), (0.125, 0.55), (0.115, 0.02), (0, 0.02)], 20, (XE - 0.25, 20.95, F),
                   None, COPPER, "F1A_伞桶")
    kit.tag(ub, room=r, label_zh="伞桶", collide=True)
    for i, k in enumerate(("藏青", "红", "黄")):
        um = kit.cylinder(0.035, 0.85, (XE - 0.25 + 0.04 * (i - 1), 20.95 + 0.03 * (i % 2), F + 0.05), (6 * (i - 1), 4, 0),
                          COLORS[k], "F1A_雨伞", segments=8, r_top=0.012)
        kit.tag(um, room=r, float_ok=True, label_zh="雨伞")
    # 洗衣角（西段北墙）：洗衣机 + 烘干机 + 洗衣槽 + 吊柜 + 晾衣杆 + 熨衣板 + 洗衣篮
    LY = 19.0 - 0.1 - FT
    lx0, lx1 = 11.1 + FT, 15.95
    zl = F + 0.92
    slab_hole(lx0, LY - 0.66, lx1, LY, zl - 0.04, 0.04,
              [(12.92, LY - 0.53), (13.48, LY - 0.53), (13.48, LY - 0.13), (12.92, LY - 0.13)], M("白大理石"),
              "F1A_洗衣台面", r, label="洗衣台")
    side = kit.box((0.02, 0.66, 0.88), (12.79, LY - 0.33, F), None, CREAM, "F1A_洗衣台侧板", anchor="bottom")
    kit.tag(side, room=r, collide=True)
    WM = join([kit.beveled_box((0.6, 0.6, 0.82), (0, 0, -50), None, M("漆_白_半光"), "a", anchor="bottom", width=0.02),
               kit.lathe([(0.2, 0), (0.24, 0), (0.24, 0.03), (0.2, 0.04), (0.2, 0)], 48, (0, -0.3, -50 + 0.42), (90, 0, 0),
                         M("不锈钢_拉丝"), "ring"),
               kit.cylinder(0.2, 0.02, (0, -0.29, -50 + 0.42), (90, 0, 0), BLACKGLASS, "glass", segments=48),
               kit.box((0.5, 0.01, 0.08), (0, -0.305, -50 + 0.72), None, M("不锈钢_拉丝"), "panel", anchor="bottom")],
              "F1A_滚筒洗衣机")
    kit.tag(kit.dup(WM, (lx0 + 0.36, LY - 0.36, F)), room=r, label_zh="洗衣机", collide=True, clickable=True)
    kit.tag(kit.dup(WM, (lx0 + 1.0, LY - 0.36, F)), room=r, label_zh="烘干机", collide=True, clickable=True)
    us = join([kit.extrude_polygon([(12.9, LY - 0.55), (13.5, LY - 0.55), (13.5, LY - 0.11), (12.9, LY - 0.11)],
                                   zl - 0.3, zl - 0.04, M("不锈钢_拉丝"), "a",
                                   holes=[[(12.92, LY - 0.53), (13.48, LY - 0.53), (13.48, LY - 0.13), (12.92, LY - 0.13)]]),
               kit.box((0.58, 0.42, 0.02), (13.2, LY - 0.33, zl - 0.3), None, M("不锈钢_拉丝"), "b", anchor="bottom")],
              "F1A_洗衣槽")
    kit.tag(us, room=r, float_ok=True, label_zh="洗衣槽")
    tap = kit.sweep([(13.2, LY - 0.05, zl), (13.2, LY - 0.05, zl + 0.3), (13.2, LY - 0.25, zl + 0.33),
                     (13.2, LY - 0.3, zl + 0.24)], [(0.012 * math.cos(q), 0.012 * math.sin(q)) for q in
                                                    [k * math.pi / 4 for k in range(8)]],
                    mat=M("黄铜_拉丝"), name="F1A_洗衣槽龙头")
    kit.tag(tap, room=r, float_ok=True)
    # 洗衣台下：洗衣槽东侧柜门
    cab_run(13.2, LY - 0.33, 0, 0.8, 0.63, 0.6, r, "洗衣槽下柜", doors="door", top=None)
    pn = kit.box((0.8, 0.02, 0.28), (13.2, LY - 0.65, F + 0.6), None, CREAM, "F1A_洗衣槽面板", anchor="bottom")
    kit.tag(pn, room=r, float_ok=True)
    cab_run((13.6 + lx1) / 2, LY - 0.33, 0, lx1 - 13.6, 0.63, 0.88, r, "洗衣台下柜", doors="door", top=None)
    wall_cab((lx0 + lx1) / 2, LY - 0.18, 0, lx1 - lx0 - 0.02, 0.34, F + 1.75, 0.85, r, "洗衣角", glass=False)
    tt = kit.box((lx1 - lx0, 0.012, 0.6), ((lx0 + lx1) / 2, LY - 0.006, zl), None, M("瓷砖_卫生间白"), "F1A_洗衣墙砖",
                 anchor="bottom")
    kit.tag(tt, room=r, role="wall_mounted", float_ok=True)
    rod = kit.cylinder(0.012, 2.2, (12.4, LY - 0.5, F + 2.05), (0, 90, 0), M("黄铜_拉丝"), "F1A_晾衣杆", segments=10)
    kit.tag(rod, room=r, role="hanging", float_ok=True)
    for x in (12.6, 13.6):
        ch = kit.cylinder(0.006, C - (F + 2.05), (x, LY - 0.5, F + 2.05), None, M("黄铜_拉丝"), "F1A_晾衣杆吊杆", segments=6)
        kit.tag(ch, room=r, role="hanging", float_ok=True)
    for i, k in enumerate(("毛巾白", "亚麻布_浅蓝", "红", "毛巾白", "黄")):
        mm = COLORS[k] if k in COLORS else M(k)
        x = 12.55 + i * 0.4
        s = 0.7 if k in ("红", "黄") else 1.0
        sh_ = [kit.beveled_box((0.42 * s, 0.05, 0.62 * s), (x, LY - 0.5, F + 2.0 - 0.62 * s), None, mm, "a",
                               anchor="bottom", width=0.015),
               kit.cylinder(0.005, 0.38 * s, (x - 0.19 * s, LY - 0.5, F + 2.02), (0, 90, 0), M("白橡木"), "h", segments=6)]
        so = join(sh_, "F1A_晾着的衣服")
        kit.tag(so, room=r, role="hanging", float_ok=True, label_zh="晾着的衣服")
    # 熨衣板（西墙前）+ 熨斗
    ib = [kit.beveled_box((0.38, 1.2, 0.03), (11.62, 17.0, F + 0.85), None, M("亚麻布_浅蓝"), "top", anchor="bottom",
                          width=0.01)]
    for sy in (-1, 1):
        ib.append(kit.cylinder(0.012, 0.95, (11.62, 17.0 + sy * 0.3, F), (sy * 22, 0, 0), M("不锈钢_拉丝"), "leg",
                               segments=8))
    ibo = join(ib, "F1A_熨衣板")
    kit.tag(ibo, room=r, label_zh="熨衣板", collide=True, clickable=True)
    # 熨斗不放熨衣板上，收进洗衣角吊柜（柜底 F+1.75，柜里横放）
    ixx, iyy, izz = lx0 + 0.35, LY - 0.18, F + 1.75 + 0.025
    ir = [kit.beveled_box((0.24, 0.12, 0.06), (ixx, iyy, izz), None, M("漆_白_半光"), "a", anchor="bottom",
                          width=0.02),
          kit.box((0.14, 0.03, 0.06), (ixx + 0.02, iyy, izz + 0.06), None, COLORS["毛巾蓝"], "h", anchor="bottom")]
    iro = join(ir, "F1A_熨斗")
    kit.tag(iro, room=r, float_ok=True, label_zh="熨斗（收在洗衣柜里）")
    bk = kit.lathe([(0, 0), (0.2, 0), (0.24, 0.42), (0.235, 0.42), (0.195, 0.015), (0, 0.015)], 24, (14.6, 17.0, F), None,
                   WICKER, "F1A_洗衣篮")
    kit.tag(bk, room=r, label_zh="洗衣篮", collide=True)
    for i, k in enumerate(("毛巾白", "毛巾蓝", "黄")):
        cl = kit.beveled_box((0.3, 0.22, 0.08), (14.6 + 0.03 * i, 17.0 - 0.02 * i, F + 0.36 + 0.05 * i), (0, 0, 25 * i),
                             COLORS[k], "F1A_篮里衣服", anchor="bottom", width=0.03, segments=2)
        kit.tag(cl, room=r, float_ok=True)
    # 灯：灯笼吊灯（门厅）+ 吸顶（洗衣角）
    lc = kit.place("lantern_chandelier_01", (19.6, 18.7, C - 0.95), 0, label_zh="灯笼吊灯", room=r)
    kit.tag(lc, role="hanging", float_ok=True)
    kit.light("point", (19.6, 18.7, C - 0.6), 35, 2700, size=0.12, name="F1A_光_后门厅吊灯", room=r)
    flush_light(13.5, 17.5, r, 25, "洗衣")
    sconce(XE, 20.0, F + 2.2, parts.yaw_for_outward(-1, 0), r, "后门")
    wainscots(r, h=0.88, under_win=False, panel_w=0.18, label="奶油白竖条护墙板")


# ------------------------------------------------------------------ 花园卫生间（带冲脚淋浴）
def wc2():
    r = "F1_WC2"
    X0, X1, Y0, Y1 = 16.0 + 0.1 + FT, 20.5 - 0.1 - FT, 21.5 + 0.1 + FT, 25.0 - 0.3 - FT
    # 冲脚淋浴区（西段）：鹅卵石地、玻璃隔断、顶喷 + 手持 + 低位冲脚龙头、柚木凳
    sx = 17.35
    pe = kit.box((sx - X0, Y1 - 22.45, 0.004), ((X0 + sx) / 2, (22.45 + Y1) / 2, F), None, M("鹅卵石"), "F1A_冲脚区鹅卵石",
                 anchor="bottom")
    kit.tag(pe, room=r, role="floor", label_zh="冲脚区鹅卵石地")
    curb = kit.beveled_box((sx - X0, 0.08, 0.04), ((X0 + sx) / 2, 22.45, F), None, M("白大理石"), "F1A_淋浴挡水条",
                           anchor="bottom", width=0.006)
    kit.tag(curb, room=r, float_ok=True)
    gl = kit.box((0.01, Y1 - 22.45, 2.0), (sx, (22.45 + Y1) / 2, F + 0.04), None, M("玻璃_清"), "F1A_淋浴玻璃隔断",
                 anchor="bottom")
    kit.tag(gl, room=r, role="glass", float_ok=True, label_zh="淋浴玻璃隔断")
    gb = kit.box((0.03, Y1 - 22.45, 0.03), (sx, (22.45 + Y1) / 2, F + 2.04), None, M("黄铜_拉丝"), "F1A_隔断铜条",
                 anchor="bottom")
    kit.tag(gb, room=r, role="glass", float_ok=True)
    G = M("黄铜_拉丝")
    sh = [kit.cylinder(0.012, 1.2, (X0 + 0.06, 23.6, F + 1.0), None, G, "riser", segments=8),
          kit.box((0.3, 0.02, 0.02), (X0 + 0.2, 23.6, F + 2.19), None, G, "arm", anchor="bottom"),
          kit.cylinder(0.12, 0.02, (X0 + 0.32, 23.6, F + 2.15), None, G, "head", segments=24),
          kit.box((0.08, 0.05, 0.12), (X0 + 0.03, 23.6, F + 1.0), None, G, "valve", anchor="bottom"),
          kit.box((0.06, 0.05, 0.08), (X0 + 0.03, 23.2, F + 0.42), None, G, "footvalve", anchor="bottom"),
          kit.cylinder(0.01, 0.12, (X0 + 0.03, 23.2, F + 0.47), (0, 90, 0), G, "footspout", segments=8),
          kit.lathe([(0, 0), (0.025, 0), (0.025, 0.05), (0.012, 0.18), (0, 0.18)], 12, (X0 + 0.07, 23.95, F + 1.1), None, G,
                    "hand")]
    sho = join(sh, "F1A_冲脚淋浴")
    kit.tag(sho, room=r, role="wall_mounted", float_ok=True, label_zh="冲脚淋浴（顶喷+手持+低位冲脚）", clickable=True)
    stl = cuboids("F1A_柚木凳", [(16.75, 24.2, F + 0.43, 0.5, 0.06, 0.03, 0), (16.75, 24.28, F + 0.43, 0.5, 0.06, 0.03, 0),
                                (16.75, 24.36, F + 0.43, 0.5, 0.06, 0.03, 0), (16.55, 24.28, F + 0.2, 0.04, 0.22, 0.42, 0),
                                (16.95, 24.28, F + 0.2, 0.04, 0.22, 0.42, 0)], COLORS["橡木本色"])
    kit.tag(stl, room=r, label_zh="柚木凳", collide=True)
    for i, k in enumerate(("红", "藏青")):
        ff = kit.beveled_box((0.1, 0.25, 0.02), (17.0 + 0.13 * i, 22.75, F), (0, 0, 10 * i), COLORS[k], "F1A_拖鞋",
                             anchor="bottom", width=0.008)
        kit.tag(ff, room=r, float_ok=True, label_zh="拖鞋")
    # 马桶、洗手盆、镜子、毛巾
    kit.place("toilet_modern", (X1 - 0.39, 24.05, F), -90, label_zh="马桶", room=r, collide=True)
    kit.place("basin_stand", (X1 - 0.34, 22.45, F), -90, label_zh="立式洗手盆", room=r, collide=True)
    mirror(X1, 22.45, F + 1.15, 0.6, 0.8, parts.yaw_for_outward(-1, 0), r, "洗手镜", frame_mat=M("黄铜_拉丝"))
    sconce(X1, 22.95, F + 1.9, parts.yaw_for_outward(-1, 0), r, "洗手镜")
    for i, (y, k) in enumerate(((23.25, "毛巾白"), (19.0, None))):
        if k:
            tw = kit.beveled_box((0.05, 0.4, 0.55), (X1 - 0.04, y, F + 0.95), None, COLORS[k], "F1A_毛巾", anchor="bottom",
                                 width=0.015)
            kit.tag(tw, room=r, role="wall_mounted", float_ok=True, label_zh="毛巾")
    tw2 = kit.beveled_box((0.4, 0.05, 0.55), (16.75, Y0 + 0.04, F + 1.25), None, COLORS["毛巾蓝"], "F1A_浴巾",
                          anchor="bottom", width=0.015)
    kit.tag(tw2, room=r, role="wall_mounted", float_ok=True, label_zh="浴巾")
    flush_light((X0 + X1) / 2, (Y0 + Y1) / 2, r, 22)
    kit.place("pot_succulent", (18.25, Y1 + 0.1 - 0.2, F + 0.6), 0, label_zh="窗台多肉", room=r)


# ------------------------------------------------------------------ 东楼梯塔底层
def stair_base():
    r = STAIR
    kit.light("point", (25.0, 12.0, F + 2.6), 18, 2800, size=0.1, name="F1A_光_东楼梯塔底", room=r)
    # 墙上铁艺壁灯（塔门内侧上方）—— 灯具很小，石梯在塔里另一侧



# ------------------------------------------------------------------ 检查图
def build_context():
    kit.room_preview(level="F1", bbox=[4.0, -4.5, 30.0, 29.5])
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    kit.box((200, 200, 0.1), (15, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
    return "room_preview(F1, x 4~30, y -4.5~29.5)"


VIEWS = [
    ("01_餐厅与厨房", (8.5, 1.2, 1.6), (20, 12, 1.5), 18, "day", 0.9),
    ("02_厨房中岛", (22.5, 10.0, 1.6), (16, 14, 1.2), 18, "day", 0.9),
    ("03_门厅往右看餐厅长桌", (5.3, 2.6, 1.6), (20, 4.8, 1.3), 22, "day", 0.9),
    ("04_近景_餐桌与铜吊灯", (10.6, 2.0, 1.55), (14.5, 5.0, 1.2), 22, "day", 0.9),
    ("05_近景_中岛降低段", (16.2, 10.6, 1.25), (17.8, 12.8, 0.7), 20, "day", 0.9),
    ("06_早餐圆厅", (21.0, 2.9, 1.6), (25.2, -1.2, 1.0), 16, "day", 0.9),
    ("07_花园茶室", (21.3, 22.0, 1.6), (25.0, 26.2, 1.0), 16, "day", 0.9),
    ("08_后门厅", (16.6, 16.7, 1.6), (23.3, 20.4, 1.2), 18, "day", 0.9),
    ("09_近景_小狗洗爪池", (20.4, 18.6, 1.4), (23.0, 16.4, 0.6), 20, "day", 0.9),
    ("10_洗衣角", (15.6, 16.5, 1.6), (11.6, 18.8, 1.1), 18, "day", 0.9),
    ("11_备餐间", (10.6, 9.35, 1.6), (7.6, 13.7, 1.3), 16, "day", 0.9),
    ("12_储藏间冷库食品架", (13.0, 15.35, 1.6), (12.6, 10.6, 1.9), 16, "day", 0.9),
    ("13_花园卫生间", (20.2, 21.8, 1.6), (16.6, 24.4, 1.0), 16, "day", 0.9),
    ("14_厨房炉灶", (19.0, 11.6, 1.5), (17.6, 15.9, 1.4), 20, "day", 0.9),
    ("15_餐厅夜景", (8.5, 1.2, 1.6), (17, 6, 1.6), 18, "night", 1.6),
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
    return out


# ------------------------------------------------------------------ 网页版、手机版（照抄 F1C）
def mobile_version(coll):
    removed = 0
    for o in list(kit._objs(coll)):
        if o.type == "MESH" and o.data.name.startswith(("F1A_铜灯水晶坠", "F1A_镶板框", "F1A_书_", "F1A_小点心",
                                                         "F1A_饼干", "F1A_柜中", "F1A_储物玻璃罐", "F1A_储物纸箱",
                                                         "F1A_储物藤筐", "F1A_凡尔赛拼花交叉条", "F1A_水果_",
                                                         "F1A_蓝白瓷盘", "F1A_备餐叠盘", "F1A_叠盘", "F1A_柜拉手",
                                                         "F1A_烛泡", "F1A_烛火", "F1A_粉笔字", "F1A_搁板",
                                                         "F1A_托盘酒杯", "F1A_上菜桌酒杯", "F1A_炉圈")):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)
    n = decimate(coll, lambda o, t: None if o.name.startswith(F1A_r5.ROUND_KEEP) else ((0.18 if t > 1500 else 0.3) if t >= 80 else None), "_手机")
    kit.log("手机版：去掉 %d 个小件，减面网格 %d 个" % (removed, n))


def web_version(coll, asset_ratio=0.33, own_ratio=0.5):
    """网页版：去倒角（高精 .blend 已先存，不受影响）；素材 >1000 面减到 asset_ratio；自做件 >700 面减到 own_ratio，>4000 面再狠一点。"""
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)

    def pick(o, t):
        if o.get("asset") and t > 1000:
            return asset_ratio
        if t > 4000:
            return own_ratio * 0.7
        if t > 300:
            return own_ratio
        return None
    n = decimate(coll, pick, "_网页")
    kit.log("网页版：减面网格 %d 个" % n)


def push_back(o, side, wall):
    """把台面上的电器推到靠墙的里侧。side = 靠哪边（"+y" 北墙、"-y" 南墙、"-x" 西墙），wall = 电器背面要到的坐标。"""
    from mathutils import Vector
    bpy.context.view_layer.update()
    objs = [o] + list(o.children_recursive)
    ax = 0 if side[1] == "x" else 1
    vals = [(q.matrix_world @ Vector(c))[ax] for q in objs if q.type == "MESH" for c in q.bound_box]
    edge = max(vals) if side[0] == "+" else min(vals)
    d = wall - edge
    if ax == 0:
        o.location.x += d
    else:
        o.location.y += d
    return o


TEX_FIX = ("fancy_picture_frame_01", "Fridge_Gasket", "lantern_chandelier_01_glass", "potted_plant_01_leaves",
           "potted_plant_01_pot", "potted_plant_02_pot", "potted_plant_02_leaves", "vintage_cabinet_01_b",
           "vintage_cabinet_01_glass")


def fix_tex_sources():
    """缺图源（准，照 F1B 的 fix_rough_metal）：网页 glb 里这 9 个素材材质有贴图槽没有图源。
    ① 金属度接的是「分通道蓝 → 乘 0 的数学节点」，导出器认不出：断开、金属度设常数 0（素材 metallicFactor 本来是 0），
       粗糙度照旧接素材原图；
    ② 直接用 8 位灰度图（单通道）的槽（冰箱密封条底色、灯笼玻璃透射）导出 WEBP 时丢图：把这几个材质里的灰度图
       复制成像素一样的 RGB 图（打包）接回原节点，原图不改；读不到像素的才删图节点改常数。几何不动。"""
    import array
    nm, ng, nc = 0, 0, 0
    done = {}
    for m in bpy.data.materials:
        if m.name.split(".")[0] not in TEX_FIX or not m.node_tree:
            continue
        nt = m.node_tree
        for nd in nt.nodes:
            if nd.type != "BSDF_PRINCIPLED":
                continue
            for lk in list(nd.inputs["Metallic"].links):
                if lk.from_node.type == "MATH":
                    nt.links.remove(lk)
                    nd.inputs["Metallic"].default_value = 0.0
                    nm += 1
        for nd in list(nt.nodes):
            if nd.type != "TEX_IMAGE" or nd.image is None or nd.image.depth > 16:
                continue
            im = nd.image
            if im.name not in done:
                w, h = im.size
                if w * h == 0:
                    done[im.name] = None
                else:
                    buf = array.array("f", bytes(4 * w * h * 4))
                    im.pixels.foreach_get(buf)
                    new = bpy.data.images.new(im.name + "_rgb", w, h, alpha=False)
                    new.colorspace_settings.name = im.colorspace_settings.name
                    new.pixels.foreach_set(buf)
                    new.pack()
                    done[im.name] = new
                    ng += 1
            if done[im.name] is not None:
                nd.image = done[im.name]
            else:
                for o_ in nd.outputs:
                    for lk in list(o_.links):
                        nt.links.remove(lk)
                nt.nodes.remove(nd)
                nc += 1
        for nd in list(nt.nodes):
            if nd.type == "MATH" and not any(o_.links for o_ in nd.outputs):
                nt.nodes.remove(nd)
    kit.log("缺图源：金属度断开 %d 处，灰度图转 RGB %d 张，删图节点 %d 个" % (nm, ng, nc))


def add_prefix(coll):
    """本块所有对象名、网格名补 F1A_ 前缀（素材摆进来的 dog_beagle、LIB_… 等），合装按前缀分块不漏。"""
    n = 0
    for o in list(coll.all_objects):
        if not o.name.startswith("F1A_"):
            o.name = "F1A_" + o.name
            n += 1
        d = o.data
        if d is not None and hasattr(d, "name") and not d.name.startswith("F1A_"):
            d.name = "F1A_" + d.name
    kit.log("补 F1A_ 前缀：对象 %d 个" % n)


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


def tri_report(coll, tag, top=45):
    agg = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        t = sum(len(p.vertices) - 2 for p in o.data.polygons)
        k = o.data.name
        a = agg.setdefault(k, [0, 0])
        a[0] += 1
        a[1] += t
    rows = sorted(agg.items(), key=lambda kv: -kv[1][1])[:top]
    kit.log("三角形排行（%s）：" % tag + "；".join("%s×%d=%d" % (k, v[0], v[1]) for k, v in rows))


# ------------------------------------------------------------------ 主程序
def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("ronly", "0"), ("web_asset", "0.22"), ("web_own", "0.4")])
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    build_materials()
    build_faces()
    WALL_MAT.update({"F1_DINING": WALLC, "F1_TSE": BUTTER, "F1_SERVERY": mat.paint("#D9E1E4", 0.85, name="F1A_浅灰蓝墙面", plaster=True), "F1_PANTRY": M("乳胶漆_白"),
                     "F1_KITCHEN": WALLC, "F1_MUD": M("乳胶漆_米白"), "F1_WC2": M("瓷砖_卫生间白"), "F1_TNE": SAGE})
    floors()
    versailles()
    ceilings()
    wall_finishes()
    crowns_skirtings(no_skirt=("F1_DINING", "F1_TSE", "F1_TNE", "F1_MUD", "F1_WC2"))
    trims()
    dining_walls()
    wainscots("F1_TSE", h=0.85, under_win=False, panel_w=0.5, label="奶油白护墙板")
    wainscots("F1_TNE", h=0.85, under_win=False, panel_w=0.5, label="奶油白护墙板")
    dining()
    breakfast()
    tearoom()
    kitchen()
    servery()
    pantry()
    mudroom()
    wc2()
    stair_base()
    recolor_wainscot()
    for o in list(ROOT_COLL.all_objects):
        if o.location.z < -10:
            bpy.data.objects.remove(o, do_unlink=True)
    add_prefix(ROOT_COLL)
    F1A_r5.finish_look(ROOT_COLL)
    F1A_r5b.fix(ROOT_COLL, globals(), F1A_r5.tube)
    fix_tex_sources()
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F1")
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"
    tri_report(ROOT_COLL, "高精")
    user_no_render = getattr(args, "no_render", False)
    args.no_render = True
    if args.ronly == "1":
        build_context()
        render_views(args)
        return
    user_no_export = getattr(args, "no_export", False)
    args.no_export = True
    st = kit.finish(CODE, ROOT_COLL, args)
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
        web_version(ROOT_COLL, float(args.web_asset), float(args.web_own))
        winfo = kit.export_glb(os.path.join(ROOT, "blender", "out", CODE + ".glb"), ROOT_COLL, root=CODE,
                               image_format="WEBP")
        sw = kit.stats(ROOT_COLL)
        tri_report(ROOT_COLL, "网页")
        st["tris_total"] = sw["tris_total"]
        st["tris_unique"] = sw["tris_unique"]
        st["n_images"] = sw.get("n_images")
        st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], glb=winfo)
        kit.log("网页版三角形 %d（去重 %d）" % (sw["tris_total"], sw["tris_unique"]))
        mobile_version(ROOT_COLL)
        info = kit.export_glb(os.path.join(ROOT, "blender", "out", CODE + "-手机.glb"), ROOT_COLL, root=CODE,
                              image_format="WEBP")
        sm = kit.stats(ROOT_COLL)
        st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
        kit.log("手机版三角形 %d（去重 %d）" % (sm["tris_total"], sm["tris_unique"]))
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    st["x_peak_rss_mb"] = round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)
    kit.log("本进程峰值内存 %.1f MB" % st["x_peak_rss_mb"])
    p = os.path.join(ROOT, "blender", "out", CODE + ".stats.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("F1A 完成：三角 %s（高精 %s），越界 %d，悬空 %d，替身 %d" % (
        st.get("tris_total"), st.get("tris_total_hi"), len(st["zone_check"].get("outside") or []),
        len(st.get("floating") or []), len(st.get("placeholders") or [])))
    if st["zone_check"].get("outside"):
        print("越界物体：", [o["name"] for o in st["zone_check"]["outside"]][:30])
    if st.get("floating"):
        print("悬空物体：", st["floating"][:30])


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import F1A_r5   # noqa: E402  第 5 版：料子和新造型
import F1A_r5b  # noqa: E402  检查后修毛病

F1A_r5.patch(globals())
main()

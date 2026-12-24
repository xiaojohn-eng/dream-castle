# -*- coding: utf-8 -*-
"""F1A_r5b.py —— 第 5 版检查修毛病（v2b）：只挪、补、拆，不重做。F1A.py 在 finish_look 之后调 fix()。"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit
import mat

G = {}
F = 0.15


def say(s):
    kit.log("v2b " + s)


def objs():
    return [o for o in kit._objs(G["ROOT_COLL"]) if o.type == "MESH"]


def named(base):
    return sorted([o for o in objs() if o.name.split(".")[0] == base], key=lambda o: o.name)


def upd():
    bpy.context.view_layer.update()


def wv(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def box_of(pts):
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def wb(o):
    upd()
    return box_of(wv(o))


def mid(o):
    lo, hi = wb(o)
    return (lo + hi) / 2


def move(o, d):
    o.location = o.location + Vector(d)


def M(n):
    return mat.get(n)


def swap_mesh(o, new):
    """o 的名字、键、位置不动，网格换成 new 的样子。"""
    upd()
    me = new.data.copy()
    me.transform(o.matrix_world.inverted() @ new.matrix_world)
    me.name = o.data.name + "_v2b"
    o.data = me
    bpy.data.objects.remove(new, do_unlink=True)


def child(o, p):
    """o 挂到 p 下面，跟着走；名字不变，自己一份网格。"""
    upd()
    me = o.data.copy()
    me.transform(p.matrix_world.inverted() @ o.matrix_world)
    o.data = me
    o.parent = p
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_basis = Matrix.Identity(4)


def set_origin(o, origin, rz=0.0):
    """原点挪到 origin，物体绕 Z 转 rz 度（样子不动）。"""
    upd()
    o.data = o.data.copy()
    new = Matrix.Translation(origin) @ Matrix.Rotation(math.radians(rz), 4, "Z")
    o.data.transform(new.inverted() @ o.matrix_world)
    o.matrix_world = new


# ------------------------------------------------------------------ 挪东西
def move_things():
    cr = named("F1A_蔬菜筐")
    if cr:
        c = mid(cr[0])
        d = Vector((14.60 - c.x, 11.06 - c.y, 0))
        lo, hi = wb(cr[0])
        n = 0
        for o in objs():
            if o is cr[0]:
                continue
            a, b = wb(o)
            m = (a + b) / 2
            if (b - a).x < 0.16 and (b - a).y < 0.16 and lo.x - 0.06 < m.x < hi.x + 0.06 and lo.y - 0.06 < m.y < hi.y + 0.06 and F + 0.14 < m.z < F + 0.42:
                move(o, d)
                n += 1
        move(cr[0], d)
        say("蔬菜筐挪到 (14.60, 11.06)，带果 %d 个" % n)
    for o in named("F1A_麻袋"):
        c = mid(o)
        if c.y > 11.7:
            move(o, (14.53 - c.x, 11.72 - c.y, 0))
            say("麻袋北那只挪到 (14.53, 11.72)")
    for o in named("F1A_熨衣板"):
        move(o, (0, -0.25, 0))
        lo, hi = wb(o)
        say("熨衣板 y %.3f–%.3f" % (lo.y, hi.y))


def pan():
    ps = [o for o in named("F1A_pan_brass")]
    st = named("F1A_法式电炉灶")
    if not (ps and st):
        return say("没找到煎锅或灶")
    o, st = ps[0], st[0]
    upd()
    tops = [v for v in wv(st) if v.z > F + 0.9]
    slo, shi = box_of(tops)
    lo, hi = wb(o)
    c = (lo + hi) / 2
    far = max(wv(o), key=lambda p: (p.x - c.x) ** 2 + (p.y - c.y) ** 2)
    now = math.atan2(far.y - c.y, far.x - c.x)
    # 把手朝西（沿着灶走），不朝前沿
    o.data = o.data.copy()
    R = Matrix.Translation(c) @ Matrix.Rotation(math.pi - now, 4, "Z") @ Matrix.Translation(-c)
    o.matrix_world = R @ o.matrix_world
    lo, hi = wb(o)
    tx = min(shi.x - 0.262 - hi.x, 0.0)
    ty = (slo.y + 0.262) - lo.y
    move(o, (tx, ty, 0))
    lo, hi = wb(o)
    say("煎锅离灶边：前 %.3f 东 %.3f 西 %.3f 后 %.3f" % (lo.y - slo.y, shi.x - hi.x, lo.x - slo.x, shi.y - hi.y))


# ------------------------------------------------------------------ 冷库门
def cold_door():
    dr = named("F1A_冷库门")
    if not dr:
        return say("没找到冷库门")
    dr = dr[0]
    kit.apply_modifiers(dr)
    brass = M("黄铜_拉丝")
    zb = F + 0.01
    piv = Vector((12.51, 10.87, zb))
    set_origin(dr, piv)
    extra = [kit.cylinder(0.018, 0.56, (12.72, 10.722, F + 1.05), (0, 90, 0), brass, "push", segments=16)]
    for x in (12.75, 13.25):
        extra.append(kit.box((0.035, 0.05, 0.035), (x, 10.747, F + 1.05), None, brass, "stand"))
    for (sx, sz, dx, dz) in ((0.38, 0.04, 0, -0.02), (0.38, 0.04, 0, 0.42), (0.04, 0.4, -0.17, 0.2), (0.04, 0.4, 0.17, 0.2)):
        extra.append(kit.box((sx, 0.022, sz), (13.0 + dx, 10.881, F + 1.45 + dz), None, brass, "frame"))
    G["join"]([dr] + extra, dr.name)
    for o in named("F1A_冷库门把手"):
        ps = [kit.cylinder(0.017, 0.42, (13.36, 10.94, F + 0.94), None, brass, "bar", segments=20)]
        for z in (F + 1.0, F + 1.3):
            ps.append(kit.box((0.03, 0.07, 0.035), (13.36, 10.905, z), None, brass, "stand"))
        swap_mesh(o, G["join"](ps, "tmp_h"))
        child(o, dr)
    for o in named("F1A_冷库门窗"):
        c = mid(o)
        move(o, (0, 10.877 - c.y, 0))
        child(o, dr)
    for o in named("F1A_冷库温度屏"):
        c = mid(o)
        move(o, (0, 10.856 - c.y, 0))
    kit.tag(dr, role="door", anim="door", x_open_deg=95.0, x_open_axis="y", x_opening="F1A_冷库", label_zh="冷库门", clickable=True)
    say("冷库门：门轴西 (12.51, 10.87)，往食品间开 95 度")


# ------------------------------------------------------------------ 盘子立到搁板上
def plates():
    boards = named("F1A_碗碟架") + named("F1A_开放搁板")
    upd()
    tops = []
    for b in boards:
        mw = b.matrix_world
        nm = mw.to_3x3()
        for p in b.data.polygons:
            if (nm @ p.normal).normalized().z > 0.9:
                q = [mw @ b.data.vertices[i].co for i in p.vertices]
                lo, hi = box_of(q)
                tops.append((lo, hi))
    n, dz_ = 0, []
    for o in named("F1A_蓝白瓷盘") + named("F1A_搁板立盘"):
        lo, hi = wb(o)
        cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
        cand = [t[1].z for t in tops if t[0].x - 0.06 <= cx <= t[1].x + 0.06 and t[0].y - 0.01 <= cy <= t[1].y + 0.01 and lo.z - 0.01 < t[1].z < lo.z + 0.2]
        if cand:
            d = min(cand) - lo.z
            move(o, (0, 0, d))
            n += 1
            dz_.append(d)
    say("盘子抬到板面上 %d 只，抬 %.3f–%.3f" % (n, min(dz_ or [0]), max(dz_ or [0])))


# ------------------------------------------------------------------ 拆柜门、抽屉
def islands(me):
    par = list(range(len(me.vertices)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i

    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            par[a] = b
    out = {}
    for i in range(len(me.vertices)):
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def drop_verts(me, idx, keep=False):
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    s = set(idx)
    gone = [v for v in bm.verts if (v.index in s) != keep]
    bmesh.ops.delete(bm, geom=gone, context="VERTS")
    bm.to_mesh(me)
    bm.free()


def take(o, pred, name):
    """把 o 里满足 pred(lo, hi) 的整块拆成新物体。"""
    upd()
    o.data = o.data.copy()
    ws = wv(o)
    idx = []
    for isl in islands(o.data):
        lo, hi = box_of([ws[i] for i in isl])
        if pred(lo, hi):
            idx += isl
    if not idx:
        return None
    new = o.copy()
    for k in list(new.keys()):
        del new[k]
    new.data = o.data.copy()
    new.name = name
    G["ROOT_COLL"].objects.link(new)
    drop_verts(new.data, idx, keep=True)
    drop_verts(o.data, idx)
    return new


def hollow(cab, cx0, cx1, cz0, cz1, depth=None):
    """柜身实心块换成带一个朝北开口的空腔。回 (柜身范围, 空腔后沿 y, 料)。"""
    upd()
    cab.data = cab.data.copy()
    ws = wv(cab)
    best = None
    for isl in islands(cab.data):
        lo, hi = box_of([ws[i] for i in isl])
        s = hi - lo
        vol = s.x * s.y * s.z
        if not best or vol > best[0]:
            best = (vol, isl, lo, hi)
    _, isl, lo, hi = best
    s_ = set(isl)
    face = next(p for p in cab.data.polygons if p.vertices[0] in s_)
    m = cab.data.materials[face.material_index]
    drop_verts(cab.data, isl)
    cy0 = lo.y + 0.018 if depth is None else hi.y - depth
    parts = [(lo.x, hi.x, lo.y, hi.y, lo.z, cz0), (lo.x, hi.x, lo.y, hi.y, cz1, hi.z),
             (lo.x, cx0, lo.y, hi.y, cz0, cz1), (cx1, hi.x, lo.y, hi.y, cz0, cz1), (cx0, cx1, lo.y, cy0, cz0, cz1)]
    new = []
    for (x0, x1, y0, y1, z0, z1) in parts:
        if x1 - x0 > 0.003 and y1 - y0 > 0.003 and z1 - z0 > 0.003:
            q = kit.box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), None, m, "p")
            new.append(q)
    upd()
    for q in new:
        kit.uv_world_box(q)
    G["join"]([cab] + new, cab.name)
    return (lo, hi), cy0, m


def nearest(base, p, r=0.2):
    c = [(mid(o) - p).length for o in named(base)]
    if not c or min(c) > r:
        return None
    return named(base)[c.index(min(c))]


def cab_door():
    cab, mold = named("F1A_南墙矮柜"), named("F1A_门框线_南墙矮柜")
    if not (cab and mold):
        return say("没找到南墙矮柜")
    cab, mold = cab[0], mold[0]

    def cell(lo, hi):
        return lo.x > 17.70 and hi.x < 18.22 and lo.z > F + 0.09 and hi.z < F + 0.9

    door = take(cab, lambda lo, hi: cell(lo, hi) and hi.y - lo.y < 0.04 and hi.z - lo.z > 0.6, "F1A_柜门_1")
    trim = take(mold, cell, "tmp_trim")
    if not door:
        return say("柜门没拆出来")
    dlo, dhi = wb(door)
    G["join"]([door] + ([trim] if trim else []), "F1A_柜门_1")
    (blo, bhi), cy0, m = hollow(cab, dlo.x + 0.014, dhi.x - 0.018, dlo.z + 0.014, dhi.z - 0.014)
    shelf = kit.box((dhi.x - dlo.x - 0.03, bhi.y - 0.03 - cy0, 0.018), ((dlo.x + dhi.x) / 2, (cy0 + bhi.y - 0.03) / 2, (dlo.z + dhi.z) / 2), None, m, "shelf")
    upd()
    kit.uv_world_box(shelf)
    G["join"]([cab, shelf], cab.name)
    set_origin(door, Vector((dhi.x, dhi.y, dlo.z)))
    kit.tag(door, room="F1_KITCHEN", label_zh="橱柜门", x_open_deg=-95.0, x_open_axis="y", clickable=True, float_ok=True)
    k = nearest("F1A_柜拉手", Vector((17.79, 9.59, F + 0.69)))
    if k:
        child(k, door)
    say("柜门_1 x %.3f–%.3f z %.3f–%.3f 合页东 y %.3f，拉手%s" % (dlo.x, dhi.x, dlo.z - F, dhi.z - F, dhi.y, "跟着走" if k else "没找到"))


def drawer():
    cab, mold = named("F1A_中岛柜体"), named("F1A_门框线_中岛柜体")
    if not (cab and mold):
        return say("没找到中岛柜体")
    cab, mold = cab[0], mold[0]

    def cell(lo, hi):
        return lo.x > 19.83 and hi.x < 20.37 and lo.z > F + 0.6 and hi.z < F + 0.9

    face = take(cab, lambda lo, hi: cell(lo, hi) and hi.y - lo.y < 0.04 and hi.z - lo.z > 0.18, "F1A_抽屉_1")
    trim = take(mold, cell, "tmp_trim")
    if not face:
        return say("抽屉没拆出来")
    flo, fhi = wb(face)
    (blo, bhi), cy0, _ = hollow(cab, flo.x + 0.012, fhi.x - 0.02, flo.z - 0.006, fhi.z + 0.004, depth=0.47)
    wood = M("白橡木")
    x0, x1 = flo.x + 0.03, fhi.x - 0.036
    y0, y1 = bhi.y - 0.44, flo.y
    z0 = flo.z + 0.006
    parts = [(x0, x1, y0, y1, z0, z0 + 0.012), (x0, x0 + 0.014, y0, y1, z0, z0 + 0.17), (x1 - 0.014, x1, y0, y1, z0, z0 + 0.17),
             (x0, x1, y0, y0 + 0.014, z0, z0 + 0.17)]
    bx = [kit.box((a1 - a0, b1 - b0, c1 - c0), ((a0 + a1) / 2, (b0 + b1) / 2, (c0 + c1) / 2), None, wood, "d") for (a0, a1, b0, b1, c0, c1) in parts]
    upd()
    for q in bx:
        kit.uv_world_box(q)
    G["join"]([face] + ([trim] if trim else []) + bx, "F1A_抽屉_1")
    set_origin(face, Vector(((flo.x + fhi.x) / 2, y0, flo.z)), 180.0)
    kit.tag(face, room="F1_KITCHEN", label_zh="抽屉", x_open_dist=0.35, clickable=True, float_ok=True)
    k = nearest("F1A_柜拉手", Vector((20.105, 13.12, F + 0.75)))
    if k:
        child(k, face)
    say("抽屉_1 x %.3f–%.3f z %.3f–%.3f 面 y %.3f，拉手%s" % (flo.x, fhi.x, flo.z - F, fhi.z - F, fhi.y, "跟着走" if k else "没找到"))


# ------------------------------------------------------------------ 烤箱玻璃后深色内胆
def oven_liner():
    ovs = [o for o in objs() if o.name.startswith(("F1A_oven", "F1A_嵌入式烤箱"))]
    if not ovs:
        ovs = [o for o in objs() if o.get("label_zh") == "嵌入式烤箱"]
    upd()
    dark = mat.paint("#17181A", 0.6, name="F1A_烤箱内胆")
    n = 0
    for o in ovs:
        names = [m.name if m else "" for m in o.data.materials]
        gl = [i for i, s in enumerate(names) if "glass" in s.lower() or "玻璃" in s]
        q = [o.matrix_world @ o.data.vertices[v].co for p in o.data.polygons if p.material_index in gl for v in p.vertices]
        if not q:
            say("烤箱 %s 没认出玻璃，料：%s" % (o.name, names))
            continue
        lo, hi = box_of(q)
        allo, alhi = wb(o)
        x = lo.x - 0.004
        ln = kit.box((0.004, hi.y - lo.y, hi.z - lo.z), (x, (lo.y + hi.y) / 2, (lo.z + hi.z) / 2), None, dark, "F1A_烤箱内胆")
        kit.tag(ln, room="F1_KITCHEN", float_ok=True)
        n += 1
        mo = named("F1A_门框线_烤箱高柜")
        if mo:
            gone = take(mo[0], lambda a, b: b.x > x - 0.004 and a.y > lo.y - 0.06 and b.y < hi.y + 0.06 and a.z > lo.z - 0.06 and b.z < hi.z + 0.06, "tmp_gone")
            if gone:
                bpy.data.objects.remove(gone, do_unlink=True)
        say("烤箱 %s 玻璃 x %.3f–%.3f，内胆放 x %.3f，机身 x 到 %.3f" % (o.name, lo.x, hi.x, x, alhi.x))
    say("内胆 %d 块" % n)


def oven_knobs():
    """上面烤箱窗顶戳出来的两颗柜拉手，删。"""
    n = 0
    for o in named("F1A_柜拉手"):
        c = mid(o)
        if abs(c.x - 15.80) < 0.04 and min(abs(c.y - 9.73), abs(c.y - 9.91)) < 0.04 and abs(c.z - F - 1.89) < 0.05:
            say("删拉手 %s (%.3f, %.3f, %.3f)" % (o.name, c.x, c.y, c.z - F))
            bpy.data.objects.remove(o, do_unlink=True)
            n += 1
    say("删掉烤箱窗上的拉手 %d 颗" % n)


# ------------------------------------------------------------------ 该贴的贴紧
def gap_of(group, d):
    """group 往 d 方向还差多远碰到别的东西。取多条射线的中位数。"""
    upd()
    d = Vector(d)
    pts = []
    for o in group:
        ws = wv(o)
        far = max(p.dot(d) for p in ws)
        lo, hi = box_of(ws)
        ax = [i for i in range(3) if abs(d[i]) < 0.5]
        for u in (0.12, 0.3, 0.5, 0.7, 0.88):
            for v in (0.12, 0.3, 0.5, 0.7, 0.88):
                p = lo.copy()
                p[ax[0]] = lo[ax[0]] + (hi[ax[0]] - lo[ax[0]]) * u
                p[ax[1]] = lo[ax[1]] + (hi[ax[1]] - lo[ax[1]]) * v
                k = 0 if abs(d.x) > 0.5 else (1 if abs(d.y) > 0.5 else 2)
                p[k] = far * d[k]
                pts.append(p)
    for o in group:
        o.hide_viewport = True
    upd()
    dg = bpy.context.evaluated_depsgraph_get()
    sc = bpy.context.scene
    got = []
    for p in pts:
        hit, loc, *_ = sc.ray_cast(dg, p - d * 0.001, d, distance=0.3)
        if hit:
            got.append((loc - p).dot(d))
    for o in group:
        o.hide_viewport = False
    upd()
    if not got:
        return None
    got.sort()
    return got[len(got) // 2]


def flush(group, d, label):
    group = [o for o in group if o]
    if not group:
        return say("贴紧：没找到 " + label)
    g = gap_of(group, d)
    if g is None:
        return say("贴紧：%s 前面 0.3 米内没东西" % label)
    k = g - 0.002
    for o in group:
        move(o, Vector(d) * k)
    say("贴紧 %s：原来差 %.3f" % (label, g))


def stick():
    upd()
    pics = named("F1A_冰箱上的画")
    mags = named("F1A_冰箱贴")
    for i, p in enumerate(pics):
        a, b = wb(p)
        if a.z < F + 1.2:
            dx = 23.24 - (a.x + b.x) / 2
            move(p, (dx, 0, 0))
        else:
            dx = 0.0
        mg = min(mags, key=lambda m: abs(mid(m).z - wb(p)[1].z) + abs(mid(m).x - (mid(p).x - dx))) if mags else None
        if mg:
            move(mg, (dx, 0, 0))
            mags.remove(mg)
        flush([p, mg], (0, 1, 0), "冰箱上的画%d" % i)
    fr = named("F1A_黑板框")
    if fr:
        yf = wb(fr[0])[1].y
        for o in named("F1A_留言黑板"):
            d = yf + 0.001 - wb(o)[0].y
            move(o, (0, d, 0))
            say("贴紧 黑板面：原来离框 %.3f" % -d)
        for o in named("F1A_粉笔字"):
            d = yf - 0.001 - wb(o)[0].y
            move(o, (0, d, 0))
            say("贴紧 粉笔和托条：原来离框 %.3f" % -d)
    for i in (0, 1):
        flush(named("F1A_厨房窗短帘%d" % i) + named("F1A_短帘杆%d" % i), (1, 0, 0), "短帘%d" % i)
    for o in objs():
        if o.name.startswith("F1A_lantern_chandelier"):
            flush([o], (0, 0, 1), o.name)


# ------------------------------------------------------------------ 来得及的：伞柄、茶壶把和嘴
def handles():
    n = 0
    for o in named("F1A_雨伞"):
        lo, hi = wb(o)
        ws = wv(o)
        top = [p for p in ws if p.z > hi.z - 0.02]
        c = sum(top, Vector()) / len(top)
        m = o.data.materials[0]
        r = 0.04
        path = [c + Vector((0, 0, -0.01)), c + Vector((0, 0, 0.1))] + [c + Vector((r - r * math.cos(a), 0, 0.1 + r * math.sin(a))) for a in [i * math.pi / 8 for i in range(1, 9)]] + [c + Vector((2 * r, 0, 0.055))]
        h = G["tube"]("h", path, 0.011, 10, M("胡桃木_深"))
        G["join"]([o, h], o.name)
        n += 1
    say("雨伞加弯柄 %d 把" % n)
    n = 0
    for o in named("F1A_茶壶"):
        lo, hi = wb(o)
        c = (lo + hi) / 2
        m = o.data.materials[0]
        rb = 0.075
        z0 = lo.z
        ear = [Vector((c.x - 0.062, c.y, z0 + 0.105))] + [Vector((c.x - 0.072 - 0.035 * math.sin(a), c.y, z0 + 0.07 + 0.038 * math.cos(a))) for a in [i * math.pi / 8 for i in range(0, 9)]] + [Vector((c.x - 0.062, c.y, z0 + 0.03))]
        h = G["tube"]("e", ear, 0.008, 8, m)
        G["join"]([o, h], o.name)
        sp = [o2 for o2 in named("F1A_壶嘴") if (mid(o2) - c).length < 0.2]
        for s in sp:
            pts = [Vector((c.x + 0.055, c.y, z0 + 0.045)), Vector((c.x + 0.095, c.y, z0 + 0.065)), Vector((c.x + 0.112, c.y, z0 + 0.105)), Vector((c.x + 0.135, c.y, z0 + 0.128))]
            swap_mesh(s, G["tube"]("s", pts, [0.019, 0.013, 0.009, 0.007], 10, m))
        n += 1
    say("茶壶加把、弯嘴 %d 只" % n)


# ------------------------------------------------------------------ 来得及的：雨衣、雨靴、茶杯、罐子
RAIN_C = {"藏青": "#2B3A5C", "黄": "#F2B81E", "红": "#C8352E", "橄榄": "#66703C"}


def rubber(k):
    return mat.paint(RAIN_C[k], 0.28, name="F1A_雨具_" + k)


def raincoats():
    n = 0
    for o in [q for q in objs() if q.name.startswith("F1A_雨衣_")]:
        lo, hi = wb(o)
        cx, yc, top = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z
        w, h = hi.x - lo.x, hi.z - lo.z
        m = rubber(o.name.split(".")[0].rsplit("_", 1)[1])
        half = [(0.10, 1.0), (0.34, 0.93), (0.30, 0.66), (0.33, 0.40), (0.44, 0.0)]     # 右半边轮廓：(宽比, 高比)
        out = [(x, z) for x, z in half] + [(-x, z) for x, z in reversed(half)]
        vs, k = [], len(out)
        for dy in (-0.035, 0.035):
            vs += [(cx + x * w, yc + dy, top - 0.1 * h / 0.95 - (1 - z) * (h - 0.1 * h / 0.95)) for x, z in out]
        fs = [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
        me = bpy.data.meshes.new("coat")
        me.from_pydata(vs, [], fs)
        me.update()
        body = bpy.data.objects.new("coat", me)
        G["ROOT_COLL"].objects.link(body)
        me.materials.append(m)
        kit.uv_world_box(body)
        kit.bevel(body, 0.018, 3)
        s = h / 0.95
        sh_z = top - 0.17 * s
        ps = [body]
        for sg in (-1, 1):
            ps.append(G["tube"]("arm", [(cx + sg * 0.27 * w, yc, sh_z), (cx + sg * 0.42 * w, yc - 0.01, sh_z - 0.2 * s), (cx + sg * 0.46 * w, yc - 0.015, sh_z - 0.48 * s)],
                                [0.062 * s, 0.05 * s, 0.043 * s], 14, m))
            ps.append(G["tube"]("cuff", [(cx + sg * 0.457 * w, yc - 0.015, sh_z - 0.45 * s), (cx + sg * 0.463 * w, yc - 0.015, sh_z - 0.49 * s)], 0.05 * s, 14, M("胡桃木_深")))
        hood = [(0, top - 0.015), (0.085 * s, top - 0.06 * s), (0.11 * s, top - 0.13 * s), (0, top - 0.25 * s), (-0.11 * s, top - 0.13 * s), (-0.085 * s, top - 0.06 * s)]
        hv = [(cx + x, yc - 0.06, z) for x, z in hood] + [(cx + x, yc - 0.035, z) for x, z in hood]
        hf = [tuple(range(6))[::-1], tuple(range(6, 12))] + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)]
        me = bpy.data.meshes.new("hood")
        me.from_pydata(hv, [], hf)
        me.update()
        hd = bpy.data.objects.new("hood", me)
        G["ROOT_COLL"].objects.link(hd)
        me.materials.append(m)
        kit.uv_world_box(hd)
        kit.bevel(hd, 0.012, 2)
        ps.append(hd)
        ps.append(kit.box((0.012, 0.012, h * 0.68), (cx, yc - 0.041, lo.z + h * 0.34), None, M("胡桃木_深"), "zip"))
        for i in range(4):
            ps.append(kit.cylinder(0.016 * s, 0.012, (cx + 0.035 * s, yc - 0.035, lo.z + h * (0.18 + 0.15 * i)), (90, 0, 0), M("黄铜_拉丝"), "btn", segments=12))
        for sg in (-1, 1):
            ps.append(kit.box((0.2 * w, 0.01, 0.016), (cx + sg * 0.19 * w, yc - 0.04, lo.z + h * 0.27), None, M("胡桃木_深"), "pocket"))
        upd()
        swap_mesh(o, G["join"](ps, "tmp_coat"))
        n += 1
    say("雨衣重做外形 %d 件" % n)


def boots():
    done, n = {}, 0
    for o in named("F1A_雨靴源"):      # 节点名带「源」
        x = mid(o).x
        k = "黄" if x < 20.0 else ("橄榄" if x < 20.8 else "红")
        if k not in done:
            m, dark = rubber(k), M("铸铁_黑")
            shaft = kit.lathe([(0, 0.05), (0.048, 0.05), (0.046, 0.12), (0.052, 0.2), (0.064, 0.29), (0.068, 0.295), (0.058, 0.3), (0.052, 0.29), (0, 0.24)], 36,
                              (0, -0.065, 0), None, m, "shaft")
            def loft(rows, mt):      # 沿前后方向一圈圈放样：(前后 y, 半宽, 下沿, 上沿)
                S = 20
                vs, fs = [], []
                for (y, w, a0, a1) in rows:
                    for i in range(S):
                        a = i / S * math.tau
                        c, sn = math.cos(a), math.sin(a)
                        vs.append((math.copysign(abs(c) ** 0.6, c) * w, y, (a0 + a1) / 2 + math.copysign(abs(sn) ** 0.6, sn) * (a1 - a0) / 2))
                for r in range(len(rows) - 1):
                    for i in range(S):
                        a, b = r * S + i, r * S + (i + 1) % S
                        fs.append((a, a + S, b + S, b))
                fs.append(tuple(range(S)))
                fs.append(tuple(range((len(rows) - 1) * S, len(rows) * S))[::-1])
                me = bpy.data.meshes.new("loft")
                me.from_pydata(vs, [], fs)
                for q in me.polygons:
                    q.use_smooth = True
                me.update()
                ob = bpy.data.objects.new("loft", me)
                G["ROOT_COLL"].objects.link(ob)
                me.materials.append(mt)
                kit.uv_world_box(ob)
                return ob

            sole = loft([(-0.122, 0.020, 0.001, 0.022), (-0.112, 0.045, 0.0, 0.023), (-0.085, 0.056, 0.0, 0.023), (-0.03, 0.053, 0.0, 0.023),
                         (0.03, 0.060, 0.0, 0.023), (0.08, 0.062, 0.0, 0.023), (0.112, 0.049, 0.0, 0.023), (0.126, 0.022, 0.002, 0.021)], dark)
            foot = loft([(-0.115, 0.017, 0.02, 0.06), (-0.105, 0.043, 0.02, 0.092), (-0.078, 0.052, 0.02, 0.116), (-0.035, 0.050, 0.02, 0.116),
                         (0.005, 0.053, 0.02, 0.104), (0.05, 0.056, 0.02, 0.083), (0.09, 0.054, 0.02, 0.07), (0.112, 0.041, 0.02, 0.056),
                         (0.121, 0.017, 0.022, 0.042)], m)
            upd()
            j = G["join"]([sole, shaft, foot], "tmp_boot")
            upd()
            me = j.data.copy()
            me.transform(j.matrix_world)
            me.name = "F1A_雨靴源"
            bpy.data.objects.remove(j, do_unlink=True)
            done[k] = me
        o.data = done[k] if k == "黄" else done[k].copy()      # 绿、红四只各用各的网格，名字才不会并成一组丢掉
        n += 1
    say("雨靴重做外形 %d 只" % n)


def teacups():
    n = 0
    seen = set()
    for o in named("F1A_茶杯"):
        if o.data.name in seen:
            continue
        o.data = o.data.copy()
        seen.add(o.data.name)
        lo, hi = wb(o)
        c = (lo + hi) / 2
        r, h = (hi.x - lo.x) / 2, hi.z - lo.z
        pts = [(c.x + r * 0.8 + 0.022 * math.sin(a), c.y, c.z + h * 0.34 * math.cos(a)) for a in [i * math.pi / 8 for i in range(9)]]
        hd = G["tube"]("ear", pts, 0.0055, 8, o.data.materials[0])
        G["join"]([o, hd], o.name)
        n += 1
    say("茶杯加把 %d 只" % n)


def jars():
    n = 0
    for base in ("F1A_储物纸箱", "F1A_储物藤筐"):
        for o in named(base):
            upd()
            w = max(v.co.x for v in o.data.vertices) - min(v.co.x for v in o.data.vertices)
            o.scale = (o.scale[0] * 0.205 / (w * o.scale[0]), o.scale[1], o.scale[2])
            n += 1
    k = 0
    for o in objs():
        if o.name.startswith("F1A_果酱"):
            a, b = wb(o)
            if a.x < 11.45 and 12.3 < a.y < 13.4:
                move(o, (0.092, 0, 0))
                k += 1
    say("纸箱藤筐收窄 %d 只，食品架果酱往外挪 %d 件" % (n, k))


def brands():
    """微波炉、挂钟贴图上的牌子字：左右底色抹平（烤箱的字在 F1A.py 摆烤箱处换色）。和 qa/modules/F1A/去牌子.py 同一做法。"""
    import numpy as np
    框 = {"vintage_microwave_diff": (44, 244, 142, 262), "wall_clock_diff": (248, 610, 312, 660)}   # 按 1024 图，左上起
    n = 0
    for im in bpy.data.images:
        r = next((v for k, v in 框.items() if im.name.startswith(k)), None)
        if not r or not im.size[0]:
            continue
        w, h = im.size
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)
        x0, x1 = r[0] * w // 1024, r[2] * w // 1024
        y0, y1 = h - r[3] * h // 1024, h - r[1] * h // 1024
        t = (np.arange(1, x1 - x0 + 1, dtype=np.float32) / (x1 - x0 + 1))[None, :, None]
        a[y0:y1, x0:x1] = a[y0:y1, x0 - 1:x0] * (1 - t) + a[y0:y1, x1:x1 + 1] * t
        im.pixels.foreach_set(a.ravel())
        im.update()
        im.pack()
        n += 1
    say("去牌子：抹贴图 %d 张" % n)


def fix(coll, g, tube):
    global G
    G = dict(g)
    G["ROOT_COLL"] = coll
    G["tube"] = tube
    kit.use(coll)
    for f in (move_things, pan, cold_door, plates, cab_door, drawer, oven_liner, oven_knobs, stick, handles, raincoats, teacups, jars, brands, boots):
        try:
            f()
        except Exception as e:
            import traceback
            traceback.print_exc()
            say("!! %s 出错：%s" % (f.__name__, e))
    upd()

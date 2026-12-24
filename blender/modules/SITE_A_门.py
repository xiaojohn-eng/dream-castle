# -*- coding: utf-8 -*-
"""SITE_A 第 5 版：欧式庄园锻铁大门（两扇 + 固定门楣）、侧门同款、石门柱（石瓮、挂灯）。
规矩：竖条净缝 ≤0.10；离地 1.26 m 以上不放能踩的横档（顶上弧框除外）。"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
import kit
import mat

IRON = "铸铁_黑"
GOLD = "金属_金色_亮"
STONE = "石灰岩_米白"
STONE2 = "石灰岩_光面"
Y = -111.0


def tube_prof(r, seg):
    return [(r * math.cos(2 * math.pi * (i + .5) / seg), r * math.sin(2 * math.pi * (i + .5) / seg)) for i in range(seg)]


def sq(a):
    return [(-a, -a), (a, -a), (a, a), (-a, a)]


def keep_parent(o, parent):
    mw = o.matrix_basis.copy()
    o.parent = parent
    o.matrix_parent_inverse = parent.matrix_world.inverted()
    o.matrix_basis = mw


def _mesh_from(name, verts, faces, m):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat.get(m) if isinstance(m, str) else m)
    me.update()
    return me


def leaf_mesh(name, seg_hi=True):
    """镀金卷叶：长 1、宽 .5 的锯齿叶，叶面在 XZ 平面，根在原点，朝 +X，中脊拱起。"""
    out = [(0, .05), (.14, .17), (.2, .12), (.32, .25), (.4, .17), (.56, .24), (.64, .14), (.8, .15), (1.0, .0)]
    pts = out + [(x, -z) for x, z in reversed(out[:-1])]
    n = len(pts)
    if not seg_hi:                                   # 手机档：外形和电脑版一样，只出一层（金料双面）
        verts = [(x, .12 * math.sin(math.pi * x), z) for x, z in pts] + [(.45, -.14, 0)]
        return _mesh_from(name, verts, [(n, (i + 1) % n, i) for i in range(n)], GOLD)
    verts = []
    for yy in (-.05, .05):
        verts += [(x, yy + .12 * math.sin(math.pi * x), z) for x, z in pts]
    verts += [(.45, -.14, 0), (.45, .26, 0)]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * n, j, i))
        faces.append((2 * n + 1, n + i, n + j))
        faces.append((i, j, n + j, n + i))
    return _mesh_from(name, verts, faces, GOLD)


def rosette_mesh(name, petals=8, seg=4):
    """镀金花：一圈花瓣 + 花心，花面朝 -Y，半径 1。"""
    verts, faces = [], []
    for k in range(petals):
        a = 2 * math.pi * k / petals
        ca, sa = math.cos(a), math.sin(a)
        base = len(verts)
        shape = [(.15, 0), (.55, .3), (.9, .24), (1.0, 0), (.9, -.24), (.55, -.3)]
        for u, v in shape:
            verts.append((ca * u - sa * v, -.05 - .16 * u * u, sa * u + ca * v))
        verts.append((ca * .6, -.2, sa * .6))
        for i in range(6):
            faces.append((base + 6, base + i, base + (i + 1) % 6))
    base = len(verts)
    for i in range(8):
        a = 2 * math.pi * i / 8
        verts.append((.28 * math.cos(a), -.12, .28 * math.sin(a)))
    verts.append((0, -.34, 0))
    for i in range(8):
        faces.append((base + 8, base + i, base + (i + 1) % 8))
    return _mesh_from(name, verts, faces, GOLD)


class Kit:
    """一套零件（按 lod 出不同精度）。"""

    def __init__(self, coll, lod, suffix):
        self.coll, self.lod, self.suffix = coll, lod, suffix
        self.hi, self.mob = lod == "hi", lod == "mob"
        self.seg = 8 if self.hi else 4
        self.leaf = leaf_mesh("SITE_A_金叶" + suffix, not self.mob)
        self.ros = rosette_mesh("SITE_A_金花" + suffix, 8 if not self.mob else 6)
        sp = [(0, 0), (.022, .02), (.03, .07), (0, .17)] if self.mob else \
            [(0, 0), (.018, 0), (.022, .02), (.012, .035), (.03, .062), (.031, .085), (0, .17)]
        o = kit.lathe(sp, 10 if self.hi else 4, (0, 0, -40), None, GOLD, "SITE_A_矛尖源" + suffix, coll)
        self.spear = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        o = kit.lathe([(0, 0), (.03, .01), (.036, .034), (.03, .058), (0, .068)], 8 if self.hi else 4, (0, 0, -40), None,
                      GOLD, "SITE_A_金球源" + suffix, coll)
        self.ball = o.data
        bpy.data.objects.remove(o, do_unlink=True)

    def inst(self, me, name, loc, parent, rot=(0, 0, 0), scale=1.0):
        o = bpy.data.objects.new(name, me)
        kit._coll(self.coll).objects.link(o)
        o.location = loc
        o.rotation_euler = rot
        o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        if parent is not None:
            keep_parent(o, parent)
        return o

    def gleaf(self, x, y, z, ang, L, parent):
        """ang：叶尖在 XZ 面里的朝向（弧度）。"""
        return self.inst(self.leaf, "金叶", (x, y, z), parent, (0, -ang, 0), (L, L * .5, L))

    def rosette(self, x, y, z, r, parent):
        return self.inst(self.ros, "金花", (x, y, z), parent, (0, 0, 0), (r, r, r))

    def sweep(self, path, prof, m, nm, parent):
        o = kit.sweep(path, prof, closed=False, mat=m, name=nm, coll=self.coll, smooth_deg=50)
        if parent is not None:
            keep_parent(o, parent)
        return o

    def box(self, size, loc, m, nm, parent=None, bevel=True, rot=None):
        o = kit.box(size, loc, rot, m, nm, self.coll, anchor="center")
        if self.hi and bevel:
            kit.bevel(o, min(size) * .18, 2)
        if parent is not None:
            keep_parent(o, parent)
        return o

    def cyl(self, r, h, loc, m, nm, parent, seg=None, cap=None):
        o = kit.cylinder(r, h, loc, None, m, nm, self.coll, segments=seg or self.seg,
                         cap=(not self.mob) if cap is None else cap)
        if parent is not None:
            keep_parent(o, parent)
        return o

    def volute(self, cx, cz, a0, d, R, parent, y=Y, turns=1.0, r=.018, leaf=True, nm="卷草"):
        """对数螺线涡卷：从外端 (角 a0、半径 R) 往里卷；外端挂一片金叶，卷心一朵小金花。"""
        n = 44 if self.hi else (20 if not self.mob else (22 if R > .17 else 18))    # 手机档弯处也要圆
        T = turns * 2 * math.pi
        pts = []
        for k in range(n):
            t = T * k / (n - 1)
            rr = R * math.exp(-.27 * t)
            a = a0 + d * t
            pts.append((cx + rr * math.cos(a), y, cz + rr * math.sin(a)))
        self.sweep(pts, tube_prof(r, self.seg), IRON, nm, parent)
        if leaf:
            a = a0 - d * math.pi / 2          # 外端的切线方向（往外甩）
            self.gleaf(pts[0][0], y - .016, pts[0][2], a, R * .62, parent)
            if not self.mob:
                self.gleaf(pts[n // 4][0], y - .016, pts[n // 4][2], a0 + d * math.pi * .25, R * .42, parent)
        if not self.mob:
            self.rosette(pts[-1][0], y - .02, pts[-1][2], max(.028, R * .16), parent)


def wreath(K, x, z, R, parent, y=Y, n=18):
    """金叶花环 + 中间一朵大金花。"""
    m = 16 if K.mob else 32
    ring = [(x + R * .86 * math.cos(2 * math.pi * k / m), y - .012, z + R * .86 * math.sin(2 * math.pi * k / m))
            for k in range(m + 1)]
    K.sweep(ring, tube_prof(.016, K.seg), GOLD, "花环圈", parent)
    if K.mob:
        n = 10
    for k in range(n):
        a = 2 * math.pi * k / n
        K.gleaf(x + R * math.cos(a), y - .03, z + R * math.sin(a), a + math.pi / 2 - .35, R * .55, parent)
    K.rosette(x, y - .02, z, R * .62, parent)
    if not K.mob:
        K.rosette(x, y - .09, z, R * .3, parent)


def crown(K, x, z, w, parent, y=Y):
    """皇冠：冠圈 + 五片叶尖 + 顶球。"""
    K.box((w, .08, w * .14), (x, y - .03, z), GOLD, "王冠底", parent)
    for i in range(5):
        u = (i - 2) / 2.0
        h = w * (.62 if i == 2 else (.46 if i in (1, 3) else .38))
        K.gleaf(x + u * w * .44, y - .03, z + w * .06, math.pi / 2 - u * .5, h, parent)
        K.inst(K.ball, "王冠珠", (x + u * w * .56, y - .03, z + w * .06 + h * (.96 - .1 * abs(u))), parent,
               scale=.9 if i == 2 else .65)
    K.inst(K.spear, "王冠尖", (x, y - .03, z + w * .68), parent, scale=.9)


def leaf_panel(K, emp, hx, sg, W, ztop):
    """一扇大门的全部铁花。"""
    X = lambda t: hx + sg * W * t
    mob, hi, seg = K.mob, K.hi, K.seg
    K.box((.1, .1, ztop(0) + .06), (X(.012), Y, (ztop(0) + .06) / 2), IRON, "门框", emp)
    K.box((.08, .08, ztop(1)), (X(.99), Y, ztop(1) / 2), IRON, "门框", emp)
    for z, a in ((.12, .038), (1.26, .032)):
        K.box((W, 2 * a, 2 * a), (X(.5), Y, z), IRON, "横档", emp)
    K.sweep([(X(i / 24), Y, ztop(i / 24)) for i in range(25)], sq(.042), IRON, "弧形上框", emp)
    K.sweep([(X(i / 24), Y, ztop(i / 24) - .17) for i in range(1, 24)], tube_prof(.022, seg), IRON, "弧形内框", emp)
    n = int(W / .11)
    for i in range(1, n):
        t = i / n
        # 下段：竖条通到底，净缝约 0.09
        if mob:
            K.cyl(.014, 1.14, (X(t), Y, .12), IRON, "下部竖条", emp, seg=4, cap=False)
        else:
            K.box((.025, .025, 1.14), (X(t), Y, .69), IRON, "下部竖条", emp, bevel=False)
        thick = i % 2 == 0
        h = ztop(t) - 1.26
        K.cyl(.013 if thick else .009, h - (0 if thick else .02), (X(t), Y, 1.26), IRON, "立杆" if thick else "细立杆", emp)
        if thick:
            K.inst(K.spear, "矛尖", (X(t), Y, ztop(t) + .02), emp)
        elif not mob:
            K.inst(K.ball, "金球", (X(t), Y, ztop(t) + .02), emp, scale=.75)
    # 下段实心裙板（藏在竖条中间，上沿没有能踩的凸边），两面贴金框金花
    K.box((W * .95, .014, .66), (X(.5), Y, .49), IRON, "裙板", emp, bevel=False)
    for side in (-1, 1):
        rz = 0.0 if side < 0 else math.pi
        yy = Y + side * .022
        for tc_ in (.27, .73):
            for zz in (.23, .75):
                K.box((W * .40, .008, .022), (X(tc_), yy, zz), GOLD, "裙板金框", emp, bevel=False)
            for tt in (tc_ - .2, tc_ + .2):
                K.box((.022, .008, .54), (X(tt), yy, .49), GOLD, "裙板金框", emp, bevel=False)
            K.inst(K.ros, "金花", (X(tc_), yy, .49), emp, (0, 0, rz), (.15, .15, .15))
            for k in range(4):
                a = math.pi / 4 + k * math.pi / 2
                K.inst(K.leaf, "金叶", (X(tc_) + .12 * math.cos(a), yy, .49 + .12 * math.sin(a)), emp, (0, -a, 0),
                       (.19, .09, .19))
    # 顶上两道弧框之间一串铁环，隔一个嵌一朵小金花
    nr = int(W / (.30 if mob else .155))
    m_ = 6 if mob else 12
    for i in range(nr):
        t = (i + .5) / nr
        zz = ztop(t) - .086
        K.sweep([(X(t) + .062 * math.cos(2 * math.pi * k / m_), Y, zz + .062 * math.sin(2 * math.pi * k / m_))
                 for k in range(m_ + 1)], tube_prof(.011, 3 if mob else 4), IRON, "花边环", emp)
        if i % 2 == 0 and not mob:
            K.rosette(X(t), Y - .016, zz, .038, emp)
    # 腰带卷草（紧贴腰档上面）
    m = 4 if mob else 7
    for i in range(m):
        cx = X((i + .5) / m)
        R = W / m * .34
        K.volute(cx - R * .72, 1.03, -.25, 1, R * .8, emp, turns=1.1, r=.016, leaf=not mob and i % 2 == 0, nm="腰带卷草")
        K.volute(cx + R * .72, 1.03, math.pi + .25, -1, R * .8, emp, turns=1.1, r=.016, leaf=False, nm="腰带卷草")
        if not mob:
            K.rosette(cx, Y - .02, 1.19, .05, emp)
    # 中心：金叶花环，四角大涡卷
    tc, zc, R = .42, 2.85, .36
    wreath(K, X(tc), zc, R, emp)
    for dx, dz, a0, d in ((-1, 1, math.pi * .75, 1), (1, 1, math.pi * .25, -1),
                          (-1, -1, math.pi * 1.25, -1), (1, -1, math.pi * 1.75, 1)):
        K.volute(X(tc) + dx * .50, zc + dz * .47, a0, d * 1, .34, emp, turns=1.15, r=.024, nm="大卷草")
    # 花环左右各再补一对对卷
    for off in (-.80, .80):
        for sgn_ in (1, -1):
            K.volute(X(tc) + off, zc + sgn_ * .02, sgn_ * math.pi * .5, sgn_, .22, emp, turns=1.1, r=.016,
                     leaf=not mob, nm="花柱卷草")
    # 上冠：花环上方一对涡卷 + 一朵花
    K.volute(X(.30), 3.76, math.pi, 1, .25, emp, turns=1.1, nm="卷草")
    K.volute(X(.56), 3.76, 0, -1, .25, emp, turns=1.1, nm="卷草")
    K.rosette(X(.43), Y - .02, 3.80, .11, emp)
    # 靠锁边的一条“花柱”：一层层对卷叶
    levels = (2.30, 2.86, 3.42, 3.98) if not mob else (2.4, 3.5)
    for z in levels:
        for side, t in ((-1, .80), (1, .93)):
            K.volute(X(t), z, math.pi / 2 - side * sg * .2, side * sg, .19, emp, turns=1.0, r=.016,
                     leaf=not mob, nm="花柱卷草")
        K.gleaf(X(.865), Y - .02, z + .1, math.pi / 2, .26, emp)
        K.rosette(X(.865), Y - .02, z + .05, .07, emp)


def build(coll, lod, suffix="", emp_tags=None):
    """两扇门 + 门楣。返回 (leaves, top)。"""
    K = Kit(coll, lod, suffix)
    W = 3.95
    leaves = []
    for nm, hx, sg in (("GATE_LEAF_L", -4.0, 1.0), ("GATE_LEAF_R", 4.0, -1.0)):
        emp = bpy.data.objects.new(nm + suffix, None)
        coll.objects.link(emp)
        emp.location = (hx, Y, 0.0)
        kit.tag(emp, anim="gate_leaf", hinge_axis="z", label_zh="欧式锻铁大门门扇", clickable=True, role="gate",
                x_open_dir="向院内开（+Y，北）", x_open_deg=78.0, x_open_deg_signed=78.0 * sg,
                x_open_note="绕本地 Z 转；左扇 +78°、右扇 -78° 时门扇往院内（+Y）开")
        bpy.context.view_layer.update()

        def ztop(t):
            return 3.85 + .6 * math.sin(min(max(t, 0), 1) * math.pi / 2)
        X = lambda t, hx=hx, sg=sg: hx + sg * W * t
        leaf_panel(K, emp, hx, sg, W, ztop)
        if sg > 0:
            K.box((.16, .05, .09), (X(1.0) - .06, Y - .04, 1.05), IRON, "门闩座", emp)
            K.cyl(.011, .2, (X(1.0) - .1, Y - .07, .95), IRON, "门闩插销", emp)
            K.rosette(X(1.0) - .06, Y - .09, 1.05, .05, emp)
        else:
            K.box((.08, .05, .12), (X(1.0) - .03, Y - .04, 1.05), IRON, "门闩扣", emp)
            K.cyl(.012, .6, (X(.985), Y - .05, -.02), IRON, "地插杆", emp)
            for zz in (.18, .5):
                K.box((.06, .04, .03), (X(.985), Y - .035, zz), IRON, "地插导座", emp)
            K.rosette(X(.985), Y - .08, .56, .04, emp)
        emp.location.z += .05                            # 门底抬高，不划石板
        leaves.append(emp)
    if True:
        sock = kit.cylinder(.05, .012, (4.0 - 3.95 * .985, Y - .05, .03), None, IRON, "SITE_A_地插座" + suffix, coll,
                            segments=6 if K.mob else 12)
        kit.tag(sock, float_ok=True, label_zh="地插座")
    # 固定门楣（柱间，不随门转）
    top = bpy.data.objects.new("SITE_A_门楣" + suffix, None)
    coll.objects.link(top)
    top.location = (0, Y, 4.9)
    kit.tag(top, label_zh="门楣（小设计师的城堡花押）", role="gate")
    bpy.context.view_layer.update()

    def bars(pts, a, nm):
        for i in range(len(pts) - 1):
            (x0, z0), (x1, z1) = pts[i], pts[i + 1]
            L = math.hypot(x1 - x0, z1 - z0) + a
            ang = math.degrees(math.atan2(z1 - z0, x1 - x0))
            o = kit.box((L, 2 * a, 2 * a), ((x0 + x1) / 2, Y, (z0 + z1) / 2), (0, -ang, 0), IRON, nm, coll,
                        anchor="center")
            keep_parent(o, top)
    ns = 24 if not K.mob else 12
    bars([(-4.05, 4.72), (4.05, 4.72)], .032, "门楣下框")
    bars([(-4.05 + 8.1 * i / ns, 4.86 + .46 * math.sin(math.pi * i / ns) ** 2) for i in range(ns + 1)], .026, "门楣拱")
    for side in (-1, 1):
        specs = ((.78, 5.08, .30), (1.55, 5.02, .25), (2.28, 4.96, .20), (2.95, 4.91, .16), (3.55, 4.87, .12))
        for i, (cx, cz, R) in enumerate(specs[:3] if K.mob else specs):
            a0 = math.pi * .9 if side > 0 else math.pi * .1
            K.volute(side * cx, cz, a0, side, R, top, turns=1.05, r=.012, leaf=True, nm="门楣卷草")
    wreath(K, 0, 5.17, .30, top, y=Y - .03, n=16)
    crown(K, 0, 5.54, .48, top, y=Y)
    return leaves, top


def side_leaf(K, emp, x0, w):
    """侧门 / 固定花窗（宽 w，从 x0 向 +x），和大门同款。"""
    X = lambda t: x0 + w * t
    mob = K.mob

    def ztop(t):
        return 2.45 + .3 * math.sin(math.pi * t)
    for t in (.025, .975):
        K.box((.06, .06, ztop(t)), (X(t), Y, ztop(t) / 2), IRON, "侧门框", emp)
    for z, a in ((.12, .03), (1.26, .026)):
        K.box((w, 2 * a, 2 * a), (X(.5), Y, z), IRON, "侧门横档", emp)
    K.sweep([(X(i / 14), Y, ztop(i / 14)) for i in range(15)], sq(.026), IRON, "侧门上框", emp)
    n = int(math.ceil(w / .11))
    for i in range(1, n):
        t = i / n
        K.cyl(.011, ztop(t) - .12, (X(t), Y, .12), IRON, "侧门立杆", emp, cap=False)
        K.inst(K.spear, "矛尖", (X(t), Y, ztop(t) + .02), emp, scale=.75)
    K.box((w * .9, .014, .62), (X(.5), Y, .47), IRON, "侧门裙板", emp, bevel=False)
    for yy, rz in ((Y - .022, 0.0), (Y + .022, math.pi)):
        K.inst(K.ros, "金花", (X(.5), yy, .47), emp, (0, 0, rz), (.13, .13, .13))
        for zz in (.22, .72):
            K.box((w * .76, .008, .02), (X(.5), yy, zz), GOLD, "裙板金框", emp, bevel=False)
    wreath(K, X(.5), 1.95, .22, emp, n=12)
    for side in (-1, 1):
        K.volute(X(.5 + side * .22), 2.3, math.pi / 2 + side * 1.1, side, .15, emp, r=.009, leaf=not mob, nm="侧门卷草")
        K.volute(X(.5 + side * .22), 1.03, -math.pi / 2 - side * 1.1, -side, .14, emp, r=.009, leaf=not mob,
                 nm="侧门卷草")


def side_gates(coll, lod, suffix=""):
    """西侧人行小门（会开）+ 东侧同款固定花窗，各带一个小花冠门楣。"""
    K = Kit(coll, lod, suffix)
    emp = bpy.data.objects.new("SITE_A_人行小门" + suffix, None)
    coll.objects.link(emp)
    emp.location = (-5.85, Y, 0)
    kit.tag(emp, anim="gate", hinge_axis="z", label_zh="侧边人行小门", clickable=True, role="gate")
    fix = bpy.data.objects.new("SITE_A_侧边花窗" + suffix, None)
    coll.objects.link(fix)
    fix.location = (5.85, Y, 0)
    kit.tag(fix, label_zh="侧边铁艺花窗", role="gate")
    bpy.context.view_layer.update()
    side_leaf(K, emp, -5.85, 1.14)
    side_leaf(K, fix, 4.68, 1.14)
    emp.location.z += .05
    fix.location.z += .05
    for x, nm in ((-5.25, "西"), (5.25, "东")):
        top = bpy.data.objects.new("SITE_A_侧门花楣_%s%s" % (nm, suffix), None)
        coll.objects.link(top)
        top.location = (x, Y, 2.9)
        kit.tag(top, role="gate")
        bpy.context.view_layer.update()
        K.sweep([(x - .62 + 1.24 * i / 12, Y, 2.86 + .3 * math.sin(math.pi * i / 12) ** 2) for i in range(13)],
                tube_prof(.016, K.seg), IRON, "花楣弧", top)
        for side in (-1, 1):
            K.volute(x + side * .28, 2.98, math.pi * (.9 if side > 0 else .1), side, .14, top, r=.008,
                     leaf=not K.mob, nm="花楣卷草")
        crown(K, x, 3.24, .24, top)
    return emp


# ---------------------------------------------------------------- 石门柱
URN = [(0, 0), (.19, 0), (.19, .05), (.09, .09), (.075, .15), (.14, .2), (.27, .29), (.31, .38), (.285, .43),
       (.34, .45), (.345, .49), (.29, .5), (.24, .46), (0, .44)]


def urn(coll, x, y, z, s, lod, name):
    prof = URN if lod != "mob" else [URN[i] for i in (0, 1, 3, 4, 7, 10, 11, 13)]
    o = kit.lathe([(r * s, h * s) for r, h in prof], {"hi": 32, "web": 14, "mob": 36}[lod], (x, y, z), None, STONE2,
                  name, coll, smooth_deg=40)
    return o


def _sq_ring(coll, x, y, z, half, prof, m, name):
    p = [(x - half, y - half, z), (x + half, y - half, z), (x + half, y + half, z), (x - half, y + half, z)]
    return kit.sweep(p, prof, closed=True, mat=m, name=name, coll=coll, smooth_deg=35)


def stone_pier(coll, x, lod, H=4.45, w=.66, name="SITE_A_大门石柱", urn_s=1.0):
    """带线脚的大石柱：柱础、分块柱身、挑檐、柱帽、石瓮座、石瓮。返回部件列表。"""
    out = []

    def bx(sx, sz, zc, m=STONE, nm=None, bev=.014):
        o = kit.box((sx, sx, sz), (x, Y, zc), None, m, nm or name, coll, anchor="center")
        if lod != "mob" and bev:
            kit.bevel(o, bev if lod == "hi" else bev, 2 if lod == "hi" else 1)
        out.append(o)
        return o
    pb = .42
    base = bx(w + .2, pb, pb / 2, STONE2, name + "_础", .02)
    xs = [v.co.x for v in base.data.vertices]            # 柱脚朝门扇那面削 12 厘米，合页边不再埋进去
    c, half = (min(xs) + max(xs)) / 2, (max(xs) - min(xs)) / 2
    for s_ in ((-1, 1) if name == "SITE_A_大门石柱" else ((-1,) if x > 0 else (1,))):
        for v in base.data.vertices:
            v.co.x = min(v.co.x, c + half - .12) if s_ > 0 else max(v.co.x, c - half + .12)
    h_shaft = H - pb - .34
    nb = 7 if H > 3.5 else 5
    bh = h_shaft / nb
    if lod == "mob":
        bx(w, h_shaft, pb + h_shaft / 2)
    else:
        bx(w - .06, h_shaft, pb + h_shaft / 2, STONE, name + "_芯", 0)
        for i in range(nb):
            bx(w if i % 2 == 0 else w - .025, bh - .018, pb + bh * (i + .5), STONE, name + "_块", .02)
    zc = H - .34
    bx(w + .08, .1, zc + .05, STONE2, name + "_颈", .012)
    bx(w + .24, .12, zc + .16, STONE2, name + "_檐", .03)
    bx(w + .14, .06, zc + .25, STONE2, name + "_檐二", .012)
    bx(w - .08, .1, zc + .33, STONE, name + "_瓮座", .012)
    out.append(urn(coll, x, Y, H + .04, urn_s, lod, name + "_石瓮"))
    return out


def lamp_bracket(coll, x, z, lod):
    """门柱外面挑出来的挂灯托（黑铁卷草）。"""
    seg = 8 if lod == "hi" else 4
    y0 = Y - .33
    y1 = Y - .62
    kit.sweep([(x, y0, z - .03), (x, y1, z - .03)], sq(.022), mat=IRON, name="SITE_A_灯托横", coll=coll)["float_ok"] = True
    pts = []
    for k in range(13):
        t = k / 12
        pts.append((x, y0 - (y0 - y1) * t, z - .42 + .39 * math.sin(t * math.pi / 2)))
    kit.sweep(pts, tube_prof(.015, seg), mat=IRON, name="SITE_A_灯托卷", coll=coll)["float_ok"] = True
    return (x, y1 + .02, z)

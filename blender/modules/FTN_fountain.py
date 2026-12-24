# -*- coding: utf-8 -*-
"""FTN 大喷泉（第七版）：外形尺寸和池沿高度照旧，暖白大理石 + 一层层浮雕 + 有粗细会散开的水。"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import FTN_tex as T

MAR, GOLD = 0, 1          # 浮雕网格的两个材质槽


# ------------------------------------------------------------ 浮雕小零件（局部坐标：x 沿墙、-y 朝外、z 向上）
def _face(bm, vs, mi=MAR):
    try:
        f = bm.faces.new(vs)
    except ValueError:
        return None
    f.material_index = mi
    f.smooth = True
    return f


def leaf(bm, x, z, ang, L, W, lift=0.03, y0=-0.006, mi=MAR, seg=4, curl=0.5):
    ca, sa = math.cos(ang), math.sin(ang)
    prev = None
    for i in range(seg + 1):
        t = i / seg
        w = W * max(0.04, math.sin(math.pi * min(t * 0.93 + 0.05, 1.0))) * (1 + 0.18 * (i % 2))
        cx, cz = x + ca * L * t, z + sa * L * t
        mid = y0 - lift * math.sin(math.pi * t * 0.85) - lift * curl * t * t
        edge = y0 - lift * curl * t * t * 0.8
        row = (bm.verts.new((cx - sa * w / 2, edge, cz + ca * w / 2)), bm.verts.new((cx, mid, cz)),
               bm.verts.new((cx + sa * w / 2, edge, cz - ca * w / 2)))
        if prev:
            _face(bm, (prev[0], prev[1], row[1], row[0]), mi)
            _face(bm, (prev[1], prev[2], row[2], row[1]), mi)
        prev = row


def bead(bm, c, r, mi=MAR, seg=8, rings=5, sq=(1, 1, 1)):
    res = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    M = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((r * sq[0], r * sq[1], r * sq[2], 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=res["verts"])
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mi
            f.smooth = True


def rosette(bm, x, z, r, petals=6, depth=0.035, mi=MAR, rot=0.0):
    for k in range(petals):
        a = rot + 2 * math.pi * k / petals
        leaf(bm, x, z, a, r, r * 0.9, depth * 0.7, -0.008, MAR, 3, 0.2)
    for k in range(petals):
        a = rot + 2 * math.pi * (k + 0.5) / petals
        leaf(bm, x, z, a, r * 0.6, r * 0.55, depth, -0.012, MAR, 3, 0.1)
    bead(bm, (x, -depth - 0.006, z), r * 0.24, mi, 8, 5)


def tube(bm, pts, radii, sides=6, mi=MAR, flat=1.0):
    P = [Vector(p) for p in pts]
    n = len(P)
    rings = []
    for i in range(n):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        if t.length < 1e-6:
            t = Vector((0, 0, 1))
        t.normalize()
        s = t.cross(Vector((0, 1, 0)))
        if s.length < 1e-6:
            s = Vector((1, 0, 0))
        s.normalize()
        u = s.cross(t).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        rings.append([bm.verts.new(P[i] + s * math.cos(a) * r + u * math.sin(a) * r * flat)
                      for a in [2 * math.pi * k / sides for k in range(sides)]])
    for i in range(n - 1):
        for k in range(sides):
            k1 = (k + 1) % sides
            _face(bm, (rings[i][k], rings[i][k1], rings[i + 1][k1], rings[i + 1][k]), mi)
    _face(bm, rings[0][::-1], mi)
    _face(bm, rings[-1], mi)


def shell(bm, x, z, R, ribs=9, depth=0.06, mi=MAR, up=True):
    """扇贝：扇面放射肋、边缘一瓣一瓣，底下一颗金珠。"""
    nr, nphi = 4, ribs * 4
    grid = []
    for i in range(nr + 1):
        rho = i / nr
        row = []
        for j in range(nphi + 1):
            ph = math.pi * j / nphi
            rib = abs(math.sin(ribs * ph))
            rr = R * rho * (1 + 0.09 * rib * (rho > 0.99))
            d = depth * (math.sin(math.pi * min(rho * 0.8 + 0.1, 1.0)) * (0.55 + 0.45 * rib)) + 0.004
            zz = rr * math.sin(ph) * (1 if up else -1)
            row.append(bm.verts.new((x + rr * math.cos(ph) * 1.08, -d, z + zz)))
        grid.append(row)
    for i in range(nr):
        for j in range(nphi):
            q = (grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j])
            _face(bm, q if up else q[::-1], mi)
    bmesh.ops.remove_doubles(bm, verts=[v for row in grid for v in row], dist=1e-5)
    bead(bm, (x, -depth * 0.8, z + (0.012 if up else -0.012)), R * 0.16, GOLD, 8, 5)
    for s in (-1, 1):
        leaf(bm, x, z, math.radians(90 - 100 * s), R * 0.6, R * 0.28, 0.025, -0.004, MAR, 3, 0.6)


def garland(bm, w, ztop, sag, thick, rng, flowers=5):
    """花环：两头打结垂飘带，中间一大串叶子和花。"""
    def zc(x):
        return ztop - sag * (1 - (2 * x / w) ** 2)
    n = max(10, int(w / 0.085))
    for i in range(n):
        x = -w / 2 + w * (i + 0.5) / n
        slope = math.atan2(8 * sag * x / (w * w), 1.0)
        fat = thick * (0.55 + 0.6 * (1 - (2 * x / w) ** 2))
        side = 1 if x > 0 else -1
        for k, da in enumerate((2.3, -2.3, 0.0)):
            a = slope + (da if side > 0 else math.pi - da) + rng.uniform(-0.3, 0.3)
            leaf(bm, x, zc(x) + rng.uniform(-0.012, 0.012), a, fat * rng.uniform(0.85, 1.25), fat * 0.55,
                 0.022 + 0.012 * (k == 2), -0.008 - 0.006 * k, MAR, 3)
    for i in range(flowers):
        x = -w / 2 + w * (i + 0.5) / flowers
        rosette(bm, x, zc(x), thick * (0.62 if i == flowers // 2 else 0.46), 5, 0.05, GOLD, rng.uniform(0, 1))
    for s in (-1, 1):
        ex = s * w / 2
        bead(bm, (ex, -0.035, ztop), thick * 0.3, GOLD, 8, 5)
        for dx, ln in ((-0.03, sag * 1.5), (0.035, sag * 1.15)):
            pts = [(ex + dx * s * (i / 5) * 2 + 0.014 * math.sin(i * 1.9), -0.02 - 0.012 * math.sin(i * 1.3),
                    ztop - ln * i / 5) for i in range(6)]
            tube(bm, pts, [0.016, 0.02, 0.018, 0.02, 0.016, 0.004], 4, MAR, 0.35)


def scroll(bm, cx, cz, R, side, rng, turns=1.35):
    """卷叶：一根从里往外打开的涡卷茎，外侧长着卷叶。side=±1 左右对称。"""
    pts, rad = [], []
    n = 18
    for i in range(n + 1):
        t = i / n
        a = turns * 2 * math.pi * (1 - t) + math.radians(-80)
        r = R * (0.16 + 0.84 * t)
        pts.append((cx + side * r * math.cos(a), -0.02 - 0.012 * math.sin(math.pi * t), cz + r * math.sin(a)))
        rad.append(0.012 + 0.016 * t)
    tube(bm, pts, rad, 5)
    bead(bm, (pts[0][0], -0.04, pts[0][2]), 0.026, GOLD, 8, 5)
    for i in range(3, n + 1, 2):
        p, q = Vector(pts[i - 1]), Vector(pts[i])
        d = q - p
        a = math.atan2(d.z, d.x)
        out = math.atan2(p.z - cz, p.x - cx)
        leaf(bm, p.x, p.z, a + (0.75 if math.sin(out - a) > 0 else -0.75), R * rng.uniform(0.45, 0.68),
             R * 0.26, 0.035, -0.012, MAR, 4, 0.8)


def seahorse(bm, x, z, h, face, mi=MAR):
    """海马：昂头、鼓肚、卷尾、背鳍。face=±1 朝向。"""
    key = [(0.06, 0.86, 0.075), (0.11, 0.82, 0.085), (0.04, 0.76, 0.06), (-0.06, 0.68, 0.07), (-0.04, 0.57, 0.105),
           (0.05, 0.47, 0.12), (0.04, 0.36, 0.095), (-0.04, 0.27, 0.07), (-0.09, 0.19, 0.052), (-0.07, 0.10, 0.04),
           (0.02, 0.06, 0.031), (0.09, 0.10, 0.025), (0.085, 0.175, 0.02), (0.025, 0.19, 0.015), (0.005, 0.145, 0.009)]
    pts = [(x + face * px * h, -0.012 - pr * h * 0.34, z + pz * h) for px, pz, pr in key]
    tube(bm, pts, [pr * h for _, _, pr in key], 8, mi, 0.55)
    tube(bm, [(x + face * 0.12 * h, -0.05 * h, z + 0.82 * h), (x + face * 0.22 * h, -0.05 * h, z + 0.775 * h),
              (x + face * 0.30 * h, -0.045 * h, z + 0.765 * h)], [0.04 * h, 0.024 * h, 0.03 * h], 6, mi)
    bead(bm, (x + face * 0.105 * h, -0.10 * h, z + 0.845 * h), 0.02 * h, GOLD, 8, 5)
    for k in range(5):                                        # 头冠
        a = math.radians(95 + face * (10 + 22 * k))
        leaf(bm, x + face * 0.04 * h, z + 0.89 * h, a, 0.11 * h, 0.035 * h, 0.015, -0.01, GOLD if k % 2 == 0 else mi, 2)
    for k in range(7):                                        # 背鳍
        a = math.radians(90 + face * (68 + 11 * k))
        leaf(bm, x + face * (-0.045) * h, z + (0.55 - 0.012 * k) * h, a, 0.17 * h, 0.05 * h, 0.012, -0.006, mi, 2)
    for px, pz, pr in key[3:10]:                              # 身上一节节的骨环
        tube(bm, [(x + face * (px - pr * 0.9) * h, -0.014, z + pz * h),
                  (x + face * px * h, -0.012 - pr * h * 0.55, z + (pz - 0.008) * h),
                  (x + face * (px + pr * 0.9) * h, -0.014, z + pz * h)], 0.008 * h + 0.003, 4, mi)


def dolphin_relief(bm, x, z, L, face, mi=MAR):
    """跃起的海豚：拱背、长吻、背鳍、分叉尾。"""
    n = 12
    pts, rad = [], []
    prof = [0.018, 0.028, 0.055, 0.095, 0.115, 0.122, 0.115, 0.1, 0.08, 0.06, 0.042, 0.028, 0.02]
    for i in range(n + 1):
        t = i / n
        px = face * L * (0.5 - t)
        pz = L * 0.30 * math.sin(math.pi * (t * 0.92 + 0.02))
        pts.append((x + px, -0.012 - prof[i] * L * 0.45, z + pz))
        rad.append(prof[i] * L)
    tube(bm, pts, rad, 8, mi, 0.6)
    tx, _, tz = pts[-1]
    for da in (-55, 35):
        a = math.radians(180 + da) if face > 0 else math.radians(-da)
        leaf(bm, tx, tz, a, L * 0.2, L * 0.09, 0.02, -0.012, mi, 3)
    mx, _, mz = pts[5]
    leaf(bm, mx, mz + L * 0.09, math.radians(90 + face * 45), L * 0.19, L * 0.1, 0.02, -0.02, mi, 3)
    fx, _, fz = pts[4]
    leaf(bm, fx, fz - L * 0.05, math.radians(-90 - face * 45), L * 0.17, L * 0.07, 0.03, -0.035, mi, 3)
    ex, _, ez = pts[2]
    bead(bm, (ex, -0.09 * L - 0.012, ez + 0.022 * L), L * 0.016, GOLD, 8, 5)


def water_waves(bm, w, z, amp, rows=2):
    for r in range(rows):
        pts = [(-w / 2 + w * i / 24, -0.014 - 0.006 * r, z + 0.045 * r + amp * math.sin(i * math.pi / 3 + r * 1.7))
               for i in range(25)]
        tube(bm, pts, 0.011, 4)


# ------------------------------------------------------------ 浮雕单元：造好 → 按墙的弧和斜度弯上去
def relief_object(F, name, build, R0, R1, z0, z1, kit_coll_mats):
    bm = bmesh.new()
    build(bm)
    for v in bm.verts:
        x, y, z = v.co
        if y < 0:
            y *= 1.75            # 浮雕加深，远看有影子
        R = R0 + (R1 - R0) * max(0.0, min(1.0, z / max(z1 - z0, 1e-3)))
        Rp = R - y
        phi = x / R0
        v.co = (Rp * math.sin(phi), R0 - Rp * math.cos(phi), z)
    me = bpy.data.meshes.new(name)
    for m in kit_coll_mats:
        me.materials.append(m)
    bm.normal_update()
    F.kit._smooth_by_angle(bm, 50)
    mis = [f.material_index for f in bm.faces]
    bm.to_mesh(me)
    bm.free()
    for p, mi in zip(me.polygons, mis):
        p.material_index = mi
    o = F.kit._new_obj(name, me, None, (0, 0, 0), None)
    F.kit.uv_world_box(o)
    F.tg(o, role="wall_mounted")
    return o


def ring_place(F, proto, R, z, angles):
    cx, cy = F.FC.x, F.FC.y
    for i, t in enumerate(angles):
        loc = (cx + R * math.cos(t), cy + R * math.sin(t), z)
        yaw = math.degrees(t) + 90.0
        if i == 0:
            proto.location = loc
            proto.rotation_euler = (0, 0, math.radians(yaw))
        else:
            F.kit.dup(proto, loc, yaw)


def acanthus_ring(F, name, path, n, width, m, rot=0.0):
    """一圈卷叶裹住瓶柱：path=[(r, z)] 从叶根到叶尖。"""
    bm = bmesh.new()
    pts = []
    for i in range(len(path) - 1):
        for s in range(4):
            u = s / 4
            pts.append((path[i][0] * (1 - u) + path[i + 1][0] * u, path[i][1] * (1 - u) + path[i + 1][1] * u))
    pts.append(path[-1])
    N = len(pts)
    for k in range(n):
        a = rot + 2 * math.pi * k / n
        ca, sa = math.cos(a), math.sin(a)
        prev = None
        for i, (r, z) in enumerate(pts):
            t = i / (N - 1)
            w = width * max(0.05, math.sin(math.pi * min(0.12 + 0.86 * t, 1)) ) * (1.28 if i % 3 == 1 else 0.82)
            row = [bm.verts.new((r * ca + s * w / 2 * sa, r * sa - s * w / 2 * ca, z)) for s in (-1, 1)]
            mid = bm.verts.new(((r + 0.035) * ca, (r + 0.035) * sa, z))
            row = (row[0], mid, row[1])
            if prev:
                _face(bm, (prev[0], prev[1], row[1], row[0]))
                _face(bm, (prev[1], prev[2], row[2], row[1]))
            prev = row
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = F.mesh_obj(name, bm, m, 50)
    o.location = (F.FC.x, F.FC.y, 0.0)
    F.tg(o, role="wall_mounted")
    return o


# ------------------------------------------------------------ 水的几何
def drop(bm, p, v, r, stretch=2.0):
    """一颗水珠：沿速度方向拉长的八面体（8 三角）。"""
    p, d = Vector(p), Vector(v)
    d = d.normalized() if d.length > 1e-6 else Vector((0, 0, -1))
    s = d.orthogonal().normalized()
    u = d.cross(s)
    top, bot = bm.verts.new(p + d * r * stretch), bm.verts.new(p - d * r * stretch)
    ring = [bm.verts.new(p + s * r), bm.verts.new(p + u * r), bm.verts.new(p - s * r), bm.verts.new(p - u * r)]
    for k in range(4):
        a, b = ring[k], ring[(k + 1) % 4]
        _face(bm, (a, b, top))
        _face(bm, (b, a, bot))


def ribbon(bm, uvl, pts, widths, thicks, sides=8, vscale=1.0, voff=0.0):
    """扁的水股：沿 pts 扫一个椭圆截面，UV 的 v 沿长度。"""
    P = [Vector(p) for p in pts]
    n = len(P)
    rings, vs = [], []
    acc = voff
    for i in range(n):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        s = t.cross(Vector((0, 0, 1)))
        if s.length < 1e-4:
            s = Vector((1, 0, 0))
        s.normalize()
        u = s.cross(t).normalized()
        if i:
            acc += (P[i] - P[i - 1]).length
        vs.append(acc / vscale)
        rings.append([bm.verts.new(P[i] + s * math.cos(a) * widths[i] + u * math.sin(a) * thicks[i])
                      for a in [2 * math.pi * k / sides for k in range(sides)]])
    for i in range(n - 1):
        for k in range(sides):
            k1 = (k + 1) % sides
            f = _face(bm, (rings[i][k], rings[i][k1], rings[i + 1][k1], rings[i + 1][k]))
            if f:
                uv = [(k / sides, vs[i]), ((k + 1) / sides, vs[i]), ((k + 1) / sides, vs[i + 1]), (k / sides, vs[i + 1])]
                for l, c in zip(f.loops, uv):
                    l[uvl].uv = c


def curtain_seg(bm, uvl, r_top, r_bot, z_top, z_bot, a0, a1, rng, nu=5, nv=7):
    rows = []
    for j in range(nv + 1):
        t = j / nv
        z = z_top + (z_bot - z_top) * t
        r = r_top + (r_bot - r_top) * math.sqrt(t)
        pinch = 1.0 - 0.35 * t          # 越往下越收成股
        am, ha = (a0 + a1) / 2, (a1 - a0) / 2 * pinch
        row = []
        for i in range(nu + 1):
            a = am - ha + 2 * ha * i / nu
            rr = r + rng.uniform(-0.012, 0.012) * (j > 0)
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rows.append(row)
    arc = r_top * (a1 - a0)
    u0 = rng.random()
    for j in range(nv):
        for i in range(nu):
            f = _face(bm, (rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
            if f:
                uu = lambda ii: u0 + arc * ii / nu / 0.9
                for l, c in zip(f.loops, [(uu(i), 1 - j / nv), (uu(i + 1), 1 - j / nv),
                                          (uu(i + 1), 1 - (j + 1) / nv), (uu(i), 1 - (j + 1) / nv)]):
                    l[uvl].uv = c


def disc(F, name, r, m, seg=24):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    c = bm.verts.new((0, 0, 0))
    ring = [bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), 0))
            for k in range(seg)]
    for k in range(seg):
        f = bm.faces.new((c, ring[k], ring[(k + 1) % seg]))
        for l in f.loops:
            l[uvl].uv = (0.5 + l.vert.co.x / (2 * r), 0.5 + l.vert.co.y / (2 * r))
    return raw_obj(F, name, bm, m)


def raw_obj(F, name, bm, m, smooth=True):
    """带自己 UV 的网格（不走世界盒投影）。"""
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = smooth
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    return F.kit._new_obj(name, me, None, (0, 0, 0), None)


def age_gold(me, seed=3):
    """按凹凸给顶点上色（凹处发暗发褐），换旧金料。"""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    zs = [v.co.z for v in bm.verts]
    z0, z1 = min(zs), max(zs)
    rr = random.Random(seed)
    cav = []
    for v in bm.verts:
        nb = [e.other_vert(v).co for e in v.link_edges]
        if not nb:
            cav.append(0.0)
            continue
        avg = sum(nb, Vector()) / len(nb)
        ln = sum((q - v.co).length for q in nb) / len(nb)
        cav.append((avg - v.co).dot(v.normal) / max(ln, 1e-6))
    for _ in range(1):
        cav = [(cav[v.index] * 2 + sum(cav[e.other_vert(v).index] for e in v.link_edges)) / (2 + len(v.link_edges))
               for v in bm.verts]
    bm.free()
    ca = me.color_attributes.new("cav", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(me.vertices):
        k = min(1.0, max(0.0, cav[i] * 4.2 + 0.08))
        low = 0.22 * max(0.0, 1.0 - (v.co.z - z0) / max(z1 - z0, 1e-6) * 1.8)
        sh = 1.0 - 0.72 * k - low - 0.1 * rr.random()
        sh = min(1.0, max(0.18, sh))
        ca.data[i].color = (sh, sh * (0.96 if sh < 0.7 else 1.0), sh * (0.85 if sh < 0.7 else 1.0), 1.0)
    old_mats = len(me.materials)
    me.materials.clear()
    me.materials.append(T.m_gold_old())
    for p in me.polygons:
        p.material_index = 0
    return old_mats


# ============================================================ 主体
def build(F):
    kit, tg, lathe2 = F.kit, F.tg, F.lathe2
    cx, cy = F.FC.x, F.FC.y
    L = (cx, cy, 0.0)
    rng = random.Random(70707)
    mar, moss, gold = T.m_marble(), T.m_mossy(), F.m_gilt()
    F.gilt_material(gold)
    mats = [mar, gold]

    def stone(name, profile, seg, wet=None, label=None, **kw):
        """大理石旋转体；wet=(z0,z1) 这一段朝外的面换成湿石青苔。"""
        o = lathe2(profile, seg, L, mar, name)
        me = o.data
        if wet:
            me.materials.append(moss)
            uvl = me.uv_layers.active
            for p in me.polygons:
                c = p.center
                if wet[0] <= c.z <= wet[1] and Vector((c.x, c.y, 0)).dot(Vector((p.normal.x, p.normal.y, 0))) > 0:
                    p.material_index = 1
                    for li in p.loop_indices:
                        co = me.vertices[me.loops[li].vertex_index].co
                        uvl.data[li].uv = (math.atan2(co.y, co.x) * math.hypot(co.x, co.y) / 1.5,
                                           (co.z - wet[0]) / (wet[1] - wet[0]))
        # 旋转体按圆柱铺贴图，石纹不在每个面上断开
        uvl = me.uv_layers.active
        for p in me.polygons:
            if p.material_index == 0 and abs(p.normal.z) < 0.72:
                angs = [math.atan2(me.vertices[me.loops[li].vertex_index].co.y,
                                   me.vertices[me.loops[li].vertex_index].co.x) for li in p.loop_indices]
                base = angs[0]
                R = max(1.0, round(math.hypot(p.center.x, p.center.y), 0))
                for li, a in zip(p.loop_indices, angs):
                    a = base + (a - base + math.pi) % (2 * math.pi) - math.pi
                    co = me.vertices[me.loops[li].vertex_index].co
                    uvl.data[li].uv = (a * R / 2.0, co.z / 2.0 + math.hypot(co.x, co.y) / 7.0)
            elif p.material_index == 0:
                for li in p.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    uvl.data[li].uv = (co.x / 2.0, co.y / 2.0)
        if label:
            tg(o, label_zh=label, **kw)
        return o

    def gold_line(name, r, z, t=0.022, seg=128):
        o = kit.lathe([(r - 0.004, z - t), (r + t * 0.7, z - t * 0.55), (r + t, z), (r + t * 0.7, z + t * 0.55),
                       (r - 0.004, z + t)], seg, L, None, gold, name)
        tg(o, role="wall_mounted")
        return o

    # ---- 石台（外形尺寸和池沿高度照旧）
    kit.use(kit.collection("FTN_喷泉", F.CODE))
    o = kit.lathe([(0, -0.08), (8.52, -0.08), (8.52, 0.0), (0, 0.0)], 96, L, None, F.m_basin_floor(), "FTN_喷泉_池底")
    tg(o, role="floor", label_zh="喷泉池底")
    wall = [(8.48, 0.0), (8.48, 0.33), (8.42, 0.36), (8.42, 0.41), (8.5, 0.46), (8.62, 0.47), (8.9, 0.47),
            (9.02, 0.45), (9.07, 0.41), (9.04, 0.37), (8.97, 0.35), (8.97, 0.16), (8.99, 0.145), (9.03, 0.13),
            (9.05, 0.08), (9.05, 0.0), (8.48, 0.0)]
    o = stone("FTN_喷泉_外池壁", wall, 128, (-0.01, 0.135), "巴洛克三层大喷泉（拉托娜式）", clickable=True,
              collide=True, x_poi="fountain")
    t1 = [(0, 0.0), (6.28, 0.0), (6.28, 0.14), (6.36, 0.19), (6.36, 0.24), (6.30, 0.27), (6.26, 0.29),
          (6.21, 0.36), (6.17, 0.47), (6.1, 0.6), (6.06, 0.82), (6.10, 0.85), (6.14, 0.87), (6.3, 0.91), (6.3, 0.94),
          (6.42, 1.0), (6.45, 1.045), (6.44, 1.08), (6.36, 1.14), (6.0, 1.15), (5.95, 1.1), (5.95, 0.85), (0, 0.85)]
    stone("FTN_喷泉_第一层台", t1, 144, (0.20, 0.48), "喷泉第一层大理石台", collide=True)
    t2 = [(0, 0.85), (4.47, 0.85), (4.47, 1.0), (4.53, 1.05), (4.53, 1.09), (4.47, 1.11), (4.42, 1.13), (4.36, 1.2),
          (4.31, 1.3), (4.26, 1.45), (4.22, 1.68), (4.3, 1.72), (4.3, 1.74), (4.45, 1.82), (4.56, 1.9), (4.585, 1.94),
          (4.58, 1.97), (4.5, 2.03), (4.16, 2.03), (4.12, 1.98), (4.12, 1.75), (0, 1.75)]
    stone("FTN_喷泉_第二层台", t2, 120, (1.0, 1.31), "喷泉第二层大理石台", collide=True)
    t3 = [(0, 1.75), (2.87, 1.75), (2.87, 1.88), (2.92, 1.93), (2.92, 1.96), (2.82, 2.0), (2.76, 2.08),
          (2.72, 2.18), (2.68, 2.32), (2.65, 2.55), (2.74, 2.59), (2.74, 2.61), (2.86, 2.69), (2.94, 2.76),
          (2.955, 2.79), (2.95, 2.82), (2.86, 2.87), (2.56, 2.87), (2.52, 2.81), (2.52, 2.6), (0, 2.6)]
    stone("FTN_喷泉_第三层台", t3, 104, (1.88, 2.19), "喷泉第三层大理石台", collide=True)
    ped = [(0, 2.6), (1.22, 2.6), (1.22, 2.74), (1.12, 2.8), (1.12, 2.86), (0.95, 2.94), (0.8, 3.06),
           (0.7, 3.25), (0.62, 3.55), (0.6, 3.8), (0.66, 3.92), (0.74, 4.0), (0.62, 4.08), (0.5, 4.18), (0.44, 4.32),
           (0.48, 4.42), (0.58, 4.5), (0.85, 4.6, 0.1), (1.12, 4.72, 0.1), (1.36, 4.86, 0.07), (1.47, 4.95),
           (1.48, 5.0), (1.4, 5.03), (1.32, 5.0), (1.3, 4.88), (0, 4.88)]
    o = lathe2(ped, 96, L, mar, "FTN_喷泉_中心瓶柱和顶盘", flutes=24)
    tg(o, label_zh="喷泉中心瓶柱和顶盘", collide=True)
    base = [(0, 4.88), (0.82, 4.88), (0.84, 5.04), (0.76, 5.1), (0.72, 5.2), (0.46, 5.22), (0.4, 5.3),
            (0.33, 5.38, 0.08), (0.37, 5.42), (0.4, 5.45), (0, 5.45)]
    lathe2(base, 64, L, mar, "FTN_喷泉_雕塑座", flutes=16)

    # ---- 金线：只描檐口
    kit.use(kit.collection("FTN_喷泉_雕饰", "FTN_喷泉"))
    gold_line("FTN_喷泉_金线_外", 9.05, 0.405, 0.016)
    gold_line("FTN_喷泉_金线_一", 6.43, 1.045, 0.022)
    gold_line("FTN_喷泉_金线_二", 4.57, 1.94, 0.02, 112)
    gold_line("FTN_喷泉_金线_三", 2.94, 2.79, 0.018, 96)
    gold_line("FTN_喷泉_金线_顶", 1.47, 4.975, 0.016, 64)

    # ---- 浮雕后面的凹底带（发暗、有水锈），上下各一道细线脚
    shade = T.m_shade()
    for nm, R0, R1, za, zb, seg in (("外", 8.972, 8.972, 0.158, 0.345, 128), ("一", 6.19, 6.07, 0.40, 0.835, 144),
                                    ("二", 4.34, 4.23, 1.185, 1.70, 120), ("三", 2.76, 2.655, 2.075, 2.575, 104)):
        o = kit.lathe([(R0 + 0.004, za), (R1 + 0.004, zb)], seg, L, None, shade, "FTN_喷泉_凹底_%s" % nm)
        uvl = o.data.uv_layers.active
        for p in o.data.polygons:
            angs = [math.atan2(o.data.vertices[o.data.loops[li].vertex_index].co.y,
                               o.data.vertices[o.data.loops[li].vertex_index].co.x) for li in p.loop_indices]
            b0 = angs[0]
            for li, a in zip(p.loop_indices, angs):
                a = b0 + (a - b0 + math.pi) % (2 * math.pi) - math.pi
                o.data.uv_layers.active.data[li].uv = (a * R0 / 1.6,
                    (o.data.vertices[o.data.loops[li].vertex_index].co.z - za) / 1.6)
        tg(o, role="wall_mounted")
        for zz, rr_ in ((za, R0), (zb, R1)):
            r_ = kit.lathe([(rr_ - 0.01, zz - 0.022), (rr_ + 0.035, zz - 0.008), (rr_ + 0.035, zz + 0.008),
                            (rr_ - 0.01, zz + 0.022)], seg, L, None, mar, "FTN_喷泉_凹底线脚_%s" % nm)
            tg(r_, role="wall_mounted")

    def angles(n, a0=0.0):
        return [a0 + 2 * math.pi * k / n for k in range(n)]

    def rel(name, build_fn, R0, R1, z0, z1, n, a0, label=None):
        o = relief_object(F, name, build_fn, R0, R1, z0, z1, mats)
        ring_place(F, o, R0, z0, angles(n, a0))
        if "凸圆饰" in name:
            o.data = o.data.copy()          # 第一块单独成网格，导出时名字和 role 留得住
            tg(o, role="wall_mounted")
        if label:
            tg(o, label_zh=label)
        return o

    # 外池壁：扇贝 和 小花环 轮着来
    rel("FTN_喷泉_扇贝纹", lambda b: shell(b, 0, 0.015, 0.165, 7, 0.06), 8.972, 8.972, 0.15, 0.35, 16, 0.0, "扇贝纹")
    rel("FTN_喷泉_浮雕_外壁花环", lambda b: garland(b, 1.55, 0.175, 0.085, 0.085, random.Random(5), 3),
        8.972, 8.972, 0.155, 0.35, 16, math.pi / 16, "花环浮雕")
    # 第一层：卷叶（两个涡卷对着一朵花）和 大扇贝 轮着来
    def panel_scroll(b):
        r = random.Random(11)
        for s in (-1, 1):
            scroll(b, s * 0.36, 0.20, 0.175, s, r)
        rosette(b, 0, 0.27, 0.105, 8, 0.07, GOLD)
        for k in range(5):
            leaf(b, 0, 0.19, math.radians(-90 + 34 * (k - 2)), 0.16, 0.06, 0.035, -0.008, MAR, 4, 0.7)
    def panel_shell(b):
        shell(b, 0, 0.17, 0.25, 9, 0.085)
        water_waves(b, 0.62, 0.06, 0.018)
    rel("FTN_喷泉_凸圆饰_1", panel_scroll, 6.19, 6.07, 0.40, 0.84, 12, 0.0, "卷叶花饰浮雕")
    rel("FTN_喷泉_浮雕_大扇贝", panel_shell, 6.19, 6.07, 0.40, 0.84, 12, math.pi / 12, "贝壳浮雕")

    def console(b):
        tube(b, [(0.035 * math.cos(a) , -0.04, 0.37 + 0.035 * math.sin(a)) for a in
                 [math.radians(t) for t in range(270, -46, -45)]] +
             [(0.02, -0.045, 0.26), (-0.015, -0.03, 0.13), (0.0, -0.03, 0.06)], 0.022, 6)
        leaf(b, 0, 0.38, math.radians(-90), 0.3, 0.1, 0.075, -0.008, MAR, 5, 0.3)
        bead(b, (0, -0.075, 0.37), 0.022, GOLD)
    rel("FTN_喷泉_浮雕_立柱花托", console, 6.19, 6.07, 0.40, 0.84, 24, math.pi / 24)
    # 第二层：花环 和 海豚 轮着来
    rel("FTN_喷泉_凸圆饰_2", lambda b: garland(b, 1.42, 0.40, 0.17, 0.125, random.Random(8), 5),
        4.34, 4.23, 1.18, 1.70, 8, 0.0, "花环浮雕")

    def panel_dolphin(b):
        dolphin_relief(b, -0.02, 0.15, 0.82, 1)
        water_waves(b, 1.2, 0.07, 0.022)
    rel("FTN_喷泉_浮雕_海豚", panel_dolphin, 4.34, 4.23, 1.18, 1.70, 8, math.pi / 8, "海豚浮雕")

    # 第三层：一对海马 和 扇贝 轮着来
    def panel_seahorse(b):
        for s in (-1, 1):
            seahorse(b, s * 0.30, 0.0, 0.50, -s)
        shell(b, 0, 0.21, 0.11, 7, 0.05)
    rel("FTN_喷泉_凸圆饰_3", panel_seahorse, 2.76, 2.655, 2.07, 2.58, 6, math.radians(15), "海马浮雕")
    rel("FTN_喷泉_浮雕_小花环", lambda b: (garland(b, 0.9, 0.40, 0.15, 0.1, random.Random(9), 3),
                                     shell(b, 0, 0.09, 0.11, 7, 0.045)),
        2.76, 2.655, 2.07, 2.58, 6, math.radians(45), "花环浮雕")
    # 瓶柱和顶盘下面裹卷叶
    acanthus_ring(F, "FTN_喷泉_卷叶_下", [(1.13, 2.84), (0.92, 3.0), (0.72, 3.27), (0.70, 3.44), (0.84, 3.5),
                                    (0.89, 3.43)], 14, 0.34, mar)
    acanthus_ring(F, "FTN_喷泉_卷叶_中", [(0.67, 3.9), (0.76, 3.99), (0.79, 3.93)], 16, 0.2, gold, 0.1)
    acanthus_ring(F, "FTN_喷泉_卷叶_上", [(0.48, 4.2), (0.47, 4.36), (0.62, 4.54), (0.92, 4.65), (1.04, 4.62)],
                  12, 0.34, mar, 0.13)

    # ---- 顶饰：四条镀金海豚托扇贝杯（照旧）
    kit.use(kit.collection("FTN_喷泉_雕塑", "FTN_喷泉"))
    dol = F.dolphin_upright(1.3)
    dol.name = "FTN_喷泉_顶饰金海豚"
    for k in range(4):
        t = math.radians(45 + 90 * k)
        d_ = dol if k == 0 else kit.dup(dol)
        d_.location = (cx + 0.58 * math.cos(t), cy + 0.58 * math.sin(t), 5.19)
        d_.rotation_euler = (0, math.radians(-15), t)
        tg(d_, label_zh="顶饰：四条镀金海豚托起扇贝杯", clickable=True, x_asset="objaverse:" + F.ASSETS["dolphin"][0],
           float_ok=True, x_note="海豚头尖插进雕塑座沿 2 cm，尾巴顶着扇贝杯")
    stem = lathe2([(0, 5.44), (0.09, 5.44), (0.07, 5.6, 0.3), (0.06, 6.0, 0.3), (0.07, 6.3, 0.3), (0.1, 6.38),
                   (0, 6.4)], 24, L, gold, "FTN_喷泉_顶饰金柱", flutes=8)
    cup = lathe2([(0, 6.38), (0.07, 6.38), (0.08, 6.48), (0.13, 6.6, 0.3), (0.22, 6.74, 0.4), (0.31, 6.88, 0.35),
                  (0.33, 6.94), (0.3, 6.97), (0.2, 6.93), (0.0, 6.91)], 48, L, gold, "FTN_喷泉_顶饰扇贝杯", flutes=14)
    for o_ in (stem, cup):
        o_["x_keep_web"] = True
    tg(cup, label_zh="顶饰：镀金扇贝杯（主喷水从这里喷出）")

    # ---- 金青蛙、金乌龟
    frog = F.asset_proto("frog", 0.5, "length", 3000)
    frog.name = "FTN_喷泉_金青蛙"
    turtle = F.asset_proto("turtle", 0.62, "length", 2500)
    turtle.name = "FTN_喷泉_金乌龟"
    for pr in (frog, turtle):
        age_gold(pr.data)
    pad = kit.lathe([(0, 0.0), (0.36, 0.0), (0.36, 0.28), (0.40, 0.31), (0.36, 0.35), (0.31, 0.38), (0, 0.38)], 20,
                    (0, 0, 0), None, mar, "FTN_喷泉_龟墩")
    rings = [(turtle, 12, 7.55, 0.38, 6.72, 0.35, 0.62, 0.0), (frog, 16, 6.17, 1.15, 4.95, 1.05, 0.85, 11.25),
             (turtle, 12, 4.32, 2.03, 3.3, 1.94, 0.62, 15.0), (frog, 8, 2.7, 2.87, 1.85, 2.77, 0.58, 22.5)]
    used = {frog: False, turtle: False}
    jbm = bmesh.new()
    juv = jbm.loops.layers.uv.new("UVMap")
    dbm = bmesh.new()
    splashes = []
    for ri, (proto, n, r, zb, r1, z1, ah, a0) in enumerate(rings):
        dims = Vector(proto.dimensions) / max(proto.scale.x, 1e-6)
        for i in range(n):
            a = math.radians(a0) + 2 * math.pi * i / n
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            yaw = math.degrees(a) + 180.0 + F.RNG.uniform(-6, 6)
            sc = F.RNG.uniform(0.85, 1.2)
            if ri == 0:
                if pad.location.length == 0:
                    pad.location = (x, y, 0.0)
                else:
                    kit.dup(pad, (x, y, 0.0))
            if not used[proto]:
                proto.location = (x, y, zb)
                proto.rotation_euler = (0, 0, math.radians(yaw))
                proto.scale = (sc, sc, sc)
                used[proto] = True
                s_ = proto
            else:
                s_ = kit.dup(proto, (x, y, zb), yaw, sc)
            tg(s_, label_zh="金青蛙" if proto is frog else "金乌龟",
               x_asset="objaverse:" + F.ASSETS["frog" if proto is frog else "turtle"][0])
            Rz = Matrix.Rotation(math.radians(yaw), 3, "Z")
            ml = Vector((dims.x * 0.45, 0, dims.z * (0.7 if proto is frog else 0.45)))
            mouth = Vector((x, y, zb)) + Rz @ (ml * sc)
            to_c = Vector((cx - mouth.x, cy - mouth.y, 0)).normalized()
            dist = (r - r1) * rng.uniform(0.92, 1.08) - ml.x * sc
            p1 = Vector((mouth.x + to_c.x * dist, mouth.y + to_c.y * dist, z1))
            pts = [Vector(p) for p in F.parabola(tuple(mouth), tuple(p1), ah * sc, 16)]
            w = [0.032 + 0.085 * (k / 16) ** 1.3 for k in range(17)]
            th = [0.036 - 0.022 * (k / 16) for k in range(17)]
            ribbon(jbm, juv, pts[:15], w[:15], th[:15], 6, 0.9, rng.random())
            for j in range(52):
                k = rng.randint(4, 15)
                u = rng.random()
                p = pts[k].lerp(pts[k + 1], u)
                v = pts[k + 1] - pts[k]
                sp = 0.02 + 0.085 * (k / 16) ** 2
                drop(dbm, p + Vector((rng.gauss(0, sp), rng.gauss(0, sp), rng.gauss(0, sp * 0.8))), v,
                     rng.uniform(0.009, 0.019), rng.uniform(1.4, 2.8))
            splashes.append((p1, z1))
    jets = []
    jets.append(raw_obj(F, "FTN_喷泉_蛙龟喷水弧", jbm, T.m_jet()))
    jets.append(F.mesh_obj("FTN_喷泉_蛙龟喷水弧_水珠", dbm, T.m_jet(), 60))
    # 落点：一圈往外溅的水冠 + 白沫水纹
    cbm = bmesh.new()
    cuv = cbm.loops.layers.uv.new("UVMap")
    rr = random.Random(7)
    for k in range(11):
        a = 2 * math.pi * k / 11 + rr.uniform(-0.2, 0.2)
        h, rad = rr.uniform(0.07, 0.2), rr.uniform(0.08, 0.2)
        pts = [(rad * t * math.cos(a), rad * t * math.sin(a), 4 * h * t * (1 - t * 0.75)) for t in
               [j / 5 for j in range(6)]]
        ribbon(cbm, cuv, pts, [0.022, 0.02, 0.016, 0.011, 0.007, 0.003], [0.008] * 6, 4, 0.3, rr.random())
        drop(cbm, (rad * 1.2 * math.cos(a), rad * 1.2 * math.sin(a), h * 0.8), (math.cos(a), math.sin(a), 0.3), 0.012)
    crown = raw_obj(F, "FTN_喷泉_落点水花", cbm, T.m_jet())
    ripple = disc(F, "FTN_喷泉_落点涟漪", 0.62, T.m_ripple())
    for i, (p1, z1) in enumerate(splashes):
        if i == 0:
            crown.location = (p1.x, p1.y, z1)
            ripple.location = (p1.x, p1.y, z1 + 0.004)
            jets += [crown, ripple]
        else:
            jets.append(kit.dup(crown, (p1.x, p1.y, z1), rng.uniform(0, 360), rng.uniform(0.8, 1.25)))
            jets.append(kit.dup(ripple, (p1.x, p1.y, z1 + 0.004), rng.uniform(0, 360), rng.uniform(0.75, 1.15)))

    # ---- 水面
    kit.use(kit.collection("FTN_喷泉_水", "FTN_喷泉"))
    wv = F.water_variant(F.M_W_POND)
    fb = kit.lathe([(6.25, 0.0), (8.475, 0.0), (8.475, 0.30), (6.25, 0.30), (6.25, 0.0)], 128, L, None,
                   F.P("#3E7C7C", 0.4), "FTN_喷泉_假池底")
    tg(fb, role="floor", label_zh="喷泉大池假池底（深色石板，水面下 5 cm）", collide=True,
       x_note="可踩面 z 0.30，水面 0.35，积水 0.05")
    o = kit.lathe([(0, 0.29), (8.47, 0.29), (8.47, 0.35), (0, 0.35)], 96, L, None, wv, "FOUNTAIN_BASIN_WATER")
    F.water(o, "喷泉水池（水深 0.35 m）", "fountain_basin")
    for i, (r, z0, z1) in enumerate([(5.94, 0.86, 1.05), (4.11, 1.76, 1.94), (2.51, 2.61, 2.77), (1.29, 4.89, 4.97)]):
        o = kit.lathe([(0, z0), (r, z0), (r, z1), (0, z1)], 64, L, None, wv, "FTN_喷泉_层水_%d" % (i + 1))
        F.water(o, "喷泉第 %d 层溢流水面" % (i + 1), "fountain_tier")
    holder = bpy.data.objects.new("FOUNTAIN_WATER", None)
    kit._coll(None).objects.link(holder)
    holder.location = (cx, cy, 0.0)
    bpy.context.view_layer.update()
    tg(holder, anim="fountain_water", web_role="water", label_zh="喷泉水柱和水帘", x_top_z=10.45, x_tiers=3,
       x_basin_radius=9.0)
    wobj = []
    # ---- 水帘：顶盘一整圈长帘（25 段），下面三层从石台浮雕之间一股股挂下来
    cur = T.m_curtain()
    ws = [rng.choice((rng.uniform(3, 7), rng.uniform(10, 17), rng.uniform(22, 34))) for _ in range(25)]
    gs = [rng.choice((-3.5, -1.5, 0.6, 1.5, 4.0, 9.0, 13.0)) for _ in range(25)]   # 负的=并成一片，大的=断开
    fit = 360.0 / (sum(ws) + sum(gs))
    ang = 0.0
    for k in range(25):
        w = ws[k] * fit
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        r_ = rng.uniform(-0.025, 0.025)
        curtain_seg(bm, uvl, 1.49 + r_ * 0.3, 1.66 + r_ * 2, 5.0, rng.choice((2.78, 2.8, 2.82, 3.05, 3.4)),
                    math.radians(ang), math.radians(ang + w), rng)
        seg = raw_obj(F, "FTN_喷泉_顶盘水膜_%02d" % k, bm, cur)
        seg.location = L
        wobj.append(seg)
        ang += (ws[k] + gs[k]) * fit
    zbm = bmesh.new()                         # 水帘落到下面溅起的一圈白沫珠
    for k in range(1100):
        a = rng.uniform(0, 2 * math.pi)
        rad = 1.68 + rng.gauss(0, 0.11)
        up_ = abs(rng.gauss(0, 0.09))
        drop(zbm, (rad * math.cos(a), rad * math.sin(a), 2.79 + up_),
             (math.cos(a) * 0.4, math.sin(a) * 0.4, 1.0), 0.004 + 0.02 * rng.random() ** 3, 1.0)
    z_ = F.mesh_obj("FTN_喷泉_顶盘滴水", zbm, F.m_foam(), 60)
    z_.location = L
    wobj.append(z_)

    def tier_curtains(name, n, a0, r_top, r_bot, z_top, z_bot, width, rip_r):
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        for i in range(n):
            a = a0 + 2 * math.pi * i / n
            ha = width / 2 / r_top
            curtain_seg(bm, uvl, r_top, r_bot, z_top, z_bot, a - ha, a + ha, rng, 3, 6)
        o = raw_obj(F, name, bm, cur)
        o.location = L
        wobj.append(o)
        d = disc(F, name + "_涟漪", rip_r, T.m_ripple(), 16)
        for i in range(n):
            a = a0 + 2 * math.pi * i / n
            loc = (cx + r_bot * math.cos(a), cy + r_bot * math.sin(a), z_bot + 0.006)
            if i == 0:
                d.location = loc
                wobj.append(d)
            else:
                wobj.append(kit.dup(d, loc, rng.uniform(0, 360), rng.uniform(0.85, 1.2)))
    tier_curtains("FTN_喷泉_水帘_一", 24, math.pi / 24, 6.47, 6.62, 1.085, 0.35, 0.30, 0.36)
    tier_curtains("FTN_喷泉_水帘_二", 16, math.pi / 16, 4.61, 4.76, 1.965, 1.05, 0.30, 0.32)
    tier_curtains("FTN_喷泉_水帘_三", 12, 0.0, 2.985, 3.12, 2.82, 1.94, 0.28, 0.3)
    foam = lathe2([(1.52, 2.772), (1.60, 2.82, 0.12), (1.68, 2.85, 0.16), (1.78, 2.8, 0.1), (1.86, 2.773),
                   (1.52, 2.772)], 96, L, F.m_foam(), "FTN_喷泉_顶盘落水白沫", flutes=48)
    wobj.append(foam)
    # ---- 中央主喷水（改动：只有这一根可到 z 11.0）：下粗上细一节节，顶上散开成伞状水花落回顶盆
    z0, H = 6.93, 3.25

    apex = Vector((0, 0, z0 + H))
    # 中央水柱 = 十几股细水线往上、越高越散（不再是一根实心管子）
    jbm = bmesh.new()
    juv = jbm.loops.layers.uv.new("UVMap")
    for k in range(18):
        a = rng.uniform(0, 2 * math.pi)
        r0, spread = rng.uniform(0.0, 0.05), rng.uniform(0.02, 0.17)
        hh = H * rng.uniform(0.62, 1.0)
        pts, w = [], []
        for j in range(12):
            t = j / 11
            rad = r0 + spread * t * t
            pts.append((rad * math.cos(a) + rng.uniform(-0.014, 0.014), rad * math.sin(a) + rng.uniform(-0.014, 0.014),
                        z0 + hh * t))
            w.append(max(0.004, 0.024 * (1 - 0.7 * t)) * rng.uniform(0.6, 1.4))
        ribbon(jbm, juv, pts, w, w, 5, 1.2, rng.random())
    o = raw_obj(F, "FTN_喷泉_中央主喷水", jbm, T.m_jet())
    o.location = L
    o["x_keep_web"] = True
    wobj.append(o)

    def cloud(name, n, tpow, rad0, rad1, r0, r1, m):
        """一团碎水：tpow>1 底下密；半径从 rad0 散到 rad1，水滴从 r1 变小到 r0。"""
        bm = bmesh.new()
        for k in range(n):
            t = rng.random() ** tpow
            rad = abs(rng.gauss(0, rad0 + (rad1 - rad0) * t * t))
            a = rng.uniform(0, 2 * math.pi)
            drop(bm, (rad * math.cos(a), rad * math.sin(a), z0 + H * t + rng.uniform(-0.08, 0.2)),
                 (rad * math.cos(a), rad * math.sin(a), 1.0 - 1.6 * t * rng.random()),
                 r0 * 0.7 + (r1 - r0) * rng.random() ** 2.6 * (1.0 - 0.6 * t), rng.uniform(0.8, 1.1))
        o = F.mesh_obj(name, bm, m, 60)
        o.location = L
        wobj.append(o)
        return o
    cloud("FTN_喷泉_中央主喷水芯", 2600, 1.9, 0.028, 0.09, 0.007, 0.022, F.m_foam())     # 底下密的白沫
    cloud("FTN_喷泉_主喷水落珠_水花团", 3200, 0.75, 0.07, 0.42, 0.003, 0.013, F.m_foam())  # 往上散的细水花
    mbm = bmesh.new()                         # 水雾：一团团柔边的薄片交叉着
    muv = mbm.loops.layers.uv.new("UVMap")
    for k in range(46):
        t = 0.08 + 0.95 * (k / 45)
        rad = abs(rng.gauss(0, 0.03 + 0.2 * t * t))
        a = rng.uniform(0, 2 * math.pi)
        c = Vector((rad * math.cos(a), rad * math.sin(a), z0 + H * t))
        sz = 0.11 + 0.3 * t * t + rng.uniform(0, 0.06)
        yaw = rng.uniform(0, math.pi)
        for q in (yaw, yaw + math.pi / 2):
            d = Vector((math.cos(q), math.sin(q), 0)) * sz
            up = Vector((0, 0, sz * 1.25))
            f = mbm.faces.new([mbm.verts.new(c + v) for v in (-d - up, d - up, d + up, -d + up)])
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[muv].uv = uv
    core = bpy.data.objects["FTN_喷泉_中央主喷水芯"]
    cm = core.data.materials[0].copy()
    cm.name = "FTN_主水柱芯"
    core.data.materials[0] = cm
    o = raw_obj(F, "FTN_喷泉_顶雾", mbm, T.m_mist(), False)
    o.location = L
    o["x_keep_web"] = True
    o.visible_shadow = False
    wobj.append(o)
    ebm = bmesh.new()                         # 落水边上化开的细雾
    euv = ebm.loops.layers.uv.new("UVMap")
    for k in range(44):
        a = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.35, 1.25)
        c = Vector((rad * math.cos(a), rad * math.sin(a), apex.z - 0.25 - 2.6 * (rad / 1.3) ** 2 + rng.uniform(-0.35, 0.35)))
        sz = rng.uniform(0.1, 0.24)
        d = Vector((-math.sin(a), math.cos(a), 0)) * sz
        up = Vector((0, 0, sz))
        f = ebm.faces.new([ebm.verts.new(c + v_) for v_ in (-d - up, d - up, d + up, -d + up)])
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[euv].uv = uv
    o = raw_obj(F, "FTN_喷泉_顶雾_边", ebm, T.m_mist(), False)
    o.location = L
    o["x_keep_web"] = True
    o.visible_shadow = False
    wobj.append(o)
    sbm = bmesh.new()
    suv = sbm.loops.layers.uv.new("UVMap")
    for k in range(26):                       # 顶上细细地往外翻下来
        a = 2 * math.pi * k / 26 + rng.uniform(-0.12, 0.12)
        vh, vz = rng.uniform(0.35, 1.05), rng.uniform(0.5, 1.6)
        pts = []
        for j in range(9):
            tt = j * 0.062
            pts.append(apex + Vector((vh * math.cos(a) * tt, vh * math.sin(a) * tt, vz * tt - 4.9 * tt * tt)))
        ribbon(sbm, suv, pts, [0.006 + 0.0022 * j for j in range(7)] + [0.015, 0.006], [0.005] * 9, 4, 0.5,
               rng.random())
    wobj.append(raw_obj(F, "FTN_喷泉_主喷水伞花", sbm, T.m_jet()))
    wobj[-1].location = L
    wobj[-1]["x_keep_web"] = True
    dbm = bmesh.new()
    for k in range(2100):                     # 水珠按抛物线往下掉（小而多）
        a = rng.uniform(0, 2 * math.pi)
        vh, vz = rng.uniform(0.06, 1.2), rng.uniform(-0.3, 1.7)
        tfall = (vz + math.sqrt(vz * vz + 4 * 4.9 * (apex.z - 5.05))) / 9.8
        tt = rng.random() ** 1.1 * tfall
        pp = apex + Vector((vh * math.cos(a) * tt, vh * math.sin(a) * tt, vz * tt - 4.9 * tt * tt))
        v = Vector((vh * math.cos(a), vh * math.sin(a), vz - 9.8 * tt))
        drop(dbm, pp, v, 0.0022 + 0.0095 * rng.random() ** 2.6, 0.9 + 0.035 * v.length)
    spray = F.mesh_obj("FTN_喷泉_主喷水落珠", dbm, F.m_foam(), 60)
    spray.location = L
    wobj.append(spray)
    sp_ring = lathe2([(0.42, 4.972), (0.6, 5.01, 0.14), (0.85, 5.05, 0.18), (1.1, 5.01, 0.12), (1.27, 4.975),
                      (0.42, 4.972)], 64, L, F.m_foam(), "FTN_喷泉_顶盆落水白沫", flutes=30)
    wobj.append(sp_ring)
    hbm = bmesh.new()                         # 海豚吐水
    huv = hbm.loops.layers.uv.new("UVMap")
    for k in range(4):
        t = math.radians(45 + 90 * k)
        p0 = (0.66 * math.cos(t), 0.66 * math.sin(t), 5.26)
        p1 = (1.16 * math.cos(t), 1.16 * math.sin(t), 4.975)
        ribbon(hbm, huv, F.parabola(p0, p1, 0.14, 9), [0.016 + 0.004 * j for j in range(10)], [0.012] * 10, 6, 0.4, 0.2 * k)
    ho = raw_obj(F, "FTN_喷泉_海豚吐水", hbm, T.m_jet())
    ho.location = L
    wobj.append(ho)
    bpy.context.view_layer.update()
    for o in wobj + jets:
        mw = o.matrix_world.copy()
        o.parent = holder
        o.matrix_parent_inverse = holder.matrix_world.inverted()
        o.matrix_world = mw
        tg(o, role="water", web_role="water", anim="fountain_water")
        o.visible_shadow = False
    # ---- 夜景灯（照旧）
    kit.use(kit.collection("FTN_喷泉_灯", "FTN_喷泉"))
    housing = kit.lathe([(0, 0), (0.12, 0), (0.12, 0.06), (0.09, 0.08), (0, 0.08)], 16, (0, 0, 0), None,
                        F.P("#8C6A3C", 0.35, metallic=1.0), "FTN_喷泉_水下灯座")
    for i in range(8):
        a = 2 * math.pi * (i + 0.5) / 8
        x, y = cx + 7.6 * math.cos(a), cy + 7.6 * math.sin(a)
        if i == 0:
            housing.location = (x, y, 0.30)
        else:
            kit.dup(housing, (x, y, 0.30))
        F.nlight("spot", (x, y, 0.33), 600, 3000, target=(cx, cy, 4.5), name="FTN_喷泉_池底射灯_%d" % i, spot=62)
    for i in range(4):
        a = 2 * math.pi * (i + 0.25) / 4
        x, y = cx + 3.5 * math.cos(a), cy + 3.5 * math.sin(a)
        kit.dup(housing, (x, y, 1.75))
        F.nlight("spot", (x, y, 1.84), 300, 3000, target=(cx, cy, 7.0), name="FTN_喷泉_顶部射灯_%d" % i, spot=32)
    kit.use(kit.collection("FTN_喷泉", F.CODE))
    paving(F)
    kit.use(kit.collection(F.CODE))


def paving(F):
    """喷泉外圈石铺地：从外池壁脚下铺到半径 11.2 米（前院碎石底内沿 11.0，压进去 0.2 米、低 5 毫米）。"""
    cx, cy = F.FC.x, F.FC.y
    n, r0, r1, z, rep = 192, 8.95, 11.2, 0.007, 12
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    ang = [2 * math.pi * k / n for k in range(n)]
    ri = [bm.verts.new((r0 * math.cos(a), r0 * math.sin(a), z)) for a in ang]
    ro = [bm.verts.new((r1 * math.cos(a), r1 * math.sin(a), z)) for a in ang]
    for k in range(n):
        k2 = (k + 1) % n
        f = bm.faces.new((ri[k], ro[k], ro[k2], ri[k2]))
        u0, u1 = k * rep / n, (k + 1) * rep / n
        for lp, uv in zip(f.loops, ((u0, 0.0), (u0, 1.0), (u1, 1.0), (u1, 0.0))):
            lp[uvl].uv = uv
    o = raw_obj(F, "FTN_喷泉_环形石铺地", bm, T.m_paving(), smooth=False)
    o.location = (cx, cy, 0.0)
    F.tg(o, role="floor", collide=True, label_zh="喷泉外圈石铺地", x_keep_web=True)
    return o

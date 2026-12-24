# -*- coding: utf-8 -*-
"""F1B_game.py —— 打闹区给多人游戏用的部分（第 5 版 v4）：
两队软垫场、枕头、池边能抱的球、软积木、毛毛虫钻洞、游戏属性。
规矩：会被拿起来的件各有各的网格（不共用），原点在自己底部正中（第 6 版接口约定第四节）。"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import kit
import F1B_kit as K
import F1B_tex

F = 0.15
R = "F1_PLAY"
ARENA = (-15.7, -9.1, 4.75, 10.95)      # 软垫空场外沿：6.6 x 6.2 米
LANE = 0.25                             # 空场一圈的软垫跑道
TOP = F + 0.06                          # 空场垫面
MOBILE = {}                             # 物体名 -> 手机档用的低面网格
INFO = {}
S = 512


# ------------------------------------------------------------------ 贴图和材质
def _grid():
    Y, X = np.mgrid[0:S, 0:S].astype(np.float32)
    d = np.minimum(np.minimum(X, S - 1 - X), np.minimum(Y, S - 1 - Y))
    return X, Y, d


def leather_tex(name, hexc, seed, d=None, prints=False, stitch=19):
    """软包皮面：颗粒、缝线、缝里积灰、磨痕；prints=True 加小脚印。"""
    X, Y, dd = _grid()
    d = dd if d is None else d
    img = np.ones((S, S, 3), np.float32) * K.hx(hexc)[None, None, :]
    img *= (0.9 + 0.2 * K.fbm(S, S, 4, seed, 2))[..., None]
    img *= (0.93 + 0.14 * K.fbm(S, S, 90, seed + 1, 3))[..., None]
    dust = np.clip(1 - d / 28.0, 0, 1) * (0.4 + 0.6 * K.fbm(S, S, 14, seed + 2, 2))
    img *= (1 - 0.32 * dust)[..., None]
    on = (np.abs(d - stitch) < 1.6) & ((((X + Y) // 12).astype(np.int32) % 2) == 0)
    img = np.where(on[..., None], np.clip(img * 1.25 + 0.07, 0, 1), img)
    img *= (1 - 0.13 * np.exp(-((d - stitch) / 6.0) ** 2) * (~on))[..., None]
    rng = np.random.default_rng(seed)
    for _ in range(9):
        x0, y0 = rng.uniform(40, S - 40, 2)
        a, ln = rng.uniform(0, 6.28), rng.uniform(14, 55)
        dx, dy = math.cos(a) * ln, math.sin(a) * ln
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / (ln * ln), 0, 1)
        dist = np.hypot(X - x0 - t * dx, Y - y0 - t * dy)
        img += (0.06 * np.exp(-(dist / 1.4) ** 2))[..., None]
    if prints:
        for k in range(3):
            cx, cy = rng.uniform(90, S - 90, 2)
            a = rng.uniform(0, 6.28)
            c, s = math.cos(a), math.sin(a)
            u = (X - cx) * c + (Y - cy) * s
            v = -(X - cx) * s + (Y - cy) * c
            sole = ((u - 10) / 28.0) ** 2 + (v / 18.0) ** 2 < 1
            heel = ((u + 33) / 13.0) ** 2 + (v / 14.0) ** 2 < 1
            pr = (sole | heel) & (K.fbm(S, S, 5, seed + 10 + k, 2) > 0.44)
            img *= (1 - 0.12 * pr)[..., None]
    return K.save_img(name, np.clip(img, 0, 1), "JPEG", 88)


def leather_normal(stitch=19):
    X, Y, d = _grid()
    on = (np.abs(d - stitch) < 1.6) & ((((X + Y) // 12).astype(np.int32) % 2) == 0)
    h = (-0.9 * np.exp(-((d - stitch) / 3.5) ** 2) + 0.6 * on + 0.45 * (K.fbm(S, S, 5, 77, 3) - 0.5)
         - 1.4 * np.clip(1 - d / 18.0, 0, 1) ** 2)
    return F1B_tex._normal("场垫_法线", h.astype(np.float32), 1.6)


def add_normal(m, path, strength=1.0):
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b.inputs["Normal"].is_linked:
        return m
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    tx.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = strength
    nt.links.new(tx.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def leather(name, hexc, seed, **kw):
    m = bpy.data.materials.get("F1B_软块皮_" + name)
    if m is not None:
        return m
    m = K.img_mat("F1B_软块皮_" + name, leather_tex("皮_" + name, hexc, seed, **kw), rough=0.72)
    return add_normal(m, leather_normal())


PILLOWS = (("条纹", "#F4F0E6", "#3E6FA8"), ("圆点", "#E8836B", "#FFF3DE"), ("格子", "#E9B949", "#FFF4D0"),
           ("星星", "#8FB79A", "#FFFFF4"), ("彩条", "#FBF3E2", "#D9605A"), ("月牙", "#3F5C8C", "#FFE9A8"))


def pillow_mats():
    X, Y, d = _grid()
    weave = 0.5 * (np.sin(X * 1.1) * np.sin(Y * 1.1)) + 0.5 * (np.sin((X + Y) * 0.55) * 0.3)
    stitch_on = (np.abs(d - 34) < 1.4) & ((((X + Y) // 9).astype(np.int32) % 2) == 0)
    h = (0.45 * weave + 0.7 * (K.fbm(S, S, 70, 5, 3) - 0.5) * 4 - 0.8 * stitch_on
         + 1.2 * np.clip(1 - np.abs(d - 18) / 8.0, 0, 1)).astype(np.float32)
    npath = F1B_tex._normal("枕套_法线", h, 0.9)
    out = []
    for i, (nm, base, pat) in enumerate(PILLOWS):
        img = np.ones((S, S, 3), np.float32) * K.hx(base)[None, None, :]
        pc = K.hx(pat)[None, None, :]
        if nm == "条纹":
            mask = ((X // 26) % 3) == 0
        elif nm == "圆点":
            gx, gy = (X + ((Y // 72) % 2) * 36) % 72 - 36, Y % 72 - 36
            mask = gx * gx + gy * gy < 130
        elif nm == "格子":
            mask = None
            a = (((X // 40) % 2) + ((Y // 40) % 2)) / 2.0
            img = img * (1 - 0.75 * a[..., None]) + pc * 0.75 * a[..., None]
        elif nm == "星星":
            gx, gy = (X + ((Y // 96) % 2) * 48) % 96 - 48, Y % 96 - 48
            ang = np.arctan2(gy, gx)
            mask = np.hypot(gx, gy) < 11 + 8 * np.abs(np.cos(2.5 * (ang + 1.5708)))
        elif nm == "彩条":
            mask = None
            for k, c in enumerate(("#D9605A", "#E9A23B", "#7DB36A", "#5C93C4")):
                band = (((Y + 30 * k) % 160) < 14)[..., None]
                img = np.where(band, K.hx(c)[None, None, :], img)
        else:
            gx, gy = (X + ((Y // 110) % 2) * 55) % 110 - 55, Y % 110 - 55
            mask = (gx * gx + gy * gy < 260) & ((gx - 9) ** 2 + (gy + 6) ** 2 > 230)
        if mask is not None:
            img = np.where(mask[..., None], pc, img)
        img = img * (0.93 + 0.09 * weave + 0.14 * (K.fbm(S, S, 120, 30 + i, 3) - 0.5))[..., None]
        pipe = (d < 14)[..., None]
        img = np.where(pipe, img * 0.45 + pc * 0.35, img)
        img = np.where(stitch_on[..., None], np.clip(img * 0.72, 0, 1), img)
        img *= (1 - 0.1 * np.clip(1 - np.abs(d - 18) / 9.0, 0, 1))[..., None]
        m = K.img_mat("F1B_枕套布_" + nm, K.save_img("枕套_" + nm, np.clip(img, 0, 1).astype(np.float32), "JPEG", 88),
                      rough=0.93, spec=0.15)
        out.append(add_normal(m, npath, 0.8))
    return out


# ------------------------------------------------------------------ 建物体
def _obj(name, me, loc, rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = tuple(math.radians(a) for a in rot)
    K.coll().objects.link(o)
    return o


def _finish_bm(name, bm, m, smooth=True):
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    return me


def _uv_dominant(bm):
    """每面按最大法线轴投影，UV 归到 0..1（一面一圈缝线）。"""
    bm.normal_update()
    mn = [min(v.co[i] for v in bm.verts) for i in range(3)]
    mx = [max(v.co[i] for v in bm.verts) for i in range(3)]
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = ((1, 2), (0, 2), (0, 1))[ax]
        for lp in f.loops:
            p = lp.vert.co
            lp[uvl].uv = ((p[a] - mn[a]) / max(1e-6, mx[a] - mn[a]), (p[b] - mn[b]) / max(1e-6, mx[b] - mn[b]))


def prism_mesh(name, pts, depth, axis, r, seg, m):
    """多边形拉伸再倒圆角。axis='y'：pts 是 (x,z)，沿 y 拉；axis='z'：pts 是 (x,y)，沿 z 拉。
    出来的网格原点在底部正中。"""
    bm = bmesh.new()
    if axis == "y":
        vs = [bm.verts.new((x, -depth / 2, z)) for x, z in pts]
        d = Vector((0, depth, 0))
    else:
        vs = [bm.verts.new((x, y, 0.0)) for x, y in pts]
        d = Vector((0, 0, depth))
    face = bm.faces.new(vs)
    ret = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)], vec=d)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(30)]
    bmesh.ops.bevel(bm, geom=sharp + list({v for e in sharp for v in e.verts}), offset=r, segments=seg,
                    affect="EDGES", profile=0.5, clamp_overlap=True)
    mn = [min(v.co[i] for v in bm.verts) for i in range(3)]
    mx = [max(v.co[i] for v in bm.verts) for i in range(3)]
    bmesh.ops.translate(bm, verts=bm.verts, vec=(-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))
    _uv_dominant(bm)
    return _finish_bm(name, bm, m)


def soft_piece(h, name, label, pts, depth, axis, loc, m, yaw=0.0, r=0.04, **kw):
    """一块能抱能垒的软积木（手机档另备低面网格）。"""
    me = prism_mesh(name, pts, depth, axis, r, 2, m)
    o = _obj(name, me, loc, (0, 0, yaw))
    wn = o.modifiers.new("加权法线", "WEIGHTED_NORMAL")
    wn.keep_sharp = False
    low = prism_mesh(name + "_低", pts, depth, axis, r, 1, m)
    low.use_fake_user = True
    MOBILE[o.name] = low
    h.tg(o, R, label, x_grab=True, x_nodec=True, float_ok=True, collide=True, **kw)
    return o


def rect(w, h_):
    return [(-w / 2, 0), (w / 2, 0), (w / 2, h_), (-w / 2, h_)]


def square(w, d):
    return [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]


def circle2(r, n):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


# ------------------------------------------------------------------ 两队软垫场
def arena(h):
    x0, x1, y0, y1 = ARENA[0] + LANE, ARENA[1] - LANE, ARENA[2] + LANE, ARENA[3] - LANE
    nx, ny = 6, 6
    w, d = (x1 - x0) / nx, (y1 - y0) / ny
    tones = (("红深", "#CF6252"), ("红浅", "#E9AC8E"), ("蓝深", "#4F7FAE"), ("蓝浅", "#9DBFD6"))
    mats = [leather("场" + n, c, 60 + i, prints=True) for i, (n, c) in enumerate(tones)]
    acc = [([], [], []) for _ in tones]
    b = 0.022
    for i in range(nx):
        for j in range(ny):
            k = (0 if i < nx // 2 else 2) + (i + j) % 2
            vs, fs, uvs = acc[k]
            a0, a1 = x0 + i * w + 0.004, x0 + (i + 1) * w - 0.004
            c0, c1 = y0 + j * d + 0.004, y0 + (j + 1) * d - 0.004
            base = len(vs)
            ring = [(a0, c0), (a1, c0), (a1, c1), (a0, c1)]
            inner = [(a0 + b, c0 + b), (a1 - b, c0 + b), (a1 - b, c1 - b), (a0 + b, c1 - b)]
            vs += [(x, y, TOP) for x, y in inner] + [(x, y, TOP - b) for x, y in ring] + [(x, y, F) for x, y in ring]
            faces = [(0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3),
                     (8, 9, 5, 4), (9, 10, 6, 5), (10, 11, 7, 6), (11, 8, 4, 7)]
            rot = (i * 2 + j * 3) % 4
            for fc in faces:
                uv = []
                for vi in fc:
                    x, y, _ = vs[base + vi]
                    u, v = (x - a0) / (a1 - a0), (y - c0) / (c1 - c0)
                    for _r in range(rot):
                        u, v = v, 1 - u
                    uv.append((u, v))
                fs.append(tuple(base + vi for vi in fc))
                uvs.append(uv)
    for k, (vs, fs, uvs) in enumerate(acc):
        team = "红队" if k < 2 else "蓝队"
        o = K.mesh("F1B_场垫_" + tones[k][0], vs, fs, mats[k], uvs=uvs)
        h.tg(o, R, "软垫场·" + team + "半场", role="floor", collide=True, x_bounce=True)
    mid, cy = (x0 + x1) / 2, (y0 + y1) / 2
    # 中线和中场圆垫
    ln = K.mesh("F1B_场中线", [(mid - 0.05, y0, TOP + 0.0015), (mid + 0.05, y0, TOP + 0.0015),
                             (mid + 0.05, y1, TOP + 0.0015), (mid - 0.05, y1, TOP + 0.0015)], [(0, 1, 2, 3)],
                K.flat_mat("F1B_场线米白", "#F6F0DE", 0.7))
    h.tg(ln, R, role="floor", float_ok=True)
    X, Y, _ = _grid()
    dc = (S / 2 - 1) - np.hypot(X - S / 2, Y - S / 2)
    cm = leather("中场黄", "#EBC04F", 71, d=np.clip(dc, 0, None), prints=True)
    rr, n = 0.75, 40
    vs = [(mid, cy, TOP + 0.014)]
    for r_, z in ((rr - 0.04, TOP + 0.014), (rr, TOP + 0.002)):
        vs += [(mid + r_ * math.cos(2 * math.pi * i / n), cy + r_ * math.sin(2 * math.pi * i / n), z) for i in range(n)]
    fs = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    fs += [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
    uvs = [[((vs[v][0] - mid) / (2 * rr) + 0.5, (vs[v][1] - cy) / (2 * rr) + 0.5) for v in f] for f in fs]
    o = K.mesh("F1B_中场圆垫", vs, fs, cm, uvs=uvs)
    h.tg(o, R, "中场圆垫", role="floor", x_bounce=True, float_ok=True)
    # 两队队徽：红队星星，蓝队月牙
    cream = K.flat_mat("F1B_场线米白", "#F6F0DE", 0.7)
    sx, mx = x0 + w * 0.9, x1 - w * 0.9
    star = [(sx + (0.34 if k % 2 == 0 else 0.15) * math.cos(math.pi / 2 + k * math.pi / 5),
             cy + (0.34 if k % 2 == 0 else 0.15) * math.sin(math.pi / 2 + k * math.pi / 5), TOP + 0.0018) for k in range(10)]
    h.tg(K.mesh("F1B_队徽_红星", star, [tuple(range(10))], cream), R, role="floor", float_ok=True)
    moon = [(mx + 0.32 * math.cos(math.radians(a)), cy + 0.32 * math.sin(math.radians(a)), TOP + 0.0018)
            for a in range(50, 311, 20)]
    moon += [(mx + 0.13 + 0.26 * math.cos(math.radians(a)), cy + 0.26 * math.sin(math.radians(a)), TOP + 0.0018)
             for a in range(250, 109, -20)]
    h.tg(K.mesh("F1B_队徽_蓝月", moon, [tuple(range(len(moon)))], cream), R, role="floor", float_ok=True)
    INFO.update(arena_x=[ARENA[0], ARENA[1]], arena_y=[ARENA[2], ARENA[3]],
                arena_size=[round(ARENA[1] - ARENA[0], 2), round(ARENA[3] - ARENA[2], 2)], arena_top=round(TOP - F, 3))


# ------------------------------------------------------------------ 枕头
def pillow_mesh(name, w, d, t, n, seed, m):
    """鼓鼓的枕头：四角尖、边往里收、角上有褶、中间压过一下、一圈缝边。原点在底部正中。"""
    rng = random.Random(seed)
    dx, dy = rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35)
    dent = rng.uniform(0.012, 0.022)

    def co(i, j, side):
        u, v = -1 + 2 * i / n, -1 + 2 * j / n
        x = w / 2 * u * (1 - 0.085 * (1 - v * v))
        y = d / 2 * v * (1 - 0.085 * (1 - u * u))
        b = max(0.0, (1 - u * u) * (1 - v * v))
        z = (t / 2) * b ** 0.4
        r, a = math.hypot(u, v), math.atan2(v, u)
        z += 0.009 * math.sin(a * 13 + seed) * max(0.0, r - 0.45) * min(1.0, b * 3.0)
        z += 0.006 * math.sin(3.1 * u + seed) * math.sin(2.7 * v + 2 * seed) * min(1.0, b * 2.0)
        if side > 0:
            z -= dent * math.exp(-((u - dx) ** 2 + (v - dy) ** 2) * 4.5) * min(1.0, b * 2.0)
        return (x, y, z if side > 0 else -z * 0.8)

    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    V = {}

    def vert(i, j, side):
        edge = i in (0, n) or j in (0, n)
        key = (i, j, 0 if edge else side)
        if key not in V:
            V[key] = bm.verts.new(co(i, j, side))
        return V[key]

    def quad(vs, uvs):
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv

    def uv(i, j):
        return (0.06 + 0.88 * i / n, 0.06 + 0.88 * j / n)
    for i in range(n):
        for j in range(n):
            c = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            quad([vert(a, b_, 1) for a, b_ in c], [uv(a, b_) for a, b_ in c])
            quad([vert(a, b_, -1) for a, b_ in reversed(c)], [uv(a, b_) for a, b_ in reversed(c)])
    loop = [(i, 0) for i in range(n)] + [(n, j) for j in range(n)] + [(i, n) for i in range(n, 0, -1)] + \
           [(0, j) for j in range(n, 0, -1)]
    outer = []
    for (i, j) in loop:
        p = vert(i, j, 1).co
        lip = 0.022 if (i in (0, n) and j in (0, n)) else 0.011
        le = math.hypot(p.x, p.y) or 1.0
        outer.append(bm.verts.new((p.x + p.x / le * lip, p.y + p.y / le * lip, p.z)))
    for k, (i, j) in enumerate(loop):
        k2 = (k + 1) % len(loop)
        i2, j2 = loop[k2]
        u0, u1 = k / len(loop), (k + 1) / len(loop)
        quad([vert(i, j, 1), outer[k], outer[k2], vert(i2, j2, 1)], [(u0, 0.03), (u0, 0.0), (u1, 0.0), (u1, 0.03)])
    zmin = min(v.co.z for v in bm.verts)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -zmin))
    return _finish_bm(name, bm, m)


def pillows(h):
    mats = pillow_mats()
    red = leather("台红", "#C9584A", 81)
    blue = leather("台蓝", "#4674A3", 82)
    rng = random.Random(31)
    bx = {"红": -16.12, "蓝": -8.77}
    num = 0
    hi_max = 0
    lo_max = 0
    for team, m in (("红", red), ("蓝", blue)):
        x = bx[team]
        base = prism_mesh("F1B_枕头台_" + team, square(0.56, 3.7), 0.045, "z", 0.018, 2, m)
        o = _obj("F1B_枕头台_" + team, base, (x, 7.4, F))
        h.tg(o, R, ("红队" if team == "红" else "蓝队") + "枕头台", collide=True, x_bounce=True, float_ok=True)
        spots = [(x, 5.95 + 0.58 * k, F + 0.046) for k in range(6)] + [(x, 6.24 + 0.58 * k + (0.58 if k > 1 else 0),
                                                                        F + 0.21) for k in range(4)]
        for k, (px, py, pz) in enumerate(spots):
            num += 1
            is_sq = (k + (team == "蓝")) % 2 == 0
            w, d, t = (0.43, 0.43, 0.17) if is_sq else (0.36, 0.50, 0.15)
            mm = mats[(num * 5 + (team == "蓝")) % len(mats)]
            me = pillow_mesh("F1B_枕头_%02d" % num, w, d, t, 10, num * 7 + 3, mm)
            po = _obj("F1B_枕头_%02d" % num, me, (px + rng.uniform(-0.02, 0.02), py, pz),
                      (rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(-12, 12)))
            low = pillow_mesh("F1B_枕头_%02d_低" % num, w, d, t, 5, num * 7 + 3, mm)
            low.use_fake_user = True
            MOBILE[po.name] = low
            h.tg(po, R, "枕头", x_grab=True, x_nodec=True, float_ok=True)
            hi_max = max(hi_max, sum(len(p.vertices) - 2 for p in me.polygons))
            lo_max = max(lo_max, sum(len(p.vertices) - 2 for p in low.polygons))
    INFO.update(pillows=num, pillow_tris_web=hi_max, pillow_tris_mobile=lo_max)


# ------------------------------------------------------------------ 池边的球
def ball_mesh(name, r, sub, m):
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, calc_uvs=True)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, r))
    return _finish_bm(name, bm, m)


def balls(h):
    """30 个单独的球（直径 0.20），摆在球池外面一圈和池沿上。"""
    mats = [bpy.data.materials.get("F1B_海洋球_%d" % i) for i in range(6)]
    rng = random.Random(53)
    r = 0.1
    spots = [(-17.35 + 0.24 * (i % 3) + rng.uniform(-0.01, 0.01), 3.05 + 0.34 * (i // 3) + 0.1 * (i % 3 == 1), F + 0.022)
             for i in range(12)]
    spots += [(-13.1 + 0.02 * (i % 2), 2.0 + 0.36 * i, F + 0.022) for i in range(8)]
    spots += [(-16.25 + 0.48 * i + rng.uniform(-0.05, 0.05), 4.58, F + 0.4) for i in range(6)]
    spots += [(-14.85, 1.1, F + 0.062), (-14.35, 1.45, F + 0.062), (-13.95, 1.05, F + 0.062), (-14.6, 1.85, F + 0.062)]
    for i, p in enumerate(spots):
        nm = "F1B_抱球_%02d" % (i + 1)
        o = _obj(nm, ball_mesh(nm, r, 2, mats[i % 6]), p, (0, 0, rng.uniform(0, 360)))
        low = ball_mesh(nm + "_低", r, 1, mats[i % 6])
        low.use_fake_user = True
        MOBILE[o.name] = low
        h.tg(o, R, "球（能抱能扔）", x_grab=True, x_nodec=True, float_ok=True)
    INFO.update(grab_balls=len(spots), grab_ball_d=2 * r)


# ------------------------------------------------------------------ 软积木角
def blocks(h):
    cols = {"红": "#D96A56", "黄": "#E8B844", "蓝": "#5A90C2", "绿": "#86AD7C", "紫": "#A692C8"}
    M_ = {k: leather("积" + k, v, 90 + i, stitch=19) for i, (k, v) in enumerate(cols.items())}
    z = F + 0.028
    mat_me = prism_mesh("F1B_中心软垫", square(1.65, 3.3), 0.028, "z", 0.012, 2, leather("积垫", "#E9DDC2", 99, prints=True))
    o = _obj("F1B_中心软垫", mat_me, (-11.98, 2.8, F))
    h.tg(o, R, "软积木区", collide=True, x_bounce=True, float_ok=True)

    def cube(name, s, loc, c, yaw=0.0, label="软积木"):
        soft_piece(h, name, label, rect(s, s), s, "y", loc, M_[c], yaw, r=s * 0.11)
    cube("F1B_软积木_方", 0.45, (-12.45, 4.12, z), "黄", 8)
    cube("F1B_软积木_方2", 0.45, (-12.45, 4.12, z + 0.452), "蓝", 27)
    for k, (yy, c) in enumerate(((1.95, "绿"), (1.65, "黄"), (1.35, "红"))):
        soft_piece(h, "F1B_软台阶_%d" % k, "软台阶", rect(0.9, 0.2 * (k + 1)), 0.29, "y", (-11.95, yy, z), M_[c], 0, r=0.035)
    soft_piece(h, "F1B_软圆柱", "软圆柱", circle2(0.22, 20), 0.5, "z", (-11.42, 3.55, z), M_["红"], 0, r=0.04)
    soft_piece(h, "F1B_楔形软坡", "楔形软坡", [(-0.3, 0), (0.3, 0), (0.3, 0.36)], 0.6, "y", (-12.4, 2.85, z), M_["蓝"], 0,
               r=0.03)
    for i, (x, y, c, yaw) in enumerate(((-11.76, 3.05, "红", 15), (-11.36, 2.9, "紫", -20), (-12.52, 2.3, "绿", 30),
                                        (-12.08, 2.34, "黄", -8), (-11.38, 2.38, "蓝", 42), (-11.72, 2.63, "紫", 4))):
        cube("F1B_散落软积木" if i == 0 else "F1B_散落软积木_%d" % (i + 1), 0.27, (x, y, z), c, yaw)
    arch = [(-0.37, 0.0), (-0.2, 0.0)] + [(-0.2 * math.cos(math.pi * k / 8), 0.2 * math.sin(math.pi * k / 8))
                                          for k in range(1, 8)] + [(0.2, 0.0), (0.37, 0.0), (0.37, 0.34), (-0.37, 0.34)]
    soft_piece(h, "F1B_软拱积木_1", "软拱积木", arch, 0.25, "y", (-12.36, 3.5, z), M_["紫"], 0, r=0.025)
    soft_piece(h, "F1B_软拱积木_2", "软拱积木", arch, 0.25, "y", (-12.36, 3.5, z + 0.342), M_["绿"], 6, r=0.025)
    soft_piece(h, "F1B_软长条_1", "软长条", rect(0.9, 0.21), 0.21, "y", (-11.66, 4.31, z), M_["红"], 0, r=0.05)
    soft_piece(h, "F1B_软长条_2", "软长条", rect(0.9, 0.21), 0.21, "y", (-11.66, 4.04, z), M_["绿"], 0, r=0.05)
    INFO.update(soft_blocks=len([n for n in MOBILE if "积木" in n or "台阶" in n or "圆柱" in n or "楔" in n or "长条" in n]))


# ------------------------------------------------------------------ 毛毛虫钻洞
def caterpillar(h):
    cx, y0, y1, nseg = -8.7, 1.3, 3.1, 6
    z0 = F + 0.02
    zc = z0 + 0.47
    ri, ro = 0.48, 0.50
    cols = ("#D96A56", "#E8B844", "#86AD7C", "#5A90C2")
    mats = [leather("虫%d" % i, c, 110 + i) for i, c in enumerate(cols)]
    L = (y1 - y0) / nseg

    def build(name, na, rings):
        parts = []
        for k in range(nseg):
            bm = bmesh.new()
            uvl = bm.loops.layers.uv.new("UVMap")

            def ring(s, r, zmin):
                return [bm.verts.new((cx + r * math.cos(2 * math.pi * i / na), y0 + (k + s) * L,
                                      max(zmin, zc + r * math.sin(2 * math.pi * i / na)))) for i in range(na)]
            outer = [ring(s, ro + 0.025 * math.sin(math.pi * s) ** 0.6 if 0 < s < 1 else ro, F + 0.002) for s in rings]
            inner = [ring(0.0, ri, z0), ring(1.0, ri, z0)]

            def quad(a, b_, c, d_, uvs):
                try:
                    f = bm.faces.new((a, b_, c, d_))
                except ValueError:
                    return
                for lp, uv in zip(f.loops, uvs):
                    lp[uvl].uv = uv
            for i in range(na):
                j = (i + 1) % na
                u0, u1 = 3 * i / na, 3 * (i + 1) / na
                for q in range(len(rings) - 1):
                    quad(outer[q][i], outer[q + 1][i], outer[q + 1][j], outer[q][j],
                         [(u0, rings[q]), (u0, rings[q + 1]), (u1, rings[q + 1]), (u1, rings[q])])
                quad(inner[0][i], inner[0][j], inner[1][j], inner[1][i], [(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
                quad(outer[0][i], outer[0][j], inner[0][j], inner[0][i], [(u0, 0.1), (u1, 0.1), (u1, 0.18), (u0, 0.18)])
                quad(outer[-1][j], outer[-1][i], inner[1][i], inner[1][j], [(u1, 0.8), (u0, 0.8), (u0, 0.88), (u1, 0.88)])
            me = _finish_bm(name + "_节%d" % k, bm, mats[k % 4])
            parts.append(_obj(name + "_节%d" % k, me, (0, 0, 0)))
        white = K.flat_mat("F1B_虫眼白", "#FBF9F2", 0.35)
        black = K.flat_mat("F1B_虫眼黑", "#1D1A22", 0.25)
        sub = 2 if na > 20 else 1
        for sx in (-1, 1):
            ex = cx + sx * 0.19
            parts.append(K.blob(name + "_眼", 0.085, white, sub=sub, noise=0.0, loc=(ex, y1 - 0.02, zc + 0.55)))
            parts.append(K.blob(name + "_珠", 0.038, black, sub=1 if na <= 20 else 2, noise=0.0,
                                loc=(ex, y1 + 0.052, zc + 0.56)))
            parts.append(K.tube(name + "_须", [(cx + sx * 0.1, y1 - 0.2, zc + 0.5), (cx + sx * 0.17, y1 - 0.18, zc + 0.66),
                                             (cx + sx * 0.24, y1 - 0.13, zc + 0.73)], [0.018, 0.015, 0.012], mats[0],
                                sides=6 if na > 20 else 4))
            parts.append(K.blob(name + "_须球", 0.05, mats[1], sub=sub, noise=0.0,
                                loc=(cx + sx * 0.24, y1 - 0.13, zc + 0.75)))
        return K.join_meshes(name, parts)
    o = build("F1B_钻洞毛毛虫", 28, [0.0, 0.18, 0.5, 0.82, 1.0])
    h.tg(o, R, "毛毛虫钻洞", collide=True, x_nodec=True, clickable=True)
    low = build("F1B_钻洞毛毛虫低", 11, [0.0, 0.5, 1.0])
    lme = low.data
    lme.use_fake_user = True
    bpy.data.objects.remove(low, do_unlink=True)
    MOBILE[o.name] = lme
    pad = prism_mesh("F1B_钻洞软垫", square(1.25, 2.3), 0.02, "z", 0.008, 2, leather("钻垫", "#B9C9A6", 120, prints=True))
    po = _obj("F1B_钻洞软垫", pad, (cx, (y0 + y1) / 2, F))
    h.tg(po, R, "钻洞软垫", collide=True, x_bounce=True, float_ok=True)
    INFO.update(crawl_inner_w=2 * ri, crawl_inner_h=round(zc + ri - z0, 3), crawl_top=round(zc + ro + 0.025 - F - 0.024, 3),
                crawl_len=round(y1 - y0, 2))


# ------------------------------------------------------------------ 游戏属性、手机档换低面
def tag_game(coll):
    """给摇马、凳子、灯、软垫补第 6 版约定的键（已有的不覆盖）。"""
    n = {"x_sit": 0, "x_bounce": 0, "x_switch": 0}
    for o in kit._objs(coll):
        nm = o.name
        if any(k in nm for k in ("摇马", "rocking_horse", "画桌小凳", "蘑菇凳盖", "家长凳_坐垫", "宠物角长凳", "豆袋沙发",
                                 "沙发坐垫")) and "x_sit" not in o.keys():
            o["x_sit"] = True
            n["x_sit"] += 1
        if any(k in nm for k in ("保护垫", "缓冲垫", "落区软垫", "吊环软垫", "蹦垫面")) and "x_bounce" not in o.keys():
            o["x_bounce"] = True
            n["x_bounce"] += 1
        if any(k in nm for k in ("鼓形吊灯罩", "floorlamp", "热气球灯", "气球灯", "小台灯", "落地灯")) and "x_switch" not in o.keys():
            o["x_switch"] = "lamp"
            n["x_switch"] += 1
    INFO["game_tags"] = n


MOBILE_ME, WEB_ME = {}, {}


def _swap(table):
    """按网格名换低面网格（实例共用的网格、不抓的重件）。"""
    n = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            me = table.get(o.data.name.split("_网页")[0])
            if me is not None:
                o.data = me
                n += 1
    return n


def use_web():
    return _swap(WEB_ME)


def use_mobile():
    """手机档：会拿的件换成自己那份低面网格。"""
    n = 0
    for name, me in MOBILE.items():
        o = bpy.data.objects.get(name)
        if o is not None:
            o.data = me
            n += 1
    return n + _swap(MOBILE_ME)


def build(h):
    arena(h)
    pillows(h)
    balls(h)
    blocks(h)
    caterpillar(h)
    return INFO

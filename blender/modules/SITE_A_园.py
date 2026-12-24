# -*- coding: utf-8 -*-
"""SITE_A 第 5 版：花坛铺满（高精 = 几何节点撒真花；网页 = 花地薄片 + 十字花丛卡）、拱门、花钵、墙上爬藤、
墙脚花带、林荫花带、门里两棵修剪树。由 SITE_A.py 调用，H = SITE_A 主脚本的全局字典。"""
import json
import math
import os
import random
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt
import kit
import mat
import SITE_A_flora as F
import SITE_A_v6 as V6

H = None
CLASS = ["红", "粉", "白", "黄", "紫", "堇", "蓝"]
HI = {"红": [("rose:red", .68), ("rose:crimson", .22), ("tulip:red", .1)],
      "粉": [("rose:pink", .55), ("rose:blush", .2), ("tulip:pink", .25)],
      "白": [("daisy", .45), ("rose:white", .35), ("tulip:white", .2)],
      "黄": [("rose:apricot", .4), ("tulip:yellow", .3), ("pansy:yellow", .3)],
      "紫": [("lavender", 1.0)],
      "堇": [("pansy:violet", .65), ("pansy:white", .2), ("pansy:blue", .15)],
      "蓝": [("forget", .7), ("daisy", .15), ("pansy:white", .15)]}
# 图集格号（和 SITE_A_贴图.py 的 CARDS 同序）
TILE_H = [.46, .46, .46, .46, .48, .48, .48, .52, .24, .24, .28, .28, .22, .46, .48, .24]
TILE = {"rose:red": 0, "rose:pink": 1, "rose:blush": 1, "rose:white": 2, "rose:apricot": 3, "tulip:red": 4,
        "tulip:yellow": 5, "tulip:pink": 6, "lavender": 7, "pansy:violet": 8, "pansy:blue": 8, "pansy:yellow": 9,
        "daisy": 10, "forget": 11, "foliage": 12, "rose:crimson": 13, "tulip:white": 14, "pansy:white": 15}
LOW = {8, 9, 10, 11, 12, 15}
BEDS_LOG = {}


def pick(cls, rng):
    r = rng.random()
    acc = 0.0
    for k, w in HI[cls]:
        acc += w
        if r <= acc:
            return k
    return HI[cls][-1][0]


# ---------------------------------------------------------------- 花坛分色
def classify(bd, X, Y):
    """X, Y: (n,1)。返回每个点的颜色号，-1 = 不种（路、圆心、边外）。左右花坛对称。"""
    poly, feat, ips = bd["poly"], bd["feat"], bd["inner_paths"]
    inside = H["np_pip"](X, Y, poly)[:, 0]
    de = H["np_poly_edge_dist"](X, Y, poly)[:, 0]
    dp = np.full(len(X), 1e9)
    for ip in ips:
        dp = np.minimum(dp, H["np_seg_dist"](X, Y, ip[0], ip[-1])[:, 0])
    sgn = 1.0 if bd["left"] else -1.0
    dx, dy = sgn * (X[:, 0] - feat[0]), Y[:, 0] - feat[1]
    df = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    w = df + .7 * np.cos(5 * ang)
    band = np.floor((w - 4.4) / 2.3).astype(int) % 3
    c = np.array([1, 3, 2])[band]
    c = np.where(df < 4.4, 0, c)
    c = np.where(de < 1.45, 4, c)
    c = np.where(df < 2.65, 2, c)
    north = bd["id"] in ("FB05", "FB06", "FB07", "FB08")
    c = np.where(dp < 1.4, 6 if north else 5, c)
    c = np.where((~inside) | (de < .44) | (dp < .66) | (df < 1.97), -1, c)
    return c


def bed_cls_fn(bd):
    return lambda x, y: classify(bd, np.asarray(x, float).reshape(-1, 1), np.asarray(y, float).reshape(-1, 1))


# ---------------------------------------------------------------- 分色面（CDT）
def _dp_simplify(pts, tol):
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0]), np.array(pts[-1])
    P = np.array(pts)
    ab = b - a
    L = np.hypot(*ab)
    if L < 1e-9:
        d = np.hypot(*(P - a).T)
    else:
        d = np.abs(ab[0] * (P[:, 1] - a[1]) - ab[1] * (P[:, 0] - a[0])) / L
    i = int(d.argmax())
    if d[i] <= tol:
        return [pts[0], pts[-1]]
    return _dp_simplify(pts[:i + 1], tol)[:-1] + _dp_simplify(pts[i:], tol)


def region_mesh(fn, bbox, step, tol):
    """按分色函数三角剖分：返回 (顶点 Nx2, 三角 [(i,j,k)], 每个三角的颜色号)。"""
    x0, y0, x1, y1 = bbox
    nx, ny = int(math.ceil((x1 - x0) / step)) + 2, int(math.ceil((y1 - y0) / step)) + 2
    x0 -= step
    y0 -= step
    xs = x0 + step * (np.arange(nx) + .5)
    ys = y0 + step * (np.arange(ny) + .5)
    XX, YY = np.meshgrid(xs, ys)
    C = fn(XX.ravel(), YY.ravel()).reshape(ny, nx)
    adj = {}

    def add(a, b):
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    jj, ii = np.nonzero(C[:, 1:] != C[:, :-1])
    for j, i in zip(jj.tolist(), ii.tolist()):
        add((i + 1, j), (i + 1, j + 1))
    jj, ii = np.nonzero(C[1:, :] != C[:-1, :])
    for j, i in zip(jj.tolist(), ii.tolist()):
        add((i, j + 1), (i + 1, j + 1))
    used = set()
    chains = []

    def walk(s, n):
        ch = [s, n]
        used.add(frozenset((s, n)))
        while len(adj[n]) == 2:
            nxt = [m for m in adj[n] if frozenset((n, m)) not in used]
            if not nxt:
                break
            used.add(frozenset((n, nxt[0])))
            n = nxt[0]
            ch.append(n)
        return ch
    for v, nb in adj.items():
        if len(nb) != 2:
            for n in nb:
                if frozenset((v, n)) not in used:
                    chains.append(walk(v, n))
    for v, nb in adj.items():
        for n in nb:
            if frozenset((v, n)) not in used:
                chains.append(walk(v, n))
    verts, vid, edges = [], {}, set()

    def V(p):
        k = (round(p[0], 3), round(p[1], 3))
        if k not in vid:
            vid[k] = len(verts)
            verts.append(Vector(k))
        return vid[k]
    for ch in chains:
        P = [(x0 + step * i, y0 + step * j) for i, j in ch]
        for _ in range(2):
            Q = list(P)
            for i in range(1, len(P) - 1):
                Q[i] = ((P[i - 1][0] + 2 * P[i][0] + P[i + 1][0]) / 4, (P[i - 1][1] + 2 * P[i][1] + P[i + 1][1]) / 4)
            P = Q
        if P[0] == P[-1] and len(P) > 3:
            m = len(P) // 2
            S = _dp_simplify(P[:m + 1], tol)[:-1] + _dp_simplify(P[m:], tol)
        else:
            S = _dp_simplify(P, tol)
        ids = [V(p) for p in S]
        for a, b in zip(ids, ids[1:]):
            if a != b:
                edges.add((min(a, b), max(a, b)))
    res = delaunay_2d_cdt(verts, list(edges), [], 0, 1e-4)
    V2 = np.array([(v.x, v.y) for v in res[0]])
    tris = [tuple(f) for f in res[2]]
    cen = np.array([V2[list(t)].mean(0) for t in tris])
    cls = fn(cen[:, 0], cen[:, 1])
    keep = [i for i in range(len(tris)) if cls[i] >= 0]
    return V2, [tris[i] for i in keep], cls[keep]


def flower_mats():
    T = H["TEX"]
    out = {}
    def rgba(p):
        im = bpy.data.images.load(p, check_existing=True)
        return np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1]
    leaf = rgba(os.path.join(T, "SITE_A_花地_叶.png"))
    for k, c in enumerate(CLASS + ["叶"]):
        p = os.path.join(T, "SITE_A_花地_%s.png" % c)
        if c != "叶":                                       # 花色压暗、叶子多露，立着的花才跳得出来
            q = os.path.join(T, "SITE_A_花地_%s_v6c.png" % c)
            with open(q + ".new", "wb") as f:
                f.write(V6.png_bytes(V6.press_leaf(rgba(p), leaf, seed=11 + k)))
            os.replace(q + ".new", q)
            p = q
        out[c] = H["tex_mat"]("SITE_A_花地_" + c, p, tile_m=2.0, cutoff=.45, rough=.8, spec=.15)
    im = bpy.data.images.load(os.path.join(T, "SITE_A_花丛图集.png"), check_existing=True)
    px = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1]
    fixed = os.path.join(T, "SITE_A_花丛图集_v6e.png")          # v6e：郁金香、薰衣草用回原画，玫瑰花头小两成
    with open(fixed + ".new", "wb") as f:
        f.write(V6.png_bytes(V6.bouquet_atlas(px)))
    os.replace(fixed + ".new", fixed)
    card = H["tex_mat"]("SITE_A_花丛卡", fixed, cutoff=.5, rough=.75, spec=.15, tint=.86)
    card.use_backface_culling = True                        # 正反各有一层三角
    nt = card.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(tx.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = .2
    out["卡"] = card
    return out


def sheet(name, coll, parts, mats, **tags):
    """parts = [(顶点2D, 三角, 材质名, z)] -> 一个多材质水平薄片，UV = 世界米。"""
    verts, faces, mi, ml = [], [], [], []
    for V2, tris, mname, z in parts:
        if not len(tris):
            continue
        if mname not in ml:
            ml.append(mname)
        used = sorted({i for t in tris for i in t})
        m = {o: len(verts) + k for k, o in enumerate(used)}
        verts += [(float(V2[i][0]), float(V2[i][1]), z) for i in used]
        for t in tris:
            a, b, c = (V2[i] for i in t)
            ccw = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0
            faces.append(tuple(m[i] for i in (t if ccw else t[::-1])))
            mi.append(ml.index(mname))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for n in ml:
        me.materials.append(mats[n])
    me.polygons.foreach_set("material_index", mi)
    uvl = me.uv_layers.new(name="UVMap")
    flat = []
    for p in me.polygons:
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            flat += [v.x, v.y]
    uvl.data.foreach_set("uv", flat)
    me.update()
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


def cards(name, coll, items, mats, planes=2, **tags):
    """items = [(x,y,z,格号,转角,倍数)] -> 十字花丛卡合成一个网格，法线朝上（网页里受光像地面）。"""
    if not items:
        return None
    verts, faces, uvs = [], [], []
    for x, y, z, ti, rot, sc in items:
        w, h = .62 * sc, TILE_H[ti] * sc
        u0, v0 = (ti % 4) * .25, (ti // 4) * .25
        u1, v1 = u0 + .25, v0 + .25 * TILE_H[ti] / .62
        if planes == 2 and not V6.card_keep(x, y):          # 三片一丛比两片费面，三丛留两丛
            continue
        for tri in V6.tepee(x, y, z, h, w * .9, rot):      # 正反各一层（差 2 毫米），两面受光一样
            q = np.array(tri)
            nn = np.cross(q[1] - q[0], q[2] - q[0])
            nn /= np.linalg.norm(nn)
            uv3 = [(u0 + u1) / 2, v0 + .001, u1 - .002, v1, u0 + .002, v1]
            for side, order in ((1, (0, 1, 2)), (-1, (0, 2, 1))):
                n = len(verts)
                verts += [tuple(map(float, p + side * .001 * nn)) for p in q]
                faces.append(tuple(n + j for j in order))
                uvs += [c for j in order for c in uv3[2 * j:2 * j + 2]]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mats["卡"])
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", uvs)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.normals_split_custom_set_from_vertices([(0.0, 0.0, 1.0)] * len(verts))
    me.update()
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


# ---------------------------------------------------------------- 高精：几何节点撒花
_PROTO = {}
_SCATTER = {}
FMATS = None


def proto(kind, seed):
    """原型物体：不渲染，只给几何节点引用。"""
    k = (kind, seed)
    if k not in _PROTO:
        me = F.plant(kind, seed, FMATS) if not kind.startswith("@") else (
            F.vine(seed, kind[3:], FMATS) if kind[1] == "v" else F.cluster(seed, kind[3:], FMATS))
        o = bpy.data.objects.new("SITE_A_原型_%s_%d" % (kind.replace(":", "_").replace("@", ""), seed), me)
        c = bpy.data.collections.get("SITE_A_原型")
        if c is None:
            c = bpy.data.collections.new("SITE_A_原型")
            bpy.context.scene.collection.children.link(c)
        c.objects.link(o)
        o.location = (0, -50, -60)
        o.hide_render = True
        o.hide_viewport = True
        o["float_ok"] = True
        # 出图工具在全场超过 6000 物体时会删“远处的小东西”，当爹的不删。母本被删花就整片消失，所以给它挂个空子件
        e = bpy.data.objects.new(o.name + "_留", None)
        c.objects.link(e)
        e.parent = o
        e.hide_render = True
        e.hide_viewport = True
        e["float_ok"] = True
        _PROTO[k] = o
    return _PROTO[k]


def put(kind, seed, x, y, z, rot, sc):
    _SCATTER.setdefault((kind, seed), []).append((x, y, z, rot, sc))


def _gn(po, name):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    iop = N.new("GeometryNodeInstanceOnPoints")
    oi = N.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = po
    oi.inputs["As Instance"].default_value = True
    ar = N.new("GeometryNodeInputNamedAttribute")
    ar.data_type = "FLOAT"
    ar.inputs["Name"].default_value = "rot"
    sa = N.new("GeometryNodeInputNamedAttribute")
    sa.data_type = "FLOAT"
    sa.inputs["Name"].default_value = "sca"
    rz = N.new("ShaderNodeCombineXYZ")
    sv = N.new("ShaderNodeCombineXYZ")
    er = N.new("FunctionNodeEulerToRotation")
    L.new(ar.outputs["Attribute"], rz.inputs["Z"])
    for k in ("X", "Y", "Z"):
        L.new(sa.outputs["Attribute"], sv.inputs[k])
    L.new(rz.outputs[0], er.inputs[0])
    L.new(gi.outputs[0], iop.inputs["Points"])
    L.new(oi.outputs["Geometry"], iop.inputs["Instance"])
    L.new(er.outputs[0], iop.inputs["Rotation"])
    L.new(sv.outputs[0], iop.inputs["Scale"])
    L.new(iop.outputs[0], go.inputs[0])
    return ng


def flush_scatter(coll_hi):
    n_inst, n_tri = 0, 0
    for (kind, seed), pts in sorted(_SCATTER.items()):
        nm = "SITE_A_撒花_%s_%d" % (kind.replace(":", "_").replace("@", ""), seed)
        me = bpy.data.meshes.new(nm)
        me.from_pydata([p[:3] for p in pts], [], [])
        me.attributes.new("rot", "FLOAT", "POINT").data.foreach_set("value", [p[3] for p in pts])
        me.attributes.new("sca", "FLOAT", "POINT").data.foreach_set("value", [p[4] for p in pts])
        o = bpy.data.objects.new(nm, me)
        kit._coll(coll_hi).objects.link(o)
        po = proto(kind, seed)
        md = o.modifiers.new("撒", "NODES")
        md.node_group = _gn(po, "GN_" + nm)
        kit.tag(o, float_ok=True)
        n_inst += len(pts)
        n_tri += len(pts) * sum(len(p.vertices) - 2 for p in po.data.polygons)
    _SCATTER.clear()
    return n_inst, n_tri


# ---------------------------------------------------------------- 一块花坛
def plant_bed(bd, coll_web, coll_hi, mats, hedge_pts, lod_data):
    fn = bed_cls_fn(bd)
    fid = bd["id"]
    rng = random.Random(int(fid[2:]) * 101 + (0 if bd["left"] else 0))
    # 左右对称：右边花坛用左边同号的随机序列
    rng = random.Random({"FB02": 1, "FB04": 3, "FB06": 5, "FB08": 7}.get(fid, int(fid[2:])) * 977)
    sgn = 1.0 if bd["left"] else -1.0
    xs = [p[0] for p in bd["poly"]]
    ys = [p[1] for p in bd["poly"]]
    bbox = (min(xs), min(ys), max(xs), max(ys))

    def grid(sp, jit):
        """在“左花坛坐标”里铺六角点再镜像，左右一一对应。"""
        ax0, ax1 = (bbox[0], bbox[2]) if bd["left"] else (-bbox[2], -bbox[0])
        pts = []
        dy = sp * .866
        j, y = 0, bbox[1] + sp / 2
        while y < bbox[3]:
            x = ax0 + (sp / 2 if j % 2 else 0)
            while x < ax1:
                pts.append((sgn * (x + rng.uniform(-jit, jit)), y + rng.uniform(-jit, jit)))
                x += sp
            y += dy
            j += 1
        A = np.array(pts)
        c = fn(A[:, 0], A[:, 1])
        return [(p, int(k)) for p, k in zip(pts, c.tolist()) if k >= 0]
    cell = {}
    for q in hedge_pts:
        cell.setdefault((int(q[0] // .5), int(q[1] // .5)), []).append(q)

    def near_hedge(x, y, r):
        i, j = int(x // .5), int(y // .5)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for q in cell.get((i + a, j + b), ()):
                    if (q[0] - x) ** 2 + (q[1] - y) ** 2 < r * r:
                        return True
        return False
    # 全景点让出来（计划 2.2）：点位 0.8 m 内不放立着的花，只留贴地小花和平铺花色
    pp = [(px, py) for px, py in pano_points() if bbox[0] - 2 < px < bbox[2] + 2 and bbox[1] - 2 < py < bbox[3] + 2]

    def by_pano(x, y, r):
        return any((px - x) ** 2 + (py - y) ** 2 < r * r for px, py in pp)
    # 高精：真花
    n = 0
    for i, ((x, y), k) in enumerate(grid(.27, .05)):
        if near_hedge(x, y, .2):
            continue
        kind = pick(CLASS[k], rng)
        sd, rz, sc = rng.randrange(3), rng.uniform(0, 6.28), rng.uniform(.86, 1.12)
        low = by_pano(x, y, .95)
        put("forget" if low else kind, sd, x, y, .045, rz, .5 if low else sc)
        if i % 3 == 0:
            leaf_a = (rng.randrange(3), x + rng.uniform(-.1, .1), y + rng.uniform(-.1, .1), .04,
                      rng.uniform(0, 6.28), rng.uniform(.7, .95))
            if not low:
                put("foliage", *leaf_a)
        n += 1
    # 网页：分色花地
    for lod, step, tol, sp, psp in (("web", .2, .14, .68, .31), ("mob", .25, .34, 1.3, .8)):
        V2, tris, cls = region_mesh(fn, bbox, step, tol)
        by = {c: [t for t, k in zip(tris, cls.tolist()) if k == c] for c in range(7)}
        cd = []
        for (x, y), k in grid(sp, sp * .22):
            if near_hedge(x, y, .16):
                continue
            ti = TILE[pick(CLASS[k], rng)]
            it = (x, y, .045, ti, rng.uniform(0, 3.14), rng.uniform(.9, 1.12), k)
            if not by_pano(x, y, 1.15) and not in_band(bd, x, y):
                cd.append(it)
        # 路边和外沿加密：脚边看得到花
        edge = []
        for ip in bd["inner_paths"]:
            a, b = Vector(ip[0]), Vector(ip[-1])
            d = (b - a).normalized()
            nrm = Vector((-d.y, d.x))
            L = (b - a).length
            s = 0.0
            while s < L:
                for side in (-1, 1):
                    q = a + d * (s + rng.uniform(-.08, .08)) + nrm * side * (.83 + rng.uniform(-.05, .08))
                    k = int(fn([q.x], [q.y])[0])
                    if k >= 0:
                        edge.append((q.x, q.y, .045, TILE[pick(CLASS[k], rng)], rng.uniform(0, 3.14),
                                     rng.uniform(.75, .95), k))
                s += psp
        for x, y in H["densify"](H["inset"](bd["poly"], .66), psp * 1.25, closed=True):
            k = int(fn([x], [y])[0])
            if k >= 0:
                edge.append((x, y, .045, TILE[pick(CLASS[k], rng)], rng.uniform(0, 3.14), rng.uniform(.82, 1.0), k))
        edge = [e for e in edge if not by_pano(e[0], e[1], 1.15) and not in_band(bd, e[0], e[1])]
        lod_data[lod][fid] = dict(V2=V2, by=by, cards=cd, edge=edge, tris=tris)
    return n


def in_band(bd, x, y):
    """小路两边蓝紫花带（第 6 版换成真花丛，不再插十字片）。"""
    return min(V6._seg((x, y), a, b) for a, b in bd["inner_paths"]) < 1.41


GRP = ((7, "红", (0,)), (8, "粉白", (1, 2)), (9, "黄", (3,)), (10, "紫蓝", (4, 5, 6)))


def web_bed(fid, d, coll, mats, lod):
    """desktop：花纹_FB0x_0..11；手机：_1（花地）_4 _7 _10（花丛卡）。名字沿用第四版。"""
    nm = lambda k: "SITE_A_花纹_%s_%d" % (fid, k)
    z = [.135, .15, .158, .143, .165, .128, .122]
    base = dict(role="hedge", float_ok=True)
    if lod == "web":
        for c in range(6):
            idx = c if c < 5 else 5
            parts = [(d["V2"], d["by"][c], CLASS[c], z[c])]
            if c == 5:                                      # 蓝紫带的底改成叶子地，上面是真花丛
                parts = [(d["V2"], d["by"][5], "叶", z[5]), (d["V2"], d["by"][6], "叶", z[6])]
            o = sheet(nm(idx), coll, parts, mats, **base)
            if idx == 0:
                kit.tag(o, label_zh="花坛里的花")
        sheet(nm(6), coll, [(d["V2"], d["tris"], "叶", .082)], mats, **base)
        head_mat()
        bd = next(b for b in V6.beds() if b["id"] == fid)          # 离路 3 米内的平花地架立体花团
        by = [[[d["V2"][j] for j in t] for t in d["by"][c]] for c in range(5)]
        geo_obj("SITE_A_刺绣花丛_%s" % fid, coll, V6.flat_clumps(bd, by, 550), role="plant", float_ok=True, label_zh="花坛里的花")
        for k, _, cl in GRP:
            cards(nm(k), coll, [c[:6] for c in d["cards"] if c[6] in cl], mats, 2, **base)
        cards(nm(11), coll, [c[:6] for c in d["edge"]], mats, 2, **base)
    else:
        o = sheet(nm(1), coll, [(d["V2"], d["by"][c], CLASS[c] if c < 5 else "叶", z[c]) for c in range(7)], mats, **base)
        head_mat()
        bm = next(b for b in V6.beds() if b["id"] == fid)          # 离路 3 米内的平花地架立体花团
        by = [[[d["V2"][j] for j in t] for t in d["by"][c]] for c in range(5)]
        geo_obj("SITE_A_刺绣花丛_%s" % fid, coll, V6.flat_clumps(bm, by, 258, size=(.12, .175), step=.24), role="plant",
                float_ok=True, label_zh="花坛里的花")
        allc = d["cards"] + d["edge"]                       # 立着的花和电脑档一样多
        for k, cl in ((4, (0, 1, 2)), (7, (3,)), (10, (4, 5, 6))):
            cards(nm(k), coll, [c[:6] for c in allc if c[6] in cl], mats, 2, **base)


# ---------------------------------------------------------------- 拱门、花钵
def pano_points():
    m = json.load(open(os.path.join(H["ROOT"], "web", "media-plan.json"), encoding="utf-8"))
    return [(it["pos"][0], it["pos"][1]) for it in m["items"] if it.get("kind") == "pano" and it["pos"][2] < 4]


def arch_spots(beds):
    pp = pano_points()
    out = []
    for bd in beds:
        F0 = Vector(bd["feat"])
        for k, ip in enumerate(bd["inner_paths"]):
            a, b = Vector(ip[0]), Vector(ip[-1])
            e, s = (b, a) if (b - F0).length > (a - F0).length else (a, b)
            d = (e - s).normalized()
            c = e - d * .55
            if min(math.hypot(c.x - x, c.y - y) for x, y in pp) < 3.6:
                continue
            out.append((bd["id"], k, c, d))
    return out


def arch(fid, k, c, d, coll, lod, mats, rng):
    """铁艺花拱：两根立柱 + 半圆顶；2.15 m 以下只有光滑立柱，没有横档。头顶藤花最低 ≥2.2 m（计划 2.2）。"""
    nrm = Vector((-d.y, d.x))
    R, h0 = .76, 2.15
    mob = lod == "mob"
    ns = V6.NS                                  # 拱弯 24 段
    prof = [(-.022, -.022), (.022, -.022), (.022, .022), (-.022, .022)]
    depths = (0.0,) if mob else (-.2, .2)
    paths = []
    for dd in depths:
        o = c + d * dd
        p = [(o.x - nrm.x * R, o.y - nrm.y * R, 0.04), (o.x - nrm.x * R, o.y - nrm.y * R, h0)]
        for i in range(1, ns):
            a = math.pi - math.pi * i / ns
            q = o + nrm * (R * math.cos(a))
            p.append((q.x, q.y, h0 + R * math.sin(a)))
        p += [(o.x + nrm.x * R, o.y + nrm.y * R, h0), (o.x + nrm.x * R, o.y + nrm.y * R, 0.04)]
        paths.append(p)
    for j, p in enumerate(paths):
        ob = kit.sweep(p, prof, closed=False, mat="铸铁_黑", name="SITE_A_花拱_%s_%d_%d" % (fid, k, j), coll=coll,
                       smooth_deg=30)
        kit.tag(ob, role="arch", label_zh="花拱门", float_ok=True)
    if not mob:
        for a in (math.pi / 2, math.pi * .28, math.pi * .72):
            q = c + nrm * (R * math.cos(a))
            z = h0 + R * math.sin(a)
            ob = kit.sweep([(q.x - d.x * .2, q.y - d.y * .2, z), (q.x + d.x * .2, q.y + d.y * .2, z)], prof,
                           closed=False, mat="铸铁_黑", name="SITE_A_花拱梁_%s_%d" % (fid, k), coll=coll)
            kit.tag(ob, float_ok=True)
    # 藤花沿拱走
    pts = []
    for side in (-1, 1):
        for z in (.55, 1.05, 1.5, 1.9):
            q = c + nrm * side * R
            pts.append((q.x, q.y, z))
    for i in range(1, 8):
        a = math.pi * i / 8
        q = c + nrm * (R * math.cos(a))
        pts.append((q.x, q.y, h0 + R * math.sin(a)))
    return pts


def geo_obj(name, coll, geo, **tags):
    """SITE_A_v6 的几何 {料名: [顶点, 法线, uv, 三角]} -> 一个多材质物体。"""
    verts, faces, uvs, mi, ml, nrm = [], [], [], [], [], []
    for m, (v, n, uv, f) in geo.items():
        k = len(verts)
        verts += v
        nrm += n
        ml.append(bpy.data.materials[m])
        for t in f:
            faces.append(tuple(k + i for i in t))
            mi.append(len(ml) - 1)
            uvs += [c for i in t for c in uv[i]]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in ml:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", mi)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uvs)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.normals_split_custom_set_from_vertices(nrm)
    me.update()
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


def head_mat():
    if V6.HEAD_MAT not in bpy.data.materials:
        p = V6.atlas_png(os.path.join(H["TEX"], "SITE_A_刺绣花头.png"))
        H["tex_mat"](V6.HEAD_MAT, p, cutoff=.45, rough=.8, spec=.15)
    if V6.PUFF_MAT not in bpy.data.materials:            # 花拱花叶团：从两张爬藤图裁
        vines = []
        for i in (0, 1):
            im = bpy.data.images.load(os.path.join(H["TEX"], "SITE_A_爬藤_%d.png" % i), check_existing=True)
            vines.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1])
        p = os.path.join(H["TEX"], "SITE_A_花拱藤团.png")
        with open(p + ".new", "wb") as f:
            f.write(V6.png_bytes(V6.puff_atlas(vines)))
        os.replace(p + ".new", p)
        H["tex_mat"](V6.PUFF_MAT, p, cutoff=.45, rough=.8, spec=.15)
    if V6.FLAT_MAT not in bpy.data.materials:            # 路边立体花团：从五张花地图裁
        grounds = []
        for c in CLASS[:5]:
            im = bpy.data.images.load(os.path.join(H["TEX"], "SITE_A_花地_%s.png" % c), check_existing=True)
            grounds.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1])
        p = os.path.join(H["TEX"], "SITE_A_路边花团.png")
        with open(p + ".new", "wb") as f:
            f.write(V6.png_bytes(V6.flat_atlas(grounds)))
        os.replace(p + ".new", p)
        H["tex_mat"](V6.FLAT_MAT, p, cutoff=.45, rough=.8, spec=.15)


def arch_vines(coll, spots, lod):
    """花拱缠藤和玫瑰（合成一个物体，名字带“花拱藤”，碰撞工具认）。"""
    head_mat()
    geo = V6.Geo()
    for i, (fid, k, c, d) in enumerate(spots):
        for m, (v, n, uv, f) in V6.vine_arch(i, (c.x, c.y), (d.x, d.y), lod).items():
            geo.add(m, v, n, uv, f)
    geo_obj("SITE_A_花拱藤花", coll, geo, role="plant", float_ok=True, label_zh="拱门上的藤玫瑰")


def band_clumps(coll, lod):
    head_mat()
    for bd in V6.beds():
        geo_obj("SITE_A_刺绣花边_%s" % bd["id"], coll, V6.clumps(bd, lod), role="plant", float_ok=True, label_zh="路边的花")


# ---------------------------------------------------------------- 墙上爬藤 + 墙脚花带
def vine_spots():
    """南墙上每隔一跨一丛：(x, 朝向 -1 外 / +1 里)。"""
    xs = []
    x = -9.15
    while x > -127:
        xs.append(x)
        x -= 12.0
    for x in (13.35, 25.35, 37.35):
        xs.append(x)
    return xs


def vine_cards(coll, mats_vine, lod):
    for face, y, nm in ((-1, -111.0 - .2, "外"), (1, -111.0 + .2, "里")):
        verts, faces, uvs, mi = [], [], [], []
        for i, x in enumerate(vine_spots()):
            if face > 0 and i % 2:
                continue
            w, h = 1.75, 1.8
            n = len(verts)
            a, b = (x - w / 2, x + w / 2) if face < 0 else (x + w / 2, x - w / 2)
            verts += [(a, y, 0), (b, y, 0), (b, y, h), (a, y, h)]
            faces.append((n, n + 1, n + 2, n + 3))
            uvs += [0, 0, 1, 0, 1, 1, 0, 1]
            mi.append(i % 3 == 2)
        me = bpy.data.meshes.new("SITE_A_墙上爬藤_" + nm)
        me.from_pydata(verts, [], faces)
        for m in mats_vine:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", [int(v) for v in mi])
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uvs)
        me.update()
        o = bpy.data.objects.new("SITE_A_墙上爬藤_" + nm, me)
        kit._coll(coll).objects.link(o)
        kit.tag(o, role="plant", float_ok=True, label_zh="墙上的爬藤玫瑰" if face < 0 else None)


def rects_wall_foot():
    return [(-128.6, -111.93, -6.7, -111.27), (6.7, -111.93, 41.9, -111.27),
            (-128.6, -110.74, -6.7, -110.3), (6.7, -110.74, 41.9, -110.3)]


BORDERS = [("西", (-7.25, -106.6, -5.8, -87.5)), ("东", (5.8, -106.6, 7.25, -87.5))]    # 北头收到 -87.5，车道留足 6 m
BORDER_BAND = [0, 2, 1, 3]


def strips(coll_web, coll_hi, mats, lod_data):
    rng = random.Random(505)
    # 墙脚：矮花（≤0.2 m，踩不高）
    for x0, y0, x1, y1 in rects_wall_foot():
        x = x0 + .15
        while x < x1:
            for dy in (.0, .5, 1.0):
                put(rng.choice(["pansy:violet", "daisy", "pansy:yellow", "forget", "pansy:white", "foliage"]),
                    rng.randrange(3), x + rng.uniform(-.08, .08), y0 + .1 + dy * (y1 - y0 - .2), .0,
                    rng.uniform(0, 6.28), rng.uniform(.8, 1.05))
            x += .27
        for lod, sp in (("web", .55), ("mob", 1.25)):
            x = x0 + .3
            while x < x1:
                ti = rng.choice([8, 10, 9, 11, 15])
                lod_data[lod].setdefault("_foot", []).append(
                    (x + rng.uniform(-.1, .1), (y0 + y1) / 2 + rng.uniform(-.1, .1), 0.0, ti, rng.uniform(0, 3.14),
                     rng.uniform(.8, 1.0)))
                x += sp
    # 林荫花带：按 2.6 m 一段换颜色，左右对称
    for side, (x0, y0, x1, y1) in BORDERS:
        rng = random.Random(606)
        sgn = 1 if x0 > 0 else -1
        y = y0 + .12
        while y < y1:
            cls = BORDER_BAND[int((y - y0) / 2.6) % 4]
            x = 5.92
            while x < 7.16:
                put(pick(CLASS[cls], rng), rng.randrange(3), sgn * (x + rng.uniform(-.05, .05)),
                    y + rng.uniform(-.05, .05), .03, rng.uniform(0, 6.28), rng.uniform(.82, 1.05))
                x += .28
            y += .26
        for lod, sp in (("web", .46), ("mob", .95)):
            y = y0 + .2
            while y < y1:
                cls = BORDER_BAND[int((y - y0) / 2.6) % 4]
                for x in (6.15, 6.9):
                    lod_data[lod].setdefault("_border" + side, []).append(
                        (sgn * (x + rng.uniform(-.1, .1)), y + rng.uniform(-.1, .1), .03, TILE[pick(CLASS[cls], rng)],
                         rng.uniform(0, 3.14), rng.uniform(.82, 1.02)))
                y += sp


def web_strips(coll, mats, lod_data, lod):
    cards("SITE_A_墙脚花带", coll, lod_data[lod].get("_foot", []), mats, 2, role="plant", float_ok=True,
          label_zh="墙脚花带")
    for side, (x0, y0, x1, y1) in BORDERS:
        parts = []
        y = y0
        i = 0
        while y < y1 - 1e-6:
            yb = min(y + 2.6, y1)
            V2 = np.array([(x0, y), (x1, y), (x1, yb), (x0, yb)])
            parts.append((V2, [(0, 1, 2), (0, 2, 3)], CLASS[BORDER_BAND[i % 4]], .12))
            y = yb
            i += 1
        sheet("SITE_A_林荫花带地_" + side, coll, parts, mats, role="floor", float_ok=True, label_zh="林荫花带")
        cards("SITE_A_林荫花带_" + side, coll, lod_data[lod].get("_border" + side, []), mats, 2, role="plant",
              float_ok=True)


def border_soil_and_edge(coll, hedge_m, prof):
    for side, (x0, y0, x1, y1) in BORDERS:
        o = kit.polygon_floor([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], .045, .06, None, "SITE_A_林荫花带土_" + side, coll)
        mat.apply(o, "泥土")
        kit.uv_world_box(o)
        kit.tag(o, role="floor", label_zh="花带的土")
        small = [(a * .62, b * .62) for a, b in prof]
        ring = [(x0 - .1, y0 - .1, .0), (x1 + .1, y0 - .1, .0), (x1 + .1, y1 + .1, .0), (x0 - .1, y1 + .1, .0)]
        h = kit.sweep(ring, small, closed=True, mat=None, name="SITE_A_林荫花带边篱_" + side, coll=coll, smooth_deg=50)
        mat.apply(h, hedge_m)
        kit.tag(h, role="hedge", label_zh="花带矮篱", collide=True)


# ---------------------------------------------------------------- 门里两棵修剪树
def topiary(coll_web, coll_hi, coll, hedge_m, lod_only=None):
    for side, x in (("西", -6.3), ("东", 6.3)):
        y = -108.55
        p = kit.box((.86, .86, .56), (x, y, 0), None, "石灰岩_米白", "SITE_A_树箱_" + side, coll, anchor="bottom")
        kit.bevel(p, .03, 2)
        kit.tag(p, role="prop", label_zh="白石树箱", collide=True)
        c = kit.box((1.0, 1.0, .1), (x, y, .56), None, "石灰岩_光面", "SITE_A_树箱沿_" + side, coll, anchor="bottom")
        kit.bevel(c, .02, 2)
        kit.tag(c, role="prop")
        t = kit.cylinder(.07, 2.75, (x, y, .6), None, "泥土", "SITE_A_修剪树干_" + side, coll, segments=10, r_top=.05)
        kit.tag(t, role="plant")
        for j, (z, r) in enumerate(((2.05, .68), (3.3, .42))):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r)
            rng = random.Random(j + 9)
            for v in bm.verts:
                v.co *= 1 + rng.uniform(-.035, .035)
                v.co.z *= .92
            me = bpy.data.meshes.new("SITE_A_修剪树冠_%s_%d" % (side, j))
            bm.to_mesh(me)
            bm.free()
            me.materials.append(hedge_m)
            o = bpy.data.objects.new(me.name, me)
            kit._coll(coll).objects.link(o)
            o.location = (x, y, z)
            bpy.context.view_layer.update()
            kit.uv_world_box(o)
            kit.tag(o, role="plant", float_ok=True, label_zh="修剪成球的树" if j == 0 else None)
            # 高精：表面贴一层真叶
            n = int(230 * r * r / .42)
            for i in range(n):
                zz = 1 - 2 * (i + .5) / n
                a = i * 2.39996
                q = math.sqrt(1 - zz * zz)
                rr = r * .95
                put("boxlight", i % 3, x + rr * q * math.cos(a), y + rr * q * math.sin(a), z + rr * zz * .92 - .05,
                    a, 1.0)
        put("rose:white", 0, x, y, .62, 0, .9)
        for k in range(6):
            a = k * 1.047
            put(rng.choice(["pansy:violet", "daisy"]), k % 3, x + .28 * math.cos(a), y + .28 * math.sin(a), .64, a, .9)

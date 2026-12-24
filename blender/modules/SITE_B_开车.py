# -*- coding: utf-8 -*-
"""四辆能开的敞车（第 6 版接口约定第三节）。模型来自素材库（CC-BY，见 assets/r5/SITE_B/来源.json）。
车身一件（原点＝四轮正中地面，车头朝自己的 -Y）、轮子四件（原点轮心，轴沿 X）、方向盘一件（原点盘心，盘面法线＝自身 Z）、
座位空节点。每件自己一份网格。build_all(root) 返回每辆车三档网格和位置；place() 摆进集合。"""
import glob
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

SLOT = ("左前", "右前", "左后", "右后")
BUDGET = {   # (网页 车身, 每个轮子, 方向盘), (手机 ...)
    "老爷车": ((8000, 700, 420), (2300, 200, 130)),
    "小巴士": ((3800, 430, 220), (1400, 130, 80)),
    "小电车": ((1900, 400, 180), (600, 110, 60)),
}


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def _import(root, key):
    path = glob.glob(os.path.join(root, "assets", "r5", "SITE_B", "下载", key, "*.glb"))[0]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    meshes = [o for o in new if o.type == "MESH"]
    names = []
    for i, o in enumerate(meshes):
        mw = o.matrix_world.copy()
        o.data = o.data.copy()
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        o.data.transform(mw)
        if mw.determinant() < 0:
            o.data.flip_normals()
        a = o.data.attributes.new("part", "INT", "FACE")
        a.data.foreach_set("value", [i] * len(o.data.polygons))
        uv = o.data.uv_layers
        if uv:
            uv[0].name = "UVMap"
        names.append(o.name)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    me = ob.data
    me.name = "src_" + key
    for o in [o for o in bpy.data.objects if o not in before]:
        bpy.data.objects.remove(o, do_unlink=True)
    return me, names


def _sub(me, keep):
    """只留 keep(面序号) 为真的面。"""
    g = me.copy()
    bm = bmesh.new()
    bm.from_mesh(g)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[f.index]], context="FACES")
    bm.to_mesh(g)
    bm.free()
    g.update()
    return g


def _welded(g, minsize):
    """焊上重合点（导进来的模型顶点是拆开的，不焊减不动面）；小于 minsize 米的碎件扔掉。"""
    w = g.copy()
    bm = bmesh.new()
    bm.from_mesh(w)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
    if minsize > 0:
        seen = set()
        drop = []
        for v in bm.verts:
            if v in seen:
                continue
            seen.add(v)
            st, comp = [v], [v]
            while st:
                u = st.pop()
                for e in u.link_edges:
                    o = e.other_vert(u)
                    if o not in seen:
                        seen.add(o)
                        st.append(o)
                        comp.append(o)
            if max(max(c.co[i] for c in comp) - min(c.co[i] for c in comp) for i in range(3)) < minsize:
                drop.extend(comp)
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(w)
    bm.free()
    w.update()
    return w


def _decimate(g, target, minsize=0.0):
    if tris(g) <= target:
        return g.copy()
    w = _welded(g, minsize)
    if tris(w) <= target or not w.polygons:
        return w
    tmp = bpy.data.objects.new("_tmp_drive", w)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("d", "DECIMATE")
    md.ratio = target / tris(w)
    md.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    return out


def _simplify(src, budget, name, weights=None, minsize=0.0):
    """按材质分组减面，原表面的法线贴回去。weights: 材质名 → 目标三角；没给就按面数开方分。"""
    n = len(src.polygons)
    midx = np.empty(n, np.int32)
    src.polygons.foreach_get("material_index", midx)
    slots = sorted(set(midx.tolist()))
    groups = {s: _sub(src, midx == s) for s in slots}
    cnt = {s: tris(g) for s, g in groups.items()}
    total = sum(cnt.values())
    want = {}
    if total <= budget:
        want = dict(cnt)
    else:
        w = {s: (weights or {}).get(src.materials[s].name.split(".")[0], None) for s in slots}
        rest = sum(math.sqrt(cnt[s]) for s in slots if w[s] is None)
        fixed = sum(min(w[s], cnt[s]) for s in slots if w[s] is not None)
        scale = budget / max(sum(v for v in (weights or {}).values()) or budget, 1) if weights else 1.0
        for s in slots:
            if w[s] is not None:
                want[s] = min(cnt[s], max(24, int(w[s] * scale)))
            else:
                want[s] = min(cnt[s], max(24, int(max(budget - fixed * scale, budget * 0.2) * math.sqrt(cnt[s]) / rest)))
    verts, faces, fmat, uvs, nors, mats = [], [], [], [], [], []
    for s in slots:
        g0 = groups[s]
        g = _decimate(g0, want[s], minsize)
        m = src.materials[s]
        if m not in mats:
            mats.append(m)
        mi = mats.index(m)
        vco = [v.co.copy() for v in g0.vertices]
        polys = [list(p.vertices) for p in g0.polygons]
        bvh = BVHTree.FromPolygons(vco, polys)
        cn = [c.vector.copy() for c in g0.corner_normals]
        starts = [p.loop_start for p in g0.polygons]
        uvl = g.uv_layers.active
        base = len(verts)
        verts.extend([v.co.copy() for v in g.vertices])
        for p in g.polygons:
            faces.append([base + i for i in p.vertices])
            fmat.append(mi)
            cen = p.center
            for li in p.loop_indices:
                uvs.append(tuple(uvl.data[li].uv) if uvl else (0.0, 0.0))
                q = g.vertices[g.loops[li].vertex_index].co.lerp(cen, 0.12)
                loc, _nrm, idx, _d = bvh.find_nearest(q)
                nr = p.normal.copy()
                if idx is not None:
                    wts = poly_3d_calc([vco[i] for i in polys[idx]], loc)
                    acc = Vector((0, 0, 0))
                    for k, wk in enumerate(wts):
                        acc += cn[starts[idx] + k] * wk
                    acc.normalize()
                    if acc.dot(p.normal) >= 0.2:
                        nr = acc
                nors.append(nr)
        bpy.data.meshes.remove(g)
    for g0 in groups.values():
        bpy.data.meshes.remove(g0)
    out = bpy.data.meshes.new(name)
    out.from_pydata(verts, [], faces)
    for m in mats:
        out.materials.append(m)
    lay = out.uv_layers.new(name="UVMap")
    li = 0
    for p, mi in zip(out.polygons, fmat):
        p.material_index = mi
        p.use_smooth = True
        for k in p.loop_indices:
            lay.data[k].uv = uvs[li]
            li += 1
    out.update()
    if len(out.loops) == len(nors):
        out.normals_split_custom_set([tuple(v) for v in nors])
    return out


# --------------------------------------------------------------------------- 材质
def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _set(m, color=None, rough=None, metal=None, coat=None, unlink_color=False):
    b = _bsdf(m)
    nt = m.node_tree
    pairs = []
    if color is not None:
        lin = tuple((c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in color)
        pairs.append(("Base Color", (*lin, 1.0)))
    if rough is not None:
        pairs.append(("Roughness", rough))
    if metal is not None:
        pairs.append(("Metallic", metal))
    if coat is not None:
        pairs.append(("Coat Weight", coat))
        pairs.append(("Coat Roughness", 0.04))
    for k, v in pairs:
        for lk in list(b.inputs[k].links):
            nt.links.remove(lk)
        b.inputs[k].default_value = v


def _opaque(m):
    b = _bsdf(m)
    for lk in list(b.inputs["Alpha"].links):
        m.node_tree.links.remove(lk)
    b.inputs["Alpha"].default_value = 1.0
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass


def _named(me, table):
    """材质改成本块的名字。"""
    for m in me.materials:
        k = m.name.split(".")[0]
        if not m.name.startswith("SITE_B_") and k in table:
            m.name = table[k]


def _blue_copy(m, name):
    """红漆换蓝：贴图里红色调的像素转到蓝色。"""
    c = m.copy()
    c.name = name
    for nd in c.node_tree.nodes:
        if nd.type == "TEX_IMAGE" and nd.image and nd.image.colorspace_settings.name == "sRGB":
            im = nd.image.copy()
            im.name = "SITE_B_小电车蓝漆"
            w, h = im.size
            px = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(px)
            p = px.reshape(-1, 4)
            r, g, b = p[:, 0].copy(), p[:, 1].copy(), p[:, 2].copy()
            red = (r > 0.25) & (r > g * 1.8) & (r > b * 1.6)
            p[red, 0] = g[red] * 0.55
            p[red, 1] = g[red] * 0.6 + r[red] * 0.12
            p[red, 2] = r[red] * 0.95
            im.pixels.foreach_set(px)
            im.pack()
            nd.image = im
    return c


# --------------------------------------------------------------------------- 手机版轮子：规整的圆环加轮盘
def _ringwheel(name, R, w, src, seg=14):
    """减面减出来的手机轮子会歪，直接按半径转一圈：胎用原轮最暗的材质，轮盘用最亮的。"""
    def lum(m):
        c = _bsdf(m).inputs["Base Color"]
        return 0.5 if c.links else sum(c.default_value[:3]) / 3
    ms = list(src.materials)
    tire = min(ms, key=lum)
    rim = max(ms, key=lum)
    if tire == rim or _bsdf(tire).inputs["Base Color"].links:
        for n, col, rg, mt in (("SITE_B_手机轮胎", (32, 32, 34), 0.85, 0.0), ("SITE_B_手机轮盘", (206, 204, 198), 0.3, 0.8)):
            if n not in bpy.data.materials:
                m = bpy.data.materials.new(n)
                m.use_nodes = True
                _set(m, color=col, rough=rg, metal=mt)
        tire, rim = bpy.data.materials["SITE_B_手机轮胎"], bpy.data.materials["SITE_B_手机轮盘"]
    prof = [(R * 0.62, -w / 2), (R * 0.92, -w / 2), (R, -w * 0.3), (R, w * 0.3), (R * 0.92, w / 2), (R * 0.62, w / 2)]
    verts, faces, fm = [], [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.extend([(h, r * math.cos(a), r * math.sin(a)) for r, h in prof])
    n = len(prof)
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(n - 1):
            faces.append([i * n + k, j * n + k, j * n + k + 1, i * n + k + 1])
            fm.append(0)
    for side, k in ((-1, 0), (1, n - 1)):
        c = len(verts)
        verts.append((side * w * 0.42, 0.0, 0.0))
        for i in range(seg):
            j = (i + 1) % seg
            f = [c, i * n + k, j * n + k]
            faces.append(f if side > 0 else f[::-1])
            fm.append(1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(tire)
    me.materials.append(rim)
    for p, m in zip(me.polygons, fm):
        p.material_index = m
        p.use_smooth = m == 0
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.uv_layers.new(name="UVMap")
    me.update()
    return me


def _paint(name, col, rg, mt=0.0):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        _set(m, color=col, rough=rg, metal=mt)
    return m


def _make(name, verts, faces, fm, mats, smooth):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for x in mats:
        me.materials.append(x)
    for p, i in zip(me.polygons, fm):
        p.material_index = i
        p.use_smooth = p.index in smooth
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.uv_layers.new(name="UVMap")
    me.update()
    return me


def _wheel36(name, R, w, white=False, seg=36):
    """整圈 36 段的车轮：胎、两面轮圈（6 根辐条靠深浅相间）、轮毂盖。轮心在原点，轴沿 X。老爷车是白壁胎。"""
    mats = [_paint("SITE_B_车轮胎", (30, 30, 32), 0.85), _paint("SITE_B_车轮圈", (212, 210, 204), 0.28, 0.8),
            _paint("SITE_B_车轮深", (70, 72, 76), 0.4, 0.7), _paint("SITE_B_车轮白壁", (232, 228, 216), 0.6)]
    ri, rh = 0.66 * R, 0.24 * R
    # 从 -X 面的轮毂心走到 +X 面：(半径, 轴向, 这一圈到下一圈的料)
    prof = [(rh, -w * 0.44, None), (ri, -w / 2, 3 if white else 0), (R, -w * 0.36, 0), (R, w * 0.36, 3 if white else 0),
            (ri, w / 2, None), (rh, w * 0.44, None)]
    verts, faces, fm, smooth = [], [], [], set()
    for r, h, _k in prof:
        verts.extend([(h, r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)])
    for b in range(len(prof) - 1):
        for i in range(seg):
            j = (i + 1) % seg
            if b == 2:
                smooth.add(len(faces))
            faces.append([b * seg + i, b * seg + j, (b + 1) * seg + j, (b + 1) * seg + i])
            mat_i = prof[b][2]
            if b in (0, len(prof) - 2):
                mat_i = 1 if (i % 6) < 3 else 2
            elif mat_i is None:
                mat_i = 0
            fm.append(mat_i)
    for h, row in ((-w * 0.55, 0), (w * 0.55, len(prof) - 1)):
        c = len(verts)
        verts.append((h, 0.0, 0.0))
        for i in range(seg):
            faces.append([c, row * seg + i, row * seg + (i + 1) % seg])
            fm.append(1)
    return _make(name, verts, faces, fm, mats, smooth)


def _steer36(name, R, ivory=False, seg=36):
    """整圈 36 段的方向盘：圆环、三根辐、中间的盖。盘心在原点，盘面法线沿 Z。"""
    rim = (_paint("SITE_B_方向盘象牙", (224, 214, 190), 0.35) if ivory else _paint("SITE_B_车轮胎", (30, 30, 32), 0.85))
    hub = _paint("SITE_B_车轮圈", (212, 210, 204), 0.28, 0.8)
    t = 0.017
    prof = [(R - t, 0.0), (R, t), (R + t, 0.0), (R, -t)]
    verts, faces, fm, smooth = [], [], [], set()
    for i in range(seg):
        a = 2 * math.pi * i / seg
        verts.extend([(r * math.cos(a), r * math.sin(a), z) for r, z in prof])
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(4):
            smooth.add(len(faces))
            faces.append([i * 4 + k, j * 4 + k, j * 4 + (k + 1) % 4, i * 4 + (k + 1) % 4])
            fm.append(0)
    for deg in (90, 210, 330):
        a = math.radians(deg)
        u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        b = len(verts)
        for z in (-0.008, 0.008):
            for d, s_ in ((0.02, -0.011), (R - t, -0.011), (R - t, 0.011), (0.02, 0.011)):
                q = u * d + v * s_
                verts.append((q.x, q.y, z))
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            faces.append([b + i for i in f])
            fm.append(0)
    b = len(verts)
    verts.extend([(0.045 * math.cos(2 * math.pi * i / seg), 0.045 * math.sin(2 * math.pi * i / seg), 0.012) for i in range(seg)])
    faces.append([b + i for i in range(seg)])
    fm.append(1)
    return _make(name, verts, faces, fm, [rim, hub], smooth)


# --------------------------------------------------------------------------- 拆件
def _centers(me):
    n = len(me.polygons)
    c = np.empty(n * 3, np.float32)
    me.polygons.foreach_get("center", c)
    return c.reshape(-1, 3)


def _loose(me):
    """每个面所在连通块的号。"""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    lab = [-1] * len(bm.faces)
    boxes = []
    for f in bm.faces:
        if lab[f.index] >= 0:
            continue
        k = len(boxes)
        lab[f.index] = k
        st = [f]
        lo = [1e9] * 3
        hi = [-1e9] * 3
        while st:
            g = st.pop()
            for v in g.verts:
                for i in range(3):
                    lo[i] = min(lo[i], v.co[i])
                    hi[i] = max(hi[i], v.co[i])
                for h in v.link_faces:
                    if lab[h.index] < 0:
                        lab[h.index] = k
                        st.append(h)
        boxes.append((lo, hi))
    bm.free()
    return np.array(lab), boxes


def _bbox(me):
    c = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", c)
    c = c.reshape(-1, 3)
    return c.min(0), c.max(0), c


def _part_ids(me):
    a = np.empty(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", a)
    return a


def _split(me, masks_w, mask_s, name, budget, weights, seats, axles, wr, ww):
    """masks_w: 4 个轮子的面掩码；mask_s: 方向盘掩码。返回三档的车身/轮子/方向盘网格和位置。"""
    wheels = []
    ya, yb, zw = axles
    for mk, yy in zip(masks_w, (ya, ya, yb, yb)):   # 原点放在轴线上
        g = _sub(me, mk)
        lo, hi, _ = _bbox(g)
        cen = Vector(((lo[0] + hi[0]) / 2, yy, zw))
        g.transform(Matrix.Translation(-cen))
        wheels.append((g, cen))
    sw = _sub(me, mask_s)
    lo, hi, pts = _bbox(sw)
    sc = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2))
    q = pts - np.array(sc, np.float32)
    _u, _s, vt = np.linalg.svd(q[::max(1, len(q) // 4000)], full_matrices=False)
    nrm = Vector([float(v) for v in vt[2]]).normalized()
    if nrm.y < 0:                                  # 朝开车的人（车尾方向 +Y）
        nrm = -nrm
    R = Vector((0, 0, 1)).rotation_difference(nrm).to_matrix().to_4x4()
    sw.transform(R.inverted() @ Matrix.Translation(-sc))
    rest = ~(masks_w[0] | masks_w[1] | masks_w[2] | masks_w[3] | mask_s)
    body = _sub(me, rest)
    # 座位高：从上往下打到座垫
    bm = bmesh.new()
    bm.from_mesh(body)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    tree = BVHTree.FromBMesh(bm)
    out_seats = []
    roof = []
    for x, y, z_from in seats:
        zs = []
        for dy in (-0.05, 0.0, 0.05):
            hit = tree.ray_cast(Vector((x, y + dy, z_from)), Vector((0, 0, -1)))
            if hit[0]:
                zs.append(hit[0].z)
        z = sorted(zs)[len(zs) // 2] if zs else z_from - 0.6
        out_seats.append(Vector((x, y, z)))
        up = tree.ray_cast(Vector((x, y, z + 0.6)), Vector((0, 0, 1)))
        roof.append(round(up[0].z - z, 2) if up[0] else None)
    bm.free()
    print("  [开车] %s 坐垫上方到篷 %s" % (name, roof))
    res = {"seats": out_seats, "steer_c": sc, "steer_R": R, "wheel_c": [c for _g, c in wheels]}
    web, mob = BUDGET[budget]
    bw = _simplify(body, web[0], name + "_身", weights, 0.035)
    res["body"] = {"hi": _simplify(body, web[0] * 5, name + "_身_hi", weights), "web": bw,
                   "mob": bw}                      # 手机和电脑用同一份车身：面积一点不少
    white = budget == "老爷车"
    res["wheels"] = [{"hi": _simplify(g, web[1] * 6, name + "_轮hi%d" % i), "web": _wheel36(name + "_轮%d" % i, wr, ww, white),
                      "mob": _wheel36(name + "_轮手机%d" % i, wr, ww, white)} for i, (g, _c) in enumerate(wheels)]
    _lo, _hi, q = _bbox(sw)
    rs = float(min(0.22, max(0.13, np.percentile(np.hypot(q[:, 0], q[:, 1]), 90))))
    print("  [开车] %s 轮半径 %.3f 方向盘半径 %.3f" % (name, wr, rs))
    res["steer"] = {"hi": _simplify(sw, web[2] * 8, name + "_盘hi"), "web": _steer36(name + "_盘", rs, white),
                    "mob": _steer36(name + "_盘手机", rs, white)}
    return res


def _quads(c, ya, yb, zw, R, xin, extra=None):
    """四个轮子的面掩码：离车轴近、又靠外侧。左前、右前、左后、右后（车头 -Y，左手边是 +X）。"""
    x, y, z = c[:, 0], c[:, 1], c[:, 2]
    out = []
    for yy, ss in ((ya, 1), (ya, -1), (yb, 1), (yb, -1)):
        mk = (x * ss > xin) & (np.hypot(y - yy, z - zw) < R)
        if extra is not None:
            mk &= extra
        out.append(mk)
    return out


def _finish(me, names, M):
    """居中：四轮正中放到原点，轮底贴地。"""
    me.transform(M)
    me.update()
    return me


# --------------------------------------------------------------------------- 老爷车：1953 敞篷
def _debadge(me):
    """老爷车：车鼻上带字的牌换成光的椭圆镀铬牌，引擎盖上的立标换成小圆盖（不留任何字和标）。车头朝 -Y。"""
    lab, boxes = _loose(me)

    def badge(b):
        (x0, y0, z0), (x1, y1, z1) = b
        mid = abs(x0 + x1) / 2
        return (mid < 0.12 and x1 - x0 < 0.3 and z0 > 0.65 and z1 < 0.78 and y0 > -1.95 and y1 < -1.87) or \
               (mid < 0.02 and x1 - x0 < 0.09 and z0 > 0.84 and z1 < 0.97 and y0 > -1.86 and y1 < -1.47)
    bad = np.array([badge(b) for b in boxes])[lab]
    mi = [m.name for m in me.materials].index("SITE_B_老爷车镀铬")
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    # 车尾的翅膀标和一小片碎字（只认镀铬料）
    rear = np.array([abs(b[0][0] + b[1][0]) / 2 < 0.22 and b[1][0] - b[0][0] < 0.45 and b[0][1] > 1.9
                     and b[0][2] > 0.6 and b[1][2] < 0.92 for b in boxes])[lab]
    bad |= rear & np.array([p.material_index == mi for p in me.polygons])
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(bad)[0]], context="FACES")
    # 立标底下原模型就是个洞：用车漆补平
    paint = [m.name for m in me.materials].index("SITE_B_老爷车漆")

    def near(v):
        return abs(v.co.x) < 0.05 and -1.85 < v.co.y < -1.62 and 0.84 < v.co.z < 0.94
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if near(v)], dist=1e-4)
    rim = [e for e in bm.edges if len(e.link_faces) == 1 and e.link_faces[0].material_index == paint
           and near(e.verts[0]) and near(e.verts[1])]
    if rim:
        pts = [v for e in rim for v in e.verts]
        mid_v = bm.verts.new(sum((v.co for v in pts), pts[0].co * 0) / len(pts))
        for e in rim:
            lp = e.link_loops[0]
            f = bm.faces.new((lp.link_loop_next.vert, lp.vert, mid_v))
            f.material_index, f.smooth = paint, True

    def disc(c, a, b, dome, up, seg):
        def pt(u, v, w):
            return (c[0] + u, c[1] + v, c[2] + w) if up else (c[0] + u, c[1] - w, c[2] + v)
        rows = [[bm.verts.new(pt(a * r * math.cos(2 * math.pi * k / seg), b * r * math.sin(2 * math.pi * k / seg),
                                 dome * (1 - r * r))) for k in range(seg)] for r in (1.0, 0.7, 0.35)]
        tip = bm.verts.new(pt(0, 0, dome))
        faces = [bm.faces.new((o[k], o[(k + 1) % seg], i[(k + 1) % seg], i[k])) for o, i in zip(rows, rows[1:]) for k in range(seg)]
        faces += [bm.faces.new((rows[-1][k], rows[-1][(k + 1) % seg], tip)) for k in range(seg)]
        for f in faces:
            f.material_index, f.smooth = mi, True
    disc((0.0, -1.918, 0.715), 0.135, 0.045, 0.016, False, 36)
    bm.to_mesh(me)
    bm.free()
    me.update()


def oldcar(root):
    me, names = _import(root, "2c60afeb")
    lo, hi, _ = _bbox(me)
    s = 4.45 / float(hi[1] - lo[1])
    me.transform(Matrix.Scale(s, 4) @ Matrix.Translation((-float(lo[0] + hi[0]) / 2, -float(lo[1] + hi[1]) / 2, -float(lo[2]))))
    ya, yb, zw = -1.483, 1.138, 0.308
    mid = (ya + yb) / 2
    me.transform(Matrix.Translation((0, -mid, 0)))
    ya, yb = ya - mid, yb - mid
    me.update()
    _named(me, {"material_0": "SITE_B_老爷车漆", "material_1": "SITE_B_老爷车镀铬", "material_2": "SITE_B_车玻璃_老爷车",
                "material_3": "SITE_B_老爷车皮座", "material_5": "SITE_B_老爷车黑件", "material_6": "SITE_B_老爷车亮银",
                "material_7": "SITE_B_老爷车尾灯", "material_8": "SITE_B_老爷车灯罩", "material_9": "SITE_B_老爷车轮圈",
                "material_10": "SITE_B_老爷车轮胎", "material_11": "SITE_B_老爷车小镜", "material_4": "SITE_B_老爷车白件"})
    D = {m.name: m for m in me.materials}

    def S(n, **kw):
        if n in D:
            _set(D[n], **kw)
    S("SITE_B_老爷车漆", color=(24, 66, 46), rough=0.18, metal=0.35, coat=1.0)         # 墨绿
    S("SITE_B_老爷车皮座", color=(168, 112, 68), rough=0.55, metal=0.0, coat=0.0)     # 棕黄皮
    S("SITE_B_老爷车镀铬", color=(214, 216, 220), rough=0.12, metal=1.0)
    S("SITE_B_老爷车亮银", color=(205, 208, 212), rough=0.2, metal=1.0)
    S("SITE_B_老爷车轮胎", color=(30, 30, 31), rough=0.82, metal=0.0)
    S("SITE_B_老爷车黑件", color=(22, 22, 24), rough=0.35, metal=0.3)
    S("SITE_B_老爷车轮圈", color=(232, 232, 228), rough=0.3, metal=0.6)
    _debadge(me)
    c = _centers(me)
    lab, boxes = _loose(me)
    inbox = np.array([b[0][0] >= 0.09 and b[1][0] <= 0.54 and b[0][1] + 0.17 * 0 >= -0.60 - mid and b[1][1] <= -0.32 - mid
                      and b[0][2] >= 0.58 and b[1][2] <= 1.02 for b in boxes])
    ms = inbox[lab]
    wm = _quads(c, ya, yb, zw, 0.318, 0.555)
    seats = [(0.38, -0.10 - mid - 0.17, 1.10), (-0.38, -0.10 - mid - 0.17, 1.10),
             (0.38, 0.70 - mid - 0.17, 1.10), (-0.38, 0.70 - mid - 0.17, 1.10)]
    w = {"SITE_B_老爷车漆": 3000, "SITE_B_老爷车镀铬": 2300, "SITE_B_老爷车皮座": 2000, "SITE_B_车玻璃_老爷车": 300,
         "SITE_B_老爷车轮胎": 300, "SITE_B_老爷车尾灯": 120, "SITE_B_老爷车黑件": 300, "SITE_B_老爷车亮银": 120,
         "SITE_B_老爷车轮圈": 200, "SITE_B_老爷车灯罩": 100}
    r = _split(me, wm, ms, "SITE_B_老爷车", "老爷车", w, seats, (ya, yb, zw), 0.309, 0.2)
    print("  [开车] 老爷车 方向盘面数 %d 轮 %s" % (int(ms.sum()), [int(m.sum()) for m in wm]))
    return r


# --------------------------------------------------------------------------- 小巴士：带顶棚、四面敞开，三排六座
def minibus(root):
    me, names = _import(root, "06f92d4d")
    lab, boxes = _loose(me)
    cen = np.array([[(a[i] + b[i]) / 2 for i in range(3)] for a, b in boxes])
    size = np.array([[b[i] - a[i] for i in range(3)] for a, b in boxes])
    seatb = (cen[:, 1] > -0.27) & (cen[:, 1] < 0.62) & (cen[:, 2] > 0.36) & (cen[:, 2] < 0.64) & (size[:, 0] > 0.5) & (size[:, 2] > 0.05) \
        & (size[:, 1] < 0.4)
    seat_f = seatb[lab]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    flag = bm.faces.layers.int.new("seat")
    for f in bm.faces:
        f[flag] = 1 if seat_f[f.index] else 0
    CUT, GAP = 0.14, 0.47
    row2 = [f for f in bm.faces if f[flag] == 1 and f.calc_center_median().y > CUT]
    for v in bm.verts:                             # 把后半截整体往后挪一个排距
        if v.co.y > CUT:
            v.co.y += GAP
    dup = bmesh.ops.duplicate(bm, geom=row2)
    for v in [e for e in dup["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y -= GAP
    done = set()
    for f in [f for f in bm.faces if f[flag] == 1]:   # 座位放低一点
        for v in f.verts:
            if v not in done:
                done.add(v)
                v.co.z -= 0.10
    for v in bm.verts:                             # 篷抬高：最高的小人连帽子 1.59 米，坐着不顶头
        if v.co.z > 0.9 and v not in done:
            v.co.z += 0.34
    bm.to_mesh(me)
    bm.free()
    me.update()
    sx, sy, sz = 2.25, 1.75, 1.75
    lo, hi, _ = _bbox(me)
    me.transform(Matrix.Diagonal((sx, sy, sz, 1)) @ Matrix.Translation((-float(lo[0] + hi[0]) / 2, 0, -float(lo[2]))))
    z0 = float(lo[2])
    ya, yb = -0.82 * sy, (0.66 + GAP) * sy
    zw = (0.15 - z0) * sz
    mid = (ya + yb) / 2
    me.transform(Matrix.Translation((0, -mid, 0)))
    ya, yb = ya - mid, yb - mid
    me.update()
    glass = [i for i, m in enumerate(me.materials) if not _bsdf(m).inputs["Alpha"].links and _bsdf(m).inputs["Alpha"].default_value < 0.6]
    for i, m in enumerate(me.materials):
        m.name = "SITE_B_车玻璃_小巴士" if i in glass else "SITE_B_小巴士漆"
    c = _centers(me)
    pid = _part_ids(me)
    ids = [i for i, n in enumerate(names) if n.startswith(("Torus.001", "Cube.044"))]
    ms = np.isin(pid, ids)
    wm = _quads(c, ya, yb, zw, 0.152 * sz, 0.17 * sx, extra=~ms)
    rows = [-0.13 * sy - mid, 0.34 * sy - mid, (0.34 + GAP) * sy - mid]
    seats = [(x, y, 1.45) for y in rows for x in (0.39, -0.39)]
    r = _split(me, wm, ms, "SITE_B_小巴士", "小巴士", None, seats, (ya, yb, zw), 0.152 * sz, 0.18)
    print("  [开车] 小巴士 方向盘面数 %d 轮 %s 座排 %d 面" % (int(ms.sum()), [int(m.sum()) for m in wm], len(row2)))
    return r


# --------------------------------------------------------------------------- 孩子的小电车：同一款，一红一蓝
def kart(root, blue=False):
    me, names = _import(root, "962316b9")
    lo, hi, _ = _bbox(me)
    sx, sy = 0.85, 0.66
    me.transform(Matrix.Diagonal((sx, sy, sy, 1)) @ Matrix.Translation((-float(lo[0] + hi[0]) / 2, 0, -float(lo[2]))))
    ya, yb, zw = -1.008 * sy, 0.925 * sy, (0.32 - float(lo[2])) * sy
    mid = (ya + yb) / 2
    me.transform(Matrix.Translation((0, -mid, 0)))
    ya, yb = ya - mid, yb - mid
    me.update()
    nm = "蓝" if blue else "红"
    mats = list(me.materials)
    for i, m in enumerate(mats):
        base = m.name.split(".")[0]
        c = m.copy()
        c.name = "SITE_B_小电车%s_%s" % (nm, "轮" if base.startswith("Wheel") else "身")
        if blue and base == "CycleKart":
            c2 = _blue_copy(c, c.name + "蓝")
            c = c2
        _opaque(c)
        me.materials[i] = c
    c_ = _centers(me)
    pid = _part_ids(me)
    midx = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", midx)
    wheel_slot = [i for i, m in enumerate(me.materials) if m.name.endswith("_轮")]
    isw = np.isin(midx, wheel_slot)
    x, y = c_[:, 0], c_[:, 1]
    wm = [isw & (x > 0) & (y < 0), isw & (x < 0) & (y < 0), isw & (x > 0) & (y > 0), isw & (x < 0) & (y > 0)]
    ms = np.isin(pid, [i for i, n in enumerate(names) if n.startswith("Volant")])
    seats = [(0.0, 0.42 * sy - mid, 1.2)]
    r = _split(me, wm, ms, "SITE_B_小电车" + nm, "小电车", None, seats, (ya, yb, zw), zw, 0.08)
    r["seats"][0].z = max(0.2, min(r["seats"][0].z, 0.36))
    print("  [开车] 小电车%s 方向盘面数 %d 轮 %s" % (nm, int(ms.sum()), [int(m.sum()) for m in wm]))
    return r


def build_all(root):
    cars = {"老爷车": oldcar(root), "小巴士": minibus(root), "小电车红": kart(root, False), "小电车蓝": kart(root, True)}
    for k, r in cars.items():
        print("  [开车] %s 网页三角 身 %d 轮 %d 盘 %d；手机 身 %d；座位 %s" % (
            k, tris(r["body"]["web"]), tris(r["wheels"][0]["web"]), tris(r["steer"]["web"]), tris(r["body"]["mob"]),
            [tuple(round(v, 2) for v in s) for s in r["seats"]]))
    return cars


def place(r, name, label, loc, rot_deg, coll, res, suffix=""):
    """摆一辆车进 coll。返回 [(物体, 手机版网格)]。"""
    out = []

    def mk(nm, me):
        o = bpy.data.objects.new(nm + suffix, me.copy() if me is not None else None)
        coll.objects.link(o)
        return o
    body = mk(name, r["body"][res])
    body.location = loc
    body.rotation_euler = (0, 0, math.radians(rot_deg))
    body["role"] = "vehicle"
    body["label_zh"] = label
    body["float_ok"] = True
    out.append((body, r["body"]["mob"]))
    for i, sl in enumerate(SLOT):
        w = mk("%s_轮%s" % (name, sl), r["wheels"][i][res])
        w.parent = body
        w.location = r["wheel_c"][i]
        w["float_ok"] = True
        out.append((w, r["wheels"][i]["mob"]))
    s = mk(name + "_方向盘", r["steer"][res])
    s.parent = body
    s.location = r["steer_c"]
    s.rotation_euler = r["steer_R"].to_euler()
    s["float_ok"] = True
    out.append((s, r["steer"]["mob"]))
    for k, p in enumerate(r["seats"]):
        e = bpy.data.objects.new("%s_座%d%s" % (name, k + 1, suffix), None)
        coll.objects.link(e)
        e.empty_display_size = 0.1
        e.parent = body
        e.location = p
        e["float_ok"] = True
    return out

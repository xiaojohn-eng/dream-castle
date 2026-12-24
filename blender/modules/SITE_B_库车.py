# -*- coding: utf-8 -*-
"""SITE_B 用素材库的真车模型：按材质分组减面（底盘、内饰减得狠，车身轻减）、原模型的法线贴回去、
去掉车标、车牌换成「梦想城堡」、车漆换色。输出：车头朝 +X、原点在车身正中地面。
build(aid, res, kit, M, paint=None, name=None) → 网格。res: hi / web / mob。"""
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

LENGTH = {"car_sedan": 4.7, "car_wagon": 4.8, "car_white": 2.7, "car_sports": 4.4}
# 车头在素材坐标里朝哪边（长轴上的 -1 / +1）
FRONT = {"car_sedan": -1, "car_wagon": -1, "car_white": -1, "car_sports": -1}
BODY = {"car_sedan": ("bodycolour",), "car_wagon": ("Body",), "car_white": ("w451_body", "w451_body.001"),
        "car_sports": ("Material.002",)}
DROP = ("GENERIC_BADGES",)
PLATE = "Numberplates"
WEB = {"car_sedan": {"UCB_BOTTOM": 450, "bodycolour": 2300, "GEN4DR_INTERIOR": 800, "RIMSTOCK_07": 800},
       "car_wagon": {"Body": 2200, "UCB_BOTTOM": 450, "GEN4DR_INTERIOR": 700, "RM4_StragarSt8_rim": 600, "wp_tire_01": 600},
       "car_white": {"w451_bottom": 600, "w451_lights": 300, "w451_bottom.001": 1000, "w451_body": 1400,
                     "tier_1t": 560, "w451_void": 260, "w451_glass": 260},
       "car_sports": {"Material.002": 2400, "Material.001": 800, "Material.008": 700, "Material.005": 400,
                      "Material.009": 300, "Material.010": 200, "Material.014": 200}}
MOB_RATIO = 0.3
_CACHE = {}


def _source(aid, kit):
    if aid in _CACHE:
        return _CACHE[aid]
    o = kit.place(aid, (0, 0, -60))
    me = o.data.copy()
    mw = o.matrix_world.copy()
    mw.translation = (0, 0, 0)
    bpy.data.objects.remove(o, do_unlink=True)
    me.transform(mw)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    ext = co.max(0) - co.min(0)
    s = FRONT[aid]
    if ext[0] >= ext[1]:
        rot = Matrix.Identity(4) if s > 0 else Matrix.Rotation(np.pi, 4, "Z")
    else:
        rot = Matrix.Rotation(-np.pi / 2 if s > 0 else np.pi / 2, 4, "Z")
    me.transform(rot)
    me.vertices.foreach_get("co", co.ravel())
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    lo, hi = co.min(0), co.max(0)
    sc = LENGTH[aid] / float(hi[0] - lo[0])
    c = (lo + hi) / 2
    me.transform(Matrix.Scale(sc, 4) @ Matrix.Translation((-float(c[0]), -float(c[1]), -float(lo[2]))))
    me.update()
    _CACHE[aid] = me
    return me


def _group(me, slot):
    g = me.copy()
    bm = bmesh.new()
    bm.from_mesh(g)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != slot], context="FACES")
    bm.to_mesh(g)
    bm.free()
    g.update()
    return g


def _decimate(g, target):
    n = sum(len(p.vertices) - 2 for p in g.polygons)
    if n <= target:
        return g
    tmp = bpy.data.objects.new("_tmp_car", g)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("d", "DECIMATE")
    md.ratio = target / n
    md.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    return out


def _paint(src, rgb, tag):
    name = "SITE_B_车漆_%s" % tag
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = src.copy()
    m.name = name
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for lk in list(b.inputs["Base Color"].links):
        m.node_tree.links.remove(lk)
    lin = [((c / 255) / 12.92) if c / 255 <= 0.04045 else (((c / 255) + 0.055) / 1.055) ** 2.4 for c in rgb]
    b.inputs["Base Color"].default_value = (*lin, 1)
    for k, v in (("Roughness", 0.24), ("Metallic", 0.35), ("Coat Weight", 1.0), ("Coat Roughness", 0.04)):
        for lk in list(b.inputs[k].links):
            m.node_tree.links.remove(lk)
        b.inputs[k].default_value = v
    return m


def build(aid, res, kit, plate_mat, paint=None, tag="", name=None):
    src = _source(aid, kit)
    verts, faces, fmat, uvs, nors, mats = [], [], [], [], [], []

    def add(mat_):
        if mat_ not in mats:
            mats.append(mat_)
        return mats.index(mat_)
    for slot, m in enumerate(src.materials):
        mname = m.name
        base = mname if mname in WEB[aid] else mname.split(".")[0] if mname.split(".")[0] in WEB[aid] else mname
        if mname.startswith(DROP):
            continue
        g0 = _group(src, slot)
        if not g0.polygons:
            continue
        if mname.startswith(PLATE):
            _plates(g0, add(plate_mat), verts, faces, fmat, uvs, nors)
            continue
        g = g0
        if res != "hi":
            target = WEB[aid].get(base, 10 ** 9)
            if res == "mob":
                n = sum(len(p.vertices) - 2 for p in g0.polygons)
                target = max(24, int(min(target, n) * MOB_RATIO))
            g = _decimate(g0, target)
        um = m
        if paint and mname in BODY[aid]:
            um = _paint(m, paint, tag)
        mi = add(um)
        # 原模型表面的法线贴到减面后的网格上
        vco = [v.co.copy() for v in g0.vertices]
        polys = [list(p.vertices) for p in g0.polygons]
        bvh = BVHTree.FromPolygons(vco, polys)
        cn = [c.vector.copy() for c in g0.corner_normals]
        starts = [p.loop_start for p in g0.polygons]
        uvl = g.uv_layers.active
        n0 = len(verts)
        verts.extend([v.co.copy() for v in g.vertices])
        for p in g.polygons:
            faces.append([n0 + i for i in p.vertices])
            fmat.append(mi)
            cen = p.center
            for li in p.loop_indices:
                uvs.append(tuple(uvl.data[li].uv) if uvl else (0.0, 0.0))
                q = g.vertices[g.loops[li].vertex_index].co.lerp(cen, 0.12)
                loc, nrm, idx, _d = bvh.find_nearest(q)
                if idx is None:
                    nors.append(p.normal.copy())
                    continue
                w = poly_3d_calc([vco[i] for i in polys[idx]], loc)
                s = Vector((0, 0, 0))
                for k, wk in enumerate(w):
                    s += cn[starts[idx] + k] * wk
                s.normalize()
                if s.dot(p.normal) < 0.2:
                    s = p.normal.copy()
                nors.append(s)
    out = bpy.data.meshes.new(name or "SITE_B_%s_%s%s" % (aid, res, tag))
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
        out.normals_split_custom_set([tuple(n) for n in nors])
    return out


def _plates(g, mi, verts, faces, fmat, uvs, nors):
    """原车牌换成一块平板：位置大小照原来的，字从车外看是正的。"""
    co = [v.co for v in g.vertices]
    for s in (1, -1):
        pts = [c for c in co if c.x * s > 0]
        if not pts:
            continue
        x = (max if s > 0 else min)(p.x for p in pts) + 0.006 * s
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)
        z0, z1 = min(p.z for p in pts), max(p.z for p in pts)
        cy, cz = (y0 + y1) / 2, (z0 + z1) / 2
        w = max(y1 - y0, 0.36) / 2
        h = w * 160 / 512
        n0 = len(verts)
        for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(Vector((x, cy + u * w * s, cz + v * h)))
        faces.append([n0, n0 + 1, n0 + 2, n0 + 3])
        fmat.append(mi)
        uvs.extend([(0, 0), (1, 0), (1, 1), (0, 1)])
        nors.extend([Vector((s, 0, 0))] * 4)

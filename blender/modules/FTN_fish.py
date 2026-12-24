# -*- coding: utf-8 -*-
"""FTN 的鱼：图集上色的几种热带鱼（程序做，弯身子、有鳍），和素材库里的真鱼烘成静态网格。鱼头朝 -Y。"""
import math
import random

import bpy
import bmesh
from mathutils import Vector, Matrix

import FTN_tex as T

# 名字: (图集行, 身高/体长, 身厚/体长, 背鳍高, 臀鳍高, 尾叉)
SHAPES = {
    "blue_tang": (0, 0.52, 0.15, 0.11, 0.09, 0.3), "yellow_tang": (1, 0.60, 0.13, 0.14, 0.12, 0.15),
    "angelfish": (2, 0.68, 0.11, 0.42, 0.40, 0.2), "butterflyfish": (3, 0.64, 0.13, 0.17, 0.14, 0.0),
    "anthias": (4, 0.34, 0.16, 0.13, 0.08, 0.75), "gramma": (5, 0.30, 0.16, 0.10, 0.08, 0.1),
    "damsel": (6, 0.44, 0.19, 0.12, 0.10, 0.55), "discus": (7, 0.82, 0.13, 0.10, 0.10, 0.05),
}


def _uv(sp, s, zn):
    band = SHAPES[sp][0]
    zn = max(-0.97, min(0.97, zn))
    return (max(0.005, min(0.995, s)), 1.0 - (band + (1 - zn) / 2) / 8.0)


def add_fish_geo(bm_body, bm_fin, sp, L, at, yaw, rng, rings=11, seg=10):
    band, hr, wr, dh, ah, fork = SHAPES[sp]
    uvb = bm_body.loops.layers.uv.get("UVMap") or bm_body.loops.layers.uv.new("UVMap")
    uvf = bm_fin.loops.layers.uv.get("UVMap") or bm_fin.loops.layers.uv.new("UVMap")
    bend = rng.uniform(-0.09, 0.09)
    M = Matrix.Translation(Vector(at)) @ Matrix.Rotation(yaw, 4, "Z")
    BL = L * 0.8                                   # 身长（不含尾鳍）

    def yy(s):
        return -L / 2 + BL * s

    def bx_(s):
        return bend * L * (s - 0.4) * abs(s - 0.4) * 2

    def half_h(s):
        return max(0.035, math.sin(math.pi * min(1.0, s ** 0.8 * 0.93 + 0.012)) ** 0.75) * hr * L / 2 \
            if s < 0.93 else 0.085 * hr * L

    def half_w(s):
        return max(0.008 * L, wr * L / 2 * math.sin(math.pi * min(1.0, s * 0.9 + 0.05)) ** 0.8)
    loops = []
    for i in range(rings):
        s = i / (rings - 1)
        h, w = half_h(s), half_w(s)
        loops.append([(bm_body.verts.new(M @ Vector((bx_(s) + w * math.sin(a), yy(s), h * math.cos(a)))), math.cos(a))
                      for a in [2 * math.pi * k / seg for k in range(seg)]])

    def face(bm, uvl, vs, uvs):
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        f.smooth = True
        for l, c in zip(f.loops, uvs):
            l[uvl].uv = c
    for i in range(rings - 1):
        s0, s1 = i / (rings - 1), (i + 1) / (rings - 1)
        for k in range(seg):
            k1 = (k + 1) % seg
            q = [(loops[i][k], s0), (loops[i][k1], s0), (loops[i + 1][k1], s1), (loops[i + 1][k], s1)]
            face(bm_body, uvb, [p[0][0] for p in q], [_uv(sp, p[1] * 0.78, p[0][1]) for p in q])
    face(bm_body, uvb, [p[0] for p in loops[0]][::-1], [_uv(sp, 0.0, 0.0)] * seg)

    def fin(pts, x=0.0):
        """pts=[(s, z, u, zn)]：一片薄鳍。"""
        vs = [bm_fin.verts.new(M @ Vector((bx_(s) + x, yy(s), z))) for s, z, _, _ in pts]
        face(bm_fin, uvf, vs, [_uv(sp, u, zn) for _, _, u, zn in pts])
    # 尾鳍：上下两叶
    th = half_h(1.0)
    ts, te = 0.98, 1.25
    spread = hr * L * 0.46
    mid = te - 0.14 * fork - 0.02
    fin([(ts, th, 0.82, 0.6), (te, spread, 0.97, 0.8), (mid, 0.0, 0.9, 0.0), (ts, 0.0, 0.82, 0.0)])
    fin([(ts, 0.0, 0.82, 0.0), (mid, 0.0, 0.9, 0.0), (te, -spread, 0.97, -0.8), (ts, -th, 0.82, -0.6)])
    for sgn, height, s0, s1 in ((1, dh, 0.26, 0.86), (-1, ah, 0.5, 0.86)):
        n = 5
        for i in range(n):
            a, b = s0 + (s1 - s0) * i / n, s0 + (s1 - s0) * (i + 1) / n
            ha = height * L * math.sin(math.pi * (0.12 + 0.8 * i / n))
            hb = height * L * math.sin(math.pi * (0.12 + 0.8 * (i + 1) / n))
            tail = 0.22 * (height > 0.3)
            fin([(a, sgn * half_h(a) * 0.88, a * 0.8, sgn * 0.8), (a + tail * i / n, sgn * (half_h(a) + ha), a * 0.8, sgn * 0.95),
                 (b + tail * (i + 1) / n, sgn * (half_h(b) + hb), b * 0.8, sgn * 0.95),
                 (b, sgn * half_h(b) * 0.88, b * 0.8, sgn * 0.8)])
    for side in (-1, 1):                          # 胸鳍
        x = side * half_w(0.33)
        vs = [bm_fin.verts.new(M @ Vector(p)) for p in
              ((x, yy(0.3), -0.02 * L), (x + side * 0.09 * L, yy(0.48), 0.02 * L),
               (x + side * 0.07 * L, yy(0.5), -0.1 * L))]
        face(bm_fin, uvf, vs, [_uv(sp, 0.55, 0.1)] * 3)


def _obj(F, name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(T.m_fish())
    return F.kit._new_obj(name, me, None, (0, 0, 0), None)


def one(F, name, sp, L, seed):
    rng = random.Random(seed)
    b, f = bmesh.new(), bmesh.new()
    add_fish_geo(b, f, sp, L, (0, 0, 0), 0.0, rng)
    tmp = bpy.data.meshes.new("_t")
    f.to_mesh(tmp)
    f.free()
    b.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
    return _obj(F, name, b)


def school(F, name, sp, center, n, L, tank_rng, zr, seed):
    """一群鱼 = 身子一个网格 + 鳍一个子节点（节点名照旧，网页整群游）。沿游动方向拉长、横向收窄。"""
    rng = random.Random(seed)
    b, f = bmesh.new(), bmesh.new()
    for i in range(n):
        p = (rng.uniform(-0.28, 0.28), (i - (n - 1) / 2) * 1.45 / n + rng.uniform(-0.1, 0.1),
             ((i * 3) % n - (n - 1) / 2) * 0.5 / n + rng.uniform(-0.05, 0.05))
        add_fish_geo(b, f, sp, L * rng.uniform(0.82, 1.18), p, rng.uniform(-0.18, 0.18), rng, 9, 8)
    body = _obj(F, name, b)
    fins = _obj(F, name + "_鳍", f)
    body.location = center
    body.rotation_euler = (0, 0, math.radians(rng.choice((90, -90)) + rng.uniform(-14, 14)))
    fins.parent = body
    F.tg(fins, float_ok=True, role="fish")
    F.tg(body, anim="fish", species="tropical", label_zh="鱼缸里的热带鱼群", float_ok=True, role="fish",
         x_swim_range=_json(tank_rng), x_swim_z=_json_z(zr), x_water="FISHPOOL_WATER")
    F.FISH.append((body, "tropical", tank_rng, zr, "FISHPOOL_WATER"))
    return body


def _json(rng_poly):
    import json
    return json.dumps([[round(x, 2), round(y, 2)] for x, y in rng_poly])


def _json_z(zr):
    import json
    return json.dumps([round(zr[0], 2), round(zr[1], 2)])


def baked_asset(F, asset_id, length, tris=900, tex=512):
    """素材库的鱼（带骨骼的取静止姿势）烘成一个静态网格：长 length 米、头朝 -Y、原点在中心。"""
    before = set(bpy.data.objects)
    root = F.kit.place(asset_id, (0, 0, 0), 0.0, 1.0, name="_鱼原型_" + asset_id)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = [o for o in bpy.data.objects if o not in before]
    temps = []
    for o in [root] + list(root.children_recursive):
        if o.type != "MESH" or o.name.startswith("Icosphere"):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.transform(o.matrix_world)
        t = bpy.data.objects.new("_烘" + asset_id, me)
        F.kit._coll(None).objects.link(t)
        temps.append(t)
    for o in new:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    for t in temps:
        t.select_set(True)
    bpy.context.view_layer.objects.active = temps[0]
    if len(temps) > 1:
        bpy.ops.object.join()
    o = temps[0]
    me = o.data
    vs = [v.co for v in me.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    k = length / (hi.y - lo.y)
    me.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-(lo + hi) / 2))
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    if n > tris:
        d = o.modifiers.new("减面", "DECIMATE")
        d.ratio = tris / n
        F.kit.apply_modifiers(o)
    for m in o.data.materials:
        if not (m and m.use_nodes):
            continue
        for nd in m.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and max(nd.image.size) > tex:
                nd.image.scale(tex, tex)
                nd.image.pack()
    kit_n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    F.kit.log("鱼素材 %s 烘成静态：%d 三角" % (asset_id, kit_n))
    return o


def add(F, proto, loc, yaw_deg, species, rng_poly, zr, label, body, scale=1.0):
    """照 fish() 的写法挂一条鱼（单独网格、同样的键）。"""
    o = bpy.data.objects.new("FTN_鱼_%s_%02d" % (species, len([f for f in F.FISH if f[1] == species]) + 1),
                             proto.data.copy())
    F.kit._coll(None).objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(yaw_deg))
    o.scale = (scale, scale, scale)
    F.tg(o, anim="fish", species=species, label_zh=label, float_ok=True, role="fish", x_swim_range=_json(rng_poly),
         x_swim_z=_json_z(zr), x_water=body)
    F.FISH.append((o, species, rng_poly, zr, body))
    return o

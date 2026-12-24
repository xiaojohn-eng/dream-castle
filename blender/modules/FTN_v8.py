# -*- coding: utf-8 -*-
"""v8：泳池小屋的法式门、机房门拆成可开的扇；勒脚线在门洞处切开。
改法和 qa/R5/FTN/v8/成 里那两份 glb 一致。门扇：原点在合页那边的门底，关着建模，
键 role=door、anim=door、x_open_deg（正数＝从上往下看逆时针）。"""
import bmesh
import bpy
from mathutils import Vector


def _islands(me):
    """按顶点位置分连通块，回 (每个面的块号, {块号: (最小角, 最大角)})。"""
    key = {}
    vid = [key.setdefault(tuple(round(c, 4) for c in v.co), len(key)) for v in me.vertices]
    up = list(range(len(key)))

    def find(x):
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x
    for p in me.polygons:
        r = find(vid[p.vertices[0]])
        for v in p.vertices[1:]:
            up[find(vid[v])] = r
    face = [find(vid[p.vertices[0]]) for p in me.polygons]
    box = {}
    for p, b in zip(me.polygons, face):
        for v in p.vertices:
            co = me.vertices[v].co
            lo, hi = box.setdefault(b, [list(co), list(co)])
            for k in range(3):
                lo[k], hi[k] = min(lo[k], co[k]), max(hi[k], co[k])
    return face, box


def _sub(obj, face, keep, name, shift=Vector((0, 0, 0)), move=None, dy=0.0):
    """只留 keep 里那些块的面，出一份自己的网格；材质按物体实际显示的槽位带过去。"""
    me = obj.data.copy()
    me.name = name + "_网"
    mats = [s.material for s in obj.material_slots]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for i, f in enumerate(bm.faces) if face[i] not in keep], context="FACES")
    if move:
        for v in bm.verts:
            if any(all(lo[k] - 1e-4 <= v.co[k] <= hi[k] + 1e-4 for k in range(3)) for lo, hi in move):
                v.co.y += dy
    for v in bm.verts:
        v.co -= shift
    bm.to_mesh(me)
    bm.free()
    for i, m in enumerate(mats):
        me.materials[i] = m
    return me


def split_door(obj, half, top, y0, y1, leaves, label):
    """leaves：[(后缀, 开角, 左右)]；左右 -1/1 只取一边，0 取全部。"""
    face, box = _islands(obj.data)
    hinge = {b for b, (lo, hi) in box.items() if hi[0] - lo[0] < .02 and hi[2] - lo[2] < .12}
    leaf = {b for b, (lo, hi) in box.items() if b not in hinge and lo[0] >= -half - .002 and hi[0] <= half + .002
            and lo[2] >= -.001 and hi[2] <= top + .002 and lo[1] >= y0 and hi[1] <= y1}
    M = obj.matrix_world.copy()
    out = []
    for suffix, angle, side in leaves:
        ids = {b for b in leaf if side == 0 or (box[b][0][0] + box[b][1][0]) * side > 0}
        big = max(ids, key=lambda b: (box[b][1][0] - box[b][0][0]) * (box[b][1][2] - box[b][0][2]))
        lo = [min(box[b][0][k] for b in ids) for k in range(3)]
        hi = [max(box[b][1][k] for b in ids) for k in range(3)]
        if side == 0:                                   # 单扇门：合页在本地 -x，轴在朝屋里那一面
            h = Vector((box[big][0][0], box[big][1][1], 0))
        else:
            h = Vector((lo[0] if side < 0 else hi[0], hi[1], 0))
        o = bpy.data.objects.new(obj.name + suffix, _sub(obj, face, ids, obj.name + suffix, h))
        for c in obj.users_collection:
            c.objects.link(o)
        o.location = M @ h
        o.rotation_euler = obj.rotation_euler.copy()
        for k, v in (("role", "door"), ("anim", "door"), ("x_open_deg", angle), ("label_zh", label),
                     ("x_frame", obj.name), ("part", obj.name), ("lod", "near")):
            o[k] = v
        out.append(o)
    frame = set(box) - leaf
    # 单扇门的合页筒原来在朝外那面，往里开要挪到朝里那面
    move = [box[b] for b in hinge] if leaves[0][2] == 0 else None
    depth = 0.04 if move else 0.0
    obj.data = _sub(obj, face, frame, obj.name, move=move, dy=depth)
    return out


def split_cabana(coll):
    bpy.context.view_layer.update()
    by = {o.name: o for o in coll.all_objects}
    for n in (1, 2):
        split_door(by["FTN_泳池小屋_法式门_%d" % n], 0.62, 1.76, 0.02, 0.17,
                   [("_扇左", 90.0, -1), ("_扇右", -90.0, 1)], "泳池小屋落地门")
    split_door(by["FTN_泳池小屋_机房门"], 0.478, 2.19, 0.03, 0.22, [("_扇", 90.0, 0)], "过滤机房门")
    for n in ("FTN_泳池小屋_窗南", "FTN_泳池小屋_窗北"):
        by[n].data = by[n].data.copy()                  # 各用各的网格，导出时不合成实例组


def cut_plinth(coll, holes):
    """holes：[(墙面东坐标, 北起, 北止)]，把勒脚线在门洞处切开。"""
    bpy.context.view_layer.update()
    for o in [o for o in coll.all_objects if o.type == "MESH" and "勒脚" in o.name]:
        M = o.matrix_world
        inv = M.inverted()
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for x, a, b in holes:
            for y in (a, b):
                near = [f for f in bm.faces if abs((M @ f.calc_center_median()).x - x) < 0.12]
                geom = list({v for f in near for v in f.verts}) + list({e for f in near for e in f.edges}) + near
                bmesh.ops.bisect_plane(bm, geom=geom, plane_co=inv @ Vector((x, y, 0)),
                                       plane_no=(M.to_3x3().transposed() @ Vector((0, 1, 0))).normalized())
            dead = []
            for f in bm.faces:
                c = M @ f.calc_center_median()
                if abs(c.x - x) < 0.12 and a < c.y < b:
                    dead.append(f)
            bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data)
        bm.free()

# -*- coding: utf-8 -*-
"""
kit.py —— 梦想城堡别墅 Blender 建模工具库（大家共用；改它会影响每一块，改完把各块都重跑一遍）

在建模脚本里：
    import os, sys
    ROOT = os.environ.get("CASTLE_ROOT")            # run_blender.py 会设好
    sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
    import kit, mat, plan

坐标：单位米，Z 朝上；原点 = 城堡正门门槛中心；+Y = 进门方向（北），+X = 右手（东）。
UV：所有几何函数默认做「世界尺寸投影」，1 UV 单位 = 1 米；材质库按贴图真实尺寸缩放。
说明书：同目录 README.md（每个函数一行说明 + 例子 + 常见坑）。
"""
import json
import math
import os
import random
import struct
import sys
import time

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(HERE))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mat   # noqa: E402
import plan  # noqa: E402
from plan import point_in_polygon  # noqa: E402,F401  （转出给建模脚本用）

TAG_KEYS = ("module", "level", "room", "role", "label_zh", "anim", "clickable", "collide", "web_role", "asset", "float_ok")
LIB_COLL = "_素材库"          # place() 的隐藏素材库集合（不链接进场景，不会被渲染和导出）
WARNINGS = []                 # 本次运行的警告（替身、越界等），finish/stats 会写进 stats.json
_DEFAULT_COLL = None
_LIB = {}                     # asset_id -> ("mesh", 物体) / ("tree", 根物体)
_MANIFEST = None


def log(msg):
    print("[kit %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def warn(msg):
    WARNINGS.append(msg)
    log("警告：" + msg)


# =========================================================================== 场景与集合
def reset_scene(engine="BLENDER_EEVEE", fps=30):
    """清空成空场景（米制、AgX、30fps），清掉工具库缓存。返回 scene。"""
    global _DEFAULT_COLL, _LIB, _MANIFEST
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _DEFAULT_COLL = None
    _LIB = {}
    _MANIFEST = None
    del WARNINGS[:]
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.render.engine = engine
    sc.render.fps = fps
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Base Contrast"
    except TypeError:
        pass
    return sc


def collection(name, parent=None):
    """取或建集合并挂到 parent（集合对象或名字；默认场景根）。返回集合。"""
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    if isinstance(parent, str):
        parent = collection(parent)
    par = parent or bpy.context.scene.collection
    if c.name not in par.children.keys():
        par.children.link(c)
    return c


def use(coll):
    """设默认集合：之后几何函数不写 coll 时都放进它。返回 coll。"""
    global _DEFAULT_COLL
    _DEFAULT_COLL = collection(coll) if isinstance(coll, str) else coll
    return _DEFAULT_COLL


def _coll(coll):
    if coll is None:
        return _DEFAULT_COLL or bpy.context.scene.collection
    return collection(coll) if isinstance(coll, str) else coll


def tag(obj, **props):
    """给物体写自定义属性（导出成 glTF extras）。常用键：module level room role label_zh anim clickable
    collide web_role asset。值为 None 表示删掉该键。返回 obj。"""
    for k, v in props.items():
        if k not in TAG_KEYS and not k.startswith("x_"):
            warn("tag 用了不在约定里的键『%s』（约定：%s；自定义键请加前缀 x_）" % (k, ", ".join(TAG_KEYS)))
        if v is None:
            if k in obj.keys():
                del obj[k]
        else:
            if not isinstance(v, (str, int, float, bool)):
                v = json.dumps(v, ensure_ascii=False)
            obj[k] = v
    return obj


def tag_all(coll, **props):
    """给集合（含子集合）里所有物体补属性：已有的键不覆盖。"""
    for o in _coll(coll).all_objects:
        for k, v in props.items():
            if k not in o.keys() and v is not None:
                o[k] = v


# =========================================================================== 内部：建物体
def _mat(m):
    if m is None:
        return None
    if isinstance(m, bpy.types.Material):
        return m
    return mat.get(m)


def _assign(obj, m):
    if m is None:
        return
    ms = list(m) if isinstance(m, (list, tuple)) else [m]
    if len(obj.data.materials):           # 空槽时不要 clear：clear 会把面的材质序号一起清零
        obj.data.materials.clear()
    for x in ms:
        obj.data.materials.append(_mat(x))


def _rot(rot_deg):
    """数字 = 绕 Z 转（度）；三元组 = XYZ 欧拉角（度）。"""
    if rot_deg is None:
        return (0.0, 0.0, 0.0)
    if isinstance(rot_deg, (int, float)):
        return (0.0, 0.0, math.radians(rot_deg))
    return tuple(math.radians(a) for a in rot_deg)


def _new_obj(name, me, coll, loc=(0, 0, 0), rot_deg=None, scale=None):
    obj = bpy.data.objects.new(name, me)
    _coll(coll).objects.link(obj)
    obj.location = Vector(loc)
    obj.rotation_euler = _rot(rot_deg)
    if scale is not None:
        obj.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return obj


def _from_bm(name, bm, coll, loc=(0, 0, 0), rot_deg=None, m=None, uv=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = _new_obj(name, me, coll, loc, rot_deg)
    _assign(obj, m)
    if uv:
        uv_world_box(obj)
    return obj


def _smooth_by_angle(bm, deg=30.0):
    """所有面平滑着色，夹角大于 deg 的边标成硬边（Blender 4.1+ 不需要自动平滑）。"""
    lim = math.radians(deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) != 2:
            e.smooth = False
        else:
            try:
                e.smooth = e.calc_face_angle() <= lim
            except ValueError:
                e.smooth = False


def _uv_layer(bm):
    """bmesh 的 UV 层：有就用当前的，没有就新建名为 UVMap 的（verify() 建出来的会被存成 Float2）。"""
    return bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")


def _closed(bm):
    return all(len(e.link_faces) == 2 for e in bm.edges)


# =========================================================================== UV
def uv_world_box(obj, mode="auto"):
    """世界尺寸 UV（1 单位 = 1 m）。auto：朝上/朝下的面用 (x,y)，其余面按面自身的水平切向和
    沿坡向上方向投影（斜屋顶、斜墙也不拉伸）；box：经典三向盒投影。按物体当前位置旋转计算，
    所以相邻物体（墙接墙、地接地）纹理连续。"""
    me = obj.data
    M = obj.matrix_basis if obj.parent is None else obj.matrix_world
    NM = M.to_3x3().inverted_safe().transposed()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    uvl = _uv_layer(bm)
    for f in bm.faces:
        n = NM @ f.normal
        if n.length < 1e-9:
            continue
        n.normalize()
        if mode == "box":
            ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                p = M @ l.vert.co
                if ax == 0:
                    l[uvl].uv = (p.y * (1 if n.x > 0 else -1), p.z)
                elif ax == 1:
                    l[uvl].uv = (p.x * (-1 if n.y > 0 else 1), p.z)
                else:
                    l[uvl].uv = (p.x, p.y * (1 if n.z > 0 else -1))
            continue
        if abs(n.z) >= 0.7071:
            s = 1.0 if n.z > 0 else -1.0
            for l in f.loops:
                p = M @ l.vert.co
                l[uvl].uv = (p.x, p.y * s)
        else:
            h = Vector((-n.y, n.x, 0.0)).normalized()
            w = n.cross(h)
            for l in f.loops:
                p = M @ l.vert.co
                l[uvl].uv = (p.dot(h), p.dot(w))
    bm.to_mesh(me)
    bm.free()
    return obj


# =========================================================================== 基本几何
def box(size, loc=(0, 0, 0), rot_deg=None, mat=None, name="盒", coll=None, anchor="center"):
    """长方体。size=(x,y,z) 米；anchor='center' 时 loc 是体中心，'bottom' 时 loc 是底面中心。"""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    z_off = 0.5 if anchor == "bottom" else 0.0
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, (v.co.z + z_off) * sz))
    return _from_bm(name, bm, coll, loc, rot_deg, mat)


def beveled_box(size, loc=(0, 0, 0), rot_deg=None, mat=None, name="倒角盒", coll=None, anchor="center",
                width=0.01, segments=2):
    """带倒角的长方体（倒角修改器 + 加权法线，导出时自动应用）。"""
    o = box(size, loc, rot_deg, mat, name, coll, anchor)
    return bevel(o, width, segments)


def bevel(obj, width=0.01, segments=2, angle_deg=30.0, weighted=True):
    """给物体加倒角修改器（按角度）+ 加权法线，大平面看着平、棱边有高光。导出 glb 时自动应用。
    注意：要做链接复制（dup/array_along/scatter）的物体，先 apply_modifiers(obj) 再复制。"""
    obj.data.shade_smooth()
    b = obj.modifiers.new("倒角", "BEVEL")
    b.width = width
    b.segments = segments
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle_deg)
    b.use_clamp_overlap = True
    b.harden_normals = True
    if weighted:
        wn = obj.modifiers.new("加权法线", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
        wn.mode = "FACE_AREA"
    return obj


def apply_modifiers(obj):
    """把物体的修改器结果烘成网格（之后可安全做链接复制）。返回 obj。"""
    if not obj.modifiers:
        return obj
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def lathe(profile, segments=48, loc=(0, 0, 0), rot_deg=None, mat=None, name="旋转体", coll=None,
          angle_deg=360.0, smooth_deg=30.0):
    """旋转体：profile=[(半径r, 高z), ...] 从下往上写；r=0 的点会收成一点（封口）。
    UV：u = 绕行弧长（按最大半径，米），v = 轮廓长度（米）。"""
    pts = [(float(r), float(z)) for r, z in profile]
    full = abs(angle_deg - 360.0) < 1e-6
    ncol = segments if full else segments + 1
    A = math.radians(angle_deg)
    rmax = max(r for r, _ in pts) or 1.0
    vacc = [0.0]
    for i in range(1, len(pts)):
        vacc.append(vacc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    bm = bmesh.new()
    rings = []
    for r, z in pts:
        if r < 1e-7:
            rings.append([bm.verts.new((0.0, 0.0, z))] * ncol)
        else:
            rings.append([bm.verts.new((r * math.cos(A * k / segments), r * math.sin(A * k / segments), z))
                          for k in range(ncol)])
    uvl = _uv_layer(bm)
    circ = A * rmax
    for j in range(len(pts) - 1):
        for k in range(segments):
            k1 = k + 1
            k1m = k1 % ncol if full else k1
            cand = [(rings[j][k], k, j), (rings[j][k1m], k1, j), (rings[j + 1][k1m], k1, j + 1), (rings[j + 1][k], k, j + 1)]
            seen, vs = set(), []
            for v, kk, jj in cand:
                if v not in seen:
                    seen.add(v)
                    vs.append((v, kk, jj))
            if len(vs) < 3:
                continue
            try:
                f = bm.faces.new([v for v, _, _ in vs])
            except ValueError:
                continue
            for l, (_, kk, jj) in zip(f.loops, vs):
                l[uvl].uv = (circ * kk / segments, vacc[jj])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    if _closed(bm):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _smooth_by_angle(bm, smooth_deg)
    return _from_bm(name, bm, coll, loc, rot_deg, mat, uv=False)


def cylinder(r, h, loc=(0, 0, 0), rot_deg=None, mat=None, name="圆柱", coll=None, segments=32, r_top=None, cap=True):
    """圆柱/圆台：loc 是底面圆心；r_top 不写 = 圆柱；cap=False 不封口。"""
    rt = r if r_top is None else r_top
    prof = ([(0, 0)] if cap else []) + [(r, 0), (rt, h)] + ([(0, h)] if cap else [])
    return lathe(prof, segments, loc, rot_deg, mat, name, coll)


def extrude_polygon(poly, z0, z1, mat=None, name="拉伸体", coll=None, holes=None):
    """平面多边形 [[x,y],...]（世界坐标，可凹）沿 Z 从 z0 拉到 z1；holes=[多边形,...] 挖洞。
    物体原点放在外框包围盒中心、z0 高度。干净封闭、无破面。"""
    def clean(p):
        out = []
        for q in p:
            q = (float(q[0]), float(q[1]))
            if not out or (abs(q[0] - out[-1][0]) > 1e-7 or abs(q[1] - out[-1][1]) > 1e-7):
                out.append(q)
        if len(out) > 2 and abs(out[0][0] - out[-1][0]) < 1e-7 and abs(out[0][1] - out[-1][1]) < 1e-7:
            out.pop()
        return out
    outer = clean(poly)
    if plan.polygon_signed_area(outer) < 0:
        outer.reverse()
    loops = [outer]
    for h in holes or []:
        h = clean(h)
        if plan.polygon_signed_area(h) > 0:
            h.reverse()
        loops.append(h)
    bb = plan.polygon_bbox(outer)
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    flat = [p for lp in loops for p in lp]
    tris = tessellate_polygon([[Vector((x, y, 0)) for x, y in lp] for lp in loops])
    bm = bmesh.new()
    vb = [bm.verts.new((x - cx, y - cy, 0.0)) for x, y in flat]
    vt = [bm.verts.new((x - cx, y - cy, z1 - z0)) for x, y in flat]
    for a, b, c in tris:
        pa, pb, pc = flat[a], flat[b], flat[c]
        cr = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
        if abs(cr) < 1e-14:
            continue
        if cr < 0:
            b, c = c, b
        for face in ((vt[a], vt[b], vt[c]), (vb[a], vb[c], vb[b])):
            try:
                bm.faces.new(face)
            except ValueError:
                pass
    base = 0
    for lp in loops:
        n = len(lp)
        for i in range(n):
            a, b = base + i, base + (i + 1) % n
            bm.faces.new((vb[a], vb[b], vt[b], vt[a]))
        base += n
    return _from_bm(name, bm, coll, (cx, cy, z0), None, mat)


def polygon_floor(poly, z, thickness=0.02, mat=None, name="地面", coll=None, holes=None):
    """地面/楼板面层：顶面在 z，向下厚 thickness。holes 挖洞（如中庭、楼梯口）。"""
    return extrude_polygon(poly, z - thickness, z, mat, name, coll, holes)


def arch_outline(width, height, segments=16, shape="arch", sill=0.0):
    """洞口轮廓 [(横向 s, 高 t)...]，s 以洞口中心为 0，t 从洞口底(sill)算起。shape='rect'|'arch'（半圆拱，
    拱半径 = 宽/2，height 是到拱顶的总高）|'round'（圆洞，直径 = min(宽,高)；落地的圆洞=月洞门，底部留 0.7r 宽平底）。
    顺时针，可直接给 sweep 做门套/窗套路径。"""
    w2 = width / 2.0
    top = sill + height
    if shape == "round":
        r = min(width, height) / 2.0
        cz = sill + height / 2.0
        n = max(24, segments * 2)
        if sill <= 1e-4:                                  # 月洞门：开口落地，底边是一段 0.7r 宽的平底
            hc = 0.35 * r
            beta = math.asin(math.sqrt(r * r - hc * hc) / r)
            pts = [(-hc, sill)]
            for i in range(n + 1):
                ph = math.pi + beta - (math.pi + 2 * beta) * i / n
                pts.append((r * math.cos(ph), cz + r * math.sin(ph)))
            pts.append((hc, sill))
            return pts
        return [(r * math.cos(math.pi - 2 * math.pi * i / n), cz + r * math.sin(math.pi - 2 * math.pi * i / n)) for i in range(n)]
    if shape == "arch":
        R = w2
        if height < R:
            raise ValueError("拱形洞口高 %.2f 小于半宽 %.2f" % (height, R))
        pts = [(-w2, sill), (-w2, top - R)]
        for i in range(1, segments):
            th = math.pi - math.pi * i / segments
            pts.append((R * math.cos(th), top - R + R * math.sin(th)))
        pts += [(w2, top - R), (w2, sill)]
        return pts
    return [(-w2, sill), (-w2, top), (w2, top), (w2, sill)]


def wall(p0, p1, z0, z1, thickness, openings=(), mat=None, name="墙", coll=None, extend=(0.0, 0.0),
         arch_segments=16):
    """一段直墙（中线 p0→p1），自带门窗洞，干净封闭无破面（不用布尔）。
    openings：[{offset 或 center_offset: 洞口中心离 p0 的距离, width, height, sill(离墙底, 默认0),
               shape 或 kind: 'rect'|'arch'}]，可以直接传 plan.openings(wall_id) 的结果。
    sill=0 的是门（在墙底开口）；洞口顶不能碰到墙顶。
    mat：一个材质名 = 全墙；元组 (左侧, 右侧[, 洞口侧边和墙顶[, 两端端头]]) —— 左侧 = 从 p0 看向 p1 的左手边；
         端头不写时用右侧材质（闭合外墙圈按逆时针走，左 = 室内、右 = 室外）。
    extend=(a,b)：两端各延长多少米（墙角搭接用，一般给 厚度/2）。"""
    p0 = Vector((p0[0], p0[1], 0.0))
    p1 = Vector((p1[0], p1[1], 0.0))
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        raise ValueError("墙 %s 长度为 0" % name)
    d.normalize()
    nl = Vector((-d.y, d.x, 0.0))
    H = float(z1 - z0)
    s0, s1 = -float(extend[0]), L + float(extend[1])
    ops = []
    for o in openings or []:
        off = float(o.get("offset", o.get("center_offset")))
        w = float(o["width"])
        h = float(o["height"])
        # plan.openings() 给的 sill 从楼层完成面量，sill_wall 才是从这段墙底量的（v1 一层外墙差 0.15）
        sill = float(o.get("sill_wall", o.get("sill", 0.0)) or 0.0)
        shape = o.get("shape") or ("arch" if o.get("kind") == "arch" or o.get("arch") else "rect")
        if sill + h > H - 1e-4:
            raise ValueError("墙 %s 的洞口 %s 顶高 %.2f 碰到/超过墙高 %.2f：请抬高墙顶或拆成两段墙" % (
                name, o.get("id", ""), sill + h, H))
        if off - w / 2 < s0 - 1e-6 or off + w / 2 > s1 + 1e-6:
            raise ValueError("墙 %s 的洞口 %s 超出墙长（%.2f–%.2f，墙 %.2f–%.2f）" % (
                name, o.get("id", ""), off - w / 2, off + w / 2, s0, s1))
        ops.append(dict(c=off, w=w, h=h, sill=sill, shape=shape, id=o.get("id", "")))
    ops.sort(key=lambda o: o["c"])
    for a, b in zip(ops, ops[1:]):
        if a["c"] + a["w"] / 2 > b["c"] - b["w"] / 2 - 1e-6:
            raise ValueError("墙 %s 的洞口 %s 和 %s 重叠" % (name, a["id"], b["id"]))
    # 墙面 2D 轮廓（s 沿墙，t 向上），外框逆时针、窗洞顺时针
    outer = [(s0, 0.0)]
    holes = []
    for o in ops:
        pts = [(o["c"] + s, t) for s, t in arch_outline(o["w"], o["h"], arch_segments, o["shape"], o["sill"])]
        if o["sill"] <= 1e-4:
            outer += pts            # 门：底边上的缺口（左下→上→右下）
        else:
            holes.append(pts)
    outer += [(s1, 0.0), (s1, H), (s0, H)]
    loops = [outer] + holes
    flat = [p for lp in loops for p in lp]
    tris = tessellate_polygon([[Vector((s, t, 0)) for s, t in lp] for lp in loops])
    bm = bmesh.new()
    half = thickness / 2.0

    def P(s, t, side):
        q = p0 + d * s + nl * side
        return (q.x, q.y, z0 + t)
    vl = [bm.verts.new(P(s, t, +half)) for s, t in flat]   # 左侧面（法线 +nl）
    vr = [bm.verts.new(P(s, t, -half)) for s, t in flat]
    for a, b, c in tris:
        pa, pb, pc = flat[a], flat[b], flat[c]
        cr = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
        if abs(cr) < 1e-14:
            continue
        for face in ((vl[a], vl[b], vl[c]), (vr[a], vr[c], vr[b])):
            try:
                bm.faces.new(face)
            except ValueError:
                pass
    base = 0
    for lp in loops:
        n = len(lp)
        for i in range(n):
            a, b = base + i, base + (i + 1) % n
            try:
                bm.faces.new((vl[a], vl[b], vr[b], vr[a]))
            except ValueError:
                pass
        base += n
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()                    # 重算后要刷新 f.normal，否则按法线分材质会全落到同一槽
    for f in bm.faces:
        dn = f.normal.dot(nl)
        if dn > 0.99:
            f.material_index = 0                       # 左侧面
        elif dn < -0.99:
            f.material_index = 1                       # 右侧面
        else:
            sc = (f.calc_center_median() - p0).dot(d)
            cap = abs(f.normal.dot(d)) > 0.99 and (abs(sc - s0) < 1e-4 or abs(sc - s1) < 1e-4)
            f.material_index = 3 if cap else 2         # 墙两端端头 / 洞口侧边和墙顶
    obj = _from_bm(name, bm, coll, (0, 0, 0), None, None)
    if mat is not None:
        ms = list(mat) if isinstance(mat, (list, tuple)) else [mat]
        if len(ms) == 1:
            ms = ms * 4
        elif len(ms) == 2:
            ms = [ms[0], ms[1], ms[0], ms[1]]
        elif len(ms) == 3:
            ms = ms + [ms[1]]                          # 端头默认用右侧（外侧）材质，墙角外面看不出接缝
        _assign(obj, ms[:4])
    obj["wall_len"] = L
    return obj


def opening_fill(op, mat="玻璃_清", thickness=0.02, offset=0.0, name=None, coll=None, segments=16, shrink=0.0):
    """按洞口形状做一块填充板（玻璃、门板）。op = plan.openings() 的一项（要有 center_offset/width/height/sill/
    wall，或直接带 bottom_center/angle_deg），offset = 沿墙左法线方向偏移（米），shrink = 四周各缩进（米）。"""
    if "bottom_center" not in op:
        op = plan.opening(op["id"])
    shape = op.get("shape") if op.get("shape") in ("arch", "round", "rect") else ("arch" if op.get("kind") == "arch" else "rect")
    w = float(op["width"]) - 2 * shrink
    h = float(op["height"]) - 2 * shrink
    poly = arch_outline(w, h, segments, shape, 0.0)
    o = extrude_polygon(poly, -thickness / 2, thickness / 2, mat, name or ("填充_" + str(op.get("id", ""))), coll)
    bc = op["bottom_center"]
    ang = math.radians(op["angle_deg"])
    nl = Vector((-math.sin(ang), math.cos(ang), 0.0))
    cy = (min(p[1] for p in poly) + max(p[1] for p in poly)) / 2   # extrude_polygon 把原点放在包围盒中心
    base = Vector((bc[0], bc[1], bc[2] + shrink)) + nl * (offset + thickness / 2)   # 网格局部 z∈[0,厚] 转到 -左法线
    o.rotation_euler = (math.radians(90.0), 0.0, ang)
    o.location = base + Vector((0, 0, cy))
    uv_world_box(o)
    return o


def sweep(path, profile, closed=False, profile_closed=True, mat=None, name="扫掠体", coll=None, cap=True,
          up=(0, 0, 1), smooth_deg=40.0, miter=True):
    """沿路径扫截面：path=[(x,y,z),...]（世界坐标），profile=[(横向a, 向上b),...]（截面，米）。
    closed=True 路径首尾相接（过山车轨道、环形栏杆）；cap=True 开口路径两端封口。
    截面朝向用最小扭转标架（闭合路径自动把扭转均摊掉）；miter=True 拐角处按斜接放宽不变细。
    UV：u = 路径长度（米），v = 截面周长（米）。"""
    P = [Vector(p) for p in path]
    n = len(P)
    if n < 2:
        raise ValueError("sweep 路径至少 2 个点")
    upv = Vector(up).normalized()
    T = []
    for i in range(n):
        if closed:
            t = (P[(i + 1) % n] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
        elif i == 0:
            t = P[1] - P[0]
        elif i == n - 1:
            t = P[-1] - P[-2]
        else:
            t = (P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
        if t.length < 1e-9:
            t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        T.append(t.normalized())
    N = []
    nv = upv - T[0] * upv.dot(T[0])
    if nv.length < 1e-6:
        nv = Vector((1, 0, 0)) - T[0] * T[0].x
    N.append(nv.normalized())
    for i in range(1, n):
        v = N[-1] - T[i] * N[-1].dot(T[i])
        if v.length < 1e-9:
            v = N[-1]
        N.append(v.normalized())
    if closed:
        v = N[-1] - T[0] * N[-1].dot(T[0])
        v.normalize()
        ang = math.atan2(v.cross(N[0]).dot(T[0]), v.dot(N[0]))
        for i in range(n):
            N[i] = Matrix.Rotation(ang * i / n, 3, T[i]) @ N[i]
    prof = [Vector((a, b)) for a, b in profile]
    m = len(prof)
    vacc = [0.0]
    for j in range(1, m):
        vacc.append(vacc[-1] + (prof[j] - prof[j - 1]).length)
    vclose = vacc[-1] + (prof[0] - prof[-1]).length
    uacc = [0.0]
    for i in range(1, n):
        uacc.append(uacc[-1] + (P[i] - P[i - 1]).length)
    uclose = uacc[-1] + (P[0] - P[-1]).length
    o = P[0]
    bm = bmesh.new()
    rings = []
    for i in range(n):
        side = T[i].cross(N[i]).normalized()
        k = None
        sc = 1.0
        if miter and 0 < i < n - 1 or (miter and closed):
            d0 = (P[i] - P[i - 1]).normalized()
            d1 = (P[(i + 1) % n] - P[i]).normalized()
            kk = d1 - d0
            if kk.length > 1e-6:
                k = kk.normalized()
                sc = 1.0 / max(T[i].dot(d0), 0.25)
        ring = []
        for q in prof:
            off = side * q.x + N[i] * q.y
            if k is not None:
                off = off + k * (off.dot(k) * (sc - 1.0))
            ring.append(bm.verts.new(P[i] + off - o))
        rings.append(ring)
    uvl = _uv_layer(bm)
    segs = n if closed else n - 1
    pcols = m if profile_closed else m - 1
    for i in range(segs):
        i1 = (i + 1) % n
        ua, ub = uacc[i], (uacc[i1] if i1 > i else uclose)
        for j in range(pcols):
            j1 = (j + 1) % m
            va, vb = vacc[j], (vacc[j1] if j1 > j else vclose)
            try:
                f = bm.faces.new((rings[i][j], rings[i1][j], rings[i1][j1], rings[i][j1]))
            except ValueError:
                continue
            for l, uv in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                l[uvl].uv = uv
    if cap and not closed and profile_closed:
        for ring in (rings[0], rings[-1]):
            try:
                bm.faces.new(ring)
            except ValueError:
                pass
    if _closed(bm):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _smooth_by_angle(bm, smooth_deg)
    return _from_bm(name, bm, coll, tuple(o), None, mat, uv=False)


def dup(src, loc=None, rot_deg=None, scale=None, name=None, coll=None, linked=True):
    """复制物体。linked=True（默认）共用网格 = 链接复制，导出成 GPU 实例。src 上有修改器时先 apply_modifiers。"""
    if linked and src.type == "MESH" and src.modifiers:
        apply_modifiers(src)
    o = src.copy()
    if not linked and src.data is not None:
        o.data = src.data.copy()
    o.name = name or src.name
    _coll(coll).objects.link(o)
    if loc is not None:
        o.location = Vector(loc)
    if rot_deg is not None:
        o.rotation_euler = _rot(rot_deg)
    if scale is not None:
        o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return o


def _path_points(path, spacing, start=0.0, end_gap=0.0, include_end=False):
    P = [Vector((p[0], p[1], p[2] if len(p) > 2 else 0.0)) for p in path]
    seg = [(P[i], P[i + 1]) for i in range(len(P) - 1)]
    total = sum((b - a).length for a, b in seg)
    out = []
    s = start
    stop = total - end_gap + (1e-6 if include_end else -1e-6)
    while s <= stop:
        acc = 0.0
        for a, b in seg:
            L = (b - a).length
            if s <= acc + L or (a, b) == seg[-1]:
                t = 0.0 if L < 1e-12 else (s - acc) / L
                p = a.lerp(b, max(0.0, min(1.0, t)))
                yaw = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
                out.append((p, yaw))
                break
            acc += L
        s += spacing
    return out


def array_along(src, path, spacing, coll=None, align=True, start=0.0, end_gap=0.0, include_end=True,
                name=None, yaw_offset=0.0):
    """沿折线等距摆放：src 是物体（链接复制）或函数 f(i, loc, yaw_deg) -> 物体。
    align=True 时物体 +X 轴顺着路径方向（yaw_offset 再加转角）。返回物体列表。"""
    out = []
    for i, (p, yaw) in enumerate(_path_points(path, spacing, start, end_gap, include_end)):
        r = (yaw + yaw_offset) if align else yaw_offset
        if callable(src):
            o = src(i, tuple(p), r)
        else:
            o = dup(src, tuple(p), r, name=(name or src.name) + "_%03d" % i, coll=coll)
        out.append(o)
    return out


# =========================================================================== 素材摆放
def _manifest_files():
    pat = os.environ.get("CASTLE_MANIFEST_GLOB")
    import glob
    if pat:
        return sorted(glob.glob(pat))
    return sorted(glob.glob(os.path.join(ROOT, "assets", "manifest_*.json")))


def manifests():
    """读 ROOT/assets/manifest_*.json（环境变量 CASTLE_MANIFEST_GLOB 可覆盖），返回 {id: 条目}。
    认的格式：列表，或 {"assets":[...]} / {"items":[...]}；条目至少有 id 和模型文件
    （键名 glb/file/path/model/blend 之一，相对 ROOT 或清单所在目录，或绝对路径）。"""
    global _MANIFEST
    if _MANIFEST is not None:
        return _MANIFEST
    out = {}
    for p in _manifest_files():
        try:
            data = json.load(open(p, encoding="utf-8"))
        except Exception as e:
            warn("素材清单读不了：%s（%s）" % (p, e))
            continue
        items = data if isinstance(data, list) else (data.get("assets") or data.get("items") or [])
        for it in items:
            if isinstance(it, dict) and it.get("id"):
                it = dict(it)
                it["_manifest"] = p
                out[it["id"]] = it
    _MANIFEST = out
    return out


def _asset_file(entry):
    for k in ("glb", "file", "path", "model", "blend"):
        v = entry.get(k)
        if v:
            for base in ("", ROOT, os.path.dirname(entry["_manifest"])):
                f = v if os.path.isabs(v) else os.path.join(base, v)
                if os.path.isfile(f):
                    return f
            return None
    return None


def _lib_coll():
    c = bpy.data.collections.get(LIB_COLL)
    if c is None:
        c = bpy.data.collections.new(LIB_COLL)
        c.use_fake_user = True      # 不链接进场景，靠假用户随 .blend 保存
    return c


def _import(path, entry):
    """把模型文件导进来（临时挂在场景里），返回新物体列表。"""
    before = set(bpy.data.objects)
    tmp = collection("_导入临时")
    lc = bpy.context.view_layer.layer_collection.children[tmp.name]
    bpy.context.view_layer.active_layer_collection = lc
    if path.lower().endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=path)
    elif path.lower().endswith(".blend"):
        want = entry.get("object") or entry.get("objects")
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            if want:
                dst.objects = [want] if isinstance(want, str) else list(want)
            else:
                dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None and o.name not in tmp.objects:
                tmp.objects.link(o)
    else:
        raise ValueError("place() 只认 .glb/.gltf/.blend：%s" % path)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection
    return [o for o in bpy.data.objects if o not in before]


def _remap_materials(obj):
    """素材自带材质名（去掉 .001 后缀）和材质库同名时，换成材质库的共享材质：省贴图、外观统一。"""
    import re
    known = set(mat.names()) | set(mat.ALIASES)
    for i, m in enumerate(obj.data.materials):
        if m is None or m.get(mat.MARK):
            continue
        base = re.sub(r"\.\d{3}$", "", m.name)
        if base in known:
            obj.data.materials[i] = mat.get(base)
            if m.users == 0:
                bpy.data.materials.remove(m)


def _drop_bone_shapes(new):
    """glTF 导入器会给骨骼建显示用的形状物体（2 m 的 Icosphere 等，挂在 pose.bones[].custom_shape 上）。
    它不是素材本体，留着会变成「巨大白团」：从骨骼上摘掉并删除。"""
    shapes = set()
    for o in new:
        if o.type == "ARMATURE" and o.pose:
            for pb in o.pose.bones:
                if pb.custom_shape is not None:
                    shapes.add(pb.custom_shape)
                    pb.custom_shape = None
    for o in new:                                  # 兜底：没被引用、没父物体、没材质的 Icosphere*
        if o.type == "MESH" and o.parent is None and o.name.startswith("Icosphere") and not any(o.data.materials):
            shapes.add(o)
    keep = [o for o in new if o not in shapes]
    for o in shapes:
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except ReferenceError:
            pass
    if shapes:
        log("剔掉骨骼显示形状 %d 个" % len(shapes))
    return keep


def _make_lib(asset_id, entry, path):
    new = _drop_bone_shapes(_import(path, entry))
    tmp = bpy.data.collections.get("_导入临时")
    meshes = [o for o in new if o.type == "MESH"]
    others = [o for o in new if o.type not in ("MESH", "EMPTY")]
    animated = any(o.animation_data and o.animation_data.action for o in new)
    lc = _lib_coll()
    if meshes and not others and not animated:
        dg = bpy.context.evaluated_depsgraph_get()
        for o in meshes:                          # 先烘修改器
            if o.modifiers:
                me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
                o.modifiers.clear()
                o.data = me
        bpy.context.view_layer.update()
        mws = {o: o.matrix_world.copy() for o in meshes}
        for o in meshes:                          # 顶点放到世界坐标（导入根节点的变换烘进去），再把物体变换清零
            if o.data.users > 1:
                o.data = o.data.copy()
            o.data.transform(mws[o])
        for o in meshes:
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
        bpy.context.view_layer.update()
        if len(meshes) > 1:
            with bpy.context.temp_override(active_object=meshes[0], object=meshes[0],
                                           selected_objects=meshes, selected_editable_objects=meshes):
                bpy.ops.object.join()
        root = meshes[0]
        root.parent = None
        root.matrix_world = Matrix.Identity(4)
        root.name = "LIB_" + asset_id
        root.data.name = "LIB_" + asset_id
        for o in list(new):
            try:
                alive = o.name in bpy.data.objects     # join 合并掉的物体已被删，引用会失效
            except ReferenceError:
                continue
            if alive and o is not root:
                bpy.data.objects.remove(o, do_unlink=True)
        _remap_materials(root)
        for c in list(root.users_collection):
            c.objects.unlink(root)
        lc.objects.link(root)
        kind = ("mesh", root)
    else:                                         # 带骨骼/动画：整棵层级当模板，place 时整棵复制
        roots = [o for o in new if o.parent is None or o.parent not in new]
        root = bpy.data.objects.new("LIB_" + asset_id, None)
        for r in roots:
            r.parent = root
        for o in new + [root]:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            lc.objects.link(o)
        kind = ("tree", root)
    if tmp is not None and not tmp.objects:
        bpy.data.collections.remove(tmp)
    return kind


def _standin(asset_id, entry):
    dims = None
    if entry:
        dims = entry.get("dims_m") or entry.get("dims") or entry.get("size") or entry.get("bbox_size")
    dims = dims or [0.5, 0.5, 0.5]
    me_name = "替身_" + asset_id
    me = bpy.data.meshes.get(me_name)
    if me is None:
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * dims[0], v.co.y * dims[1], (v.co.z + 0.5) * dims[2]))
        me = bpy.data.meshes.new(me_name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat.paint("#C8C2B8", 0.8, name="替身_灰"))
    root = bpy.data.objects.new("LIB_" + asset_id, me)
    _lib_coll().objects.link(root)
    root["role"] = "placeholder"
    uv_world_box(root)
    return ("mesh", root)


def _asset_lib(asset_id, strict):
    hit = _LIB.get(asset_id)
    if hit is not None:
        try:
            hit[1].name
            return hit
        except ReferenceError:
            pass
    ms = manifests()
    entry = ms.get(asset_id)
    path = _asset_file(entry) if entry else None
    if path is None:
        import difflib
        near = difflib.get_close_matches(asset_id, list(ms), n=6, cutoff=0.3)
        near += [k for k in ms if (asset_id in k or k in asset_id) and k not in near]
        msg = "素材『%s』%s。相近 id：%s" % (
            asset_id, "在清单里但模型文件找不到" if entry else "不在素材清单里（%d 份清单，%d 个素材）" % (
                len(_manifest_files()), len(ms)), near[:8] or "无")
        if strict:
            raise KeyError(msg)
        warn(msg + "；先用灰色替身盒")
        _LIB[asset_id] = _standin(asset_id, entry)
    else:
        log("导入素材 %s ← %s" % (asset_id, path))
        _LIB[asset_id] = _make_lib(asset_id, entry, path)
    return _LIB[asset_id]


def _copy_tree(root, coll, name):
    mp = {}

    def rec(o, parent):
        c = o.copy()
        _coll(coll).objects.link(c)
        if o.animation_data and o.animation_data.action:
            c.animation_data_create()
            c.animation_data.action = o.animation_data.action
        c.parent = parent
        mp[o] = c
        for ch in o.children:
            rec(ch, c)
        return c
    top = rec(root, None)
    top.name = name
    for o, c in mp.items():          # 骨骼修改器指回新骨架
        for m in getattr(c, "modifiers", []):
            if m.type == "ARMATURE" and m.object in mp:
                m.object = mp[m.object]
    return top


def place(asset_id, loc=(0, 0, 0), rot_deg=0.0, scale=1.0, coll=None, name=None, strict=None, **tags):
    """摆一个素材（家具、动植物…）：asset_id 查 assets/manifest_*.json。首次导入到隐藏素材库，之后都是链接复制
    （导出成 GPU 实例）。找不到时：strict=True 抛错（列出相近 id）；否则用灰色替身盒并记警告。
    环境变量 CASTLE_STRICT_ASSETS=1 时默认 strict。额外关键字写进 tag。返回物体。"""
    if strict is None:
        strict = os.environ.get("CASTLE_STRICT_ASSETS") == "1"
    kind, lib = _asset_lib(asset_id, strict)
    nm = name or asset_id
    if kind == "mesh":
        o = bpy.data.objects.new(nm, lib.data)
        _coll(coll).objects.link(o)
        if lib.get("role"):
            o["role"] = lib["role"]
    else:
        o = _copy_tree(lib, coll, nm)
    o.location = Vector(loc)
    o.rotation_euler = _rot(rot_deg)
    o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    tag(o, asset=asset_id, **tags)
    return o


def scatter_points(polygon, min_dist, seed=0, max_count=None, exclude=(), margin=0.0, k=30):
    """泊松盘撒点：在多边形里取彼此至少相距 min_dist 的点（离边界 ≥ margin，不落在 exclude 多边形里）。
    同一 seed 结果固定。返回 [(x, y), ...]。"""
    rng = random.Random(seed)
    bb = plan.polygon_bbox(polygon)
    cell = min_dist / math.sqrt(2)
    gw = int((bb[2] - bb[0]) / cell) + 1
    gh = int((bb[3] - bb[1]) / cell) + 1
    grid = {}

    def ok(p):
        if not (bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3]):
            return False
        if not plan.point_in_polygon(p, polygon):
            return False
        if margin > 0 and plan.dist_point_polygon(p, polygon) < margin:
            return False
        if any(plan.point_in_polygon(p, ex) for ex in exclude):
            return False
        gx, gy = int((p[0] - bb[0]) / cell), int((p[1] - bb[1]) / cell)
        for ix in range(gx - 2, gx + 3):
            for iy in range(gy - 2, gy + 3):
                q = grid.get((ix, iy))
                if q and (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < min_dist * min_dist:
                    return False
        return True

    def add(p):
        grid[(int((p[0] - bb[0]) / cell), int((p[1] - bb[1]) / cell))] = p
        pts.append(p)
        active.append(p)
    pts, active = [], []
    for _ in range(200):
        p = (rng.uniform(bb[0], bb[2]), rng.uniform(bb[1], bb[3]))
        if ok(p):
            add(p)
            break
    while active and (max_count is None or len(pts) < max_count):
        i = rng.randrange(len(active))
        c = active[i]
        for _ in range(k):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(min_dist, 2 * min_dist)
            p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
            if ok(p):
                add(p)
                break
        else:
            active.pop(i)
    if max_count is not None:
        pts = pts[:max_count]
    return pts


def scatter(polygon, min_dist, asset=None, make=None, seed=0, max_count=None, exclude=(), z=0.0,
            rot_random=True, scale_range=(1.0, 1.0), coll=None, name=None, margin=0.0, **tags):
    """泊松盘撒放：asset=素材 id（走 place）或物体（链接复制）；或 make=f(i, x, y, z) -> 物体。
    z 可以是数字或函数 f(x, y)。返回物体列表。"""
    rng = random.Random(seed + 7919)
    out = []
    for i, (x, y) in enumerate(scatter_points(polygon, min_dist, seed, max_count, exclude, margin)):
        zz = z(x, y) if callable(z) else z
        yaw = rng.uniform(0, 360) if rot_random else 0.0
        s = rng.uniform(*scale_range)
        nm = (name or (asset if isinstance(asset, str) else getattr(asset, "name", "撒点"))) + "_%03d" % i
        if make is not None:
            o = make(i, x, y, zz)
        elif isinstance(asset, str):
            o = place(asset, (x, y, zz), yaw, s, coll, nm, **tags)
        else:
            o = dup(asset, (x, y, zz), yaw, s, nm, coll)
            tag(o, **tags)
        out.append(o)
    return out


# =========================================================================== 灯光、环境、相机、出图
def light(kind="point", loc=(0, 0, 2.5), power_w=60.0, color_k=2700, size=0.05, rot=None, name="灯", coll=None,
          spot_deg=60.0, blend=0.3, target=None, **tags):
    """灯：kind = point/spot/area/sun；power_w 瓦（sun 时是 W/m² 强度，晴天约 3–5）；color_k 色温；
    size 光源半径/面光尺寸（米）；rot 度；target 给了就让灯（-Z）对准它。自动 tag(role='light')。
    注意 glTF 只导出点光、聚光、平行光；面光(area)网页里没有。"""
    t = {"point": "POINT", "spot": "SPOT", "area": "AREA", "sun": "SUN"}[kind.lower()]
    ld = bpy.data.lights.new(name, t)
    ld.energy = power_w
    ld.color = mat.kelvin_rgb(color_k)
    if t in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    if t == "SPOT":
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = blend
    if t == "AREA":
        ld.shape = "DISK"
        ld.size = size
    if t == "SUN":
        ld.angle = math.radians(0.53)
    o = _new_obj(name, ld, coll, loc, rot)
    if target is not None:
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o["color_k"] = color_k
    tag(o, role="light", **tags)
    return o


WORLD_ALIASES = {"day": "晴天正午_少云", "noon": "晴天正午_少云", "正午": "晴天正午_少云",
                 "morning": "晴天上午_柔和", "上午": "晴天上午_柔和",
                 "dusk": "黄昏_金色", "sunset": "黄昏_金色", "黄昏": "黄昏_金色",
                 "night": "夜晚_星空", "夜晚": "夜晚_星空", "overcast": "阴天"}


def hdri_info(name="day"):
    cat = json.load(open(os.path.join(ROOT, "assets", "hdri", "catalog.json"), encoding="utf-8"))
    name = WORLD_ALIASES.get(name, name)
    for h in cat["hdris"]:
        if h["name"] == name:
            return h
    raise KeyError("没有天空『%s』，可选：%s 或别名 %s" % (name, [h["name"] for h in cat["hdris"]], list(WORLD_ALIASES)))


def world(name="day", strength=None, sun=False, sun_strength=4.0, rotation_deg=None):
    """天空：name = day/morning/dusk/night/overcast 或 hdri catalog 中文名；strength 不写按 catalog。
    EEVEE 默认会从 HDRI 自动提取太阳出阴影；sun=True 另放一盏太阳灯（方向按 catalog）并关掉提取，
    免得双太阳（Cycles 别开 sun，HDRI 里已有太阳）。返回 world。"""
    h = hdri_info(name)
    w = mat.world(h["name"], strength=strength, rotation_deg=rotation_deg)
    for o in [o for o in bpy.data.objects if o.get("role") == "sun"]:
        bpy.data.objects.remove(o, do_unlink=True)
    if sun and h.get("sun_dir_blender"):
        d = Vector(h["sun_dir_blender"])
        o = light("sun", tuple(d * 100), sun_strength, 5500 if h["sun_elevation_deg"] > 15 else 3200,
                  name="太阳", coll=bpy.context.scene.collection)
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        o["role"] = "sun"
        w.sun_threshold = 1e6
    return w


def camera(loc, target, lens=24.0, name="QA相机", set_active=True, clip_end=3000.0):
    """相机：从 loc 看向 target，lens 毫米。返回相机物体。"""
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = clip_end
    o = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector(loc)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if set_active:
        bpy.context.scene.camera = o
    return o


def qa_render(png, loc, target, lens=24.0, engine="BLENDER_EEVEE", res=(1600, 900), world="day", samples=None):
    """出一张检查图：放相机、设天空（world=None 保持现有）、渲染存 png。EEVEE 很快；要照片级用 'CYCLES'。"""
    sc = bpy.context.scene
    sc.render.engine = engine
    if world:
        globals()["world"](world)
    cam = camera(loc, target, lens)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    if engine == "BLENDER_EEVEE":
        sc.eevee.taa_render_samples = samples or 64
        sc.eevee.use_raytracing = True
        sc.eevee.use_shadows = True
    else:
        # Cycles 设备：GPU（Metal）单进程 9–13 GB，全机只许 1 个，要用 run_blender.py --gpu 拿 GPU 槽；
        # 普通槽里跑或设了 CASTLE_RENDER_DEVICE=CPU 就走 CPU（约 3 GB，慢）。
        dev = os.environ.get("CASTLE_RENDER_DEVICE", "").upper()
        slot = os.environ.get("CASTLE_SLOT_KIND", "")
        if dev != "CPU" and slot != "gpu":
            warn("Cycles 想用 GPU，但本进程不在 GPU 槽（CASTLE_SLOT_KIND=%s）：改走 CPU。正式出图请用 "
                 "run_blender.py --gpu" % (slot or "未设"))
            print("[kit] 设备警告：普通槽里请求了 Cycles GPU", flush=True)
            dev = "CPU"
        if dev == "CPU":
            sc.cycles.device = "CPU"
        else:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "METAL"
            prefs.get_devices()
            for dv in prefs.devices:
                dv.use = True
            sc.cycles.device = "GPU"
        log("Cycles 设备：%s" % sc.cycles.device)
        sc.cycles.samples = samples or 128
        sc.cycles.use_denoising = True
    os.makedirs(os.path.dirname(os.path.abspath(png)), exist_ok=True)
    sc.render.filepath = png
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    log("检查图 %s（%.1f 秒）" % (png, time.time() - t0))
    return png


def auto_views(coll=None, lens=24.0):
    """按集合包围盒给两个斜俯视检查机位 [(名字, loc, target, lens), ...]（西南、东北）。"""
    bb = bbox(coll)
    if bb is None:
        return []
    lo, hi = Vector(bb[0]), Vector(bb[1])
    c = (lo + hi) / 2
    r = max((hi - lo).length / 2, 1.0)
    dist = r * 2.2
    views = []
    for nm, ax, ay in (("西南俯视", -1, -1), ("东北俯视", 1, 1)):
        loc = c + Vector((ax * dist * 0.62, ay * dist * 0.62, dist * 0.55))
        views.append((nm, tuple(loc), tuple(c), lens))
    return views


# =========================================================================== 统计与检查
PREVIEW_COLL = "_外壳预览"     # room_preview 生成的参考外壳：export_glb / stats / zone_check / floating_check / bbox 一律跳过


def is_preview(o):
    """物体是不是 room_preview 生成的参考外壳。"""
    return bool(o.get("preview")) or any(c.get("castle_preview") for c in o.users_collection)


def _objs(coll=None):
    if coll is None:
        objs = list(bpy.context.scene.objects)
    else:
        objs = list(_coll(coll).all_objects)
    return [o for o in objs if not is_preview(o)]


def bbox(coll=None):
    """集合（含子集合）所有网格物体的世界包围盒 [[xmin,ymin,zmin],[xmax,ymax,zmax]]；空则 None。"""
    lo = [1e18] * 3
    hi = [-1e18] * 3
    hit = False
    for o in _objs(coll):
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            for i in range(3):
                lo[i] = min(lo[i], p[i])
                hi[i] = max(hi[i], p[i])
            hit = True
    return [lo, hi] if hit else None


def stats(coll=None):
    """统计：物体数、网格数（共用只算一次）、三角面（总数含实例、去重后）、材质、贴图、灯、替身、包围盒。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    tri_total = 0
    tri_unique = 0
    seen = set()
    mats, imgs = set(), set()
    n_mesh = n_light = 0
    ph = []
    for o in _objs(coll):
        if o.type == "LIGHT":
            n_light += 1
        if o.type != "MESH":
            continue
        n_mesh += 1
        ev = o.evaluated_get(dg)
        me = ev.data
        t = sum(len(p.vertices) - 2 for p in me.polygons)
        tri_total += t
        key = o.data.name if not o.modifiers else o.name
        if key not in seen:
            seen.add(key)
            tri_unique += t
        for m in o.data.materials:
            if m:
                mats.add(m.name)
                if m.node_tree:
                    for nd in m.node_tree.nodes:
                        if nd.type == "TEX_IMAGE" and nd.image:
                            imgs.add(nd.image.filepath)
        if o.get("role") == "placeholder":
            ph.append(o.name)
    return dict(objects=len(_objs(coll)), mesh_objects=n_mesh, unique_meshes=len(seen), tris_total=tri_total,
                tris_unique=tri_unique, materials=sorted(mats), n_materials=len(mats), n_images=len(imgs),
                lights=n_light, placeholders=ph, bbox=bbox(coll))


def zone_check(coll, module_code, tol=0.05, max_verts=20000):
    """检查集合里的物体是否都在本模块范围（总图 modules[].zones；没写 zones 用名下房间）。
    先看世界朝向包围盒 8 个角点：都在范围里就算过；有角点出界的，再按真顶点判（实例按各自变换后的顶点，
    修改器结果算在内；顶点多时等距抽样 max_verts 个），圆形/椭圆物体不再误报。tol 米容差。
    返回 {"ok":..,"outside":[{name, corners_out, of, verts_out, verts_checked, at}],"zones":n}。"""
    zones = plan.zones(module_code)
    bad = []
    dg = bpy.context.evaluated_depsgraph_get()

    def inside(p):
        return any(z["z"][0] - tol <= p.z <= z["z"][1] + tol and plan.point_in_polygon((p.x, p.y), z["polygon"], tol)
                   for z in zones)
    for o in _objs(coll):
        if o.type not in ("MESH", "LIGHT", "EMPTY") or o.get("role") == "sun":
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box] if o.type == "MESH" else [o.matrix_world.translation]
        out = sum(0 if inside(p) else 1 for p in pts)
        if not out:
            continue
        vout = vchk = None
        if o.type == "MESH":
            ev = o.evaluated_get(dg)
            vs = ev.data.vertices
            step = max(1, len(vs) // max_verts)
            mw = ev.matrix_world
            vchk = 0
            vout = 0
            for i in range(0, len(vs), step):
                vchk += 1
                if not inside(mw @ vs[i].co):
                    vout += 1
            if vout == 0:
                continue                              # 角点出界但真顶点都在范围里（圆、椭圆、斜放的东西）
        bad.append(dict(name=o.name, corners_out=out, of=len(pts), verts_out=vout, verts_checked=vchk,
                        at=[round(v, 2) for v in (o.matrix_world @ Vector((0, 0, 0)))]))
    return dict(ok=not bad, outside=bad, zones=len(zones))


FLOAT_SKIP_ROLES = ("light", "sun", "ceiling", "wall_mounted", "hanging", "sky", "water", "glass", "floor", "wall",
                    "window", "door", "trim", "roof", "arch")      # 挂墙/嵌墙/屋面构件（parts 的 role）不查悬空


def floating_check(coll=None, ground_z=0.0, tol=0.02, skip_roles=FLOAT_SKIP_ROLES):
    """找悬空物：每个顶层网格物体从底面 5 个点往下打射线，离下面的东西（或 ground_z 地坪）都超过 tol 米就算悬空。
    role 在 skip_roles 里的、或有属性 float_ok=True 的跳过（吊灯、挂墙、天花等）。返回 [{name, gap}]。"""
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    boxes = []
    for q in sc.objects:                      # 全场景网格的世界包围盒（判断「下面有东西的顶面贴着」）
        if q.type == "MESH":
            ws = [q.matrix_world @ Vector(c) for c in q.bound_box]
            boxes.append((q, min(p.x for p in ws), min(p.y for p in ws), max(p.x for p in ws), max(p.y for p in ws),
                          max(p.z for p in ws)))
    for o in _objs(coll):
        if o.type != "MESH" or o.parent is not None or o.get("float_ok") or o.get("role") in skip_roles:
            continue
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = Vector((min(p.x for p in ws), min(p.y for p in ws), min(p.z for p in ws)))
        hi = Vector((max(p.x for p in ws), max(p.y for p in ws), max(p.z for p in ws)))
        if lo.z - ground_z <= tol:
            continue
        if any(q is not o and abs(top - lo.z) <= tol and x0 <= hi.x and x1 >= lo.x and y0 <= hi.y and y1 >= lo.y
               for q, x0, y0, x1, y1, top in boxes):
            continue                          # 如桌面压在桌腿顶上（射线可能从腿之间穿过）
        cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
        dx, dy = (hi.x - lo.x) * 0.35, (hi.y - lo.y) * 0.35
        best = 1e9
        for x, y in ((cx, cy), (cx - dx, cy - dy), (cx + dx, cy - dy), (cx - dx, cy + dy), (cx + dx, cy + dy)):
            org = Vector((x, y, lo.z + 0.01))
            for _ in range(6):
                hit, loc, nrm, idx, ob, mtx = sc.ray_cast(dg, org, Vector((0, 0, -1)), distance=50.0)
                if not hit:
                    gap = lo.z - ground_z
                    break
                if ob is not None and ob.original is o:
                    org = loc - Vector((0, 0, 1e-4))
                    continue
                gap = lo.z - loc.z
                break
            else:
                gap = 1e9
            best = min(best, gap)
        if best > tol:
            out.append(dict(name=o.name, gap=round(best, 3)))
    return out


# =========================================================================== 存盘与导出
def save_blend(path):
    """存 .blend（压缩、相对路径）。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True)
    log("存 %s" % path)
    return path


def export_glb(path, coll=None, lights=True, anim=True, instancing=True, image_format="AUTO", jpeg_quality=85,
               cameras=False, root=None):
    """导出 glb（Y 朝上、应用修改器、extras、材质贴图、KHR_texture_transform、链接复制→EXT_mesh_gpu_instancing、动画、灯）。
    coll 给了只导这个集合（含子集合）里的物体。root="模块代码" 时导出期间把顶层物体临时挂到一个同名空物体下
    （glTF 里得到一个模块根节点；导出器只把同一父节点下的链接复制合成 GPU 实例，所以要实例化必须给 root）。
    返回 glb_info(path)。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    vl = bpy.context.view_layer
    vl.update()                                   # 新建物体要同步进视图层，不然 select_set 不生效
    objs = _objs(coll)
    names = set(o.name for o in objs)
    holder = None
    tops = []
    if root:
        holder = bpy.data.objects.new(root, None)
        _coll(coll).objects.link(holder)
        tops = [o for o in objs if o.parent is None or o.parent.name not in names]
        for o in tops:
            mw = o.matrix_world.copy()
            o.parent = holder
            o.matrix_world = mw
        names.add(holder.name)
        if holder.get("module") is None:
            holder["module"] = root
        vl.update()
    try:
        use_sel = coll is not None or any(is_preview(o) for o in vl.objects)   # 场景里有预览外壳时也只导选中
        if use_sel:
            for o in vl.objects:
                o.select_set(o.name in names)
        bpy.ops.export_scene.gltf(
            filepath=path, export_format="GLB", use_selection=use_sel, export_yup=True, export_apply=True,
            export_extras=True, export_lights=lights, export_gpu_instances=instancing, export_animations=anim,
            export_image_format=image_format, export_jpeg_quality=jpeg_quality, export_cameras=cameras,
            export_materials="EXPORT", export_texcoords=True, export_normals=True)
    finally:
        if holder is not None:
            for o in tops:
                mw = o.matrix_world.copy()
                o.parent = None
                o.matrix_world = mw
            bpy.data.objects.remove(holder, do_unlink=True)
            vl.update()
    info = glb_info(path)
    log("导出 %s：%.2f MB，节点 %d，网格 %d，实例节点 %d，贴图 %d，扩展 %s" % (
        path, info["size_mb"], info["nodes"], info["meshes"], info["instanced_nodes"], info["images"],
        ",".join(info["extensionsUsed"])))
    return info


def glb_info(path):
    """读 glb 的 JSON 头（不需要 bpy）：扩展、节点/网格/实例/贴图/动画数、带 extras 的节点数、用了 KHR_texture_transform 的贴图槽数。"""
    with open(path, "rb") as f:
        head = f.read(12)
        magic, ver, total = struct.unpack("<4sII", head)
        if magic != b"glTF":
            raise ValueError("不是 glb：%s" % path)
        clen, ctype = struct.unpack("<II", f.read(8))
        js = json.loads(f.read(clen).decode("utf-8"))
    nodes = js.get("nodes", [])
    inst = [n for n in nodes if "EXT_mesh_gpu_instancing" in n.get("extensions", {})]
    n_inst = 0
    for n in inst:
        acc = n["extensions"]["EXT_mesh_gpu_instancing"]["attributes"]
        first = next(iter(acc.values()))
        n_inst += js["accessors"][first]["count"]
    ktt = 0

    def walk(x):
        nonlocal ktt
        if isinstance(x, dict):
            if "KHR_texture_transform" in x.get("extensions", {}):
                ktt += 1
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(js.get("materials", []))
    return dict(path=path, size_mb=round(os.path.getsize(path) / 1e6, 3), extensionsUsed=js.get("extensionsUsed", []),
                nodes=len(nodes), meshes=len(js.get("meshes", [])), materials=len(js.get("materials", [])),
                images=len(js.get("images", [])), animations=len(js.get("animations", [])),
                nodes_with_extras=sum(1 for n in nodes if n.get("extras")),
                materials_with_extras=sum(1 for m in js.get("materials", []) if m.get("extras")),
                instancing_nodes=len(inst), instanced_nodes=n_inst, texture_transform_slots=ktt,
                lights=len(js.get("extensions", {}).get("KHR_lights_punctual", {}).get("lights", [])))


# =========================================================================== 建模脚本用的小帮手
def parse_args(extra=None):
    """解析 Blender 命令行 `--` 之后的参数：--quick（少出图）、--no-export、--no-render、--plan 路径、
    --out 目录。extra=[(名字, 默认值), ...] 可加自定义参数。返回 argparse.Namespace。"""
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="快速：只出 1 张检查图、低采样")
    ap.add_argument("--no-export", action="store_true", help="不导出 glb")
    ap.add_argument("--no-render", action="store_true", help="不出检查图")
    ap.add_argument("--plan", default=None, help="总图路径（默认 CASTLE_PLAN 或 00-设计/master_plan.json）")
    ap.add_argument("--out", default=os.path.join(ROOT, "blender", "out"), help="输出目录")
    for nm, dv in extra or []:
        ap.add_argument("--" + nm, default=dv)
    a = ap.parse_args(argv)
    if a.plan:
        plan.load(a.plan)
    return a


def finish(code, coll, args=None, views=None, render_engine="BLENDER_EEVEE", world_name="day", ground_z=0.0,
           qa_dir=None):
    """收尾一条龙：补 module 标签 → 统计/越界/悬空检查写 <out>/<CODE>.stats.json → 存 <CODE>.blend →
    导出 <CODE>.glb → 出检查图到 qa/modules/<CODE>/。views=[(名字, loc, target, lens)]，不给用 auto_views。
    返回 stats 字典。"""
    out_dir = getattr(args, "out", None) or os.path.join(ROOT, "blender", "out")
    qa_dir = qa_dir or os.path.join(ROOT, "qa", "modules", code)
    tag_all(coll, module=code)
    st = stats(coll)
    try:
        st["zone_check"] = zone_check(coll, code)
    except plan.PlanError as e:
        st["zone_check"] = dict(ok=None, error=str(e))
        warn("越界检查没做成：%s" % e)
    st["floating"] = floating_check(coll, ground_z=ground_z)
    st["warnings"] = list(WARNINGS)
    st["code"] = code
    st["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    blend = save_blend(os.path.join(out_dir, code + ".blend"))
    if not getattr(args, "no_export", False):
        st["glb"] = export_glb(os.path.join(out_dir, code + ".glb"), coll, root=code)
    renders = []
    if not getattr(args, "no_render", False):
        vs = views or auto_views(coll)
        if getattr(args, "quick", False):
            vs = vs[:1]
        for nm, loc, tgt, lens in vs:
            renders.append(qa_render(os.path.join(qa_dir, nm + ".png"), loc, tgt, lens, render_engine, world=world_name,
                                     samples=16 if getattr(args, "quick", False) else None))
    st["renders"] = renders
    st["blend"] = blend
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, code + ".stats.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    zc = st["zone_check"]
    log("%s 完成：三角面 %d（去重 %d），材质 %d，越界 %s，悬空 %d，替身 %d，警告 %d；统计 %s" % (
        code, st["tris_total"], st["tris_unique"], st["n_materials"],
        "未查" if zc.get("ok") is None else len(zc["outside"]), len(st["floating"]), len(st["placeholders"]),
        len(WARNINGS), p))
    return st


# =========================================================================== 房间外壳预览（只看不导出）
def _preview_coll():
    c = bpy.data.collections.get(PREVIEW_COLL)
    if c is None:
        c = bpy.data.collections.new(PREVIEW_COLL)
    if c.name not in bpy.context.scene.collection.children.keys():
        bpy.context.scene.collection.children.link(c)
    c["castle_preview"] = True
    return c


def _place_on_wall(o, op, w2, thickness, poly_cy):
    """把在 XY 平面里按洞口轮廓拉伸出的板（原点在包围盒中心）立到洞口上（同 opening_fill 的摆法）。"""
    ang = math.atan2(w2["dir"][1], w2["dir"][0])
    nl = Vector((-math.sin(ang), math.cos(ang), 0.0))
    d = Vector((math.cos(ang), math.sin(ang), 0.0))
    off = float(op["center_offset"]) * w2.get("_k", 1.0)
    base = Vector((w2["p0"][0], w2["p0"][1], 0.0)) + d * off
    zb = float(op["bottom_center"][2])
    o.rotation_euler = (math.radians(90.0), 0.0, ang)
    o.location = base + nl * (thickness / 2) + Vector((0, 0, zb + poly_cy))
    uv_world_box(o)


def room_preview(rooms=None, level=None, bbox=None, world_name="day", fills=True, ceiling=True, errata=True):
    """房间外壳预览：照总图（套 00-设计/总图改动.md：plan.walls_fixed）当场生成这几间的墙（带门窗洞）、
    洞里的简单框和玻璃 / 门板、结构楼板（顶 = floor_z − 0.03）、吊顶参考面（底 = ceiling_z），窗外给 HDRI 天空。
    rooms = 房间 id / id 列表；或给 level（+ bbox=[x0,y0,x1,y1]，取形心在框里的房间）。
    全部放进集合「_外壳预览」并打 preview 标记：export_glb、stats、zone_check、floating_check、bbox 一律跳过它。
    只给检查图用（室内块在完整房间里看效果）。返回集合；同一间重复调用会先删掉旧的再建。"""
    t0 = time.time()
    if isinstance(rooms, str):
        ids = [rooms]
    elif rooms:
        ids = list(rooms)
    else:
        if level is None:
            raise ValueError("room_preview 要给 rooms（房间 id）或 level（+ bbox）")
        ids = []
        for r in plan.rooms(level=level):
            cx, cy = r["_centroid"]
            if bbox is None or (bbox[0] <= cx <= bbox[2] and bbox[1] <= cy <= bbox[3]):
                ids.append(r["id"])
    c = _preview_coll()
    for o in list(c.objects):                      # 重建：先清掉同名房间的旧预览
        if o.get("preview_room") in ids or o.get("preview_room") == "*":
            bpy.data.objects.remove(o, do_unlink=True)
    global _DEFAULT_COLL
    prev = _DEFAULT_COLL
    _DEFAULT_COLL = c
    made = []
    done = set()
    try:
        for rid in ids:
            r = plan.room(rid)
            poly = r["polygon"]
            fz, cz = plan.room_z(r)
            o = polygon_floor(poly, fz - 0.03, 0.25, "混凝土_光面", "预览_楼板_" + rid)
            made.append((o, rid, "floor"))
            if ceiling and cz is not None:
                made.append((polygon_floor(poly, cz + 0.02, 0.02, "乳胶漆_白", "预览_吊顶_" + rid), rid, "ceiling"))
            walls = plan.walls_fixed(r["level"]) if errata else plan.walls(r["level"])
            ends = {}
            for wq in walls:                              # 端点 → 相连的墙（算墙角伸出量用）
                for key in ("p0", "p1"):
                    ends.setdefault((round(wq[key][0], 2), round(wq[key][1], 2)), []).append(wq)

            def ext_at(w2, key):
                """墙端伸出量：和相邻墙的转角 φ，伸 max(厚)/2·tan(φ/2)（直角 = 半厚，直线 = 0，多边形塔很小）。"""
                pt = (round(w2[key][0], 2), round(w2[key][1], 2))
                best = 0.0
                for wo in ends.get(pt, []):
                    if wo is w2:
                        continue
                    c = abs(w2["dir"][0] * wo["dir"][0] + w2["dir"][1] * wo["dir"][1])
                    phi = math.acos(max(-1.0, min(1.0, c)))
                    best = max(best, max(float(w2["thickness"]), float(wo["thickness"])) / 2 * math.tan(min(phi, math.radians(89.9)) / 2))
                return min(best, float(w2["thickness"]) / 2 + 0.2)
            for w2 in walls:
                if rid not in (w2.get("rooms") or []) or w2["id"] in done:
                    continue
                done.add(w2["id"])
                k = w2.get("_k", 1.0)
                ops = []
                for op in plan.openings(wall_id=w2["id"]):
                    op2 = dict(op)
                    op2["offset"] = float(op["center_offset"]) * k
                    ops.append(op2)
                t = float(w2["thickness"])
                mx, my = (w2["p0"][0] + w2["p1"][0]) / 2, (w2["p0"][1] + w2["p1"][1]) / 2
                probe = (mx + w2["normal"][0] * (t / 2 + 0.3), my + w2["normal"][1] * (t / 2 + 0.3))
                left_in = plan.point_in_polygon(probe, poly)
                ext = "outside" in (w2.get("rooms") or [])
                inner, outer = "乳胶漆_米白", ("石灰岩_米白" if ext else "乳胶漆_米白")
                if w2.get("kind") == "glass":
                    mats = ("玻璃_清",)
                else:
                    mats = ((inner, outer) if left_in else (outer, inner)) + ("乳胶漆_米白",)
                try:
                    wo = wall(w2["p0"], w2["p1"], w2["z"][0], w2["z"][1], t, ops, mat=mats, name="预览_墙_" + w2["id"],
                              extend=(ext_at(w2, "p0"), ext_at(w2, "p1")))
                except ValueError as e:              # 洞口和改动后的墙对不上：不开洞，照建墙并记警告
                    warn("预览墙 %s 开洞失败（%s），改成不开洞" % (w2["id"], e))
                    wo = wall(w2["p0"], w2["p1"], w2["z"][0], w2["z"][1], t, [], mat=mats, name="预览_墙_" + w2["id"])
                made.append((wo, rid, "wall"))
                if not fills:
                    continue
                for op in ops:
                    kind = op.get("kind")
                    if kind in ("arch", "open"):
                        continue
                    shape = op.get("shape") if op.get("shape") in ("arch", "round", "rect") else "rect"
                    wdt, hgt = float(op["width"]), float(op["height"])
                    if kind == "door" and shape == "round":
                        continue                              # 月洞门：留空，不放门板
                    if kind == "door":
                        poly2 = arch_outline(wdt - 0.02, hgt - 0.01, 12, shape, 0.0)
                        leaf = extrude_polygon(poly2, -0.02, 0.02, "漆_白_半光", "预览_门_" + op["id"])
                        cy = (min(q[1] for q in poly2) + max(q[1] for q in poly2)) / 2
                        _place_on_wall(leaf, op, w2, 0.0, cy)
                        made.append((leaf, rid, "door"))
                        continue
                    fw = 0.06
                    outer_p = arch_outline(wdt, hgt, 12, shape, 0.0)
                    cy = (min(q[1] for q in outer_p) + max(q[1] for q in outer_p)) / 2
                    if float(op.get("sill", 0) or 0) > 1e-4 or kind == "window":
                        inner_p = arch_outline(wdt - 2 * fw, hgt - 2 * fw, 12, shape, fw)
                        fr = extrude_polygon(outer_p, -0.035, 0.035, "漆金属_黑", "预览_框_" + op["id"], holes=[inner_p])
                        _place_on_wall(fr, op, w2, 0.0, cy)
                        made.append((fr, rid, "window"))
                        gp = inner_p
                    else:
                        gp = arch_outline(wdt - 0.04, hgt - 0.02, 12, shape, 0.0)
                    gcy = (min(q[1] for q in gp) + max(q[1] for q in gp)) / 2
                    gl = extrude_polygon(gp, -0.006, 0.006, "玻璃_清", "预览_玻璃_" + op["id"])
                    _place_on_wall(gl, op, w2, 0.0, gcy)
                    made.append((gl, rid, "glass"))
    finally:
        _DEFAULT_COLL = prev
    for o, rid, role in made:
        o["preview"] = True
        o["preview_room"] = rid
        o["role"] = role
    if world_name and bpy.context.scene.world is None:
        world(world_name)
    log("外壳预览 %s：%d 个物体，%.1f 秒" % (",".join(ids), len(made), time.time() - t0))
    return c


def clear_preview():
    """删掉全部外壳预览。"""
    c = bpy.data.collections.get(PREVIEW_COLL)
    if c is not None:
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)


# =========================================================================== 第二套 UV（光照图）
LIGHTMAP_UV = "UV_光照"


def lightmap_uv(target=None, name=LIGHTMAP_UV, resolution=2048, margin_px=8, angle_deg=66.0, group_by_room=False):
    """一键第二套 UV（烘焙光照图用）：给物体加名为 UV_光照 的第二套 UV，自动展开并把同一组物体排进同一张图
    （默认一组 = 传进来的全部物体，约每间一张 2K 图；group_by_room=True 时按物体的 room 标签分组，每组一张）。
    margin_px = 岛间留缝（按 resolution 像素算）。第一套 UV（UVMap，贴图用）保持「渲染用」不变，
    导出 glb 时第一套是 TEXCOORD_0、第二套是 TEXCOORD_1。
    链接复制（实例）共用网格，所以共用同一块光照 UV：实例保住了，但烘出来的光照也一样——
    要每份光照不同就先 dup(..., linked=False)。target：物体 / 物体列表 / 集合 / None（整个场景，跳过预览外壳）。
    返回 {groups, meshes, objects, seconds}。"""
    t0 = time.time()
    if target is None:
        objs = _objs(None)
    elif isinstance(target, (bpy.types.Collection, str)):
        objs = _objs(target)
    elif isinstance(target, bpy.types.Object):
        objs = [target]
    else:
        objs = list(target)
    inview = set(o.name for o in bpy.context.view_layer.objects)
    objs = [o for o in objs if o.type == "MESH" and not is_preview(o) and len(o.data.polygons) and o.name in inview]
    groups = {}
    for o in objs:
        key = (o.get("room") or "_") if group_by_room else "_"
        groups.setdefault(key, []).append(o)
    vl = bpy.context.view_layer
    vl.update()
    n_mesh = 0
    for key, grp in groups.items():
        reps = []
        seen = set()
        for o in grp:                               # 共用网格只展一次（实例保住）
            if o.data.name in seen:
                continue
            seen.add(o.data.name)
            reps.append(o)
        for o in reps:
            me = o.data
            if len(me.uv_layers) == 0:
                uv_world_box(o)
            base = me.uv_layers[0]
            base.active_render = True
            lm = me.uv_layers.get(name) or me.uv_layers.new(name=name)
            me.uv_layers.active = lm
        for o in vl.objects:
            o.select_set(False)
        for o in reps:
            o.select_set(True)
        vl.objects.active = reps[0]
        with bpy.context.temp_override(active_object=reps[0], object=reps[0], selected_objects=reps,
                                       selected_editable_objects=reps):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=margin_px / float(resolution),
                                     area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in reps:
            me = o.data
            me.uv_layers.active = me.uv_layers[0]
            me.uv_layers[0].active_render = True
            o.select_set(False)
        n_mesh += len(reps)
    dt = time.time() - t0
    log("第二套 UV「%s」：%d 组、%d 个网格、%d 个物体，%.1f 秒" % (name, len(groups), n_mesh, len(objs), dt))
    return dict(groups=len(groups), meshes=n_mesh, objects=len(objs), seconds=round(dt, 2))

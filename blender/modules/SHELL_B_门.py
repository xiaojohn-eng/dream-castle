# -*- coding: utf-8 -*-
"""第 6 版：门扇拆成单独节点（接口约定 00-设计/第 6 版-模型互动接口约定.md 第二节）。

公用构件库一个字不改：借它建零件，合网格之前按零件名分成「框」和「扇」。
节点：门框留原名（名字和键不动，同尺寸照旧共用网格）；门扇 <原名>_扇 / _扇左 / _扇右，
原点 = 合页边门底，每扇一份自己的网格（链接复制会被导成 GPU 实例，名字和属性全丢）。
开向、角度、推拉距离来自 SHELL_B_开门.json（qa/modules/SHELL_A/r5/查开门.py 按各块模型逐扇算出）。
本地坐标沿用原构件：原点 = 洞口底边中点，-Y 朝外（室内门朝总图 left 那一间）。"""
import json
import math
import os
import re

import bpy
from mathutils import Vector, Matrix

import kit
import parts
import SHELL_B_开门改

SW = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "SHELL_B_开门.json"), encoding="utf-8"))
for _k, _v in SHELL_B_开门改.改.items():
    SW.setdefault(_k, {}).update(_v)
_CACHE = {}
REP = []
FRENCH_LEAF = ("门扇", "门扇玻璃", "踢脚凸板", "门格条", "把手座", "把手")
INNER_LEAF = ("门扇", "凸板", "执手座", "执手")
BRASS = "黄铜_拉丝"


def reset():
    _CACHE.clear()
    REP.clear()


def base_name(o):
    return o.name.split(".")[0]


def _mirror(me):
    """左右镜像出一份新网格（本地 x 取反，面朝向翻回来）。"""
    m = me.copy()
    m.name = me.name + "_镜"
    m.transform(Matrix.Scale(-1.0, 4, (1.0, 0.0, 0.0)))
    m.flip_normals()
    return m


def center_x(o):
    xs = [(o.matrix_world @ v.co).x for v in o.data.vertices]
    return (min(xs) + max(xs)) / 2


def _join(objs, name):
    """parts._join_tmp 的同款做法，只是合一部分零件。"""
    tc = parts._tmp()
    base = bpy.data.objects.new("构件_" + name, bpy.data.meshes.new("构件_" + name))
    tc.objects.link(base)
    bpy.context.view_layer.update()
    sel = objs + [base]
    with bpy.context.temp_override(active_object=base, object=base, selected_objects=sel, selected_editable_objects=sel):
        bpy.ops.object.join()
    me = base.data
    me.name = "构件_" + name
    if me.uv_layers:
        uv = me.uv_layers.get("UVMap") or me.uv_layers[0]
        me.uv_layers.active = uv
        uv.active_render = True
    while len(me.materials) and me.materials[0] is None:
        me.materials.pop(index=0)
    bpy.data.objects.remove(base, do_unlink=True)
    return me


def split(key, builder, classify, name):
    """建零件 → 按 classify(obj) 分组（"F" = 框，"L0"/"L1" = 本地 -x/+x 那一扇）→ 每组合成一个网格。"""
    if key in _CACHE:
        return _CACHE[key]
    prev = kit._DEFAULT_COLL
    tc = parts._tmp()
    kit.use(tc)
    try:
        builder()
    finally:
        kit._DEFAULT_COLL = prev
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in list(tc.objects):
        if o.type == "MESH" and o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            o.modifiers.clear()
            o.data = me
    bpy.context.view_layer.update()
    groups = {}
    for o in [o for o in tc.objects if o.type == "MESH"]:
        groups.setdefault(classify(o), []).append(o)
    meshes = {g: _join(v, "%s_%s" % (name, g)) for g, v in sorted(groups.items())}
    for o in list(tc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    _CACHE[key] = meshes
    return meshes


def node(name, me, loc, yaw_deg, role, tags, part=None, lod=None):
    """按原件的样子放一个节点；me=None 时是空节点（名字和键照旧）。"""
    o = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(o)
    o.location = Vector(loc)
    o.rotation_euler = kit._rot(float(yaw_deg))
    kit.tag(o, role=role, **tags)
    if part:
        o["part"] = part
        o["lod"] = lod
        o["tris"] = parts._tris(me) if me is not None else 0
    return o


def label(op, kind):
    if kind == "glass_wall":
        return "宠物角玻璃门"
    return re.sub(r"（[^）]*）", "", op.get("name_zh") or "门")


def hang(frame, meshes, op, loc, yaw, tags, pivots, yc):
    """挂门扇。pivots = {组: (合页/滑动边的本地 x, hs)}，hs=+1 合页在扇的 -x 边。"""
    d = SW[op["id"]]
    two = len(pivots) == 2
    out = []
    for g in sorted(pivots):
        px, hs = pivots[g]
        side = 0 if g == "L0" else 1
        if two:
            left = (side == 0) == (d.get("viewer", "m") == "m")
            suffix = "_扇左" if left else "_扇右"
        else:
            suffix = "_扇"
        extra = 0.0
        ex = {}
        if d.get("slide"):
            to = (-1 if side == 0 else 1) if d.get("double") else d["dir"]     # 往本地哪边滑
            extra = 180.0 if to < 0 else 0.0                                    # 让节点自己的 +X = 滑的方向
            ex = dict(x_move="slide", x_slide_dist=float(d["dist"]))
        else:
            ex = dict(x_move="swing", x_open_deg=float(d["sgn"] * hs * d["deg"]))
        me = meshes[g].copy()
        me.name = frame.name + suffix
        py = float(d.get("pivot_y", yc))          # 朝外开的门把合页轴挪到外墙面（关着时门板位置不变）
        me.transform(Matrix.Rotation(-math.radians(extra), 4, "Z") @ Matrix.Translation(Vector((-px, -py, 0.0))))
        w = Vector(loc) + Matrix.Rotation(math.radians(yaw), 3, "Z") @ Vector((px, py, 0.0))
        o = bpy.data.objects.new(frame.name + suffix, me)
        kit._coll(None).objects.link(o)
        o.location = w
        o.rotation_euler = kit._rot(float(yaw + extra))
        tg = {k: v for k, v in tags.items() if k in ("room", "level", "x_opening")}
        kit.tag(o, role="door", anim="door", label_zh=label(op, op["kind"]), **dict(tg, **ex))
        o["x_frame"] = frame.name
        out.append(o)
    REP.append(dict(id=op["id"], name=label(op, op["kind"]), frame=frame.name, leaves=[o.name for o in out],
                    move="slide" if d.get("slide") else "swing", open_deg=[o.get("x_open_deg") for o in out],
                    slide_dist=d.get("dist"), clear_vis=d.get("clear_vis"), clear_col=d.get("clear_col")))
    return out


# ------------------------------------------------------------------ 借公用库建法式落地门、室内门
def _lib_call(fn, grab):
    """调 parts 的门构件，但把它最后那步「合成一个物体」换成 grab(name, key, builder, loc, rot, coll, role, lod, tags)。"""
    orig = parts._component
    parts._component = grab
    try:
        return fn()
    finally:
        parts._component = orig


def french(op, W, H, t, arch, lod, loc, yaw, name, tags, extra=None, fan=False):
    """法式落地门、后门：框留原名；两扇各一个节点。extra(组字典) = 在扇上追加零件（防撞条）。"""
    def grab(nm, key, builder, loc_, rot_, coll, role, lod_, tg):
        def build():
            builder()
            if extra:
                extra()
            if fan and lod != "near":        # 拱顶扇形白格条（库里只有近景档带），尺寸照库
                fw = 0.08
                r, tz, gy = (W - 2 * fw) / 2, H - W / 2, min(0.12, t * 0.4) + 0.04
                for a in (30, 60, 90, 120, 150):
                    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                    parts._bx((r - 0.02, 0.03, 0.025), (ca * (r - 0.02) / 2, gy - 0.01, tz + sa * (r - 0.02) / 2),
                              parts.FRAME, "扇形条", rot=(0, -a, 0))

        def cls(o):
            if o.get("_门"):
                return o["_门"]
            if base_name(o) in FRENCH_LEAF:
                return "L0" if center_x(o) < 0 else "L1"
            return "F"
        meshes = split(key + ("|band" if extra else "") + ("|fan" if fan else ""), build, cls, nm)
        frame = node(nm, meshes["F"], loc_, rot_, role, tg, nm, lod_)
        fd = min(0.12, t * 0.4)
        wi = W - 0.16
        hang(frame, meshes, op, loc_, rot_, tg, {"L0": (-wi / 2 + 0.005, 1), "L1": (wi / 2 - 0.005, -1)}, fd + 0.04)
        return frame
    return _lib_call(lambda: parts.french_door(W, H, t, arch=arch, lod=lod, loc=loc, rot_deg=yaw, name=name, **tags), grab)


def interior(op, W, H, t, lod, loc, yaw, name, tags):
    """室内门（电脑版）：门套线、包框、合页留原名；宽 1.6 起分两扇（合页在两边，执手靠中缝）。"""
    double = len(SW[op["id"]].get("leaves", [])) == 2 or "双开" in (op.get("name_zh") or "")

    def grab(nm, key, builder, loc_, rot_, coll, role, lod_, tg):
        lw, lh, yc = W - 0.05, H - 0.03, t / 2

        def build():
            builder()
            if not double:
                return
            tc = parts._tmp()
            for o in [o for o in tc.objects if base_name(o) in INNER_LEAF]:
                bpy.data.objects.remove(o, do_unlink=True)
            for s in (-1, 1):
                x0, x1 = (-lw / 2, -0.003) if s < 0 else (0.003, lw / 2)
                made = [parts._bx((x1 - x0, 0.04, lh), ((x0 + x1) / 2, yc, lh / 2 + 0.008), parts.FRAME, "门扇", bevel=0.003)]
                if lod_ == "near":
                    pw = (lw - 0.36) / 2
                    for side in (-1, 1):
                        for z0, z1 in ((0.18, lh * 0.42), (lh * 0.42 + 0.14, lh - 0.16)):
                            made.append(parts._bx((pw, 0.01, z1 - z0), (s * (pw / 2 + 0.06), yc + side * 0.022, (z0 + z1) / 2),
                                                  parts.FRAME, "凸板", bevel=0.004))
                for side in (-1, 1):
                    hx = s * 0.1
                    made.append(parts._bx((0.035, 0.012, 0.16), (hx, yc + side * 0.026, 1.0), BRASS, "执手座"))
                    made.append(kit.cylinder(0.009, 0.11, (hx, yc + side * 0.05, 1.03), (0, 90 * s, 0), BRASS, "执手",
                                             segments=8))
                for o in made:
                    o["_门"] = "L0" if s < 0 else "L1"
            for z in (0.25, H / 2, H - 0.25):
                kit.cylinder(0.008, 0.1, (W / 2 - 0.03, yc - 0.022, z - 0.05), None, BRASS, "合页", segments=8)

        def cls(o):
            if o.get("_门"):
                return o["_门"]
            return "L0" if base_name(o) in INNER_LEAF else "F"
        meshes = split(key + ("|double" if double else ""), build, cls, nm)
        frame = node(nm, meshes["F"], loc_, rot_, role, tg, nm, lod_)
        d = SW[op["id"]]
        if double:
            pv = {"L0": (-lw / 2, 1), "L1": (lw / 2, -1)}
        elif d.get("flip"):                                    # 换合页边：门框、门扇左右镜像（执手、合页跟着换）
            pv = {"L0": (lw / 2, -1)}
            meshes = {g: _mirror(m) for g, m in meshes.items()}
            frame.data = meshes["F"]
        else:
            pv = {"L0": (-lw / 2, 1)}
        hang(frame, meshes, op, loc_, rot_, tg, pv, yc)
        return frame
    return _lib_call(lambda: parts.interior_door(W, H, t, lod=lod, loc=loc, rot_deg=yaw, name=name, **tags), grab)


def interior_mobile(op, W, H, t, loc, yaw, name, tags, boxes, mat_name):
    """手机版室内门：原件本来就只有一块门板，原名留成空节点（名字和键照旧），门板单独成节点。"""
    double = "双开" in (op.get("name_zh") or "")
    lw = W - 0.04

    def build():
        spans = [(-lw / 2, -0.003, "L0"), (0.003, lw / 2, "L1")] if double else [(-lw / 2, lw / 2, "L0")]
        for x0, x1, g in spans:
            o = boxes("门扇", [(((x0 + x1) / 2, t / 2, H / 2), (x1 - x0, 0.04, H - 0.02), 0)], mat_name)
            o["_门"] = g
    meshes = split("idoor_m|%.3f|%.3f|%.3f|%d" % (W, H, t, double), build, lambda o: o["_门"], name)
    frame = node(name, None, loc, yaw, "door", tags)
    pv = {"L0": (-lw / 2, 1), "L1": (lw / 2, -1)} if double else {"L0": (-lw / 2, 1)}
    if not double and SW[op["id"]].get("flip"):
        pv = {"L0": (lw / 2, -1)}
    hang(frame, meshes, op, loc, yaw, tags, pv, t / 2)
    return frame


# ------------------------------------------------------------------ 本脚本自己建的门（实木门、玻璃门、玻璃墙上的门）
def own(op, builder, key, name, loc, yaw, role, tags, pivots, yc):
    """builder 把零件建在临时集合里，扇的零件带 o["_门"]="L0"/"L1"。"""
    meshes = split(key, builder, lambda o: o.get("_门", "F"), name)
    frame = node(name, meshes.get("F"), loc, yaw, role, tags)
    hang(frame, meshes, op, loc, yaw, tags, pivots, yc)
    return frame

# -*- coding: utf-8 -*-
"""
parts.py —— 梦想城堡别墅 · 建筑构件库（大家共用；改它会影响每一块，改完把各块都重跑一遍）

    import parts
    w = parts.castle_window(1.2, 2.1, wall_t=0.6, arch=True, loc=(x, y, z), rot_deg=0)

约定
- 单位米。挂墙构件（窗、门、壁柱、拱券、护墙板……）的本地坐标：原点 = 洞口底边中点（或构件底边中点），
  落在墙的「外表面」上；-Y = 朝外（朝看的人），+Y = 往墙里，Z 朝上，+X = 站在外面看时的右手。
  rot_deg=0 时构件朝南（-Y），正好贴南立面。别的朝向用 yaw_for_outward(外法线) 或 on_opening()。
- 每个构件合成一个多材质网格并按参数缓存：参数相同再调用就是链接复制，导出成 GPU 实例（几十扇同样的窗很省）。
- lod="near"（近景，细节全）/"far"（远景，省三角形）。TRI 里记了每个构件每档的三角形数。
- 自动：米制 UV、石材/木作倒角、tag(role=…, part=…)。
说明书：同目录 构件库说明.md。
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import kit   # noqa: E402
import mat   # noqa: E402

TRI = {}          # {构件名: {"near": 三角形数, "far": ...}}（按第一次建出的那份记）
_CACHE = {}       # 参数键 -> 网格
TMP = "_构件临时"

STONE = "石灰岩_光面"
WALL_STONE = "石灰岩_米白"
FRAME = "漆_白_半光"
IRON = "铸铁_黑"
GOLD = "金属_金色_亮"
SLATE = "板岩瓦_蓝灰"
GLASS = "玻璃_清"

# 板岩瓦贴图（grey_roof_tiles_02，1.5 m 一张）实测：每张 11 层瓦，层距 0.13636 m，层台阶在 v = 0.0854（从底算）
SLATE_COURSE = 1.5 / 11
SLATE_PHASE = 0.0854 * 1.5


# =========================================================================== 内部工具
def _tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def _tmp():
    c = bpy.data.collections.get(TMP)
    if c is None:
        c = bpy.data.collections.new(TMP)
    if c.name not in bpy.context.scene.collection.children.keys():
        bpy.context.scene.collection.children.link(c)
    return c


def _join_tmp(name):
    """把临时集合里的零件烘修改器、合成一个网格（构件本地坐标），返回网格。"""
    tc = _tmp()
    objs = [o for o in tc.objects if o.type == "MESH"]
    vl = bpy.context.view_layer
    vl.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            o.modifiers.clear()
            o.data = me
    base = bpy.data.objects.new("构件_" + name, bpy.data.meshes.new("构件_" + name))
    tc.objects.link(base)
    vl.update()
    sel = objs + [base]
    with bpy.context.temp_override(active_object=base, object=base, selected_objects=sel, selected_editable_objects=sel):
        bpy.ops.object.join()
    me = base.data
    me.name = "构件_" + name
    if me.uv_layers:                       # 合并后 UV 层不是「渲染用」层，贴图会全取到一个点：设回来
        uv = me.uv_layers.get("UVMap") or me.uv_layers[0]
        me.uv_layers.active = uv
        uv.active_render = True
    while len(me.materials) and me.materials[0] is None:     # 合并底板带来的空材质槽（没有面用它）
        me.materials.pop(index=0)
    bpy.data.objects.remove(base, do_unlink=True)
    for o in list(tc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    return me


def _component(name, key, builder, loc, rot_deg, coll, role, lod, tags):
    """构件通用外壳：按 key 缓存网格；第一次调用 builder() 在临时集合里搭零件再合成。"""
    me = _CACHE.get(key)
    if me is not None:
        try:
            me.name
        except ReferenceError:
            me = None
    if me is None:
        prev = kit._DEFAULT_COLL
        kit.use(_tmp())
        try:
            builder()
        finally:
            kit._DEFAULT_COLL = prev
        me = _join_tmp(name)
        _CACHE[key] = me
        TRI.setdefault(name, {})
        TRI[name].setdefault(lod, _tris(me))
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    o.location = Vector(loc)
    o.rotation_euler = kit._rot(rot_deg)
    kit.tag(o, role=role, **tags)
    o["part"] = name
    o["lod"] = lod
    o["tris"] = _tris(me)
    return o


def _root(name, loc, rot_deg, coll, role, tags):
    r = bpy.data.objects.new(name, None)
    kit._coll(coll).objects.link(r)
    r.location = Vector(loc)
    r.rotation_euler = kit._rot(rot_deg)
    kit.tag(r, role=role, **tags)
    r["part"] = name
    return r


def _child(o, parent):
    o.parent = parent
    return o


def _k(*a):
    return "|".join(str(round(x, 4)) if isinstance(x, float) else str(x) for x in a)


def _xz_plate(outer, y0, y1, m, name="板", holes=None):
    """立面上的板：outer=[(x,z)…] 轮廓（可带洞），厚度方向占 y0..y1（y0<y1）。"""
    o = kit.extrude_polygon(outer, -y1, -y0, m, name, holes=holes)
    me = o.data
    me.transform(Matrix.Translation(o.location))
    me.transform(Matrix.Rotation(math.radians(90.0), 4, "X"))     # (x,y,z) -> (x,-z,y)
    o.location = (0, 0, 0)
    kit.uv_world_box(o)
    return o


def _bx(size, center, m, name="块", bevel=0.0, rot=None):
    """以中心定位的盒子；bevel>0 时加倒角（合成时烘掉）。"""
    o = kit.box(size, center, rot, m, name)
    if bevel > 0:
        kit.bevel(o, bevel, 2)
    return o


def _arc(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _scaled(pts, s):
    return [(a * s, b * s) for a, b in pts]


# =========================================================================== 线脚剖面（a = 向外出挑，b = 向上；米）
def _p_cornice(n):
    pts = [(0, 0), (0.03, 0), (0.03, 0.03)]
    pts += _arc(0.15, 0.03, 0.12, 180, 90, n)[1:]          # 凹弧
    pts += [(0.30, 0.15), (0.30, 0.28), (0.32, 0.28)]
    pts += _arc(0.32, 0.36, 0.06, -90, 0, max(2, n // 2))[1:]   # 上冠混枭
    pts += _arc(0.42, 0.36, 0.04, 180, 90, max(2, n // 2))[1:]
    pts += [(0.44, 0.40), (0.44, 0.44), (0, 0.44)]
    return pts


def _p_string(n):
    pts = [(0, 0), (0.04, 0), (0.04, 0.02)]
    pts += _arc(0.04, 0.06, 0.04, -90, 90, n)[1:]          # 半圆凸线
    pts += [(0.06, 0.10), (0.06, 0.15), (0.075, 0.15), (0.075, 0.18), (0, 0.18)]
    return pts


def _p_plinth(n):
    return [(0, 0), (0.09, 0), (0.09, 0.42), (0.07, 0.47), (0.05, 0.50), (0.05, 0.53), (0, 0.56)]


def _p_casing(n):
    """门窗外套（a 离开洞口方向，b 出墙）：内侧小凸线 + 平面 + 外侧台阶。"""
    pts = [(0, 0), (0, 0.035)]
    pts += _arc(0.015, 0.035, 0.015, 180, 90, max(2, n // 2))[1:]
    pts += [(0.035, 0.045), (0.035, 0.04), (0.12, 0.04), (0.12, 0.05), (0.15, 0.06), (0.17, 0.065), (0.18, 0.06), (0.18, 0)]
    return pts


def _p_icasing(n):
    """室内门窗套线（宽 8 cm）。"""
    return [(0, 0), (0, 0.018), (0.01, 0.022), (0.05, 0.022), (0.065, 0.017), (0.075, 0.012), (0.08, 0.006), (0.08, 0)]


def _p_skirting(n):
    return [(0, 0), (0.016, 0), (0.016, 0.10), (0.012, 0.11), (0.007, 0.12), (0.007, 0.125), (0, 0.125)]


def _p_crown(n):
    pts = [(0, -0.11), (0.012, -0.11), (0.014, -0.095)]
    pts += _arc(0.10, -0.095, 0.086, 180, 90, n)[1:]
    pts += [(0.11, -0.009), (0.11, 0), (0, 0)]
    return pts


def _p_chair(n):
    return [(0, 0), (0.02, 0), (0.025, 0.01), (0.03, 0.025), (0.025, 0.04), (0.02, 0.05), (0, 0.05)]


def _p_panel(n):
    return [(0, 0), (0, 0.012), (0.006, 0.018), (0.014, 0.018), (0.02, 0.01), (0.022, 0)]


def _p_hood(n):
    return _scaled(_p_cornice(n), 0.42)


PROFILES = {"檐口": _p_cornice, "腰线": _p_string, "勒脚": _p_plinth, "窗楣": _p_hood, "门窗套": _p_casing,
            "室内套线": _p_icasing, "踢脚线": _p_skirting, "顶角线": _p_crown, "护墙压线": _p_chair, "镶板线": _p_panel}


def profile(kind, scale=1.0, lod="near"):
    """取线脚剖面点列 [(出挑 a, 向上 b)…]。kind：檐口 腰线 勒脚 窗楣 门窗套 室内套线 踢脚线 顶角线 护墙压线 镶板线。"""
    if kind not in PROFILES:
        raise KeyError("没有线脚『%s』，可选：%s" % (kind, list(PROFILES)))
    return _scaled(PROFILES[kind](6 if lod == "near" else 2), scale)


def _frame_sweep(outline, prof, y_face, m, name="套", outward=-1.0):
    """沿立面洞口轮廓（x,z）在墙面 y_face 上扫线脚；剖面 a = 离开洞口方向，b = 出墙方向（outward=-1 即 -Y）。"""
    path = [(x, y_face, z) for x, z in outline]
    up = (0, outward, 0)
    cx = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    t0 = Vector(path[1]) - Vector(path[0])
    side = t0.normalized().cross(Vector(up))
    away = Vector((outline[0][0] - cx, 0, outline[0][1] - cz))
    if side.dot(away) < 0:
        prof = [(-a, b) for a, b in prof]
    return kit.sweep(path, prof, closed=False, mat=m, name=name, up=up, smooth_deg=35)


# =========================================================================== 1 城堡外窗 / 2 门
def _glazing(w, h, arch, y0, depth, fw, lod, frame_m, bars_x, row_h, transom_z, seg, name, glass=GLASS):
    """窗框 + 玻璃 + 竖棂 + 横档 + 小格条。洞口宽 w 高 h（含拱），框在 y0..y0+depth。"""
    shape = "arch" if arch else "rect"
    outer = kit.arch_outline(w, h, seg, shape, 0.0)
    inner = kit.arch_outline(w - 2 * fw, h - 2 * fw, seg, shape, fw)
    _xz_plate(outer, y0, y0 + depth, frame_m, name + "_框", holes=[inner])
    gy = y0 + depth / 2
    _xz_plate(inner, gy - 0.006, gy + 0.006, glass, name + "_玻璃")
    wi = w - 2 * fw
    top_in = h - fw
    R = wi / 2

    def top_at(x):
        if not arch:
            return top_in
        spring = top_in - R
        return spring + math.sqrt(max(R * R - x * x, 0.0))
    bw = 0.05 if lod == "near" else 0.06
    for x in bars_x:
        zt = top_at(x)
        _bx((bw, depth * 0.8, zt - fw), (x, gy, fw + (zt - fw) / 2), frame_m, name + "_竖棂")
    if transom_z is not None:
        _bx((wi, depth * 0.9, 0.07), (0, gy, transom_z), frame_m, name + "_横档")
    if lod == "near" and row_h:
        zlim = transom_z - 0.04 if transom_z is not None else (top_in - (R if arch else 0))
        n = max(1, int(round((zlim - fw) / row_h)))
        for i in range(1, n):
            z = fw + (zlim - fw) * i / n
            _bx((wi, 0.025, 0.022), (0, gy - 0.01, z), frame_m, name + "_格条")
    if arch and lod == "near":                                 # 拱里的放射格条
        spring = top_in - R
        for a in (45, 90, 135):
            r = R - 0.02
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            mid = (ca * r / 2, gy - 0.01, spring + sa * r / 2)
            _bx((r, 0.025, 0.022), mid, frame_m, name + "_放射条", rot=(0, -a, 0))


def _surround(w, h, arch, lod, seg, name, keystone=True, hood=True):
    """外窗套：套线 + 平窗窗楣线 / 拱窗拱心石。"""
    path = kit.arch_outline(w, h, seg, "arch" if arch else "rect", 0.0)
    path = [(x, max(z, 0.02)) for x, z in path]
    if lod == "near":
        _frame_sweep(path, profile("门窗套", 1.0, lod), 0.0, STONE, name + "_窗套")
    else:
        _frame_sweep(path, [(0, 0), (0, 0.05), (0.16, 0.05), (0.16, 0)], 0.0, STONE, name + "_窗套")
    if arch and keystone:
        ks = [(-0.08, h - 0.04), (0.08, h - 0.04), (0.12, h + 0.26), (-0.12, h + 0.26)]
        o = _xz_plate(ks, -0.085, 0.0, STONE, name + "_拱心石")
        if lod == "near":
            kit.bevel(o, 0.008, 1)
    elif hood:
        L = w / 2 + 0.26
        kit.sweep([(-L, 0, h + 0.18), (L, 0, h + 0.18)], profile("窗楣", 1.0, lod), mat=STONE, name=name + "_窗楣",
                  smooth_deg=35)
        _bx((2 * L - 0.04, 0.03, 0.18), (0, -0.015, h + 0.09), STONE, name + "_楣板")


def castle_window(width=1.2, height=2.0, wall_t=0.6, arch=False, shutters=False, transom=True, lod="near",
                  loc=(0, 0, 0), rot_deg=0.0, coll=None, name="城堡窗", frosted=False, **tags):
    """城堡外窗：石材窗套（线脚）+ 平窗窗楣 / 拱窗拱心石、窗台石、真实厚度窗框和玻璃、竖棂 + 横向气窗（横档）、
    近景加小格条；shutters=True 两侧加打开的木百叶。原点 = 洞口底边中点、墙外表面。返回物体。"""
    seg = 16 if lod == "near" else 8
    fd = min(0.12, wall_t * 0.4)

    def build():
        fw = 0.07
        wi = width - 2 * fw
        npanes = max(2, int(round(wi / 0.55)))
        bars = [-wi / 2 + wi * i / npanes for i in range(1, npanes)]
        if arch:
            tz = height - width / 2
        else:
            tz = height - 0.55 if (transom and height > 1.5) else None
        _glazing(width, height, arch, fd, 0.07, fw, lod, FRAME, bars, 0.42, tz, seg, "窗",
                 glass="玻璃_磨砂" if frosted else GLASS)
        o = _bx((width + 0.22, fd + 0.08, 0.09), (0, (fd - 0.08) / 2, -0.035), STONE, "窗台石",
                bevel=0.01 if lod == "near" else 0)
        _surround(width, height, arch, lod, seg, "窗")
        if shutters:
            hs = (height - width / 2) if arch else height
            for sgn in (-1, 1):
                cx = sgn * (width / 2 + 0.2 + width / 4 + 0.02)
                outer = [(cx - width / 4, 0.03), (cx + width / 4, 0.03), (cx + width / 4, hs), (cx - width / 4, hs)]
                if lod == "near":
                    inner = [(cx - width / 4 + 0.06, 0.09), (cx - width / 4 + 0.06, hs - 0.06),
                             (cx + width / 4 - 0.06, hs - 0.06), (cx + width / 4 - 0.06, 0.09)]
                    _xz_plate(outer, -0.06, -0.03, mat.paint("#3F5E52", 0.45, name="百叶_墨绿漆"), "百叶框", holes=[inner])
                    n = int((hs - 0.15) / 0.06)
                    for i in range(n):
                        z = 0.12 + i * (hs - 0.18) / max(n - 1, 1)
                        _bx((width / 2 - 0.12, 0.012, 0.062), (cx, -0.045, z), mat.paint("#3F5E52", 0.45, name="百叶_墨绿漆"),
                            "百叶片", rot=(40, 0, 0))
                else:
                    _xz_plate(outer, -0.06, -0.03, mat.paint("#3F5E52", 0.45, name="百叶_墨绿漆"), "百叶")
    key = _k("win", width, height, wall_t, arch, shutters, transom, lod, frosted)
    return _component(name, key, build, loc, rot_deg, coll, "window", lod, tags)


def french_door(width=1.6, height=2.8, wall_t=0.6, arch=False, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None,
                name="法式落地门", **tags):
    """法式落地门：两扇玻璃门（下部实心踢脚板、小格玻璃、金色把手）+ 上部气窗（拱门为放射扇形窗）+ 石门套 + 门槛石。"""
    seg = 16 if lod == "near" else 8
    fd = min(0.12, wall_t * 0.4)

    def build():
        fw = 0.08
        wi = width - 2 * fw
        tz = (height - width / 2) if arch else height - 0.5
        # 外框 + 气窗玻璃（上部）
        shape = "arch" if arch else "rect"
        outer = kit.arch_outline(width, height, seg, shape, 0.0)
        inner = kit.arch_outline(wi, height - 2 * fw, seg, shape, fw)
        inner = [(x, max(z, 0.0)) for x, z in inner]
        # 框：左右立框 + 上框（拱时为拱环）用带洞板，底部敞开 —— 用「外轮廓减内轮廓」的 U 形
        u = [(-width / 2, 0)] + outer[1:-1] + [(width / 2, 0), (wi / 2, 0)] + list(reversed(inner[1:-1])) + [(-wi / 2, 0)]
        _xz_plate(u, fd, fd + 0.08, FRAME, "门框")
        gy = fd + 0.04
        _bx((wi, 0.08, 0.08), (0, gy, tz), FRAME, "门横档")
        top_poly = [p for p in inner if p[1] >= tz - 1e-6]
        top_poly = [(-wi / 2, tz)] + [p for p in top_poly if abs(p[0]) < wi / 2 - 1e-6 or p[1] > tz + 1e-6] + [(wi / 2, tz)]
        if len(top_poly) >= 3 and max(p[1] for p in top_poly) - tz > 0.05:
            _xz_plate(top_poly, gy - 0.006, gy + 0.006, GLASS, "气窗玻璃")
            if arch and lod == "near":
                R = wi / 2
                for a in (30, 60, 90, 120, 150):
                    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                    _bx((R - 0.02, 0.03, 0.025), (ca * (R - 0.02) / 2, gy - 0.01, tz + sa * (R - 0.02) / 2), FRAME,
                        "扇形条", rot=(0, -a, 0))
        # 两扇门
        lw = wi / 2
        lh = tz - 0.04
        for sgn in (-1, 1):
            cx = sgn * lw / 2
            lo = [(cx - lw / 2 + 0.005, 0.01), (cx + lw / 2 - 0.005, 0.01), (cx + lw / 2 - 0.005, lh), (cx - lw / 2 + 0.005, lh)]
            st = 0.09
            kick = 0.42
            gl = [(cx - lw / 2 + st, kick + 0.06), (cx - lw / 2 + st, lh - st), (cx + lw / 2 - st, lh - st),
                  (cx + lw / 2 - st, kick + 0.06)]
            _xz_plate(lo, gy - 0.025, gy + 0.025, FRAME, "门扇", holes=[gl])
            _xz_plate(gl, gy - 0.005, gy + 0.005, GLASS, "门扇玻璃")
            if lod == "near":
                kp = [(cx - lw / 2 + st + 0.03, 0.12), (cx + lw / 2 - st - 0.03, 0.12), (cx + lw / 2 - st - 0.03, kick - 0.02),
                      (cx - lw / 2 + st + 0.03, kick - 0.02)]
                o = _xz_plate(kp, gy - 0.04, gy - 0.025, FRAME, "踢脚凸板")
                kit.bevel(o, 0.006, 1)
                gw = lw - 2 * st
                gh = lh - st - kick - 0.06
                rows = max(2, int(round(gh / 0.42)))
                for i in range(1, rows):
                    _bx((gw, 0.02, 0.022), (cx, gy - 0.008, kick + 0.06 + gh * i / rows), FRAME, "门格条")
                _bx((0.022, 0.02, gh), (cx, gy - 0.008, kick + 0.06 + gh / 2), FRAME, "门格条")
                hx = cx + sgn * (-lw / 2 + 0.05)
                _bx((0.03, 0.03, 0.18), (hx, gy - 0.04, 1.05), GOLD, "把手座")
                kit.cylinder(0.009, 0.12, (hx, gy - 0.07, 1.05), (0, 90 * sgn, 0), GOLD, "把手", segments=8)
        o = _bx((width + 0.3, fd + 0.12, 0.05), (0, (fd - 0.12) / 2, -0.01), STONE, "门槛石",
                bevel=0.01 if lod == "near" else 0)
        _surround(width, height, arch, lod, seg, "门")
    key = _k("fdoor", width, height, wall_t, arch, lod)
    return _component(name, key, build, loc, rot_deg, coll, "door", lod, tags)


def grand_door(width=2.2, height=3.4, wall_t=0.6, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="城堡大门",
               **tags):
    """城堡大门：双开实木门（凸镶板、铁艺长铰链和门钉、金色门环）+ 石门套（两侧壁柱、柱头、门楣檐口、三角山花）+ 台阶石。"""
    seg = 12 if lod == "near" else 6

    def build():
        fd = 0.16
        lw = width / 2
        for sgn in (-1, 1):
            cx = sgn * lw / 2
            o = _bx((lw - 0.01, 0.08, height - 0.01), (cx, fd + 0.04, height / 2), "胡桃木_深", "门扇",
                    bevel=0.004)
            # 凸镶板：上下两块
            for z0, z1 in ((0.25, height * 0.45), (height * 0.45 + 0.15, height - 0.25)):
                _bx((lw - 0.32, 0.03, z1 - z0), (cx, fd - 0.01, (z0 + z1) / 2), "胡桃木_深", "镶板", bevel=0.012)
            # 铁艺长铰链（3 条）+ 门钉
            for z in (0.45, height / 2, height - 0.45):
                _bx((lw * 0.85, 0.012, 0.05), (cx - sgn * lw * 0.07, fd - 0.032, z), IRON, "铰链条")
                if lod == "near":
                    kit.cylinder(0.035, 0.012, (cx + sgn * (lw * 0.35), fd - 0.026, z), (90, 0, 0), IRON, "铰链头", segments=10)
            if lod == "near":
                for i in range(4):
                    for j in range(2):
                        z = 0.9 + i * (height - 1.8) / 3
                        x = cx + (j - 0.5) * (lw - 0.5)
                        kit.lathe([(0, 0), (0.02, 0), (0.016, 0.012), (0, 0.018)], 8, (x, fd - 0.02, z), (90, 0, 0), GOLD,
                                  "门钉")
                ring = [(0.07 * math.sin(2 * math.pi * i / 16), 0, 0.07 * math.cos(2 * math.pi * i / 16)) for i in range(16)]
                tube = [(0.009 * math.cos(2 * math.pi * i / 6), 0.009 * math.sin(2 * math.pi * i / 6)) for i in range(6)]
                o = kit.sweep(ring, tube, closed=True, mat=GOLD, name="门环", up=(0, -1, 0))
                o.location = (cx - sgn * (lw / 2 - 0.2), fd - 0.06, 1.25)
                kit.lathe([(0, 0), (0.035, 0), (0.035, 0.02), (0, 0.03)], 10, (cx - sgn * (lw / 2 - 0.2), fd - 0.02, 1.33),
                          (90, 0, 0), GOLD, "门环座")
        # 石门套：壁柱 + 柱头 + 门楣 + 山花
        pw = 0.38
        for sgn in (-1, 1):
            x = sgn * (width / 2 + pw / 2)
            _bx((pw, 0.12, height), (x, -0.06, height / 2), STONE, "门柱身", bevel=0.01)
            _bx((pw + 0.1, 0.18, 0.3), (x, -0.09, 0.15), STONE, "门柱础", bevel=0.01)
            _bx((pw + 0.1, 0.18, 0.12), (x, -0.09, height + 0.06), STONE, "门柱头", bevel=0.01)
        L = width / 2 + pw + 0.05
        _bx((2 * L, 0.14, 0.32), (0, -0.07, height + 0.12 + 0.16), STONE, "门楣", bevel=0.01)
        kit.sweep([(-(L + 0.02), 0, height + 0.44), (L + 0.02, 0, height + 0.44)], profile("檐口", 0.55, lod), mat=STONE,
                  name="门楣檐口", smooth_deg=35)
        # 三角山花
        base_z = height + 0.44 + 0.24
        rise = 0.75
        tri = [(-L, base_z), (L, base_z), (0, base_z + rise)]
        _xz_plate(tri, -0.12, 0.0, STONE, "山花")
        prof = profile("窗楣", 0.9, lod)
        kit.sweep([(-L - 0.1, 0, base_z - 0.02), (0, 0, base_z + rise + 0.06), (L + 0.1, 0, base_z - 0.02)], prof, mat=STONE,
                  name="山花斜檐", up=(0, 0, 1), smooth_deg=35)
        _bx((2 * L + 0.4, 0.55, 0.16), (0, -0.2, -0.08), STONE, "台阶石", bevel=0.012)
    key = _k("gdoor", width, height, wall_t, lod)
    return _component(name, key, build, loc, rot_deg, coll, "door", lod, tags)


def interior_door(width=0.9, height=2.15, wall_t=0.15, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None,
                  name="室内门", leaf_mat=FRAME, **tags):
    """室内门：两面门套线、门洞包框、四凸板门扇、两面金色执手、合页。原点 = 门洞底边中点、墙 -Y 面。"""
    seg = 8

    def build():
        path = kit.arch_outline(width, height, seg, "rect", 0.0)
        prof = profile("室内套线", 1.0, lod) if lod == "near" else [(0, 0), (0, 0.02), (0.08, 0.02), (0.08, 0)]
        _frame_sweep(path, prof, 0.0, FRAME, "门套线")
        _frame_sweep(path, prof, wall_t, FRAME, "门套线", outward=1.0)
        # 包框（门洞三面）
        outer = [(-width / 2, 0), (-width / 2, height), (width / 2, height), (width / 2, 0)]
        lin = [(-width / 2 + 0.02, 0), (-width / 2 + 0.02, height - 0.02), (width / 2 - 0.02, height - 0.02), (width / 2 - 0.02, 0)]
        u = outer + list(reversed(lin))
        _xz_plate(u, 0.0, wall_t, FRAME, "包框")
        # 门扇
        lw, lh = width - 0.05, height - 0.03
        yc = wall_t / 2
        _bx((lw, 0.04, lh), (0, yc, lh / 2 + 0.008), leaf_mat, "门扇", bevel=0.003)
        if lod == "near":
            for side in (-1, 1):
                for (z0, z1) in ((0.18, lh * 0.42), (lh * 0.42 + 0.14, lh - 0.16)):
                    for xs in (-1, 1):
                        pw = (lw - 0.36) / 2
                        _bx((pw, 0.01, z1 - z0), (xs * (pw / 2 + 0.06), yc + side * 0.022, (z0 + z1) / 2), leaf_mat, "凸板",
                            bevel=0.004)
        for side in (-1, 1):
            hx = width / 2 - 0.1
            _bx((0.035, 0.012, 0.16), (hx, yc + side * 0.026, 1.0), "黄铜_拉丝", "执手座")
            kit.cylinder(0.009, 0.11, (hx, yc + side * 0.05, 1.03), (0, -90, 0), "黄铜_拉丝", "执手", segments=8)
        for z in (0.25, height / 2, height - 0.25):
            kit.cylinder(0.008, 0.1, (-width / 2 + 0.03, yc - 0.022, z - 0.05), None, "黄铜_拉丝", "合页", segments=8)
    key = _k("idoor", width, height, wall_t, lod, getattr(leaf_mat, "name", leaf_mat))
    return _component(name, key, build, loc, rot_deg, coll, "door", lod, tags)


# =========================================================================== 3 欧式铁艺
def _finial(x, y, z, lod, s=1.0):
    """金色矛头尖饰。"""
    if lod == "near":
        kit.lathe(_scaled([(0, 0), (0.014, 0), (0.016, 0.01), (0.008, 0.02), (0.022, 0.035), (0.006, 0.09), (0, 0.1)], s),
                  6, (x, y, z), None, GOLD, "尖饰")
    else:
        kit.cylinder(0.012 * s, 0.07 * s, (x, y, z), None, GOLD, "尖饰", segments=4, r_top=0.0)


def _scroll(x0, z0, size, flip, lod, y=0.0):
    """卷草纹：一个 C 形涡卷（螺线扫小方截面）。"""
    n = 16 if lod == "near" else 8
    pts = []
    for i in range(n + 1):
        t = i / n
        a = math.radians(-90 + 400 * t)
        r = size * (1.0 - 0.72 * t)
        pts.append((x0 + flip * r * math.cos(a), y, z0 + size + r * math.sin(a)))
    prof = [(-0.006, -0.004), (0.006, -0.004), (0.006, 0.004), (-0.006, 0.004)]
    kit.sweep(pts, prof, mat=IRON, name="卷草", up=(0, -1, 0), smooth_deg=50)


def iron_panel(length=2.0, height=1.0, lod="near", spacing=0.12, loc=(0, 0, 0), rot_deg=0.0, coll=None, name="铁艺栏杆片",
               **tags):
    """铁艺栏杆片：上下横杆 + 方立杆 + 上部卷草纹带 + 金色矛头尖饰。沿 +X 从 0 到 length，原点在底端起点。"""
    def build():
        _bx((length, 0.035, 0.035), (length / 2, 0, 0.08), IRON, "下横杆")
        _bx((length, 0.04, 0.04), (length / 2, 0, height), IRON, "上横杆")
        _bx((length, 0.025, 0.025), (length / 2, 0, height - 0.22), IRON, "中横杆")
        n = max(2, int(round(length / spacing)))
        dx = length / n
        bar = 0.018
        for i in range(n + 1):
            x = i * dx
            _bx((bar, bar, height + 0.06 - 0.06), (x, 0, 0.06 + (height) / 2), IRON, "立杆")
            if lod == "near" or i % 2 == 0:
                _finial(x, 0, height + 0.02, lod, 0.8)
        if lod == "near":
            for i in range(n):
                x = (i + 0.5) * dx
                _scroll(x - dx * 0.02, height - 0.205, dx * 0.22, 1 if i % 2 else -1, lod)
    key = _k("ipanel", length, height, lod, spacing)
    return _component(name, key, build, loc, rot_deg, coll, "railing", lod, tags)


def iron_railing(path, height=1.0, lod="near", max_panel=2.2, coll=None, name="铁艺栏杆", **tags):
    """沿折线排铁艺栏杆：每段等分成 ≤max_panel 的栏杆片（同长的片是实例）+ 转角/段端方柱（金球顶）。返回根空物体。"""
    root = _root(name, (0, 0, 0), 0, coll, "railing", tags)
    pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else 0.0)) for p in path]
    for a, b in zip(pts, pts[1:]):
        d = b - a
        L = d.length
        n = max(1, int(math.ceil(L / max_panel)))
        yaw = math.degrees(math.atan2(d.y, d.x))
        for i in range(n):
            p = a + d * (i / n)
            _child(iron_panel(L / n, height, lod, loc=tuple(p), rot_deg=yaw, coll=coll, name=name + "_片"), root)
    for p in pts:
        _child(_iron_post(height, lod, tuple(p), coll, name + "_柱"), root)
    return root


def _iron_post(height, lod, loc, coll, name):
    def build():
        _bx((0.06, 0.06, height + 0.1), (0, 0, (height + 0.1) / 2), IRON, "方柱")
        kit.lathe([(0, 0), (0.045, 0), (0.045, 0.02), (0.03, 0.03), (0.04, 0.06), (0.03, 0.085), (0, 0.095)],
                  12 if lod == "near" else 6, (0, 0, height + 0.1), None, GOLD, "柱顶球")
    return _component(name, _k("ipost", height, lod), build, loc, 0, coll, "railing", lod, {})


def iron_gate_leaf(width=1.8, height=2.6, hinge="left", open_deg=0.0, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None,
                   name="铁艺门扇", **tags):
    """欧式铁门扇（可开合）：原点 = 铰链轴底端，门扇往 +X（hinge='left'）或 -X（'right'）伸；
    上沿弧形、立杆带金色尖饰、下部卷草带、中间金色圆章、铰链轴。open_deg 绕 Z 开（正值往 -Y 外开）。"""
    sg = 1 if hinge == "left" else -1

    def build():
        rise = 0.35
        _bx((0.06, 0.06, height - rise + 0.03), (sg * 0.03, 0, (height - rise + 0.03) / 2), IRON, "铰链边框")
        _bx((0.05, 0.05, height), (sg * (width - 0.025), 0, height / 2), IRON, "锁边框")
        _bx((width, 0.05, 0.05), (sg * width / 2, 0, 0.12), IRON, "下框")
        _bx((width, 0.04, 0.04), (sg * width / 2, 0, 0.62), IRON, "中框")
        n = 18 if lod == "near" else 10
        arcp = []
        for i in range(n + 1):
            t = i / n
            x = sg * width * t
            z = (height - rise) + rise * math.sin(t * math.pi / 2)     # 从铰链边往门中间升高
            arcp.append((x, 0, z))
        kit.sweep(arcp, [(-0.022, -0.022), (0.022, -0.022), (0.022, 0.022), (-0.022, 0.022)], mat=IRON, name="弧形上框",
                  smooth_deg=50)
        nb = max(3, int(round(width / 0.13)))
        for i in range(1, nb):
            t = i / nb
            x = sg * width * t
            ztop = (height - rise) + rise * math.sin(t * math.pi / 2)
            _bx((0.02, 0.02, ztop - 0.12), (x, 0, 0.12 + (ztop - 0.12) / 2), IRON, "立杆")
            _finial(x, 0, ztop + 0.01, lod, 1.0)
            if lod == "near":
                _scroll(x - sg * 0.065, 0.16, 0.12, -sg if i % 2 else sg, lod)
        if lod == "near":
            kit.lathe([(0, 0), (0.16, 0), (0.16, 0.02), (0.1, 0.035), (0, 0.04)], 24, (sg * width * 0.5, 0.0, height * 0.55),
                      (90, 0, 0), GOLD, "圆章")
        for z in (0.3, height - 0.6):
            kit.cylinder(0.03, 0.16, (0, 0, z), None, IRON, "铰链轴", segments=10)
    key = _k("gleaf", width, height, hinge, lod)
    o = _component(name, key, build, loc, rot_deg, coll, "gate", lod, dict(tags, anim="gate", clickable=True))
    o.rotation_euler[2] += math.radians(-open_deg * sg)
    o["hinge_axis"] = "z"
    return o


def iron_gate(width=4.0, height=2.8, open_deg=0.0, lod="near", piers=True, lamps=True, loc=(0, 0, 0), rot_deg=0.0,
              coll=None, name="欧式大铁门", **tags):
    """欧式大铁门：两扇铁门扇（铰链轴在两侧，可分别转）+ 两根石门柱（柱帽、球顶）+ 门柱灯。返回根空物体。"""
    root = _root(name, loc, rot_deg, coll, "gate", tags)
    lw = width / 2
    a = iron_gate_leaf(lw, height, "left", open_deg, lod, (-lw, 0, 0), 0, coll, name + "_左扇")
    b = iron_gate_leaf(lw, height, "right", open_deg, lod, (lw, 0, 0), 0, coll, name + "_右扇")
    _child(a, root)
    _child(b, root)
    if piers:
        for sgn in (-1, 1):
            p = _gate_pier(height + 0.6, lod, (sgn * (lw + 0.35), 0, 0), coll, name + "_门柱")
            _child(p, root)
            if lamps:
                l = post_lamp(lod, (sgn * (lw + 0.35), 0, height + 0.6 + 0.12), 0, coll, name + "_门柱灯")
                _child(l, root)
    return root


def _gate_pier(h, lod, loc, coll, name):
    def build():
        _bx((0.6, 0.6, h), (0, 0, h / 2), WALL_STONE, "柱身", bevel=0.01)
        _bx((0.72, 0.72, 0.3), (0, 0, 0.15), STONE, "柱础", bevel=0.012)
        _bx((0.74, 0.74, 0.12), (0, 0, h + 0.06), STONE, "柱帽", bevel=0.015)
        sq = [(-0.3, -0.3, h - 0.02), (0.3, -0.3, h - 0.02), (0.3, 0.3, h - 0.02), (-0.3, 0.3, h - 0.02)]
        kit.sweep(sq, profile("窗楣", 0.4, lod), closed=True, mat=STONE, name="柱帽线脚", smooth_deg=35)
    return _component(name, _k("pier", h, lod), build, loc, 0, coll, "pier", lod, {})


def post_lamp(lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="门柱灯", power_w=25.0, **tags):
    """门柱灯（铁艺灯笼）：底座、四根框、四面玻璃、金字塔顶、金色顶饰、发光灯泡 + 点光源。原点 = 底面中心。"""
    def build():
        s = 0.34
        _bx((s, s, 0.05), (0, 0, 0.025), IRON, "灯座")
        for x in (-1, 1):
            for y in (-1, 1):
                _bx((0.025, 0.025, 0.42), (x * (s / 2 - 0.02), y * (s / 2 - 0.02), 0.26), IRON, "灯框")
        for i, (x, y, rz) in enumerate(((0, -s / 2 + 0.02, 0), (0, s / 2 - 0.02, 0), (-s / 2 + 0.02, 0, 90), (s / 2 - 0.02, 0, 90))):
            _bx((s - 0.05, 0.006, 0.38), (x, y, 0.26), GLASS, "灯玻璃", rot=(0, 0, rz))
        kit.lathe([(0, 0), (0.27, 0), (0.27, 0.02), (0, 0.2)], 4, (0, 0, 0.47), (0, 0, 45), IRON, "灯顶")
        _finial(0, 0, 0.66, lod, 1.2)
        kit.lathe([(0, 0), (0.035, 0), (0.05, 0.06), (0.03, 0.12), (0, 0.13)], 10 if lod == "near" else 6, (0, 0, 0.16),
                  None, "灯泡_暖白", "灯泡")
    o = _component(name, _k("plamp", lod), build, loc, rot_deg, coll, "light", lod, tags)
    li = kit.light("point", (0, 0, 0.26), power_w, 2700, 0.04, name=name + "_光", coll=coll)
    li.parent = o
    return o


# =========================================================================== 4 石栏杆
def _baluster(h, lod, coll, name):
    def build():
        prof = [(0, 0), (0.07, 0), (0.07, 0.05), (0.06, 0.06), (0.062, 0.075), (0.048, 0.09), (0.05, 0.12),
                (0.072, 0.25), (0.07, 0.31), (0.055, 0.38), (0.036, 0.47), (0.034, 0.50), (0.05, 0.52), (0.04, 0.545),
                (0.065, 0.56), (0.07, 0.60), (0.07, 0.65), (0, 0.65)]
        if lod != "near":
            prof = [prof[i] for i in (0, 1, 2, 7, 8, 10, 14, 16, 17)]
        sc = h / 0.65
        kit.lathe([(r, z * sc) for r, z in prof], 12 if lod == "near" else 6, (0, 0, 0), None, STONE, "瓶式柱")
    return _component(name, _k("bal", h, lod), build, (0, 0, 0), 0, coll, "railing", lod, {})


def _pedestal(h, lod, coll, name):
    def build():
        _bx((0.36, 0.36, h - 0.1), (0, 0, (h - 0.1) / 2), STONE, "望柱身", bevel=0.008 if lod == "near" else 0)
        _bx((0.44, 0.44, 0.1), (0, 0, h - 0.05), STONE, "望柱帽", bevel=0.012 if lod == "near" else 0)
        if lod == "near":
            sq = [(-0.18, -0.18, 0.16), (0.18, -0.18, 0.16), (0.18, 0.18, 0.16), (-0.18, 0.18, 0.16)]
            kit.sweep(sq, profile("腰线", 0.35, lod), closed=True, mat=STONE, name="望柱底线", smooth_deg=35)
    return _component(name, _k("ped", h, lod), build, (0, 0, 0), 0, coll, "railing", lod, {})


def stone_balustrade(path, height=0.95, lod="near", spacing=0.3, max_bay=3.0, coll=None, name="石栏杆", **tags):
    """石栏杆：车削瓶式栏杆柱（实例）+ 方望柱（折点和每 max_bay 米一根，实例）+ 底座 + 扶手（沿整条折线扫掠）。
    path=[(x,y[,z])…] 世界坐标折线。返回根空物体。"""
    root = _root(name, (0, 0, 0), 0, coll, "railing", tags)
    pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else 0.0)) for p in path]
    base_h, rail_h = 0.16, 0.14
    plinth = [(-0.16, 0), (0.16, 0), (0.16, base_h - 0.03), (0.13, base_h), (-0.13, base_h), (-0.16, base_h - 0.03)]
    rail = [(-0.14, 0), (0.14, 0), (0.14, 0.03), (0.12, 0.05), (0.12, 0.09)] + \
        [(0.12 * math.cos(math.radians(a)), 0.09 + 0.05 * math.sin(math.radians(a))) for a in range(0, 181, 30 if lod == "near" else 90)][1:] + \
        [(-0.12, 0.05), (-0.14, 0.03)]
    o = kit.sweep([tuple(p) for p in pts], plinth, mat=STONE, name=name + "_底座", smooth_deg=35)
    _child(kit.tag(o, role="railing"), root)
    o = kit.sweep([tuple(p + Vector((0, 0, height - rail_h))) for p in pts], rail, mat=STONE, name=name + "_扶手", smooth_deg=40)
    _child(kit.tag(o, role="railing"), root)
    bal = _baluster(height - base_h - rail_h, lod, coll, name + "_瓶柱")
    ped = _pedestal(height + 0.08, lod, coll, name + "_望柱")
    bpy.data.objects.remove(bal, do_unlink=True)
    bpy.data.objects.remove(ped, do_unlink=True)
    bme, pme = _CACHE[_k("bal", height - base_h - rail_h, lod)], _CACHE[_k("ped", height + 0.08, lod)]
    posts = []
    for a, b in zip(pts, pts[1:]):
        d = b - a
        L = d.length
        nb = max(1, int(math.ceil(L / max_bay)))
        for k in range(nb + 1):
            posts.append(a + d * (k / nb))
        yaw = math.degrees(math.atan2(d.y, d.x))
        for k in range(nb):
            s0, s1 = L * k / nb + 0.22, L * (k + 1) / nb - 0.22
            m = max(1, int((s1 - s0) / spacing))
            for j in range(m):
                s = s0 + (s1 - s0) * (j + 0.5) / m
                p = a + d.normalized() * s
                bo = bpy.data.objects.new(name + "_瓶柱", bme)
                kit._coll(coll).objects.link(bo)
                bo.location = (p.x, p.y, p.z + base_h)
                bo.rotation_euler = (0, 0, math.radians(yaw))
                _child(kit.tag(bo, role="railing"), root)
    seen = []
    for p in posts:
        if any((p - q).length < 0.05 for q in seen):
            continue
        seen.append(p)
        po = bpy.data.objects.new(name + "_望柱", pme)
        kit._coll(coll).objects.link(po)
        po.location = tuple(p)
        _child(kit.tag(po, role="railing"), root)
    return root


# =========================================================================== 5 线脚
def moulding(path, kind="檐口", closed=False, scale=1.0, mat_name=STONE, center=None, lod="near", coll=None, name=None,
             **tags):
    """沿路径扫线脚：path=[(x,y,z)…] 贴在墙面上的线；剖面向「行进方向右手边」出挑（绕建筑一圈请逆时针走），
    给 center=(x,y) 时自动判方向（剖面朝远离 center 出挑）。kind 见 profile()。返回物体。"""
    P = [tuple(p) for p in path]
    if center is not None:
        t0 = Vector(P[1]) - Vector(P[0])
        side = t0.cross(Vector((0, 0, 1)))
        if side.dot(Vector((P[0][0] - center[0], P[0][1] - center[1], 0))) < 0:
            P.reverse()
    o = kit.sweep(P, profile(kind, scale, lod), closed=closed, mat=mat_name, name=name or ("线脚_" + kind), smooth_deg=35,
                  coll=coll)
    kit.tag(o, role="trim", **tags)
    o["part"] = "线脚_" + kind
    TRI.setdefault("线脚_" + kind + "（每米）", {})[lod] = round(sum(len(p.vertices) - 2 for p in o.data.polygons) /
                                                          max(sum((Vector(P[i + 1]) - Vector(P[i])).length for i in range(len(P) - 1)), 1e-6), 1)
    return o


# =========================================================================== 6 柱和拱
def pilaster(height=3.2, width=0.5, depth=0.14, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="壁柱", **tags):
    """壁柱：柱础（方块 + 圆线）、柱身（近景带两道竖向凹槽感的凸条）、柱头（混枭线 + 顶板）。贴墙外表面向 -Y 凸出。"""
    def build():
        _bx((width + 0.12, depth + 0.06, 0.22), (0, -(depth + 0.06) / 2, 0.11), STONE, "柱础", bevel=0.01)
        _bx((width, depth, height - 0.62), (0, -depth / 2, 0.22 + (height - 0.62) / 2), STONE, "柱身", bevel=0.006)
        if lod == "near":
            u = [(-width / 2 - 0.03, 0, 0.22), (-width / 2 - 0.03, -depth - 0.03, 0.22), (width / 2 + 0.03, -depth - 0.03, 0.22),
                 (width / 2 + 0.03, 0, 0.22)]
            kit.sweep(u, profile("腰线", 0.4, lod), mat=STONE, name="柱础线", smooth_deg=35)
            for x in (-width / 4, 0, width / 4):
                _bx((0.04, 0.012, height - 0.9), (x, -depth - 0.006, 0.22 + (height - 0.62) / 2), STONE, "柱身凸条", bevel=0.004)
            u2 = [(-width / 2, 0, height - 0.40), (-width / 2, -depth, height - 0.40), (width / 2, -depth, height - 0.40),
                  (width / 2, 0, height - 0.40)]
            kit.sweep(u2, profile("窗楣", 0.55, lod), mat=STONE, name="柱头线", smooth_deg=35)
        _bx((width + 0.16, depth + 0.1, 0.14), (0, -(depth + 0.1) / 2, height - 0.07), STONE, "柱头顶板", bevel=0.01)
    return _component(name, _k("pil", height, width, depth, lod), build, loc, rot_deg, coll, "column", lod, tags)


def column(height=3.2, radius=0.22, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="圆柱", **tags):
    """独立圆柱（托斯卡纳式）：方柱础板 + 圆线柱础、带收分的柱身、馒头形柱头 + 方顶板。原点 = 柱础底面中心。"""
    def build():
        r = radius
        seg = 24 if lod == "near" else 10
        _bx((2.7 * r, 2.7 * r, 0.12), (0, 0, 0.06), STONE, "柱础板", bevel=0.01)
        prof = [(0, 0.12), (1.25 * r, 0.12)] + [(1.13 * r + 0.12 * r * math.cos(math.radians(a)), 0.12 + 0.12 * r + 0.12 * r * math.sin(math.radians(a)))
                                                for a in range(-90, 91, 30 if lod == "near" else 90)] + \
            [(1.06 * r, 0.12 + 0.3 * r), (r, 0.12 + 0.36 * r)]
        shaft_top = height - 0.55 * r - 0.12
        for i in range(1, 7):
            t = i / 6
            z = 0.12 + 0.36 * r + (shaft_top - 0.12 - 0.36 * r) * t
            prof.append((r * (1 - 0.14 * max(0.0, (t - 0.33) / 0.67) ** 1.5), z))
        rt = prof[-1][0]
        prof += [(rt * 1.08, shaft_top + 0.03), (rt * 1.02, shaft_top + 0.06)]
        prof += [(rt * 1.05 + 0.25 * r * math.sin(math.radians(a)), shaft_top + 0.06 + 0.3 * r * (1 - math.cos(math.radians(a)))) for a in
                 range(15, 91, 15 if lod == "near" else 75)]
        prof += [(0, prof[-1][1])]
        kit.lathe(prof, seg, (0, 0, 0), None, STONE, "柱")
        _bx((2.6 * r, 2.6 * r, 0.12), (0, 0, height - 0.06), STONE, "柱头顶板", bevel=0.01)
    return _component(name, _k("col", height, radius, lod), build, loc, rot_deg, coll, "column", lod, tags)


def stone_arch(span=2.0, ring_w=0.36, depth=0.5, lod="near", voussoirs=True, keystone=True, impost=True, loc=(0, 0, 0),
               rot_deg=0.0, coll=None, name="拱券", **tags):
    """半圆拱券：楔形石（近景逐块留缝）+ 突出的拱心石 + 起拱处拱墩线脚。原点 = 起拱线中点、墙外表面；拱环占 y 0..depth。"""
    def build():
        R = span / 2
        n = 13 if voussoirs else 1
        seg = 4 if lod == "near" else 2
        gap = 0.006 if (lod == "near" and voussoirs) else 0.0
        for i in range(n):
            a0 = 180 - 180 * i / n
            a1 = 180 - 180 * (i + 1) / n
            if keystone and i == n // 2:
                continue
            ga = math.degrees(gap / R)
            inner = _arc(0, 0, R, a0 - ga, a1 + ga, seg)
            outer = _arc(0, 0, R + ring_w, a1 + ga, a0 - ga, seg)
            o = _xz_plate(inner + outer, 0.0 if lod == "near" else 0.0, depth, STONE, "楔石")
            o.data.transform(Matrix.Translation((0, -0.02, 0)))
        if keystone:
            k0, k1 = 90 + 180 / n / 2, 90 - 180 / n / 2
            inner = _arc(0, 0, R, k0, k1, 2)
            outer = [(math.cos(math.radians(k1)) * (R + ring_w + 0.12), math.sin(math.radians(k1)) * (R + ring_w + 0.12)),
                     (math.cos(math.radians(k0)) * (R + ring_w + 0.12), math.sin(math.radians(k0)) * (R + ring_w + 0.12))]
            o = _xz_plate(inner + outer, -0.07, depth, STONE, "拱心石")
            kit.bevel(o, 0.008, 1)
        if impost:
            for sgn in (-1, 1):
                x = sgn * (R + ring_w / 2)
                kit.sweep([(x - ring_w / 2 - 0.06, 0, -0.02), (x + ring_w / 2 + 0.06, 0, -0.02)], profile("窗楣", 0.45, lod),
                          mat=STONE, name="拱墩线", smooth_deg=35)
    return _component(name, _k("arch", span, ring_w, depth, lod, voussoirs, keystone, impost), build, loc, rot_deg, coll,
                      "arch", lod, tags)


# =========================================================================== 7 屋顶
def slate_roof(width=6.0, slope_len=4.0, pitch_deg=50.0, lod="near", thickness=0.06, loc=(0, 0, 0), rot_deg=0.0,
               coll=None, name="板岩屋面", **tags):
    """一片板岩坡屋面：檐口线沿 +X（0..width），从檐口往 +Y 方向按 pitch_deg 升起，斜长 slope_len。
    近景 = 锯齿瓦层几何（层距、台阶位置和贴图的瓦层对齐，每层只多 4 个三角面）；远景 = 平面 + 贴图。带檐口厚边和侧边。"""
    def build():
        import bmesh
        c, s = math.cos(math.radians(pitch_deg)), math.sin(math.radians(pitch_deg))
        up = Vector((0, c, s))                # 沿坡向上
        nrm = Vector((0, -s, c))              # 屋面外法线
        steps = []
        if lod == "near":
            v = SLATE_PHASE
            while v < slope_len - 0.02:
                steps.append(v)
                v += SLATE_COURSE
        prof = [(0.0, 0.0)]                   # (沿坡 v, 出面 d)
        tt = 0.014
        for v in steps:
            prof.append((v, 0.0))
            prof.append((v + 0.0005, tt))
        prof.append((slope_len, 0.0 if not steps else tt * (1 - (slope_len - steps[-1]) / SLATE_COURSE)))
        bm = bmesh.new()
        uvl = kit._uv_layer(bm)
        top0 = [bm.verts.new(up * v + nrm * d) for v, d in prof]
        top1 = [bm.verts.new(up * v + nrm * d + Vector((width, 0, 0))) for v, d in prof]
        bot0 = [bm.verts.new(up * v - nrm * thickness) for v, _ in (prof[0], prof[-1])]
        bot1 = [bm.verts.new(up * v - nrm * thickness + Vector((width, 0, 0))) for v, _ in (prof[0], prof[-1])]
        for i in range(len(prof) - 1):
            f = bm.faces.new((top0[i], top1[i], top1[i + 1], top0[i + 1]))
            for l, (u, vv) in zip(f.loops, ((0, prof[i][0]), (width, prof[i][0]), (width, prof[i + 1][0]), (0, prof[i + 1][0]))):
                l[uvl].uv = (u, vv)
        f = bm.faces.new((bot0[0], bot0[1], bot1[1], bot1[0]))
        f = bm.faces.new((top0[0], bot0[0], bot1[0], top1[0]))             # 檐口厚边
        f = bm.faces.new((top0[-1], top1[-1], bot1[1], bot0[1]))
        bm.faces.new(top0 + [bot0[1], bot0[0]])                         # 两侧山墙边（锯齿）
        bm.faces.new([bot1[0], bot1[1]] + top1[::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("屋面")
        bm.to_mesh(me)
        bm.free()
        o = kit._new_obj("屋面", me, None)
        kit._assign(o, [SLATE])
        # 侧边和底面的 UV 用世界投影（瓦面 UV 已手工对齐）
        o["slope_len"] = slope_len
    key = _k("roof", width, slope_len, pitch_deg, lod, thickness)
    return _component(name, key, build, loc, rot_deg, coll, "roof", lod, tags)


def roof_ridge(length=6.0, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="屋脊", **tags):
    """屋脊盖瓦（半圆截面沿 +X），可配金色尖饰放两端。"""
    def build():
        n = 8 if lod == "near" else 3
        prof = [(0.11 * math.cos(math.radians(180 * i / n)), 0.08 * math.sin(math.radians(180 * i / n))) for i in range(n + 1)]
        kit.sweep([(0, 0, 0), (length, 0, 0)], prof, mat=SLATE, name="屋脊瓦", smooth_deg=50)
    return _component(name, _k("ridge", length, lod), build, loc, rot_deg, coll, "roof", lod, tags)


def dormer(width=1.0, height=1.4, depth=1.6, pitch_deg=50.0, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None,
           name="老虎窗", **tags):
    """老虎窗：石砌正面（拱窗 + 窗套）、三角山花（斜檐线脚 + 水平檐）、两侧板岩小屋面、屋脊、金色尖饰、两侧墙。
    原点 = 正面底边中点（放在主屋面上，后部插进主屋面）。窗宽 width、窗高 height。"""
    def build():
        W = width + 0.7
        H = height + 0.35
        seg = 12 if lod == "near" else 6
        ow = kit.arch_outline(width, height, seg, "arch", 0.25)
        front = [(-W / 2, 0), (W / 2, 0), (W / 2, H), (-W / 2, H)]
        _xz_plate(front, 0.0, 0.25, STONE, "老虎窗正面", holes=[list(reversed(ow))])
        # 窗：复用窗框/玻璃
        objs_before = set(_tmp().objects)
        _glazing(width, height, True, 0.08, 0.06, 0.06, lod, FRAME, [0.0], 0.0, height - width / 2, seg, "老虎窗窗")
        for o in set(_tmp().objects) - objs_before:
            o.location.z += 0.25
        _bx((width + 0.16, 0.14, 0.07), (0, 0.0, 0.215), STONE, "老虎窗台")
        rise = (W / 2) * math.tan(math.radians(pitch_deg))
        tri = [(-W / 2 - 0.05, H), (W / 2 + 0.05, H), (0, H + rise)]
        _xz_plate(tri, -0.04, 0.25, STONE, "山花")
        kit.sweep([(-W / 2 - 0.15, -0.02, H - 0.02), (W / 2 + 0.15, -0.02, H - 0.02)], profile("窗楣", 0.6, lod), mat=STONE,
                  name="山花水平檐", smooth_deg=35)
        kit.sweep([(-W / 2 - 0.18, -0.02, H + 0.02), (0, -0.02, H + rise + 0.1), (W / 2 + 0.18, -0.02, H + 0.02)],
                  profile("窗楣", 0.55, lod), mat=STONE, name="山花斜檐", smooth_deg=35)
        # 侧墙（三角 + 矩形，板岩挂片用板岩材质）
        for sgn in (-1, 1):
            side = [(0.05, 0), (depth, 0), (depth, H), (0.05, H)]
            o = kit.extrude_polygon([(y, z) for y, z in side], -0.04, 0.04, SLATE, "侧墙")
            me = o.data
            me.transform(Matrix.Translation(o.location))
            me.transform(Matrix.Rotation(math.radians(90), 4, "X"))
            me.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
            o.location = (sgn * (W / 2 - 0.04), 0, 0)
            kit.uv_world_box(o)
        # 两片小屋面
        sl = (W / 2 + 0.2) / math.cos(math.radians(pitch_deg))
        for sgn in (-1, 1):
            r = kit.extrude_polygon([(0, 0), (depth + 0.1, 0), (depth + 0.1, sl), (0, sl)], 0, 0.05, SLATE, "小屋面")
            me = r.data
            me.transform(Matrix.Translation(r.location))
            # 本地：x=沿进深（世界 +Y），y=沿坡（从檐到脊），z=厚度
            r.location = (0, 0, 0)
            # 直接逐顶点算：檐口在 x=sgn*(W/2+0.2)、z=H-0.02，屋脊在 x=0、z=H+rise
            for v in me.vertices:
                a, b, t = v.co.x, v.co.y, v.co.z           # a 进深, b 沿坡, t 厚
                frac = b / sl
                x = sgn * (W / 2 + 0.2) * (1 - frac)
                z = (H - 0.02) + (rise + 0.17) * frac
                v.co = (x, a - 0.1, z + t / math.cos(math.radians(pitch_deg)))
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)              # 一侧是镜像，法线要重算
            bm.to_mesh(me)
            bm.free()
            kit.uv_world_box(r)
        roof_ridge_build = [(0, -0.12, H + rise + 0.22), (0, depth, H + rise + 0.22)]
        n = 6 if lod == "near" else 3
        prof = [(0.07 * math.cos(math.radians(180 * i / n)), 0.05 * math.sin(math.radians(180 * i / n))) for i in range(n + 1)]
        kit.sweep(roof_ridge_build, prof, mat=SLATE, name="小屋脊", smooth_deg=50)
        _finial(0, -0.1, H + rise + 0.24, lod, 2.2)
    return _component(name, _k("dormer", width, height, depth, pitch_deg, lod), build, loc, rot_deg, coll, "roof", lod, tags)


def spire(radius=2.0, height=6.0, lod="near", overhang=0.3, loc=(0, 0, 0), rot_deg=0.0, coll=None, name="圆塔尖顶", **tags):
    """圆塔尖顶：钟形外撇的圆锥板岩屋面 + 檐口线脚环 + 金色宝珠尖饰。原点 = 塔顶墙面圆心（檐口底）。"""
    def build():
        seg = 48 if lod == "near" else 16
        R = radius + overhang
        prof = [(radius - 0.05, -0.02), (R, 0.0), (R - 0.05, 0.08), (radius * 0.92, 0.5)]
        n = 8 if lod == "near" else 3
        for i in range(1, n + 1):
            t = i / n
            prof.append((radius * 0.92 * (1 - t) + 0.07 * t, 0.5 + (height - 0.5) * t))
        prof.append((0, height))
        kit.lathe(prof, seg, (0, 0, 0), None, SLATE, "锥顶")
        ring = [(radius * math.cos(2 * math.pi * i / seg), radius * math.sin(2 * math.pi * i / seg), -0.36) for i in range(seg)]
        kit.sweep(ring, profile("窗楣", 0.8, lod), closed=True, mat=STONE, name="檐口环", smooth_deg=35)
        f = [(0, 0), (0.11, 0), (0.09, 0.06), (0.05, 0.1), (0.13, 0.24), (0.05, 0.38), (0.03, 0.42), (0.03, 0.8),
             (0.06, 0.84), (0.012, 1.25), (0, 1.3)]
        kit.lathe(f, 16 if lod == "near" else 6, (0, 0, height - 0.05), None, GOLD, "宝珠尖饰")
    return _component(name, _k("spire", radius, height, lod, overhang), build, loc, rot_deg, coll, "roof", lod, tags)


def chimney(width=0.9, depth=0.6, height=2.2, pots=2, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="烟囱", **tags):
    """烟囱：石砌烟囱身 + 顶部压顶板和线脚 + 陶土烟囱帽。原点 = 烟囱身底面中心（底部插进屋面）。"""
    def build():
        _bx((width, depth, height), (0, 0, height / 2), WALL_STONE, "烟囱身", bevel=0.01)
        _bx((width + 0.16, depth + 0.16, 0.1), (0, 0, height + 0.05), STONE, "压顶板", bevel=0.01)
        if lod == "near":
            sq = [(-width / 2, -depth / 2, height - 0.25), (width / 2, -depth / 2, height - 0.25), (width / 2, depth / 2, height - 0.25),
                  (-width / 2, depth / 2, height - 0.25)]
            kit.sweep(sq, profile("腰线", 0.45, lod), closed=True, mat=STONE, name="烟囱腰线", smooth_deg=35)
        for i in range(pots):
            x = (i - (pots - 1) / 2) * (width / max(pots, 1))
            kit.lathe([(0.0, 0), (0.12, 0), (0.12, 0.05), (0.09, 0.08), (0.1, 0.36), (0.12, 0.38), (0.12, 0.42), (0.08, 0.42),
                       (0.08, 0.1), (0, 0.1)], 12 if lod == "near" else 6, (x, 0, height + 0.1), None,
                      mat.paint("#A8583A", 0.75, name="陶土_赭红"), "烟囱帽")
    return _component(name, _k("chim", width, depth, height, pots, lod), build, loc, rot_deg, coll, "roof", lod, tags)


# =========================================================================== 8 玻璃栏板、玻璃踏步
def glass_panel(length=1.4, height=1.05, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="玻璃栏板", **tags):
    """玻璃栏板片：12 mm 夹胶玻璃 + 4 个不锈钢驳接夹（底部两侧各 2）。沿 +X 0..length，原点底端起点。"""
    def build():
        _bx((length - 0.02, 0.012, height - 0.1), (length / 2, 0, 0.05 + (height - 0.1) / 2), GLASS, "栏板玻璃")
        for x in (0.15, length - 0.15):
            for z in (0.12, 0.42):
                for sg in (-1, 1):
                    kit.cylinder(0.025, 0.02, (x, sg * 0.006, z), (-90 * sg, 0, 0), "不锈钢_拉丝", "驳接夹",
                                 segments=12 if lod == "near" else 6)
    return _component(name, _k("gpanel", length, height, lod), build, loc, rot_deg, coll, "railing", lod,
                      dict(tags, web_role="glass"))


def glass_railing(path, height=1.05, lod="near", max_panel=1.5, coll=None, name="玻璃栏杆", **tags):
    """沿折线排玻璃栏板（同长实例）+ 顶部不锈钢圆管扶手（整条扫掠）。返回根空物体。"""
    root = _root(name, (0, 0, 0), 0, coll, "railing", tags)
    pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else 0.0)) for p in path]
    for a, b in zip(pts, pts[1:]):
        d = b - a
        n = max(1, int(math.ceil(d.length / max_panel)))
        yaw = math.degrees(math.atan2(d.y, d.x))
        for i in range(n):
            _child(glass_panel(d.length / n, height, lod, tuple(a + d * (i / n)), yaw, coll, name + "_板"), root)
    tube = [(0.025 * math.cos(2 * math.pi * i / 12), 0.025 * math.sin(2 * math.pi * i / 12)) for i in range(12)]
    o = kit.sweep([tuple(p + Vector((0, 0, height + 0.02))) for p in pts], tube, mat="不锈钢_拉丝", name=name + "_扶手",
                  smooth_deg=50, coll=coll)
    _child(kit.tag(o, role="railing"), root)
    return root


def glass_tread(width=1.1, depth=0.32, thickness=0.044, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None, name="玻璃踏步",
                **tags):
    """玻璃踏步：上下两层清玻璃夹一层防滑压花层（防滑玻璃贴图）+ 两个不锈钢托件。原点 = 踏步顶面中心。"""
    def build():
        g = (thickness - 0.004) / 2
        _bx((width, depth, g), (0, 0, -g / 2), GLASS, "踏步玻璃上")
        _bx((width - 0.004, depth - 0.004, 0.004), (0, 0, -g - 0.002), "玻璃_防滑", "防滑夹层")
        _bx((width, depth, g), (0, 0, -g * 1.5 - 0.004), GLASS, "踏步玻璃下")
        for x in (-width / 2 + 0.12, width / 2 - 0.12):
            _bx((0.06, depth * 0.8, 0.05), (x, 0, -thickness - 0.025), "不锈钢_拉丝", "托件", bevel=0.004 if lod == "near" else 0)
    return _component(name, _k("gtread", width, depth, thickness, lod), build, loc, rot_deg, coll, "stair", lod,
                      dict(tags, web_role="glass"))


# =========================================================================== 9 室内
def wainscot(length=3.0, height=0.95, lod="near", panel_w=0.6, mat_name=FRAME, loc=(0, 0, 0), rot_deg=0.0, coll=None,
             name="护墙板", **tags):
    """护墙板：底板 + 木线框镶板（近景）+ 顶部压线 + 踢脚线。贴墙面 y=0 向 -Y（室内）凸出，沿 +X 0..length。"""
    def build():
        _bx((length, 0.012, height), (length / 2, -0.006, height / 2), mat_name, "护墙底板")
        kit.sweep([(0, 0, height - 0.05), (length, 0, height - 0.05)], profile("护墙压线", 1.0, lod), mat=mat_name, name="压线",
                  smooth_deg=40)
        kit.sweep([(0, 0, 0), (length, 0, 0)], profile("踢脚线", 1.0, lod), mat=mat_name, name="踢脚", smooth_deg=40)
        n = max(1, int(round(length / panel_w)))
        pw = length / n
        if lod == "near":
            for i in range(n):
                x0, x1 = i * pw + 0.07, (i + 1) * pw - 0.07
                z0, z1 = 0.2, height - 0.14
                loop = [(x0, -0.012, z0), (x1, -0.012, z0), (x1, -0.012, z1), (x0, -0.012, z1)]
                kit.sweep(loop, profile("镶板线", 1.0, lod), closed=True, mat=mat_name, name="镶板线框", up=(0, -1, 0),
                          smooth_deg=40)
    return _component(name, _k("wain", length, height, lod, panel_w, getattr(mat_name, "name", mat_name)), build, loc, rot_deg,
                      coll, "trim", lod, tags)


def coffered_ceiling(width=6.0, depth=5.0, cell=1.2, beam_w=0.22, beam_h=0.2, lod="near", mat_name=FRAME, loc=(0, 0, 0),
                     rot_deg=0.0, coll=None, name="方格藻井", **tags):
    """方格藻井 / 井字梁吊顶：周边框梁 + 纵横井字梁（梁底小线脚）+ 每格内一圈顶角线（近景）。
    原点 = 吊顶面中心（梁往下挂，z 从 -beam_h 到 0），x 宽 width、y 深 depth。"""
    def build():
        nx = max(1, int(round(width / cell)))
        ny = max(1, int(round(depth / cell)))
        _bx((width, depth, 0.02), (0, 0, 0.01), mat_name, "吊顶板")
        for i in range(nx + 1):
            x = -width / 2 + width * i / nx
            w = beam_w * (1.4 if i in (0, nx) else 1.0)
            _bx((w, depth, beam_h), (x, 0, -beam_h / 2), mat_name, "井字梁", bevel=0.006 if lod == "near" else 0)
        for j in range(ny + 1):
            y = -depth / 2 + depth * j / ny
            w = beam_w * (1.4 if j in (0, ny) else 1.0)
            _bx((width, w, beam_h), (0, y, -beam_h / 2), mat_name, "井字梁", bevel=0.006 if lod == "near" else 0)
        if lod == "near":
            cx, cy = width / nx, depth / ny
            for i in range(nx):
                for j in range(ny):
                    x0 = -width / 2 + cx * i + beam_w / 2
                    x1 = x0 + cx - beam_w
                    y0 = -depth / 2 + cy * j + beam_w / 2
                    y1 = y0 + cy - beam_w
                    loop = [(x0, y0, 0), (x0, y1, 0), (x1, y1, 0), (x1, y0, 0)]
                    kit.sweep(loop, profile("顶角线", 0.5, lod), closed=True, mat=mat_name, name="格内顶角线", smooth_deg=40)
    return _component(name, _k("coffer", width, depth, cell, beam_w, beam_h, lod, getattr(mat_name, "name", mat_name)), build,
                      loc, rot_deg, coll, "ceiling", lod, tags)


def skirting(path, lod="near", center=None, coll=None, name="踢脚线", mat_name=FRAME, **tags):
    """踢脚线：沿墙脚折线（室内走向：墙在行进右手边，或给 center=房间中心自动判，剖面朝房间里）。"""
    return _room_trim(path, "踢脚线", lod, center, coll, name, mat_name, tags)


def crown(path, lod="near", center=None, coll=None, name="顶角线", mat_name=FRAME, **tags):
    """顶角线：path 在吊顶高度（剖面从吊顶往下挂、往房间里出挑）。"""
    return _room_trim(path, "顶角线", lod, center, coll, name, mat_name, tags)


def _room_trim(path, kind, lod, center, coll, name, mat_name, tags):
    P = [tuple(p) for p in path]
    if center is not None:
        t0 = Vector(P[1]) - Vector(P[0])
        side = t0.cross(Vector((0, 0, 1)))
        if side.dot(Vector((center[0] - P[0][0], center[1] - P[0][1], 0))) < 0:   # 室内：剖面朝向 center
            P.reverse()
    closed = len(P) > 2 and (Vector(P[0]) - Vector(P[-1])).length < 1e-6
    if closed:
        P = P[:-1]
    o = kit.sweep(P, profile(kind, 1.0, lod), closed=closed, mat=mat_name, name=name, smooth_deg=40, coll=coll)
    kit.tag(o, role="trim", **tags)
    return o


def casing(width, height, arch=False, wall_t=0.2, both_sides=True, lod="near", loc=(0, 0, 0), rot_deg=0.0, coll=None,
           name="门窗套线", **tags):
    """室内门窗套线：沿洞口三边（拱形也行）扫室内套线剖面，两面都做。原点 = 洞口底边中点、墙 -Y 面。"""
    def build():
        path = kit.arch_outline(width, height, 12 if lod == "near" else 6, "arch" if arch else "rect", 0.0)
        prof = profile("室内套线", 1.0, lod)
        _frame_sweep(path, prof, 0.0, FRAME, "套线")
        if both_sides:
            _frame_sweep(path, prof, wall_t, FRAME, "套线", outward=1.0)
    return _component(name, _k("casing", width, height, arch, wall_t, both_sides, lod), build, loc, rot_deg, coll, "trim", lod,
                      tags)


# =========================================================================== 放到总图洞口上
def yaw_for_outward(nx, ny):
    """构件 rot_deg：让构件的 -Y（朝外）对准外法线 (nx, ny)。"""
    return math.degrees(math.atan2(nx, -ny))


def on_opening(fn, op, exterior="right", **kw):
    """把窗/门构件放到总图洞口上：op = plan.openings() 的一项；exterior = 墙的哪一侧是外面（'right'/'left'，
    相对墙 p0→p1；外墙圈逆时针时外面在 right）。自动给 width/height/wall_t/arch/loc/rot_deg。"""
    n = Vector((op["normal"][0], op["normal"][1], 0.0))
    ne = -n if exterior == "right" else n
    t = float(op["wall_thickness"])
    bc = op["bottom_center"]
    loc = (bc[0] + ne.x * t / 2, bc[1] + ne.y * t / 2, bc[2])
    args = dict(width=op["width"], height=op["height"], wall_t=t, loc=loc, rot_deg=yaw_for_outward(ne.x, ne.y))
    if fn in (castle_window, french_door):
        args["arch"] = op.get("shape") == "arch" or op.get("kind") == "arch"
    if fn is castle_window and op.get("frosted"):
        args["frosted"] = True
    args.update(kw)
    return fn(**args)

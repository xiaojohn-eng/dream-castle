# -*- coding: utf-8 -*-
"""
ZOO.py —— 梦想城堡别墅 · 小动物园（照 _template.py 抄的）

范围：总图 modules[ZOO].zones（x -127~-42，y 40~136）。
内容：5 个分区（羊驼、梅花鹿、兔子村、猫院、狗院）和棚舍、谷仓饲养小屋、亲子喂食区、3 道双重门、园内两条路，
     木柱横木围栏（该加网的加网，兔子村和猫院加顶网）、碎石木屑地面、草地、水槽草料架遮阴棚食盆盐砖，
     遮阴树和草丛（真素材，实例化），动物多只多姿态（站、低头吃草、卧），每只按 web/数据约定.md 打 extras。
产物：blender/out/ZOO.blend（高精）、ZOO.glb（网页桌面）、ZOO-手机.glb、ZOO.stats.json；检查图 qa/modules/ZOO/。
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/ZOO.py" -- [--quick] [--only 名字,名字]
"""
import os
import sys
import math
import json
import random
import struct

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy     # noqa: E402
import bmesh   # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
import kit     # noqa: E402
import mat     # noqa: E402
import plan    # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import ZOO_animals as za   # noqa: E402
import ZOO_scene as zs
import ZOO_tex as zt     # noqa: E402
za.TEX_DIR = os.path.join(ROOT, "blender", "out", "ZOO_tex")

CODE = "ZOO"
NAME_ZH = "小动物园"
RNG = random.Random(20261222)
G = 0.02          # 草地面层顶
G2 = 0.035        # 碎石、木屑面层顶
OUT = os.path.join(ROOT, "blender", "out")

ZOO = plan.outdoor()["zoo"]
PD = {p["id"]: p for p in ZOO["paddocks"]}


# =========================================================================== 小工具
def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def inset(poly, d):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return rect(min(xs) + d, min(ys) + d, max(xs) - d, max(ys) - d)


def join(objs, name):
    objs = [o for o in objs if o is not None]
    bpy.context.view_layer.update()
    for o in objs:
        if o.modifiers:
            kit.apply_modifiers(o)
        if o.data.users > 1:
            o.data = o.data.copy()
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs,
                                       selected_editable_objects=objs):
            bpy.ops.object.join()
    o = objs[0]
    bpy.context.view_layer.update()
    o.data.transform(o.matrix_basis)
    o.matrix_basis.identity()
    o.name = name
    o.data.name = name
    return o


def fixloc(o):
    """kit.extrude_polygon 的物体原点在形心：把位置烘进网格、原点归零，之后再设旋转和位置。"""
    from mathutils import Matrix
    o.data.transform(Matrix.Translation(o.location))
    o.location = (0, 0, 0)
    return o


def tinted(base, rgb, name, rough=None):
    """共享材质的调色版：同一张贴图乘一个颜色（导出成 baseColorFactor，不多贴图）。"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    src = mat.get(base)
    m = src.copy()
    m.name = name
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    lk = bsdf.inputs["Base Color"].links
    if lk:
        img_out = lk[0].from_socket
        nt.links.remove(lk[0])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(img_out, mx.inputs[6])
        mx.inputs[7].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        nt.links.new(mx.outputs[2], bsdf.inputs["Base Color"])
    if rough is not None and not bsdf.inputs["Roughness"].links:
        bsdf.inputs["Roughness"].default_value = rough
    return m


_WIRE = {}


def wire_mat(cell_m=0.05, name="ZOO_铁丝网", rgb=(0.62, 0.64, 0.66), line_px=3):
    """镀锌焊接网：程序画一张 64 px 的网格小图（透明裁切），按米制 UV 平铺。"""
    if name in _WIRE:
        return _WIRE[name]
    n = 64
    png = os.path.join(OUT, "ZOO_tex", name + ".png")
    os.makedirs(os.path.dirname(png), exist_ok=True)
    img = bpy.data.images.new(name, n, n, alpha=True)
    px = np.zeros((n, n, 4), dtype=np.float32)
    for i in range(n):
        for j in range(n):
            on = i < line_px or j < line_px
            if on:
                px[i, j] = (rgb[0], rgb[1], rgb[2], 1.0)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = png
    img.file_format = "PNG"
    img.save()
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / cell_m, 1.0 / cell_m, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    tx.interpolation = "Closest"
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
    rd = nt.nodes.new("ShaderNodeMath")
    rd.operation = "ROUND"
    nt.links.new(tx.outputs["Alpha"], rd.inputs[0])
    nt.links.new(rd.outputs[0], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.8
    bsdf.inputs["Roughness"].default_value = 0.4
    m.surface_render_method = "DITHERED"
    m.use_backface_culling = False
    try:
        m.blend_method = "CLIP"
    except Exception:
        pass
    _WIRE[name] = m
    return m


# 材质
M = {}


def mats():
    M["柱"] = tinted("木平台", (1.32, 1.22, 1.06), "ZOO_木_风化")            # 围栏柱、横木
    M["木"] = mat.get("木平台")                                               # 平台、长椅
    M["红"] = tinted("木平台", (1.0, 0.36, 0.30), "ZOO_木_谷仓红")            # 谷仓
    M["棚"] = tinted("木平台", (0.86, 0.74, 0.58), "ZOO_木_棚舍")             # 棚舍、兔屋
    M["白"] = mat.paint("#EDE8DE", 0.55, name="ZOO_白漆木")
    M["屋面"] = mat.paint("#4F555C", 0.42, name="ZOO_镀铝锌屋面", metallic=0.7)
    M["镀锌"] = mat.paint("#A8ADB1", 0.35, name="ZOO_镀锌钢", metallic=0.9)
    M["黑铁"] = mat.get("漆金属_黑")
    M["草料"] = mat.paint("#C7A25B", 0.95, name="ZOO_干草")
    M["草料暗"] = mat.paint("#A88A4C", 0.95, name="ZOO_干草_旧")
    M["盐砖"] = mat.paint("#E2CFC6", 0.8, name="ZOO_盐砖")
    M["布"] = mat.paint("#EFE6D2", 0.85, name="ZOO_遮阳帆布")
    M["剑麻"] = mat.paint("#B89B6A", 0.95, name="ZOO_剑麻绳")
    M["猫毯"] = mat.paint("#8A7A6C", 0.95, name="ZOO_猫爬架毯")
    M["水泥"] = mat.paint("#B9B5AD", 0.8, name="ZOO_水泥")
    M["水"] = mat.get("水_鱼池")
    M["玻璃"] = mat.get("玻璃_清")
    M["草地"] = mat.get("草坪")
    M["碎石"] = mat.get("砾石路")
    M["木屑"] = mat.get("树皮覆盖土")
    M["红塑"] = mat.get("塑料_红")
    M["黄塑"] = mat.get("塑料_黄")
    M["蓝塑"] = mat.get("塑料_蓝")
    M["白塑"] = mat.get("塑料_白")
    M["网"] = wire_mat(0.05, "ZOO_焊接网50")
    M["网细"] = wire_mat(0.025, "ZOO_焊接网13", line_px=4)
    M["顶网"] = wire_mat(0.05, "ZOO_顶网", rgb=(0.12, 0.12, 0.12), line_px=2)
    M["水下网"] = wire_mat(0.05, "ZOO_水下格栅", rgb=(0.22, 0.31, 0.31), line_px=2)


# =========================================================================== 地面
def ground():
    zone = rect(-126.95, 40.05, -42.05, 135.95)
    g = zs.grid_ground("ZOO_地面_草地", -126.95, 40.05, -42.05, 135.95, 1.25, G,
                       zs.vcol_tint("草地_野", "ZOO_地_草地"), zs.lawn_color,
                       low=(-62.79, 84.6, -51.21, 97.4, 0.004))   # 谷仓地板下的草压低 1.6 厘米，不和地板打架
    kit.tag(g, role="floor", collide=True, label_zh="动物园草地")
    # 园路（碎石）+ 木边条
    paths = [rect(-91.75, 40.3, -88.25, 98.0), rect(-88.25, 80.5, -42.3, 83.5),
             rect(-45.0, 83.5, -43.0, 102.6), rect(-46.0, 100.6, -43.0, 102.6),
             rect(-69.2, 78.0, -66.8, 80.5)]
    for i, p in enumerate(paths):
        o = kit.polygon_floor(p, G2, 0.02, M["碎石"], name="ZOO_园路_%d" % i)
        kit.tag(o, role="floor", collide=True, label_zh="园路")
    edge = []
    for (x0, y0, x1, y1) in [(-91.75, 40.3, -91.75, 98.0), (-88.25, 44.6, -88.25, 80.5),
                             (-88.25, 80.5, -46.2, 80.5), (-88.25, 83.5, -63.2, 83.5), (-50.8, 83.5, -46.2, 83.5)]:
        L = math.hypot(x1 - x0, y1 - y0)
        yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
        edge.append(kit.box((L, 0.04, 0.09), ((x0 + x1) / 2, (y0 + y1) / 2, 0), yaw, M["柱"], "边条", anchor="bottom"))
    join(edge, "ZOO_园路木边条")
    # 喂食区碎石、谷仓门前
    o = kit.polygon_floor(rect(-69.8, 100.2, -46.2, 115.8), G2, 0.02, M["碎石"], name="ZOO_喂食区地面")
    kit.tag(o, role="floor", collide=True, label_zh="亲子喂食区")
    o = kit.polygon_floor(rect(-63.0, 83.5, -51.0, 84.4), G2, 0.02, M["碎石"], name="ZOO_谷仓门前")
    o = kit.polygon_floor(rect(-63.0, 116.0, -50.0, 118.0), G2, 0.02, M["碎石"], name="ZOO_兔村入口")
    # 兔村、猫院、狗院木屑（留几块草地斑块：草地在下层，木屑挖洞）
    brown = (1.0, 0.9, 0.78)
    for nm, cx, cy, rx, ry, sd in (("ZOO_兔村木屑", -56.3, 123.4, 3.0, 2.3, 3), ("ZOO_兔村木屑", -64.3, 123.6, 1.8, 1.6, 4),
                                   ("ZOO_猫院木屑", -78.6, 74.4, 2.8, 2.2, 5), ("ZOO_狗院木屑", -71.4, 72.6, 2.6, 2.0, 6),
                                   ("ZOO_狗院木屑", -65.6, 74.4, 2.6, 2.4, 7)):
        o = zs.patch(nm, cx, cy, rx, ry, "树皮覆盖土", G + 0.004, sd, brown)
        kit.tag(o, role="floor", collide=True)


# =========================================================================== 围栏
_POST = {}
_POST_PLAIN = {}


def post_src(h, w=0.14):
    key = (round(h, 2), w)
    if key not in _POST:
        o = kit.beveled_box((w, w, h), (0, 0, 0), 0, M["柱"], "ZOO_柱源_%.1f" % h, anchor="bottom", width=0.012)
        # 柱顶削斜（排雨）
        kit.apply_modifiers(o)
        pl = kit.box((w, w, h), (0, 0, 0), 0, M["柱"], "ZOO_柱简_%.1f" % h, anchor="bottom")
        _POST_PLAIN[o.data.name] = pl.data
        bpy.data.objects.remove(pl, do_unlink=True)
        _POST[key] = o
        o.location = (0, -1000 - len(_POST) * 2, 0)
        o.hide_render = True
        o.hide_viewport = True
    return _POST[key]


def fence(p0, p1, h, rails, mesh=None, mesh_z=(0.05, None), gaps=(), name="围栏", spacing=2.4, post_w=0.14,
          side=1.0):
    """一段直围栏：木柱（实例）+ 横木 + 可选焊接网。gaps=[(离 p0 起, 止)] 留门洞。side=横木钉在哪一侧。"""
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy * side, ux * side
    yaw = math.degrees(math.atan2(uy, ux))
    pieces = []
    s = 0.0
    for g0, g1 in sorted(gaps):
        pieces.append((s, g0))
        s = g1
    pieces.append((s, L))
    src = post_src(h + 0.1, post_w)
    out = []
    posts = set()
    for a, b in pieces:
        if b - a < 0.05:
            continue
        n = max(1, int(math.ceil((b - a) / spacing)))
        for i in range(n + 1):
            posts.add(round(a + (b - a) * i / n, 3))
    for t in sorted(posts):
        o = kit.dup(src, (x0 + ux * t, y0 + uy * t, -0.1), yaw, name=name + "_柱")
        o.hide_render = False
        o.hide_viewport = False
        out.append(o)
    rail_objs = []
    for a, b in pieces:
        if b - a < 0.05:
            continue
        cx, cy = x0 + ux * (a + b) / 2, y0 + uy * (a + b) / 2
        for rz in rails:
            off = post_w / 2 + 0.025
            rail_objs.append(kit.box((b - a + 0.1, 0.05, 0.11), (cx + nx * off, cy + ny * off, rz), yaw, M["柱"], "横木",
                                     anchor="center"))
        if mesh is not None:
            z0, z1 = mesh_z[0], (mesh_z[1] if mesh_z[1] is not None else h - 0.03)
            off = -(post_w / 2 + 0.005)
            pn = kit.box((b - a, 0.004, z1 - z0), (cx + nx * off, cy + ny * off, z0), yaw, mesh, "网", anchor="bottom")
            pn["float_ok"] = True
            kit.tag(pn, role="glass")
            out.append(pn)
    if rail_objs:
        r = join(rail_objs, name + "_横木")
        kit.tag(r, collide=True)
        r["float_ok"] = True
        out.append(r)
    return out


def fence_loop(poly, h, rails, mesh=None, gaps=None, name="围栏", **kw):
    gaps = gaps or {}
    out = []
    n = len(poly)
    for i in range(n):
        out += fence(poly[i], poly[(i + 1) % n], h, rails, mesh, gaps=gaps.get(i, ()), name="%s_%d" % (name, i), **kw)
    return out


def gate_leaf(hinge, yaw, width, h, open_deg=0.0, mesh=None, name="门扇"):
    """木框门扇：两竖梃、三横档、斜撑、焊接网、黑铁合页和门闩。原点在合页轴，绕 Z 开合。"""
    piv = bpy.data.objects.new(name, None)
    kit._coll(None).objects.link(piv)
    piv.location = (hinge[0], hinge[1], 0.05)
    piv.rotation_euler = (0, 0, math.radians(yaw + open_deg))
    parts = []
    w = width - 0.04
    parts.append(kit.box((0.09, 0.07, h), (0.065, 0, 0), 0, M["柱"], "梃", anchor="bottom"))
    parts.append(kit.box((0.09, 0.07, h), (w - 0.045, 0, 0), 0, M["柱"], "梃", anchor="bottom"))
    for z in (0.06, h / 2, h - 0.06):
        parts.append(kit.box((w - 0.1, 0.06, 0.09), (w / 2 + 0.01, 0, z), 0, M["柱"], "档"))
    dl = math.hypot(w - 0.18, h / 2 - 0.12)
    ang = math.degrees(math.atan2(h / 2 - 0.12, w - 0.18))
    parts.append(kit.box((dl, 0.05, 0.08), (w / 2, 0.0, h * 0.25), (0, -ang, 0), M["柱"], "撑"))
    if mesh is not None:
        pn = kit.box((w - 0.16, 0.004, h - 0.14), (w / 2, -0.04, 0.07), 0, mesh, "网", anchor="bottom")
        parts.append(pn)
    for z in (0.2, h - 0.2):
        parts.append(kit.box((0.22, 0.08, 0.04), (0.11, 0, z), 0, M["黑铁"], "合页"))
    parts.append(kit.box((0.18, 0.1, 0.05), (w - 0.05, 0, h * 0.62), 0, M["黑铁"], "门闩"))
    leaf = join(parts, name + "_扇")
    leaf.parent = piv
    leaf.location = (0, 0, 0)
    leaf.rotation_euler = (0, 0, 0)
    kit.tag(piv, role="gate", label_zh="门", x_hinge=[round(hinge[0], 2), round(hinge[1], 2)], x_open_deg=95)
    piv["float_ok"] = True
    return piv


def gate_pair(p0, p1, h, mesh, name, double_leaf=False, open_deg=0.0):
    """在 p0→p1 的门洞里装门（单扇或对开）。"""
    x0, y0 = p0
    x1, y1 = p1
    W = math.hypot(x1 - x0, y1 - y0)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    if double_leaf:
        gate_leaf(p0, yaw, W / 2, h, open_deg, mesh, name + "_左")
        gate_leaf(p1, yaw + 180, W / 2, h, -open_deg, mesh, name + "_右")
    else:
        gate_leaf(p0, yaw, W, h, open_deg, mesh, name)


def all_fences():
    al = PD["Z_ALPACA"]
    # ---------- 外围（动物园边界）1.5 m 木柱横木 + 焊接网
    E, W, S, N = -42.25, -126.75, 40.25, 135.75
    # 南边：猫狗门 x -75（宽 1.2），服务车门 x -90（宽 4）
    fence((W, S), (E, S), 1.5, [0.35, 0.85, 1.4], M["网"], gaps=[(W * -1 - 92.0, W * -1 - 88.0 + 0.0),
                                                                  (W * -1 - 75.6, W * -1 - 74.4)], name="ZOO_外围南")
    # 东边：主入口 y 80.5~83.5
    fence((E, S), (E, N), 1.5, [0.35, 0.85, 1.4], M["网"], gaps=[(80.5 - S, 83.5 - S)], name="ZOO_外围东")
    fence((E, N), (W, N), 1.5, [0.35, 0.85, 1.4], M["网"], name="ZOO_外围北")
    fence((W, N), (W, S), 1.5, [0.35, 0.85, 1.4], M["网"], name="ZOO_外围西")
    # ---------- 羊驼 1.5 m（木柱 + 4 道横木，不用带刺铁丝）。南边 x -90 门；东边喂食槽段
    # 第四版：下半挂 50 mm 焊接网，网底离地 0.05、顶到 1.0（孩子钻不进；不是上大下小的牛网）
    fence((-125, 98), (-70, 98), 1.5, [0.3, 0.7, 1.05, 1.42], M["网"], mesh_z=(0.05, 1.0),
          gaps=[(34.25, 35.75), (12.0, 15.0)], name="ZOO_羊驼南")
    fence((-70, 98), (-70, N), 1.5, [0.3, 0.7, 1.05, 1.42], M["网"], mesh_z=(0.05, 1.0), name="ZOO_羊驼东")
    fence((-125, N), (-125, 98), 1.5, [0.3, 0.7, 1.05, 1.42], M["网"], mesh_z=(0.05, 1.0), name="ZOO_羊驼西")
    # ---------- 梅花鹿 2.4 m：木柱 + 横木 + 网，网底离地 ≤50 mm；东边进鹿门 y 60、服务门 y 86~89
    fence((-92, 42), (-92, 94), 2.4, [0.15, 1.2, 2.35], M["网"], gaps=[(17.25, 18.75), (44.0, 47.5)],
          name="ZOO_鹿东", spacing=2.4, post_w=0.16)
    fence((-92, 94), (-125, 94), 2.4, [0.15, 1.2, 2.35], M["网"], name="ZOO_鹿北", post_w=0.16)
    fence((-125, 94), (-125, 42), 2.4, [0.15, 1.2, 2.35], M["网"], name="ZOO_鹿西", post_w=0.16)
    fence((-125, 42), (-92, 42), 2.4, [0.15, 1.2, 2.35], M["网"], name="ZOO_鹿南", post_w=0.16)
    # ---------- 猫院 2.4 m 全网 + 顶网（fence_h 1.8 以上再加 0.6 网到顶）
    fence((-88, 42), (-88, 78), 2.4, [0.15, 1.8, 2.35], M["网"], gaps=[(23.48, 24.52)], name="ZOO_猫西")
    fence((-88, 78), (-75, 78), 2.4, [0.15, 1.8, 2.35], M["网"], name="ZOO_猫北")
    fence((-75, 42), (-88, 42), 2.4, [0.15, 1.8, 2.35], M["网"], gaps=[(0.88, 1.92)], name="ZOO_猫南")
    # ---------- 猫狗之间 x -75（猫院和狗院共用）
    fence((-75, 78), (-75, 42), 2.4, [0.15, 1.8, 2.35], M["网"], name="ZOO_猫狗隔")
    # ---------- 狗院 1.8 m 全网，底部埋网
    fence((-75, 78), (-62, 78), 1.8, [0.15, 0.95, 1.75], M["网"], gaps=[(6.0, 7.2)], name="ZOO_狗北")
    fence((-62, 78), (-62, 42), 1.8, [0.15, 0.95, 1.75], M["网"], name="ZOO_狗东")
    fence((-62, 42), (-75, 42), 1.8, [0.15, 0.95, 1.75], M["网"], gaps=[(11.08, 12.12)], name="ZOO_狗南")
    # ---------- 兔子村：1.2 m 细网（13 mm）+ 上面普通网到 2.3 m + 顶网
    fence((-68, 118), (-46, 118), 2.3, [0.1, 1.2, 2.25], M["网细"], mesh_z=(0.03, 1.2), gaps=[(11.48, 12.52)],
          name="ZOO_兔南")
    fence((-46, 118), (-46, 135.45), 2.3, [0.1, 1.2, 2.25], M["网细"], mesh_z=(0.03, 1.2), name="ZOO_兔东")
    fence((-46, 135.45), (-68, 135.45), 2.3, [0.1, 1.2, 2.25], M["网细"], mesh_z=(0.03, 1.2), name="ZOO_兔北")
    fence((-68, 135.45), (-68, 118), 2.3, [0.1, 1.2, 2.25], M["网细"], mesh_z=(0.03, 1.2), name="ZOO_兔西")
    for (a, b) in [((-68, 118), (-46, 118)), ((-46, 118), (-46, 135.45)), ((-46, 135.45), (-68, 135.45)),
                   ((-68, 135.45), (-68, 118))]:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        pn = kit.box((L, 0.004, 1.0), ((a[0] + b[0]) / 2 - nx * 0.075, (a[1] + b[1]) / 2 - ny * 0.075, 1.22), yaw,
                     M["网"], "ZOO_兔上网", anchor="bottom")
        pn["float_ok"] = True
        kit.tag(pn, role="glass")
    # 顶网 + 中间支撑柱
    for nm, (x0, y0, x1, y1), z in [("ZOO_兔村顶网", (-68, 118, -46, 135.45), 2.33), ("ZOO_猫院顶网", (-88, 42, -75, 78), 2.43)]:
        pn = kit.box((x1 - x0, y1 - y0, 0.004), ((x0 + x1) / 2, (y0 + y1) / 2, z), 0, M["顶网"], nm, anchor="bottom")
        pn["float_ok"] = True
        pn.visible_shadow = False
        kit.tag(pn, role="glass", label_zh="防鹰防猫顶网")
    for (x, y) in [(-57, 124), (-57, 130), (-51, 127)]:
        kit.dup(post_src(2.3 + 0.1), (x, y, -0.1), 0, name="ZOO_兔村顶网柱").hide_render = False
    for y in (54, 66):
        kit.dup(post_src(2.4 + 0.1), (-81.5, y, -0.1), 0, name="ZOO_猫院顶网柱").hide_render = False
    for o in bpy.data.objects:
        if o.name.startswith(("ZOO_兔村顶网柱", "ZOO_猫院顶网柱")):
            o.hide_viewport = False
    # ---------- 喂食区木板围栏 1.0 m（板墙），留出入口
    board_fence((-46.2, 100.2), (-46.2, 115.8), gaps=[(0.4, 2.4)], name="ZOO_喂食区东栏")
    board_fence((-46.2, 115.8), (-69.8, 115.8), gaps=[(9.2, 11.2)], name="ZOO_喂食区北栏")
    board_fence((-69.8, 100.2), (-46.2, 100.2), gaps=[(18.5, 22.0)], name="ZOO_喂食区南栏")
    # ---------- 3 道双重门
    double_gates()
    # ---------- 各区单门
    gate_pair((-90.75, 98), (-89.25, 98), 1.45, M["网"], "ZOO_门_羊驼")
    gate_pair((-113.0, 98), (-110.0, 98), 1.45, M["网"], "ZOO_门_羊驼服务", double_leaf=True)
    gate_pair((-92, 59.25), (-92, 60.75), 2.3, M["网"], "ZOO_门_梅花鹿")
    gate_pair((-92, 86.0), (-92, 89.5), 2.3, M["网"], "ZOO_门_鹿服务", double_leaf=True)
    gate_pair((-88, 65.48), (-88, 66.52), 2.3, M["网"], "ZOO_门_猫院")
    gate_pair((-69.0, 78), (-67.8, 78), 1.75, M["网"], "ZOO_门_狗院")
    gate_pair((-56.52, 118), (-55.48, 118), 2.2, M["网细"], "ZOO_门_兔村")


def board_fence(p0, p1, gaps=(), name="板栏", h=1.0):
    """喂食区的木板围栏：木柱 + 竖板（板缝 2 cm）+ 顶横木（扶手）。"""
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    yaw = math.degrees(math.atan2(uy, ux))
    pieces = []
    s = 0.0
    for g0, g1 in sorted(gaps):
        pieces.append((s, g0))
        s = g1
    pieces.append((s, L))
    boards = []
    src = post_src(h + 0.15, 0.12)
    for a, b in pieces:
        n = max(1, int(math.ceil((b - a) / 2.0)))
        for i in range(n + 1):
            t = a + (b - a) * i / n
            o = kit.dup(src, (x0 + ux * t, y0 + uy * t, -0.1), yaw, name=name + "_柱")
            o.hide_render = False
            o.hide_viewport = False
        cx, cy = x0 + ux * (a + b) / 2, y0 + uy * (a + b) / 2
        boards.append(kit.box((b - a + 0.1, 0.06, 0.14), (cx, cy, h), yaw, M["木"], "扶手", anchor="bottom"))
        boards.append(kit.box((b - a, 0.04, 0.1), (cx, cy, 0.35), yaw, M["柱"], "下横木"))
        k = int((b - a) / 0.16)
        for j in range(k):
            t = a + 0.08 + j * (b - a - 0.16) / max(1, k - 1)
            boards.append(kit.box((0.14, 0.022, h - 0.08), (x0 + ux * t - uy * 0.045, y0 + uy * t + ux * 0.045, G2),
                                  yaw, M["木"], "竖板", anchor="bottom"))
    o = join(boards, name)
    kit.tag(o, collide=True)
    o["float_ok"] = True
    return o


def double_gates():
    m = M["网"]
    # 1) 主入口（x -42 , y 82）：外门在外围栏 x -42.25，内门在 x -46，中间是 3.75 m 的缓冲小院
    gate_pair((-42.25, 80.5), (-42.25, 83.5), 1.45, m, "ZOO_双重门1_外门", double_leaf=True)
    fence((-42.25, 80.3), (-46.0, 80.3), 1.5, [0.35, 0.85, 1.4], m, name="ZOO_双重门1_侧栏南")
    fence((-46.0, 83.7), (-42.25, 83.7), 1.5, [0.35, 0.85, 1.4], m, name="ZOO_双重门1_侧栏北")
    fence((-46.0, 80.3), (-46.0, 80.5), 1.5, [0.35, 0.85, 1.4], m, name="ZOO_双重门1_内柱南")
    fence((-46.0, 83.5), (-46.0, 83.7), 1.5, [0.35, 0.85, 1.4], m, name="ZOO_双重门1_内柱北")
    gate_pair((-46.0, 80.5), (-46.0, 83.5), 1.45, m, "ZOO_双重门1_内门", double_leaf=True, open_deg=0)
    # 2) 猫狗专用（x -75, y 40）：外门在外围栏，缓冲小院 x -77.5~-72.5、y 40.25~42，再分别进猫院、狗院
    gate_pair((-75.6, 40.25), (-74.4, 40.25), 2.3, m, "ZOO_双重门2_外门")
    fence((-77.5, 40.25), (-77.5, 42.0), 2.4, [0.15, 1.8, 2.35], m, name="ZOO_双重门2_侧栏西")
    fence((-72.5, 40.25), (-72.5, 42.0), 2.4, [0.15, 1.8, 2.35], m, name="ZOO_双重门2_侧栏东")
    # 第四版：缓冲院外围这一段从 1.5 加到 2.4（上段加网），门上加门楣，顶上加顶网，猫跳不出去
    fence((-77.5, 40.25), (-72.5, 40.25), 2.4, [2.35], m, mesh_z=(1.45, 2.37), gaps=[(1.9, 3.1)],
          name="ZOO_双重门2_外围加高")
    lt = kit.box((1.34, 0.12, 0.1), (-75.0, 40.25, 2.36), 0, M["柱"], "ZOO_双重门2_门楣", anchor="bottom")
    lt["float_ok"] = True
    pn = kit.box((5.0, 1.75, 0.004), (-75.0, 41.125, 2.43), 0, M["顶网"], "ZOO_双重门2_缓冲院顶网", anchor="bottom")
    pn["float_ok"] = True
    pn.visible_shadow = False
    kit.tag(pn, role="glass", label_zh="缓冲院顶网（猫跳不出去）")
    gate_pair((-76.92, 42.0), (-75.88, 42.0), 2.3, m, "ZOO_双重门2_进猫院")
    gate_pair((-74.12, 42.0), (-73.08, 42.0), 1.75, m, "ZOO_双重门2_进狗院")
    # 3) 服务车（x -90, y 40，宽 4）：外门在外围栏，缓冲区 x -92~-88、y 40.25~44.6，内门在 y 44.6
    gate_pair((-92.0, 40.25), (-88.0, 40.25), 1.45, m, "ZOO_双重门3_外门", double_leaf=True)
    fence((-92.0, 40.25), (-92.0, 42.0), 2.4, [0.15, 1.2, 2.35], m, name="ZOO_双重门3_侧栏西", post_w=0.16)
    fence((-88.0, 40.25), (-88.0, 42.0), 2.4, [0.15, 1.8, 2.35], m, name="ZOO_双重门3_侧栏东")
    # 第四版：内门东头和猫院西柱之间原有 0.158 m 缝，补一根 0.14 门柱，门扇东头挪到柱边
    kit.box((0.14, 0.14, 1.6), (-88.14, 44.6, -0.1), 0, M["柱"], "ZOO_双重门3_内门东柱", anchor="bottom")
    gate_pair((-91.84, 44.6), (-88.24, 44.6), 1.45, m, "ZOO_双重门3_内门", double_leaf=True)
    for nm, x, y in [("1", -44.1, 82.0), ("2", -75.0, 41.1), ("3", -90.0, 42.4)]:
        kit.tag(bpy.data.objects["ZOO_双重门%s_外门" % nm if nm == "2" else "ZOO_双重门%s_外门_左" % nm],
                x_double_gate=True, label_zh="双重门（两道门之间是缓冲小院，先关外门再开内门）")


# =========================================================================== 建筑：谷仓、棚舍
def xz_extrude(profile, y_north, length, m, name, thick_holes=None):
    """把 (x,z) 剖面沿 -Y 方向拉伸 length（从 y_north 往南）。"""
    o = fixloc(kit.extrude_polygon(profile, 0, length, m, name=name, holes=thick_holes))
    o.rotation_euler = (math.radians(90), 0, 0)
    o.location = (0, y_north, 0)
    bpy.context.view_layer.update()
    return o


def gambrel(cx, w, h_wall, h_knee, h_ridge, knee_in):
    hw = w / 2
    return [(cx - hw, h_wall), (cx - hw + knee_in, h_knee), (cx, h_ridge), (cx + hw - knee_in, h_knee), (cx + hw, h_wall)]


def offset_line(pts, d):
    """折线法向外偏（向上）d。"""
    out = []
    n = len(pts)
    for i, (x, z) in enumerate(pts):
        nrm = []
        for j in (i - 1, i):
            if 0 <= j < n - 1:
                ax, az = pts[j]
                bx, bz = pts[j + 1]
                L = math.hypot(bx - ax, bz - az)
                nrm.append((-(bz - az) / L, (bx - ax) / L))
        nx = sum(a for a, b in nrm) / len(nrm)
        nz = sum(b for a, b in nrm) / len(nrm)
        k = math.hypot(nx, nz)
        nx, nz = nx / k, nz / k
        if len(nrm) == 2:
            c = nrm[0][0] * nrm[1][0] + nrm[0][1] * nrm[1][1]
            s = d / math.sqrt((1 + c) / 2)
        else:
            s = d
        out.append((x + nx * s, z + nz * s))
    return out


def barn():
    bz = ZOO["barn"]
    cx = -57.0
    y0, y1 = 84.4, 97.6
    W = 12.0
    hw = W / 2
    hwall, hknee, hridge = 3.6, 5.6, 7.0
    prof = gambrel(cx, W, hwall, hknee, hridge, 1.6)
    parts = []
    # 山墙（南北），竖板加压条
    gable = [(cx - hw, 0.0), (cx + hw, 0.0)] + list(reversed(prof))
    gable = [(cx - hw, 0.0), (cx + hw, 0.0)] + [p for p in reversed(prof)]
    DW, DH = 1.9, 3.45                              # 大门半宽、门洞高
    door_hole = [(cx - hw, 0.0), (cx - DW - 0.02, 0.0), (cx - DW - 0.02, DH), (cx + DW + 0.02, DH),
                 (cx + DW + 0.02, 0.0), (cx + hw, 0.0)] + list(reversed(prof))
    parts.append(xz_extrude(gable, y1, 0.2, M["红"], "山墙"))
    parts.append(xz_extrude(door_hole, y0 + 0.2, 0.2, M["红"], "山墙"))     # 南山墙开门洞
    for s_ in (-1, 1):                              # 门框（门套立柱）
        parts.append(kit.box((0.12, 0.06, DH), (cx + s_ * (DW + 0.08), y0 - 0.03, 0), 0, M["白"], "门套", anchor="bottom"))
    # 长墙（东西）
    for xx in (cx - hw + 0.1, cx + hw - 0.1):
        parts.append(kit.box((0.2, y1 - y0, hwall), (xx, (y0 + y1) / 2, 0), 0, M["红"], "长墙", anchor="bottom"))
    # 压条（竖向，0.6 m 一根）
    bat = []
    x = cx - hw + 0.3
    while x < cx + hw - 0.2:
        hz = None
        for i in range(len(prof) - 1):
            ax, az = prof[i]
            bx_, bz_ = prof[i + 1]
            if ax <= x <= bx_:
                hz = az + (bz_ - az) * (x - ax) / (bx_ - ax)
        hz = hz or hwall
        if not (cx - 2.0 < x < cx + 2.0):          # 大门位置不贴
            bat.append(kit.box((0.06, 0.03, hz - 0.05), (x, y0 - 0.0, 0), 0, M["红"], "压条", anchor="bottom"))
        else:
            bat.append(kit.box((0.06, 0.03, hz - 3.75), (x, y0, 3.7), 0, M["红"], "压条", anchor="bottom"))
        bat.append(kit.box((0.06, 0.03, hz - 0.05), (x, y1 + 0.015, 0), 0, M["红"], "压条", anchor="bottom"))
        x += 0.6
    for xx, sgn in ((cx - hw, -1), (cx + hw, 1)):
        yy = y0 + 0.3
        while yy < y1 - 0.2:
            bat.append(kit.box((0.03, 0.06, hwall - 0.05), (xx + sgn * 0.015, yy, 0), 0, M["红"], "压条", anchor="bottom"))
            yy += 0.6
    parts += bat
    # 白色转角板、檐口封檐板
    for xx in (cx - hw, cx + hw):
        for yy in (y0, y1):
            parts.append(kit.box((0.22, 0.22, hwall), (xx, yy, 0), 0, M["白"], "转角板", anchor="bottom"))
    for yy, s in ((y0 - 0.06, 1), (y1 + 0.06, 1)):
        for i in range(len(prof) - 1):
            (ax, az), (bx_, bz_) = offset_line(prof, 0.05)[i], offset_line(prof, 0.05)[i + 1]
            L = math.hypot(bx_ - ax, bz_ - az) + 0.1
            ang = math.degrees(math.atan2(bz_ - az, bx_ - ax))
            parts.append(kit.box((L, 0.05, 0.22), ((ax + bx_) / 2, yy, (az + bz_) / 2), (0, -ang, 0), M["白"], "封檐"))
    # 大门两扇拆成单独的件（barn_doors），墙里不再有门扇；门上方的横梁留着
    parts.append(kit.box((4.6, 0.08, 0.1), (cx, y0 - 0.12, 3.52), 0, M["黑铁"], "门轨"))
    # 草料阁楼门
    parts.append(kit.box((1.5, 0.06, 1.3), (cx, y0 - 0.03, 4.3), 0, M["红"], "阁楼门", anchor="bottom"))
    for (w_, h_, x_, z_) in [(1.7, 0.12, cx, 4.24), (1.7, 0.12, cx, 5.66), (0.12, 1.5, cx - 0.79, 4.95),
                             (0.12, 1.5, cx + 0.79, 4.95)]:
        parts.append(kit.box((w_, 0.05, h_), (x_, y0 - (0.083 if h_ > w_ else 0.08), z_), 0, M["白"], "阁楼门框"))
    parts.append(kit.box((0.12, 0.12, 1.0), (cx, y0 - 0.7, 6.15), (90, 0, 0), M["红"], "吊草梁"))
    # 侧窗（白框 + 玻璃 + 十字窗棂）
    for xx, sgn in ((cx - hw, -1), (cx + hw, 1)):
        for yy in (88.0, 94.0):
            parts.append(kit.box((0.06, 1.0, 1.0), (xx + sgn * 0.08, yy, 1.5), 0, M["玻璃"], "窗玻璃", anchor="bottom"))
            for (dy, dz, sy, sz) in [(0, 1.5, 1.2, 0.1), (0, 2.5, 1.2, 0.1), (-0.55, 2.0, 0.1, 1.1), (0.55, 2.0, 0.1, 1.1),
                                     (0, 2.0, 1.0, 0.05), (0, 2.0, 0.05, 1.0)]:
                parts.append(kit.box((0.06, sy, sz), (xx + sgn * 0.11, yy + dy, dz), 0, M["白"], "窗框"))
    walls = join(parts, "ZOO_谷仓_墙门窗")
    barn_doors(cx, y0, DW)
    kit.tag(walls, label_zh="谷仓·饲养小屋（饲料间、工具间、兽医检查角、隔离间、休息室）", clickable=True, collide=True)
    # 屋面（双折线，镀铝锌金属瓦，出檐 0.4）
    top = offset_line(prof, 0.12)
    k1 = (prof[1][1] - prof[0][1]) / (prof[1][0] - prof[0][0])
    ext = [(prof[0][0] - 0.45, prof[0][1] - 0.45 * k1)] + prof[1:-1] + [(prof[-1][0] + 0.45, prof[-1][1] - 0.45 * k1)]
    ext_t = [(ext[0][0], ext[0][1] + 0.12)] + top[1:-1] + [(ext[-1][0], ext[-1][1] + 0.12)]
    ring = ext + list(reversed(ext_t))
    roof = xz_extrude(ring, y1 + 0.45, (y1 - y0) + 0.9, M["屋面"], "ZOO_谷仓_屋面")
    kit.tag(roof, role="roof", label_zh="谷仓屋面")
    # 屋面竖肋（金属瓦的立边）
    ribs = []
    yy = y0 - 0.4
    while yy <= y1 + 0.4:
        for i in range(len(ext_t) - 1):
            (ax, az), (bx_, bz_) = ext_t[i], ext_t[i + 1]
            L = math.hypot(bx_ - ax, bz_ - az)
            ang = math.degrees(math.atan2(bz_ - az, bx_ - ax))
            ribs.append(kit.box((L, 0.03, 0.03), ((ax + bx_) / 2, yy, (az + bz_) / 2 + 0.015), (0, -ang, 0), M["屋面"], "肋"))
        yy += 0.5
    r = join(ribs, "ZOO_谷仓_屋面肋")
    kit.tag(r, role="roof")
    # 屋脊通风小亭
    cu = [kit.box((1.4, 1.4, 1.0), (cx, 91.0, 6.7), 0, M["白"], "亭身", anchor="bottom")]
    for dx in (-0.45, 0.45):
        for dy in (-0.72, 0.72):
            pass
    for s_ in (-1, 1):
        cu.append(kit.box((0.04, 1.2, 0.6), (cx + s_ * 0.71, 91.0, 6.9), 0, M["红"], "百叶", anchor="bottom"))
        cu.append(kit.box((1.2, 0.04, 0.6), (cx, 91.0 + s_ * 0.71, 6.9), 0, M["红"], "百叶", anchor="bottom"))
    cu.append(kit.lathe([(0, 0), (1.15, 0), (0.0, 0.9)], 4, (cx, 91.0, 7.7), 45, M["屋面"], "亭顶"))
    cu.append(kit.cylinder(0.015, 0.7, (cx, 91.0, 8.55), mat=M["黑铁"], name="风向标杆", segments=8))
    cu.append(kit.box((0.5, 0.02, 0.18), (cx + 0.1, 91.0, 9.1), 0, M["黑铁"], "风向标"))
    c = join(cu, "ZOO_谷仓_通风亭")
    kit.tag(c, role="roof")
    # 两侧披屋（工具间、隔离间）
    for (xa, xb, door_x) in ((-66.0, -63.0, -64.5), (-51.0, -48.0, -49.5)):
        outer = xa if xa < -60 else xb
        inner = xb if xa < -60 else xa
        ps = []
        ps.append(kit.box((0.18, 10.0, 2.6), (outer, 91.0, 0), 0, M["红"], "披屋外墙", anchor="bottom"))
        for yy in (86.0, 96.0):
            prof2 = [(min(outer, inner), 0), (max(outer, inner), 0)]
            hi, lo = 3.5, 2.6
            if outer < inner:
                poly = [(outer, 0), (inner, 0), (inner, hi), (outer, lo)]
            else:
                poly = [(inner, 0), (outer, 0), (outer, lo), (inner, hi)]
            ps.append(xz_extrude(poly, yy + 0.09, 0.18, M["红"], "披屋山墙"))
        ps.append(kit.box((0.9, 0.06, 2.0), (door_x, 85.97, 0.03), 0, M["白"], "披屋门", anchor="bottom"))
        ps.append(kit.box((0.06, 0.08, 0.06), (door_x + 0.3, 85.9, 1.05), 0, M["黑铁"], "门把手"))
        o = join(ps, "ZOO_谷仓_披屋")
        kit.tag(o, collide=True, label_zh="谷仓披屋（工具间 / 隔离间）")
        # 披屋屋面
        L = math.hypot(3.4, 0.9)
        ang = math.degrees(math.atan2(0.9, 3.0))
        sx = -1 if outer < inner else 1
        rf = kit.box((L, 10.6, 0.1), ((xa + xb) / 2 + sx * 0.2, 91.0, 3.1), (0, sx * ang, 0), M["屋面"], "ZOO_谷仓_披屋屋面")
        kit.tag(rf, role="roof")
    # 门灯（鹅颈灯）
    for dx in (-2.6, 2.6):
        lp = [kit.cylinder(0.02, 0.6, (cx + dx, y0 - 0.05, 3.9), (90, 0, 0), M["黑铁"], "灯臂", segments=8),
              kit.lathe([(0.0, 0.0), (0.2, 0.0), (0.12, 0.12), (0.03, 0.18), (0, 0.18)], 16, (cx + dx, y0 - 0.62, 3.72),
                        mat=M["黑铁"], name="灯罩")]
        o = join(lp, "ZOO_谷仓门灯")
        o["float_ok"] = True
        kit.tag(o, role="wall_mounted", web_role="lamp")
        kit.light("point", (cx + dx, y0 - 0.62, 3.68), 40, 2700, size=0.04, name="ZOO_谷仓门灯光", web_role="night_light")
    # 门口干草捆、木桶
    hay_bales([(-62.2, 83.0, 0, 3), (-52.4, 83.0, 0, 2)])
    barn_inside(cx, y0, y1, hw, prof)
    return walls


def barn_inside(cx, y0, y1, hw, prof):
    """谷仓里面：木板地和稻草、两处能爬能躲的干草垛（≤1.2 m）、木柱木梁木椽、三盏马灯、墙上挂件、角落木梯木箱。
    游戏的 8 个躲猫猫位子（和它自己摆的草堆）：x=-61/-58.4/-55.6/-53 的 y≈95.4–96.3，x≈±(61~62 / 52~53) 的 y=91.8、88.3，这些地方不放东西；
    两张长椅前、门口 1.2 m、正中走道（x=-57±0.7）都空着。"""
    import random
    rng = random.Random(8)
    board = [mat.paint(c, 0.85, name="ZOO_仓木_%d" % i) for i, c in enumerate(("#D9BA8C", "#CDAB7B", "#E2C69A"))]
    beam = mat.paint("#7A5232", 0.8, name="ZOO_仓梁")
    liner = [mat.paint(c, 0.9, name="ZOO_仓顶板_%d" % i) for i, c in enumerate(("#D9B483", "#CDA775"))]
    iron = M["黑铁"]
    rope = mat.paint("#C8AE76", 0.95, name="ZOO_麻绳")
    tin = mat.paint("#8F989E", 0.45, name="ZOO_铁皮桶")
    glow = mat.paint("#FFC873", 0.4, name="ZOO_马灯罩")
    bs = next(n for n in glow.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Emission Color"].default_value = (1.0, 0.56, 0.18, 1.0)
    bs.inputs["Emission Strength"].default_value = 4.0
    xa, xb, ya, yb = cx - hw + 0.2, cx + hw - 0.2, y0 + 0.2, y1 - 0.2

    def stick(a, b, r, m, seg=6):
        a, b = Vector(a), Vector(b)
        d = b - a
        rot = d.to_track_quat("Z", "Y").to_euler()
        return kit.cylinder(r, d.length, tuple(a), tuple(math.degrees(v) for v in rot), m, "杆", segments=seg)

    fl = []
    x, i = xa, 0
    while x < xb - 0.01:
        w = min(0.29, xb - x)
        cut = ya + rng.uniform(3.0, 9.5)
        for u, v in ((ya, cut), (cut + 0.012, yb)):
            fl.append(kit.box((w - 0.012, v - u, 0.025), (x + w / 2, (u + v) / 2, 0.0), 0, board[(i + (u > ya)) % 3], "板", anchor="bottom"))
        x += 0.29
        i += 1
    for m_ in board:                                        # 地板也补一点亮
        bs_ = next(n for n in m_.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bs_.inputs["Emission Color"].default_value = bs_.inputs["Base Color"].default_value
        bs_.inputs["Emission Strength"].default_value = 0.10
    o = join(fl, "ZOO_谷仓里_地板")
    kit.tag(o, role="floor", label_zh="谷仓木地板")
    st = []
    for k, (c, sz, n) in enumerate((((-59.2, 93.0), (2.6, 2.2), 190), ((-54.9, 90.0), (2.6, 2.2), 190), ((-61.6, 94.4), (1.8, 2.0), 110),
                                    ((-52.4, 94.4), (1.8, 2.0), 110), ((-57.0, 91.0), (8.0, 10.0), 420))):
        st.append(straws((c[0], c[1], 0.04), (sz[0], sz[1], 0.03), n, seed=40 + k, name="稻草"))
    o = join([q for q in st if q is not None], "ZOO_谷仓里_稻草")
    o["float_ok"] = True
    for i_, c_ in enumerate(("#F0D272", "#D4AC48")):        # 比木地板黄、亮，看得见
        o.data.materials[i_] = mat.paint(c_, 0.8, name="ZOO_稻草黄_%d" % i_)
    for p in o.data.polygons:                               # 每根放宽放长，不然远处看不见
        c = sum((o.data.vertices[i].co for i in p.vertices), Vector()) / len(p.vertices)
        for i in p.vertices:
            q = o.data.vertices[i].co
            q.x, q.y = c.x + (q.x - c.x) * 3.7, c.y + (q.y - c.y) * 3.7

    for k, (hx, hy) in enumerate(((-59.3, 93.0), (-54.9, 90.0))):
        hb = []
        for z, nx, ny, shift in ((0.0, 2, 3, 0.0), (0.37, 2, 2, 0.22), (0.74, 1, 2, 0.45)):
            for ix in range(nx):
                for iy in range(ny):
                    bx = hx + (ix - (nx - 1) / 2) * 0.91 + rng.uniform(-0.02, 0.02)
                    by = hy - 0.69 + 0.23 + iy * 0.46 + shift + rng.uniform(-0.015, 0.015)
                    hb.append(kit.beveled_box((0.89, 0.45, 0.36), (bx, by, z + 0.027), rng.uniform(-3, 3), M["草料"] if (ix + iy) % 3 else M["草料暗"],
                                              "捆", anchor="bottom", width=0.045))
                    for dx in (-0.22, 0.22):
                        hb.append(kit.box((0.022, 0.456, 0.368), (bx + dx, by, z + 0.023), 0, rope, "捆绳", anchor="bottom"))
        hb.append(straws((hx, hy + 0.25, 1.12), (0.8, 0.8, 0.04), 40, seed=60 + k, name="草"))
        o = join([q for q in hb if q is not None], "ZOO_谷仓里_干草垛_%d" % (k + 1))
        kit.tag(o, collide=True, clickable=True, label_zh="干草垛（能爬能躲）", x_h_m=1.13)

    wd = []
    for px in (cx - 2.55, cx + 2.55):
        for py in (87.0, 94.6):
            wd.append(kit.box((0.18, 0.18, 3.45), (px, py, 0), 0, beam, "柱", anchor="bottom"))
            for sx in (-1, 1):
                wd.append(stick((px, py, 2.75), (px + sx * 0.6, py, 3.42), 0.05, beam, 4))
    for py in (87.0, 90.8, 94.6):
        wd.append(kit.box((xb - xa, 0.16, 0.2), (cx, py, 3.45), 0, beam, "梁", anchor="bottom"))
    inner = offset_line(prof, -0.025)
    yy = ya + 0.25
    while yy < yb:
        for (ax, az), (bx_, bz_) in zip(inner[:-1], inner[1:]):
            L = math.hypot(bx_ - ax, bz_ - az)
            ang = math.degrees(math.atan2(bz_ - az, bx_ - ax))
            wd.append(kit.box((L, 0.1, 0.13), ((ax + bx_) / 2, yy, (az + bz_) / 2 - 0.06), (0, -ang, 0), beam, "椽"))
        yy += 1.55
    for px, pz in ((inner[1][0], inner[1][1] - 0.1), (cx, max(z for _, z in inner) - 0.14), (inner[-2][0], inner[-2][1] - 0.1)):
        wd.append(kit.box((0.12, yb - ya, 0.12), (px, (ya + yb) / 2, pz), 0, beam, "檩"))
    o = join(wd, "ZOO_谷仓里_木架")
    kit.tag(o, collide=True, label_zh="谷仓木梁木柱")
    ln = []
    lp_ = offset_line(prof, -0.012)
    for (ax, az), (bx_, bz_) in zip(lp_[:-1], lp_[1:]):
        L = math.hypot(bx_ - ax, bz_ - az)
        ang = math.degrees(math.atan2(bz_ - az, bx_ - ax))
        nb = max(1, int(round(L / 0.42)))
        for k in range(nb):
            t = (k + 0.5) / nb
            ln.append(kit.box((L / nb - 0.015, yb - ya, 0.02), (ax + (bx_ - ax) * t, (ya + yb) / 2, az + (bz_ - az) * t), (0, -ang, 0),
                              liner[k % 2], "顶板"))
    o = join(ln, "ZOO_谷仓里_顶板")
    o["float_ok"] = True

    for k, (lx, ly) in enumerate(((cx - 1.6, 87.0), (cx + 1.6, 90.8), (cx - 1.2, 94.6))):
        lt = [stick((lx, ly, 3.45), (lx, ly, 2.98), 0.008, iron, 4),
              kit.lathe([(0, 0), (0.15, 0), (0.05, 0.09), (0, 0.09)], 10, (lx, ly, 2.89), mat=iron, name="灯帽"),
              kit.cylinder(0.085, 0.19, (lx, ly, 2.70), mat=glow, name="灯罩玻璃", segments=10),
              kit.cylinder(0.11, 0.035, (lx, ly, 2.665), mat=iron, name="灯座", segments=10)]
        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            lt.append(stick((lx + sx * 0.095, ly + sy * 0.095, 2.68), (lx + sx * 0.095, ly + sy * 0.095, 2.9), 0.007, iron, 4))
        o = join(lt, "ZOO_谷仓里_马灯_%d" % (k + 1))
        o["float_ok"] = True
        kit.tag(o, web_role="lamp", label_zh="马灯")
        kit.light("point", (lx, ly, 2.6), 60, 2400, size=0.08, name="ZOO_谷仓马灯光_%d" % (k + 1), web_role="night_light")

    hang = []
    for side, wx in ((1, xa + 0.04), (-1, xb - 0.04)):
        for hy in (86.6, 93.2) if side > 0 else (89.9, 95.4):
            hang.append(kit.box((0.04, 1.0, 0.09), (wx, hy, 2.0), 0, beam, "挂板"))
            fx = wx + side * 0.07
            hang.append(stick((fx, hy - 0.3, 0.75), (fx, hy - 0.3, 2.05), 0.018, board[0]))
            hang.append(stick((fx, hy - 0.42, 0.75), (fx, hy - 0.18, 0.75), 0.012, iron, 4))
            for dy in (-0.42, -0.3, -0.18):
                hang.append(stick((fx, hy + dy, 0.75), (fx, hy + dy, 0.42), 0.01, iron, 4))
            for r_, dz in ((0.2, 0.0), (0.17, -0.012)):
                ring = kit.lathe([(r_ + 0.016 * math.cos(t * math.pi / 2), 0.016 * math.sin(t * math.pi / 2)) for t in range(5)], 36,
                                 (fx + 0.01, hy + 0.1, 1.72 + dz), None, rope, "绳圈")     # 36 段的绳圈
                ring.rotation_euler = (0, math.pi / 2, 0)
                hang.append(ring)
            bx_ = wx + side * 0.15
            hang.append(kit.lathe([(0, 0), (0.11, 0), (0.14, 0.26), (0.125, 0.26), (0.1, 0.02), (0, 0.02)], 14, (bx_, hy + 0.42, 1.38), mat=tin, name="桶"))
            pts = [(bx_, hy + 0.42 + math.cos(a) * 0.135, 1.63 + math.sin(a) * 0.14) for a in (math.pi * j / 8 for j in range(9))]
            hang += [stick(a, b, 0.006, iron, 4) for a, b in zip(pts[:-1], pts[1:])]
    o = join(hang, "ZOO_谷仓里_挂件")
    o["float_ok"] = True

    cr = []
    for sx in (-0.24, 0.24):                                    # 西北角靠墙的小木梯
        cr.append(stick((xa + 0.62, yb - 0.55 + sx, 0.02), (xa + 0.08, yb - 0.55 + sx, 2.1), 0.032, board[1]))
    for k in range(1, 7):
        t = k / 7.5
        cr.append(stick((xa + 0.62 - 0.54 * t, yb - 0.79, 0.02 + 2.08 * t), (xa + 0.62 - 0.54 * t, yb - 0.31, 0.02 + 2.08 * t), 0.022, board[0]))
    for bx_, by, bz, sz, yaw in ((xb - 0.5, yb - 0.5, 0.025, 0.66, 0), (xb - 1.22, yb - 0.46, 0.025, 0.56, 9), (xb - 0.54, yb - 0.52, 0.69, 0.46, -12)):
        cr.append(kit.box((sz - 0.04, sz - 0.04, sz - 0.04), (bx_, by, bz + 0.02), yaw, board[1], "箱", anchor="bottom"))
        c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for dz in (0.0, sz - 0.07):
            cr.append(kit.box((sz, sz, 0.07), (bx_, by, bz + dz), yaw, board[0], "箱框", anchor="bottom"))
        for ex, ey in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            px, py = ex * (sz / 2 - 0.03), ey * (sz / 2 - 0.03)
            cr.append(kit.box((0.07, 0.07, sz), (bx_ + px * c_ - py * s_, by + px * s_ + py * c_, bz), yaw, beam, "箱角", anchor="bottom"))
    o = join(cr, "ZOO_谷仓里_梯箱")
    kit.tag(o, collide=True, label_zh="木梯和木箱")
    barn_lining(cx, ya, yb, xa, xb, prof)


def barn_lining(cx, ya, yb, xa, xb, prof):
    """里墙竖木板（板缝、木纹；下 1 m 刷旧白），两面下屋坡各开两扇小方窗透光。大门、干草垛、躲猫猫位子不动。"""
    import numpy as np
    DW, DH = 1.9, 3.45

    def grain(name, rgb, k_, edge, seed):              # 一张图分四条，一块板用一条：两边压深＝板缝
        W_, H_ = 128, 512
        rs = np.random.RandomState(seed)
        img = np.zeros((H_, W_, 3))
        yy = np.arange(H_)[:, None]
        xx = np.arange(32)[None, :]
        for st_ in range(4):
            u = xx + 2.2 * np.sin(yy * 2 * np.pi / H_ * (1 + st_ % 3) + st_) + 0.8 * np.sin(yy * 2 * np.pi / H_ * 5 + 2 * st_)
            v = np.ones((H_, 32)) * (1 + rs.uniform(-1, 1) * k_ * 0.45)
            for c in rs.uniform(4, 28, 3):
                v -= k_ * rs.uniform(0.6, 1.0) * np.exp(-((u - c) / 1.1) ** 2)
            v += k_ * 0.35 * np.sin(u * 0.9 + st_) * np.sin(u * 0.31 + 2 * st_) + rs.normal(0, k_ * 0.08, (H_, 32))
            if st_ == 1:
                v -= k_ * 1.3 * np.exp(-np.hypot((xx - 17) / 4.0, (yy - 190) / 9.0) ** 4)
            v[:, :2] *= edge
            v[:, 2] *= (1 + edge) / 2
            v[:, -1] *= edge
            img[:, st_ * 32:(st_ + 1) * 32] = np.array(rgb) * v[:, :, None]
        rgba = np.ones((H_, W_, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(img[::-1] / 255.0, 0, 1)
        im = bpy.data.images.new(name, W_, H_, alpha=True)
        im.pixels.foreach_set(rgba.ravel())
        im.pack()
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = im
        nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.20      # 屋里补一点亮，游戏里不加灯也看得清
        bs.inputs["Roughness"].default_value = 0.85
        return m

    mats = [grain("ZOO_里墙原木", (208, 166, 112), 0.20, 0.45, 5), grain("ZOO_里墙旧白", (230, 224, 208), 0.09, 0.66, 9),
            mat.paint("#4A331F", 0.95, name="ZOO_板缝")]
    V, F, MI, UV = [], [], [], []

    def quad(pts, uvs, mi, inward):
        p = [Vector(q) for q in pts]
        if (p[1] - p[0]).cross(p[2] - p[0]).dot(Vector(inward)) < 0:
            p, uvs = p[::-1], uvs[::-1]
        k = len(V)
        V.extend(p)
        F.append((k, k + 1, k + 2, k + 3))
        MI.append(mi)
        UV.extend(uvs)

    def top_at(x):
        for (ax, az), (bx_, bz_) in zip(prof[:-1], prof[1:]):
            if ax <= x <= bx_:
                return az + (bz_ - az) * (x - ax) / (bx_ - ax) - 0.03
        return prof[0][1] - 0.03

    rng = np.random.RandomState(3)
    walls = [(xa, ya, (0, 1, 0), (1, 0, 0), yb - ya, "long"), (xb, ya, (0, 1, 0), (-1, 0, 0), yb - ya, "long"),
             (xa, yb, (1, 0, 0), (0, -1, 0), xb - xa, "north"), (xa, ya, (1, 0, 0), (0, 1, 0), xb - xa, "south")]
    for ox, oy, t, n, L, kind in walls:
        t, n = Vector(t), Vector(n)
        o0 = Vector((ox, oy, 0))
        s = 0.0
        while s < L - 0.02:
            w = min(0.262, L - s)
            s0, s1 = s, s + w - 0.012
            x0, x1 = (o0 + t * s0).x, (o0 + t * s1).x
            h0, h1 = (prof[0][1] - 0.02,) * 2 if kind == "long" else (top_at(x0), top_at(x1))
            door = kind == "south" and x1 > cx - DW - 0.02 and x0 < cx + DW + 0.02
            zs = [(DH + 0.04, None, 0)] if door else [(0.02, 1.0, 1), (1.012, None, 0)]
            du = rng.randint(0, 4) * 0.25 + 0.002
            a, b = o0 + t * s0 + n * 0.032, o0 + t * s1 + n * 0.032
            for z0, z1, mi in zs:
                za0, za1 = (z1 or h0), (z1 or h1)
                if max(za0, za1) - z0 < 0.03:
                    continue
                za0, za1 = max(za0, z0 + 0.01), max(za1, z0 + 0.01)
                pa, pb, pc, pd = a + Vector((0, 0, z0)), b + Vector((0, 0, z0)), b + Vector((0, 0, za1)), a + Vector((0, 0, za0))
                quad((pa, pb, pc, pd), [(du, z0 / 2.2), (du + 0.246, z0 / 2.2), (du + 0.246, za1 / 2.2), (du, za0 / 2.2)], mi, n)
                for p0, p1, side in ((pa, pd, -1), (pb, pc, 1)):
                    q0, q1 = p0 - n * 0.028, p1 - n * 0.028
                    quad((q0, p0, p1, q1), [(du, z0 / 2.2), (du + 0.06, z0 / 2.2), (du + 0.06, p1.z / 2.2), (du, p1.z / 2.2)], mi, t * side)
            zb = DH + 0.02 if door else 0.0
            c0, c1 = o0 + t * max(0, s0 - 0.008) + n * 0.003, o0 + t * min(L, s1 + 0.02) + n * 0.003
            if max(h0, h1) > zb + 0.02:
                quad((c0 + Vector((0, 0, zb)), c1 + Vector((0, 0, zb)), c1 + Vector((0, 0, max(h1, zb))), c0 + Vector((0, 0, max(h0, zb)))),
                     [(0, 0)] * 4, 2, n)
            s += w
    me = bpy.data.meshes.new("ZOO_谷仓里_墙板")
    me.from_pydata([tuple(v) for v in V], [], F)
    for m_ in mats:
        me.materials.append(m_)
    uvl = me.uv_layers.new(name="UVMap")
    for p, mi in zip(me.polygons, MI):
        p.material_index = mi
    for i, l in enumerate(me.loops):
        uvl.data[i].uv = UV[l.vertex_index]
    ob = bpy.data.objects.new("ZOO_谷仓里_墙板", me)
    kit._coll(None).objects.link(ob)
    ob["float_ok"] = True

    sky = mat.paint("#DCEBFF", 0.3, name="ZOO_天窗亮")
    bs = next(n for n in sky.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Emission Color"].default_value = (0.72, 0.85, 1.0, 1.0)
    bs.inputs["Emission Strength"].default_value = 3.0
    white = M["白"]
    wp = []
    S = 1.15
    for i in (0, len(prof) - 2):                        # 两面的下坡
        (ax, az), (bx_, bz_) = prof[i], prof[i + 1]
        L = math.hypot(bx_ - ax, bz_ - az)
        ux, uz = (bx_ - ax) / L, (bz_ - az) / L
        ang = math.degrees(math.atan2(bz_ - az, bx_ - ax))
        nx, nz = -uz, ux                                # 朝外
        mx, mz = (ax + bx_) / 2, (az + bz_) / 2

        def bar(du, dy, off, lu, ly, th, m_, yc):
            wp.append(kit.box((lu, ly, th), (mx + ux * du + nx * off, yc + dy, mz + uz * du + nz * off), (0, -ang, 0), m_, "天窗件"))

        for yc in (88.72, 93.37):                       # 两根椽子中间
            for off, glass, fr in ((-0.035, sky, -0.055), (0.175, M["玻璃"], 0.19)):
                bar(0, 0, off, S, S, 0.012, glass, yc)
                for d_ in (-S / 2, S / 2):
                    bar(d_, 0, fr, 0.09, S + 0.09, 0.03, white, yc)
                    bar(0, d_, fr, S - 0.09, 0.09, 0.03, white, yc)
                bar(0, 0, fr, 0.045, S - 0.09, 0.02, white, yc)
                bar(0, 0, fr, S - 0.09, 0.045, 0.016, white, yc)
    o = join(wp, "ZOO_谷仓_天窗")
    o["float_ok"] = True
    kit.tag(o, role="roof", label_zh="谷仓天窗")


def barn_doors(cx, y0, DW):
    """谷仓大门：两扇外开的平开门。原点在合页那边的门底，关着建模，每扇自己的网格。"""
    hz = 0.03
    for side, nm, ang in ((-1, "左", -100), (1, "右", 100)):    # 正数＝从上往下看逆时针
        mx = -side * DW / 2                          # 扇中心相对合页
        lp = [kit.box((DW - 0.005, 0.08, 3.4), (mx - side * 0.0025, 0, 0), 0, M["红"], "门板", anchor="bottom")]
        for (w_, h_, x_, z_) in [(DW - 0.005, 0.14, mx, 0.1), (DW - 0.005, 0.14, mx, 3.36), (DW - 0.005, 0.14, mx, 1.73),
                                 (0.14, 3.4, mx - 0.88, 1.73), (0.14, 3.4, mx + 0.88, 1.73)]:
            lp.append(kit.box((w_, 0.05, h_), (x_, -0.053 if h_ > w_ else -0.05, z_ - hz), 0, M["白"], "门框"))   # 错开几毫米，交叠处不发黑
        L = math.hypot(1.62, 1.5)
        a = math.degrees(math.atan2(1.5, 1.62))
        for zc in (0.92, 2.55):
            lp.append(kit.box((L, 0.04, 0.12), (mx, -0.0465, zc - hz), (0, a, 0), M["白"], "X撑"))
            lp.append(kit.box((L, 0.04, 0.12), (mx, -0.044, zc - hz), (0, -a, 0), M["白"], "X撑"))
        for z_ in (0.3, 1.7, 3.1):                   # 里面的横档
            lp.append(kit.box((DW - 0.1, 0.03, 0.14), (mx, 0.052, z_), 0, M["白"], "背档"))
        for z_ in (0.45, 1.72, 2.95):                # 黑铁长合页
            lp.append(kit.box((0.55, 0.02, 0.09), (-side * 0.3, -0.083, z_), 0, M["黑铁"], "合页"))
        for yy in (-0.11, 0.09):                     # 里外拉手，孩子够得着
            lp.append(kit.box((0.06, 0.05, 0.36), (-side * (DW - 0.14), yy, 0.82), 0, M["黑铁"], "拉手", anchor="bottom"))
        leaf = join(lp, "ZOO_谷仓_大门_扇" + nm)
        leaf.location = (cx + side * DW, y0 - 0.06, hz)
        kit.tag(leaf, role="door", anim="door", x_open_deg=ang, label_zh="谷仓大门")
        leaf["float_ok"] = True


_BALE = {}


def straws(c, size, n, seed=1, name="草秆"):
    """干草表面支出来的草秆：每根一个细三角。c=盒心，size=盒子长宽高。"""
    import random
    rng = random.Random(seed)
    hx, hy, hz = [v / 2 for v in size]
    faces = [(0, 1, hy * hz), (0, -1, hy * hz), (1, 1, hx * hz), (1, -1, hx * hz), (2, 1, hx * hy * 1.4), (2, -1, hx * hy * 0.1)]
    V, F, mi = [], [], []
    for i in range(n):
        ax, sg, _ = rng.choices(faces, weights=[f[2] for f in faces])[0]
        q = [rng.uniform(-hx, hx), rng.uniform(-hy, hy), rng.uniform(-hz, hz)]
        q[ax] = sg * ((hx, hy, hz)[ax] - 0.006)
        nr = Vector((0, 0, 0))
        nr[ax] = sg
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 0.6)))
        d[ax] = 0
        d = (d.normalized() + nr * rng.uniform(0.15, 0.6)).normalized()
        side = d.cross(nr).normalized() * rng.uniform(0.004, 0.007)
        o = Vector(q) + Vector(c)
        k = len(V)
        V += [o - side, o + side, o + d * rng.uniform(0.06, 0.15)]
        F.append((k, k + 1, k + 2))
        mi.append(0 if rng.random() < 0.6 else 1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.materials.append(M["草料"])
    me.materials.append(M["草料暗"])
    for poly, m_ in zip(me.polygons, mi):
        poly.material_index = m_
    ob = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(ob)
    return ob


def hay_bale_src():
    if "b" in _BALE:
        return _BALE["b"]
    b = kit.beveled_box((0.9, 0.45, 0.36), (0, -2000, 0), 0, M["草料"], "ZOO_草捆源", anchor="bottom", width=0.05,
                        segments=2)
    kit.apply_modifiers(b)
    t = [kit.box((0.012, 0.47, 0.38), (sx, -2000, -0.01), 0, M["草料暗"], "捆绳", anchor="bottom") for sx in (-0.22, 0.22)]
    st = straws((0, 0, 0.18), (0.9, 0.45, 0.36), 150, 7)
    st.location = (0, -2000, 0)
    t.append(st)
    for q in [b] + t:
        q.location.y += 2000
    b = join([b] + t, "ZOO_草捆源")
    b.hide_render = True
    b.hide_viewport = True
    _BALE["b"] = b
    return b


def hay_bales(spots):
    src = hay_bale_src()
    for (x, y, yaw, n) in spots:
        for i in range(n):
            if i < 2:
                loc = (x + i * 0.95, y, G2)
            else:
                loc = (x + 0.47, y, G2 + 0.36)
            o = kit.dup(src, loc, yaw + RNG.uniform(-4, 4), name="ZOO_干草捆")
            o.hide_render = False
            o.hide_viewport = False
            kit.tag(o, label_zh="干草捆")


def shed(x0, y0, x1, y1, open_side, h_hi, h_lo, name, label, m_wall=None, half_open=False):
    """单坡棚舍：三面墙（open_side 一面敞开或半敞），木结构，金属屋面出檐。open_side 是 'N' 或 'S'。"""
    m_wall = m_wall or M["棚"]
    ps = []
    t = 0.12
    # 高边在敞开一侧
    hi_y, lo_y = (y1, y0) if open_side == "N" else (y0, y1)
    ps.append(kit.box((x1 - x0, t, h_lo), ((x0 + x1) / 2, lo_y + (t / 2 if lo_y == y0 else -t / 2), 0), 0, m_wall,
                      "后墙", anchor="bottom"))
    for xx in (x0 + t / 2, x1 - t / 2):
        poly = [(y0, 0), (y1, 0), (y1, h_hi if hi_y == y1 else h_lo), (y0, h_hi if hi_y == y0 else h_lo)]
        o = fixloc(kit.extrude_polygon(poly, -t / 2, t / 2, m_wall, name="侧墙"))
        o.rotation_euler = (math.radians(90), 0, math.radians(90))
        o.location = (xx, 0, 0)
        ps.append(o)
    # 敞开面：立柱 + 檐梁（+ 半墙）
    sgn = -1 if hi_y == y1 else 1
    for xx in [x0 + 0.1 + i * (x1 - x0 - 0.2) / 3 for i in range(4)]:
        ps.append(kit.box((0.16, 0.16, h_hi), (xx, hi_y + sgn * 0.08, 0), 0, M["柱"], "立柱", anchor="bottom"))
    ps.append(kit.box((x1 - x0, 0.14, 0.24), ((x0 + x1) / 2, hi_y + sgn * 0.08, h_hi - 0.22), 0, M["柱"], "檐梁",
                      anchor="bottom"))
    if half_open:
        for (a, b) in ((x0, x0 + (x1 - x0) * 0.33), (x1 - (x1 - x0) * 0.33, x1)):
            ps.append(kit.box((b - a, t, 1.2), ((a + b) / 2, hi_y + sgn * 0.08, 0), 0, m_wall, "半墙", anchor="bottom"))
    # 墙面横向护板压条
    for zz in (0.9, 1.8):
        ps.append(kit.box((x1 - x0 + 0.02, 0.04, 0.12), ((x0 + x1) / 2, lo_y + (-0.07 if lo_y == y0 else 0.07), zz), 0, M["柱"], "护板"))
    o = join(ps, name + "_墙")
    kit.tag(o, label_zh=label, clickable=True, collide=True)
    # 屋面
    run = (y1 - y0) + 0.8
    rise = h_hi - h_lo
    L = math.hypot(run, rise)
    ang = math.degrees(math.atan2(rise, run))
    tilt = ang if hi_y == y1 else -ang
    rf = kit.box((x1 - x0 + 0.6, L, 0.08), ((x0 + x1) / 2, (y0 + y1) / 2, (h_hi + h_lo) / 2 + 0.06), (tilt, 0, 0),
                 M["屋面"], name + "_屋面")
    kit.tag(rf, role="roof")
    # 地上垫草
    bed = kit.box((x1 - x0 - 0.4, y1 - y0 - 0.5, 0.05), ((x0 + x1) / 2, (y0 + y1) / 2, G), 0, M["草料"], name + "_垫草",
                  anchor="bottom")
    return o


# =========================================================================== 小品：水槽、草料架、盐砖、遮阴棚、食盆
def trough(x, y, yaw=0, name="ZOO_水槽"):
    o1 = kit.lathe([(0, 0), (0.62, 0), (0.70, 0.55), (0.72, 0.58), (0.66, 0.58), (0.60, 0.06), (0, 0.06)], 40, (x, y, G),
                   yaw, M["镀锌"], "槽体")
    w = kit.cylinder(0.64, 0.46, (x, y, G), mat=M["水"], name="水", segments=40)
    # 合装小修 A7 / 槽里水面下 0.05 加镀锌水下格栅（13 mm 网眼），格栅上水深 0.05，孩子掉进去也淹不着
    gr = kit.cylinder(0.635, 0.02, (x, y, G + 0.39), mat=M["网细"], name="水下格栅", segments=40)
    o = join([o1, gr], name)
    kit.tag(o, label_zh="饮水槽（镀锌圆槽，水下格栅，水深 0.05）", clickable=True)
    w.name = name + "_水面"
    kit.tag(w, role="water", web_role="water")
    return o


def hay_rack(x, y, yaw=0, name="ZOO_草料架", L=2.4):
    """木制 V 形草料架（带顶棚），里面装着干草；下面接料槽。"""
    ps = []
    for dx in (-L / 2, L / 2):
        for dy in (-0.45, 0.45):
            ps.append(kit.box((0.1, 0.1, 2.03), (dx, dy, 0), 0, M["柱"], "腿", anchor="bottom"))
    ps.append(kit.box((L, 0.9, 0.06), (0, 0, 0.45), 0, M["柱"], "槽底", anchor="bottom"))
    for dy in (-0.45, 0.45):
        ps.append(kit.box((L, 0.04, 0.18), (0, dy, 0.51), 0, M["柱"], "槽边", anchor="bottom"))
    # V 形栅
    n = int(L / 0.12)
    for i in range(n + 1):
        xx = -L / 2 + i * L / n
        for sy in (-1, 1):
            ps.append(kit.box((0.03, 0.03, 0.75), (xx, sy * 0.22, 1.05), (sy * 25, 0, 0), M["柱"], "栅"))
    for sy in (-1, 1):
        ps.append(kit.box((L, 0.06, 0.06), (0, sy * 0.38, 1.4), 0, M["柱"], "上横"))
    hay = kit.box((L - 0.1, 0.62, 0.42), (0, 0, 0.98), 0, M["草料"], "干草")
    hay2 = kit.beveled_box((L - 0.2, 0.7, 0.12), (0, 0, 0.51), 0, M["草料暗"], "散草", anchor="bottom", width=0.04)
    kit.apply_modifiers(hay2)
    ps += [hay, hay2, straws((0, 0, 0.98), (L - 0.1, 0.62, 0.42), int(110 * L), 11), straws((0, 0, 0.57), (L - 0.2, 0.7, 0.12), int(45 * L), 13)]
    # 小顶棚
    for sy in (-1, 1):
        ps.append(kit.box((L + 0.3, 0.65, 0.04), (0, sy * 0.28, 2.05), (sy * -22, 0, 0), M["屋面"], "棚顶"))
    o = join(ps, name)
    o.location = (x, y, G)
    o.rotation_euler = (0, 0, math.radians(yaw))
    kit.tag(o, label_zh="草料架", clickable=True)
    return o


def salt_lick(x, y, name="ZOO_盐砖"):
    ps = [kit.box((0.12, 0.12, 0.9), (0, 0, 0), 0, M["柱"], "桩", anchor="bottom"),
          kit.box((0.3, 0.3, 0.04), (0, 0, 0.9), 0, M["镀锌"], "托", anchor="bottom"),
          kit.beveled_box((0.22, 0.22, 0.18), (0, 0, 0.94), 12, M["盐砖"], "盐", anchor="bottom", width=0.03)]
    o = join(ps, name)
    o.location = (x, y, G)
    kit.tag(o, label_zh="盐砖（补矿物质）", clickable=True)
    return o


def bowl(x, y, z, r=0.13, m=None, water=True, name="ZOO_食盆"):
    o = kit.lathe([(0, 0), (r * 0.8, 0), (r, r * 0.45), (r * 0.92, r * 0.45), (r * 0.72, 0.012), (0, 0.012)], 24, (x, y, z),
                  mat=m or M["镀锌"], name=name)
    if water:
        w = kit.cylinder(r * 0.82, r * 0.3, (x, y, z + 0.012), mat=M["水"], name=name + "_水", segments=24)
        kit.tag(w, role="water")
    return o


def shade_sail(x0, y0, x1, y1, h=2.7, name="ZOO_遮阴棚"):
    ps = []
    for xx in (x0, x1):
        for yy in (y0, y1):
            ps.append(kit.box((0.16, 0.16, h), (xx, yy, 0), 0, M["柱"], "柱", anchor="bottom"))
    for yy in (y0, y1):
        ps.append(kit.box((x1 - x0 + 0.3, 0.12, 0.2), ((x0 + x1) / 2, yy, h - 0.1), 0, M["柱"], "梁"))
    for xx in [x0 + i * (x1 - x0) / 5 for i in range(6)]:
        ps.append(kit.box((0.08, y1 - y0 + 0.4, 0.16), (xx, (y0 + y1) / 2, h + 0.08), 0, M["柱"], "椽"))
    ps.append(kit.box((x1 - x0 + 0.2, y1 - y0 + 0.2, 0.02), ((x0 + x1) / 2, (y0 + y1) / 2, h + 0.17), 0, M["布"], "帆布"))
    o = join(ps, name)
    kit.tag(o, label_zh="遮阴棚", collide=True)
    return o


def bench(x, y, yaw, L=1.8, name="ZOO_长椅"):
    ps = [kit.beveled_box((L, 0.4, 0.05), (0, 0, 0.42), 0, M["木"], "座", anchor="bottom", width=0.008)]
    for dx in (-L / 2 + 0.15, L / 2 - 0.15):
        ps.append(kit.box((0.08, 0.38, 0.42), (dx, 0, 0), 0, M["柱"], "腿", anchor="bottom"))
    ps.append(kit.beveled_box((L, 0.04, 0.32), (0, 0.2, 0.55), (-10, 0, 0), M["木"], "背", anchor="bottom", width=0.008))
    for dx in (-L / 2 + 0.15, L / 2 - 0.15):
        ps.append(kit.box((0.06, 0.06, 0.48), (dx, 0.2, 0.42), 0, M["柱"], "背柱", anchor="bottom"))
    o = join(ps, name)
    o.location = (x, y, G2)
    o.rotation_euler = (0, 0, math.radians(yaw))
    kit.tag(o, label_zh="长椅")
    return o


def picnic_table(x, y, yaw):
    ps = [kit.beveled_box((1.9, 0.8, 0.05), (0, 0, 0.72), 0, M["木"], "桌面", anchor="bottom", width=0.008)]
    for sy in (-1, 1):
        ps.append(kit.beveled_box((1.9, 0.28, 0.04), (0, sy * 0.68, 0.42), 0, M["木"], "凳", anchor="bottom", width=0.008))
    for dx in (-0.7, 0.7):
        for a in (-1, 1):
            ps.append(kit.box((0.08, 0.06, 0.9), (dx, a * 0.32, 0.37), (a * 35, 0, 0), M["柱"], "斜腿"))
        ps.append(kit.box((0.08, 1.6, 0.08), (dx, 0, 0.38), 0, M["柱"], "横档"))
    o = join(ps, "ZOO_野餐桌")
    o.location = (x, y, G)
    o.rotation_euler = (0, 0, math.radians(yaw))
    kit.tag(o, label_zh="野餐桌")


def feeding_area():
    """亲子喂食区：碎石地面、木板栏（已建）、给小朋友踩的木台阶、挂在羊驼栏上的喂食槽、
    洗手池、饲料售卖箱、遮阴棚、长椅。羊驼栏东边 y 102~114 是喂食栏（下半截木板）。"""
    # 踩脚木台（高 0.3，深 1.2），小朋友站上去正好够到栏顶
    ps = []
    ps.append(kit.box((1.2, 11.6, 0.26), (-69.15, 108.0, G2), 0, M["木"], "台面", anchor="bottom"))
    ps.append(kit.box((0.35, 11.6, 0.13), (-68.38, 108.0, G2), 0, M["木"], "踏步", anchor="bottom"))
    tf = join(ps, "ZOO_喂食踏台")
    kit.tag(tf, label_zh="喂食踏台（小朋友站上去喂羊驼）", collide=True)
    # 羊驼栏上的喂食栏板 + 喂食槽（槽口朝羊驼一侧）
    fb = []
    for i in range(5):
        y = 103.0 + i * 2.6
        fb.append(kit.box((0.26, 0.8, 0.04), (-70.2, y, 0.93), 0, M["木"], "槽底", anchor="bottom"))
        for sy in (-1, 1):
            fb.append(kit.box((0.26, 0.035, 0.12), (-70.2, y + sy * 0.4, 0.93), 0, M["木"], "槽边", anchor="bottom"))
        for sx in (-1, 1):
            fb.append(kit.box((0.03, 0.8, 0.12), (-70.2 + sx * 0.13, y, 0.93), 0, M["木"], "槽边", anchor="bottom"))
        fb.append(kit.box((0.2, 0.72, 0.06), (-70.2, y, 0.97), 0, M["草料"], "饲料", anchor="bottom"))
    o = join(fb, "ZOO_喂食槽")
    kit.tag(o, label_zh="喂食槽（隔着栏杆喂羊驼）", clickable=True)
    o["float_ok"] = True
    # 洗手池：水泥长槽 + 3 个龙头 + 木挡板
    ws = [kit.beveled_box((2.4, 0.6, 0.12), (0, 0, 0.72), 0, M["水泥"], "池", anchor="bottom", width=0.02)]
    for dx in (-1.0, 1.0):
        ws.append(kit.box((0.18, 0.5, 0.72), (dx, 0, 0), 0, M["水泥"], "墩", anchor="bottom"))
    ws.append(kit.box((2.4, 0.08, 0.6), (0, 0.32, 0.84), 0, M["木"], "挡板", anchor="bottom"))
    for dx in (-0.7, 0, 0.7):
        ws.append(kit.cylinder(0.02, 0.22, (dx, 0.26, 1.0), (90, 0, 0), M["镀锌"], "龙头", segments=10))
        ws.append(kit.cylinder(0.035, 0.03, (dx, 0.2, 1.1), mat=M["镀锌"], name="把手", segments=10))
    w = join(ws, "ZOO_洗手池")
    w.location = (-48.0, 113.8, G2)
    kit.tag(w, label_zh="洗手池（摸完小动物要洗手）", clickable=True)
    # 饲料售卖箱（红色铁皮箱 + 木柱）
    fd = [kit.box((0.12, 0.12, 1.1), (0, 0, 0), 0, M["柱"], "柱", anchor="bottom"),
          kit.beveled_box((0.42, 0.3, 0.5), (0, 0, 1.1), 0, M["红塑"], "箱", anchor="bottom", width=0.015),
          kit.box((0.06, 0.02, 0.12), (0.1, -0.16, 1.32), 0, M["镀锌"], "投币口"),
          kit.lathe([(0, 0), (0.06, 0), (0.06, 0.1), (0, 0.1)], 12, (0, -0.2, 1.15), (90, 0, 0), M["镀锌"], "出料口")]
    f = join(fd, "ZOO_饲料箱")
    f.location = (-60.0, 101.0, G2)
    kit.tag(f, label_zh="饲料售卖箱", clickable=True)
    f2 = kit.dup(f, (-66.0, 101.0, G2), 0, name="ZOO_饲料箱")
    shade_sail(-62.0, 104.5, -54.0, 112.5, name="ZOO_喂食区遮阴棚")
    for (x, y, yaw) in [(-58.0, 106.0, 0), (-58.0, 111.0, 180)]:
        bench(x, y, yaw, 2.2)
    picnic_table(-80.0, 88.0, 15)
    picnic_table(-76.0, 92.0, -10)
    hay_bales([(-64.6, 114.6, 0, 3)])


def rabbit_village():
    def hutch(x, y, yaw, w=1.8, d=1.1, nm="ZOO_兔屋"):
        ps = []
        for dx in (-w / 2 + 0.06, w / 2 - 0.06):
            for dy in (-d / 2 + 0.06, d / 2 - 0.06):
                ps.append(kit.box((0.08, 0.08, 0.35), (dx, dy, 0), 0, M["柱"], "脚", anchor="bottom"))
        ps.append(kit.box((w, d, 0.05), (0, 0, 0.3), 0, M["棚"], "底板", anchor="bottom"))
        hw = 0.8
        prof = [(-d / 2, 0), (d / 2, 0), (d / 2, hw), (0, hw + 0.35), (-d / 2, hw)]
        for dx in (-w / 2 + 0.04, w / 2 - 0.04):
            o = fixloc(kit.extrude_polygon(prof, -0.04, 0.04, M["棚"], name="山墙"))
            o.rotation_euler = (math.radians(90), 0, math.radians(90))
            o.location = (dx, 0, 0.35)
            ps.append(o)
        ps.append(kit.box((w - 0.08, 0.05, hw), (0, d / 2 - 0.025, 0.35), 0, M["棚"], "后墙", anchor="bottom"))
        fr = kit.box((w - 0.08, 0.05, hw), (0, -d / 2 + 0.025, 0.35), 0, M["棚"], "前墙", anchor="bottom")
        ps.append(fr)
        ps.append(kit.box((0.32, 0.06, 0.3), (-0.35, -d / 2 - 0.0, 0.36), 0, M["木屑"], "门洞暗", anchor="bottom"))
        ps.append(kit.box((0.4, 0.04, 0.05), (-0.35, -d / 2 - 0.04, 0.68), 0, M["白"], "门楣"))
        ps.append(kit.box((0.5, 0.04, 0.4), (0.4, -d / 2 - 0.03, 0.55), 0, M["网细"], "小窗网", anchor="bottom"))
        for sy in (-1, 1):
            L = math.hypot(d / 2 + 0.12, 0.35)
            ang = math.degrees(math.atan2(0.35, d / 2))
            ps.append(kit.box((w + 0.16, L, 0.04), (0, sy * (d / 4 + 0.03), 0.35 + hw + 0.2), (sy * ang * -1 if sy > 0 else ang, 0, 0),
                              M["屋面"], "屋面"))
        # 坡道
        L = math.hypot(0.75, 0.33)
        ang = math.degrees(math.atan2(0.33, 0.75))
        ps.append(kit.box((0.3, L, 0.03), (-0.35, -d / 2 - 0.36, 0.17), (-ang, 0, 0), M["棚"], "坡道"))
        for i in range(4):
            ps.append(kit.box((0.3, 0.02, 0.02), (-0.35, -d / 2 - 0.12 - i * 0.17, 0.3 - i * 0.075 + 0.02), (-ang, 0, 0),
                              M["柱"], "防滑条"))
        o = join(ps, nm)
        o.location = (x, y, G2)
        o.rotation_euler = (0, 0, math.radians(yaw))
        kit.tag(o, label_zh="兔子小木屋", clickable=True)
        return o
    hutch(-64.6, 132.6, 180)
    hutch(-61.4, 132.6, 180)
    hutch(-49.0, 133.0, 180, 1.6, 1.0)
    hutch(-65.0, 124.4, 62, 1.5, 1.0)
    # 半圆木隧道、躲藏木箱、草料架、水盆
    for (x, y, yaw) in [(-54.6, 121.6, 20), (-63.9, 123.0, -35)]:
        tun = kit.lathe([(0.17, 0), (0.2, 0), (0.2, 0.9), (0.17, 0.9)], 20, (0, 0, 0), (0, 90, 0), M["柱"], "隧道",
                        angle_deg=180)
        tun.location = (x, y, G2 + 0.0)
        tun.rotation_euler = (math.radians(90), 0, math.radians(yaw))
        tun.location = (x, y, G2)
        tun.name = "ZOO_兔隧道"
        kit.tag(tun, label_zh="木隧道")
    hay_rack(-54.0, 133.6, 0, "ZOO_兔草料架", L=1.2).scale = (1, 0.6, 0.5)
    for (x, y) in [(-60.0, 126.5), (-50.0, 128.5)]:
        bowl(x, y, G2, 0.14, M["白塑"], True, "ZOO_兔水盆")
    bowl(-56.0, 126.0, G2, 0.12, M["蓝塑"], False, "ZOO_兔食盆")


def cat_yard():
    # 猫屋（小木屋带窗、门洞）
    shed(-86.0, 44.0, -80.0, 50.0, "N", 2.15, 1.85, "ZOO_猫屋", "猫屋", half_open=True)
    # 猫爬架 ×2：剑麻柱 + 地毯平台 + 小窝
    def tree(x, y, s=1.0, nm="ZOO_猫爬架"):
        ps = [kit.box((0.7, 0.7, 0.05), (0, 0, 0), 0, M["猫毯"], "底", anchor="bottom")]
        for (dx, dy, h) in [(-0.2, -0.2, 1.75), (0.22, 0.18, 1.2), (0.25, -0.22, 0.6)]:
            ps.append(kit.cylinder(0.055, h, (dx, dy, 0.05), mat=M["剑麻"], name="剑麻柱", segments=12))
        for (dx, dy, z, r) in [(-0.2, -0.2, 1.8, 0.28), (0.22, 0.18, 1.25, 0.25), (0.25, -0.22, 0.65, 0.22)]:
            ps.append(kit.cylinder(r, 0.05, (dx, dy, z), mat=M["猫毯"], name="平台", segments=24))
        ps.append(kit.beveled_box((0.42, 0.38, 0.34), (-0.05, 0.12, 0.3), 0, M["猫毯"], "窝", anchor="bottom", width=0.04))
        ps.append(kit.cylinder(0.12, 0.02, (-0.05, -0.08, 0.36), (90, 0, 0), M["剑麻"], "窝门", segments=16))
        o = join(ps, nm)
        o.location = (x, y, G2)
        o.scale = (s, s, s)
        kit.tag(o, label_zh="猫爬架", clickable=True)
        return o
    tree(-79.1, 74.6)
    tree(-76.8, 74.6)          # 离猫狗隔栏 ≥1.2 m
    # 晒太阳木板台、墙上跳板
    for (x, y, h) in [(-84.0, 66.0, 0.45), (-77.3, 73.3, 0.6)]:
        ps = [kit.beveled_box((1.6, 0.6, 0.05), (0, 0, h), 0, M["木"], "台面", anchor="bottom", width=0.006)]
        for dx in (-0.7, 0.7):
            ps.append(kit.box((0.08, 0.5, h), (dx, 0, 0), 0, M["柱"], "腿", anchor="bottom"))
        o = join(ps, "ZOO_猫晒台")
        o.location = (x, y, G2)
        kit.tag(o, label_zh="晒太阳木台")
    for i, y in enumerate((52.0, 54.5, 57.0)):
        sh = kit.box((0.35, 0.9, 0.04), (-87.75, y, 0.8 + i * 0.4), 0, M["木"], "ZOO_猫跳板")
        sh["float_ok"] = True
        kit.tag(sh, role="wall_mounted", label_zh="猫跳板")
    bowl(-81.0, 52.0, G2, 0.1, M["白塑"], True, "ZOO_猫水碗")
    bowl(-80.6, 52.0 + 0.35, G2, 0.09, M["红塑"], False, "ZOO_猫食碗")


def dog_yard():
    # 狗屋 ×2（尖顶小木屋）
    for (x, y, nm) in [(-64.0, 75.4, "ZOO_狗屋"), (-72.6, 72.3, "ZOO_狗屋")]:
        ps = []
        w, d, h = 1.2, 1.4, 0.9
        prof = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (0, h + 0.5), (-w / 2, h)]
        arch = [(-0.41 * math.cos(math.pi * k / 36), 0.61 + 0.41 * math.sin(math.pi * k / 36)) for k in range(37)]   # 圆拱门洞 36 段
        door = [(-w / 2, 0), (-0.41, 0)] + arch + [(0.41, 0), (w / 2, 0), (w / 2, h), (0, h + 0.5), (-w / 2, h)]
        for yy in (-d / 2, d / 2):                  # 转过来以后 yy=+d/2 这面朝前（世界 -y）
            o = fixloc(kit.extrude_polygon(door if yy > 0 else prof, yy - 0.03, yy + 0.03, M["棚"], name="山墙"))
            o.rotation_euler = (math.radians(90), 0, 0)
            o.location = (0, 0, 0)
            ps.append(o)
        for sx in (-1, 1):
            ps.append(kit.box((0.06, d - 0.06, h), (sx * (w / 2 - 0.033), 0, 0.002), 0, M["棚"], "侧墙", anchor="bottom"))   # 缩进几毫米：和山墙、底板共面处会发黑
            L = math.hypot(w / 2 + 0.15, 0.5)
            ang = math.degrees(math.atan2(0.5, w / 2))
            ps.append(kit.box((L, d + 0.2, 0.04), (sx * (w / 4 + 0.03), 0, h + 0.27), (0, sx * ang, 0), M["红"], "屋面"))
        ps.append(kit.box((w - 0.13, d - 0.07, 0.05), (0, 0, 0.006), 0, M["棚"], "底", anchor="bottom"))
        ps.append(kit.cylinder(0.05, d + 0.22, (0, (d + 0.22) / 2, h + 0.535), (90, 0, 0), M["红"], "屋脊", segments=16))   # 盖住脊头的小黑缝
        o = join(ps, nm)
        o.rotation_euler = (0, 0, math.radians(0))
        bpy.context.view_layer.update()
        o.location = (x, y, G2)
        kit.tag(o, label_zh="狗屋", clickable=True)
    # 敏捷训练：跨栏 ×3、A 字板、软隧道、绕桩 8 根
    for i, y in enumerate((60.0, 64.0, 68.0)):
        ps = []
        for dx in (-0.6, 0.6):
            ps.append(kit.box((0.06, 0.06, 0.8), (dx, 0, 0), 0, M["白塑"], "立杆", anchor="bottom"))
            ps.append(kit.box((0.04, 0.4, 0.04), (dx, 0, 0.01), 0, M["白塑"], "脚", anchor="bottom"))
        ps.append(kit.cylinder(0.02, 1.14, (-0.57, 0, 0.5), (0, 90, 0), M["红塑"] if i % 2 == 0 else M["蓝塑"], "横杆",
                               segments=10))
        o = join(ps, "ZOO_跨栏")
        o.location = (-65.0, y, G)
        kit.tag(o, label_zh="跨栏")
    for x, y, rz, hm in ((-73.3, 74.0, 119, 0.42), (-72.3, 71.2, 119, 0.42)):   # 看台这边跑道上的两道低栏
        ps = []
        for dx in (-0.55, 0.55):
            ps.append(kit.box((0.05, 0.05, hm + 0.16), (dx, 0, 0), 0, M["白塑"], "立杆", anchor="bottom"))
            ps.append(kit.box((0.04, 0.3, 0.03), (dx, 0, 0.0), 0, M["白塑"], "脚", anchor="bottom"))
        ps.append(kit.cylinder(0.022, 1.06, (-0.53, 0, hm), (0, 90, 0), M["红塑"], "横杆", segments=10))
        ps.append(kit.cylinder(0.022, 1.06, (-0.53, 0, hm * 0.5), (0, 90, 0), M["黄塑"], "横杆", segments=10))
        o = join(ps, "ZOO_跨栏")
        o.rotation_euler = (0, 0, math.radians(rz))
        o.location = (x, y, G)
        kit.tag(o, label_zh="跨栏")
    ps = []
    for sy in (-1, 1):
        L = math.hypot(1.4, 1.5)
        ang = math.degrees(math.atan2(1.5, 1.4))
        ps.append(kit.box((0.9, L, 0.05), (0, sy * 0.7, 0.75), (-sy * ang, 0, 0), M["黄塑"], "板"))
        for k in range(5):
            ps.append(kit.box((0.9, 0.03, 0.03), (0, sy * (0.15 + k * 0.25), 1.45 - (0.15 + k * 0.25) * 1.07 + 0.03),
                              (-sy * ang, 0, 0), M["白塑"], "条"))
    o = join(ps, "ZOO_A字板")
    o.location = (-70.5, 67.0, G)
    kit.tag(o, label_zh="A 字板")
    tun = kit.lathe([(0.3, 0), (0.33, 0), (0.33, 3.0), (0.3, 3.0)], 36, (0, 0, 0), None, M["蓝塑"], "ZOO_软隧道")
    tun.rotation_euler = (0, math.radians(90), 0)
    tun.location = (-72.0, 60.0, G + 0.33)
    kit.tag(tun, label_zh="钻隧道")
    for i in range(8):
        p = kit.cylinder(0.02, 1.0, (-73.0, 52.0 + i * 0.6, G), mat=M["红塑"] if i % 2 else M["白塑"], name="ZOO_绕桩",
                         segments=8)
    bowl(-66.0, 49.6, G2, 0.16, M["镀锌"], True, "ZOO_狗水盆")
    bowl(-65.6, 49.6, G2, 0.14, M["镀锌"], False, "ZOO_狗食盆")
    ball = kit.lathe([(0.0335 * math.sin(math.pi * k / 14), 0.0335 - 0.0335 * math.cos(math.pi * k / 14)) for k in range(15)], 36,
                     (-73.0, 74.9, G2), mat=M["黄塑"], name="ZOO_网球")
    for p in ball.data.polygons:
        p.use_smooth = True


def paddock_props():
    # 羊驼
    shed(-122.0, 128.0, -112.0, 134.0, "S", 2.7, 2.2, "ZOO_羊驼棚", "羊驼背风棚（三面墙，每只约 4 m²）")
    hay_rack(-74.6, 113.7, 0, "ZOO_羊驼草料架")
    trough(-79.0, 120.0, 0, "ZOO_羊驼水槽")
    salt_lick(-114.0, 125.0, "ZOO_羊驼盐砖")
    # 梅花鹿
    shed(-122.0, 44.0, -112.0, 50.0, "N", 2.8, 2.3, "ZOO_鹿棚", "梅花鹿木棚舍（冬天挡风）", half_open=True)
    hay_rack(-97.2, 61.4, 90, "ZOO_鹿草料架")
    trough(-98.0, 78.5, 0, "ZOO_鹿水槽")
    salt_lick(-104.0, 52.5, "ZOO_鹿盐砖")
    # 倒木（给鹿蹭痒）
    lg = kit.cylinder(0.22, 3.2, (0, 0, 0), (0, 90, 0), M["棚"], "ZOO_倒木", segments=16)
    lg.location = (-116.0, 82.0, G + 0.2)
    lg.rotation_euler = (0, math.radians(90), math.radians(25))
    lg.location.z = G + 0.17
    bpy.context.view_layer.update()
    kit.tag(lg, label_zh="倒木")


# =========================================================================== 植物
# =========================================================================== 动物
ANIMAL_P = {
    # 低头吃草：颈根枢轴 (y, z)、过渡长度、低头角；卧：腹线高度
    "alpaca_white": dict(neck_y=-0.33, neck_z=0.95, ramp=0.08, graze_deg=95, belly_z=0.47),
    "alpaca_brown": dict(neck_y=-0.33, neck_z=0.95, ramp=0.08, graze_deg=95, belly_z=0.47),
    "sika_deer_spotted": dict(neck_y=-0.30, neck_z=0.68, ramp=0.07, graze_deg=100, belly_z=0.50),
    "rabbit_b": dict(neck_y=-0.06, neck_z=0.16, ramp=0.04, graze_deg=30, belly_z=0.05),
    "cat_c": dict(neck_y=-0.12, neck_z=0.2, ramp=0.1, graze_deg=20, belly_z=0.12),
    "dog_golden": dict(neck_y=-0.30, neck_z=0.55, ramp=0.2, graze_deg=55, belly_z=0.35),
}


def _lib_mesh(aid):
    kind, lib = kit._asset_lib(aid, True)
    return kind, lib


def pose_mesh(aid, kind):
    """从素材网格做姿态版本：graze 低头吃草（颈部以上绕颈根平滑下弯）、lie 卧（腹线以下压扁、身体下沉）、
    noantler 去鹿角（删掉高于 1.08 m 的岛）。返回新网格（缓存）。"""
    key = "ZOO_%s_%s" % (aid, kind)
    me0 = bpy.data.meshes.get(key)
    if me0 is not None:
        return me0
    k, lib = _lib_mesh(aid)
    base_aid, _, sub = kind.partition("+")
    src = lib.data
    me = src.copy()
    me.name = key
    P = ANIMAL_P.get(aid, {})
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    y = co[:, 1].copy()
    z = co[:, 2].copy()
    if kind.endswith("graze"):
        yp, zp = P["neck_y"], P["neck_z"]
        A = math.radians(P["graze_deg"])
        t = np.clip((yp + 0.05 - y) / P["ramp"], 0, 1)
        t = t * t * (3 - 2 * t)
        tz = np.clip((z - (zp - 0.15)) / 0.12, 0, 1)
        a = A * t * tz
        dy, dz = y - yp, z - zp
        co[:, 1] = yp + dy * np.cos(a) - dz * np.sin(a)
        co[:, 2] = zp + dy * np.sin(a) + dz * np.cos(a)
        zmin = co[:, 2].min()
        if zmin < 0:
            co[:, 2] -= 0.0
            co[:, 2] = np.maximum(co[:, 2], 0.005)
    elif kind.endswith("lie"):
        zb = P["belly_z"]
        low = z < zb
        xc = float(np.median(co[~low, 0])) if (~low).any() else 0.0
        yc = float(np.mean(y[~low])) if (~low).any() else 0.0
        drop = zb - 0.10
        # 腿：折成两段收进身子下面（前腿往后折、后腿往前折），高度压到 0.02–0.10
        t = z[low] / zb
        co[low, 2] = 0.02 + t * 0.08
        co[low, 1] = yc + (y[low] - yc) * (0.55 + 0.25 * t)
        co[low, 0] = xc + (co[low, 0] - xc) * 1.15
        # 身子、头颈整体落下，肚子贴地，略鼓
        co[~low, 2] = z[~low] - drop
        co[~low, 0] = xc + (co[~low, 0] - xc) * 1.06
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    return me


def animal_static(aid, pose, loc, yaw, scale, name, mat_tint=None):
    me = pose_mesh(aid, pose) if pose != "stand" else _lib_mesh(aid)[1].data
    root = bpy.data.objects.new(name, None)
    kit._coll(None).objects.link(root)
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(yaw))
    root.scale = (scale, scale, scale)
    body = bpy.data.objects.new(name + "_体", me)
    kit._coll(None).objects.link(body)
    body.parent = root
    if mat_tint is not None:
        for i, slot in enumerate(body.material_slots):
            if slot.material is None:
                continue
            nm = slot.material.name + "_" + mat_tint[0]
            m2 = bpy.data.materials.get(nm)
            if m2 is None:
                m2 = slot.material.copy()
                m2.name = nm
                b = next((nd for nd in m2.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
                if b is not None and b.inputs["Base Color"].links:
                    lk = b.inputs["Base Color"].links[0]
                    src = lk.from_socket
                    m2.node_tree.links.remove(lk)
                    mx = m2.node_tree.nodes.new("ShaderNodeMix")
                    mx.data_type = "RGBA"
                    mx.blend_type = "MULTIPLY"
                    mx.inputs[0].default_value = 1.0
                    m2.node_tree.links.new(src, mx.inputs[6])
                    mx.inputs[7].default_value = tuple(mat_tint[1]) + (1.0,)
                    m2.node_tree.links.new(mx.outputs[2], b.inputs["Base Color"])
            slot.link = "OBJECT"
            slot.material = m2
    return root


def settle(root, dz):
    """素材的身子相对自己的脚下偏了 dz 米：只挪子物体，名字节点不动。"""
    bpy.context.view_layer.update()
    for ch in root.children:
        mw = ch.matrix_world.copy()
        mw.translation.z += dz
        ch.matrix_world = mw


def animal_rigged(aid, loc, yaw, scale, name, action=None):
    root = kit.place(aid, loc, yaw, scale, name=name)
    if action:
        act = bpy.data.actions.get(action)
        for o in [root] + list(root.children_recursive):
            if o.type == "ARMATURE" and act is not None:
                ad = o.animation_data or o.animation_data_create()
                ad.action = act
                try:
                    if act.slots:
                        ad.action_slot = act.slots[0]
                except Exception:
                    pass
    return root


SPECIES = {"Z_ALPACA": ("alpaca", "羊驼", 0.5), "Z_DEER": ("deer", "梅花鹿", 0.6), "Z_RABBIT": ("rabbit", "兔子", 0.6),
           "Z_CAT": ("cat", "小猫", 0.4), "Z_DOG": ("dog", "小狗", 0.8)}
CLIPS = {"cat_walk": ("Walking", "Walking"), "dog_shiba": ("0|standing_0", "0|sitting_0")}
ANIMALS = []
RABBIT_HAIR = {"褐": "#8A6A4C", "灰": "#8E8A86", "白": "#EDE8DF", "深": "#5A4638", "浅灰": "#B4B0AB"}


def put(pd, idx, aid, pose, loc, yaw, scale=1.0, tint=None, action=None, note=""):
    sp, zh, spd = SPECIES[pd]
    name = "ANIM_%s_%d" % (pd, idx)
    if aid == "zoo5_alpaca":
        coat, ap = tint
        o = custom_animal(za.make_alpaca(ap, coat), loc, yaw, scale, name)
    elif aid == "zoo5_deer":
        kind, dp = tint
        o = custom_animal(za.make_deer(dp, kind), loc, yaw, scale, name)
    elif aid in CLIPS or kit._asset_lib(aid, True)[0] == "tree":
        o = animal_rigged(aid, loc, yaw, scale, name, action)
    else:
        o = animal_static(aid, pose, loc, yaw, scale, name, tint)
    rng = inset(PD[pd]["polygon"], 0.8)
    o["species"] = sp
    kit.tag(o, anim="animal", role="anim", label_zh=zh + (("·" + note) if note else ""), clickable=True,
            asset=aid, x_pose=pose, x_paddock=pd, x_range=[[round(a, 2), round(b, 2)] for a, b in rng],
            x_speed_mps=spd, x_anim_offset_s=round(RNG.uniform(0, 3.0), 2),
            x_idle_moves="nod,turn,walk", x_scale=round(scale, 2))
    if aid in CLIPS:
        kit.tag(o, x_clip_walk=CLIPS[aid][0], x_clip_idle=action or CLIPS[aid][1])
    o["float_ok"] = True
    ANIMALS.append(o)
    return o


def custom_animal(me, loc, yaw, scale, name):
    root = bpy.data.objects.new(name, None)
    kit._coll(None).objects.link(root)
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(yaw))
    root.scale = (scale, scale, scale)
    body = bpy.data.objects.new(name + "_体", me)
    kit._coll(None).objects.link(body)
    body.parent = root
    return root


def add_fuzz(root, color_hex, name, length, count, radius=0.0022, curl=True, mats_skip=("短毛", "动物眼")):
    """高精版：身上一层短卷绒毛（粒子毛发），出图时轮廓是软的。网页版不导出。"""
    for o in [root] + list(root.children_recursive):
        if o.type != "MESH":
            continue
        me = o.data
        skip = [i for i, m in enumerate(me.materials) if m and any(k in m.name for k in mats_skip)]
        bad = set()
        for p in me.polygons:
            if p.material_index in skip:
                bad.update(p.vertices)
        vg = o.vertex_groups.get("毛") or o.vertex_groups.new(name="毛")
        vg.add([i for i in range(len(me.vertices)) if i not in bad], 1.0, "REPLACE")
        hm = bpy.data.materials.get("ZOO_绒毛_" + name)
        if hm is None:
            hm = bpy.data.materials.new("ZOO_绒毛_" + name)
            b = next(nd for nd in hm.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
            if color_hex is None:
                at = hm.node_tree.nodes.new("ShaderNodeAttribute")
                at.attribute_name = "col"
                hm.node_tree.links.new(at.outputs["Color"], b.inputs["Base Color"])
            else:
                c = za.lin(color_hex)
                b.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
            b.inputs["Roughness"].default_value = 0.8
            b.inputs["Sheen Weight"].default_value = 0.5
        if hm.name not in [m.name for m in me.materials if m]:
            me.materials.append(hm)
        idx = [m.name if m else "" for m in me.materials].index(hm.name) + 1
        ps = o.modifiers.new("绒毛", "PARTICLE_SYSTEM").particle_system
        st = ps.settings
        st.type = "HAIR"
        for k, v in (("count", count), ("hair_length", length), ("use_advanced_hair", False), ("emit_from", "FACE"),
                     ("child_type", "INTERPOLATED"), ("rendered_child_count", 8), ("child_percent", 2),
                     ("kink", "CURL" if curl else "NO"), ("kink_amplitude", length * 0.25), ("kink_frequency", 3.0),
                     ("roughness_endpoint", length * 0.25), ("material", idx), ("root_radius", 1.0), ("tip_radius", 0.1),
                     ("radius_scale", radius), ("display_step", 2), ("render_step", 2)):
            try:
                setattr(st, k, v)
            except (AttributeError, TypeError) as e:
                kit.warn("毛发参数 %s 设不上：%s" % (k, e))
        ps.vertex_group_density = "毛"
        ps.seed = RNG.randint(0, 9999)


def fish(i, loc, yaw, scale, tint=None):
    name = "ANIM_Z_FISH_%d" % i
    o = animal_static("koi", "stand", loc, yaw, scale, name, tint)
    cx, cy, rx, ry = zs.POND
    poly = [[round(cx + (rx - 0.45) * math.cos(a * math.pi / 4), 2), round(cy + (ry - 0.45) * math.sin(a * math.pi / 4), 2)]
            for a in range(8)]
    o["species"] = "koi"
    kit.tag(o, anim="fish", role="anim", label_zh="锦鲤", clickable=True, asset="koi", x_water="ZOO_鱼鸭池_水面",
            x_swim_poly=poly, x_swim_z=[0.055, 0.07], x_speed_mps=0.15, x_anim_offset_s=round(RNG.uniform(0, 3.0), 2))
    o["float_ok"] = True
    ANIMALS.append(o)


def duck(i, loc, yaw, scale=1.0, note=""):
    name = "ANIM_Z_DUCK_%d" % i
    o = animal_static("duck", "stand", loc, yaw, scale, name, None)
    cx, cy, rx, ry = zs.POND
    o["species"] = "duck"
    kit.tag(o, anim="animal", role="anim", label_zh="鸭子" + note, clickable=True, asset="duck", x_pose="stand",
            x_paddock="Z_POND", x_range=[[round(a, 2), round(b, 2)] for a, b in rect(cx - 2.6, cy - 1.4, cx + 2.6, cy + 1.4)],
            x_speed_mps=0.2, x_anim_offset_s=round(RNG.uniform(0, 3.0), 2), x_idle_moves="nod,turn,swim",
            x_scale=round(scale, 2))
    o["float_ok"] = True
    ANIMALS.append(o)
    duck_legs(o, name)


def duck_legs(root, name):
    """鸭子素材脚和身子之间空着 3 厘米，补两根腿（资产坐标，跟着根缩放）。"""
    me = bpy.data.meshes.get("ZOO_鸭腿")
    if me is None:
        from mathutils import Matrix
        bm = bmesh.new()
        for sx in (-1, 1):
            bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=0.008, radius2=0.012, depth=0.07,
                                  matrix=Matrix.Translation((sx * 0.05, -0.064, 0.047)))
        me = bpy.data.meshes.new("ZOO_鸭腿")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat.paint("#D9781F", 0.6, name="ZOO_鸭腿"))
    leg = bpy.data.objects.new(name + "_腿", me)
    kit._coll(None).objects.link(leg)
    leg.parent = root


def animals():
    def face(x, y, cam, off=0.0):
        """朝向机位的 yaw（资产正面 -Y），再偏 off 度。"""
        return math.degrees(math.atan2(cam[0] - x, -(cam[1] - y))) + off

    # ---------------- 羊驼 7 只：自建蓬松卷毛（站、回头、吃草、卧、小羊驼）
    A, CA = "Z_ALPACA", (-70.1, 106.3)
    for i, pose, x, y, off, sc, coat, note in [
            (1, "look", -72.75, 105.9, -48, 1.0, "白", "回头看人"),
            (2, "graze", -73.8, 108.0, 78, 1.0, "黑", "低头吃草"),
            (3, "stand", -72.5, 108.0, -18, 1.0, "浅棕", "站着看你"),
            (4, "lie", -71.9, 107.55, -55, 1.0, "奶油", "卧着晒太阳"),
            (5, "lie", -109.0, 126.2, None, 0.96, "白", "在棚子边卧着"),
            (6, "baby", -72.05, 106.7, 35, 0.62, "奶油", "小羊驼挨着妈妈"),
            (7, "graze", -86.5, 106.5, None, 1.02, "浅棕", "在坡下吃草")]:
        yaw = 180 if off is None else face(x, y, CA, off)
        o = put(A, i, "zoo5_alpaca", pose, (x, y, G), yaw, sc, tint=(coat, pose), note=coat + "毛·" + note)
        o["x_fur"] = coat
        add_fuzz(o, za.ALPACA_COAT[coat][0], "羊驼" + coat, 0.03, 3600)
    # ---------------- 梅花鹿 9 只（公鹿 1、母鹿 5、小鹿 3）
    D, CD = "Z_DEER", (-91.95, 64.2)
    for i, kind, pose, x, y, off, sc, note in [
            (1, "stag", "stand", -97.0, 65.7, -40, 1.04, "公鹿"),
            (2, "doe", "back", -95.3, 62.55, -62, 0.95, "母鹿回头"),
            (3, "doe", "graze", -95.2, 66.1, 55, 0.95, "母鹿低头吃草"),
            (4, "doe", "lie", -96.9, 62.4, -45, 0.93, "母鹿卧着"),
            (5, "fawn", "look", -94.7, 64.45, -30, 0.58, "小鹿"),
            (6, "fawn", "lie", -94.5, 62.9, 40, 0.54, "小鹿卧着"),
            (7, "doe", "graze", -99.3, 63.4, -70, 0.95, "母鹿吃草"),
            (8, "doe", "look", -99.6, 68.4, -20, 0.93, "母鹿"),
            (9, "fawn", "graze", -95.9, 68.2, 75, 0.56, "小鹿吃草"),
            (10, "doe", "lie", -96.55, 65.0, -50, 0.95, "母鹿趴着"),
            (11, "doe", "graze", -97.6, 66.9, 65, 0.97, "母鹿低头吃草"),
            (12, "doe", "lie", -98.0, 60.5, 35, 0.93, "树荫下趴着")]:
        o = put(D, i, "zoo5_deer", pose, (x, y, G), face(x, y, CD, off), sc, tint=(kind, pose), note=note)
        if math.hypot(x - CD[0], y - CD[1]) < 6.0:              # 近处几只加短毛
            add_fuzz(o, None, "鹿", 0.011, 5000, radius=0.0012, curl=False, mats_skip=("动物眼",))
    # ---------------- 兔子 9 只
    R = "Z_RABBIT"
    sp = [(-60.85, 119.55, 90, "rabbit_b", "lie", None, "褐"), (-59.85, 119.35, 340, "rabbit_b", "graze", None, "褐"),
          (-58.95, 119.85, 300, "rabbit_c", "stand", None, "灰"),
          (-60.35, 120.35, 30, "rabbit_b", "lie", ("白", (2.1, 2.05, 1.95)), "白"),
          (-58.75, 121.0, 265, "rabbit_b", "graze", ("深", (0.55, 0.47, 0.42)), "深"),
          (-55.2, 122.8, 330, "rabbit_c", "stand", None, "灰"),
          (-59.05, 119.15, 280, "rabbit_b", "lie", ("灰", (0.8, 0.8, 0.82)), "浅灰"),
          (-61.0, 120.75, 70, "rabbit_b", "graze", None, "褐"),
          (-59.75, 121.3, 15, "rabbit_c", "stand", ("奶", (1.5, 1.35, 1.1)), "白")]
    for i, (x, y, yaw, aid, pose, tint, hair) in enumerate(sp):
        o = put(R, i + 1, aid, pose, (x, y, G2 + 0.012), yaw, RNG.uniform(1.05, 1.22), tint=tint)
        add_fuzz(o, RABBIT_HAIR[hair], "兔" + hair, 0.007, 2600, radius=0.0011, curl=False, mats_skip=("动物眼",))
        if i + 1 in (3, 6, 9):                      # 这三只站姿素材脚底高出自己原点
            settle(o, -0.132)
    # ---------------- 小猫 8 只（原 5 只名字不动，加 6~8）
    C = "Z_CAT"
    put(C, 1, "cat_walk", "walk", (-75.8, 75.15, G2), 100, 1.2, action="Walking", note="橘猫散步")
    put(C, 2, "cat_walk", "walk", (-77.95, 74.6, 0.55), 90, 1.0, action="Walking", note="橘猫走吊桥")
    settle(put(C, 3, "cat_b", "sit", (-76.45, 74.17, G2), 40, 1.2, note="虎斑猫坐着"), 0.14)
    put(C, 4, "cat_c", "lie", (-77.3, 73.3, G2 + 0.65), 60, 1.2, note="在晒台上打盹")
    put(C, 5, "cat_grey", "stand", (-75.5, 73.7, G2), 60, 1.2, note="灰虎斑")
    put(C, 6, "cat_c", "lie", (-76.6, 75.6, G2), 130, 1.2, note="趴在步道边")
    settle(put(C, 7, "cat_b", "sit", (-79.3, 74.45, G2 + 1.85), 30, 1.1, note="蹲在猫爬架顶"), 0.138)
    put(C, 8, "cat_walk", "walk", (-75.55, 72.3, G2), 20, 1.15, action="Walking", note="跟过来的小猫")
    for m in bpy.data.materials:                    # 猫 3、7 眼睛外面那层白壳还自己发光：设成全透明
        if m.name.split(".")[0] == "blinn1":
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            for lk in list(b.inputs["Alpha"].links):
                m.node_tree.links.remove(lk)
            b.inputs["Alpha"].default_value = 0.0
            b.inputs["Emission Strength"].default_value = 0.0
            kit.log("白壳设透明：%s" % m.name)
    # ---------------- 小狗 5 只：跑、跳栏、坐、走
    Dg = "Z_DOG"
    put(Dg, 1, "dog_shiba", "stand", (-73.4, 75.1, G2), 115, 1.05, action="0|standing_0", note="柴犬")
    put(Dg, 2, "dog_shiba", "sit", (-73.55, 76.3, G2), 215, 1.0, action="0|sitting_0", note="柴犬坐着")
    put(Dg, 3, "dog_golden", "stand", (-73.96, 73.64, G2), 119, 0.95, note="金毛准备跳栏")
    put(Dg, 4, "dog_retriever", "stand", (-74.25, 74.45, G2), 225, 0.66, note="小奶狗")
    put(Dg, 5, "dog_beagle", "stand", (-73.7, 72.9, G2), 100, 1.15, note="比格犬在跑道上跑")
    # ---------------- 鱼鸭池
    duck(1, (-48.55, 79.05, G), 165, 1.1, "（上岸）")
    duck(2, (-49.95, 77.75, 0.135), 70, 1.05)
    duck(3, (-49.69, 78.26, 0.251), 115, 1.05, "（蹲在池边）")          # 蹲到池沿石面上
    duck(4, (-49.0, 77.7, 0.232), 200, 0.55, "（小鸭）")
    duck(5, (-48.3, 77.95, G), 60, 1.0, "（草地上）")
    for i, (x, y, yaw, tint) in enumerate([(-49.6, 77.1, 30, ("橙", (1.0, 0.42, 0.18))), (-50.3, 77.0, 110, ("金", (1.0, 0.75, 0.3))),
                                           (-50.6, 77.85, 200, None), (-51.4, 76.5, 300, ("橙", (1.0, 0.45, 0.25))),
                                           (-52.6, 75.6, 80, None), (-49.55, 76.3, 250, ("红", (1.0, 0.25, 0.15)))]):
        fish(i + 1, (x, y, 0.05), yaw, 0.5, tint)


# =========================================================================== 网页版：减面
def _decimate_mesh(me, ratio, nm):
    tmp = bpy.data.objects.new("_减面临时", me)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("减面", "DECIMATE")
    md.ratio = ratio
    md.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    new.name = nm
    bpy.data.objects.remove(tmp, do_unlink=True)
    return new


TARGET_DESK = {"alpaca": 3600, "deer": 2600, "rabbit": 1100, "cat": 1300, "dog": 2600}


def web_reduce(level):
    """level: desk / mobile。动物网格减面、树换 LOD1、草丛删减、小东西删掉（手机）。"""
    f = 1.0 if level == "desk" else 0.33
    done = {}
    for a in ANIMALS:
        sp = a.get("species")
        tgt = TARGET_DESK[sp] * f
        meshes = [q for q in [a] + list(a.children_recursive) if q.type == "MESH"]
        T = sum(sum(len(p.vertices) - 2 for p in q.data.polygons) for q in meshes)
        for o in meshes:
            arm = any(m.type == "ARMATURE" for m in o.modifiers)
            r = min(1.0, tgt / max(1, T))
            if r >= 0.98:
                continue
            if arm:
                md = o.modifiers.get("减面") or o.modifiers.new("减面", "DECIMATE")
                md.ratio = max(r, 0.04)
                o.modifiers.move(len(o.modifiers) - 1, 0)
            else:
                key = (o.data.name, level)
                if key not in done:
                    done[key] = _decimate_mesh(o.data, max(r, 0.03), o.data.name + "_" + level)
                o.data = done[key]
    # 树换 LOD1（素材自带的减面版）
    lod_me = None
    ent = kit.manifests().get("tree_oak_medium")
    lodp = os.path.join(ROOT, "assets", ent["lod1"]) if ent and ent.get("lod1") else None
    if lodp and os.path.isfile(lodp):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=lodp)
        new = [o for o in bpy.data.objects if o not in before]
        ms = [o for o in new if o.type == "MESH"]
        bpy.context.view_layer.update()
        for o in ms:
            o.data = o.data.copy()
            o.data.transform(o.matrix_world)
            o.parent = None
            o.matrix_world.identity()
        if len(ms) > 1:
            with bpy.context.temp_override(active_object=ms[0], object=ms[0], selected_objects=ms,
                                           selected_editable_objects=ms):
                bpy.ops.object.join()
        lod_me = ms[0].data
        lod_me.name = "ZOO_tree_oak_medium_lod1"
        for o in new:
            try:
                bpy.data.objects.remove(o, do_unlink=True)
            except ReferenceError:
                pass
        for o in bpy.data.objects:
            if o.name.startswith("ZOO_遮阴树") and o.type == "MESH":
                o.data = lod_me
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.name in _POST_PLAIN:
            o.data = _POST_PLAIN[o.data.name]
    gr = [o for o in bpy.data.objects if o.name.startswith("ZOO_草丛")]
    keep = min(1.0, 90.0 / max(1, len(gr))) if level == "desk" else 0.0
    for o in gr:
        if RNG.random() > keep:
            bpy.data.objects.remove(o, do_unlink=True)
    if level == "mobile":
        for o in list(bpy.data.objects):
            if o.name.startswith(("ZOO_谷仓_屋面肋", "ZOO_园路木边条", "ZOO_网球", "ZOO_绕桩", "ZOO_兔隧道")):
                bpy.data.objects.remove(o, do_unlink=True)


def glb_tris(path):
    """直接读 glb：网格三角形 × 实例数（网页真实要画的三角形）。"""
    with open(path, "rb") as f:
        f.read(12)
        clen, _ = struct.unpack("<II", f.read(8))
        js = json.loads(f.read(clen).decode("utf-8"))
    acc = js.get("accessors", [])
    mt = []
    for m in js.get("meshes", []):
        t = 0
        for p in m["primitives"]:
            if "indices" in p:
                t += acc[p["indices"]]["count"] // 3
            else:
                t += acc[p["attributes"]["POSITION"]]["count"] // 3
        mt.append(t)
    total = 0
    for n in js.get("nodes", []):
        if "mesh" in n:
            k = 1
            ext = n.get("extensions", {}).get("EXT_mesh_gpu_instancing")
            if ext:
                a0 = next(iter(ext["attributes"].values()))
                k = acc[a0]["count"]
            total += mt[n["mesh"]] * k
    imgs = js.get("images", [])
    return dict(tris=total, images=len(imgs), skins=len(js.get("skins", [])), animations=len(js.get("animations", [])),
                size_mb=round(os.path.getsize(path) / 1e6, 2))


# =========================================================================== 主流程
VIEWS = [
    ("机1_大门口", (-36.6, 82.0, 1.1), (-44.0, 82.0, 1.85), 22.0),
    ("机1b_进门鱼鸭", (-46.35, 81.6, 1.1), (-50.4, 77.3, 0.15), 24.0),
    ("机2_羊驼", (-70.12, 106.3, 1.12), (-74.0, 107.8, 0.62), 24.0),
    ("机3_梅花鹿", (-91.95, 64.2, 1.08), (-96.0, 64.3, 0.52), 24.0),
    ("机4_兔村", (-59.9, 117.95, 1.08), (-59.8, 120.5, 0.05), 28.0),
    ("机5_猫狗", (-77.55, 77.2, 1.1), (-74.1, 74.1, 0.3), 28.0),
    ("角_谷仓往外", (-56.6, 84.0, 1.45), (-50.5, 75.5, 0.3), 24.0),
    ("角_兔村趴草丘边", (-54.6, 124.8, 0.32), (-60.0, 120.6, 0.2), 28.0),
    ("角_门外", (-33.5, 77.6, 1.1), (-43.5, 82.3, 1.85), 28.0),
    ("全园鸟瞰", (-28.0, 22.0, 62.0), (-86.0, 90.0, 0.0), 30.0),
    ("羊驼栏近景", (-78.0, 95.2, 1.3), (-83.0, 98.2, 0.55), 30.0),
    ("猫狗门缓冲院", (-70.0, 35.5, 3.2), (-75.0, 41.0, 1.3), 30.0),
]


def _boxes():
    bpy.context.view_layer.update()
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith(("ZOO_", "网", "横木", "门")) and not (o.parent and o.parent.name.startswith("ZOO_")):
            continue
        if o.hide_render:
            continue
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        out.append((o.name, min(p.x for p in ws), min(p.y for p in ws), min(p.z for p in ws),
                    max(p.x for p in ws), max(p.y for p in ws), max(p.z for p in ws)))
    return out


def _max_gap(iv, lo, hi):
    iv = sorted((max(a, lo), min(b, hi)) for a, b in iv if b > lo and a < hi)
    g, cur = 0.0, lo
    for a, b in iv:
        if a > cur:
            g = max(g, a - cur)
        cur = max(cur, b)
    return max(g, hi - cur)


def measure_v4():
    """第四版自量：①羊驼栏 0–1.0 m 竖向最大空缝；②猫狗缓冲院四边 0–2.35 m 最大空缝和有没有顶网；
    ③服务门内门那一线（y 44.6，离地 0.3/0.8/1.2 m）横向最大空缝。数写进 stats。"""
    B = _boxes()
    res = {}

    def vgap(x, y, zhi, tol=0.12):
        iv = [(b[3], b[6]) for b in B if b[1] - tol <= x <= b[4] + tol and b[2] - tol <= y <= b[5] + tol
              and (b[4] - b[1] < 0.6 or b[5] - b[2] < 0.6)]       # 只算薄的（柱、横木、网、门扇），不算地面
        iv = [(a, c) for a, c in iv if c - a < 3.0]
        return _max_gap(iv + [(-1.0, G)], 0.0, zhi)
    al = []
    for (a, b) in [((-124.5, 98.0), (-70.5, 98.0)), ((-70.0, 98.5), (-70.0, 135.5)), ((-125.0, 135.5), (-125.0, 98.5))]:
        for i in range(200):
            t = i / 199
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            al.append(vgap(x, y, 1.0))
    res["羊驼栏0到1米最大竖缝"] = round(max(al), 3)
    vs = []
    for (a, b) in [((-77.5, 40.3), (-77.5, 41.95)), ((-72.5, 40.3), (-72.5, 41.95)), ((-77.4, 40.25), (-72.6, 40.25))]:
        for i in range(40):
            t = i / 39
            vs.append(vgap(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 2.35))
    res["猫狗缓冲院三边0到2.35米最大竖缝"] = round(max(vs), 3)
    roof = [b for b in B if "缓冲院顶网" in b[0]]
    res["猫狗缓冲院顶网"] = [round(v, 2) for v in roof[0][1:]] if roof else None
    hz = {}
    for z in (0.3, 0.8, 1.2):
        iv = [(b[1], b[4]) for b in B if b[2] - 0.12 <= 44.6 <= b[5] + 0.12 and b[3] <= z <= b[6] and b[4] - b[1] < 4.5]
        hz[str(z)] = round(_max_gap(iv, -92.0, -88.0), 3)
    res["服务门内门一线横向最大缝"] = hz
    kit.log("第四版自量：%s" % json.dumps(res, ensure_ascii=False))
    return res


def finish_v2():
    """第 5 版计划第二版：x_range 里地面平、不含实心件；新地面带 x_ground；挡路大件带碰撞盒。"""
    bpy.context.view_layer.update()
    animal_objs = set()
    for o in ANIMALS:
        animal_objs.add(o)
        animal_objs.update(o.children_recursive)
    solids = []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o in animal_objs or o.get("role") in ("floor", "water", "collider", "glass") or o.get("x_ground"):
            continue
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = [min(p[k] for p in ws) for k in range(3)]
        hi = [max(p[k] for p in ws) for k in range(3)]
        if hi[2] <= 0.09 or lo[2] > 1.2 or o.name.startswith(("ZOO_界", "ZOO_野花", "ZOO_软草", "ZOO_蕨", "ZOO_落叶", "ZOO_散干草",
                                                             "ZOO_花", "ZOO_草", "ZOO_门头花", "ZOO_树", "ZOO_胡萝卜", "ZOO_蘑菇")):
            continue
        solids.append((lo[0], lo[1], hi[0], hi[1], o.name))
    trunks = [(t.location.x - 0.3, t.location.y - 0.3, t.location.x + 0.3, t.location.y + 0.3, t.name) for t in zs.TREES]
    solids += trunks
    stats = [0, 0]
    for o in ANIMALS:
        if o.get("anim") != "animal" or o.get("species") == "duck":
            continue
        x, y, z = o.location
        bb = inset(PD[o["x_paddock"]]["polygon"], 0.8)
        px0, py0 = min(p[0] for p in bb), min(p[1] for p in bb)
        px1, py1 = max(p[0] for p in bb), max(p[1] for p in bb)
        half = None
        if z <= 0.15 and "lie" != o.get("x_pose"):
            for h in (1.5, 1.2, 0.9, 0.6, 0.4, 0.25):
                box = (max(px0, x - h), max(py0, y - h), min(px1, x + h), min(py1, y + h))
                if not any(s[0] < box[2] and s[2] > box[0] and s[1] < box[3] and s[3] > box[1] for s in solids):
                    half = box
                    break
        if half is None:                                     # 卧着的、在架子台子上的：原地不走
            half = (x - 0.05, y - 0.05, x + 0.05, y + 0.05)
            o["x_idle_moves"] = "nod,turn"
            stats[1] += 1
        else:
            stats[0] += 1
        o["x_range"] = [[round(a, 2), round(b, 2)] for a, b in rect(*half)]
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and (o.name.startswith(("ZOO_地面", "ZOO_园路", "ZOO_喂食区地面", "ZOO_狗跑道", "ZOO_羊驼小山坡", "ZOO_沙浴坑"))):
            o["x_ground"] = True
    def collider(nm, x, y, sx, sy, sz):
        c = kit.box((sx, sy, sz), (x, y, 0.0), 0, M["柱"], nm, anchor="bottom")
        c.hide_render = True
        c.display_type = "WIRE"
        c["float_ok"] = True
        kit.tag(c, role="collider")
    for y in (79.92, 84.08):
        collider("ZOO_碰撞_门头柱", -42.2, y, 0.34, 0.34, 3.2)
    for cx, cy, s in ((-79.4, 105.2, 0.9), (-86.0, 118.5, 1.1), (-99.2, 56.6, 0.8)):
        collider("ZOO_碰撞_石堆", cx, cy, 2.4 * s, 1.9 * s, 0.9 * s)
    for x, y, s in zs.BIGROCKS:
        collider("ZOO_碰撞_大石", x, y, 0.95 * s, 0.95 * s, 0.45 * s)
    for a, b, r in zs.LOGS:
        collider("ZOO_碰撞_倒木", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, abs(b[0] - a[0]) + r, abs(b[1] - a[1]) + r, a[2] + r)
    for t in zs.TREES:
        collider("ZOO_碰撞_树干", t.location.x, t.location.y, 0.45, 0.45, 1.8)
    kit.log("x_range：能走 %d 只，原地 %d 只" % tuple(stats))


def build(coll, args):
    mats()
    ground()
    all_fences()
    barn()
    feeding_area()
    rabbit_village()
    cat_yard()
    dog_yard()
    paddock_props()
    zs.build(M, bench)
    near = [(-52.4, 74.6, -44.0, 87.0), (-79.0, 101.0, -70.3, 113.5), (-102.0, 57.0, -92.3, 72.0), (-66.0, 118.1, -53.0, 127.0),
            (-80.5, 68.0, -68.5, 77.9)]
    for i, (pts, w) in enumerate((
            ([(-92.4, 60.2), (-94.2, 60.8), (-96.2, 60.4), (-98.6, 61.4), (-100.4, 62.6)], 0.62),
            ([(-93.0, 67.2), (-94.8, 66.2), (-95.8, 64.6), (-97.2, 64.7)], 0.5),
            ([(-70.6, 100.6), (-72.6, 102.8), (-74.6, 105.0), (-74.0, 108.6), (-74.6, 112.2)], 0.66),
            ([(-56.0, 118.4), (-56.4, 120.8), (-58.0, 122.9), (-61.0, 123.3), (-63.8, 122.6)], 0.46),
            ([(-77.6, 71.2), (-76.2, 72.6), (-76.9, 74.8), (-79.2, 75.6)], 0.44),
            ([(-69.0, 77.0), (-70.4, 74.8), (-69.6, 72.0), (-70.8, 69.4)], 0.6))):
        zs.trail(pts, w, i + 3)
    zs.flora(near)
    zs.turf([(-70.38, 101.0, -70.06, 113.5), (-92.34, 58.0, -92.02, 72.0), (-66.0, 118.02, -53.0, 118.34), (-81.0, 77.62, -68.5, 77.94),
             (-75.34, 68.0, -74.66, 77.6), (-42.75, 76.0, -42.32, 79.6), (-42.75, 84.4, -42.32, 89.0)], density=330, length=0.115, tag="栏边草")
    animals()
    finish_v2()
    zt.DIR = os.path.join(OUT, "ZOO_tex")
    kit.log("补贴图的料：%s" % "、".join(zt.dress_all()))
    for o in ANIMALS:                                        # 猫狗兔的毛皮补细毛法线
        if o.get("species") in ("cat", "dog", "rabbit"):
            for q in [o] + list(o.children_recursive):
                if q.type == "MESH":
                    for mm in q.data.materials:
                        if mm and "眼" not in mm.name and "eye" not in mm.name.lower():
                            zt.add_fur_normal(mm, 9.0, 0.55)
    for o in list(bpy.data.objects):
        if o.name.startswith(("ZOO_柱源", "ZOO_草捆源")):
            bpy.data.objects.remove(o, do_unlink=True)
    # 一块最多 5000 个物体：超了就从边上的碎草、小石、落叶里匀着去掉
    deco = [o for o in bpy.data.objects if o.name.startswith(("ZOO_界草", "ZOO_界石", "ZOO_界叶", "ZOO_软草", "ZOO_落叶", "ZOO_散干草"))]
    over = len(bpy.data.objects) - 4900
    if over > 0:
        import random
        for o in random.Random(5).sample(deco, min(over, len(deco))):
            bpy.data.objects.remove(o, do_unlink=True)


def main():
    args = kit.parse_args([("code", CODE), ("only", "")])
    code = args.code
    kit.reset_scene()
    coll = kit.use(kit.collection(code))
    build(coll, args)
    views = VIEWS
    if args.only:
        want = args.only.split(",")
        views = [v for v in VIEWS if any(w in v[0] for w in want)]
    v4 = measure_v4()
    want_export = False                 # 网页版由 ZOO_web.py 打开 ZOO.blend 另导（减面、换 LOD、删多余动作）
    args.no_export = True
    st = kit.finish(code, coll, args, views=views)
    if st["zone_check"].get("outside"):
        print("越界物体：", [o["name"] for o in st["zone_check"]["outside"]][:30])
    if st["floating"]:
        print("悬空物体：", st["floating"][:30])
    if want_export:
        web = {}
        web_reduce("desk")
        p = os.path.join(args.out, code + ".glb")
        st["glb"] = kit.export_glb(p, coll, root=code)
        web["desk"] = glb_tris(p)
        web_reduce("mobile")
        p2 = os.path.join(args.out, code + "-手机.glb")
        st["glb_mobile"] = kit.export_glb(p2, coll, root=code)
        web["mobile"] = glb_tris(p2)
        st["web"] = web
        print("网页版：", json.dumps(web, ensure_ascii=False))
    st["v4_自量"] = v4
    st["animals"] = [dict(name=a.name, species=a.get("species"), pose=a.get("x_pose"), asset=a.get("asset"),
                          at=[round(v, 2) for v in a.location], scale=round(a.scale[0], 2)) for a in ANIMALS
                     if a.name in bpy.data.objects]
    with open(os.path.join(args.out, code + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    print("ZOO 完成：高精三角 %d，动物 %d 只" % (st["tris_total"], len(ANIMALS)))


main()

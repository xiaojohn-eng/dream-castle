# -*- coding: utf-8 -*-
"""F1C 第 5 版：带纹理的料子和新件（软包、针织毯、花束、外套、跳棋、曲奇、油画、护栏网、火、植物）。由 F1C.py 调用。"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit
import mat

H = None          # F1C.py 的模块对象
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TEX = os.path.join(HERE, "F1C_tex")
LIBTEX = os.path.join(ROOT, "assets", "textures")
F = 0.15
C = 4.55
T = {}            # 材质表


def setup(host):
    global H
    H = host
    build_materials()


# ================================================================ 材质
def _img(path, color):
    im = bpy.data.images.load(os.path.normpath(path), check_existing=True)
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def tm(name, color=None, tint=None, size=(1.0, 1.0), rough=0.5, normal=None, nstr=1.0, metallic=0.0,
       sheen=0.0, coat=0.0, alpha=False, emit=0.0):
    """贴图材质：color/normal 是图片路径；rough 是数或图片路径；tint 是线性 RGB，乘在颜色图上。"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / size[0], 1.0 / size[1], 1.0)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])

    def tex(path, is_color):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _img(path, is_color)
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n
    if color:
        c = tex(color, True)
        sock = c.outputs["Color"]
        if tint is not None:
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
            mx.inputs[0].default_value = 1.0
            nt.links.new(sock, mx.inputs[6])
            mx.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
            sock = mx.outputs[2]
        nt.links.new(sock, b.inputs["Base Color"])
        if alpha:
            nt.links.new(c.outputs["Alpha"], b.inputs["Alpha"])
            m.surface_render_method = "DITHERED"
        if emit:
            nt.links.new(c.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit
    if isinstance(rough, str):
        nt.links.new(tex(rough, False).outputs["Color"], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if normal:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        nt.links.new(tex(normal, False).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Roughness"].default_value = 0.4
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.05
    return m


def lin(h):
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = h.lstrip("#")
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def own(n):
    return os.path.join(TEX, n)


def libmap(folder, key):
    d = os.path.join(LIBTEX, folder)
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    return os.path.join(d, meta["maps"][key]), meta["size_m"]


def painted(hexcol, rough=0.45, name=None, metallic=0.0, coat=0.0):
    """带颗粒和刷痕的漆面（共用一套小贴图，乘颜色）。"""
    nm = name or "F1C_漆_%s_%02d" % (hexcol.lstrip("#"), int(rough * 100))
    return tm(nm, own("漆面_色.jpg"), lin(hexcol), (0.9, 0.9), own("漆面_糙.jpg") if rough >= 0.4 else rough,
              own("漆面_法.png"), 0.35, metallic=metallic, coat=coat)


def cloth(folder, tint_hex, name, sheen=0.3, scale=1.0):
    col, size = libmap(folder, "color")
    nrm, _ = libmap(folder, "normal_gl")
    rgh, _ = libmap(folder, "rough")
    return tm(name, col, lin(tint_hex) if tint_hex else None, (size[0] * scale, size[1] * scale), rgh, nrm, 1.0, sheen=sheen)


def dyed(folder, grey, hexcol, name, sheen=0.3):
    """灰度化的布纹颜色图乘染料色：任意颜色的丝绒、亚麻。法线和粗糙度用材质库的。"""
    col, size = libmap(folder, "color")
    nrm, _ = libmap(folder, "normal_gl")
    rgh, _ = libmap(folder, "rough")
    c = lin(hexcol)
    return tm(name, own(grey), (c[0] * 1.3, c[1] * 1.3, c[2] * 1.3), (size[0], size[1]), rgh, nrm, 1.0, sheen=sheen)


def build_materials():
    T["蓝漆"] = painted("#B4C3CD", 0.42, "F1C_浅灰蓝护墙板漆")
    T["白框"] = painted("#F2EDE3", 0.34, "F1C_路易白漆框")
    T["奶柜"] = painted("#EFE7D8", 0.42, "F1C_奶白柜漆")
    T["金"] = painted("#D2AE68", 0.32, "F1C_描金", metallic=1.0)
    T["黄铜"] = painted("#C39A55", 0.34, "F1C_旧黄铜", metallic=1.0)
    T["瓷"] = painted("#F4F1EA", 0.12, "F1C_白瓷", coat=0.4)
    T["蓝墙"] = tm("F1C_蓝灰暗花墙布", own("蓝墙布_色.jpg"), None, (0.8, 0.8), own("蓝墙布_糙.jpg"), own("蓝墙布_法.png"), 0.6)
    T["暖墙"] = tm("F1C_暖米暗花墙布", own("暖墙布_色.jpg"), None, (0.9, 0.9), own("暖墙布_糙.jpg"), own("暖墙布_法.png"), 0.6)
    T["地毯"] = tm("F1C_花纹地毯", own("地毯_色.jpg"), None, (1.0, 1.0), 0.96, own("地毯_法.png"), 0.9, sheen=0.4)
    T["门厅地"] = tm("F1C_门厅大理石拼花地", own("门厅地面_色.jpg"), None, (1.0, 1.0), own("门厅地面_糙.jpg"), own("门厅地面_法.png"), 0.5)
    T["亚麻米"] = cloth("rough_linen_natural", None, "F1C_米白亚麻", 0.3)
    T["亚麻蓝"] = dyed("rough_linen", "亚麻灰_色.jpg", "#9DB4C8", "F1C_雾蓝亚麻")
    T["丝绒玫"] = dyed("velour_velvet", "丝绒灰_色.jpg", "#B86E72", "F1C_豆沙玫瑰丝绒", 0.8)
    T["丝绒金"] = cloth("velour_velvet_gold", None, "F1C_香槟金丝绒", 0.8)
    T["丝绒绿"] = dyed("velour_velvet", "丝绒灰_色.jpg", "#3F6B52", "F1C_墨绿丝绒", 0.8)
    T["针织玫"] = tm("F1C_针织_豆沙粉", own("针织_色.jpg"), lin("#D99C98"), (0.30, 0.30), 0.95, own("针织_法.png"), 1.0, sheen=0.5)
    T["针织奶"] = tm("F1C_针织_奶油", own("针织_色.jpg"), lin("#F3E6C8"), (0.30, 0.30), 0.95, own("针织_法.png"), 1.0, sheen=0.5)
    T["印花"] = tm("F1C_印花棉布", own("印花布_色.jpg"), None, (0.5, 0.5), 0.9, own("呢料_法.png"), 0.5)
    T["书脊"] = tm("F1C_书脊图集", own("书脊_色.jpg"), None, (1.0, 1.0), 0.55)
    T["油画"] = tm("F1C_自画风景油画", own("油画_色.jpg"), None, (1.0, 1.0), 0.45, own("呢料_法.png"), 0.4)
    T["书页"] = tm("F1C_翻开的书页", own("书页_色.jpg"), None, (1.0, 1.0), 0.8)
    T["曲奇"] = tm("F1C_曲奇", own("曲奇_色.jpg"), None, (1.0, 1.0), 0.75, own("曲奇_法.png"), 1.0)
    T["跳棋盘"] = tm("F1C_跳棋盘", own("跳棋盘_色.jpg"), None, (1.0, 1.0), 0.3, coat=0.5)
    T["藤"] = tm("F1C_藤编", own("藤编_色.jpg"), None, (0.32, 0.32), 0.6, own("藤编_法.png"), 1.0)
    T["蜜藤"] = tm("F1C_蜜色藤条", own("蜜藤_色.jpg"), None, (0.25, 0.25), 0.45, own("蜜藤_法.png"), 0.9)
    T["陶盆"] = tm("F1C_红陶花盆", own("陶盆_色.jpg"), None, (0.5, 0.5), 0.85, own("陶盆_法.png"), 0.8)
    T["陶砖"] = tm("F1C_陶土方砖", own("陶砖_色.jpg"), None, (1.2, 1.2), own("陶砖_糙.jpg"), own("陶砖_法.png"), 1.0)
    T["叶"] = tm("F1C_叶子", own("叶子_色.jpg"), lin("#5E8A3C"), (1.0, 1.0), 0.5, own("叶子_法.png"), 0.8)
    T["叶灰"] = tm("F1C_尤加利叶", own("叶子_色.jpg"), lin("#8FA893"), (1.0, 1.0), 0.6, own("叶子_法.png"), 0.6)
    for k, h in (("瓣粉", "#F0A8B4"), ("瓣白", "#FBF4E8"), ("瓣玫", "#D9546C"), ("瓣桃", "#F7C3A0"), ("瓣紫", "#B79AD8"), ("瓣黄", "#F6D56A")):
        T[k] = tm("F1C_花瓣_" + k, own("花瓣_色.jpg"), lin(h), (1.0, 1.0), 0.55)
    T["火"] = tm("F1C_火苗", own("火苗_色.png"), None, (1.0, 1.0), 1.0, alpha=True, emit=4.0)
    for k, h, r in (("藏青呢", "#2E3A5C", 0.9), ("驼呢", "#B98A58", 0.9), ("灰呢", "#77777C", 0.9), ("紫呢", "#7A4866", 0.9),
                    ("粉呢", "#E8A0B0", 0.9), ("红呢", "#A8323A", 0.9), ("墨绿呢", "#3D5C48", 0.9)):
        T[k] = tm("F1C_呢料_" + k, own("呢料_色.jpg"), lin(h), (0.35, 0.35), r, own("呢料_法.png"), 1.0, sheen=0.4)
    T["雨衣黄"] = tm("F1C_小雨衣黄胶布", own("漆面_色.jpg"), lin("#FFC91E"), (0.5, 0.5), 0.22, own("呢料_法.png"), 0.25, coat=0.6)
    T["雨靴黄"] = T["雨衣黄"]
    T["毛巾"] = tm("F1C_毛圈毛巾", own("呢料_色.jpg"), lin("#F6F1E6"), (0.12, 0.12), 0.98, own("呢料_法.png"), 2.0, sheen=0.8)
    T["毛巾蓝"] = tm("F1C_毛圈毛巾蓝", own("呢料_色.jpg"), lin("#BCD4E4"), (0.12, 0.12), 0.98, own("呢料_法.png"), 2.0, sheen=0.8)
    T["木柴"] = mat.get("树皮")


# ================================================================ 网格小工具
def obj(name, verts, faces, m, uvs=None, smooth=True, loc=(0, 0, 0), yaw=0.0):
    """建网格；uvs 是每个面每个角的 (u,v) 列表；没给就按世界米制盒投影。"""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    H.ROOT_COLL.objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(yaw))
    me.materials.append(m)
    if uvs is None:
        kit.uv_world_box(o)
    else:
        lay = me.uv_layers.new(name="UVMap")
        i = 0
        for p, fu in zip(me.polygons, uvs):
            for k, li in enumerate(p.loop_indices):
                lay.data[li].uv = fu[k]
    for p in me.polygons:
        p.use_smooth = smooth
    return o


def box_uv(verts, faces):
    """按每个面的主法线做米制投影（本地坐标）。"""
    out = []
    for f in faces:
        a, b, c = Vector(verts[f[0]]), Vector(verts[f[1]]), Vector(verts[f[2]])
        n = (b - a).cross(c - a)
        ax = max(range(3), key=lambda i: abs(n[i]))
        i, j = [(1, 2), (0, 2), (0, 1)][ax]
        out.append([(verts[v][i], verts[v][j]) for v in f])
    return out


def cushion(name, sx, sy, sz, m, loc, rot=(0, 0, 0), r=None, bulge=0.0, dent=None, n=6, pinch=0.0):
    """圆角鼓包软垫。bulge：上下面鼓起；pinch：四边收薄（抱枕）；dent=(x,y,半径,深) 在顶面压一个坑。原点在底面中心。"""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    r = min(hx, hy, hz) * 0.8 if r is None else min(r, hx, hy, hz)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=n - 1, use_grid_fill=True)
    for v in bm.verts:
        u, w, t = v.co.x, v.co.y, v.co.z
        p = Vector((u * hx, w * hy, t * hz))
        q = Vector((max(-hx + r, min(hx - r, p.x)), max(-hy + r, min(hy - r, p.y)), max(-hz + r, min(hz - r, p.z))))
        d = p - q
        if d.length > 1e-9:
            p = q + d.normalized() * r
        au, aw = max(0.0, 1 - u * u), max(0.0, 1 - w * w)
        if pinch:
            k = (au ** 0.45) * (aw ** 0.45)
            p.z *= (1 - pinch) + pinch * k
            p.x *= 1 - 0.07 * (1 - abs(w)) * 0 - 0.06 * aw * abs(u) ** 3
            p.y *= 1 - 0.06 * au * abs(w) ** 3
        p.z += bulge * au * aw * t
        if dent and t > 0:
            dx, dy, dr, dd = dent
            p.z -= dd * math.exp(-(((p.x - dx) / dr) ** 2 + ((p.y - dy) / dr) ** 2)) * t
        v.co = p + Vector((0, 0, hz))
    bm.normal_update()
    verts = [tuple(v.co) for v in bm.verts]
    idx = {v: i for i, v in enumerate(bm.verts)}
    faces = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    o = obj(name, verts, faces, m, box_uv(verts, faces))
    o.location = loc
    o.rotation_euler = tuple(math.radians(a) for a in rot)
    return o


def tag(o, room, label=None, **kw):
    d = dict(room=room, float_ok=True)
    if label:
        d["label_zh"] = label
    d.update(kw)
    kit.tag(o, **d)
    return o


def grid_surface(name, fn, nu, nv, m, uvscale=(1.0, 1.0), loc=(0, 0, 0), yaw=0.0, thick=0.0):
    """参数曲面 fn(u,v)->(x,y,z)，u,v∈0..1；UV 按弧长近似 × uvscale；thick>0 做双层。"""
    pts = [[Vector(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    lu = [0.0]
    for i in range(1, nu + 1):
        lu.append(lu[-1] + (pts[i][nv // 2] - pts[i - 1][nv // 2]).length)
    lv = [0.0]
    for j in range(1, nv + 1):
        lv.append(lv[-1] + (pts[nu // 2][j] - pts[nu // 2][j - 1]).length)
    verts, faces, uvs = [], [], []
    layers = 2 if thick else 1
    for L in range(layers):
        for i in range(nu + 1):
            for j in range(nv + 1):
                p = pts[i][j]
                verts.append((p.x, p.y, p.z - L * thick))
        base = L * (nu + 1) * (nv + 1)
        for i in range(nu):
            for j in range(nv):
                q = [base + i * (nv + 1) + j, base + (i + 1) * (nv + 1) + j, base + (i + 1) * (nv + 1) + j + 1, base + i * (nv + 1) + j + 1]
                uq = [(lu[i] * uvscale[0], lv[j] * uvscale[1]), (lu[i + 1] * uvscale[0], lv[j] * uvscale[1]),
                      (lu[i + 1] * uvscale[0], lv[j + 1] * uvscale[1]), (lu[i] * uvscale[0], lv[j + 1] * uvscale[1])]
                if L:
                    q, uq = q[::-1], uq[::-1]
                faces.append(tuple(q))
                uvs.append(uq)
    o = obj(name, verts, faces, m, uvs, loc=loc, yaw=yaw)
    return o


def join(objs, name):
    return H.join(objs, name)


# ================================================================ 游戏节点（多人小人能坐、能蹦、能抱、能开关）
def mark():
    return set(H.ROOT_COLL.all_objects)


def made(before):
    return [o for o in H.ROOT_COLL.all_objects if o not in before and o.location.z > -10]   # z=-50 是花头样件，别抓


def adopt(parent, kids):
    """把 kids 挂到 parent 下面，世界位置不变。parent 只有平移和绕 Z 的转角。"""
    inv = parent.matrix_basis.inverted()
    for k in kids:
        w = k.matrix_basis.copy()
        k.parent = parent
        k.matrix_parent_inverse.identity()
        k.matrix_basis = inv @ w


def prop(body, kids=(), **keys):
    """做成一个游戏节点：body 里的独用网格合成一个，原点落在自己底部正中（只留绕 Z 的转角）；kids 挂成子节点。"""
    o = body[0]
    if o.data.users > 1:
        o.data = o.data.copy()
    if len(body) > 1:
        name = o.name
        o = H.join(body, name)
    elif o.modifiers:
        kit.apply_modifiers(o)
    mw = o.matrix_basis.copy()
    rz = Matrix.Rotation(o.rotation_euler.z, 4, "Z")
    back = rz.inverted()
    pts = [back @ (mw @ v.co) for v in o.data.vertices]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    c = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
    worlds = [(k, k.matrix_basis.copy()) for k in kids]
    yaw = o.rotation_euler.z
    o.data.transform(Matrix.Translation(-c) @ back @ mw)
    o.location = rz @ c
    o.rotation_euler = (0, 0, yaw)
    o.scale = (1, 1, 1)
    inv = o.matrix_basis.inverted()
    for k, w in worlds:
        k.parent = o
        k.matrix_parent_inverse.identity()
        k.matrix_basis = inv @ w
    kit.tag(o, **keys)
    return o


def grab(before, room, label, keys=None, skip=()):
    """把 mark() 之后新建的东西做成一个能抱能扔的节点。链接复制（花头、弹珠）和素材挂成子节点。"""
    new = [o for o in made(before) if o.name.split(".")[0] not in skip]
    body = [o for o in new if o.type == "MESH" and o.parent is None and o.data.users == 1 and not o.get("asset")]
    kids = [o for o in new if o not in body and (o.parent is None or o.parent not in new)]
    d = dict(room=room, label_zh=label, x_grab=True)
    d.update(keys or {})
    return prop(body, kids, **d)


def switch(name, kids, at, room, label, kind):
    """开关节点：一个空节点，下面挂能开关的东西（火苗、火光）。"""
    e = bpy.data.objects.new(name, None)
    H.ROOT_COLL.objects.link(e)
    e.location = at
    e.empty_display_size = 0.1
    adopt(e, kids)
    kit.tag(e, room=room, label_zh=label, x_switch=kind, float_ok=True)
    return e


def fruit_bowl(x, y, z, room):
    b = mark()
    kit.lathe([(0, 0), (0.05, 0), (0.055, 0.012), (0.125, 0.04), (0.135, 0.056), (0.127, 0.056), (0.115, 0.044), (0.05, 0.018), (0, 0.016)],
              36, (x, y, z), None, T["瓷"], "F1C_果盘")
    red, org = painted("#B8312A", 0.25, "F1C_苹果红", coat=0.3), painted("#E8861E", 0.45, "F1C_橙子")
    grp, ban = painted("#6A3A78", 0.3, "F1C_葡萄紫", coat=0.3), painted("#E9C23A", 0.4, "F1C_香蕉黄")
    for i, (dx, dy, m) in enumerate(((-0.055, 0.03, red), (-0.01, -0.06, org), (0.062, 0.02, red), (0.0, 0.045, org))):
        o = ico("F1C_水果", 0.038, (x + dx, y + dy, z + 0.052 + (i % 2) * 0.004), m, 2)
        o.scale = (1.0, 1.0, 0.94)
    for i in range(14):
        a, row = i * 2.4, i // 6
        ico("F1C_葡萄", 0.012, (x + 0.045 + 0.02 * math.cos(a) * (1 - row * 0.3), y - 0.045 + 0.02 * math.sin(a) * (1 - row * 0.3), z + 0.04 + row * 0.018), grp, 1)
    circ = [(0.013 * math.cos(q), 0.013 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    for dy in (0.0, 0.024):
        kit.sweep([(x - 0.09, y + dy - 0.005, z + 0.062), (x - 0.05, y + dy - 0.022, z + 0.084), (x, y + dy - 0.014, z + 0.088), (x + 0.042, y + dy + 0.006, z + 0.076)],
                  circ, mat=ban, name="F1C_香蕉")
    return grab(b, room, "果盘")


def record_player(x, y, z, room):
    """唱片机：木箱、唱臂、铜喇叭合成一个节点；唱片单独一个节点（开关、会转）。"""
    b = mark()
    kit.beveled_box((0.36, 0.30, 0.09), (x, y, z), None, mat.get("胡桃木_深"), "F1C_唱片机", anchor="bottom", width=0.012)
    kit.cylinder(0.125, 0.012, (x - 0.04, y, z + 0.09), None, T["黄铜"], "F1C_唱盘", segments=28)
    circ = [(0.006 * math.cos(q), 0.006 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    kit.sweep([(x + 0.13, y + 0.09, z + 0.09), (x + 0.13, y + 0.085, z + 0.125), (x + 0.035, y + 0.045, z + 0.118)], circ, mat=T["黄铜"], name="F1C_唱臂")
    kit.lathe([(0.012, 0), (0.018, 0.06), (0.04, 0.11), (0.085, 0.155), (0.135, 0.178), (0.13, 0.182), (0.08, 0.162), (0.035, 0.115), (0.01, 0.06)],
              24, (x + 0.115, y - 0.085, z + 0.088), (-42, 0, -14), T["黄铜"], "F1C_唱机喇叭")
    body = grab(b, room, "唱片机", keys=dict(x_grab=False, clickable=True))
    b = mark()
    kit.cylinder(0.115, 0.004, (x - 0.04, y, z + 0.102), None, painted("#141414", 0.18, "F1C_唱片黑", coat=0.5), "F1C_唱片机_唱片", segments=32)
    kit.cylinder(0.036, 0.0015, (x - 0.04, y, z + 0.106), None, painted("#B8312A", 0.5, "F1C_唱片标"), "F1C_唱片标", segments=20)
    disc = grab(b, room, "唱片（开关）", keys=dict(x_grab=False, x_switch="record", clickable=True))
    adopt(body, [disc])
    return body


# ================================================================ 花
def _flower_head(name, m, rings, r):
    """玫瑰 / 牡丹头：几圈弯花瓣，每瓣 2×2 格。"""
    verts, faces, uvs = [], [], []
    g = random.Random(len(name) + len(rings))
    for k, (npet, rad, hgt, open_) in enumerate(rings):
        for p in range(npet):
            a0 = 2 * math.pi * p / npet + k * 0.7 + g.uniform(-0.12, 0.12)
            half = math.pi / npet * 1.45
            base = len(verts)
            for i in range(3):
                v = i / 2
                for j in range(3):
                    u = j / 2 - 0.5
                    a = a0 + u * 2 * half * (0.45 + 0.55 * math.sin(math.pi * min(v * 0.8 + 0.2, 1)))
                    rr = r * rad * (0.18 + 0.82 * math.sin(v * math.pi / 2)) * (1 + open_ * v * v)
                    z = r * hgt * v * (1 - open_ * v * 0.55) - (abs(u) ** 2) * r * 0.12 * v
                    verts.append((rr * math.cos(a), rr * math.sin(a), z))
            for i in range(2):
                for j in range(2):
                    q = (base + i * 3 + j, base + i * 3 + j + 1, base + (i + 1) * 3 + j + 1, base + (i + 1) * 3 + j)
                    faces.append(q)
                    uvs.append([(j / 2, i / 2), ((j + 1) / 2, i / 2), ((j + 1) / 2, (i + 1) / 2), (j / 2, (i + 1) / 2)])
    return obj(name, verts, faces, m, uvs)


def _leaf_mesh(name, m, ln, wd, curl=0.25):
    verts, faces, uvs = [], [], []
    n = 4
    for i in range(n + 1):
        v = i / n
        w = wd * math.sin(math.pi * min(v * 0.92 + 0.04, 1)) ** 0.8
        z = ln * curl * math.sin(math.pi * v) - ln * curl * 0.8 * v * v
        verts += [(v * ln, -w / 2, z + w * 0.12), (v * ln, 0, z), (v * ln, w / 2, z + w * 0.12)]
    for i in range(n):
        for j in range(2):
            a = i * 3 + j
            faces.append((a, a + 3, a + 4, a + 1))
            uvs.append([(j / 2, i / n), (j / 2, (i + 1) / n), ((j + 1) / 2, (i + 1) / n), ((j + 1) / 2, i / n)])
    return obj(name, verts, faces, m, uvs)


FSRC = {}


def flower_sources():
    if FSRC:
        return FSRC
    rose = [(3, 0.30, 0.95, 0.0), (4, 0.62, 0.80, 0.08), (5, 0.95, 0.55, 0.30)]
    peony = [(4, 0.35, 0.75, 0.0), (6, 0.70, 0.66, 0.05), (7, 1.05, 0.45, 0.25)]
    daisy = [(8, 1.0, 0.22, 0.45), (3, 0.25, 0.35, 0.0)]
    FSRC["玫粉"] = _flower_head("F1C_花源_玫瑰粉", T["瓣粉"], rose, 0.062)
    FSRC["玫红"] = _flower_head("F1C_花源_玫瑰红", T["瓣玫"], rose, 0.055)
    FSRC["牡白"] = _flower_head("F1C_花源_牡丹白", T["瓣白"], peony, 0.085)
    FSRC["牡桃"] = _flower_head("F1C_花源_牡丹桃", T["瓣桃"], peony, 0.078)
    FSRC["菊紫"] = _flower_head("F1C_花源_紫菀", T["瓣紫"], daisy, 0.04)
    FSRC["菊黄"] = _flower_head("F1C_花源_黄雏菊", T["瓣黄"], daisy, 0.038)
    FSRC["叶"] = _leaf_mesh("F1C_花源_叶", T["叶"], 0.20, 0.085)
    FSRC["尤"] = _leaf_mesh("F1C_花源_尤加利", T["叶灰"], 0.30, 0.06, 0.35)
    for o in FSRC.values():
        o.location = (0, 0, -50)
    return FSRC


def _place_dir(src, pos, direction, scale, spin, room):
    o = bpy.data.objects.new(src.data.name, src.data)
    H.ROOT_COLL.objects.link(o)
    q = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized())
    o.rotation_mode = "XYZ"
    o.rotation_euler = (q.to_matrix().to_4x4() @ __import__("mathutils").Matrix.Rotation(spin, 4, "Z")).to_euler("XYZ")
    o.location = pos
    o.scale = (scale, scale, scale)
    kit.tag(o, room=room, float_ok=True)
    return o


def bouquet(x, y, z, rad, hgt, heads, leaves, room, seed=1, scale=1.0):
    """从花器口 (x,y,z) 往上的一大捧花：半球面分布花头，外圈垂叶。"""
    src = flower_sources()
    g = random.Random(seed)
    order = ["牡白", "玫粉", "牡桃", "玫红", "玫粉", "菊紫", "牡白", "菊黄", "玫粉"]
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(heads):
        t = (i + 0.5) / heads
        ct = 1 - t * 0.96
        st = math.sqrt(max(0, 1 - ct * ct))
        a = i * ga
        d = (st * math.cos(a), st * math.sin(a), ct)
        jit = g.uniform(0.86, 1.08)
        p = (x + d[0] * rad * jit, y + d[1] * rad * jit, z + hgt * 0.12 + d[2] * hgt * 0.88 * jit)
        _place_dir(src[order[(i * 5 + i // 7) % len(order)]], p, (d[0], d[1], d[2] + 0.25), scale * g.uniform(0.85, 1.2), g.uniform(0, 6.28), room)
    for i in range(leaves):
        a = i * ga * 1.7
        el = g.uniform(-0.25, 1.1)
        d = (math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        o = _place_dir(src["叶" if i % 3 else "尤"], (x + d[0] * rad * 0.45, y + d[1] * rad * 0.45, z + hgt * 0.2 + d[2] * hgt * 0.45), (0, 0, 1), scale * g.uniform(0.9, 1.35), 0, room)
        o.rotation_euler = (g.uniform(-0.3, 0.3), -el * 0.8 + 0.15, a)
        o.scale = (scale * g.uniform(0.9, 1.4),) * 3


def smooth_prof(P, keep_a=1, keep_b=1, n=4):
    """旋转体轮廓削角：头尾各留几个硬棱点，中间反复切角，相邻两段折角降到 10° 以内。"""
    head, mid, tail = P[:keep_a], P[keep_a - 1:len(P) - keep_b + 1], P[len(P) - keep_b:]
    for _ in range(n):
        out = [mid[0]]
        for p, q in zip(mid, mid[1:]):
            out += [(0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]), (0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1])]
        mid = out + [mid[-1]]
    return head[:-1] + mid + tail[1:]


def urn(x, y, z, room, name, s=1.0, m=None):
    # 瓶脚两点、瓶口三点是该有的棱；中间从脚沿到口沿削圆
    body = smooth_prof([(0, 0), (0.09, 0), (0.095, 0.02), (0.045, 0.05), (0.05, 0.08), (0.12, 0.13), (0.15, 0.22),
                        (0.135, 0.29), (0.10, 0.33), (0.125, 0.37)], 3, 1)
    prof = body + [(0.11, 0.37), (0.09, 0.33)]
    o = kit.lathe([(a * s, b * s) for a, b in prof], 40, (x, y, z), None, m or T["瓷"], name)
    kit.tag(o, room=room, label_zh="花瓶", float_ok=True)

    def r_at(h):                       # 瓶身外皮在高 h 处的半径
        rs = [p[0] + (q[0] - p[0]) * (h - p[1]) / (q[1] - p[1]) for p, q in zip(body[1:], body[2:])
              if q[1] > p[1] and p[1] <= h <= q[1]]
        return max(rs) if rs else body[-1][0]
    for zz in (0.29, 0.02, 0.364):     # 三道金圈贴住瓶身
        ring = kit.lathe([((r_at(zz - 0.006) - 0.001) * s, -0.006 * s), ((r_at(zz) + 0.007) * s, 0),
                          ((r_at(zz + 0.006) - 0.001) * s, 0.006 * s)], 40, (x, y, z + zz * s), None, T["金"], name + "_金边")
        kit.tag(ring, room=room, float_ok=True)
    return z + 0.34 * s


# ================================================================ 门厅
def foyer_flower_table(x, y, room):
    G = T["金"]
    ps = [kit.lathe([(0, 0), (0.30, 0), (0.28, 0.04), (0.10, 0.09), (0.07, 0.2), (0.10, 0.36), (0.055, 0.56), (0.09, 0.70), (0.0, 0.72)], 24, (x, y, F), None, G, "a"),
          kit.cylinder(0.52, 0.02, (x, y, F + 0.71), None, G, "b", segments=40),
          kit.cylinder(0.55, 0.045, (x, y, F + 0.73), None, mat.get("白大理石"), "c", segments=40)]
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        path = [(x + math.cos(a) * r, y + math.sin(a) * r, F + h) for r, h in ((0.07, 0.66), (0.22, 0.5), (0.14, 0.3), (0.3, 0.12), (0.36, 0.015))]
        circ = [(0.022 * math.cos(q), 0.022 * math.sin(q)) for q in [i * math.pi / 3 for i in range(6)]]
        ps.append(kit.sweep(path, circ, mat=G, name="leg"))
    o = join(ps, "F1C_门厅大花桌")
    kit.tag(o, room=room, label_zh="门厅大理石花桌", clickable=True, collide=True)
    zt = F + 0.775
    b = mark()
    zm = urn(x, y, zt, room, "F1C_门厅大花瓶", 1.15)
    bouquet(x, y, zm, 0.50, 0.55, 62, 46, room, seed=3, scale=1.12)
    grab(b, room, "大花瓶")
    for i, (dx, dy) in enumerate(((0.36, -0.2), (-0.28, -0.34))):
        cs = kit.lathe([(0, 0), (0.05, 0), (0.04, 0.015), (0.012, 0.04), (0.01, 0.17), (0.028, 0.19), (0.01, 0.2), (0.011, 0.29), (0, 0.30)], 14, (x + dx, y + dy, zt), None, G, "F1C_花桌烛台")
        tag(cs, room)


def coat(cx, y_back, z_top, length, width, m, room, label, seed=0, hood=False, buttons=True):
    """挂着的外套：肩窄下摆宽、有竖褶；前片朝 -Y。"""
    g = random.Random(seed)
    ph = g.uniform(0, 6)
    depth = 0.15 if width > 0.34 else 0.12

    def body(u, v):
        a = u * 2 * math.pi
        zz = z_top - 0.03 - v * length
        wv = width * (0.34 + 0.66 * min(1.0, (v / 0.16)) ** 0.55) * (1.0 - 0.06 * math.sin(math.pi * min(v / 0.7, 1)) + 0.10 * v * v)
        dp = depth * (0.35 + 0.65 * min(1.0, v / 0.2)) * (1 + 0.12 * v)
        fold = 1 + (0.02 + 0.13 * v) * math.sin(a * 7 + ph + v * 2.0) + 0.05 * v * math.sin(a * 13 + ph * 2)
        ca, sa = math.cos(a), math.sin(a)
        x = math.copysign(abs(ca) ** 0.7, ca) * wv / 2 * fold
        y = math.copysign(abs(sa) ** 0.8, sa) * dp / 2 * fold
        if abs(u - 0.75) < 0.02:
            y += 0.018
        return (cx + x, y_back - depth / 2 - 0.015 + y, zz)
    b = grid_surface("body", body, 40, 9, m, (1, 1))
    ps = [b]
    for sg in (-1, 1):
        def sleeve(u, v, sg=sg):
            a = u * 2 * math.pi
            zz = z_top - 0.07 - v * length * 0.62
            xx = cx + sg * (width * 0.40 + 0.035 * math.sin(v * 2.6))
            rr = 0.052 * (1 - 0.28 * v) * (1 + 0.14 * math.sin(a * 3 + v * 9 + ph))
            return (xx + rr * math.cos(a), y_back - depth * 0.62 - 0.02 * v + rr * 0.8 * math.sin(a), zz)
        ps.append(grid_surface("sleeve", sleeve, 10, 6, m))
        col = [(cx, y_back - depth - 0.02, z_top - 0.13), (cx + sg * width * 0.20, y_back - depth - 0.015, z_top - 0.02),
               (cx + sg * width * 0.10, y_back - depth * 0.7, z_top + 0.015), (cx + sg * 0.015, y_back - depth - 0.012, z_top - 0.03)]
        ps.append(obj("collar", col, [(0, 1, 2, 3) if sg > 0 else (3, 2, 1, 0)], m, smooth=False))
    if hood:
        def hd(u, v):
            a = -math.pi * 0.08 + u * math.pi * 1.16
            t = v * math.pi / 2
            return (cx + 0.11 * math.cos(a) * math.cos(t * 0.8), y_back - 0.04 - 0.09 * math.sin(a) * math.cos(t), z_top - 0.01 + 0.17 * math.sin(t) - 0.05 * u * 0)
        ps.append(grid_surface("hood", hd, 10, 5, m))
    o = join(ps, "F1C_" + label)
    kit.tag(o, room=room, label_zh=label, float_ok=True, role="wall_mounted", clickable=True)
    if buttons:
        bm_ = T["金"] if not hood else painted("#2F62B8", 0.25, "F1C_蓝扣子")
        for k in range(4):
            bt = kit.cylinder(0.016, 0.012, (cx + 0.02, y_back - depth - 0.012, z_top - 0.2 - k * length * 0.15), (90, 0, 0), bm_, "F1C_扣子", segments=10)
            tag(bt, room)


def hall_stand(x, y_back, room):
    """胡桃木衣帽架 2.3 m 宽：背板、镜子、挂钩、长凳；挂一家人的外套和小雨衣。"""
    W_ = mat.get("胡桃木_深")
    w = 2.25
    ps = [kit.beveled_box((w, 0.04, 2.05), (x, y_back - 0.02, F + 0.05), None, W_, "a", anchor="bottom", width=0.008)]
    for dx in (-w / 2 + 0.04, w / 2 - 0.04):
        ps.append(kit.beveled_box((0.08, 0.44, 0.72), (x + dx, y_back - 0.22, F), None, W_, "s", anchor="bottom", width=0.015))
        ps.append(kit.beveled_box((0.09, 0.09, 2.1), (x + dx, y_back - 0.045, F), None, W_, "p", anchor="bottom", width=0.012))
        ps.append(kit.lathe([(0, 0), (0.05, 0), (0.03, 0.03), (0.055, 0.08), (0, 0.15)], 12, (x + dx, y_back - 0.045, F + 2.1), None, W_, "f"))
    ps.append(kit.beveled_box((w + 0.08, 0.11, 0.09), (x, y_back - 0.055, F + 2.08), None, W_, "cr", anchor="bottom", width=0.025))
    ps.append(kit.beveled_box((w - 0.14, 0.42, 0.06), (x, y_back - 0.23, F + 0.40), None, W_, "seat", anchor="bottom", width=0.012))
    ps.append(kit.beveled_box((w - 0.14, 0.36, 0.035), (x, y_back - 0.2, F + 0.07), None, W_, "shelf", anchor="bottom", width=0.006))
    ps.append(kit.beveled_box((w - 0.16, 0.035, 0.13), (x, y_back - 0.055, F + 1.62), None, W_, "rail", anchor="bottom", width=0.01))
    o = join(ps, "F1C_衣帽架")
    kit.tag(o, room=room, label_zh="衣帽架", clickable=True, collide=True)
    for i in range(7):
        hx = x - w / 2 + 0.24 + i * (w - 0.48) / 6
        hk = kit.sweep([(hx, y_back - 0.075, F + 1.70), (hx, y_back - 0.14, F + 1.68), (hx, y_back - 0.165, F + 1.71)],
                       [(0.008 * math.cos(q), 0.008 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]], mat=T["黄铜"], name="F1C_衣帽架钩")
        tag(hk, room, role="wall_mounted")
    cu = cushion("F1C_衣帽架坐垫", w - 0.22, 0.38, 0.09, T["丝绒绿"], (x, y_back - 0.235, F + 0.455), r=0.04, bulge=0.012)
    tag(cu, room)
    yb = y_back - 0.07
    sp = [x - w / 2 + 0.24 + i * (w - 0.48) / 6 for i in range(7)]
    coat(sp[0] + 0.03, yb, F + 1.72, 1.14, 0.46, T["藏青呢"], room, "爸爸的大衣", 1)
    coat(sp[1] + 0.05, yb - 0.03, F + 1.70, 1.04, 0.42, T["驼呢"], room, "妈妈的风衣", 2)
    coat(sp[2] + 0.04, yb, F + 1.70, 0.92, 0.42, T["灰呢"], room, "爷爷的外套", 3)
    coat(sp[3] + 0.02, yb - 0.02, F + 1.69, 0.90, 0.40, T["紫呢"], room, "奶奶的开衫", 4)
    coat(sp[4], yb, F + 1.68, 0.86, 0.40, T["墨绿呢"], room, "外公的外套", 5)
    coat(sp[5] + 0.01, yb - 0.035, F + 1.30, 0.60, 0.33, T["粉呢"], room, "妹妹的小外套", 6)
    coat(sp[6] - 0.02, yb - 0.10, F + 1.38, 0.68, 0.37, T["雨衣黄"], room, "孩子的小雨衣", 7, hood=True)
    hk = kit.cylinder(0.008, 0.12, (sp[6] - 0.02, y_back - 0.04, F + 1.38), (90, 0, 0), T["黄铜"], "F1C_衣帽架矮钩", segments=8)
    tag(hk, room, role="wall_mounted")
    hk = kit.cylinder(0.008, 0.12, (sp[5] + 0.01, y_back - 0.04, F + 1.30), (90, 0, 0), T["黄铜"], "F1C_衣帽架矮钩", segments=8)
    tag(hk, room, role="wall_mounted")
    # 凳下：小黄雨靴、大人的靴子和鞋
    for bx, hh, rr, mm, lab in ((x + 0.66, 0.22, 0.048, T["雨靴黄"], "小雨靴"), (x + 0.80, 0.22, 0.048, T["雨靴黄"], "小雨靴"),
                                (x - 0.55, 0.27, 0.058, mat.get("皮革_棕"), "靴子"), (x - 0.38, 0.27, 0.058, mat.get("皮革_棕"), "靴子")):
        sh = kit.lathe([(0, 0.04), (rr, 0.04), (rr * 0.82, hh * 0.45), (rr * 1.02, hh), (rr * 0.86, hh), (rr * 0.7, hh * 0.9)], 14, (bx, y_back - 0.19, F + 0.105), None, mm, "F1C_靴筒")
        tag(sh, room, lab)
        ft = cushion("F1C_靴脚", rr * 1.9, rr * 3.4, rr * 1.35, mm, (bx, y_back - 0.19 - rr * 0.85, F + 0.105), r=rr * 0.8, n=3)
        tag(ft, room, lab)
    # 帽子
    for hx, hz, mm in ((x - 0.7, F + 2.17, T["驼呢"]), (x + 0.55, F + 2.17, T["红呢"])):
        ht = kit.lathe([(0, 0), (0.17, 0), (0.165, 0.012), (0.09, 0.022), (0.085, 0.09), (0.06, 0.12), (0, 0.13)], 20, (hx, y_back - 0.12, hz), None, mm, "F1C_帽子")
        tag(ht, room, "帽子")


def umbrella_stand(x, y, room):
    ps = kit.lathe([(0, 0), (0.15, 0), (0.15, 0.03), (0.12, 0.05), (0.125, 0.5), (0.15, 0.55), (0.135, 0.55), (0.11, 0.5), (0.105, 0.06), (0, 0.06)], 36, (x, y, F), None, T["黄铜"], "F1C_伞桶")
    kit.tag(ps, room=room, label_zh="伞桶", clickable=True, collide=True)
    circ = [(0.011 * math.cos(q), 0.011 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]]
    for i, (dx, dy, mm, ln) in enumerate(((-0.045, 0.02, T["红呢"], 0.86), (0.05, -0.02, T["藏青呢"], 0.9), (0.0, 0.055, T["雨衣黄"], 0.66))):
        tip = Vector((x + dx * 0.3, y + dy * 0.3, F + 0.08))
        top = Vector((x + dx * 1.7, y + dy * 1.7, F + 0.08 + ln))
        d = top - tip

        def can(u, v, tip=tip, d=d):
            a = u * 2 * math.pi
            rr = 0.005 + 0.052 * math.sin(math.pi * min(v * 0.9, 1)) ** 0.8 * (1 + 0.28 * abs(math.sin(a * 4)))
            p = tip + d * (v * 0.82)
            return (p.x + rr * math.cos(a), p.y + rr * math.sin(a), p.z)
        tag(grid_surface("F1C_雨伞", can, 16, 5, mm), room, "雨伞")
        hdl = kit.sweep([tuple(tip + d * 0.82), tuple(top), tuple(top + Vector((0.03, 0, 0.05))), tuple(top + Vector((0.085, 0, 0.03)))], circ, mat=mat.get("胡桃木_深"), name="F1C_伞柄")
        tag(hdl, room)


def wall_frames(x0, x1, y_face, ny, z0, z1, room, m, name, depth=0.022, sw=0.05):
    """墙面镶板线框（沿 X 走的墙）。"""
    y = y_face + ny * depth / 2
    boxes = [((x0 + x1) / 2, y, z0 + sw / 2, x1 - x0, depth, sw, 0), ((x0 + x1) / 2, y, z1 - sw / 2, x1 - x0, depth, sw, 0),
             (x0 + sw / 2, y, (z0 + z1) / 2, sw, depth, z1 - z0, 0), (x1 - sw / 2, y, (z0 + z1) / 2, sw, depth, z1 - z0, 0)]
    o = H.cuboids(name, boxes, m)
    tag(o, room, role="trim")
    return o


def painting(x, y_face, ny, zc, w, h, cell, room, label="油画"):
    """金框 + 自画风景。ny = 画面朝向（+1 朝北，-1 朝南）。cell 0..3。"""
    boxes = []
    fw = 0.075
    y = y_face + ny * 0.025
    for bx, bz, sx, sz in ((x, zc + h / 2 + fw / 2, w + 2 * fw, fw), (x, zc - h / 2 - fw / 2, w + 2 * fw, fw), (x - w / 2 - fw / 2, zc, fw, h), (x + w / 2 + fw / 2, zc, fw, h)):
        boxes.append(kit.beveled_box((sx, 0.05, sz), (bx, y, bz), None, T["金"], "f", width=0.018, segments=1))
    for bx, bz, sx, sz in ((x, zc + h / 2 - 0.008, w, 0.016), (x, zc - h / 2 + 0.008, w, 0.016), (x - w / 2 + 0.008, zc, 0.016, h), (x + w / 2 - 0.008, zc, 0.016, h)):
        boxes.append(kit.beveled_box((sx, 0.04, sz), (bx, y_face + ny * 0.028, bz), None, T["金"], "g", width=0.005))
    fr = join(boxes, "F1C_画框_自画")
    kit.tag(fr, room=room, role="wall_mounted", float_ok=True, label_zh=label)
    u0, v0 = (cell % 2) * 0.5, (1 - cell // 2) * 0.5
    ys = y_face + ny * 0.018
    a, b = (x - w / 2, x + w / 2) if ny < 0 else (x + w / 2, x - w / 2)
    verts = [(a, ys, zc - h / 2), (b, ys, zc - h / 2), (b, ys, zc + h / 2), (a, ys, zc + h / 2)]
    cv = obj("F1C_画布", verts, [(0, 1, 2, 3)], T["油画"], [[(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)]], smooth=False)
    tag(cv, room, role="wall_mounted")


def painting_x(x_face, y, nx, zc, w, h, cell, room, label="油画"):
    """挂在沿 Y 走的墙上的金框风景。nx = 画面朝向（-1 朝西）。"""
    fw = 0.075
    boxes = []
    for by, bz, sy, sz in ((y, zc + h / 2 + fw / 2, w + 2 * fw, fw), (y, zc - h / 2 - fw / 2, w + 2 * fw, fw),
                           (y - w / 2 - fw / 2, zc, fw, h), (y + w / 2 + fw / 2, zc, fw, h)):
        boxes.append(kit.beveled_box((0.05, sy, sz), (x_face + nx * 0.025, by, bz), None, T["金"], "f", width=0.018, segments=1))
    fr = join(boxes, "F1C_画框_自画")
    kit.tag(fr, room=room, role="wall_mounted", float_ok=True, label_zh=label)
    u0, v0 = (cell % 2) * 0.5, (1 - cell // 2) * 0.5
    xs = x_face + nx * 0.018
    a, b = (y + w / 2, y - w / 2) if nx < 0 else (y - w / 2, y + w / 2)
    verts = [(xs, a, zc - h / 2), (xs, b, zc - h / 2), (xs, b, zc + h / 2), (xs, a, zc + h / 2)]
    cv = obj("F1C_画布", verts, [(0, 1, 2, 3)], T["油画"], [[(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)]], smooth=False)
    tag(cv, room, role="wall_mounted")


# ================================================================ 软包家具
def upholstered(x, y, rot, L, D, fab, label, room, back_h=0.95, arm=True, wing=False, dent_seat=0):
    """路易十六式软包：白漆腿和坐框、鼓起的坐垫和靠垫（带压痕）、扶手卷。前面朝本地 -Y。"""
    tr = H.TR(x, y, rot)
    W_ = T["白框"]
    ps = [H.louis_legs(x, y, rot, L, D, 0.27, "legs", n_mid=L > 1.4)]
    p = tr(0, 0)
    ps.append(kit.beveled_box((L, D, 0.11), (p[0], p[1], F + 0.26), rot, W_, "rail", anchor="bottom", width=0.02))
    yb = D / 2 - 0.05
    seats = 3 if L > 1.7 else (2 if L > 1.2 else 1)
    inner = L - (0.2 if arm else 0.06)
    sw = inner / seats
    for i in range(seats):
        lx = -inner / 2 + sw * (i + 0.5)
        p = tr(lx, -0.04)
        dent = (0.02, -0.02, 0.16, 0.035) if i == dent_seat else (0.0, 0.0, 0.2, 0.012)
        cs_ = cushion("F1C_%s_坐垫" % label, sw - 0.008, D - 0.12, 0.15, fab, (p[0], p[1], F + 0.355), (0, 0, rot), r=0.05, bulge=0.022, dent=dent, n=5)
        prop([cs_], room=room, label_zh=label + "的坐垫", x_sit=True, x_bounce=True, collide=True, float_ok=True)
        p = tr(lx, yb - 0.02)
        cb_ = cushion("F1C_%s_靠垫" % label, sw - 0.012, back_h - 0.47, 0.14, fab, (p[0], p[1], F + 0.69 + (back_h - 0.95) / 2), (80, 0, rot),
                      r=0.055, bulge=0.03, n=4)
        cb_.location.z = F + 0.48 + (back_h - 0.47) / 2 - 0.07
        prop([cb_], room=room, label_zh=label + "的靠垫", collide=True, float_ok=True)
    p = tr(0, yb)
    ps.append(kit.beveled_box((L - 0.06, 0.06, back_h - 0.40), (p[0], p[1], F + 0.36), rot, fab, "backboard", anchor="bottom", width=0.025, segments=3))
    circ = [(0.026 * math.cos(q), 0.026 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    hx = L / 2 - 0.03
    path = [(-hx, yb, F + 0.36), (-hx, yb, F + back_h - 0.12), (-hx + 0.12, yb, F + back_h), (hx - 0.12, yb, F + back_h), (hx, yb, F + back_h - 0.12), (hx, yb, F + 0.36)]
    if L > 1.2:
        path = path[:3] + [(-0.3, yb, F + back_h + 0.07), (0, yb, F + back_h + 0.11), (0.3, yb, F + back_h + 0.07)] + path[3:]
    ps.append(kit.sweep([(*tr(px, py), pz) for (px, py, pz) in path], circ, mat=W_, name="frame"))
    crest = tr(0, yb - 0.005)
    ps.append(kit.lathe([(0, -0.03), (0.035, -0.01), (0.04, 0.01), (0.02, 0.035), (0, 0.045)], 12, (crest[0], crest[1], F + back_h + (0.12 if L > 1.2 else 0.03)), None, T["金"], "crest"))
    if arm:
        for sx in (-1, 1):
            ax = sx * (L / 2 - 0.055)
            p = tr(ax, -0.03)
            ps.append(cushion("armside", 0.09, D - 0.16, 0.24, fab, (p[0], p[1], F + 0.355), (0, 0, rot), r=0.035, n=4))
            p = tr(ax, -0.03)
            ps.append(cushion("armpad", 0.12, D - 0.2, 0.08, fab, (p[0], p[1], F + 0.58), (0, 0, rot), r=0.04, bulge=0.01, n=4))
            pf, pb = tr(ax, -D / 2 + 0.06), tr(ax, yb)
            ps.append(kit.sweep([(pf[0], pf[1], F + 0.34), (pf[0], pf[1], F + 0.58), (*tr(ax, -D / 2 + 0.11), F + 0.60), (pb[0], pb[1], F + 0.60)], circ, mat=W_, name="armrail"))
    if wing:
        for sx in (-1, 1):
            p = tr(sx * (L / 2 - 0.07), yb - 0.14)
            ps.append(cushion("wing", 0.09, 0.28, back_h - 0.66, fab, (p[0], p[1], F + 0.64), (0, 0, rot), r=0.04, n=4))
    o = join(ps, "F1C_%s" % label)
    kit.tag(o, room=room, label_zh=label, clickable=True, collide=True)
    return o


def pillow(x, y, z, rot, size, m, room, tilt=-16, roll=0.0):
    o = cushion("F1C_抱枕", size, size, 0.15, m, (0, 0, 0), r=0.02, pinch=0.9, n=5)
    me = o.data
    for v in me.vertices:
        v.co.z -= 0.075
    o.rotation_euler = (math.radians(90 + tilt), math.radians(roll), math.radians(rot))
    o.location = (x, y, z + size / 2)
    return prop([o], room=room, label_zh="抱枕", x_grab=True, float_ok=True)


def throw_on(tr, rot, ax, D, arm_top, m, room, seed=0):
    """搭在扶手上、垂下来的针织毯：F1C_搭毯（扶手上和坐垫上）+ F1C_搭毯垂边（外侧垂下，带流苏）。ax = 扶手本地 x。"""
    g = random.Random(seed)
    sg = 1 if ax > 0 else -1
    prof = [(-0.30, F + 0.552), (-0.135, F + 0.562), (-0.092, F + 0.685), (-0.05, arm_top + 0.032), (0.055, arm_top + 0.03), (0.092, arm_top - 0.012), (0.10, arm_top - 0.12)]

    def mk(pts, name, wid):
        segs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        tot = sum(segs)

        def fn(u, v):
            d = u * tot
            for i, s in enumerate(segs):
                if d <= s or i == len(segs) - 1:
                    k = min(1.0, d / s)
                    a, b = pts[i], pts[i + 1]
                    break
                d -= s
            lx = ax + sg * (a[0] + (b[0] - a[0]) * k)
            z = a[1] + (b[1] - a[1]) * k
            ly = -0.13 + (v - 0.5) * wid * (1 + 0.10 * u) + 0.025 * math.sin(u * 7 + v * 3 + seed)
            z += 0.006 * math.sin(v * 19 + u * 5 + seed) * (0.4 + u) + 0.003 * math.sin(v * 41)
            lx += sg * 0.008 * abs(math.sin(v * 23 + seed)) * u
            p = tr(lx, ly)
            return (p[0], p[1], z)
        return grid_surface(name, fn, 12, 10, m, thick=0.012)
    a = mk(prof, "F1C_搭毯", 0.46)
    b = mk([prof[-1], (0.106, arm_top - 0.25), (0.108, arm_top - 0.36), (0.11, max(F + 0.07, arm_top - 0.45))], "F1C_搭毯垂边", 0.50)
    for o in (a, b):
        kit.tag(o, room=room, label_zh="搭毯", float_ok=True)
    zf = max(F + 0.07, arm_top - 0.45)
    fr = []
    for i in range(16):
        ly = -0.13 - 0.25 + i * 0.5 / 15
        p = tr(ax + sg * 0.11, ly)
        fr.append((p[0], p[1], zf - 0.03, 0.009, 0.009, 0.075 + g.uniform(-0.012, 0.012), rot))
    f = H.cuboids("F1C_搭毯流苏", fr, m)
    tag(f, room)


def rug(cx, cy, w, h, room, label, yaw=0.0):
    """花纹地毯：1.2 cm 厚、边缘压平收口，短边带流苏。UV 直接铺满一张图。"""
    z = F + 0.012
    e = 0.03
    xs = [-w / 2, -w / 2 + e, w / 2 - e, w / 2]
    ys = [-h / 2, -h / 2 + e, h / 2 - e, h / 2]
    verts, faces, uvs = [], [], []
    for j, yy in enumerate(ys):
        for i, xx in enumerate(xs):
            zz = z if (0 < i < 3 and 0 < j < 3) else F + 0.002
            verts.append((xx, yy, zz))
    for j in range(3):
        for i in range(3):
            q = (j * 4 + i, j * 4 + i + 1, (j + 1) * 4 + i + 1, (j + 1) * 4 + i)
            faces.append(q)
            uvs.append([((verts[v][0] + w / 2) / w, (verts[v][1] + h / 2) / h) for v in q])
    o = obj("F1C_地毯", verts, faces, T["地毯"], uvs, smooth=False, loc=(cx, cy, 0), yaw=yaw)
    kit.tag(o, room=room, label_zh=label, float_ok=True)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    fr = []
    for sg in (-1, 1):
        n = int(h / 0.06)
        for i in range(n):
            lx, ly = sg * (w / 2 + 0.035), -h / 2 + 0.02 + i * (h - 0.04) / (n - 1)
            fr.append((cx + lx * c - ly * s, cy + lx * s + ly * c, F + 0.004, 0.07, 0.02, 0.005, yaw))
    f = H.cuboids("F1C_地毯流苏", fr, T["针织奶"])
    tag(f, room)


# ================================================================ 茶几上的东西
def ico(name, r, loc, m, sub=1):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    vs = [tuple(v.co) for v in bm.verts]
    idx = {v: i for i, v in enumerate(bm.verts)}
    fs = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    o = obj(name, vs, fs, m, box_uv(vs, fs))
    o.location = loc
    return o


def chinese_checkers(x, y, z, room):
    R = 0.25
    seg = 48
    verts = [(0, 0, 0.022)] + [(R * math.cos(2 * math.pi * i / seg), R * math.sin(2 * math.pi * i / seg), 0.022) for i in range(seg)]
    faces = [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
    uvs = [[(verts[v][0] / (2 * R) + 0.5, verts[v][1] / (2 * R) + 0.5) for v in f] for f in faces]
    top = obj("F1C_跳棋盘面", verts, faces, T["跳棋盘"], uvs, smooth=False, loc=(x, y, z))
    tag(top, room, "跳棋（下到一半）")
    rim = kit.lathe([(0, 0), (R + 0.012, 0), (R + 0.016, 0.012), (R + 0.004, 0.024), (R - 0.001, 0.021)], seg, (x, y, z), None, mat.get("胡桃木_深"), "F1C_跳棋盘边")
    kit.tag(rim, room=room, label_zh="跳棋", float_ok=True, clickable=True)
    cols = [painted("#C0302C", 0.08, "F1C_弹珠红", coat=0.8), painted("#2468B8", 0.08, "F1C_弹珠蓝", coat=0.8), painted("#2E8A50", 0.08, "F1C_弹珠绿", coat=0.8),
            painted("#E8B020", 0.08, "F1C_弹珠黄", coat=0.8)]
    u = R * 0.94 * 0.5774 / 4
    h = u * math.sqrt(3) / 2 * 2
    src = [ico("F1C_弹珠源%d" % i, u * 0.40, (0, 0, -50), c, 1) for i, c in enumerate(cols)]

    def lattice(q, r):
        return (u * 1.02 * (q + r / 2) * 1.0, u * 1.02 * r * math.sqrt(3) / 2)
    home = [(0, -8), (1, -8 + 0), (-1, -7), (0, -7), (1, -7), (-1, -6), (1, -6), (2, -6), (-2, -5), (0, -5)]
    g = random.Random(12)
    moved = [(0, -3), (1, -2), (-1, -1), (2, 0), (-2, 2), (1, 1), (0, 2), (3, -3), (-3, 3), (1, -4)]
    for ci, ang in enumerate((0, math.pi, 2 * math.pi / 3, -math.pi / 3)):
        cells = [(q, r) for q, r in home[:7]]
        pts = [lattice(q, r) for q, r in cells] + [lattice(*moved[(ci * 3 + k) % len(moved)]) for k in range(3)]
        for k, (px, py) in enumerate(pts):
            if k < 7:
                px, py = px * math.cos(ang) - py * math.sin(ang), px * math.sin(ang) + py * math.cos(ang)
            else:
                px, py = px + g.uniform(-0.002, 0.002) + ci * u * 0.5 - u, py
            o = kit.dup(src[ci], (x + px, y + py, z + 0.022 + u * 0.36))
            tag(o, room)
    for o in src:
        bpy.data.objects.remove(o, do_unlink=True)
    for i in range(3):
        o = ico("F1C_弹珠", u * 0.40, (x + R + 0.05 + i * 0.035, y - 0.1 + i * 0.05, z + u * 0.4), cols[i], 1)
        tag(o, room)


def open_book(x, y, z, yaw, room):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    w, d = 0.17, 0.24
    cov = kit.box((w * 2 + 0.02, d + 0.016, 0.008), (x, y, z + 0.004), yaw, mat.get("皮革_棕"), "F1C_翻开的书皮")
    tag(cov, room, "翻开的故事书")
    for sg in (-1, 1):
        def pg(u, v, sg=sg):
            lx = sg * u * w
            zz = z + 0.01 + 0.026 * math.sin(math.pi * min(u * 1.1, 1)) ** 0.7 * (1 - 0.3 * u) + 0.004 * u
            ly = (v - 0.5) * d
            return (x + lx * c - ly * s, y + lx * s + ly * c, zz)
        verts, faces, uvs = [], [], []
        n = 7
        for i in range(n + 1):
            for j in range(2):
                verts.append(pg(i / n, j))
        for i in range(n):
            a = i * 2
            q = (a, a + 2, a + 3, a + 1) if sg > 0 else (a + 1, a + 3, a + 2, a)
            faces.append(q)
            uu = lambda i_: 0.5 + sg * 0.5 * i_ / n
            uq = [(uu(i), 0), (uu(i + 1), 0), (uu(i + 1), 1), (uu(i), 1)] if sg > 0 else [(uu(i), 1), (uu(i + 1), 1), (uu(i + 1), 0), (uu(i), 0)]
            uvs.append(uq)
        tag(obj("F1C_翻开的书页", verts, faces, T["书页"], uvs), room, "翻开的故事书")


def cookie(x, y, z, r, room, bite=False, seed=0, tilt=(0, 0)):
    g = random.Random(seed)
    n = 14
    rs = [r * g.uniform(0.9, 1.08) for _ in range(n)]
    if bite:
        rs[0], rs[1], rs[n - 1] = r * 0.45, r * 0.6, r * 0.62
    rings = [(1.0, 0.0), (0.98, 0.009), (0.7, 0.015), (0.0, 0.017)]
    verts, faces = [], []
    for k, (f, h) in enumerate(rings[:-1]):
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((rs[i] * f * math.cos(a), rs[i] * f * math.sin(a), h + g.uniform(-0.001, 0.0015)))
    verts.append((0, 0, rings[-1][1]))
    for k in range(2):
        for i in range(n):
            a = k * n
            faces.append((a + i, a + (i + 1) % n, a + n + (i + 1) % n, a + n + i))
    for i in range(n):
        faces.append((2 * n + i, 2 * n + (i + 1) % n, 3 * n))
    uvs = [[(verts[v][0] / (2.4 * r) + 0.5 + seed * 0.13, verts[v][1] / (2.4 * r) + 0.5) for v in f] for f in faces]
    o = obj("F1C_曲奇", verts, faces, T["曲奇"], uvs, loc=(x, y, z))
    o.rotation_euler = (tilt[0], tilt[1], g.uniform(0, 6))
    tag(o, room, "曲奇")


def cookie_plate(x, y, z, room):
    pl = kit.lathe([(0, 0), (0.09, 0), (0.15, 0.018), (0.155, 0.024), (0.145, 0.024), (0.088, 0.009), (0, 0.008)], 28, (x, y, z), None, T["瓷"], "F1C_曲奇盘")
    kit.tag(pl, room=room, label_zh="一盘曲奇", float_ok=True, clickable=True)
    rim = kit.lathe([(0.148, 0.022), (0.156, 0.0255), (0.146, 0.027)], 28, (x, y, z), None, T["金"], "F1C_曲奇盘金边")
    tag(rim, room)
    for i, (dx, dy, dz) in enumerate(((0.07, 0.01, 0), (-0.03, 0.065, 0), (-0.065, -0.035, 0), (0.025, -0.072, 0), (0.005, 0.0, 0.017), (-0.012, 0.012, 0.033))):
        cookie(x + dx, y + dy, z + 0.009 + dz, 0.043, room, seed=i, tilt=(0.05 * (i % 3 - 1), 0.04))
    cookie(x + 0.21, y + 0.06, z + 0.002, 0.043, room, bite=True, seed=9)


def teacup(x, y, z, room):
    sc_ = kit.lathe([(0, 0), (0.04, 0), (0.068, 0.008), (0.06, 0.009), (0.038, 0.004), (0, 0.004)], 24, (x, y, z), None, T["瓷"], "F1C_茶碟")
    cp = kit.lathe([(0, 0), (0.022, 0), (0.034, 0.012), (0.042, 0.055), (0.038, 0.055), (0.03, 0.012), (0, 0.01)], 24, (x, y, z + 0.004), None, T["瓷"], "F1C_茶杯")
    hd = kit.sweep([(x + 0.04, y, z + 0.048), (x + 0.062, y, z + 0.045), (x + 0.058, y, z + 0.022), (x + 0.036, y, z + 0.018)],
                   [(0.0045 * math.cos(q), 0.0045 * math.sin(q)) for q in [k * math.pi / 3 for k in range(6)]], mat=T["瓷"], name="F1C_茶杯把")
    tea = kit.cylinder(0.037, 0.002, (x, y, z + 0.047), None, painted("#8A4A1C", 0.05, "F1C_茶水"), "F1C_茶水", segments=16)
    for o in (sc_, cp, hd, tea):
        tag(o, room)


# ================================================================ 壁炉
def fire_screen(xc, y_front, y_wall, room, half=1.12, h=0.78):
    """护栏网：黄铜框 + 竖杆（净距 ≤0.05）U 形围住炉床；离火 ≥0.6 m。"""
    G = T["黄铜"]
    boxes = []
    segs = [((xc - half, y_front), (xc + half, y_front)), ((xc - half, y_wall), (xc - half, y_front)), ((xc + half, y_wall), (xc + half, y_front))]
    for (ax, ay), (bx, by) in segs:
        L = math.hypot(bx - ax, by - ay)
        yaw = math.degrees(math.atan2(by - ay, bx - ax))
        mx, my = (ax + bx) / 2, (ay + by) / 2
        boxes.append((mx, my, F + h - 0.02, L, 0.035, 0.035, yaw))
        boxes.append((mx, my, F + 0.07, L, 0.022, 0.022, yaw))
        n = int(L / 0.052)
        for i in range(1, n):
            t = i / n
            boxes.append((ax + (bx - ax) * t, ay + (by - ay) * t, F + 0.07 + (h - 0.09) / 2, 0.007, 0.007, h - 0.09, yaw))
    for px, py in ((xc - half, y_front), (xc + half, y_front), (xc - half, y_wall), (xc + half, y_wall), (xc, y_front)):
        boxes.append((px, py, F + h / 2, 0.035, 0.035, h, 0))
        boxes.append((px, py, F + h + 0.018, 0.05, 0.05, 0.036, 45))
    o = H.cuboids("F1C_壁炉护栏网", boxes, G)
    kit.tag(o, room=room, label_zh="壁炉护栏网", clickable=True, collide=True)


def fire(xc, ys, room):
    """柴火：两根横木 + 一根斜木、红炭、交叉火苗片（自发光带透明）。名字沿用 F1C_电壁炉火苗 ×5、F1C_电壁炉火床。"""
    for i, (dx, dy, dz, rz, ry, ln) in enumerate(((0.0, 0.13, 0.11, 6, 90, 0.66), (0.02, 0.23, 0.11, -9, 90, 0.6), (-0.03, 0.18, 0.19, 24, 84, 0.52))):
        c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
        lg = kit.cylinder(0.055 - i * 0.006, ln, (xc + dx - c * ln / 2, ys + dy - s * ln / 2, F + dz), (0, ry, rz), T["木柴"], "F1C_炉中木柴", segments=10)
        tag(lg, room)
    ember = painted("#3A1A0C", 0.9, "F1C_炭")
    g = random.Random(6)
    glow = kit.box((0.82, 0.16, 0.025), (xc, ys + 0.18, F + 0.04), None, H.FIRE, "F1C_电壁炉火床", anchor="bottom")
    kit.tag(glow, room=room, role="light")
    for i in range(22):
        e = ico("F1C_炭块", g.uniform(0.022, 0.036), (xc + g.uniform(-0.42, 0.42), ys + g.uniform(0.08, 0.29), F + 0.075), ember, 1)
        tag(e, room)
    for i, (dx, hh, ww, yaw) in enumerate(((-0.24, 0.34, 0.26, 12), (-0.10, 0.48, 0.30, -16), (0.03, 0.56, 0.34, 4), (0.17, 0.43, 0.28, 20), (0.29, 0.30, 0.22, -10))):
        vs, fs, uvs = [], [], []
        for k, a in enumerate((yaw, yaw + 70)):
            c, s = math.cos(math.radians(a)) * ww / 2, math.sin(math.radians(a)) * ww / 2 * 0.45
            b = len(vs)
            vs += [(-c, -s, 0), (c, s, 0), (c, s, hh), (-c, -s, hh)]
            fs.append((b, b + 1, b + 2, b + 3))
            uvs.append([(0, 0), (1, 0), (1, 1), (0, 1)])
        o = obj("F1C_电壁炉火苗", vs, fs, T["火"], uvs, smooth=False, loc=(xc + dx, ys + 0.17, F + 0.1))
        kit.tag(o, room=room, role="light")
    # 铁艺炉架
    boxes = []
    for sx in (-0.45, 0.45):
        boxes.append((xc + sx, ys + 0.29, F + 0.17, 0.03, 0.03, 0.26, 0))
        boxes.append((xc + sx, ys + 0.19, F + 0.07, 0.025, 0.22, 0.02, 0))
    o = H.cuboids("F1C_炉架", boxes, mat.get("铸铁_黑"))
    tag(o, room)


def log_basket(x, y, room):
    b = kit.lathe([(0, 0), (0.17, 0), (0.21, 0.24), (0.225, 0.26), (0.195, 0.26), (0.165, 0.03), (0, 0.03)], 24, (x, y, F), None, T["藤"], "F1C_木柴篮")
    kit.tag(b, room=room, label_zh="木柴篮", collide=True)
    g = random.Random(3)
    for i in range(7):
        a = i * 0.9
        lg = kit.cylinder(0.035, 0.34, (x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), F + 0.05), (g.uniform(-14, 14), g.uniform(-14, 14), 0), T["木柴"], "F1C_备用木柴", segments=8)
        tag(lg, room)


# ================================================================ 绿植和卫生间
def lemon_tree(x, y, room, s=1.0, seed=2):
    g = random.Random(seed)
    pot = kit.lathe([(0, 0), (0.17 * s, 0), (0.23 * s, 0.36 * s), (0.255 * s, 0.37 * s), (0.255 * s, 0.42 * s), (0.215 * s, 0.42 * s), (0.20 * s, 0.37 * s)], 48, (x, y, F), None, T["陶盆"], "F1C_柠檬树盆")
    kit.tag(pot, room=room, label_zh="盆栽柠檬树", collide=True, clickable=True)
    soil = kit.cylinder(0.21 * s, 0.02, (x, y, F + 0.36 * s), None, mat.get("泥土"), "F1C_盆土", segments=20)
    tag(soil, room)
    tr = kit.cylinder(0.028 * s, 0.9 * s, (x, y, F + 0.36 * s), None, T["木柴"], "F1C_树干", segments=10, r_top=0.018 * s)
    tag(tr, room)
    src = flower_sources()
    cz = F + 1.55 * s
    for i in range(190):
        t, p = g.uniform(0, 6.28), math.acos(g.uniform(-1, 1))
        rr = g.uniform(0.55, 1.0) ** 0.5
        px, py, pz = 0.40 * s * rr * math.sin(p) * math.cos(t), 0.40 * s * rr * math.sin(p) * math.sin(t), 0.46 * s * rr * math.cos(p)
        o = _place_dir(src["叶"], (x + px, y + py, cz + pz), (0, 0, 1), 1.0, 0, room)
        o.rotation_euler = (g.uniform(-0.6, 0.6), g.uniform(-0.5, 0.7), t + g.uniform(-0.8, 0.8))
        o.scale = (0.7 * s,) * 3
    lm = painted("#F4CF2A", 0.45, "F1C_柠檬黄")
    for i in range(11):
        t = i * 2.4
        pz = -0.25 + 0.05 * i
        rr = 0.36 * s * math.sqrt(max(0.1, 1 - (pz / 0.46) ** 2))
        o = ico("F1C_柠檬", 0.043 * s, (x + rr * math.cos(t), y + rr * math.sin(t), cz + pz * s), lm, 1)
        o.scale = (1.0, 1.0, 1.3)
        tag(o, room, "柠檬")


def towel_stack(x, y, z, room, yaw=0.0, n=4):
    for i in range(n):
        m = T["毛巾"] if i % 2 == 0 else T["毛巾蓝"]
        o = cushion("F1C_叠毛巾", 0.34 - i * 0.012, 0.24, 0.05, m, (x, y, z + i * 0.047), (0, 0, yaw + (i % 2) * 3), r=0.024, n=4)
        tag(o, room, "叠好的毛巾")


def kid_wc(x_toilet, y_toilet, room):
    """孩子用的马桶圈（挂在马桶旁小钩上的彩色小圈）和小矮凳（0.2 m）。"""
    seg = 24
    circ = [(0.022 * math.cos(q), 0.016 * math.sin(q)) for q in [k * math.pi / 4 for k in range(8)]]
    pts = [(x_toilet + 0.52 + 0.012, y_toilet + 0.0 + 0.125 * math.cos(2 * math.pi * i / seg), F + 0.62 + 0.15 * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    return pts, circ


def step_stool(x, y, room):
    W_ = mat.get("白橡木")
    ps = [kit.beveled_box((0.40, 0.28, 0.035), (x, y, F + 0.165), None, W_, "a", anchor="bottom", width=0.012)]
    for sx in (-0.16, 0.16):
        ps.append(kit.beveled_box((0.035, 0.26, 0.165), (x + sx, y, F), None, W_, "b", anchor="bottom", width=0.008))
    o = join(ps, "F1C_孩子矮凳")
    kit.tag(o, room=room, label_zh="孩子的小矮凳", clickable=True, collide=True)
    for dx, dy in ((-0.09, 0.0), (0.09, 0.0)):
        p = kit.cylinder(0.055, 0.006, (x + dx, y + dy, F + 0.199), None, painted("#5A9BD4", 0.4, "F1C_凳面蓝垫"), "F1C_凳面防滑点", segments=16)
        tag(p, room)


# ================================================================ 网页版：贴图降档、纯色料换纹理
def texturize_flat(coll):
    """还没有颜色图的不透明料（构件库的白漆等）换成带纹理的同色漆面。镜面、玻璃、水、发光件不动。"""
    done = {}
    n = 0
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for i, m in enumerate(o.data.materials):
            if m is None or o.get("asset"):
                continue
            if m.name in done:
                if done[m.name] is not None:
                    o.data.materials[i] = done[m.name]
                continue
            new = None
            b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
            if (b is not None and not b.inputs["Base Color"].is_linked and "镜" not in m.name and "玻璃" not in m.name
                    and "水" not in m.name and "纱" not in m.name and b.inputs["Transmission Weight"].default_value < 0.1
                    and b.inputs["Emission Strength"].default_value < 0.05):
                c = b.inputs["Base Color"].default_value
                met = b.inputs["Metallic"].default_value
                rough = b.inputs["Roughness"].default_value
                new = tm("F1C_纹_" + m.name, own("漆面_色.jpg"), (c[0] * 1.08, c[1] * 1.08, c[2] * 1.08), (0.9, 0.9),
                         rough, own("漆面_法.png"), 0.3, metallic=met)
                n += 1
            done[m.name] = new
            if new is not None:
                o.data.materials[i] = new
    kit.log("纯色料换纹理 %d 种" % n)


BIG2K = ("门厅地面_色", "herringbone_parquet_color")
MID1K = ("墙布", "地毯_色", "Marble012", "Marble017", "Travertine", "white_stucco", "oak_veneer", "walnut", "陶砖", "油画", "书脊", "门厅地面", "herringbone")


def shrink_textures(coll, factor=1.0):
    """网页版降贴图档：两张大面 2K，墙地石木 1K，其余 512；factor=0.5 给手机。"""
    seen, n = set(), 0
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if not m or not m.node_tree:
                continue
            for nd in m.node_tree.nodes:
                if nd.type != "TEX_IMAGE" or nd.image is None or nd.image.name in seen:
                    continue
                im = nd.image
                seen.add(im.name)
                key = os.path.basename(im.filepath or im.name)
                lim = 2048 if any(k in key for k in BIG2K) else 1024 if any(k in key for k in MID1K) else 512
                if o.get("asset"):
                    lim = 512
                lim = int(lim * factor)
                if not im.has_data:
                    im.pixels[0]
                w, h = im.size
                if max(w, h) > lim:
                    k = lim / max(w, h)
                    im.scale(max(4, int(w * k)), max(4, int(h * k)))
                    im.pack()
                    n += 1
    kit.log("贴图降档 %d 张（×%.1f）" % (n, factor))


def strip_maps(coll):
    """手机版：去掉法线和粗糙度图（计划 2.7 甲允许），只留颜色图。"""
    mats = {m for o in kit._objs(coll) if o.type == "MESH" for m in o.data.materials if m and m.node_tree}
    n = 0
    for m in mats:
        nt = m.node_tree
        for b in [x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"]:
            for key, dv in (("Normal", None), ("Roughness", 0.6)):
                if b.inputs[key].is_linked:
                    for lk in list(b.inputs[key].links):
                        nt.links.remove(lk)
                        n += 1
                    if dv is not None:
                        b.inputs[key].default_value = 0.18 if "门厅大理石" in m.name else dv
        for g in [x for x in nt.nodes if x.type == "GROUP"]:
            for lk in list(g.inputs[0].links) if g.inputs else []:
                nt.links.remove(lk)
    kit.log("手机版去掉法线/粗糙度连线 %d 处" % n)


def textured_share(coll):
    """(有颜色图的料数, 全部料数, 有颜色图的三角面积占比)。玻璃和水面不计。"""
    bpy.context.view_layer.update()
    have, tot, mats = 0.0, 0.0, {}
    cache = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        s = o.matrix_world.to_scale()
        k = (abs(s.x * s.y) * abs(s.y * s.z) * abs(s.x * s.z)) ** (1 / 3)
        key = o.data.name
        if key not in cache:
            acc = {}
            for p in o.data.polygons:
                acc[p.material_index] = acc.get(p.material_index, 0.0) + p.area
            cache[key] = acc
        for idx, a in cache[key].items():
            m = o.data.materials[idx] if idx < len(o.data.materials) else None
            if m is None:
                tot += a * k
                continue
            b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
            if "玻璃" in m.name or "水晶" in m.name or "纱" in m.name or (b and b.inputs["Transmission Weight"].default_value > 0.5):
                continue
            tex = bool(b and b.inputs["Base Color"].is_linked)
            mats[m.name] = tex
            tot += a * k
            have += a * k if tex else 0.0
    return sum(mats.values()), len(mats), round(have / max(tot, 1e-9), 4), sorted(n for n, t in mats.items() if not t)

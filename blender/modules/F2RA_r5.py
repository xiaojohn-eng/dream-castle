# -*- coding: utf-8 -*-
"""F2RA_r5.py —— 第 5 版：带纹理的料子和新构件（花鸟墙纸童话房、主卧软包和礼物）。由 F2RA.py 调用：bind(globals())。"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

G = {}


def bind(g):
    G.update(g)


def kit():
    return G["kit"]


def PAL():
    return G["PAL"]


def tg(o, room, label=None, **kw):
    return G["tg"](o, room, label, **kw)


def texdir():
    return os.path.join(G["ROOT"], "assets", "r5", "F2RA")


# ------------------------------------------------------------------ 材质
def load_img(fn, noncolor=False):
    img = bpy.data.images.load(os.path.join(texdir(), fn), check_existing=True)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def tex_mat(name, color, tile, normal=None, rough=None, rval=0.6, nstr=1.0, metallic=0.0, coat=0.0, alpha=1.0,
            sheen=0.0):
    key = "F2RA_T_" + name
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx, ty = tile if isinstance(tile, (tuple, list)) else (tile, tile)
    uv = nt.nodes.new("ShaderNodeUVMap")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / tx, 1.0 / ty, 1.0)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])

    def img(fn, nc=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_img(fn, nc)
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    c = img(color)
    nt.links.new(c.outputs["Color"], bs.inputs["Base Color"])
    if rough:
        r = img(rough, True)
        nt.links.new(r.outputs["Color"], bs.inputs["Roughness"])
    else:
        bs.inputs["Roughness"].default_value = rval
    if normal:
        n = img(normal, True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["Metallic"].default_value = metallic
    if coat:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = 0.15
    if alpha < 1.0:
        bs.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return m


def linen(c, tile=0.32, **kw):
    nm = "亚麻_%s_%d_%d" % (c, round(tile * 100), round(kw.get("alpha", 1) * 100))
    return tex_mat(nm, "亚麻_%s_color.jpg" % c, tile, "亚麻_normal.jpg",
                   "亚麻_rough.jpg", **kw)


def velvet(c, tile=0.45):
    return tex_mat("丝绒_" + c, "丝绒_%s_color.jpg" % c, tile, "丝绒_normal.jpg", None, rval=0.78, nstr=0.8)


def materials():
    """把本块常数色里的大面积料子换成带颜色、法线、粗糙度图的料。键名不变，建模代码照旧用 PAL[键]。"""
    P = PAL()
    wall_paper = tex_mat("花鸟墙纸", "墙纸_花鸟_color.jpg", 1.15, "纸纹_normal.jpg", "纸纹_rough.jpg", nstr=0.6)
    damask = tex_mat("香槟锦缎", "锦缎_香槟_color.jpg", 0.9, "锦缎_normal.jpg", "锦缎_rough.jpg", nstr=0.7)
    plaster = tex_mat("抹灰", "抹灰_color.jpg", 1.4, "抹灰_normal.jpg", "抹灰_rough.jpg", nstr=0.6)
    wpaint = tex_mat("白漆木", "白漆木_color.jpg", 0.9, "白漆木_normal.jpg", "白漆木_rough.jpg", nstr=0.5, coat=0.15)
    oak = tex_mat("橡木地板", "橡木地板_color.jpg", 2.0, "橡木地板_normal.jpg", "橡木地板_rough.jpg", nstr=0.8, coat=0.15)
    walnut = tex_mat("胡桃木", "胡桃木_color.jpg", 1.0, "胡桃木_normal.jpg", "胡桃木_rough.jpg", nstr=0.7, coat=0.25)
    marble = tex_mat("大理石", "大理石_color.jpg", 1.5, "大理石_normal.jpg", "大理石_rough.jpg", nstr=0.5, coat=0.2)
    pinktile = tex_mat("粉瓷砖", "粉瓷砖_color.jpg", 0.8, "粉瓷砖_normal.jpg", "粉瓷砖_rough.jpg", coat=0.3)
    floortile = tex_mat("防滑砖", "防滑砖_color.jpg", 0.6, "防滑砖_normal.jpg", "防滑砖_rough.jpg")
    towel_w = tex_mat("毛巾白", "毛巾_白_color.jpg", 0.16, "毛巾_normal.jpg", None, rval=0.95)
    towel_g = tex_mat("毛巾灰", "毛巾_灰_color.jpg", 0.16, "毛巾_normal.jpg", None, rval=0.95)
    towel_p = tex_mat("毛巾粉", "毛巾_粉_color.jpg", 0.16, "毛巾_normal.jpg", None, rval=0.95)
    knit_r = tex_mat("针织玫瑰", "针织_玫瑰_color.jpg", 0.25, "针织_normal.jpg", None, rval=0.92)
    knit_c = tex_mat("针织奶油", "针织_奶油_color.jpg", 0.25, "针织_normal.jpg", None, rval=0.92)
    fleece_w = tex_mat("羊羔绒白", "羊羔绒_奶白_color.jpg", 0.34, "羊羔绒_normal.jpg", "羊羔绒_rough.jpg")
    fleece_p = tex_mat("羊羔绒粉", "羊羔绒_粉_color.jpg", 0.34, "羊羔绒_normal.jpg", "羊羔绒_rough.jpg")
    stripe = tex_mat("条纹帆布", "帆布条纹_color.jpg", 0.42, "亚麻_normal.jpg", None, rval=0.85)
    floral = tex_mat("碎花布", "碎花布_color.jpg", 0.42, "亚麻_normal.jpg", None, rval=0.85)

    P.update({
        "香槟丝绸墙布": damask, "淡粉墙": wall_paper, "奶油白护墙漆": wpaint, "衣帽间墙": plaster, "浴室墙": plaster,
        "吊顶白": plaster, "奶白": wpaint, "白漆木": wpaint, "胡桃木": walnut, "胡桃木_浅": walnut, "凡尔赛框条": walnut,
        "木柴": walnut, "粉瓷砖": pinktile, "防滑地砖": floortile, "砖缝": floortile,
        "香槟丝绒": velvet("香槟"), "床品白": linen("白"), "床品米": linen("米"), "毯子玫瑰灰": velvet("玫瑰灰"),
        "纱帐": linen("白", alpha=0.42), "纱帘白": linen("白", alpha=0.3), "窗帘香槟": linen("香槟", 0.45),
        "窗帘粉": floral, "拖鞋粉": fleece_p, "毛巾白": towel_w, "毛巾灰": towel_g,
        "粉色": linen("粉"), "粉深": linen("玫瑰"), "帐篷粉": stripe, "帐篷白": linen("白"), "地毯粉": fleece_p,
        "地毯米": fleece_w, "毛绒地毯": fleece_p, "藤编": knit_c, "薄荷": linen("薄荷"), "天蓝": linen("雾蓝"),
        "屋顶粉": linen("玫瑰"), "书脊": linen("玫瑰"),
        "彩虹红": linen("玫瑰"), "彩虹橙": linen("香槟"), "彩虹黄": linen("米"), "彩虹绿": linen("鼠尾草"),
        "彩虹蓝": linen("雾蓝"), "彩虹靛": linen("藏青"), "彩虹紫": linen("淡紫"),
    })
    for i, c in enumerate(("玫瑰", "藏青", "墨绿", "香槟", "淡紫", "米", "深棕", "黑")):
        P["书%d" % i] = linen(c, 0.3)
    for i, c in enumerate(("白", "米", "雾蓝", "黑", "玫瑰", "深棕", "浅粉", "墨绿")):
        P["衣%d" % i] = linen(c, 0.3)
    P.update({"大理石": marble, "橡木地板": oak, "毛巾粉": towel_p, "针织玫瑰": knit_r, "针织奶油": knit_c,
              "羊羔绒白": fleece_w, "羊羔绒粉": fleece_p, "碎花布": floral, "条纹帆布": stripe, "花鸟墙纸": wall_paper,
              "丝绒鼠尾草": velvet("鼠尾草"), "丝绒奶油": velvet("奶油"), "丝绒玫瑰灰": velvet("玫瑰灰"),
              "瓷粉": mat_paint("#E9A9B4", 0.12, "瓷粉", coat=1.0), "瓷薄荷": mat_paint("#A9D5C2", 0.12, "瓷薄荷", coat=1.0),
              "糖霜": mat_paint("#FBE3E8", 0.45, "糖霜"), "蛋糕纸": mat_paint("#C98F62", 0.8, "蛋糕纸"),
              "樱桃": mat_paint("#B9202F", 0.15, "樱桃", coat=1.0), "茶水": mat_paint("#8A4A1E", 0.05, "茶水"),
              "花心": mat_paint("#E3B23C", 0.6, "花心"), "金线": mat_paint("#C9A24A", 0.3, "金线", metallic=1.0),
              "琴黑": mat_paint("#17151A", 0.08, "琴黑", coat=1.0), "泳池蓝": mat_paint("#3FA9D6", 0.05, "泳池蓝", coat=1.0),
              "玻璃瓶": glass_mat("#F4E2E6", 0.03), "水面": water_mat(),
              "娃娃屋墙": tex_mat("城堡石", "城堡石_color.jpg", 0.3, "抹灰_normal.jpg", None, rval=0.85),
              "娃娃屋瓦": tex_mat("城堡瓦", "城堡瓦_color.jpg", 0.3, None, None, rval=0.55),
              "娃娃屋纸": tex_mat("娃娃屋纸", "娃娃屋房间_color.jpg", 1.0, None, None, rval=0.8),
              "图纸": tex_mat("城堡图纸", "城堡图纸_color.jpg", 1.0, "纸纹_normal.jpg", None, rval=0.85),
              "卡片": tex_mat("送爸妈卡片", "送爸妈卡片_color.jpg", 1.0, "纸纹_normal.jpg", None, rval=0.75),
              "地毯主卧": tex_mat("主卧花毯", "地毯_主卧_color.jpg", 1.0, "地毯_normal.jpg", "地毯_rough.jpg"),
              "地毯妹妹": tex_mat("妹妹花毯", "地毯_妹妹_color.jpg", 1.0, "地毯_normal.jpg", "地毯_rough.jpg"),
              })


def mat_paint(hexc, rough, name, **kw):
    return G["mat"].paint(hexc, rough, name="F2RA_" + name, **kw)


def glass_mat(hexc, rough):
    m = bpy.data.materials.new("F2RA_香水玻璃")
    bs = m.node_tree.nodes.get("Principled BSDF")
    h = hexc.lstrip("#")
    lin = [((int(h[i:i + 2], 16) / 255) / 1.055 + 0.055 / 1.055) ** 2.4 for i in (0, 2, 4)]
    bs.inputs["Base Color"].default_value = (*lin, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Transmission Weight"].default_value = 0.92
    bs.inputs["IOR"].default_value = 1.45
    return m


def water_mat():
    m = bpy.data.materials.new("F2RA_浴缸水")
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.55, 0.8, 0.85, 1)
    bs.inputs["Roughness"].default_value = 0.02
    bs.inputs["Transmission Weight"].default_value = 0.95
    bs.inputs["IOR"].default_value = 1.33
    m["web_role"] = "water"
    return m


# ------------------------------------------------------------------ 通用造型
def obj_from(name, verts, faces, m, uvs=None, smooth=True, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    (coll or G["ROOT_COLL"]).objects.link(o)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    if uvs is None:
        kit().uv_world_box(o)
    else:
        lay = me.uv_layers.new(name="UVMap")
        li = 0
        for p in me.polygons:
            for vi in p.vertices:
                lay.data[li].uv = uvs[vi]
                li += 1
    return o


def surface(name, nu, nv, fn, m, smooth=True, uvfn=None, closed_u=False):
    """fn(u, v) -> (x, y, z)，u v ∈ [0,1]。UV 默认按弧长（米），花纹不拉伸。"""
    cu = nu + 1          # 闭合面也留接缝点，花纹不会在接缝处倒着拉一条
    pts = [[Vector(fn(i / nu, j / nv)) for i in range(cu)] for j in range(nv + 1)]
    lu = [0.0]
    mid = nv // 2
    for i in range(1, cu):
        lu.append(lu[-1] + (pts[mid][i] - pts[mid][i - 1]).length)
    lv = [0.0]
    for j in range(1, nv + 1):
        lv.append(lv[-1] + (pts[j][cu // 2] - pts[j - 1][cu // 2]).length)
    verts, uvs = [], []
    for j in range(nv + 1):
        for i in range(cu):
            verts.append(pts[j][i])
            uvs.append(uvfn(i / nu, j / nv) if uvfn else (lu[i], lv[j]))
    faces = []
    for j in range(nv):
        for i in range(nu):
            a, b = j * cu + i, j * cu + i + 1
            faces.append((a, b, b + cu, a + cu))
    return obj_from(name, verts, faces, m, uvs, smooth)


def tube(name, pts, r, m, sides=6, closed=False, r_end=None):
    pts = [Vector(p) for p in pts]
    n = len(pts)
    verts, faces = [], []
    prev = None
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % n] - pts[i - 1 if (closed or i > 0) else 0]) if (closed or i < n - 1) else (p - pts[i - 1])
        t.normalize()
        if prev is None:
            a = t.orthogonal().normalized()
        else:
            a = (prev - t * prev.dot(t)).normalized()
        prev = a
        b = t.cross(a)
        rr = r if r_end is None else r + (r_end - r) * i / max(1, n - 1)
        for k in range(sides):
            th = 2 * math.pi * k / sides
            verts.append(p + (a * math.cos(th) + b * math.sin(th)) * rr)
    m_ = n if closed else n - 1
    for i in range(m_):
        i1 = (i + 1) % n
        for k in range(sides):
            k1 = (k + 1) % sides
            faces.append((i * sides + k, i * sides + k1, i1 * sides + k1, i1 * sides + k))
    if not closed:
        faces.append(tuple(range(sides))[::-1])
        faces.append(tuple((n - 1) * sides + k for k in range(sides)))
    return obj_from(name, verts, faces, m)


def pillow(name, center, size, m, rot=(0, 0, 0), nu=10, nv=8, puff=1.0):
    """鼓鼓的枕头：上下两张鼓面，四角收尖。size=(宽x, 深y, 厚)。rot 欧拉角（度）。"""
    sx, sy, sz = size
    verts, faces, uvs = [], [], []
    for side in (1, -1):
        base = len(verts)
        for j in range(nv + 1):
            for i in range(nu + 1):
                a, b = i / nu * 2 - 1, j / nv * 2 - 1
                h = ((1 - abs(a) ** 3.2) ** 0.55) * ((1 - abs(b) ** 3.2) ** 0.55) if abs(a) < 1 and abs(b) < 1 else 0.0
                x = a * sx / 2 * (1 - 0.06 * (b * b))
                y = b * sy / 2 * (1 - 0.06 * (a * a))
                verts.append((x, y, side * sz / 2 * h * puff))
                uvs.append((x + sx, y + sy + (sy if side < 0 else 0)))
        for j in range(nv):
            for i in range(nu):
                a = base + j * (nu + 1) + i
                q = (a, a + 1, a + nu + 2, a + nu + 1)
                faces.append(q if side > 0 else q[::-1])
    o = obj_from(name, verts, faces, m, uvs)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()
    o.location = center
    o.rotation_euler = tuple(math.radians(v) for v in rot)
    return o


def ball(name, c, r, m, seg=10, sz=1.0):
    n = max(3, seg // 2)
    prof = [(r * math.sin(math.pi * i / n), -r * sz * math.cos(math.pi * i / n)) for i in range(n + 1)]
    prof[0] = (0, -r * sz)
    prof[-1] = (0, r * sz)
    return kit().lathe(prof, seg, c, None, m, name)


def flower(name, c, R, petal, center, normal=(0, 0, 1), n=6, cup=0.45, seg=3):
    """带弧度花瓣的小花（不是平片）。normal 是花朝的方向。"""
    N = Vector(normal).normalized()
    A = N.orthogonal().normalized()
    B = N.cross(A)
    verts, faces = [], []
    for k in range(n):
        th = 2 * math.pi * k / n
        d = A * math.cos(th) + B * math.sin(th)
        s = N.cross(d)
        base = len(verts)
        for i in range(seg + 1):
            u = i / seg
            w = R * 0.42 * math.sin(math.pi * (0.12 + 0.82 * u))
            p = d * (R * u) + N * (R * cup * u * u)
            verts.append(p + s * w)
            verts.append(p - s * w)
        for i in range(seg):
            faces.append((base + 2 * i, base + 2 * i + 2, base + 2 * i + 3, base + 2 * i + 1))
    o = obj_from(name, verts, faces, petal)
    o.location = c
    h = ball(name + "_心", tuple(Vector(c) + N * R * 0.12), R * 0.22, center, 6, 0.7)
    return G["join"]([o, h], name)


def rose(name, c, R, petal, normal, seed=0):
    """一朵花：外层五瓣、里层四瓣合拢。返回物体列表。"""
    N = Vector(normal).normalized()
    A = N.orthogonal().normalized()
    B = N.cross(A)
    out = []
    for n, rr, cup, lift, ph in ((5, R, 0.65, 0.0, 0.0), (4, R * 0.68, 1.7, R * 0.12, 0.6)):
        verts, faces = [], []
        for k in range(n):
            th = 2 * math.pi * k / n + ph + seed * 0.7
            d = A * math.cos(th) + B * math.sin(th)
            s = N.cross(d)
            base = len(verts)
            for u, w in ((0.05, 0.12), (0.6, 0.62), (1.0, 0.3)):
                p = Vector(c) + N * lift + d * (rr * u) + N * (rr * cup * u * u)
                verts.append(p + s * (rr * w))
                verts.append(p - s * (rr * w))
            for i in range(2):
                faces.append((base + 2 * i, base + 2 * i + 2, base + 2 * i + 3, base + 2 * i + 1))
        out.append(obj_from(name, verts, faces, petal))
    return out


def outward(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return o


def arch_panel(name, w, h_side, h_top, t, m, loc, yaw=0.0, n=14, bev=False):
    """拱顶板：宽 w，两侧高 h_side，中间高 h_top，厚 t（沿局部 y）。局部原点在底边中点。"""
    out = [(-w / 2, 0)]
    for i in range(n + 1):
        u = i / n
        x = -w / 2 + w * u
        out.append((x, h_side + (h_top - h_side) * math.sin(math.pi * u) ** 0.8))
    out.append((w / 2, 0))
    k = len(out)
    verts = [(x, -t / 2, z) for x, z in out] + [(x, t / 2, z) for x, z in out]
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    for i in range(k):
        j = (i + 1) % k
        faces.append((i, i + k, j + k, j))
    o = outward(obj_from(name, verts, faces, m, None, False))
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(yaw))
    bpy.context.view_layer.update()
    kit().uv_world_box(o)
    if bev:
        kit().bevel(o, 0.012)
    return o


def planar_uv(o, cx, cy, sx, sy):
    """俯视投影 UV（整张图铺一次）。"""
    me = o.data
    bpy.context.view_layer.update()
    mw = o.matrix_world
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    lay = me.uv_layers.new(name="UVMap")
    li = 0
    for p in me.polygons:
        for vi in p.vertices:
            w = mw @ me.vertices[vi].co
            lay.data[li].uv = ((w.x - cx) / sx + 0.5, (w.y - cy) / sy + 0.5)
            li += 1


def quad(name, pts, m, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    return obj_from(name, pts, [(0, 1, 2, 3)], m, list(uv), False)


def drape_top(name, x0, x1, y0, y1, ztop, hang_x, hang_y0, m, thick_noise=0.022, seed=3, nu=30, nv=30, hang_y1=0.0,
              floor_z=None):
    """盖在垫子上的被子：顶面有褶，四边按 hang 垂下去。"""
    rnd = random.Random(seed)
    ph = [(rnd.uniform(0, 6.28), rnd.uniform(5, 13), rnd.uniform(-3.14, 3.14)) for _ in range(7)]
    Wx = (x1 - x0) + 2 * hang_x
    Wy = (y1 - y0) + hang_y0 + hang_y1

    def wr(x, y):
        s = 0.0
        for i, (p, f, a) in enumerate(ph):
            s += math.sin((x * math.cos(a) + y * math.sin(a)) * f + p) / (1 + i * 0.35)
        return s / 3.0

    def fn(u, v):
        x = x0 - hang_x + Wx * u
        y = y0 - hang_y0 + Wy * v
        dx = max(x0 - x, 0, x - x1)
        dy = max(y0 - y, 0, y - y1)
        d = max(dx, dy)
        sx = min(max(x, x0 - 0.035), x1 + 0.035)
        sy = min(max(y, y0 - 0.035), y1 + 0.035)
        if d <= 0:
            edge = min(x - x0, x1 - x, y - y0, y1 - y)
            z = ztop + wr(x, y) * thick_noise + 0.02 * min(1.0, edge / 0.12)
            return (x, y, z)
        fold = math.sin((x + y) * 23) * 0.018 * min(1, d / 0.15)
        z = ztop - d + 0.012 * wr(x, y)
        if floor_z is not None:
            z = max(z, floor_z)
        ox = sx + (fold if dx > 0 else 0) * (1 if x > x1 else -1)
        oy = sy + (fold if dy > 0 else 0) * (1 if y > y1 else -1)
        return (ox + (0.02 * min(1, d / 0.1) if x > x1 else -0.02 * min(1, d / 0.1) if x < x0 else 0), oy, z)
    return surface(name, nu, nv, fn, m, uvfn=lambda u, v: (Wx * u, Wy * v))


def fringe(name, p0, p1, z0, drop, m, n=40, seed=5):
    """流苏：一排细须。"""
    rnd = random.Random(seed)
    verts, faces = [], []
    a, b = Vector((p0[0], p0[1], z0)), Vector((p1[0], p1[1], z0))
    d = (b - a) / n
    s = d.normalized() * 0.006
    for i in range(n):
        p = a + d * (i + 0.5)
        q = p + Vector((rnd.uniform(-0.008, 0.008), rnd.uniform(-0.008, 0.008), -drop * rnd.uniform(0.8, 1.1)))
        k = len(verts)
        verts += [p - s, p + s, q + s * 0.5, q - s * 0.5]
        faces.append((k, k + 1, k + 2, k + 3))
    return obj_from(name, verts, faces, m, None, False)


def flower_lamp(name, pos, normal, room, scale=1.0, power=5, light_name=None):
    """花朵壁灯：外层粉花瓣、里层奶油花瓣，花心是暖灯泡。"""
    N = Vector(normal).normalized()
    p = Vector(pos)
    a = flower(name + "_外瓣", tuple(p + N * 0.02), 0.13 * scale, PAL()["瓷粉"], PAL()["花心"], N, 6, 0.55)
    b = flower(name + "_内瓣", tuple(p + N * 0.035), 0.085 * scale, PAL()["糖霜"], PAL()["花心"], N, 5, 0.9)
    c = ball(name + "_灯芯", tuple(p + N * 0.085 * scale), 0.026 * scale, PAL()["星灯"], 8)
    lf = flower(name + "_叶", tuple(p + N * 0.008), 0.17 * scale, PAL()["叶绿2"], PAL()["叶绿2"], N, 3, 0.1)
    o = G["join"]([a, b, c, lf], name)
    tg(o, room, "花朵壁灯", role="wall_mounted")
    kit().light("point", tuple(p + N * 0.16), power, 2600, size=0.05, name=light_name or name.replace("F2RA_", "F2RA_光_"), room=room)
    return o


# ------------------------------------------------------------------ 妹妹房：纱帐小床
def canopy_bed(bx0, bx1, by0, by1, r):
    F, C = G["F"], G["C"]
    P = PAL()
    bcx = (bx0 + bx1) / 2
    w = bx1 - bx0
    base = kit().beveled_box((w, by1 - by0 - 0.08, 0.16), (bcx, (by0 + by1) / 2, F + 0.1), None, P["白漆木"], "F2RA_帐篷床座",
                             anchor="bottom", width=0.02)
    posts = []
    for (px, py, hh) in ((bx0 + 0.04, by0 + 0.04, 0.55), (bx1 - 0.04, by0 + 0.04, 0.55), (bx0 + 0.04, by1 - 0.04, 0.85),
                         (bx1 - 0.04, by1 - 0.04, 0.85)):
        prof = [(0, 0), (0.028, 0), (0.035, 0.08), (0.024, 0.14), (0.032, 0.3), (0.024, hh - 0.12), (0.034, hh - 0.08), (0.018, hh - 0.05),
                (0.038, hh - 0.02), (0.0, hh + 0.03)]
        posts.append(kit().lathe(prof, 10, (px, py, F), None, P["白漆木"], "柱"))
    kit().apply_modifiers(base)
    base = G["join"]([base] + posts, "F2RA_帐篷床座")
    tg(base, r, "公主小床床架", float_ok=False, collide=True)
    head = arch_panel("F2RA_小床床头板", w - 0.1, 0.62, 0.9, 0.04, P["白漆木"], (bcx, by1 - 0.03, F + 0.1), bev=True)
    tg(head, r, "拱形雕花床头板")
    foot = arch_panel("F2RA_小床床尾板", w - 0.1, 0.34, 0.46, 0.035, P["白漆木"], (bcx, by0 + 0.035, F + 0.1), bev=True)
    tg(foot, r, "拱形床尾板")
    deco = []
    for dx, dz, rr in ((0.0, 0.78, 0.06), (-0.11, 0.72, 0.035), (0.11, 0.72, 0.035)):
        deco.append(flower("花", (bcx + dx, by1 - 0.056, F + 0.1 + dz), rr, P["瓷粉"], P["花心"], (0, -1, 0), 5, 0.3))
    for sg in (-1, 1):
        deco.append(flower("叶", (bcx + sg * 0.19, by1 - 0.054, F + 0.78), 0.05, P["瓷薄荷"], P["瓷薄荷"], (0, -1, 0), 3, 0.1))
    tg(G["join"](deco, "F2RA_小床床头花"), r, "床头手绘浮雕花", role="wall_mounted")
    mt = kit().beveled_box((w - 0.08, by1 - by0 - 0.16, 0.18), (bcx, (by0 + by1) / 2, F + 0.24), None, P["床品白"], "F2RA_帐篷床垫",
                           anchor="bottom", width=0.05, segments=3)
    tg(mt, r, "床垫")
    q = drape_top("F2RA_帐篷床被子", bx0 + 0.04, bx1 - 0.04, by0 + 0.1, by1 - 0.52, F + 0.43, 0.13, 0.04, P["碎花布"], 0.02, 17, 18, 22)
    tg(q, r, "碎花小被子")
    fold = surface("F2RA_小床被头翻边", 14, 4, lambda u, v: (bx0 + 0.02 + (w - 0.04) * u, by1 - 0.52 - 0.07 + 0.14 * v,
                                                     F + 0.455 + 0.022 * math.sin(math.pi * v) + 0.004 * math.sin(u * 19)), P["床品白"])
    tg(fold, r, "白色被头翻边")
    tg(pillow("F2RA_帐篷床枕", (bcx - 0.2, by1 - 0.27, F + 0.5), (0.44, 0.3, 0.16), P["床品白"], (14, 0, 6)), r, "枕头")
    tg(pillow("F2RA_帐篷床枕2", (bcx + 0.22, by1 - 0.26, F + 0.5), (0.42, 0.3, 0.16), P["粉色"], (14, 0, -8)), r, "枕头")
    tg(pillow("F2RA_帐篷床小方枕", (bcx + 0.04, by1 - 0.45, F + 0.52), (0.26, 0.26, 0.12), P["薄荷"], (52, 0, 16), 8, 8), r, "小方枕")
    bl = drape_top("F2RA_帐篷床小毯", bx0 + 0.05, bx1 - 0.05, by0 + 0.14, by0 + 0.56, F + 0.475, 0.13, 0.0, P["针织奶油"], 0.012, 4,
                   18, 10)
    tg(bl, r, "针织小毯子")
    tg(G["join"]([fringe("须", (bx0 + 0.06, by0 + 0.14), (bx1 - 0.06, by0 + 0.14), F + 0.48, 0.07, P["针织奶油"], 30),
                  fringe("须", (bx0 + 0.06, by0 + 0.56), (bx1 - 0.06, by0 + 0.56), F + 0.485, 0.03, P["针织奶油"], 30)],
                 "F2RA_小毯流苏"), r, "毯子流苏")
    # 纱帐：吊顶硬杆 + 圆环（固定死，不带绳），纱从环上散开，朝房间那面敞着
    cx, cy, zr, R = bcx - 0.02, by1 - 0.5, F + 2.45, 0.3
    ring = tube("F2RA_纱帐圆环", [(cx + R * math.cos(2 * math.pi * i / 24), cy + R * math.sin(2 * math.pi * i / 24), zr) for i in range(24)],
                0.016, P["金饰"], 6, True)
    tg(ring, r, "纱帐金色圆环（固定在吊顶）", role="hanging")
    rods = [kit().cylinder(0.012, C - zr, (cx, cy, zr), None, P["金饰"], "杆", segments=8)]
    for k in range(3):
        a = 2 * math.pi * k / 3
        rods.append(tube("撑", [(cx, cy, zr + 0.02), (cx + R * math.cos(a), cy + R * math.sin(a), zr)], 0.006, P["金饰"], 5))
    tg(G["join"](rods, "F2RA_纱帐吊杆"), r, "纱帐硬吊杆", role="wall_mounted")
    xlim, ylim = bx1 + 0.0, by1 + 0.01
    a0, a1 = math.radians(-20), math.radians(200)      # 敞口朝南（床尾和房间）

    def gauze(u, v, side):
        th = a0 + (a1 - a0) * u
        t = 1 - v
        rr = R + 0.42 * t ** 1.6 + 0.045 * math.sin(u * math.pi * 17) * min(1, t * 3)
        x = cx + rr * math.cos(th)
        y = cy + rr * math.sin(th)
        return (min(x, xlim), min(y, ylim), F + 0.55 + (zr - F - 0.55) * v)
    tg(surface("F2RA_小床纱帐", 40, 8, lambda u, v: gauze(u, v, 1), P["纱帐"]), r, "白纱床帐", role="hanging")
    wreath = []
    for k in range(11):
        a = 2 * math.pi * k / 11
        p = (cx + R * math.cos(a), cy + R * math.sin(a), zr + 0.015)
        wreath.append(flower("环花", p, 0.055 if k % 2 else 0.04, P["瓷粉"] if k % 3 else P["糖霜"], P["花心"],
                             (math.cos(a) * 0.8, math.sin(a) * 0.8, 0.5), 5, 0.5, 2))
        wreath.append(flower("环叶", (cx + R * math.cos(a + 0.29), cy + R * math.sin(a + 0.29), zr - 0.01), 0.07, P["叶绿2"], P["叶绿2"],
                             (math.cos(a), math.sin(a), 0.2), 3, 0.3, 2))
    tg(G["join"](wreath, "F2RA_纱帐花环"), r, "纱帐上的花环", role="hanging")


# ------------------------------------------------------------------ 妹妹房：帆布小帐篷（地上玩，不是床）
def play_tent(tx0, tx1, ty0, ty1, r):
    F = G["F"]
    P = PAL()
    cx = (tx0 + tx1) / 2
    hw = (tx1 - tx0) / 2
    rz = F + 1.3
    poles = []
    for yy in (ty0 + 0.02, ty1 - 0.02):
        for sg in (-1, 1):
            poles.append(tube("杆", [(cx + sg * hw, yy, F), (cx - sg * 0.09, yy, rz + 0.14)], 0.017, P["白漆木"], 8))
    poles.append(tube("脊", [(cx, ty0 - 0.01, rz), (cx, ty1 + 0.01, rz)], 0.016, P["白漆木"], 8))
    tg(G["join"](poles, "F2RA_帐篷木架"), r, "帐篷木架", float_ok=False)

    def side(sg):
        def fn(u, v):
            yy = ty0 + 0.03 + (ty1 - ty0 - 0.06) * u
            sag = 0.035 * math.sin(math.pi * u) * math.sin(math.pi * v) + 0.012 * math.sin(u * 23) * v
            xx = cx + sg * ((hw - 0.02) * v - sag)
            return (xx, yy, rz - (rz - F - 0.05) * v)
        return fn
    for sg in (-1, 1):
        tg(surface("F2RA_帐篷布_%d" % sg, 16, 10, side(sg), P["帐篷粉"]), r, "帆布帐篷（条纹真布）")

    def back(u, v):
        half = (hw - 0.025) * (1 - v)
        return (cx - half + 2 * half * u, ty0 + 0.04 + 0.02 * math.sin(u * 15) * (1 - v), F + 0.05 + (rz - F - 0.07) * v)
    tg(surface("F2RA_帐篷北端布", 12, 8, back, P["帐篷粉"]), r, "帐篷后片")
    for sg in (-1, 1):
        def flap(u, v, sg=sg):
            z = F + 0.06 + (rz - F - 0.1) * v
            half = (hw - 0.03) * (1 - v)
            tie = math.exp(-((v - 0.45) / 0.16) ** 2)
            wid = max(0.02, half * 0.55 * (1 - 0.75 * tie))
            xo = cx + sg * half
            xx = xo - sg * wid * u
            yy = ty1 - 0.03 + 0.035 * math.sin(u * math.pi * 3) + 0.05 * tie * u
            return (xx, yy, z)
        tg(surface("F2RA_帐帘_%d" % sg, 8, 10, flap, P["帐篷白"]), r, "挽起的帐帘")
        half = (hw - 0.03) * 0.55
        tg(ball("F2RA_帐帘缎带_%d" % sg, (cx + sg * half * 0.93, ty1 + 0.025, F + 0.6), 0.035, P["瓷粉"], 8), r, "蝴蝶结缎带")
    for sg in (-1, 1):
        def val(u, v, sg=sg):
            yy = ty0 + 0.03 + (ty1 - ty0 - 0.06) * u
            sc = 0.05 * abs(math.sin(u * math.pi * 7))
            return (cx + sg * (hw - 0.01 + 0.012 * v), yy, F + 0.19 - v * (0.05 + sc))
        tg(surface("F2RA_帐篷荷叶边_%d" % sg, 42, 1, val, P["帐篷白"]), r, "帐篷荷叶边")
    # 里面的软垫和靠枕
    tg(pillow("F2RA_帐篷软垫", (cx, (ty0 + ty1) / 2, F + 0.045), (hw * 1.75, ty1 - ty0 - 0.14, 0.09), P["羊羔绒白"], (0, 0, 0), 10, 10),
       r, "帐篷里的厚软垫")
    tg(pillow("F2RA_帐篷靠枕1", (cx - 0.15, ty0 + 0.24, F + 0.23), (0.34, 0.34, 0.13), P["薄荷"], (68, 0, 12), 8, 8), r, "靠枕")
    tg(pillow("F2RA_帐篷靠枕2", (cx + 0.17, ty0 + 0.26, F + 0.22), (0.3, 0.3, 0.12), P["碎花布"], (66, 0, -16), 8, 8), r, "靠枕")
    # 三角彩旗和小灯串（贴着帐口斜边走，不垂绳）
    groups = {}
    cols = ("红", "橙", "黄", "绿", "蓝", "靛", "紫")
    k = 0
    for sg in (-1, 1):
        for i in range(8):
            u = (i + 0.5) / 8
            x = cx + sg * (hw - 0.05) * u
            z = rz - (rz - F - 0.1) * u
            y = ty1 + 0.005
            tri = [(x - 0.035, y, z + 0.035 * sg), (x + 0.035, y, z - 0.035 * sg), (x - sg * 0.02, y + 0.004, z - 0.08)]
            groups.setdefault(cols[k % 7], []).append(tri)
            k += 1
    for col, tris in groups.items():
        vs, fs = [], []
        for t in tris:
            b = len(vs)
            vs += t
            fs.append((b, b + 1, b + 2))
        tg(obj_from("F2RA_三角彩旗_%s" % col, vs, fs, P["彩虹" + col], None, False), r, "三角彩旗")
    bulb = kit().lathe([(0, 0), (0.012, 0.004), (0.016, 0.016), (0.01, 0.03), (0, 0.032)], 8, (0, 0, -50), None, P["星灯"],
                       "F2RA_src_小灯泡")
    for sg in (-1, 1):
        for i in range(14):
            u = (i + 0.5) / 14
            yy = ty0 + 0.08 + (ty1 - ty0 - 0.16) * u
            v = 0.34
            xx = cx + sg * ((hw - 0.02) * v - 0.03)
            zz = rz - (rz - F - 0.05) * v - 0.05 - 0.03 * abs(math.sin(u * math.pi * 3))
            tg(kit().dup(bulb, (xx, yy, zz), 0), r, "小灯串", role="hanging")
    kit().light("point", (cx, (ty0 + ty1) / 2, F + 0.8), 8, 2400, size=0.2, name="F2RA_光_帐篷灯串", room=r)


def turn_group(objs, old_c, new_c, deg):
    """一组件绕竖轴转 deg 度，中心从 old_c 挪到 new_c。节点自己的转角不变。"""
    Rz = Matrix.Rotation(math.radians(deg), 4, "Z")
    T = Matrix.Translation((new_c[0], new_c[1], 0)) @ Rz @ Matrix.Translation((-old_c[0], -old_c[1], 0))
    bpy.context.view_layer.update()
    for o in objs:
        if o.location.z < -10:   # 只跳过藏在地下的母件；复制出来的灯泡名字也带 F2RA_src_，要跟着转
            continue
        assert o.parent is None, o.name
        to = T @ o.location
        if o.type == "MESH" and o.data.users == 1:
            rot = o.matrix_world.to_3x3()
            o.data.transform((rot.inverted() @ Rz.to_3x3() @ rot).to_4x4())
        o.location = to          # 灯和成批的小灯泡是圆的，只挪不转
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ 妹妹房：城堡娃娃屋
def castle_dollhouse(xb, yc, r):
    """这座城堡的缩小版。背面贴西墙（x=xb），正面朝东敞开看得见小房间；总高 ≤1.2 m。"""
    F = G["F"]
    P = PAL()
    J = G["join"]
    D = 0.34

    def bx(sx, sy, sz, x, y, z, m, nm="件"):
        return kit().box((sx, sy, sz), (x, y, z), None, m, nm, anchor="bottom")
    z0 = F + 0.1
    plinth = kit().beveled_box((0.46, 1.34, 0.1), (xb + 0.23, yc, F), None, P["胡桃木"], "F2RA_城堡底座", anchor="bottom", width=0.012)
    tg(plinth, r, "娃娃屋矮底座（靠墙固定）", float_ok=False, collide=True, x_note="宽底座落地，背板用螺钉固定在墙上")
    # 墙板：中楼三层、两翼两层
    walls = []
    Wc, Ww = 0.46, 0.27
    for y in (yc - Wc / 2, yc + Wc / 2):
        walls.append(bx(D, 0.022, 0.78, xb + D / 2, y, z0, P["娃娃屋墙"]))
    walls.append(bx(0.02, Wc, 0.78, xb + 0.01, yc, z0, P["娃娃屋墙"]))
    for zz in (0.0, 0.25, 0.5, 0.77):
        walls.append(bx(D, Wc + 0.022, 0.016, xb + D / 2, yc, z0 + zz, P["白漆木"]))
    for sg in (-1, 1):
        ym = yc + sg * (Wc / 2 + Ww / 2)
        walls.append(bx(0.02, Ww, 0.5, xb + 0.01, ym, z0, P["娃娃屋墙"]))
        walls.append(bx(D - 0.04, 0.02, 0.5, xb + (D - 0.04) / 2, yc + sg * (Wc / 2 + Ww), z0, P["娃娃屋墙"]))
        for zz in (0.0, 0.25, 0.49):
            walls.append(bx(D - 0.04, Ww, 0.016, xb + (D - 0.04) / 2, ym, z0 + zz, P["白漆木"]))
    body = J(walls, "F2RA_玩偶屋墙板")
    tg(body, r, "城堡娃娃屋（这座城堡的缩小版）", float_ok=False, collide=True, clickable=True)
    # 房间墙纸（每间一种）
    def paper(y0, y1, za, zb, band):
        x = xb + 0.022
        u0, u1 = band / 4 + 0.01, (band + 1) / 4 - 0.01
        return quad("纸", [(x, y1, za), (x, y0, za), (x, y0, zb), (x, y1, zb)], P["娃娃屋纸"],
                    ((u0, 0), (u0 + (u1 - u0) * min(1, (y1 - y0) / 0.5), 0), (u0 + (u1 - u0) * min(1, (y1 - y0) / 0.5), 0.5), (u0, 0.5)))
    p1 = [paper(yc - Wc / 2 + 0.012, yc + Wc / 2 - 0.012, z0 + 0.016 + i * 0.25, z0 + 0.25 + i * 0.25 - 0.002, (0, 1, 2)[i]) for i in range(2)]
    p1.append(paper(yc - Wc / 2 + 0.012, yc + Wc / 2 - 0.012, z0 + 0.516, z0 + 0.768, 2))
    tg(J(p1, "F2RA_玩偶屋墙纸1"), r, "小房间墙纸")
    p2 = []
    for sg, b0, b1 in ((-1, 3, 1), (1, 1, 0)):
        ym = yc + sg * (Wc / 2 + Ww / 2)
        p2.append(paper(ym - Ww / 2 + 0.012, ym + Ww / 2 - 0.012, z0 + 0.016, z0 + 0.248, b0))
        p2.append(paper(ym - Ww / 2 + 0.012, ym + Ww / 2 - 0.012, z0 + 0.266, z0 + 0.488, b1))
    tg(J(p2, "F2RA_玩偶屋墙纸2"), r, "小房间墙纸")
    # 小拱窗（背墙上，浅蓝玻璃 + 白框）
    wins = []
    for (y, z) in ((yc - 0.13, 0.11), (yc + 0.13, 0.11), (yc + 0.13, 0.36), (yc - 0.13, 0.6), (yc + 0.13, 0.6),
                   (yc - 0.365, 0.11), (yc + 0.365, 0.36), (yc - 0.365, 0.36)):
        wins.append(arch_panel("窗框", 0.076, 0.07, 0.11, 0.004, P["白漆木"], (xb + 0.027, y, z0 + z), 90, 8))
        wins.append(arch_panel("窗", 0.056, 0.064, 0.096, 0.003, P["泳池蓝"], (xb + 0.0295, y, z0 + z + 0.01), 90, 8))
    for o_ in wins:
        kit().apply_modifiers(o_)
    tg(J(wins, "F2RA_玩偶屋小窗"), r, "小拱窗")
    # 小家具：床、双层床、桌椅、钢琴、沙发、浴缸、楼梯、花
    fur, fur2 = [], []

    def bed(y, z, m):
        fur.append(bx(0.12, 0.17, 0.028, xb + 0.14, y, z, P["胡桃木"]))
        fur.append(bx(0.11, 0.16, 0.022, xb + 0.14, y, z + 0.028, m))
        fur.append(bx(0.115, 0.022, 0.07, xb + 0.14, y - 0.085, z, P["胡桃木"]))
        fur.append(ball("枕", (xb + 0.14, y - 0.055, z + 0.058), 0.024, P["床品白"], 8, 0.5))
    bed(yc - 0.1, z0 + 0.516, P["粉色"])
    bed(yc - 0.365, z0 + 0.266, P["薄荷"])
    bed(yc - 0.365, z0 + 0.36, P["天蓝"])
    for sg in (-1, 1):
        fur.append(bx(0.012, 0.012, 0.16, xb + 0.2, yc - 0.365 + sg * 0.085, z0 + 0.266, P["白漆木"]))

    def table(y, z, rr=0.05):
        fur.append(kit().cylinder(0.008, 0.065, (xb + 0.19, y, z), None, P["胡桃木"], "腿", segments=8))
        fur.append(kit().cylinder(rr, 0.01, (xb + 0.19, y, z + 0.065), None, P["白漆木"], "面", segments=12))
        for sg in (-1, 1):
            fur.append(bx(0.035, 0.035, 0.035, xb + 0.19, y + sg * (rr + 0.028), z, P["粉深"]))
            fur.append(bx(0.035, 0.008, 0.075, xb + 0.19, y + sg * (rr + 0.048), z, P["粉深"]))
    table(yc - 0.09, z0 + 0.016)
    table(yc + 0.36, z0 + 0.016, 0.04)
    # 钢琴
    fur2.append(bx(0.07, 0.13, 0.085, xb + 0.075, yc + 0.11, z0 + 0.266, P["琴黑"]))
    fur2.append(bx(0.03, 0.13, 0.012, xb + 0.124, yc + 0.11, z0 + 0.32, P["床品白"]))
    # 沙发
    fur.append(bx(0.075, 0.17, 0.03, xb + 0.1, yc - 0.11, z0 + 0.266, P["丝绒鼠尾草"]))
    fur.append(bx(0.025, 0.17, 0.075, xb + 0.065, yc - 0.11, z0 + 0.266, P["丝绒鼠尾草"]))
    for sg in (-1, 1):
        fur.append(bx(0.075, 0.022, 0.05, xb + 0.1, yc - 0.11 + sg * 0.092, z0 + 0.266, P["丝绒鼠尾草"]))
    # 浴缸
    tub = kit().lathe([(0, 0), (0.04, 0), (0.055, 0.045), (0.06, 0.05), (0.048, 0.048), (0.035, 0.015), (0, 0.014)], 14,
                      (xb + 0.14, yc + 0.365, z0 + 0.266), None, P["花瓶白"], "缸")
    tub.scale = (1.0, 1.55, 1.0)
    fur2.append(tub)
    # 楼梯
    for i in range(7):
        fur.append(bx(0.06, 0.028, 0.032 * (i + 1), xb + 0.08, yc + 0.02 + i * 0.028, z0 + 0.016, P["胡桃木_浅"]))
    for (y, z) in ((yc + 0.19, z0 + 0.516), (yc - 0.02, z0 + 0.016)):
        fur.append(kit().cylinder(0.016, 0.028, (xb + 0.12, y, z), None, P["陶盆"], "盆", segments=8))
        fur.append(flower("花", (xb + 0.12, y, z + 0.045), 0.028, P["瓷粉"], P["花心"], (0.5, 0, 1), 5, 0.4, 2))
    tg(J(fur, "F2RA_玩偶屋小家具"), r, "小房间里的小床小桌")
    tg(J(fur2, "F2RA_城堡小钢琴浴缸"), r, "小钢琴和小浴缸")
    # 两翼坡屋面
    for sg in (-1, 1):
        ym = yc + sg * (Wc / 2 + Ww / 2)
        y0, y1 = ym - Ww / 2 - 0.004, ym + Ww / 2 + 0.004
        za, zr = z0 + 0.505, z0 + 0.72
        xa, xm, xf = xb + 0.004, xb + D / 2 - 0.02, xb + D - 0.02
        vs = [(xf, y0, za), (xf, y1, za), (xm, y1, zr), (xm, y0, zr), (xa, y0, za), (xa, y1, za)]
        o = obj_from("F2RA_玩偶屋屋顶_%d" % sg, vs, [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)], P["娃娃屋瓦"], None, False)
        tg(o, r, "蓝灰鱼鳞瓦屋顶")
    # 中楼屋顶平台：女儿墙垛口、无边小泳池、正面钟、四座小角塔
    top = z0 + 0.786
    par = []
    for i in range(7):
        y = yc - 0.21 + i * 0.07
        par.append(bx(0.022, 0.036, 0.04, xb + D - 0.012, y, top, P["娃娃屋墙"]))
        par.append(bx(0.022, 0.036, 0.04, xb + 0.012, y, top, P["娃娃屋墙"]))
    par.append(arch_panel("钟墙", 0.15, 0.08, 0.14, 0.02, P["娃娃屋墙"], (xb + D - 0.02, yc, top), 90, 10))
    kit().apply_modifiers(par[-1])
    par.append(kit().cylinder(0.038, 0.006, (xb + D - 0.008, yc, top + 0.072), (0, 90, 0), P["花瓶白"], "钟面", segments=20))
    par.append(tube("针", [(xb + D + 0.0, yc, top + 0.072), (xb + D + 0.0, yc, top + 0.102)], 0.0035, P["琴黑"], 5))
    par.append(tube("针", [(xb + D + 0.0, yc, top + 0.072), (xb + D + 0.0, yc - 0.02, top + 0.062)], 0.0035, P["琴黑"], 5))
    par.append(bx(0.18, 0.24, 0.012, xb + 0.16, yc, top, P["白漆木"]))
    par.append(bx(0.15, 0.21, 0.004, xb + 0.16, yc, top + 0.012, P["泳池蓝"]))
    tg(J(par, "F2RA_玩偶屋山墙"), r, "城堡屋顶：垛口、大钟、小泳池")
    # 两座圆角塔 + 四座小角塔 + 小旗
    tw, cones, flags, slits = [], [], [], []
    for sg in (-1, 1):
        ty = yc + sg * (Wc / 2 + Ww + 0.075)
        tx = xb + 0.19
        tw.append(kit().cylinder(0.092, 0.7, (tx, ty, z0), None, P["娃娃屋墙"], "塔", segments=16))
        tw.append(kit().cylinder(0.108, 0.025, (tx, ty, z0 + 0.69), None, P["白漆木"], "檐", segments=16))
        cones.append(kit().lathe([(0.125, 0), (0.0, 0.29)], 16, (tx, ty, z0 + 0.712), None, P["娃娃屋瓦"], "锥"))
        flags.append(tube("旗杆", [(tx, ty, z0 + 0.99), (tx, ty, z0 + 1.09)], 0.004, P["金饰"], 5))
        flags.append(obj_from("旗", [(tx, ty, z0 + 1.09), (tx, ty + 0.07, z0 + 1.07), (tx, ty, z0 + 1.045)], [(0, 1, 2)],
                              P["瓷粉"], None, False))
        for zz in (0.12, 0.34, 0.54):
            slits.append(arch_panel("窗", 0.036, 0.05, 0.07, 0.006, P["泳池蓝"], (tx + 0.091, ty, z0 + zz), 90, 6))
    for sg in (-1, 1):
        for x in (xb + 0.04, xb + D - 0.04):
            ty = yc + sg * (Wc / 2)
            tw.append(kit().cylinder(0.03, 0.12, (x, ty, top), None, P["娃娃屋墙"], "小塔", segments=10))
            cones.append(kit().lathe([(0.045, 0), (0.0, 0.1)], 10, (x, ty, top + 0.118), None, P["娃娃屋瓦"], "小锥"))
    for o_ in slits:
        kit().apply_modifiers(o_)
    tg(J(tw, "F2RA_城堡角塔"), r, "两座角塔和四座小角塔")
    tg(J(cones, "F2RA_城堡尖顶"), r, "尖尖的塔顶")
    tg(J(flags, "F2RA_城堡小旗"), r, "塔顶小旗")
    tg(J(slits, "F2RA_城堡塔窗"), r, "塔窗")


# ------------------------------------------------------------------ 妹妹房：下午茶
def tea_party(cx, cy, r):
    F = G["F"]
    P = PAL()
    J = G["join"]
    zt = F + 0.46
    legs = [kit().lathe([(0, 0), (0.17, 0), (0.18, 0.02), (0.035, 0.06), (0.028, 0.4), (0.08, 0.43), (0, 0.44)], 16, (cx, cy, F), None,
                        P["白漆木"], "腿")]
    legs.append(kit().cylinder(0.3, 0.025, (cx, cy, zt - 0.025), None, P["白漆木"], "面", segments=36))
    tg(J(legs, "F2RA_茶会小圆桌"), r, "下午茶小圆桌", float_ok=False, collide=True, clickable=True)

    def cloth(u, v):
        th = 2 * math.pi * u
        if v > 0.5:
            rr = 0.31 * (1 - (v - 0.5) * 2)
            return (cx + rr * math.cos(th), cy + rr * math.sin(th), zt + 0.004)
        t = (0.5 - v) * 2
        rr = 0.31 + 0.035 * t + 0.022 * t * math.sin(th * 10)
        return (cx + rr * math.cos(th), cy + rr * math.sin(th), zt + 0.004 - 0.15 * t)
    tg(surface("F2RA_茶会桌布", 40, 6, cloth, P["碎花布"], closed_u=True, uvfn=lambda u, v: (u * 1.95, v * 0.62)), r, "碎花桌布")
    z = zt + 0.006
    pot = [kit().lathe([(0, 0), (0.04, 0), (0.068, 0.035), (0.064, 0.08), (0.035, 0.11), (0.04, 0.115), (0.015, 0.128),
                        (0.014, 0.14), (0, 0.145)], 18, (cx, cy - 0.11, z), None, P["瓷粉"], "壶身")]
    pot.append(tube("嘴", [(cx + 0.05, cy - 0.11, z + 0.04), (cx + 0.09, cy - 0.11, z + 0.065), (cx + 0.11, cy - 0.11, z + 0.11)],
                    0.014, P["瓷粉"], 8, False, 0.008))
    pot.append(tube("把", [(cx - 0.05, cy - 0.11, z + 0.095), (cx - 0.1, cy - 0.11, z + 0.085), (cx - 0.105, cy - 0.11, z + 0.05),
                          (cx - 0.055, cy - 0.11, z + 0.032)], 0.008, P["瓷粉"], 8))
    pot.append(ball("钮", (cx, cy - 0.11, z + 0.148), 0.012, P["金线"], 8))
    tg(J(pot, "F2RA_茶会茶壶"), r, "粉色瓷茶壶")
    for ci, (dx, dy, m) in enumerate(((-0.17, 0.02, "瓷薄荷"), (0.17, 0.02, "瓷粉"), (0.0, 0.17, "花瓶白"))):
        x, y = cx + dx, cy + dy
        cups = []
        cups.append(kit().cylinder(0.052, 0.007, (x, y, z), None, P["花瓶白"], "碟", segments=18))
        cups.append(kit().lathe([(0, 0), (0.018, 0), (0.03, 0.02), (0.035, 0.05), (0.031, 0.05), (0.026, 0.022), (0, 0.012)], 14,
                                (x, y, z + 0.007), None, P[m], "杯"))
        cups.append(kit().cylinder(0.029, 0.002, (x, y, z + 0.047), None, P["茶水"], "茶", segments=14))
        cups.append(tube("柄", [(x + 0.033, y, z + 0.045), (x + 0.052, y, z + 0.035), (x + 0.028, y, z + 0.02)], 0.004, P["金线"], 5))
        for o_ in cups:
            kit().apply_modifiers(o_)
        tg(J(cups, "F2RA_茶会茶杯_%d" % ci), r, "过家家茶杯和碟子")
    stand = [kit().cylinder(0.006, 0.24, (cx + 0.02, cy + 0.03, z), None, P["金线"], "杆", segments=8)]
    ncake = 0
    for lvl, (rr, hz, n) in enumerate(((0.095, 0.02, 5), (0.062, 0.135, 3))):
        stand.append(kit().cylinder(rr, 0.008, (cx + 0.02, cy + 0.03, z + hz), None, P["花瓶白"], "盘", segments=18))
        for k in range(n):
            a = 2 * math.pi * k / n + lvl
            x, y = cx + 0.02 + rr * 0.62 * math.cos(a), cy + 0.03 + rr * 0.62 * math.sin(a)
            zz = z + hz + 0.008
            cakes = []
            cakes.append(kit().lathe([(0, 0), (0.018, 0), (0.024, 0.026), (0, 0.026)], 8, (x, y, zz), None, P["蛋糕纸"], "纸杯"))
            cakes.append(kit().lathe([(0.027, 0), (0.02, 0.012), (0.022, 0.016), (0.012, 0.027), (0, 0.033)], 8, (x, y, zz + 0.026),
                                     None, P["糖霜"] if k % 2 else P["瓷薄荷"], "糖霜"))
            cakes.append(ball("樱桃", (x, y, zz + 0.064), 0.008, P["樱桃"], 6))
            for o_ in cakes:
                kit().apply_modifiers(o_)
            tg(J(cakes, "F2RA_茶会蛋糕_%d" % ncake), r, "过家家纸杯蛋糕（顶着樱桃）", float_ok=True)
            ncake += 1
    tg(J(stand, "F2RA_茶会点心架"), r, "两层点心架")

    def chair(x, y, face, nm, lab):
        T = G["TR"](x, y, face)
        parts = []
        for lx, ly in ((0.11, 0.11), (0.11, -0.11), (-0.11, 0.11), (-0.11, -0.11)):
            px, py = T(lx, ly)
            parts.append(tube("腿", [(px, py, F), (x + (px - x) * 0.82, y + (py - y) * 0.82, F + 0.25)], 0.016, P["白漆木"], 8))
        parts.append(kit().cylinder(0.155, 0.03, (x, y, F + 0.24), None, P["白漆木"], "座", segments=18))
        parts.append(pillow("垫", (x, y, F + 0.28), (0.27, 0.27, 0.05), P["粉色"], (0, 0, face), 8, 8))
        pts = []
        for i in range(11):
            u = i / 10
            px, py = T(-0.125 - 0.025 * math.sin(math.pi * u), -0.12 + 0.24 * u)
            pts.append((px, py, F + 0.27 + 0.34 * math.sin(math.pi * u) ** 0.5))
        parts.append(tube("背", pts, 0.014, P["白漆木"], 8))
        px, py = T(-0.14, 0)
        parts.append(flower("背花", (px, py, F + 0.5), 0.055, P["瓷粉"], P["花心"],
                            (math.cos(math.radians(face)), math.sin(math.radians(face)), 0), 5, 0.25, 2))
        parts.append(tube("中", [(px, py, F + 0.27), (px, py, F + 0.5)], 0.008, P["白漆木"], 6))
        for o_ in parts:
            kit().apply_modifiers(o_)
        o = J(parts, nm)
        tg(o, r, lab, float_ok=False, collide=True)
    chair(cx, cy + 0.45, 270, "F2RA_茶会椅_1", "玩偶的小椅子")
    chair(cx + 0.44, cy, 180, "F2RA_茶会椅_2", "玩偶的小椅子")
    chair(cx, cy - 0.45, 90, "F2RA_茶会椅_3", "妹妹的小椅子")
    kit().place("plush_teddy_brown", (cx, cy + 0.44, F + 0.3), G["facing_rot"](270), scale=0.82, room=r, label_zh="泰迪熊在喝下午茶")
    kit().place("plush_unicorn", (cx + 0.43, cy, F + 0.3), G["facing_rot"](180), scale=0.9, room=r, label_zh="独角兽在喝下午茶")


# ------------------------------------------------------------------ 妹妹房：挂着的舞裙
def dresses(xw, ys, r):
    """xw = 墙面 x。"""
    F = G["F"]
    P = PAL()
    J = G["join"]
    n = len(ys)
    rail = [kit().beveled_box((0.025, ys[-1] - ys[0] + 0.36, 0.09), (xw + 0.0125, (ys[0] + ys[-1]) / 2, F + 1.36), None, P["白漆木"],
                              "板", width=0.006)]
    kit().apply_modifiers(rail[0])
    for y in ys:
        rail.append(tube("钩", [(xw + 0.02, y, F + 1.36), (xw + 0.16, y, F + 1.36), (xw + 0.17, y, F + 1.39)], 0.008, P["金饰"], 6))
        rail.append(ball("钮", (xw + 0.17, y, F + 1.393), 0.014, P["金饰"], 8))
    tg(J(rail, "F2RA_舞裙挂板"), r, "墙上挂衣板（短挂钩，没有绳）", role="wall_mounted")
    cols = (("瓷粉", "粉色"), ("彩虹紫", "彩虹紫"), ("瓷薄荷", "薄荷"))
    for i, y in enumerate(ys):
        bod_m, skirt_m = cols[i % 3]
        x = xw + 0.16
        pieces = []
        hanger = tube("衣架", [(x, y - 0.11, F + 1.27), (x, y, F + 1.32), (x, y + 0.11, F + 1.27)], 0.006, P["金饰"], 6)
        pieces.append(hanger)
        pieces.append(tube("衣钩", [(x, y, F + 1.32), (x, y, F + 1.37)], 0.004, P["金饰"], 5))
        bod = kit().lathe([(0.062, 0), (0.075, 0.07), (0.095, 0.16), (0.09, 0.2), (0.05, 0.22)], 14, (x, y, F + 1.05), None,
                          P[skirt_m], "胸衣")
        bod.scale = (0.55, 1.05, 1.0)
        pieces.append(bod)
        for lay, (h, r1, dz) in enumerate(((0.34, 0.2, 0.0), (0.28, 0.215, 0.015), (0.2, 0.2, 0.03))):
            def sk(u, v, h=h, r1=r1, dz=dz, lay=lay):
                th = 2 * math.pi * u
                t = 1 - v
                rr = 0.062 + (r1 - 0.062) * t ** 0.75 + 0.025 * t * math.sin(th * 9 + lay * 2)
                return (x + rr * 0.55 * math.cos(th), y + rr * math.sin(th), F + 1.06 + dz - h * t + 0.012 * t * math.sin(th * 13))
            pieces.append(surface("裙", 24, 4, sk, P[skirt_m] if lay != 1 else P["纱帐"], closed_u=True))
        pieces.append(tube("腰带", [(x + 0.064 * 0.55 * math.cos(a), y + 0.064 * math.sin(a), F + 1.062)
                                   for a in [2 * math.pi * k / 16 for k in range(16)]], 0.012, P["金线"], 5, True))
        for k in range(3):
            pieces.append(flower("襟花", (x + 0.056, y - 0.035 + 0.035 * k, F + 1.21 - 0.012 * (k % 2)), 0.022, P["糖霜"], P["花心"],
                                 (1, 0, 0.3), 5, 0.4, 2))
        for o_ in pieces:
            kit().apply_modifiers(o_)
        o = J(pieces, "F2RA_舞裙_%d" % i)
        tg(o, r, ("粉色舞裙", "淡紫舞裙", "薄荷舞裙")[i % 3], role="wall_mounted", clickable=True, x_wear="body")
        set_origin(o, (x, y, F + 1.27))


def open_book(name, c, yaw, m_pages, m_cover, r, label, w=0.19, d=0.26):
    cz = c[2]
    T = G["TR"](c[0], c[1], yaw)
    verts, faces, uvs = [], [], []
    for sg in (-1, 1):
        base = len(verts)
        for j in range(7):
            u = j / 6
            lx = sg * w * u
            zz = cz + 0.012 + 0.028 * math.sin(math.pi * min(1, u * 1.15)) * (1 - 0.4 * u)
            for k, ly in enumerate((-d / 2, d / 2)):
                x, y = T(lx, ly)
                verts.append((x, y, zz))
                uvs.append((0.5 + sg * u * 0.48, 0.05 if k == 0 else 0.95))
        for j in range(6):
            a = base + 2 * j
            q = (a, a + 2, a + 3, a + 1) if sg > 0 else (a, a + 1, a + 3, a + 2)
            faces.append(q)
    pages = obj_from(name + "_页", verts, faces, m_pages, uvs)
    cover = kit().box((w * 2 + 0.02, d + 0.016, 0.01), (c[0], c[1], cz), (0, 0, yaw), m_cover, name + "_封", anchor="bottom")
    o = G["join"]([cover, pages], name)
    tg(o, r, label)
    return o


# ------------------------------------------------------------------ 主卧
def tufted_headboard(xface, yc, w, zlo, h_side, h_top, r):
    """扣钉软包床头：拱顶，菱形格鼓包 + 扣子，面朝 +x。"""
    F = G["F"]
    P = PAL()
    n_u, n_v = 40, 28
    cell_w, cell_h = 0.29, 0.26

    def topz(u):
        return h_side + (h_top - h_side) * math.sin(math.pi * u) ** 0.85

    def fn(u, v):
        y = yc - w / 2 + w * u
        z = zlo + (topz(u) - zlo) * v
        a = (y - yc) / cell_w + (z - zlo) / cell_h
        b = (y - yc) / cell_w - (z - zlo) / cell_h
        puff = (abs(math.sin(math.pi * a)) * abs(math.sin(math.pi * b))) ** 0.45
        edge = min(1.0, min(u, 1 - u) * w / 0.09, (1 - v) * (topz(u) - zlo) / 0.09)
        x = xface - 0.05 + 0.055 * edge + 0.042 * puff * edge
        return (x, y, F + z)
    o = surface("F2RA_床头软包", n_u, n_v, fn, P["丝绒玫瑰灰"])
    tg(o, r, "扣钉软包床头", clickable=True)
    btn = []
    for i in range(-8, 9):
        for j in range(-12, 13):
            y = yc + (i + j) * cell_w / 2
            z = zlo + (i - j) * cell_h / 2
            u = (y - (yc - w / 2)) / w
            if not (0.06 < u < 0.94) or not (zlo + 0.05 < z < topz(u) - 0.07):
                continue
            btn.append(ball("扣", (xface + 0.018, y, F + z), 0.017, P["香槟丝绒"], 6, 0.8))
    tg(G["join"](btn, "F2RA_床头软包扣子"), r, "软包扣子")
    pts = [(xface - 0.005, yc - w / 2, F + zlo)]
    for k in range(29):
        u = k / 28
        pts.append((xface - 0.005, yc - w / 2 + w * u, F + topz(u)))
    pts.append((xface - 0.005, yc + w / 2, F + zlo))
    tg(tube("F2RA_床头雕花木框", pts, 0.036, P["胡桃木"], 8), r, "胡桃木拱形床头框")
    crest = [flower("冠花", (xface + 0.02, yc, F + h_top + 0.04), 0.075, P["金线"], P["金线"], (1, 0, 0), 8, 0.35)]
    for sg in (-1, 1):
        crest.append(tube("卷", [(xface + 0.01, yc + sg * 0.05, F + h_top + 0.04), (xface + 0.01, yc + sg * 0.17, F + h_top + 0.075),
                                (xface + 0.01, yc + sg * 0.27, F + h_top + 0.02), (xface + 0.01, yc + sg * 0.22, F + h_top - 0.005)],
                          0.012, P["金线"], 6, False, 0.005))
    tg(G["join"](crest, "F2RA_床头金色卷草"), r, "床头顶上的金色花")


def master_bedding(xh, yc, r):
    """床垫以上：有褶的被子、翻边、枕头、搭毯、托盘早餐、翻开的书。xh = 床头内侧 x。"""
    F = G["F"]
    P = PAL()
    J = G["join"]
    zt = F + 0.70
    duv = drape_top("F2RA_被子", xh + 0.62, xh + 2.16, yc - 0.9, yc + 0.9, zt + 0.02, 0.0, 0.0, P["床品米"], 0.026, 9, 28, 30, 0.0)
    tg(duv, r, "蓬松有褶的被子")
    for sg in (-1, 1):
        def sd(u, v, sg=sg):                       # v=1 接在被面边上，v=0 是下沿
            x = xh + 0.62 + 1.54 * u
            d = 1 - v
            fold = 0.028 * math.sin(u * 29 + sg) * d
            z = zt + 0.02 - 0.34 * d ** 1.15 + 0.014 * math.sin(u * 9) * d
            return (x, yc + sg * (0.9 + 0.065 * math.sin(min(1.0, d * 2.2) * math.pi / 2) + fold), z)
        tg(surface("F2RA_被子垂边_%d" % sg, 26, 5, sd, P["床品米"]), r, "被子")

    prof = ((-0.01, -0.01), (-0.03, 0.02), (0.0, 0.052), (0.07, 0.07), (0.17, 0.068), (0.26, 0.056), (0.31, 0.036), (0.3, 0.012))

    def turn(u, v):
        y = yc - 0.95 + 1.9 * u
        k = v * (len(prof) - 1)
        i = min(int(k), len(prof) - 2)
        t = k - i
        dx = prof[i][0] * (1 - t) + prof[i + 1][0] * t
        dz = prof[i][1] * (1 - t) + prof[i + 1][1] * t
        over = max(0.0, abs(y - yc) - 0.88)              # 两头顺着床边往下垂
        dz *= max(0.35, 1.0 - over * 6)
        return (xh + 0.57 + dx + 0.012 * math.sin(y * 9), y, zt + 0.022 + dz + 0.007 * math.sin(y * 17) - over * 1.4)
    tg(surface("F2RA_被子翻边", 24, 7, turn, P["床品白"]), r, "白色被头翻边")
    for sg in (-1, 1):
        tg(pillow("F2RA_大枕_%d" % sg, (xh + 0.28, yc + sg * 0.45, zt + 0.24), (0.52, 0.74, 0.22), P["床品白"], (0, 68, sg * 3)), r,
           "大枕头")
        tg(pillow("F2RA_靠枕_%d" % sg, (xh + 0.47, yc + sg * 0.34, zt + 0.19), (0.4, 0.5, 0.17), P["丝绒鼠尾草"], (0, 66, -sg * 7)), r,
           "丝绒靠枕")
    tg(pillow("F2RA_腰枕", (xh + 0.64, yc, zt + 0.12), (0.22, 0.6, 0.18), P["丝绒玫瑰灰"], (0, 40, 0), 8, 14), r, "腰枕")
    # 针织搭毯：横在床尾，两边垂下来带流苏
    thr = drape_top("F2RA_床尾毯", xh + 1.55, xh + 2.0, yc - 0.93, yc + 0.93, zt + 0.062, 0.0, 0.34, P["针织玫瑰"], 0.012, 12, 12, 40,
                    0.34)
    tg(thr, r, "针织搭毯")
    fr = [fringe("须", (xh + 1.56, yc - 1.01), (xh + 1.99, yc - 1.01), zt - 0.28, 0.08, P["针织奶油"], 26),
          fringe("须", (xh + 1.56, yc + 1.01), (xh + 1.99, yc + 1.01), zt - 0.28, 0.08, P["针织奶油"], 26)]
    tg(J(fr, "F2RA_床尾毯垂"), r, "搭毯流苏")
    # 床上托盘早餐 + 翻开的书
    tx, ty = xh + 1.22, yc + 0.4
    z = zt + 0.085
    tray = [kit().box((0.34, 0.48, 0.016), (tx, ty, z), (0, 0, 12), P["胡桃木"], "盘", anchor="bottom")]
    for dy in (-0.23, 0.23):
        tray.append(tube("把", [(tx - 0.07, ty + dy, z + 0.016), (tx - 0.05, ty + dy, z + 0.055), (tx + 0.05, ty + dy, z + 0.055),
                               (tx + 0.07, ty + dy, z + 0.016)], 0.006, P["金饰"], 5))
    for dx, dy in ((-0.06, -0.09), (0.04, 0.05)):
        tray.append(kit().cylinder(0.055, 0.006, (tx + dx, ty + dy, z + 0.016), None, P["花瓶白"], "碟", segments=16))
        tray.append(kit().lathe([(0, 0), (0.022, 0), (0.038, 0.055), (0.033, 0.055), (0.02, 0.012), (0, 0.012)], 14,
                                (tx + dx, ty + dy, z + 0.022), None, P["花瓶白"], "杯"))
        tray.append(kit().cylinder(0.031, 0.002, (tx + dx, ty + dy, z + 0.064), None, P["茶水"], "茶", segments=14))
    tray.append(kit().lathe([(0, 0), (0.022, 0), (0.016, 0.08), (0.022, 0.09), (0, 0.09)], 12, (tx - 0.09, ty + 0.14, z + 0.016), None,
                            P["玻璃瓶"], "瓶"))
    tray.append(flower("玫瑰", (tx - 0.09, ty + 0.14, z + 0.15), 0.04, P["瓷粉"], P["瓷粉"], (0.3, 0, 1), 7, 0.9))
    tray.append(tube("梗", [(tx - 0.09, ty + 0.14, z + 0.03), (tx - 0.09, ty + 0.14, z + 0.15)], 0.003, P["叶绿"], 5))
    for o_ in tray:
        kit().apply_modifiers(o_)
    tg(J(tray, "F2RA_床上早餐托盘"), r, "床上的早餐托盘和一朵玫瑰")
    open_book("F2RA_床上翻开的书", (xh + 1.1, yc - 0.35, zt + 0.07), 8, P["图纸"], P["丝绒玫瑰灰"], r, "翻开的画册（里面是城堡图）")


def bench_shawl(x, yc, r):
    F = G["F"]
    P = PAL()

    def fn(u, v):
        s = v * 0.92
        yy = yc - 0.52 + 0.34 * u + 0.05 * v
        if s < 0.4:
            xx, zz = x - 0.21 + s, F + 0.502 + 0.008 * math.sin(u * 17 + v * 9)
        else:
            xx, zz = x + 0.19 + 0.02 * math.sin(u * 14) * (s - 0.4) * 3, F + 0.502 - (s - 0.4) * 0.78
        return (xx, yy, zz)
    a = surface("披", 12, 18, fn, P["针织奶油"])
    b = fringe("须", (x + 0.195, yc - 0.47), (x + 0.195, yc - 0.13), F + 0.1, 0.07, P["针织奶油"], 22)
    o = G["join"]([a, b], "F2RA_凳上披肩")
    tg(o, r, "床尾凳上搭着的披肩")


def gift(xn, yn, ztop, r):
    """孩子送给爸爸妈妈的礼物：手画城堡图纸（立在小画架上）+ 卡片。面朝 +x。"""
    P = PAL()
    J = G["join"]
    w, h = 0.36, 0.255
    lean = 0.05
    fx = xn - 0.03
    pts = [(fx + lean, yn + w / 2, ztop + 0.02), (fx + lean, yn - w / 2, ztop + 0.02), (fx, yn - w / 2, ztop + 0.02 + h),
           (fx, yn + w / 2, ztop + 0.02 + h)]
    dr = quad("画", [pts[1], pts[0], pts[3], pts[2]], P["图纸"])
    frame = []
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        frame.append(tube("框", [pts[a], pts[b]], 0.009, P["金线"], 6))
    back = obj_from("背", [(p[0] - 0.006, p[1], p[2]) for p in pts], [(0, 1, 2, 3)], P["胡桃木"], None, False)
    leg = tube("撑", [(fx + 0.005, yn, ztop + 0.18), (fx - 0.07, yn, ztop + 0.006)], 0.006, P["胡桃木"], 5)
    o = J([dr] + frame + [back, leg], "F2RA_礼物城堡图纸")
    tg(o, r, "孩子手画的城堡图纸（送给爸爸妈妈）", clickable=True)
    cw, ch = 0.2, 0.144
    cx = xn + 0.1
    cy = yn + 0.11
    front = [(cx + 0.035, cy - cw / 2, ztop), (cx + 0.035, cy + cw / 2, ztop), (cx, cy + cw / 2, ztop + ch), (cx, cy - cw / 2, ztop + ch)]
    c1 = quad("卡", front, P["卡片"])
    c2 = obj_from("卡背", [(cx - 0.035, cy - cw / 2, ztop), (cx - 0.035, cy + cw / 2, ztop), (cx, cy + cw / 2, ztop + ch),
                         (cx, cy - cw / 2, ztop + ch)], [(3, 2, 1, 0)], P["糖霜"], None, False)
    o = J([c1, c2], "F2RA_礼物卡片")
    tg(o, r, "卡片：送给爸爸妈妈", clickable=True)


def dresser_top(x, y, z, r):
    """五斗柜当梳妆台：香水瓶、首饰盒、小镜盘。"""
    P = PAL()
    J = G["join"]
    for i, (dx, h, rr, m) in enumerate(((-0.3, 0.12, 0.035, "玻璃瓶"), (-0.21, 0.085, 0.045, "瓷粉"), (-0.12, 0.14, 0.025, "玻璃瓶"),
                                        (-0.04, 0.07, 0.038, "瓷薄荷"))):
        bottles = []
        bottles.append(kit().lathe([(0, 0), (rr, 0), (rr * 1.05, h * 0.5), (rr * 0.4, h * 0.72), (rr * 0.32, h * 0.85), (0, h * 0.85)],
                                   12, (x + dx, y, z + 0.012), None, P[m], "瓶"))
        bottles.append(ball("盖", (x + dx, y, z + 0.012 + h * 0.93), rr * 0.5, P["金线"], 8))
        for o_ in bottles:
            kit().apply_modifiers(o_)
        tg(J(bottles, "F2RA_主卧香水瓶_%d" % i), r, "香水瓶", float_ok=True)
    tg(kit().cylinder(0.24, 0.012, (x - 0.17, y, z), None, P["金线"], "F2RA_主卧香水托盘", segments=24), r, "香水托盘")
    box = [kit().beveled_box((0.24, 0.16, 0.07), (x + 0.22, y, z), None, P["丝绒玫瑰灰"], "盒", anchor="bottom", width=0.015)]
    box.append(kit().box((0.23, 0.15, 0.012), (x + 0.22, y - 0.09, z + 0.11), (62, 0, 0), P["丝绒玫瑰灰"], "盖"))
    for i in range(14):
        a = i * 0.9
        box.append(ball("珠", (x + 0.22 + 0.06 * math.cos(a), y + 0.025 * math.sin(a), z + 0.076), 0.009, P["花瓶白"] if i % 3 else P["金线"], 8))
    for o_ in box:
        kit().apply_modifiers(o_)
    tg(J(box, "F2RA_主卧首饰盒"), r, "首饰盒（开着，里面是珍珠项链）")


# ------------------------------------------------------------------ 衣帽间：真衣服、真鞋
def garment(c, rot_deg, hh, rnd):
    """衣架上一件衣服：肩、身、下摆，带一点厚和褶。c=(x,y,z顶)；rot_deg 沿衣柜深度方向。"""
    wsh = 0.44
    out = [(-0.05, 0.0), (-wsh / 2, -0.07), (-wsh / 2 + 0.015, -0.2), (-0.17, -0.18), (-0.19, -hh * 0.55), (-0.22, -hh),
           (0.22, -hh), (0.19, -hh * 0.55), (0.17, -0.18), (wsh / 2 - 0.015, -0.2), (wsh / 2, -0.07), (0.05, 0.0)]
    n = len(out)
    ca, sa = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    tw = rnd.uniform(-0.012, 0.012)
    verts = []
    for side in (-1, 1):
        for (u, z) in out:
            t = 0.014 + 0.008 * min(1, -z / max(0.1, hh))
            wav = tw * (-z / hh) + 0.006 * math.sin(u * 40 + z * 7)
            lx, ly = side * t + wav, u * (1 + rnd.uniform(-0.03, 0.03))
            verts.append((c[0] + lx * ca - ly * sa, c[1] + lx * sa + ly * ca, c[2] + z))
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    return verts, faces


def shoe(c, rot_deg, rnd):
    """一只鞋：鞋底轮廓拉起，前圆后跟高。"""
    ca, sa = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    rings = ((0.0, 1.0, 0), (0.045, 0.95, -0.008), (0.068, 0.45, -0.05))
    n = 8
    verts, faces = [], []
    for z, s, shift in rings:
        for k in range(n):
            a = 2 * math.pi * k / n
            u = 0.042 * s * math.cos(a) * (1.1 if math.sin(a) > 0 else 0.9)
            v = 0.12 * s * math.sin(a) + shift
            verts.append((c[0] + u * ca - v * sa, c[1] + u * sa + v * ca, c[2] + z))
    for j in range(len(rings) - 1):
        for k in range(n):
            k1 = (k + 1) % n
            faces.append((j * n + k, j * n + k1, (j + 1) * n + k1, (j + 1) * n + k))
    faces.append(tuple(range(n))[::-1])
    faces.append(tuple((len(rings) - 1) * n + k for k in range(n)))
    return verts, faces


def merged(name, parts, m, smooth=False):
    vs, fs = [], []
    for v, f in parts:
        b = len(vs)
        vs += v
        fs += [tuple(i + b for i in q) for q in f]
    return outward(obj_from(name, vs, fs, m, None, smooth))


# ------------------------------------------------------------------ 浴缸水
def tub_water(tub_obj, r):
    """浴缸里浅浅一层水（≤0.05 m）+ 花瓣。"""
    P = PAL()
    bpy.context.view_layer.update()
    objs = [tub_obj] + list(tub_obj.children_recursive)
    pts = []
    for o in objs:
        if o.type == "MESH":
            pts += [o.matrix_world @ v.co for v in o.data.vertices]
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2
    cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc = bpy.context.scene.ray_cast(dg, Vector((cx, cy, G["F"] + 0.5)), Vector((0, 0, -1)))[:2]
    zb = loc.z if hit and loc.z < G["F"] + 0.4 else G["F"] + 0.12
    zw = zb + 0.045
    tang = math.radians(101.25)

    def fn(u, v):
        th = 2 * math.pi * u
        k = v
        best = 0.0
        d = Vector((math.cos(th + tang), math.sin(th + tang), 0))
        h2, l2 = bpy.context.scene.ray_cast(dg, Vector((cx, cy, zw + 0.002)), d)[:2]
        best = (l2 - Vector((cx, cy, zw + 0.002))).length if h2 else 0.3
        best = min(best, 0.8) * 0.995
        return (cx + d.x * best * k, cy + d.y * best * k, zw)
    o = surface("F2RA_浴缸水", 32, 2, fn, P["水面"], closed_u=True)
    tg(o, r, "浴缸里浅浅的温水", role="water", x_depth_m=0.045)
    rnd = random.Random(8)
    petals = []
    for i in range(16):
        a, d = rnd.uniform(0, 6.28), rnd.uniform(0.02, 0.2)
        x = cx + math.cos(a) * d * 0.7 + math.cos(tang) * rnd.uniform(-0.35, 0.35)
        y = cy + math.sin(a) * d * 0.7 + math.sin(tang) * rnd.uniform(-0.35, 0.35)
        petals.append(flower("瓣", (x, y, zw + 0.002), 0.025, P["瓷粉"] if i % 3 else P["糖霜"], P["糖霜"], (0, 0, 1), 3, 0.35, 2))
    tg(G["join"](petals, "F2RA_浴缸花瓣"), r, "水上的玫瑰花瓣")
    return zb, zw


# ------------------------------------------------------------------ 叠好的衣服、筒灯、量高度
def folded(c, rot_deg, rnd):
    ca, sa = math.cos(math.radians(rot_deg + rnd.uniform(-5, 5))), math.sin(math.radians(rot_deg + rnd.uniform(-5, 5)))
    verts, faces = [], []
    for dz, ins in ((-0.022, 0.006), (0.022, 0.014)):
        hx, hy, k = 0.14 - ins, 0.16 - ins, 0.035
        for u, v in ((-hx + k, -hy), (hx - k, -hy), (hx, -hy + k), (hx, hy - k), (hx - k, hy), (-hx + k, hy), (-hx, hy - k),
                     (-hx, -hy + k)):
            verts.append((c[0] + u * ca - v * sa, c[1] + u * sa + v * ca, c[2] + dz))
    for j in range(1):
        for i in range(8):
            i1 = (i + 1) % 8
            faces.append((j * 8 + i, j * 8 + i1, (j + 1) * 8 + i1, (j + 1) * 8 + i))
    faces.append(tuple(range(8))[::-1])
    faces.append(tuple(range(8, 16)))
    return verts, faces


def hangers(name, pts, r):
    """pts: [(x, y, z杆, 朝向度)]。每件衣服一个金色衣架和小钩。"""
    P = PAL()
    parts = []
    for x, y, z, rot in pts:
        ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        parts.append(tube("架", [(x + 0.2 * sa, y - 0.2 * ca, z - 0.1), (x, y, z - 0.03), (x - 0.2 * sa, y + 0.2 * ca, z - 0.1)],
                          0.005, P["金饰"], 4))
        parts.append(tube("钩", [(x, y, z - 0.03), (x, y, z + 0.022)], 0.003, P["金饰"], 4))
    if parts:
        o = G["join"](parts, name)
        tg(o, r, "金色衣架")


def downlight(name, x, y, r):
    """看得见的嵌顶筒灯（一盏灯配一个灯光）。"""
    C = G["C"]
    P = PAL()
    ring = kit().lathe([(0.085, 0.0), (0.08, -0.012), (0.062, -0.006), (0.062, 0.0)], 20, (x, y, C), None, P["镀铬"], "圈")
    face = kit().cylinder(0.062, 0.004, (x, y, C - 0.006), None, P["灯泡"], "面", segments=20)
    o = G["join"]([ring, face], name)
    tg(o, r, "嵌顶筒灯", role="light")


def top_z(x, y, zfrom, default):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc = bpy.context.scene.ray_cast(dg, Vector((x, y, zfrom)), Vector((0, 0, -1)))[:2]
    return loc.z if hit else default


def paint_trim(coll):
    """公共件做的护墙板、踢脚、线脚、门套原来是纯色白漆，换成带纹理的白漆木。"""
    n = 0
    seen = set()
    for o in kit()._objs(coll):
        if o.type != "MESH" or not o.name.startswith(("F2RA_护墙板", "F2RA_窗下护墙板", "F2RA_踢脚", "F2RA_顶角线", "F2RA_门套")):
            continue
        if o.data.name in seen:
            continue
        seen.add(o.data.name)
        hit = False
        for i, m in enumerate(o.data.materials):
            if not m or not m.node_tree or any(nd.type == "TEX_IMAGE" for nd in m.node_tree.nodes):
                continue
            bs = m.node_tree.nodes.get("Principled BSDF")
            if bs is None:
                continue
            c = bs.inputs["Base Color"].default_value
            if bs.inputs["Metallic"].default_value < 0.5 and (c[0] + c[1] + c[2]) / 3 > 0.45:
                o.data.materials[i] = PAL()["白漆木"]
                hit = True
                n += 1
        if hit:
            kit().uv_world_box(o)
    kit().log("护墙板、线脚换带纹理白漆 %d 处" % n)


# ------------------------------------------------------------------ 导出：贴图大小
def _imgs(m):
    return [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if m and m.node_tree else []


def shrink_asset_textures(coll):
    """网页版：素材自带贴图保留但缩小（地毯 1K，家具 512，玩偶和小件 256）。"""
    done = set()
    for o in kit()._objs(coll):
        if o.type != "MESH":
            continue
        a = str(o.get("asset") or "")
        lim = 1024 if a == "rug_persian" else (512 if a.startswith(("armchair", "nightstand", "dresser", "frame")) else 256)
        for m in o.data.materials:
            if not m or m.name.startswith("F2RA_T_"):
                continue
            for n in _imgs(m):
                img = n.image
                if img.name in done or img.size[0] == 0:
                    continue
                done.add(img.name)
                w, h = img.size
                if max(w, h) > lim:
                    k = lim / max(w, h)
                    img.scale(max(1, int(w * k)), max(1, int(h * k)))
                    img.pack()
    kit().log("网页版：素材贴图缩小后保留 %d 张" % len(done))


def mobile_textures(coll):
    """手机版：底色图减半（小件 ≤256），去掉法线和粗糙图。"""
    mats, imgs = {}, {}
    for o in kit()._objs(coll):
        if o.type != "MESH":
            continue
        for i, m in enumerate(o.data.materials):
            if not _imgs(m):
                continue
            if m.name not in mats:
                m2 = m.copy()
                m2.name = m.name + "_手机"
                nt = m2.node_tree
                bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bs is None:
                    mats[m.name] = m
                    continue
                rough = 0.07 if "大理石" in m.name else 0.7      # v6：石头地手机档也要有倒影（电脑档光滑图均值 0.067）
                for sock, val in (("Normal", None), ("Roughness", rough), ("Metallic", 0.0)):
                    s = bs.inputs[sock]
                    for l in list(s.links):
                        nt.links.remove(l)
                        if val is not None:
                            s.default_value = val
                keep = set()
                for sock in ("Base Color", "Alpha"):
                    for l in bs.inputs[sock].links:
                        keep.add(l.from_node.name)
                for n in list(nt.nodes):
                    if n.type == "NORMAL_MAP" or (n.type in ("TEX_IMAGE", "SEPARATE_COLOR") and n.name not in keep
                                                  and keep):
                        nt.nodes.remove(n)
                for n in _imgs(m2):
                    img = n.image
                    if img.name not in imgs:
                        im2 = img.copy()
                        im2.name = img.name + "_手机"
                        w, h = img.size
                        k = min(0.5, 256 / max(1, max(w, h))) if max(w, h) <= 512 else 512 / max(w, h)
                        im2.scale(max(4, int(w * k)), max(4, int(h * k)))
                        im2.pack()
                        imgs[img.name] = im2
                    n.image = imgs[img.name]
                mats[m.name] = m2
            o.data.materials[i] = mats[m.name]
    kit().log("手机版：贴图材质 %d 个，图 %d 张" % (len(mats), len(imgs)))


# ------------------------------------------------------------------ 游戏：能拿、能坐、能蹦、能开的节点
def _verts(o):
    bpy.context.view_layer.update()
    pts = []
    for q in [o] + list(o.children_recursive):
        if q.type == "MESH":
            mw = q.matrix_world
            pts += [mw @ v.co for v in q.data.vertices]
    return pts


def set_origin(o, p):
    """原点挪到世界坐标 p，模型和子物体都不动。"""
    p = Vector(p)
    bpy.context.view_layer.update()
    kids = [(c, c.matrix_world.copy()) for c in o.children]
    mw = o.matrix_world.copy()
    if o.type == "MESH":
        if o.modifiers:
            kit().apply_modifiers(o)
        if o.data.users > 1:
            o.data = o.data.copy()
        local = mw.inverted() @ p
        o.data.transform(Matrix.Translation(-local))
    mw.translation = p
    o.matrix_world = mw
    bpy.context.view_layer.update()
    for c, cm in kids:
        c.matrix_world = cm


def bottom_origin(o):
    pts = _verts(o)
    if not pts:
        return
    set_origin(o, ((min(p.x for p in pts) + max(p.x for p in pts)) / 2,
                   (min(p.y for p in pts) + max(p.y for p in pts)) / 2, min(p.z for p in pts)))


# 名字开头 → 能拿
GRAB = ("F2RA_帐篷床枕", "F2RA_帐篷床小方枕", "F2RA_大枕_", "F2RA_靠枕_", "F2RA_腰枕", "F2RA_帐篷靠枕", "F2RA_茶会茶壶",
        "F2RA_茶会茶杯_", "F2RA_茶会点心架", "F2RA_茶会蛋糕_", "F2RA_主卧香水瓶_", "F2RA_主卧首饰盒", "F2RA_香水瓶_",
        "F2RA_首饰盒", "F2RA_茶杯", "F2RA_玩具积木_", "F2RA_玩具皮球",
        "F2RA_画本", "F2RA_地毯上的画书", "F2RA_蜡笔_", "F2RA_地毯蜡笔_", "F2RA_床头书_摊开", "F2RA_礼物卡片",
        "F2RA_礼物城堡图纸", "F2RA_床上翻开的书", "F2RA_床上早餐托盘", "F2RA_浴缸香皂", "F2RA_浴缸蜡烛_")
SIT = ("F2RA_长凳", "F2RA_梳妆凳", "F2RA_圆软凳", "F2RA_洗手台边小凳", "F2RA_小踏凳", "F2RA_写字椅", "F2RA_白漆小木椅",
       "F2RA_茶会椅_", "F2RA_浴缸小凳")
BOUNCE = ("F2RA_床垫", "F2RA_帐篷床垫", "F2RA_帐篷软垫")


def game_nodes(coll):
    n = {"grab": 0, "sit": 0, "bounce": 0}
    for o in list(kit()._objs(coll)):
        nm = o.name
        if o.parent is not None and o.parent.get("asset"):
            continue
        a = str(o.get("asset") or "")
        if nm.startswith("F2RA_src_"):
            continue
        if a.startswith(("plush_", "toy_")) or nm.startswith(GRAB):
            key, k = "x_grab", "grab"
        elif a.startswith("armchair") or nm.startswith(SIT):
            key, k = "x_sit", "sit"
        elif nm.startswith(BOUNCE):
            key, k = "x_bounce", "bounce"
        else:
            continue
        bottom_origin(o)
        o[key] = True
        n[k] += 1
    kit().log("游戏节点：能拿 %d，能坐 %d，能蹦 %d（原点都在底部正中）" % (n["grab"], n["sit"], n["bounce"]))
    return n


# ------------------------------------------------------------------ 妹妹房大衣柜：门能开，里面小衣服小帽子
def _cloth_shape(name, c, outline, t, m, seed=1):
    """正面朝 +x 的一件小衣服：outline=[(左右y, 上下z)]，相对衣服顶中点。"""
    rnd = random.Random(seed)
    n = len(outline)
    verts = []
    for side in (-1, 1):
        for (u, z) in outline:
            wav = 0.008 * math.sin(u * 55 + seed) * min(1.0, -z / 0.2)
            verts.append((c[0] + side * t / 2 + wav, c[1] + u, c[2] + z))
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    return outward(obj_from(name, verts, faces, m, None, False))


def kid_clothes(kind, x, y, ztop, r):
    """一件挂在衣杆上的小衣服（带衣架），一件一个节点。"""
    P = PAL()
    J = G["join"]
    z = ztop - 0.07
    shapes = {
        "连衣裙": ([(-0.035, 0), (-0.09, -0.02), (-0.085, -0.08), (-0.055, -0.07), (-0.05, -0.17), (-0.105, -0.42), (0.105, -0.42),
                 (0.05, -0.17), (0.055, -0.07), (0.085, -0.08), (0.09, -0.02), (0.035, 0), (0, -0.035)], "瓷粉"),
        "外套": ([(-0.035, 0), (-0.09, -0.015), (-0.105, -0.25), (-0.078, -0.26), (-0.07, -0.11), (-0.078, -0.4), (0.078, -0.4),
                 (0.07, -0.11), (0.078, -0.26), (0.105, -0.25), (0.09, -0.015), (0.035, 0), (0, -0.07)], "彩虹红"),
        "背带裤": ([(-0.055, 0), (-0.035, 0), (-0.03, -0.13), (0.03, -0.13), (0.035, 0), (0.055, 0), (0.06, -0.13), (0.08, -0.19),
                  (0.08, -0.43), (0.012, -0.43), (0, -0.27), (-0.012, -0.43), (-0.08, -0.43), (-0.08, -0.19), (-0.06, -0.13)], "彩虹蓝"),
        "毛衣": ([(-0.035, 0), (-0.09, -0.02), (-0.108, -0.2), (-0.08, -0.215), (-0.068, -0.1), (-0.07, -0.27), (0.07, -0.27),
                 (0.068, -0.1), (0.08, -0.215), (0.108, -0.2), (0.09, -0.02), (0.035, 0), (0, -0.03)], "彩虹黄"),
        "斗篷": ([(-0.03, 0), (-0.06, -0.03), (-0.108, -0.38), (-0.07, -0.41), (-0.035, -0.385), (0, -0.415), (0.035, -0.385),
                 (0.07, -0.41), (0.108, -0.38), (0.06, -0.03), (0.03, 0)], "彩虹紫"),
    }
    outline, col = shapes[kind]
    parts = [_cloth_shape("衣", (x, y, z), outline, 0.034, P[col], len(kind) * 7 + int(y * 10))]
    parts.append(tube("架", [(x, y - 0.085, z - 0.015), (x, y, z + 0.025), (x, y + 0.085, z - 0.015)], 0.006, P["金饰"], 6))
    parts.append(tube("钩", [(x, y, z + 0.025), (x, y, ztop - 0.012), (x + 0.012, y, ztop + 0.01)], 0.004, P["金饰"], 5))
    fx = x + 0.024
    if kind == "连衣裙":
        parts.append(tube("带", [(fx, y - 0.052, z - 0.17), (fx, y + 0.052, z - 0.17)], 0.011, P["糖霜"], 6))
        parts.append(flower("花", (fx + 0.006, y, z - 0.17), 0.024, P["糖霜"], P["花心"], (1, 0, 0), 5, 0.3, 2))
    elif kind == "外套":
        for k in range(3):
            parts.append(ball("扣", (fx, y, z - 0.12 - 0.075 * k), 0.012, P["金线"], 8))
        for sg in (-1, 1):
            parts.append(tube("领", [(fx - 0.004, y + sg * 0.035, z), (fx + 0.004, y, z - 0.072)], 0.01, P["糖霜"], 6))
    elif kind == "背带裤":
        for sg in (-1, 1):
            parts.append(ball("扣", (fx, y + sg * 0.043, z - 0.125), 0.013, P["金线"], 8))
        parts.append(tube("袋", [(fx - 0.004, y - 0.03, z - 0.18), (fx, y, z - 0.215), (fx - 0.004, y + 0.03, z - 0.18)], 0.005,
                          P["糖霜"], 5))
    elif kind == "毛衣":
        for k in range(2):
            parts.append(tube("纹", [(fx - 0.004, y - 0.066, z - 0.13 - 0.06 * k), (fx - 0.004, y + 0.066, z - 0.13 - 0.06 * k)],
                              0.011, P["彩虹绿" if k else "彩虹橙"], 6))
    else:
        parts.append(ball("扣", (fx, y, z - 0.02), 0.018, P["金线"], 8))
        parts.append(flower("星", (fx, y, z - 0.2), 0.04, P["金线"], P["金线"], (1, 0, 0), 5, 0.1, 2))
    for o_ in parts:
        kit().apply_modifiers(o_)
    o = J(parts, "F2RA_小衣服_" + kind)
    tg(o, r, "小" + kind if kind != "背带裤" else "小背带裤", float_ok=True, clickable=True, x_wear="body")
    set_origin(o, (x, y, z))
    return o


def kid_hat(kind, x, y, z, r):
    """一顶小帽子，一顶一个节点。z = 帽子底。"""
    P = PAL()
    J = G["join"]
    L = lambda prof, m, seg=20, nm="帽": kit().lathe(prof, seg, (x, y, z), None, m, nm)
    parts = []
    if kind == "草帽":
        parts.append(L([(0, 0), (0.105, 0), (0.108, 0.008), (0.066, 0.014), (0.062, 0.07), (0.04, 0.088), (0, 0.092)], P["藤编"]))
        parts.append(L([(0.064, 0.016), (0.068, 0.02), (0.066, 0.04), (0.063, 0.04)], P["瓷粉"], 20, "带"))
        parts.append(flower("花", (x + 0.066, y, z + 0.032), 0.026, P["糖霜"], P["花心"], (1, 0, 0.2), 5, 0.3, 2))
    elif kind == "贝雷帽":
        parts.append(L([(0, 0), (0.06, 0), (0.092, 0.022), (0.085, 0.044), (0.045, 0.058), (0, 0.06)], P["彩虹红"]))
        parts.append(ball("球", (x, y, z + 0.072), 0.018, P["糖霜"], 8))
    elif kind == "皇冠":
        parts.append(L([(0.062, 0), (0.07, 0), (0.07, 0.03), (0.062, 0.03), (0.062, 0)], P["金线"], 20))
        for k in range(7):
            a = 2 * math.pi * k / 7
            px, py = x + 0.066 * math.cos(a), y + 0.066 * math.sin(a)
            parts.append(kit().lathe([(0.016, 0), (0.0, 0.048)], 6, (px, py, z + 0.028), None, P["金线"], "尖"))
            parts.append(ball("珠", (px, py, z + 0.082), 0.01, P["彩虹红" if k % 2 else "彩虹蓝"], 8))
    elif kind == "厨师帽":
        parts.append(L([(0, 0), (0.066, 0), (0.066, 0.05), (0.058, 0.056), (0.07, 0.085), (0.05, 0.118), (0, 0.128)], P["糖霜"]))
        for k in range(5):
            a = 2 * math.pi * k / 5
            parts.append(ball("褶", (x + 0.045 * math.cos(a), y + 0.045 * math.sin(a), z + 0.095), 0.038, P["糖霜"], 10))
        parts.append(L([(0.067, 0.008), (0.069, 0.012), (0.069, 0.026), (0.067, 0.03)], P["天蓝"] if "天蓝" in P else P["瓷薄荷"], 20, "带"))
    elif kind == "兔耳朵":
        parts.append(tube("箍", [(x, y + 0.07 * math.cos(a), z + 0.008 + 0.04 * math.sin(a)) for a in
                                 [math.pi * i / 10 for i in range(11)]], 0.009, P["瓷粉"], 8))
        for sg in (-1, 1):
            e = ball("耳", (x, y + sg * 0.032, z + 0.115), 0.028, P["床品白"], 10, 2.6)
            kit().apply_modifiers(e)
            parts.append(e)
            i_ = ball("芯", (x + 0.019, y + sg * 0.032, z + 0.115), 0.014, P["瓷粉"], 8, 3.4)
            kit().apply_modifiers(i_)
            parts.append(i_)
    else:
        parts.append(L([(0, 0), (0.078, 0), (0.08, 0.01), (0.07, 0.014), (0.0, 0.17)], P["彩虹紫"]))
        parts.append(ball("星", (x, y, z + 0.175), 0.02, P["金线"], 8))
        for k in range(4):
            a = k * 1.7
            h = 0.035 + 0.025 * k
            rr = 0.07 * (1 - h / 0.17) + 0.006
            parts.append(ball("点", (x + rr * math.cos(a), y + rr * math.sin(a), z + h), 0.009, P["金线"], 6))
    for o_ in parts:
        kit().apply_modifiers(o_)
    o = J(parts, "F2RA_小帽子_" + kind)
    tg(o, r, "小" + kind if kind.endswith("帽") else kind, float_ok=True, clickable=True, x_wear="head")
    set_origin(o, (x, y, z))
    return o


def sister_wardrobe(xw, wy0, r):
    """xw = 背板外面的 x；衣柜占 y∈[wy0, wy0+1.2]，正面朝 +x。"""
    F = G["F"]
    P = PAL()
    J = G["join"]
    W, D = 1.2, 0.56
    y1 = wy0 + W
    ym = wy0 + W / 2
    xf = xw + 0.01 + D

    def bx(sx, sy, sz, x, y, z, m, nm="件"):
        return kit().box((sx, sy, sz), (x, y, z), None, m, nm, anchor="bottom")
    body = [bx(0.02, W, 1.94, xw + 0.02, ym, F + 0.06, P["白漆木"]),
            bx(D, 0.03, 1.94, xw + 0.01 + D / 2, wy0 + 0.015, F + 0.06, P["白漆木"]),
            bx(D, 0.03, 1.94, xw + 0.01 + D / 2, y1 - 0.015, F + 0.06, P["白漆木"]),
            bx(D, W, 0.03, xw + 0.01 + D / 2, ym, F + 1.97, P["白漆木"]),
            bx(D, W, 0.04, xw + 0.01 + D / 2, ym, F + 0.06, P["白漆木"])]
    for zz in (0.36, 1.17):                                    # 两层放帽子的板
        body.append(bx(D - 0.04, W - 0.06, 0.022, xw + 0.01 + D / 2 - 0.01, ym, F + zz, P["白漆木"]))
    for yy in (wy0 + 0.05, y1 - 0.05):
        for xx in (xw + 0.06, xf - 0.05):
            body.append(kit().cylinder(0.025, 0.06, (xx, yy, F), None, P["金饰"], "脚", segments=10))
    bx_ = xw + 0.032                                           # 里面贴花鸟纸
    body.append(quad("里衬", [(bx_, y1 - 0.03, F + 0.1), (bx_, wy0 + 0.03, F + 0.1), (bx_, wy0 + 0.03, F + 1.97),
                             (bx_, y1 - 0.03, F + 1.97)], P["淡粉墙"], ((0, 0), (1.14, 0), (1.14, 1.87), (0, 1.87))))
    body.append(tube("杆", [(xw + 0.29, wy0 + 0.03, F + 1.07), (xw + 0.29, y1 - 0.03, F + 1.07)], 0.011, P["金饰"], 8))
    for o_ in body:
        kit().apply_modifiers(o_)
    wd = J(body, "F2RA_妹妹衣柜")
    tg(wd, r, "白色衣柜", float_ok=False, collide=True, clickable=True, x_note="顶部用防倾倒带固定在墙上")
    tg(G["cuboids"]("F2RA_衣柜顶冠", [(xw + 0.3, ym, F + 2.05, 0.6, W + 0.06, 0.1, 0)], P["奶白"]), r, "衣柜顶冠")
    for i, k in enumerate(("连衣裙", "外套", "背带裤", "毛衣", "斗篷")):
        kid_clothes(k, xw + 0.29, wy0 + 0.135 + i * 0.232, F + 1.07, r)
    for k, yy, zz in (("草帽", wy0 + 0.22, 1.192), ("皇冠", ym, 1.192), ("贝雷帽", y1 - 0.22, 1.192),
                      ("兔耳朵", wy0 + 0.32, 0.382), ("尖帽子", y1 - 0.32, 0.382), ("厨师帽", ym, 0.382)):
        kid_hat(k, xw + 0.33, yy, F + zz, r)
    doors = []
    for sg, hy, nm, deg in ((1, wy0 + 0.003, "南", -100), (-1, y1 - 0.003, "北", 100)):
        dw = W / 2 - 0.006
        yc = hy + sg * dw / 2
        slab = kit().beveled_box((0.024, dw, 1.9), (xf + 0.014, yc, F + 0.085), None, P["白漆木"], "门", anchor="bottom",
                                 width=0.005)
        knob = [ball("钮", (xf + 0.046, hy + sg * (dw - 0.05), F + 0.92), 0.022, P["金线"], 10),
                tube("颈", [(xf + 0.024, hy + sg * (dw - 0.05), F + 0.92), (xf + 0.04, hy + sg * (dw - 0.05), F + 0.92)],
                     0.008, P["金线"], 6)]
        pan = [kit().beveled_box((0.012, dw - 0.16, hh), (xf + 0.03, yc, F + zc), None, P["粉色"], "芯", width=0.004)
               for zc, hh in ((0.56, 0.74), (1.48, 0.8))]
        for o_ in [slab] + knob + pan:
            kit().apply_modifiers(o_)
        if nm == "南":
            d = J([slab] + knob, "F2RA_妹妹衣柜门_南")
            core = J(pan, "F2RA_衣柜门芯")
            tg(core, r, "粉色门芯", float_ok=True)
        else:
            d = J([slab] + knob + pan, "F2RA_妹妹衣柜门_北")
            core = None
        tg(d, r, "衣柜门（能开）", float_ok=True, clickable=True, x_open_deg=deg, x_open_axis="y")
        set_origin(d, (xf + 0.014, hy, F + 0.085))
        if core is not None:
            bpy.context.view_layer.update()
            cm = core.matrix_world.copy()
            core.parent = d
            core.matrix_world = cm
        doors.append(d)
    return doors


# ------------------------------------------------------------------ 圆浴室：浴缸边的毛巾架和小凳
def bath_corner(rack_xy, rack_face, stool_xy, r):
    F = G["F"]
    P = PAL()
    J = G["join"]
    T = G["TR"](rack_xy[0], rack_xy[1], rack_face)      # 局部 +x 朝屋子中间
    w = 0.66
    parts = []
    for ly in (-w / 2, w / 2):
        a, b = T(0.16, ly), T(-0.02, ly)
        c, d = T(-0.18, ly), T(0.0, ly)
        parts.append(tube("腿", [(a[0], a[1], F), (b[0], b[1], F + 1.02)], 0.018, P["胡桃木_浅"], 6))
        parts.append(tube("腿", [(c[0], c[1], F), (d[0], d[1], F + 1.02)], 0.018, P["胡桃木_浅"], 6))
    bars = ((-0.01, 1.02), (0.07, 0.58))
    for lx, z in bars:
        a, b = T(lx, -w / 2 - 0.02), T(lx, w / 2 + 0.02)
        parts.append(tube("杆", [(a[0], a[1], F + z), (b[0], b[1], F + z)], 0.015, P["胡桃木_浅"], 6))
    for o_ in parts:
        kit().apply_modifiers(o_)
    tg(J(parts, "F2RA_浴缸毛巾架"), r, "木头毛巾架", float_ok=False, collide=True)
    for i, (bar, ly0, ly1, m, front, back) in enumerate(((0, -0.27, 0.0, "毛巾粉", 0.52, 0.4), (0, 0.04, 0.28, "毛巾白", 0.44, 0.34))):
        lx, z = bars[bar]

        def fn(u, v, lx=lx, z=z, ly0=ly0, ly1=ly1, front=front, back=back):
            ly = ly0 + (ly1 - ly0) * u
            fold = 0.008 * math.sin(u * 13)
            if v < 0.4:                                   # 背面垂下
                k = v / 0.4
                px, pz = lx - 0.028 - fold * (1 - k), z - back * (1 - k)
            elif v < 0.6:                                 # 翻过横杆
                a_ = math.pi * (1 - (v - 0.4) / 0.2)
                px, pz = lx + 0.028 * math.cos(a_), z + 0.028 * math.sin(a_)
            else:
                k = (v - 0.6) / 0.4
                px, pz = lx + 0.028 + 0.035 * k + fold * k, z - front * k
            x, y = T(px, ly)
            return (x, y, F + pz)
        tg(surface("F2RA_架上毛巾_%d" % i, 8, 10, fn, P[m]), r, "搭着的毛巾", float_ok=True)
    sx, sy = stool_xy
    st = kit().lathe([(0, 0.0), (0.13, 0.0), (0.135, 0.03), (0.05, 0.06), (0.045, 0.3), (0.19, 0.33), (0.19, 0.37), (0, 0.375)], 36,
                     (sx, sy, F), None, P["胡桃木_浅"], "F2RA_浴缸小凳")
    tg(st, r, "浴缸边的小木凳", float_ok=False, collide=True)
    z = F + 0.375
    dish = kit().lathe([(0, 0), (0.055, 0), (0.07, 0.018), (0.062, 0.018), (0.05, 0.008), (0, 0.008)], 14, (sx - 0.06, sy - 0.04, z),
                       None, P["花瓶白"], "碟")
    soap = kit().beveled_box((0.075, 0.05, 0.03), (sx - 0.06, sy - 0.04, z + 0.008), (0, 0, 25), P["瓷粉"], "皂", anchor="bottom",
                             width=0.012)
    for o_ in (dish, soap):
        kit().apply_modifiers(o_)
    tg(J([dish, soap], "F2RA_浴缸香皂"), r, "香皂和皂碟", float_ok=True)
    for i, (dx, dy, h) in enumerate(((0.07, 0.03, 0.12), (0.01, 0.09, 0.08))):
        body = kit().cylinder(0.036, h, (sx + dx, sy + dy, z), None, P["糖霜"], "烛", segments=10)
        flame = kit().lathe([(0, 0), (0.008, 0.008), (0.006, 0.018), (0, 0.032)], 6, (sx + dx, sy + dy, z + h + 0.004), None,
                            P["星灯"], "火")
        for o_ in (body, flame):
            kit().apply_modifiers(o_)
        tg(J([body, flame], "F2RA_浴缸蜡烛_%d" % i), r, "香薰蜡烛", float_ok=True)


# ------------------------------------------------------------------ 玩具箱：盖子能开
def toy_chest(cx, yb, r):
    """藤编玩具箱：背面在 y=yb，正面朝 -y；要靠别的墙，建完用 turn_group 整组转。"""
    F = G["F"]
    P = PAL()
    J = G["join"]
    w, d, h = 0.56, 0.36, 0.34
    cy = yb - d / 2

    def bx(sx, sy, sz, x, y, z, m, nm="件"):
        return kit().box((sx, sy, sz), (x, y, z), None, m, nm, anchor="bottom")
    body = [bx(w, d, 0.03, cx, cy, F, P["藤编"]), bx(w, 0.025, h - 0.03, cx, cy - d / 2 + 0.0125, F + 0.03, P["藤编"]),
            bx(w, 0.025, h - 0.03, cx, cy + d / 2 - 0.0125, F + 0.03, P["藤编"])]
    for sg in (-1, 1):
        body.append(bx(0.025, d - 0.05, h - 0.03, cx + sg * (w / 2 - 0.0125), cy, F + 0.03, P["藤编"]))
    for zz in (0.05, h - 0.035):                      # 两道粉色编带
        body.append(bx(w + 0.008, 0.006, 0.028, cx, cy - d / 2 - 0.001, F + zz, P["瓷粉"]))
    body.append(flower("花", (cx, cy - d / 2 - 0.006, F + h / 2), 0.055, P["糖霜"], P["花心"], (0, -1, 0), 6, 0.3))
    for o_ in body:
        kit().apply_modifiers(o_)
    o = J(body, "F2RA_玩具箱")
    tg(o, r, "藤编玩具箱", float_ok=False, collide=True, clickable=True, x_note="背板用角码固定在墙上；盖子装缓降撑，不夹手")
    lid = [kit().beveled_box((w + 0.02, d + 0.01, 0.035), (cx, cy - 0.005, F + h), None, P["藤编"], "盖", anchor="bottom", width=0.012),
           kit().beveled_box((w - 0.08, d - 0.08, 0.028), (cx, cy - 0.005, F + h + 0.033), None, P["粉色"], "垫", anchor="bottom",
                             width=0.012)]
    for o_ in lid:
        kit().apply_modifiers(o_)
    ld = J(lid, "F2RA_玩具箱_盖")
    tg(ld, r, "玩具箱盖子（能开）", float_ok=True, clickable=True, x_open_deg=-95, x_open_axis="x")
    set_origin(ld, (cx, yb, F + h))
    z = F + 0.17                                      # 箱里垫高一层软垫，掀盖就看得见玩具
    tg(J([bx(w - 0.05, d - 0.05, 0.02, cx, cy, F + 0.15, P["瓷薄荷"])], "F2RA_玩具箱垫"), r, "软垫", float_ok=True)
    for i, (dx, dy, col) in enumerate(((-0.19, 0.08, "彩虹红"), (-0.19, -0.06, "彩虹蓝"), (-0.09, -0.09, "彩虹黄"), (-0.11, 0.02, "彩虹绿"))):
        b = kit().beveled_box((0.075, 0.075, 0.075), (cx + dx, cy + dy, z), None, P[col], "F2RA_玩具积木_%d" % i,
                              anchor="bottom", width=0.008)
        kit().apply_modifiers(b)
        tg(b, r, "积木", float_ok=True)
    tg(ball("F2RA_玩具皮球", (cx + 0.17, cy + 0.06, z + 0.078), 0.078, P["彩虹橙"], 36), r, "皮球", float_ok=True)
    车 = [bx(0.13, 0.065, 0.045, cx + 0.0, cy + 0.09, z + 0.02, P["彩虹红"]), bx(0.05, 0.065, 0.05, cx - 0.04, cy + 0.09, z + 0.065, P["彩虹蓝"]),
         kit().cylinder(0.018, 0.045, (cx + 0.035, cy + 0.09, z + 0.065), None, P["彩虹黄"], "囱", segments=36)]
    for sx in (-0.04, 0.04):
        for sy in (-0.038, 0.038):
            车.append(ball("轮", (cx + sx, cy + 0.09 + sy, z + 0.022), 0.022, P["金线"], 12))
    tg(J(车, "F2RA_玩具_小火车"), r, "小火车", float_ok=True)
    箭 = [kit().cylinder(0.032, 0.09, (cx + 0.03, cy - 0.09, z), None, P["糖霜"], "身", segments=36),
         kit().lathe([(0.032, 0), (0.022, 0.03), (0.0, 0.06)], 36, (cx + 0.03, cy - 0.09, z + 0.09), None, P["彩虹红"], "头"),
         ball("窗", (cx + 0.03, cy - 0.058, z + 0.055), 0.012, P["彩虹蓝"], 10)]
    tg(J(箭, "F2RA_玩具_火箭"), r, "小火箭", float_ok=True)
    圈 = [kit().cylinder(0.01, 0.145, (cx + 0.18, cy - 0.085, z), None, P["藤编"], "柱", segments=12)]
    for k, (rr, col) in enumerate(((0.055, "彩虹紫"), (0.047, "彩虹蓝"), (0.039, "彩虹黄"), (0.031, "彩虹红"))):
        圈.append(kit().cylinder(rr, 0.028, (cx + 0.18, cy - 0.085, z + 0.03 * k), None, P[col], "圈", segments=36))
    tg(J(圈, "F2RA_玩具_套圈"), r, "彩虹套圈", float_ok=True)
    棒 = [tube("杆", [(cx - 0.05, cy - 0.025, z + 0.012), (cx + 0.09, cy + 0.0, z + 0.075)], 0.009, P["粉色"], 8),
         flower("星", (cx + 0.1, cy + 0.002, z + 0.082), 0.04, P["金线"], P["花心"], (0, 0, 1), 5, 0.2)]
    tg(J(棒, "F2RA_玩具_魔法棒"), r, "魔法棒", float_ok=True)
    return ld


# ------------------------------------------------------------------ 路够不够宽（蛋形小人宽 0.72，要 0.80）
def path_check(coll, rid, targets, step=0.05, radius=0.45):
    """按房间多边形画格子。高 0.06~1.30 的大件按平面包围盒当障碍，从空地里最大的一片出发，看每个目标边上站不站得到人。"""
    F = G["F"]
    plan = G["plan"]
    poly = G["FACES"][rid][0]
    skip_role = ("floor", "wall", "ceiling", "wall_mounted", "hanging", "light", "trim")
    bpy.context.view_layer.update()
    rects, named = [], {}
    for o in kit()._objs(coll):
        if o.type != "MESH" or o.get("room") != rid or o.name.startswith("F2RA_src_"):
            continue
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        if not pts:
            continue
        bb = (min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts))
        named[o.name] = bb
        zs = [p.z for p in pts]
        if o.get("role") in skip_role or o.get("x_grab") or o.get("x_open_deg") or "门" in o.name:
            continue
        if max(zs) < F + 0.06 or min(zs) > F + 1.30:
            continue
        rects.append(bb)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x0, y0 = min(xs), min(ys)
    nx, ny = int((max(xs) - x0) / step) + 1, int((max(ys) - y0) / step) + 1

    def dist(px, py, b):
        return math.hypot(max(b[0] - px, 0, px - b[2]), max(b[1] - py, 0, py - b[3]))
    free = set()
    for i in range(nx):
        px = x0 + i * step
        near = [b for b in rects if b[0] - radius <= px <= b[2] + radius]
        for j in range(ny):
            py = y0 + j * step
            if not plan.point_in_polygon((px, py), poly) or plan.dist_point_polygon((px, py), poly) < radius + 0.03:
                continue
            if all(dist(px, py, b) >= radius for b in near):
                free.add((i, j))
    comps, seen = [], set()
    for c in free:
        if c in seen:
            continue
        stack, comp = [c], [c]
        seen.add(c)
        while stack:
            i, j = stack.pop()
            for q in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if q in free and q not in seen:
                    seen.add(q)
                    stack.append(q)
                    comp.append(q)
        comps.append(comp)
    main_ = max(comps, key=len) if comps else []
    res = {}
    for nm in targets:
        bb = named.get(nm)
        if bb is None:
            res[nm] = "没找到"
            continue
        res[nm] = round(min((dist(x0 + i * step, y0 + j * step, bb) for i, j in main_), default=99), 2)
    ok = all(isinstance(v, float) and v <= radius + 0.25 for v in res.values())
    kit().log("走路检查 %s（路宽 %.2f）：%s；离各目标最近能站到 %s（≤%.2f 算够得着）；连成一片的空地 %.1f 平米" % (
        rid, radius * 2, "都走得到" if ok else "有走不到的", res, radius + 0.25, len(main_) * step * step))
    return dict(房间=rid, 路宽=radius * 2, 都走得到=ok, 目标=res)

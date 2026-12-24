# -*- coding: utf-8 -*-
"""F1A_r5.py —— 第 5 版：餐厅、早餐圆厅、厨房的料子和新造型。由 F1A.py 用 patch(globals()) 接上。
不改旧物体的名字和键：旧物体只换料子、换网格；新东西用新名字。"""
import math
import os
import random

import bpy
from mathutils import Matrix, Vector

import kit
import mat

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "blender", "out", "F1A_tex")
ART = os.path.join(ROOT, "assets", "r5", "F1A")
G = {}
F = 0.15
R = random.Random(5)


# ------------------------------------------------------------------ 料子
def _img(path, srgb=True):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    return im


def tm(key, tex, size=(1.0, 1.0), metal=0.0, nstr=1.0, coat=0.0, sheen=0.0, rough=None, alpha=False, cpath=None, ntex=None, emit=0.0):
    """贴图材质：颜色 / 法线 / 粗糙度三张图，UV 单位是米（size = 一张图铺多大）。"""
    name = "F1A_r5_" + key
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / size[0], 1.0 / size[1], 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    def node(path, srgb):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _img(path, srgb)
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n

    cp = cpath or os.path.join(TEX, tex + ("_c.png" if alpha else "_c.jpg"))
    c = node(cp, True)
    nt.links.new(c.outputs["Color"], b.inputs["Base Color"])
    if alpha:
        nt.links.new(c.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    nt_ = ntex or tex
    if nt_:
        np_ = os.path.join(TEX, nt_ + "_n.jpg")
        rp = os.path.join(TEX, nt_ + "_r.jpg")
        if os.path.exists(np_):
            n = node(np_, False)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = nstr
            nt.links.new(n.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        if os.path.exists(rp) and rough is None:
            r = node(rp, False)
            nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
    if rough is not None:
        b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Roughness"].default_value = 0.4
    if emit:
        nt.links.new(c.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    m["castle_cat"] = "F1A_r5"
    return m


def T(key):
    """常用料子表。"""
    spec = {
        "cream": ("cream", (0.6, 0.6), {}), "white": ("white", (0.6, 0.6), {}), "navy": ("navy", (0.6, 0.6), dict(coat=0.6)),
        "porcelain": ("white", (0.5, 0.5), dict(rough=0.1, coat=0.8)),
        "wall_warm": ("wall_warm", (1.3, 1.3), {}), "wall_butter": ("wall_butter", (1.3, 1.3), {}),
        "wall_sage": ("wall_sage", (1.3, 1.3), {}), "wall_blue": ("wall_blue", (1.3, 1.3), {}),
        "damask": ("damask", (0.62, 0.62), dict(sheen=0.3)),
        "parquet": ("parquet", (1.1, 1.1), {}), "kfloor": ("kfloor", (0.8, 0.8), {}), "subway": ("subway", (0.6, 0.6), dict(coat=0.5)),
        "copper": ("copper", (0.5, 0.5), dict(metal=1.0, nstr=0.14, rough=0.24)),
        "crust": ("crust", (0.18, 0.18), {}), "roast": ("roast", (0.2, 0.2), dict(coat=0.5)),
        "cookie": ("cookie", (0.09, 0.09), {}), "dough": ("dough", (0.14, 0.14), {}), "tart": ("tart", (0.14, 0.14), {}),
        "pancake": ("pancake", (0.11, 0.11), {}), "icing": ("cream_c", (0.08, 0.08), {}),
        "apple_red": ("apple_red", (0.12, 0.12), {}), "apple_green": ("apple_green", (0.12, 0.12), {}),
        "orange": ("orange", (0.1, 0.1), {}), "lemon": ("lemon", (0.1, 0.1), {}), "pear": ("pear", (0.11, 0.11), {}),
        "tomato": ("tomato", (0.1, 0.1), {}), "grape": ("grape", (0.08, 0.08), dict(coat=0.4)),
        "blueberry": ("blueberry", (0.05, 0.05), {}), "strawberry": ("strawberry", (0.06, 0.06), {}),
        "kiwi": ("kiwi", (1, 1), {}), "oslice": ("oslice", (1, 1), {}),
        "china": ("china", (1, 1), dict(coat=1.0)), "china_rose": ("china_rose", (1, 1), dict(coat=1.0)),
        "china_blue": ("china", (0.16, 0.16), dict(coat=1.0)),
        "wicker": ("wicker", (0.22, 0.22), {}), "kraft": ("kraft", (0.3, 0.3), {}),
        "leaf": ("leaf", (0.09, 0.09), {}), "flour": ("flour", (1, 1), dict(alpha=True)),
        "parchment": ("parchment", (0.3, 0.3), {}), "linen_white": ("linen_white", (0.16, 0.16), dict(sheen=0.3)),
        "gingham": ("gingham", (0.2, 0.2), {}), "apron": ("apron", (0.16, 0.16), {}), "sack": ("sack", (0.2, 0.2), {}),
        "chalk": ("chalk", (1, 1), {}), "draw_castle": ("draw_castle", (1, 1), {}), "draw_llama": ("draw_llama", (1, 1), {}),
        "draw_coaster": ("draw_coaster", (1, 1), {}), "labels": ("labels", (1, 1), {}), "flourmound": ("dough", (0.3, 0.3), {}),
    }
    if key == "dough_pale":
        pale = os.path.join(TEX, "dough_pale_c.jpg")
        return tm(key, "dough", (0.2, 0.2), cpath=pale)
    tex, size, kw = spec[key]
    return tm(key, tex, size, **kw)


def art(name):
    return tm("art_" + name, None, (1, 1), cpath=os.path.join(ART, name + ".jpg"), ntex="linen_white", rough=0.42, nstr=0.25)


def M(n):
    return mat.get(n)


def gold():
    return M("金属_金色_亮")


def silver():
    return mat.paint("#E6E4DF", 0.2, name="F1A_银器", metallic=1.0)


def crystal():
    return M("玻璃_清")


# 旧料子名 → 新贴图料子
def repl_table():
    lib = lambda n: (lambda: M(n))
    return {
        "F1A_奶油白护墙漆": lambda: T("cream"), "F1A_路易白漆框": lambda: T("white"), "漆_白_半光": lambda: T("white"),
        "F1A_奶白墙面": lambda: T("wall_warm"), "F1A_黄油色墙面": lambda: T("wall_butter"),
        "F1A_鼠尾草绿墙面": lambda: T("wall_sage"), "F1A_浅灰蓝墙面": lambda: T("wall_blue"),
        "乳胶漆_白": lambda: T("wall_warm"), "乳胶漆_米白": lambda: T("wall_warm"),
        "F1A_紫铜_亮": lambda: T("copper"), "F1A_法式灶珐琅蓝": lambda: T("navy"), "F1A_白陶瓷": lambda: T("porcelain"),
        "F1A_香槟色丝绒帘": lib("天鹅绒_香槟金"), "F1A_椅面香槟布": lib("天鹅绒_香槟金"), "F1A_藤编": lambda: T("wicker"),
        "F1A_牛皮纸盒": lambda: T("kraft"), "F1A_苹果红": lambda: T("apple_red"), "F1A_苹果绿": lambda: T("apple_green"),
        "F1A_橙": lambda: T("orange"), "F1A_胡萝卜": lambda: T("orange"), "F1A_柠檬": lambda: T("lemon"),
        "F1A_梨": lambda: T("pear"), "F1A_番茄": lambda: T("tomato"), "F1A_红": lambda: T("gingham"),
        "F1A_面包": lambda: T("crust"), "F1A_土豆": lambda: T("sack"), "F1A_橡木本色": lib("白橡木"),
        "F1A_叶绿": lambda: T("leaf"), "F1A_毛巾白": lambda: T("linen_white"), "F1A_毛巾蓝": lambda: T("apron"),
        "F1A_狗垫": lambda: T("sack"), "F1A_蓝白瓷": lambda: T("china_blue"), "F1A_陶盆": lambda: T("tart"),
        "F1A_黄麻": lambda: T("sack"), "F1A_玫瑰灰": lib("天鹅绒_香槟金"), "F1A_冷库白": lambda: T("white"),
        "F1A_意面": lambda: T("cookie"), "F1A_豆": lambda: T("roast"), "F1A_米": lambda: T("parchment"),
        "F1A_藏青": lambda: T("apron"), "F1A_橄榄": lambda: T("sack"), "F1A_黄": lambda: T("lemon"),
        "F1A_椰棕": lambda: T("wicker"),
    }


def retex(coll):
    tb = repl_table()
    seen = set()
    n = 0
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name in seen:
            continue
        seen.add(o.data.name)
        for i, m in enumerate(o.data.materials):
            if m and m.name.split(".")[0] in tb:
                o.data.materials[i] = tb[m.name.split(".")[0]]()
                n += 1
    kit.log("换贴图料子 %d 处" % n)


# ------------------------------------------------------------------ 造型小工具
def mesh(name, verts, faces, m, uvs=None, smooth=True, coll=None, uvbox=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    (coll or G["ROOT_COLL"]).objects.link(o)
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    if uvs is not None:
        lay = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for k, li in enumerate(p.loop_indices):
                lay.data[li].uv = uvs[p.index][k]
    elif uvbox:
        kit.uv_world_box(o)
    return o


def planar(o, axis="z", fit=None):
    """把物体的 UV 换成正投影 0..1（盘面、画、标签）。axis = 投影法向；fit=(u0,v0,u1,v1) 只用图集里一格。"""
    me = o.data
    ax = {"z": (0, 1), "y": (0, 2), "x": (1, 2)}[axis]
    us = [v.co[ax[0]] for v in me.vertices]
    vs = [v.co[ax[1]] for v in me.vertices]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    lay = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    f = fit or (0, 0, 1, 1)
    for p in me.polygons:
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u = (co[ax[0]] - u0) / max(u1 - u0, 1e-6)
            v = (co[ax[1]] - v0) / max(v1 - v0, 1e-6)
            lay.data[li].uv = (f[0] + u * (f[2] - f[0]), f[1] + v * (f[3] - f[1]))
    return o


def tube(name, path, radii, seg, m, cap=True, smooth=True):
    pts = [Vector(p) for p in path]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(pts)
    vs, fs = [], []
    ref = Vector((0, 0, 1))
    a = pd = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if a is None:      # 头一圈照旧定朝向，后面的圈跟着前一圈走，不许突然翻面（椅子腿拧细就是翻了面）
            a = d.orthogonal().normalized() if abs(d.dot(ref)) > 0.99 else d.cross(ref).normalized()
        else:
            a = pd.rotation_difference(d) @ a
            a = (a - d * a.dot(d)).normalized()
        pd = d
        b = d.cross(a).normalized()
        for k in range(seg):
            t = k / seg * math.tau
            vs.append(p + (a * math.cos(t) + b * math.sin(t)) * radii[i])
    for i in range(len(pts) - 1):
        for k in range(seg):
            a0, a1 = i * seg + k, i * seg + (k + 1) % seg
            fs.append((a0, a1, a1 + seg, a0 + seg))
    if cap:
        fs.append(tuple(range(seg))[::-1])
        fs.append(tuple(range((len(pts) - 1) * seg, len(pts) * seg)))
    return mesh(name, vs, fs, m, smooth=smooth)


def blob(name, c, rx, ry, rz, m, seg=12, rings=8, noise=0.0, seed=0, flat=None, yaw=0.0):
    """椭球（可带凹凸、压平底）。c = 中心。"""
    r = random.Random(seed)
    cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    vs = []
    for j in range(rings + 1):
        ph = -math.pi / 2 + math.pi * j / rings
        for i in range(seg):
            th = math.tau * i / seg
            k = 1.0 + (r.uniform(-noise, noise) if 0 < j < rings else 0)
            x = rx * math.cos(ph) * math.cos(th) * k
            y = ry * math.cos(ph) * math.sin(th) * k
            z = rz * math.sin(ph) * k
            if flat is not None and z < -rz * flat:
                z = -rz * flat
            vs.append((c[0] + x * cy_ - y * sy_, c[1] + x * sy_ + y * cy_, c[2] + z))
    fs = []
    for j in range(rings):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            if j == 0:
                fs.append((a, b + seg, a + seg))
            elif j == rings - 1:
                fs.append((a, b, a + seg))
            else:
                fs.append((a, b, b + seg, a + seg))
    return mesh(name, vs, fs, m)


def disc(name, c, r, m, seg=16, z_h=0.0, uvfit=None):
    vs = [(c[0] + r * math.cos(math.tau * i / seg), c[1] + r * math.sin(math.tau * i / seg), c[2]) for i in range(seg)]
    vs.append((c[0], c[1], c[2] + z_h))
    fs = [(i, (i + 1) % seg, seg) for i in range(seg)]
    o = mesh(name, vs, fs, m, smooth=False)
    planar(o, "z", uvfit)
    return o


def leafblade(name, base, yaw, pitch, L, W, m, curl=0.35, seg=4):
    """带弯的叶片（中脉拱起）。"""
    b = Vector(base)
    cy_, sy_ = math.cos(yaw), math.sin(yaw)
    vs, fs, uvs = [], [], []
    for i in range(seg + 1):
        t = i / seg
        ang = pitch - curl * t * t * 2.2
        x = L * t * math.cos(ang)
        z = L * t * math.sin(pitch) - L * curl * t * t * 0.8
        w = W * math.sin(math.pi * min(0.95, 0.08 + t * 0.9)) / 2
        for s, dz in ((-1, w * 0.35), (0, 0.0), (1, w * 0.35)):
            lx, ly = x, s * w
            vs.append(b + Vector((lx * cy_ - ly * sy_, lx * sy_ + ly * cy_, z + dz)))
    for i in range(seg):
        for k in range(2):
            a = i * 3 + k
            fs.append((a, a + 3, a + 4, a + 1))
            u0, u1 = k / 2, (k + 1) / 2
            uvs.append([(u0 * 0.09, i / seg * 0.09), (u0 * 0.09, (i + 1) / seg * 0.09), (u1 * 0.09, (i + 1) / seg * 0.09),
                        (u1 * 0.09, i / seg * 0.09)])
    return mesh(name, vs, fs, m, uvs=uvs)


def joinr(objs, name, **tags):
    o = G["join"](objs, name)
    if tags:
        tags.setdefault("float_ok", True)
        kit.tag(o, **tags)
    return o


def lathe(prof, seg, c, m, name):
    return kit.lathe(prof, seg, c, None, m, name)


CASTLE = [(-0.5, 0), (-0.5, 0.72), (-0.41, 0.98), (-0.32, 0.72), (-0.32, 0.52), (-0.2, 0.52), (-0.2, 0.66), (-0.08, 0.66),
          (-0.08, 0.52), (0.08, 0.52), (0.08, 0.66), (0.2, 0.66), (0.2, 0.52), (0.32, 0.52), (0.32, 0.72), (0.41, 0.98),
          (0.5, 0.72), (0.5, 0), (0.09, 0), (0.09, 0.17), (0.0, 0.25), (-0.09, 0.17), (-0.09, 0)]
LLAMA = [(0.10, 0.0), (0.10, 0.30), (0.02, 0.40), (0.04, 0.55), (0.14, 0.60), (0.54, 0.60), (0.57, 0.90), (0.62, 1.02),
         (0.66, 0.90), (0.71, 1.01), (0.74, 0.90), (0.93, 0.85), (0.95, 0.74), (0.77, 0.72), (0.75, 0.40), (0.70, 0.30),
         (0.70, 0.0), (0.58, 0.0), (0.56, 0.28), (0.26, 0.28), (0.24, 0.0)]


def shape_pts(shape, cx, cy, s, ang):
    pts = CASTLE if shape == "castle" else LLAMA
    ox = 0.0 if shape == "castle" else 0.48
    c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    out = []
    for (x, y) in pts:
        lx, ly = (x - ox) * s, (y - 0.5) * s
        out.append((cx + lx * c - ly * sn, cy + lx * sn + ly * c))
    area = sum(out[i][0] * out[(i + 1) % len(out)][1] - out[(i + 1) % len(out)][0] * out[i][1] for i in range(len(out)))
    return out if area > 0 else out[::-1]


def cookie(shape, x, y, z, s, ang, icing=False, name="F1A_城堡饼干"):
    o = kit.extrude_polygon(shape_pts(shape, x, y, s, ang), z, z + 0.011, T("cookie"), name)
    out = [o]
    if icing:
        k = 0.012
        if shape == "castle":
            out.append(disc("F1A_糖霜点", (x, y - s * 0.12, z + 0.0118), k, T("icing"), 8, 0.004))
            for dx in (-0.41, 0.41):
                out.append(disc("F1A_糖霜塔顶", (x + dx * s * math.cos(math.radians(ang)), y + dx * s * math.sin(math.radians(ang)) + 0.22 * s, z + 0.0118), k * 0.8,
                                T("strawberry"), 8, 0.003))
        else:
            out.append(disc("F1A_糖霜点", (x - 0.1 * s, y - 0.05 * s, z + 0.0118), s * 0.16, T("icing"), 10, 0.004))
    return out


def shrink_old_flowers():
    """花瓶里原来那团大绣球挡住了桌上的菜：缩小到只当衬叶。名字和键不动。"""
    for o in kit._objs(G["ROOT_COLL"]):
        if o.get("label_zh") == "绣球插花" and abs(o.location.y - 4.6) < 0.05:
            o.scale = tuple(v * 0.52 for v in o.scale)


def rose(x, y, z, r, m, seed):
    rr = random.Random(seed)
    objs = []
    vs, fs = [], []
    for layer, (n, rad, h, tilt) in enumerate(((3, 0.28, 1.0, 0.1), (5, 0.6, 0.82, 0.35), (6, 1.0, 0.55, 0.75))):
        for i in range(n):
            a = math.tau * i / n + layer * 0.6 + rr.uniform(-0.2, 0.2)
            base = len(vs)
            for j in range(3):
                t = j / 2
                radial = r * (0.12 + (rad - 0.12) * math.sin(t * math.pi / 2)) + r * tilt * 0.3 * t * t
                hh = r * (h * t - (0.25 if (j == 2 and layer == 2) else 0.0))
                for k in (-1, 0, 1):
                    aw = a + k * (math.pi / n) * (0.55 + 0.65 * t)
                    rr_ = radial * (1.0 if k == 0 else 0.93)
                    vs.append((x + rr_ * math.cos(aw), y + rr_ * math.sin(aw), z + hh - (0.0 if k == 0 else r * 0.06 * t)))
            for j in range(2):
                for k in range(2):
                    q = base + j * 3 + k
                    fs.append((q, q + 1, q + 4, q + 3))
    objs.append(mesh("F1A_玫瑰花瓣", vs, fs, m))
    return objs


def bouquet(x, y, z, room, name, r=0.16, n=13, leaves=16, seed=3, colors=("#E7A2AE", "#F6DCD2", "#D4576C", "#F3C77A")):
    rr = random.Random(seed)
    mats = [mat.paint(c, 0.55, name="F1A_花瓣_" + c[1:]) for c in colors]
    petals = [[] for _ in mats]
    for i in range(n):
        a = i * 2.399
        d = r * math.sqrt((i + 0.4) / n)
        px, py = x + d * math.cos(a), y + d * math.sin(a)
        pz = z + 0.085 - d * d / r * 0.55 + rr.uniform(-0.012, 0.012)
        petals[i % len(mats)] += rose(px, py, pz, (0.048 if r > 0.12 else 0.038) + rr.uniform(-0.006, 0.006), mats[i % len(mats)], seed * 100 + i)
    out = []
    for i, g in enumerate(petals):
        if g:
            out.append(joinr(g, "F1A_%s_花%d" % (name, i), room=room, label_zh="鲜花"))
    ls = []
    for i in range(leaves):
        a = i * 2.399 + 0.7
        ls.append(leafblade("F1A_花叶", (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), z + rr.uniform(0.0, 0.07)), a,
                            rr.uniform(0.1, 0.7), r * rr.uniform(0.85, 1.25), 0.05, T("leaf")))
    out.append(joinr(ls, "F1A_%s_叶" % name, room=room))
    return out


# ------------------------------------------------------------------ 餐具
def china_plate(x, y, z, r, name, key="china", depth=0.016, seg=22):
    o = lathe([(0, 0), (r * 0.62, 0), (r * 0.72, 0.004), (r, depth), (r * 0.985, depth + 0.003), (r * 0.70, 0.009),
               (0, 0.007)], seg, (x, y, z), T(key), name)
    planar(o, "z")
    return o


def cutlery(kind, x, y, z, s, m):
    """银叉 / 银刀 / 银勺，沿 +y 放，长约 0.2。"""
    if kind == "knife":
        out = [(-0.006, -0.1), (0.006, -0.1), (0.007, -0.01), (0.012, 0.01), (0.011, 0.085), (0.002, 0.105), (-0.006, 0.09),
               (-0.005, 0.0)]
    elif kind == "fork":
        out = [(-0.006, -0.1), (0.006, -0.1), (0.004, 0.03), (0.014, 0.05), (0.014, 0.1), (0.009, 0.1), (0.008, 0.062),
               (0.003, 0.062), (0.002, 0.1), (-0.002, 0.1), (-0.003, 0.062), (-0.008, 0.062), (-0.009, 0.1), (-0.014, 0.1),
               (-0.014, 0.05), (-0.004, 0.03)]
    else:
        out = [(-0.005, -0.095), (0.005, -0.095), (0.003, 0.035), (0.013, 0.052), (0.015, 0.072), (0.009, 0.09),
               (0.0, 0.096), (-0.009, 0.09), (-0.015, 0.072), (-0.013, 0.052), (-0.003, 0.035)]
    return kit.extrude_polygon([(x + px * s, y + py * s) for px, py in out], z, z + 0.0035, m, "F1A_银" + kind)


def goblet(x, y, z, h, r, name, seg=10):
    return lathe([(0, 0), (r * 0.82, 0), (r * 0.2, h * 0.05), (r * 0.12, h * 0.26), (r * 0.26, h * 0.34),
                  (r * 0.12, h * 0.42), (r * 0.62, h * 0.54), (r * 0.98, h * 0.72), (r * 0.88, h), (r * 0.82, h),
                  (r * 0.9, h * 0.73), (0, h * 0.55)], seg, (x, y, z), crystal(), name)


def place_setting_src():
    z = -50.0
    ps = [china_plate(0, 0, z, 0.165, "a", "china", 0.012, 24),
          lathe([(0.158, 0.0122), (0.168, 0.0135), (0.162, 0.016)], 24, (0, 0, z), gold(), "g"),
          china_plate(0, 0, z + 0.012, 0.135, "b", "china_rose", 0.016, 22),
          lathe([(0, 0), (0.045, 0), (0.078, 0.038), (0.073, 0.04), (0.043, 0.008), (0, 0.008)], 18, (0, 0, z + 0.022),
                T("china"), "bowl")]
    planar(ps[-1], "z")
    nap = [(-0.042, -0.075), (0.042, -0.075), (0.05, 0.03), (0.0, 0.085), (-0.05, 0.03)]
    n1 = kit.extrude_polygon([(px - 0.235, py) for px, py in nap], z, z + 0.014, T("linen_white"), "nap")
    n2 = tube("napring", [(-0.268, -0.03, z + 0.012), (-0.2, -0.03, z + 0.012)], 0.0, 8, gold(), cap=False)
    bpy.data.objects.remove(n2, do_unlink=True)
    ring = tube("ring", [(-0.262, -0.02, z + 0.016), (-0.235, -0.02, z + 0.024), (-0.208, -0.02, z + 0.016)], 0.007, 6, gold())
    ps += [n1, ring,
           cutlery("fork", -0.19, 0.0, z, 1.0, silver()), cutlery("knife", 0.19, 0.0, z, 1.0, silver()),
           cutlery("spoon", 0.222, -0.005, z, 0.95, silver()),
           goblet(0.165, 0.19, z, 0.2, 0.042, "wine"), goblet(0.08, 0.225, z, 0.15, 0.037, "water")]
    G["SETTING"] = G["join"](ps, "F1A_餐位一套")
    return G["SETTING"]


# ------------------------------------------------------------------ 雕花餐椅
def chair_src(fab, key, back_h=1.0):
    src = G["CHAIR_SRC"]
    if key in src:
        return src[key]
    W = T("white")
    z0 = -50.0
    ps = []

    def P(x, y, z):
        return (x, y, z0 + z)

    for sx in (-1, 1):
        x, y = sx * 0.205, -0.215
        ps.append(tube("leg", [P(x, y, 0.43), P(x * 1.13, y * 1.12, 0.36), P(x * 1.06, y * 1.05, 0.22), P(x * 0.99, y * 0.99, 0.09),
                               P(x * 1.05, y * 1.05, 0.03), P(x * 1.12, y * 1.1, 0.0)], [0.031, 0.036, 0.019, 0.012, 0.017, 0.022], 8, W))
        ps.append(tube("bleg", [P(sx * 0.19, 0.21, 0.44), P(sx * 0.195, 0.215, 0.24), P(sx * 0.2, 0.26, 0.0)], [0.026, 0.02, 0.015], 7, W))
        ps.append(tube("stile", [P(sx * 0.19, 0.215, 0.43), P(sx * 0.2, 0.238, 0.6), P(sx * 0.175, 0.262, back_h - 0.26)],
                       [0.022, 0.018, 0.016], 7, W))
        ps.append(tube("gild", [P(sx * 0.205 * 1.08, -0.215 * 1.08, 0.385), P(sx * 0.205 * 1.1, -0.215 * 1.1, 0.352)], [0.04, 0.036], 8, gold(), cap=False))
    seat = [(-0.255, -0.255), (-0.13, -0.275), (0.0, -0.283), (0.13, -0.275), (0.255, -0.255), (0.245, -0.05), (0.215, 0.23),
            (0.0, 0.245), (-0.215, 0.23), (-0.245, -0.05)]
    rail = kit.extrude_polygon(seat, z0 + 0.395, z0 + 0.452, W, "rail")
    ps.append(rail)
    ps.append(tube("seatgild", [(px * 1.004, py * 1.004, z0 + 0.424) for px, py in seat] + [(seat[0][0] * 1.004, seat[0][1] * 1.004, z0 + 0.424)],
                   0.0055, 4, gold(), cap=False))
    # 坐垫：鼓起来，中间有坐过的压痕
    N = 8
    vs, fs = [], []
    for j in range(N + 1):
        v = j / N
        y = -0.262 + v * 0.482
        half = 0.238 - 0.035 * v
        for i in range(N + 1):
            u = i / N * 2 - 1
            edge = (1 - abs(u) ** 4) * (1 - abs(v * 2 - 1) ** 4)
            h = 0.452 + 0.062 * max(edge, 0) ** 0.45 - 0.022 * math.exp(-((u * half) ** 2 + (y - 0.01) ** 2) / 0.009)
            vs.append(P(u * half, y, h))
    for j in range(N):
        for i in range(N):
            a = j * (N + 1) + i
            fs.append((a, a + 1, a + N + 2, a + N + 1))
    ps.append(mesh("cush", vs, fs, fab))
    # 椭圆靠背：雕花框 + 软垫 + 顶上贝壳花
    cz = back_h - 0.225
    rx, rz = 0.158, 0.18

    def yb(z):
        return 0.258 + (z - 0.6) * 0.14

    ring = []
    for i in range(21):
        t = i / 20 * math.tau
        z = cz + rz * math.sin(t)
        ring.append(P(rx * math.cos(t), yb(z), z))
    ps.append(tube("oval", ring, 0.022, 7, W, cap=False))
    ps.append(tube("ovalg", [(p[0] * 0.9, p[1] - 0.014, z0 + cz + (p[2] - z0 - cz) * 0.9) for p in ring], 0.0055, 4, gold(), cap=False))
    for side, bul in ((-1, 0.034), (1, 0.012)):
        vs, fs = [], []
        S = 18
        for k, sc in enumerate((0.93, 0.62, 0.28)):
            for i in range(S):
                t = i / S * math.tau
                z = cz + rz * sc * math.sin(t)
                vs.append(P(rx * sc * math.cos(t), yb(z) + side * bul * (1 - sc * sc), z))
        vs.append(P(0, yb(cz) + side * bul, cz))
        for k in range(2):
            for i in range(S):
                a, b = k * S + i, k * S + (i + 1) % S
                q = (a, b, b + S, a + S)
                fs.append(q if side < 0 else q[::-1])
        for i in range(S):
            q = (2 * S + i, 2 * S + (i + 1) % S, 3 * S)
            fs.append(q if side < 0 else q[::-1])
        ps.append(mesh("medal", vs, fs, fab))
    top = cz + rz
    for k in range(-2, 3):
        a = math.pi / 2 - k * 0.42
        ps.append(blob("shell", P(0.04 * math.cos(a), yb(top) - 0.006, top + 0.006 + 0.036 * math.sin(a)), 0.012, 0.012,
                       0.028 - abs(k) * 0.004, W if k % 2 else gold(), 6, 4))
    ps.append(tube("lowrail", [P(-0.18, yb(cz - rz) - 0.005, cz - rz - 0.02), P(0, yb(cz - rz), cz - rz + 0.012),
                               P(0.18, yb(cz - rz) - 0.005, cz - rz - 0.02)], 0.016, 6, W))
    o = G["join"](ps, "F1A_餐椅源_" + key)
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    o.data.transform(Matrix.Translation((0, 0, 50)))
    o.location = (0, 0, -50)
    src[key] = o
    return o


# ------------------------------------------------------------------ 餐桌上的菜
def platter(x, y, z, rx, ry, name):
    o = lathe([(0, 0), (0.62, 0), (0.75, 0.005), (1.0, 0.022), (0.97, 0.025), (0.7, 0.012), (0, 0.01)], 28, (x, y, z), T("china"), name)
    o.data.transform(Matrix.Diagonal((rx, ry, 1, 1)))
    planar(o, "z")
    return o


def roast_chicken(x, y, z, room, yaw=0, name="烤鸡"):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def w(lx, ly, lz):
        return (x + lx * c - ly * s, y + lx * s + ly * c, z + lz)

    ps = [blob("body", w(0, 0, 0.072), 0.12, 0.088, 0.062, T("roast"), 16, 10, 0.035, 11, 0.8, yaw),
          blob("breast", w(-0.02, 0, 0.098), 0.082, 0.07, 0.045, T("roast"), 12, 8, 0.03, 12, None, yaw)]
    for sy in (-1, 1):
        ps.append(tube("leg", [w(0.055, sy * 0.062, 0.06), w(0.105, sy * 0.072, 0.085), w(0.15, sy * 0.045, 0.095), w(0.178, sy * 0.022, 0.1)],
                       [0.038, 0.033, 0.014, 0.009], 9, T("roast")))
        ps.append(blob("bone", w(0.183, sy * 0.019, 0.101), 0.012, 0.012, 0.011, mat.paint("#EFE6D2", 0.5, name="F1A_骨白"), 8, 5))
        ps.append(tube("wing", [w(-0.05, sy * 0.082, 0.085), w(0.0, sy * 0.105, 0.06), w(0.045, sy * 0.09, 0.048)],
                       [0.02, 0.022, 0.009], 8, T("roast")))
    body = joinr(ps, "F1A_%s" % name, room=room, label_zh="刚出炉的烤鸡", clickable=True)
    pl = platter(x, y, z, 0.21 if yaw % 180 == 0 else 0.16, 0.16 if yaw % 180 == 0 else 0.21, "F1A_%s_盘" % name)
    kit.tag(pl, room=room, float_ok=True)
    g = []
    for i in range(9):
        a = i / 9 * math.tau + 0.3
        g.append(leafblade("herb", w(0.15 * math.cos(a) * 0.98, 0.115 * math.sin(a), 0.022), a + 0.5, 0.25, 0.055, 0.022, T("leaf")))
    herbs = joinr(g, "F1A_%s_香草" % name, room=room)
    for dx, dy in ((-0.14, -0.06), (0.11, -0.1), (-0.1, 0.1)):
        px, py, pz = w(dx, dy, 0.03)
        d = disc("F1A_%s_柠檬片" % name, (px, py, pz), 0.03, T("oslice"), 14, 0.006)
        kit.tag(d, room=room, float_ok=True)
    return body


def bread_in_basket(objs_old, x, y, z, room):
    """旧的三块方面包换成长棍、圆餐包（名字不变）。"""
    shapes = [((x - 0.02, y - 0.02, z + 0.055), 0.13, 0.038, 0.034, 25), ((x + 0.06, y + 0.035, z + 0.06), 0.052, 0.05, 0.036, 0),
              ((x - 0.055, y + 0.05, z + 0.058), 0.05, 0.048, 0.034, 40)]
    for i, o in enumerate(objs_old):
        c, rx, ry, rz, yaw = shapes[i % 3]
        b = blob("tmp", c, rx, ry, rz, T("crust"), 14, 9, 0.02, 20 + i, 0.7, yaw)
        swap(o, b)
    extra = [blob("roll", (x + 0.0, y - 0.075, z + 0.06), 0.045, 0.043, 0.032, T("crust"), 12, 8, 0.03, 31, 0.7),
             blob("roll2", (x + 0.085, y - 0.045, z + 0.062), 0.043, 0.042, 0.03, T("crust"), 12, 8, 0.03, 32, 0.7),
             tube("bag", [(x - 0.14, y + 0.01, z + 0.075), (x - 0.02, y + 0.0, z + 0.095), (x + 0.12, y - 0.01, z + 0.08)], [0.018, 0.027, 0.018], 10, T("crust"))]
    joinr(extra, "F1A_面包篮里的餐包", room=room, label_zh="刚烤好的面包")
    vs, fs = [], []
    for j in range(5):
        for i in range(5):
            u, v = i / 4 * 2 - 1, j / 4 * 2 - 1
            rr = max(abs(u), abs(v))
            vs.append((x + u * 0.165, y + v * 0.165, z + 0.045 + 0.045 * min(rr * 1.4, 1) - 0.055 * max(0, rr - 0.8) * 3 + 0.004 * math.sin(u * 9)))
    for j in range(4):
        for i in range(4):
            a = j * 5 + i
            fs.append((a, a + 1, a + 6, a + 5))
    n = mesh("F1A_面包篮衬布", vs, fs, T("gingham"))
    kit.tag(n, room=room, float_ok=True)


def swap(old, new):
    """旧物体换成新网格（名字、键、父子都不动）。new 是世界坐标建好的临时物体。"""
    bpy.context.view_layer.update()
    me = new.data.copy()
    me.transform(old.matrix_world.inverted() @ new.matrix_world)
    me.name = old.data.name + "_r5"
    old.data = me
    bpy.data.objects.remove(new, do_unlink=True)
    return old


def fruit_tart(x, y, z, room):
    ps = [lathe([(0, 0), (0.085, 0), (0.028, 0.018), (0.022, 0.075), (0.05, 0.095), (0.17, 0.108), (0.172, 0.116), (0, 0.112)], 40, (x, y, z), T("porcelain"), "stand"),
          lathe([(0.15, 0.112), (0.172, 0.118), (0.162, 0.122)], 28, (x, y, z), gold(), "standg")]
    joinr(ps, "F1A_蛋糕高脚盘", room=room)
    zc = z + 0.114
    crust = lathe([(0, 0), (0.128, 0), (0.14, 0.038), (0.128, 0.042), (0.118, 0.02), (0, 0.02)], 36, (x, y, zc), T("tart"), "F1A_水果塔皮")
    for v in crust.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        if math.hypot(v.co.x, v.co.y) > 0.1 and v.co.z > 0.02:
            v.co.z += 0.004 * math.cos(a * 18)
    kit.tag(crust, room=room, float_ok=True, label_zh="水果塔", clickable=True)
    cream = disc("F1A_水果塔奶油", (x, y, zc + 0.026), 0.121, T("icing"), 28, 0.006)
    kit.tag(cream, room=room, float_ok=True)
    st, kw, bl = [], [], []
    for i in range(10):
        a = i / 10 * math.tau
        px, py = x + 0.09 * math.cos(a), y + 0.09 * math.sin(a)
        st.append(tube("berry", [(px, py, zc + 0.03), (px, py, zc + 0.042), (px, py, zc + 0.058), (px, py, zc + 0.068)], [0.012, 0.022, 0.012, 0.002], 9, T("strawberry")))
    for i in range(6):
        a = i / 6 * math.tau + 0.3
        kw.append(disc("kw", (x + 0.048 * math.cos(a), y + 0.048 * math.sin(a), zc + 0.035 + 0.002 * (i % 2)), 0.027, T("kiwi"), 14, 0.005))
    for i in range(11):
        a = i * 2.399
        d = 0.008 + 0.012 * (i % 3) if i < 5 else 0.068
        a = a if i < 5 else i * 1.05
        bl.append(blob("bb", (x + d * math.cos(a), y + d * math.sin(a), zc + 0.044), 0.0095, 0.0095, 0.009, T("blueberry"), 7, 5))
    joinr(st, "F1A_水果塔草莓", room=room)
    joinr(kw, "F1A_水果塔猕猴桃", room=room)
    joinr(bl, "F1A_水果塔蓝莓", room=room)


def salad_bowl(x, y, z, room):
    b = lathe([(0, 0), (0.06, 0), (0.13, 0.05), (0.15, 0.09), (0.142, 0.09), (0.12, 0.052), (0.055, 0.01), (0, 0.01)], 26, (x, y, z), T("china_blue"), "F1A_沙拉碗")
    kit.tag(b, room=room, float_ok=True, label_zh="沙拉")
    ls, tm_ = [], []
    rr = random.Random(41)
    for i in range(26):
        a = i * 2.399
        d = 0.09 * math.sqrt((i + 1) / 26)
        ls.append(leafblade("l", (x + d * math.cos(a) * 0.8, y + d * math.sin(a) * 0.8, z + 0.055 + rr.uniform(0, 0.035)), a, rr.uniform(0, 0.5), 0.065, 0.05,
                            T("leaf"), curl=0.6, seg=3))
    for i in range(7):
        a = i * 2.399 + 0.4
        tm_.append(blob("t", (x + 0.07 * math.cos(a), y + 0.07 * math.sin(a), z + 0.095), 0.019, 0.019, 0.018, T("tomato"), 9, 6))
    joinr(ls, "F1A_沙拉生菜", room=room)
    joinr(tm_, "F1A_沙拉番茄", room=room)


def veg_platter(x, y, z, room):
    pl = platter(x, y, z, 0.17, 0.14, "F1A_烤蔬菜盘")
    kit.tag(pl, room=room, float_ok=True, label_zh="烤蔬菜")
    cr, po, be = [], [], []
    rr = random.Random(43)
    for i in range(6):
        yy = y - 0.07 + i * 0.016
        cr.append(tube("c", [(x - 0.11, yy, z + 0.025), (x - 0.04, yy + rr.uniform(-.008, .008), z + 0.035), (x + 0.03, yy + rr.uniform(-.01, .01), z + 0.028)], [0.013, 0.01, 0.003], 7, T("orange")))
    for i in range(9):
        po.append(blob("p", (x + 0.07 + rr.uniform(-.035, .045), y + rr.uniform(-.06, .06), z + 0.034 + rr.uniform(0, .012)), 0.026, 0.021, 0.019, T("pancake"), 9, 6, 0.06, 50 + i, yaw=rr.uniform(0, 180)))
    for i in range(12):
        yy = y + 0.035 + rr.uniform(-.02, .05)
        be.append(tube("b", [(x - 0.1 + rr.uniform(-.01, .01), yy, z + 0.022 + i * 0.001), (x - 0.02, yy + rr.uniform(-.015, .015), z + 0.038), (x + 0.04, yy + rr.uniform(-.02, .02), z + 0.024)], 0.0048, 5, T("apple_green")))
    joinr(cr, "F1A_烤胡萝卜", room=room)
    joinr(po, "F1A_烤小土豆", room=room)
    joinr(be, "F1A_四季豆", room=room)


def tureen(x, y, z, room):
    ps = [lathe([(0, 0), (0.065, 0), (0.05, 0.015), (0.115, 0.05), (0.13, 0.095), (0.11, 0.13), (0.118, 0.14), (0.112, 0.148), (0.08, 0.175),
                 (0.02, 0.19), (0, 0.19)], 26, (x, y, z), T("porcelain"), "a"),
          lathe([(0.113, 0.137), (0.123, 0.141), (0.115, 0.147)], 26, (x, y, z), gold(), "b"),
          blob("knob", (x, y, z + 0.203), 0.018, 0.018, 0.016, gold(), 10, 6)]
    for s in (-1, 1):
        ps.append(tube("h", [(x + s * 0.115, y, z + 0.105), (x + s * 0.165, y, z + 0.11), (x + s * 0.16, y, z + 0.075), (x + s * 0.11, y, z + 0.062)], 0.008, 6, gold()))
    joinr(ps, "F1A_汤盆", room=room, label_zh="热汤盆", clickable=True)


def grapes(x, y, z, room, key="grape", n=34, name="葡萄"):
    rr = random.Random(47)
    g = []
    for i in range(n):
        t = i / n
        cx_ = x - 0.06 + t * 0.12
        w = 0.042 * (1 - t * 0.75)
        a = i * 2.399
        g.append(blob("g", (cx_ + rr.uniform(-.008, .008), y + w * math.cos(a), z + 0.014 + max(0, w * math.sin(a)) * 0.9), 0.0145, 0.0135, 0.0135, T(key), 6, 4))
    g.append(tube("stem", [(x - 0.06, y, z + 0.03), (x - 0.095, y + 0.01, z + 0.055)], 0.003, 4, T("wicker")))
    joinr(g, "F1A_%s" % name, room=room, label_zh="葡萄")


def jam_jar(x, y, z, room, i, lid=True):
    keys = ("strawberry", "blueberry", "oslice")
    k = keys[i % 3]
    body = lathe([(0, 0), (0.038, 0), (0.042, 0.012), (0.042, 0.066), (0.03, 0.08), (0.03, 0.09)], 16, (x, y, z), crystal(), "F1A_果酱瓶")
    kit.tag(body, room=room, float_ok=True, role="glass")
    jam = kit.cylinder(0.039, 0.058, (x, y, z + 0.004), None, mat.paint(("#9E1B16", "#35245C", "#D9820E")[i % 3], 0.12, name="F1A_果酱%d" % (i % 3)), "F1A_果酱", segments=16)
    kit.tag(jam, room=room, float_ok=True)
    idx = (3, 4, 5)[i % 3]
    label(x, y - 0.0432, z + 0.038, 0.056, 0.028, idx, room, "F1A_果酱标签")
    if lid:
        cl = lathe([(0.052, -0.014), (0.036, 0.0), (0.032, 0.014), (0, 0.016)], 14, (x, y, z + 0.082), T("gingham"), "F1A_果酱布盖")
        kit.tag(cl, room=room, float_ok=True)


def label(x, y, z, w, h, idx, room, name, facing="-y"):
    """标签图集第 idx 格贴在一块朝 facing 的小片上。"""
    if facing in ("-y", "+y"):
        s = 1 if facing == "-y" else -1
        vs = [(x - s * w / 2, y, z - h / 2), (x + s * w / 2, y, z - h / 2), (x + s * w / 2, y, z + h / 2), (x - s * w / 2, y, z + h / 2)]
    else:
        s = 1 if facing == "+x" else -1
        vs = [(x, y - s * w / 2, z - h / 2), (x, y + s * w / 2, z - h / 2), (x, y + s * w / 2, z + h / 2), (x, y - s * w / 2, z + h / 2)]
    cu, cv = idx % 2, 3 - idx // 2
    uv = [[(cu * 0.5 + 0.02, cv * 0.25 + 0.02), (cu * 0.5 + 0.48, cv * 0.25 + 0.02), (cu * 0.5 + 0.48, cv * 0.25 + 0.23), (cu * 0.5 + 0.02, cv * 0.25 + 0.23)]]
    o = mesh(name, vs, [(0, 1, 2, 3)], T("labels"), uvs=uv, smooth=False)
    kit.tag(o, room=room, float_ok=True)
    return o


def herb_pot(x, y, z, room, kind, seed):
    rr = random.Random(seed)
    pot = lathe([(0, 0), (0.045, 0), (0.062, 0.09), (0.068, 0.092), (0.068, 0.105), (0.058, 0.105), (0.055, 0.092), (0, 0.092)], 14, (x, y, z), T("tart"), "F1A_香草盆")
    kit.tag(pot, room=room, float_ok=True, label_zh=("罗勒", "迷迭香", "薄荷")[kind])
    ls = []
    for i in range((26, 40, 30)[kind]):
        a = i * 2.399
        h = rr.uniform(0.09, 0.2)
        d = rr.uniform(0.0, 0.045)
        L, W, p = ((0.06, 0.042, 0.35), (0.045, 0.009, 1.1), (0.045, 0.032, 0.45))[kind]
        ls.append(leafblade("h", (x + d * math.cos(a), y + d * math.sin(a), z + h), a, p + rr.uniform(-0.3, 0.3), L, W, T("leaf"), seg=3))
    for i in range(6):
        a = i * 1.1
        ls.append(tube("st", [(x + 0.015 * math.cos(a), y + 0.015 * math.sin(a), z + 0.09), (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), z + 0.19)], 0.0022, 4, T("apple_green")))
    joinr(ls, "F1A_香草叶", room=room)


# ------------------------------------------------------------------ 画和画框
def painting(name, key, c, w, h, facing, room, label_zh):
    """油画：金色雕花框 + 画布。c = 画心（贴墙面），facing = 画面朝向。"""
    nx, ny = {"-y": (0, -1), "+y": (0, 1), "-x": (-1, 0), "+x": (1, 0)}[facing]
    tx, ty = -ny, nx  # 站在画前，向右的方向
    x, y, z = c

    def P(s, dz, off):
        return (x + tx * s + nx * off, y + ty * s + ny * off, z + dz)

    cv = mesh("F1A_%s_画布" % name, [P(-w / 2, -h / 2, 0.02), P(w / 2, -h / 2, 0.02), P(w / 2, h / 2, 0.02), P(-w / 2, h / 2, 0.02)],
              [(0, 1, 2, 3)], art(key), uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]], smooth=False)
    im = cv.data.materials[0].node_tree.nodes
    img = next(n.image for n in im if n.type == "TEX_IMAGE" and n.image.name.startswith(key[:12]))
    iw, ih = img.size
    ar_i, ar_c = iw / ih, w / h
    lay = cv.data.uv_layers.active.data
    if ar_i > ar_c:
        m_ = (1 - ar_c / ar_i) / 2
        for li, uv in enumerate([(m_, 0), (1 - m_, 0), (1 - m_, 1), (m_, 1)]):
            lay[li].uv = uv
    else:
        m_ = (1 - ar_i / ar_c) / 2
        for li, uv in enumerate([(0, m_), (1, m_), (1, 1 - m_), (0, 1 - m_)]):
            lay[li].uv = uv
    kit.tag(cv, room=room, role="wall_mounted", float_ok=True, label_zh=label_zh)
    # 框：四边各三层台阶
    fr = []
    for (grow, wd, off, m) in ((0.0, 0.03, 0.028, gold()), (0.03, 0.055, 0.045, M("金属_金色")), (0.085, 0.022, 0.03, gold())):
        W_, H_ = w / 2 + grow, h / 2 + grow
        for (s0, s1, z0_, z1_) in ((-W_ - wd, W_ + wd, -H_ - wd, -H_), (-W_ - wd, W_ + wd, H_, H_ + wd),
                                   (-W_ - wd, -W_, -H_, H_), (W_, W_ + wd, -H_, H_)):
            a, b = P((s0 + s1) / 2, (z0_ + z1_) / 2, off / 2), None
            sx = abs(tx) * (s1 - s0) + abs(nx) * off
            sy = abs(ty) * (s1 - s0) + abs(ny) * off
            fr.append(kit.box((sx, sy, z1_ - z0_), a, None, m, "fr"))
    for sx in (-1, 1):
        for sz in (-1, 1):
            fr.append(blob("corner", P(sx * (w / 2 + 0.085), sz * (h / 2 + 0.085), 0.04), 0.035, 0.035, 0.035, gold(), 8, 5))
    fr.append(blob("crest", P(0, h / 2 + 0.12, 0.035), 0.06 if facing[1] == "y" else 0.025, 0.025 if facing[1] == "y" else 0.06, 0.035, gold(), 10, 6, 0.12, 9))
    f = G["join"](fr, "F1A_%s_画框" % name)
    kit.tag(f, room=room, role="wall_mounted", float_ok=True)


# ------------------------------------------------------------------ 窗帘：重料子、深褶、系带收腰，带帘头
def curtains(r, oid, w, h, sl, pa, t, n, s, rot, m):
    P2 = G["P"]
    FT = G["FT"]
    C = G["C"]
    top = min(F + sl + h + 0.18, C - 0.12)
    off = FT + 0.13
    q = P2(pa, t, n, s, off)
    rod = kit.cylinder(0.016, w + 1.3, (q[0] - t[0] * (w / 2 + 0.65), q[1] - t[1] * (w / 2 + 0.65), top), (0, 90, rot), M("黄铜_拉丝"), "F1A_帘杆_" + oid, segments=8)
    kit.tag(rod, role="wall_mounted", room=r, float_ok=True)
    fab = M("天鹅绒_香槟金")
    levels = [(F + 0.015, 0.94, 0.0), (F + 0.5, 0.74, 0.08), (F + 0.98, 0.44, 0.17), (F + 1.5, 0.74, 0.07), (top - 0.45, 0.96, 0.0), (top - 0.03, 1.0, 0.0)]
    pw = 0.6
    for sg in (-1, 1):
        sc = s + sg * (w / 2 + pw / 2 - 0.08)
        nx_ = 36
        vs, fs = [], []
        for z, wf, shift in levels:
            for i in range(nx_ + 1):
                u = i / nx_
                ss = sc + sg * shift * pw + pw * wf * (u - 0.5)
                wave = 0.06 * math.sin(u * math.pi * 12) * (0.6 + 0.4 * wf) + 0.012 * math.sin(u * 23 + z * 4)
                pt = P2(pa, t, n, ss, off + wave)
                vs.append((pt[0], pt[1], z + (0.012 * math.sin(u * math.pi * 12) if z < F + 0.1 else 0)))
        for j in range(len(levels) - 1):
            for i in range(nx_):
                a = j * (nx_ + 1) + i
                fs.append((a, a + 1, a + nx_ + 2, a + nx_ + 1))
        cu = mesh("F1A_窗帘_%s_%d" % (oid, sg), vs, fs, fab)
        kit.tag(cu, role="wall_mounted", room=r, float_ok=True, label_zh="丝绒窗帘")
        tb = P2(pa, t, n, sc + sg * 0.17 * pw, off + 0.075)
        tie = kit.box((pw * 0.5, 0.03, 0.06), (tb[0], tb[1], F + 0.99), rot, M("黄铜_拉丝"), "F1A_帘带_" + oid)
        kit.tag(tie, role="wall_mounted", room=r, float_ok=True)
        tas = blob("F1A_帘穗", (tb[0], tb[1], F + 0.86), 0.028, 0.028, 0.075, gold(), 8, 6, 0.12, 3)
        kit.tag(tas, role="wall_mounted", room=r, float_ok=True)
    # 帘头：三弯垂幔
    span = w + 0.95
    nx_ = 48
    vs, fs = [], []
    for j in range(5):
        v = j / 4
        for i in range(nx_ + 1):
            u = i / nx_
            sag = abs(math.sin(u * math.pi * 3))
            z = top + 0.07 - v * (0.2 + 0.24 * sag)
            pt = P2(pa, t, n, s - span / 2 + span * u, off + 0.085 + 0.035 * math.sin(v * math.pi * 3) * sag + 0.012 * math.sin(u * 40))
            vs.append((pt[0], pt[1], z))
    for j in range(4):
        for i in range(nx_):
            a = j * (nx_ + 1) + i
            fs.append((a, a + 1, a + nx_ + 2, a + nx_ + 1))
    val = mesh("F1A_帘头_" + oid, vs, fs, fab)
    kit.tag(val, role="wall_mounted", room=r, float_ok=True, label_zh="帘头")
    fringe = [P2(pa, t, n, s - span / 2 + span * i / 30, off + 0.09) for i in range(31)]
    fr = tube("F1A_帘头流苏边_" + oid, [(p[0], p[1], top + 0.07 - 0.2 - 0.24 * abs(math.sin(i / 30 * math.pi * 3))) for i, p in enumerate(fringe)], 0.011, 5, gold())
    kit.tag(fr, role="wall_mounted", room=r, float_ok=True)


# ------------------------------------------------------------------ 铜锅架
def copper_pot(kind, seed):
    """挂着的铜锅，挂点在 (0,0,-50)，往下挂，锅口朝 -y。"""
    z = -50.0
    cu = T("copper")
    br = M("黄铜_拉丝")
    hook = tube("hook", [(0, 0, z + 0.015), (0, 0.012, z), (0, 0, z - 0.03)], 0.004, 5, M("铸铁_黑"))
    ps = [hook]
    if kind == "ladle":
        ps += [tube("h", [(0, 0, z - 0.03), (0, -0.005, z - 0.27), (0, -0.026, z - 0.32), (0, -0.045, z - 0.343)], [0.008, 0.006, 0.006, 0.006], 8, br),
               lathe([(0, 0), (0.03, 0.006), (0.048, 0.034), (0.043, 0.035), (0.026, 0.011), (0, 0.007)], 14, (0, 0, z - 0.375), cu, "bowl")]
    else:
        rad, dep, hl = (0.11, 0.14, 0.17) if kind == "pot" else (0.135, 0.07, 0.2)
        ps.append(tube("h", [(0, 0, z - 0.03), (0, 0.004, z - 0.03 - hl * 0.55), (0, -0.012, z - 0.03 - hl)], [0.009, 0.012, 0.015], 7, br))
        cz = z - 0.03 - hl - rad
        body = lathe([(0, 0), (rad * 0.86, 0), (rad * 0.97, 0.012), (rad, dep), (rad * 1.08, dep + 0.006), (rad * 1.04, dep + 0.013),
                      (rad * 0.95, dep + 0.008)], 24, (0, 0, 0), cu, "body")
        tin = lathe([(rad * 0.95, dep + 0.008), (rad * 0.91, 0.022), (rad * 0.8, 0.016), (0, 0.016)], 24, (0, 0, 0),
                    mat.paint("#CFCBC0", 0.34, name="F1A_锅里挂锡", metallic=1.0), "tin")
        for q in (body, tin):
            q.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
            q.location = (0, dep / 2, cz)
            ps.append(q)
        for dx in (-0.018, 0.018):
            ps.append(blob("rivet", (dx, -dep / 2 - 0.006, cz + rad - 0.022), 0.008, 0.006, 0.008, br, 6, 4))
    o = G["join"](ps, "F1A_挂锅" if kind == "pot" else ("F1A_挂煎锅" if kind == "pan" else "F1A_挂勺"))
    recentre(o)
    return o


def recentre(o):
    """源件挂点放到原点（网格坐标），物体自己停在 z=-50，复制出去就落在指定位置。"""
    bpy.context.view_layer.update()
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    o.data.transform(Matrix.Translation((0, 0, 50)))
    o.location = (0, 0, -50)


def pot_rack(x, y, room):
    z = F + 2.25
    L, W = 1.6, 0.6
    path = [(x - L / 2, y - W / 2, z), (x + L / 2, y - W / 2, z), (x + L / 2, y + W / 2, z), (x - L / 2, y + W / 2, z), (x - L / 2, y - W / 2, z)]
    fr = tube("F1A_铜锅挂架", path, 0.015, 8, T("copper"), cap=False)
    kit.tag(fr, room=room, role="hanging", float_ok=True, label_zh="铜锅挂架", clickable=True)
    bar = kit.cylinder(0.012, L, (x - L / 2, y, z), (0, 90, 0), M("黄铜_拉丝"), "F1A_挂架中杆", segments=8)
    kit.tag(bar, room=room, role="hanging", float_ok=True)
    C = G["C"]
    for (cx_, cy_) in ((x - L / 2, y - W / 2), (x + L / 2, y - W / 2), (x + L / 2, y + W / 2), (x - L / 2, y + W / 2)):
        ch = kit.cylinder(0.006, C - z, (cx_, cy_, z), None, M("铸铁_黑"), "F1A_挂架吊链", segments=6)
        kit.tag(ch, room=room, role="hanging", float_ok=True)
    pot, pan, ladle = copper_pot("pot", 1), copper_pot("pan", 2), copper_pot("ladle", 3)
    sizes = (1.0, 0.88, 1.0, 0.8, 0.92, 1.05, 0.9, 1.0, 0.95, 0.82)
    k = 0
    for i, lx in enumerate((-0.65, -0.35, -0.05, 0.25, 0.55)):
        src = (pot, pan, ladle, pan, pot)[i]
        for sy in (-1, 1):
            o = kit.dup(src, (x + lx + (0.08 if sy > 0 else 0), y + sy * W / 2, z), (95, -62, 80, -70, 100, -58, 72, -80, 90, -66)[k], scale=sizes[k])
            kit.tag(o, room=room, role="hanging", float_ok=True, label_zh="铜锅")
            k += 1
    for s in (pot, pan, ladle):
        s.location = (0, 0, -50)
    rack_hangings(x, y, z, room)


def rack_hangings(x, y, z, room):
    """挂架上的蒜辫和香草把：真厨房才有的东西。"""
    skin = mat.paint("#EDE4D4", 0.55, name="F1A_蒜皮")
    rope = T("wicker")
    for n, (gx, gy) in enumerate(((x + 0.8, y - 0.02), (x - 0.8, y + 0.08))):
        ps = [tube("rope", [(gx, gy, z), (gx + 0.006, gy, z - 0.2), (gx - 0.004, gy, z - 0.42)], 0.006, 5, rope)]
        if n == 0:
            for i in range(9):
                a = i * 2.2
                ps.append(blob("garlic", (gx + 0.024 * math.cos(a), gy + 0.024 * math.sin(a), z - 0.14 - i * 0.032), 0.03, 0.03, 0.028, skin, 8, 5, 0.06, 200 + i))
                ps.append(tube("tip", [(gx + 0.024 * math.cos(a), gy + 0.024 * math.sin(a), z - 0.115 - i * 0.032),
                                       (gx + 0.012 * math.cos(a), gy + 0.012 * math.sin(a), z - 0.085 - i * 0.032)], [0.008, 0.002], 4, skin, cap=False))
            joinr(ps, "F1A_蒜辫", room=room, role="hanging", label_zh="蒜辫")
        else:
            rr = random.Random(212)
            for i in range(46):
                a = i * 2.399
                ps.append(leafblade("dry", (gx + 0.02 * math.cos(a), gy + 0.02 * math.sin(a), z - 0.24 - rr.uniform(0, 0.1)), a,
                                    -rr.uniform(0.9, 1.4), rr.uniform(0.09, 0.17), 0.022, T("leaf"), curl=0.05, seg=2))
            joinr(ps, "F1A_挂着的香草", room=room, role="hanging", label_zh="晾着的香草")
    fl = mat.paint("#8C6DB0", 0.7, name="F1A_薰衣草")
    ps = []
    rr = random.Random(213)
    bx_, by_ = x + 0.4, y
    ps.append(tube("tie", [(bx_, by_, z), (bx_, by_, z - 0.14)], 0.004, 4, rope))
    for i in range(22):
        a = i * 2.399
        d = 0.012 + 0.05 * rr.random()
        end = (bx_ + d * math.cos(a), by_ + d * math.sin(a), z - 0.33 - rr.uniform(0, 0.08))
        ps.append(tube("st", [(bx_, by_, z - 0.14), end], 0.0022, 3, T("apple_green"), cap=False))
        ps.append(blob("lv", (end[0], end[1], end[2] - 0.02), 0.011, 0.011, 0.028, fl, 5, 4, 0.15, 220 + i))
    joinr(ps, "F1A_挂着的薰衣草", room=room, role="hanging", label_zh="晾着的薰衣草")


# ------------------------------------------------------------------ 中岛：正在做城堡饼干
def cookie_scene():
    r = "F1_KITCHEN"
    iy = 12.6
    zt = F + 0.9 + 0.04          # 中岛主台面顶
    zk = F + 0.66                # 孩子那段降低台面顶
    # --- 孩子那段：面团片（刻掉的城堡和羊驼看得见）、面粉、模子、擀面杖
    fl = mesh("F1A_撒的面粉", [(16.93, iy - 0.47, zk + 0.0015), (17.86, iy - 0.47, zk + 0.0015), (17.86, iy + 0.45, zk + 0.0015), (16.93, iy + 0.45, zk + 0.0015)],
              [(0, 1, 2, 3)], T("flour"), uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]], smooth=False)
    kit.tag(fl, room=r, float_ok=True)
    sr = random.Random(9)
    sheet = []
    for i in range(34):
        a = i / 34 * math.tau
        k = 1.0 + 0.05 * math.sin(a * 3 + 1) + sr.uniform(-0.035, 0.035)
        sheet.append((17.37 + 0.235 * k * math.cos(a), iy - 0.19 + 0.185 * k * math.sin(a)))
    holes = [shape_pts("castle", 17.29, iy - 0.245, 0.14, -8), shape_pts("llama", 17.46, iy - 0.125, 0.125, 12)]
    d = kit.extrude_polygon(sheet, zk + 0.012, zk + 0.024, T("dough_pale"), "F1A_擀开的面皮", holes=[h[::-1] for h in holes])
    kit.tag(d, room=r, float_ok=True, label_zh="擀开的面皮", clickable=True)
    for o in cookie("castle", 17.27, iy + 0.13, zk + 0.002, 0.12, 10, name="F1A_生饼干坯"):
        o.data.materials[0] = T("dough_pale")
        kit.tag(o, room=r, float_ok=True, label_zh="刚刻下来的城堡")
    # 铜模子
    for shp, px, py, ang, nm in (("castle", 17.78, iy - 0.32, 25, "城堡模子"), ("llama", 17.79, iy - 0.13, -15, "羊驼模子"), ("castle", 17.01, iy + 0.17, -30, "小城堡模子")):
        pts = shape_pts(shp, px, py, 0.115 if "小" not in nm else 0.085, ang)
        c = kit.sweep([(a, b, zk + 0.017) for a, b in pts], [(-0.0016, -0.015), (0.0016, -0.015), (0.0016, 0.015), (-0.0016, 0.015)], closed=True, mat=T("copper"), name="F1A_" + nm)
        kit.tag(c, room=r, float_ok=True, label_zh=nm, clickable=True)
    bits = []
    for i, (px, py) in enumerate(((17.0, iy - 0.36), (17.72, iy + 0.1), (17.55, iy + 0.3))):
        bits.append(blob("bit", (px, py, zk + 0.016), 0.03 - i * 0.005, 0.024, 0.014, T("dough"), 9, 6, 0.12, 60 + i, 0.6, 40 * i))
    joinr(bits, "F1A_面团边角", room=r)
    # --- 主台面西头：烤好的城堡饼干
    pm = kit.beveled_box((0.5, 0.36, 0.012), (18.2, iy - 0.3, zt), (0, 0, 4), M("铸铁_黑"), "F1A_烤盘", anchor="bottom", width=0.004)
    kit.tag(pm, room=r, float_ok=True, label_zh="刚出炉的城堡饼干", clickable=True)
    pp = kit.box((0.45, 0.31, 0.002), (18.2, iy - 0.3, zt + 0.012), (0, 0, 4), T("parchment"), "F1A_烘焙纸", anchor="bottom")
    kit.tag(pp, room=r, float_ok=True)
    k = 0
    for i in range(4):
        for j in range(2):
            px, py = 18.04 + i * 0.108 + 0.01 * j, iy - 0.375 + j * 0.15 + 0.006 * i
            shp = "llama" if (i + j) % 3 == 2 else "castle"
            for o in cookie(shp, px, py, zt + 0.014, 0.096, (i * 37 + j * 71) % 24 - 12, icing=(k % 3 == 0)):
                kit.tag(o, room=r, float_ok=True, label_zh="城堡饼干")
            k += 1
    # 晾架上抹了糖霜的
    rack = [kit.box((0.34, 0.006, 0.006), (18.2, iy + 0.04 + i * 0.045, zt + 0.02), None, M("不锈钢_拉丝"), "w") for i in range(6)]
    rack += [kit.box((0.008, 0.25, 0.022), (18.2 + s * 0.17, iy + 0.152, zt + 0.011), None, M("不锈钢_拉丝"), "w") for s in (-1, 1)]
    joinr(rack, "F1A_晾饼干架", room=r)
    for i, (px, py, shp) in enumerate(((18.11, iy + 0.09, "castle"), (18.28, iy + 0.1, "castle"), (18.19, iy + 0.22, "llama"))):
        for o in cookie(shp, px, py, zt + 0.024, 0.11, i * 13 - 10, icing=True, name="F1A_糖霜城堡饼干"):
            kit.tag(o, room=r, float_ok=True)
    # --- 料：面粉碗、糖罐、鸡蛋、牛奶瓶、黄油、打蛋器、碎彩糖
    bw = lathe([(0, 0), (0.07, 0), (0.13, 0.075), (0.14, 0.11), (0.13, 0.11), (0.115, 0.075), (0.06, 0.012), (0, 0.012)], 40, (18.62, iy + 0.22, zt), T("china_blue"), "F1A_面粉碗")
    kit.tag(bw, room=r, float_ok=True, label_zh="面粉碗")
    md = blob("F1A_碗里的面粉", (18.62, iy + 0.22, zt + 0.078), 0.11, 0.11, 0.045, T("icing"), 16, 8, 0.05, 61, 0.2)
    kit.tag(md, room=r, float_ok=True)
    sc = tube("F1A_面粉勺", [(18.65, iy + 0.22, zt + 0.11), (18.72, iy + 0.2, zt + 0.17), (18.79, iy + 0.18, zt + 0.205)], [0.02, 0.01, 0.012], 7, M("白橡木"))
    kit.tag(sc, room=r, float_ok=True)
    mb = lathe([(0, 0), (0.042, 0), (0.046, 0.02), (0.046, 0.13), (0.026, 0.18), (0.024, 0.22), (0.029, 0.225), (0, 0.226)], 18, (18.55, iy - 0.05, zt), crystal(), "F1A_牛奶瓶")
    kit.tag(mb, room=r, float_ok=True, role="glass", label_zh="牛奶")
    mk = kit.cylinder(0.042, 0.135, (18.55, iy - 0.05, zt + 0.006), None, mat.paint("#FBF8EE", 0.3, name="F1A_牛奶白"), "F1A_瓶里牛奶", segments=18)
    kit.tag(mk, room=r, float_ok=True)
    eg = [lathe([(0, 0), (0.05, 0), (0.085, 0.045), (0.078, 0.047), (0.046, 0.008), (0, 0.008)], 20, (18.82, iy - 0.18, zt), T("porcelain"), "eb")]
    joinr(eg, "F1A_鸡蛋碗", room=r)
    eggm = mat.paint("#D9A877", 0.45, name="F1A_蛋壳")
    es = [blob("e", (18.82 + dx, iy - 0.18 + dy, zt + 0.045), 0.024, 0.024, 0.031, eggm, 10, 7) for dx, dy in ((-0.026, 0), (0.026, 0.012), (0.004, -0.032))]
    joinr(es, "F1A_鸡蛋", room=r, label_zh="鸡蛋")
    bt = [kit.beveled_box((0.17, 0.11, 0.012), (18.66, iy - 0.36, zt), None, T("porcelain"), "a", anchor="bottom", width=0.005),
          kit.beveled_box((0.11, 0.06, 0.045), (18.66, iy - 0.36, zt + 0.012), None, mat.paint("#F5D869", 0.35, name="F1A_黄油"), "b", anchor="bottom", width=0.006)]
    joinr(bt, "F1A_黄油碟", room=r, label_zh="黄油")
    wk = [tube("h", [(18.92, iy - 0.4, zt + 0.02), (19.04, iy - 0.36, zt + 0.02)], 0.012, 8, M("白橡木"))]
    for i in range(5):
        a = i / 5 * math.pi
        wk.append(tube("w", [(19.04, iy - 0.36, zt + 0.02), (19.1, iy - 0.34 + 0.035 * math.cos(a), zt + 0.02 + 0.032 * math.sin(a)),
                             (19.16, iy - 0.32, zt + 0.02), (19.1, iy - 0.34 - 0.035 * math.cos(a), zt + 0.02 - 0.012 * math.sin(a)), (19.04, iy - 0.36, zt + 0.02)], 0.0018, 4, M("不锈钢_拉丝")))
    joinr(wk, "F1A_打蛋器", room=r, label_zh="打蛋器")
    sp = []
    rr = random.Random(77)
    cols = ("#E8526A", "#F2C230", "#4F9BD9", "#6DB84A", "#F6F3EA")
    for i in range(5):
        jx, jy = 18.42, iy + 0.36
        for j in range(12):
            a, dd = rr.uniform(0, math.tau), 0.035 * math.sqrt(rr.random())
            sp.append((i, kit.box((0.009, 0.0035, 0.0035), (jx + dd * math.cos(a), jy + dd * math.sin(a), zt + 0.02 + rr.uniform(0, 0.03)),
                                  (rr.uniform(-40, 40), rr.uniform(-40, 40), rr.uniform(0, 180)), mat.paint(cols[i], 0.3, name="F1A_彩糖%d" % i), "sp")))
    for i in range(5):
        joinr([o for k_, o in sp if k_ == i], "F1A_彩糖粒%d" % i, room=r)
    sj = lathe([(0, 0), (0.045, 0), (0.05, 0.01), (0.05, 0.07), (0.04, 0.08), (0.04, 0.085)], 16, (18.42, iy + 0.36, zt), crystal(), "F1A_彩糖罐")
    kit.tag(sj, room=r, float_ok=True, role="glass", label_zh="彩色糖针")
    # 中岛东段：一壶花、一个面粉袋
    bouquet(19.8, iy + 0.02, zt + 0.17, r, "中岛花", r=0.13, n=11, leaves=18, seed=8, colors=("#F3C77A", "#F8F1DE", "#E98F5F"))
    pj = lathe([(0, 0), (0.05, 0), (0.075, 0.06), (0.07, 0.13), (0.045, 0.18), (0.055, 0.21), (0.048, 0.21), (0, 0.2)], 18, (19.8, iy + 0.02, zt), T("china_blue"), "F1A_中岛花壶")
    kit.tag(pj, room=r, float_ok=True)
    flour_sack(19.62, iy - 0.3, zt, r, 0, "F1A_台面面粉袋", 0.8)
    # 孩子的小围裙挂在降低段端头
    vs, fs = [], []
    for j in range(5):
        t = j / 4
        hw = 0.07 + (0.15 - 0.07) * min(1, t * 2.2)
        for i in range(7):
            u = i / 6 * 2 - 1
            vs.append((16.885 - 0.012 * abs(math.sin(u * 6 + j)), iy + 0.17 + u * hw, F + 0.63 - t * 0.38))
    for j in range(4):
        for i in range(6):
            a = j * 7 + i
            fs.append((a, a + 1, a + 8, a + 7))
    ap = mesh("F1A_孩子的小围裙", vs, fs, T("gingham"))
    kit.tag(ap, room=r, float_ok=True, label_zh="孩子的小围裙", clickable=True)
    # 垫脚凳：两级、防滑胶垫，离灶台 3 米多、不在窗下
    st = [kit.beveled_box((0.4, 0.3, 0.03), (16.72, 11.55, F + 0.17), None, M("白橡木"), "a", anchor="bottom", width=0.008),
          kit.beveled_box((0.4, 0.16, 0.03), (16.72, 11.62, F + 0.36), None, M("白橡木"), "b", anchor="bottom", width=0.008)]
    for sx in (-1, 1):
        st.append(kit.beveled_box((0.03, 0.3, 0.17), (16.72 + sx * 0.18, 11.55, F), None, M("白橡木"), "c", anchor="bottom", width=0.006))
        st.append(kit.beveled_box((0.03, 0.14, 0.2), (16.72 + sx * 0.18, 11.62, F + 0.17), None, M("白橡木"), "d", anchor="bottom", width=0.006))
    st.append(kit.box((0.34, 0.2, 0.004), (16.72, 11.52, F + 0.2), None, M("橡胶地垫_蓝"), "pad", anchor="bottom"))
    st.append(kit.box((0.34, 0.1, 0.004), (16.72, 11.62, F + 0.39), None, M("橡胶地垫_蓝"), "pad2", anchor="bottom"))
    joinr(st, "F1A_孩子垫脚凳", room=r, label_zh="孩子的防滑垫脚凳", clickable=True, collide=True)


def flour_sack(x, y, z, room, idx, name, s=1.0):
    vs, fs = [], []
    S = 14
    levels = ((0.0, 0.085, 0.065), (0.04, 0.105, 0.08), (0.13, 0.095, 0.072), (0.19, 0.07, 0.04), (0.215, 0.06, 0.012), (0.25, 0.085, 0.02))
    for h, rx, ry in levels:
        for i in range(S):
            a = i / S * math.tau
            k = 1 + 0.06 * math.sin(a * 5 + h * 30)
            vs.append((x + rx * s * k * math.cos(a), y + ry * s * k * math.sin(a), z + h * s))
    for j in range(len(levels) - 1):
        for i in range(S):
            a, b = j * S + i, j * S + (i + 1) % S
            fs.append((a, b, b + S, a + S))
    fs.append(tuple(range(S))[::-1])
    o = mesh(name, vs, fs, T("sack"))
    kit.tag(o, room=room, float_ok=True, label_zh="面粉袋")
    label(x, y - 0.083 * s, z + 0.09 * s, 0.11 * s, 0.055 * s, idx, room, name + "_标签")
    return o


# ------------------------------------------------------------------ 厨房里过日子的东西
def kitchen_real():
    r = "F1_KITCHEN"
    KY1 = G["KY1"]
    cu, br, wd = T("copper"), M("黄铜_拉丝"), M("白橡木")
    top = F + 0.92 + 0.006
    ry = KY1 - 0.35
    # 铜水壶（炉子中间）
    kx, ky = 17.6, ry
    ps = [lathe([(0, 0), (0.095, 0), (0.122, 0.028), (0.118, 0.085), (0.085, 0.125), (0.05, 0.138), (0.05, 0.146), (0.03, 0.158), (0, 0.16)], 24, (kx, ky, top), cu, "k"),
          blob("knob", (kx, ky, top + 0.174), 0.016, 0.016, 0.016, M("胡桃木_深"), 8, 6),
          tube("spout", [(kx - 0.09, ky, top + 0.055), (kx - 0.155, ky, top + 0.085), (kx - 0.185, ky, top + 0.15)], [0.022, 0.015, 0.01], 8, cu),
          tube("hand", [(kx - 0.075, ky, top + 0.12), (kx - 0.055, ky, top + 0.215), (kx + 0.02, ky, top + 0.245), (kx + 0.085, ky, top + 0.2), (kx + 0.095, ky, top + 0.11)],
               0.009, 6, br)]
    joinr(ps, "F1A_铜水壶", room=r, label_zh="铜水壶", clickable=True)
    # 带盖铜锅 + 木勺
    px, py = 18.1, ry + 0.15
    ps = [lathe([(0, 0), (0.095, 0), (0.105, 0.012), (0.106, 0.105), (0.114, 0.11), (0.11, 0.116), (0.095, 0.124), (0.045, 0.14), (0, 0.143)], 24, (px, py, top), cu, "p"),
          blob("knob", (px, py, top + 0.158), 0.017, 0.017, 0.015, br, 8, 6)]
    for sx in (-1, 1):
        ps.append(tube("ear", [(px + sx * 0.103, py - 0.03, top + 0.085), (px + sx * 0.152, py, top + 0.09), (px + sx * 0.103, py + 0.03, top + 0.085)], 0.008, 6, br))
    joinr(ps, "F1A_带盖铜锅", room=r, label_zh="带盖铜锅", clickable=True)
    # 灶台扶手杆上搭两块擦手巾
    yr = ry - 0.35 - 0.09
    for i, (tx, m) in enumerate(((17.12, T("gingham")), (18.02, T("apron")))):
        vs, fs = [], []
        prof = ((0.022, -0.27), (0.02, -0.02), (0.012, 0.016), (-0.006, 0.022), (-0.022, 0.0), (-0.026, -0.14), (-0.03, -0.33))
        for dy, dz in prof:
            for k in range(5):
                u = k / 4
                vs.append((tx + (u - 0.5) * 0.2, yr + dy - 0.006 * math.sin(u * 9) * (dz < -0.05), F + 0.74 + dz))
        for j in range(len(prof) - 1):
            for k in range(4):
                a = j * 5 + k
                fs.append((a, a + 1, a + 6, a + 5))
        o = mesh("F1A_擦手巾%d" % i, vs, fs, m)
        kit.tag(o, room=r, float_ok=True, label_zh="擦手巾")
    # 靠墙立着的两块案板
    zc = F + 0.92
    for i, (bx_, h, w, lean) in enumerate(((15.93, 0.4, 0.26, 0.13), (16.07, 0.3, 0.2, 0.1))):
        outline = [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.72), (w * 0.3, h * 0.8), (w * 0.09, h * 0.8), (w * 0.09, h), (-w * 0.09, h),
                   (-w * 0.09, h * 0.8), (-w * 0.3, h * 0.8), (-w / 2, h * 0.72)]
        o = kit.extrude_polygon(outline, 0.0, 0.02, wd if i == 0 else M("胡桃木_深"), "F1A_立着的案板%d" % i)
        bpy.context.view_layer.update()
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        y0 = KY1 - 0.045 - i * 0.03 - math.sin(lean) * h
        o.data.transform(Matrix.Translation((bx_, y0, zc)) @ Matrix.Rotation(math.radians(90) - lean, 4, "X"))
        kit.uv_world_box(o)
        kit.tag(o, room=r, float_ok=True, label_zh="案板")
    # 两扇东窗顶上的格子短帘（只挂在最上面，不挡光、没有拉绳）
    for i, wy in enumerate((10.0, 14.5)):
        vs, fs = [], []
        n_ = 32
        for j, (dz, amp) in enumerate(((0.0, 0.008), (-0.16, 0.02), (-0.3, 0.035))):
            for k in range(n_ + 1):
                u = k / n_
                vs.append((G["KX1"] - 0.07 - amp * math.sin(u * math.pi * 14), wy - 0.86 + 1.72 * u,
                           F + 3.66 + dz - (0.05 * abs(math.sin(u * math.pi * 4)) if j == 2 else 0)))
        for j in range(2):
            for k in range(n_):
                a = j * (n_ + 1) + k
                fs.append((a, a + 1, a + n_ + 2, a + n_ + 1))
        o = mesh("F1A_厨房窗短帘%d" % i, vs, fs, T("gingham"))
        kit.tag(o, room=r, role="wall_mounted", float_ok=True, label_zh="格子短帘")
        rod = kit.cylinder(0.012, 1.82, (G["KX1"] - 0.07, wy - 0.91, F + 3.67), (-90, 0, 0), br, "F1A_短帘杆%d" % i, segments=8)
        kit.tag(rod, room=r, role="wall_mounted", float_ok=True)
    # 水槽边一盆刚洗的柠檬和番茄（铜沥水篮）
    cx_, cy_, z = 20.35, 12.6 - 0.22, F + 0.9 + 0.04
    bk = lathe([(0, 0), (0.07, 0), (0.135, 0.075), (0.145, 0.078), (0.137, 0.082), (0.068, 0.012), (0, 0.012)], 40, (cx_, cy_, z), cu, "F1A_铜沥水篮")
    kit.tag(bk, room=r, float_ok=True, label_zh="沥水篮")
    for i in range(7):
        a = i * 2.399
        d = 0.062 * math.sqrt(i / 7)
        fr = blob("F1A_洗好的%s%d" % ("柠檬" if i % 2 else "番茄", i), (cx_ + d * math.cos(a), cy_ + d * math.sin(a), z + 0.055 + (0.025 if i < 2 else 0)),
                  0.038, 0.032, 0.031, T("lemon" if i % 2 else "tomato"), 10, 7, 0.02, 300 + i, yaw=i * 40)
        kit.tag(fr, room=r, float_ok=True, label_zh="柠檬" if i % 2 else "番茄")
    # 西边碗碟柜台面上一筐带缨子的胡萝卜和洋葱
    vx, vy, vz = 15.4, 13.75, F + 0.9
    rr = random.Random(310)
    crate = [kit.beveled_box((0.3, 0.46, 0.02), (vx, vy, vz), None, wd, "a", anchor="bottom", width=0.004)]
    for sx in (-1, 1):
        crate.append(kit.box((0.018, 0.46, 0.09), (vx + sx * 0.145, vy, vz + 0.02), None, wd, "s", anchor="bottom"))
    for sy in (-1, 1):
        crate.append(kit.box((0.27, 0.018, 0.09), (vx, vy + sy * 0.22, vz + 0.02), None, wd, "e", anchor="bottom"))
    joinr(crate, "F1A_蔬菜木筐", room=r, label_zh="蔬菜筐")
    vg = []
    for i in range(5):
        xx = vx - 0.09 + i * 0.033
        vg.append(tube("c", [(xx, vy - 0.17, vz + 0.04), (xx + rr.uniform(-.01, .01), vy - 0.08, vz + 0.058), (xx, vy + 0.05, vz + 0.052)], [0.004, 0.017, 0.02], 8, T("orange")))
        for k in range(3):
            vg.append(leafblade("t", (xx, vy + 0.05, vz + 0.052), math.pi / 2 + rr.uniform(-0.6, 0.6), rr.uniform(0.3, 0.9), 0.12, 0.025, T("leaf"), seg=2))
    on = mat.paint("#B9712F", 0.4, name="F1A_洋葱皮")
    for i, (dx, dy) in enumerate(((-0.06, 0.14), (0.05, 0.16), (0.09, 0.09))):
        vg.append(blob("o", (vx + dx, vy + dy, vz + 0.062), 0.043, 0.043, 0.042, on, 12, 8, 0.02, 320 + i))
    joinr(vg, "F1A_胡萝卜和洋葱", room=r, label_zh="胡萝卜和洋葱")
    # 摊开的菜谱（左页是孩子画的城堡）
    bx_, by_ = 16.55, KY1 - 0.2
    stand = kit.beveled_box((0.4, 0.035, 0.27), (bx_, by_ + 0.045, zc + 0.01), (-14, 0, 0), wd, "F1A_菜谱架", anchor="bottom", width=0.006)
    kit.tag(stand, room=r, float_ok=True)
    for i, (dx, key) in enumerate(((-0.092, "draw_castle"), (0.092, "parchment"))):
        a = math.radians(14)

        def q(u, v):
            return (bx_ + dx + u, by_ + 0.005 + v * math.sin(a), zc + 0.035 + v * math.cos(a))

        o = mesh("F1A_菜谱页%d" % i, [q(-0.088, 0), q(0.088, 0), q(0.088, 0.23), q(-0.088, 0.23)], [(0, 1, 2, 3)], T(key),
                 uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]], smooth=False)
        kit.tag(o, room=r, float_ok=True, label_zh="摊开的菜谱")


# ------------------------------------------------------------------ 给游戏留的属性（第 6 版接口约定第 2 版）
def _named(base):
    """名字正好是 base 或 base.001 这样的物体。"""
    return sorted([o for o in kit._objs(G["ROOT_COLL"]) if o.name == base or o.name.startswith(base + ".")], key=lambda o: o.name)


def _near(o, q):
    bpy.context.view_layer.update()
    a = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
    b = sum((q.matrix_world @ Vector(c) for c in q.bound_box), Vector()) / 8
    return math.hypot(a.x - b.x, a.y - b.y)


def merge_dish(main, others, reach=0.4):
    """一盘菜连盘子算一件：others 里离 main 最近的那几样并进 main（main 的名字和键不变）。"""
    for m in _named(main):
        add = []
        for n in others:
            add += [q for q in _named(n) if _near(m, q) <= reach and q not in add]
        if not add:
            continue
        m.data = m.data.copy()
        for q in add:
            if q.data.users > 1:
                q.data = q.data.copy()
        name = m.name
        G["join"]([m] + add, name)


def bottom_origin(o):
    """自己一份网格，原点挪到自己底部正中。"""
    o.data = o.data.copy()
    bpy.context.view_layer.update()
    ws = [o.matrix_world @ v.co for v in o.data.vertices]
    p = Vector(((min(v.x for v in ws) + max(v.x for v in ws)) / 2, (min(v.y for v in ws) + max(v.y for v in ws)) / 2, min(v.z for v in ws)))
    local = o.matrix_world.inverted() @ p
    o.data.transform(Matrix.Translation(-local))
    o.matrix_world = o.matrix_world @ Matrix.Translation(local)


GRAB = ("F1A_烤鸡", "F1A_第二只烤鸡", "F1A_奶油蛋糕", "F1A_cake_strawberry", "F1A_水果塔皮", "F1A_沙拉碗", "F1A_烤蔬菜盘", "F1A_汤盆", "F1A_紫葡萄",
        "F1A_面团", "F1A_擀开的面皮", "F1A_擀面杖", "F1A_城堡饼干", "F1A_糖霜城堡饼干", "F1A_生饼干坯", "F1A_饼干", "F1A_茶杯", "F1A_果汁壶",
        "F1A_牛奶壶", "F1A_牛奶瓶", "F1A_玻璃水瓶", "F1A_茶壶", "F1A_松饼", "F1A_大面包", "F1A_面包", "F1A_挂锅", "F1A_挂煎锅", "F1A_pan_brass",
        "F1A_pot_enamel", "F1A_铜水壶", "F1A_带盖铜锅", "F1A_铜沥水篮")
SIT = ("F1A_岛台吧凳", "F1A_孩子矮凳", "F1A_柚木凳", "F1A_换鞋凳", "F1A_圆厅矮软座", "F1A_软座垫", "F1A_茶室扶手椅")
LAMP = ("F1A_铜质大吊灯_F1", "F1A_岛台灯笼吊灯", "F1A_茶室小吊灯_F1", "F1A_茶室落地灯", "F1A_餐边柜台灯座", "F1A_壁灯罩_", "F1A_吸顶灯_F1",
        "F1A_餐桌烛台", "F1A_lantern_chandelier")


def game_tags():
    for base, others in (("F1A_烤鸡", ("F1A_烤鸡_盘", "F1A_烤鸡_香草", "F1A_烤鸡_柠檬片")),
                         ("F1A_第二只烤鸡", ("F1A_第二只烤鸡_盘", "F1A_第二只烤鸡_香草", "F1A_第二只烤鸡_柠檬片")),
                         ("F1A_水果塔皮", ("F1A_水果塔奶油", "F1A_水果塔草莓", "F1A_水果塔猕猴桃", "F1A_水果塔蓝莓")),
                         ("F1A_沙拉碗", ("F1A_沙拉生菜", "F1A_沙拉番茄")),
                         ("F1A_烤蔬菜盘", ("F1A_烤胡萝卜", "F1A_烤小土豆", "F1A_四季豆")),
                         ("F1A_松饼", ("F1A_松饼盘", "F1A_枫糖浆", "F1A_松饼莓果")),
                         ("F1A_牛奶瓶", ("F1A_瓶里牛奶",)),
                         ("F1A_城堡饼干", ("F1A_糖霜点", "F1A_糖霜塔顶")),
                         ("F1A_糖霜城堡饼干", ("F1A_糖霜点", "F1A_糖霜塔顶"))):
        merge_dish(base, others, 0.07 if "饼干" in base else 0.3)
    for base, k in (("F1A_烤鸡", 1.18), ("F1A_第二只烤鸡", 1.18), ("F1A_汤盆", 1.15), ("F1A_沙拉碗", 1.15), ("F1A_烤蔬菜盘", 1.15), ("F1A_紫葡萄", 1.2)):
        for o in _named(base):
            bottom_origin(o)
            o.scale = tuple(v * k for v in o.scale)
    ng = ns = nl = 0
    for o in list(kit._objs(G["ROOT_COLL"])):
        if o.type != "MESH":
            continue
        base = o.name.split(".")[0]
        if base in GRAB or base.startswith(("F1A_水果_", "F1A_洗好的")) or o.get("label_zh") in ("搪瓷锅", "铜煎锅"):
            bottom_origin(o)
            o["x_grab"] = True
            ng += 1
        elif base in SIT:
            bottom_origin(o)
            o["x_sit"] = True
            ns += 1
        elif base.startswith(LAMP):
            o.data = o.data.copy()
            o["x_switch"] = "lamp"
            nl += 1
        elif base == "F1A_法式电炉灶":
            o["x_switch"] = "fire"
    kit.log("游戏属性：能拿 %d，能坐 %d，灯 %d" % (ng, ns, nl))


# ------------------------------------------------------------------ 整段重做的房间
def objs_named(prefix):
    return sorted([o for o in kit._objs(G["ROOT_COLL"]) if o.name.startswith(prefix)], key=lambda o: o.name)


def dining_extra():
    r = "F1_DINING"
    cx, cy = 13.75, 4.6
    zt = F + 0.76
    bread_in_basket([o for o in objs_named("F1A_面包") if o.name == "F1A_面包" or o.name.startswith("F1A_面包.")], cx + 0.6, cy - 0.05, zt + 0.004, r)
    tureen(cx - 2.28, cy, zt + 0.006, r)
    roast_chicken(cx - 1.72, cy + 0.0, zt + 0.006, r, 0, "烤鸡")
    salad_bowl(cx - 0.9, cy - 0.04, zt + 0.006, r)
    grapes(cx - 0.36, cy - 0.16, zt + 0.006, r, "grape", 34, "紫葡萄")
    fruit_tart(cx + 0.28, cy + 0.03, zt + 0.006, r)
    veg_platter(cx + 1.54, cy - 0.04, zt + 0.006, r)
    roast_chicken(cx + 2.16, cy + 0.02, zt + 0.006, r, 180, "第二只烤鸡")
    bouquet(cx, cy, zt + 0.34, r, "餐桌玫瑰", r=0.17, n=19, leaves=14, seed=5)
    shrink_old_flowers()
    for dx in (-1.92, 1.92):
        bouquet(cx + dx, cy, zt + 0.3, r, "餐桌小玫瑰%+.0f" % dx, r=0.1, n=8, leaves=6, seed=int(dx * 10) + 30)
    for i, o in enumerate(objs_named("F1A_桌旗")):
        TL = 5.4
        xs = [cx - TL / 2 - 0.012, cx - TL / 2 - 0.01, cx - TL / 2 + 0.04] + [cx - TL / 2 + 0.3 + k * (TL - 0.6) / 8 for k in range(9)] + [cx + TL / 2 - 0.04, cx + TL / 2 + 0.01, cx + TL / 2 + 0.012]
        zs = [zt - 0.15, zt - 0.02, zt + 0.0045] + [zt + 0.0045] * 9 + [zt + 0.0045, zt - 0.02, zt - 0.15]
        vs, fs = [], []
        for k, (x, z) in enumerate(zip(xs, zs)):
            for w in (-0.29, -0.2, 0.2, 0.29):
                vs.append((x, cy + w, z + (0.0006 if abs(w) < 0.25 else 0.0)))
        for k in range(len(xs) - 1):
            for j in range(3):
                a = k * 4 + j
                fs.append((a, a + 4, a + 5, a + 1))
        n = mesh("tmp_run", vs, fs, T("linen_white"), smooth=False)
        swap(o, n)
    # 墙上的静物画（画框背要贴在镶板线脚面上：北 y=8.862，南 y=0.338；再往墙里就看不见）
    painting("静物画_北西", "paint_apples_monet", (10.95, 8.862, 2.12), 1.02, 0.82, "-y", r, "静物画：苹果和葡萄")
    painting("静物画_北东", "paint_fruit_roesen", (17.36, 8.862, 2.18), 1.3, 1.05, "-y", r, "静物画：满桌水果")
    painting("静物画_北角", "paint_flowers_renoir", (22.75, 8.862, 2.15), 0.95, 0.8, "-y", r, "静物画：菊花")
    painting("静物画_南西", "paint_magnolia_heade", (11.5, 0.338, 2.95), 1.1, 0.68, "+y", r, "静物画：玉兰")
    painting("静物画_南东", "paint_flowers_renoir", (16.0, 0.338, 2.95), 0.86, 0.72, "+y", r, "静物画：花")
    # 吊灯下的水晶串
    G["_bulb_srcs"]()
    for dx in (-1.3, 1.3):
        x, zr = cx + dx, G["C"] - 1.35
        for i in range(10):
            a = math.tau * i / 10
            for k in range(1, 4):
                d = kit.dup(G["CRYSTAL"], (x + 0.58 * math.cos(a), cy + 0.58 * math.sin(a), zr - 0.08 - k * 0.055), scale=1.15 - k * 0.14)
                kit.tag(d, role="hanging", float_ok=True)
        for i in range(8):
            a = math.tau * i / 8
            for k in range(3):
                d = kit.dup(G["CRYSTAL"], (x + (0.16 - k * 0.05) * math.cos(a), cy + (0.16 - k * 0.05) * math.sin(a), zr - 0.33 - k * 0.045), scale=1.2)
                kit.tag(d, role="hanging", float_ok=True)


def versailles():
    """拼花做在贴图里了；旧名字的两件改成四周的胡桃木走边和四角方花。"""
    r = "F1_DINING"
    x0, x1, y0, y1, xc, yc = 7.45, 23.68, 0.32, 8.62, 20.2, 3.75
    bx = []
    for d in (0.0, 0.16):
        a0, a1, b0, b1 = x0 + d, x1 - d, y0 + d, y1 - d
        xi, yi = xc - d, yc + d
        for (p, q) in (((a0, b0), (xi, b0)), ((xi, b0), (xi, yi)), ((xi, yi), (a1, yi)), ((a1, yi), (a1, b1)), ((a1, b1), (a0, b1)), ((a0, b1), (a0, b0))):
            bx.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, F + 0.0006, abs(q[0] - p[0]) + 0.05, abs(q[1] - p[1]) + 0.05, 0.0012, 0))
    o = G["cuboids"]("F1A_凡尔赛拼花框条", bx, M("胡桃木_深"))
    dd = []
    for (px, py) in ((x0 + 0.08, y0 + 0.08), (xc - 0.08, y0 + 0.08), (x0 + 0.08, y1 - 0.08), (x1 - 0.08, y1 - 0.08), (x1 - 0.08, yc + 0.08)):
        dd.append((px, py, F + 0.001, 0.26, 0.26, 0.002, 45))
        dd.append((px, py, F + 0.0012, 0.15, 0.15, 0.0024, 0))
    o2 = G["cuboids"]("F1A_凡尔赛拼花交叉条", dd, M("樱桃木_亮漆"))
    for q in (o, o2):
        kit.tag(q, role="floor", room=r, label_zh="凡尔赛拼花")


def turret_extra():
    r = "F1_TSE"
    cx, cy = 24.0, 0.0
    x, y = 24.15, -0.15
    zt = F + 0.76
    # 小圆桌布（垂 0.15 m）
    vs, fs = [], []
    S = 48
    for rr_, z, amp in ((0.0, zt + 0.0015, 0), (0.625, zt + 0.0015, 0), (0.64, zt - 0.03, 0.006), (0.665, zt - 0.15, 0.022)):
        for i in range(S):
            a = i / S * math.tau
            k = rr_ + amp * math.sin(a * 11)
            vs.append((x + k * math.cos(a), y + k * math.sin(a), z))
    for j in range(3):
        for i in range(S):
            a, b = j * S + i, j * S + (i + 1) % S
            fs.append((a, a + S, b + S, b))
    c = mesh("F1A_早餐桌布", vs, fs, T("linen_white"))
    kit.tag(c, room=r, float_ok=True, label_zh="亚麻桌布")
    z = zt + 0.002
    for i, (dx, dy) in enumerate(((0.3, -0.12), (0.02, -0.36))):
        px, py = x + dx, y + dy
        pl = china_plate(px, py, z, 0.11, "F1A_松饼盘", "china_rose")
        kit.tag(pl, room=r, float_ok=True)
        st = [blob("pk", (px + 0.004 * (k % 2), py, z + 0.017 + k * 0.016), 0.068 - 0.002 * k, 0.068 - 0.002 * k, 0.0095, T("pancake"), 18, 6, 0.02, 80 + k, 0.7) for k in range(4)]
        joinr(st, "F1A_松饼", room=r, label_zh="松饼", clickable=True)
        sy = blob("F1A_枫糖浆", (px, py, z + 0.078), 0.05, 0.046, 0.0042, mat.paint("#9A4B08", 0.06, name="F1A_枫糖"), 14, 4, 0.15, 90)
        kit.tag(sy, room=r, float_ok=True)
        bb = [blob("bb", (px + 0.022 * math.cos(k * 1.9), py + 0.022 * math.sin(k * 1.9), z + 0.089), 0.011, 0.011, 0.01, T("blueberry") if k % 2 else T("strawberry"), 8, 5) for k in range(5)]
        joinr(bb, "F1A_松饼莓果", room=r)
    for i, (dx, dy) in enumerate(((0.3, 0.02), (0.36, 0.12), (0.24, 0.14))):
        jam_jar(x + dx, y + dy, z, r, i)
    pit = [lathe([(0, 0), (0.05, 0), (0.07, 0.07), (0.052, 0.15), (0.056, 0.19), (0.05, 0.19), (0, 0.18)], 18, (x - 0.24, y - 0.32, z), T("china_blue"), "a"),
           tube("h", [(x - 0.30, y - 0.32, z + 0.16), (x - 0.35, y - 0.32, z + 0.11), (x - 0.305, y - 0.32, z + 0.05)], 0.009, 6, T("porcelain"))]
    joinr(pit, "F1A_牛奶壶", room=r, label_zh="牛奶壶")
    # 窗下矮软座（总高 0.29 m）+ 靠垫
    base, cush = [], []
    R_ = 2.93
    fabm = M("亚麻布_浅蓝")
    for i in range(7):
        a0 = math.radians(-108 + i * 22.5)
        am = a0 + math.radians(11.25)
        L = 2 * R_ * math.sin(math.radians(11.25)) + 0.04
        px, py = cx + R_ * math.cos(am), cy + R_ * math.sin(am)
        yaw = math.degrees(am) + 90
        base.append(kit.box((L, 0.46, 0.2), (px, py, F), (0, 0, yaw), T("cream"), "b", anchor="bottom"))
        cush.append(kit.beveled_box((L - 0.03, 0.46, 0.09), (px, py, F + 0.2), (0, 0, yaw), fabm, "c", anchor="bottom", width=0.035, segments=3))
        if i in (1, 3, 5):
            qx, qy = cx + (R_ + 0.11) * math.cos(am), cy + (R_ + 0.11) * math.sin(am)
            pw = kit.beveled_box((0.36, 0.11, 0.3), (qx, qy, F + 0.285), (-12, 0, yaw + 180), T("gingham") if i == 3 else M("天鹅绒_香槟金"), "F1A_软座抱枕", anchor="bottom", width=0.05, segments=3)
            kit.tag(pw, room=r, float_ok=True, label_zh="抱枕")
    joinr(base, "F1A_圆厅矮软座", room=r, label_zh="窗下矮软座", collide=True, clickable=True)
    joinr(cush, "F1A_圆厅软座垫", room=r)
    painting("早餐小画", "paint_house_monet", (20.62, 2.75, 1.9), 0.62, 0.48, "+x", r, "小画：花园里的家")


def kitchen_extra():
    r = "F1_KITCHEN"
    KX1, KY0, KY1 = G["KX1"], G["KY0"], G["KY1"]
    cookie_scene()
    kitchen_real()
    # 旧的孩子用品换样子（名字不变）
    for i, o in enumerate(objs_named("F1A_饼干")):
        t = cookie("castle" if i != 1 else "llama", 17.53 + 0.105 * i, 12.6 + 0.2, F + 0.662, 0.095, 15 * i - 15, name="tmp")[0]
        swap(o, t)
    for o in objs_named("F1A_面团"):
        if o.name == "F1A_面团":
            swap(o, blob("tmp", (17.43, 12.6 + 0.27, F + 0.69), 0.085, 0.078, 0.052, T("dough"), 18, 10, 0.05, 5, 0.6))
    for o in objs_named("F1A_擀面杖"):
        a = Vector((17.02, 12.6 + 0.33, F + 0.692))
        d = Vector((0.93, 0.25, 0)).normalized()
        pin = tube("tmp", [a + d * t for t in (0.0, 0.015, 0.075, 0.085, 0.335, 0.345, 0.405, 0.42)], [0.008, 0.015, 0.014, 0.029, 0.029, 0.014, 0.015, 0.008], 14, M("白橡木"))
        swap(o, pin)
    for o in objs_named("F1A_儿童面板"):
        swap(o, kit.beveled_box((0.62, 0.52, 0.012), (17.37, 12.4, F + 0.66), (0, 0, 3), M("白橡木"), "tmp", anchor="bottom", width=0.004))
    # 冰箱上孩子画的画 + 磁铁
    keys = ("draw_castle", "draw_llama", "draw_coaster")
    olds = objs_named("F1A_冰箱上的画")
    fy = KY1 - 0.32 - 0.31
    poss = ((23.08 - 0.2, F + 1.51), (23.08 + 0.14, F + 1.56), (23.08 - 0.06, F + 1.08))
    bpy.context.view_layer.update()
    for i, o in enumerate(olds[:3]):
        fr = [obj for obj in kit._objs(G["ROOT_COLL"]) if obj.name.startswith("F1A_fridge")]
        front = min((obj.matrix_world @ Vector(c)).y for obj in fr for q in [obj] for c in q.bound_box) if fr else fy
        px, pz = poss[i]
        yy = front - 0.004
        ang = math.radians(4 * (i - 1))
        vs = []
        for u, v in ((-0.11, -0.145), (0.11, -0.145), (0.11, 0.145), (-0.11, 0.145)):
            vs.append((px + u * math.cos(ang) - v * math.sin(ang), yy, pz + u * math.sin(ang) + v * math.cos(ang)))
        n = mesh("tmp_draw", vs, [(0, 1, 2, 3)], T(keys[i]), uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]], smooth=False)
        swap(o, n)
        mg = blob("F1A_冰箱贴", (px, yy - 0.006, pz + 0.135), 0.017, 0.009, 0.017, mat.paint(("#D7332B", "#F2C230", "#2E6FD0")[i], 0.3, name="F1A_冰箱贴%d" % i), 10, 6)
        kit.tag(mg, room=r, float_ok=True, role="wall_mounted")
    # 黑板写上今天做什么；粉笔放在下沿
    for o in objs_named("F1A_留言黑板"):
        yy = KY0 + 0.056
        n = mesh("tmp_chalk", [(17.0 + 0.8, yy, F + 1.45), (17.0 - 0.8, yy, F + 1.45), (17.0 - 0.8, yy, F + 2.35), (17.0 + 0.8, yy, F + 2.35)],
                 [(0, 1, 2, 3)], T("chalk"), uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]], smooth=False)
        swap(o, n)
    for o in objs_named("F1A_粉笔字"):
        cs = [tube("ck", [(16.7 + 0.14 * i, KY0 + 0.09, F + 1.43), (16.78 + 0.14 * i, KY0 + 0.095, F + 1.43)], 0.008, 8,
                   mat.paint(("#F4F1E6", "#F6A8B8", "#F6D36B")[i], 0.9, name="F1A_粉笔%d" % i)) for i in range(3)]
        cs.append(kit.box((1.6, 0.07, 0.018), (17.0, KY0 + 0.085, F + 1.404), None, M("白橡木"), "ledge"))
        swap(o, G["join"](cs, "tmp_ck"))
    # 灶台、水槽墙换手工白砖
    for o in objs_named("F1A_灶台墙砖") + objs_named("F1A_水槽墙砖"):
        o.data = o.data.copy()
        o.data.materials[0] = T("subway")
    for o in objs_named("F1A_地面_F1_KITCHEN"):
        o.data.materials[0] = T("kfloor")
    # 窗台香草、台面小盆
    for i, (yy, k) in enumerate(((9.55, 0), (9.95, 1), (10.35, 2), (14.2, 2), (14.75, 0))):
        herb_pot(KX1 - 0.085, yy, F + 0.6, r, k, 90 + i)
    for i, (xx, k) in enumerate(((15.45, 0), (15.66, 1))):
        herb_pot(xx, KY1 - 0.2, F + 0.92, r, k, 120 + i)
    # 台面生活气：面包板上的长面包、果酱、面粉袋
    bd = kit.beveled_box((0.42, 0.24, 0.025), (16.86, KY0 + 0.24, F + 0.9), None, M("白橡木"), "F1A_切面包板", anchor="bottom", width=0.006)
    kit.tag(bd, room=r, float_ok=True)
    lf = [blob("loaf", (16.81, KY0 + 0.25, F + 0.985), 0.14, 0.072, 0.065, T("crust"), 18, 10, 0.02, 7, 0.75, 8),
          disc("cut", (16.99, KY0 + 0.2, F + 0.927), 0.05, T("dough"), 14, 0.006)]
    joinr(lf, "F1A_大面包", room=r, label_zh="面包")
    for i in range(3):
        jam_jar(19.0 + 0.11 * i, KY1 - 0.42, F + 0.92, r, i)
    flour_sack(17.98, KY0 + 0.24, F + 0.9, r, 1, "F1A_糖袋", 0.85)


def pantry_extra():
    r = "F1_PANTRY"
    X1 = 15.0 - 0.1 - 0.02
    for i, (yy, idx) in enumerate(((13.6, 0), (14.0, 1), (14.4, 2))):
        flour_sack(X1 - 0.75, yy, F, r, idx, "F1A_地上粮袋%d" % i, 1.5)
    for i in range(6):
        jam_jar(11.35, 12.5 + i * 0.13, F + 0.12 + 2 * (4.55 - 0.04 - F - 0.15) / 9 + 0.013, r, i)


# ------------------------------------------------------------------ 柜门加框
def cab_run(x, y, rot, L, D_, h, room, name, body=None, top=None, doors="door", **kw):
    if name.startswith("靠窗软座柜"):
        h = 0.22                                   # 窗台 0.6 的窗下，能站的面不高过 0.3
    zt = G["_cab_run"](x, y, rot, L, D_, h, room, name, body=body, top=top, doors=doors, **kw)
    if doors and room in ("F1_KITCHEN", "F1_SERVERY", "F1_DINING") and h > 0.35:
        tr = G["TR"](x, y, rot)
        toe = kw.get("toe", True)
        tk = 0.1 if toe else 0.0
        hb = h - tk - (kw.get("top_t", 0.04) if top else 0)
        nd = max(1, int(round(L / 0.5)))
        dw = L / nd
        bx = []
        for i in range(nd):
            lx = -L / 2 + dw * (i + 0.5)
            cells = [(F + tk + 0.02 + (hb - 0.04) / 3 * k, (hb - 0.04) / 3) for k in range(3)] if doors == "drawer" else [(F + tk + 0.008, hb - 0.016)]
            for z0, hh in cells:
                fw = 0.038 if hh < 0.35 else 0.055
                for (ox, oz, sx, sz, d) in ((0, fw / 2 + 0.006, dw - 0.02, fw, 0.012), (0, hh - fw / 2 - 0.006, dw - 0.02, fw, 0.012),
                                            (-dw / 2 + fw / 2 + 0.01, hh / 2, fw, hh - 2 * fw - 0.012, 0.012), (dw / 2 - fw / 2 - 0.01, hh / 2, fw, hh - 2 * fw - 0.012, 0.012),
                                            (0, hh / 2, max(0.03, dw - 2 * fw - 0.07), max(0.02, hh - 2 * fw - 0.05), 0.007)):
                    p = tr(lx + ox, -D_ / 2 - 0.004 - d / 2)
                    bx.append((p[0], p[1], z0 + oz, sx, d, sz, rot))
        o = G["cuboids"]("F1A_门框线_" + name, bx, body or G["CREAM"])
        kit.tag(o, room=room, float_ok=True)
    return zt


# ------------------------------------------------------------------ 网页 / 手机减面：主角留形，次要小件省面
ROUND_KEEP = ("F1A_铜质大吊灯", "F1A_茶室小吊灯", "F1A_岛台吧凳", "F1A_孩子矮凳", "F1A_中岛铜水槽", "F1A_滚筒洗衣机", "F1A_蛋糕台",
              "F1A_奶油蛋糕", "F1A_玻璃罩", "F1A_铜沥水篮", "F1A_面粉碗", "F1A_茶室落地灯", "F1A_面包篮", "F1A_蛋糕高脚盘",
              "F1A_茶杯", "F1A_茶壶", "F1A_雨衣_", "F1A_雨靴", "F1A_雨伞", "F1A_柜门_", "F1A_抽屉_")
WEB_KEEP = tuple((n, None) for n in ROUND_KEEP) + (("F1A_餐椅源", 0.45), ("F1A_餐位一套", 0.45), ("F1A_烤鸡", 0.6), ("F1A_第二只烤鸡", 0.6), ("F1A_汤盆", 0.6), ("F1A_水果塔", 0.6),
            ("F1A_沙拉", 0.6), ("F1A_烤", 0.6), ("F1A_餐桌玫瑰", 0.55), ("F1A_餐桌小玫瑰", 0.4), ("F1A_中岛花", 0.45), ("F1A_窗帘_", 0.5),
            ("F1A_帘头", 0.6), ("F1A_静物画", 0.45), ("F1A_早餐小画", 0.45), ("F1A_紫葡萄", 0.7), ("F1A_面包", 0.55), ("F1A_大面包", 0.55),
            ("F1A_挂", 0.6), ("F1A_城堡", None), ("F1A_生饼干", None), ("F1A_擀", None), ("F1A_糖霜", None), ("F1A_早餐桌布", 0.7))
WEB_CUT = (("F1A_柜中酒杯", 0.3), ("F1A_柜中盘", 0.5), ("F1A_备餐叠盘", 0.45), ("F1A_蓝白瓷盘", 0.5), ("F1A_储物玻璃罐", 0.45), ("F1A_柜拉手", 0.45),
           ("F1A_烛泡", 0.45), ("F1A_茶杯", 0.45), ("F1A_茶碟", 0.45), ("F1A_托盘酒杯", 0.4), ("F1A_上菜桌酒杯", 0.4), ("F1A_炉圈", 0.45),
           ("F1A_搁板碗", 0.45), ("F1A_果酱", 0.45), ("F1A_香草盆", 0.45), ("F1A_水果_", 0.6), ("F1A_吸顶灯", 0.45), ("F1A_叠盘", 0.45))
MOBILE_DROP = ("F1A_花叶", "F1A_香草叶", "F1A_水果塔蓝莓", "F1A_水果塔猕猴桃", "F1A_松饼莓果", "F1A_冰箱贴", "F1A_帘穗", "F1A_帘头流苏边",
               "F1A_打蛋器", "F1A_彩糖粒", "F1A_晾饼干架", "F1A_面团边角", "F1A_四季豆", "F1A_烤胡萝卜", "F1A_果酱布盖", "F1A_果酱标签",
               "F1A_沙拉番茄", "F1A_糖霜点", "F1A_糖霜塔顶", "F1A_面粉勺", "F1A_鸡蛋",
               "F1A_果酱瓶", "F1A_蒜辫", "F1A_挂着的", "F1A_擦手巾", "F1A_立着的案板", "F1A_菜谱",
               "F1A_洗好的", "F1A_胡萝卜和洋葱")


def _lookup(table, name):
    for pre, r in table:
        if name.startswith(pre):
            return True, r
    return False, None


# 一块里最多 6 套 2K（2.7 甲）：台面石、胡桃木、橡木、人字拼、樱桃木、丝绒
KEEP2K = ("Marble012", "smoked_walnut", "oak_veneer", "herringbone", "lacquered_cherry", "velour_velvet")


def shrink_images(limit, keep=()):
    """只改内存里的图给导出用（高精 .blend 这时已经存好了）。"""
    n = 0
    for img in bpy.data.images:
        if img.type != "IMAGE" or (keep and img.name.startswith(keep)):
            continue
        w, h = img.size
        lim = min(limit, 512) if img.name.startswith("Metal") else limit
        if max(w, h) <= lim:
            continue
        k = lim / max(w, h)
        img.scale(max(1, int(w * k)), max(1, int(h * k)))
        img.pack()
        n += 1
    kit.log("缩图 %d 张（上限 %d）" % (n, limit))


def web_version(coll, asset_ratio=0.33, own_ratio=0.5):
    shrink_images(1024, KEEP2K)
    objs = list(kit._objs(coll))
    for o in objs:
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)

    def pick(o, t):
        if any(k in o.data.name for k in ("toilet", "succulent", "pot_plant", "kettle_electric", "pot_enamel")):
            return asset_ratio * 0.45 if t > 200 else None
        hit, r = _lookup(WEB_KEEP, o.name)
        if hit:
            return r if t > 120 else None
        hit, r = _lookup(WEB_CUT, o.name)
        if hit:
            return r if t >= 30 else None
        if o.get("asset"):
            return asset_ratio * 0.68 if t > 600 else None
        if t > 4000:
            return own_ratio * 0.9
        if t > 300:
            return min(0.6, own_ratio * 1.3)
        return None

    n = G["decimate"](coll, pick, "_网页")
    for o in kit._objs(coll):
        if o.type == "MESH":
            o.data.validate()
    kit.log("网页版：减面网格 %d 个" % n)


def mobile_version(coll):
    shrink_images(512)
    k = 0
    for o in list(kit._objs(coll)):
        if o.type == "MESH" and o.name.startswith(MOBILE_DROP):
            bpy.data.objects.remove(o, do_unlink=True)
            k += 1
    G["_mobile_version"](coll)
    total = lambda: sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in kit._objs(coll) if o.type == "MESH")
    for step in range(3):
        now = total()
        if now <= MOBILE_CAP:
            break
        big = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in kit._objs(coll)
                  if o.type == "MESH" and sum(len(p.vertices) - 2 for p in o.data.polygons) >= 90)
        ratio = max(0.4, 1.0 - (now - MOBILE_CAP) * 1.08 / max(big, 1))
        G["decimate"](coll, lambda o, t: ratio if t >= 90 else None, "_手机%d" % step)
        for o in kit._objs(coll):
            if o.type == "MESH":
                o.data.validate()
        kit.log("手机版再减一遍 %.2f：%d → %d" % (ratio, now, total()))
    kit.log("手机版新增小件去掉 %d 个" % k)


MOBILE_CAP = 10 ** 9


# ------------------------------------------------------------------ 接线
def patch(g):
    global G
    G = g
    g["_cab_run"] = g["cab_run"]
    g["_mobile_version"] = g["mobile_version"]
    g["mobile_version"] = mobile_version
    g["web_version"] = web_version
    g["cab_run"] = cab_run
    g["place_setting_src"] = place_setting_src
    g["chair_src"] = chair_src
    g["curtains"] = curtains
    g["pot_rack"] = pot_rack
    g["versailles"] = versailles
    wf = g["wall_finishes"]

    def wall_finishes():
        g["WALL_MAT"]["F1_DINING"] = T("damask")
        wf()

    g["wall_finishes"] = wall_finishes
    for nm, extra in (("dining", dining_extra), ("breakfast", turret_extra), ("kitchen", kitchen_extra), ("pantry", pantry_extra)):
        def mk(old, ex):
            def f():
                old()
                ex()
            return f
        g[nm] = mk(g[nm], extra)


def finish_look(coll):
    """全部建完以后：换贴图料子、软座垫跟着矮下去、餐厅地面换拼花。灯不动（第 5 版室内光约定）。"""
    retex(coll)
    for o in objs_named("F1A_地面_F1_DINING"):
        o.data.materials[0] = T("parquet")
    for o in objs_named("F1A_软座垫") + objs_named("F1A_软座靠垫"):
        o.location.z -= 0.2
    game_tags()

# -*- coding: utf-8 -*-
"""F1B_kit.py —— F1B 第 5 版（v4）自用的小工具：画贴图、叶片和树干网格、苔藓石头。只给 F1B 用。"""
import math
import os
import random

import bmesh
import bpy
import numpy as np

import kit
import mat

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEXDIR = os.path.join(ROOT, "blender", "out", "F1B_tex")
ADIR = os.path.join(ROOT, "assets", "r5", "F1B")
ROOT_COLL = [None]
F = 0.15


def coll():
    return ROOT_COLL[0]


# ------------------------------------------------------------------ 数组和噪声
def hx(h):
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)], np.float32)


def vnoise(h, w, cell, seed):
    """二维值噪声 0..1，cell = 格子像素数。"""
    rng = np.random.default_rng(seed)
    gh, gw = int(h / cell) + 3, int(w / cell) + 3
    g = rng.random((gh, gw)).astype(np.float32)
    y = np.arange(h, dtype=np.float32) / cell
    x = np.arange(w, dtype=np.float32) / cell
    y0, x0 = y.astype(np.int32), x.astype(np.int32)
    ty, tx = (y - y0)[:, None], (x - x0)[None, :]
    ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
    a = g[y0][:, x0]
    b = g[y0][:, x0 + 1]
    c = g[y0 + 1][:, x0]
    d = g[y0 + 1][:, x0 + 1]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fbm(h, w, cell, seed, octaves=4):
    out, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octaves):
        out += amp * vnoise(h, w, max(1.5, cell / (2 ** o)), seed + 17 * o)
        tot += amp
        amp *= 0.5
    return out / tot


def save_img(name, arr, fmt="PNG", quality=90):
    """arr: (H, W, 3 或 4)，第 0 行是图的上边。存到 F1B_tex，返回路径。"""
    os.makedirs(TEXDIR, exist_ok=True)
    h, w = arr.shape[:2]
    a4 = np.ones((h, w, 4), np.float32)
    a4[..., :arr.shape[2]] = arr
    alpha = arr.shape[2] == 4
    p = os.path.join(TEXDIR, name + (".png" if fmt == "PNG" else ".jpg"))
    im = bpy.data.images.new("F1B_" + name, w, h, alpha=alpha)
    im.pixels.foreach_set(np.clip(a4[::-1], 0, 1).astype(np.float32).ravel())
    im.filepath_raw = p
    im.file_format = fmt
    bpy.context.scene.render.image_settings.quality = quality
    im.save()
    bpy.data.images.remove(im)
    return p


# ------------------------------------------------------------------ 材质
def img_mat(name, path, size_m=None, rough=0.8, alpha=False, emit=0.0, emit_path=None, double=True, spec=0.3,
            tint=None):
    """贴图材质。size_m 给了就按米平铺（UV 是米）；alpha=True 做裁剪透明；emit>0 同图自发光。"""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    src = tx.outputs["Color"]
    if size_m:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / size_m[0], 1.0 / size_m[1], 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nt.links.new(src, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    if alpha:
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.45
        nt.links.new(tx.outputs["Alpha"], gt.inputs[0])
        nt.links.new(gt.outputs[0], b.inputs["Alpha"])
        m.surface_render_method = "DITHERED"
    if emit > 0:
        nt.links.new(src, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    m.use_backface_culling = not double
    return m


def flat_mat(name, hexc, rough=0.6, emit=0.0, metal=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes.get("Principled BSDF")
    c = mat.hex2lin(hexc)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit > 0:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = emit
    return m


# ------------------------------------------------------------------ 网格
def mesh(name, verts, faces, m, uvs=None, smooth=False, link=True, loc=(0, 0, 0)):
    """uvs: 按面角给 [[(u,v)...] 每面]，不给就按世界尺寸盒投影。"""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if m is not None:
        for mm in (m if isinstance(m, (list, tuple)) else [m]):
            me.materials.append(mm)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    o.location = loc
    if link:
        coll().objects.link(o)
    if uvs is None:
        kit.uv_world_box(o)
    else:
        uvl = me.uv_layers.new(name="UVMap")
        for p, fu in zip(me.polygons, uvs):
            for li, uv in zip(p.loop_indices, fu):
                uvl.data[li].uv = uv
    return o


def inst(src_me, name, loc, rot=(0, 0, 0), scale=(1, 1, 1)):
    """同一网格的链接复制（导出成 GPU 实例）。rot 是度。"""
    o = bpy.data.objects.new(name, src_me)
    coll().objects.link(o)
    o.location = loc
    o.rotation_euler = tuple(math.radians(a) for a in rot)
    o.scale = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    return o


def proto(obj):
    """把样板物体从场景里摘掉，只留网格给 inst 用。"""
    me = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    return me


def tube(name, pts, radii, m, sides=10, bump=0.0, seed=0, cap=True, link=True, uv_scale=1.0):
    """沿折线的变径管（树干、枝、绳、藤）。UV 以米计：u 绕一圈，v 沿长度。"""
    rng = random.Random(seed)
    n = len(pts)
    vs, fs, uvs = [], [], []
    lens = [0.0]
    for i in range(1, n):
        lens.append(lens[-1] + math.dist(pts[i - 1], pts[i]))
    frames = []
    e1 = None
    for i in range(n):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        t = np.array(b, float) - np.array(a, float)
        t /= (np.linalg.norm(t) or 1.0)
        if e1 is None:
            ref = np.array((1.0, 0, 0) if abs(t[0]) < 0.9 else (0, 1.0, 0))
            e1 = np.cross(t, ref)
        else:
            e1 = e1 - t * np.dot(e1, t)
        e1 = e1 / (np.linalg.norm(e1) or 1.0)
        frames.append((e1.copy(), np.cross(t, e1)))
    bumps = [1.0 + bump * (rng.random() - 0.5) * 2 for _ in range(sides)]
    for i in range(n):
        u1, u2 = frames[i]
        for k in range(sides):
            a = 2 * math.pi * k / sides
            r = radii[i] * bumps[k] * (1.0 + bump * 0.6 * (rng.random() - 0.5))
            p = np.array(pts[i], float) + r * (math.cos(a) * u1 + math.sin(a) * u2)
            vs.append((float(p[0]), float(p[1]), float(p[2])))
    circ = 2 * math.pi * (sum(radii) / n)
    for i in range(n - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            fs.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
            u0, u1_ = circ * k / sides * uv_scale, circ * (k + 1) / sides * uv_scale
            uvs.append([(u0, lens[i]), (u1_, lens[i]), (u1_, lens[i + 1]), (u0, lens[i + 1])])
    if cap:
        for ring, rev in ((0, True), (n - 1, False)):
            idx = [ring * sides + k for k in range(sides)]
            if rev:
                idx = idx[::-1]
            fs.append(tuple(idx))
            uvs.append([(0.1 * math.cos(2 * math.pi * k / sides), 0.1 * math.sin(2 * math.pi * k / sides))
                        for k in range(sides)])
    return mesh(name, vs, fs, m, uvs=uvs, smooth=True, link=link)


def blob(name, r, m, sub=3, noise=0.25, freq=2.2, seed=0, scale=(1, 1, 1), loc=(0, 0, 0), flat_bottom=None,
         link=True, smooth=True):
    """带噪声的球：苔藓团、石头、云。flat_bottom: 低于这个局部 z 的点压平。"""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    rng = random.Random(seed)
    waves = [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0, 6.28)) for _ in range(5)]
    for v in bm.verts:
        d = v.co.normalized()
        s = 0.0
        for i, (a, b, c, ph) in enumerate(waves):
            s += math.sin((a * d.x + b * d.y + c * d.z) * freq * (1 + i * 0.7) + ph) / (1 + i * 0.6)
        v.co = d * r * (1 + noise * s / 2.2)
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
        if flat_bottom is not None and v.co.z < flat_bottom:
            v.co.z = flat_bottom
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    o.location = loc
    if link:
        coll().objects.link(o)
    kit.uv_world_box(o)
    return o


def card_strip(name, length, width, cell, m, droop=0.3, segs=5, cup=0.12, lift=0.0, link=False):
    """沿 +X 伸出的弯叶片卡（蕨叶、棕榈叶、藤）：根在原点，先抬 lift 再下垂 droop。cell=(u0,v0,u1,v1)。"""
    u0, v0, u1, v1 = cell
    vs, fs, uvs = [], [], []
    for i in range(segs + 1):
        t = i / segs
        x = length * t * (1 - 0.12 * t * droop)
        z = lift * length * math.sin(math.pi * min(1.0, t * 1.1)) - droop * length * t * t
        for j, s in enumerate((-0.5, 0.0, 0.5)):
            vs.append((x, s * width, z + (cup * width if j != 1 else 0.0)))
    for i in range(segs):
        for j in range(2):
            a = i * 3 + j
            fs.append((a, a + 3, a + 4, a + 1))
            ua, ub = u0 + (u1 - u0) * i / segs, u0 + (u1 - u0) * (i + 1) / segs
            va, vb = v0 + (v1 - v0) * j / 2, v0 + (v1 - v0) * (j + 1) / 2
            uvs.append([(ua, va), (ub, va), (ub, vb), (ua, vb)])
    return mesh(name, vs, fs, m, uvs=uvs, smooth=True, link=link)


def card_puff(name, size, cell, m, cup=0.22, link=False, n=2):
    """一团叶：n×n 格的弯方片，中心在原点，面朝 +Z。"""
    u0, v0, u1, v1 = cell
    vs, fs, uvs = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = i / n - 0.5, j / n - 0.5
            vs.append((x * size, y * size, -cup * size * (x * x + y * y) * 2))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            fs.append((a, a + 1, a + n + 2, a + n + 1))
            ua, ub = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            va, vb = v0 + (v1 - v0) * j / n, v0 + (v1 - v0) * (j + 1) / n
            uvs.append([(ua, va), (ub, va), (ub, vb), (ua, vb)])
    return mesh(name, vs, fs, m, uvs=uvs, smooth=True, link=link)


def big_leaf(name, length, width, m, stem=0.25, droop=0.35, fold=0.18, segs=8, rect=(0, 0, 1, 1), link=False,
             shape="banana"):
    """实体大叶（不用透明）：根在原点沿 +X。叶柄 + 弯叶面，中脉处折一下。rect = 贴图里叶子占的 UV 框。"""
    u0, v0, u1, v1 = rect
    vs, fs, uvs = [], [], []

    def curve(t):
        x = stem + length * t
        z = 0.22 * length * math.sin(math.pi * 0.55 * t) - droop * length * t * t
        return x, z

    def half(t):
        if shape == "round":
            return width / 2 * max(0.04, math.sin(math.pi * min(0.999, 0.06 + 0.92 * t))) ** 0.6
        return width / 2 * max(0.04, math.sin(math.pi * min(0.999, 0.05 + 0.93 * t)) ** 0.85)
    for i in range(segs + 1):
        t = i / segs
        x, z = curve(t)
        w = half(t)
        wav = 0.012 * math.sin(t * 19.0)
        for j, s in enumerate((-1.0, -0.55, 0.0, 0.55, 1.0)):
            vs.append((x, s * w, z + fold * w * abs(s) + (wav if abs(s) == 1.0 else 0.0)))
    for i in range(segs):
        for j in range(4):
            a = i * 5 + j
            fs.append((a, a + 5, a + 6, a + 1))
            ua, ub = u0 + (u1 - u0) * i / segs, u0 + (u1 - u0) * (i + 1) / segs
            va, vb = v0 + (v1 - v0) * j / 4, v0 + (v1 - v0) * (j + 1) / 4
            uvs.append([(ua, va), (ub, va), (ub, vb), (ua, vb)])
    o = mesh(name, vs, fs, m, uvs=uvs, smooth=True, link=link)
    if stem > 0:
        x0, z0 = curve(0)
        st = tube(name + "_柄", [(0, 0, 0), (x0 * 0.55, 0, z0 * 0.4 + 0.02), (x0 + 0.01, 0, z0 + 0.004)],
                  [width * 0.05, width * 0.038, width * 0.02], m, sides=5, cap=False, link=False)
        uvl = st.data.uv_layers.active
        for li in range(len(uvl.data)):
            uvl.data[li].uv = (u0 + (u1 - u0) * 0.5, (v0 + v1) / 2)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.from_mesh(st.data)
        bm.to_mesh(o.data)
        bm.free()
        for p in o.data.polygons:
            p.use_smooth = True
        bpy.data.objects.remove(st, do_unlink=True)
    return o


def join_meshes(name, objs, link=True):
    """把几个物体并成一个网格物体（保留各自材质、UV、位置）。"""
    bm = bmesh.new()
    mats = []
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_basis)
        remap = []
        for mm in me.materials:
            if mm not in mats:
                mats.append(mm)
            remap.append(mats.index(mm))
        idx = [remap[p.material_index] if remap else 0 for p in me.polygons]
        for p, i in zip(me.polygons, idx):
            p.material_index = i
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    for mm in mats:
        out.materials.append(mm)
    bm.to_mesh(out)
    bm.free()
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    ob = bpy.data.objects.new(name, out)
    if link:
        coll().objects.link(ob)
    return ob


# ------------------------------------------------------------------ 下载来的模型（只当网格和贴图读）
def import_asset(gltf_rel, name, target_tris, link=False):
    """读 assets/r5/ 下的 gltf，并成一个网格，减面到约 target_tris，原点放在底面中心。返回网格。"""
    p = os.path.join(ROOT, "assets", "r5", gltf_rel)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    ms = []
    for o in new:
        if o.type == "MESH":
            me = o.data.copy()
            me.transform(o.matrix_world)
            tmp = bpy.data.objects.new(name + "_tmp", me)
            bpy.context.scene.collection.objects.link(tmp)
            ms.append(tmp)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    ob = join_meshes(name, ms, link=False)
    bpy.context.scene.collection.objects.link(ob)
    tris = sum(len(q.vertices) - 2 for q in ob.data.polygons)
    if tris > target_tris:
        md = ob.modifiers.new("dec", "DECIMATE")
        md.ratio = target_tris / tris
        md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.name = name
        ob.modifiers.clear()
        ob.data = me
    me = ob.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    for v in me.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= z0
    me["dims"] = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - z0]
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


# ------------------------------------------------------------------ 画叶子
def _leaf(img, cx, cy, ang, ln, wd, col, seed, vein=True, shape=0.8, tipdark=0.0):
    """在 RGBA 图上画一片叶：根 (cx,cy)，方向 ang（弧度，屏幕坐标），长 ln、宽 wd（像素）。"""
    H, W = img.shape[:2]
    ca, sa = math.cos(ang), math.sin(ang)
    r = int(ln + wd) + 2
    x0, x1 = max(0, int(cx - r)), min(W, int(cx + r))
    y0, y1 = max(0, int(cy - r)), min(H, int(cy + r))
    if x1 <= x0 or y1 <= y0:
        return
    X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32) - cx, np.arange(y0, y1, dtype=np.float32) - cy)
    u = (X * ca + Y * sa) / ln
    v = (-X * sa + Y * ca) / (wd / 2)
    hw = np.where((u > 0) & (u < 1), np.sin(np.pi * np.clip(u, 0, 1) ** shape), 0.0)
    a = np.clip((hw - np.abs(v)) * (wd / 2) + 0.5, 0, 1) * ((u > 0) & (u < 1))
    if not a.any():
        return
    rng = np.random.default_rng(seed)
    base = np.array(col, np.float32)
    shade = 0.86 + 0.28 * np.clip(u, 0, 1) - 0.16 * np.abs(v / np.maximum(hw, 0.05)) ** 2
    shade = shade + np.where(v > 0, 0.06, -0.05)
    nz = vnoise(y1 - y0, x1 - x0, max(3.0, wd / 7), seed)
    shade = shade * (0.9 + 0.2 * nz)
    c = base[None, None, :] * shade[..., None]
    if vein:
        mid = np.exp(-(v * wd / 2 / max(1.2, wd * 0.022)) ** 2)
        side = np.clip(np.sin((u * 9.0 - np.abs(v) * 2.4) * math.pi), 0, 1) ** 14
        k = np.clip(mid * 0.55 + side * 0.22, 0, 1)[..., None]
        c = c * (1 - k) + np.minimum(base * 1.55 + 0.08, 1.0) * k
    if tipdark:
        c = c * (1 - tipdark * np.clip((u - 0.75) * 4, 0, 1))[..., None]
    a3 = a[..., None]
    reg = img[y0:y1, x0:x1]
    reg[..., :3] = reg[..., :3] * (1 - a3) + c * a3
    reg[..., 3] = np.maximum(reg[..., 3], a)


def _line(img, p, q, w0, w1, col):
    H, W = img.shape[:2]
    r = int(max(w0, w1)) + 2
    x0, x1 = max(0, int(min(p[0], q[0]) - r)), min(W, int(max(p[0], q[0]) + r))
    y0, y1 = max(0, int(min(p[1], q[1]) - r)), min(H, int(max(p[1], q[1]) + r))
    if x1 <= x0 or y1 <= y0:
        return
    X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
    dx, dy = q[0] - p[0], q[1] - p[1]
    L2 = dx * dx + dy * dy or 1.0
    t = np.clip(((X - p[0]) * dx + (Y - p[1]) * dy) / L2, 0, 1)
    d = np.hypot(X - (p[0] + dx * t), Y - (p[1] + dy * t))
    a = np.clip(w0 + (w1 - w0) * t - d + 0.5, 0, 1)[..., None]
    reg = img[y0:y1, x0:x1]
    reg[..., :3] = reg[..., :3] * (1 - a) + np.array(col, np.float32) * a
    reg[..., 3] = np.maximum(reg[..., 3], a[..., 0])


# 叶图集 4 格（UV）：阔叶团、棕榈叶、蕨叶、藤
CELL_PUFF = (0.0, 0.5, 0.5, 1.0)
CELL_PALM = (0.5, 0.5, 1.0, 1.0)
CELL_FERN = (0.0, 0.0, 0.5, 0.5)
CELL_VINE = (0.5, 0.0, 1.0, 0.5)


def leaf_atlas():
    rng = random.Random(5)
    S = 2048
    img = np.zeros((S, S, 4), np.float32)
    greens = [hx(c) for c in ("#2F6B24", "#3F8230", "#56983A", "#6FAE45", "#86BF52", "#4A8B3C", "#9CCB5E")]
    # 阔叶团（左上）
    q = img[0:1024, 0:1024]
    for k in range(150):
        a = rng.uniform(0, 2 * math.pi)
        rr = 330 * math.sqrt(rng.random())
        cx, cy = 512 + rr * math.cos(a), 512 + rr * math.sin(a)
        ang = a + rng.uniform(-0.9, 0.9)
        ln = rng.uniform(120, 200)
        col = greens[min(6, int(k / 150 * 6 + rng.random()))]
        _leaf(q, cx, cy, ang, ln, ln * rng.uniform(0.46, 0.6), col, 100 + k)
    # 棕榈叶（右上）：叶轴沿 +x
    q = img[0:1024, 1024:2048]
    _line(q, (10, 512), (990, 520), 11, 3, hx("#7A8F3A"))
    for k in range(34):
        t = k / 34
        x = 40 + 900 * t
        ln = 420 * math.sin(math.pi * (0.16 + 0.78 * t)) ** 0.7
        for s in (-1, 1):
            col = greens[2 + (k + (s > 0)) % 4]
            _leaf(q, x, 512, s * (1.08 - 0.55 * t) + rng.uniform(-0.05, 0.05), ln, 52, col, 400 + k * 2 + (s > 0),
                  shape=0.7, tipdark=0.12)
    # 蕨叶（左下）
    q = img[1024:2048, 0:1024]
    _line(q, (10, 512), (1000, 512), 9, 2, hx("#6B7E33"))
    for k in range(30):
        t = k / 30
        x = 50 + 930 * t
        ln = 300 * (1 - t) ** 0.55 * (0.55 + 0.45 * min(1.0, t * 5))
        for s in (-1, 1):
            col = greens[3 + (k % 3)]
            _leaf(q, x + (14 if s > 0 else 0), 512, s * (1.38 - 0.35 * t), max(40.0, ln), 56 * (1 - t * 0.55), col,
                  700 + k * 2 + (s > 0), shape=0.55)
    # 球兰藤（右下）：从上往下垂
    q = img[1024:2048, 1024:2048]
    for strand, (sx, ph) in enumerate(((250, 0.0), (520, 2.1), (790, 4.0))):
        prev = (sx, 0)
        n = 26
        for i in range(1, n + 1):
            y = 980 * i / n
            x = sx + 70 * math.sin(y * 0.011 + ph)
            _line(q, prev, (x, y), 5, 4, hx("#5F7A34"))
            s = 1 if i % 2 else -1
            _leaf(q, x, y, math.pi / 2 - s * rng.uniform(0.8, 1.45), rng.uniform(78, 130), rng.uniform(48, 74),
                  greens[1 + rng.randrange(5)], 900 + strand * 40 + i, shape=0.72)
            prev = (x, y)
    # 透明处填深绿，缩小时不起黑边
    bg = hx("#3F7A2E")
    a = img[..., 3:4]
    img[..., :3] = img[..., :3] * np.clip(a * 4, 0, 1) + bg * (1 - np.clip(a * 4, 0, 1))
    return save_img("叶图集", img, "PNG")


def banana_tex():
    """大叶（芭蕉、竹芋用）：实体叶面贴图，横向是叶长。"""
    H, W = 512, 1024
    X = np.linspace(0, 1, W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
    V = np.linspace(-1, 1, H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    n1, n2 = fbm(H, W, 90, 3), fbm(H, W, 14, 9)
    img = hx("#3E8A2C")[None, None, :] * (1 - n1[..., None]) + hx("#6DB43C")[None, None, :] * n1[..., None]
    img = img * (0.9 + 0.2 * n2[..., None])
    side = np.clip(np.sin((X * 34.0 - np.abs(V) * 6.5) * math.pi), 0, 1) ** 8
    img = img + (side * 0.16)[..., None] * np.array((0.7, 1.0, 0.35), np.float32)
    mid = np.exp(-(V / 0.028) ** 2)
    img = img * (1 - mid[..., None]) + hx("#C3D977") * mid[..., None]
    edge = np.clip((np.abs(V) - 0.86) * 7, 0, 1) * np.clip(fbm(H, W, 40, 21) * 2 - 0.8, 0, 1)
    img = img * (1 - edge[..., None]) + hx("#A8A24A") * edge[..., None]
    return save_img("大叶", img, "JPEG", 90)

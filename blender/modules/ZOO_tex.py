# -*- coding: utf-8 -*-
"""ZOO_tex.py —— 动物园自己画的可平铺贴图（颜色、法线、粗糙度）和叶簇贴图。全部本地生成，不下载。"""
import math
import os
import numpy as np
import bpy

DIR = ""


def _noise(n, cells_x, cells_y, seed):
    """周期值噪声（可平铺），0~1。"""
    rng = np.random.default_rng(seed)
    g = rng.random((cells_y, cells_x))
    fx = np.arange(n) / n * cells_x
    fy = np.arange(n) / n * cells_y
    x0, y0 = fx.astype(int), fy.astype(int)
    tx, ty = fx - x0, fy - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    x1, y1 = (x0 + 1) % cells_x, (y0 + 1) % cells_y
    a = g[np.ix_(y0, x0)] * (1 - tx) + g[np.ix_(y0, x1)] * tx
    b = g[np.ix_(y1, x0)] * (1 - tx) + g[np.ix_(y1, x1)] * tx
    return a * (1 - ty[:, None]) + b * ty[:, None]


def pattern(kind, n, seed=3):
    """返回 (亮度系数图, 高度图, 粗糙度图)。"""
    yy, xx = np.mgrid[0:n, 0:n] / n
    fine = _noise(n, 64, 64, seed)
    mid = _noise(n, 12, 12, seed + 1)
    big = _noise(n, 4, 4, seed + 2)
    if kind == "fur":
        s = _noise(n, 96, 14, seed + 5) * 0.6 + _noise(n, 160, 28, seed + 6) * 0.4
        h = s
        v = 0.74 + 0.52 * s + 0.10 * (mid - 0.5)
        r = 0.85 + 0.12 * fine
    elif kind == "straw":
        rng = np.random.default_rng(seed)
        h = np.zeros((n, n)) + 0.2
        v = np.zeros((n, n)) + 0.72
        for _ in range(520):
            cx, cy = rng.random() * n, rng.random() * n
            a = rng.random() * math.pi
            L = rng.uniform(0.08, 0.22) * n
            t = np.linspace(-0.5, 0.5, int(L)) * L
            px = (cx + t * math.cos(a)).astype(int) % n
            py = (cy + t * math.sin(a)).astype(int) % n
            val = rng.uniform(0.85, 1.3)
            for d in (0, 1):
                v[(py + d) % n, px] = val - d * 0.15
                h[(py + d) % n, px] = 0.9 - d * 0.3
        r = 0.8 + 0.15 * fine
    elif kind == "fabric":
        w = (np.sin(xx * n / 4 * math.pi) * np.sin(yy * n / 4 * math.pi)) * 0.5 + 0.5
        h = w * 0.6 + fine * 0.4
        v = 0.86 + 0.18 * w + 0.14 * (mid - 0.5) + 0.10 * (big - 0.5)
        r = 0.85 + 0.1 * fine
    elif kind == "rope":
        w = np.sin((xx * 6 + yy * 24) * 2 * math.pi) * 0.5 + 0.5
        h = w * 0.8 + fine * 0.2
        v = 0.68 + 0.5 * w + 0.15 * (fine - 0.5)
        r = 0.9 + 0.05 * fine
    elif kind == "roof":
        seam = (np.abs(((xx * 4) % 1.0) - 0.5) < 0.04).astype(float)
        h = seam * 1.0 + 0.1 * mid
        streak = _noise(n, 48, 3, seed + 9)
        v = 0.85 + 0.22 * (streak - 0.5) + 0.12 * (big - 0.5) + 0.18 * seam + 0.06 * (fine - 0.5)
        r = 0.42 + 0.25 * mid
    elif kind == "paint":
        grain = _noise(n, 3, 90, seed + 7)
        board = (((yy * 6) % 1.0) < 0.03).astype(float)
        chip = ((_noise(n, 24, 24, seed + 8) > 0.80) & (fine > 0.55)).astype(float)
        h = grain * 0.35 - board * 0.8 - chip * 0.2
        v = 0.92 + 0.14 * (grain - 0.5) + 0.10 * (big - 0.5) - 0.35 * board - 0.22 * chip
        r = 0.55 + 0.2 * mid + 0.2 * chip
    else:                                       # 水泥、斑驳
        h = fine * 0.5 + mid * 0.5
        v = 0.84 + 0.22 * (mid - 0.5) + 0.18 * (fine - 0.5) + 0.14 * (big - 0.5)
        r = 0.75 + 0.2 * fine
    return v, h, np.clip(r, 0.05, 1.0)


def _save(name, rgba, noncolor=False):
    old = bpy.data.images.get(name)
    if old is not None:
        return old
    n, m = rgba.shape[0], rgba.shape[1]
    img = bpy.data.images.new(name, m, n, alpha=True)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    os.makedirs(DIR, exist_ok=True)
    img.filepath_raw = os.path.join(DIR, name + ".png")
    img.file_format = "PNG"
    img.save()
    return img


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def normal_img(name, h, strength):
    n = h.shape[0]
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    nz = np.ones((n, n))
    L = np.sqrt(dx * dx + dy * dy + nz)
    rgba = np.ones((n, n, 4))
    rgba[:, :, 0] = -dx / L * 0.5 + 0.5
    rgba[:, :, 1] = -dy / L * 0.5 + 0.5
    rgba[:, :, 2] = nz / L * 0.5 + 0.5
    return _save(name, rgba, True)


def box_uv_faces(me, idx, scale):
    """只给某个材质槽的面铺按米的盒式 UV。"""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers[0].data
    V = me.vertices
    L = me.loops
    for p in me.polygons:
        if p.material_index != idx:
            continue
        nx, ny, nz = abs(p.normal.x), abs(p.normal.y), abs(p.normal.z)
        for li in p.loop_indices:
            c = V[L[li].vertex_index].co
            if nz >= nx and nz >= ny:
                u, v = c.x, c.y
            elif nx >= ny:
                u, v = c.y, c.z
            else:
                u, v = c.x, c.z
            uv[li].uv = (u / scale, v / scale)


def has_tex(node, seen=None):
    seen = seen or set()
    if node in seen:
        return False
    seen.add(node)
    if node.type == "TEX_IMAGE":
        return True
    return any(has_tex(lk.from_node, seen) for i in node.inputs for lk in i.links)


def dress(m, kind, tile_m, size=512, bump=2.5):
    """给一块纯色料换成颜色+法线+粗糙度三张图（保留原底色和顶点色相乘）。"""
    if not m.use_nodes or m.get("zoo_dressed"):
        return False
    nt = m.node_tree
    b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return False
    base = b.inputs["Base Color"]
    src = base.links[0].from_socket if base.links else None
    if src is not None and has_tex(src.node):
        return False
    color = np.array(base.default_value[:3]) if src is None else np.array((1.0, 1.0, 1.0))
    v, h, r = pattern(kind, size, seed=len(m.name) + 3)
    rgba = np.ones((size, size, 4))
    rgba[:, :, :3] = srgb(color[None, None, :] * v[:, :, None])
    key = "r5m_%s" % "".join(ch for ch in m.name if ch.isalnum() or ch == "_")
    ci = _save(key + "_col", rgba)
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = ci
    if src is None:
        nt.links.new(tx.outputs["Color"], base)
    else:
        nt.links.remove(base.links[0])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(tx.outputs["Color"], mx.inputs[6])
        nt.links.new(src, mx.inputs[7])
        nt.links.new(mx.outputs[2], base)
    ni = normal_img(key + "_nrm", h, bump)
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = ni
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.8
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    rr = np.ones((size // 2, size // 2, 4))
    rr[:, :, :3] = np.clip(r[::2, ::2] * (b.inputs["Roughness"].default_value / 0.8), 0.05, 1.0)[:, :, None]
    ri = _save(key + "_rough", rr, True)
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = ri
    nt.links.new(tr.outputs["Color"], b.inputs["Roughness"])
    m["zoo_dressed"] = True
    m["zoo_tile"] = tile_m
    return True


RULES = (("ZOO_镀铝锌屋面", "roof", 1.6), ("ZOO_白漆木", "paint", 0.9), ("ZOO_剪影", "paint", 0.6), ("ZOO_干草", "straw", 0.6),
         ("ZOO_水泥", "stone", 1.0), ("ZOO_遮阳帆布", "fabric", 0.5), ("ZOO_猫爬架毯", "fabric", 0.3), ("ZOO_剑麻绳", "rope", 0.25),
         ("ZOO_花叶", "soft", 0.12), ("ZOO_池底", "stone", 1.2), ("ZOO_盐砖", "stone", 0.3),
         ("塑料_白", "soft", 0.4), ("ZOO_镀锌钢", "stone", 0.5))


def dress_all():
    done = {}
    for m in list(bpy.data.materials):
        for pre, kind, tile in RULES:
            if m.name.startswith(pre) and m.users:
                if dress(m, kind, tile, 256 if kind in ("soft", "rope") else 512):
                    done[m.name] = tile
                break
    seen = set()
    for o in bpy.data.objects:
        if o.type != "MESH" or o.data.name in seen:
            continue
        seen.add(o.data.name)
        for i, m in enumerate(o.data.materials):
            if m and m.name in done:
                box_uv_faces(o.data, i, done[m.name])
    return sorted(done)


def fur_normal():
    img = bpy.data.images.get("r5_fur_nrm")
    if img is None:
        _, h, _ = pattern("fur", 256, 11)
        img = normal_img("r5_fur_nrm", h, 3.0)
    return img


def add_fur_normal(m, tile=7.0, strength=0.6):
    """没有法线图的毛皮料补一张细毛法线（沿原 UV 平铺）。"""
    if not m or not m.use_nodes:
        return False
    nt = m.node_tree
    b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
    if b is None or b.inputs["Normal"].links:
        return False
    tc = nt.nodes.new("ShaderNodeUVMap")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (tile, tile, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = fur_normal()
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = strength
    nt.links.new(tx.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return True


# ------------------------------------------------------------------ 叶簇（带透明边）
LEAF = {"oak": (((0.07, 0.17, 0.035), (0.13, 0.27, 0.05), (0.19, 0.33, 0.07)), 0.085, 0.052, 150),
        "ash": (((0.12, 0.25, 0.05), (0.22, 0.38, 0.08), (0.33, 0.45, 0.10)), 0.095, 0.036, 170),
        "cyp": (((0.02, 0.075, 0.035), (0.045, 0.12, 0.05), (0.08, 0.17, 0.06)), 0.070, 0.018, 560),
        "sakura": (((0.55, 0.22, 0.34), (0.82, 0.45, 0.55), (0.93, 0.70, 0.74)), 0.052, 0.042, 230)}


def leaf_image(kind, size=512):
    name = "r5_leaf_%s" % kind
    img = bpy.data.images.get(name)
    if img is not None:
        return img
    cols, a, b, count = LEAF[kind]
    rng = np.random.default_rng(len(kind) * 7)
    rgba = np.zeros((size, size, 4))
    rgba[:, :, :3] = srgb(np.array(cols[1]))
    for i in range(count):
        ang = rng.random() * math.tau
        rad = math.sqrt(rng.random()) * 0.42
        cx, cy = 0.5 + rad * math.cos(ang), 0.5 + rad * math.sin(ang)
        rot = ang + rng.uniform(-0.9, 0.9)
        la, lb = a * rng.uniform(0.75, 1.2), b * rng.uniform(0.8, 1.2)
        r = int(la * size) + 2
        x0, y0 = int(cx * size) - r, int(cy * size) - r
        x1, y1 = x0 + 2 * r, y0 + 2 * r
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(size, x1), min(size, y1)
        gy, gx = np.mgrid[y0:y1, x0:x1]
        dx, dy = gx / size - cx, gy / size - cy
        u = dx * math.cos(rot) + dy * math.sin(rot)
        w = -dx * math.sin(rot) + dy * math.cos(rot)
        taper = 1.0 - 0.35 * np.clip(u / la, -1, 1)
        inside = (u / la) ** 2 + (w / (lb * taper + 1e-6)) ** 2 <= 1.0
        col = np.array(cols[rng.integers(0, 3)]) * rng.uniform(0.85, 1.15)
        vein = np.where(np.abs(w) < lb * 0.10, 1.35, 1.0) * (1.0 + 0.25 * np.clip(u / la, -1, 1))
        sub = rgba[y0:y1, x0:x1]
        sub[inside, :3] = srgb(col[None, :] * vein[inside][:, None])
        sub[inside, 3] = 1.0
    return _save(name, rgba)


def leaf_mat(kind, size=512):
    name = "ZOO_叶簇_%s" % kind
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = leaf_image(kind, size)
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    rd = nt.nodes.new("ShaderNodeMath")
    rd.operation = "ROUND"
    nt.links.new(tx.outputs["Alpha"], rd.inputs[0])
    nt.links.new(rd.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.75
    m.surface_render_method = "DITHERED"
    m.use_backface_culling = False
    try:
        m.blend_method = "CLIP"
    except Exception:
        pass
    return m

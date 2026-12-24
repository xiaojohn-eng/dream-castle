# -*- coding: utf-8 -*-
"""ZOO_animals.py —— 小动物园第五版：自建羊驼（蓬松卷毛）和梅花鹿（白斑），姿势参数化。
做法：胶囊和椭球拼出身形 → 体素重网格融成一体 → 按位置加卷毛起伏、上顶点色。
前方 = -Y，上 = +Z，脚底 z=0。只被 ZOO.py / ZOO_web.py 引用。"""
import math
import os

import bpy
import bmesh
import numpy as np
from mathutils import noise, Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils import kdtree

TEX_DIR = None      # 由调用方设：blender/out/ZOO_tex


# ------------------------------------------------------------------ 基本体
def cap(p0, p1, r0, r1, part):
    return ("cap", np.array(p0, float), np.array(p1, float), float(r0), float(r1), part)


def ell(c, radii, part, R=None):
    return ("ell", np.array(c, float), np.array(radii, float), np.eye(3) if R is None else np.array(R, float), part)


def _add_sphere(bm, c, r, seg=16):
    M = Matrix.Translation(Vector(c))
    bmesh.ops.create_icosphere(bm, subdivisions=2 if r < 0.05 else 3, radius=r, matrix=M)


def _add_prim(bm, pr):
    if pr[0] == "cap":
        _, p0, p1, r0, r1, _part = pr
        d = p1 - p0
        L = float(np.linalg.norm(d))
        _add_sphere(bm, p0, r0)
        _add_sphere(bm, p1, r1)
        if L > 1e-5:
            z = Vector(d / L)
            q = Vector((0, 0, 1)).rotation_difference(z)
            M = Matrix.Translation(Vector((p0 + p1) / 2)) @ q.to_matrix().to_4x4()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r0, radius2=r1, depth=L, matrix=M)
    else:
        _, c, radii, R, _part = pr
        res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        T = Matrix.Translation(Vector(c)) @ Matrix(R.tolist()).to_4x4() @ Matrix.Diagonal((*radii, 1.0))
        bmesh.ops.transform(bm, matrix=T, verts=res["verts"])


def sdf_parts(P, prims):
    """每个点到各基本体的近似距离 → (最近基本体序号, 距离矩阵)。P: (n,3)"""
    D = np.empty((len(P), len(prims)), np.float32)
    for k, pr in enumerate(prims):
        if pr[0] == "cap":
            _, p0, p1, r0, r1, _ = pr
            d = p1 - p0
            L2 = float(d @ d) + 1e-12
            t = np.clip(((P - p0) @ d) / L2, 0, 1)
            D[:, k] = np.linalg.norm(P - (p0 + t[:, None] * d), axis=1) - (r0 + (r1 - r0) * t)
        else:
            _, c, radii, R, _ = pr
            q = (P - c) @ R
            D[:, k] = (np.linalg.norm(q / radii, axis=1) - 1.0) * float(radii.min())
    return np.argmin(D, axis=1), D


def labels(P, prims):
    idx, _ = sdf_parts(P, prims)
    names = np.array([pr[-1] for pr in prims])
    return names[idx]


def blob_mesh(prims, name, voxel, smooth_it=4):
    bm = bmesh.new()
    for pr in prims:
        _add_prim(bm, pr)
    me = bpy.data.meshes.new(name + "_raw")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name + "_raw", me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new("remesh", "REMESH")
    md.mode = "VOXEL"
    md.voxel_size = voxel
    sm = ob.modifiers.new("smooth", "SMOOTH")
    sm.factor = 0.55
    sm.iterations = smooth_it
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    out.name = name
    return out


def get_co(me):
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def get_no(me):
    no = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("normal", no)
    return no.reshape(-1, 3)


# ------------------------------------------------------------------ 噪声
def _hash(ix, iy, iz, s):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (s * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float64) / 65535.0


def worley(P, cell, seed=1):
    """到最近特征点的距离（以 cell 为单位）。"""
    q = P / cell
    b = np.floor(q).astype(np.int64)
    best = np.full(len(P), 9.0)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = b + np.array([dx, dy, dz])
                f = np.stack([c[:, 0] + _hash(c[:, 0], c[:, 1], c[:, 2], seed),
                              c[:, 1] + _hash(c[:, 0], c[:, 1], c[:, 2], seed + 1),
                              c[:, 2] + _hash(c[:, 0], c[:, 1], c[:, 2], seed + 2)], axis=1)
                best = np.minimum(best, np.linalg.norm(q - f, axis=1))
    return best


def vnoise(P, cell, seed=5):
    q = P / cell
    b = np.floor(q).astype(np.int64)
    f = q - b
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * _hash(b[:, 0] + dx, b[:, 1] + dy, b[:, 2] + dz, seed)
    return out


def lin(hexs):
    hexs = hexs.lstrip("#")
    c = np.array([int(hexs[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def set_col(me, col):
    a = me.color_attributes.get("col")
    if a is None:
        a = me.color_attributes.new("col", "BYTE_COLOR", "POINT")
    rgba = np.ones((len(me.vertices), 4), np.float32)
    rgba[:, :3] = np.clip(col, 0, 1)
    a.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color = a
    me.color_attributes.render_color_index = me.color_attributes.active_color_index


# ------------------------------------------------------------------ 卷毛贴图（可平铺）
def curl_textures(size=512, cells=13):
    """返回 (颜色图路径, 法线图路径)。一张贴图代表 0.30 m 见方。"""
    pa = os.path.join(TEX_DIR, "r5_curl_col.png")
    pn = os.path.join(TEX_DIR, "r5_curl_nrm.png")
    if os.path.isfile(pa) and os.path.isfile(pn):
        return pa, pn
    os.makedirs(TEX_DIR, exist_ok=True)
    rng = np.random.default_rng(7)
    u = (np.arange(size) + 0.5) / size
    X, Y = np.meshgrid(u, u)
    H = np.zeros((size, size))

    def layer(n, amp, swirl):
        jx = rng.random((n, n))
        jy = rng.random((n, n))
        ang = rng.random((n, n)) * 6.283
        best = np.full((size, size), 9.0)
        phase = np.zeros((size, size))
        for i in range(n):
            for j in range(n):
                cx, cy = (i + jx[j, i]) / n, (j + jy[j, i]) / n
                dx = (X - cx + 0.5) % 1.0 - 0.5
                dy = (Y - cy + 0.5) % 1.0 - 0.5
                d = np.hypot(dx, dy) * n
                m = d < best
                best = np.where(m, d, best)
                phase = np.where(m, np.arctan2(dy, dx) * 1.0 + ang[j, i], phase)
        bump = np.sqrt(np.clip(1 - (best / 0.95) ** 2, 0, 1))
        ring = 0.5 + 0.5 * np.cos(best * 11.0 - phase * 1.0)          # 螺旋卷
        return amp * (bump * (1 - swirl) + bump * ring * swirl)

    H = layer(cells, 0.75, 0.45) + layer(cells * 2, 0.25, 0.3)
    H = H / H.max()
    alb = 0.70 + 0.30 * np.clip(H * 1.15, 0, 1)
    k = 3.2
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * size / cells / 2 * k * 0.25
    gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * size / cells / 2 * k * 0.25
    nz = np.ones_like(H)
    ln = np.sqrt(gx * gx + gy * gy + nz)
    nrm = np.stack([-gx / ln, -gy / ln, nz / ln], axis=2) * 0.5 + 0.5
    _save_png(pa, np.repeat(alb[:, :, None], 3, axis=2), "sRGB")
    _save_png(pn, nrm, "Non-Color")
    return pa, pn


def _save_png(path, rgb, space):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new("_tmp", w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, :3] = rgb
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def _img(path, space):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = space
    return im


def vcol_material(name, rough=0.85, tex=None, nrm=None, sheen=0.0, nrm_strength=1.0, spec=0.5):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Sheen Roughness"].default_value = 0.6
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "col"
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _img(tex, "sRGB")
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        nt.links.new(t.outputs["Color"], mx.inputs[6])
        nt.links.new(ca.outputs["Color"], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    else:
        nt.links.new(ca.outputs["Color"], b.inputs["Base Color"])
    if nrm:
        t2 = nt.nodes.new("ShaderNodeTexImage")
        t2.image = _img(nrm, "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nrm_strength
        nt.links.new(t2.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def eye_mat():
    m = bpy.data.materials.get("ZOO_动物眼")
    if m is None:
        m = bpy.data.materials.new("ZOO_动物眼")
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (0.006, 0.004, 0.003, 1)
        b.inputs["Roughness"].default_value = 0.06
    return m


def box_uv(me, scale):
    """按面朝向做盒投影，1 张贴图 = scale 米。"""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    co = get_co(me)
    nl = len(me.loops)
    lv = np.empty(nl, np.int64)
    me.loops.foreach_get("vertex_index", lv)
    pn = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("normal", pn)
    pn = np.abs(pn.reshape(-1, 3))
    lt = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get("loop_total", lt)
    ax = np.repeat(np.argmax(pn, axis=1), lt)
    p = co[lv]
    u = np.where(ax == 0, p[:, 1], p[:, 0])
    v = np.where(ax == 2, p[:, 1], p[:, 2])
    uv = np.stack([u, v], axis=1) / scale
    me.uv_layers[0].data.foreach_set("uv", uv.ravel())


def add_eyes(me, eyes, r, col_hex="#120b08"):
    """把眼珠（和高光点）接进网格。eyes=[(位置, 朝外单位向量)]"""
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.faces)
    for p, out in eyes:
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(Vector(p)))
    bm.faces.ensure_lookup_table()
    mi = len(me.materials)
    for f in bm.faces[n0:]:
        f.material_index = mi
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.materials.append(eye_mat())


# ------------------------------------------------------------------ 头部坐标系
def head_frame(yaw_deg, pitch_deg):
    """f = 鼻子方向, u = 头顶方向, s = 侧向。yaw>0 头转向 +X。pitch>0 低头。"""
    y = math.radians(yaw_deg)
    p = math.radians(pitch_deg)
    f0 = np.array([math.sin(y), -math.cos(y), 0.0])
    s = np.array([math.cos(y), math.sin(y), 0.0])
    up = np.array([0.0, 0.0, 1.0])
    f = f0 * math.cos(p) - up * math.sin(p)
    u = up * math.cos(p) + f0 * math.sin(p)
    return f, u, s


class Head:
    def __init__(self, c, yaw, pitch, k=1.0):
        self.c = np.array(c, float)
        self.f, self.u, self.s = head_frame(yaw, pitch)
        self.k = k

    def p(self, s, f, u):
        return self.c + self.k * (self.s * s + self.f * f + self.u * u)

    def R(self):
        return np.stack([self.s, self.f, self.u], axis=1)


# ------------------------------------------------------------------ 羊驼
# neck_top, neck_mid, yaw, pitch
ALPACA_POSE = {
    "stand": dict(mid=(0.0, -0.46, 1.10), top=(0.0, -0.47, 1.36), yaw=0, pitch=4),
    "look": dict(mid=(0.03, -0.47, 1.10), top=(0.07, -0.46, 1.35), yaw=62, pitch=6),
    "lookr": dict(mid=(-0.03, -0.47, 1.10), top=(-0.07, -0.46, 1.35), yaw=-62, pitch=4),
    "graze": dict(mid=(0.0, -0.68, 0.72), top=(0.0, -0.78, 0.34), yaw=0, pitch=62),
    "lie": dict(mid=(0.0, -0.45, 0.66), top=(0.02, -0.44, 0.90), yaw=18, pitch=2),
    "baby": dict(mid=(0.0, -0.45, 1.10), top=(0.0, -0.46, 1.34), yaw=28, pitch=-6),
}


def alpaca_prims(pose):
    P = ALPACA_POSE[pose]
    lie = pose == "lie"
    baby = pose == "baby"
    dz = -0.47 if lie else 0.0
    pr = [ell((0, 0.06, 0.79 + dz), (0.27, 0.46, 0.285), "body"),
          ell((0, -0.24, 0.80 + dz), (0.235, 0.26, 0.29), "body"),
          ell((0, 0.34, 0.81 + dz), (0.245, 0.23, 0.265), "body"),
          cap((0, 0.52, 0.90 + dz), (0, 0.63, 0.68 + dz), 0.085, 0.06, "tail")]
    base = np.array((0.0, -0.33, 0.90 + dz))
    mid = np.array(P["mid"])
    top = np.array(P["top"])
    pr += [cap(base, mid, 0.150, 0.106, "neck"), cap(mid, top, 0.106, 0.090, "neck")]
    h = Head(top + np.array((0, -0.02, 0.06)), P["yaw"], P["pitch"], 1.22 if baby else 1.05)
    k = h.k
    pr += [ell(h.p(0, 0.005, 0), (0.098 * k, 0.112 * k, 0.095 * k), "skull", h.R()),
           cap(h.p(0, 0.06, -0.018), h.p(0, 0.138, -0.040), 0.064 * k, 0.047 * k, "muzzle"),
           ell(h.p(0, 0.004, 0.096), (0.108 * k, 0.100 * k, 0.086 * k), "topknot", h.R()),
           ell(h.p(0, -0.055, 0.045), (0.094 * k, 0.080 * k, 0.090 * k), "cheek", h.R())]
    for sx in (-1, 1):
        pr += [ell(h.p(sx * 0.055, -0.02, -0.022), (0.056 * k, 0.064 * k, 0.060 * k), "cheek", h.R()),
               cap(h.p(sx * 0.070, -0.050, 0.120), h.p(sx * 0.100, -0.058, 0.205), 0.034 * k, 0.030 * k, "ear"),
               cap(h.p(sx * 0.100, -0.058, 0.205), h.p(sx * 0.088, -0.048, 0.258), 0.030 * k, 0.017 * k, "ear")]
    if not lie:
        for sx in (-1, 1):
            x = sx * 0.145
            pr += [cap((x, -0.25, 0.74), (x, -0.27, 0.43), 0.108, 0.066, "thigh"),
                   cap((x, -0.27, 0.43), (x, -0.28, 0.085), 0.066, 0.050, "shin"),
                   ell((x, -0.305, 0.042), (0.047, 0.068, 0.043), "foot"),
                   cap((x, 0.33, 0.78), (x, 0.43, 0.44), 0.130, 0.062, "thigh"),
                   cap((x, 0.43, 0.44), (x, 0.37, 0.085), 0.062, 0.048, "shin"),
                   ell((x, 0.35, 0.042), (0.047, 0.068, 0.043), "foot")]
    else:
        for sx in (-1, 1):
            pr += [cap((sx * 0.14, -0.22, 0.13), (sx * 0.15, -0.46, 0.085), 0.105, 0.070, "thigh"),
                   cap((sx * 0.15, -0.46, 0.075), (sx * 0.13, -0.27, 0.05), 0.050, 0.040, "shin"),
                   cap((sx * 0.22, 0.34, 0.22), (sx * 0.25, 0.08, 0.13), 0.150, 0.095, "thigh"),
                   cap((sx * 0.25, 0.10, 0.07), (sx * 0.19, 0.36, 0.055), 0.058, 0.044, "shin"),
                   ell((sx * 0.18, 0.40, 0.045), (0.05, 0.07, 0.042), "foot")]
    return pr, h


ALPACA_COAT = {          # 毛色, 脸色, 蹄色, 鼻色
    "白": ("#F3EEE2", "#E9DCC6", "#4A3C32", "#8A6B5E"),
    "奶油": ("#E7CC9C", "#D9BE92", "#3E3028", "#6E5145"),
    "浅棕": ("#9A6440", "#80543A", "#2E221B", "#40291F"),
    "黑": ("#4A3A31", "#3A2C25", "#1C1613", "#17110F"),
}


def _strands(size, sx, sy, seed):
    """可平铺的细毛丝：白噪声按两个方向分别抹开。sx、sy 是横、竖方向的长度（像素）。"""
    n = np.random.default_rng(seed).standard_normal((size, size))
    fx = np.fft.fftfreq(size)[None, :]
    fy = np.fft.fftfreq(size)[:, None]
    g = np.exp(-2 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2))
    o = np.real(np.fft.ifft2(np.fft.fft2(n) * g))
    lo, hi = np.percentile(o, (2, 98))
    return np.clip((o - lo) / (hi - lo), 0, 1)


def _fur_pair(name, H, base, depth, k):
    pa = os.path.join(TEX_DIR, name + "_col.png")
    pn = os.path.join(TEX_DIR, name + "_nrm.png")
    os.makedirs(TEX_DIR, exist_ok=True)
    alb = base + depth * H
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * k
    gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * k
    ln = np.sqrt(gx * gx + gy * gy + 1)
    _save_png(pa, np.repeat(alb[:, :, None], 3, axis=2), "sRGB")
    _save_png(pn, np.stack([-gx / ln, -gy / ln, 1 / ln], axis=2) * 0.5 + 0.5, "Non-Color")
    return pa, pn


def fleece_textures(size=512):
    """身上的绒毛：顺着往下垂的细毛丝，一小绺一小绺，没有圆圈卷。"""
    lock = _strands(size, 7, 20, 3)
    fine = _strands(size, 0.9, 9, 4)
    fuzz = _strands(size, 0.7, 1.4, 5)
    H = 0.45 * lock + 0.38 * fine + 0.17 * fuzz
    return _fur_pair("r7_fleece", H, 0.68, 0.36, 1.6)


def face_textures(size=512):
    """脸上的短毛：又短又密的细毛。"""
    H = 0.6 * _strands(size, 6, 0.8, 11) + 0.4 * _strands(size, 1.0, 1.0, 12)
    return _fur_pair("r7_face", H, 0.74, 0.34, 1.0)


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _mix(c, to, w):
    w = np.clip(w, 0, 1)[:, None]
    return c * (1 - w) + np.asarray(to) * w


def shine_mat():
    m = bpy.data.materials.get("ZOO_动物眼高光")
    if m is None:
        m = bpy.data.materials.new("ZOO_动物眼高光")
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (0.9, 0.92, 0.95, 1)
        b.inputs["Roughness"].default_value = 0.1
        b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        b.inputs["Emission Strength"].default_value = 0.8
    return m


def face_finish(me, pose, coat, ref=None, mobile=False):
    """脸做细：深浅色、眼珠和眼皮、睫毛、亮点、鼻孔、嘴缝。减面之后再做，才不会被减碎。
    me 原地改。ref 给了（减面前的网格）就先把脸前部细分一次、贴回原形。"""
    prims, h = alpaca_prims(pose)
    k = h.k
    wool, facec, foot, nose = [lin(c) for c in ALPACA_COAT[coat]]
    dark = coat == "黑"
    hc, hf, hu, hs = [np.array(v, float) for v in (h.c, h.f, h.u, h.s)]
    er = 0.0208 * k
    bm = bmesh.new()
    bm.from_mesh(me)
    if ref is not None:
        rb = bmesh.new()
        rb.from_mesh(ref)
        tree = BVHTree.FromBMesh(rb)
        rb.free()
        edges = set()
        for f in bm.faces:
            d = np.array(f.calc_center_median()) - hc
            if f.material_index == 1 and d @ hf > (0.05 if mobile else 0.015) * k and np.linalg.norm(d) < 0.27 * k:
                edges.update(f.edges)
        if edges:
            got = bmesh.ops.subdivide_edges(bm, edges=list(edges), cuts=1, use_grid_fill=True)
            for v in [e for e in got["geom_inner"] + got["geom_split"] if isinstance(e, bmesh.types.BMVert)]:
                hit = tree.find_nearest(v.co)
                if hit[0] is not None and (hit[0] - v.co).length < 0.04:
                    v.co = hit[0]
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.normal_update()
    surf = BVHTree.FromBMesh(bm)

    def cast(s_, u_):                                   # 从正前方打到脸上
        o = Vector(h.p(s_, 0.40, u_))
        hit = surf.ray_cast(o, Vector(-hf), 0.6)
        return (np.array(hit[0]), np.array(hit[1])) if hit[0] is not None else None

    eyes = []
    for sx in (-1, 1):
        o = Vector(h.p(sx * 0.35, 0.060, 0.012))
        hit = surf.ray_cast(o, Vector(-hs * sx), 0.6)
        S = np.array(hit[0]) if hit[0] is not None else np.array(h.p(sx * 0.088, 0.058, 0.010))
        a = hs * sx + hf * 0.30
        a = a / np.linalg.norm(a)
        eyes.append((S - a * er * 0.42, a, sx))

    mouth_c = facec * 0.42 if not dark else nose * 0.7
    lid_c = facec * 0.55 if not dark else facec * 0.80
    n_base = len(bm.verts)
    extra_col = []
    mats_ = list(me.materials)
    for m in (eye_mat(), shine_mat()):
        if m not in mats_:
            me.materials.append(m)
            mats_.append(m)
    i_eye, i_shine, i_short = mats_.index(eye_mat()), mats_.index(shine_mat()), 1

    def vert(p, c):
        v = bm.verts.new(Vector(p))
        extra_col.append(c)
        return v

    def face(vs, mi, out):
        f = bm.faces.new(vs)
        f.material_index = mi
        f.smooth = True
        f.normal_update()
        if f.normal.dot(Vector(out)) < 0:
            f.normal_flip()
        return f

    def ball(c, axes, radii, sub, mi, col):
        t = bmesh.new()
        bmesh.ops.create_icosphere(t, subdivisions=sub, radius=1.0)
        t.verts.index_update()
        t.verts.ensure_lookup_table()
        vs = [vert(c + sum(axes[i] * (v.co[i] * radii[i]) for i in range(3)), col) for v in t.verts]
        for f in t.faces:
            idx = [v.index for v in f.verts]
            face([vs[i] for i in idx], mi, sum((np.array(vs[i].co) for i in idx), np.zeros(3)) / 3 - c)
        t.free()

    seg = 6 if mobile else 10
    for C, a, sx in eyes:
        t = hu - a * (hu @ a)
        t = t / np.linalg.norm(t)
        r = np.cross(a, t)
        ball(C, (a, t, r), (er, er, er), 2, i_eye, facec * 0)

        def sph(az, el, R):
            az, el = math.radians(az), math.radians(el)
            return C + R * (math.cos(el) * (math.cos(az) * a + math.sin(az) * r) + math.sin(el) * t)

        def band(rows, col, mi, span):                  # rows=[(仰角, 半径倍数)]，两头收尖
            grid = []
            for el, R in rows:
                row = []
                for j in range(seg + 1):
                    az = -span + 2 * span * j / seg
                    w = (az / span) ** 2
                    row.append(vert(sph(az, el * (1 - 0.55 * w), er * R), col))
                grid.append(row)
            for i in range(len(rows) - 1):
                for j in range(seg):
                    q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
                    face(q, mi, sum((np.array(v.co) for v in q), np.zeros(3)) / 4 - C)

        band([(40, 1.14), (56, 1.20), (78, 0.98)], lid_c * 1.25, i_short, 100)     # 上眼皮
        band([(35, 1.13), (41, 1.16)], facec * 0.12, i_short, 100)                  # 眼线
        band([(-40, 1.11), (-53, 1.14), (-74, 0.96)], lid_c * 1.35, i_short, 92)    # 下眼皮
        for j in range(5 if mobile else 9):                                          # 睫毛
            az = -62 + 124 * j / (4 if mobile else 8)
            w = (az / 100.0) ** 2
            el = 38 * (1 - 0.55 * w)
            b0, b1 = sph(az - 6, el, er * 1.16), sph(az + 6, el, er * 1.16)
            tip = sph(az * 1.18, el + 1, er * 1.95)
            face([vert(b0, facec * 0.05), vert(b1, facec * 0.05), vert(tip, facec * 0.05)], i_short, tip - C)

        def disc(dirv, rad):
            dirv = dirv / np.linalg.norm(dirv)
            e1 = np.cross(dirv, t)
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(e1, dirv)
            c0 = C + dirv * er * 1.035
            ring = [vert(c0 + rad * (math.cos(q) * e1 + math.sin(q) * e2) - dirv * er * 0.012, facec)
                    for q in [6.2832 * i / 16 for i in range(16)]]
            mid = vert(c0, facec)
            for i in range(16):                          # 圆的亮点
                face([mid, ring[i], ring[(i + 1) % 16]], i_shine, dirv)

        disc(a + t * 0.26 + hf * 0.34, er * 0.22)
        if not mobile:
            disc(a - t * 0.20 - hf * 0.10, er * 0.09)

    for sx in (-1, 1):                                   # 鼻孔：两道斜缝，上宽下收
        got = cast(sx * 0.021, -0.022)
        if got:
            S, n = got
            long_ = hs * sx * 0.62 + hu * 0.78
            long_ /= np.linalg.norm(long_)
            wide = np.cross(n, long_)
            wide /= np.linalg.norm(wide)
            ball(S - n * 0.0018 * k, (long_, wide, n), (0.0102 * k, 0.0036 * k, 0.0036 * k), 1, i_short, facec * 0.18)

    def ribbon(pts, w):                                  # 贴着脸的细线：人中和嘴缝
        path = []
        for (s0, u0), (s1, u1) in zip(pts, pts[1:]):
            for i in range(3):
                path.append((s0 + (s1 - s0) * i / 3, u0 + (u1 - u0) * i / 3))
        path.append(pts[-1])
        rows = []
        for i, (s_, u_) in enumerate(path):
            a0, a1 = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
            d = np.array((a1[0] - a0[0], a1[1] - a0[1]))
            d /= (np.linalg.norm(d) + 1e-9)
            row = []
            for side in (-1, 1):
                got = cast(s_ - d[1] * w * side, u_ + d[0] * w * side)
                row.append(None if not got else vert(got[0] + got[1] * 0.0022, mouth_c))
            rows.append(row)
        for r0, r1 in zip(rows, rows[1:]):
            if all(r0) and all(r1):
                q = [r0[0], r0[1], r1[1], r1[0]]
                face(q, i_short, hf)

    ribbon([(0.0, -0.034), (0.0, -0.054)], 0.0009)
    ribbon([(-0.027, -0.069), (-0.011, -0.067), (-0.003, -0.054), (0.0, -0.059), (0.003, -0.054), (0.011, -0.067), (0.027, -0.069)], 0.0009)
    bm.to_mesh(me)
    bm.free()

    # ---------- 上色：整只重算一遍，脸上分深浅
    co = get_co(me)
    no = get_no(me)
    old = co[:n_base]
    lab = labels(old, prims)
    d = old - hc
    s_, f_, u_ = d @ hs / k, d @ hf / k, d @ hu / k
    seed = {"stand": 3, "look": 11, "lookr": 17, "graze": 23, "lie": 31, "baby": 41}[pose]
    col = np.tile(wool, (n_base, 1))
    head = np.isin(lab, ("skull", "cheek", "muzzle"))
    wf = np.where(head, _ss(0.012, 0.062, f_), 0.0)
    wf = np.maximum(wf, (lab == "muzzle") * 1.0)
    col = _mix(col, facec, wf)
    col[lab == "ear"] = facec * 0.35 + wool * 0.65
    col[lab == "shin"] = facec * 0.20 + wool * 0.80
    col[lab == "foot"] = foot
    amp = np.isin(lab, ("body", "neck", "tail", "thigh", "topknot")) * 1.0
    h1 = np.sqrt(np.clip(1 - (worley(old, 0.047, seed) / 0.95) ** 2, 0, 1))
    shade = np.where(amp > 0, 0.82 + 0.24 * h1, 1.0) * (0.91 + 0.18 * vnoise(old, 0.16, seed))
    col = col * shade[:, None]
    light = (facec * 0.50 + lin("#FFF7EA") * 0.50) if not dark else (facec * 0.45 + lin("#B3A395") * 0.55)
    nn = vnoise(old, 0.014, seed + 7)
    col = _mix(col, light, wf * _ss(0.088, 0.128, f_) * (1 - _ss(-0.022, 0.012, u_)))           # 嘴和下巴浅
    col = _mix(col, light, wf * _ss(0.125, 0.160, f_) * 0.75)                                    # 嘴头一圈浅
    col = _mix(col, facec * 0.58, wf * _ss(0.045, 0.085, f_) * _ss(-0.030, 0.0, u_) *
               (1 - _ss(0.014, 0.046, np.abs(s_))) * 0.85)                                       # 鼻梁深
    for C, a, sx in eyes:
        de = np.linalg.norm(old - C, axis=1) / er
        col = _mix(col, light, head * (1 - _ss(2.4, 3.4, de)) * 0.45)                            # 眼外一圈浅
        col = _mix(col, facec * 0.42, head * (1 - _ss(1.25, 2.3, de)) * 0.9)                     # 眼窝深
    col = _mix(col, nose, head * _ss(0.150, 0.170, f_) * _ss(-0.050, -0.030, u_) *
               (1 - _ss(-0.012, 0.004, u_)) * (1 - _ss(0.026, 0.042, np.abs(s_))))               # 鼻头
    col = col * np.where(wf > 0.3, 0.84 + 0.32 * nn, 1.0)[:, None]                               # 短毛深浅斑
    inner = (lab == "ear") & ((no[:n_base] @ hf) > 0.25)
    col[inner] = lin("#B08576") if not dark else lin("#6E524A")
    if extra_col:
        col = np.vstack([col, np.array(extra_col)])
    set_col(me, col)
    for p_ in me.polygons:
        p_.use_smooth = True
    box_uv(me, 0.30)
    me.update()
    return me


def make_alpaca(pose, coat, voxel=0.0095, fur=True, web=False, parts=None):
    name = "ZOO5_羊驼_%s_%s" % (pose, coat) + ("_web" if web else "") + ("_" + parts[0] if parts else "")
    me = bpy.data.meshes.get(name)
    if me is not None:
        return me
    prims, h = alpaca_prims(pose)
    me = blob_mesh([q for q in prims if q[-1] in parts] if parts else prims, name, voxel, 5)
    co = get_co(me)
    no = get_no(me)
    lab = labels(co, prims)
    amp = np.zeros(len(co))
    for part, a in (("body", 0.026), ("neck", 0.022), ("tail", 0.024), ("thigh", 0.018), ("topknot", 0.022),
                    ("cheek", 0.012), ("skull", 0.006), ("shin", 0.010), ("ear", 0.005), ("muzzle", 0.0), ("foot", 0.0)):
        amp[lab == part] = a
    # 脸的前半部不长长毛
    front = (co - h.c) @ h.f
    face = np.isin(lab, ("skull", "cheek")) & (front > 0.035)
    amp[face] = 0.0
    seed = {"stand": 3, "look": 11, "lookr": 17, "graze": 23, "lie": 31, "baby": 41}[pose]
    d1 = worley(co, 0.047, seed)
    d2 = worley(co, 0.105, seed + 4)
    h1 = np.sqrt(np.clip(1 - (d1 / 0.95) ** 2, 0, 1))
    h2 = np.sqrt(np.clip(1 - (d2 / 0.95) ** 2, 0, 1))
    disp = amp * (h1 - 0.45) * 1.25 + np.minimum(amp, 0.022) * (h2 - 0.5) * 0.85
    co = co + no * (disp * (0.45 if web else 1.0))[:, None]
    co[:, 2] = np.maximum(co[:, 2], 0.004)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    wool, facec, foot, nose = [lin(c) for c in ALPACA_COAT[coat]]
    col = np.tile(wool, (len(co), 1))
    col[face | (lab == "muzzle")] = facec
    col[lab == "ear"] = facec * 0.35 + wool * 0.65
    col[lab == "shin"] = facec * 0.20 + wool * 0.80
    col[lab == "foot"] = foot
    tip = (lab == "muzzle") & (((co - h.c) @ h.f) > 0.158 * h.k) & (((co - h.c) @ h.u) < -0.012)
    col[tip] = nose
    shade = np.where(amp > 0.008, 0.80 + 0.28 * h1, 1.0) * (0.93 + 0.14 * vnoise(co, 0.16, seed))
    col = col * shade[:, None]
    set_col(me, col)
    for p in me.polygons:
        p.use_smooth = True
    box_uv(me, 0.30)
    tex, nrm = fleece_textures() if bpy.data.materials.get("ZOO_羊驼卷毛") is None else (None, None)
    ftex, fnrm = face_textures() if bpy.data.materials.get("ZOO_羊驼短毛") is None else (None, None)
    me.materials.clear()
    me.materials.append(vcol_material("ZOO_羊驼卷毛", 0.95, tex, nrm, sheen=0.35, nrm_strength=0.7, spec=0.2))
    me.materials.append(vcol_material("ZOO_羊驼短毛", 0.85, ftex, fnrm, sheen=0.15, nrm_strength=0.55, spec=0.2))
    nf = len(me.polygons)
    cen = np.empty(nf * 3)
    me.polygons.foreach_get("center", cen)
    cen = cen.reshape(-1, 3)
    fl = labels(cen, prims)
    short = np.isin(fl, ("muzzle", "foot")) | \
        (np.isin(fl, ("skull", "cheek")) & (((cen - h.c) @ h.f) > 0.045))
    me.polygons.foreach_set("material_index", short.astype(np.int32))
    if not web:                                         # 网页版减面以后再做脸
        face_finish(me, pose, coat)
    me["zoo5_kind"] = "alpaca"
    me["zoo5_pose"] = pose
    return me


HEAD_PARTS = ("skull", "muzzle", "topknot", "cheek", "ear")
BODY_PARTS = ("body", "tail", "thigh", "shin", "foot")
WEB_ALPACA = {"desk": dict(body=2200, head=2400, seg=32, rings=12, tufts=800),
              "mobile": dict(body=480, head=760, seg=24, rings=7, tufts=240)}


def neck_tube(pose, seg, rings, mats):
    """脖子：沿三节中线放样，一圈 seg 段。两头分别插进身子和头里。"""
    prims, h = alpaca_prims(pose)
    a, b = [q for q in prims if q[-1] == "neck"]
    P = [a[1], a[2], b[2], b[2] + (h.c - b[2]) * 0.45]
    R = [a[3], a[4], b[4], b[4] * 0.86]
    Q = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]

    def at(t):                                          # Catmull-Rom 过四个点
        i = min(int(t), 2)
        u = t - i
        p0, p1, p2, p3 = Q[i:i + 4]
        p = 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)
        return p, R[i] + (R[i + 1] - R[i]) * u

    V, F = [], []
    for j in range(rings + 1):
        t = 2.75 * j / rings
        c, r = at(t)
        d = at(min(t + 0.02, 3))[0] - at(max(t - 0.02, 0))[0]
        d /= np.linalg.norm(d)
        e1 = np.cross(d, (1.0, 0, 0))
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        V += [c + r * (math.cos(q) * e1 + math.sin(q) * e2) for q in [6.2832 * i / seg for i in range(seg)]]
    for j in range(rings):
        for i in range(seg):
            a0, a1 = j * seg + i, j * seg + (i + 1) % seg
            F += [(a0, a1, a1 + seg), (a0, a1 + seg, a0 + seg)]
    me = bpy.data.meshes.new("_脖子")
    me.from_pydata([tuple(v) for v in V], [], F)
    me.update()
    co, no = get_co(me), get_no(me)
    mid = co.reshape(rings + 1, seg, 3).mean(axis=1)
    if np.mean(np.sum((co - np.repeat(mid, seg, axis=0)) * no, axis=1)) < 0:
        me.flip_normals()
        no = -no
    seed = {"stand": 3, "look": 11, "lookr": 17, "graze": 23, "lie": 31, "baby": 41}[pose]
    h1 = np.sqrt(np.clip(1 - (worley(co, 0.047, seed) / 0.95) ** 2, 0, 1))
    co = co + no * (0.022 * (h1 - 0.45) * 0.6)[:, None]
    me.vertices.foreach_set("co", co.ravel())
    for m in mats:
        me.materials.append(m)
    me.update()
    return me


def wisp_mat():
    """短毛片的料：一小撮弯弯的细毛丝，丝之间是透的。"""
    m = bpy.data.materials.get("ZOO_羊驼毛边")
    if m is not None:
        return m
    size = 256
    rng = np.random.default_rng(21)
    rgb = np.full((size, size, 3), 0.95, np.float32)
    al = np.zeros((size, size), np.float32)
    yy, xx = np.mgrid[-4:5, -4:5]
    for i in range(70):
        x0, x1 = rng.uniform(0.22, 0.78), rng.uniform(0.04, 0.96)
        top, bend, tone = rng.uniform(0.45, 0.97), rng.uniform(-0.16, 0.16), rng.uniform(0.82, 1.0)
        for t in np.linspace(0, 1, 160):
            x = int((x0 + (x1 - x0) * t ** 1.4 + bend * math.sin(t * 3.14)) * size)
            y = int(t * top * size)
            rad = 3.6 * (1 - t) + 1.3
            disk = (xx * xx + yy * yy) <= rad * rad
            ys, xs = y + yy[disk], x + xx[disk]
            ok = (ys >= 0) & (ys < size) & (xs >= 0) & (xs < size)
            al[ys[ok], xs[ok]] = 1
            rgb[ys[ok], xs[ok]] = tone
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, "r7_wisp.png")
    img = bpy.data.images.new("_tmp", size, size, alpha=True)
    img.pixels.foreach_set(np.dstack([rgb, al]).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    m = vcol_material("ZOO_羊驼毛边", 0.95, path, sheen=0.2, spec=0.1)
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    tx = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
    tx.extension = "EXTEND"
    rd = nt.nodes.new("ShaderNodeMath")
    rd.operation = "ROUND"
    nt.links.new(tx.outputs["Alpha"], rd.inputs[0])
    nt.links.new(rd.outputs[0], b.inputs["Alpha"])
    m.surface_render_method = "DITHERED"
    m.use_backface_culling = False
    try:
        m.blend_method = "CLIP"
    except Exception:
        pass
    return m


def add_tufts(me, pose, coat, n, seed=5):
    """头顶、脸颊、脖子（身上少量）外沿插一圈短毛片，轮廓是碎的。法线跟着底下的皮走，不发黑。"""
    prims, h = alpaca_prims(pose)
    rng = np.random.default_rng(seed)
    nf = len(me.polygons)
    cen = np.empty(nf * 3)
    me.polygons.foreach_get("center", cen)
    cen = cen.reshape(-1, 3)
    area = np.empty(nf)
    me.polygons.foreach_get("area", area)
    fn = np.empty(nf * 3)
    me.polygons.foreach_get("normal", fn)
    fn = fn.reshape(-1, 3)
    mi = np.empty(nf, np.int32)
    me.polygons.foreach_get("material_index", mi)
    fl = labels(cen, prims)
    co = get_co(me)
    base_no = np.array([v.vector for v in me.vertex_normals])
    a = me.color_attributes["col"]
    col = np.empty(len(a.data) * 4)
    a.data.foreach_get("color", col)
    col = col.reshape(-1, 4)[:, :3]
    front = (cen - h.c) @ h.f
    near_eye = np.zeros(nf, bool)
    for sx in (-1, 1):
        near_eye |= np.linalg.norm(cen - h.p(sx * 0.088, 0.058, 0.012), axis=1) < 0.052 * h.k
    ok = (mi == 0) & ~near_eye & ~(np.isin(fl, ("skull", "cheek", "muzzle", "ear")) & (front > 0.02 * h.k))
    picks = []
    for names, share in ((("topknot", "skull"), 0.30), (("cheek",), 0.16), (("neck",), 0.52)):
        ids = np.nonzero(ok & np.isin(fl, names))[0]
        if len(ids):                                     # 先多撒一些，再挑离得最开的，铺得匀、不成块
            want = int(n * share)
            w = area[ids] / area[ids].sum()
            cand = rng.choice(ids, want * 8, p=w)
            pos = cen[cand] + rng.normal(0, 0.008, (len(cand), 3))
            far = np.full(len(cand), 1e9)
            k_ = 0
            for _ in range(want):
                picks.append((cand[k_], names[0]))
                far = np.minimum(far, np.linalg.norm(pos - pos[k_], axis=1))
                k_ = int(np.argmax(far))
    up = np.array((0.0, 0, 1))
    V, F, C, N = [], [], [], []
    nv = len(me.vertices)
    for i, part in picks:
        vs = list(me.polygons[i].vertices)
        r = rng.dirichlet((1,) * len(vs))
        q = r @ co[vs]
        nr = fn[i]
        lean = up * (0.8 if part == "topknot" else -1.0) + rng.uniform(-0.5, 0.5, 3)
        tan = lean - nr * (lean @ nr)
        tan /= (np.linalg.norm(tan) + 1e-9)
        d = tan + nr * rng.uniform(0.25, 0.75 if part == "topknot" else 0.55)
        d /= np.linalg.norm(d)
        side = np.cross(d, nr)
        side /= (np.linalg.norm(side) + 1e-9)
        ln = rng.uniform(0.048, 0.075) * (1.1 if part == "topknot" else 1.0)
        wd = rng.uniform(0.020, 0.028)
        q = q - nr * 0.007 - d * 0.006
        k = nv + len(V)
        V += [q - side * wd, q + side * wd, q + d * ln + side * wd, q + d * ln - side * wd]
        F.append((k, k + 1, k + 2, k + 3))
        c = (r @ col[vs]) * (1.06 if part == "topknot" else 0.96)      # 和底下的皮一个色，不像补丁
        C += [c] * 4
        N += [nr] * 4
    mat = wisp_mat()
    me.materials.append(mat)
    mslot = len(me.materials) - 1
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.faces)
    bv = [bm.verts.new(Vector(v)) for v in V]
    for t in F:
        f = bm.faces.new([bv[j - nv] for j in t])
        f.smooth = True
        f.material_index = mslot
    bm.to_mesh(me)
    bm.free()
    set_col(me, np.vstack([col, np.array(C)]))
    box_uv(me, 0.30)
    uv = me.uv_layers[0].data
    for poly in list(me.polygons)[n0:]:
        for li, w in zip(poly.loop_indices, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            uv[li].uv = w
    me.normals_split_custom_set_from_vertices([tuple(v) for v in np.vstack([base_no, np.array(N)])])
    me.update()


def alpaca_web(pose, coat, level, decimate):
    L = WEB_ALPACA[level]
    body = make_alpaca(pose, coat, voxel=0.02, web=True, parts=BODY_PARTS)
    head = make_alpaca(pose, coat, voxel=0.013, web=True, parts=HEAD_PARTS)
    bm = bmesh.new()
    for part, T, tag in ((body, L["body"], "身"), (head, L["head"], "头")):
        tris = sum(len(f.vertices) - 2 for f in part.polygons)
        d = decimate(part, min(1.0, T / tris), "_%s_%s" % (tag, level))
        bm.from_mesh(d)
    neck = neck_tube(pose, L["seg"], L["rings"], list(body.materials))
    bm.from_mesh(neck)
    me = body.copy()
    bm.to_mesh(me)
    bm.free()
    bpy.data.meshes.remove(neck)
    face_finish(me, pose, coat, mobile=level == "mobile")
    add_tufts(me, pose, coat, L["tufts"])
    return me


def add_dots(me, pts, r):
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.faces)
    for p, _ in pts:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation(Vector(p)))
    bm.faces.ensure_lookup_table()
    mi = list(me.materials).index(eye_mat())
    for f in bm.faces[n0:]:
        f.material_index = mi
    bm.to_mesh(me)
    bm.free()


# ------------------------------------------------------------------ 梅花鹿
DEER_POSE = {
    "stand": dict(mid=(0.0, -0.44, 0.96), top=(0.0, -0.49, 1.12), yaw=0, pitch=10),
    "back": dict(mid=(0.05, -0.43, 0.97), top=(0.12, -0.40, 1.11), yaw=128, pitch=8),
    "look": dict(mid=(0.03, -0.44, 0.97), top=(0.07, -0.47, 1.13), yaw=55, pitch=4),
    "graze": dict(mid=(0.0, -0.58, 0.55), top=(0.0, -0.68, 0.26), yaw=0, pitch=58),
    "lie": dict(mid=(0.0, -0.42, 0.62), top=(0.02, -0.43, 0.80), yaw=35, pitch=6),
}


def deer_prims(pose, fawn=False):
    P = DEER_POSE[pose]
    lie = pose == "lie"
    dz = -0.50 if lie else 0.0
    pr = [ell((0, 0.04, 0.735 + dz), (0.158, 0.40, 0.180), "body"),
          ell((0, -0.23, 0.72 + dz), (0.155, 0.205, 0.213), "body"),
          ell((0, 0.29, 0.755 + dz), (0.165, 0.205, 0.195), "body"),
          cap((0, 0.47, 0.83 + dz), (0, 0.535, 0.71 + dz), 0.045, 0.026, "tail")]
    base = np.array((0.0, -0.32, 0.78 + dz))
    mid = np.array(P["mid"])
    top = np.array(P["top"])
    pr += [cap(base, mid, 0.128, 0.078, "neck"), cap(mid, top, 0.078, 0.060, "neck")]
    h = Head(top + np.array((0, -0.015, 0.035)), P["yaw"], P["pitch"], 1.28 if fawn else 1.06)
    k = h.k
    pr += [ell(h.p(0, 0.0, 0.0), (0.066 * k, 0.092 * k, 0.072 * k), "skull", h.R()),
           cap(h.p(0, 0.04, -0.012), h.p(0, 0.160, -0.046), 0.050 * k, 0.026 * k, "muzzle")]
    for sx in (-1, 1):
        pr += [cap(h.p(sx * 0.046, -0.038, 0.045), h.p(sx * 0.105, -0.062, 0.105), 0.022 * k, 0.034 * k, "ear"),
               cap(h.p(sx * 0.105, -0.062, 0.105), h.p(sx * 0.150, -0.082, 0.165), 0.034 * k, 0.006 * k, "ear")]
    if not lie:
        for sx in (-1, 1):
            x = sx * 0.102
            step = 0.05 * sx if pose in ("graze", "look") else 0.0
            pr += [cap((x, -0.26, 0.69), (x, -0.285 - step, 0.41), 0.086, 0.038, "thigh"),
                   cap((x, -0.285 - step, 0.41), (x, -0.275 - step, 0.075), 0.027, 0.021, "shin"),
                   cap((x, -0.280 - step, 0.052), (x, -0.305 - step, 0.022), 0.028, 0.028, "foot"),
                   cap((x, 0.29, 0.73), (x, 0.305 + step, 0.50), 0.112, 0.056, "thigh"),
                   cap((x, 0.305 + step, 0.50), (x, 0.435 + step, 0.355), 0.048, 0.028, "thigh"),
                   cap((x, 0.435 + step, 0.355), (x, 0.385 + step, 0.075), 0.025, 0.021, "shin"),
                   cap((x, 0.382 + step, 0.052), (x, 0.357 + step, 0.022), 0.028, 0.028, "foot")]
    else:
        for sx in (-1, 1):
            pr += [cap((sx * 0.09, -0.22, 0.10), (sx * 0.12, -0.45, 0.055), 0.070, 0.038, "thigh"),
                   cap((sx * 0.12, -0.45, 0.050), (sx * 0.085, -0.24, 0.028), 0.028, 0.022, "shin"),
                   cap((sx * 0.13, 0.30, 0.18), (sx * 0.20, 0.06, 0.09), 0.105, 0.048, "thigh"),
                   cap((sx * 0.20, 0.07, 0.042), (sx * 0.165, 0.33, 0.032), 0.028, 0.022, "shin"),
                   cap((sx * 0.162, 0.34, 0.032), (sx * 0.155, 0.385, 0.028), 0.028, 0.028, "foot")]
    return pr, h, dz


def deer_spots(fawn=False, seed=9):
    """梅花斑点位 (x, y, z, 半径)：背脊两侧成排（不齐）+ 身侧稀散点。"""
    rng = np.random.default_rng(seed)
    spots = []
    sc = 1.25 if fawn else 1.0
    for hz, rx in ((0.888, 0.060), (0.838, 0.122), (0.782, 0.155), (0.728, 0.165)):
        yy = -0.27 + rng.random() * 0.05
        while yy < 0.40:
            for sx in (-1, 1):
                if rng.random() < (0.92 if hz > 0.75 else 0.45):
                    spots.append((sx * rx, yy + rng.uniform(-0.022, 0.022), hz + rng.uniform(-0.020, 0.020),
                                  rng.uniform(0.0100, 0.0160) * sc))
            yy += rng.uniform(0.052, 0.078)
    for _ in range(30):
        sx = 1 if rng.random() < 0.5 else -1
        spots.append((sx * rng.uniform(0.14, 0.18), rng.uniform(-0.24, 0.38), rng.uniform(0.66, 0.80),
                      rng.uniform(0.007, 0.012) * sc))
    return spots


def deer_spot_mask(P, prims, dz, fawn=False, seed=9):
    """每个点是不是在白斑里。硬边：贴图按像素判，斑一点一点分得开。"""
    lab = labels(P, prims)
    x, y, z = P[:, 0], P[:, 1], P[:, 2] - dz
    rd = np.sqrt((x / 0.125) ** 2 + ((y - 0.50) / 0.115) ** 2 + ((z - 0.745) / 0.145) ** 2)
    out = np.zeros(len(P), dtype=bool)
    for sx_, sy_, sz_, r in deer_spots(fawn, seed):
        out |= ((y - sy_) / 1.25) ** 2 + (z - sz_) ** 2 + ((x - sx_) * 0.45) ** 2 < r * r
    return out & np.isin(lab, ("body", "thigh", "tail")) & (z > 0.60) & (rd > 1.25)


def deer_skin(Q, S, pose, kind):
    """网页贴图的颜色（线性）。Q=(n,3) 像素心的位置，S=(n,k,3) 像素里 k 个小点，白斑按小点占比混，边只有一个像素宽。"""
    hi = make_deer(pose, kind, spots=False)          # 底色不带斑：抹软毛色交界时斑就不会跟着晕开
    fawn = kind == "fawn"
    seed = 9 if not fawn else 21
    n = len(hi.vertices)
    co = get_co(hi)
    attr = hi.color_attributes["col"]
    col = np.empty(len(attr.data) * 4, dtype=np.float32)
    attr.data.foreach_get("color", col)
    col = col.reshape(-1, 4)[:, :3]
    if attr.domain == "CORNER":
        lv = np.empty(len(hi.loops), dtype=np.int32)
        hi.loops.foreach_get("vertex_index", lv)
        vc = np.zeros((n, 3), dtype=np.float32)
        vc[lv] = col
        col = vc
    skip = {i for i, m in enumerate(hi.materials) if m and "动物眼" in m.name}
    body = set()
    for p in hi.polygons:
        if p.material_index not in skip:
            body.update(p.vertices)
    kd = kdtree.KDTree(len(body))
    for i in body:
        kd.insert(co[i], i)
    kd.balance()
    # 白毛和棕毛的交界抹软：沿高精版的边把颜色匀几遍（鼻头、蹄子这些很深的点不参与）
    E = np.empty(len(hi.edges) * 2, dtype=np.int32)
    hi.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    soft = col @ np.array((0.21, 0.72, 0.07), dtype=np.float32) > 0.035
    E = E[soft[E[:, 0]] & soft[E[:, 1]]]
    for _ in range(14):
        acc, num = col.copy(), np.ones(n, dtype=np.float32)
        np.add.at(acc, E[:, 0], col[E[:, 1]])
        np.add.at(acc, E[:, 1], col[E[:, 0]])
        np.add.at(num, E[:, 0], 1)
        np.add.at(num, E[:, 1], 1)
        col = acc / num[:, None]
    I = np.empty((len(Q), 8), dtype=np.int64)
    W = np.empty((len(Q), 8))
    for k, q in enumerate(Q):
        for j, (_, i, d) in enumerate(kd.find_n(q, 8)):
            I[k, j], W[k, j] = i, d
    W = 1.0 / (W + 0.004) ** 2
    base = (col[I] * W[:, :, None]).sum(1) / W.sum(1)[:, None]
    hair = np.sin(Q[:, 0] * 710 + np.sin(Q[:, 1] * 93) * 2.1) * np.sin(Q[:, 2] * 640 + np.sin(Q[:, 1] * 131) * 1.7)
    base *= (1.0 + 0.11 * hair)[:, None]
    prims, _, dz = deer_prims(pose, fawn)
    cov = deer_spot_mask(S.reshape(-1, 3), prims, dz, fawn, seed).reshape(len(Q), -1).mean(1)
    k = np.nonzero(cov)[0]
    white = lin("#F4EBDA") * 0.92 * ((0.90 + 0.20 * vnoise(Q[k], 0.022, seed)) * (0.94 + 0.12 * vnoise(Q[k], 0.11, seed + 3)))[:, None]
    base[k] += (white - base[k]) * cov[k, None]
    return base


def deer_colors(P, prims, h, dz, fawn=False, seed=9, spots_on=True):
    """按身上的位置算颜色（顶点色和网页贴图都用它）。"""
    lab = labels(P, prims)
    base = lin("#9E5A2E" if not fawn else "#AE6C38")
    dark = lin("#4B2716")
    light = lin("#D9B78C")
    white = lin("#F4EBDA")
    leg = lin("#8E5A38")
    foot = lin("#1D140F")
    n = len(P)
    col = np.tile(base, (n, 1))
    x, y, z = P[:, 0], P[:, 1], P[:, 2] - dz
    body = np.isin(lab, ("body", "tail"))
    torso = np.isin(lab, ("body", "thigh", "neck", "tail"))
    # 背脊深、肚皮浅
    top = np.clip((z - 0.82) / 0.10, 0, 1) * body
    col += (dark * 1.6 - col) * (top * 0.45)[:, None]
    belly = np.clip((0.70 - z) / 0.10, 0, 1) * (body | ((lab == "thigh") & (np.abs(x) < 0.10)))
    col += (light - col) * belly[:, None]
    inner = np.isin(lab, ("thigh", "shin")) & (np.abs(x) < 0.085) & (P[:, 2] > 0.16)
    col[inner] = col[inner] * 0.35 + light * 0.65
    stripe = body & (np.abs(x) < 0.030) & (z > 0.86)
    col[stripe] = dark
    # 腿
    low = np.clip((0.44 - P[:, 2]) / 0.14, 0, 1) * np.isin(lab, ("thigh", "shin"))
    col += (leg - col) * low[:, None]
    col[lab == "foot"] = foot
    # 照真鹿：脖子一圈深毛、小腿发黑褐、全身深浅不匀
    nk = lab == "neck"
    col[nk] = col[nk] * 0.62 + dark * 1.25 * 0.38
    sh = np.clip((0.34 - P[:, 2]) / 0.16, 0, 1) * np.isin(lab, ("shin",))
    col += (dark * 1.3 - col) * (sh * 0.6)[:, None]
    mot = np.array([noise.noise(Vector((p[0] * 11, p[1] * 11, p[2] * 11))) * 0.22 + noise.noise(Vector((p[0] * 34, p[1] * 34, p[2] * 34))) * 0.16
                    for p in P])
    col *= (1.0 + mot)[:, None]
    # 脖子下、下巴浅
    th = (lab == "neck") & (((P - h.c) @ h.u) < -0.10) & (np.abs((P - h.c) @ h.s) < 0.040)
    col[th] = col[th] * 0.45 + light * 0.55
    hx = (P - h.c) @ h.f
    hu = (P - h.c) @ h.u
    hs = np.abs((P - h.c) @ h.s)
    headish = np.isin(lab, ("skull", "muzzle"))
    col[headish & (hu > 0.028) & (hx < 0.08 * h.k)] = base * 0.72
    col[headish & (hu < -0.040 * h.k)] = light
    col[(lab == "muzzle") & (hx > 0.118 * h.k) & (hu > -0.062 * h.k)] = white * 0.8
    col[(lab == "muzzle") & (hx > 0.158 * h.k) & (hu > -0.050 * h.k)] = foot
    ear = lab == "ear"
    col[ear] = base * 0.8
    col[ear & (hs < 0.135 * h.k) & (((P - h.c) @ h.f) > -0.045 * h.k)] = light
    # 眼圈
    for sx in (-1, 1):
        e = h.p(sx * 0.056, 0.040, 0.014)
        d = np.linalg.norm(P - e, axis=1)
        col[(d < 0.030 * h.k) & headish] = light
        col[(d < 0.021 * h.k) & headish] = dark
    # 白屁股 + 黑边
    rc = np.array((0.0, 0.50, 0.745))
    q = np.stack([x, y, z], axis=1) - rc
    rd = np.sqrt((q[:, 0] / 0.125) ** 2 + (q[:, 1] / 0.115) ** 2 + (q[:, 2] / 0.145) ** 2)
    col[torso & (rd < 1.22)] = dark
    col[torso & (rd < 1.0)] = white
    col[(lab == "tail") & (((P - np.array((0, 0.5, 0.77 + dz))) @ np.array((0, 0.86, 0.5))) > 0.015)] = white
    # 梅花斑：背脊两侧成排（不齐）+ 身侧稀散点，边缘带毛茸过渡
    spots = deer_spots(fawn, seed)
    xyz = np.stack([x, y, z], axis=1)
    spotty = torso & (lab != "neck") & (z > 0.60) & (rd > 1.25)
    ids = np.nonzero(spotty)[0]
    if len(ids) and spots_on:
        pts = xyz[ids]
        warp = (vnoise(pts, 0.016, seed + 7) - 0.5) * 0.012
        w = np.zeros(len(ids))
        for sx_, sy_, sz_, r in spots:
            dd = np.sqrt(((pts[:, 1] - sy_) / 1.25) ** 2 + (pts[:, 2] - sz_) ** 2 + ((pts[:, 0] - sx_) * 0.45) ** 2) + warp
            w = np.maximum(w, np.clip((r * 1.25 - dd) / (r * 0.5), 0, 1))
        col[ids] += (white * 0.92 - col[ids]) * w[:, None]
    col *= (0.86 + 0.28 * vnoise(P, 0.022, seed))[:, None] * (0.92 + 0.16 * vnoise(P, 0.11, seed + 3))[:, None]
    return col


def antlers(h, seed=1):
    ps = []
    for sx in (-1, 1):
        a = h.p(sx * 0.038, -0.020, 0.062)
        b = h.p(sx * 0.095, -0.075, 0.180)
        c = h.p(sx * 0.165, -0.085, 0.300)
        d = h.p(sx * 0.135, -0.020, 0.420)
        ps += [cap(a, b, 0.020, 0.016, "antler"), cap(b, c, 0.016, 0.012, "antler"), cap(c, d, 0.012, 0.004, "antler"),
               cap(a + (b - a) * 0.25, h.p(sx * 0.075, 0.075, 0.150), 0.012, 0.004, "antler"),
               cap(b, h.p(sx * 0.105, 0.030, 0.250), 0.011, 0.004, "antler"),
               cap(c, h.p(sx * 0.240, -0.110, 0.385), 0.009, 0.004, "antler")]
    return ps


def make_deer(pose, kind="doe", voxel=0.0070, web=False, spots=True):
    name = "ZOO5_鹿_%s_%s" % (pose, kind) + ("_web" if web else "") + ("" if spots else "_无斑")
    me = bpy.data.meshes.get(name)
    if me is not None:
        return me
    fawn = kind == "fawn"
    prims, h, dz = deer_prims(pose, fawn)
    me = blob_mesh(prims, name, voxel, 4)
    co = get_co(me)
    no = get_no(me)
    lab = labels(co, prims)
    fur = (vnoise(co * np.array((1.0, 0.45, 1.0)), 0.011, 4) - 0.5) * 0.004
    fur[np.isin(lab, ("muzzle", "foot", "shin"))] = 0
    co = co + no * fur[:, None]
    co[:, 2] = np.maximum(co[:, 2], 0.003)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    set_col(me, deer_colors(co, prims, h, dz, fawn, 9 if not fawn else 21, spots_on=spots))
    for p in me.polygons:
        p.use_smooth = True
    me.materials.clear()
    me.materials.append(vcol_material("ZOO_鹿毛皮", 0.96, sheen=0.3, spec=0.08))
    vc = me.color_attributes["col"].data                      # 毛的细碎深浅，去塑料感
    jr = np.random.default_rng(31)
    buf = np.empty(len(vc) * 4, dtype=np.float32)
    vc.foreach_get("color", buf)
    buf = buf.reshape(-1, 4)
    buf[:, :3] *= (1.0 + jr.uniform(-0.13, 0.13, len(buf)))[:, None]
    vc.foreach_set("color", buf.ravel())
    add_eyes(me, [(h.p(sx * 0.057, 0.042, 0.014), None) for sx in (-1, 1)], (0.0150 if not fawn else 0.0170) * h.k)
    if kind == "stag":
        an = blob_mesh(antlers(h), name + "_角", 0.0055, 2)
        ac = get_co(an)
        base = lin("#6B4C31")
        t = np.clip((ac[:, 2] - h.c[2] - 0.20) / 0.22, 0, 1)
        set_col(an, base + (lin("#CDBB98") - base) * t[:, None])
        bm = bmesh.new()
        bm.from_mesh(me)
        n0 = len(bm.faces)
        bm.from_mesh(an)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]:
            f.material_index = 0
            f.smooth = True
        bm.to_mesh(me)
        bm.free()
        bpy.data.meshes.remove(an)
    me["zoo5_kind"] = "deer"
    me["zoo5_pose"] = pose
    me["zoo5_deer"] = kind
    return me


# ── v8 网页版小动物：先焊点，再修形、减面，最后做顺 ─────────────────────────────
def smooth_all(me):
    for nm in ("custom_normal", "sharp_edge", "sharp_face"):
        at = me.attributes.get(nm)
        if at:
            me.attributes.remove(at)
    me.shade_smooth()


def open_edges(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    n = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.free()
    return n


def weld_mesh(me, dist=1e-4, seam=8e-4):
    """素材在贴图缝处是断开的：同位置的点焊上（贴图坐标在面角上，照留）；剩下的小口子只焊边界点。"""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    rim = [v for v in bm.verts if any(len(e.link_faces) == 1 for e in v.link_edges)]
    if rim and seam > dist:
        bmesh.ops.remove_doubles(bm, verts=rim, dist=seam)
    bm.to_mesh(me)
    bm.free()
    smooth_all(me)


def drop_islands(me, limit):
    """删掉面数小于 limit 的连通块（金毛身上的毛片、小狗的胡须）。"""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    seen, kill = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        st, comp = [f], []
        seen.add(f.index)
        while st:
            g = st.pop()
            comp.append(g)
            for v in g.verts:
                for h in v.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        st.append(h)
        if len(comp) < limit:
            kill += comp
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(me)
    bm.free()


def base_image(mat_):
    b = next((nd for nd in mat_.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
    st = [lk.from_node for lk in b.inputs["Base Color"].links] if b else []
    while st:
        nd = st.pop()
        if nd.type == "TEX_IMAGE" and nd.image:
            return nd.image
        st += [lk.from_node for s in nd.inputs for lk in s.links]
    return None


def img_array(img):
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def soften_brows(img):
    """金毛眼内角两道黑纹让它像在皱眉：按周围毛色提亮，毛丝纹理留着。只改一次。"""
    if img.get("v8_brow"):
        return
    a = img_array(img)
    top = a[::-1]                                        # 自上而下
    k = top.shape[1] / 1024.0
    x0, x1, y0, y1 = int(100 * k), int(280 * k), int(780 * k), int(870 * k)
    c = top[y0:y1, x0:x1, :3].copy()
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32) / k
    r = max(2, int(6 * k))
    pad = np.pad(c, ((r, r), (r, r), (0, 0)), mode="edge")
    cs = np.cumsum(np.cumsum(np.pad(pad, ((1, 0), (1, 0), (0, 0))), 0), 1)
    n = 2 * r + 1
    low = (cs[n:, n:] - cs[:-n, n:] - cs[n:, :-n] + cs[:-n, :-n]) / (n * n)
    fur = top[int(805 * k):int(835 * k), int(178 * k):int(200 * k), :3].reshape(-1, 3).mean(0)
    w = np.zeros(xx.shape, dtype=np.float32)
    for (sx, sy), (ex, ey) in (((150, 813), (137, 834)), ((227, 813), (241, 833))):
        s = np.exp(-(((xx - sx) / 12.0) ** 2 + ((yy - sy) / 17.0) ** 2) ** 2)
        eye = np.exp(-(((xx - ex) / 13.0) ** 2 + ((yy - ey) / 8.0) ** 2) ** 2)
        w = np.maximum(w, s * (1 - eye))
    w = (w * 0.92)[..., None]
    top[y0:y1, x0:x1, :3] = c * (1 - w) + np.clip(c + (fur - low), 0, 1) * w
    img.pixels.foreach_set(a.ravel())
    img.update()
    img.pack()
    img["v8_brow"] = 1


def cut_ears(me, img):
    """认出金毛两只耳朵（头两侧棕色的最大连通块），记下外形后挖掉、补洞；返回两只厚圆边新耳朵的数据。"""
    a = img_array(img)
    H, W = a.shape[:2]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv[0]
    sel = {-1: set(), 1: set()}
    for f in bm.faces:
        c = f.calc_center_median()
        if not (c.y < -0.28 and c.z > 0.57 and abs(c.x) > 0.04):
            continue
        u = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        px = a[int(u.y * H) % H, int(u.x * W) % W]
        if (px[0] - px[2]) / max(px[0], 1e-3) > 0.47:
            sel[1 if c.x > 0 else -1].add(f)
    ears, gone = [], []
    for side in (-1, 1):
        seen, best = set(), []
        for f in sel[side]:
            if f in seen:
                continue
            st, comp = [f], []
            seen.add(f)
            while st:
                g = st.pop()
                comp.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h in sel[side] and h not in seen:
                            seen.add(h)
                            st.append(h)
            if len(comp) > len(best):
                best = comp
        P = np.array([v.co[:] for v in {v for f in best for v in f.verts}])
        cen = P.mean(0)
        _, _, vt = np.linalg.svd(P - cen, full_matrices=False)
        n = vt[2] if vt[2][0] * side > 0 else -vt[2]
        ax = vt[0] if vt[0][2] < 0 else -vt[0]
        by = np.cross(n, ax)
        bm.normal_update()
        outer = [f for f in best if np.dot(f.normal[:], n) > 0.25] or best
        S, U = [], []
        for f in outer:
            for l in f.loops:
                q = np.array(l.vert.co[:]) - cen
                S.append((q @ ax, q @ by, q @ n))
                U.append(l[uvl].uv[:])
        S, U = np.array(S), np.array(U)
        quad = lambda p, q: np.stack([np.ones_like(p), p, q, p * p, p * q, q * q], -1)
        coef = np.linalg.lstsq(quad(S[:, 0], S[:, 1]), S[:, 2], rcond=None)[0]
        # 外形：投到耳朵平面取凸包，按弧长等分
        pts = sorted({(round(float(p), 5), round(float(q), 5)) for p, q in zip((P - cen) @ ax, (P - cen) @ by)})

        def half(seq):
            h = []
            for p in seq:
                while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) <= 0:
                    h.pop()
                h.append(p)
            return h[:-1]
        hull = np.array(half(pts) + half(pts[::-1]))
        loop = np.vstack([hull, hull[:1]])
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))])
        ears.append(dict(side=side, cen=cen, ax=ax, by=by, n=n, coef=coef, hull=(loop, arc), S=S, U=U, outer_uv=U.mean(0)))
        gone += best
    edges = {e for f in gone for e in f.edges}
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    rim = [e for e in edges if e.is_valid and len(e.link_faces) == 1]
    fill = bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"]
    for f in fill:
        for l in f.loops:
            other = next((m for m in l.vert.link_loops if m.face not in fill), None)
            if other is not None:
                l[uvl].uv = other[uvl].uv
    bm.to_mesh(me)
    bm.free()
    return ears


def add_ears(me, ears, nseg, rings, thick=0.017):
    """厚圆边耳朵：外形 nseg 段，内外两面各若干圈，边上鼓圆；贴图坐标照原耳朵外面就近线性铺。"""
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv[0]
    prof = {2: ((0.62, 1.0), (0.93, 0.66)), 3: ((0.55, 1.0), (0.84, 0.9), (0.97, 0.55))}[rings]
    for E in ears:
        loop, arc = E["hull"]
        t = np.arange(nseg) / nseg * arc[-1]
        R = np.stack([np.interp(t, arc, loop[:, 0]), np.interp(t, arc, loop[:, 1])], 1)
        for _ in range(2):
            R = 0.5 * R + 0.25 * (np.roll(R, 1, 0) + np.roll(R, -1, 0))
        mid = R.mean(0)
        R = mid + (R - mid) * 1.06
        S, U, c = E["S"], E["U"], E["coef"]

        def depth(p, q):
            d = c[0] + c[1] * p + c[2] * q + c[3] * p * p + c[4] * p * q + c[5] * q * q
            return float(np.clip(d, S[:, 2].min() - 0.004, S[:, 2].max() + 0.004))

        def point(p, q, off):
            return Vector(E["cen"] + p * E["ax"] + q * E["by"] + (depth(p, q) + off) * E["n"])

        def vert(s, k, off, i):
            p, q = mid + (R[i] - mid) * s
            return (bm.verts.new(point(p, q, off * k)), (p, q))

        cent = lambda off: (bm.verts.new(point(mid[0], mid[1], off)), (mid[0], mid[1]))
        rim = [vert(1.0, 0.0, 0.0, i) for i in range(nseg)]
        faces = []
        for sign in (1, -1):
            off = sign * thick / 2
            rs = [[vert(s, k, off, i) for i in range(nseg)] for s, k in prof] + [rim]
            o = cent(off)
            for i in range(nseg):
                j = (i + 1) % nseg
                faces.append((sign, [o, rs[0][i], rs[0][j]]))
                for r0, r1 in zip(rs[:-1], rs[1:]):
                    faces.append((sign, [r0[i], r1[i], r1[j]]))
                    faces.append((sign, [r0[i], r1[j], r0[j]]))
        for sign, tri in faces:
            vs = [v for v, _ in tri]
            f = bm.faces.new(vs)
            f.smooth = True
            f.normal_update()
            if f.normal.dot(Vector(E["n"])) * sign < 0:
                f.normal_flip()
            pq = np.mean([p for _, p in tri], 0)
            near = np.argsort((S[:, 0] - pq[0]) ** 2 + (S[:, 1] - pq[1]) ** 2)[:40]
            A = np.stack([np.ones(len(near)), S[near, 0], S[near, 1]], 1)
            M = np.linalg.lstsq(A, U[near], rcond=None)[0]
            for l in f.loops:
                p, q = next(pq_ for v, pq_ in tri if v == l.vert)
                uv = np.array([1.0, p, q]) @ M
                uv = 0.85 * uv + 0.15 * (np.array([1.0, pq[0], pq[1]]) @ M)       # 收一点，别铺到耳朵贴图外
                l[uvl].uv = (float(uv[0]), float(uv[1]))
    bm.to_mesh(me)
    bm.free()


def pet_web(me, aid, target, level, decimate, name):
    """网页版小动物网格：焊点 → 修形 → 减面 → 再焊、做顺。me 会被改动，传副本进来。"""
    weld_mesh(me)
    ears = None
    nseg, rings = (32, 3) if level == "desk" else (18, 2)
    extra = 0
    if aid == "dog_golden":
        img = base_image(me.materials[0])
        drop_islands(me, 200)                              # 全身毛片（含胸口那撮）删掉
        ears = cut_ears(me, img)
        soften_brows(img)
        extra = 4 * nseg * (1 + 2 * rings)                   # 两只新耳朵的面数
    elif aid == "dog_retriever":
        drop_islands(me, 200)                              # 胡须整根删掉
    T = sum(len(p.vertices) - 2 for p in me.polygons)
    r = min(1.0, max(0.004, (target - extra) / max(1, T)))
    new = decimate(me, r, name) if r < 0.985 else me
    new.name = name
    weld_mesh(new, 1e-5, 0.0)
    if ears:
        add_ears(new, ears, nseg, rings)
        smooth_all(new)
    return new


def make_fish(mid, L, kind, level, name):
    """小锦鲤：头朝 -Y，长 L。身子一圈圈放样，加叉尾、背鳍、胸鳍、两只眼。颜色用顶点色。"""
    ns, seg = (13, 16) if level == "desk" else (9, 12)
    prof = ((0.0, 0.05), (0.05, 0.42), (0.13, 0.70), (0.28, 0.97), (0.42, 1.0), (0.58, 0.82), (0.70, 0.55), (0.78, 0.30), (0.84, 0.20))
    ts = np.linspace(0.0, 0.84, ns)
    r = np.interp(ts, [p[0] for p in prof], [p[1] for p in prof])
    H, W = 0.125 * L, 0.119 * L
    V, F, part = [], [], []

    def v(x, t, z, tag=0):
        V.append((mid[0] + x, mid[1] + (t - 0.5) * L, mid[2] + z))
        part.append(tag)
        return len(V) - 1
    rows = [[v(math.sin(a) * W * ri, t, math.cos(a) * H * ri) for a in (2 * math.pi * i / seg for i in range(seg))]
            for t, ri in zip(ts, r)]
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            F += [(a[i], b[i], b[j]), (a[i], b[j], a[j])]
    nose, end = v(0, -0.012, 0), v(0, 0.855, 0)
    for i in range(seg):
        j = (i + 1) % seg
        F += [(nose, rows[0][i], rows[0][j]), (end, rows[-1][j], rows[-1][i])]

    def fin(pts, splay=0.0):                                 # splay：尾鳍斜开，从上面也看得见
        ids = [v(x + z * math.sin(splay), t, z * math.cos(splay), 1) for x, t, z in pts]
        F.extend((ids[0], ids[i], ids[i + 1]) for i in range(1, len(ids) - 1))
    h = H / L
    fin([(0, 0.82, 0), (0, 0.90, h * 0.55 * L), (0, 1.02, h * 1.15 * L), (0, 0.97, h * 0.45 * L), (0, 0.92, 0)], math.radians(65))
    fin([(0, 0.82, 0), (0, 0.92, 0), (0, 0.97, -h * 0.45 * L), (0, 1.02, -h * 1.05 * L), (0, 0.90, -h * 0.5 * L)], math.radians(65))
    fin([(0, 0.27, H * 0.92), (0, 0.36, H * 1.75), (0, 0.47, H * 1.65), (0, 0.60, H * 1.12), (0, 0.66, H * 0.62), (0, 0.50, H * 0.90)])
    for sx in (-1, 1):
        fin([(sx * W * 0.80, 0.26, -H * 0.45), (sx * W * 2.1, 0.36, -H * 0.85), (sx * W * 2.0, 0.45, -H * 0.95), (sx * W * 0.82, 0.38, -H * 0.55)])
    for sx in (-1, 1):
        c = (sx * W * 0.66, 0.115, H * 0.22)
        er = 0.026 * L
        tip = v(c[0] + sx * er * 0.9, c[1], c[2], 2)
        ring = [v(c[0] + sx * er * 0.25, c[1] + math.cos(a) * er / L, c[2] + math.sin(a) * er, 2) for a in (math.pi * i / 4 for i in range(8))]
        for i in range(8):
            p, q = ring[i], ring[(i + 1) % 8]
            F.append((tip, p, q) if sx > 0 else (tip, q, p))
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    base, spot = (((0.93, 0.36, 0.05), (0.97, 0.93, 0.86)), ((0.96, 0.66, 0.10), (0.98, 0.83, 0.34)),
                  ((0.96, 0.93, 0.88), (0.86, 0.14, 0.05)))[kind]
    col = []
    for (x, y, z), tag in zip(V, part):
        t = (y - mid[1]) / L + 0.5
        n = math.sin(t * 13.0 + kind * 2.1) + math.sin(x / L * 31.0 + t * 5.0) * 0.6 + math.sin(z / L * 27.0 - t * 9.0) * 0.5
        c = np.array(spot if n > 0.55 else base)
        if tag == 0 and z - mid[2] < -H * 0.45:
            c = c * 0.45 + 0.55 * np.array((0.98, 0.94, 0.86))
        if tag == 1:
            c = c * 0.75 + 0.25
        if tag == 2:
            c = np.array((0.02, 0.02, 0.025))
        col.append(c)
    set_col(me, np.array(col) ** 2.2)                        # 上面写的是看到的颜色，顶点色要线性值
    me.materials.append(vcol_material("ZOO_鱼皮", rough=0.35, spec=0.5))
    me.materials[0].use_backface_culling = False
    me.shade_smooth()
    return me

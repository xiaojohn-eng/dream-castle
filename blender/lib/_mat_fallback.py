# -*- coding: utf-8 -*-
"""
_mat_fallback.py —— 材质临时替身（只在 mat.py 还没写好、或 mat.get(name) 失败时由 kit 调用）。

接口与 mat.py 一致：get(name) -> bpy.types.Material
- 按名字里的关键词猜一个大致的颜色/粗糙度/金属度（wood/oak/plaster/marble/glass/brass/fabric/grass/water…，中文关键词也认）。
- 名字含 herringbone / 人字 → 生成一张可无缝平铺的人字纹木地板贴图（1.2 m 一个周期），
  通过 Mapping 节点（缩放 1/1.2、旋转 45°）连接，导出 glTF 时会带 KHR_texture_transform。
- 每个替身材质都有自定义属性 castle_fallback=True（导出为材质 extras），方便日后查出"还在用替身的材质"。
这不是正式材质库，别在正式模块里依赖它的外观。
"""
import hashlib
import math
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(HERE, "_fallback_tex")


def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _rgb(hexstr):
    h = hexstr.lstrip("#")
    return tuple(_srgb_to_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (1.0,)


def _hash01(s, k=0):
    d = hashlib.md5((s + "#" + str(k)).encode("utf-8")).digest()
    return d[0] / 255.0


# 关键词 → (底色 hex, 粗糙度, 金属度, 额外设置)
_RULES = [
    (("glass", "玻璃"), ("#f2f6f7", 0.02, 0.0, {"transmission": 1.0, "ior": 1.5})),
    (("water", "水"), ("#2b6f8a", 0.03, 0.0, {"transmission": 0.9, "ior": 1.33})),
    (("emission", "emissive", "glow", "bulb", "灯泡", "发光"), ("#fff1d6", 0.5, 0.0, {"emission": 8.0})),
    (("gold", "金"), ("#d8b25a", 0.25, 1.0, {})),
    (("brass", "黄铜", "铜"), ("#c9a45c", 0.3, 1.0, {})),
    (("chrome", "steel", "stainless", "不锈钢", "铬"), ("#c8c9cb", 0.18, 1.0, {})),
    (("iron", "wrought", "铸铁", "铁"), ("#2a2a2c", 0.5, 1.0, {})),
    (("metal", "金属"), ("#9a9a9e", 0.35, 1.0, {})),
    (("walnut", "胡桃"), ("#5a3b26", 0.45, 0.0, {})),
    (("oak", "wood", "timber", "parquet", "橡木", "木"), ("#a7774a", 0.45, 0.0, {})),
    (("marble", "大理石"), ("#e8e4dc", 0.18, 0.0, {})),
    (("granite", "stone", "石"), ("#b9b2a6", 0.6, 0.0, {})),
    (("brick", "砖"), ("#efe9df", 0.85, 0.0, {})),
    (("slate", "板岩"), ("#3f4650", 0.55, 0.0, {})),
    (("plaster", "paint", "wall", "stucco", "白墙", "涂料", "墙"), ("#e9e4da", 0.9, 0.0, {})),
    (("ceiling", "吊顶"), ("#f1eee8", 0.9, 0.0, {})),
    (("tile", "ceramic", "瓷砖"), ("#e6e2da", 0.25, 0.0, {})),
    (("velvet", "linen", "fabric", "cotton", "plush", "布", "绒"), (None, 0.95, 0.0, {})),
    (("leather", "皮"), ("#6b3f25", 0.5, 0.0, {})),
    (("grass", "lawn", "草"), ("#4e7a2e", 0.9, 0.0, {})),
    (("leaf", "foliage", "叶"), ("#3d6b2a", 0.7, 0.0, {})),
    (("soil", "dirt", "土"), ("#5b4632", 0.95, 0.0, {})),
    (("gravel", "砂石", "碎石"), ("#b5ab98", 0.9, 0.0, {})),
    (("asphalt", "沥青"), ("#3a3a3a", 0.85, 0.0, {})),
    (("rubber", "橡胶"), ("#3c5a3a", 0.9, 0.0, {})),
    (("plastic", "塑料"), (None, 0.4, 0.0, {})),
]


def _principled(m):
    nt = m.node_tree
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    out = None
    for n in nt.nodes:
        if n.type == "OUTPUT_MATERIAL":
            out = n
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    return b


def _set(node, name, value):
    s = node.inputs.get(name)
    if s is not None:
        try:
            s.default_value = value
        except Exception:
            pass


def _herringbone_image(name="herringbone_oak", N=1024, k=6, seed=7):
    """生成/读取一张人字纹木地板贴图。图块 = 2k 个板宽见方（k=6、板宽 0.1 m → 1.2 m 见方，无缝）。"""
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, name + ".png")
    img = bpy.data.images.get(name + ".png")
    if img is not None:
        return img
    if os.path.isfile(path):
        return bpy.data.images.load(path, check_existing=True)
    import numpy as np
    W = 2 * k
    t = (np.arange(N) + 0.5) / N * W
    X, Y = np.meshgrid(t, t)               # 行 = Y（Blender 图片第 0 行在最下面）
    cx = np.floor(X).astype(np.int64)
    cy = np.floor(Y).astype(np.int64)
    fx = X - cx
    fy = Y - cy
    D = cx - cy
    m = np.floor_divide(D, 2 * k)
    r = D - 2 * k * m                      # 0..2k-1：<k 为横板，>=k 为竖板
    isH = r < k
    n = np.where(isH, cy + m * k, cy - (k - r) + m * k)
    along = np.where(isH, r + fx, (2 * k - 1 - r) + fy)    # 沿板长 0..k
    across = np.where(isH, fy, fx)                          # 沿板宽 0..1
    ax = np.mod(n + m * k, 2 * k)
    ay = np.mod(n - m * k, 2 * k)
    pid = (ax * 2 * k + ay) * 2 + isH.astype(np.int64)
    rng = np.random.default_rng(seed)
    tone = rng.random(8 * k * k + 4)[pid]                   # 每块板一个色调
    ph = rng.random(8 * k * k + 4)[pid] * 6.283
    # 木纹：沿板长方向的细条纹（随板宽方向变化，沿板长轻微摆动）
    grain = (0.55 * np.sin(across * 37.0 + np.sin(along * 1.7 + ph) * 1.3 + ph)
             + 0.30 * np.sin(across * 91.0 + along * 0.9 + ph * 2.0)
             + 0.15 * np.sin(across * 233.0 + ph * 3.0))
    base = np.array([0.66, 0.47, 0.30])                     # 浅橡木（sRGB）
    shade = 0.82 + 0.30 * tone + 0.045 * grain
    rgb = base[None, None, :] * shade[:, :, None]
    rgb[..., 0] *= 1.0 + 0.04 * (tone - 0.5)
    rgb[..., 2] *= 1.0 - 0.08 * (tone - 0.5)
    gap = 0.035
    edge = (across < gap) | (across > 1 - gap) | (along < gap) | (along > k - gap)
    rgb[edge] *= 0.45
    rgb = np.clip(rgb, 0, 1)
    rgba = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,))], axis=2).astype(np.float32)
    img = bpy.data.images.new(name + ".png", N, N, alpha=False)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.filepath = path
    img.source = "FILE"
    img.reload()
    return img


def _textured(m, bsdf, img, tile_m=1.2, rot_deg=45.0):
    """图片贴图 + Mapping（POINT 类型；缩放 = 1/图块米数；Z 旋转）→ 导出为 KHR_texture_transform。"""
    nt = m.node_tree
    uv = nt.nodes.new("ShaderNodeUVMap")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.inputs["Scale"].default_value = (1.0 / tile_m, 1.0 / tile_m, 1.0)
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(rot_deg))
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    uv.location = (-900, 300)
    mp.location = (-700, 300)
    tex.location = (-450, 300)


def get(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    b = _principled(m)
    low = name.lower()
    m["castle_fallback"] = True
    if "herringbone" in low or "人字" in name:
        _textured(m, b, _herringbone_image())
        _set(b, "Roughness", 0.38)
        _set(b, "Coat Weight", 0.15)
        _set(b, "Coat Roughness", 0.2)
        return m
    rule = None
    for keys, val in _RULES:
        if any(k in low or k in name for k in keys):
            rule = val
            break
    if rule is None:
        rule = (None, 0.6, 0.0, {})
    col, rough, metal, extra = rule
    if col is None:   # 按名字取一个柔和的颜色
        h = _hash01(name)
        import colorsys
        r, g, bb = colorsys.hsv_to_rgb(h, 0.35, 0.75)
        color = (_srgb_to_lin(r), _srgb_to_lin(g), _srgb_to_lin(bb), 1.0)
    else:
        color = _rgb(col)
    _set(b, "Base Color", color)
    _set(b, "Roughness", rough)
    _set(b, "Metallic", metal)
    if "transmission" in extra:
        _set(b, "Transmission Weight", extra["transmission"])
        _set(b, "IOR", extra.get("ior", 1.5))
        for attr, val in (("use_raytrace_refraction", True), ("thickness_mode", "SLAB"),
                          ("surface_render_method", "DITHERED")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    if "emission" in extra:
        _set(b, "Emission Color", color)
        _set(b, "Emission Strength", extra["emission"])
    m.diffuse_color = color
    return m

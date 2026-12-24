# -*- coding: utf-8 -*-
"""FTN 网页档贴图（计划 2.7 甲）：除水面、玻璃外每个料补齐 颜色/法线/粗糙度 三张图；水面单独成料。
纯色料 = 共用的细纹灰图 × 原来的颜色（glTF 里是 baseColorTexture + baseColorFactor，不增加很多体积）。"""
import math
import os

import bpy
import numpy as np

import FTN_tex as T

_CACHE = {}
ROUGH_MEAN = 0.85
SIZES = dict(fabric=256, stone=512, wood=512, leaf=256, grain=256, paint=256, metal=256, cast=256, pore=256, sand=512, scale=512)
STRENGTH = dict(fabric=2.0, stone=2.2, wood=1.8, leaf=1.4, grain=2.6, paint=0.8, metal=0.6, cast=3.0, pore=3.0, sand=2.4, scale=2.6)


def _save(root, name, rgb, noncolor):
    """rgb：h×w×3（第 0 行是图的上边）→ JPEG 落盘再打包。"""
    img = bpy.data.images.get(name)
    if img:
        return img
    d = os.path.join(root, "assets", "r5", "FTN", "tex")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + ".jpg")
    h, w = rgb.shape[:2]
    tmp = bpy.data.images.new("_tmp_" + name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(rgb[::-1], 0, 1)
    if noncolor:
        tmp.colorspace_settings.name = "Non-Color"
    tmp.pixels.foreach_set(rgba.ravel())
    tmp.file_format = "JPEG"
    tmp.filepath_raw = path
    tmp.save()
    bpy.data.images.remove(tmp)
    img = bpy.data.images.load(path)
    img.name = name
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.pack()
    return img


def _height_gray(kind, s):
    f = lambda fr, seed, o=5: T.fbm(s, s, fr, seed, o)
    v = lambda fx, fy, seed: T.vnoise(s, s, fx, fy, seed)
    if kind == "stone":
        h = 0.55 * f(5, 1, 6) + 0.45 * f(40, 2, 3)
        pits = np.clip((v(90, 90, 3) - 0.72) * 4, 0, 1)
        vein = np.exp(-np.abs(f(3, 5, 6) - 0.5) * 55) * 0.1
        g = 0.95 + 0.22 * (f(3, 4) - 0.5) + 0.06 * (h - 0.5) - 0.16 * pits - vein
        return h - 0.35 * pits, g
    if kind == "wood":
        n = 0.55 * v(3, 48, 11) + 0.3 * v(7, 128, 12) + 0.15 * f(12, 13)
        return n, 0.93 + 0.42 * (n - 0.5)
    if kind == "fabric":
        x = np.arange(s)[None, :] * np.ones((s, 1))
        y = np.arange(s)[:, None] * np.ones((1, s))
        w_ = 0.5 * (np.sin(x / s * 2 * np.pi * 64) * np.sin(y / s * 2 * np.pi * 64)) + 0.3 * v(90, 90, 93)
        return w_, 0.95 + 0.1 * (w_ - 0.15)
    if kind == "leaf":
        n = 0.6 * v(36, 5, 21) + 0.4 * f(10, 22)
        return n, 0.94 + 0.3 * (n - 0.5)
    if kind == "grain":
        n = 0.6 * v(100, 100, 31) + 0.4 * f(8, 32)
        return n, 0.93 + 0.34 * (n - 0.5)
    if kind == "sand":
        y = np.linspace(0, 1, s, endpoint=False)[:, None] * np.ones((1, s))
        rip = np.sin(2 * np.pi * (y * 7 + 1.4 * f(3, 41, 4)))
        sp = v(128, 128, 42)
        return 0.5 * rip + 0.35 * sp, 0.93 + 0.07 * rip + 0.14 * (sp - 0.5)
    if kind == "paint":
        n = 0.5 * f(16, 51) + 0.5 * f(64, 52, 2)
        return n, 0.96 + 0.14 * (n - 0.5)
    if kind == "metal":
        n = 0.7 * v(4, 128, 61) + 0.3 * f(20, 62)
        return n, 0.95 + 0.14 * (n - 0.5)
    if kind == "cast":
        n = 0.55 * f(20, 71) + 0.45 * v(80, 80, 72)
        return n, 0.93 + 0.26 * (n - 0.5)
    if kind == "pore":
        dots = np.clip((v(36, 36, 81) - 0.58) * 4, 0, 1)
        n = f(10, 82)
        return 0.3 * n - dots, 0.97 - 0.22 * dots + 0.14 * (n - 0.5)
    # scale：一排排错开的鱼鳞
    nx, ny = 26, 40
    u = np.arange(s)[None, :] / s * nx * np.ones((s, 1))
    w = np.arange(s)[:, None] / s * ny * np.ones((1, s))
    row = np.floor(w)
    fu = np.mod(u + 0.5 * np.mod(row, 2), 1.0) - 0.5
    fv = np.mod(w, 1.0)
    dist = np.sqrt((fu * 1.7) ** 2 + (fv * 0.9) ** 2)
    h = 1 - np.clip(dist, 0, 1)
    return h, 0.95 + 0.2 * (h - 0.4)


def maps(F, kind):
    """(颜色细纹图, 法线图, 粗糙度图, 颜色图线性均值)。"""
    if kind in _CACHE:
        k = _CACHE[kind]
        if k[0].name in bpy.data.images:
            return (bpy.data.images[k[0].name], bpy.data.images[k[1].name], bpy.data.images[k[2].name], k[3])
    s = SIZES[kind]
    h, g = _height_gray(kind, s)
    g = np.clip(g, 0.45, 1.0).astype(np.float32)
    col = _save(F.ROOT, "FTN_纹_%s_色" % kind, np.repeat(g[..., None], 3, axis=2), False)
    h = (h - h.min()) / max(float(h.max() - h.min()), 1e-6)
    k = STRENGTH[kind] * s / 512.0
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dr = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    n = np.stack((-dx * k * 6, dr * k * 6, np.ones_like(h)), axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    nrm = _save(F.ROOT, "FTN_纹_%s_法" % kind, (n * 0.5 + 0.5).astype(np.float32), True)
    r = np.clip(ROUGH_MEAN + 0.3 * (T.fbm(s, s, 7, 97, 5) - 0.5) - 0.12 * (h - 0.5), 0.4, 1.0).astype(np.float32)
    orm = np.ones((s, s, 3), np.float32)
    orm[..., 1] = r
    rgh = _save(F.ROOT, "FTN_纹_%s_糙" % kind, orm, True)
    mean = float(np.mean(((g + 0.055) / 1.055) ** 2.4))
    _CACHE[kind] = (col, nrm, rgh, mean)
    return col, nrm, rgh, mean


def kind_of(name):
    n = name.lower()
    has = lambda *ks: any(k.lower() in n for k in ks)
    if has("金箔"):
        return "cast"
    if has("帆布", "毛巾"):
        return "fabric"
    if has("藤干", "伞骨木", "小桌木"):
        return "wood"
    if has("鸭", "橙汁", "吸管", "镜"):
        return "paint"
    if has("鱼身"):
        return "scale"
    if has("剑叶", "菖蒲叶", "棕榈叶", "苔叶", "睡莲叶", "leaves", "leaf", "水草", "plant", "藤", "shade", "fern",
           "3f6e2c", "7db53c", "2f5a22", "4e6b33"):
        return "leaf"
    if has("鸢尾", "睡莲瓣", "花心", "flower", "petal", "灯笼纸"):
        return "paint"
    if has("珊瑚", "气泡"):
        return "pore"
    if has("干", "蒲棒", "wood", "木", "bark", "stand", "5a3b28", "a3271b", "root"):
        return "wood"
    if has("金", "钢", "黄铜", "channel", "槽", "screw", "b8bcc0", "2c3034", "8c6a3c"):
        return "metal"
    if has("沙", "sand"):
        return "sand"
    if has("土", "泥", "苔地", "7fa08a", "5e8c7a", "3f6f66"):
        return "grain"
    if has("石", "大理", "stone", "马赛克", "瓦", "55625c", "27484c", "5f9a97", "d8cdb4", "ece8df", "f1eee8", "efe7d8",
           "d9cdb8", "material"):
        return "stone"
    return "paint"


def _tex_linked(bs, key):
    st, seen = [l.from_node for l in bs.inputs[key].links], set()
    while st:
        n = st.pop()
        if n in seen:
            continue
        seen.add(n)
        if n.type == "TEX_IMAGE" and n.image:
            return True
        for i in n.inputs:
            st.extend(l.from_node for l in i.links)
    return False


def _unlink(nt, sock):
    for l in list(sock.links):
        nt.links.remove(l)


def _node(nt, image):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = image
    return t


def texture_material(F, m, kind=None):
    if not m.use_nodes:
        return
    nt = m.node_tree
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bs:
        return
    col, nrm, rgh, mean = maps(F, kind or kind_of(m.name))
    if not _tex_linked(bs, "Base Color"):
        base = list(bs.inputs["Base Color"].default_value)[:3]
        _unlink(nt, bs.inputs["Base Color"])
        t = _node(nt, col)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        ins = {s.identifier: s for s in mix.inputs}
        ins["Factor_Float"].default_value = 1.0
        nt.links.new(t.outputs["Color"], ins["A_Color"])
        ins["B_Color"].default_value = (*[min(1.0, c / mean) for c in base], 1.0)
        nt.links.new(next(o for o in mix.outputs if o.identifier == "Result_Color"), bs.inputs["Base Color"])
    if not _tex_linked(bs, "Normal"):
        _unlink(nt, bs.inputs["Normal"])
        t = _node(nt, nrm)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.1 if m.name.startswith("漆_A3271B") else 0.8
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    if not _tex_linked(bs, "Roughness"):
        rough = float(bs.inputs["Roughness"].default_value)
        _unlink(nt, bs.inputs["Roughness"])
        t = _node(nt, rgh)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sep.inputs["Color"])
        mu = nt.nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        nt.links.new(sep.outputs["Green"], mu.inputs[0])
        mu.inputs[1].default_value = min(1.0, rough / ROUGH_MEAN)
        nt.links.new(mu.outputs["Value"], bs.inputs["Roughness"])


WATER = dict(pool=("FTN_水面_泳池", (0.45, 0.82, 0.93)), aquarium=("FTN_水面_鱼缸", (0.58, 0.86, 0.96)),
             touch_pond=("FTN_水面_触摸池", (0.62, 0.9, 0.86)), koi_pond=("FTN_水面_锦鲤池", (0.5, 0.82, 0.66)),
             fountain=("FTN_水面_喷泉", (0.55, 0.86, 0.85)))


def water_surfaces(F, objs):
    """水面单独成料（名字带「水面」），透得见底、带蓝绿色。"""
    for o in objs:
        if o.type != "MESH" or not o.get("x_water_kind"):
            continue
        k = o.get("x_water_kind")
        name, color = WATER.get(k, WATER["fountain"])
        m = bpy.data.materials.get(name)
        if not m:
            src = o.data.materials[0]
            m = src.copy()
            m.name = name
            bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            _unlink(m.node_tree, bs.inputs["Base Color"])
            bs.inputs["Base Color"].default_value = (*color, 1.0)
            bs.inputs["Roughness"].default_value = 0.03
            m["web_role"] = "water"
        o.data.materials.clear()
        o.data.materials.append(m)
        for p in o.data.polygons:
            p.material_index = 0


def _skip(m, users):
    if "安全格栅" in m.name or "水面" in m.name or m.get("web_role") in ("water", "glass"):
        return True
    if any(u.get("role") == "glass" or u.get("web_role") in ("water", "glass") for u in users):
        return True
    if m.use_nodes:
        bs = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bs and bs.inputs["Transmission Weight"].default_value > 0.5:
            return True
    return False


def _jpegify(F, mats):
    """脚本里生成的不带透明的大图转 JPEG，省体积。"""
    done = {}
    for m in mats:
        for nd in m.node_tree.nodes if m.use_nodes else ():
            if nd.type != "TEX_IMAGE" or not nd.image:
                continue
            img = nd.image
            if not img.name.startswith("FTN_") or img.name.startswith("FTN_纹_") or img.file_format == "JPEG":
                continue
            if max(img.size) < 256:
                continue
            if img.name not in done:
                w, h = img.size
                px = np.empty(w * h * 4, np.float32)
                img.pixels.foreach_get(px)
                px = px.reshape(h, w, 4)
                if float(px[..., 3].min()) < 0.98:
                    done[img.name] = img
                else:
                    done[img.name] = _save(F.ROOT, "%s_j" % img.name, px[::-1, :, :3].copy(),
                                           img.colorspace_settings.name == "Non-Color")
            nd.image = done[img.name]


def apply(F, coll):
    objs = [o for o in coll.all_objects if o.type == "MESH"]
    water_surfaces(F, objs)
    users = {}
    for o in objs:
        if not o.data.uv_layers:
            F.kit.uv_world_box(o)
        for sl in o.material_slots:
            if sl.material:
                users.setdefault(sl.material, []).append(o)
    n = 0
    for m, us in users.items():
        if not _skip(m, us):
            texture_material(F, m)
            n += 1
    _jpegify(F, list(users))
    F.kit.log("贴图：%d 个料补齐三图" % n)


def slim_mobile(F, coll, size=256):
    """手机档：去掉法线、粗糙度图，颜色图缩到 size。"""
    done = set()
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        for sl in o.material_slots:
            m = sl.material
            if not m or m.name in done or not m.use_nodes:
                continue
            done.add(m.name)
            nt = m.node_tree
            bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not bs:
                continue
            if bs.inputs["Roughness"].links:
                nd = bs.inputs["Roughness"].links[0].from_node
                val = nd.inputs[1].default_value * ROUGH_MEAN if nd.type == "MATH" else 0.6
                _unlink(nt, bs.inputs["Roughness"])
                bs.inputs["Roughness"].default_value = val
            if _tex_linked(bs, "Normal"):
                _unlink(nt, bs.inputs["Normal"])
            for nd in nt.nodes:
                if nd.type == "TEX_IMAGE" and nd.image and max(nd.image.size) > size and \
                        any(out.links for out in nd.outputs):
                    w, h = nd.image.size
                    k = size / max(w, h)
                    nd.image.scale(max(8, int(w * k)), max(8, int(h * k)))
                    nd.image.pack()

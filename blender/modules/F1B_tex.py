# -*- coding: utf-8 -*-
"""F1B_tex.py —— 网页版料子带纹理（计划 2.7 甲）。
几套共用细纹（皮面带缝线、布纹、漆墙颗粒、木纹、绳股、石、土），每套一张近白颜色图 + 法线 + 粗糙度；
原料子的底色当乘数（导出成 baseColorFactor × 贴图），UV 按米平铺。已带颜色图的料只补法线和粗糙度。"""
import math
import re

import bpy
import numpy as np

import kit
import F1B_kit as K

SKIP = re.compile(r"玻璃|水_|_水$|灯面|灯带|补光|星空|窗光|小灯|小鱼|鱼眼|叶卡|水草|蝴蝶|小花|天窗|水景|LIB_|F1B_海洋球_")
RULES = [
    ("leather", r"软包|软垫|垫_|跑道|橡胶|海绵|拼缝|地垫|软石块|软块|滑梯|球_|海洋球|猫垫"),
    ("rope", r"绳|剑麻|麻|藤编|稻草"),
    ("fabric", r"丝绒|地毯|帘|布|灯罩|旗|云|玩偶|气球|亚麻|毛"),
    ("wood", r"橡木|胡桃|桦|木|栈道|软木|秆|藤茎"),
    ("stone", r"石|砖|瓷|陶|岩"),
    ("soil", r"苔|草|土|泥|树"),
    ("paint", r""),
]
TILE = dict(leather=0.5, fabric=0.22, paint=0.8, wood=0.6, rope=0.07, stone=0.5, soil=0.35, paper=0.45)
NSTR = dict(leather=0.8, fabric=0.9, paint=0.35, wood=0.5, rope=1.0, stone=0.8, soil=1.0, paper=0.3)
_cache = {}


def _normal(name, h, s):
    dx = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    dv = np.roll(h, 1, 0) - np.roll(h, -1, 0)
    n = np.stack([-dx * s, -dv * s, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return K.save_img(name, n * 0.5 + 0.5, "PNG")


def maps(kind):
    """返回 (颜色图, 法线图, 粗糙度图, 颜色图线性均值)。"""
    if kind in _cache:
        return _cache[kind]
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    seed = sum(map(ord, kind))
    big, mid, fine = K.fbm(S, S, 130, seed), K.fbm(S, S, 28, seed + 3), K.fbm(S, S, 5, seed + 7)
    rough = 0.9 + 0.18 * (mid - 0.5)
    if kind == "leather":
        alb = 0.94 + 0.12 * (big - 0.5) + 0.05 * (fine - 0.5)
        h = fine * 0.55 + mid * 0.35
        for coord, along in ((xx, yy), (yy, xx)):
            d = np.minimum(coord, S - coord)                      # 离拼缝的像素距离
            h -= np.clip(1 - d / 9.0, 0, 1) * 1.6                 # 缝凹下去
            alb -= np.clip(1 - d / 5.0, 0, 1) * 0.22
            alb -= np.clip(1 - (d - 5) / 22.0, 0, 1) * np.clip(mid * 1.6 - 0.4, 0, 1) * 0.12   # 缝边积灰
            st = (np.abs(d - 17) < 2.2) & ((along // 10) % 2 == 0)
            alb = np.where(st, alb * 0.74, alb)
            h = np.where(st, h - 0.5, h)
        rr = np.random.default_rng(seed)
        for _ in range(70):                                       # 蹭痕
            x0, y0, a, ln = rr.uniform(0, S), rr.uniform(0, S), rr.uniform(0, 6.28), rr.uniform(10, 46)
            ex, ey = math.cos(a), math.sin(a)
            t = np.clip((xx - x0) * ex + (yy - y0) * ey, 0, ln)
            dist = np.hypot(xx - x0 - t * ex, yy - y0 - t * ey)
            m = np.clip(1.6 - dist, 0, 1) * rr.uniform(0.05, 0.13)
            alb = alb - m
            rough = rough - m * 0.8
        s = 1.5
    elif kind == "fabric":
        n = 44
        u, v = xx / S * n, yy / S * n
        over = ((np.floor(u) + np.floor(v)) % 2)
        wu = np.sin(np.pi * (u % 1.0)) ** 0.6
        wv = np.sin(np.pi * (v % 1.0)) ** 0.6
        h = np.where(over > 0, wu, wv)
        slub_u = K.vnoise(S, 2, S / n, seed + 11)[:, :1] * np.ones((1, S), np.float32)
        slub_v = K.vnoise(2, S, S / n, seed + 12)[:1, :] * np.ones((S, 1), np.float32)
        alb = 0.86 + 0.14 * h + 0.14 * (slub_u - 0.5) + 0.12 * (slub_v - 0.5) + 0.07 * (big - 0.5)
        h = h + 0.5 * slub_u
        s = 1.6
    elif kind == "wood":
        w = K.fbm(S, S, 170, seed + 4)
        g = np.sin((yy / S * 17 + w * 3.2) * 2 * math.pi)
        g2 = K.vnoise(S, 34, 1.0, seed + 5)
        g2 = np.repeat(g2, S // 34 + 1, axis=1)[:, :S]
        alb = 0.93 + 0.07 * g + 0.16 * (g2 - 0.5) + 0.09 * (big - 0.5)
        h = g * 0.25 + g2 * 0.5
        rough = 0.9 + 0.2 * (g2 - 0.5)
        s = 0.9
    elif kind == "rope":
        t = np.sin(((xx + yy) / S * 8) * 2 * math.pi)
        f = np.sin(((xx - yy) / S * 40) * 2 * math.pi)
        h = np.abs(t) ** 0.5 + 0.15 * f
        alb = 0.8 + 0.22 * np.abs(t) ** 0.5 + 0.1 * (fine - 0.5)
        s = 2.2
    elif kind == "stone":
        alb = 0.93 + 0.2 * (big - 0.5) + 0.14 * (fine - 0.5)
        h = mid * 0.7 + fine * 0.5
        s = 2.2
    elif kind == "soil":
        alb = 0.9 + 0.3 * (mid - 0.5) + 0.22 * (fine - 0.5)
        h = mid * 0.6 + fine * 0.8
        s = 2.8
    elif kind == "paper":
        alb = 0.95 + 0.05 * (fine - 0.5)
        h = fine * 0.5 + K.fbm(S, S, 2.5, seed + 9) * 0.6
        s = 0.9
    else:                                                          # paint
        alb = 0.95 + 0.08 * (big - 0.5) + 0.03 * (fine - 0.5)
        h = K.fbm(S, S, 9, seed + 2) * 0.7 + fine * 0.3
        s = 1.2
    alb = np.clip(alb, 0.45, 1.0)
    col = np.repeat(alb[..., None], 3, axis=2)
    lin = float((((col + 0.055) / 1.055) ** 2.4).mean())
    orm = np.zeros((S, S, 3), np.float32)
    orm[..., 0] = 1.0
    orm[..., 1] = np.clip(rough, 0.3, 1.0)
    _cache[kind] = (K.save_img("细纹_%s" % kind, col, "JPEG", 90), _normal("细纹_%s_法线" % kind, h, s),
                    K.save_img("细纹_%s_粗糙" % kind, orm, "JPEG", 90), lin)
    return _cache[kind]


def kind_of(name):
    for k, pat in RULES:
        if re.search(pat, name):
            return k
    return "paint"


def _bsdf(m):
    if not m or not m.node_tree:
        return None
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _has_tex(sock, seen=None):
    """这个插槽往上游能不能走到一张图。"""
    for lk in sock.links:
        nd = lk.from_node
        if nd.type == "TEX_IMAGE":
            return True
        for i in nd.inputs:
            if i.is_linked and _has_tex(i):
                return True
    return False


def _img_node(nt, path, mp_out, color):
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    if not color:
        tx.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mp_out, tx.inputs["Vector"])
    return tx


def _mapping(nt, scale):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _uv_density(me, slot):
    """每个 UV 单位合多少米。"""
    uvl = me.uv_layers.active
    if uvl is None:
        return 1.0
    aw = au = 0.0
    for p in me.polygons:
        if p.material_index != slot:
            continue
        aw += p.area
        pts = [uvl.data[li].uv for li in p.loop_indices]
        s = 0.0
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            s += a.x * b.y - b.x * a.y
        au += abs(s) / 2
    return math.sqrt(aw / au) if au > 1e-9 and aw > 0 else 1.0


def apply(coll):
    objs = [o for o in kit._objs(coll) if o.type == "MESH"]
    use = {}
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m and m not in use:
                use[m] = (o.data, i)
    flat, n_col, n_map = set(), 0, 0
    for m, (me, slot) in use.items():
        b = _bsdf(m)
        if b is None or SKIP.search(m.name):
            continue
        if b.inputs["Alpha"].is_linked or b.inputs["Alpha"].default_value < 0.99:
            continue
        if b.inputs["Transmission Weight"].default_value > 0.3:
            continue
        if b.inputs["Emission Strength"].default_value > 0.5 and not b.inputs["Emission Color"].is_linked:
            continue
        if b.inputs["Metallic"].default_value > 0.5 and not b.inputs["Metallic"].is_linked:
            continue
        nt = m.node_tree
        textured = _has_tex(b.inputs["Base Color"])
        kind = kind_of(m.name)
        if textured and re.search(r"壁画|画|纸|书|地垫图|天", m.name):
            kind = "paper"
        col, nor, orm, lin = maps(kind)
        tile = TILE[kind]
        if not textured:
            if b.inputs["Base Color"].is_linked:
                for lk in list(b.inputs["Base Color"].links):
                    nt.links.remove(lk)
            c = list(b.inputs["Base Color"].default_value)
            vec = _mapping(nt, 1.0 / tile)
            tx = _img_node(nt, col, vec, True)
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs["Factor"].default_value = 1.0
            mx.inputs[7].default_value = (min(1.0, c[0] / lin), min(1.0, c[1] / lin), min(1.0, c[2] / lin), 1.0)
            nt.links.new(tx.outputs["Color"], mx.inputs[6])
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
            flat.add(m)
            n_col += 1
            k = 1.0
        else:
            k = _uv_density(me, slot)
            vec = None
        need_n = not b.inputs["Normal"].is_linked
        need_r = not b.inputs["Roughness"].is_linked
        if need_n or need_r:
            if vec is None:
                vec = _mapping(nt, k / tile)
            if need_n:
                t = _img_node(nt, nor, vec, False)
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = NSTR[kind]
                nt.links.new(t.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
            if need_r:
                r0 = float(b.inputs["Roughness"].default_value)
                t = _img_node(nt, orm, vec, False)
                sp = nt.nodes.new("ShaderNodeSeparateColor")
                mu = nt.nodes.new("ShaderNodeMath")
                mu.operation = "MULTIPLY"
                mu.inputs[1].default_value = min(1.0, r0 / 0.9)
                nt.links.new(t.outputs["Color"], sp.inputs[0])
                nt.links.new(sp.outputs["Green"], mu.inputs[0])
                nt.links.new(mu.outputs[0], b.inputs["Roughness"])
            n_map += 1
    # 平涂料改成贴图料的网格：按米重新投 UV（同一网格的料全是这类，才能重投）
    done = set()
    n_uv = 0
    for o in objs:
        me = o.data
        if me in done:
            continue
        done.add(me)
        ms = [m for m in me.materials if m]
        if not ms or not any(m in flat for m in ms):
            continue
        if all(m in flat for m in ms) or not me.uv_layers:
            kit.uv_world_box(o, mode="box")
            n_uv += 1
    kit.log("纹理：%d 个料加颜色细纹，%d 个料补法线/粗糙度图，重投 UV %d 个网格" % (n_col, n_map, n_uv))
    return dict(color_added=n_col, maps_added=n_map)


def mobile_strip(coll):
    """手机档：去掉法线和粗糙度图，颜色图减半（最小 256）。"""
    mats = set()
    for o in kit._objs(coll):
        if o.type == "MESH":
            mats.update(m for m in o.data.materials if m)
    imgs = set()
    for m in mats:
        b = _bsdf(m)
        if b is None:
            continue
        nt = m.node_tree
        r0 = None
        if _has_tex(b.inputs["Roughness"]):
            r0 = 0.75
            for lk in b.inputs["Roughness"].links:
                if lk.from_node.type == "MATH":
                    r0 = min(1.0, lk.from_node.inputs[1].default_value * 0.9)
        for key in ("Normal", "Roughness", "Metallic"):
            if _has_tex(b.inputs[key]):
                for lk in list(b.inputs[key].links):
                    nt.links.remove(lk)
        if r0 is not None:
            b.inputs["Roughness"].default_value = r0
        for nd in nt.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and any(o_.links for o_ in nd.outputs):
                imgs.add(nd.image)
    n = 0
    for im in imgs:
        w, h = im.size
        if max(w, h) <= 256 or not w:
            continue
        f = max(0.5, 256.0 / max(w, h))
        im.scale(max(1, int(w * f)), max(1, int(h * f)))
        n += 1
    kit.log("手机版贴图：减半 %d 张，去掉法线和粗糙度图" % n)

# -*- coding: utf-8 -*-
"""
SITE_B.py —— 梦想城堡别墅 · 东侧停车场、车库、菜园（第 2 版，改动 排第 3 波）

范围：总图 modules[SITE_B].zones（x 42~130、y -112~30）。
内容：
  - 草地（和 SITE_A 同款草坪材质，边上 z=0 接 SITE_A）
  - 两条车道支路（米黄透水石材，接 SITE_A 主车道 x=42 边）、车库门前场地、停车场人行道
  - 停车场 16 位（2.5×5.3）：植草砖（草从砖格里长出来），车道和车轮压的地方换「磨损」植草砖；
    车位用小方石条分隔，不画白线；行间和南北绿带种遮阴橡树；停 6 辆真车
  - 车库（x 60~86、y -36~-14、檐口 3.0、屋脊 7.5）：米白石墙、光面石勒脚和墙角隅石、三跨陡板岩屋面（约 51°，
    parts.slate_roof），南坡铺深色太阳能瓦（和板岩齐平）；西立面 6 樘木制马车房门（开 3 樘，看得到里面的车和充电桩）
  - 设备房（回应 W26 夏天凉快冬天暖和）：地源热泵机组 2 台、缓冲水箱、生活热水箱、包保温层的管道、分集水器、
    配电柜、储能电池柜、新风机；南墙门开着、两扇窗
  - 工具间：工具挂墙板（耙、铁锹、锄头、修枝剪）、工作台、割草机、独轮车、孩子的自行车和滑板车；北墙门开着
  - 菜园和香草园（GZ_VEG x 44~64、y -2~28）：木框抬高菜床 12 个（生菜、卷心菜、竹竿架番茄、豆角架、南瓜、草莓），
    薰衣草、迷迭香、百里香，白框小玻璃温室、三格堆肥箱、雨水桶、独轮车、稻草人，碎石小路；
    后门、餐厅露台两条小路在本块范围里的一段（x 42~44）
  - 围墙：南墙东段 x 42~129（SITE_A 只建到 x=41.98）和东墙 y -111~30，照 SITE_A 同款
两套：
  SITE_B（导出网页）= 共用物体 + SITE_B_网页（减面车、远景树）
  SITE_B_高精（只进 .blend）= 全面数车、全面数树、近景草丛
跑法：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SITE_B.py" -- [--no-render]
检查图另跑 SITE_B_qa.py（只载本块 .blend）。
"""
import os
import sys
import math
import json
import time
import random

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402
import parts    # noqa: E402
import re       # noqa: E402
import importlib  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
car = importlib.import_module("SITE_B_车")       # 第 5 版：老爷车、小巴
libcar = importlib.import_module("SITE_B_库车")  # 素材库真车改装
parked = importlib.import_module("SITE_B_停车")  # 停着的车从高精版重新减面
tree = importlib.import_module("SITE_B_树")
drive = importlib.import_module("SITE_B_开车")  # 第 6 版：四辆能开的敞车
veg = importlib.import_module("SITE_B_菜")

CODE = "SITE_B"
OUT = os.path.join(ROOT, "blender", "out")
TEX = os.path.join(OUT, "SITE_B_tex")
TEX_A = os.path.join(OUT, "SITE_A_tex")       # 围墙铁艺、透景窗贴图和 SITE_A 共用同一张图（同款）
P = json.load(open(os.path.join(ROOT, "00-设计", "master_plan.json"), encoding="utf-8"))
OD = P["outdoor"]
WEB_TRI_BUDGET = 100000
MOB_TRI_BUDGET = 29000
RNG = random.Random(20261222)
ZONES = [z["polygon"] for z in plan.zones(CODE)]

# 车库
GX0, GX1, GY0, GY1 = 60.0, 86.0, -36.0, -14.0
EAVE = 3.0
RIDGE = 7.5
NPILE = 3
WP = (GY1 - GY0) / NPILE
PITCH = math.degrees(math.atan2(RIDGE - EAVE, WP / 2))
HALL_X = 70.0          # 车位大厅后墙（东边是设备房和工具间）
ROOM_Y = -25.0         # 设备房（南）和工具间（北）分界
COLL_HI = None
COLL_WEB = None


def log(s):
    print("[SITE_B] " + str(s), flush=True)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def in_zone(x, y, tol=0.0):
    return any(plan.point_in_polygon((x, y), z, tol) for z in ZONES)


# =========================================================================== 贴图（numpy 生成，3 套）
def save_png(arr, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def _blur(a, k=2):
    for _ in range(k):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5.0
    return a


def gen_paver(path, worn, size=512):
    """植草砖：1.2 m 一张（无缝）。混凝土格肋 0.2 m 一格、肋宽 0.05；格里是土和从格里长出来的草。
    worn=True：车轮常压处——草少、露土多、混凝土发暗有胎痕。"""
    rng = np.random.default_rng(11 if worn else 3)
    s = 1.2 / size
    X, Y = np.meshgrid((np.arange(size) + 0.5) * s, (np.arange(size) + 0.5) * s)
    gx = np.abs(((X + 0.1) % 0.2) - 0.1)
    gy = np.abs(((Y + 0.1) % 0.2) - 0.1)
    d_rib = np.minimum(0.1 - gx, 0.1 - gy)            # 离格边（肋中心线）的距离
    rib = d_rib < 0.026
    # 混凝土：浅灰 + 细颗粒 + 大块明暗
    n1 = _blur(rng.normal(0, 1, (size, size)).astype(np.float32), 1)
    n2 = _blur(rng.normal(0, 1, (size // 16, size // 16)).astype(np.float32), 2)
    n2 = np.kron(n2, np.ones((16, 16), np.float32))
    n2 = _blur(n2, 6)
    base = (0.56 if not worn else 0.47) + 0.035 * n1 + 0.05 * n2
    conc = np.stack([base * 1.0, base * 0.98, base * 0.93], -1)
    # 肋边倒角暗线
    edge = np.clip((d_rib - 0.022) / 0.006, 0, 1)
    conc *= (0.78 + 0.22 * (1 - edge))[..., None]
    # 土
    soil_n = _blur(rng.normal(0, 1, (size, size)).astype(np.float32), 1)
    soil = np.stack([0.20 + 0.04 * soil_n, 0.15 + 0.03 * soil_n, 0.10 + 0.02 * soil_n], -1)
    # 草：短竖条（草叶）随机撒，叶尖亮
    grass = soil.copy()
    cov = np.zeros((size, size), np.float32)
    nblades = 90000 if not worn else 22000
    xs = rng.integers(0, size, nblades)
    ys = rng.integers(0, size, nblades)
    L = rng.integers(4, 14, nblades)
    ang = rng.uniform(0, 2 * np.pi, nblades)
    hue = rng.uniform(0, 1, nblades)
    for t in range(0, 14):
        on = t < L
        px = (xs + np.round(np.cos(ang) * t).astype(int)) % size
        py = (ys + np.round(np.sin(ang) * t).astype(int)) % size
        f = t / 14.0
        r = 0.10 + 0.10 * f + 0.06 * hue
        g = 0.22 + 0.20 * f + 0.06 * hue
        b = 0.05 + 0.04 * f + 0.0 * hue
        grass[py[on], px[on]] = np.stack([r[on], g[on], b[on]], -1)
        cov[py[on], px[on]] = 1.0
    # 只在格里长（肋上少量越界草叶）
    cell_mask = (~rib).astype(np.float32)
    grow = np.clip(cell_mask + 0.15 * (d_rib > 0.018), 0, 1)
    if worn:
        # 磨损：一半的格几乎没草
        cid = (np.floor(X / 0.2) * 7 + np.floor(Y / 0.2) * 13) % 5
        grow *= np.where(cid < 2, 0.25, 0.8)
    m = cov * grow
    out = conc * rib[..., None] + soil * (~rib)[..., None]
    out = out * (1 - m[..., None]) + grass * m[..., None]
    if worn:
        # 胎痕（沿 Y 方向的两道深色）
        tr = np.exp(-((X % 0.6 - 0.3) / 0.12) ** 2) * 0.18
        out *= (1 - tr)[..., None]
    rgba = np.concatenate([np.clip(out, 0, 1), np.ones((size, size, 1), np.float32)], -1)
    return save_png(rgba, path)


def leaf_sprite():
    """取素材库 boxwood_ball 里的真叶片贴图（ash_color），缩成 128 px 精灵（预乘）。"""
    o = kit.place("boxwood_ball", (0, 0, -50))
    bpy.data.objects.remove(o, do_unlink=True)
    img = None
    for im in bpy.data.images:
        if im.name.startswith("ash_color"):
            img = im
    if img is None:
        raise RuntimeError("没找到叶片贴图 ash_color")
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    f = w // 128
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4]
    return pm.reshape(128, f, 128, f, 4).mean(axis=(1, 3))


LEAF_Q = {"番茄": (0.0, 0.0), "生菜": (0.5, 0.0), "卷心菜": (0.0, 0.5), "南瓜": (0.5, 0.5)}   # 叶片卡在图上的四格（u0, v0）


def gen_leaf_atlas(path, size=1024):
    """叶片卡图（带透明，四格）：番茄羽状复叶（锯齿小叶）、生菜皱边叶、卷心菜宽叶（白叶脉）、南瓜五裂掌状叶。
    底色是深绿叶丛（透明度 0），不带透明的材质按世界米铺时看着像叶丛面，一张图两用。"""
    rng = np.random.default_rng(31)
    h = size // 2
    out = np.zeros((size, size, 4), np.float32)
    nz = _blur(rng.normal(0, 1, (size, size)).astype(np.float32), 2)
    out[..., 0] = 0.05 + 0.02 * nz
    out[..., 1] = 0.10 + 0.03 * nz
    out[..., 2] = 0.035 + 0.01 * nz
    Y, X = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(h) + 0.5) / h, indexing="ij")
    x = X - 0.5                     # -0.5..0.5，叶柄在下（y=0）
    y = Y

    def ell(cx, cy, a, b, ang, serr=0.0, k=14):
        ca, sa = math.cos(ang), math.sin(ang)
        u = (x - cx) * ca + (y - cy) * sa
        v = -(x - cx) * sa + (y - cy) * ca
        th = np.arctan2(v / b, u / a)
        r = np.hypot(u / a, v / b)
        return r < 1.0 - serr * (0.5 + 0.5 * np.sin(k * th)), u / a
    # 番茄：中脉 + 三对侧小叶 + 顶小叶，锯齿
    m_t = np.abs(x) < 0.012 * (1.2 - y)
    m_t &= (y > 0.02) & (y < 0.9)
    for cy, s in ((0.28, 0.13), (0.48, 0.15), (0.66, 0.13)):
        for sg in (-1, 1):
            m, _ = ell(sg * 0.17, cy, 0.17, 0.08, sg * 0.45 + (0 if sg > 0 else math.pi), 0.12, 16)
            m_t |= m
    m, _ = ell(0.0, 0.82, 0.08, 0.15, 0.0, 0.1, 16)
    m_t |= m
    # 生菜：卵形宽叶，边缘大波皱
    th = np.arctan2(y - 0.45, x)
    rr = np.hypot(x / 0.42, (y - 0.47) / 0.45)
    wav = 0.08 * np.sin(np.hypot(x, y) * 60) + 0.05 * np.sin(th * 11)
    m_l = (rr < 1.0 + wav) & (y > 0.03)
    # 卷心菜：近圆宽叶
    rr2 = np.hypot(x / 0.46, (y - 0.5) / 0.46)
    m_c = (rr2 < 1.0 + 0.03 * np.sin(np.arctan2(y - 0.5, x) * 7)) & (y > 0.04)
    # 南瓜：五裂掌状
    th3 = np.arctan2(y - 0.42, x)
    r3 = np.hypot(x, y - 0.42)
    lobe = 0.44 * (0.62 + 0.38 * np.abs(np.cos(2.5 * (th3 - math.pi / 2))))
    m_p = (r3 < lobe * (1 - 0.04 * (0.5 + 0.5 * np.sin(th3 * 40)))) & (y > 0.02)
    m_p |= (np.abs(x) < 0.015) & (y < 0.42)
    cols = {"番茄": ((0.12, 0.30, 0.07), (0.20, 0.42, 0.10)), "生菜": ((0.30, 0.55, 0.12), (0.62, 0.80, 0.30)),
            "卷心菜": ((0.22, 0.38, 0.28), (0.50, 0.62, 0.50)), "南瓜": ((0.10, 0.27, 0.06), (0.22, 0.40, 0.12))}
    for nm, m in (("番茄", m_t), ("生菜", m_l), ("卷心菜", m_c), ("南瓜", m_p)):
        u0, v0 = LEAF_Q[nm]
        c0, c1 = np.array(cols[nm][0]), np.array(cols[nm][1])
        n = _blur(rng.normal(0, 1, (h, h)).astype(np.float32), 1)
        t = np.clip(0.5 + 0.25 * n + 0.3 * (np.abs(x) * 2 if nm == "生菜" else 0.0), 0, 1)
        rgb = c0[None, None, :] * (1 - t[..., None]) + c1[None, None, :] * t[..., None]
        vein = (np.abs(x) < 0.01) | ((np.abs(np.sin((y - np.abs(x) * 1.2) * 28)) < 0.06) & (nm in ("卷心菜", "南瓜")))
        rgb = np.where(vein[..., None], rgb * (1.5 if nm == "卷心菜" else 1.25), rgb)
        edge = _blur(m.astype(np.float32), 1)
        rgb *= (0.8 + 0.2 * edge)[..., None]
        blk = out[int(v0 * size):int(v0 * size) + h, int(u0 * size):int(u0 * size) + h]
        blk[..., :3] = np.where(m[..., None], np.clip(rgb, 0, 1), blk[..., :3])
        blk[..., 3] = m.astype(np.float32)
    return save_png(out, path)


def gen_leaves(path, sprite, size=512):
    """密实叶面（无缝，0.5 m 一张），真叶片精灵叠满；颜色偏中性绿，各种菜和香草按材质底色再调。"""
    rng = np.random.default_rng(21)
    out = np.zeros((size, size, 3), dtype=np.float32)
    out[:] = (0.05, 0.08, 0.035)
    sa = sprite[..., 3]
    srgb = sprite[..., :3]
    for n, bright in ((480, 0.5), (400, 0.75), (320, 1.0)):
        for _ in range(n):
            cx, cy = rng.uniform(0, size, 2)
            a = rng.uniform(0, 2 * math.pi)
            sc = rng.uniform(0.6, 1.0)
            half = int(64 * sc * 1.45) + 1
            jj, ii = np.mgrid[-half:half, -half:half]
            ca, sn = math.cos(a), math.sin(a)
            u = (ca * ii + sn * jj) / sc + 64
            v = (-sn * ii + ca * jj) / sc + 64
            ok = (u >= 0) & (u < 127) & (v >= 0) & (v < 127)
            ui = np.clip(u.astype(np.int32), 0, 127)
            vi = np.clip(v.astype(np.int32), 0, 127)
            al = sa[vi, ui] * ok
            col = srgb[vi, ui] / np.maximum(sa[vi, ui][..., None], 1e-3)
            col = col * bright * rng.uniform(0.85, 1.1)
            yy = (int(cy) + jj) % size
            xx = (int(cx) + ii) % size
            dst = out[yy, xx]
            out[yy, xx] = dst * (1 - al[..., None]) + col * al[..., None]
    rgba = np.concatenate([np.clip(out, 0, 1), np.ones((size, size, 1), np.float32)], axis=2)
    return save_png(rgba, path)


# =========================================================================== 材质
def _bsdf(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError("没有 BSDF：" + m.name)


def tex_mat(name, img_path, tile_m=None, cutoff=None, rough=0.8, metallic=0.0, spec=0.3, tint=None):
    """自建贴图材质：tile_m 按世界米铺；cutoff 透明裁切；tint=(r,g,b) 底色乘色（导出成 baseColorFactor）。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = _bsdf(m)
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(img_path, check_existing=True)
    tx.interpolation = "Linear"
    if tile_m:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / tile_m, 1.0 / tile_m, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    if tint is None:
        nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    else:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
        nt.links.new(tx.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = spec
    if cutoff is not None:
        lt = nt.nodes.new("ShaderNodeMath")
        lt.operation = "LESS_THAN"
        lt.inputs[1].default_value = cutoff
        sb = nt.nodes.new("ShaderNodeMath")
        sb.operation = "SUBTRACT"
        sb.inputs[0].default_value = 1.0
        nt.links.new(tx.outputs["Alpha"], lt.inputs[0])
        nt.links.new(lt.outputs[0], sb.inputs[1])
        nt.links.new(sb.outputs[0], b.inputs["Alpha"])
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
        m.use_backface_culling = False
    return m


def tinted(base, name, rgb):
    """共享材质的变体：原贴图不变，底色乘一个颜色。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = mat.get(base).copy()
    m.name = name
    nt = m.node_tree
    b = _bsdf(m)
    lk = b.inputs["Base Color"].links
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[7].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    if lk:
        src = lk[0].from_socket
        nt.links.remove(lk[0])
        nt.links.new(src, mix.inputs[6])
    else:
        mix.inputs[6].default_value = b.inputs["Base Color"].default_value
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


M = {}


def make_mats(sprite):
    lv = gen_leaf_atlas(os.path.join(TEX, "SITE_B_叶片卡.png"))
    old = os.path.join(TEX, "SITE_B_菜叶.png")
    if os.path.exists(old):
        os.replace(old, os.path.join(OUT, "_v1", "SITE_B", "SITE_B_菜叶.png"))     # 第一版的菜叶图挪进 _v1，不再用
    M["stem"] = mat.paint("#4E6B2A", 0.6, name="SITE_B_藤茎绿")
    M["tomato_g"] = mat.paint("#6E9A3A", 0.35, name="SITE_B_青番茄", coat=0.5)
    M["tomato_o"] = mat.paint("#E0662A", 0.35, name="SITE_B_半熟番茄", coat=0.5)
    leaf = {}
    for nm, rgb, tile in (("生菜", (0.85, 1.25, 0.55), 0.25), ("卷心菜", (0.75, 1.0, 0.9), 0.3),
                          ("番茄叶", (0.8, 1.0, 0.7), 0.35), ("豆叶", (0.9, 1.15, 0.6), 0.35),
                          ("南瓜叶", (0.75, 1.0, 0.65), 0.6), ("草莓叶", (0.7, 0.95, 0.6), 0.25),
                          ("迷迭香", (0.62, 0.78, 0.72), 0.2), ("百里香", (0.7, 0.85, 0.65), 0.15),
                          ("薰衣草叶", (0.75, 0.88, 0.8), 0.2)):
        leaf[nm] = tex_mat("SITE_B_" + nm, lv, tile_m=tile, rough=0.75, spec=0.3, tint=rgb)
    M["leaf"] = leaf
    M["fence"] = tex_mat("SITE_A_围墙铁艺", os.path.join(TEX_A, "SITE_A_围墙铁艺.png"), cutoff=0.5, rough=0.45,
                         metallic=0.6)
    M["window"] = tex_mat("SITE_A_透景窗铁艺", os.path.join(TEX_A, "SITE_A_透景窗铁艺.png"), cutoff=0.5, rough=0.45,
                          metallic=0.6)
    M["drive"] = tinted("石板铺地", "SITE_B_米黄透水石材", (1.0, 0.90, 0.74))
    M["beige"] = tinted("石板铺地", "SITE_B_米黄石板", (1.0, 0.93, 0.80))
    M["solar"] = mat.paint("#262D36", 0.28, name="SITE_B_太阳能瓦", metallic=0.1, coat=0.6)       # 接近板岩的深蓝灰
    M["solar_line"] = mat.paint("#3E4650", 0.45, name="SITE_B_太阳能瓦边框", metallic=0.4)
    M["lamp"] = mat.lamp(4.0, 2700)
    M["led_g"] = mat.lamp(3.0, 6500, name="SITE_B_指示灯绿", shade_hex="#3BE07A")
    M["insul"] = mat.paint("#2A2C2E", 0.85, name="SITE_B_保温棉黑")
    M["insul_al"] = mat.paint("#C9CDD2", 0.35, name="SITE_B_铝皮保温", metallic=0.85)
    M["red"] = mat.paint("#B3261E", 0.4, name="SITE_B_红阀")
    M["blue"] = mat.paint("#1E5BB3", 0.4, name="SITE_B_蓝阀")
    M["cab"] = mat.paint("#D9DCDF", 0.35, name="SITE_B_柜体灰白", metallic=0.3)
    M["cab_dark"] = mat.paint("#4A4F55", 0.4, name="SITE_B_柜体深灰", metallic=0.3)
    M["tomato"] = mat.paint("#D2321E", 0.35, name="SITE_B_番茄红", coat=0.6)
    M["strawberry"] = mat.paint("#C8141E", 0.35, name="SITE_B_草莓红", coat=0.5)
    M["pumpkin"] = mat.paint("#E07A1C", 0.5, name="SITE_B_南瓜橙")
    M["lav_flower"] = mat.paint("#7C5BB5", 0.7, name="SITE_B_薰衣草花")
    M["bamboo"] = mat.paint("#C9AE74", 0.6, name="SITE_B_竹竿")
    M["straw"] = mat.paint("#D6B866", 0.85, name="SITE_B_稻草")
    M["burlap"] = mat.paint("#B08A5A", 0.9, name="SITE_B_麻布")
    M["shirt"] = mat.paint("#B5462E", 0.85, name="SITE_B_格子衫红")
    M["jeans"] = mat.paint("#35507A", 0.85, name="SITE_B_牛仔蓝")
    M["rubber"] = mat.paint("#1B1B1C", 0.75, name="SITE_B_橡胶黑")
    M["green_paint"] = mat.paint("#2F5D3A", 0.45, name="SITE_B_墨绿漆", metallic=0.3)
    M["red_paint"] = mat.paint("#C0392B", 0.35, name="SITE_B_红漆", metallic=0.3)
    M["teal"] = mat.paint("#2BA3A0", 0.35, name="SITE_B_青色漆", metallic=0.2)
    M["compost"] = mat.paint("#3A2A1C", 0.95, name="SITE_B_堆肥")
    M["barrel"] = mat.paint("#3E5E3A", 0.5, name="SITE_B_雨水桶绿")
    M["door_wood"] = tinted("胡桃木_深", "SITE_B_车库门木", (1.05, 0.95, 0.85))


# =========================================================================== 网格小工具
def plate(poly_xy, z, name, m, coll=None, **tags):
    """单面水平薄板（贴在下面的面上，UV 按世界米）。"""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, y in poly_xy]
    f = bm.faces.new(vs)
    if f.normal.z < 0:
        f.normal_flip()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    mat.apply(o, m)
    kit.uv_world_box(o)
    kit.tag(o, **tags)
    return o


def vquad(p0, p1, z0, z1, name, m, u_per_m, coll=None, **tags):
    """竖直四边形薄板（铁艺贴图用），u = 沿长度/周期，v = 0..1。"""
    bm = bmesh.new()
    a = bm.verts.new((p0[0], p0[1], z0))
    b = bm.verts.new((p1[0], p1[1], z0))
    c = bm.verts.new((p1[0], p1[1], z1))
    d = bm.verts.new((p0[0], p0[1], z1))
    f = bm.faces.new((a, b, c, d))
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    uvl = bm.loops.layers.uv.new("UVMap")
    uv = {a: (0, 0), b: (L * u_per_m, 0), c: (L * u_per_m, 1), d: (0, 1)}
    for lp in f.loops:
        lp[uvl].uv = uv[lp.vert]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    kit.tag(o, **tags)
    return o


def floor(poly, top, th, m, name, coll=None, **tg):
    o = kit.polygon_floor(poly, top, th, None, name, coll)
    mat.apply(o, m)
    kit.uv_world_box(o)
    kit.tag(o, role="floor", collide=True, **tg)
    return o


def join(objs, name, coll=None, **tags):
    """把几个物体（各自变换、修改器烘进去）合成一个网格物体，材质按槽合并。返回新物体（原点在世界原点）。"""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    mats = []
    for o in objs:
        kit.apply_modifiers(o)
        me = o.data.copy()
        me.transform(o.matrix_world)
        idx = []
        for sl in o.data.materials:
            if sl not in mats:
                mats.append(sl)
            idx.append(mats.index(sl))
        if idx:
            for p in me.polygons:
                p.material_index = idx[min(p.material_index, len(idx) - 1)]
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(o, do_unlink=True)
    nm = bpy.data.meshes.new(name)
    bm.to_mesh(nm)
    bm.free()
    for m in mats:
        nm.materials.append(m)
    ob = bpy.data.objects.new(name, nm)
    kit._coll(coll).objects.link(ob)
    kit.tag(ob, **tags)
    return ob


def proto(objs, name, coll, **tags):
    """把一组零件合成「原型」：原点在 (0,0,0)、放在 z=-60 的地下（之后只做链接复制，原型最后删）。"""
    o = join(objs, name, coll, **tags)
    o.location = (0, 0, -60)
    PROTOS.append(o)
    return o


PROTOS = []


def put(src, loc, rot=0.0, name=None, scale=1.0, coll=None, **tags):
    o = kit.dup(src, loc, rot, scale if scale != 1.0 else None, name=name or src.name, coll=coll)
    if tags:
        kit.tag(o, **tags)
    return o


def mesh_bounds(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    return co.min(0), co.max(0)


def asset_mesh(asset_id):
    o = kit.place(asset_id, (0, 0, -60))
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    return me


def decimated_copy(me, ratio, name):
    tmp = bpy.data.objects.new("_tmp_dec", me)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    nm = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    nm.name = name
    bpy.data.objects.remove(tmp, do_unlink=True)
    return nm


def mesh_obj(name, me, loc, rot_deg=0.0, scale=1.0, coll=None, **tags):
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rot_deg))
    o.scale = (scale, scale, scale)
    kit.tag(o, **tags)
    return o


def import_parts(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    res = [(o.data, o.matrix_world.copy()) for o in new if o.type == "MESH"]
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    return res


def tris_of(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


# =========================================================================== 地面和铺装
def build_ground(coll):
    """草地：整块本块范围的平草地 z=0（和 SITE_A 在 x=42 处 z=0 接上），铺装、菜园都压在上面。"""
    bm = bmesh.new()
    xs = np.linspace(42.0, 130.0, 23)
    ys = np.linspace(-112.0, 30.0, 37)
    V = [[bm.verts.new((float(x), float(y), 0.0)) for x in xs] for y in ys]
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]))
    me = bpy.data.meshes.new("SITE_B_草地")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("SITE_B_草地", me)
    kit._coll(coll).objects.link(o)
    mat.apply(o, "草坪")
    kit.uv_world_box(o)
    kit.tag(o, role="floor", level="SITE", collide=True, label_zh="草坪")
    return o


def build_paving(coll):
    # 停车场支路（中心线 y=-61，宽 6）：x 42 接 SITE_A 主车道东边
    floor(rect(42.0, -64.0, 58.0, -58.0), 0.03, 0.08, M["drive"], "SITE_B_车道支路_停车场", coll,
          label_zh="车道支路（到停车场）")
    # 车库支路（中心线 y=-25，宽 6）+ 车库门前场地（x 52~60、y -36.5~-13.5，6 樘门都在前面）
    poly = [(42.0, -28.0), (50.0, -28.0), (52.0, -30.0), (52.0, -36.5), (60.0, -36.5), (60.0, -13.5),
            (52.0, -13.5), (52.0, -20.0), (50.0, -22.0), (42.0, -22.0)]
    floor(poly, 0.03, 0.08, M["drive"], "SITE_B_车道支路_车库", coll, label_zh="车道支路和车库门前场地")
    # 停车场人行道（总图 paths：y=-55 宽 2，x 42~58），进停车场后沿西边下到车道边
    # 第三版·人车分流：人行道从 x 42 进来后分两路——
    #   ① 往北沿 x 56.5~58.5 一直走到车库门前场地（y −36.5），不进车道；
    #   ② 沿北排车位车头外侧（y −52.5~−50.5，x 58.5~84）走，下车从车头走上人行道，不用绕到车后；
    #   ③ 南排的人走车道上的人行横道（x 58.6~60.6）过来，横道两头各一根护柱。
    floor(rect(42.0, -56.0, 58.5, -54.0), 0.036, 0.06, M["beige"], "SITE_B_停车场人行道", coll, label_zh="停车场人行道")
    floor(rect(56.5, -54.0, 58.5, -36.5), 0.036, 0.06, M["beige"], "SITE_B_人行道_去车库", coll, label_zh="人行道（接车库支路）")
    floor(rect(58.5, -52.5, 84.0, -50.5), 0.036, 0.06, M["beige"], "SITE_B_人行道_北排车头", coll, label_zh="人行道（北排车头外侧）")
    floor(rect(58.6, -58.0, 60.6, -52.5), 0.036, 0.06, M["beige"], "SITE_B_人行道_接横道", coll, label_zh="人行道（接人行横道）")
    # 后门、餐厅露台到菜园两条小路：本块范围内的一段（x 42~44）
    floor(rect(42.0, 17.75, 44.0, 19.75), 0.025, 0.06, "砾石路", "SITE_B_后门小路", coll, label_zh="后门到菜园小路")
    floor(rect(42.0, 4.75, 44.0, 7.75), 0.03, 0.06, M["beige"], "SITE_B_露台小路", coll, label_zh="餐厅露台到菜园石板路")
    # 车库到菜园：工具间北门出来的砾石小路
    floor([(80.4, -13.5), (81.6, -13.5), (81.6, -6.0), (64.0, 1.2), (64.0, -0.2), (80.4, -6.6)], 0.025, 0.06,
          "砾石路", "SITE_B_工具间小路", coll, label_zh="工具间到菜园小路")
    # 路缘石（车道支路两侧）
    curb = [(-0.06, 0.0), (0.06, 0.0), (0.06, 0.06), (0.045, 0.075), (-0.045, 0.075), (-0.06, 0.06)]
    for i, (a, b) in enumerate((((42.0, -64.06), (58.0, -64.06)), ((42.0, -57.94), (58.0, -57.94)),
                                ((42.0, -28.06), (50.0, -28.06)), ((42.0, -21.94), (50.0, -21.94)))):
        kit.sweep([(a[0], a[1], 0.0), (b[0], b[1], 0.0)], curb, mat="石灰岩_光面", name="SITE_B_路缘石_%d" % i, coll=coll)


# =========================================================================== 停车场
PK_ROWS = (("北", -58.0, -52.7), ("南", -69.3, -64.0))
PK_X = [61.0 + 2.5 * k for k in range(4)] + [73.5 + 2.5 * k for k in range(4)]   # 每排 8 位的西边线


# =========================================================================== 第 5 版：共用
TEXD5 = os.path.join(ROOT, "blender", "modules", "SITE_B_tex")
MOB = []          # (网页物体, 手机版网格)
R5 = {}


def r5_tex(name, color, tile=1.0, normal=None, rough_img=None, rough=0.8, metallic=0.0, blend=False):
    """按世界米铺的自建贴图材质；blend=True 时用贴图透明度做半透明贴花。"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = _bsdf(m)
    nt = m.node_tree

    def tx(fn, data=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TEXD5, fn), check_existing=True)
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        if tile != 1.0:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1.0 / tile, 1.0 / tile, 1.0)
            nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    c = tx(color)
    nt.links.new(c.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if normal:
        n = tx(normal, True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if rough_img:
        r = tx(rough_img, True)
        nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
    if blend:
        c.extension = "EXTEND"
        nt.links.new(c.outputs["Alpha"], b.inputs["Alpha"])
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    return m


def r5_mats():
    M["radish"] = mat.paint("#EFEBE0", 0.45, name="SITE_B_白萝卜", coat=0.3)
    M["radish_top"] = mat.paint("#B7C46A", 0.55, name="SITE_B_萝卜青头")
    for aid in libcar.WEB:
        libcar.WEB[aid] = {k: int(v * 0.36) for k, v in libcar.WEB[aid].items()}
    M["setts"] = r5_tex("SITE_B_停车石块", "SITE_B_石块_色.png", 2.0, "SITE_B_石块_法.png", "SITE_B_石块_糙.png")
    M["tyre"] = r5_tex("SITE_B_轮胎印", "SITE_B_轮胎印.png", rough=0.7, blend=True)
    M["line"] = r5_tex("SITE_B_车位线", "SITE_B_车位线.png", rough=0.75, blend=True)
    M["pv"] = r5_tex("SITE_B_光伏板面", "SITE_B_光伏.png", rough=0.12, metallic=0.2)
    M["paint_line"] = M["line"]
    R5["CM"] = car.materials(TEXD5)
    R5["T"] = veg.materials(TEXD5, mat)
    R5["TREE"] = (mat.get("树皮"), tree.leaf_material(TEXD5))


def r5_quad(pts, uvs, m, name, coll, **tags):
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], [list(range(len(pts)))])
    lay = me.uv_layers.new(name="UVMap")
    for k, c in enumerate(uvs):
        lay.data[k].uv = c
    me.materials.append(m)
    me.update()
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    if tags:
        kit.tag(o, **tags)
    return o


def r5_obj(name, me, loc, rot=0.0, scale=1.0, coll=None, **tags):
    o = mesh_obj(name, me, loc, rot, scale, coll)
    if tags:
        kit.tag(o, **tags)
    return o


# =========================================================================== 停车场
# (类型, 排, 车中线 x, 车漆, 中文名, 材质后缀)
CARS5 = [("car_white", "北", 69.75, (226, 228, 228), "正在充电的电动车", "白"),
         ("car_wagon", "北", 77.25, (178, 182, 188), "停着的车", "银"),
         ("car_sedan", "南", 69.75, (30, 44, 90), "停着的车", "深蓝"),
         ("car_wagon", "南", 79.75, (110, 26, 40), "停着的车", "酒红")]
# 能开的敞车（离入口最近的位子，车头朝车道）：(名, 排, 车中线 x, 中文名)
DRIVE = [("老爷车", "北", 62.25, "墨绿敞篷老爷车"), ("小巴士", "北", 67.25, "带顶棚的花园小巴士"),
         ("小电车红", "南", 62.25, "红色小电车"), ("小电车蓝", "南", 64.75, "蓝色小电车")]


def r5_drive(coll_web, coll_hi):
    cars = drive.build_all(ROOT)
    for name, row, cx, label in DRIVE:
        r = cars[name]
        lo, hi, _ = drive._bbox(r["body"]["web"])
        ys = [float(lo[1]), float(hi[1])] + [float(c.y + s * 0.34) for c in r["wheel_c"] for s in (-1, 1)]
        ymin, ymax = min(ys), max(ys)
        if row == "北":
            y, rot = -53.52 - ymax, 0.0          # 车头朝南（朝车道），车尾离排尾 0.8 米多
        else:
            y, rot = -68.47 + ymax, 180.0        # 车头朝北（朝车道）
        for o, me in drive.place(r, "SITE_B_车_" + name, label, (cx, y, 0.031), rot, coll_web, "web"):
            MOB.append((o, me))
        drive.place(r, "SITE_B_车_" + name, label, (cx, y, 0.031), rot, coll_hi, "hi", "_高精")
        log("  能开 %s %s x=%.2f 占 y %.2f~%.2f" % (row, name, cx, y + (ymin if rot == 0 else -ymax),
                                                  y + (ymax if rot == 0 else -ymin)))


def r5_car(kind, paint, tag):
    """返回 (高精网格, 网页网格, 手机网格, 车长)。"""
    out = []
    for res in ("hi", "web", "mob"):
        if kind.startswith("car_"):
            me = libcar.build(kind, res, kit, R5["CM"]["plate"], paint, tag)
        else:
            o = car.build(kind, res, R5["CM"], "SITE_B_%s_%s" % (kind, res))
            me = o.data if isinstance(o, bpy.types.Object) else o
        out.append(me)
    xs = [v.co.x for v in out[1].vertices]
    L = max(xs) - min(xs)
    if L > 4.5:          # 车位 5.3 m 深，前面要空出 0.8 m，车长收到 4.5 m 以内
        for me in set(out):
            me.transform(Matrix.Scale(4.5 / L, 4))
        xs = [v.co.x for v in out[1].vertices]
    log("车 %s：高精 %d、网页 %d、手机 %d 三角，长 %.2f" % (kind, tris_of(out[0]), tris_of(out[1]), tris_of(out[2]), max(xs) - min(xs)))
    return out[0], out[1], out[2], (max(xs), min(xs))


def r5_leaves(coll):
    """停车场石块上几片落叶：贴地的小薄片，多聚在树池和缘石边，几个样合成两个件（不进通道的净宽）。"""
    rng = random.Random(911)
    cell = veg.CELLS.index("落叶")
    col, row = cell % 4, cell // 4
    u0, v0 = col / 4.0, 1 - (row + 1) / 4.0
    uvs = [(u0, v0), (u0 + 0.25, v0), (u0 + 0.25, v0 + 0.25), (u0, v0 + 0.25)]
    spots = [(72.25, -55.35, 1.9, 9), (72.25, -66.65, 1.9, 9), (61.6, -52.95, 0.5, 4), (81.9, -52.95, 0.6, 4),
             (76.0, -69.05, 0.6, 4), (64.0, -59.2, 1.0, 3), (79.0, -62.9, 1.0, 3), (86.4, -63.0, 0.8, 3)]
    for k, (x, y, r, n) in enumerate(spots):
        pts, faces = [], []
        for i in range(n):
            a, d = rng.uniform(0, 6.283), r * rng.uniform(0.55, 1.0)
            cx, cy = x + d * math.cos(a), y + d * math.sin(a)
            yaw, h = rng.uniform(0, 6.283), rng.uniform(0.13, 0.2)
            c, sn = math.cos(yaw), math.sin(yaw)
            z = 0.056 if abs(cx - 72.25) < 1.1 and min(abs(cy + 55.35), abs(cy + 66.65)) < 1.8 else 0.036
            b = len(pts)
            pts += [(cx + h * (c * u - sn * v), cy + h * (sn * u + c * v), z + rng.uniform(0, 0.004))
                    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            faces.append([b, b + 1, b + 2, b + 3])
        me = bpy.data.meshes.new("SITE_B_落叶_%d" % k)
        me.from_pydata(pts, [], faces)
        lay = me.uv_layers.new(name="UVMap")
        for i in range(len(faces) * 4):
            lay.data[i].uv = uvs[i % 4]
        me.materials.append(R5["T"]["leaf"])
        me.update()
        o = bpy.data.objects.new("SITE_B_落叶", me)
        kit._coll(coll).objects.link(o)
        kit.tag(o, label_zh="几片落叶", float_ok=True, role="floor")


def build_parking(coll, coll_web, coll_hi):
    floor(rect(58.0, -64.0, 88.0, -58.0), 0.03, 0.08, M["setts"], "SITE_B_停车场车道", coll, label_zh="停车场车道（石块地面）")
    for nm, y0, y1 in PK_ROWS:
        for k, (xa, xb) in enumerate(((61.0, 71.0), (73.5, 83.5))):
            floor(rect(xa, y0, xb, y1), 0.03, 0.08, M["setts"], "SITE_B_车位_%s%d" % (nm, k), coll, label_zh="车位（石块地面）")
        for x in PK_X:
            for dx in (-0.78, 0.78):
                cx = x + 1.25 + dx + RNG.uniform(-0.05, 0.05)
                ya, yb = (y0 + 0.05, y0 + 4.3) if nm == "北" else (y1 - 4.3, y1 - 0.05)
                r5_quad([(cx - 0.14, ya, 0.0325), (cx + 0.14, ya, 0.0325), (cx + 0.14, yb, 0.0325), (cx - 0.14, yb, 0.0325)],
                        [(0, 0), (1, 0), (1, 1), (0, 1)], M["tyre"], "SITE_B_车轮压痕", coll, role="floor", label_zh="浅浅的轮胎印")
    # 车位线：磨旧的白漆
    line = r5_quad([(-0.07, -2.6, 0.034), (0.07, -2.6, 0.034), (0.07, 2.6, 0.034), (-0.07, 2.6, 0.034)],
                   [(0, 0), (1, 0), (1, 1), (0, 1)], M["line"], "SITE_B_分隔石条", coll)
    line.location = (0, 0, -60)
    PROTOS.append(line)
    for nm, y0, y1 in PK_ROWS:
        for x in [61.0 + 2.5 * k for k in range(5)] + [73.5 + 2.5 * k for k in range(5)]:
            put(line, (x, (y0 + y1) / 2, 0.0), 0, "SITE_B_分隔石条", label_zh="车位线（磨旧的白漆）", float_ok=True)
    # 排尾路缘石（挡轮）+ 树池
    curb = [(-0.08, 0.0), (0.08, 0.0), (0.08, 0.12), (0.06, 0.15), (-0.06, 0.15), (-0.08, 0.12)]
    for nm, y0, y1 in PK_ROWS:
        yb = y1 + 0.08 if nm == "北" else y0 - 0.08
        kit.sweep([(61.0, yb, 0.0), (83.5, yb, 0.0)], curb, mat="石灰岩_光面", name="SITE_B_停车场排尾缘石", coll=coll)
        pit = [(71.08, y0 + 0.08), (73.42, y0 + 0.08), (73.42, y1 - 0.08), (71.08, y1 - 0.08)]
        kit.sweep([(x, y, 0.0) for x, y in pit], curb, closed=True, mat="石灰岩_光面", name="SITE_B_树池缘石", coll=coll)
        floor(rect(71.16, y0 + 0.16, 73.34, y1 - 0.16), 0.05, 0.1, "树皮覆盖土", "SITE_B_树池", coll, label_zh="树池")
    # 遮阴树（第 5 版重做：树干分枝 + 一丛丛叶片，透光）
    trees = [(72.25, -55.35), (72.25, -66.65), (64.0, -49.3), (80.0, -49.3), (66.0, -72.8), (84.0, -72.8)]
    tv = {r: [tree.build(s, r, R5["TREE"]).data for s in (11, 23)] for r in ("hi", "web", "mob")}
    log("遮阴树：高精 %d、网页 %d、手机 %d 三角" % (tris_of(tv["hi"][0]), tris_of(tv["web"][0]), tris_of(tv["mob"][0])))
    for i, (x, y) in enumerate(trees):
        z = 0.05 if i < 2 else 0.0
        rot, sc = RNG.uniform(0, 360), RNG.uniform(0.9, 1.05)
        o = r5_obj("SITE_B_遮阴橡树远景", tv["web"][i % 2], (x, y, z), rot, sc, coll_web, label_zh="停车场遮阴橡树", float_ok=True)
        MOB.append((o, tv["mob"][i % 2]))
        r5_obj("SITE_B_遮阴橡树", tv["hi"][i % 2], (x, y, z), rot, sc, coll_hi, label_zh="停车场遮阴橡树", float_ok=True)
    # 车
    stopped = []
    for kind, row, cx, paint, label, tag in CARS5:
        hi, web, mob, (xf, xr) = r5_car(kind, paint, tag)
        y0, y1 = [(a, b) for n, a, b in PK_ROWS if n == row][0]
        if row == "北":
            y, yaw = -53.52 - xf, 90.0        # 车头朝北停，车头离路缘石（内面 y -52.70）0.82 m
        else:
            y, yaw = -68.47 + xf, -90.0       # 车头朝南停，车头离路缘石（内面 y -69.30）0.83 m
        yaw += RNG.uniform(-1.2, 1.2)
        o = r5_obj("SITE_B_停着的车", web, (cx, y, 0.031), yaw, 1.0, coll_web, label_zh=label, collide=True, asset=kind)
        stopped.append((o, hi, tag + parked.KIND_CN[kind]))
        r5_obj("SITE_B_停着的车", hi, (cx, y, 0.031), yaw, 1.0, coll_hi, label_zh=label, collide=True, asset=kind)
        log("  %s %s x=%.2f 车头 y=%.2f 车尾 y=%.2f" % (row, label, cx, y + (xf if row == "北" else -xf),
                                                      y + (xr if row == "北" else -xr)))
    r5_charger_post(coll)
    r5_drive(coll_web, coll_hi)
    # 停着的车两档：放在能开的车后面做，好直接用它们的轮胎、皮座等料
    for o, hi, key in stopped:
        o.data = parked.build(hi, 6500, drive, "SITE_B_停着的车_%s" % key, log)
        mob = parked.build(hi, 4500, drive, "SITE_B_停着的车_%s_手机" % key, log)
        parked.rename(o.data, "SITE_B_停着的车_%s" % key)
        parked.rename(mob, "SITE_B_停着的车_%s_手机" % key)
        MOB.append((o, mob))
    r5_leaves(coll)
    # 孩子的自行车停在电动车旁边的树池里
    bk = kid_bike()
    put(bk, (71.45, -53.55, 0.05), 90, "SITE_B_孩子自行车", label_zh="孩子的自行车（停在电动车旁）", collide=True)


def r5_charger_post(coll):
    """电动车旁的立式充电桩 + 拖到车上的充电线。"""
    x, y = 68.5, -52.83
    ps = [kit.beveled_box((0.22, 0.17, 1.15), (x, y, 0.03), None, M["cab"], "桩", anchor="bottom", width=0.03),
          kit.box((0.012, 0.11, 0.1), (x + 0.114, y, 0.92), None, "镜面", "屏"),
          kit.box((0.012, 0.13, 0.02), (x + 0.115, y, 1.06), None, M["led_g"], "灯"),
          kit.box((0.04, 0.07, 0.1), (x + 0.125, y, 0.72), None, M["rubber"], "枪座")]
    join(ps, "SITE_B_室外充电桩", coll, label_zh="室外充电桩（电动车正在充电）", collide=True)
    pts = [(68.64, y, 0.72), (68.72, -53.0, 0.3), (68.76, -53.25, 0.05), (68.6, -53.7, 0.047), (68.64, -54.15, 0.05),
           (68.74, -54.3, 0.45), (68.86, -54.25, 0.72)]
    cab = kit.sweep(pts, [(0.014 * math.cos(a), 0.014 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]],
                    mat=M["rubber"], name="SITE_B_充电线", coll=coll)
    kit.tag(cab, label_zh="充电线", float_ok=True)
    plug = kit.box((0.12, 0.07, 0.07), (68.89, -54.25, 0.73), None, M["cab_dark"], "SITE_B_充电枪", coll)
    kit.tag(plug, float_ok=True)


# =========================================================================== 车库屋面、老虎窗、工具墙
def r5_roof(coll):
    """三跨双坡：平整的石板瓦面（和城堡同一种瓦，远看不再闪条纹）+ 屋脊 + 老虎窗 + 南坡光伏板。"""
    sl_in = math.hypot(WP / 2, RIDGE - EAVE)
    ov = 0.35
    a = math.radians(PITCH)
    sl_out = sl_in + ov / math.cos(a)
    dz_ov = ov * math.tan(a)
    W = GX1 - GX0 + 0.7
    for k in range(NPILE):
        y0, y1 = GY0 + WP * k, GY0 + WP * (k + 1)
        loc, sl = ((GX0 - 0.35, y0 - ov, EAVE - dz_ov), sl_out) if k == 0 else ((GX0 - 0.35, y0, EAVE), sl_in)
        parts.slate_roof(W, sl, PITCH, "far", loc=loc, rot_deg=0, coll=coll, name="SITE_B_车库屋面_%d南" % k, label_zh="石板瓦屋面")
        loc, sl = ((GX1 + 0.35, y1 + ov, EAVE - dz_ov), sl_out) if k == NPILE - 1 else ((GX1 + 0.35, y1, EAVE), sl_in)
        parts.slate_roof(W, sl, PITCH, "far", loc=loc, rot_deg=180, coll=coll, name="SITE_B_车库屋面_%d北" % k, label_zh="石板瓦屋面")
        parts.roof_ridge(W, "near", loc=(GX0 - 0.35, (y0 + y1) / 2, RIDGE + 0.02), coll=coll, name="SITE_B_车库屋脊_%d" % k)
        if k:
            o = kit.box((W, 0.36, 0.08), (GX0 + (GX1 - GX0) / 2, y0, EAVE - 0.02), None, "漆金属_黑", "SITE_B_天沟", coll,
                        anchor="bottom")
            kit.tag(o, role="roof")
    # 老虎窗：南坡第一跨 3 个（停车场这边看得见），北坡第三跨 2 个（菜园这边看得见）
    d = 0.85
    for x in (66.0, 73.0, 80.0):
        parts.dormer(1.0, 1.15, 1.7, 48.0, "far", loc=(x, GY0 + d * math.cos(a), EAVE + d * math.sin(a)), rot_deg=0, coll=coll,
                     name="SITE_B_老虎窗", label_zh="老虎窗", float_ok=True)
    for x in (68.0, 78.0):
        parts.dormer(1.0, 1.15, 1.7, 48.0, "far", loc=(x, GY1 - d * math.cos(a), EAVE + d * math.sin(a)), rot_deg=180, coll=coll,
                     name="SITE_B_老虎窗", label_zh="老虎窗", float_ok=True)
    # 光伏板：第二、三跨南坡
    up = Vector((0, math.cos(a), math.sin(a)))
    nrm = Vector((0, -math.sin(a), math.cos(a)))
    verts, faces, fm, uvs = [], [], [], []

    def quad(o, u0, u1, w0, w1, lift, mi, uv):
        n = len(verts)
        verts.extend([o + Vector((u, 0, 0)) + up * w + nrm * lift for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))])
        faces.append([n, n + 1, n + 2, n + 3])
        fm.append(mi)
        uvs.extend(uv)
    npan = 0
    for k in (1, 2):
        org = Vector((0, GY0 + WP * k, EAVE))
        for r in range(2):
            w0 = 1.15 + r * 1.78
            for i in range(14):
                u0 = 64.2 + i * 1.16
                quad(org, u0, u0 + 1.12, w0, w0 + 1.72, 0.075, 1, [(0, 0), (1, 0), (1, 1), (0, 1)])
                quad(org, u0 + 0.035, u0 + 1.085, w0 + 0.035, w0 + 1.685, 0.082, 0, [(0, 0), (1, 0), (1, 1), (0, 1)])
                npan += 1
    me = bpy.data.meshes.new("SITE_B_太阳能瓦")
    me.from_pydata(verts, [], faces)
    me.materials.append(M["pv"])
    me.materials.append(M["solar_line"])
    lay = me.uv_layers.new(name="UVMap")
    for p, mi in zip(me.polygons, fm):
        p.material_index = mi
    for i, c in enumerate(uvs):
        lay.data[i].uv = c
    me.update()
    o = bpy.data.objects.new("SITE_B_太阳能瓦", me)
    kit._coll(coll).objects.link(o)
    area = npan * 1.12 * 1.72
    kit.tag(o, role="roof", label_zh="南坡光伏板（%d 块，约 %d m²）" % (npan, round(area)), float_ok=True)
    log("光伏板 %d 块 %.0f m²" % (npan, area))


def r5_tool_cabinet(coll):
    """车库后墙上的工具墙：上锁的玻璃门工具柜（开着的那扇大门正对着看得见）。"""
    x1 = HALL_X - 0.1
    y0, y1, z0, z1 = -25.55, -23.05, 0.95, 2.35
    ps = [kit.box((0.03, y1 - y0, z1 - z0), (x1 - 0.015, (y0 + y1) / 2, (z0 + z1) / 2), None, "白橡木", "背板")]
    for y in (y0, (y0 + y1) / 2, y1):
        ps.append(kit.box((0.16, 0.035, z1 - z0 + 0.035), (x1 - 0.1, y, (z0 + z1) / 2), None, "胡桃木_深", "立框"))
    for z in (z0, z1):
        ps.append(kit.box((0.16, y1 - y0 + 0.035, 0.035), (x1 - 0.1, (y0 + y1) / 2, z), None, "胡桃木_深", "横框"))
    xf = x1 - 0.06
    steel, handle = "不锈钢_拉丝", "樱桃木_亮漆"
    for k in range(5):                      # 长柄工具挂一排
        y = y0 + 0.25 + k * 0.21
        ps.append(kit.cylinder(0.016, 0.85, (xf, y, 1.15), None, "白橡木", "柄", segments=8))
        ps.append(kit.box((0.02, 0.13 - 0.02 * (k % 2), 0.16), (xf, y, 2.05), None, steel, "头"))
    for k in range(6):                      # 扳手、锤子、手锯
        y = (y0 + y1) / 2 + 0.2 + k * 0.17
        ps.append(kit.box((0.02, 0.035, 0.3 + 0.03 * (k % 3)), (xf, y, 1.85), None, steel, "扳手"))
        ps.append(kit.box((0.026, 0.045, 0.13), (xf, y, 1.6), None, handle, "把"))
    ps.append(kit.box((0.02, 0.6, 0.14), (xf, y1 - 0.45, 1.25), None, steel, "手锯"))
    ps.append(kit.box((0.03, 0.14, 0.16), (xf, y1 - 0.12, 1.25), None, handle, "锯把"))
    kit.tag(join(ps, "SITE_B_车库工具柜", coll, label_zh="工具墙（锁着的玻璃工具柜）", collide=True), float_ok=True)
    gl = [kit.box((0.008, (y1 - y0) / 2 - 0.05, z1 - z0 - 0.05), (x1 - 0.185, y0 + (y1 - y0) * f, (z0 + z1) / 2), None,
                  "玻璃_清", "玻璃") for f in (0.25, 0.75)]
    join(gl, "SITE_B_车库工具柜玻璃门", coll, role="glass", label_zh="工具柜玻璃门（锁着）")
    lk = kit.box((0.03, 0.05, 0.07), (x1 - 0.2, (y0 + y1) / 2, 1.55), None, "黄铜_拉丝", "SITE_B_车库工具柜锁", coll)
    kit.tag(lk, label_zh="工具柜的锁", float_ok=True)


# =========================================================================== 网页档贴图、贴图面积、保节点名
def _mat_images(m):
    return [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if m and m.node_tree else []


def r5_web_textures(coll, mobile=False):
    """导出前把贴图缩小（.blend 已存，高精不受影响）。地面墙瓦 1024、其余 512、车上小件 256；手机再减半并去掉法线和粗糙。"""
    used = {}
    for o in coll.all_objects:
        if o.type == "MESH":
            for sl in o.material_slots:
                if sl.material:
                    used[sl.material.name] = sl.material
    big = ("草坪", "砾石路", "白砖", "石灰岩_米白", "板岩瓦_蓝灰", "SITE_B_米黄", "SITE_B_停车石块", "泥土", "SITE_B_菜叶卡", "SITE_B_树叶",
           "石板铺地")
    cap = {}
    for name, m in used.items():
        if name.startswith("SITE_B_车玻璃") or name.startswith("SITE_B_车灯罩"):
            if not m.get("x_alpha"):
                car.to_web_glass(m, (0.035, 0.055, 0.075) if "玻璃" in name else (0.75, 0.8, 0.85), 0.34)
            continue
        if mobile:
            b = _bsdf(m)
            for key in ("Normal", "Roughness"):
                if key in b.inputs and b.inputs[key].links:
                    for lk in list(b.inputs[key].links):
                        m.node_tree.links.remove(lk)
                    if key == "Roughness":
                        b.inputs[key].default_value = 0.7
        size = 1024 if name.startswith(big) else 512
        if name.startswith("SITE_B_车牌") or (name.split(".")[0] in ("UCB_BOTTOM", "GEN4DR_INTERIOR", "w451_bottom", "tier_1t")):
            size = 256
        if mobile:
            size //= 2
        for n in _mat_images(m):
            cap[n.image.name] = max(cap.get(n.image.name, 0), size)
    nshrunk = 0
    for iname, size in cap.items():
        img = bpy.data.images[iname]
        w, h = img.size
        if max(w, h) > size:
            f = size / max(w, h)
            img.scale(max(4, int(w * f)), max(4, int(h * f)))
            img.pack()
            nshrunk += 1
    log("网页贴图缩小 %d 张（%s）" % (nshrunk, "手机" if mobile else "桌面"))
    return sorted(used)


def r5_textured_ratio(coll):
    """返回（贴了图的材质占比, 贴了图的表面积占比）；玻璃、水不算。"""
    area_t = area_all = 0.0
    mats = {}
    cache = {}
    for o in coll.all_objects:
        if o.type != "MESH" or not o.data.materials:
            continue
        key = o.data.name
        if key not in cache:
            acc = {}
            for p in o.data.polygons:
                m = o.data.materials[min(p.material_index, len(o.data.materials) - 1)]
                if m:
                    acc[m.name] = acc.get(m.name, 0.0) + p.area
            cache[key] = acc
        s = abs(o.matrix_world.determinant()) ** (2.0 / 3.0)
        for mname, a in cache[key].items():
            m = bpy.data.materials[mname]
            if "玻璃" in mname or "glass" in mname.lower() or "水_" in mname or m.get("x_alpha"):
                continue
            has = bool(_mat_images(m))
            mats[mname] = has
            area_all += a * s
            area_t += a * s if has else 0.0
    return (sum(mats.values()) / max(len(mats), 1), area_t / max(area_all, 1e-6))


OLD_DIR = os.path.join(ROOT, "blender", "存档", "r4-上线版", "out")


def r5_keep_names(coll, fname):
    """旧版带键的节点名一个不能丢：没了的（多半是被并成实例）找同名干的物体单独拷一份网格、改回原名。"""
    want = importlib.import_module("SITE_B_旧名").OLD[fname]
    objs = [o for o in coll.all_objects if o.type in ("MESH", "LIGHT", "EMPTY")]

    def stem(s):
        return re.sub(r"\.\d{3}$", "", s)
    pool = {}
    for o in objs:
        pool.setdefault(stem(o.name), []).append(o)
    taken, fixed, missing = set(), 0, []
    for name, ex in want.items():
        cur = bpy.data.objects.get(name)
        if cur is not None and cur.name in coll.all_objects and cur not in taken:
            o = cur
        else:
            cands = [c for c in pool.get(stem(name), []) if c not in taken and c.name not in want]
            if not cands:
                missing.append(name)
                continue
            o = cands[0]
            if cur is not None:
                cur.name = name + "_让"
            o.name = name
        taken.add(o)
        if o.type == "MESH" and o.data.users > 1:
            o.data = o.data.copy()
        for k, v in ex.items():
            if k not in o.keys():
                o[k] = v
        fixed += 1
    log("旧节点名 %d 个，对上 %d，缺 %d：%s" % (len(want), fixed, len(missing), "、".join(missing[:30])))
    return missing


def vmesh(kind, s, res):
    k = (kind, s, res)
    c = R5.setdefault("veg", {})
    if k not in c:
        c[k] = veg.build(kind, s, res, M, R5["T"]).data
    return c[k]


NVAR = {"tomato": 3, "strawberry": 3, "lettuce": 3, "lettuce_p": 2, "cabbage": 2, "carrot": 3, "pumpkin": 2, "sunflower": 4,
        "bean": 2, "marigold": 3, "lavender": 3, "tuft": 4}


def r5_plant(kind, x, y, z, name, rot=None, sc=1.0, mob_every=0, narrow=1.0, **tg):
    tg["float_ok"] = True
    """同一个位置放高精和网页两份；mob_every=n 时手机版每一株都在（mob_every 第 5 版起不再用）。"""
    v = 1 + RNG.randrange(NVAR.get(kind, 1))
    rot = RNG.uniform(0, 360) if rot is None else rot
    h = r5_obj(name, vmesh(kind, v, "hi"), (x, y, z), rot, sc, COLL_HI, **tg)
    o = r5_obj(name, vmesh(kind, v, "web"), (x, y, z), rot, sc, COLL_WEB, **tg)
    for q in (h, o):               # narrow：只把冠幅收窄，高矮不变（小路净宽 ≥0.90）
        q.scale = (sc * narrow, sc * narrow, sc)
    n = R5.setdefault("cnt", {})
    k = n.get(name, 0)
    n[name] = k + 1
    MOB.append((o, vmesh(kind, v, "mob")))
    return o


def build_safety(coll):
    """第三版·人车分流：车道上的人行横道、人行道边护柱、两条支路入口的减速带和限速 5 牌。"""
    white = mat.paint("#EDEDE6", 0.6, name="SITE_B_斑马线白")
    yellow = mat.paint("#E8B21A", 0.5, name="SITE_B_警示黄")
    red = mat.paint("#C4161C", 0.4, name="SITE_B_标牌红")
    # 人行横道：停车场车道上 x 58.6~60.6，7 道白条
    for k in range(7):
        y0 = -63.6 + 0.8 * k
        plate(rect(58.6, y0, 60.6, y0 + 0.4), 0.034, "SITE_B_人行横道", white, coll, role="floor", label_zh="人行横道")
    # 护柱：黑色钢柱 + 反光带 + 圆顶
    bol = proto([kit.lathe([(0.1, 0), (0.1, 0.82), (0.085, 0.89), (0, 0.92)], 36, (0, 0, 0), None, "漆金属_黑", "柱"),
                 kit.cylinder(0.103, 0.06, (0, 0, 0.66), None, yellow, "反光带", segments=36, cap=False)], "SITE_B_护柱", None)
    # 都立在人行道面上（面高 0.036）：横道口两根、人行道进车库场地口两根、北排车头外侧每条车位线一根
    spots = [(58.78, -57.75), (60.42, -57.75), (56.68, -36.75), (58.32, -36.75)]
    spots += [(x, -52.35) for x in [61.0 + 2.5 * k for k in range(5)] + [73.5 + 2.5 * k for k in range(5)]]
    for x, y in spots:
        put(bol, (x, y, 0.036), 0, "SITE_B_护柱", label_zh="护柱（挡车护人）", collide=True)
    # 减速带：黄黑相间橡胶，6 段，两条支路入口 x 44
    for nm, ya, yb in (("停车场", -63.9, -58.1), ("车库", -27.9, -22.1)):
        L = (yb - ya) / 6
        for k in range(6):
            o = kit.box((0.45, L - 0.01, 0.05), (44.25, ya + L * (k + 0.5), 0.03), None, yellow if k % 2 == 0 else M["rubber"],
                        "SITE_B_减速带", coll, anchor="bottom")
            kit.bevel(o, 0.02, 1)
            kit.tag(o, role="floor", label_zh="减速带（%s支路入口）" % nm)
    # 限速 5 牌：立杆 + 红圈白底 + 黑字「5」，牌面朝西（对着开进来的车）
    seg = []
    t, w, h = 0.035, 0.14, 0.26
    # 从西往东看，看的人左手是 +Y：「5」的上竖在 +Y、下竖在 −Y
    for (cy, cz, sy, sz) in ((0, h / 2, w, t), (w / 2, h / 4, t, h / 2), (0, 0, w, t), (-w / 2, -h / 4, t, h / 2), (0, -h / 2, w, t)):
        seg.append(kit.box((0.008, sy, sz), (-0.046, cy, 1.95 + cz), None, M["rubber"], "字"))
    sign = proto([kit.cylinder(0.03, 2.25, (0, 0, 0), None, "不锈钢_拉丝", "立杆", segments=8),
                  kit.cylinder(0.31, 0.015, (-0.02, 0, 1.95), (0, -90, 0), red, "红圈", segments=36),
                  kit.cylinder(0.25, 0.006, (-0.035, 0, 1.95), (0, -90, 0), white, "白底", segments=36)] + seg, "SITE_B_限速牌", None)
    for x, y in ((44.8, -57.55), (44.8, -21.55)):
        put(sign, (x, y, 0.0), 0, "SITE_B_限速牌", label_zh="限速 5 公里牌", collide=True)


# =========================================================================== 围墙（照 SITE_A 同款）
def build_wall(coll):
    iron_m, win_m = M["fence"], M["window"]
    pier = kit.box((0.6, 0.6, 2.55), (0, 0, -40), None, "白砖", "SITE_B_砖柱", coll, anchor="bottom")
    kit.bevel(pier, 0.006, 1)
    kit.apply_modifiers(pier)
    plinth = kit.box((0.68, 0.68, 0.3), (0, 0, -40), None, "石灰岩_光面", "SITE_B_砖柱础", coll, anchor="bottom")
    cap = kit.box((0.76, 0.76, 0.1), (0, 0, -40), None, "石灰岩_光面", "SITE_B_柱帽", coll, anchor="bottom")
    kit.bevel(cap, 0.012, 1)
    kit.apply_modifiers(cap)
    cap2 = kit.box((0.56, 0.56, 0.06), (0, 0, -40), None, "石灰岩_光面", "SITE_B_柱帽二", coll, anchor="bottom")
    lbase = kit.box((0.22, 0.22, 0.05), (0, 0, -40), None, "漆金属_黑", "SITE_B_柱灯座", coll, anchor="bottom")
    lglass = kit.box((0.16, 0.16, 0.24), (0, 0, -40), None, None, "SITE_B_柱灯罩", coll, anchor="bottom")
    mat.apply(lglass, M["lamp"])
    ltop = kit.lathe([(0, 0), (0.15, 0), (0.15, 0.015), (0, 0.13)], 4, (0, 0, -40), (0, 0, 45), "漆金属_黑",
                     "SITE_B_柱灯顶", coll)
    kit.tag(lglass, web_role="lamp", role="light")
    srcs = [pier, plinth, cap, cap2, lbase, lglass, ltop]
    npier = [0]

    def make_pier(x, y):
        kit.dup(plinth, (x, y, 0.0), name="SITE_B_砖柱础")
        o = kit.dup(pier, (x, y, 0.0), name="SITE_B_砖柱")
        kit.tag(o, collide=True)
        kit.dup(cap, (x, y, 2.55), name="SITE_B_柱帽")
        kit.dup(cap2, (x, y, 2.65), name="SITE_B_柱帽二")
        kit.dup(lbase, (x, y, 2.71), name="SITE_B_柱灯座")
        o = kit.dup(lglass, (x, y, 2.76), name="SITE_B_柱灯罩")
        kit.tag(o, float_ok=True)
        kit.dup(ltop, (x, y, 3.0), name="SITE_B_柱灯顶")
        npier[0] += 1

    nb = [0]

    def bay(p0, p1, window):
        a, b = Vector(p0), Vector(p1)
        L = (b - a).length
        if L < 0.05:
            return
        d = (b - a).normalized()
        ang = math.degrees(math.atan2(d.y, d.x))
        idx = nb[0]
        nb[0] += 1

        def seg(s0, s1, h, nm):
            c = a + d * ((s0 + s1) / 2)
            o = kit.box((s1 - s0, 0.36, h), (c.x, c.y, 0.0), ang, "白砖", nm, coll, anchor="bottom")
            kit.tag(o, role="wall", collide=True, label_zh="白砖围墙")
            cp = kit.box((s1 - s0, 0.44, 0.08), (c.x, c.y, h), ang, "石灰岩_光面", nm + "_压顶", coll, anchor="bottom")
            kit.tag(cp, role="wall")
        if window and L > 4.0:
            s0 = (L - 3.0) / 2
            seg(0, s0, 1.52, "SITE_B_围墙_%d_a" % idx)
            seg(s0 + 3.0, L, 1.52, "SITE_B_围墙_%d_b" % idx)
            seg(s0, s0 + 3.0, 0.40, "SITE_B_围墙_%d_窗台" % idx)
            vquad(tuple(a + d * s0), tuple(a + d * (s0 + 3.0)), 0.48, 2.4, "SITE_B_透景窗铁艺_%d" % idx, win_m, 1 / 3.0,
                  coll=coll, role="railing", float_ok=True, label_zh="铁艺透景窗", web_role="clip_skip")
            vquad(tuple(a), tuple(a + d * s0), 1.60, 2.4, "SITE_B_围墙铁艺_%d_a" % idx, iron_m, 1 / 1.2, coll=coll,
                  role="railing", float_ok=True)
            vquad(tuple(a + d * (s0 + 3.0)), tuple(b), 1.60, 2.4, "SITE_B_围墙铁艺_%d_b" % idx, iron_m, 1 / 1.2,
                  coll=coll, role="railing", float_ok=True)
        else:
            seg(0, L, 1.52, "SITE_B_围墙_%d" % idx)
            vquad(tuple(a), tuple(b), 1.60, 2.4, "SITE_B_围墙铁艺_%d" % idx, iron_m, 1 / 1.2, coll=coll,
                  role="railing", float_ok=True, label_zh="铸铁花饰压顶")

    # 南墙东段：接 SITE_A（它最后一根柱在 x=40.35，墙到 x=41.98，接缝处没有柱）。
    # 柱位接 SITE_A 的 4.35+6k 节奏：46.35 … 124.35，东南角柱 (129,-111)。跨号 j=(柱-4.35)/6，奇数跨开透景窗。
    xs = [4.35 + 6.0 * k for k in range(7, 21)]
    for x in xs:
        make_pier(x, -111.0)
    make_pier(129.0, -111.0)
    stops = [41.98] + [v for x in xs for v in (x - 0.3, x + 0.3)] + [128.7]
    for k in range(0, len(stops), 2):
        j = 6 + k // 2
        bay((stops[k], -111.0), (stops[k + 1], -111.0), window=(j % 2 == 1))
    # 东墙：角柱往北每 6 m 一柱（-105 … 27），墙到 y=30 接 SITE_C（它从 y=30 起墙、第一根柱在 y=33）
    ys = [-111.0 + 6.0 * k for k in range(1, 24)]
    for y in ys:
        make_pier(129.0, y)
    stops = [-110.7] + [v for y in ys for v in (y - 0.3, y + 0.3)] + [30.0]
    for k in range(0, len(stops), 2):
        bay((129.0, stops[k]), (129.0, stops[k + 1]), window=((k // 2) % 2 == 1))
    for s in srcs:
        bpy.data.objects.remove(s, do_unlink=True)
    log("围墙 %d 跨、砖柱 %d 根" % (nb[0], npier[0]))


# =========================================================================== 车库
def prism_yz(poly_yz, x0, x1, m, name, coll):
    """在 YZ 平面的多边形沿 X 拉伸（山墙三角）。"""
    o = kit.extrude_polygon([(y, z) for y, z in poly_yz], x0, x1, None, name, coll)
    me = o.data
    me.transform(Matrix.Translation(o.location))
    o.location = (0, 0, 0)
    for v in me.vertices:
        y, z, x = v.co.x, v.co.y, v.co.z
        v.co = (x, y, z)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    mat.apply(o, m)
    kit.uv_world_box(o)
    return o


def window_unit(w, h, name):
    """车库窗：白漆木框（外框 + 中梃 + 横档）+ 玻璃，原点 = 窗洞底边中点，窗面沿 +X，厚度方向 Y。"""
    parts_ = []
    f = 0.06
    parts_.append(kit.box((w, 0.07, f), (0, 0, f / 2), None, "漆_白_半光", "框"))
    parts_.append(kit.box((w, 0.07, f), (0, 0, h - f / 2), None, "漆_白_半光", "框"))
    parts_.append(kit.box((f, 0.07, h), (-w / 2 + f / 2, 0, h / 2), None, "漆_白_半光", "框"))
    parts_.append(kit.box((f, 0.07, h), (w / 2 - f / 2, 0, h / 2), None, "漆_白_半光", "框"))
    parts_.append(kit.box((0.04, 0.05, h), (0, 0, h / 2), None, "漆_白_半光", "中梃"))
    for z in (h / 3, 2 * h / 3):
        parts_.append(kit.box((w, 0.04, 0.035), (0, 0, z), None, "漆_白_半光", "横档"))
    parts_.append(kit.box((w - 0.08, 0.012, h - 0.08), (0, 0, h / 2), None, "玻璃_清", "玻璃"))
    for o in parts_:
        kit.bevel(o, 0.004, 1)
    return proto(parts_, name, None, role="window")


def mirror_y(o):
    """把原型网格沿局部 Y 镜像（门扇左右手），翻面保证法线朝外。"""
    me = o.data
    me.transform(Matrix.Scale(-1, 4, (0, 1, 0)))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    return o


def carriage_leaf(w, h, name):
    """马车房式车库门单扇：竖拼木板 + 外框 + Z 形斜撑 + 上部三格玻璃 + 黑铁合页和把手。原点 = 门轴底端，门扇沿 +X 伸出，
    外面 = -Y。"""
    t = 0.055
    ps = []
    ps.append(kit.box((w, t, h * 0.72), (w / 2, 0, h * 0.36), None, M["door_wood"], "板"))
    # 竖缝（细槽：深色细条，略凸出）
    for k in range(1, int(w / 0.14)):
        ps.append(kit.box((0.008, 0.004, h * 0.70), (k * 0.14, -t / 2 - 0.001, h * 0.36), None, "胡桃木_深", "缝"))
    fr = 0.11
    ps.append(kit.box((fr, 0.03, h), (fr / 2, -t / 2 - 0.012, h / 2), None, M["door_wood"], "边梃"))
    ps.append(kit.box((fr, 0.03, h), (w - fr / 2, -t / 2 - 0.012, h / 2), None, M["door_wood"], "边梃"))
    for z in (fr / 2, h * 0.72 - 0.02, h - fr / 2):
        ps.append(kit.box((w, 0.03, fr), (w / 2, -t / 2 - 0.012, z), None, M["door_wood"], "冒头"))
    # Z 形斜撑
    L = math.hypot(w - 2 * fr, h * 0.72 - 2 * fr)
    ang = math.degrees(math.atan2(h * 0.72 - 2 * fr, w - 2 * fr))
    br = kit.box((L, 0.03, 0.1), (w / 2, -t / 2 - 0.012, h * 0.36), (0, -ang, 0), M["door_wood"], "斜撑")
    ps.append(br)
    # 上部玻璃格
    gw = (w - 2 * fr) / 3
    for k in range(3):
        ps.append(kit.box((gw - 0.05, 0.012, h * 0.28 - fr - 0.03), (fr + gw * (k + 0.5), 0,
                                                                     h * 0.72 + (h * 0.28 - fr) / 2), None, "玻璃_清", "玻璃"))
        if k:
            ps.append(kit.box((0.05, t, h * 0.28 - fr), (fr + gw * k, 0, h * 0.72 + (h * 0.28 - fr) / 2), None,
                              M["door_wood"], "玻璃格条"))
    # 黑铁长合页、把手
    for z in (0.35, h - 0.45):
        ps.append(kit.box((0.55, 0.012, 0.05), (0.3, -t / 2 - 0.03, z), None, "铸铁_黑", "合页"))
    ps.append(kit.cylinder(0.012, 0.28, (w - 0.18, -t / 2 - 0.07, 1.0), None, "铸铁_黑", "把手", segments=8))
    ps.append(kit.box((0.03, 0.05, 0.03), (w - 0.18, -t / 2 - 0.04, 1.03), None, "铸铁_黑", "把手座"))
    ps.append(kit.box((0.03, 0.05, 0.03), (w - 0.18, -t / 2 - 0.04, 1.25), None, "铸铁_黑", "把手座"))
    for o in ps:
        if o.name.startswith(("板", "边梃", "冒头", "斜撑")):
            kit.bevel(o, 0.006, 1)
    return proto(ps, name, None, role="door")


def r5_low(o, coll_web, n):
    """只进高精版的素材件，两档各放一份减到约 n 面的。"""
    bpy.context.view_layer.update()
    ms = [c for c in (o, *o.children_recursive) if c.type == "MESH"]
    total = sum(tris_of(c.data) for c in ms) or 1
    for c in ms:
        key = c.data.name + "_低"
        me = bpy.data.meshes.get(key) or decimated_copy(c.data, min(1.0, n / total), key)
        w = bpy.data.objects.new(o.name.split(".")[0], me)
        coll_web.objects.link(w)
        w.matrix_world = c.matrix_world.copy()
        for k in o.keys():
            w[k] = o[k]
        MOB.append((w, me))


def build_garage(coll, coll_web, coll_hi):
    wall_m = ("灰泥_白", "石灰岩_米白", "石灰岩_光面", "石灰岩_米白")
    T = 0.4
    # 西立面 6 樘门：每跨两樘，跨中 ±1.6
    door_w, door_h = 2.5, 2.5
    door_y = []
    for k in range(NPILE):
        yc = GY0 + WP * (k + 0.5)
        door_y += [yc - 1.6, yc + 1.6]
    wy0 = GY0 + T
    ops_w = [dict(offset=y - wy0, width=door_w, height=door_h, sill=0.0) for y in door_y]
    kit.tag(kit.wall((GX0 + T / 2, wy0), (GX0 + T / 2, GY1 - T), 0.0, EAVE, T, ops_w,
                     ("石灰岩_米白", "灰泥_白", "石灰岩_光面", "石灰岩_米白"), "SITE_B_车库西墙", coll),
            role="wall", collide=True, label_zh="车库西墙（马车房门）")
    # 东墙：设备房、工具间各一扇窗
    ops_e = [dict(offset=-27.6 - wy0, width=1.2, height=1.4, sill=1.0),
             dict(offset=-19.5 - wy0, width=1.2, height=1.4, sill=1.0)]
    kit.tag(kit.wall((GX1 - T / 2, wy0), (GX1 - T / 2, GY1 - T), 0.0, EAVE, T, ops_e, wall_m, "SITE_B_车库东墙", coll),
            role="wall", collide=True)
    # 南墙（左 = 北 = 室内）：车位大厅两扇窗，设备房门（开着）+ 两扇窗
    ops_s = [dict(offset=63.5 - GX0, width=1.0, height=1.2, sill=1.3), dict(offset=67.0 - GX0, width=1.0, height=1.2, sill=1.3),
             dict(offset=74.0 - GX0, width=1.8, height=2.3, sill=0.0),
             dict(offset=79.0 - GX0, width=1.2, height=1.4, sill=1.0), dict(offset=83.0 - GX0, width=1.2, height=1.4, sill=1.0)]
    kit.tag(kit.wall((GX0, GY0 + T / 2), (GX1, GY0 + T / 2), 0.0, EAVE, T, ops_s, wall_m, "SITE_B_车库南墙", coll),
            role="wall", collide=True)
    # 北墙（从东往西走，左 = 南 = 室内）：工具间门（开着）+ 窗，车位大厅两扇窗
    ops_n = [dict(offset=GX1 - 81.0, width=1.8, height=2.3, sill=0.0), dict(offset=GX1 - 76.0, width=1.2, height=1.4, sill=1.0),
             dict(offset=GX1 - 84.0, width=1.0, height=1.4, sill=1.0),
             dict(offset=GX1 - 63.5, width=1.0, height=1.2, sill=1.3), dict(offset=GX1 - 67.0, width=1.0, height=1.2, sill=1.3)]
    kit.tag(kit.wall((GX1, GY1 - T / 2), (GX0, GY1 - T / 2), 0.0, EAVE, T, ops_n, wall_m, "SITE_B_车库北墙", coll),
            role="wall", collide=True)
    # 内墙：车位大厅后墙 x=70（两扇门通设备房、工具间），设备房/工具间隔墙 y=-25
    ops_i = [dict(offset=-27.5 - wy0, width=1.0, height=2.1, sill=0.0), dict(offset=-22.0 - wy0, width=1.0, height=2.1, sill=0.0)]
    kit.tag(kit.wall((HALL_X, wy0), (HALL_X, GY1 - T), 0.0, EAVE, 0.2, ops_i, "灰泥_白", "SITE_B_车库内墙", coll),
            role="wall", collide=True)
    kit.tag(kit.wall((HALL_X + 0.1, ROOM_Y), (GX1 - T, ROOM_Y), 0.0, EAVE, 0.2, (), "灰泥_白", "SITE_B_设备房隔墙", coll),
            role="wall", collide=True)
    # 勒脚（光面石 0.45 高，凸出 3 cm）、墙角隅石
    # 勒脚：沿四面外墙一圈，门洞处断开（车和人要能进门）
    def cut(a, b, holes):
        segs, s = [], a
        for h0, h1 in sorted(holes):
            if h0 > s:
                segs.append((s, h0))
            s = max(s, h1)
        if b > s:
            segs.append((s, b))
        return segs
    west_holes = [(y - door_w / 2, y + door_w / 2) for y in door_y]
    pl = []
    for a, b in cut(GX0 - 0.03, GX1 + 0.03, [(73.1, 74.9)]):
        pl.append(rect(a, GY0 - 0.03, b, GY0 + 0.2))
    for a, b in cut(GX0 - 0.03, GX1 + 0.03, [(80.1, 81.9)]):
        pl.append(rect(a, GY1 - 0.2, b, GY1 + 0.03))
    for a, b in cut(GY0 + 0.2, GY1 - 0.2, west_holes):
        pl.append(rect(GX0 - 0.03, a, GX0 + 0.2, b))
    pl.append(rect(GX1 - 0.2, GY0 + 0.2, GX1 + 0.03, GY1 - 0.2))
    for i, poly in enumerate(pl):
        kit.tag(kit.extrude_polygon(poly, 0.0, 0.45, "石灰岩_光面", "SITE_B_车库勒脚_%d" % i, coll), role="wall")
    # 第三版：门槛改成小坡石（外沿和门外地面齐平、里沿和室内地面 0.05 齐平），孩子骑车不颠
    def wedge(x0_, x1_, y0_, y1_, z_lo, z_hi, along, name):
        """along='x'：x0 端高 z_lo、x1 端高 z_hi；along='y' 同理。底面 z=0。"""
        bm = bmesh.new()
        def zt(x, y):
            t = (x - x0_) / (x1_ - x0_) if along == "x" else (y - y0_) / (y1_ - y0_)
            return z_lo + (z_hi - z_lo) * t
        bot = [bm.verts.new((x, y, 0.0)) for x, y in ((x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_))]
        top = [bm.verts.new((x, y, zt(x, y))) for x, y in ((x0_, y0_), (x1_, y0_), (x1_, y1_), (x0_, y1_))]
        bm.faces.new(bot[::-1])
        bm.faces.new(top)
        for i in range(4):
            bm.faces.new((bot[i], bot[(i + 1) % 4], top[(i + 1) % 4], top[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        coll.objects.link(o)
        mat.apply(o, "石灰岩_光面")
        kit.uv_world_box(o)
        kit.tag(o, role="floor", collide=True, label_zh="门口小坡（无台阶）")
        return o
    wedge(73.1, 74.9, GY0 - 0.6, GY0 + 0.4, 0.005, 0.05, "y", "SITE_B_门口小坡")
    wedge(80.1, 81.9, GY1 - 0.4, GY1 + 0.6, 0.05, 0.005, "y", "SITE_B_门口小坡")
    for y in door_y:
        wedge(GX0 - 0.45, GX0 + 0.45, y - door_w / 2, y + door_w / 2, 0.03, 0.05, "x", "SITE_B_门口小坡")
    # 挡车器：每个车位后墙前 1.2 m 一条黄黑橡胶挡轮，车头碰不到充电桩
    for y in door_y:
        for k in range(2):
            o = kit.box((0.15, 0.6, 0.1), (68.5, y + (k - 0.5) * 1.1, 0.05), None,
                        mat.paint("#E8B21A", 0.5, name="SITE_B_警示黄"), "SITE_B_挡车器", coll, anchor="bottom")
            kit.bevel(o, 0.02, 1)
            kit.tag(o, label_zh="挡车器", collide=True)
    q = kit.box((0.7, 0.45, 0.32), (0, 0, -60), None, "石灰岩_光面", "SITE_B_隅石", coll, anchor="bottom")
    PROTOS.append(q)
    for cx, cy in ((GX0, GY0), (GX1, GY0), (GX0, GY1), (GX1, GY1)):
        sx = 1 if cx == GX0 else -1
        sy = 1 if cy == GY0 else -1
        for k in range(7):
            if k % 2 == 0:
                loc, r = (cx + sx * 0.32, cy + sy * 0.195, 0.48 + k * 0.36), 0
            else:
                loc, r = (cx + sx * 0.195, cy + sy * 0.32, 0.48 + k * 0.36), 90
            o = put(q, loc, r, "SITE_B_隅石")
            kit.tag(o, role="trim")
    # 门楣石（每樘门上一块带拱心石的平拱）
    for y in door_y:
        kit.tag(kit.beveled_box((0.08, door_w + 0.5, 0.32), (GX0 - 0.04, y, door_h), None, "石灰岩_光面", "SITE_B_门楣石", coll,
                                anchor="bottom", width=0.01), role="trim")
        kit.tag(kit.beveled_box((0.12, 0.3, 0.4), (GX0 - 0.06, y, door_h - 0.04), None, "石灰岩_光面", "SITE_B_拱心石", coll,
                                anchor="bottom", width=0.01), role="trim")
    # 檐口线脚（南北墙顶）
    for nm, y in (("南", GY0), ("北", GY1)):
        parts.moulding([(GX0 - 0.02, y, EAVE - 0.28), (GX1 + 0.02, y, EAVE - 0.28)], "檐口", scale=0.55,
                       center=((GX0 + GX1) / 2, (GY0 + GY1) / 2), coll=coll, name="SITE_B_车库檐口_" + nm)
    # 山墙（每跨东西各一个三角）
    for k in range(NPILE):
        y0, y1 = GY0 + WP * k, GY0 + WP * (k + 1)
        tri = [(y0, EAVE), (y1, EAVE), ((y0 + y1) / 2, RIDGE - 0.08)]
        for nm, x0, x1 in (("西", GX0, GX0 + T), ("东", GX1 - T, GX1)):
            o = prism_yz(tri, x0, x1, "石灰岩_米白", "SITE_B_车库山墙_%s%d" % (nm, k), coll)
            kit.tag(o, role="wall")
        # 西山墙上的圆形通风口（石框 + 百叶暗色）
        yc = (y0 + y1) / 2
        kit.tag(kit.cylinder(0.42, 0.06, (GX0 - 0.03, yc, 5.25), (0, 90, 0), "石灰岩_光面", "SITE_B_山墙圆窗框", coll,
                             segments=36), role="trim")
        kit.tag(kit.cylinder(0.32, 0.07, (GX0 - 0.04, yc, 5.25), (0, 90, 0), "漆金属_黑", "SITE_B_山墙百叶", coll,
                             segments=36), role="trim")
    r5_roof(coll)
    # 落水管（四角）
    for x, y in ((GX0 + 0.25, GY0 - 0.12), (GX1 - 0.25, GY0 - 0.12), (GX0 + 0.25, GY1 + 0.12), (GX1 - 0.25, GY1 + 0.12)):
        kit.tag(kit.cylinder(0.05, EAVE - 0.1, (x, y, 0.0), None, "漆金属_黑", "SITE_B_落水管", coll, segments=10),
                role="trim")
    # 室内：地面（混凝土）、吊顶（白，z 2.95~3.0）
    floor(rect(GX0 + T, GY0 + T, GX1 - T, GY1 - T), 0.05, 0.05, mat.paint("#9A9890", 0.55, name="SITE_B_水泥地坪灰"),
          "SITE_B_车库地面", coll, label_zh="车库地面（灰色水泥地坪）")
    o = kit.box((GX1 - GX0 - 2 * T, GY1 - GY0 - 2 * T, 0.05), ((GX0 + GX1) / 2, (GY0 + GY1) / 2, EAVE - 0.05), None,
                "乳胶漆_白", "SITE_B_车库吊顶", coll, anchor="bottom")
    kit.tag(o, role="ceiling")
    # 车库门：6 樘，每樘两扇；第 2、3、5 樘打开（门扇向外转 90°）
    # 门扇原型：外饰面在局部 -Y；R = 原样，L = 沿 Y 镜像（外饰面在 +Y）
    leaf_r = carriage_leaf(door_w / 2 - 0.01, door_h - 0.02, "SITE_B_车库门扇R")
    leaf_l = mirror_y(carriage_leaf(door_w / 2 - 0.01, door_h - 0.02, "SITE_B_车库门扇L"))
    for i, y in enumerate(door_y):
        opened = i == 3          # 第 5 版：只开一扇大门，看得见里面的车和工具墙
        x = GX0 + 0.06
        lo, hi = y - door_w / 2 + 0.005, y + door_w / 2 - 0.005
        # 左扇（轴在 lo，关着时伸向 +Y：L 型转 90°，外饰面朝 -X）、右扇（轴在 hi，关着伸向 -Y：R 型转 -90°）；开着都转到朝 -X
        # 第三版：每扇单独网格（linked=False），导出不合并成实例，各自带 anim=door、开向开角、现在开没开
        o = kit.dup(leaf_l, (x, lo, 0.03), 180.0 if opened else 90.0, name="SITE_B_车库门_%d_左" % (i + 1), linked=False)
        kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="马车房式木车库门", float_ok=True, x_open_deg=90,
                x_closed_yaw=90, x_state="open" if opened else "closed")
        o = kit.dup(leaf_r, (x, hi, 0.03), 180.0 if opened else -90.0, name="SITE_B_车库门_%d_右" % (i + 1), linked=False)
        kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="马车房式木车库门", float_ok=True, x_open_deg=-90,
                x_closed_yaw=-90, x_state="open" if opened else "closed")
        # 门吸：开着的门扇外头地上一个橡胶门吸，风吹不回去
        if i in (1, 2, 3, 4):
            for yy in (lo - 0.07, hi + 0.07):
                kit.tag(kit.cylinder(0.035, 0.07, (x - door_w / 2 + 0.06, yy, 0.03), None, M["rubber"], "SITE_B_门吸", coll,
                                     segments=8), label_zh="门吸")
    # 窗（各窗洞）
    wins = [((63.5, GY0 + T / 2), 0, 1.0, 1.2, 1.3), ((67.0, GY0 + T / 2), 0, 1.0, 1.2, 1.3),
            ((79.0, GY0 + T / 2), 0, 1.2, 1.4, 1.0), ((83.0, GY0 + T / 2), 0, 1.2, 1.4, 1.0),
            ((76.0, GY1 - T / 2), 0, 1.2, 1.4, 1.0), ((84.0, GY1 - T / 2), 0, 1.0, 1.4, 1.0),
            ((63.5, GY1 - T / 2), 0, 1.0, 1.2, 1.3), ((67.0, GY1 - T / 2), 0, 1.0, 1.2, 1.3),
            ((GX1 - T / 2, -27.6), 90, 1.2, 1.4, 1.0), ((GX1 - T / 2, -19.5), 90, 1.2, 1.4, 1.0)]
    protos_w = {}
    for (x, y), rot, w, h, sill in wins:
        key = (w, h)
        if key not in protos_w:
            protos_w[key] = window_unit(w, h, "SITE_B_车库窗_%.1fx%.1f" % key)
        o = put(protos_w[key], (x, y, sill), rot, "SITE_B_车库窗", label_zh="白框木窗")
        kit.tag(o, float_ok=True)
        # 石窗台（外墙面外挑 9 cm）
        if rot == 0:
            sy = GY0 - 0.03 if y < (GY0 + GY1) / 2 else GY1 + 0.03
            size, c = (w + 0.2, 0.12, 0.06), (x, sy, sill - 0.06)
        else:
            size, c = (0.12, w + 0.2, 0.06), (GX1 + 0.03, y, sill - 0.06)
        kit.tag(kit.beveled_box(size, c, None, "石灰岩_光面", "SITE_B_窗台石", coll, anchor="bottom", width=0.006),
                role="trim", float_ok=True)
    # 设备房、工具间门（双扇木门，开着），车位大厅内门洞留空
    small_r = carriage_leaf(0.88, 2.26, "SITE_B_小木门扇R")
    small_l = mirror_y(carriage_leaf(0.88, 2.26, "SITE_B_小木门扇L"))
    # 第三版：设备房、工具间门都关上、带锁（每扇单独网格，导出不合并，各自带 anim=door）
    # 设备房门（南墙 x 73.1~74.9，外面 -Y）
    o = kit.dup(small_r, (73.11, GY0 + 0.05, 0.05), 0.0, name="SITE_B_设备房门_左", linked=False)
    kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="设备房门（常锁）", float_ok=True, x_open_deg=-90,
            x_locked=True)
    o = kit.dup(small_l, (74.89, GY0 + 0.05, 0.05), 180.0, name="SITE_B_设备房门_右", linked=False)
    kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="设备房门（常锁）", float_ok=True, x_open_deg=90,
            x_locked=True)
    # 工具间门（北墙 x 80.1~81.9，外面 +Y）
    o = kit.dup(small_l, (80.11, GY1 - 0.05, 0.05), 0.0, name="SITE_B_工具间门_西", linked=False)
    kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="工具间门（常锁）", float_ok=True, x_open_deg=90,
            x_locked=True)
    o = kit.dup(small_r, (81.89, GY1 - 0.05, 0.05), 180.0, name="SITE_B_工具间门_东", linked=False)
    kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="工具间门（常锁）", float_ok=True, x_open_deg=-90,
            x_locked=True)
    # 门锁：外面一个密码锁（黑面板 + 键盘 + 绿灯 + 把手），里面一个旋钮
    lock = proto([kit.beveled_box((0.07, 0.03, 0.2), (0, 0, 0), None, M["cab_dark"], "锁体", anchor="bottom", width=0.008),
                  kit.box((0.05, 0.006, 0.07), (0, -0.017, 0.11), None, "镜面", "键盘"),
                  kit.box((0.012, 0.006, 0.006), (0, -0.018, 0.185), None, M["led_g"], "灯"),
                  kit.cylinder(0.012, 0.12, (0, -0.03, 0.06), (0, 90, 0), "不锈钢_拉丝", "把手", segments=8)], "SITE_B_门锁", None)
    for x, y, r in ((73.98, GY0 - 0.045, 0), (80.98, GY1 + 0.045, 180)):
        put(lock, (x, y, 0.95), r, "SITE_B_门锁", label_zh="密码锁（门常锁）", role="wall_mounted")
    # 车位大厅通设备房（y −27.5）、工具间（y −22）的两个内门洞也装门、关着、带锁（不然孩子从车库里能走进去）
    inner = carriage_leaf(0.97, 2.07, "SITE_B_内门扇")
    for yc, nm in ((-27.5, "设备房"), (-22.0, "工具间")):
        o = kit.dup(inner, (HALL_X, yc - 0.485, 0.05), 90.0, name="SITE_B_%s内门" % nm, linked=False)
        kit.tag(o, anim="door", role="door", clickable=True, collide=True, label_zh="%s内门（常锁）" % nm, float_ok=True, x_open_deg=90,
                x_locked=True)
        put(lock, (HALL_X - 0.075, yc + 0.38, 0.95), -90, "SITE_B_门锁", label_zh="密码锁（门常锁）", role="wall_mounted")
    PROTOS.append(inner) if inner not in PROTOS else None
    # 车库里：两辆车、6 个充电桩、灯
    charger = build_charger()
    for i, y in enumerate(door_y):
        put(charger, (HALL_X - 0.18, y, 1.1), 0, "SITE_B_充电桩", label_zh="家用充电桩（7 kW）", role="wall_mounted")
    ghi, gweb, gmob, _x = r5_car("car_sedan", (122, 24, 40), "酒红")
    gweb = parked.build(ghi, 6500, drive, "SITE_B_车库里的车_酒红轿车", log)
    o = r5_obj("SITE_B_车库里的车", gweb, (65.35, door_y[3], 0.051), 180.0, 1.0, coll_web, label_zh="车库里的车", collide=True,
               asset="car_sedan")
    MOB.append((o, parked.build(ghi, 4500, drive, "SITE_B_车库里的车_酒红轿车_手机", log)))
    r5_obj("SITE_B_车库里的车", ghi, (65.35, door_y[3], 0.051), 180.0, 1.0, coll_hi, label_zh="车库里的车", collide=True,
           asset="car_sedan")
    r5_tool_cabinet(coll)
    for y in door_y:
        kit.light("point", (65.0, y, EAVE - 0.25), 60, 4000, 0.2, name="SITE_B_车库灯", coll=coll, web_role="night_light")
    for x, y in ((74.0, -30.5), (81.0, -30.5), (74.0, -19.5), (81.0, -19.5)):
        kit.light("point", (x, y, EAVE - 0.25), 70, 4000, 0.2, name="SITE_B_设备房工具间灯", coll=coll)
    # 吸顶灯（灯具本体）
    lampf = kit.cylinder(0.2, 0.06, (0, 0, -60), None, None, "SITE_B_吸顶灯", None, segments=20)
    mat.apply(lampf, M["lamp"])
    PROTOS.append(lampf)
    for y in door_y:
        put(lampf, (65.0, y, EAVE - 0.11), 0, "SITE_B_吸顶灯", role="ceiling")
    for x, y in ((74.0, -30.5), (81.0, -30.5), (74.0, -19.5), (81.0, -19.5)):
        put(lampf, (x, y, EAVE - 0.11), 0, "SITE_B_吸顶灯", role="ceiling")
    # 外墙壁灯（西立面每跨一盏）
    for k in range(NPILE):
        yc = GY0 + WP * (k + 0.5)
        r5_low(kit.place("garden_lamp_02", (GX0 - 0.05, yc, 2.35), 180, 1.0, coll=coll_hi, name="SITE_B_车库壁灯", role="wall_mounted",
                         label_zh="壁灯"), coll_web, 400)
    build_plant_room(coll)
    build_tool_room(coll)


def build_charger():
    ps = [kit.beveled_box((0.14, 0.32, 0.44), (0, 0, 0), None, M["cab"], "盒", anchor="bottom", width=0.02),
          kit.box((0.02, 0.2, 0.012), (-0.075, 0, 0.36), None, M["led_g"], "灯条"),
          kit.box((0.02, 0.12, 0.08), (-0.075, 0, 0.24), None, "镜面", "屏"),
          kit.cylinder(0.035, 0.1, (-0.08, 0.0, 0.12), (0, 90, 0), M["rubber"], "枪座", segments=10)]
    # 盘起的线（几圈）
    for k in range(2):
        pts = [(-0.1 - 0.025 * k, 0.12 * math.cos(t), 0.18 + 0.12 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 13)[:-1]]
        ps.append(kit.sweep(pts, [(0.012 * math.cos(t), 0.012 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 6)[:-1]],
                            closed=True, mat=M["rubber"], name="线"))
    return proto(ps, "SITE_B_充电桩", None, role="wall_mounted")


def pipe(path, r, m, name, coll, ins=None):
    prof = [(r * math.cos(t), r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 13)[:-1]]
    o = kit.sweep(path, prof, closed=False, mat=m, name=name, coll=coll)
    kit.tag(o, role="wall_mounted", float_ok=True)
    return o


def build_plant_room(coll):
    """设备房（x 70.1~85.6、y -35.6~-25.1）：地源热泵 2 台、缓冲水箱、热水箱、分集水器和保温管、配电柜、储能电池柜、新风机。"""
    z0 = 0.05
    # 地源热泵机组（带面板、散热格栅、铭牌、指示灯）
    hp = proto([kit.beveled_box((0.9, 0.75, 1.35), (0, 0, 0), None, M["cab"], "机身", anchor="bottom", width=0.02),
                kit.box((0.86, 0.01, 0.5), (0, -0.38, 0.75), None, M["cab_dark"], "格栅"),
                kit.box((0.25, 0.012, 0.15), (0.25, -0.38, 1.15), None, "镜面", "屏"),
                kit.box((0.05, 0.012, 0.02), (0.25, -0.385, 1.05), None, M["led_g"], "灯"),
                kit.box((0.9, 0.012, 0.03), (0, -0.38, 0.4), None, M["cab_dark"], "缝")], "SITE_B_地源热泵", None)
    for x in (72.0, 73.4):
        put(hp, (x, -33.8, z0), 180, "SITE_B_地源热泵机组", label_zh="地源热泵机组（夏天制冷、冬天制热）", clickable=True,
            collide=True)
    # 缓冲水箱、生活热水箱（白色保温外皮 + 顶盖 + 腰箍）
    tank = proto([kit.cylinder(0.42, 1.9, (0, 0, 0.08), None, "漆_白_半光", "罐", segments=36),
                  kit.lathe([(0.42, 0), (0.42, 0.06), (0.3, 0.14), (0, 0.17)], 36, (0, 0, 1.98), None, "漆_白_半光", "顶"),
                  kit.cylinder(0.43, 0.04, (0, 0, 0.6), None, "不锈钢_拉丝", "箍", segments=36),
                  kit.cylinder(0.43, 0.04, (0, 0, 1.5), None, "不锈钢_拉丝", "箍", segments=36),
                  kit.cylinder(0.3, 0.08, (0, 0, 0), None, M["cab_dark"], "座", segments=36)], "SITE_B_水箱", None)
    put(tank, (76.0, -34.6, z0), 0, "SITE_B_缓冲水箱", label_zh="缓冲水箱 500 L", collide=True)
    put(tank, (77.2, -34.6, z0), 0, "SITE_B_生活热水箱", label_zh="生活热水箱 300 L", scale=0.9, collide=True)
    # 地埋管进出（地上两根大管从地面出来 → 分集水器）
    man = proto([kit.cylinder(0.05, 1.6, (-0.8, 0, 0), (0, 90, 0), "铜_旧绿", "集水管", segments=12),
                 kit.cylinder(0.05, 1.6, (-0.8, 0, 0.3), (0, 90, 0), "铜_旧绿", "分水管", segments=12)] +
                [kit.cylinder(0.035, 0.05, (-0.6 + 0.3 * k, 0.04, 0.3 * (k % 2)), (90, 0, 0), M["red"] if k % 2 else M["blue"],
                              "阀", segments=10) for k in range(5)], "SITE_B_分集水器", None)
    put(man, (80.5, -35.45, 1.0), 0, "SITE_B_分集水器", label_zh="地埋管分集水器（埋管通主楼）", role="wall_mounted")
    # 保温管：热泵 → 水箱 → 分集水器 → 进地（黑色保温棉、铝皮）
    pipe([(72.0, -33.4, 1.45), (72.0, -33.4, 2.5), (76.0, -33.4, 2.5), (76.0, -34.6, 2.5), (76.0, -34.6, 2.15)], 0.07,
         M["insul"], "SITE_B_保温管_热泵到水箱", coll)
    pipe([(73.4, -33.4, 1.45), (73.4, -33.4, 2.3), (79.7, -33.4, 2.3), (79.7, -35.3, 2.3), (79.7, -35.3, 1.3)], 0.07,
         M["insul"], "SITE_B_保温管_热泵到分集水器", coll)
    pipe([(81.3, -35.3, 1.0), (82.2, -35.3, 1.0), (82.2, -35.3, 0.05)], 0.08, M["insul_al"], "SITE_B_保温管_地埋管去", coll)
    pipe([(81.3, -35.25, 1.3), (82.6, -35.25, 1.3), (82.6, -35.25, 0.05)], 0.08, M["insul_al"], "SITE_B_保温管_地埋管回", coll)
    pipe([(77.2, -34.6, 2.0), (77.2, -34.6, 2.6), (70.3, -34.6, 2.6)], 0.05, M["insul"], "SITE_B_保温管_去主楼热水", coll)
    pipe([(76.0, -34.2, 1.6), (76.0, -33.0, 1.6), (76.0, -33.0, 2.75), (70.3, -33.0, 2.75)], 0.06, M["insul_al"],
         "SITE_B_保温管_去主楼地暖", coll)
    # 配电柜 3 面 + 储能电池柜 4 面（沿东墙）
    cab = proto([kit.beveled_box((0.6, 0.45, 2.0), (0, 0, 0), None, M["cab_dark"], "柜", anchor="bottom", width=0.01),
                 kit.box((0.02, 0.012, 0.3), (0.22, -0.23, 1.1), None, "不锈钢_拉丝", "把手"),
                 kit.box((0.3, 0.012, 0.2), (-0.05, -0.23, 1.6), None, "镜面", "表窗"),
                 kit.box((0.56, 0.012, 0.01), (0, -0.23, 0.15), None, M["cab"], "百叶")], "SITE_B_配电柜", None)
    bat = proto([kit.beveled_box((0.62, 0.5, 1.8), (0, 0, 0), None, M["cab"], "柜", anchor="bottom", width=0.02),
                 kit.box((0.4, 0.012, 0.04), (0, -0.255, 1.55), None, M["led_g"], "灯条"),
                 kit.box((0.5, 0.012, 0.01), (0, -0.255, 0.6), None, M["cab_dark"], "缝"),
                 kit.box((0.5, 0.012, 0.01), (0, -0.255, 1.2), None, M["cab_dark"], "缝")], "SITE_B_储能电池柜", None)
    for k in range(3):
        put(cab, (85.3, -34.9 + 0.65 * k, z0), -90, "SITE_B_配电柜", label_zh="配电柜", collide=True)
    for k in range(4):
        put(bat, (85.3, -32.85 + 0.68 * k, z0), -90, "SITE_B_储能电池柜", label_zh="储能电池柜（太阳能白天充、晚上用）", collide=True)
    # 逆变器（墙上）、新风机（吊在顶下）
    inv = proto([kit.beveled_box((0.5, 0.2, 0.7), (0, 0, 0), None, M["cab"], "盒", anchor="bottom", width=0.02),
                 kit.box((0.18, 0.012, 0.1), (0, -0.105, 0.5), None, "镜面", "屏")], "SITE_B_逆变器", None)
    put(inv, (85.48, -29.6, 1.3), -90, "SITE_B_逆变器", label_zh="光伏逆变器", role="wall_mounted")
    erv = proto([kit.beveled_box((1.2, 0.8, 0.4), (0, 0, 0), None, M["cab"], "机", anchor="bottom", width=0.02),
                 kit.cylinder(0.12, 0.6, (0.6, 0, 0.2), (0, 90, 0), M["insul_al"], "风管", segments=14),
                 kit.cylinder(0.12, 0.6, (-1.2, 0, 0.2), (0, 90, 0), M["insul_al"], "风管", segments=14)], "SITE_B_新风机", None)
    put(erv, (79.5, -27.0, 2.5), 0, "SITE_B_新风机", label_zh="新风热回收机", role="hanging")
    # 设备房外：南墙外地源热泵检修井盖（铸铁圆盖），提示埋管
    for x in (74.0, 79.0):
        kit.tag(kit.cylinder(0.35, 0.04, (x, -38.6, 0.0), None, "铸铁_黑", "SITE_B_地埋管检修井盖", coll, segments=20),
                role="floor", label_zh="地埋管检修井")


def tool_mesh(kind):
    """挂墙园艺工具（原点在挂钩点，工具沿 -Z 垂下，挂在 +X 朝外的墙面上…这里统一做成竖立的，挂面在 Y=0）。"""
    ps = [kit.cylinder(0.016, 1.35, (0, 0, -1.4), None, "白橡木", "柄", segments=8)]
    if kind == "耙":
        ps.append(kit.box((0.4, 0.03, 0.03), (0, 0, -1.4), None, "漆金属_黑", "耙头"))
        for k in range(9):
            ps.append(kit.box((0.012, 0.012, 0.08), (-0.18 + 0.045 * k, 0, -1.44), None, "漆金属_黑", "齿"))
    elif kind == "锹":
        ps.append(kit.beveled_box((0.2, 0.02, 0.28), (0, 0, -1.68), None, "不锈钢_拉丝", "锹头", width=0.01))
    elif kind == "锄":
        ps.append(kit.box((0.18, 0.1, 0.012), (0, 0.04, -1.4), None, "漆金属_黑", "锄头"))
    else:   # 叉
        for k in range(4):
            ps.append(kit.box((0.012, 0.012, 0.26), (-0.06 + 0.04 * k, 0, -1.55), None, "不锈钢_拉丝", "叉齿"))
        ps.append(kit.box((0.16, 0.02, 0.03), (0, 0, -1.41), None, "不锈钢_拉丝", "叉梁"))
    ps.append(kit.box((0.03, 0.05, 0.03), (0, 0.02, 0.0), None, "漆金属_黑", "挂钩"))
    return proto(ps, "SITE_B_工具_" + kind, None, role="wall_mounted")


def wheelbarrow():
    ps = [kit.lathe([(0.0, 0.0), (0.26, 0.0), (0.36, 0.22), (0.38, 0.24), (0.36, 0.24), (0.34, 0.22), (0.0, 0.04)], 24,
                    (0, 0, 0.32), None, M["green_paint"], "斗"),
          kit.lathe([(0.17, -0.04), (0.2, -0.04), (0.2, 0.04), (0.17, 0.04)], 20, (0.55, 0, 0.2), (90, 0, 0), M["rubber"], "轮"),
          kit.cylinder(0.04, 0.06, (0.55, 0.03, 0.2), (90, 0, 0), "漆金属_黑", "轮毂", segments=10)]
    for s in (-1, 1):
        ps.append(kit.sweep([(0.6, s * 0.08, 0.2), (0.1, s * 0.22, 0.32), (-0.75, s * 0.27, 0.52)],
                            [(0.016 * math.cos(t), 0.016 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]],
                            mat="漆金属_黑", name="把"))
        ps.append(kit.cylinder(0.022, 0.14, (-0.82, s * 0.28, 0.52), (0, 90, 0), M["rubber"], "握把", segments=8))
        ps.append(kit.sweep([(-0.25, s * 0.25, 0.4), (-0.3, s * 0.25, 0.0)],
                            [(0.014 * math.cos(t), 0.014 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]],
                            mat="漆金属_黑", name="腿"))
    return proto(ps, "SITE_B_独轮车", None)


def kid_bike():
    """孩子自行车（16 寸）：两个轮、车架、车座、车把、后挡泥板。车头朝 +X。"""
    R = 0.2
    tube = [(0.014 * math.cos(t), 0.014 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
    ps = []
    for x in (-0.35, 0.35):
        ps.append(kit.lathe([(R - 0.025, -0.02), (R, -0.02), (R, 0.02), (R - 0.025, 0.02)], 24, (x, 0, R), (90, 0, 0),
                            M["rubber"], "轮"))
        ps.append(kit.lathe([(0.02, -0.015), (R - 0.025, -0.008), (R - 0.025, 0.008), (0.02, 0.015)], 12, (x, 0, R), (90, 0, 0),
                            "不锈钢_拉丝", "辐条"))
    for a, b in (((-0.35, 0, R), (-0.05, 0, R + 0.02)), ((-0.05, 0, R + 0.02), (0.25, 0, R + 0.22)),
                 ((-0.35, 0, R), (-0.12, 0, R + 0.3)), ((-0.12, 0, R + 0.3), (0.25, 0, R + 0.25)),
                 ((-0.05, 0, R + 0.02), (-0.12, 0, R + 0.3)), ((0.35, 0, R), (0.27, 0, R + 0.4)),
                 ((-0.12, 0, R + 0.3), (-0.13, 0, R + 0.4))):
        ps.append(kit.sweep([a, b], tube, mat=M["teal"], name="架"))
    ps.append(kit.sweep([(0.27, -0.2, R + 0.42), (0.27, 0.2, R + 0.42)], tube, mat="不锈钢_拉丝", name="把"))
    for s in (-1, 1):
        ps.append(kit.cylinder(0.02, 0.09, (0.27, s * 0.17, R + 0.42), (90, 0, 0), M["rubber"], "握把", segments=8))
    ps.append(kit.beveled_box((0.2, 0.1, 0.05), (-0.13, 0, R + 0.42), None, M["rubber"], "车座", width=0.02))
    ps.append(kit.lathe([(R + 0.03, -0.03), (R + 0.04, -0.03), (R + 0.04, 0.03), (R + 0.03, 0.03)], 16, (-0.35, 0, R), (90, 0, 0),
                        M["teal"], "挡泥板", angle_deg=120))
    return proto(ps, "SITE_B_孩子自行车", None)


def kid_scooter():
    ps = [kit.beveled_box((0.55, 0.12, 0.03), (0, 0, 0.08), None, M["red_paint"], "踏板", width=0.01)]
    for x in (-0.3, 0.3):
        ps.append(kit.lathe([(0.03, -0.012), (0.06, -0.012), (0.06, 0.012), (0.03, 0.012)], 16, (x, 0, 0.06), (90, 0, 0),
                            M["rubber"], "轮"))
    ps.append(kit.cylinder(0.016, 0.72, (0.3, 0, 0.07), (0, -8, 0), "不锈钢_拉丝", "立杆", segments=8))
    ps.append(kit.cylinder(0.014, 0.36, (0.4, -0.18, 0.78), (90, 0, 0), "不锈钢_拉丝", "把", segments=8))
    return proto(ps, "SITE_B_滑板车", None)


def lawn_mower():
    ps = [kit.beveled_box((0.55, 0.45, 0.22), (0, 0, 0.1), None, M["red_paint"], "壳", anchor="bottom", width=0.04),
          kit.beveled_box((0.25, 0.22, 0.18), (0.02, 0, 0.32), None, M["cab_dark"], "发动机", anchor="bottom", width=0.03),
          kit.beveled_box((0.3, 0.4, 0.25), (-0.45, 0, 0.12), None, M["cab_dark"], "集草袋", anchor="bottom", width=0.05)]
    for x in (-0.22, 0.22):
        for y in (-0.24, 0.24):
            ps.append(kit.cylinder(0.09, 0.04, (x, y - 0.02 * (1 if y > 0 else -1), 0.09), (90, 0, 0), M["rubber"], "轮",
                                   segments=14))
    tube = [(0.012 * math.cos(t), 0.012 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
    for s in (-1, 1):
        ps.append(kit.sweep([(-0.2, s * 0.18, 0.3), (-0.75, s * 0.2, 0.95)], tube, mat="漆金属_黑", name="推杆"))
    ps.append(kit.sweep([(-0.75, -0.2, 0.95), (-0.75, 0.2, 0.95)], tube, mat=M["rubber"], name="握把"))
    return proto(ps, "SITE_B_割草机", None)


def build_tool_room(coll):
    """工具间（x 70.1~85.6、y -24.9~-14.4）：挂墙板 + 工具、工作台、割草机、独轮车、孩子的自行车和滑板车、肥料袋。"""
    z0 = 0.05
    # 挂墙板（洞洞板，木）沿西侧内墙 x=70.1 面朝东
    kit.tag(kit.beveled_box((0.03, 4.0, 1.3), (70.13, -19.5, 0.9), None, "白橡木", "SITE_B_工具挂板", coll, anchor="bottom",
                            width=0.005), role="wall_mounted", label_zh="工具挂墙板")
    kinds = ["耙", "锹", "锄", "叉", "耙", "锹"]
    protos_t = {k: tool_mesh(k) for k in set(kinds)}
    for i, k in enumerate(kinds):
        # 第三版：刃口朝上倒挂（绕 X 转 180°），柄底离地约 0.5、锹头/叉齿/耙头在 1.75~2.2 m，孩子够不着、脸不对着刃口
        put(protos_t[k], (70.2, -21.2 + 0.62 * i, 0.35), (180, 0, 0), "SITE_B_挂墙工具", label_zh="园艺工具（刃口朝上挂高）",
            role="wall_mounted")
    # 修枝剪、手铲（小件挂板上）
    for i in range(3):
        kit.tag(kit.box((0.02, 0.06, 0.22), (70.17, -17.8 + 0.18 * i, 1.75), None, M["red_paint"] if i % 2 else M["green_paint"],
                        "SITE_B_小工具", coll), role="wall_mounted")
    # 工作台（北墙下，带抽屉、台钳、花盆）
    wb = proto([kit.beveled_box((2.2, 0.7, 0.05), (0, 0, 0.88), None, "白橡木", "台面", anchor="bottom", width=0.008)] +
               [kit.box((0.06, 0.06, 0.88), (x, y, 0.44), None, "白橡木", "腿") for x in (-1.05, 1.05) for y in (-0.3, 0.3)] +
               [kit.box((2.1, 0.6, 0.03), (0, 0, 0.18), None, "白橡木", "下层")] +
               [kit.beveled_box((0.5, 0.04, 0.16), (-0.6 + 0.6 * k, -0.33, 0.75), None, "白橡木", "抽屉", width=0.005) for k in range(3)],
               "SITE_B_工作台", None)
    put(wb, (76.0, -15.0, z0), 0, "SITE_B_工作台", label_zh="工作台", collide=True)
    for i in range(4):
        r5_low(kit.place("planter_pot_clay", (75.2 + 0.4 * i, -14.95, z0 + 0.93), 0, 0.5, coll=COLL_HI, name="SITE_B_小花盆"),
               COLL_WEB, 150)
    put(lawn_mower(), (83.5, -22.5, z0), 90, "SITE_B_割草机", label_zh="割草机", collide=True)
    put(wheelbarrow(), (79.0, -23.6, z0), 160, "SITE_B_独轮车", label_zh="独轮车", collide=True)
    put(kid_bike(), (72.2, -15.6, z0), 15, "SITE_B_孩子自行车", label_zh="孩子的自行车", collide=True)
    put(kid_scooter(), (73.5, -16.3, z0), -20, "SITE_B_滑板车", label_zh="孩子的滑板车", collide=True)
    # 肥料袋、喷壶
    bag = proto([kit.beveled_box((0.45, 0.3, 0.6), (0, 0, 0), None, M["burlap"], "袋", anchor="bottom", width=0.08)],
                "SITE_B_肥料袋", None)
    for i in range(3):
        put(bag, (85.0, -16.0 + 0.5 * i, z0), 10 * i, "SITE_B_肥料袋", label_zh="肥料袋")
    can = proto([kit.lathe([(0, 0), (0.12, 0), (0.12, 0.25), (0.05, 0.28), (0, 0.28)], 16, (0, 0, 0), None, M["green_paint"], "壶"),
                 kit.cylinder(0.012, 0.35, (0.1, 0, 0.08), (0, 55, 0), M["green_paint"], "嘴", segments=6)], "SITE_B_喷壶", None)
    put(can, (82.0, -14.9, z0), 0, "SITE_B_喷壶", label_zh="喷壶")


# =========================================================================== 菜园和香草园
VEG = OD["garden"]["zones"]


def raised_bed(w, l, h=0.45):
    """木框抬高菜床：四边厚木板（两层板缝）+ 角柱 + 顶边压条，里面土面低于框顶 5 cm。原点 = 底面中心，长边沿 Y。"""
    t = 0.05
    ps = []
    for k in range(2):
        z = k * h / 2
        for s in (-1, 1):
            ps.append(kit.box((t, l - 0.12, h / 2 - 0.008), (s * (w / 2 - t / 2), 0, z), None, "白橡木", "板", anchor="bottom"))
            ps.append(kit.box((w - 0.12, t, h / 2 - 0.008), (0, s * (l / 2 - t / 2), z), None, "白橡木", "板", anchor="bottom"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            ps.append(kit.box((0.08, 0.08, h + 0.04), (sx * (w / 2 - 0.04), sy * (l / 2 - 0.04), 0), None, "胡桃木_深",
                              "角柱", anchor="bottom"))
    for s in (-1, 1):
        ps.append(kit.box((0.09, l, 0.03), (s * (w / 2 - 0.035), 0, h), None, "白橡木", "压条", anchor="bottom"))
    ps.append(kit.box((w - 2 * t, l - 2 * t, 0.04), (0, 0, h - 0.09), None, "泥土", "土"))
    return ps


def leafy(name, r, h, m, n=1, seed=0, squash=1.0, segments=10, register=True):
    """一棵叶菜（生菜、卷心菜、香草丛）：几片外叶 + 中心叶团，真叶片贴图。原点在根部地面。
    register=False：只合成、留在原点（给别的组合当零件用）。"""
    rng = random.Random(seed)
    ps = []
    core = kit.lathe([(0.0, 0.0), (r * 0.7, 0.02), (r * 0.85, h * 0.45), (r * 0.6, h * 0.85), (0.0, h)], segments, (0, 0, 0),
                     None, m, "叶团")
    ps.append(core)
    for k in range(n):
        a = 2 * math.pi * k / max(n, 1) + rng.uniform(-0.3, 0.3)
        lf = kit.lathe([(0.0, 0.0), (r * 0.5, 0.01), (r * 0.55, 0.03), (0.0, 0.04)], 8, (0, 0, 0), None, m, "外叶")
        lf.scale = (1.4, 0.8, 1.0)
        lf.location = (math.cos(a) * r * 0.75, math.sin(a) * r * 0.75, r * 0.32 + 0.005)   # 外叶斜着翘起，最低点贴土面
        lf.rotation_euler = (0, math.radians(-25), a)
        ps.append(lf)
    o = proto(ps, name, None) if register else join(ps, name, None)
    if squash != 1.0:
        o.data.transform(Matrix.Scale(squash, 4, (0, 0, 1)))
    return o


def _cards_obj(name, cards, m):
    """cards：[(基点, 朝向角, 仰角, 长, 宽, 叶名, 下垂, 卷)]，每片 3 段弯曲（6 顶点 4 三角），UV 对到叶片卡图那一格。"""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for base, yaw, pitch, L, W, q, droop, cup in cards:
        u0, v0 = LEAF_Q[q]
        f = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
        s = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
        rows = []
        for t in (0.0, 0.5, 1.0):
            c = Vector(base) + f * (L * t) + Vector((0, 0, -droop * t * t))
            lift = Vector((0, 0, cup * W * (0.6 if t > 0 else 0.2)))
            rows.append((bm.verts.new(c - s * (W / 2) + lift), bm.verts.new(c + s * (W / 2) + lift), t))
        for i in range(2):
            a0, b0, t0 = rows[i]
            a1, b1, t1 = rows[i + 1]
            fc = bm.faces.new((a0, b0, b1, a1))
            for lp in fc.loops:
                vv = lp.vert
                uu = 0.0 if vv in (a0, a1) else 1.0
                tt = t0 if vv in (a0, b0) else t1
                lp[uvl].uv = (u0 + 0.5 * uu, v0 + 0.01 + 0.48 * tt)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(o)
    return o


def _fruit(x, y, z, r, m, nm="果"):
    return kit.lathe([(0, 0), (r * 0.8, r * 0.25), (r, r * 0.9), (r * 0.7, r * 1.6), (0, r * 1.7)], 5, (x, y, z - r * 1.7), None,
                     m, nm)


def bush(name, r, h, n, m, seed, register=False, blob=None):
    """一丛叶簇：n 个不规则小叶团（20 面体细分 1 次 + 顶点随机抖动）错落堆成，真叶片贴图。原点在根部地面。
    用来做番茄、豆角、迷迭香这类竖长植物，不再是一根光滑长锥。"""
    rng = random.Random(seed)
    bm = bmesh.new()
    for k in range(n):
        rk = (blob or r * 0.55) * rng.uniform(0.75, 1.15)
        t = (k + 0.5) / n
        z = rk + max(0.0, h - 2 * rk) * t          # 最低一团的底贴土面，不插进土里
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0.0, r - rk) if r > rk else 0.0
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rk)
        for v in res["verts"]:
            v.co.x *= rng.uniform(0.8, 1.2)
            v.co.y *= rng.uniform(0.8, 1.2)
            v.co.z *= rng.uniform(0.65, 1.0)
            v.co += Vector((math.cos(a) * d, math.sin(a) * d, z))
    zmin = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= zmin                              # 整丛底面贴土面
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(o)
    me.materials.append(m)
    kit.uv_world_box(o)
    if register:
        o.location = (0, 0, -60)
        PROTOS.append(o)
    return o


def build_garden(coll):
    z0 = 0.0
    # 底：碎石面（整块菜园，菜床压在上面）
    floor(rect(44.0, -2.0, 64.0, 28.0), 0.025, 0.06, "砾石路", "SITE_B_菜园碎石地", coll, label_zh="菜园碎石小路")
    # 菜园边：矮木栅（东、南、北三边，西边对后门两条路开口）
    post = kit.box((0.08, 0.08, 0.82), (0, 0, -60), None, "漆_白_半光", "SITE_B_栅栏柱", coll, anchor="bottom")
    PROTOS.append(post)
    # 尖头板：5 面小棱柱（矩形 + 尖顶），每块 16 三角
    def picket(x):
        pts = [(x - 0.035, 0.0), (x + 0.035, 0.0), (x + 0.035, 0.66), (x, 0.72), (x - 0.035, 0.66)]
        bm = bmesh.new()
        for yy, rev in ((-0.01, False), (0.01, True)):
            vs = [bm.verts.new((px, yy, pz)) for px, pz in pts]
            bm.faces.new(vs[::-1] if rev else vs)
        me = bpy.data.meshes.new("板")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("板", me)
        kit._coll(None).objects.link(o)
        mat.apply(o, "漆_白_半光")
        kit.uv_world_box(o)
        return o
    pick = proto([picket(0.08 + k * 0.22) for k in range(9)] +
                 [kit.box((1.92, 0.02, 0.06), (0.96, 0.02, z), None, "漆_白_半光", "横") for z in (0.18, 0.52)], "SITE_B_尖头栅栏", None)
    runs = [((44.1, -1.9), (63.9, -1.9)), ((63.9, -1.9), (63.9, -0.5)), ((63.9, 1.5), (63.9, 27.9)), ((63.9, 27.9), (44.1, 27.9)),
            ((44.1, 27.9), (44.1, 20.2)), ((44.1, 17.3), (44.1, 8.2)), ((44.1, 4.3), (44.1, -1.9))]
    for (ax, ay), (bx, by) in runs:
        L = math.hypot(bx - ax, by - ay)
        n = max(1, int(round(L / 2.0)))
        ang = math.degrees(math.atan2(by - ay, bx - ax))
        for k in range(n + 1):
            t = k / n
            put(post, (ax + (bx - ax) * t, ay + (by - ay) * t, z0 + 0.02), ang, "SITE_B_栅栏柱")
        seglen = L / n
        for k in range(n):
            t = k / n
            o = put(pick, (ax + (bx - ax) * t + 0.04 * math.cos(math.radians(ang)), ay + (by - ay) * t + 0.04 * math.sin(math.radians(ang)),
                           z0 + 0.02), ang, "SITE_B_尖头栅栏", label_zh="白色矮栅栏", collide=True)
            o.scale = (seglen / 2.0, 1, 1)
    # 菜床：中间南北主路 x 53~55，东西横路 y 6.25、18.75；四块里各 3 张床（1.2×3.6）
    bed = proto(raised_bed(1.2, 3.6), "SITE_B_抬高菜床", None, collide=True)
    beds = []
    for xs in ((45.6, 47.8, 50.0), (57.0, 59.2, 61.4)):
        for yc in (2.0, 12.5, 23.0):
            if xs[0] > 55 and yc > 20:
                continue          # 东北角放温室
            for x in xs:
                beds.append((x + 0.6, yc))
    # 第 5 版：作物换成带叶子薄片的做法（SITE_B_菜.py），网页和高精同一批位置、长得一样满，只是每株面数不同
    crops = ["草莓", "南瓜", "番茄", "胡萝卜", "生菜", "卷心菜", "番茄", "豆角", "紫生菜", "草莓", "胡萝卜", "番茄", "南瓜", "生菜", "草莓"]
    for x, y in beds:
        put(bed, (x, y, z0 + 0.025), 0, "SITE_B_抬高菜床", label_zh="木框抬高菜床", collide=True)
    zsoil = z0 + 0.025 + 0.45 - 0.075
    grid = dict(草莓=("strawberry", (-0.36, 0.0, 0.36), 6, "草莓", 2), 生菜=("lettuce", (-0.36, 0.0, 0.36), 7, "生菜", 3),
                紫生菜=("lettuce_p", (-0.36, 0.0, 0.36), 7, "生菜", 3), 胡萝卜=("carrot", (-0.4, -0.13, 0.13, 0.4), 10, "胡萝卜", 5),
                卷心菜=("cabbage", (-0.27, 0.27), 6, "卷心菜", 3), 番茄=("tomato", (-0.22, 0.22), 4, "番茄", 4),
                豆角=("bean", (0.0,), 4, "豆角架", 2))
    signs = dict(草莓="草莓", 生菜="生菜", 紫生菜="生菜", 胡萝卜="胡萝卜", 卷心菜="卷心菜", 番茄="番茄", 豆角="豆角", 南瓜="南瓜")
    grab_n = {}

    def grab(kind, cname, gx, gy, gz, sc=1.0):
        n = grab_n[cname] = grab_n.get(cname, 0) + 1
        nm = "SITE_B_菜_%s_%02d" % (cname, n)
        rz = RNG.uniform(0, 360)
        o = r5_obj(nm, vmesh(kind, 1, "web").copy(), (gx, gy, gz), rz, sc, COLL_WEB, x_grab=True, float_ok=True,
                   label_zh=cname + "（能拔能抱）")
        MOB.append((o, o.data))          # 能拔的菜孩子会凑近拿：两档一样细
        r5_obj(nm + "_高精", vmesh(kind, 1, "hi").copy(), (gx, gy, gz), rz, sc, COLL_HI, x_grab=True, float_ok=True,
               label_zh=cname + "（能拔能抱）")
    for i, (x, y) in enumerate(beds):
        c = crops[i % len(crops)]
        near = y < 5.0
        if c == "南瓜" and near:
            for yy, rz in ((y - 0.55, 0.0), (y + 0.85, 180.0)):
                r5_plant("pumpkin_leaf", x, yy, zsoil, "SITE_B_南瓜", rz + RNG.uniform(-12, 12), 1.0, 1, 0.84, label_zh="南瓜藤",
                         float_ok=True)
            for dx, yy, sc in ((-0.3, y - 1.25, 1.0), (0.28, y - 0.8, 1.2), (-0.2, y - 0.2, 0.85), (0.25, y + 0.5, 1.0)):
                grab("pumpkin_fruit", "南瓜", x + dx, yy, zsoil, sc)
        elif c == "南瓜":
            for yy, rz in ((y - 0.75, 0.0), (y + 0.85, 180.0)):
                r5_plant("pumpkin", x, yy, zsoil, "SITE_B_南瓜", rz + RNG.uniform(-12, 12), RNG.uniform(0.9, 1.05), 1,
                         label_zh="南瓜", float_ok=True)
        else:
            kind, xs_, ny, nm, mob_every = grid[c]
            label = "竹竿架番茄" if c == "番茄" else nm
            front = y - 1.3
            if near and c == "胡萝卜":          # 最前两排换成一颗一件，能拔
                for k, dx in enumerate((-0.36, 0.0, 0.36)):
                    grab("carrot_pull", "胡萝卜", x + dx, y - 1.35, zsoil - 0.09)
                    grab("radish_pull", "白萝卜", x + dx, y - 0.98, zsoil - 0.075)
                front = y - 0.62
            if near and c == "番茄":            # 熟番茄挂在朝外的一边
                for k, (dx, dy, dz) in enumerate(((-0.5, -1.2, 0.34), (0.1, -1.45, 0.5), (0.52, -0.9, 0.42))):
                    grab("tomato_fruit", "番茄", x + dx, y + dy, zsoil + dz)
            if near and c == "草莓":
                for k, dx in enumerate((-0.42, 0.02, 0.4)):
                    grab("strawberry_fruit", "草莓", x + dx, y - 1.5, zsoil)
            for dx in xs_:
                for yy in np.linspace(front, y + 1.5, ny):
                    r5_plant(kind, x + dx + RNG.uniform(-0.03, 0.03), float(yy) + RNG.uniform(-0.03, 0.03), zsoil, "SITE_B_" + nm,
                             None, RNG.uniform(0.9, 1.12), mob_every, 0.7 if c == "番茄" else 1.0, label_zh=label)
        if c == "番茄":
            for dx in (-0.3, 0.3):
                o = kit.cylinder(0.011, 3.1, (x + dx + 0.02, y - 1.45, zsoil + 1.42), (-90, 0, 0), M["bamboo"], "SITE_B_番茄横竿",
                                 coll, segments=5)
                kit.tag(o, float_ok=True)
        # 插牌：手写样子的菜名，朝南（从车库那边走过来正对着看）
        sg = veg.build("sign:" + signs[c], i, "web", M, R5["T"]).data
        r5_obj("SITE_B_菜名牌", sg, (x + RNG.uniform(-0.15, 0.15), y - 1.69, zsoil), RNG.uniform(-9, 9), 1.0, coll,
               label_zh="手写菜名牌", float_ok=True)
    # 向日葵：北栅栏里一排 + 西栅栏里一排
    for x in np.arange(45.0, 57.6, 0.72):
        r5_plant("sunflower", float(x) + RNG.uniform(-0.15, 0.15), 27.15 + RNG.uniform(-0.25, 0.25), 0.02, "SITE_B_向日葵",
                 RNG.uniform(-25, 25), RNG.uniform(0.9, 1.1), 3, label_zh="向日葵", float_ok=True)
    for yy in np.arange(9.0, 16.6, 0.72):
        r5_plant("sunflower", 44.72 + RNG.uniform(-0.1, 0.2), float(yy), 0.02, "SITE_B_向日葵", RNG.uniform(35, 80),
                 RNG.uniform(0.85, 1.05), 3, label_zh="向日葵", float_ok=True)
    # 主路两边的万寿菊花边
    for xx in (52.45, 56.1):
        for yy in np.arange(-1.0, 26.6, 0.62):
            if abs(yy - 4.55) < 0.6 or abs(yy - 7.95) < 0.6 or (xx > 54 and (yy < 1.6 or 15.0 < yy < 18.0)):
                continue
            r5_plant("marigold", xx + RNG.uniform(-0.12, 0.12), float(yy) + RNG.uniform(-0.12, 0.12), 0.02, "SITE_B_万寿菊",
                     None, RNG.uniform(0.85, 1.25), 3, label_zh="万寿菊", float_ok=True)
    # 床脚和栅栏根的小草：让木框和碎石地的硬边软下来
    for x, y in beds:
        for k in range(4):                       # 小草长在菜床两头，不伸进床间小路
            r5_plant("tuft", x + RNG.uniform(-0.35, 0.35), y + (1.92 if k % 2 else -1.92), 0.02, "SITE_B_垄边小草", None,
                     RNG.uniform(0.6, 1.1), 0, float_ok=True)
    for k in range(90):
        side = k % 3
        px, py = ((RNG.uniform(44.4, 63.6), -1.7) if side == 0 else (63.65, RNG.uniform(2.0, 27.5)) if side == 1
                  else (RNG.uniform(44.4, 63.6), 27.7))
        r5_plant("tuft", px, py, 0.02, "SITE_B_垄边小草", None, RNG.uniform(0.8, 1.4), 0, float_ok=True)
    # 薰衣草带（东西横路两边）
    nlav = 0
    for yb in (4.55, 7.95):
        for x0_, x1_ in ((44.6, 52.1), (56.3, 63.4)):
            for x in np.arange(x0_, x1_, 0.42):
                r5_plant("lavender", float(x) + RNG.uniform(-0.07, 0.07), yb + RNG.uniform(-0.1, 0.1), 0.02, "SITE_B_薰衣草",
                         None, RNG.uniform(1.05, 1.4), 4, label_zh="薰衣草", float_ok=True)
                for dy in (-0.24, 0.24):      # 高精版多两行，更密
                    r5_obj("SITE_B_薰衣草", vmesh("lavender", 1 + nlav % 3, "hi"),
                           (float(x) + 0.2, yb + dy, 0.02), RNG.uniform(0, 360), RNG.uniform(0.8, 1.1), COLL_HI, label_zh="薰衣草",
                           float_ok=True)
                nlav += 1
    # 香草床：x 56.5~63.5、y 15.6~17.4（东南横路北边），砖边
    hb = kit.extrude_polygon(rect(56.5, 15.4, 63.5, 17.6), 0.0, 0.3, "白砖", "SITE_B_香草床砖边", coll,
                             holes=[list(reversed(rect(56.62, 15.52, 63.38, 17.48)))])
    kit.tag(hb, collide=True, label_zh="香草床")
    floor(rect(56.62, 15.52, 63.38, 17.48), 0.26, 0.2, "泥土", "SITE_B_香草床土", coll)
    for x in np.arange(57.0, 62.9, 0.48):
        r5_plant("tuft", float(x), 17.0, 0.26, "SITE_B_迷迭香", None, RNG.uniform(1.9, 2.5), 3, label_zh="迷迭香", float_ok=True)
        r5_plant("marigold", float(x) + 0.22, 16.2, 0.26, "SITE_B_百里香", None, RNG.uniform(0.9, 1.2), 3, label_zh="百里香和小花",
                 float_ok=True)
    # 丰收的样子：篮子里刚摘的番茄胡萝卜、两把喷壶
    r5_obj("SITE_B_菜篮", veg.build("basket", 1, "web", M, R5["T"]).data, (52.75, 1.75, 0.025), 35, 1.15, coll,
           label_zh="刚摘的番茄和胡萝卜", float_ok=True)
    r5_obj("SITE_B_菜园喷壶", veg.build("watering_can", 1, "web", M, R5["T"]).data, (52.95, 3.05, 0.025), 215, 1.15, coll,
           label_zh="喷壶", float_ok=True)
    r5_obj("SITE_B_菜园喷壶", veg.build("watering_can", 2, "web", M, R5["T"]).data, (57.75, 23.25, 0.025), 120, 1.1, coll,
           label_zh="喷壶", float_ok=True)
    # 温室：x 58.4~62.6、y 21.4~26.8（白框玻璃，砖基座 0.5，双坡玻璃顶，门朝西开着）
    build_greenhouse(coll)
    # 堆肥箱（三格木条箱，东南角）
    slat = kit.box((1.0, 0.03, 0.12), (0, 0, -60), None, "白橡木", "SITE_B_堆肥箱板", coll, anchor="bottom")
    PROTOS.append(slat)
    cx0, cy0 = 59.0, -1.75
    cpost = kit.box((0.06, 0.06, 1.0), (0, 0, -60), None, "胡桃木_深", "SITE_B_堆肥箱柱", coll, anchor="bottom")
    PROTOS.append(cpost)
    for k in range(4):
        x = cx0 + 1.05 * k
        for yy in (cy0, cy0 + 1.0):
            put(cpost, (x, yy, 0.025), 0, "SITE_B_堆肥箱柱", label_zh="堆肥箱")
        for j in range(7):
            o = put(slat, (x, cy0 + 0.5, 0.025 + j * 0.14), 90, "SITE_B_堆肥箱板", label_zh="堆肥箱")
            if j:
                kit.tag(o, float_ok=True)     # 钉在角柱上，板间留透气缝
    for k in range(3):
        for j in range(7):
            o = put(slat, (cx0 + 1.05 * k + 0.525, cy0, 0.025 + j * 0.14), 0, "SITE_B_堆肥箱板")
            if j:
                kit.tag(o, float_ok=True)
            if j < 3:
                o = put(slat, (cx0 + 1.05 * k + 0.525, cy0 + 1.0, 0.025 + j * 0.14), 0, "SITE_B_堆肥箱板")
                if j:
                    kit.tag(o, float_ok=True)
        kit.tag(kit.extrude_polygon(rect(cx0 + 1.05 * k + 0.03, cy0 + 0.03, cx0 + 1.05 * (k + 1) - 0.03, cy0 + 0.97), 0.025,
                                    0.35 + 0.2 * (k == 0), M["compost"], "SITE_B_堆肥", coll), label_zh="堆肥")
    # 雨水桶（接温室落水）
    rb = proto([kit.lathe([(0, 0), (0.3, 0), (0.34, 0.45), (0.3, 0.9), (0, 0.9)], 36, (0, 0, 0.3), None, M["barrel"], "桶"),
                kit.cylinder(0.31, 0.03, (0, 0, 1.2), None, M["cab_dark"], "盖", segments=36),
                kit.cylinder(0.02, 0.1, (0.33, 0, 0.45), (0, 90, 0), "黄铜_拉丝", "水龙头", segments=8)] +
               [kit.box((0.6, 0.06, 0.3), (0, s * 0.25, 0.15), None, "白砖", "垫砖") for s in (-1, 1)],
               "SITE_B_雨水桶", None)
    put(rb, (63.2, 21.2, 0.025), 180, "SITE_B_雨水桶", label_zh="雨水桶（接温室落水，浇菜用）", collide=True)
    put(wheelbarrow(), (55.8, 0.6, 0.025), 200, "SITE_B_菜园独轮车", label_zh="独轮车", collide=True)
    # 稻草人：西南块中间那张菜床北头
    build_scarecrow(coll, 51.0, 9.6)
    # 菜园入口：两条路进来处一对木拱门（攀爬玫瑰用叶面）
    log("菜床 %d 张" % len(beds))


def build_greenhouse(coll):
    x0, x1, y0, y1 = 58.4, 62.6, 21.4, 26.8
    zb, ze, zr = 0.55, 2.0, 2.85
    d0, d1 = (y0 + y1) / 2 - 0.5, (y0 + y1) / 2 + 0.5   # 西墙门洞
    t = 0.12
    kit.tag(kit.extrude_polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, d1), (x0 + t, d1), (x0 + t, y1 - t), (x1 - t, y1 - t),
                                 (x1 - t, y0 + t), (x0 + t, y0 + t), (x0 + t, d0), (x0, d0)], 0.0, zb, "白砖", "SITE_B_温室砖基", coll),
            collide=True, role="wall", label_zh="温室砖基座")
    floor(rect(x0 + 0.12, y0 + 0.12, x1 - 0.12, y1 - 0.12), 0.03, 0.03, "石板铺地", "SITE_B_温室地面", coll)
    frm = "漆_白_半光"
    fw = 0.05
    ps = []
    xm_ = (x0 + x1) / 2
    # 立柱（长边每 0.9 一根，短边每 0.7）
    for x in np.linspace(x0 + 0.03, x1 - 0.03, 6):
        for y in (y0 + 0.03, y1 - 0.03):
            ps.append(kit.box((fw, fw, ze - zb), (float(x), y, (zb + ze) / 2), None, frm, "柱"))
    for y in np.linspace(y0 + 0.03, y1 - 0.03, 7):
        for x in (x0 + 0.03, x1 - 0.03):
            if x < xm_ and abs(y - (y0 + y1) / 2) < 0.05:
                continue                                  # 门正中不立柱
            ps.append(kit.box((fw, fw, ze - zb), (x, float(y), (zb + ze) / 2), None, frm, "柱"))
    for y in (d0, d1):                                    # 门框柱落到地
        ps.append(kit.box((fw, fw, ze), (x0 + 0.03, y, ze / 2), None, frm, "柱"))
    for z in (zb + 0.02, 1.3, ze):
        for x0_, y0_, x1_, y1_ in ((x0, y0 + 0.03, x1, y0 + 0.03), (x0, y1 - 0.03, x1, y1 - 0.03),
                                   (x0 + 0.03, y0, x0 + 0.03, y1), (x1 - 0.03, y0, x1 - 0.03, y1)):
            L = math.hypot(x1_ - x0_, y1_ - y0_)
            if x0_ == x1_ and x0_ < xm_ and z < ze:       # 西边的低横档在门这一格断开
                for ya, yb in ((y0_, d0), (d1, y1_)):
                    ps.append(kit.box((yb - ya, fw, fw), (x0_, (ya + yb) / 2, z), 90, frm, "梁"))
                continue
            ps.append(kit.box((L, fw, fw), ((x0_ + x1_) / 2, (y0_ + y1_) / 2, z), 0 if y0_ == y1_ else 90, frm, "梁"))
    # 屋脊沿 Y，两坡玻璃，椽每 0.6
    xm = (x0 + x1) / 2
    ps.append(kit.box((fw, y1 - y0 + 0.1, 0.08), (xm, (y0 + y1) / 2, zr), None, frm, "脊"))
    half = (x1 - x0) / 2
    rl = math.hypot(half, zr - ze)
    ang = math.degrees(math.atan2(zr - ze, half))
    for y in np.linspace(y0 + 0.03, y1 - 0.03, 10):
        for s in (-1, 1):
            ps.append(kit.box((rl, fw, fw), (xm + s * half / 2, float(y), (ze + zr) / 2), (0, s * ang, 0), frm, "椽"))
    gh = join(ps, "SITE_B_温室框架", coll, role="window", label_zh="白框小玻璃温室", collide=True)
    # 玻璃
    gl = []
    for x0_, y0_, x1_, y1_ in ((x0, y0, x1, y0), (x0, y1, x1, y1)):
        gl.append(kit.box((x1_ - x0_ - 0.06, 0.008, ze - zb - 0.04), ((x0_ + x1_) / 2, y0_ + (0.03 if y0_ == y0 else -0.03), (zb + ze) / 2),
                          None, "玻璃_清", "玻璃"))
    gl.append(kit.box((0.008, y1 - y0 - 0.06, ze - zb - 0.04), (x1 - 0.03, (y0 + y1) / 2, (zb + ze) / 2), None, "玻璃_清", "玻璃"))
    # 西面（门这一面）留门洞 0.9，在 y 中间
    ym = (y0 + y1) / 2
    for ya, yb in ((y0, ym - 0.5), (ym + 0.5, y1)):
        gl.append(kit.box((0.008, yb - ya - 0.06, ze - zb - 0.04), (x0 + 0.03, (ya + yb) / 2, (zb + ze) / 2), None, "玻璃_清", "玻璃"))
    for s in (-1, 1):
        gl.append(kit.box((rl, y1 - y0 - 0.04, 0.008), (xm + s * half / 2, ym, (ze + zr) / 2 + 0.03), (0, s * ang, 0), "玻璃_清",
                          "顶玻璃"))
    # 山墙三角玻璃
    for y in (y0 + 0.03, y1 - 0.03):
        bm = bmesh.new()
        vs = [bm.verts.new((xx, y, zz)) for xx, zz in ((x0 + 0.05, ze), (x1 - 0.05, ze), (xm, zr - 0.04))]
        bm.faces.new(vs)
        me = bpy.data.meshes.new("山墙玻璃")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("山墙玻璃", me)
        kit._coll(None).objects.link(ob)
        mat.apply(ob, "玻璃_清")
        kit.uv_world_box(ob)
        gl.append(ob)
    join(gl, "SITE_B_温室玻璃", coll, role="glass", label_zh="温室玻璃")
    # 温室门（开着，白框玻璃门扇）
    dps = [kit.box((0.98, 0.04, 0.05), (0.49, 0, 0.03), None, frm, "框"), kit.box((0.98, 0.04, 0.05), (0.49, 0, 1.90), None, frm, "框"),
           kit.box((0.05, 0.04, 1.90), (0.025, 0, 0.965), None, frm, "框"), kit.box((0.05, 0.04, 1.90), (0.955, 0, 0.965), None, frm, "框"),
           kit.box((0.88, 0.008, 1.80), (0.49, 0, 0.965), None, "玻璃_清", "玻璃")]
    d = join(dps, "SITE_B_温室门", coll, anim="door", role="door", clickable=True, collide=True, label_zh="温室门（开着）", float_ok=True,
             x_open_deg=90, x_closed_yaw=90, x_state="open")
    d.location = (x0 + 0.02, d0 + 0.01, 0.03)
    d.rotation_euler = (0, 0, math.radians(180))          # 开着朝西；关上是 90°
    # 里面：育苗架两层 + 小花盆
    for y in (y0 + 0.5, y1 - 0.5):
        sh = [kit.beveled_box((2.6, 0.5, 0.04), (0, 0, z), None, "白橡木", "层板", anchor="bottom", width=0.004) for z in (0.45, 0.85)]
        sh += [kit.box((0.04, 0.04, 0.9), (x, yy, 0.45), None, "白橡木", "腿") for x in (-1.25, 1.25) for yy in (-0.2, 0.2)]
        o = join(sh, "SITE_B_育苗架", coll, label_zh="育苗架")
        o.location = (xm + 0.3, y, 0.03)
        for k in range(6):
            p_ = kit.place("planter_pot_clay", (xm - 0.8 + 0.42 * k, y, 0.03 + 0.89), 0, 0.42, coll=COLL_HI, name="SITE_B_育苗盆")
            bpy.context.view_layer.update()
            ztop = max((p_.matrix_world @ Vector(c_)).z for c_ in p_.bound_box)
            put(LETTUCE_SMALL[0], (xm - 0.8 + 0.42 * k, y, ztop - 0.03), RNG.uniform(0, 360), "SITE_B_苗", scale=0.55,
                coll=COLL_HI, label_zh="菜苗")
        # 网页：两层架子上的盆栽
        for k in range(6):
            for z_, dx_ in ((0.92, 0.0), (0.52, 0.2)):
                r5_obj("SITE_B_网页育苗盆", vmesh("seedling_pot", 4 + (k + int(z_ * 10)) % 4, "web"),
                       (xm - 0.8 + 0.42 * k + dx_ * 0.5, y, z_ - 0.035), RNG.uniform(0, 360), 0.95, COLL_WEB, float_ok=True)
    for k, (px, py) in enumerate(((x1 - 0.55, ym - 1.25), (x1 - 0.55, ym), (x1 - 0.55, ym + 1.25))):
        r5_obj("SITE_B_温室盆栽", vmesh("seedling_pot", 5 + k, "web"), (px, py, 0.03), 40 * k, 2.3, coll, label_zh="盆栽",
               float_ok=True)
        r5_obj("SITE_B_温室盆栽番茄", vmesh("tomato", 1 + k, "web"), (px, py, 0.34), 70 * k, 0.8, coll, label_zh="盆栽番茄",
               float_ok=True)
    kit.light("point", (xm, ym, 2.3), 30, 3000, 0.1, name="SITE_B_温室灯", coll=coll, web_role="night_light")


LETTUCE_SMALL = []


def build_scarecrow(coll, x, y):
    tube_r = 0.03
    # 第三版：旧衬衫是下摆张开的圆台（不是方块），两只袖筒套在横杆上、袖口和领口、腰上、裤脚冒出稻草把，
    # 麻布头缝着线眼睛和歪嘴，宽檐草帽带一圈布带，衬衫上打两块补丁，腰上系草绳
    ps = [kit.cylinder(tube_r, 2.1, (0, 0, -0.4), None, "白橡木", "立杆", segments=8),
          kit.cylinder(tube_r * 0.8, 1.4, (-0.7, 0, 1.25), (0, 90, 0), "白橡木", "横杆", segments=8),
          kit.lathe([(0.0, 0.72), (0.27, 0.72), (0.25, 0.85), (0.2, 1.15), (0.15, 1.3), (0.06, 1.36), (0.0, 1.36)], 10, (0, 0, 0),
                    None, M["shirt"], "衬衫"),
          kit.lathe([(0.0, 0.3), (0.2, 0.3), (0.21, 0.55), (0.24, 0.74), (0.0, 0.74)], 10, (0, 0, 0), None, M["jeans"], "裤子"),
          kit.cylinder(0.25, 0.03, (0, 0, 0.74), None, M["straw"], "草绳", segments=10),
          kit.lathe([(0, 0), (0.12, 0.02), (0.15, 0.12), (0.13, 0.25), (0.06, 0.3), (0, 0.31)], 12, (0, 0, 1.36), None, M["burlap"],
                    "头"),
          kit.lathe([(0, 0), (0.36, 0.0), (0.37, 0.025), (0.3, 0.03), (0.15, 0.04), (0.14, 0.16), (0.1, 0.2), (0, 0.2)], 18,
                    (0, 0, 1.6), None, M["straw"], "草帽"),
          kit.cylinder(0.145, 0.035, (0, 0, 1.64), None, M["shirt"], "帽带", segments=14),
          kit.box((0.035, 0.012, 0.012), (-0.05, -0.145, 1.52), (0, 45, 0), "漆金属_黑", "缝线眼"),
          kit.box((0.035, 0.012, 0.012), (-0.05, -0.145, 1.52), (0, -45, 0), "漆金属_黑", "缝线眼"),
          kit.box((0.035, 0.012, 0.012), (0.05, -0.145, 1.52), (0, 45, 0), "漆金属_黑", "缝线眼"),
          kit.box((0.035, 0.012, 0.012), (0.05, -0.145, 1.52), (0, -45, 0), "漆金属_黑", "缝线眼"),
          kit.box((0.1, 0.012, 0.01), (0.0, -0.14, 1.44), (0, 8, 0), "漆金属_黑", "缝线嘴"),
          kit.box((0.12, 0.01, 0.1), (0.08, -0.215, 1.0), (0, 6, 0), M["burlap"], "补丁"),
          kit.box((0.08, 0.01, 0.08), (-0.1, -0.19, 1.18), (0, -10, 0), M["jeans"], "补丁")]
    for s in (-1, 1):
        ps.append(kit.cylinder(0.075, 0.42, (s * 0.12, 0, 1.25), (0, s * 90, 0), M["shirt"], "袖筒", segments=8))
        # 袖口稻草手：一把 7 根往外散开
        for k in range(7):
            a = math.radians(-30 + 10 * k)
            ps.append(kit.cylinder(0.006, 0.2, (s * 0.54, 0.03 * math.sin(a * 2), 1.25 + 0.03 * math.cos(a)),
                                   (0, s * (90 + 25 * math.sin(a)), math.degrees(a) * 0.6), M["straw"], "稻草手", segments=4))
        # 裤脚稻草
        for k in range(4):
            ps.append(kit.cylinder(0.005, 0.14, (s * 0.1 + 0.03 * (k - 1.5), 0.02 * (k % 2), 0.3), (180 + 15 * (k - 1.5), 0, 0),
                                   M["straw"], "稻草", segments=4))
    for k in range(6):          # 领口冒出的稻草
        a = 2 * math.pi * k / 6
        ps.append(kit.cylinder(0.005, 0.1, (0.05 * math.cos(a), 0.05 * math.sin(a), 1.34), (30 * math.sin(a), 30 * math.cos(a), 0),
                               M["straw"], "稻草", segments=4))
    o = join(ps, "SITE_B_稻草人", coll, label_zh="稻草人", clickable=True, collide=True)
    o.location = (x, y, 0.025 + 0.4)
    kit.tag(o, float_ok=True)


# =========================================================================== 草丛（高精）、东侧绿地
def build_greens(coll, coll_web, coll_hi):
    """车库东边、菜园东边的草地：几棵橡树（网页用远景版）、几丛灌木；高精版近景草丛。"""
    lod1 = import_parts(os.path.join(ROOT, "assets", "nature", "tree_oak_medium", "tree_oak_medium_lod1.glb"))
    web = [(decimated_copy(me, 0.2, me.name + "_网页远"), mw) for me, mw in lod1]
    pts = [(100.0, -30.0), (112.0, -60.0), (104.0, 8.0), (118.0, -8.0), (96.0, -92.0), (120.0, -95.0)]
    for i, (x, y) in enumerate(pts):
        rot = RNG.uniform(0, 360)
        sc = RNG.uniform(0.85, 1.0)          # 树高要在本块 z 上限 12 m 以内
        T = Matrix.Translation((x, y, -0.01)) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Scale(sc, 4)
        for j, (me, mw) in enumerate(web):
            o = bpy.data.objects.new("SITE_B_橡树远景_%d" % j, me)
            coll_web.objects.link(o)
            o.matrix_world = T @ mw
            kit.tag(o, label_zh="橡树", float_ok=True)
        kit.place("tree_oak_medium", (x, y, -0.01), rot, sc, coll=coll_hi, name="SITE_B_橡树", label_zh="橡树")
    # 灌木：沿车库北墙和停车场南绿带
    for i, (x, y) in enumerate([(62.0, -12.8), (66.0, -12.6), (70.0, -12.9), (86.0, -12.8), (62.0, -74.5), (74.0, -74.8),
                                (90.0, -74.0), (90.0, -48.0)]):
        kit.place("shrub_bush_ez", (x, y, -0.02), RNG.uniform(0, 360), RNG.uniform(0.7, 0.95), coll=coll_hi, name="SITE_B_灌木",
                  label_zh="灌木")
    # 近景草丛（高精）：停车场机位前、菜园西边、车库门前两侧
    rng = np.random.default_rng(9)
    n = 0
    for (cx, cy), R, k in (((54.0, -80.0), 10.0, 2500), ((46.0, 26.0), 6.0, 800), ((50.0, -40.0), 7.0, 900)):
        r = R * np.sqrt(rng.uniform(0, 1, k))
        a = rng.uniform(0, 2 * np.pi, k)
        for x, y in zip(cx + r * np.cos(a), cy + r * np.sin(a)):
            x, y = float(x), float(y)
            if not (42.6 < x < 129.4 and -110.4 < y < 29.4) or HARD(x, y):
                continue
            kit.place("grass_clump", (x, y, 0.0), float(rng.uniform(0, 360)), float(rng.uniform(0.42, 0.75)), coll=coll_hi,
                      name="SITE_B_草丛")
            n += 1
    log("高精草丛 %d" % n)


def HARD(x, y):
    """硬质面（铺装、车库、菜园、停车场）里面不撒草。"""
    boxes = [(42, -64.5, 58.5, -57.5), (42, -28.5, 60.5, -21.5), (51.5, -37, 60.5, -13), (42, -56.5, 61.5, -53.5),
             (57.5, -77, 92.5, -45.5), (59.5, -36.5, 86.5, -13.5), (43.5, -2.5, 64.5, 28.5), (79.8, -14, 82.2, -5.5)]
    return any(a <= x <= c and b <= y <= d for a, b, c, d in boxes)


# =========================================================================== 网页版贴图瘦身（压缩试点第五节）
TRIM = (("SITE_B_尖头栅栏", 0.55), ("SITE_B_车库窗", 0.55), ("SITE_B_抬高菜床", 0.55), ("SITE_B_充电桩", 0.35),
        ("SITE_B_老虎窗", 0.5), ("SITE_B_草地", 0.4), ("SITE_B_稻草人", 0.7), ("SITE_B_孩子自行车", 0.65), ("SITE_B_砖柱", 0.5), ("SITE_B_柱帽", 0.5), ("SITE_B_护柱", 0.65),
        ("SITE_B_橡树远景", 0.5), ("SITE_B_网页育苗盆", 0.45))
THIN = (("SITE_B_薰衣草", 3), ("SITE_B_万寿菊", 2), ("SITE_B_番茄", 5))     # 每 n 株去 1 株（两档网页一样）
SOLO = ("SITE_B_孩子自行车", "SITE_B_滑板车", "SITE_B_独轮车", "SITE_B_菜园独轮车", "SITE_B_稻草人", "SITE_B_车库门",
        "SITE_B_温室门")   # 游戏按名字找，各用各的网格，不做实例


def r5_trim(coll):
    done = {}
    cnt = {}
    for o in list(coll.all_objects):
        if o.type != "MESH":
            continue
        hit = [k for n, k in THIN if o.name.split(".")[0] == n]
        if hit:
            key = o.name.split(".")[0]
            cnt[key] = cnt.get(key, 0) + 1
            if cnt[key] % hit[0] == 0 and not o.get("x_grab"):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
        for pre, ratio in TRIM:
            if o.name.startswith(pre):
                if o.data.name not in done:
                    done[o.data.name] = decimated_copy(o.data, ratio, o.data.name + "_减") if tris_of(o.data) > 40 else o.data
                o.data = done[o.data.name]
                break


def r5_solo(coll):
    for o in coll.all_objects:
        if o.type == "MESH" and o.name.startswith(SOLO) and o.data.users > 1:
            o.data = o.data.copy()


def r6_patch(glb, mob):
    """导出以后直接改 glb 的几步（老爷车、停着的车、v6 车轮拆件菜园、v6b 花菜做真、v6e 小电车退回线上车身），重出不丢。顺序不能换；认不准件就报错停下。"""
    import subprocess
    tools = os.path.join(ROOT, "qa", "modules", CODE, "工具")
    tmp = glb + ".改中"
    for step in (("改老爷车.py",), ("改停车.py",), ("改v6.py", "手机" if mob else "电脑"),
                 ("改v6b.py", "手机" if mob else "电脑"),
                 ("改v6c.py", "手机" if mob else "电脑"),
                 ("改v6d.py", "手机" if mob else "电脑"),
                 ("改v6e.py", "手机" if mob else "电脑")):
        subprocess.run(["python3", os.path.join(tools, step[0]), glb, tmp] + list(step[1:]), check=True)
        os.replace(tmp, glb)
    log("改件七步做完 %s" % os.path.basename(glb))


def main():
    t0 = time.time()
    args = kit.parse_args([("code", CODE)])
    kit.reset_scene()
    os.makedirs(TEX, exist_ok=True)
    coll = kit.use(kit.collection(CODE))
    coll_web = kit.collection(CODE + "_网页", CODE)
    coll_hi = kit.collection(CODE + "_高精")
    global COLL_HI, COLL_WEB
    COLL_HI = coll_hi
    COLL_WEB = coll_web
    sprite = leaf_sprite()
    for o in list(bpy.data.objects):
        if o.name.startswith("boxwood_ball"):
            bpy.data.objects.remove(o, do_unlink=True)
    make_mats(sprite)
    r5_mats()
    log("贴图和材质好了 %.0f s" % (time.time() - t0))
    kit.use(coll)
    build_ground(coll)
    build_paving(coll)
    build_wall(coll)
    log("围墙好了 %.0f s" % (time.time() - t0))
    build_parking(coll, coll_web, coll_hi)
    kit.use(coll)
    build_safety(coll)
    log("停车场好了（含人车分流件） %.0f s" % (time.time() - t0))
    kit.use(coll)
    build_garage(coll, coll_web, coll_hi)
    log("车库好了 %.0f s" % (time.time() - t0))
    kit.use(coll)
    LETTUCE_SMALL.append(leafy("SITE_B_菜苗", 0.1, 0.1, M["leaf"]["生菜"], 3, 11))
    build_garden(coll)
    log("菜园好了 %.0f s" % (time.time() - t0))
    kit.use(coll)
    build_greens(coll, coll_web, coll_hi)
    kit.use(coll)
    # 删原型（都在 z=-60 的地下；链接复制共用它们的网格）
    for p in PROTOS:
        if p.name in bpy.data.objects:
            bpy.data.objects.remove(p, do_unlink=True)
    bpy.context.view_layer.update()

    r5_trim(coll)
    r5_solo(coll)
    kit.tag_all(coll, module=CODE, level="SITE")
    kit.tag_all(coll_hi, module=CODE, level="SITE")
    st = kit.stats(coll)
    st_hi = kit.stats(coll_hi)
    zc = kit.zone_check(coll, CODE)
    zc_hi = kit.zone_check(coll_hi, CODE)
    fl = kit.floating_check(coll)
    fl_hi = kit.floating_check(coll_hi)
    log("网页三角 %d（去重 %d），高精集合三角 %d；越界 %d/%d；悬空 %d/%d" % (
        st["tris_total"], st["tris_unique"], st_hi["tris_total"], len(zc["outside"]), len(zc_hi["outside"]), len(fl), len(fl_hi)))
    for o in zc["outside"][:25]:
        log("  越界：%s" % o)
    for o in zc_hi["outside"][:10]:
        log("  越界(高精)：%s" % o)
    for o in fl[:25]:
        log("  悬空：%s" % o)
    for o in fl_hi[:10]:
        log("  悬空(高精)：%s" % o)
    grp = {}
    for o in coll.all_objects:
        if o.type == "MESH":
            k = o.name.split(".")[0].rstrip("0123456789_")
            grp[k] = grp.get(k, 0) + tris_of(o.data)
    for k, v in sorted(grp.items(), key=lambda x: -x[1])[:25]:
        log("   面数 %-24s %d" % (k, v))

    coll_web.hide_render = True
    kit.save_blend(os.path.join(OUT, CODE + ".blend"))
    info = info_m = st_m = None
    kept = flat = None
    if not args.no_export:
        R5["ratio"] = r5_textured_ratio(coll)
        log("贴图：材质 %.0f%%、面积 %.1f%%" % (R5["ratio"][0] * 100, R5["ratio"][1] * 100))
        R5["miss_d"] = r5_keep_names(coll, CODE + ".glb")
        kept, flat = r5_web_textures(coll), []
        info = kit.export_glb(os.path.join(OUT, CODE + ".glb"), coll, root=CODE)
        r6_patch(os.path.join(OUT, CODE + ".glb"), False)
        # 手机版：电脑档有的件一样不少、不自动减面（硬件面积和圆的段数都照电脑档）；只有菜叶和树换成手机网格
        mm = {}                                   # 手机档分网格的办法照电脑档：单独的还单独（名字不丢），成批的还成批
        for o, me in MOB:
            try:
                _n = o.name
            except ReferenceError:
                continue
            if me is not None:
                k = (o.data.name, me.name)
                if k not in mm:
                    mm[k] = me.copy()
                o.data = mm[k]
        r5_solo(coll)
        kit.tag_all(coll, module=CODE, level="SITE")
        R5["miss_m"] = r5_keep_names(coll, CODE + "-手机.glb")
        r5_web_textures(coll, mobile=True)
        st_m = kit.stats(coll)
        log("手机版三角 %d" % st_m["tris_total"])
        info_m = kit.export_glb(os.path.join(OUT, CODE + "-手机.glb"), coll, root=CODE)
        r6_patch(os.path.join(OUT, CODE + "-手机.glb"), True)

    texs = {f: round(os.path.getsize(os.path.join(TEX, f)) / 1e6, 3) for f in sorted(os.listdir(TEX)) if f.endswith(".png")}
    import resource
    res = dict(code=CODE, time=time.strftime("%Y-%m-%d %H:%M:%S"),
               tris_web_desktop=st["tris_total"], tris_web_desktop_unique=st["tris_unique"],
               tris_mobile=(st_m or {}).get("tris_total"), tris_hi_extra=st_hi["tris_total"],
               budget=dict(desktop=WEB_TRI_BUDGET, mobile=MOB_TRI_BUDGET),
               materials=st["materials"], n_materials=st["n_materials"], n_images=st["n_images"],
               lights=st["lights"], placeholders=st["placeholders"] + st_hi["placeholders"],
               zone_check=zc, zone_check_hi=zc_hi, floating=fl, floating_hi=fl_hi,
               own_textures_mb=texs, shared_textures=["SITE_A_tex/SITE_A_围墙铁艺.png", "SITE_A_tex/SITE_A_透景窗铁艺.png"],
               glb=info, glb_mobile=info_m, blend=os.path.join(OUT, CODE + ".blend"), warnings=list(kit.WARNINGS),
               tri_groups=dict(sorted(grp.items(), key=lambda x: -x[1])[:30]),
               web_kept_textured_materials=kept, web_flattened_materials=flat,
               textured_ratio=R5.get("ratio"), names_missing=(R5.get("miss_d"), R5.get("miss_m")),
               peak_rss_gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2),
               seconds=round(time.time() - t0))
    with open(os.path.join(OUT, CODE + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    log("本进程峰值内存 %.2f GB，用时 %d s" % (res["peak_rss_gb"], res["seconds"]))
    log("完成：网页 %d 三角，手机 %s，越界 %d，悬空 %d，替身 %d" % (
        st["tris_total"], (st_m or {}).get("tris_total"), len(zc["outside"]), len(fl), len(res["placeholders"])))


main()

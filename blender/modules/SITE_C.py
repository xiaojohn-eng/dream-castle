# -*- coding: utf-8 -*-
"""
SITE_C.py —— 梦想城堡别墅 · 后花园与加料小品（第 2 版第 2 波，总图改动）

范围：总图 modules[SITE_C].zones（13 块）。照改动：正门平台、E8 南墙根（y −4 到外墙皮、x −20.5~20.5）
     归 SITE_A，本块扣掉不建；本块范围里的外门门外平台和缓坡照做；泳池挑出段本体归 ROOF，本块只做下方地面。
内容：大草坪、玫瑰花境（玫瑰拱门、黄杨边篱、薰衣草）、白桦林萤火虫木栈道（夜景萤火虫灯）、果园和橡树树屋
     （离地 2.5 m、带护栏楼梯、绳网吊桥、第二个观景台）、40×40 m 绿篱迷宫（篱高 1.6、中心小凉亭）、
     蝴蝶花园和玻璃蝴蝶屋、西花园草坡、宠物院（猫的一半加顶网）、围墙内侧绿篱、服务车道北段和堆肥点、
     客厅外平台（泳池挑出段下方）、阳台下方地面、外门门外平台和缓坡、围墙北段（西墙 y>−4、北墙、东墙 y>30）、
     其余空地的庄园大树。

两套：
  SITE_C（导出网页）= 共用物体 + SITE_C_网页（绿篱薄板+顶面、低面树、限量花、少量蝴蝶萤火虫）
  SITE_C_高精（只进 .blend 给 Cycles）= 真圆顶起伏绿篱体、全面数真树、成片玫瑰薰衣草草丛、全部蝴蝶萤火虫、庭院灯
  存 .blend 时 SITE_C_网页 不参与渲染。检查图另跑 SITE_C_qa.py（出模型和出图分开跑）。

跑法：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SITE_C.py"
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
from mathutils import Vector, noise  # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402
import parts    # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import SITE_C_garden as G      # noqa: E402
CODE = "SITE_C"
NAME_ZH = "后花园与加料小品"
OUT = os.environ.get("SITE_C_OUT") or os.path.join(ROOT, "blender", "out")
TEX = os.path.join(ROOT, "blender", "out", "SITE_C_tex")     # 真光看只认这里的贴图
SITE_A_TEX = os.path.join(ROOT, "blender", "out", "SITE_A_tex")      # 只读引用 SITE_A 已交的三张贴图（同图网页去重）
P = json.load(open(os.path.join(ROOT, "00-设计", "master_plan.json"), encoding="utf-8"))
OD = P["outdoor"]
GZ = {z["id"]: z for z in OD["garden"]["zones"]}
MOD = [m for m in P["modules"] if m["code"] == CODE][0]
WEB_TRI_BUDGET = 220000
MOB_TRI_BUDGET = 27000
CUR = {}
RNG = random.Random(20261222)
T0 = time.time()
E8_RECT = (-20.5, -6.0, 20.5, -0.3)   # 改动 归 SITE_A 的地块


def log(s):
    print("[SITE_C %5.1fs] %s" % (time.time() - T0, s), flush=True)


# =========================================================================== 几何小工具（照 SITE_A 抄）
def area(poly):
    n = len(poly)
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))


def ccw(poly):
    poly = [tuple(p[:2]) for p in poly]
    return poly if area(poly) > 0 else poly[::-1]


def densify(path, step, closed=False):
    pts = list(path) + ([path[0]] if closed else [])
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i][:2]), Vector(pts[i + 1][:2])
        L = (b - a).length
        n = max(1, int(math.ceil(L / step)))
        for k in range(n):
            q = a.lerp(b, k / n)
            out.append((q.x, q.y))
    if not closed:
        out.append(tuple(pts[-1][:2]))
    return out


def seg_dist(p, a, b):
    p, a, b = Vector(p[:2]), Vector(a[:2]), Vector(b[:2])
    ab = b - a
    t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (a + ab * t - p).length


def pl_dist(p, pl):
    return min(seg_dist(p, pl[i], pl[i + 1]) for i in range(len(pl) - 1))


def circle(c, r, n=48):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def strip_poly(cl, w):
    pts = [Vector((p[0], p[1])) for p in cl]
    n = len(pts)
    L, R = [], []
    for i in range(n):
        if i == 0:
            d = (pts[1] - pts[0]).normalized()
            off = Vector((-d.y, d.x)) * (w / 2)
        elif i == n - 1:
            d = (pts[-1] - pts[-2]).normalized()
            off = Vector((-d.y, d.x)) * (w / 2)
        else:
            d1 = (pts[i] - pts[i - 1]).normalized()
            d2 = (pts[i + 1] - pts[i]).normalized()
            n1 = Vector((-d1.y, d1.x))
            n2 = Vector((-d2.y, d2.x))
            b = (n1 + n2).normalized()
            off = b * (w / 2 / max(b.dot(n1), 0.3))
        L.append(pts[i] + off)
        R.append(pts[i] - off)
    return ccw([(p.x, p.y) for p in L] + [(p.x, p.y) for p in reversed(R)])


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def in_rect(p, r, m=0.0):
    return r[0] - m <= p[0] <= r[2] + m and r[1] - m <= p[1] <= r[3] + m


def simplify_line(pts):
    """去掉共线的中间点。"""
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = Vector(out[-1]), Vector(pts[i]), Vector(pts[i + 1])
        u, v = b - a, c - b
        if u.length < 1e-6 or v.length < 1e-6:
            continue
        if abs(u.x * v.y - u.y * v.x) / (u.length * v.length) > 2e-3:
            out.append(pts[i])
    out.append(pts[-1])
    return out


# =========================================================================== 本块范围（套 E4/E8）
def build_zones():
    zs = [[tuple(p) for p in z["polygon"]] for z in MOD["zones"]]

    def near(poly, q):
        return min(range(len(poly)), key=lambda i: (poly[i][0] - q[0]) ** 2 + (poly[i][1] - q[1]) ** 2)
    z3 = zs[3]
    assert abs(z3[0][0] + 77) < 1e-6 and abs(z3[0][1] + 4) < 1e-6, "第 4 块范围起点变了"
    j = near(z3, (-20.483, -1.456))
    zs[3] = [z3[0], (-20.5, -4.0)] + z3[j:]
    z7 = zs[7]
    j84 = near(z7, (20.483, -1.456))
    j92 = near(z7, (42.0, -4.0))
    zs[7] = z7[:j84 + 1] + [(20.5, -4.0)] + z7[j92:]
    keep = [z for i, z in enumerate(zs) if i not in (4, 9)]   # 第 5、10 块整块在 正门平台里
    return keep


ZONES = build_zones()
ZBB = [(min(p[0] for p in z), min(p[1] for p in z), max(p[0] for p in z), max(p[1] for p in z)) for z in ZONES]


def in_zone(x, y, tol=0.0):
    if E8_RECT[0] < x < E8_RECT[2] and E8_RECT[1] < y < E8_RECT[3]:
        return False
    for z, bb in zip(ZONES, ZBB):
        if bb[0] - 0.1 <= x <= bb[2] + 0.1 and bb[1] - 0.1 <= y <= bb[3] + 0.1:
            if plan.point_in_polygon((x, y), z, tol):
                return True
    return False


def in_zone_r(x, y, r):
    """圆心和周围 8 点都在本块范围里（树冠、物体不出界）。"""
    if not in_zone(x, y):
        return False
    for k in range(8):
        a = k * math.pi / 4
        if not in_zone(x + r * math.cos(a), y + r * math.sin(a)):
            return False
    return True


# =========================================================================== 贴图生成（numpy）
def save_png(arr, path):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def gen_birch(path):
    """白桦树皮（无缝）：一张代表树皮贴图的一个 UV 周期。白底带灰调，横向黑色皮孔，零星黑斑。"""
    rng = np.random.default_rng(11)
    W, H = 512, 1024
    out = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    base = 0.80 + 0.06 * np.sin(yy / H * 2 * np.pi * 3 + np.sin(xx / W * 2 * np.pi) * 0.8)
    out[:] = base[..., None] * np.array([1.0, 0.985, 0.95], np.float32)
    # 细碎灰调
    for _ in range(900):
        cx, cy = rng.integers(0, W), rng.integers(0, H)
        rw, rh = rng.integers(6, 40), rng.integers(2, 8)
        g = rng.uniform(-0.10, 0.04)
        out[(cy + np.arange(-rh, rh)[:, None]) % H, (cx + np.arange(-rw, rw)[None, :]) % W] += g
    # 横向皮孔（黑色细横纹）
    for _ in range(420):
        cx, cy = rng.integers(0, W), rng.integers(0, H)
        rw, rh = rng.integers(8, 70), rng.integers(1, 4)
        ii = np.arange(-rw, rw)
        jj = np.arange(-rh, rh + 1)
        prof = (1 - (ii / rw) ** 2)[None, :] * (1 - (jj / (rh + 1)) ** 2)[:, None]
        Y = (cy + jj[:, None]) % H
        X = (cx + ii[None, :]) % W
        out[Y, X] = out[Y, X] * (1 - 0.85 * prof[..., None]) + 0.06 * 0.85 * prof[..., None]
    # 黑斑（枝痕）
    for _ in range(26):
        cx, cy = rng.integers(0, W), rng.integers(0, H)
        r = rng.integers(10, 26)
        jj, ii = np.mgrid[-r:r, -2 * r:2 * r]
        m = ((ii / (2 * r)) ** 2 + (jj / r) ** 2) < 1
        Y = (cy + jj) % H
        X = (cx + ii) % W
        out[Y[m], X[m]] = 0.05
    rgba = np.concatenate([np.clip(out, 0, 1), np.ones((H, W, 1), np.float32)], axis=2)
    return save_png(rgba, path)


def gen_net(path):
    """绳网（菱形网眼 0.1 m），一张代表 0.4 m × 0.4 m，带透明。"""
    N = 512
    s = 0.4 / N
    X, Y = np.meshgrid((np.arange(N) + 0.5) * s, (np.arange(N) + 0.5) * s)
    a = ((X + Y) % 0.1) - 0.05
    b = ((X - Y) % 0.1) - 0.05
    rope = (np.abs(a) < 0.0055) | (np.abs(b) < 0.0055)
    knot = (np.abs(a) < 0.009) & (np.abs(b) < 0.009)
    sh = 0.55 + 0.25 * np.cos(np.minimum(np.abs(a), np.abs(b)) / 0.0055 * 1.4).clip(0, 1)
    rgba = np.zeros((N, N, 4), np.float32)
    rgba[..., 0] = 0.78 * sh
    rgba[..., 1] = 0.68 * sh
    rgba[..., 2] = 0.50 * sh
    rgba[..., 3] = (rope | knot).astype(np.float32)
    return save_png(rgba, path)


def _load_px(path, size):
    """读图缩到 size（方块平均），返回 [size,size,3]。"""
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(h, w, 4)[..., :3]
    k = w // size
    return a[:size * k, :size * k].reshape(size, k, size, k, 3).mean(axis=(1, 3))


def _write_img(path, rgb, noncolor=False):
    h, w = rgb.shape[:2]
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = np.clip(rgb, 0, 1)
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = path
    im.file_format = "JPEG"
    im.save()
    bpy.data.images.remove(im)


def add_relief(m, stem, rough, strength=1.0):
    """按颜色图补法线图和粗糙度图（已经接了的不动）。暗处当凹、当更糙。图缩到 1024。"""
    nt = m.node_tree
    b = _bsdf(m)
    tx = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image), None)
    need_n, need_r = not b.inputs["Normal"].is_linked, not b.inputs["Roughness"].is_linked
    if tx is None or not (need_n or need_r):
        return
    w, h = tx.image.size
    a = np.empty(w * h * 4, np.float32)
    tx.image.pixels.foreach_get(a)
    g = a.reshape(h, w, 4)[..., :3] @ np.array([0.3, 0.55, 0.15], np.float32)
    f = max(1, max(w, h) // 1024)
    g = g[: h - h % f, : w - w % f].reshape(h // f, f, w // f, f).mean((1, 3))

    def plug(path, sock, normal=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        if tx.inputs["Vector"].is_linked:
            nt.links.new(tx.inputs["Vector"].links[0].from_socket, t.inputs["Vector"])
        if normal:
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.6
            nt.links.new(t.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], sock)
        else:
            nt.links.new(t.outputs["Color"], sock)
    if need_n:
        n = np.stack([-np.gradient(g, axis=1) * 4 * strength, -np.gradient(g, axis=0) * 4 * strength, np.ones_like(g)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        p = os.path.join(TEX, stem + "_法线.jpg")
        _write_img(p, n * 0.5 + 0.5, True)
        plug(p, b.inputs["Normal"], True)
    if need_r:
        p = os.path.join(TEX, stem + "_粗糙度.jpg")
        _write_img(p, np.repeat(np.clip(rough + (0.5 - g) * 0.2, 0, 1)[..., None], 3, axis=2), True)
        plug(p, b.inputs["Roughness"])


def drop_relief(m):
    """手机档不带法线、粗糙度图。"""
    nt = m.node_tree
    b = _bsdf(m)
    for nm in ("Normal", "Roughness"):
        for lk in list(b.inputs[nm].links):
            nt.links.remove(lk)


def maps_mat(name, col, nrm, rgh, tile_m):
    """颜色、法线、粗糙度三张图，按米铺。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / tile_m, 1.0 / tile_m, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    def tex(path, noncolor):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        if noncolor:
            t.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    nt.links.new(tex(col, False).outputs["Color"], b.inputs["Base Color"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(nrm, True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    nt.links.new(tex(rgh, True).outputs["Color"], b.inputs["Roughness"])
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.06
    return m


def lawn_mat():
    """割草条纹的草坪：5.6 m 一张（两条 2.8 m），条纹里再带深浅斑。"""
    g = os.path.join(ROOT, "assets", "textures", "Grass001")
    col = np.tile(_load_px(os.path.join(g, "Grass001_color.jpg"), 256), (4, 4, 1))
    nrm = np.tile(_load_px(os.path.join(g, "Grass001_normal_gl.jpg"), 256), (4, 4, 1))
    rgh = np.tile(_load_px(os.path.join(g, "Grass001_rough.jpg"), 256), (4, 4, 1))
    y, x = np.mgrid[0:1024, 0:1024].astype(np.float32) / 1024.0
    tau = 2 * math.pi
    stripe = np.tanh(np.sin(tau * x) * 5.0)
    wob = (np.sin(tau * (2 * x + 3 * y)) + np.sin(tau * (5 * y - x) + 1.7) + np.sin(tau * (3 * x + 7 * y) + 4.1)) / 3.0
    fine = (np.sin(tau * (11 * x + 4 * y) + 2.0) * np.sin(tau * (6 * x - 13 * y)))
    f = 1.0 + 0.075 * stripe + 0.07 * wob + 0.04 * fine
    col = col * f[..., None] * np.array((0.86, 1.20, 0.62), np.float32)
    col[..., 0] *= 1.0 + 0.04 * np.clip(wob * 2, 0, 1)      # 偏黄的旧草斑
    pc, pn, pr = (os.path.join(TEX, "SITE_C_草坪_%s.jpg" % k) for k in ("颜色", "法线", "粗糙度"))
    _write_img(pc, col)
    _write_img(pn, nrm, True)
    _write_img(pr, np.clip(rgh * 0.3 + 0.72, 0, 1), True)
    return maps_mat("SITE_C_草坪", pc, pn, pr, 5.6)


def grain_maps():
    """刷漆木板的纹理（灰度底色再乘漆色）：竖向木纹 + 板缝。一套图几处共用。"""
    n = 512
    rng = np.random.default_rng(3)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    tau = 2 * math.pi
    h = np.zeros((n, n), np.float32)
    for k in (23, 41, 67):
        h += np.sin(tau * (k * x + 0.6 * np.sin(tau * (2 * y + k * 0.13)) + 0.3 * np.sin(tau * 3 * x))) / 3
    h = h * 0.5 + rng.normal(0, 0.18, (n, n)).astype(np.float32)
    seam = (np.abs(((x * 8) % 1.0) - 0.5) > 0.47).astype(np.float32)
    plank = (np.floor(x * 8) * 37 % 11) / 11.0
    col = 0.90 + 0.05 * h + 0.08 * (plank - 0.5) - 0.28 * seam
    gx = np.gradient(h - seam * 2.5, axis=1)
    gy = np.gradient(h - seam * 2.5, axis=0)
    nrm = np.stack([-gx * 1.2, -gy * 1.2, np.ones_like(h)], axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return col, nrm * 0.5 + 0.5, np.clip(0.62 + 0.1 * h + 0.2 * seam, 0, 1)


def painted(name, hexc, col, nrm, rgh):
    rgb = np.array([int(hexc[i:i + 2], 16) / 255.0 for i in (1, 3, 5)], np.float32)
    pc = os.path.join(TEX, name + "_颜色.jpg")
    pn, pr = os.path.join(TEX, "SITE_C_木纹_法线.jpg"), os.path.join(TEX, "SITE_C_木纹_粗糙度.jpg")
    _write_img(pc, col[..., None] * rgb)
    if not os.path.exists(pn):
        _write_img(pn, nrm, True)
        _write_img(pr, np.repeat(rgh[..., None], 3, axis=2), True)
    return maps_mat(name, pc, pn, pr, 1.2)


# =========================================================================== 材质
def _bsdf(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError("没有 BSDF：" + m.name)


def tinted(base, name, rgb):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = (mat.get(base) if isinstance(base, str) else base).copy()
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


def tex_mat(name, img_path, tile_m=None, cutoff=None, rough=0.8, metallic=0.0, spec=0.3, tint=None, bump=0.0):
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
        tt = tint if isinstance(tint, (tuple, list)) else (tint, tint, tint)
        mix.inputs[7].default_value = (tt[0], tt[1], tt[2], 1.0)
        nt.links.new(tx.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    if bump > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.03
        nt.links.new(tx.outputs["Color"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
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


def emit_mat(name, hexc, strength):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    b = _bsdf(m)
    c = mat.hex2lin(hexc)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = strength
    m["web_role"] = "lamp"
    return m


M = {}


def make_mats():
    os.makedirs(TEX, exist_ok=True)
    fol = os.path.join(SITE_A_TEX, "SITE_A_黄杨叶面.png")
    fence = os.path.join(SITE_A_TEX, "SITE_A_围墙铁艺.png")
    win = os.path.join(SITE_A_TEX, "SITE_A_透景窗铁艺.png")
    for f in (fol, fence, win):
        if not os.path.exists(f):
            raise RuntimeError("缺 SITE_A 贴图：" + f)
    birch = gen_birch(os.path.join(TEX, "SITE_C_白桦树皮.png"))
    net = gen_net(os.path.join(TEX, "SITE_C_绳网.png"))
    M["yew"] = tex_mat("SITE_C_紫杉叶面", fol, tile_m=0.5, rough=0.85, spec=0.2, tint=(1.05, 1.3, 0.78), bump=0.6)
    M["box"] = tex_mat("SITE_C_黄杨叶面", fol, tile_m=0.6, rough=0.85, spec=0.2, tint=(0.95, 1.0, 0.9), bump=0.5)
    M["crown"] = tex_mat("SITE_C_树冠叶面", fol, tile_m=1.6, rough=0.85, spec=0.2, tint=(0.85, 0.95, 0.75), bump=0.4)
    M["crown_b"] = tex_mat("SITE_C_白桦叶面", fol, tile_m=1.2, rough=0.85, spec=0.2, tint=(1.0, 1.08, 0.72), bump=0.4)
    M["crown_f"] = tex_mat("SITE_C_果树叶面", fol, tile_m=1.0, rough=0.85, spec=0.2, tint=(0.9, 1.0, 0.7), bump=0.4)
    M["crown_p"] = tex_mat("SITE_C_醉鱼草叶面", fol, tile_m=0.8, rough=0.85, spec=0.2, tint=(0.8, 0.85, 0.85), bump=0.4)
    M["fence"] = tex_mat("SITE_C_围墙铁艺", fence, cutoff=0.5, rough=0.45, metallic=0.6)
    M["window"] = tex_mat("SITE_C_透景窗铁艺", win, cutoff=0.5, rough=0.45, metallic=0.6)
    M["birch"] = tex_mat("SITE_C_白桦树皮", birch, rough=0.75, spec=0.3)
    M["net"] = tex_mat("SITE_C_绳网", net, tile_m=0.4, cutoff=0.5, rough=0.9)
    M["wire"] = tex_mat("SITE_C_铁丝网", net, tile_m=0.4, cutoff=0.5, rough=0.5, metallic=0.5, tint=(0.75, 0.82, 0.92))
    M["beige"] = tinted("石板铺地", "SITE_C_米黄石板", (1.0, 0.92, 0.74))
    M["svc"] = tinted("砾石路", "SITE_C_灰碎石", (0.72, 0.72, 0.72))
    M["firefly"] = emit_mat("SITE_C_萤火虫光", "#D8FF6A", 60.0)
    _bsdf(M["firefly"]).inputs["Base Color"].default_value = mat.hex2lin("#2E2B18")   # 白天看是深色小虫
    M["mushlamp"] = emit_mat("SITE_C_蘑菇灯光", "#FFD58A", 8.0)
    M["lantern"] = emit_mat("SITE_C_灯笼光", "#FFC878", 6.0)
    grain = grain_maps()
    M["roof_red"] = painted("SITE_C_红瓦漆", "#A84533", *grain)
    M["paint_blue"] = painted("SITE_C_浅蓝木漆", "#A9C4D1", *grain)
    M["paint_cream"] = painted("SITE_C_奶白木漆", "#F4EBD8", *grain)
    M["sisal"] = mat.paint("#C9B38A", 0.9, name="SITE_C_剑麻")
    M["rope"] = mat.paint("#B79E73", 0.9, name="SITE_C_麻绳")
    M["apple"] = mat.paint("#B3241C", 0.4, name="SITE_C_苹果红")
    M["pear"] = mat.paint("#D8C24A", 0.45, name="SITE_C_梨黄")
    M["buddleia"] = mat.paint("#7A4FA8", 0.7, name="SITE_C_醉鱼草紫")
    M["bloom_red"] = mat.paint("#B0203A", 0.55, name="SITE_C_藤本玫瑰红")
    M["bloom_pink"] = mat.paint("#E58AA6", 0.55, name="SITE_C_藤本玫瑰粉")
    M["soil"] = tinted("泥土", "SITE_C_堆肥土", (0.55, 0.45, 0.38))
    M["bowl"] = mat.paint("#4E7FA8", 0.35, name="SITE_C_狗碗蓝")
    M["stem"] = mat.paint("#3C6A2B", 0.7, name="SITE_C_花茎叶绿")
    M["rosebush"] = tex_mat("SITE_C_玫瑰叶丛", fol, tile_m=0.5, rough=0.8, spec=0.25, tint=(0.62, 0.78, 0.55), bump=0.5)
    M["lawn"] = lawn_mat()


# =========================================================================== 网格小工具
def mesh_from_bm(bm, name, mats, coll=None, smooth=False, **tags):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m if not isinstance(m, str) else mat.get(m))
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    if tags:
        kit.tag(o, **tags)
    return o


def vquad(p0, p1, z0, z1, name, m, u_per_m, u0=0.0, coll=None, v_per_m=None, **tags):
    bm = bmesh.new()
    a = bm.verts.new((p0[0], p0[1], z0))
    b = bm.verts.new((p1[0], p1[1], z0))
    c = bm.verts.new((p1[0], p1[1], z1))
    d = bm.verts.new((p0[0], p0[1], z1))
    f = bm.faces.new((a, b, c, d))
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    uvl = bm.loops.layers.uv.new("UVMap")
    vt = 1.0 if v_per_m is None else (z1 - z0) * v_per_m
    v0 = 0.0 if v_per_m is None else z0 * v_per_m
    uv = {a: (u0, v0), b: (u0 + L * u_per_m, v0), c: (u0 + L * u_per_m, v0 + vt), d: (u0, v0 + vt)}
    for lp in f.loops:
        lp[uvl].uv = uv[lp.vert]
    return mesh_from_bm(bm, name, [m], coll, **tags)


def hplate(poly, z, name, m, coll=None, uv_m=1.0, **tags):
    """水平单面薄板（世界 UV，1 UV = uv_m 米）。"""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, y in poly]
    f = bm.faces.new(vs)
    if f.normal.z < 0:
        f.normal_flip()
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp in f.loops:
        lp[uvl].uv = (lp.vert.co.x / uv_m, lp.vert.co.y / uv_m)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    return mesh_from_bm(bm, name, [m], coll, **tags)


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


def asset_mesh(asset_id):
    o = kit.place(asset_id, (0, 0, -60))
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    return me


def mesh_obj(name, me, loc, rot_deg=0.0, scale=1.0, coll=None, **tags):
    o = bpy.data.objects.new(name, me)
    kit._coll(coll).objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rot_deg))
    o.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    if tags:
        kit.tag(o, **tags)
    return o


def box_between(p0, p1, w, h, z0, m, name, coll=None, **tags):
    """两点之间的长条盒（水平），宽 w 高 h，底在 z0。"""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    o = kit.box((L, w, h), ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, z0), math.degrees(math.atan2(dy, dx)), m, name,
                coll, anchor="bottom")
    if tags:
        kit.tag(o, **tags)
    return o


def beam3d(a, b, w, m, name, coll=None, **tags):
    """任意两点之间的方截面杆（斜撑、椽子）。"""
    a, b = Vector(a), Vector(b)
    d = b - a
    L = d.length
    o = kit.box((w, w, L), (0, 0, 0), None, m, name, coll, anchor="bottom")
    o.location = a
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    if tags:
        kit.tag(o, **tags)
    return o


# =========================================================================== 绿篱（高精：真圆顶起伏体；网页：贴图薄板+顶面）
def hedge_profile(w, h, hi):
    hw = w / 2.0
    bt = min(0.05, w * 0.08)
    tw = hw - bt
    if not hi:
        return [(-hw, 0.0), (-tw, h), (tw, h), (hw, 0.0)]
    r = min(0.28, w * 0.38, h * 0.45)
    pts = []
    ns = max(2, int((h - r) / 0.16))
    for k in range(ns):
        z = (h - r) * k / ns
        pts.append((-hw + bt * z / h, z))
    cx = -tw + r
    for k in range(6):
        a = math.pi - (math.pi / 2) * k / 6
        pts.append((cx + r * math.cos(a), h - r + r * math.sin(a)))
    nt = max(1, int((2 * tw - 2 * r) / 0.16))
    for k in range(nt + 1):
        pts.append((-tw + r + (2 * tw - 2 * r) * k / nt, h))
    cx2 = tw - r
    for k in range(1, 7):
        a = math.pi / 2 - (math.pi / 2) * k / 6
        pts.append((cx2 + r * math.cos(a), h - r + r * math.sin(a)))
    for k in range(ns - 1, -1, -1):
        z = (h - r) * k / ns
        pts.append((hw - bt * z / h, z))
    return pts


def hedge_mesh(p0, p1, w, h, hi, ext=None, step=0.16, amp=0.05, z0=0.0, seed=0.0):
    """沿直线 p0→p1（两端各外延 ext，默认 w/2）的绿篱网格（bmesh），返回 bm。"""
    ext = w / 2 if ext is None else ext
    e0, e1 = ext if isinstance(ext, tuple) else (ext, ext)
    a, b = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    d = (b - a)
    L0 = d.length
    d.normalize()
    nrm = Vector((-d.y, d.x, 0))
    a = a - d * e0
    L = L0 + e0 + e1
    prof = hedge_profile(w, h, hi)
    np_ = len(prof)
    ns = max(1, int(math.ceil(L / step))) if hi else 1
    bm = bmesh.new()
    rows = []
    for k in range(ns + 1):
        s = L * k / ns
        row = []
        for j, (pa, pb) in enumerate(prof):
            q = a + d * s + nrm * pa + Vector((0, 0, pb + z0))
            if hi:
                # 沿截面外法线方向起伏（底边不动，免得悬空）
                ja, jb = prof[max(j - 1, 0)], prof[min(j + 1, np_ - 1)]
                tx, tz = jb[0] - ja[0], jb[1] - ja[1]
                nl = math.hypot(tx, tz) or 1.0
                on = (tz / nl, -tx / nl)            # 截面里朝外的法线（背向截面中心）
                if on[0] * pa + on[1] * (pb - h * 0.45) < 0:
                    on = (-on[0], -on[1])
                fz = min(1.0, pb / 0.25)
                end_f = min(1.0, s / 0.3, (L - s) / 0.3) if L > 0.7 else 0.5
                nv = noise.noise(q * 1.3 + Vector((seed, 0, 0))) * 0.7 + noise.noise(q * 4.7) * 0.35
                dd = amp * nv * fz * (0.4 + 0.6 * end_f)
                q = q + nrm * (on[0] * dd) + Vector((0, 0, on[1] * dd))
            row.append(bm.verts.new(q))
        rows.append(row)
    for k in range(ns):
        r0, r1 = rows[k], rows[k + 1]
        for j in range(np_ - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(list(rows[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def hedge_run(p0, p1, w, h, hi, m, name, coll, ext=None, z0=0.0, **tags):
    bm = hedge_mesh(p0, p1, w, h, hi, ext=ext, z0=z0, seed=RNG.uniform(0, 100))
    o = mesh_from_bm(bm, name, [m], coll, smooth=hi)
    kit.uv_world_box(o)
    kit.tag(o, role="hedge", collide=True, **tags)
    return o


HMOD = {}
HEDGE_UNIT = 2.5
HEDGE_N = [0, 0]


def hedge_module(w, h, hi, m, var):
    """标准绿篱段：沿 +X、核心长 2.5 m、两端各外延 w/2（盖住接头），原点在段中心。同参数共用一个网格（实例）。"""
    key = (round(w, 3), round(h, 3), hi, m.name, var)
    if key not in HMOD:
        bm = hedge_mesh((-HEDGE_UNIT / 2, 0), (HEDGE_UNIT / 2, 0), w, h, hi, ext=w / 2, seed=17.3 * var + 3.1)
        o = mesh_from_bm(bm, "SITE_C_绿篱段_%s_%d" % ("高精" if hi else "薄板", len(HMOD)), [m], None, smooth=hi)
        kit.uv_world_box(o)
        HMOD[key] = o.data
        bpy.data.objects.remove(o, do_unlink=True)
    return HMOD[key]


def hedge_both(p0, p1, w, h, name, coll_hi, coll_web, m, label, ext=None, z0=0.0, web=True):
    """一段直绿篱 = 若干标准段实例（长度不是 2.5 的倍数时按段等分，沿长度方向缩放 ±20% 内）。
    高精用真圆顶起伏体（3 种起伏变体随机，正反随机），网页用贴图薄板+顶面。"""
    a, b = Vector(p0), Vector(p1)
    L = (b - a).length
    if L < 0.2:
        return
    d = (b - a).normalized()
    n = max(1, int(round(L / HEDGE_UNIT)))
    u = L / n
    ang = math.degrees(math.atan2(d.y, d.x))
    for i in range(n):
        c = a + d * (u * (i + 0.5))
        var = RNG.randrange(3)
        flip = 180.0 if RNG.random() < 0.5 else 0.0
        o = mesh_obj(name, hedge_module(w, h, True, m, var), (c.x, c.y, z0), ang + flip, (u / HEDGE_UNIT, 1.0, 1.0),
                     coll_hi, role="hedge", collide=True, label_zh=label)
        HEDGE_N[0] += 1
        if web:
            mesh_obj(name + "_薄板", hedge_module(w, h, False, m, 0), (c.x, c.y, z0), ang, (u / HEDGE_UNIT, 1.0, 1.0),
                     coll_web, role="hedge", collide=True, label_zh=label)
            HEDGE_N[1] += 1


def hedge_loop(poly, w, h, name, coll_hi, coll_web, m, label, gaps=(), web=True):
    """沿多边形一圈绿篱，gaps=[(中心x, 中心y, 宽)] 留口（口在哪条边上自动判）。"""
    n = len(poly)
    for i in range(n):
        a, b = Vector(poly[i]), Vector(poly[(i + 1) % n])
        segs = [(0.0, 1.0)]
        L = (b - a).length
        for gx, gy, gw in gaps:
            g = Vector((gx, gy))
            if seg_dist(g, a, b) < 0.3:
                t = (g - a).dot(b - a) / (L * L)
                dt = gw / 2 / L
                nseg = []
                for s0, s1 in segs:
                    if t - dt > s0:
                        nseg.append((s0, min(s1, t - dt)))
                    if t + dt < s1:
                        nseg.append((max(s0, t + dt), s1))
                segs = nseg
        for k, (s0, s1) in enumerate(segs):
            if (s1 - s0) * L < 0.3:
                continue
            pa, pb = a.lerp(b, s0), a.lerp(b, s1)
            e0 = w / 2 if s0 == 0.0 else 0.0
            hedge_both(tuple(pa), tuple(pb), w, h, "%s_%d_%d" % (name, i, k), coll_hi, coll_web, m, label,
                       ext=(e0, 0.0), web=web)


# =========================================================================== 树（高精用真素材；网页用低面树）
TREE_HI = {}
TREE_WEB = {}


def tree_variants():
    """高精：白桦（白蜡网格换白桦皮、叶片提亮）、苹果树 / 梨树（中橡树网格加果子）、醉鱼草（灌木加紫花穗）。"""
    ash = asset_mesh("tree_ash_large")
    oakm = asset_mesh("tree_oak_medium")
    bush = asset_mesh("shrub_bush_ez")
    log("  白蜡材质：%s" % [m.name if m else None for m in ash.materials])
    # 白桦
    me = ash.copy()
    me.name = "SITE_C_白桦"
    for i, m in enumerate(me.materials):
        if m is None:
            continue
        nm = m.name.lower()
        if "bark" in nm or "trunk" in nm or "wood" in nm or "树皮" in m.name:
            me.materials[i] = M["birch"]
        else:
            me.materials[i] = tinted(m, "SITE_C_白桦叶_" + str(i), (1.0, 1.1, 0.75))
    if M["birch"] not in list(me.materials):
        # 认不出树皮槽：第一个槽当树皮
        me.materials[0] = M["birch"]
        log("  白桦：按第 0 槽当树皮")
    TREE_HI["birch"] = me
    # 果树
    for key, fm, nfr in (("apple", M["apple"], 70), ("pear", M["pear"], 55)):
        TREE_HI[key] = fruit_variant(oakm, key, fm, nfr)
    TREE_HI["oak_m"] = oakm
    TREE_HI["buddleia"] = spike_variant(bush)
    return TREE_HI


def leafy_points(me, n, zmin_frac=0.45, seed=3):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    zmax = co[:, 2].max()
    r = np.hypot(co[:, 0], co[:, 1])
    rmax = r.max()
    ok = (co[:, 2] > zmax * zmin_frac) & (r > rmax * 0.45)
    idx = np.where(ok)[0]
    rng = np.random.default_rng(seed)
    if len(idx) == 0:
        return []
    pick = rng.choice(idx, size=min(n, len(idx)), replace=False)
    return [tuple(co[i]) for i in pick]


def fruit_variant(base, key, fmat, n):
    bm = bmesh.new()
    bm.from_mesh(base)
    me = bpy.data.meshes.new("SITE_C_果树_" + key)
    mi = len(base.materials)
    for p in leafy_points(base, n, 0.35, seed=dict(apple=11, pear=29).get(key, 7)):
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.085,
                                   matrix=__import__("mathutils").Matrix.Translation(Vector(p) + Vector((0, 0, -0.08))))
    for f in bm.faces:
        if f.material_index == 0 and len(f.verts) == 3 and f.calc_area() < 0.01 and False:
            pass
    newf = [f for f in bm.faces if f.index < 0 or True]
    bm.to_mesh(me)
    bm.free()
    for m in base.materials:
        me.materials.append(m)
    me.materials.append(fmat)
    # 新加的果子面：顶点数在原网格之后
    nv0 = len(base.vertices)
    for p in me.polygons:
        if min(p.vertices) >= nv0:
            p.material_index = mi
    return me


def spike_variant(bush):
    bm = bmesh.new()
    bm.from_mesh(bush)
    nv0 = len(bush.vertices)
    import mathutils
    co = np.empty(len(bush.vertices) * 3, np.float32)
    bush.vertices.foreach_get("co", co)
    k = (co.reshape(-1, 3)[:, 2].max()) / 1.6          # 网格单位换算（素材高 1.6 m）
    for p in leafy_points(bush, 46, 0.55, seed=5):
        v = Vector(p)
        dirn = (Vector((v.x, v.y, 0)).normalized() * 0.45 + Vector((0, 0, 1))).normalized()
        # 花穗：一串由大到小的小圆球（醉鱼草的圆锥花序）
        for j in range(5):
            t = j / 4.0
            q = v + dirn * (0.035 + 0.05 * j) * k
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=(0.028 - 0.014 * t) * k,
                                       matrix=mathutils.Matrix.Translation(q))
    me = bpy.data.meshes.new("SITE_C_醉鱼草")
    bm.to_mesh(me)
    bm.free()
    for m in bush.materials:
        me.materials.append(m)
    me.materials.append(M["buddleia"])
    mi = len(bush.materials)
    for p in me.polygons:
        if min(p.vertices) >= nv0:
            p.material_index = mi
            p.use_smooth = True
    return me


TREE_TOP = 11.8      # 本块范围 z 上限 12（总图 zones），树顶压在 11.8 以下


def put_tree(kind, x, y, z, coll_hi, coll_web, label, scale=1.0, web=True, rot=None):
    return G.put_tree(kind, x, y, z, coll_hi, label=label, scale=scale, web=web, rot=rot)


# =========================================================================== 地面、草坡
def mound_h(x, y):
    cx, cy, rx, ry, h = -41.0, 5.0, 8.6, 8.6, 1.15
    u, v = (x - cx) / rx, (y - cy) / ry
    r = math.hypot(u, v)
    if r >= 1:
        return 0.0
    return h * (math.cos(math.pi * r) + 1) / 2


def build_ground(coll):
    for i, z in enumerate(ZONES):
        o = kit.polygon_floor(z, 0.0, 0.05, M["lawn"], "SITE_C_草地_%d" % i, coll)
        kit.tag(o, role="floor", collide=True, label_zh="草地")
    # 西花园草坡（改动外的一块小丘，边缘贴地）
    bm = bmesh.new()
    x0, y0, step, n = -49.8, -3.8, 0.45, 40
    V = {}
    for i in range(n + 1):
        for j in range(n + 1):
            x, y = x0 + i * step, y0 + j * step
            V[i, j] = (x, y, mound_h(x, y))
    vv = {}
    for i in range(n):
        for j in range(n):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if max(V[k][2] for k in q) < 0.004:
                continue
            fs = []
            for k in q:
                if k not in vv:
                    x, y, h = V[k]
                    vv[k] = bm.verts.new((x, y, h + 0.003))
                fs.append(vv[k])
            bm.faces.new(fs)
    o = mesh_from_bm(bm, "SITE_C_西花园草坡", [M["lawn"]], coll, smooth=True)
    kit.uv_world_box(o)
    kit.tag(o, role="floor", collide=True, label_zh="西花园草坡")


# =========================================================================== 小路
SURF = {"米黄石板": "beige", "砾石": "砾石路", "白色碎石": "砾石路", "木屑": "树皮覆盖土", "石板": "石板铺地"}
PATH_OVERRIDE = {
    "到迷宫入口": [(10, 31), (30, 45), (37.6, 56.25), (40, 56.25)],   # 末段正对绿拱门
    "到蝴蝶花园": [(30, 31.3), (88, 31.3), (106, 35)],       # 中心线北移 0.3 m，南边不压 SITE_B（y<30）
    "到树屋": [(72, 100), (86, 108), (93.0, 109.2)],          # 到树屋楼梯脚为止，不穿到平台下
    "客厅到泳池": [(0, 29.5), (0, 53.0)],                       # 从客厅外平台缓坡脚接起，到泳池护栏门
}
PATHS_BUILT = []


def path_runs(cl, w):
    pts = densify(cl, 0.5)
    runs, cur = [], []
    for i, p in enumerate(pts):
        j = min(i + 1, len(pts) - 1)
        q = pts[j] if j != i else pts[i - 1]
        d = Vector((q[0] - p[0], q[1] - p[1]))
        if d.length < 1e-6:
            d = Vector((1, 0))
        d.normalize()
        nn = Vector((-d.y, d.x)) * (w / 2 - 0.03)
        ok = in_zone(*p) and in_zone(p[0] + nn.x, p[1] + nn.y) and in_zone(p[0] - nn.x, p[1] - nn.y)
        if ok:
            cur.append(p)
        else:
            if len(cur) >= 3:
                runs.append(cur)
            cur = []
    if len(cur) >= 3:
        runs.append(cur)
    return runs


def build_paths(coll):
    idx = 0
    for p in OD["paths"]:
        if p["surface"] == "木栈道":
            continue
        cl = PATH_OVERRIDE.get(p.get("zh"), p["centerline"])
        w = p["width"]
        for run in path_runs(cl, w):
            run = simplify_line(run)
            m = SURF.get(p["surface"], "砾石路")
            m = M[m] if m in M else m
            top = 0.03 + 0.002 * (idx % 8)
            o = kit.extrude_polygon(strip_poly(run, w), top - 0.06, top, m, "SITE_C_小路_%s_%d" % (p["zh"], idx), coll)
            kit.tag(o, role="floor", collide=True, label_zh=p["zh"])
            PATHS_BUILT.append((p["zh"], run, w))
            idx += 1
    # 服务车道北段
    sr = OD["service_road"]
    cl = [(-122.0, -4.0), (-122.0, 38.0), (-90.0, 38.0)]
    for run in path_runs(cl, sr["width"]):
        run = simplify_line(run)
        o = kit.extrude_polygon(strip_poly(run, sr["width"]), -0.02, 0.04, M["svc"], "SITE_C_服务车道北段", coll)
        kit.tag(o, role="floor", collide=True, label_zh="服务车道（运草料、清粪、兽医车）")
        PATHS_BUILT.append(("服务车道", run, sr["width"]))
    log("小路 %d 段" % len(PATHS_BUILT))


def near_path(x, y, buf):
    for _, run, w in PATHS_BUILT:
        if pl_dist((x, y), run) < w / 2 + buf:
            return True
    for cl, w in (([(-30, 110), (30, 118), (70, 125)], 2.0),):
        if pl_dist((x, y), cl) < w / 2 + buf:
            return True
    return False


# =========================================================================== 外门门外平台和缓坡（改动）、客厅外平台
def platform_poly(center, R, dirn, W, D):
    """圆塔（R>0，center = 塔心）或直墙（R=0，center = 门洞外皮中点）门外平台：内边贴墙皮，外边直线。"""
    d = Vector(dirn).normalized()
    pp = Vector((-d.y, d.x))
    c = Vector(center)
    inner, outer = [], []
    n = 8
    for k in range(n + 1):
        t = -W / 2 + W * k / n
        if R > 0:
            inner.append(c + d * math.sqrt(R * R - t * t) + pp * t)
            outer.append(c + d * (R + D) + pp * t)
        else:
            inner.append(c + pp * t)
            outer.append(c + d * D + pp * t)
    poly = [(v.x, v.y) for v in inner] + [(v.x, v.y) for v in reversed(outer)]
    edge = (outer[0], outer[-1])
    return ccw(poly), edge


def ramp(edge, dirn, L, z_top, m, name, coll, w=None):
    """缓坡：从平台外边（高 z_top）沿 dirn 降到地坪，坡度 z_top/L。"""
    d = Vector(dirn).normalized()
    a, b = Vector(edge[0]), Vector(edge[1])
    if w is not None:
        mid = (a + b) / 2
        t = (b - a).normalized()
        a, b = mid - t * w / 2, mid + t * w / 2
    bm = bmesh.new()
    A0 = bm.verts.new((a.x, a.y, z_top))
    B0 = bm.verts.new((b.x, b.y, z_top))
    A1 = bm.verts.new((a.x + d.x * L, a.y + d.y * L, 0.0))
    B1 = bm.verts.new((b.x + d.x * L, b.y + d.y * L, 0.0))
    Ab = bm.verts.new((a.x, a.y, 0.0))
    Bb = bm.verts.new((b.x, b.y, 0.0))
    bm.faces.new((A0, B0, B1, A1))
    bm.faces.new((A0, A1, Ab))
    bm.faces.new((B0, Bb, B1))
    bm.faces.new((A0, Ab, Bb, B0))
    bm.faces.new((Ab, A1, B1, Bb))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = mesh_from_bm(bm, name, [m], coll)
    kit.uv_world_box(o)
    kit.tag(o, role="floor", collide=True, label_zh="无障碍缓坡（≤1:12）")
    return o


def build_door_platforms(coll):
    m = M["beige"]
    Z = 0.15
    L = 1.9      # 0.15 / 1.9 ≈ 1:12.7
    items = [
        # (名字, 圆心或外皮点, R, 朝外方向, 宽, 深, 缓坡宽)
        ("餐厅露台", (24.3, 6.75), 0.0, (1, 0), 4.9, 3.5, 3.0),
        ("后门", (24.3, 18.75), 0.0, (1, 0), 2.6, 1.5, 2.6),
        ("东楼梯塔逃生门", (26.7, 12.0), 2.661, (0.966, 0.26), 1.9, 1.5, 1.9),
        ("打闹区西门", (-24.3, 7.25), 0.0, (-1, 0), 3.4, 1.5, 3.4),
        ("宠物间玻璃门", (-24.3, 16.8), 0.0, (-1, 0), 3.6, 1.5, 1.9),
        ("西楼梯塔逃生门", (-26.7, 12.0), 2.661, (-0.966, 0.26), 1.9, 1.5, 1.9),
    ]
    for nm, c, R, d, W, D, rw in items:
        poly, edge = platform_poly(c, R, d, W, D)
        o = kit.extrude_polygon(poly, -0.05, Z, m, "SITE_C_门外平台_" + nm, coll)
        kit.tag(o, role="floor", collide=True, label_zh=nm + "门外平台（与室内同高 +0.15）")
        ramp(edge, d, L, Z, m, "SITE_C_门外缓坡_" + nm, coll, w=rw)
    # 客厅三樘落地门外：泳池挑出段下方平台 x −12~12、y 25.3~27.7，北边整条缓坡
    o = kit.extrude_polygon(rect(-12.0, 25.3, 12.0, 27.7), -0.05, Z, m, "SITE_C_客厅外平台", coll)
    kit.tag(o, role="floor", collide=True, label_zh="客厅外平台（泳池挑出段下方，带顶）")
    ramp(((-12.0, 27.7), (12.0, 27.7)), (0, 1), L, Z, m, "SITE_C_客厅外缓坡", coll)
    # 阳台下方：主卧阳台、雨林房阳台下各一块碎石散水
    for nm, r in (("主卧阳台下", (16.4, 25.3, 20.1, 27.3)), ("雨林房阳台下", (-20.1, 25.3, -16.4, 27.3))):
        o = kit.extrude_polygon(rect(*r), -0.03, 0.03, "鹅卵石", "SITE_C_" + nm + "卵石散水", coll)
        kit.tag(o, role="floor", label_zh=nm + "卵石散水")
    # 东西两侧门外平台到草地之间的小段石板（接 SITE_B 菜园路，压在本块范围里）
    log("门外平台 6 处 + 客厅外平台")


# =========================================================================== 围墙北段（照 SITE_A 同款）
def build_wall(coll):
    iron_m, win_m = M["fence"], M["window"]
    pier = kit.box((0.6, 0.6, 2.55), (0, 0, -40), None, "白砖", "SITE_C_砖柱", coll, anchor="bottom")
    kit.bevel(pier, 0.006, 2)
    kit.apply_modifiers(pier)
    plinth = kit.box((0.68, 0.68, 0.3), (0, 0, -40), None, "石灰岩_光面", "SITE_C_砖柱础", coll, anchor="bottom")
    cap = kit.box((0.76, 0.76, 0.1), (0, 0, -40), None, "石灰岩_光面", "SITE_C_柱帽", coll, anchor="bottom")
    kit.bevel(cap, 0.012, 2)
    kit.apply_modifiers(cap)
    lbase = kit.box((0.22, 0.22, 0.05), (0, 0, -40), None, "漆金属_黑", "SITE_C_柱灯座", coll, anchor="bottom")
    lglass = kit.box((0.16, 0.16, 0.24), (0, 0, -40), None, None, "SITE_C_柱灯罩", coll, anchor="bottom")
    mat.apply(lglass, M["lantern"])
    ltop = kit.lathe([(0, 0), (0.15, 0), (0.15, 0.015), (0, 0.13)], 4, (0, 0, -40), (0, 0, 45), "漆金属_黑",
                     "SITE_C_柱灯顶", coll)
    kit.tag(lglass, web_role="lamp", role="light")
    srcs = [pier, plinth, cap, lbase, lglass, ltop]
    npier = [0]

    def make_pier(x, y):
        kit.dup(plinth, (x, y, 0.0), name="SITE_C_砖柱础")
        kit.dup(pier, (x, y, 0.0), name="SITE_C_砖柱")
        kit.dup(cap, (x, y, 2.55), name="SITE_C_柱帽")
        kit.dup(lbase, (x, y, 2.65), name="SITE_C_柱灯座")
        o = kit.dup(lglass, (x, y, 2.70), name="SITE_C_柱灯罩")
        kit.tag(o, float_ok=True)
        kit.dup(ltop, (x, y, 2.94), name="SITE_C_柱灯顶")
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
            seg(0, s0, 1.52, "SITE_C_围墙_%d_a" % idx)
            seg(s0 + 3.0, L, 1.52, "SITE_C_围墙_%d_b" % idx)
            seg(s0, s0 + 3.0, 0.40, "SITE_C_围墙_%d_窗台" % idx)
            vquad(tuple(a + d * s0), tuple(a + d * (s0 + 3.0)), 0.48, 2.4, "SITE_C_透景窗铁艺_%d" % idx, win_m, 1 / 3.0,
                  coll=coll, role="railing", float_ok=True, label_zh="铁艺透景窗", web_role="clip_skip")
            vquad(tuple(a), tuple(a + d * s0), 1.60, 2.4, "SITE_C_围墙铁艺_%d_a" % idx, iron_m, 1 / 1.2, coll=coll,
                  role="railing", float_ok=True)
            vquad(tuple(a + d * (s0 + 3.0)), tuple(b), 1.60, 2.4, "SITE_C_围墙铁艺_%d_b" % idx, iron_m, 1 / 1.2,
                  coll=coll, role="railing", float_ok=True)
        else:
            seg(0, L, 1.52, "SITE_C_围墙_%d" % idx)
            vquad(tuple(a), tuple(b), 1.60, 2.4, "SITE_C_围墙铁艺_%d" % idx, iron_m, 1 / 1.2, coll=coll,
                  role="railing", float_ok=True, label_zh="铸铁花饰压顶")

    # 西墙北段：接 SITE_A 西墙（它的最后一根柱在 y=-9、墙到 y=-4.02），每 6 m 一柱到西北角
    ys = [-111.0 + 6.0 * k for k in range(18, 42)]          # -3 … 135
    for y in ys:
        make_pier(-129.0, y)
    make_pier(-129.0, 139.0)
    stops = [-4.0] + [v for y in ys for v in (y - 0.3, y + 0.3)] + [138.7]
    for k in range(0, len(stops), 2):
        bay((-129.0, stops[k]), (-129.0, stops[k + 1]), window=((k // 2) % 2 == 1))
    # 北墙：西北角柱 → 东北角柱，每 6 m 一柱
    xs = [-129.0 + 6.0 * k for k in range(1, 43)]            # -123 … 123
    for x in xs:
        make_pier(x, 139.0)
    make_pier(129.0, 139.0)
    stops = [-128.7] + [v for x in xs for v in (x - 0.3, x + 0.3)] + [128.7]
    for k in range(0, len(stops), 2):
        bay((stops[k], 139.0), (stops[k + 1], 139.0), window=((k // 2) % 2 == 1))
    # 东墙北段：y 30 起（南边由 SITE_B 接），柱位接 −111 起每 6 m 的同一节奏
    ys = [-111.0 + 6.0 * k for k in range(24, 42)]           # 33 … 135
    for y in ys:
        make_pier(129.0, y)
    stops = [30.0] + [v for y in ys for v in (y - 0.3, y + 0.3)] + [138.7]
    for k in range(0, len(stops), 2):
        bay((129.0, stops[k]), (129.0, stops[k + 1]), window=((k // 2) % 2 == 0))
    for s in srcs:
        bpy.data.objects.remove(s, do_unlink=True)
    log("围墙北段 %d 跨、砖柱 %d 根" % (nb[0], npier[0]))


# =========================================================================== 绿篱迷宫（40×40，篱高 1.6，中心小凉亭）
def maze_layout(N=16, seed=7):
    rng = random.Random(seed)
    plaza = {(i, j) for i in range(6, 10) for j in range(6, 10)}
    H = {(i, j): True for i in range(N) for j in range(N + 1)}      # 横墙：y 线 j，x 格 i
    Vw = {(i, j): True for i in range(N + 1) for j in range(N)}     # 竖墙：x 线 i，y 格 j
    for (i, j) in plaza:
        if (i + 1, j) in plaza:
            Vw[i + 1, j] = False
        if (i, j + 1) in plaza:
            H[i, j + 1] = False
    seen = set(plaza)
    start = (0, 8)
    stack = [start]
    seen.add(start)
    while stack:
        i, j = stack[-1]
        nb = [(i + di, j + dj) for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= i + di < N and 0 <= j + dj < N and (i + di, j + dj) not in seen]
        if not nb:
            stack.pop()
            continue
        a, b = rng.choice(nb)
        if a != i:
            Vw[max(a, i), j] = False
        else:
            H[i, max(b, j)] = False
        seen.add((a, b))
        stack.append((a, b))
    Vw[0, 8] = False          # 西入口（接「到迷宫入口」小路）
    Vw[N, 7] = False          # 东出口（往蝴蝶花园）
    H[7, 6] = False           # 中心广场南口
    H[8, 10] = False          # 中心广场北口（多一条环线）
    return H, Vw


def build_maze(coll, coll_hi, coll_web):
    x0, y0, c, N = 40.0, 35.0, 2.5, 16
    H, Vw = maze_layout(N)
    w, h = 0.9, 1.3
    runs = []          # 每格一段（2.5 m），全部是标准段实例
    for (i, j), on in H.items():
        if on:
            runs.append(((x0 + i * c, y0 + j * c), (x0 + (i + 1) * c, y0 + j * c)))
    for (i, j), on in Vw.items():
        if on:
            runs.append(((x0 + i * c, y0 + j * c), (x0 + i * c, y0 + (j + 1) * c)))
    # 外圈篱中心线在 40/80、35/75 上：外皮会出 zone 0.45 m 吗？迷宫区四周都是本块草地，不出界
    for k, (a, b) in enumerate(runs):
        hedge_both(a, b, w, h, "SITE_C_迷宫绿篱", coll_hi, coll_web, M["yew"], "紫杉迷宫绿篱（高 1.3，大人看得见孩子）")
    G.HEDGE_TOPS.extend((a, b, h, w) for a, b in runs)
    G.hedge_fuzz(runs, h, w, CUR["sc"])
    gaps = [j for j in range(N) if not Vw.get((0, j))]          # 西墙上的入口
    j = min(gaps, key=lambda j: abs(y0 + (j + 0.5) * c - 55.0)) if gaps else 7
    G.maze_gate(coll, coll_hi, x0, y0 + j * c + 0.05, y0 + (j + 1) * c - 0.05)
    log("迷宫西墙缺口 %s，拱门放第 %d 格" % (gaps, j))
    # 迷宫地面：细砾石（压在草地上），篱下不露
    o = kit.extrude_polygon(rect(x0 - 0.6, y0 - 0.6, x0 + 40.6, y0 + 40.6), -0.03, 0.02, "砾石路", "SITE_C_迷宫砾石地面", coll)
    kit.tag(o, role="floor", collide=True, label_zh="迷宫砾石小路")
    # 入口前砾石小场地（接小路）
    o = kit.extrude_polygon(rect(36.5, 52.0, 39.55, 58.5), -0.03, 0.025, "砾石路", "SITE_C_迷宫入口场地", coll)
    kit.tag(o, role="floor", collide=True)
    build_gazebo(coll, (60.0, 55.0))
    log("迷宫绿篱 %d 段" % len(runs))
    return len(runs)


def build_gazebo(coll, c):
    cx, cy = c
    kit.lathe([(0, 0), (3.35, 0), (3.35, 0.15), (3.05, 0.15), (3.05, 0.30), (0, 0.30)], 8, (cx, cy, 0), 22.5,
              "石灰岩_光面", "SITE_C_凉亭台基", coll)
    n = 8
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n
        parts.column(2.55, 0.11, lod="far", loc=(cx + 2.55 * math.cos(a), cy + 2.55 * math.sin(a), 0.30), coll=coll,
                     name="SITE_C_凉亭柱")
    kit.lathe([(2.35, 0), (2.85, 0), (2.85, 0.28), (2.35, 0.28), (2.35, 0)], 8, (cx, cy, 2.85), 22.5, "漆_白_半光",
              "SITE_C_凉亭环梁", coll)
    o = kit.lathe([(3.05, 0), (2.95, 0.10), (2.7, 0.45), (2.15, 1.05), (1.35, 1.55), (0.55, 1.92), (0.12, 2.05), (0, 2.08)],
                  32, (cx, cy, 3.13), 0, "铜_旧绿", "SITE_C_凉亭穹顶", coll)
    kit.tag(o, role="roof", label_zh="迷宫中心小凉亭")
    kit.lathe([(0, 0), (0.08, 0), (0.1, 0.12), (0.05, 0.2), (0.11, 0.35), (0.0, 0.62)], 16, (cx, cy, 5.2), 0,
              "金属_金色", "SITE_C_凉亭尖饰", coll)
    # 吊灯笼
    o = kit.cylinder(0.008, 0.15, (cx, cy, 2.88), None, "漆金属_黑", "SITE_C_凉亭灯链", coll, segments=6)
    kit.tag(o, role="hanging")
    lg = kit.cylinder(0.16, 0.36, (cx, cy, 2.55), None, None, "SITE_C_凉亭灯笼", coll, segments=8)
    mat.apply(lg, M["lantern"])
    kit.tag(lg, role="light", web_role="lamp", float_ok=True)
    kit.light("point", (cx, cy, 2.70), 40, 2700, 0.08, name="SITE_C_凉亭灯光", coll=coll, web_role="night_light")
    # 两张长凳
    for a in (90, 270):
        r = math.radians(a)
        kit.place("bench_painted", (cx + 1.7 * math.cos(r), cy + 1.7 * math.sin(r), 0.30), a - 90, coll=coll,
                  name="SITE_C_凉亭长凳", label_zh="长凳")


# =========================================================================== 玫瑰花境
ROSE_V = {}


def build_rose_garden(coll, coll_hi, coll_web, coll_sc):
    X0, Y0, X1, Y1 = -30.0, 84.0, 30.0, 100.0
    # 地面：砾石底（整块）+ 花床覆盖土
    o = kit.extrude_polygon(rect(X0 + 0.05, Y0 + 0.05, X1 - 0.05, Y1 - 0.05), -0.03, 0.02, "砾石路", "SITE_C_玫瑰园砾石", coll)
    kit.tag(o, role="floor", collide=True, label_zh="玫瑰花境砾石小路")
    beds = []
    for sx in (-1, 1):
        for (ya, yb) in ((84.6, 91.25), (92.75, 99.4)):
            xa, xb = (3.6, 29.4) if sx > 0 else (-29.4, -3.6)
            beds.append((xa, ya, xb, yb))
    # 中心小广场（石板）+ 花钵
    o = kit.extrude_polygon(rect(-3.5, 88.8, 3.5, 95.2), -0.03, 0.035, M["beige"], "SITE_C_玫瑰园中心广场", coll)
    kit.tag(o, role="floor", collide=True)
    kit.place("garden_urn", (0, 92.0, 0.035), 0, 1.3, coll=coll, name="SITE_C_玫瑰园花钵", label_zh="花钵")
    for k, (x, y, r) in enumerate(((-2.6, 89.6, 0), (2.6, 89.6, 0), (-2.6, 94.4, 180), (2.6, 94.4, 180))):
        if k % 2 == 0:
            kit.place("bench_painted", (x, y, 0.035), r, coll=coll, name="SITE_C_玫瑰园长凳", label_zh="长凳")
    for bi, (xa, ya, xb, yb) in enumerate(beds):
        o = kit.extrude_polygon(rect(xa, ya, xb, yb), -0.02, 0.045, "树皮覆盖土", "SITE_C_玫瑰花床_%d" % bi, coll)
        kit.tag(o, role="floor", label_zh="玫瑰花床")
        # 黄杨矮边篱（四边，口留在靠小广场一侧中段）
        poly = rect(xa + 0.2, ya + 0.2, xb - 0.2, yb - 0.2)
        gx = xa + 0.2 if xa > 0 else xb - 0.2
        hedge_loop(poly, 0.32, 0.42, "SITE_C_玫瑰边篱_%d" % bi, coll_hi, coll_web, M["box"], "黄杨矮边篱",
                   gaps=[(gx, (ya + yb) / 2, 1.0)])
    # 外圈黄杨篱（南北口对中轴，东西口对横路）
    hedge_loop(rect(X0 + 0.35, Y0 + 0.35, X1 - 0.35, Y1 - 0.35), 0.5, 0.75, "SITE_C_玫瑰园外篱", coll_hi, coll_web,
               M["box"], "玫瑰园外圈黄杨篱", gaps=[(0, Y0 + 0.35, 3.2), (0, Y1 - 0.35, 3.2), (X0 + 0.35, 92, 1.6),
                                               (X1 - 0.35, 92, 1.6)])
    # 玫瑰拱门（中轴 6 道）
    # 玫瑰长廊：中轴前后共 8 道满藤拱
    for k, y in enumerate((81.5, 83.0, 85.8, 87.3, 96.7, 98.2, 101.2, 102.8)):
        G.rose_arch(coll, coll_hi, y, k)


# =========================================================================== 白桦林 · 萤火虫木栈道
FIREFLY_PTS = []


def wavy_rect(x0, y0, x1, y1, amp=1.3, step=1.6):
    """边线进进出出的矩形（只往里收），地面交界不是一刀切。"""
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    out = []
    for a, b in zip(cs, cs[1:] + cs[:1]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(L / step))
        for k in range(n):
            x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            d = math.hypot(cx - x, cy - y)
            off = amp * abs(noise.noise(Vector((x * 0.31, y * 0.31, 0.7)))) * 1.6
            out.append((x + (cx - x) / d * off, y + (cy - y) / d * off))
    return out


def build_birch_wood(coll, coll_hi, coll_web, coll_sc):
    g = GZ["GZ_WOOD"]["polygon"]
    cl = [(-30.0, 110.0), (30.0, 118.0), (70.0, 125.0)]
    # 林下：野草地面
    o = kit.extrude_polygon(wavy_rect(-37.8, 104.2, 29.8, 135.8), -0.03, 0.012, "草地_野", "SITE_C_白桦林地面", coll)
    kit.tag(o, role="floor", collide=True, label_zh="白桦林林下草地")
    # 木栈道（离地 0.35，短桩托着）+ 低绳栏 + 蘑菇小灯
    w = 2.0
    run = cl
    deck = kit.extrude_polygon(strip_poly(run, w), 0.29, 0.35, "木平台", "SITE_C_萤火虫木栈道", coll)
    kit.tag(deck, role="floor", collide=True, label_zh="萤火虫步道（木栈道）", float_ok=True)
    post = kit.box((0.12, 0.12, 0.31), (0, 0, -40), None, "胡桃木_深", "SITE_C_栈道桩", coll, anchor="bottom")
    rpost = kit.cylinder(0.04, 0.75, (0, 0, -40), None, "胡桃木_深", "SITE_C_栈道栏柱", coll, segments=8)
    mush = kit.lathe([(0, 0), (0.035, 0), (0.03, 0.16), (0.11, 0.17), (0.09, 0.22), (0.0, 0.25)], 10, (0, 0, -40), 0,
                     None, "SITE_C_蘑菇灯", coll)
    mat.apply(mush, M["mushlamp"])
    kit.tag(mush, role="light", web_role="lamp")
    dense = densify(run, 2.0)
    for i in range(len(dense)):
        p = Vector(dense[i])
        q = Vector(dense[min(i + 1, len(dense) - 1)]) - Vector(dense[max(i - 1, 0)])
        d = q.normalized()
        nn = Vector((-d.y, d.x))
        for sgn in (1, -1):
            a = p + nn * sgn * (w / 2 - 0.1)
            kit.dup(post, (a.x, a.y, -0.02), name="SITE_C_栈道桩")
        if i % 2 == 0:
            for sgn in (1, -1):
                a = p + nn * sgn * (w / 2 - 0.06)
                kit.dup(rpost, (a.x, a.y, 0.35), name="SITE_C_栈道栏柱")
        if i % 4 == 1:
            a = p + nn * (w / 2 + 0.45)
            kit.dup(mush, (a.x, a.y, 0.0), name="SITE_C_蘑菇灯")
    for sgn in (1, -1):
        side = []
        for i in range(len(dense)):
            p = Vector(dense[i])
            q = Vector(dense[min(i + 1, len(dense) - 1)]) - Vector(dense[max(i - 1, 0)])
            d = q.normalized()
            nn = Vector((-d.y, d.x))
            a = p + nn * sgn * (w / 2 - 0.06)
            side.append((a.x, a.y, 0.35 + 0.68))
        rope = [(0.014 * math.cos(2 * math.pi * k / 6), 0.014 * math.sin(2 * math.pi * k / 6)) for k in range(6)]
        o = kit.sweep(side, rope, mat=M["rope"], name="SITE_C_栈道绳栏", coll=coll)
        kit.tag(o, role="railing", float_ok=True)
    for s in (post, rpost, mush):
        bpy.data.objects.remove(s, do_unlink=True)
    # 两端缓坡（0.35 高，2.8 m 长）
    for p_end, p_in in ((cl[0], cl[1]), (cl[-1], cl[-2])):
        d = (Vector(p_end) - Vector(p_in)).normalized()
        nn = Vector((-d.y, d.x))
        a = Vector(p_end) + nn * (w / 2)
        b = Vector(p_end) - nn * (w / 2)
        ramp(((a.x, a.y), (b.x, b.y)), (d.x, d.y), 2.8, 0.35, "木平台", "SITE_C_栈道端坡", coll)
    # 萤火虫：沿栈道两侧 7 m 内，0.3–2.6 m 高
    ico = bpy.data.meshes.new("SITE_C_萤火虫")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.028)
    bm.to_mesh(ico)
    bm.free()
    ico.materials.append(M["firefly"])
    k = 0
    while len(FIREFLY_PTS) < 520 and k < 5000:
        k += 1
        t = RNG.random()
        L = [Vector(cl[i + 1]) - Vector(cl[i]) for i in range(2)]
        tot = L[0].length + L[1].length
        s = t * tot
        seg = 0 if s < L[0].length else 1
        s0 = s if seg == 0 else s - L[0].length
        p = Vector(cl[seg]) + L[seg].normalized() * s0
        nn = Vector((-L[seg].y, L[seg].x)).normalized()
        off = RNG.uniform(1.3, 7.0) * (1 if RNG.random() < 0.5 else -1)
        q = p + nn * off + L[seg].normalized() * RNG.uniform(-1, 1)
        if not in_zone(q.x, q.y):
            continue
        z = 0.3 + RNG.random() ** 1.5 * 2.3
        FIREFLY_PTS.append((q.x, q.y, z))
    cff = kit.collection(CODE + "_高精_萤火虫")      # 单独集合：白天出图把它关掉
    for i, (x, y, z) in enumerate(FIREFLY_PTS):
        if i % 4 == 0:
            mesh_obj("SITE_C_萤火虫", ico, (x, y, z), 0, 1.0, coll, role="light", web_role="lamp", float_ok=True)
    for part in range(3):                      # 出图用的其余萤火虫合成三团，少占物体数
        bm = bmesh.new()
        for i, (x, y, z) in enumerate(FIREFLY_PTS):
            if i % 4 and i % 3 == part:
                bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.028,
                                           matrix=__import__("mathutils").Matrix.Translation((x, y, z)))
        mesh_from_bm(bm, "SITE_C_萤火虫_团", [M["firefly"]], cff, role="light", web_role="lamp", float_ok=True)
    for i in range(10):
        x, y, z = FIREFLY_PTS[i * 50]
        kit.light("point", (x, y, z), 1.2, 4500, 0.05, name="SITE_C_萤火虫光", coll=cff, web_role="night_light")
    log("萤火虫 %d 只" % len(FIREFLY_PTS))


# =========================================================================== 果园和树屋
def build_orchard(coll, coll_hi, coll_web):
    T1, T2 = (100.0, 110.0), (102.5, 121.0)
    n = 0
    for ix in range(8):
        for iy in range(9):
            x = 83.0 + ix * 5.7 + RNG.uniform(-0.5, 0.5)
            y = 87.0 + iy * 5.6 + RNG.uniform(-0.5, 0.5)
            if math.hypot(x - T1[0], y - T1[1]) < 9.5 or math.hypot(x - T2[0], y - T2[1]) < 6.5:
                continue
            if pl_dist((x, y), [(86, 108), (93.0, 109.2)]) < 3.0 or not in_zone_r(x, y, 2.6):
                continue
            kind = "apple" if (ix + iy) % 3 else "pear"
            put_tree(kind, x, y, 0.0, coll_hi, coll_web, "苹果树" if kind == "apple" else "梨树",
                     scale=RNG.uniform(0.5, 0.6), web=((ix + iy) % 2 == 0))
            n += 1
    log("果树 %d 棵" % n)
    build_treehouse(coll, coll_hi, coll_web, T1, T2)


def railing_run(coll, a, b, z, h=1.12, spacing=0.11, name="SITE_C_树屋栏杆"):
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    if L < 0.2:
        return
    d = (b - a).normalized()
    ang = math.degrees(math.atan2(d.y, d.x))
    mid = (a + b) / 2
    o = kit.box((L + 0.06, 0.07, 0.05), (mid.x, mid.y, z + h - 0.05), ang, "白橡木", name + "_扶手", coll, anchor="bottom")
    kit.tag(o, float_ok=True, role="railing")
    o = kit.box((L, 0.05, 0.06), (mid.x, mid.y, z + 0.08), ang, "白橡木", name + "_下横杆", coll, anchor="bottom")
    kit.tag(o, float_ok=True, role="railing")
    np_ = max(1, int(L / 1.4))
    for k in range(np_ + 1):
        p = a + d * (L * k / np_)
        kit.box((0.09, 0.09, h), (p.x, p.y, z), ang, "白橡木", name + "_立柱", coll, anchor="bottom")
    nb = int(L / spacing)
    src = BAL.get("bal")
    for k in range(1, nb):
        p = a + d * (L * k / nb)
        o = kit.dup(src, (p.x, p.y, z + 0.14), ang, name=name + "_栏杆")


BAL = {}


def build_treehouse(coll, coll_hi, coll_web, T1, T2):
    tx, ty = T1
    Z = 2.5          # 平台面
    BAL["bal"] = kit.box((0.035, 0.035, 0.93), (0, 0, -40), None, "白橡木", "SITE_C_树屋栏杆", coll, anchor="bottom")
    kit.tag(BAL["bal"], role="railing")
    # 两棵树
    put_tree("oak", tx, ty, 0.0, coll_hi, coll_web, "树屋大橡树", scale=1.0, rot=35.0)
    put_tree("oak_m", T2[0], T2[1], 0.0, coll_hi, coll_web, "观景台橡树", scale=0.95, rot=120.0)
    # 树干半径（取素材网格 2.2–2.8 m 高的顶点）
    def trunk_r(asset_id, s):
        me = asset_mesh(asset_id)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        sel = (co[:, 2] > 2.2 / s) & (co[:, 2] < 2.8 / s)
        r = np.hypot(co[sel, 0], co[sel, 1])
        r = r[r < 1.5 / s]
        return float(np.percentile(r, 90) * s) if len(r) else 0.5
    r1, r2 = 0.345, 0.245      # 按网页树干实测 0.255–0.278 / 更细的那棵；原来按整棵树量，洞开到 1.1 / 0.8，孩子会掉下去
    log("  树干半径（加缝）：大橡树 %.2f，观景台橡树 %.2f" % (r1, r2))
    # 主平台 8×5（树干穿过的圆洞）
    X0, X1, Y0, Y1 = tx - 3.5, tx + 4.5, ty - 2.5, ty + 2.5
    o = kit.extrude_polygon(rect(X0, Y0, X1, Y1), Z - 0.12, Z, "木平台", "SITE_C_树屋平台", coll,
                            holes=[circle((tx, ty), r1, 24)])
    kit.tag(o, role="floor", collide=True, label_zh="树屋平台（离地 2.5 m）", float_ok=True)
    for yy in (Y0 + 0.4, Y1 - 0.4):
        kit.box((X1 - X0, 0.14, 0.26), ((X0 + X1) / 2, yy, Z - 0.38), None, "胡桃木_深", "SITE_C_树屋主梁", coll,
                anchor="bottom")
    for (px, py) in ((X0 + 0.3, Y0 + 0.4), (X1 - 0.3, Y0 + 0.4), (X0 + 0.3, Y1 - 0.4), (X1 - 0.3, Y1 - 0.4),
                     (tx + 1.5, Y0 + 0.4), (tx + 1.5, Y1 - 0.4)):
        o = kit.box((0.2, 0.2, Z - 0.38), (px, py, 0.0), None, "胡桃木_深", "SITE_C_树屋立柱", coll, anchor="bottom")
        kit.tag(o, collide=True)
        kit.cylinder(0.2, 0.1, (px, py, -0.02), None, "混凝土_光面", "SITE_C_树屋柱墩", coll, segments=12)
    # 斜撑（立柱到主梁）
    for (px, py) in ((X0 + 0.3, Y0 + 0.4), (X1 - 0.3, Y1 - 0.4)):
        sx = 1 if px < tx else -1
        beam3d((px, py, Z - 1.3), (px + sx * 0.9, py, Z - 0.4), 0.1, "胡桃木_深", "SITE_C_树屋斜撑", coll,
               float_ok=True)
    # 小木屋 3×4（平台东半）
    hx0, hx1, hy0, hy1 = tx + 1.2, tx + 4.2, ty - 2.0, ty + 2.0
    wt = 0.1
    hz1 = Z + 2.1
    walls = [((hx0, hy0), (hx1, hy0), [dict(offset=1.5, width=0.8, height=0.7, sill_wall=0.95)]),        # 南：窗
             ((hx1, hy0), (hx1, hy1), [dict(offset=2.0, width=0.9, height=0.75, sill_wall=0.9)]),        # 东：窗
             ((hx1, hy1), (hx0, hy1), [dict(offset=0.65, width=0.6, height=0.6, sill_wall=1.0, shape="round"),
                                      dict(offset=1.7, width=0.9, height=1.85, sill_wall=0.0)]),                       # 北：圆窗 + 通吊桥的门
             ((hx0, hy1), (hx0, hy0), [dict(offset=2.8, width=0.95, height=1.85, sill_wall=0.0)])]        # 西：门（对着楼梯，避开树干）
    for k, (a, b, ops) in enumerate(walls):
        o = kit.wall(a, b, Z, hz1, wt, ops, (M["paint_blue"], M["paint_blue"], "白橡木", "白橡木"),
                     name="SITE_C_树屋墙_%d" % k, coll=coll, extend=(wt / 2, -wt / 2))
        kit.tag(o, role="wall", collide=True, label_zh="树屋小木屋")
    # 窗玻璃、窗框
    for (cx, cy, ww, hh, zz, ang) in ((hx0 + 1.5, hy0, 0.8, 0.7, Z + 0.95, 0), (hx1, hy0 + 2.0, 0.9, 0.75, Z + 0.9, 90)):
        g = kit.box((ww, 0.012, hh), (cx, cy, zz), ang, "玻璃_清", "SITE_C_树屋窗玻璃", coll, anchor="bottom")
        kit.tag(g, role="glass", web_role="window_glow")
        for dz, hz in ((0, 0.05), (hh - 0.05, 0.05)):
            o = kit.box((ww + 0.1, 0.13, hz), (cx, cy, zz + dz), ang, M["paint_cream"], "SITE_C_树屋窗框", coll,
                        anchor="bottom")
            kit.tag(o, role="window")
    g = kit.cylinder(0.3, 0.012, (hx1 - 0.65, hy1, Z + 1.3), (90, 0, 0), "玻璃_清", "SITE_C_树屋圆窗玻璃", coll, segments=20)
    kit.tag(g, role="glass", web_role="window_glow")
    # 门扇（开着 70°，原点在门轴）
    # 北门框（贴在门洞外沿，不占净宽 0.90）
    for tail, sx, sz, cx, cz in (("左", 0.07, 1.85, -0.485, 0.0), ("右", 0.07, 1.85, 0.485, 0.0), ("上", 1.04, 0.07, 0.0, 1.85)):
        o = kit.box((sx, 0.13, sz), (hx1 - 1.7 + cx, hy1, Z + cz), None, M["paint_cream"], "SITE_C_树屋北门框_" + tail, coll,
                    anchor="bottom")
        kit.tag(o, role="window", label_zh="树屋北门框")
    # 西门扇开着平贴外墙（门洞 y = 108.725–109.675，门轴在北边）
    dz = kit.box((0.05, 0.95, 1.85), (hx0 - 0.08, ty + 0.15, Z + 0.01), 0, "胡桃木_深", "SITE_C_树屋门", coll,
                 anchor="bottom")
    kit.tag(dz, role="door", label_zh="树屋门（开着）", float_ok=True)
    # 屋顶（双坡，屋脊沿 y）
    rz0 = hz1
    rr = 1.15
    oh = 0.3
    half = (hx1 - hx0) / 2 + oh
    pitch = math.atan2(rr, (hx1 - hx0) / 2)
    sl = half / math.cos(pitch)
    for s in (-1, 1):
        cxr = (hx0 + hx1) / 2 + s * half / 2
        zc = rz0 + rr - (half / 2) * math.tan(pitch) + 0.035
        o = kit.box((sl + 0.02, (hy1 - hy0) + 2 * oh, 0.06), (cxr, (hy0 + hy1) / 2, zc),
                    (0, s * math.degrees(pitch), 0), M["roof_red"], "SITE_C_树屋屋面", coll)
        kit.tag(o, role="roof")
    for yy in (hy0, hy1):
        bm = bmesh.new()
        a = bm.verts.new((hx0 - 0.02, yy, rz0))
        b = bm.verts.new((hx1 + 0.02, yy, rz0))
        c = bm.verts.new(((hx0 + hx1) / 2, yy, rz0 + rr))
        bm.faces.new((a, b, c))
        sol = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        vs = [e for e in sol["geom"] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=vs, vec=(0, wt if yy == hy0 else -wt, 0))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        o = mesh_from_bm(bm, "SITE_C_树屋山墙", [M["paint_blue"]], coll)
        kit.uv_world_box(o)
        kit.tag(o, role="wall")
    kit.box((0.08, (hy1 - hy0) + 2 * oh, 0.1), ((hx0 + hx1) / 2, (hy0 + hy1) / 2, rz0 + rr + 0.01), None, "白橡木",
            "SITE_C_树屋屋脊", coll, anchor="bottom")
    # 屋里灯（夜景）+ 小挂灯笼
    kit.light("point", ((hx0 + hx1) / 2, (hy0 + hy1) / 2, Z + 1.8), 30, 2700, 0.1, name="SITE_C_树屋灯光", coll=coll,
              web_role="night_light")
    # 平台栏杆（西边楼梯口 y 108.6–109.8 留口；北边吊桥口 x 102.0–103.0 留口；屋子三面贴栏杆外）
    st_y0, st_y1 = ty - 1.4, ty - 0.2
    br_x0, br_x1 = T2[0] - 0.55, T2[0] + 0.55
    zz = Z
    railing_run(coll, (X0 + 0.05, Y0 + 0.05), (X1 - 0.05, Y0 + 0.05), zz)
    railing_run(coll, (X1 - 0.05, Y0 + 0.05), (X1 - 0.05, Y1 - 0.05), zz)
    railing_run(coll, (X1 - 0.05, Y1 - 0.05), (br_x1, Y1 - 0.05), zz)
    railing_run(coll, (br_x0, Y1 - 0.05), (X0 + 0.05, Y1 - 0.05), zz)
    railing_run(coll, (X0 + 0.05, Y1 - 0.05), (X0 + 0.05, st_y1), zz)
    railing_run(coll, (X0 + 0.05, st_y0), (X0 + 0.05, Y0 + 0.05), zz)
    # 楼梯（西下，14 级，踏步 0.26，带两侧护栏）
    nst = 14
    rise = Z / nst
    run = 0.26
    for k in range(nst - 1):
        x = X0 - run * (k + 0.5)
        z = Z - rise * (k + 1)
        o = kit.box((run + 0.03, st_y1 - st_y0, 0.045), (x, (st_y0 + st_y1) / 2, z - 0.045), None, "木平台",
                    "SITE_C_树屋踏步", coll, anchor="bottom")
        kit.tag(o, role="stair", collide=True, float_ok=True, label_zh="树屋楼梯踏步")
    xb = X0 - run * (nst - 1)
    for sy in (st_y0 - 0.04, st_y1 + 0.04):
        beam3d((xb - 0.15, sy, 0.0), (X0 + 0.05, sy, Z - 0.05), 0.07, "胡桃木_深", "SITE_C_树屋楼梯梁", coll)
        nosing = lambda x: Z - (X0 - x) * rise / run          # 踏步前沿连成的斜线；扶手中心在它上面 1.09
        a = (X0 - 3.52, sy, nosing(X0 - 3.52) + 1.09)
        b = (X0 + 0.03, sy, nosing(X0 + 0.03) + 1.09)
        beam3d(a, b, 0.06, "白橡木", "SITE_C_树屋楼梯扶手", coll, role="railing", float_ok=True)
        kit.box((0.09, 0.09, 1.27), (xb - 0.1, sy, 0.0), None, "白橡木", "SITE_C_树屋楼梯柱", coll, anchor="bottom")
        nb = int((X0 - xb) / 0.11)
        for x in [xb + (X0 - xb) * k / nb for k in range(1, nb)] + [X0 - 3.36, X0 - 0.045]:   # 两头各补一根
            zt = max(0.12, (x - (xb - 0.15)) / (X0 + 0.05 - (xb - 0.15)) * Z)
            o = kit.box((0.03, 0.03, nosing(x) + 1.09 - (zt - 0.12)), (x, sy, zt - 0.12), None, "白橡木", "SITE_C_树屋楼梯栏杆", coll,
                        anchor="bottom")
            kit.tag(o, role="railing", float_ok=True)
    for k in range(13):                    # 踏步之间的挡板，空 0.134 -> 0.084
        top, nose = Z - rise * (k + 1), X0 - run * (k + 1) - 0.015
        kit.box((0.02, st_y1 - st_y0, 0.05), (nose + 0.015, (st_y0 + st_y1) / 2, top - 0.095), None, "木平台",
                "SITE_C_树屋楼梯挡板", coll, anchor="bottom")
    o = kit.extrude_polygon(rect(xb - 1.6, st_y0 - 0.4, xb + 0.1, st_y1 + 0.4), -0.03, 0.03, "石板铺地",
                            "SITE_C_树屋楼梯脚", coll)
    kit.tag(o, role="floor")
    # 观景台 3×3（第二棵树）
    a0, a1, b0, b1 = T2[0] - 1.5, T2[0] + 1.5, T2[1] - 1.5, T2[1] + 1.5
    o = kit.extrude_polygon(rect(a0, b0, a1, b1), Z - 0.12, Z, "木平台", "SITE_C_观景台", coll,
                            holes=[circle(T2, r2, 20)])
    kit.tag(o, role="floor", collide=True, float_ok=True, label_zh="树上观景台")
    for (px, py) in ((a0 + 0.15, b0 + 0.15), (a1 - 0.15, b0 + 0.15), (a0 + 0.15, b1 - 0.15), (a1 - 0.15, b1 - 0.15)):
        kit.box((0.18, 0.18, Z - 0.12), (px, py, 0.0), None, "胡桃木_深", "SITE_C_观景台立柱", coll, anchor="bottom")
    railing_run(coll, (a0 + 0.05, b0 + 0.05), (br_x0, b0 + 0.05), zz)
    railing_run(coll, (br_x1, b0 + 0.05), (a1 - 0.05, b0 + 0.05), zz)
    railing_run(coll, (a1 - 0.05, b0 + 0.05), (a1 - 0.05, b1 - 0.05), zz)
    railing_run(coll, (a1 - 0.05, b1 - 0.05), (a0 + 0.05, b1 - 0.05), zz)
    railing_run(coll, (a0 + 0.05, b1 - 0.05), (a0 + 0.05, b0 + 0.05), zz)
    build_bridge(coll, (T2[0], Y1), (T2[0], b0), Z)
    bpy.data.objects.remove(BAL["bal"], do_unlink=True)


def build_bridge(coll, pa, pb, Z):
    """绳网吊桥：木板随垂度、两侧麻绳扶手（1.05）、扶手到桥面之间是绳网。"""
    x = pa[0]
    y0, y1 = pa[1], pb[1]
    L = y1 - y0
    sag = 0.22
    W = 0.9

    def zd(t):
        return Z - sag * 4 * t * (1 - t)
    plank = kit.box((W + 0.1, 0.13, 0.04), (0, 0, -40), None, "木平台", "SITE_C_吊桥木板", coll, anchor="bottom")
    n = int(L / 0.17)
    for k in range(n + 1):
        t = (k + 0.5) / (n + 1)
        o = kit.dup(plank, (x, y0 + L * t, zd(t) - 0.04), name="SITE_C_吊桥木板")
        kit.tag(o, float_ok=True, collide=True)
    bpy.data.objects.remove(plank, do_unlink=True)
    # 看不见的整块桥面，游戏碰撞用：一块桥板只有 0.005 立方米，算碰撞时会被丢掉（检查页 P1-7 的表）
    deck = [(112.45, 2.50), (112.75, 2.47), (113.42, 2.40), (114.08, 2.35), (114.75, 2.31), (115.42, 2.29),
            (116.08, 2.28), (116.75, 2.29), (117.42, 2.32), (118.08, 2.36), (118.75, 2.42), (119.55, 2.50)]
    bm = bmesh.new()
    rings = [[bm.verts.new((x + dx, y, z + dz)) for dx, dz in ((-0.5, -0.06), (0.5, -0.06), (0.5, 0.0), (-0.5, 0.0))] for y, z in deck]
    for a, b in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = mesh_from_bm(bm, "SITE_C_碰撞_吊桥桥面", [mat.paint("#FF00FF", 0.9, name="碰撞体_SITE_C")], coll)
    kit.uv_world_box(o)
    kit.tag(o, role="collider", float_ok=True)
    rope = [(0.018 * math.cos(2 * math.pi * k / 6), 0.018 * math.sin(2 * math.pi * k / 6)) for k in range(6)]
    for sx in (-1, 1):
        lo = [(x + sx * (W / 2 + 0.02), y0 + L * k / 20, zd(k / 20) - 0.05) for k in range(21)]
        hi = [(x + sx * (W / 2 + 0.02), y0 + L * k / 20, Z + 1.15 - sag * 0.4 * 4 * (k / 20) * (1 - k / 20)) for k in range(21)]
        for nm, pl in (("下绳", lo), ("扶手绳", hi)):
            o = kit.sweep(pl, rope, mat=M["rope"], name="SITE_C_吊桥" + nm, coll=coll)
            kit.tag(o, role="railing", float_ok=True)
        # 绳网（竖带，按长度和高度铺 UV）
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        prev = None
        for k in range(21):
            a = bm.verts.new(lo[k])
            b = bm.verts.new(hi[k])
            if prev:
                f = bm.faces.new((prev[0], a, b, prev[1]))
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.y, lp.vert.co.z)
            prev = (a, b)
        o = mesh_from_bm(bm, "SITE_C_吊桥绳网", [M["net"]], coll)
        kit.tag(o, role="railing", float_ok=True, label_zh="绳网吊桥（网眼 0.1 m 菱形，净空约 0.06）")
        # 每 1 m 一根吊绳立杆
        for k in range(0, 21, 3):
            o = kit.sweep([lo[k], hi[k]], rope, mat=M["rope"], name="SITE_C_吊桥竖绳", coll=coll)
            kit.tag(o, role="railing", float_ok=True)
    log("吊桥 %.1f m，木板 %d 块" % (L, n + 1))


# =========================================================================== 蝴蝶花园 + 玻璃蝴蝶屋
def build_butterfly(coll, coll_hi, coll_web, coll_sc):
    X0, Y0, X1, Y1 = 88.0, 35.0, 124.0, 75.0
    hx0, hx1, hy0, hy1 = 100.0, 112.0, 53.0, 61.0
    # 花床覆盖土（整块）+ 砾石路
    o = kit.extrude_polygon(rect(X0 + 0.1, Y0 + 0.1, X1 - 0.1, Y1 - 0.1), -0.03, 0.015, "树皮覆盖土", "SITE_C_蝴蝶园花床", coll)
    kit.tag(o, role="floor", label_zh="蝴蝶花园花床")
    walks = [[(106, 35.2), (106, 53)], [(106, 61), (106, 74.8)], [(88.2, 57), (100, 57)], [(112, 57), (123.8, 57)],
             [(98, 51), (114, 51), (114, 63), (98, 63), (98, 51)]]
    for k, cl in enumerate(walks):
        o = kit.extrude_polygon(strip_poly(cl, 1.8), -0.02, 0.03 + 0.001 * k, "砾石路", "SITE_C_蝴蝶园小路_%d" % k, coll)
        kit.tag(o, role="floor", collide=True)
    # 玻璃屋：石基 0.3 + 白钢架 + 玻璃（南面正中开门）
    o = kit.extrude_polygon(rect(hx0, hy0, hx1, hy1), -0.03, 0.3, "石灰岩_光面", "SITE_C_蝴蝶屋石基", coll,
                            holes=[rect(hx0 + 0.25, hy0 + 0.25, hx1 - 0.25, hy1 - 0.25)])
    kit.tag(o, role="wall", collide=True)
    o = kit.extrude_polygon(rect(hx0 + 0.25, hy0 + 0.25, hx1 - 0.25, hy1 - 0.25), -0.03, 0.05, "砾石路", "SITE_C_蝴蝶屋地面",
                            coll)
    kit.tag(o, role="floor")
    o = kit.extrude_polygon(rect(105.3, hy0 - 0.05, 106.7, hy0 + 0.3), 0.0, 0.32, "石灰岩_光面", "SITE_C_蝴蝶屋门槛", coll)
    eave, ridge = 2.9, 4.7
    fw = 0.06
    W = "漆金属_白"
    xs = [hx0 + (hx1 - hx0) * k / 8 for k in range(9)]
    ys = [hy0 + (hy1 - hy0) * k / 5 for k in range(6)]
    for x in xs:
        for y in (hy0 + 0.05, hy1 - 0.05):
            if not (abs(x - 106.0) < 0.01 and y < hy0 + 0.1):      # 南门正中不立柱
                kit.box((fw, fw, eave - 0.3), (x, y, 0.3), None, W, "SITE_C_蝴蝶屋立柱", coll, anchor="bottom")
        beam3d((x, hy0 + 0.05, eave), (x, (hy0 + hy1) / 2, ridge), fw, W, "SITE_C_蝴蝶屋椽", coll, float_ok=True)
        beam3d((x, hy1 - 0.05, eave), (x, (hy0 + hy1) / 2, ridge), fw, W, "SITE_C_蝴蝶屋椽", coll, float_ok=True)
    for y in ys[1:-1]:
        for x in (hx0 + 0.05, hx1 - 0.05):
            kit.box((fw, fw, eave - 0.3), (x, y, 0.3), None, W, "SITE_C_蝴蝶屋立柱", coll, anchor="bottom")
    for y in (hy0 + 0.05, hy1 - 0.05):
        box_between((hx0, y), (hx1, y), 0.1, 0.1, eave - 0.05, W, "SITE_C_蝴蝶屋檐梁", coll, float_ok=True)
        for xa, xb, tail in (((hx0, 105.3, ""), (106.7, hx1, "_东")) if y < hy0 + 0.1 else ((hx0, hx1, ""),)):   # 南门处断开
            box_between((xa, y), (xb, y), 0.08, 0.08, 1.2, W, "SITE_C_蝴蝶屋腰梁" + tail, coll, float_ok=True)
    for x in (hx0 + 0.05, hx1 - 0.05):
        box_between((x, hy0), (x, hy1), 0.1, 0.1, eave - 0.05, W, "SITE_C_蝴蝶屋檐梁", coll, float_ok=True)
    box_between((hx0, (hy0 + hy1) / 2), (hx1, (hy0 + hy1) / 2), 0.12, 0.12, ridge - 0.06, W, "SITE_C_蝴蝶屋屋脊", coll,
                float_ok=True)
    G = "玻璃_清"
    gl = []
    gl.append(vquad((hx0, hy0 + 0.02), (105.3, hy0 + 0.02), 0.3, eave, "SITE_C_蝴蝶屋玻璃", mat.get(G), 1.0, coll=coll))
    gl.append(vquad((106.7, hy0 + 0.02), (hx1, hy0 + 0.02), 0.3, eave, "SITE_C_蝴蝶屋玻璃", mat.get(G), 1.0, coll=coll))
    gl.append(vquad((105.3, hy0 + 0.02), (106.7, hy0 + 0.02), 2.3, eave, "SITE_C_蝴蝶屋玻璃", mat.get(G), 1.0, coll=coll))
    gl.append(vquad((hx1, hy1 - 0.02), (hx0, hy1 - 0.02), 0.3, eave, "SITE_C_蝴蝶屋玻璃", mat.get(G), 1.0, coll=coll))
    gl.append(vquad((hx0 + 0.02, hy1), (hx0 + 0.02, hy0), 0.3, eave, "SITE_C_蝴蝶屋玻璃", mat.get(G), 1.0, coll=coll))
    gl.append(vquad((hx1 - 0.02, hy0), (hx1 - 0.02, hy1), 0.3, eave, "SITE_C_蝴蝶屋玻璃", mat.get(G), 1.0, coll=coll))
    for yy in (hy0, hy1):
        bm = bmesh.new()
        ym = (hy0 + hy1) / 2
        a = bm.verts.new((hx0 + 0.02, yy, eave))
        b = bm.verts.new((hx0 + 0.02, ym, ridge))
        c = bm.verts.new((hx1 - 0.02, ym, ridge))
        d = bm.verts.new((hx1 - 0.02, yy, eave))
        bm.faces.new((a, b, c, d))
        gl.append(mesh_from_bm(bm, "SITE_C_蝴蝶屋玻璃顶", [mat.get(G)], coll))
    for x in (hx0 + 0.02, hx1 - 0.02):
        bm = bmesh.new()
        a = bm.verts.new((x, hy0, eave))
        b = bm.verts.new((x, hy1, eave))
        c = bm.verts.new((x, (hy0 + hy1) / 2, ridge))
        bm.faces.new((a, b, c))
        gl.append(mesh_from_bm(bm, "SITE_C_蝴蝶屋玻璃山墙", [mat.get(G)], coll))
    for o in gl:
        kit.tag(o, role="glass", float_ok=True, label_zh="玻璃蝴蝶屋")
    # 门：两扇玻璃门（开着），门框
    for hinge in (105.33, 106.67):          # 两扇向外开 90°，贴在门洞两侧
        o = kit.box((0.03, 0.68, 2.0), (hinge, hy0 - 0.36, 0.3), None, "玻璃_清", "SITE_C_蝴蝶屋门扇", coll,
                    anchor="bottom")
        kit.tag(o, role="door", label_zh="蝴蝶屋门（开着）", float_ok=True)
    o = kit.box((1.5, 0.1, 0.1), (106.0, hy0, 2.3), None, W, "SITE_C_蝴蝶屋门楣", coll, anchor="bottom")
    kit.tag(o, float_ok=True)
    kit.place("bench_painted", (106.0, 59.6, 0.05), 180, coll=coll, name="SITE_C_蝴蝶屋长凳", label_zh="长凳")
    kit.place("bench_painted", (102.0, 52.0, 0.03), 180, coll=coll, name="SITE_C_蝴蝶园长凳", label_zh="长凳")
    log("蝴蝶花园硬景好了")


BUTTERFLY_RANGES = []


def place_butterflies(coll, coll_hi):
    spots = [(106, 57, 1.3), (104, 56, 1.8), (108, 58, 1.1), (110, 55, 1.6),       # 蝴蝶屋里
             (95, 45, 1.2), (115, 45, 1.5), (95, 69, 1.0), (117, 68, 1.4),            # 蝴蝶园
             (-12, 90, 1.1), (14, 95, 1.3), (-20, 40, 1.6), (20, 44, 1.2),           # 玫瑰园、大草坪
              (100, 49, 1.0), (112, 48, 1.4), (93, 61, 1.2), (119, 55, 0.9), (103, 66, 1.6), (109, 70, 1.1),
              (91, 41, 0.9), (120, 41, 1.3), (103, 58, 2.3), (109, 55, 2.0), (99, 44, 1.7), (116, 62, 1.9),
              (-4.5, 36, 1.0), (4.8, 41, 1.3), (-5.2, 46, 0.9), (5.4, 34, 1.1), (-6, 92, 1.4), (8, 87, 0.9),
              (3, 99, 1.6), (-14, 46, 1.0), (14, 46, 1.2), (44, 80, 1.0), (60, 82, 1.3), (-38, 46, 1.1)]
    for i, (x, y, z) in enumerate(spots):
        aid = "butterfly_monarch" if i % 2 else "butterfly_b"
        tgt = coll if i in (0, 4, 8) else coll_hi
        o = kit.place(aid, (x, y, z), RNG.uniform(0, 360), 1.6, coll=tgt, name="SITE_C_蝴蝶", anim="butterfly",
                      float_ok=True, label_zh="蝴蝶")
        kit.tag(o, role="anim")
    BUTTERFLY_RANGES.extend([rect(88, 35, 124, 75), rect(-30, 84, 30, 100), rect(-34, 31, 34, 52)])
    log("蝴蝶 %d 只" % len(spots))


# =========================================================================== 宠物院（猫的一半加顶网）
def build_petyard(coll, coll_hi):
    X0, Y0, X1, Y1 = -40.0, 15.0, -28.0, 30.0
    XM = -34.0          # 西半边猫院（加顶网），东半边狗院
    H = 1.8
    o = kit.extrude_polygon(rect(X0 + 0.05, Y0 + 0.05, XM, Y1 - 0.05), -0.03, 0.02, "树皮覆盖土", "SITE_C_猫院地面", coll)
    kit.tag(o, role="floor", label_zh="猫院（树皮地面）")
    post = kit.box((0.09, 0.09, H + 0.05), (0, 0, -40), None, "胡桃木_深", "SITE_C_宠物院围栏柱", coll, anchor="bottom")
    edges = [((X0, Y0), (X1, Y0), []), ((X1, Y0), (X1, Y1), [(17.0, 1.2)]), ((X1, Y1), (X0, Y1), [(-32.8, 1.2)]),
             ((X0, Y1), (X0, Y0), []), ((XM, Y0), (XM, Y1), [(22.0, 1.0)])]
    nposts = 0
    for (a, b, gates) in edges:
        a, b = Vector(a), Vector(b)
        L = (b - a).length
        d = (b - a).normalized()
        segs = [(0.0, L)]
        for g, gw in gates:
            t = (g - a.y) if abs(d.y) > 0.5 else (g - a.x)
            t = t * (1 if (d.y > 0.5 or d.x > 0.5) else -1)
            nseg = []
            for s0, s1 in segs:
                if t - gw / 2 > s0:
                    nseg.append((s0, t - gw / 2))
                if t + gw / 2 < s1:
                    nseg.append((t + gw / 2, s1))
            segs = nseg
            gp = a + d * t
            # 门扇（木框铁丝网，关着）
            gl = vquad(tuple(gp - d * gw / 2), tuple(gp + d * gw / 2), 0.08, H - 0.05, "SITE_C_宠物院门", M["wire"], 2.5,
                       coll=coll, v_per_m=2.5, role="door", float_ok=True, label_zh="宠物院门（自闭）")
        for s0, s1 in segs:
            n = max(1, int(round((s1 - s0) / 2.0)))
            for k in range(n + 1):
                p = a + d * (s0 + (s1 - s0) * k / n)
                kit.dup(post, (p.x, p.y, 0.0), name="SITE_C_宠物院围栏柱")
                nposts += 1
            pa, pb = a + d * s0, a + d * s1
            vquad(tuple(pa), tuple(pb), 0.05, H, "SITE_C_宠物院铁丝网", M["wire"], 2.5, coll=coll, v_per_m=2.5,
                  role="railing", float_ok=True, label_zh="宠物院围栏（1.8 m）")
            box_between(tuple(pa), tuple(pb), 0.07, 0.07, H - 0.02, "胡桃木_深", "SITE_C_宠物院顶横杆", coll)
    bpy.data.objects.remove(post, do_unlink=True)
    # 猫院顶网 + 顶梁
    o = hplate(rect(X0, Y0, XM, Y1), H + 0.03, "SITE_C_猫院顶网", M["wire"], coll, uv_m=0.4, role="railing", float_ok=True,
               label_zh="猫院顶网（防猫翻出）")
    for y in (Y0 + 3.75, Y0 + 7.5, Y0 + 11.25):
        box_between((X0, y), (XM, y), 0.07, 0.07, H - 0.02, "胡桃木_深", "SITE_C_猫院顶梁", coll)
    # 猫爬架：3 根剑麻柱 + 平台
    cx, cy = -38.0, 25.0
    for (dx, dy, h) in ((0, 0, 1.40), (0.7, 0.4, 1.05), (-0.2, 0.9, 0.6)):
        kit.cylinder(0.06, h, (cx + dx, cy + dy, 0.02), None, M["sisal"], "SITE_C_猫爬架柱", coll, segments=12)
        kit.beveled_box((0.55, 0.45, 0.04), (cx + dx, cy + dy, 0.02 + h), None, "地毯_米白", "SITE_C_猫爬架台",
                        coll, anchor="bottom")
    kit.beveled_box((0.7, 0.6, 0.04), (cx + 0.2, cy + 0.3, 0.02), None, "白橡木", "SITE_C_猫爬架底板", coll, anchor="bottom")
    # 猫屋、狗屋
    small_house(coll, (-38.6, 18.0), 1.2, 0.9, 0.75, 0.45, "SITE_C_猫屋", "猫屋")
    small_house(coll, (-30.0, 27.4), 1.0, 1.4, 0.9, 0.5, "SITE_C_狗屋", "狗屋")
    kit.cylinder(0.14, 0.07, (-31.0, 25.6, 0.0), None, M["bowl"], "SITE_C_狗碗", coll, segments=16, r_top=0.17)
    # 宠物
    o = kit.place("cat_grey", (cx, cy, 0.02 + 1.40 + 0.04), 200, 1.0, coll=coll, name="SITE_C_猫", species="cat",
                  label_zh="猫咪")
    kit.place("dog_beagle", (-31.2, 23.0, 0.0), 140, 1.0, coll=coll, name="SITE_C_狗", species="dog", label_zh="小狗")
    kit.place("cat_walk", (-36.0, 20.5, 0.02), 60, 1.0, coll=coll_hi, name="SITE_C_猫_走", species="cat")
    log("宠物院围栏柱 %d 根" % nposts)


def small_house(coll, c, w, d, h, rr, name, label):
    x, y = c
    kit.beveled_box((w, d, h), (x, y, 0.02), None, "白橡木", name + "_墙", coll, anchor="bottom")
    kit.box((0.36, 0.03, 0.42), (x, y - d / 2 - 0.005, 0.04), None, "胡桃木_深", name + "_门洞", coll, anchor="bottom")
    pitch = math.atan2(rr, w / 2)
    sl = (w / 2 + 0.08) / math.cos(pitch)
    for s in (-1, 1):
        hh = w / 2 + 0.08
        zc = h + 0.02 + rr - (hh / 2) * math.tan(pitch) + 0.025
        o = kit.box((sl, d + 0.16, 0.04), (x + s * hh / 2, y, zc), (0, s * math.degrees(pitch), 0),
                    M["roof_red"], name + "_屋面", coll)
        kit.tag(o, role="roof", label_zh=label)
    # 山墙三角
    for yy in (y - d / 2, y + d / 2):
        bm = bmesh.new()
        a = bm.verts.new((x - w / 2, yy, h + 0.02))
        b = bm.verts.new((x + w / 2, yy, h + 0.02))
        c = bm.verts.new((x, yy, h + 0.02 + rr))
        bm.faces.new((a, b, c))
        o = mesh_from_bm(bm, name + "_山墙", [mat.get("白橡木")], coll)
        kit.uv_world_box(o)
        kit.tag(o, role="wall", float_ok=True)


# =========================================================================== 堆肥点
def build_compost(coll):
    cx, cy = -116.0, 30.0
    o = kit.extrude_polygon(rect(cx - 3.2, cy - 1.6, cx + 3.2, cy + 1.4), -0.03, 0.08, "混凝土_光面", "SITE_C_堆肥台", coll)
    kit.tag(o, role="floor", label_zh="堆肥点")
    slat = kit.box((1.9, 0.03, 0.12), (0, 0, -40), None, "白橡木", "SITE_C_堆肥仓板", coll, anchor="bottom")
    for b in range(3):
        bx = cx - 2.0 + 2.0 * b
        for k in range(8):
            kit.dup(slat, (bx, cy + 1.2, 0.1 + k * 0.14), name="SITE_C_堆肥仓板")
        for sx in (-0.95, 0.95):
            for k in range(8):
                kit.dup(slat, (bx + sx, cy + 0.25, 0.1 + k * 0.14), 90, name="SITE_C_堆肥仓板")
            for py in (cy - 0.7, cy + 1.2):
                kit.box((0.09, 0.09, 1.22), (bx + sx, py, 0.02), None, "胡桃木_深", "SITE_C_堆肥仓柱", coll, anchor="bottom")
        for so in coll.all_objects:
            if so.name.startswith("SITE_C_堆肥仓板"):
                so["float_ok"] = True
        o = kit.lathe([(0, 0), (0.85, 0), (0.7, 0.35), (0.35, 0.62), (0, 0.7)], 16, (bx, cy + 0.3, 0.08), 0, M["soil"],
                      "SITE_C_堆肥堆", coll)
        kit.tag(o, label_zh="堆肥")
    bpy.data.objects.remove(slat, do_unlink=True)


# =========================================================================== 内侧绿篱、空地大树、草坪小品
def build_inner_hedge(coll_hi, coll_web):
    for k, (xa, xb) in enumerate(((-127.6, -42.0), (-42.0, 42.0), (42.0, 127.6))):
        hedge_both((xa, 137.8), (xb, 137.8), 1.4, 2.0, "SITE_C_内侧绿篱_%d" % k, coll_hi, coll_web, M["box"],
                   "围墙内侧绿篱", ext=0.0)


def free_tree_ok(x, y):
    if not in_zone_r(x, y, 5.0):
        return False
    for gid in ("GZ_LAWN", "GZ_MAZE", "GZ_BUTTERFLY", "GZ_ROSE", "GZ_GROVE", "GZ_WOOD", "GZ_PETYARD", "GZ_HEDGE"):
        p = GZ[gid]["polygon"]
        xs = [q[0] for q in p]
        ys = [q[1] for q in p]
        if min(xs) - 4 <= x <= max(xs) + 4 and min(ys) - 4 <= y <= max(ys) + 4:
            return False
    if -35 <= x <= 35 and -6 <= y <= 33:          # 城堡和门外平台
        return False
    if -35 <= x <= 28 and 50 <= y <= 83:          # 泳池护栏外
        return False
    if ((x - 52) / 26.0) ** 2 + ((y - 100) / 17.0) ** 2 < 1:   # 锦鲤池
        return False
    if near_path(x, y, 3.0):
        return False
    if x < -118 and y < 42:                       # 服务车道和堆肥点旁
        return False
    if abs(x) > 122 or y > 132:
        return False
    if G.busy(x, y, 3.0):
        return False
    if -50.5 <= x <= -31.5 and -4 <= y <= 14.5:   # 草坡另外摆
        return False
    return True


def build_free_trees(coll, coll_hi, coll_web):
    pts = kit.scatter_points(rect(-128, -4, 128, 139), 13.0, seed=31)
    n = 0
    kinds = ["oak", "maple", "ash", "spruce", "oak_m", "willow", "sakura", "birch"]
    for i, (x, y) in enumerate(pts):
        if not free_tree_ok(x, y):
            continue
        k = kinds[i % len(kinds)]
        s = RNG.uniform(0.7, 0.95)
        put_tree(k, x, y, 0.0, coll_hi, coll_web, None, scale=s)
        n += 1
    # 西花园草坡：坡顶一棵大橡树 + 长凳
    for o in (put_tree("oak", -43.5, 7.5, mound_h(-43.5, 7.5) - 0.05, coll_hi, coll_web, "草坡大橡树", scale=0.85),):
        kit.tag(o, float_ok=True)        # 种在坡上，树冠下坡面低，射线判会误报
    kit.place("bench_painted", (-38.6, 4.0, mound_h(-38.6, 4.0) - 0.04), 120, coll=coll, name="SITE_C_草坡长凳",
              label_zh="长凳")
    log("空地大树 %d 棵" % n)


def build_lawn_props(coll, coll_hi, coll_web):
    # 草坪四角长凳、草坪两侧绣球花丛、城堡墙根黄杨球
    for (x, y, r) in ((-30.0, 33.5, -90), (30.0, 33.5, 90), (-30.0, 49.5, -90), (30.0, 49.5, 90)):
        kit.place("bench_painted", (x, y, 0.0), r, coll=coll, name="SITE_C_草坪长凳", label_zh="长凳")
    for x in (-3.4, 3.4):
        for y in (35.0, 41.0, 47.0):
            kit.place("lamp_post_vintage", (x, y, 0.0), 0 if x > 0 else 180, 1.0, coll=coll_hi, name="SITE_C_庭院灯",
                      label_zh="庭院灯")
            kit.light("point", (x, y, 2.75), 35, 2700, 0.08, name="SITE_C_庭院灯光", coll=coll_hi, web_role="night_light")
            # 合装小修（清单第四节）：网页两档加简化庭院灯（黑铁底座 + 方杆 + 发光灯罩 + 四坡顶，约 50 三角），位置同高精
            for (sz, z0, nm) in (((0.30, 0.30, 0.30), 0.0, "底座"), ((0.08, 0.08, 2.25), 0.30, "杆"),
                                 ((0.20, 0.20, 0.04), 2.55, "灯托")):
                pt = kit.box(sz, (x, y, z0), None, "漆金属_黑", "SITE_C_网页庭院灯" + nm, coll_web, anchor="bottom")
                kit.tag(pt, label_zh="庭院灯")
            lg = kit.box((0.24, 0.24, 0.36), (x, y, 2.59), None, None, "SITE_C_网页庭院灯罩", coll_web, anchor="bottom")
            mat.apply(lg, M["lantern"])
            kit.tag(lg, web_role="lamp", role="light", label_zh="庭院灯")
            tp = kit.lathe([(0, 0), (0.21, 0), (0.21, 0.02), (0, 0.16)], 4, (x, y, 2.95), (0, 0, 45), "漆金属_黑",
                           "SITE_C_网页庭院灯顶", coll_web)
            kit.tag(tp, label_zh="庭院灯")
    for x in list(range(-19, -12, 2)) + list(range(13, 20, 2)):
        kit.place("boxwood_ball", (x, 26.0, 0.0), RNG.uniform(0, 360), 1.0, coll=coll_hi, name="SITE_C_墙根黄杨球")
    for y in range(-2, 24, 3):
        for sx in (-1, 1):
            x = sx * 24.9
            if (sx > 0 and (3.5 < y < 10.5 or 9 < y < 15.5 or 16 < y < 21.5)) or \
               (sx < 0 and (4.8 < y < 10 or 9 < y < 19.5)):
                continue
            if not in_zone_r(x, y, 0.5):
                continue
            kit.place("shrub_hydrangea", (x, y, 0.0), RNG.uniform(0, 360), 0.8, coll=coll_hi, name="SITE_C_墙根绣球")
    # 小动物：兔子、小鸟
    for (x, y, r) in ((-24.0, 47.0, 30), (-22.8, 47.6, 200), (26.0, 120.0, 80)):
        kit.place("rabbit_b" if r != 200 else "rabbit_c", (x, y, 0.0), r, 1.0, coll=coll_hi, name="SITE_C_野兔",
                  species="rabbit", anim="animal", label_zh="小兔子")


# =========================================================================== 检查
def e48_check(colls):
    bad = []
    bpy.context.view_layer.update()
    for c in colls:
        for o in c.all_objects:
            if o.type not in ("MESH", "EMPTY") or o.name.startswith("SITE_C_草地_") or o.get("x_card"):
                continue
            ws = [o.matrix_world @ Vector(cc) for cc in o.bound_box]
            xs = [p.x for p in ws]
            ys = [p.y for p in ws]
            if max(xs) > E8_RECT[0] + 0.05 and min(xs) < E8_RECT[2] - 0.05 and max(ys) > E8_RECT[1] + 0.05 and \
                    min(ys) < E8_RECT[3] - 0.05:
                bad.append(o.name)
    return bad


def scatter_checks(c):
    objs = [o for o in c.all_objects if o.type == "MESH" or o.instance_collection]
    bpy.context.view_layer.update()
    out = []
    for o in objs:
        bb = o.instance_collection.objects[0].bound_box if o.instance_collection else o.bound_box
        ws = [o.matrix_world @ Vector(cc) for cc in bb]
        xs = [p.x for p in ws]
        ys = [p.y for p in ws]
        corners = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
        if not all(in_zone(x, y, 0.05) for x, y in corners):
            out.append(o.name)
    return dict(n=len(objs), outside=out)


# =========================================================================== 主流程
def main():
    args = kit.parse_args([("code", CODE)])
    kit.reset_scene()
    coll = kit.use(kit.collection(CODE))
    coll_web = kit.collection(CODE + "_网页", CODE)
    coll_hi = kit.collection(CODE + "_高精")
    coll_sc = kit.collection(CODE + "_高精_成片草花")
    CUR.update(coll=coll, hi=coll_hi, sc=coll_sc, web=coll_web)
    make_mats()
    log("材质好了")
    tree_variants()
    G.setup(sys.modules[__name__])
    G.make_trees()
    G.make_patches()
    G.make_vines()
    log("花丛和树的网格好了")
    work = os.path.join(ROOT, "_work_SITE_C", "r5", "atlas")
    os.makedirs(work, exist_ok=True)
    card_mats = G.make_atlases(TEX, work)
    log("网页图集好了")
    for m, stem, rg in ((card_mats[0], "SITE_C_花卡", 0.8), (card_mats[1], "SITE_C_树卡", 0.85),
                        (card_mats[2], "SITE_C_叶簇卡", 0.82), (M["birch"], "SITE_C_白桦树皮", 0.75),
                        (M["yew"], "SITE_C_紫杉叶", 0.85), (M["box"], "SITE_C_黄杨叶", 0.82)):
        add_relief(m, stem, rg)
    log("法线和粗糙度图补齐")

    kit.use(coll)
    build_ground(coll)
    build_paths(coll)
    build_door_platforms(coll)
    build_wall(coll)
    build_maze(coll, coll_hi, coll_web)
    build_rose_garden(coll, coll_hi, coll_web, coll_sc)
    build_birch_wood(coll, coll_hi, coll_web, coll_sc)
    build_orchard(coll, coll_hi, coll_web)
    build_butterfly(coll, coll_hi, coll_web, coll_sc)
    place_butterflies(coll, coll_hi)
    build_petyard(coll, coll_hi)
    build_compost(coll)
    build_inner_hedge(coll_hi, coll_web)
    log("绿篱标准段实例：高精 %d 个、网页 %d 个，共用网格 %d 个" % (HEDGE_N[0], HEDGE_N[1], len(HMOD)))
    build_lawn_props(coll, coll_hi, coll_web)
    G.layout(coll, coll_hi)
    build_free_trees(coll, coll_hi, coll_web)
    G.fill()
    kit.use(coll)
    log("花丛实例 %d、树 %d" % (G.COUNT["patch"], G.COUNT["tree"]))
    n_card = G.build_web(coll_web, card_mats, False)
    log("网页薄片三角 %d" % n_card)

    for c in (coll, coll_hi, coll_sc, bpy.data.collections[CODE + "_高精_萤火虫"]):
        kit.tag_all(c, module=CODE, level="SITE")
    st = kit.stats(coll)
    st_hi = kit.stats(coll_hi)
    st_sc = kit.stats(coll_sc)
    fast = bool(os.environ.get("SITE_C_FAST"))     # 草稿：跳过越界/悬空射线检查
    log("开始检查")
    zc = dict(outside=[]) if fast else kit.zone_check(coll, CODE)
    zc_hi = dict(outside=[]) if fast else kit.zone_check(coll_hi, CODE)
    log("越界查完")
    sc_chk = scatter_checks(coll_sc)
    for nm in sc_chk["outside"]:          # 出界的零星草丛直接删
        o = bpy.data.objects.get(nm)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    sc_chk["deleted"] = len(sc_chk["outside"])
    sc_chk2 = scatter_checks(coll_sc)
    sc_chk["outside_after_delete"] = sc_chk2["outside"]
    st_sc = kit.stats(coll_sc)
    root_c = bpy.context.scene.collection          # 成片花丛先摘下来，悬空射线快很多
    linked = coll_sc.name in root_c.children
    if linked:
        root_c.children.unlink(coll_sc)
    fl = [] if fast else kit.floating_check(coll)
    fl_hi = [] if fast else kit.floating_check(coll_hi)
    if linked:
        root_c.children.link(coll_sc)
    log("悬空查完")
    e48 = e48_check((coll, coll_hi, coll_sc))
    log("网页三角 %d（去重 %d），高精集合 %d，成片草花 %d" % (st["tris_total"], st["tris_unique"], st_hi["tris_total"],
                                                st_sc["tris_total"]))
    log("越界 网页 %d / 高精 %d / 草花 %d；悬空 %d / %d；压 E4E8 地块 %d" % (
        len(zc["outside"]), len(zc_hi["outside"]), len(sc_chk["outside"]), len(fl), len(fl_hi), len(e48)))
    for o in zc["outside"][:25]:
        log("  越界：%s" % o)
    for o in zc_hi["outside"][:25]:
        log("  越界(高精)：%s" % o)
    for o in sc_chk["outside"][:10]:
        log("  越界(草花)：%s" % o)
    for o in fl[:25]:
        log("  悬空：%s" % o)
    for o in fl_hi[:25]:
        log("  悬空(高精)：%s" % o)
    for o in e48[:10]:
        log("  压 E4/E8：%s" % o)

    coll_web.hide_render = True
    log("实例打包 %d 个 -> %d 种点云" % G.pack_instances([coll_sc, coll_hi]))
    log("物体数 %d" % len(bpy.data.objects))
    os.makedirs(OUT, exist_ok=True)
    kit.save_blend(os.path.join(OUT, CODE + ".blend"))
    log("存好 .blend")

    info = info_m = st_m = None
    if not args.no_export:
        info = kit.export_glb(os.path.join(OUT, CODE + ".glb"), coll, root=CODE, image_format="WEBP", anim=False)
        log("桌面 glb：%s" % {k: info.get(k) for k in ("size_mb", "instanced_nodes", "meshes", "images")} if info else "-")
        # 手机版：去掉花、蝴蝶、萤火虫、长凳、宠物、凉亭柱换简、树冠减面、栏杆竖杆
        kill_pre = ("SITE_C_玫瑰园花钵", "SITE_C_蝴蝶", "SITE_C_香草坛篱", "SITE_C_树屋小旗", "SITE_C_萤火虫", "SITE_C_凉亭长凳", "SITE_C_玫瑰园长凳", "SITE_C_草坪长凳",
                    "SITE_C_蝴蝶屋长凳", "SITE_C_蝴蝶园长凳", "SITE_C_猫", "SITE_C_狗", "SITE_C_树屋栏杆_栏杆",
                    "SITE_C_树屋楼梯栏杆", "SITE_C_蘑菇灯", "SITE_C_栈道桩", "SITE_C_栈道栏柱", "SITE_C_柱灯",
                    "SITE_C_砖柱础", "SITE_C_堆肥仓板", "SITE_C_网页灌木", "SITE_C_吊桥竖绳",
                    "SITE_C_猫爬架", "SITE_C_蝴蝶屋腰梁", "SITE_C_蝴蝶屋椽")
        kill = [o for o in coll.all_objects if any(o.name.startswith(p) for p in kill_pre)]
        for o in kill:
            for ch in list(o.children_recursive):
                bpy.data.objects.remove(ch, do_unlink=True)
            bpy.data.objects.remove(o, do_unlink=True)
        done = {}
        for o in list(coll.all_objects):
            if o.type == "MESH" and o.name.startswith("SITE_C_西花园草坡"):
                if o.data.name not in done:
                    done[o.data.name] = decimated_copy(o.data, 0.3, o.data.name + "_手机")
                o.data = done[o.data.name]
        G.mobile_slim(coll)
        G.build_web(coll_web, card_mats, True)
        for m in card_mats:
            drop_relief(m)
        for img in bpy.data.images:
            if img.size[0] >= 2048:
                img.scale(img.size[0] // 2, img.size[1] // 2)
        # 砖柱、柱帽换不倒角的盒子（倒角版一根 108 面）
        simple = {}
        for o in list(coll.all_objects):
            for pre, sz in (("SITE_C_砖柱", (0.6, 0.6, 2.55)), ("SITE_C_柱帽", (0.76, 0.76, 0.1))):
                if o.type == "MESH" and o.name.split(".")[0] == pre:
                    if pre not in simple:
                        b = kit.box(sz, (0, 0, -40), None, o.data.materials[0], "_简_" + pre, coll, anchor="bottom")
                        simple[pre] = b.data
                        bpy.data.objects.remove(b, do_unlink=True)
                    o.data = simple[pre]
        G.mobile_reduce(coll)
        kit.tag_all(coll, module=CODE, level="SITE")
        st_m = kit.stats(coll)
        log("手机版三角 %d" % st_m["tris_total"])
        grp = {}
        for o in coll.all_objects:
            if o.type == "MESH":
                kk = o.name.split(".")[0].rstrip("0123456789_")
                grp[kk] = grp.get(kk, 0) + sum(len(p.vertices) - 2 for p in o.data.polygons)
        for kk, v in sorted(grp.items(), key=lambda x: -x[1])[:15]:
            log("   手机面数 %-28s %d" % (kk, v))
        info_m = kit.export_glb(os.path.join(OUT, CODE + "-手机.glb"), coll, root=CODE, image_format="WEBP", anim=False)

    grp = {}
    anim = dict(butterflies=[dict(count=48, ranges=[list(map(list, r)) for r in BUTTERFLY_RANGES], z=[0.4, 2.2])],
                fireflies=dict(count=520, z=[0.3, 2.6], points_sample=[[round(a, 2) for a in p] for p in FIREFLY_PTS[::5]],
                               path=[[-30, 110], [30, 118], [70, 125]], band_m=7.0, color="#D8FF6A"),
                birds=[dict(count=8, center=[60, 100], radius=55, z=[8, 18])])
    with open(os.path.join(OUT, CODE + ".anim.json"), "w", encoding="utf-8") as f:
        json.dump(anim, f, ensure_ascii=False, indent=1)
    texs = {}
    for f in sorted(os.listdir(TEX)):
        if f.endswith(".png"):
            texs[f] = round(os.path.getsize(os.path.join(TEX, f)) / 1e6, 3)
    import resource
    res = dict(code=CODE, time=time.strftime("%Y-%m-%d %H:%M:%S"),
               tris_web_desktop=st["tris_total"], tris_web_desktop_unique=st["tris_unique"],
               tris_mobile=(st_m or {}).get("tris_total"), tris_hi_extra=st_hi["tris_total"],
               tris_hi_scatter=st_sc["tris_total"], budget=dict(desktop=WEB_TRI_BUDGET, mobile=MOB_TRI_BUDGET),
               materials=st["materials"], n_materials=st["n_materials"], n_images=st["n_images"],
               lights=st["lights"], placeholders=st["placeholders"] + st_hi["placeholders"] + st_sc["placeholders"],
               zone_check=zc, zone_check_hi=zc_hi, scatter_check=sc_chk, floating=fl, floating_hi=fl_hi,
               e4e8_overlap=e48, own_textures_mb=texs, patches=G.COUNT["patch"], trees=G.COUNT["tree"],
               objects_total=len(bpy.data.objects), glb=info, glb_mobile=info_m,
               blend=os.path.join(OUT, CODE + ".blend"), warnings=list(kit.WARNINGS),
               hedge_instances=dict(hi=HEDGE_N[0], web=HEDGE_N[1], shared_meshes=len(HMOD)),
               unique_meshes_hi=len({o.data.name for o in coll_hi.all_objects if o.type == "MESH"}),
               unique_meshes_scatter=len({o.data.name for o in coll_sc.all_objects if o.type == "MESH"}),
               objects_scatter=len(coll_sc.all_objects),
               peak_rss_gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2))
    with open(os.path.join(OUT, CODE + ".stats.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    log("本进程峰值内存 %.2f GB" % res["peak_rss_gb"])
    log("完成：网页 %d 三角，手机 %s，替身 %d" % (st["tris_total"], (st_m or {}).get("tris_total"), len(res["placeholders"])))


main()

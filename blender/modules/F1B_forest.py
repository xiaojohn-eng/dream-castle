# -*- coding: utf-8 -*-
"""F1B_forest.py —— 室内小森林和宠物角（第 5 版 v4）。节点名和键沿用上一版。
植物只用对猫狗无毒的：苔藓、波士顿蕨、竹芋、散尾葵、芭蕉、球兰、网纹草、雏菊。"""
import math
import random

import bpy
import numpy as np
from mathutils import Euler, Vector

import kit
import F1B_game
import F1B_kit as K

R = "F1_PETS"
F = 0.15
CL = 3.55
X0, X1, Y0, Y1 = -23.9, -13.12, 12.1, 18.88
MX = -13.12                      # 东墙面
P17 = (-18.5, 15.5)
TREE_X, TREE_Y = -20.7, 17.3     # 树屋猫爬架（挪到西北角，给走得上去的树屋让地方）
HX = TREE_X + 0.5 * math.cos(math.radians(130))
HY = TREE_Y + 0.5 * math.sin(math.radians(130))
PATHS = (([(-18.5, 12.15), (-18.5, 14.8), (-21.0, 16.0), (-23.55, 16.0)], 1.0),
         ([(-18.5, 14.8), (-17.0, 17.75)], 0.9))
STONES = [(-17.55, 15.25), (-16.8, 15.05), (-16.3, 14.4), (-16.3, 15.9), (-16.25, 16.65)]
BED = (-18.75, 17.3)
LOG = (-21.75, 14.75)
BENCH = (-21.8, 12.35)
HUT = (-22.65, 13.6)
rng = random.Random(20261222)
INFO_TREE = {}
LOW = [False]


# ====================================================================== 贴图
def _wrap(img, cx, cy, r, fn):
    H, W = img.shape[:2]
    for dx in (-W, 0, W):
        for dy in (-H, 0, H):
            if -r < cx + dx < W + r and -r < cy + dy < H + r:
                fn(cx + dx, cy + dy)


def normal_tex(name, h, s):
    dx = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    dv = np.roll(h, 1, 0) - np.roll(h, -1, 0)
    n = np.stack([-dx * s, -dv * s, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return K.save_img(name, n * 0.5 + 0.5, "PNG")


def pbr(name, cpath, size_m=None, npath=None, rough=0.85, emit=0.0, nstr=1.0, spec=0.25, double=False):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = K.img_mat(name, cpath, size_m=size_m, rough=rough, emit=emit, double=double, spec=spec)
    if npath:
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(npath, check_existing=True)
        tx.image.colorspace_settings.name = "Non-Color"
        mps = [n for n in nt.nodes if n.type == "MAPPING"]
        if mps:
            nt.links.new(mps[0].outputs["Vector"], tx.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        nt.links.new(tx.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def moss_tex(name="苔藓皮", seed=31, c0="#2F5A1C", c1="#7FAE35"):
    S = 1024
    a, b, c = K.fbm(S, S, 210, seed), K.fbm(S, S, 46, seed + 5), K.fbm(S, S, 11, seed + 9)
    t = np.clip((a - 0.5) * 1.9 + (b - 0.5) * 1.1 + 0.5, 0, 1)[..., None]
    col = K.hx(c0) * (1 - t) + K.hx(c1) * t
    yel = np.clip((K.fbm(S, S, 130, seed + 40) - 0.6) * 4, 0, 1)[..., None]
    col = col * (1 - yel) + K.hx("#A7B846") * yel
    col = col * (0.62 + 0.76 * c)[..., None]
    rr = np.random.default_rng(seed)
    h = b * 0.55 + c * 0.45
    yy, xx = np.mgrid[-5:6, -5:6].astype(np.float32)
    dot = np.clip(1 - np.hypot(xx, yy) / 5.0, 0, 1)
    for _ in range(5200):
        px, py = rr.integers(6, S - 6), rr.integers(6, S - 6)
        k = dot * rr.uniform(0.25, 0.8)
        reg = col[py - 5:py + 6, px - 5:px + 6]
        reg[:] = reg * (1 - k[..., None]) + K.hx("#B6D563") * k[..., None]
        h[py - 5:py + 6, px - 5:px + 6] += k * 0.35
    return K.save_img(name, col, "JPEG", 88), normal_tex(name + "_法线", h, 3.2)


def litter_tex():
    S = 1024
    rr = random.Random(77)
    n1, n2 = K.fbm(S, S, 120, 71), K.fbm(S, S, 9, 72)
    img = np.zeros((S, S, 4), np.float32)
    img[..., :3] = K.hx("#4A3522") * (1 - n1[..., None]) + K.hx("#76573A") * n1[..., None]
    img[..., :3] *= (0.7 + 0.6 * n2)[..., None]
    for _ in range(420):                     # 小石子、木屑
        cx, cy = rr.random() * S, rr.random() * S
        ang, ln = rr.random() * 6.28, rr.uniform(8, 26)
        col = K.hx(rr.choice(["#8E7A5E", "#A99474", "#6D5138", "#B7A98E"]))
        _wrap(img, cx, cy, 40, lambda x, y: K._leaf(img, x, y, ang, ln, ln * 0.55, col, 3, vein=False, shape=0.9))
    for _ in range(90):                      # 细枝
        cx, cy = rr.random() * S, rr.random() * S
        ang, ln = rr.random() * 6.28, rr.uniform(60, 170)
        _wrap(img, cx, cy, 180, lambda x, y: K._line(img, (x, y), (x + ln * math.cos(ang), y + ln * math.sin(ang)),
                                                      3.4, 1.6, K.hx("#3B2A1A")))
    cols = ["#8A5A2B", "#A8702F", "#C79A3E", "#6F7A2E", "#8C8A34", "#B4552C", "#5E7C30", "#9A7B45"]
    for i in range(560):                     # 落叶
        cx, cy = rr.random() * S, rr.random() * S
        ang, ln = rr.random() * 6.28, rr.uniform(34, 84)
        wd, col, sd = ln * rr.uniform(0.42, 0.62), K.hx(rr.choice(cols)), 200 + i
        _wrap(img, cx, cy, 90, lambda x, y: K._leaf(img, x, y, ang, ln, wd, col, sd, shape=0.75))
    g = img[..., :3]
    h = g.mean(axis=-1) * 1.3 + n2 * 0.25
    return K.save_img("落叶土", g, "JPEG", 88), normal_tex("落叶土_法线", h, 2.4)


def flower_tex():
    S = 256
    img = np.zeros((S, S * 3, 4), np.float32)
    for k, (petal, core, n) in enumerate((("#FBF8EE", "#F2C230", 14), ("#F6C945", "#B5651D", 9), ("#F1A8C0", "#FFF2A8", 7))):
        cx, cy = 128 + 256 * k, 128
        for i in range(n):
            K._leaf(img, cx, cy, i * 2 * math.pi / n, 118, 40 if n > 10 else 62, K.hx(petal), 50 + i, vein=False,
                    shape=0.6)
        for i in range(8):
            K._leaf(img, cx - 26, cy, i * 0.8, 52, 40, K.hx(core), 80 + i, vein=False, shape=0.9)
    a = img[..., 3:4]
    img[..., :3] = img[..., :3] * np.clip(a * 4, 0, 1) + np.array((0.9, 0.85, 0.7), np.float32) * (1 - np.clip(a * 4, 0, 1))
    return K.save_img("小花", img, "PNG")


def butterfly_tex():
    S = 256
    img = np.zeros((S, S * 3, 4), np.float32)
    for k, (c, e) in enumerate((("#F0892C", "#2A1C14"), ("#3FA9E0", "#173049"), ("#F4D84A", "#6B4A10"))):
        cx = 128 + 256 * k
        for s in (-1, 1):
            for ang, ln, wd in ((-math.pi / 2 + s * 0.95, 128, 100), (math.pi / 2 - s * 0.85, 92, 82)):
                K._leaf(img, cx + s * 4, 128, ang, ln, wd, K.hx(e), 5, vein=False, shape=1.25)
                K._leaf(img, cx + s * 6, 128, ang, ln * 0.84, wd * 0.74, K.hx(c), 6, shape=1.25)
        K._line(img, (cx, 66), (cx, 186), 6, 6, K.hx("#241A12"))
    a = img[..., 3:4]
    img[..., :3] = img[..., :3] * np.clip(a * 4, 0, 1) + 0.4 * (1 - np.clip(a * 4, 0, 1))
    return K.save_img("蝴蝶", img, "PNG")


def sky_tex():
    """天窗天花：浅蓝天、白云、白色窗棂、四边探进来的树叶。2048×1300 对应 10.8×6.8 m。"""
    W, H = 2048, 1300
    rr = random.Random(9)
    v = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    col = K.hx("#BFE0F8") * (1 - v) + K.hx("#E4F2FB") * v
    col = np.repeat(col, W, axis=1)
    cl = np.clip((K.fbm(H, W, 330, 5, 5) - 0.47) * 3.4, 0, 1)[..., None]
    col = col * (1 - cl) + K.hx("#FFFFFF") * cl
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = col
    greens = ["#4E8A30", "#69A53C", "#8CC34A", "#3E7428", "#A5D160"]
    for c in range(30):                      # 四边树枝
        side = c % 4
        if side == 0:
            bx, by, a0 = rr.random() * W, -10, math.pi / 2
        elif side == 1:
            bx, by, a0 = rr.random() * W, H + 10, -math.pi / 2
        elif side == 2:
            bx, by, a0 = -10, rr.random() * H, 0.0
        else:
            bx, by, a0 = W + 10, rr.random() * H, math.pi
        ang, x, y = a0 + rr.uniform(-0.6, 0.6), bx, by
        for s in range(rr.randint(3, 7)):
            nx, ny = x + 55 * math.cos(ang), y + 55 * math.sin(ang)
            K._line(img, (x, y), (nx, ny), 10 - s, 9 - s, K.hx("#6E5A3C"))
            x, y, ang = nx, ny, ang + rr.uniform(-0.45, 0.45)
            for q in range(7):
                K._leaf(img, x + rr.uniform(-30, 30), y + rr.uniform(-30, 30), rr.random() * 6.28, rr.uniform(40, 76),
                        rr.uniform(22, 36), K.hx(rr.choice(greens)), 1000 + c * 60 + s * 8 + q)
    out = img[..., :3]
    for i in range(1, 8):                    # 窗棂
        x = int(W * i / 8)
        out[:, x - 7:x + 7] = K.hx("#F4F1E8")
        out[:, x + 7:x + 12] *= 0.82
    for j in range(1, 5):
        y = int(H * j / 5)
        out[y - 7:y + 7, :] = K.hx("#F4F1E8")
        out[y + 7:y + 12, :] *= 0.82
    return K.save_img("天窗", out, "JPEG", 90)


def mural_tex():
    """森林深处壁画：远处淡青树影、中景树干、近处蕨草。2048×870 对应 8×3.4 m，左右可接。"""
    W, H = 2048, 870
    rr = random.Random(13)
    v = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = np.repeat(K.hx("#EEF7E6") * (1 - v) + K.hx("#9CC28E") * v, W, axis=1)
    layers = (("#B7D3B8", "#C3DEBE", 46, 10, 24, 30, 560), ("#86AE84", "#93BF80", 26, 18, 40, 46, 620),
              ("#5E7F52", "#5E9444", 13, 30, 62, 62, 700))
    for li, (tc, lc, ntree, w0, w1, lsz, base) in enumerate(layers):
        for t in range(ntree):
            x = (t + rr.random() * 0.8) * W / ntree
            wd = rr.uniform(w0, w1)
            lean = rr.uniform(-30, 30)
            top = rr.uniform(0, 160)

            def trunk(px, py, x=x, wd=wd, lean=lean, top=top, tc=tc):
                K._line(img, (px, H), (px + lean, top), wd * 0.55, wd * 0.28, K.hx(tc))
                for s in (-1, 1):
                    K._line(img, (px + lean * 0.5, H * 0.45), (px + lean * 0.5 + s * wd * 2.4, H * 0.25), wd * 0.2,
                            2, K.hx(tc))
            _wrap(img, x, H / 2, 200, trunk)
            for q in range(26 if li else 18):
                lx, ly = x + lean + rr.uniform(-150, 150), top + rr.uniform(-60, 200)
                a, ln, col, sd = rr.random() * 6.28, rr.uniform(lsz * 0.8, lsz * 1.6), K.hx(lc), li * 3000 + t * 30 + q
                _wrap(img, lx, ly, 120, lambda px, py: K._leaf(img, px, py, a, ln, ln * 0.55, col, sd, vein=li == 2))
        for q in range(150):                 # 这一层的蕨草
            x, y = rr.random() * W, base + rr.uniform(20, 190)
            a = -math.pi / 2 + rr.uniform(-1.1, 1.1)
            ln, col, sd = rr.uniform(60, 150) * (0.7 + li * 0.25), K.hx(lc), 9000 + li * 400 + q
            _wrap(img, x, min(y, H + 20), 170, lambda px, py: K._leaf(img, px, py, a, ln, ln * 0.2, col, sd))
    mist = (np.clip(1 - np.abs(v - 0.62) * 3.0, 0, 1) * 0.28)
    out = img[..., :3] * (1 - mist) + K.hx("#EAF5E4") * mist
    for _ in range(40):                      # 光束里的光点
        cx, cy, rad = rr.random() * W, rr.random() * H * 0.6, rr.uniform(6, 20)
        yy, xx = np.ogrid[0:H, 0:W]
        m = np.clip(1 - np.hypot(xx - cx, yy - cy) / rad, 0, 1)[..., None] * 0.55
        out = out * (1 - m) + K.hx("#FFF9DC") * m
    return K.save_img("森林壁画", out, "JPEG", 88)


def water_tex():
    """鱼缸后壁：上浅下深的水色、斜光、远处水草。"""
    W, H = 1024, 512
    rr = random.Random(21)
    v = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = np.repeat(K.hx("#C8F4F2") * (1 - v) + K.hx("#2F9AA8") * v, W, axis=1)
    X = np.arange(W, dtype=np.float32)[None, :] + np.arange(H, dtype=np.float32)[:, None] * 0.45
    ray = np.clip(np.sin(X * 0.035) * np.sin(X * 0.0131 + 1.7), 0, 1)[..., None] * (1 - v) * 0.5
    img[..., :3] = img[..., :3] * (1 - ray) + ray
    for i in range(130):
        x = rr.random() * W
        ln, col = rr.uniform(70, 270), K.hx(rr.choice(["#1F7A55", "#2E9E5B", "#63B75A", "#A9503E", "#1C6B62"]))
        K._leaf(img, x, H + 10, -math.pi / 2 + rr.uniform(-0.3, 0.3), ln, ln * rr.uniform(0.07, 0.16), col, 300 + i)
    for i in range(30):
        x, rad = rr.random() * W, rr.uniform(20, 70)
        K._leaf(img, x - rad, H - 8, 0.0, rad * 2, rad, K.hx(rr.choice(["#6D7F78", "#8D9A8E", "#566A66"])), 700 + i,
                vein=False)
    return K.save_img("水景", img[..., :3], "JPEG", 90)


def pebble_tex():
    S = 512
    rr = random.Random(41)
    img = np.zeros((S, S, 4), np.float32)
    img[..., :3] = K.hx("#8A7B66")
    for i in range(900):
        cx, cy, ln = rr.random() * S, rr.random() * S, rr.uniform(14, 34)
        col = K.hx(rr.choice(["#E7DCC4", "#C9A877", "#8E8880", "#5F6B72", "#F2EFE6", "#B0704A"]))
        a = rr.random() * 6.28
        _wrap(img, cx, cy, 40, lambda x, y: K._leaf(img, x, y, a, ln, ln * 0.75, col, i, vein=False, shape=0.5))
    g = img[..., :3]
    return K.save_img("卵石", g, "JPEG", 88), normal_tex("卵石_法线", g.mean(axis=-1), 3.0)


def wood_shingle_tex():
    W, H = 512, 512
    rr = random.Random(51)
    img = np.zeros((H, W, 3), np.float32)
    h = np.zeros((H, W), np.float32)
    grain = K.vnoise(H, W, 5, 3)
    for row in range(8):
        y0, x = row * 64, -rr.randint(0, 50)
        while x < W:
            w = rr.randint(38, 74)
            col = K.hx(rr.choice(["#A8642F", "#8F5226", "#BD7A3C", "#7E4B28", "#C98D4E"]))
            a, b = max(0, x), min(W, x + w - 4)
            if b > a:
                img[y0:y0 + 64, a:b] = col
                h[y0:y0 + 64, a:b] = np.linspace(0.2, 1.0, 64)[:, None]
                img[y0 + 58:y0 + 64, a:b] *= 0.55
            x += w
    st = K.vnoise(H, W // 8 + 1, 2, 7)
    img *= (0.75 + 0.5 * np.repeat(st, 8, axis=1)[:, :W] * 0.6 + 0.2 * grain)[..., None]
    return K.save_img("木瓦", img, "JPEG", 88), normal_tex("木瓦_法线", h, 6.0)


def straw_tex():
    S = 512
    rr = random.Random(61)
    img = np.zeros((S, S, 4), np.float32)
    img[..., :3] = K.hx("#9A7536")
    for i in range(1400):
        x, y, a = rr.random() * S, rr.random() * S, math.pi / 2 + rr.uniform(-0.35, 0.35)
        ln, col = rr.uniform(40, 100), K.hx(rr.choice(["#E8C873", "#D4AD55", "#F3DC94", "#B48A3E"]))
        _wrap(img, x, y, 110, lambda px, py: K._line(img, (px, py), (px + ln * math.cos(a), py + ln * math.sin(a)),
                                                      2.8, 1.2, col))
    g = img[..., :3]
    return K.save_img("稻草", g, "JPEG", 88), normal_tex("稻草_法线", g.mean(axis=-1), 2.5)


def cap_tex():
    S = 256
    img = np.zeros((S, S, 3), np.float32) + K.hx("#D6402F")
    rr = random.Random(71)
    yy, xx = np.mgrid[0:S, 0:S]
    for _ in range(46):
        cx, cy, rad = rr.random() * S, rr.random() * S, rr.uniform(7, 17)
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) < rad * rad
        img[m] = K.hx("#FBF3E4")
    return K.save_img("蘑菇帽", img, "JPEG", 88)


# ====================================================================== 小工具
def seg_dist(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - dx * t, p[1] - ay - dy * t)


def on_furniture(x, y):
    """柜、花槽、长凳、草盘、碗占的地方：地被不铺。"""
    if y > 18.34 and -21.45 < x < -15.15:
        return True
    if x > MX - 0.6 and 12.35 < y < 18.55:
        return True
    if abs(x - BENCH[0]) < 1.2 and abs(y - BENCH[1]) < 0.22:
        return True
    if -18.55 < x < -17.95 and 18.13 < y < 18.37:
        return True
    return False


MAT = (-15.35, -13.75, 14.65, 16.50)                      # 木桥下软垫 x0,x1,y0,y1


def clear_for_plants(x, y, r=0.0, path_margin=0.08):
    if MAT[0] - r - 0.05 < x < MAT[1] + r and MAT[2] - r < y < MAT[3] + r:
        return False
    if on_furniture(x, y) or (in_treehouse(x, y, r * 0.6) and not (BX[0] < x < BX[1] and TA[3] < y < TB[2])):
        return False
    for pts, w in PATHS:
        for a, b in zip(pts[:-1], pts[1:]):
            if seg_dist((x, y), a, b) < w / 2 + path_margin + r:
                return False
    for sx, sy in STONES:
        if math.hypot(x - sx, y - sy) < 0.3 + r:
            return False
    if SX - 0.55 < x < SX and (SA[0] < y < SA[1] or SB[0] < y < SB[1]):      # 台阶前留空
        return False
    if math.hypot(x - BED[0], y - BED[1]) < 0.55 + r:
        return False
    for sx, sy in ((-20.15, 14.05), (-19.75, 13.7), (-16.75, 17.05)):
        if math.hypot(x - sx, y - sy) < 0.28 + r:
            return False
    if math.hypot(x - P17[0], y - P17[1]) < 0.8:
        return False
    if abs(x + 23.05) < 0.6 + r and 16.6 < y < 18.88:
        return False
    return True


def scatter(n, min_d, path_margin=0.08, r=0.0, taken=None, box=(X0 + 0.12, X1 - 0.12, Y0 + 0.12, Y1 - 0.1)):
    out = [] if taken is None else taken
    res = []
    tries = 0
    while len(res) < n and tries < n * 40:
        tries += 1
        x, y = rng.uniform(box[0], box[1]), rng.uniform(box[2], box[3])
        if not clear_for_plants(x, y, r, path_margin):
            continue
        if any((x - a) ** 2 + (y - b) ** 2 < min_d * min_d for a, b in out):
            continue
        out.append((x, y))
        res.append((x, y))
    return res


def keep_inside(o):
    """把实例挪回房间里：不穿出墙线、不钻到完成面以下。"""
    rm = Euler(o.rotation_euler).to_matrix()
    s = o.scale
    pts = [rm @ Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2])) + o.location for v in o.data.vertices]
    for ax, lo, hi in ((0, -23.92, MX + 0.02), (1, 12.0, Y1 + 0.02), (2, F - 0.03, 9.0)):   # 离墙面最多出 2 厘米
        a, b = min(p[ax] for p in pts), max(p[ax] for p in pts)
        if a < lo:
            o.location[ax] += lo - a
        elif b > hi:
            o.location[ax] -= b - hi


def leafinst(h, me, name, loc, rot=(0, 0, 0), sc=1.0, **kw):
    o = K.inst(me, name, loc, rot, (sc, sc, sc) if not isinstance(sc, tuple) else sc)
    keep_inside(o)
    h.tg(o, R, float_ok=True, **kw)
    return o


def rosette(name, n, length, width, cell, m, droop, lift, segs=4):
    parts = []
    for k in range(n):
        o = K.card_strip(name + "_%d" % k, length * rng.uniform(0.75, 1.1), width, cell, m, droop=droop, segs=segs,
                         lift=lift * rng.uniform(0.7, 1.3), link=True)
        o.rotation_euler = (rng.uniform(-0.25, 0.25), 0.0, 2 * math.pi * k / n + rng.uniform(-0.25, 0.25))
        parts.append(o)
    bpy.context.view_layer.update()
    j = K.join_meshes(name, parts, link=True)
    return K.proto(j)


def puff_cluster(name, size, m, n=3, spread=0.35, cup=0.22):
    parts = []
    for k in range(n):
        o = K.card_puff(name + "_%d" % k, size * rng.uniform(0.8, 1.1), K.CELL_PUFF, m, cup=cup, link=True,
                        n=1 if size < 0.3 else 2)
        o.location = (rng.uniform(-spread, spread) * size, rng.uniform(-spread, spread) * size,
                      rng.uniform(-spread, spread) * size * 0.6)
        o.rotation_euler = (rng.uniform(-0.75, 0.75), rng.uniform(-0.75, 0.75), rng.uniform(0, 6.28))
        parts.append(o)
    bpy.context.view_layer.update()
    return K.proto(K.join_meshes(name, parts, link=True))


def make_unique(o):
    for c in [o] + list(o.children_recursive):
        if c.type == "MESH":
            c.data = c.data.copy()


def set_mat(o, m):
    if o is None or o.type != "MESH":
        return
    o.data.materials.clear()
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.material_index = 0


def find(name):
    return [o for o in bpy.data.objects if o.name.split(".")[0] == name]


# ====================================================================== 各部分
def tanks(h, M_):
    kitm = h.kit
    fy = 18.9 - h.FT
    x0, x1 = -21.4, -15.2
    body = kitm.box((x1 - x0, 0.5, 0.8), ((x0 + x1) / 2, fy - 0.25, F), 0, h.M("橡木"), "F1B_鱼缸墙_底柜", anchor="bottom")
    kitm.bevel(body, 0.008, 2)
    h.tg(body, R, "小鱼缸墙", clickable=True)
    top = kitm.box((x1 - x0 + 0.04, 0.54, 0.6), ((x0 + x1) / 2, fy - 0.27, F + 1.6), 0, h.M("橡木"), "F1B_鱼缸墙_上柜",
                   anchor="bottom")
    kitm.bevel(top, 0.008, 2)
    h.tg(top, R, role="wall_mounted")
    h.tg(h.cuboids("F1B_鱼缸墙_隔板", [(x, fy - 0.25, F + 1.2, 0.06, 0.5, 0.8, 0) for x in (x0 + 0.03, -19.33, -17.27, x1 - 0.03)],
                   "橡木"), R)
    weed = [K.proto(K.join_meshes("F1B_水草样%d" % i, [K.card_strip("ws%d_%d" % (i, k), rng.uniform(0.22, 0.46), 0.075,
                                                                    K.CELL_PALM, M_["水草%d" % i], droop=rng.uniform(0.05, 0.35),
                                                                    segs=3, link=True) for k in range(5)], link=True))
            for i in range(2)]
    # 水草叶片朝上：把沿 +X 的叶子转成朝 +Z
    for me in weed:
        for i, v in enumerate(me.vertices):
            p = v.co.copy()
            a = (i // 12) * 1.27
            v.co = Vector((p.y * math.cos(a) - p.z * math.sin(a) * 0.3 + (i // 12 - 2) * 0.022,
                           p.y * math.sin(a) * 0.4 + p.z * 0.3, p.x))
    fishcols = ["#FF7A1A", "#2FC6FF", "#FFD21F", "#FF3D3D", "#F4F6F8", "#7DF0C0"]
    fishme = []
    for i, c in enumerate(fishcols):
        body_ = K.blob("fb%d" % i, 0.026, K.flat_mat("F1B_小鱼_%d" % i, c, 0.3, emit=0.55), sub=2, noise=0.0,
                       scale=(1.55, 0.5, 0.85), link=True)
        tail = K.mesh("ft%d" % i, [(-0.036, 0, 0), (-0.072, 0, 0.022), (-0.066, 0, 0), (-0.072, 0, -0.022)],
                      [(0, 1, 2), (0, 2, 3)], body_.data.materials[0], link=True)
        eye = K.blob("fe%d" % i, 0.0045, K.flat_mat("F1B_鱼眼", "#141414", 0.25), sub=1, noise=0.0, loc=(0.026, -0.0118, 0.005),
                     link=True)
        bpy.context.view_layer.update()
        fishme.append(K.proto(K.join_meshes("F1B_小鱼样%d" % i, [body_, tail, eye], link=True)))
    orig = [("goldfish_ryukin", 0.9), ("fish_clown", 1.0), ("fish_clown", 1.0), ("goldfish_ryukin", 0.8),
            ("fish_clown", 1.0)]
    k = 0
    for i, (a, b) in enumerate(((x0 + 0.06, -19.36), (-19.30, -17.30), (-17.24, x1 - 0.06))):
        cx, w = (a + b) / 2, b - a
        g = kitm.box((w, 0.42, 0.78), (cx, fy - 0.25, F + 0.81), 0, h.M("玻璃_清"), "F1B_鱼缸玻璃_%d" % i, anchor="bottom")
        h.tg(g, R, "小鱼缸", role="glass")
        wt = kitm.box((w - 0.03, 0.38, 0.004), (cx, fy - 0.25, F + 1.45), 0, h.M("水_鱼池"), "F1B_鱼缸水_%d" % i,
                      anchor="bottom")
        h.tg(wt, R, web_role="water", role="water")
        gr = kitm.box((w - 0.03, 0.38, 0.05), (cx, fy - 0.25, F + 0.82), 0, M_["卵石"], "F1B_鱼缸底砂_%d" % i, anchor="bottom")
        h.tg(gr, R)
        bk = K.mesh("F1B_鱼缸背板_%d" % i,
                    [(a + 0.02, fy - 0.047, F + 0.84), (b - 0.02, fy - 0.047, F + 0.84), (b - 0.02, fy - 0.047, F + 1.59),
                     (a + 0.02, fy - 0.047, F + 1.59)], [(0, 1, 2, 3)], M_["水景"],
                    uvs=[[(i * 0.17, 0), (i * 0.17 + w / 2.4, 0), (i * 0.17 + w / 2.4, 1), (i * 0.17, 1)]])
        h.tg(bk, R, float_ok=True)
        for q in range(5):                                   # 石头
            st = K.blob("F1B_缸石", rng.uniform(0.04, 0.09), M_["石"], sub=2, noise=0.45, seed=i * 9 + q,
                        scale=(1.2, 0.8, 0.8), loc=(a + 0.12 + (w - 0.24) * (q + rng.random() * 0.6) / 5,
                                                    fy - 0.14 - rng.random() * 0.2, F + 0.9))
            h.tg(st, R, float_ok=True)
        for q in range(11):                                  # 水草
            px = a + 0.1 + (w - 0.2) * (q + rng.random() * 0.7) / 11
            leafinst(h, weed[q % 2], "F1B_水草", (px, fy - 0.09 - rng.random() * 0.14, F + 0.86),
                     (0, 0, rng.uniform(-20, 20)), rng.uniform(0.7, 1.15), x_note="水草")
        sch = [(i * 2) % 6, (i * 2 + 1) % 6, (i + 4) % 6]
        for s, ci in enumerate(sch):                         # 三小群鱼
            ox, oz = a + w * (0.2 + 0.3 * s), F + 1.02 + 0.13 * ((s + i) % 3)
            face = 180 if (s + i) % 2 else 0
            for q in range(10 if ci != 0 else 7):
                leafinst(h, fishme[ci], "F1B_小鱼群",
                         (min(b - 0.09, max(a + 0.09, ox + rng.uniform(-0.2, 0.2))), fy - rng.uniform(0.2, 0.42),
                          oz + rng.uniform(-0.085, 0.085)), (0, rng.uniform(-9, 9), face + rng.uniform(-14, 14)),
                         rng.uniform(0.75, 1.25))
        lt = kitm.box((w - 0.06, 0.08, 0.015), (cx, fy - 0.25, F + 1.585), 0, h.M("灯面"), "F1B_鱼缸灯_%d" % i, anchor="bottom")
        h.tg(lt, R, role="light")
        kitm.light("area", (cx, fy - 0.27, F + 1.575), 7, 6000, size=0.3, name="F1B_鱼缸灯光", room=R)
        for j in range(2 if i != 1 else 1):
            aid, sc = orig[k % len(orig)]
            k += 1
            fo = h.place(aid, (cx - 0.3 + j * 0.45, fy - 0.3 + 0.05 * j, F + 1.12 + 0.12 * j), 90 + 180 * j, sc * 1.25, R,
                         "鱼", anim="fish")
            if fo is not None:
                h.kit.tag(fo, float_ok=True, x_swim_box="%.2f,%.2f,%.2f,%.2f,%.2f,%.2f"
                          % (a + 0.08, fy - 0.42, F + 0.95, b - 0.08, fy - 0.08, F + 1.38))


def moss_wall(h, M_, P_):
    kitm = h.kit
    ya, yb = 12.4, 18.5
    ny, nz = 52, 22
    z0, z1 = F + 0.85, F + 3.15
    big, small = K.vnoise(nz + 1, ny + 1, 5, 3), K.vnoise(nz + 1, ny + 1, 1.7, 8)
    vs, fs, uvs, idx = [], [], [], []
    for j in range(nz + 1):
        for i in range(ny + 1):
            edge = i in (0, ny) or j in (0, nz)
            d = 0.02 if edge else 0.03 + 0.15 * float(big[j, i]) ** 2 + 0.05 * float(small[j, i])
            vs.append((MX - d, ya + (yb - ya) * i / ny, z0 + (z1 - z0) * j / nz))
    tone = K.vnoise(nz, ny, 6, 19)
    for j in range(nz):
        for i in range(ny):
            a = j * (ny + 1) + i
            fs.append((a, a + ny + 1, a + ny + 2, a + 1))
            uvs.append([(vs[q][1], vs[q][2]) for q in (a, a + ny + 1, a + ny + 2, a + 1)])
            idx.append(1 if tone[j, i] > 0.55 else 0)
    o = K.mesh("F1B_苔藓墙", vs, fs, [M_["苔藓"], M_["苔藓深"]], uvs=uvs, smooth=True)
    for p, m_ in zip(o.data.polygons, idx):
        p.material_index = m_
    h.tg(o, R, "苔藓墙（保鲜苔藓）", role="wall_mounted", clickable=True)
    fr = []
    for (y, z, sy, sz) in ((ya - 0.03, F + 2.0, 0.06, 2.42), (yb + 0.03, F + 2.0, 0.06, 2.42),
                           ((ya + yb) / 2, F + 3.18, yb - ya + 0.12, 0.06)):
        fr.append((MX - 0.04, y, z, 0.08, sy, sz, 0))
    h.tg(h.cuboids("F1B_苔藓墙框", fr, "胡桃"), R, role="wall_mounted")
    pl = kitm.box((0.55, yb - ya, 0.55), (MX - 0.3, (ya + yb) / 2, F), 0, h.M("橡木"), "F1B_蕨类花槽", anchor="bottom")
    kitm.bevel(pl, 0.01, 2)
    h.tg(pl, R, "蕨类花槽")
    h.tg(kitm.box((0.5, yb - ya - 0.05, 0.02), (MX - 0.3, (ya + yb) / 2, F + 0.53), 0, M_["落叶"], "F1B_花槽土",
                  anchor="bottom"), R, float_ok=True)
    for q in range(95):                                       # 墙上鼓起的苔团
        y, z = rng.uniform(ya + 0.15, yb - 0.15), rng.uniform(z0 + 0.1, z1 - 0.15)
        s = rng.uniform(0.55, 1.5)
        leafinst(h, P_["苔团"][q % 3], "F1B_墙苔团", (MX - 0.1, y, z), (0, -90, 0), (s, s * rng.uniform(0.8, 1.4), s))
    for q in range(20):                                       # 墙上长出来的蕨
        y, z = ya + 0.3 + (yb - ya - 0.6) * ((q * 0.618) % 1.0), rng.uniform(z0 + 0.35, z1 - 0.45)
        leafinst(h, P_["蕨"][q % 2], "F1B_墙蕨", (MX - 0.14, y, z), (0, -68, rng.uniform(-35, 35)), rng.uniform(0.6, 0.95))
    for q in range(60):
        y, z = rng.uniform(ya + 0.15, yb - 0.15), rng.uniform(z0 + 0.1, z1 - 0.2)
        leafinst(h, P_["花"][q % 3], "F1B_墙花", (MX - 0.2, y, z), (0, -90, rng.uniform(0, 360)), rng.uniform(0.5, 0.8))
    for q in range(34):                                       # 花槽里
        y = ya + 0.2 + (yb - ya - 0.4) * q / 33.0
        x = MX - rng.uniform(0.16, 0.42)
        kind = q % 4
        if kind in (0, 2):
            leafinst(h, P_["蕨"][q % 2], "F1B_花槽蕨", (x, y, F + 0.56), (0, 0, rng.uniform(0, 360)), rng.uniform(0.7, 1.0),
                     species="波士顿蕨")
        elif kind == 1:
            leafinst(h, P_["叶丛"][q % 2], "F1B_花槽叶", (x, y, F + 0.62), (0, 0, rng.uniform(0, 360)), 1.2)
        else:
            leafinst(h, P_["花"][q % 3], "F1B_花槽花", (x, y, F + 0.64), (0, 0, rng.uniform(0, 360)), 1.2)


def ground(h, M_, P_):
    step = 0.23
    nx, ny = int((X1 - X0) / step) + 1, int((Y1 - Y0) / step) + 1
    big, fine = K.vnoise(ny + 1, nx + 1, 4.0, 101), K.vnoise(ny + 1, nx + 1, 1.4, 103)
    kind = K.fbm(ny, nx, 7.0, 107, 3)
    vs, fs, uvs, mi = [], [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = min(X1, X0 + i * step), min(Y1, Y0 + j * step)
            z = F + 0.004 + 0.034 * float(big[j, i]) ** 2 + 0.012 * float(fine[j, i])
            vs.append((x, y, z))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            cx, cy = X0 + (i + 0.5) * step, Y0 + (j + 0.5) * step
            if on_furniture(cx, cy) or cx > X1 or cy > Y1:
                continue
            q = (a, a + 1, a + nx + 2, a + nx + 1)
            fs.append(q)
            uvs.append([(vs[t][0], vs[t][1]) for t in q])
            mi.append(0 if kind[j, i] > 0.43 else 1)
    o = K.mesh("F1B_苔藓地被", vs, fs, [M_["苔藓"], M_["落叶"]], uvs=uvs, smooth=True)
    for p, m_ in zip(o.data.polygons, mi):
        p.material_index = m_
    h.tg(o, R, "苔藓和落叶地面", x_ground=True)
    # 苔藓垫
    for q, (x, y) in enumerate(scatter(120, 0.3, r=0.08)):
        s = rng.uniform(0.6, 1.5)
        leafinst(h, P_["苔团"][q % 3], "F1B_地苔团", (x, y, F + 0.01), (0, 0, rng.uniform(0, 360)), s)
    # 矮叶丛
    for q, (x, y) in enumerate(scatter(300, 0.17)):
        s = rng.uniform(0.6, 1.35)
        leafinst(h, P_["叶丛"][q % 2], "F1B_地叶", (x, y, F + 0.055), (0, 0, rng.uniform(0, 360)), s, species="网纹草")
    # 蕨丛
    for q, (x, y) in enumerate(scatter(58, 0.48, r=0.18, path_margin=0.02)):
        leafinst(h, P_["蕨"][q % 2], "F1B_地蕨", (x, y, F + 0.02), (0, 0, rng.uniform(0, 360)), rng.uniform(0.7, 1.15),
                 species="波士顿蕨")
    # 小花
    for q, (x, y) in enumerate(scatter(95, 0.3)):
        leafinst(h, P_["花"][q % 3], "F1B_地花", (x, y, F + 0.085), (0, 0, rng.uniform(0, 360)), rng.uniform(0.8, 1.3))
    # 小蘑菇（陶瓷摆件）
    for (x, y) in ((-20.55, 14.35), (-20.4, 14.5), (-17.0, 13.25), (-16.85, 13.1), (-19.9, 17.9), (-22.3, 16.35),
                   (-22.2, 15.2), (-17.9, 16.75)):
        leafinst(h, P_["蘑菇"], "F1B_小蘑菇", (x, y, F + 0.02), (0, 0, rng.uniform(0, 360)), rng.uniform(0.75, 1.35))
    # 蘑菇凳（软包，凳面离地 0.28）
    for k, (x, y, r) in enumerate(((-20.15, 14.05, 0.21), (-19.75, 13.7, 0.17), (-16.75, 17.05, 0.19))):
        st = h.kit.lathe([(0, 0), (r * 0.62, 0), (r * 0.46, 0.09), (r * 0.5, 0.17), (0, 0.17)], 20, (x, y, F), 0,
                         K.flat_mat("F1B_蘑菇凳柄", "#F3E7CF", 0.75), "F1B_蘑菇凳柄")
        h.tg(st, R, float_ok=True)
        cp = h.kit.lathe([(0, 0.15), (r * 0.9, 0.158), (r * 1.14, 0.185), (r, 0.23), (r * 0.66, 0.268), (0, 0.282)], 24,
                         (x, y, F), 0, M_["蘑菇大帽"], "F1B_蘑菇凳")
        h.kit.uv_world_box(cp)
        h.tg(cp, R, "蘑菇凳", collide=True, clickable=True)
    # 栈道和踏步石（名字不变）
    h.boardwalk(R, PATHS[0][0], 1.0)
    h.boardwalk(R, PATHS[1][0], 0.9, name="F1B_木栈道支路")
    for k, (x, y) in enumerate(STONES):
        soft = k > 0                                       # 离树屋台、木桥 1.5 米内的 4 块：软胶仿石、圆边
        s = K.blob("F1B_踏步石", 0.25 + 0.035 * (k % 2), M_["软胶石" if soft else "石"], sub=3, noise=0.07 if soft else 0.2,
                   seed=40 + k, scale=(1.05, 0.86, 0.2), loc=(x, y, F + 0.045), flat_bottom=-0.04)
        h.tg(s, R, "踏步石", **({"x_note": "软胶仿石，圆边"} if soft else {}))
    mounds = [(-21.9, 14.2, 1.0, 0.2), (-20.3, 17.6, 0.85, 0.2), (-14.8, 17.85, 0.65, 0.16), (-16.4, 12.9, 0.7, 0.16)]
    for k, (x, y, r, hh) in enumerate(mounds):
        md = K.blob("F1B_苔藓草丘_%d" % k, r, M_["苔藓" if k % 2 else "苔藓深"], sub=3, noise=0.13, seed=60 + k,
                    scale=(1.0, 0.9, hh / r), loc=(x, y, F), flat_bottom=0.0)
        h.tg(md, R, "苔藓草丘", collide=True)
        for q in range(16):
            a, rr_ = rng.random() * 6.28, r * math.sqrt(rng.random()) * 0.85
            px, py = x + rr_ * math.cos(a), y + rr_ * 0.9 * math.sin(a)
            if not clear_for_plants(px, py):
                continue
            zz = F + hh * math.sqrt(max(0.0, 1 - (rr_ / r) ** 2))
            me = P_["蕨"][q % 2] if q % 5 == 0 else (P_["花"][q % 3] if q % 3 == 0 else P_["叶丛"][q % 2])
            leafinst(h, me, "F1B_丘上草", (px, py, zz + 0.03), (0, 0, rng.uniform(0, 360)), rng.uniform(0.5, 0.9))


def tree(h, M_, P_, name, x, y, r0, lean=(0, 0), hole=None, seed=0, vine=True):
    rr = random.Random(seed)
    n = 11
    pts, rad = [], []
    for i in range(n):
        t = i / (n - 1)
        wob = 0.045 * math.sin(t * 7 + seed)
        pts.append((x + lean[0] * t + wob, y + lean[1] * t + wob * 0.6, F - 0.02 + (CL - F + 0.04) * t))
        rad.append(r0 * (1.0 + 0.55 * max(0.0, 1 - t * 6) - 0.32 * t))
    parts = [K.tube(name + "_t", pts, rad, M_["树皮"], sides=14, bump=0.16, seed=seed, cap=False)]
    for k in range(6):                                        # 板根
        a = 2 * math.pi * k / 6 + rr.uniform(-0.3, 0.3)
        ca, sa = math.cos(a), math.sin(a)
        L = r0 + rr.uniform(0.2, 0.34)
        rp = [(x + r0 * 0.5 * ca, y + r0 * 0.5 * sa, F + rr.uniform(0.34, 0.55)),
              (x + (r0 + 0.07) * ca, y + (r0 + 0.07) * sa, F + 0.17),
              (x + L * 0.82 * ca, y + L * 0.82 * sa, F + 0.06),
              (x + L * 1.12 * ca, y + L * 1.12 * sa, F + 0.0)]
        parts.append(K.tube(name + "_r%d" % k, rp, [r0 * 0.42, r0 * 0.4, r0 * 0.25, 0.016], M_["树皮"], sides=8,
                            bump=0.14, seed=seed + k))
    for k in range(5):                                        # 高处的枝（最低 2.45）
        a = 2 * math.pi * k / 5 + rr.uniform(-0.4, 0.4)
        z = rr.uniform(2.5, 3.0)
        L = rr.uniform(0.55, 1.0)
        bx, by = x + lean[0] * (z / CL), y + lean[1] * (z / CL)
        e = (min(X1 - 0.12, max(X0 + 0.12, bx + L * math.cos(a))), min(Y1 - 0.12, max(Y0 + 0.12, by + L * math.sin(a))),
             min(CL - 0.06, z + rr.uniform(0.3, 0.6)))
        mid = ((bx + e[0]) / 2, (by + e[1]) / 2, (z + e[2]) / 2 + 0.08)
        parts.append(K.tube(name + "_b%d" % k, [(bx, by, z), mid, e], [r0 * 0.36, r0 * 0.24, 0.02], M_["树皮"], sides=7,
                            bump=0.1, seed=seed + k + 20))
    o = K.join_meshes(name, parts, link=True)
    o["x_nodec"] = True                                    # 减面会把枝头剪短
    for p in o.data.polygons:
        p.use_smooth = True
    for v in o.data.vertices:
        v.co.x = min(-13.03, max(-23.97, v.co.x))
        v.co.y = min(18.97, max(12.03, v.co.y))
        v.co.z = max(F - 0.03, v.co.z)
    h.tg(o, R, "大树", collide=True, clickable=False, float_ok=True)
    if hole is not None:                                      # 树洞
        a, z = math.radians(hole[0]), F + hole[1]
        t = (z - F) / (CL - F)
        cr = r0 * (1.0 - 0.32 * t)
        cx, cy = x + lean[0] * t + 0.045 * math.sin(t * 7 + seed), y + lean[1] * t
        ux, uy = math.cos(a), math.sin(a)
        ring = []
        for k in range(15):
            q = 2 * math.pi * k / 14
            off, up = 0.095 * math.cos(q), 0.15 * math.sin(q)
            da = off / cr
            ring.append((cx + (cr + 0.008) * math.cos(a + da), cy + (cr + 0.008) * math.sin(a + da), z + up))
        rim = K.tube(name + "_洞沿", ring, [0.032] * 15, M_["树皮"], sides=8, bump=0.2, seed=seed, cap=False)
        h.tg(rim, R, float_ok=True)
        dv, df = [(cx + (cr + 0.022) * ux, cy + (cr + 0.022) * uy, z)], []
        for k in range(14):
            q = 2 * math.pi * k / 14
            da = 0.092 * math.cos(q) / cr
            dv.append((cx + (cr + 0.004) * math.cos(a + da), cy + (cr + 0.004) * math.sin(a + da), z + 0.146 * math.sin(q)))
        for k in range(14):
            df.append((0, 1 + k, 1 + (k + 1) % 14))
        d = K.mesh(name + "_树洞", dv, df, K.flat_mat("F1B_树洞里", "#1B100A", 0.95), smooth=True)
        h.tg(d, R, float_ok=True)
    for k in range(9):                                        # 树干上的苔
        a, z = rr.uniform(0, 6.28), rr.uniform(0.15, 1.4)
        t = z / CL
        cr = r0 * (1.0 - 0.3 * t)
        leafinst(h, P_["苔团"][k % 3], "F1B_树上苔", (x + lean[0] * t + cr * math.cos(a), y + lean[1] * t + cr * math.sin(a), F + z),
                 (0, 90, math.degrees(a)), (0.7, rr.uniform(0.5, 0.8), rr.uniform(0.4, 0.6)))
    if vine:                                                  # 绕树的球兰藤
        vp = []
        turns = rr.uniform(2.0, 2.8)
        for i in range(40):
            t = i / 39
            a = turns * 2 * math.pi * t + seed
            cr = r0 * (1.0 + 0.3 * max(0.0, 1 - t * 6) - 0.3 * t) + 0.018
            vp.append((x + lean[0] * t + cr * math.cos(a), y + lean[1] * t + cr * math.sin(a), F + 0.05 + (CL - F - 0.1) * t))
        v_ = K.tube(name + "_藤", vp, [0.011] * 40, M_["藤"], sides=5, cap=False)
        h.tg(v_, R, float_ok=True, x_note="球兰（对猫狗无毒）")
        for i in range(2, 40, 2):
            p = vp[i]
            leafinst(h, P_["叶丛"][i % 2], "F1B_藤叶", (p[0], p[1], p[2]),
                     (rr.uniform(-60, 60), rr.uniform(-60, 60), rr.uniform(0, 360)), rr.uniform(0.6, 0.95))


def canopy_ok(x, y, z):
    if in_treehouse(x, y, 0.3) and z < 2.9:
        return False
    if TA[0] - 0.45 < x < TA[1] + 0.3 and TA[2] - 0.35 < y < TA[3] + 0.35 and z < 3.25:
        return False
    if not (X0 + 0.15 < x < X1 - 0.15 and Y0 + 0.1 < y < Y1 - 0.08):
        return False
    if math.hypot(x - HX, y - HY) < 1.05:
        return False
    if abs(x - BENCH[0]) < 1.4 and abs(y - BENCH[1]) < 0.5 and z < 2.95:
        return False
    if math.hypot(x - LOG[0], y - LOG[1]) < 1.1 and z < 2.8:
        return False
    if y > 18.3 and -21.5 < x < -15.1 and z < 2.75:
        return False
    return True


def canopy(h, M_, P_):
    centers = [(-22.35, 17.75, 1.8, 120), (-14.35, 18.25, 1.5, 80), (-14.0, 12.8, 1.35, 70), (-22.9, 13.0, 1.3, 60),
               (-19.9, 17.9, 1.2, 50), (-17.2, 18.2, 1.0, 34), (-20.6, 12.7, 1.1, 36), (-14.0, 15.6, 1.1, 36),
               (-23.4, 15.4, 1.0, 30), (-16.9, 12.4, 0.9, 22)]
    for c, (cx, cy, rad, n) in enumerate(centers):
        got = tries = 0
        while got < n and tries < n * 6:
            tries += 1
            a, rr_ = rng.random() * 6.28, rad * math.sqrt(rng.random())
            x, y = cx + rr_ * math.cos(a), cy + rr_ * math.sin(a)
            z = 3.42 - abs(rng.gauss(0, 0.2)) - 0.34 * (rr_ / rad) ** 2
            z = max(2.55, min(3.44, z))
            if not canopy_ok(x, y, z):
                continue
            got += 1
            leafinst(h, P_["冠"][got % 3], "F1B_树冠叶", (x, y, z),
                     (rng.uniform(-28, 28), rng.uniform(-28, 28), rng.uniform(0, 360)), rng.uniform(0.75, 1.15),
                     species="球兰/大叶树冠")
        for q in range(max(4, n // 9)):                       # 垂下来的藤，最低 2.45
            a, rr_ = rng.random() * 6.28, rad * rng.uniform(0.4, 1.0)
            x, y = cx + rr_ * math.cos(a), cy + rr_ * math.sin(a)
            ln = rng.uniform(0.35, 0.65)
            top = rng.uniform(3.2, 3.44)
            if top - ln < 2.75 or not canopy_ok(x, y, top - ln) or in_treehouse(x, y, 0.35):
                continue
            leafinst(h, P_["垂藤"], "F1B_垂藤", (x, y, top), (0, 90, rng.uniform(0, 360)), (ln, 1.0, 1.0),
                     species="球兰")


def trees_and_shrubs(h, M_, P_):
    tree(h, M_, P_, "F1B_大树_西北", -22.3, 17.75, 0.31, lean=(0.12, -0.1), hole=(-48, 1.25), seed=1)
    tree(h, M_, P_, "F1B_大树_东北", -14.35, 18.25, 0.23, lean=(-0.08, -0.12), hole=(-118, 1.7), seed=2)
    tree(h, M_, P_, "F1B_大树_东南", -13.98, 12.62, 0.17, lean=(-0.14, 0.08), seed=3)
    tree(h, M_, P_, "F1B_大树_西", -23.45, 15.0, 0.14, lean=(0.06, 0.1), seed=4, vine=True)
    canopy(h, M_, P_)
    # 散尾葵（东南角）
    for k in range(6):
        bx, by = -16.75 + rng.uniform(-0.3, 0.2), 12.75 + rng.uniform(-0.3, 0.3)
        hh = rng.uniform(1.3, 2.35)
        ex, ey = bx + rng.uniform(-0.3, 0.2), by + rng.uniform(-0.25, 0.25)
        cane = K.tube("F1B_散尾葵秆", [(bx, by, F), ((bx + ex) / 2, (by + ey) / 2, F + hh * 0.55), (ex, ey, F + hh)],
                      [0.032, 0.026, 0.018], M_["秆"], sides=7)
        h.tg(cane, R, species="散尾葵")
        for q in range(5):
            leafinst(h, P_["棕叶"], "F1B_散尾葵叶", (ex, ey, F + hh - 0.02), (0, rng.uniform(-22, 8), q * 72 + rng.uniform(-25, 25)),
                     rng.uniform(0.65, 0.95), species="散尾葵")
    # 芭蕉（西南角）
    for k, (bx, by, hh) in enumerate(((-23.45, 13.0, 1.75), (-23.3, 12.55, 1.2), (-23.55, 13.45, 0.85))):
        st = K.tube("F1B_芭蕉秆", [(bx, by, F), (bx + 0.03, by, F + hh * 0.6), (bx + 0.07, by + 0.03, F + hh)],
                    [0.075, 0.055, 0.035], M_["秆"], sides=10)
        h.tg(st, R, species="芭蕉", collide=k == 0)
        for q in range(6):
            ang = q * 61 + k * 30 + rng.uniform(-15, 15)
            leafinst(h, P_["芭蕉叶"][q % 2], "F1B_芭蕉叶", (bx + 0.06, by + 0.02, F + hh - 0.05 - q * 0.04),
                     (rng.uniform(-18, 18), rng.uniform(-42, -8), ang), rng.uniform(0.7, 0.95) * (0.75 + hh / 7), species="芭蕉")
    # 竹芋大株和小株（库里扫描模型）
    for (x, y, sc) in ((-20.9, 13.0, 1.7), (-22.55, 16.95, 1.5), (-19.6, 13.1, 1.1), (-17.55, 17.7, 1.35),
                       (-15.75, 15.45, 0.85), (-16.25, 18.1, 1.0), (-17.15, 14.25, 1.25), (-19.55, 18.35, 1.5)):
        h.place("rf_calathea", (x, y, F + 0.02), rng.random() * 360, sc, R, "竹芋", float_ok=True,
                x_note="竹芋 Calathea，对猫狗无毒")
    # 靠墙的灌木，把墙脚盖住
    for (ax, ay, bx, by, n) in ((-23.75, 18.6, -21.6, 18.65, 26), (-15.05, 18.62, -13.35, 18.65, 18),
                                (-23.75, 12.3, -23.75, 15.0, 22), (-17.0, 12.28, -13.3, 12.3, 30),
                                (-23.7, 12.28, -23.1, 12.28, 8)):
        for q in range(n):
            t = (q + rng.random()) / n
            x, y = ax + (bx - ax) * t + rng.uniform(-0.12, 0.12), ay + (by - ay) * t + rng.uniform(-0.08, 0.08)
            z = F + rng.uniform(0.1, 0.55)
            leafinst(h, P_["冠"][q % 3], "F1B_矮灌木", (x, y, z),
                     (rng.uniform(-45, 45), rng.uniform(-45, 45), rng.uniform(0, 360)), rng.uniform(0.45, 0.72), species="竹芋")


def baskets(h, M_, P_):
    for (x, y) in ((-23.1, 15.3), (-19.2, 15.5), (-17.6, 13.4), (-16.3, 15.5), (-16.9, 13.4), (-22.3, 13.35)):
        zp = CL - 0.8
        pot = h.kit.lathe([(0, 0), (0.1, 0), (0.15, 0.16), (0.14, 0.17), (0, 0.17)], 16, (x, y, zp), 0, M_["藤编"], "F1B_吊盆")
        h.tg(pot, R, "吊盆", role="hanging")
        h.tg(h.rods("F1B_吊盆绳", [((x + 0.13 * math.cos(a), y + 0.13 * math.sin(a), zp + 0.16), (x, y, CL - 0.01))
                                    for a in (0.3, 2.4, 4.5)], 0.004, "绳", sides=4), R, role="hanging")
        leafinst(h, P_["蕨"][0], "F1B_吊盆蕨", (x, y, zp + 0.17), (0, 0, rng.uniform(0, 360)), 0.85, species="波士顿蕨")
        for q in range(3):
            a = q * 120 + rng.uniform(-30, 30)
            leafinst(h, P_["垂藤"], "F1B_吊盆藤", (x + 0.14 * math.cos(math.radians(a)), y + 0.14 * math.sin(math.radians(a)),
                                              zp + 0.15), (0, 90, a), (0.28, 0.6, 0.6), species="球兰")


def treehouse(h, M_, P_):
    """树屋猫爬架：尺寸、护栏、梯子位置照旧；换树皮、木瓦顶，加小窗、小灯、绳梯和一只木雕小松鼠。"""
    h.cat_tree(R, TREE_X, TREE_Y)
    ZD = 1.15
    hx, hy = HX, HY
    for nm in ("F1B_树屋树干", "F1B_树屋树根", "F1B_树屋树枝", "F1B_树屋撑"):
        for o in find(nm):
            set_mat(o, M_["树皮"])
            h.kit.uv_world_box(o)
    for o in find("F1B_树屋屋顶"):
        set_mat(o, M_["木瓦"])
        h.kit.uv_world_box(o)
    c, s = math.cos(math.radians(15)), math.sin(math.radians(15))

    def W(dx, dy, dz):
        return (hx + dx * c - dy * s, hy + dx * s + dy * c, F + ZD + dz)
    # 木瓦片（两坡各 4 排）
    sv, sf, su = [], [], []
    for side in (-1, 1):
        for row in range(4):
            for col in range(7):
                t0, t1 = row / 4.0, row / 4.0 + 0.31
                y0_ = -0.29 + col * 0.0828 + (0.02 if row % 2 else 0.0)
                y1_ = y0_ + 0.074
                q = []
                for (t, yy) in ((t0, y0_), (t0, y1_), (t1, y1_), (t1, y0_)):
                    lift = 0.018 if t == t0 else 0.008
                    q.append(W(side * 0.335 * (1 - t), yy, 0.438 + 0.313 * t + lift))
                i0 = len(sv)
                sv += q
                sf.append((i0, i0 + 1, i0 + 2, i0 + 3) if side > 0 else (i0 + 3, i0 + 2, i0 + 1, i0))
                u = col * 0.11 + row * 0.047
                uv = [(u, row * 0.125), (u + 0.09, row * 0.125), (u + 0.09, row * 0.125 + 0.11), (u, row * 0.125 + 0.11)]
                su.append(uv)
    sh = K.mesh("F1B_树屋木瓦", sv, sf, M_["木瓦"], uvs=su)
    h.tg(sh, R, float_ok=True)
    h.tg(h.rods("F1B_树屋屋脊", [(W(0, -0.32, 0.755), W(0, 0.32, 0.755))], 0.022, "胡桃", sides=8), R, float_ok=True)
    # 小圆窗（两侧和背面），里面亮暖光
    glow = K.flat_mat("F1B_树屋窗光", "#FFC978", 0.5, emit=2.2)
    for k, (dx, dy, yaw) in enumerate(((0.253, 0.0, 105), (-0.253, 0.0, -75), (0.0, 0.228, 195))):
        p = W(dx, dy, 0.27)
        pane = h.kit.cylinder(0.075, 0.006, p, (90, 0, yaw), glow, "F1B_树屋圆窗", segments=16)
        h.tg(pane, R, float_ok=True)
        ux, uy = math.cos(math.radians(yaw - 90)), math.sin(math.radians(yaw - 90))
        tx, ty = -uy, ux
        q = (p[0] + ux * 0.008, p[1] + uy * 0.008, p[2])
        ring = [(q[0] + tx * 0.08 * math.cos(a), q[1] + ty * 0.08 * math.cos(a), q[2] + 0.08 * math.sin(a))
                for a in [2 * math.pi * i / 12 for i in range(13)]]
        h.tg(K.tube("F1B_树屋窗框", ring, [0.013] * 13, M_["深木"], sides=6, cap=False), R, float_ok=True)
        h.tg(h.rods("F1B_树屋窗棂", [((q[0] - tx * 0.075, q[1] - ty * 0.075, q[2]), (q[0] + tx * 0.075, q[1] + ty * 0.075, q[2])),
                                      ((q[0], q[1], q[2] - 0.075), (q[0], q[1], q[2] + 0.075))], 0.006, "胡桃", sides=4),
             R, float_ok=True)
    # 屋檐下小灯笼
    lp = W(0.2, -0.3, 0.3)
    lan = h.kit.cylinder(0.038, 0.085, lp, 0, K.flat_mat("F1B_树屋小灯", "#FFD98F", 0.5, emit=4.0), "F1B_树屋灯笼", segments=10)
    h.tg(lan, R, "小灯笼", float_ok=True)
    h.tg(h.kit.cylinder(0.05, 0.02, (lp[0], lp[1], lp[2] + 0.085), 0, M_["深木"], "F1B_树屋灯帽", segments=10, r_top=0.012),
         R, float_ok=True)
    h.tg(h.rods("F1B_树屋灯绳", [((lp[0], lp[1], lp[2] + 0.1), (lp[0], lp[1], F + ZD + 0.46))], 0.004, "绳", sides=4), R,
         float_ok=True)
    h.kit.light("point", (lp[0], lp[1] - 0.05, lp[2] + 0.04), 6, 2500, size=0.04, name="F1B_树屋灯光", room=R)
    # 绳梯（占地和高度照旧）
    for o in find("F1B_树屋梯子"):
        bpy.data.objects.remove(o, do_unlink=True)
    lx, ly = hx - 0.3, hy - 0.45
    ropes = []
    for dx in (0.0, 0.3):
        pts = [(lx + dx, ly + 0.25 * t, F + (ZD + 0.05) * t) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        ropes.append(K.tube("F1B_绳梯绳", pts, [0.014] * 5, M_["麻绳"], sides=6))
    for k in range(1, 6):
        t = k / 5.4
        ropes.append(K.tube("F1B_绳梯踏木", [(lx - 0.02, ly + 0.25 * t, F + (ZD + 0.05) * t),
                                        (lx + 0.32, ly + 0.25 * t, F + (ZD + 0.05) * t)], [0.022, 0.022], M_["深木"], sides=8))
    lad = K.join_meshes("F1B_树屋梯子", ropes)
    h.tg(lad, R, "绳梯", float_ok=True)
    # 木雕小松鼠（坐在屋脊上）
    base = W(0.0, -0.2, 0.775)
    fur, belly = K.flat_mat("F1B_松鼠毛", "#B4642C", 0.85), K.flat_mat("F1B_松鼠肚", "#F0D2A8", 0.85)
    parts = [K.blob("sq_b", 0.06, fur, sub=2, noise=0.05, scale=(0.95, 0.8, 1.2), loc=(base[0], base[1], base[2] + 0.07)),
             K.blob("sq_h", 0.046, fur, sub=2, noise=0.03, loc=(base[0], base[1] - 0.025, base[2] + 0.17)),
             K.blob("sq_y", 0.036, belly, sub=2, noise=0.0, scale=(0.9, 0.6, 1.15), loc=(base[0], base[1] - 0.033, base[2] + 0.062))]
    for sx in (-1, 1):
        parts.append(K.blob("sq_e", 0.016, fur, sub=1, noise=0.0, scale=(0.8, 0.5, 1.5),
                            loc=(base[0] + sx * 0.024, base[1] - 0.012, base[2] + 0.216)))
        parts.append(K.blob("sq_i", 0.0065, K.flat_mat("F1B_鱼眼", "#141414", 0.25), sub=1, noise=0.0,
                            loc=(base[0] + sx * 0.018, base[1] - 0.066, base[2] + 0.182)))
    tail = [(base[0], base[1] + 0.045, base[2] + 0.02), (base[0], base[1] + 0.12, base[2] + 0.07),
            (base[0], base[1] + 0.13, base[2] + 0.17), (base[0], base[1] + 0.075, base[2] + 0.24),
            (base[0], base[1] + 0.035, base[2] + 0.22)]
    parts.append(K.tube("sq_t", tail, [0.018, 0.042, 0.05, 0.038, 0.012], fur, sides=9, bump=0.12, seed=8))
    bpy.context.view_layer.update()
    sq = K.join_meshes("F1B_小松鼠", parts)
    for p in sq.data.polygons:
        p.use_smooth = True
    h.tg(sq, R, "木雕小松鼠", float_ok=True, clickable=True)


# ---------------------------------------------------------------- 走得上去的树屋（两座平台 + 绳桥）
DECK = F + 0.84                                  # 平台面离地 0.84：三步台阶各 0.28
TA = (-15.25, -13.82, 13.05, 14.65)              # 南平台（松鼠家，带屋顶）
TB = (-15.25, -13.82, 16.50, 17.85)              # 北平台
BX = (-15.05, -14.05)                            # 绳桥两侧（内净宽约 0.95）
SA, SB = (13.35, 14.35), (16.70, 17.70)          # 两处台阶的 y 范围（宽 1.0）
SX = -15.95                                      # 台阶最西端


def in_treehouse(x, y, pad=0.0):
    for x0, x1, y0, y1 in (TA, TB):
        if x0 - pad < x < x1 + pad and y0 - pad < y < y1 + pad:
            return True
    for y0, y1 in (SA, SB):
        if SX - pad < x < TA[0] + pad and y0 - pad < y < y1 + pad:
            return True
    return BX[0] - pad < x < BX[1] + pad and TA[3] - pad < y < TB[2] + pad


def _rail(h, a, b, z=DECK):
    """一段护栏：竖杆中距 ≤0.10（净距 ≤0.075），扶手离面 0.72。"""
    L = math.dist(a, b)
    n = max(1, int(math.ceil(L / 0.098)))
    posts = []
    for k in range(n + 1):
        x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
        posts.append(((x, y, z - 0.02), (x, y, z + 0.70)))
    o = h.rods("F1B_护栏杆", posts, 0.013, "橡木", sides=3 if LOW[0] else 5)
    top = K.tube("F1B_护栏扶手", [(a[0], a[1], z + 0.72), (b[0], b[1], z + 0.72)], [0.032, 0.032], h.M("橡木"), sides=4 if LOW[0] else 8)
    return [o, top]


def _platform(h, M_, r):
    x0, x1, y0, y1 = r
    planks = []
    n = 1 if LOW[0] else int((y1 - y0) / 0.16)
    w = (y1 - y0) / n
    for k in range(n):
        planks.append(((x0 + x1) / 2, y0 + w * (k + 0.5), DECK - 0.025, x1 - x0, w - 0.008, 0.05, 0))
    parts = [h.cuboids("F1B_台面板", planks, "橡木")]
    beams = [((x0 + x1) / 2, y0 + 0.05, DECK - 0.09, x1 - x0, 0.09, 0.08, 0),
             ((x0 + x1) / 2, y1 - 0.05, DECK - 0.09, x1 - x0, 0.09, 0.08, 0),
             (x0 + 0.05, (y0 + y1) / 2, DECK - 0.09, 0.09, y1 - y0 - 0.2, 0.08, 0),
             (x1 - 0.05, (y0 + y1) / 2, DECK - 0.09, 0.09, y1 - y0 - 0.2, 0.08, 0)]
    parts.append(h.cuboids("F1B_台梁", beams, "胡桃"))
    for i, (px, py) in enumerate(((x0 + 0.08, y0 + 0.08), (x1 - 0.08, y0 + 0.08), (x0 + 0.08, y1 - 0.08),
                                  (x1 - 0.08, y1 - 0.08))):
        parts.append(K.tube("F1B_台柱", [(px, py, F - 0.02), (px + 0.01, py, F + 0.4), (px, py, DECK - 0.1)],
                            [0.085, 0.068, 0.072], M_["树皮"], sides=5 if LOW[0] else 10, bump=0.12, seed=70 + i))
    return parts


def _stairs(h, y0, y1):
    ym = (y0 + y1) / 2
    parts = []
    for k, (a, b) in enumerate(((SX, SX + 0.35), (SX + 0.35, SX + 0.70))):
        top = F + 0.28 * (k + 1)
        parts.append(h.cuboids("F1B_台阶块", [((a + b) / 2, ym, (F + top - 0.04) / 2, b - a, y1 - y0, top - 0.04 - F, 0)], "胡桃"))
        parts.append(h.cuboids("F1B_踏板", [((a + b) / 2 - 0.012, ym, top - 0.02, b - a + 0.024, y1 - y0 + 0.02, 0.04, 0)], "橡木"))
    for y in (y0 + 0.02, y1 - 0.02):                       # 两侧扶手
        p0, p1 = (SX + 0.06, y, F + 0.28), (SX + 0.70, y, DECK)
        parts.append(h.rods("F1B_梯扶柱", [(p0, (p0[0], y, p0[2] + 0.62)), (p1, (p1[0], y, p1[2] + 0.72))], 0.028, "橡木",
                            sides=4 if LOW[0] else 8))
        parts.append(K.tube("F1B_梯扶手", [(p0[0], y, p0[2] + 0.62), (p1[0], y, p1[2] + 0.72)], [0.028, 0.028], h.M("橡木"),
                            sides=4 if LOW[0] else 8))
    return parts


def _south(h, M_, name):
    wood, dark = h.M("橡木"), M_["深木"]
    # —— 南平台：松鼠家
    x0, x1, y0, y1 = TA
    parts = _platform(h, M_, TA) + _stairs(h, *SA)
    for a, b in (((x0 + 0.03, y0 + 0.03), (x1 - 0.03, y0 + 0.03)), ((x1 - 0.03, y0 + 0.03), (x1 - 0.03, y1 - 0.03)),
                 ((x0 + 0.03, y0 + 0.03), (x0 + 0.03, SA[0])), ((x0 + 0.03, SA[1]), (x0 + 0.03, y1 - 0.03)),
                 ((x0 + 0.03, y1 - 0.03), (BX[0], y1 - 0.03)), ((BX[1], y1 - 0.03), (x1 - 0.03, y1 - 0.03))):
        parts += _rail(h, a, b)
    skirt = []                                             # 台子下面围成松鼠的小屋
    zc, hz = (F + DECK - 0.13) / 2, DECK - 0.13 - F
    k = 0
    while not LOW[0] and x0 + 0.17 + k * 0.122 < x1 - 0.12:
        xx = x0 + 0.17 + k * 0.122
        skirt.append((xx, y0 + 0.07, zc, 0.11, 0.03, hz, 0))
        skirt.append((xx, y1 - 0.07, zc, 0.11, 0.03, hz, 0))
        k += 1
    k = 0
    while not LOW[0] and y0 + 0.17 + k * 0.122 < y1 - 0.12:
        yy = y0 + 0.17 + k * 0.122
        skirt.append((x1 - 0.07, yy, zc, 0.03, 0.11, hz, 0))
        skirt.append((x0 + 0.07, yy, zc, 0.03, 0.11, hz, 0))
        k += 1
    if LOW[0]:
        xm_, ym_ = (x0 + x1) / 2, (y0 + y1) / 2
        skirt = [(xm_, y0 + 0.07, zc, x1 - x0 - 0.2, 0.03, hz, 0), (xm_, y1 - 0.07, zc, x1 - x0 - 0.2, 0.03, hz, 0),
                 (x0 + 0.07, ym_, zc, 0.03, y1 - y0 - 0.2, hz, 0), (x1 - 0.07, ym_, zc, 0.03, y1 - y0 - 0.2, hz, 0)]
    parts.append(h.cuboids("F1B_小屋墙板", skirt, "橡木"))

    def disc(cx, y, cz, r, m, nm, th=0.02):
        return h.kit.cylinder(r, th, (cx, y, cz), (90, 0, 0), m, nm, segments=8 if LOW[0] else 20)

    def ring(cx, y, cz, r, t, m, nm):
        n_ = 9 if LOW[0] else 21
        pts = [(cx + r * math.cos(q), y, cz + r * math.sin(q)) for q in np.linspace(0, 2 * math.pi, n_)]
        return K.tube(nm, pts, [t] * n_, m, sides=3 if LOW[0] else 6, cap=False)
    fy = y0 + 0.052
    parts += [disc(-14.82, fy, F + 0.27, 0.2, dark, "F1B_小屋圆门"), ring(-14.82, fy - 0.022, F + 0.27, 0.205, 0.022, wood, "F1B_门框"),
              disc(-14.75, fy - 0.022, F + 0.27, 0.018, h.M("胡桃"), "F1B_门钮")]
    glow = K.flat_mat("F1B_树屋窗光", "#FFC978", 0.5, emit=2.2)
    wx, wz = -14.2, F + 0.38
    parts += [disc(wx, fy, wz, 0.13, glow, "F1B_小屋窗"), ring(wx, fy - 0.02, wz, 0.135, 0.02, dark, "F1B_窗框"),
              h.rods("F1B_窗棂", [((wx - 0.13, fy - 0.025, wz), (wx + 0.13, fy - 0.025, wz)),
                                  ((wx, fy - 0.025, wz - 0.13), (wx, fy - 0.025, wz + 0.13))], 0.008, "胡桃", sides=4)]
    # 屋顶：屋脊南北向，檐口离台面 1.35，四根柱子撑着
    ze, zr = DECK + 1.35, DECK + 1.82
    xm, hw = (x0 + x1) / 2, (x1 - x0) / 2 + 0.14
    ya, yb = y0 - 0.12, y1 + 0.02
    parts.append(h.rods("F1B_屋柱", [((px, py, DECK), (px, py, ze + 0.06)) for px in (x0 + 0.04, x1 - 0.04)
                                    for py in (y0 + 0.04, y1 - 0.04)], 0.036, "胡桃", sides=4 if LOW[0] else 8))
    sv, sf, su = [], [], []
    for side in (-1, 1):
        for row in range(5):
            t0, t1 = row / 5.0, min(1.0, row / 5.0 + 0.25)
            q = [(xm + side * hw * (1 - t0), ya, ze + (zr - ze) * t0 + 0.022), (xm + side * hw * (1 - t0), yb, ze + (zr - ze) * t0 + 0.022),
                 (xm + side * hw * (1 - t1), yb, ze + (zr - ze) * t1 + 0.004), (xm + side * hw * (1 - t1), ya, ze + (zr - ze) * t1 + 0.004)]
            i0 = len(sv)
            sv += q
            sf.append((i0, i0 + 1, i0 + 2, i0 + 3) if side > 0 else (i0 + 3, i0 + 2, i0 + 1, i0))
            uv = [(0, row * 0.21), (yb - ya, row * 0.21), (yb - ya, row * 0.21 + 0.25), (0, row * 0.21 + 0.25)]
            su.append(uv if side > 0 else uv[::-1])
    parts.append(K.mesh("F1B_屋面瓦", sv, sf, M_["木瓦"], uvs=su))
    parts.append(K.tube("F1B_屋脊", [(xm, ya - 0.03, zr + 0.02), (xm, yb + 0.03, zr + 0.02)], [0.04, 0.04], dark, sides=4 if LOW[0] else 8))
    for y in (ya + 0.02, yb - 0.02):
        parts.append(K.tube("F1B_山墙檐", [(xm - hw, y, ze), (xm, y, zr), (xm + hw, y, ze)], [0.03] * 3, dark, sides=4 if LOW[0] else 8))
    gy = ya + 0.1
    parts.append(K.mesh("F1B_山墙板", [(xm - hw + 0.12, gy, ze + 0.02), (xm + hw - 0.12, gy, ze + 0.02), (xm, gy, zr - 0.06)],
                        [(0, 1, 2)], wood, uvs=[[(0, 0), (1.3, 0), (0.65, 0.4)]]))
    parts += [disc(xm, gy - 0.004, ze + 0.17, 0.085, glow, "F1B_阁楼窗", 0.008),
              ring(xm, gy - 0.016, ze + 0.17, 0.09, 0.016, dark, "F1B_阁楼窗框")]
    return K.join_meshes(name, parts)


def _south_lamp(h, M_):
    x0, x1, y0, y1 = TA
    dark, ze = M_["深木"], DECK + 1.35
    # 柱子上的壁灯（看得见的一盏灯 = 一个光源）
    lx, ly = x0 + 0.04, y0 - 0.04
    lan = h.kit.cylinder(0.05, 0.11, (lx, ly, DECK + 0.95), 0, K.flat_mat("F1B_树屋小灯", "#FFD98F", 0.5, emit=4.0),
                         "F1B_树屋台灯笼", segments=10)
    h.tg(lan, R, "树屋壁灯", float_ok=True, role="wall_mounted", x_switch="lamp")
    h.tg(h.kit.cylinder(0.064, 0.03, (lx, ly, DECK + 1.06), 0, dark, "F1B_树屋台灯帽", segments=10, r_top=0.015), R,
         float_ok=True, role="wall_mounted")
    h.kit.light("point", (lx, ly - 0.09, DECK + 1.0), 6, 2500, size=0.05, name="F1B_树屋台灯光", room=R)



def _north(h, M_, name):
    x0, x1, y0, y1 = TB
    parts = _platform(h, M_, TB) + _stairs(h, *SB)
    for a, b in (((x0 + 0.03, y1 - 0.03), (x1 - 0.03, y1 - 0.03)), ((x1 - 0.03, y0 + 0.03), (x1 - 0.03, y1 - 0.03)),
                 ((x0 + 0.03, y0 + 0.03), (x0 + 0.03, SB[0])), ((x0 + 0.03, SB[1]), (x0 + 0.03, y1 - 0.03)),
                 ((x0 + 0.03, y0 + 0.03), (BX[0], y0 + 0.03)), ((BX[1], y0 + 0.03), (x1 - 0.03, y0 + 0.03))):
        parts += _rail(h, a, b)
    return K.join_meshes(name, parts)


def _bridge(h, M_, name):
    """绳桥：横踏板 + 两侧绳网。"""
    ya, yb = TA[3], TB[2]
    sag = lambda y: DECK - 0.07 * math.sin(math.pi * (y - ya) / (yb - ya))
    bx0, bx1 = BX[0] + 0.02, BX[1] - 0.02
    n = 11
    w = (yb - ya) / n
    parts = [h.cuboids("F1B_桥板", [((bx0 + bx1) / 2, ya + w * (k + 0.5), sag(ya + w * (k + 0.5)) - 0.025, bx1 - bx0 + 0.06,
                                    w - 0.022, 0.045, 0) for k in range(n)], "橡木")]
    rope = M_["麻绳"]
    for x in (bx0, bx1):
        nk = 4 if LOW[0] else 8
        ys = [ya + (yb - ya) * i / nk for i in range(nk + 1)]
        for dz, r in ((0.72, 0.026), (0.36, 0.011), (-0.035, 0.022)):
            parts.append(K.tube("F1B_桥绳", [(x, y, sag(y) + dz) for y in ys], [r] * (nk + 1), rope, sides=3 if LOW[0] else 6, cap=False))
        m = int(math.ceil((yb - ya) / 0.085))
        parts.append(h.rods("F1B_桥网", [((x, ya + (yb - ya) * i / m, sag(ya + (yb - ya) * i / m) - 0.035),
                                         (x, ya + (yb - ya) * i / m, sag(ya + (yb - ya) * i / m) + 0.72)) for i in range(m + 1)],
                            0.0075, "绳", sides=3 if LOW[0] else 4))
    return K.join_meshes(name, parts)


def bridge_mat(h, M_):
    """木桥下的软垫：厚 6.5 厘米，四边 15 厘米缓坡、圆角，不绊脚。"""
    x0, x1, y0, y1 = MAT
    H, s, n = 0.065, 0.15, 6

    def outline(a, b, c, d, r):
        pts = []
        for cx, cy, a0 in ((b - r, d - r, 0.0), (a + r, d - r, 90.0), (a + r, c + r, 180.0), (b - r, c + r, 270.0)):
            pts += [(cx + r * math.cos(math.radians(a0 + 90.0 * i / n)), cy + r * math.sin(math.radians(a0 + 90.0 * i / n)))
                    for i in range(n + 1)]
        return pts
    lo, hi = outline(x0, x1, y0, y1, 0.25), outline(x0 + s, x1 - s, y0 + s, y1 - s, 0.10)
    m = len(lo)
    vs = [(x, y, F) for x, y in lo] + [(x, y, F + H) for x, y in hi]
    fs = [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [tuple(range(m, 2 * m))]
    uvs = [[(vs[i][0], vs[i][1]) for i in f] for f in fs]
    o = K.mesh("F1B_桥下软垫", vs, fs, M_["软垫苔"], uvs=uvs, smooth=False)
    h.tg(o, R, "桥下软垫", float_ok=True, collide=True, x_bounce=True, x_nodec=True)
    INFO_TREE.update(bridge_mat=[round(x1 - x0, 2), round(y1 - y0, 2), H], bridge_mat_ramp=s)


def big_treehouse(h, M_, P_):
    """小人走得上去的树屋：两座 0.84 高的木平台，三步台阶（每步 0.28、宽 1.0），中间一座绳网护边的木桥。"""
    for fn, name, label, kw in ((_south, "F1B_树屋台_南", "松鼠树屋（台阶走得上去）", dict(clickable=True)),
                                (_north, "F1B_树屋台_北", "树屋瞭望台", dict(clickable=True)),
                                (_bridge, "F1B_木桥", "树屋绳桥", {})):
        LOW[0] = True
        lo = fn(h, M_, name + "_低")
        F1B_game.MOBILE_ME[name] = lo.data
        lo.data.use_fake_user = True
        bpy.data.objects.remove(lo, do_unlink=True)
        LOW[0] = False
        o = fn(h, M_, name)
        h.tg(o, R, label, float_ok=True, collide=True, x_nodec=True, **kw)
    _south_lamp(h, M_)
    bridge_mat(h, M_)
    bx0, bx1 = BX[0] + 0.02, BX[1] - 0.02
    INFO_TREE.update(deck_above_floor=0.84, step=0.28, stair_width=round(SA[1] - SA[0], 2), rail_height=0.72,
                     rail_gap=0.072, bridge_clear=round(bx1 - bx0 - 0.052, 2), bridge_net_gap=0.07,
                     roof_eave_above_deck=1.35, platform_south=[round(TA[1] - TA[0], 2), round(TA[3] - TA[2], 2)],
                     platform_north=[round(TB[1] - TB[0], 2), round(TB[3] - TB[2], 2)])


def lie_down(o):
    """把站着的狗改成趴着：腿收短，前爪往前伸，身子落下来。"""
    bpy.context.view_layer.update()
    ms = [c for c in [o] + list(o.children_recursive) if c.type == "MESH"]
    if not ms:
        return
    make_unique(o)
    pts = [c.matrix_world @ v.co for c in ms for v in c.data.vertices]
    zmin = min(p.z for p in pts)
    H = max(p.z for p in pts) - zmin
    cx = sum(p.x for p in pts) / len(pts)
    cy = sum(p.y for p in pts) / len(pts)
    sxx = sum((p.x - cx) ** 2 for p in pts)
    syy = sum((p.y - cy) ** 2 for p in pts)
    sxy = sum((p.x - cx) * (p.y - cy) for p in pts)
    th = 0.5 * math.atan2(2 * sxy, sxx - syy)
    ax, ay = math.cos(th), math.sin(th)
    s_of = [(p.x - cx) * ax + (p.y - cy) * ay for p in pts]
    smax, smin = max(s_of), min(s_of)
    front = max(p.z for p, s in zip(pts, s_of) if s > smax * 0.45)
    back = max(p.z for p, s in zip(pts, s_of) if s < smin * 0.45)
    if back > front:
        ax, ay = -ax, -ay
    leg = 0.4 * H
    for c in ms:
        inv = c.matrix_world.inverted()
        for v in c.data.vertices:
            p = c.matrix_world @ v.co
            zr = p.z - zmin
            s = (p.x - cx) * ax + (p.y - cy) * ay
            if zr < leg:
                nz = zmin + zr * 0.32
                k = (leg - zr) / leg
                push = (0.17 if s > 0 else 0.07) * k * (H / 0.45)
                p = Vector((p.x + ax * push, p.y + ay * push, nz))
            else:
                p = Vector((p.x, p.y, p.z - leg * 0.68))
            v.co = inv @ p
        c.data.update()


def pets(h, M_, P_):
    kitm = h.kit
    bed = kitm.lathe([(0, 0), (0.44, 0), (0.5, 0.09), (0.47, 0.19), (0.39, 0.2), (0.33, 0.1), (0, 0.1)], 32,
                     (BED[0], BED[1], F), 0, h.M("猫垫"), "F1B_狗窝")
    h.tg(bed, R, "狗窝")
    dog = h.place("dog_beagle", (BED[0], BED[1], F + 0.1), 200, 1.0, R, "小狗", anim="animal", x_species="dog")
    if dog is not None:
        lie_down(dog)
        kitm.tag(dog, float_ok=True)
    c2 = h.place("cat_grey", (-19.3, 14.55, F + 0.085), 60, 1.0, R, "小猫", anim="animal", x_species="cat")
    if c2 is not None:
        kitm.tag(c2, float_ok=True)
    for (x, y) in ((-18.4, 18.25), (-18.1, 18.25)):
        b = kitm.lathe([(0, 0), (0.09, 0), (0.11, 0.06), (0.1, 0.06), (0.08, 0.015), (0, 0.015)], 24, (x, y, F), 0,
                       h.M("不锈钢"), "F1B_宠物碗")
        h.tg(b, R, "宠物碗")
    bn = kitm.box((2.4, 0.42, 0.42), (BENCH[0], BENCH[1], F), 0, h.M("橡木"), "F1B_宠物角长凳", anchor="bottom")
    kitm.bevel(bn, 0.01, 2)
    h.tg(bn, R, "木长凳")
    cu = kitm.box((2.3, 0.4, 0.07), (BENCH[0], BENCH[1], F + 0.42), 0, h.M("垫_鼠尾草绿"), "F1B_长凳坐垫", anchor="bottom")
    kitm.bevel(cu, 0.025, 3)
    h.tg(cu, R)
    c3 = h.place("cat_grey", (BENCH[0] - 0.5, BENCH[1], F + 0.49), 120, 1.0, R, "小猫", anim="animal", x_species="cat")
    if c3 is not None:
        kitm.tag(c3, float_ok=True)
    for y in (17.2, 18.3):                                    # 可整盘换的草皮盘
        tray = kitm.box((1.1, 1.1, 0.06), (-23.05, y, F), 0, h.M("橡木"), "F1B_草皮盘框", anchor="bottom")
        kitm.bevel(tray, 0.008, 2)
        h.tg(tray, R, "可整盘换的草皮盘", clickable=True)
        h.tg(kitm.box((1.02, 1.02, 0.01), (-23.05, y, F + 0.06), 0, M_["苔藓"], "F1B_草皮", anchor="bottom"), R)
        for q in range(12):
            leafinst(h, P_["叶丛"][q % 2], "F1B_草盘草", (-23.05 + rng.uniform(-0.42, 0.42), y + rng.uniform(-0.42, 0.42), F + 0.1),
                     (0, 0, rng.uniform(0, 360)), rng.uniform(0.5, 0.8))
    # 兔子草屋、干草和兔子
    hut = K.blob("F1B_兔子草屋", 0.4, M_["稻草"], sub=3, noise=0.07, seed=3, scale=(1.0, 0.92, 0.9), loc=(HUT[0], HUT[1], F + 0.02),
                 flat_bottom=0.0)
    h.tg(hut, R, "兔子的草屋", clickable=True, collide=True)
    dv = [(HUT[0] + 0.405, HUT[1], F + 0.04)]
    for k in range(13):
        a = math.pi * k / 12
        dv.append((HUT[0] + 0.39 - 0.05 * math.sin(a), HUT[1] + 0.15 * math.cos(a), F + 0.04 + 0.21 * math.sin(a)))
    door = K.mesh("F1B_草屋门洞", dv, [(0, k, k + 1) for k in range(1, 13)], K.flat_mat("F1B_草屋里", "#2A1A0C", 0.95))
    h.tg(door, R, float_ok=True)
    h.tg(K.tube("F1B_草屋门沿", dv[1:], [0.028] * 13, M_["稻草"], sides=7), R, float_ok=True)
    for q in range(46):
        a, rr_ = rng.random() * 6.28, rng.uniform(0.35, 0.75)
        leafinst(h, P_["草束"], "F1B_干草", (HUT[0] + rr_ * math.cos(a), HUT[1] + rr_ * math.sin(a), F + 0.04),
                 (0, 0, rng.uniform(0, 360)), rng.uniform(0.6, 1.1))
    for (aid, x, y, rot) in (("rabbit_b", HUT[0] + 0.75, HUT[1] - 0.2, 70), ("rabbit_c", HUT[0] + 0.55, HUT[1] + 0.55, 150)):
        rb = h.place(aid, (x, y, F + 0.05), rot, 1.0, R, "小兔子", anim="animal", x_species="rabbit")
        if rb is not None:
            kitm.tag(rb, float_ok=True)


def catwalk(h, M_, P_):
    """猫的高步道：北墙鱼缸柜顶连两头的木搁板，最低离地 1.95。"""
    fy = 18.9 - h.FT
    shelves = [(-21.75, F + 2.12, 0.6), (-22.45, F + 2.0, 0.65), (-23.2, F + 1.95, 0.7), (-23.0, F + 2.55, 0.7),
               (-22.0, F + 2.68, 0.75)]
    for k, (x, z, w) in enumerate(shelves):
        sh = h.kit.box((w, 0.3, 0.045), (x, fy - 0.15, z), 0, h.M("橡木"), "F1B_猫步道搁板", anchor="bottom")
        h.kit.bevel(sh, 0.012, 2)
        h.tg(sh, R, "猫的高步道", role="wall_mounted", float_ok=True)
        h.tg(h.kit.box((w - 0.06, 0.24, 0.02), (x, fy - 0.15, z + 0.045), 0, h.M("猫垫"), "F1B_猫步道垫", anchor="bottom"), R,
             float_ok=True)
    post = h.kit.cylinder(0.065, 1.95, (-23.55, fy - 0.12, F), 0, h.M("剑麻"), "F1B_猫步道剑麻柱", segments=14)
    h.tg(post, R, "剑麻柱（猫上下用）")
    for (aid, x, z, rot, sc) in (("cat_walk", -20.1, F + 2.2, 0, 1.0), ("cat_grey", -17.3, F + 2.2, 165, 1.0),
                                 ("cat_walk", -23.0, F + 2.66, 185, 0.92), ("cat_grey", -22.45, F + 2.065, 20, 0.95)):
        c = h.place(aid, (x, fy - 0.25, z), rot, sc, R, "高处步道上的猫", anim="animal", x_species="cat")
        if c is not None:
            make_unique(c)
            h.kit.tag(c, float_ok=True)


def wall_and_sky(h, M_):
    fy = 18.875
    k = 0

    def plane(a, b, z0, z1, u_off):
        nonlocal k
        (ax, ay), (bx, by) = a, b
        L = math.hypot(bx - ax, by - ay)
        uv = [[(u_off / 8.0, (z0 - F) / 3.4), ((u_off + L) / 8.0, (z0 - F) / 3.4), ((u_off + L) / 8.0, (z1 - F) / 3.4),
               (u_off / 8.0, (z1 - F) / 3.4)]]
        o = K.mesh("F1B_森林壁画", [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [(0, 1, 2, 3)], M_["壁画"], uvs=uv)
        h.tg(o, R, "森林壁画" if k == 0 else None, role="wall_mounted")
        k += 1
    plane((X0, fy), (-21.45, fy), F, CL, 0.0)
    plane((-21.45, fy), (-15.15, fy), F + 2.2, CL, 2.45)
    plane((-15.15, fy), (MX, fy), F, CL, 8.75)
    ex = MX - 0.006
    plane((ex, 18.875), (ex, 18.56), F, CL, 10.78)
    plane((ex, 18.56), (ex, 12.34), F + 3.21, CL, 3.0)
    plane((ex, 12.34), (ex, 12.1), F, CL, 9.4)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name.startswith("F1B_吊顶_F1_PETS"):
            set_mat(o, M_["天窗"])
            me = o.data
            xs = [(o.matrix_world @ v.co).x for v in me.vertices]
            ys = [(o.matrix_world @ v.co).y for v in me.vertices]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            uvl = me.uv_layers.active or me.uv_layers.new(name="UVMap")
            for p in me.polygons:
                for li in p.loop_indices:
                    q = o.matrix_world @ me.vertices[me.loops[li].vertex_index].co
                    uvl.data[li].uv = ((q.x - x0) / (x1 - x0), (q.y - y0) / (y1 - y0))


def things(h, M_, P_):
    # 倒木、树桩、苔藓石头（Poly Haven CC0）
    log = K.import_asset("F1B/dead_tree_trunk/dead_tree_trunk_1k.gltf", "F1B_倒木网", 1800)
    d = list(log["dims"])
    ax = 0 if d[0] >= d[1] else 1
    sc = 1.9 / d[ax]
    o = K.inst(log, "F1B_倒木", (LOG[0], LOG[1], F - 0.02), (0, 0, 22 if ax == 0 else 112), sc)
    h.tg(o, R, "倒木", collide=True, x_nodec=False)
    stump = K.import_asset("F1B/tree_stump_01/tree_stump_01_1k.gltf", "F1B_树桩网", 900)
    d = list(stump["dims"])
    o = K.inst(stump, "F1B_树桩", (-17.0, 18.25, F), (0, 0, 40), 0.55 / max(d[0], d[1]))
    h.tg(o, R, "树桩", collide=True)
    rock = K.import_asset("F1B/rock_moss_set_01/rock_moss_set_01_1k.gltf", "F1B_苔石网", 1400)
    d = list(rock["dims"])
    for (x, y, z, rot, w) in ((-20.55, 15.0, F, 15, 0.8), (-13.5, 15.0, F + 0.52, 90, 0.75), (-13.45, 16.1, F + 0.52, -90, 0.55),
                              (-21.75, 18.3, F, 200, 0.6)):
        o = K.inst(rock, "F1B_苔石", (x, y, z), (0, 0, rot), w / max(d[0], d[1]))
        h.tg(o, R, "苔藓石头", float_ok=True)
    # 蝴蝶
    for q, (x, y, z) in enumerate(((-21.5, 14.3, 1.0), (-20.2, 17.0, 1.6), (-17.2, 16.6, 2.3), (-16.6, 13.0, 1.1),
                                   (-14.5, 16.0, 2.5), (-13.4, 14.4, 2.0), (-22.8, 16.4, 2.4), (-19.9, 13.6, 2.2),
                                   (-18.9, 18.0, 1.9), (-21.9, 12.8, 1.7), (-15.3, 17.6, 2.55), (-14.9, 12.6, 2.5))):
        leafinst(h, P_["蝶"][q % 3], "F1B_蝴蝶", (x, y, z), (rng.uniform(-18, 18), rng.uniform(-18, 18), rng.uniform(0, 360)),
                 rng.uniform(0.85, 1.25))


def lights(h):
    for (x, y, L, rot) in ((-13.6, 15.4, 5.6, 90), (-22.0, 15.4, 4.6, 90), (-16.4, 14.2, 1.2, 0)):
        hh = h.kit.box((L, 0.07, 0.04), (x, y, CL - 0.35), rot, h.M("黑框"), "F1B_补光灯壳", anchor="bottom")
        h.tg(hh, R, "植物补光灯", role="hanging")
        e = h.kit.box((L - 0.04, 0.05, 0.004), (x, y, CL - 0.354), rot, h.M("补光"), "F1B_补光灯面", anchor="bottom")
        h.tg(e, R, role="light")
        for sgn in (-1, 1):
            dx = math.cos(math.radians(rot)) * sgn * (L / 2 - 0.1)
            dy = math.sin(math.radians(rot)) * sgn * (L / 2 - 0.1)
            h.tg(h.kit.cylinder(0.003, 0.31, (x + dx, y + dy, CL - 0.31), 0, h.M("黑框"), "F1B_补光吊线", segments=4), R,
                 role="hanging")
        h.kit.light("spot", (x, y, CL - 0.37), 220 if L > 2 else 80, 4200, size=0.2, name="F1B_补光灯光", room=R,
                    target=(x, y, 0.2), spot_deg=110)
    for (x, y) in ((-20.0, 13.2), (-16.4, 17.0), (-21.0, 16.9), (-21.6, 13.9), (-19.9, 16.9), (-16.1, 12.7)):
        h.downlight(R, x, y, CL)


def materials(h):
    M_ = {}
    mc, mn = moss_tex()
    M_["苔藓"] = pbr("F1B_苔藓_亮", mc, (1.1, 1.1), mn, rough=0.95)
    dc, dn = moss_tex("苔藓皮深", 57, "#23461A", "#54842A")
    M_["苔藓深"] = pbr("F1B_苔藓_深", dc, (0.9, 0.9), dn, rough=0.95)
    lc, ln = litter_tex()
    M_["落叶"] = pbr("F1B_落叶土", lc, (1.5, 1.5), ln, rough=0.92)
    pc, pn = pebble_tex()
    M_["卵石"] = pbr("F1B_鱼缸卵石", pc, (0.4, 0.4), pn, rough=0.5)
    wc, wn = wood_shingle_tex()
    M_["木瓦"] = pbr("F1B_木瓦", wc, (0.55, 0.55), wn, rough=0.8, double=True)
    sc_, sn = straw_tex()
    M_["稻草"] = pbr("F1B_稻草", sc_, (0.55, 0.55), sn, rough=0.9)
    M_["天窗"] = pbr("F1B_天窗天花", sky_tex(), None, rough=0.9, emit=0.75)
    M_["壁画"] = pbr("F1B_森林壁画", mural_tex(), None, rough=0.9, emit=0.12)
    M_["水景"] = pbr("F1B_鱼缸水景", water_tex(), None, rough=0.6, emit=1.0)
    M_["树皮"] = h.M("树皮")
    M_["石"] = h.M("岩石_青苔")
    soft_ = M_["石"].copy()                                # 同一张石头图，软胶的哑面
    soft_.name = "F1B_软胶仿石"
    M_["软胶石"] = soft_
    M_["软垫苔"] = pbr("F1B_桥下软胶垫", mc, (0.9, 0.9), mn, rough=0.9)
    M_["秆"] = K.flat_mat("F1B_绿秆", "#6E8A36", 0.7)
    M_["藤"] = K.flat_mat("F1B_藤茎", "#4F6B2A", 0.8)
    M_["深木"] = K.flat_mat("F1B_树屋深木", "#6B4426", 0.7)
    M_["麻绳"] = h.M("绳")
    M_["藤编"] = K.flat_mat("F1B_藤编盆", "#A8804E", 0.85)
    atlas = K.leaf_atlas()
    M_["叶"] = K.img_mat("F1B_叶卡", atlas, alpha=True, rough=0.62, emit=0.16, spec=0.25)
    M_["水草0"] = K.img_mat("F1B_水草叶", atlas, alpha=True, rough=0.5, emit=0.6)
    red = bpy.data.materials.get("F1B_水草红")
    if red is None:
        red = M_["水草0"].copy()
        red.name = "F1B_水草红"
        nt = red.node_tree
        b = nt.nodes.get("Principled BSDF")
        tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        mx.inputs[7].default_value = (1.0, 0.32, 0.3, 1.0)
        nt.links.new(tx.outputs["Color"], mx.inputs[6])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        nt.links.new(mx.outputs[2], b.inputs["Emission Color"])
    M_["水草1"] = red
    bt = K.banana_tex()
    M_["大叶"] = pbr("F1B_芭蕉叶", bt, None, rough=0.45, emit=0.12, spec=0.35, double=True)
    M_["花"] = K.img_mat("F1B_小花", flower_tex(), alpha=True, rough=0.7, emit=0.22)
    M_["蝶"] = K.img_mat("F1B_蝴蝶", butterfly_tex(), alpha=True, rough=0.6, emit=0.3)
    cap_ = cap_tex()
    M_["蘑菇"] = pbr("F1B_蘑菇帽", cap_, (0.16, 0.16), None, rough=0.3, spec=0.5)
    M_["蘑菇大帽"] = pbr("F1B_蘑菇凳面", cap_, (0.42, 0.42), None, rough=0.7)
    return M_


def protos(h, M_):
    P_ = {}
    P_["苔团"] = [K.proto(K.blob("F1B_苔团样%d" % i, 0.1, M_["苔藓" if i != 2 else "苔藓深"], sub=2, noise=0.3, freq=3.0,
                                 seed=200 + i, scale=(1.0, 0.9, 0.5), flat_bottom=-0.012)) for i in range(3)]
    P_["叶丛"] = [puff_cluster("F1B_叶丛样%d" % i, 0.17, M_["叶"], n=3, spread=0.3) for i in range(2)]
    P_["冠"] = [puff_cluster("F1B_冠样%d" % i, 0.5, M_["叶"], n=3, spread=0.36) for i in range(3)]
    P_["蕨"] = [rosette("F1B_蕨样%d" % i, 9, 0.44 + 0.1 * i, 0.17, K.CELL_FERN, M_["叶"], droop=0.55, lift=0.6)
                for i in range(2)]
    P_["棕叶"] = K.proto(K.card_strip("F1B_棕叶样", 1.0, 0.42, K.CELL_PALM, M_["叶"], droop=0.55, segs=6, lift=0.45, link=True))
    P_["垂藤"] = K.proto(K.card_strip("F1B_垂藤样", 1.0, 0.2, (K.CELL_VINE[0], K.CELL_VINE[1], K.CELL_VINE[2], K.CELL_VINE[3]),
                                    M_["叶"], droop=0.0, segs=4, cup=0.25, link=True))
    uvl = P_["垂藤"].uv_layers.active            # 藤图是竖着画的：让图的上端接在根上
    u0, v0, u1, v1 = K.CELL_VINE
    for d in uvl.data:
        u, v = d.uv
        t, s = (u - u0) / (u1 - u0), (v - v0) / (v1 - v0)
        d.uv = (u0 + s * (u1 - u0), v1 - t * (v1 - v0))
    P_["芭蕉叶"] = [K.proto(K.big_leaf("F1B_芭蕉叶样%d" % i, 0.95 + 0.15 * i, 0.4, M_["大叶"], stem=0.35, droop=0.55 + 0.2 * i,
                                     segs=8, link=True)) for i in range(2)]
    st0 = rng.getstate()                      # 蕨和苔团的网页 / 手机低面版（不打乱后面的随机摆放）
    for i, me in enumerate(P_["蕨"]):
        w = rosette("F1B_蕨样%d_网" % i, 8, 0.44 + 0.1 * i, 0.19, K.CELL_FERN, M_["叶"], droop=0.55, lift=0.6, segs=3)
        lo = rosette("F1B_蕨样%d_低" % i, 5, 0.44 + 0.1 * i, 0.26, K.CELL_FERN, M_["叶"], droop=0.55, lift=0.6, segs=2)
        F1B_game.WEB_ME[me.name] = w
        F1B_game.MOBILE_ME[me.name] = lo
        F1B_game.MOBILE_ME[w.name] = lo
    for i, me in enumerate(P_["苔团"]):
        F1B_game.MOBILE_ME[me.name] = K.proto(K.blob(
            "F1B_苔团低%d" % i, 0.1, M_["苔藓" if i != 2 else "苔藓深"], sub=1, noise=0.25, freq=3.0, seed=200 + i,
            scale=(1.0, 0.9, 0.5), flat_bottom=-0.012))
    rng.setstate(st0)
    P_["草束"] = rosette("F1B_草束样", 7, 0.2, 0.012, (0.1, 0.1, 0.2, 0.2), M_["稻草"], droop=0.5, lift=0.8, segs=2)
    P_["花"] = []
    for i in range(3):
        parts = []
        for k in range(5):
            s = rng.uniform(0.03, 0.048)
            x, y, z = rng.uniform(-0.09, 0.09), rng.uniform(-0.09, 0.09), rng.uniform(-0.02, 0.02)
            o = K.mesh("fl%d_%d" % (i, k), [(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [(0, 1, 2, 3)], M_["花"],
                       uvs=[[(i / 3, 0), ((i + 1) / 3, 0), ((i + 1) / 3, 1), (i / 3, 1)]])
            o.location = (x, y, z)
            o.rotation_euler = (rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, 6.28))
            parts.append(o)
        bpy.context.view_layer.update()
        P_["花"].append(K.proto(K.join_meshes("F1B_花样%d" % i, parts)))
    P_["蝶"] = []
    for i in range(3):
        u0_, u1_ = i / 3, (i + 1) / 3
        um = (u0_ + u1_) / 2
        o = K.mesh("F1B_蝶样%d" % i, [(-0.065, -0.055, 0.035), (0, -0.055, 0), (0, 0.055, 0), (-0.065, 0.055, 0.035),
                                     (0.065, -0.055, 0.035), (0.065, 0.055, 0.035)], [(0, 1, 2, 3), (1, 4, 5, 2)], M_["蝶"],
                   uvs=[[(u0_, 0), (um, 0), (um, 1), (u0_, 1)], [(um, 0), (u1_, 0), (u1_, 1), (um, 1)]])
        P_["蝶"].append(K.proto(o))
    stem = K.tube("ms", [(0, 0, 0), (0.004, 0, 0.05), (0, 0, 0.085)], [0.02, 0.014, 0.016],
                  K.flat_mat("F1B_蘑菇柄", "#F1E6D0", 0.4), sides=9, cap=False)
    cap = h.kit.lathe([(0, 0.135), (0.028, 0.128), (0.05, 0.108), (0.058, 0.084), (0.045, 0.078), (0, 0.082)][::-1], 14,
                      (0, 0, 0), 0, M_["蘑菇"], "mc")
    bpy.context.view_layer.update()
    P_["蘑菇"] = K.proto(K.join_meshes("F1B_蘑菇样", [stem, cap]))
    return P_


def build(h):
    rng.seed(20261222)
    M_ = materials(h)
    P_ = protos(h, M_)
    tanks(h, M_)
    moss_wall(h, M_, P_)
    ground(h, M_, P_)
    trees_and_shrubs(h, M_, P_)
    baskets(h, M_, P_)
    treehouse(h, M_, P_)
    big_treehouse(h, M_, P_)
    pets(h, M_, P_)
    catwalk(h, M_, P_)
    wall_and_sky(h, M_)
    things(h, M_, P_)
    lights(h)
    return dict(big_treehouse=INFO_TREE, catwalk_lowest_above_floor=1.95, hanging_lowest_above_floor=2.47, trunk_branch_lowest=2.45,
                bench_to_glassdoor_m=round((-19.3) - (BENCH[0] + 1.2), 2), pond_depth=0.0,
                plants="苔藓、波士顿蕨、竹芋、散尾葵、芭蕉、球兰、网纹草、雏菊（对猫狗无毒）")

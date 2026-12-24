# -*- coding: utf-8 -*-
"""F2RB_tex.py —— 本块自画的贴图（花纹、纸纹、布纹、画、字）。全部程序画，不用外来图。
用法：装了 numpy、Pillow 的 python3 跑；产物 assets/r5/F2RB/*.jpg + 贴图表.json + 来源.json"""
import json, math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "r5", "F2RB")
LIBTEX = os.path.join(ROOT, "assets", "textures")
os.makedirs(OUT, exist_ok=True)
F7 = "/System/Library/AssetsV2/PreinstalledAssetsV2/InstallWithOs/com_apple_MobileAsset_Font7/"
KAI = F7 + "11a76f9d5fd800227415e64d90ddc450c8acac3e.asset/AssetData/Kaiti.ttc"
XING = F7 + "ef9c121249635b32dd48da4e2e7030efd3e48327.asset/AssetData/Xingkai.ttc"
TABLE = {}


def lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def pnoise(w, h, beta=1.6, seed=0, stretch=1.0):
    """四方连续噪声（频域滤波，天然无缝）。stretch>1 横向拉长。"""
    r = np.random.default_rng(seed)
    n = r.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None] * h
    fx = np.fft.fftfreq(w)[None, :] * w * stretch
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1
    a = np.real(np.fft.ifft2(np.fft.fft2(n) / f ** beta))
    a -= a.mean()
    a /= (a.std() + 1e-9)
    return np.clip(0.5 + a * 0.18, 0, 1)


def normal_map(height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    nx, ny, nz = -dx, dy, np.ones_like(height)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([(nx / l + 1) / 2, (ny / l + 1) / 2, (nz / l + 1) / 2], -1)


def save(name, arr, q=88):
    if not isinstance(arr, Image.Image):
        arr = Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8))
    p = os.path.join(OUT, name + ".jpg")
    arr.convert("RGB").save(p, quality=q, optimize=True)
    return arr


def entry(key, size_m, color=True, normal=True, rough=True, mean=None, rough_val=0.8):
    d = dict(size_m=size_m, mean_lin=mean, rough_val=rough_val)
    d["color"] = key + "_c.jpg" if color else None
    d["normal"] = key + "_n.jpg" if normal else None
    d["rough"] = key + "_r.jpg" if rough else None
    TABLE[key] = d


def gray3(a):
    return np.stack([a, a, a], -1)


def neutral(key, size_m, col, height, nstr, rough_base, rough_amp=0.08, seed=0):
    """中性底纹：颜色偏白、靠材质里的乘色着色。"""
    img = save(key + "_c", gray3(col))
    m = float(np.mean(np.vectorize(lin)(np.asarray(img, dtype=float)[..., 0] / 255.0)))
    save(key + "_n", normal_map(height, nstr), 93)
    ro = rough_base + (pnoise(col.shape[1], col.shape[0], 1.2, seed + 9) - 0.5) * rough_amp * 2
    save(key + "_r", gray3(ro), 82)
    entry(key, size_m, mean=m, rough_val=rough_base)


# ------------------------------------------------------------ 底纹
def t_plaster():
    N = 512
    big, fine = pnoise(N, N, 2.0, 1), pnoise(N, N, 0.7, 2)
    col = 0.93 + (big - 0.5) * 0.09 + (fine - 0.5) * 0.04
    neutral("plaster", [1.2, 1.2], col, big * 0.5 + fine * 0.5, 2.6, 0.86, seed=1)


def weave_height(N, n):
    y, x = np.mgrid[0:N, 0:N] / N
    u, v = x * n, y * n
    over = ((np.floor(u) + np.floor(v)) % 2).astype(float)
    warp = np.sin(np.pi * (u % 1)) ** 0.7
    weft = np.sin(np.pi * (v % 1)) ** 0.7
    return np.where(over > 0.5, warp * (0.6 + 0.4 * weft), weft * (0.6 + 0.4 * warp))


def t_linen():
    N = 512
    slub = pnoise(N, N, 1.0, 3, stretch=7.0)
    slub2 = slub.T
    h = weave_height(N, 64) * 0.8 + (slub + slub2) * 0.25
    col = 0.90 + (h - h.mean()) * 0.13 + (slub - 0.5) * 0.10 + (slub2 - 0.5) * 0.08
    neutral("linen", [0.2, 0.2], col, h, 2.2, 0.92, seed=3)


def t_knit():
    N = 512
    y, x = np.mgrid[0:N, 0:N] / N
    nx_, ny_ = 16, 22
    u, v = x * nx_, y * ny_
    fu, fv = (u % 1), (v % 1)
    # 两股斜纱拼成 V 形针脚
    left = np.exp(-((fu - 0.27 - (fv - 0.5) * 0.28) / 0.17) ** 2)
    right = np.exp(-((fu - 0.73 + (fv - 0.5) * 0.28) / 0.17) ** 2)
    h = np.maximum(left, right) * (0.65 + 0.35 * np.sin(np.pi * fv))
    fz = pnoise(N, N, 0.6, 5)
    h = h + (fz - 0.5) * 0.25
    col = 0.82 + (h - h.mean()) * 0.22
    neutral("knit", [0.16, 0.16], col, h, 3.0, 0.97, seed=5)


def t_paintwood():
    N = 512
    g = pnoise(N, N, 1.1, 7, stretch=0.06)       # 竖向刷痕
    fine = pnoise(N, N, 0.5, 8)
    col = 0.95 + (g - 0.5) * 0.07 + (fine - 0.5) * 0.02
    neutral("paintwood", [0.5, 0.5], col, g * 0.8 + fine * 0.2, 1.6, 0.42, 0.05, seed=7)


def t_rattan():
    N = 512
    y, x = np.mgrid[0:N, 0:N] / N
    n = 12
    u, v = x * n, y * n
    over = (np.floor(u) + np.floor(v)) % 2
    a = np.sin(np.pi * (u % 1)) ** 0.5 * (0.55 + 0.45 * np.sin(np.pi * ((v % 1))))
    b = np.sin(np.pi * (v % 1)) ** 0.5 * (0.55 + 0.45 * np.sin(np.pi * ((u % 1))))
    h = np.where(over > 0.5, a, b)
    streak = pnoise(N, N, 1.0, 11)
    col = 0.55 + h * 0.42 + (streak - 0.5) * 0.18
    neutral("rattan", [0.12, 0.12], col, h, 4.0, 0.55, seed=11)


def t_paper():
    N = 512
    f1, f2, f3 = pnoise(N, N, 0.9, 13), pnoise(N, N, 0.9, 14, stretch=9.0), pnoise(N, N, 2.2, 15)
    col = 0.955 + (f1 - 0.5) * 0.04 + (f2 - 0.5) * 0.03 + (f3 - 0.5) * 0.03
    neutral("paper", [0.3, 0.3], col, f1 * 0.6 + f2 * 0.4, 1.4, 0.92, seed=13)


# ------------------------------------------------------------ 墙纸（自带颜色）
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def paper_bg(N, hexc, seed, amp=0.035):
    base = np.array(rgb(hexc), float) / 255.0
    n = pnoise(N, N, 1.8, seed) - 0.5
    f = pnoise(N, N, 0.8, seed + 1) - 0.5
    a = base[None, None, :] + (n * amp * 2 + f * amp)[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def wrap_draw(N, fn):
    """在 3N 画布上画，再把九宫格叠回中间，花纹跨边也无缝。"""
    lay = Image.new("RGBA", (N * 3, N * 3), (0, 0, 0, 0))
    fn(ImageDraw.Draw(lay), N)
    out = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    for i in range(3):
        for j in range(3):
            out.alpha_composite(lay.crop((i * N, j * N, (i + 1) * N, (j + 1) * N)))
    return out


def leaf(d, x, y, ang, L, W, col):
    pts = []
    ca, sa = math.cos(ang), math.sin(ang)
    for i in range(11):
        t = i / 10
        w = W * math.sin(math.pi * t) * (1 - 0.3 * t)
        pts.append((x + ca * L * t - sa * w, y + sa * L * t + ca * w))
    for i in range(10, -1, -1):
        t = i / 10
        w = W * math.sin(math.pi * t) * (1 - 0.3 * t)
        pts.append((x + ca * L * t + sa * w, y + sa * L * t - ca * w))
    d.polygon(pts, fill=col)


def flower(d, x, y, r, col, core, petals=5, rot=0.0):
    for k in range(petals):
        a = rot + 2 * math.pi * k / petals
        cx, cy = x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.62
        d.ellipse([cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5], fill=col)
    d.ellipse([x - r * 0.3, y - r * 0.3, x + r * 0.3, y + r * 0.3], fill=core)


def finish_wall(key, img, size_m=1.0, rough=0.85):
    save(key + "_c", img, 88)
    h = pnoise(512, 512, 0.8, hash(key) % 97) * 0.6 + pnoise(512, 512, 1.8, 5) * 0.4
    save(key + "_n", normal_map(h, 1.8), 92)
    entry(key, [size_m, size_m], rough=False, rough_val=rough)


def t_wp_bamboo():
    N = 1024
    bg = paper_bg(N, "#EFE6CF", 21).convert("RGBA")

    def fn(d, N):
        rnd = random.Random(4)
        for bx, by in ((120, 180), (640, 700), (330, 930), (840, 200)):
            x, y = bx + N, by + N
            col = (112, 134, 96, 165)
            for s in range(4):
                nx_, ny_ = x + 8 * s + rnd.uniform(-6, 6), y - 92 * s
                d.line([(x + 8 * (s - 1) if s else x, y - 92 * (s - 1) if s else y + 60), (nx_, ny_)], fill=col, width=9)
                d.ellipse([nx_ - 9, ny_ - 4, nx_ + 9, ny_ + 4], fill=(92, 112, 78, 200))
                for k in range(rnd.randint(2, 4)):
                    ang = rnd.choice((-1, 1)) * rnd.uniform(0.15, 1.1) + (0 if rnd.random() < 0.5 else math.pi)
                    leaf(d, nx_, ny_, ang + 0.45, rnd.uniform(55, 100), rnd.uniform(7, 11),
                         (100 + rnd.randint(-10, 20), 126, 88, rnd.randint(130, 185)))
        for bx, by in ((470, 330), (880, 860), (60, 640)):
            x, y = bx + N, by + N
            d.line([(x - 70, y + 45), (x - 15, y + 8), (x + 30, y - 6), (x + 80, y - 40)], fill=(120, 92, 70, 170), width=6)
            for k in range(7):
                flower(d, x + rnd.uniform(-70, 85), y + rnd.uniform(-50, 45), rnd.uniform(11, 17), (190, 92, 82, 190),
                       (222, 170, 80, 220), rot=rnd.random())
    bg.alpha_composite(wrap_draw(N, fn))
    finish_wall("wp_bamboo", bg.convert("RGB").resize((768, 768), Image.LANCZOS), 1.25)


def t_wp_floral():
    N = 1024
    bg = paper_bg(N, "#E6E5D2", 31).convert("RGBA")

    def fn(d, N):
        rnd = random.Random(9)
        for i in range(5):
            for j in range(5):
                x = N + i * N / 5 + (N / 10 if j % 2 else 0) + rnd.uniform(-30, 30)
                y = N + j * N / 5 + rnd.uniform(-30, 30)
                for k in range(5):
                    leaf(d, x, y, rnd.uniform(0, 6.28), rnd.uniform(48, 78), rnd.uniform(9, 14),
                         (128, 148, 106, 170))
                c = rnd.choice(((206, 118, 112), (224, 156, 130), (178, 120, 150), (214, 170, 96)))
                flower(d, x, y, rnd.uniform(26, 36), c + (225,), (236, 206, 120, 255), rot=rnd.random())
                for k in range(4):
                    a = rnd.uniform(0, 6.28)
                    px, py = x + math.cos(a) * rnd.uniform(55, 95), y + math.sin(a) * rnd.uniform(55, 95)
                    flower(d, px, py, rnd.uniform(8, 12), (246, 240, 228, 235), (214, 160, 70, 255), rot=a)
    bg.alpha_composite(wrap_draw(N, fn))
    finish_wall("wp_floral", bg.convert("RGB").resize((768, 768), Image.LANCZOS), 0.9)


def t_wp_stripe():
    N = 512
    bg = paper_bg(N, "#C9D4D8", 41, 0.025)
    d = ImageDraw.Draw(bg)
    for i in range(8):
        x = i * 64
        d.rectangle([x, 0, x + 26, N], fill=(188, 202, 209))
        d.rectangle([x + 34, 0, x + 36, N], fill=(190, 170, 120))
        d.rectangle([x + 54, 0, x + 55, N], fill=(233, 236, 232))
    a = np.asarray(bg, float) / 255 + (pnoise(N, N, 0.7, 42) - 0.5)[..., None] * 0.05
    finish_wall("wp_stripe", Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), 0.8, 0.7)


def t_wp_damask():
    N = 1024
    bg = paper_bg(N, "#EBDFC6", 51).convert("RGBA")

    def motif(d, x, y, s):
        col = (196, 170, 122, 125)
        for sg in (-1, 1):
            for k, (ang, L, W) in enumerate(((-1.35, 95, 20), (-0.6, 85, 17), (0.15, 66, 14), (1.0, 60, 13))):
                a = ang if sg > 0 else math.pi - ang
                leaf(d, x + sg * 6 * s, y + k * 6 * s, a, L * s, W * s, col)
        flower(d, x, y - 98 * s, 26 * s, col, (170, 140, 90, 140), petals=6)
        d.ellipse([x - 9 * s, y - 60 * s, x + 9 * s, y + 92 * s], fill=col)
        flower(d, x, y + 108 * s, 17 * s, col, (170, 140, 90, 140), petals=4)

    def fn(d, N):
        for i in range(2):
            for j in range(2):
                motif(d, N + i * N / 2 + N / 4, N + j * N / 2 + N / 4, 1.25)
                motif(d, N + i * N / 2, N + j * N / 2, 0.7)
    bg.alpha_composite(wrap_draw(N, fn))
    finish_wall("wp_damask", bg.convert("RGB").resize((768, 768), Image.LANCZOS), 0.85)


def star(d, x, y, r, col, rot=-math.pi / 2):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.42
        a = rot + math.pi * k / 5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=col)


def t_wp_stars():
    N = 1024
    bg = paper_bg(N, "#BCC8DA", 61, 0.03).convert("RGBA")

    def fn(d, N):
        rnd = random.Random(7)
        for i in range(70):
            x, y = N + rnd.uniform(0, N), N + rnd.uniform(0, N)
            if i < 16:
                star(d, x, y, rnd.uniform(13, 24), (226, 190, 110, 235), rnd.uniform(0, 6))
            else:
                r = rnd.uniform(2.5, 6)
                d.ellipse([x - r, y - r, x + r, y + r], fill=(250, 244, 222, 235))
        for k in range(2):
            x, y = N + 200 + 500 * k, N + 260 + 420 * k
            d.ellipse([x - 40, y - 40, x + 40, y + 40], fill=(240, 222, 160, 215))
            d.ellipse([x - 20, y - 52, x + 56, y + 24], fill=(188, 200, 218, 255))
    bg.alpha_composite(wrap_draw(N, fn))
    finish_wall("wp_stars", bg.convert("RGB").resize((768, 768), Image.LANCZOS), 1.3)


# ------------------------------------------------------------ 瓷砖
def t_tile(key, size_m, nx_, ny_, base, grout, rough, vary=0.025, gw=0.012):
    N = 512
    rnd = random.Random(sum(map(ord, key)))
    img = np.zeros((N, N, 3))
    h = np.zeros((N, N))
    y, x = np.mgrid[0:N, 0:N] / N
    u, v = x * nx_, y * ny_
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    tone = np.array([[rnd.uniform(-vary, vary) for _ in range(nx_)] for _ in range(ny_)])
    b = np.array(rgb(base)) / 255
    g = np.array(rgb(grout)) / 255
    du = np.minimum(u % 1, 1 - u % 1) * (size_m[0] / nx_)
    dv = np.minimum(v % 1, 1 - v % 1) * (size_m[1] / ny_)
    dist = np.minimum(du, dv)
    mask = dist < gw / 2
    veins = pnoise(N, N, 1.5, 71) - 0.5
    img = b[None, None, :] + (tone[iv % ny_, iu % nx_] + veins * 0.05)[..., None]
    img[mask] = g
    h = np.clip(dist / 0.008, 0, 1) + veins * 0.08
    save(key + "_c", img)
    save(key + "_n", normal_map(h, 2.2), 93)
    ro = np.where(mask, 0.95, rough + (pnoise(N, N, 1.0, 72) - 0.5) * 0.08)
    save(key + "_r", gray3(ro), 82)
    entry(key, size_m, rough_val=rough)


def t_brick_grey():
    """月洞门框的青灰砖：错缝顺砖，砖 0.24×0.06，灰缝 8 mm。"""
    N = 512
    size = (0.48, 0.48)
    y, x = np.mgrid[0:N, 0:N] / N
    rows = 8
    v = y * rows
    iv = np.floor(v).astype(int)
    u = x * 2 + 0.5 * (iv % 2)
    iu = np.floor(u).astype(int) % 2
    r = np.random.default_rng(5)
    tone = r.uniform(-0.05, 0.05, (rows, 2))
    du = np.minimum(u % 1, 1 - u % 1) * (size[0] / 2)
    dv = np.minimum(v % 1, 1 - v % 1) * (size[1] / rows)
    dist = np.minimum(du, dv)
    mask = dist < 0.004
    grain = pnoise(N, N, 0.9, 81) - 0.5
    b = np.array(rgb("#7F8488")) / 255
    img = b[None, None, :] + (tone[iv % rows, iu] + grain * 0.12)[..., None]
    img[mask] = np.array(rgb("#C9C5BC")) / 255
    h = np.clip(dist / 0.006, 0, 1) * 0.8 + grain * 0.35
    save("brick_grey_c", img)
    save("brick_grey_n", normal_map(h, 2.4), 93)
    ro = np.where(mask, 0.95, 0.82 + grain * 0.1)
    save("brick_grey_r", gray3(ro), 82)
    entry("brick_grey", list(size), rough_val=0.85)


# ------------------------------------------------------------ 地毯
def pile(N, M, seed):
    return pnoise(N, M, 0.35, seed)


def rug_finish(key, img, size_m, seed):
    a = np.asarray(img.convert("RGB"), float) / 255
    h = pnoise(img.width, img.height, 0.35, seed)
    a = a * (0.86 + h * 0.28)[..., None]
    save(key + "_c", a, 86)
    save(key + "_n", normal_map(h, 1.8), 90)
    entry(key, size_m, rough=False, rough_val=0.98)


def cloud(d, x, y, s, col, w):
    for (dx, dy, r) in ((0, 0, 30), (-32, 8, 20), (32, 8, 20)):
        d.arc([x + (dx - r) * s, y + (dy - r) * s, x + (dx + r) * s, y + (dy + r) * s], 160, 380, fill=col, width=w)
    d.line([(x - 52 * s, y + 14 * s), (x + 52 * s, y + 14 * s)], fill=col, width=w)


def t_rug(key, W, H, size_m, field, border, accent, light, kind, seed):
    img = Image.new("RGB", (W, H), rgb(border))
    d = ImageDraw.Draw(img)
    m = int(min(W, H) * 0.035)
    d.rectangle([m, m, W - m, H - m], outline=rgb(light), width=max(3, m // 4))
    b = int(min(W, H) * 0.14)
    d.rectangle([b, b, W - b, H - b], fill=rgb(field))
    d.rectangle([b, b, W - b, H - b], outline=rgb(accent), width=max(4, m // 3))
    d.rectangle([b + m, b + m, W - b - m, H - b - m], outline=rgb(light), width=max(2, m // 6))
    rnd = random.Random(seed)
    mid = (m + b) // 2
    step = int(min(W, H) * 0.11)
    pts = [(x, mid) for x in range(b, W - b + 1, step)] + [(x, H - mid) for x in range(b, W - b + 1, step)] + \
          [(mid, y) for y in range(b, H - b + 1, step)] + [(W - mid, y) for y in range(b, H - b + 1, step)]
    for k, (x, y) in enumerate(pts):
        if kind == "cloud":
            cloud(d, x, y, min(W, H) / 1400, rgb(light), max(3, W // 250))
        elif kind == "star":
            star(d, x, y, min(W, H) * 0.028, rgb(light if k % 2 else accent))
        else:
            flower(d, x, y, min(W, H) * 0.028, rgb(accent if k % 2 else light), rgb(field), petals=6)
    cx, cy = W / 2, H / 2
    R = min(W, H) * 0.22
    for k, (rr, col) in enumerate(((1.0, accent), (0.86, light), (0.72, border), (0.55, field))):
        pp = []
        for i in range(96):
            a = 2 * math.pi * i / 96
            r = R * rr * (1 + 0.12 * math.cos(8 * a))
            pp.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pp, fill=rgb(col))
    if kind == "cloud":
        for a in range(4):
            cloud(d, cx + math.cos(a * math.pi / 2) * R * 0.28, cy + math.sin(a * math.pi / 2) * R * 0.28,
                  R / 190, rgb(light), max(3, W // 220))
    elif kind == "star":
        star(d, cx, cy, R * 0.45, rgb(light))
    else:
        flower(d, cx, cy, R * 0.45, rgb(accent), rgb(light), petals=8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * (W / 2 - b - R * 0.45), cy + sy * (H / 2 - b - R * 0.45)
            for k in range(6):
                leaf(d, x, y, k * math.pi / 3, R * 0.34, R * 0.075, rgb(accent))
            flower(d, x, y, R * 0.14, rgb(light), rgb(border))
    for i in range(int(W * H / 9000)):
        x, y = rnd.uniform(b + m, W - b - m), rnd.uniform(b + m, H - b - m)
        if (x - cx) ** 2 + (y - cy) ** 2 > (R * 1.25) ** 2:
            r = min(W, H) * 0.006
            d.ellipse([x - r, y - r, x + r, y + r], fill=rgb(light if i % 3 else accent))
    rug_finish(key, img, size_m, seed)


def t_runner():
    W, H = 1024, 384
    img = Image.new("RGB", (W, H), rgb("#7A3B36"))
    d = ImageDraw.Draw(img)
    for yy, col, wd in ((12, "#E3CFA3", 8), (40, "#2F4858", 30), (68, "#E3CFA3", 5)):
        d.line([(0, yy), (W, yy)], fill=rgb(col), width=wd)
        d.line([(0, H - yy), (W, H - yy)], fill=rgb(col), width=wd)
    for i in range(16):
        flower(d, i * 64 + 32, 40, 11, rgb("#D9A65A"), rgb("#2F4858"))
        flower(d, i * 64 + 32, H - 40, 11, rgb("#D9A65A"), rgb("#2F4858"))
    for i in range(4):
        x = i * 256 + 128
        d.polygon([(x - 100, H / 2), (x, H / 2 - 88), (x + 100, H / 2), (x, H / 2 + 88)], fill=rgb("#2F4858"),
                  outline=rgb("#E3CFA3"))
        flower(d, x, H / 2, 46, rgb("#D9A65A"), rgb("#7A3B36"), petals=8)
        for sg in (-1, 1):
            flower(d, x + 128, H / 2 + sg * 62, 16, rgb("#E3CFA3"), rgb("#7A3B36"))
            leaf(d, x + 128, H / 2, sg * math.pi / 2, 50, 10, rgb("#6E8B6A"))
    rug_finish("runner", img, [1.6, 0.9], 81)


# ------------------------------------------------------------ 画和字
def xuan(W, H, seed, base="#F4EEDC"):
    a = np.array(rgb(base)) / 255 + ((pnoise(W, H, 1.2, seed) - 0.5) * 0.06 +
                                     (pnoise(W, H, 0.8, seed + 1, stretch=8) - 0.5) * 0.04)[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).convert("RGBA")


def art(key, img):
    save(key + "_c", img, 88)
    entry(key, [1, 1], normal=False, rough=False, rough_val=0.85)


def mountains(d, W, H, y0, amp, col, seed, rough=1.0):
    r = random.Random(seed)
    pts = [(0, H)]
    ph = [r.uniform(0, 6.28) for _ in range(5)]
    for i in range(101):
        x = i / 100
        y = sum(math.sin(x * f * 6.28 + p) / (k + 1) ** 0.9 for k, (f, p) in enumerate(zip((0.8, 1.7, 3.3, 6.1, 11), ph)))
        pts.append((x * W, y0 - amp * y * rough * 0.5))
    pts.append((W, H))
    d.polygon(pts, fill=col)


def t_shanshui():
    W, H = 768, 1536
    img = xuan(W, H, 91, "#EFE7CF")
    for k, (y0, amp, a, sd) in enumerate(((560, 250, 70, 1), (760, 210, 110, 2), (960, 150, 165, 3))):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        mountains(d, W, H, y0, amp, (52, 66, 72, a), sd)
        fade = Image.linear_gradient("L").resize((W, 330))
        al = lay.split()[3]
        m = Image.new("L", (W, H), 255)
        m.paste(fade.point(lambda v: 255 - v), (0, int(y0 + 10)))
        m.paste(0, (0, int(y0 + 340), W, H))
        lay.putalpha(Image.fromarray((np.asarray(al, float) * np.asarray(m, float) / 255).astype(np.uint8)))
        img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.2)))
    d = ImageDraw.Draw(img)
    r = random.Random(5)
    for i in range(28):                       # 松树
        x = r.uniform(30, 300) if i < 16 else r.uniform(520, 730)
        y = r.uniform(1040, 1180)
        d.line([(x, y), (x + r.uniform(-6, 6), y - 70)], fill=(56, 46, 36, 230), width=5)
        for k in range(5):
            yy = y - 20 - k * 14
            d.polygon([(x - 34 + k * 5, yy), (x, yy - 16), (x + 34 - k * 5, yy)], fill=(58, 92, 70, 200))
    d.polygon([(400, 1120), (452, 1082), (504, 1120)], fill=(70, 60, 56, 240))        # 小亭
    for x in (418, 448, 484):
        d.line([(x, 1120), (x, 1162)], fill=(140, 62, 44, 240), width=6)
    d.rectangle([404, 1160, 498, 1170], fill=(100, 84, 70, 230))
    for i in range(60):                       # 水纹
        x, y = r.uniform(40, 700), r.uniform(1210, 1400)
        d.line([(x, y), (x + r.uniform(20, 70), y)], fill=(90, 110, 120, 90), width=2)
    d.polygon([(250, 1290), (360, 1290), (338, 1312), (272, 1312)], fill=(66, 54, 44, 235))   # 小舟
    d.line([(305, 1290), (305, 1240)], fill=(66, 54, 44, 235), width=4)
    d.ellipse([566, 170, 640, 244], fill=(196, 88, 62, 215))
    f = ImageFont.truetype(XING, 62)
    for i, ch in enumerate("山静松声远"):
        d.text((92, 130 + i * 72), ch, font=f, fill=(34, 30, 28, 235))
    d.rectangle([96, 505, 140, 549], fill=(168, 52, 40, 230))
    art("shanshui", img)


def t_fu():
    N = 1024
    img = xuan(N, N, 101, "#C9372C")           # 红纸
    d = ImageDraw.Draw(img)
    gold = (222, 180, 96, 120)
    m = 80
    d.rectangle([m, m, N - m, N - m], outline=gold, width=6)
    for a, b in (((m, N / 2), (N - m, N / 2)), ((N / 2, m), (N / 2, N - m)), ((m, m), (N - m, N - m)),
                 ((N - m, m), (m, N - m))):
        for k in range(24):
            t0, t1 = k / 24, (k + 0.55) / 24
            d.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                    (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)], fill=gold, width=3)
    f = ImageFont.truetype(KAI, 780)
    ink = Image.new("L", (N, N), 0)
    di = ImageDraw.Draw(ink)
    bb = di.textbbox((0, 0), "福", font=f)
    di.text((N / 2 - (bb[0] + bb[2]) / 2, N / 2 - (bb[1] + bb[3]) / 2), "福", font=f, fill=255, stroke_width=8,
            stroke_fill=255)
    # 只写了一半：左边偏旁和右上写好了，右下的"田"还没写
    di.polygon([(490, 575), (N, 575), (N, N), (470, N)], fill=0)
    tex = pnoise(N, N, 0.9, 102)
    al = np.asarray(ink, float) / 255 * np.clip(0.78 + tex * 0.45, 0, 1)
    blk = Image.new("RGBA", (N, N), (22, 18, 16, 255))
    blk.putalpha(Image.fromarray((np.clip(al, 0, 1) * 255).astype(np.uint8)))
    img.alpha_composite(blk)
    art("fu", img)


def t_xiangqi():
    W, H = 900, 1000
    a = np.array(rgb("#C99B5C")) / 255 + ((pnoise(W, H, 1.3, 111, stretch=0.07) - 0.5) * 0.28)[..., None]
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    ink = (60, 36, 20)
    x0, y0, s = 50, 50, 100
    d.rectangle([x0 - 16, y0 - 16, x0 + 800 + 16, y0 + 900 + 16], outline=ink, width=7)
    for r in range(10):
        d.line([(x0, y0 + r * s), (x0 + 800, y0 + r * s)], fill=ink, width=3)
    for c in range(9):
        x = x0 + c * s
        if c in (0, 8):
            d.line([(x, y0), (x, y0 + 900)], fill=ink, width=3)
        else:
            d.line([(x, y0), (x, y0 + 400)], fill=ink, width=3)
            d.line([(x, y0 + 500), (x, y0 + 900)], fill=ink, width=3)
    for yy in (0, 700):
        d.line([(x0 + 300, y0 + yy), (x0 + 500, y0 + yy + 200)], fill=ink, width=3)
        d.line([(x0 + 500, y0 + yy), (x0 + 300, y0 + yy + 200)], fill=ink, width=3)
    f = ImageFont.truetype(XING, 72)
    d.text((x0 + 90, y0 + 408), "楚  河", font=f, fill=ink)
    d.text((x0 + 490, y0 + 408), "汉  界", font=f, fill=ink)
    art("xiangqi_board", img)


PIECES = "车马相仕帅炮兵卒车马象士将炮"


def t_couplet():
    """一副对联（两条并排在一张图里）。"""
    W, H = 256, 768
    img = xuan(W, H, 171, "#F1E8D2")
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(XING, 84)
    for col, text in enumerate(("茶香入座春风暖", "墨韵盈窗岁月长")):
        x0 = col * W // 2
        d.rectangle([x0 + 6, 6, x0 + W // 2 - 6, H - 6], outline=(150, 120, 80, 255), width=3)
        for i, ch in enumerate(text):
            d.text((x0 + 22, 22 + i * 100), ch, font=f, fill=(28, 24, 22, 255))
    art("couplet", img)


def t_pieces():
    C = 128
    img = Image.new("RGB", (C * 7, C * 2), rgb("#D9B27A"))
    f = ImageFont.truetype(KAI, 78)
    for i, ch in enumerate(PIECES):
        cx, cy = (i % 7) * C + C / 2, (i // 7) * C + C / 2
        cell = xuan(C, C, 120 + i, "#E4C28C")
        img.paste(cell.convert("RGB"), (int(cx - C / 2), int(cy - C / 2)))
        d = ImageDraw.Draw(img)
        col = (170, 40, 30) if i < 7 else (30, 70, 50)
        d.ellipse([cx - 54, cy - 54, cx + 54, cy + 54], outline=col, width=5)
        bb = d.textbbox((0, 0), ch, font=f)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), ch, font=f, fill=col, stroke_width=1, stroke_fill=col)
    art("xiangqi_pieces", img)


def t_newspaper():
    W, H = 768, 1024
    img = xuan(W, H, 131, "#E6E1D3")
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(KAI, 92)
    d.text((210, 30), "花园晚报", font=f, fill=(28, 26, 24, 255))
    d.line([(30, 145), (W - 30, 145)], fill=(30, 28, 26, 255), width=5)
    f2 = ImageFont.truetype(KAI, 44)
    d.text((40, 162), "后院玫瑰开了  兔子又添三只", font=f2, fill=(40, 36, 32, 255))
    d.rectangle([40, 240, 400, 490], fill=(160, 168, 150, 255))
    mountains(d, 360, 250, 180, 80, (110, 124, 100, 255), 3) if False else None
    d.ellipse([90, 290, 200, 400], fill=(196, 150, 120, 255))
    d.polygon([(200, 480), (300, 330), (395, 480)], fill=(112, 130, 104, 255))
    r = random.Random(2)
    for col in range(3):
        x = 40 + col * 236
        y = 510 if col < 2 else 240
        while y < H - 40:
            d.line([(x, y), (x + r.uniform(150, 210), y)], fill=(70, 66, 60, 190), width=6)
            y += 19
    art("newspaper", img)


def paint_scene(d, W, H, kind, seed):
    r = random.Random(seed)
    sky = {"a": (150, 190, 224), "b": (240, 205, 160), "c": (176, 204, 214)}[r.choice("abc")]
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(sky[i] * (1 - t) + (250, 240, 220)[i] * t) for i in range(3)))
    if kind == "山水":
        mountains(d, W, H, H * 0.55, H * 0.3, (126, 150, 168), seed)
        mountains(d, W, H, H * 0.68, H * 0.2, (108, 142, 96), seed + 1)
        d.ellipse([W * 0.68, H * 0.1, W * 0.82, H * 0.24], fill=(246, 204, 92))
        d.rectangle([0, H * 0.8, W, H], fill=(94, 144, 172))
    elif kind == "城堡":
        d.rectangle([0, H * 0.72, W, H], fill=(128, 168, 92))
        d.rectangle([W * 0.3, H * 0.42, W * 0.7, H * 0.76], fill=(218, 208, 190))
        for x in (0.24, 0.66):
            d.rectangle([W * x, H * 0.3, W * (x + 0.11), H * 0.76], fill=(206, 196, 178))
            d.polygon([(W * (x - 0.02), H * 0.3), (W * (x + 0.055), H * 0.12), (W * (x + 0.13), H * 0.3)], fill=(84, 110, 150))
        d.pieslice([W * 0.45, H * 0.58, W * 0.55, H * 0.72], 180, 360, fill=(100, 70, 50))
        d.rectangle([W * 0.45, H * 0.65, W * 0.55, H * 0.76], fill=(100, 70, 50))
    elif kind == "花园":
        d.rectangle([0, H * 0.55, W, H], fill=(134, 170, 98))
        d.polygon([(W * 0.42, H), (W * 0.58, H), (W * 0.52, H * 0.55), (W * 0.48, H * 0.55)], fill=(226, 210, 176))
        for i in range(140):
            x, y = r.uniform(0, W), r.uniform(H * 0.6, H)
            if abs(x - W / 2) > W * 0.09:
                flower(d, x, y, r.uniform(3, 8), r.choice(((206, 70, 70), (232, 150, 176), (240, 204, 80), (150, 110, 190))),
                       (250, 236, 180))
        for x in (0.16, 0.84):
            d.rectangle([W * x - 4, H * 0.36, W * x + 4, H * 0.6], fill=(120, 84, 56))
            d.ellipse([W * x - 34, H * 0.18, W * x + 34, H * 0.44], fill=(92, 132, 80))
    elif kind == "兔子":
        d.rectangle([0, H * 0.66, W, H], fill=(150, 182, 104))
        for (x, y, s) in ((0.38, 0.66, 1.0), (0.66, 0.74, 0.7)):
            cx, cy, u = W * x, H * y, s * W * 0.14
            for sg in (-1, 1):
                d.ellipse([cx + sg * u * 0.3 - u * 0.17, cy - u * 2.0, cx + sg * u * 0.3 + u * 0.17, cy - u * 0.7], fill=(238, 232, 222))
                d.ellipse([cx + sg * u * 0.3 - u * 0.08, cy - u * 1.85, cx + sg * u * 0.3 + u * 0.08, cy - u * 0.95], fill=(228, 160, 164))
            d.ellipse([cx - u, cy - u * 0.1, cx + u, cy + u * 1.3], fill=(236, 230, 220))
            d.ellipse([cx - u * 0.6, cy - u * 0.95, cx + u * 0.6, cy + u * 0.2], fill=(240, 234, 224))
            for sg in (-1, 1):
                d.ellipse([cx + sg * u * 0.24 - 4, cy - u * 0.45 - 4, cx + sg * u * 0.24 + 4, cy - u * 0.45 + 4], fill=(40, 30, 26))
        for i in range(16):
            flower(d, r.uniform(0, W), r.uniform(H * 0.8, H), 6, (240, 204, 80), (250, 250, 230))
    elif kind == "天鹅":
        d.rectangle([0, H * 0.55, W, H], fill=(108, 156, 180))
        for i in range(40):
            x, y = r.uniform(0, W), r.uniform(H * 0.6, H)
            d.line([(x, y), (x + r.uniform(14, 40), y)], fill=(170, 204, 214), width=2)
        cx, cy, u = W * 0.48, H * 0.64, W * 0.2
        d.ellipse([cx - u, cy - u * 0.35, cx + u, cy + u * 0.45], fill=(248, 246, 240))
        d.arc([cx + u * 0.35, cy - u * 1.25, cx + u * 1.15, cy + u * 0.15], 120, 330, fill=(248, 246, 240), width=int(u * 0.2))
        d.ellipse([cx + u * 0.9, cy - u * 1.15, cx + u * 1.22, cy - u * 0.9], fill=(248, 246, 240))
        d.polygon([(cx + u * 1.18, cy - u * 1.06), (cx + u * 1.45, cy - u * 0.96), (cx + u * 1.16, cy - u * 0.92)], fill=(222, 120, 50))
        d.polygon([(cx - u * 0.9, cy - u * 0.1), (cx - u * 0.3, cy - u * 0.75), (cx + u * 0.3, cy - u * 0.1)], fill=(236, 234, 228))
    elif kind == "兰花":
        d.rectangle([0, 0, W, H], fill=(240, 234, 214))
        for i in range(9):
            leaf(d, W * 0.45, H * 0.92, -math.pi / 2 + r.uniform(-0.9, 0.9), r.uniform(H * 0.35, H * 0.68), W * 0.028, (80, 112, 74))
        d.line([(W * 0.46, H * 0.9), (W * 0.52, H * 0.45), (W * 0.64, H * 0.24), (W * 0.78, H * 0.2)], fill=(96, 118, 72), width=4)
        for (x, y) in ((0.52, 0.42), (0.6, 0.28), (0.72, 0.19), (0.82, 0.23)):
            flower(d, W * x, H * y, W * 0.07, (178, 116, 176), (236, 200, 90), petals=5, rot=r.random())
        d.polygon([(W * 0.34, H * 0.86), (W * 0.62, H * 0.86), (W * 0.57, H), (W * 0.39, H)], fill=(96, 128, 150))
    elif kind == "帆船":
        d.rectangle([0, H * 0.66, W, H], fill=(72, 130, 168))
        d.polygon([(W * 0.28, H * 0.68), (W * 0.74, H * 0.68), (W * 0.66, H * 0.78), (W * 0.36, H * 0.78)], fill=(128, 82, 54))
        d.line([(W * 0.5, H * 0.68), (W * 0.5, H * 0.18)], fill=(96, 66, 46), width=5)
        d.polygon([(W * 0.52, H * 0.2), (W * 0.52, H * 0.64), (W * 0.74, H * 0.64)], fill=(248, 244, 232))
        d.polygon([(W * 0.48, H * 0.28), (W * 0.48, H * 0.64), (W * 0.3, H * 0.64)], fill=(232, 130, 100))
        for i in range(30):
            x, y = r.uniform(0, W), r.uniform(H * 0.8, H)
            d.arc([x, y, x + 30, y + 12], 180, 360, fill=(190, 216, 224), width=2)
    elif kind == "孩子画":
        d.rectangle([0, 0, W, H], fill=(252, 250, 244))
        def crayon(pts, col, w=7):
            for i in range(len(pts) - 1):
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                for k in range(3):
                    d.line([(x0 + r.uniform(-4, 4), y0 + r.uniform(-4, 4)), (x1 + r.uniform(-4, 4), y1 + r.uniform(-4, 4))],
                           fill=col, width=w - 3)
        crayon([(W * .2, H * .8), (W * .2, H * .5), (W * .52, H * .5), (W * .52, H * .8), (W * .2, H * .8)], (226, 70, 60))
        crayon([(W * .17, H * .5), (W * .36, H * .28), (W * .55, H * .5)], (60, 90, 200), 9)
        crayon([(W * .32, H * .8), (W * .32, H * .66), (W * .41, H * .66), (W * .41, H * .8)], (130, 84, 50))
        for k in range(12):
            a = k * math.pi / 6
            crayon([(W * .8 + 30 * math.cos(a), H * .18 + 30 * math.sin(a)), (W * .8 + 52 * math.cos(a), H * .18 + 52 * math.sin(a))], (240, 170, 30))
        d.ellipse([W * .8 - 28, H * .18 - 28, W * .8 + 28, H * .18 + 28], fill=(246, 206, 60))
        for x in (0.66, 0.8):
            y = 0.62
            d.ellipse([W * x - 18, H * y - 36, W * x + 18, H * y], outline=(50, 50, 60), width=4)
            crayon([(W * x, H * y), (W * x, H * .76), (W * x - 16, H * .86)], (50, 50, 60), 7)
            crayon([(W * x, H * .76), (W * x + 16, H * .86)], (50, 50, 60), 7)
            crayon([(W * x - 22, H * .7), (W * x + 22, H * .7)], (50, 50, 60), 7)
        crayon([(0, H * .88), (W * .3, H * .86), (W * .65, H * .9), (W, H * .87)], (70, 160, 70), 10)
    elif kind == "毛线球":
        d.rectangle([0, 0, W, H], fill=(244, 232, 214))
        for (cx, cy, rr, col) in ((0.4, 0.55, 0.22, (196, 92, 84)), (0.66, 0.64, 0.16, (92, 126, 150)), (0.55, 0.36, 0.13, (214, 164, 80))):
            x, y, R = W * cx, H * cy, W * rr
            d.ellipse([x - R, y - R, x + R, y + R], fill=col)
            for k in range(22):
                a0 = r.uniform(0, 360)
                q = R * r.uniform(0.2, 0.95)
                d.arc([x - R, y - q, x + R, y + q], a0, a0 + 150, fill=tuple(min(255, c + 42) for c in col), width=3)
        d.line([(W * .1, H * .9), (W * .3, H * .78), (W * .45, H * .86), (W * .62, H * .8)], fill=(196, 92, 84), width=4)
        d.line([(W * .48, H * .2), (W * .82, H * .72)], fill=(150, 112, 70), width=7)
        d.line([(W * .8, H * .24), (W * .5, H * .74)], fill=(150, 112, 70), width=7)
    elif kind == "亭子":
        mountains(d, W, H, H * 0.62, H * 0.22, (140, 164, 170), seed)
        d.rectangle([0, H * 0.72, W, H], fill=(124, 162, 100))
        d.polygon([(W * .2, H * .44), (W * .34, H * .34), (W * .5, H * .2), (W * .66, H * .34), (W * .8, H * .44)], fill=(76, 104, 110))
        for x in (0.3, 0.44, 0.56, 0.7):
            d.rectangle([W * x - 6, H * .44, W * x + 6, H * .74], fill=(170, 62, 46))
        d.rectangle([W * .25, H * .74, W * .75, H * .8], fill=(214, 204, 184))
        d.ellipse([W * .47, H * .15, W * .53, H * .22], fill=(222, 180, 80))


KINDS = ["山水", "城堡", "花园", "兔子", "天鹅", "兰花", "帆船", "孩子画", "毛线球", "亭子", "山水", "城堡", "孩子画", "花园", "兔子", "帆船"]


def t_gallery():
    C = 256
    atlas = Image.new("RGB", (C * 4, C * 4), (255, 255, 255))
    for i, k in enumerate(KINDS):
        cell = Image.new("RGB", (384, 384))
        paint_scene(ImageDraw.Draw(cell), 384, 384, k, 200 + i * 7)
        a = np.asarray(cell, float) / 255
        a = a * (0.92 + pnoise(384, 384, 0.7, 300 + i) * 0.16)[..., None]
        atlas.paste(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((C, C), Image.LANCZOS),
                    ((i % 4) * C, (i // 4) * C))
    art("gallery", atlas)


PLAQUES = ["兔子", "天鹅", "兰花", "毛线球", "亭子", "帆船"]


def t_plaques():
    C = 384
    atlas = Image.new("RGB", (C * 3, C * 2), (255, 255, 255))
    for i, k in enumerate(PLAQUES):
        cell = Image.new("RGB", (C, C))
        paint_scene(ImageDraw.Draw(cell), C, C, k, 40 + i)
        d = ImageDraw.Draw(cell)
        m = Image.new("L", (C, C), 0)
        ImageDraw.Draw(m).ellipse([14, 14, C - 14, C - 14], fill=255)
        base = xuan(C, C, 140 + i, "#8A5A34").convert("RGB")
        base.paste(cell, (0, 0), m)
        d = ImageDraw.Draw(base)
        d.ellipse([14, 14, C - 14, C - 14], outline=(216, 178, 96), width=12)
        d.ellipse([32, 32, C - 32, C - 32], outline=(244, 228, 190), width=3)
        atlas.paste(base, ((i % 3) * C, (i // 3) * C))
    art("plaques", atlas)


def t_plaque_case():
    C = 384
    cell = Image.new("RGB", (C, C), (196, 214, 226))
    d = ImageDraw.Draw(cell)
    d.rectangle([0, C * 0.73, C, C], fill=(188, 154, 110))
    ink = (84, 52, 34)
    d.rounded_rectangle([C * .40, C * .21, C * .60, C * .37], radius=20, outline=ink, width=15)
    d.rounded_rectangle([C * .19, C * .32, C * .81, C * .76], radius=28, fill=(170, 90, 56), outline=ink, width=8)
    for x in (.34, .66):
        d.rectangle([C * x - 12, C * .32, C * x + 12, C * .76], fill=(216, 172, 94), outline=ink, width=3)
        d.rectangle([C * x - 15, C * .44, C * x + 15, C * .50], fill=(232, 200, 120), outline=ink, width=3)
    for cx, cy in ((.22, .35), (.78, .35), (.22, .73), (.78, .73)):
        d.ellipse([C * cx - 9, C * cy - 9, C * cx + 9, C * cy + 9], fill=(226, 190, 110), outline=ink, width=2)
    d.ellipse([C * .43, C * .55, C * .57, C * .69], fill=(92, 138, 160), outline=(244, 232, 205), width=4)
    base = xuan(C, C, 147, "#8A5A34").convert("RGB")
    m = Image.new("L", (C, C), 0)
    ImageDraw.Draw(m).ellipse([14, 14, C - 14, C - 14], fill=255)
    base.paste(cell, (0, 0), m)
    d = ImageDraw.Draw(base)
    d.ellipse([14, 14, C - 14, C - 14], outline=(216, 178, 96), width=12)
    d.ellipse([32, 32, C - 32, C - 32], outline=(244, 228, 190), width=3)
    art("plaque_case", base)


def t_starmap():
    N = 1024
    img = Image.new("RGB", (N, N), rgb("#1D2B4F"))
    d = ImageDraw.Draw(img)
    r = random.Random(12)
    c = N / 2
    for rr in (470, 360, 250, 140):
        d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(196, 168, 104), width=3 if rr < 470 else 8)
    for k in range(12):
        a = k * math.pi / 6
        d.line([(c, c), (c + 470 * math.cos(a), c + 470 * math.sin(a))], fill=(84, 100, 140), width=2)
    for i in range(520):
        a, q = r.uniform(0, 6.28), 465 * math.sqrt(r.random())
        x, y, s = c + q * math.cos(a), c + q * math.sin(a), r.uniform(1, 3.2)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(240, 236, 214))
    for g in range(9):
        a, q = g * 0.7 + 0.3, r.uniform(120, 390)
        x, y = c + q * math.cos(a), c + q * math.sin(a)
        pts = [(x, y)]
        for k in range(r.randint(3, 6)):
            x += r.uniform(-60, 70)
            y += r.uniform(-60, 60)
            pts.append((x, y))
        d.line(pts, fill=(160, 190, 230), width=3)
        for p in pts:
            star(d, p[0], p[1], 11, (250, 220, 130))
    f = ImageFont.truetype(KAI, 54)
    d.text((c - 108, 20), "今晚星图", font=f, fill=(232, 206, 140))
    art("starmap", img)


def t_cards():
    W, H = 512, 384
    img = xuan(W, H, 151, "#FBF5E6")
    d = ImageDraw.Draw(img)
    d.rectangle([18, 18, W - 18, H - 18], outline=(198, 162, 90, 255), width=5)
    f = ImageFont.truetype(XING, 96)
    d.text((110, 70), "欢迎你", font=f, fill=(70, 60, 110, 255))
    f2 = ImageFont.truetype(KAI, 36)
    d.text((88, 210), "热水在壶里，晚安。", font=f2, fill=(60, 52, 44, 255))
    for i, x in enumerate((90, 200, 310, 420)):
        flower(d, x, 310, 22, (214, 128, 130, 255) if i % 2 else (232, 176, 90, 255), (250, 232, 150, 255))
    art("welcome", img)
    # 书签页、摊开的书页
    W, H = 768, 512
    img = xuan(W, H, 161, "#F5F0E0")
    d = ImageDraw.Draw(img)
    r = random.Random(3)
    d.line([(W / 2, 0), (W / 2, H)], fill=(150, 130, 100, 160), width=8)
    for side in (0, 1):
        y = 40
        while y < H - 40:
            x = 44 + side * W / 2
            d.line([(x, y), (x + r.uniform(230, 300), y)], fill=(70, 62, 54, 170), width=5)
            y += 24
    d.rectangle([470, 280, 700, 440], fill=(200, 214, 196, 255))
    flower(d, 585, 360, 52, (206, 96, 92, 255), (240, 204, 90, 255))
    art("bookpage", img)


# ------------------------------------------------------------ 库里贴图缩小
def t_bamboo_win():
    """花窗后面那层：透着光的纸，上面三层竹影（远的虚、近的实）。"""
    W, H = 768, 704
    y = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array(rgb("#F2F4E6")) / 255, np.array(rgb("#D3E2C4")) / 255
    a = top * (1 - y) + bot * y + ((pnoise(W, H, 1.3, 201) - 0.5) * 0.05)[..., None]
    img = Image.fromarray((np.clip(np.broadcast_to(a, (H, W, 3)), 0, 1) * 255).astype(np.uint8)).convert("RGBA")
    r = random.Random(202)
    for col, blur, nstem, wid, nleaf, L in (((168, 190, 148, 255), 9, 5, 16, 60, 96), ((124, 152, 104, 255), 3.5, 3, 12, 46, 104),
                                            ((86, 116, 72, 255), 1.0, 2, 10, 30, 112)):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for _ in range(nstem):
            x = r.uniform(60, W - 60)
            lean = r.uniform(-50, 50)
            d.line([(x, H), (x + lean, 0)], fill=col, width=wid)
            for k in range(1, 6):
                yy = H - k * H / 5.5 + r.uniform(-20, 20)
                xx = x + lean * (H - yy) / H
                d.line([(xx - wid * 0.8, yy), (xx + wid * 0.8, yy)], fill=col, width=4)
        for _ in range(nleaf):
            cx, cy = r.uniform(30, W - 30), r.uniform(20, H * 0.8)
            base = r.choice((0.6, 1.0, 2.1, 2.5))
            for _k in range(r.randrange(2, 4)):
                leaf(d, cx, cy, base + r.uniform(-0.45, 0.45), L * r.uniform(0.6, 1.0), L * 0.085, col)
        img = Image.alpha_composite(img, lay.filter(ImageFilter.GaussianBlur(blur)))
    art("bamboo_win", img)


def shrink(key, tex, size, size_m=None):
    d = os.path.join(LIBTEX, tex)
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    mp = meta["maps"]
    means = None
    for k, suf in (("color", "_c"), ("normal_gl", "_n"), ("rough", "_r")):
        if k not in mp:
            continue
        im = Image.open(os.path.join(d, mp[k])).convert("RGB").resize((size, size), Image.LANCZOS)
        save(key + suf, im, 88 if k != "normal_gl" else 93)
        if k == "color":
            g = np.asarray(im, float) / 255
            means = float(np.mean(np.vectorize(lin)(g[::4, ::4])))
    entry(key, size_m or meta["size_m"], mean=means, normal="normal_gl" in mp, rough="rough" in mp)
    return meta


def main():
    for fn in (t_plaster, t_linen, t_knit, t_paintwood, t_rattan, t_paper, t_wp_bamboo, t_wp_floral, t_wp_stripe,
               t_wp_damask, t_wp_stars):
        fn()
    t_tile("tile_wall", [0.6, 0.6], 3, 2, "#EFE7D9", "#C3B8A6", 0.18, 0.018, 0.006)
    t_tile("tile_low", [0.6, 0.6], 6, 6, "#C9B9A0", "#E8E0D2", 0.22, 0.045, 0.005)
    t_tile("tile_floor", [0.9, 0.9], 3, 3, "#D6C9B6", "#A99C8A", 0.72, 0.035, 0.006)
    t_brick_grey()
    t_rug("rug_gp1", 1024, 1024, [1, 1], "#E8DDC3", "#24405C", "#A8473A", "#D9B76E", "cloud", 1)
    t_rug("rug_gp2", 1024, 1024, [1, 1], "#B9645C", "#4F6B52", "#E2A35F", "#F1E3C6", "flower", 2)
    t_rug("rug_guest", 768, 768, [1, 1], "#D9DEDC", "#54707F", "#A9905C", "#F3EFE4", "flower", 3)
    t_rug("rug_rear", 1024, 768, [1, 1], "#2F4272", "#1E2A4C", "#7A93C8", "#EBD18A", "star", 4)
    t_runner()
    for fn in (t_shanshui, t_fu, t_couplet, t_xiangqi, t_pieces, t_newspaper, t_gallery, t_plaques, t_plaque_case, t_starmap, t_cards, t_bamboo_win):
        fn()
    credits = []
    for key, tex, size in (("walnut", "smoked_walnut_veneer", 768), ("oak", "oak_veneer_01", 768),
                           ("marble", "Marble012", 768), ("leather", "brown_leather", 512)):
        meta = shrink(key, tex, size)
        credits.append(dict(name=key + "_*.jpg", author=meta.get("authors") or meta.get("source"), license=meta.get("license"),
                            url=meta.get("url"), used="F2RB 家具和台面（由 assets/textures/%s 缩小）" % tex))
    credits.insert(0, dict(name="其余全部 *.jpg", author="本项目自己用程序画的（blender/modules/F2RB_tex.py）", license="本项目自有",
                           url="", used="F2RB 墙纸、地毯、布纹、纸纹、瓷砖、画、门牌"))
    json.dump(TABLE, open(os.path.join(OUT, "贴图表.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(credits, open(os.path.join(OUT, "来源.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.endswith(".jpg"))
    print("贴图 %d 组，共 %.2f MB" % (len(TABLE), tot / 1e6))


main()

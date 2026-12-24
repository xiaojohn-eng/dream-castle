# -*- coding: utf-8 -*-
"""
ROOF_r5.py —— 第 5 版屋顶泳池：像度假酒店的屋顶。由 ROOF.py 调用，不单独跑。
蓝色玻璃马赛克池底（带光斑）、白色细金属星星顶棚、星星凉棚、柚木地板、软垫躺椅和毛巾、花盆橄榄树和三角梅、
果汁小吧台、小黄鸭和浮床、星星灯、观星台星图。护栏、挡板、泳池围栏、自闭门、接水台一概不在这里动。
"""
import math
import re
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler

import kit
import mat

R = None                       # ROOF.py 这个模块
NODEC = set()                  # 网页版不减面的网格（叶片卡）
FOLIAGE = set()                # 手机版抽稀叶片的网格
MOB_DROP = []                  # 手机版整个删掉的小东西
MOVABLE = []                   # 能挪的家具花盆，查离护栏距离
M = {}                         # 本轮材质
RND = random.Random(1225)


# =========================================================================== 贴图
def _img(name, fname, rgba, data=False):
    h, w = rgba.shape[:2]
    im = R.save_img(name, w, h, np.ascontiguousarray(rgba, dtype=np.float32), os.path.join(R.TEX, fname))
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def _hex(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def _noise(n, cells, seed):
    """可平铺的值噪声，n×n，cells 个格。"""
    rng = np.random.default_rng(seed)
    g = rng.random((cells, cells)).astype(np.float32)
    x = np.arange(n) * cells / n
    i0 = x.astype(int)
    f = x - i0
    f = f * f * (3 - 2 * f)
    i1 = (i0 + 1) % cells
    a = g[i0][:, i0] * (1 - f) + g[i0][:, i1] * f
    b = g[i1][:, i0] * (1 - f) + g[i1][:, i1] * f
    return a * (1 - f[:, None]) + b * f[:, None]


def tex_mosaic():
    """蓝色玻璃马赛克，2 m 一张（80×80 块，2.5 cm 一块），白缝，叠一层水下光斑网。"""
    N = 1024
    t = N / 80.0
    rng = np.random.default_rng(21)
    base = np.stack([_hex(c) for c in ("#63C7DC", "#7FD6E4", "#49B3D6", "#9BE3E8", "#3A9CC8", "#B9ECEF")])
    pick = rng.choice(len(base), size=(80, 80), p=[0.30, 0.24, 0.18, 0.16, 0.07, 0.05])
    tile = base[pick] + rng.normal(0, 0.022, size=(80, 80, 1))
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    ix = (xx / t).astype(int).clip(0, 79)
    iy = (yy / t).astype(int).clip(0, 79)
    gx, gy = xx - ix * t, yy - iy * t
    col = tile[iy, ix].astype(np.float32)
    edge = np.minimum(np.minimum(gx, t - gx), np.minimum(gy, t - gy))
    col = col * (np.clip(edge / 3.0, 0, 1)[..., None] * 0.10 + 0.92)
    col = np.where((edge < 1.0)[..., None], _hex("#DCEFF0"), col)
    # 光斑：可平铺的 Worley，F2-F1 小的地方亮
    pts = rng.random((34, 2)) * N
    wx = xx + (_noise(N, 9, 3) - 0.5) * 70
    wy = yy + (_noise(N, 9, 4) - 0.5) * 70
    d1 = np.full((N, N), 1e9, np.float32)
    d2 = np.full((N, N), 1e9, np.float32)
    for px, py in pts:
        dx = np.abs((wx - px + N / 2) % N - N / 2)
        dy = np.abs((wy - py + N / 2) % N - N / 2)
        d = np.sqrt(dx * dx + dy * dy)
        nd1 = np.minimum(d1, d)
        d2 = np.minimum(d2, np.maximum(d1, d))
        d1 = nd1
    net = np.clip(1 - (d2 - d1) / 34.0, 0, 1) ** 2.2
    col = col + net[..., None] * np.array([0.20, 0.22, 0.20], np.float32)
    hm = _soft(np.clip((edge - 0.6) / 2.4, 0, 1).astype(np.float32), 1)
    wav = _noise(N, 80, 5)                                      # 每块砖略有高低，反光不齐才像玻璃砖
    SETS["_mosaic"] = (_img("ROOF_蓝马赛克_法", "蓝马赛克_法.png", _nrm(hm + wav * 0.25, 1.4), data=True),
                       _gray("ROOF_蓝马赛克_糙", "蓝马赛克_糙.png", np.where(edge < 1.0, 0.65, 0.10 + 0.06 * wav), True))
    return _img("ROOF_蓝马赛克", "蓝马赛克_2m.png", np.dstack([np.clip(col, 0, 1), np.ones((N, N), np.float32)]))


def tex_medallions():
    """池底马赛克拼画图集（2×2，每格 512）：八角星、海龟、小鱼、海星。没有贴砖的地方透明。"""
    C, G = 512, 40
    t = C / G
    yy, xx = np.mgrid[0:G, 0:G].astype(np.float32)
    X = (xx + 0.5) / G * 2 - 1
    Y = (yy + 0.5) / G * 2 - 1
    rng = np.random.default_rng(5)

    def cell(layers):
        col = np.zeros((G, G, 3), np.float32)
        a = np.zeros((G, G), bool)
        for mask, c in layers:
            col[mask] = _hex(c)
            a |= mask
        col += rng.normal(0, 0.025, size=(G, G, 1)).astype(np.float32)
        big = np.repeat(np.repeat(col, int(math.ceil(t)), 0), int(math.ceil(t)), 1)
        iy = (np.arange(C) / t).astype(int)
        out = col[iy][:, iy]
        al = a[iy][:, iy].astype(np.float32)
        px = np.arange(C) - (np.arange(C) / t).astype(int) * t
        grout = (px[None, :] < 1.3) | (px[:, None] < 1.3)
        out = np.where(grout[..., None], _hex("#D8ECEC"), out)
        del big
        return np.dstack([np.clip(out, 0, 1), al])

    ang = np.arctan2(Y, X)
    rr = np.hypot(X, Y)
    # 八角星
    sq1 = np.maximum(np.abs(X), np.abs(Y)) < 0.66
    u, v = (X + Y) / math.sqrt(2), (X - Y) / math.sqrt(2)
    sq2 = np.maximum(np.abs(u), np.abs(v)) < 0.66
    star8 = cell([(sq1 | sq2, "#14507E"), ((sq1 & sq2), "#F4EBD2"), (rr < 0.50, "#1F7FB0"),
                  (rr < 0.42 * (0.55 + 0.45 * np.abs(np.cos(4 * ang)) ** 3), "#F2B93B"), (rr < 0.13, "#F4EBD2")])
    # 海龟

    def ell(cx, cy, a, b, rot=0.0):
        c, s = math.cos(rot), math.sin(rot)
        dx, dy = X - cx, Y - cy
        return ((dx * c + dy * s) / a) ** 2 + ((-dx * s + dy * c) / b) ** 2 < 1

    shell = ell(0, -0.05, 0.45, 0.55)
    turtle = cell([(ell(-0.55, 0.30, 0.36, 0.14, -0.6) | ell(0.55, 0.30, 0.36, 0.14, 0.6), "#3E8F5A"),
                   (ell(-0.45, -0.52, 0.22, 0.11, 0.7) | ell(0.45, -0.52, 0.22, 0.11, -0.7), "#3E8F5A"),
                   (ell(0, 0.66, 0.18, 0.22), "#4FA566"), (ell(0, -0.66, 0.06, 0.14), "#3E8F5A"),
                   (shell, "#1F5F45"), (ell(0, -0.05, 0.36, 0.45), "#6FB25C"),
                   (ell(0, -0.05, 0.16, 0.20), "#D9C25A"), (shell & (np.abs(np.abs(X) - 0.22) < 0.035), "#1F5F45"),
                   (shell & (np.abs(np.abs(Y + 0.05) - 0.24) < 0.035), "#1F5F45"),
                   (ell(-0.07, 0.72, 0.035, 0.035) | ell(0.07, 0.72, 0.035, 0.035), "#10222A")])
    # 小鱼（朝右）
    body = ell(0.08, 0, 0.62, 0.40)
    tail = (X < -0.42) & (X > -0.92) & (np.abs(Y) < (-X - 0.36) * 0.95)
    fish = cell([(tail, "#F0692E"), (body, "#FF8A2A"), (body & (np.abs(X - 0.10) < 0.09), "#FDF6E3"),
                 (body & (np.abs(X + 0.30) < 0.06), "#FDF6E3"), (ell(0.42, 0.10, 0.09, 0.09), "#FDF6E3"),
                 (ell(0.44, 0.10, 0.045, 0.045), "#10222A")])
    # 海星
    k = np.abs(((ang - math.pi / 2) % (2 * math.pi / 5)) - math.pi / 5) / (math.pi / 5)
    sf = rr < 0.30 + 0.62 * k ** 1.6
    starfish = cell([(sf, "#E85A4F"), (sf & (rr < 0.22), "#F7A14B"),
                     (sf & (np.abs(((ang - math.pi / 2) % (2 * math.pi / 5)) - math.pi / 5) > 0.56) & (rr > 0.28)
                      & ((xx + yy) % 3 == 0), "#FBE3B5")])
    atlas = np.zeros((C * 2, C * 2, 4), np.float32)
    for i, a in enumerate((star8, turtle, fish, starfish)):
        cx, cy = i % 2, i // 2
        atlas[cy * C:(cy + 1) * C, cx * C:(cx + 1) * C] = a
    return _img("ROOF_池底拼画", "池底拼画_图集.png", atlas)


def tex_teak():
    """户外柚木地板 2.4 m 见方：12 cm 一条、错缝、4 mm 黑缝、顺纹、端头两颗木塞。返回 (颜色, 法线)。"""
    N = 2048
    PW_, npl = N // 20, 20
    rng = np.random.default_rng(31)
    col = np.zeros((N, N, 3), np.float32)
    hgt = np.ones((N, N), np.float32)
    tones = [_hex(c) for c in ("#A8713F", "#9A6434", "#B47E49", "#8E5A30", "#A97746", "#BC8A55")]
    xs = np.arange(N)
    grain_a = _noise(N, 512, 7)[0]                     # 细纹（横向变化快）
    drift = _noise(N, 12, 8)
    blot = _noise(N, 24, 9)
    for i in range(npl):
        x0, x1 = i * PW_, (i + 1) * PW_ if i < npl - 1 else N
        y = int(rng.integers(0, N))
        used = 0
        while used < N:
            L = int(rng.integers(int(N * 0.38), int(N * 0.9)))
            L = min(L, N - used)
            rows = (np.arange(y + used, y + used + L)) % N
            tone = tones[int(rng.integers(len(tones)))] * float(rng.uniform(0.93, 1.07))
            sx = int(rng.integers(N))
            wob = (drift[rows][:, x0:x1] - 0.5) * 36
            gx = ((xs[x0:x1][None, :] + sx + wob).astype(int)) % N
            g = grain_a[gx]
            stripe = 0.5 + 0.5 * np.sin(g * 23.0)
            shade = 0.84 + 0.20 * g + 0.10 * stripe + (blot[rows][:, x0:x1] - 0.5) * 0.22
            col[rows[:, None], np.arange(x0, x1)[None, :]] = tone[None, None, :] * shade[..., None]
            for end in (6, L - 7):
                if 0 <= end < L:
                    ry = rows[end]
                    for dx in (PW_ // 3, 2 * PW_ // 3):
                        yy_, xx_ = np.mgrid[-7:8, -7:8]
                        disc = yy_ ** 2 + xx_ ** 2 <= 36
                        col[(ry + yy_[disc]) % N, (x0 + dx + xx_[disc]) % N] *= 0.55
            hgt[rows[:2][:, None], np.arange(x0, x1)[None, :]] = 0.0
            col[rows[:3][:, None], np.arange(x0, x1)[None, :]] *= 0.30
            used += L
        for k in range(4):
            fade = [0.22, 0.30, 0.55, 0.85][k]
            col[:, (x0 + k - 2) % N] *= fade
            hgt[:, (x0 + k - 2) % N] = 0.0
    col = np.clip(col, 0, 1)
    c_im = _img("ROOF_柚木地板", "柚木地板_2.4m.png", np.dstack([col, np.ones((N, N), np.float32)]))
    h = hgt[::2, ::2].copy()
    for _ in range(2):
        h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5.0
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 2.2
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 2.2
    nz = 1.0 / np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.dstack([0.5 - 0.5 * dx * nz, 0.5 - 0.5 * dy * nz, 0.5 + 0.5 * nz, np.ones_like(h)])
    n_im = _img("ROOF_柚木地板_法线", "柚木地板_法线.png", nrm, data=True)
    lum = col.mean(axis=2)[::2, ::2]
    ro = np.clip(0.50 - 0.55 * (lum - lum.mean()), 0.34, 0.68)          # 顺纹深浅处反光不一样
    ro = np.where(h < 0.6, 0.85, ro)
    SETS["_teak"] = (None, _gray("ROOF_柚木地板_糙", "柚木地板_糙.png", ro, True))
    return c_im, n_im


def tex_lime():
    """米色石灰石 1.2 m 见方：60 cm 一块，细缝，云斑和小孔。"""
    N = 512
    rng = np.random.default_rng(41)
    base = _hex("#D9CDB6")
    v = (_noise(N, 8, 11) - 0.5) * 0.10 + (_noise(N, 40, 12) - 0.5) * 0.07 + rng.normal(0, 0.018, (N, N))
    col = base[None, None, :] * (1 + v)[..., None]
    pore = (rng.random((N, N)) > 0.992) & (_noise(N, 16, 13) > 0.45)
    col[pore] *= 0.78
    for k in (0, N // 2):
        col[k:k + 2, :] *= 0.72
        col[:, k:k + 2] *= 0.72
    h = (_noise(N, 70, 14) * 0.35 + 0.65).astype(np.float32)
    h[pore] = 0.0
    for k in (0, N // 2):
        h[k:k + 2, :] = 0.0
        h[:, k:k + 2] = 0.0
    ro = np.clip(0.55 + (_noise(N, 10, 15) - 0.5) * 0.22, 0, 1)
    ro = np.where(h < 0.1, 0.85, ro)
    SETS["_lime"] = (_img("ROOF_米色石灰石_法", "石灰石_法.png", _nrm(_soft(h, 1), 1.8), data=True),
                     _gray("ROOF_米色石灰石_糙", "石灰石_糙.png", ro, True))
    return _img("ROOF_米色石灰石", "石灰石_1.2m.png", np.dstack([np.clip(col, 0, 1), np.ones((N, N))]))


def _leaf(canvas, cx, cy, a, b, ang, col, rib=0.82):
    """在 canvas(h,w,4) 上画一片叶（椭圆尖叶），中脉略亮。"""
    H, W = canvas.shape[:2]
    r = int(a + 2)
    x0, x1 = max(0, int(cx) - r), min(W, int(cx) + r)
    y0, y1 = max(0, int(cy) - r), min(H, int(cy) + r)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    c, s = math.cos(ang), math.sin(ang)
    u = ((xx - cx) * c + (yy - cy) * s) / a
    v = (-(xx - cx) * s + (yy - cy) * c) / b
    m = (np.abs(v) <= np.clip(1 - u * u, 0, 1) ** 0.85) & (np.abs(u) <= 1)
    shade = 1.0 - 0.18 * v + 0.10 * u
    shade = np.where(np.abs(v) < 0.10, shade / rib, shade)
    patch = canvas[y0:y1, x0:x1]
    patch[m, :3] = np.clip(col[None, :] * shade[m][:, None], 0, 1)
    patch[m, 3] = 1.0


def _twig(canvas, p0, p1, wid, col):
    n = int(math.hypot(p1[0] - p0[0], p1[1] - p0[1])) + 1
    for i in range(n):
        t = i / n
        _leaf(canvas, p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, wid, wid, 0, col, 1.0)


def tex_foliage():
    """叶片图集（2×2，每格 512，透明底）：橄榄枝两种、三角梅花团两种。"""
    C = 512
    atlas = np.zeros((C * 2, C * 2, 4), np.float32)
    atlas[..., :3] = _hex("#6C7A4C")
    rng = random.Random(61)
    for k in range(4):
        c = np.zeros((C, C, 4), np.float32)
        if k < 2:
            c[..., :3] = _hex("#7C8A5E")
            greens = [_hex(h) for h in ("#6F7F4B", "#86955F", "#A3AF8C", "#5C6E3E", "#97A572")]
            for t in range(17):
                a0 = t / 17 * 6.283 + rng.uniform(-0.45, 0.45)
                rl = rng.uniform(90, 236)                      # 枝条长短不齐
                ex, ey = 256 + math.cos(a0) * rl, 256 + math.sin(a0) * rl
                _twig(c, (256, 256), (ex, ey), 2.2, _hex("#6B5A40"))
                nj = max(5, int(rl / 13))
                for j in range(nj):
                    q = 0.14 + 0.90 * j / nj
                    px, py = 256 + (ex - 256) * q, 256 + (ey - 256) * q
                    for side in (-1, 1):
                        aa = a0 + side * rng.uniform(0.45, 1.2)
                        L = rng.uniform(13, 24)
                        _leaf(c, px + math.cos(aa) * L * 0.8, py + math.sin(aa) * L * 0.8, L, L * rng.uniform(0.19, 0.25), aa,
                              greens[rng.randrange(len(greens))])
        else:
            c[..., :3] = _hex("#C92D7E")
            leaves = [_hex(h) for h in ("#3F7A34", "#5C9645", "#2F6129")]
            pinks = [_hex(h) for h in (("#E0318A", "#F052A0", "#C81E74", "#FF6FAE") if k == 2 else
                                       ("#B81E86", "#D4369C", "#E65AAE", "#9A167A"))]
            # 一簇一簇的：小叶垫底，上面开小花
            clumps = [(256 + math.cos(a) * d, 256 + math.sin(a) * d, rng.uniform(52, 88))
                      for a, d in ((t / 9 * 6.283 + rng.uniform(-0.3, 0.3), rng.uniform(60, 175)) for t in range(9))]
            clumps.append((256.0, 256.0, 100.0))
            for cx_, cy_, rr in clumps:
                _twig(c, (256, 256), (cx_, cy_), 1.8, _hex("#5E4A34"))
                for _ in range(int(rr / 4)):
                    a, r = rng.uniform(0, 6.283), rr * math.sqrt(rng.random())
                    _leaf(c, cx_ + math.cos(a) * r, cy_ + math.sin(a) * r, rng.uniform(13, 23), rng.uniform(8, 12),
                          rng.uniform(0, 6.283), leaves[rng.randrange(3)])
                for _ in range(int(rr / 4.2)):
                    a, r = rng.uniform(0, 6.283), rr * 0.9 * math.sqrt(rng.random())
                    px, py = cx_ + math.cos(a) * r, cy_ + math.sin(a) * r
                    col = pinks[rng.randrange(4)]
                    rot = rng.uniform(0, 6.283)
                    sz = rng.uniform(0.75, 1.15)
                    for j in range(3):
                        aa = rot + j * 2.094
                        _leaf(c, px + math.cos(aa) * 8.5 * sz, py + math.sin(aa) * 8.5 * sz, 12 * sz, 9 * sz, aa, col, 0.86)
                    _leaf(c, px, py, 2.4, 2.4, 0, _hex("#FFF1B8"), 1.0)
        cx, cy = k % 2, k // 2
        atlas[cy * C:(cy + 1) * C, cx * C:(cx + 1) * C] = c
    return _img("ROOF_花叶图集", "花叶图集.png", atlas)


def tex_towel():
    """毛巾布 4 种配色（竖向 4 条带），带毛圈颗粒。"""
    N = 512
    rng = np.random.default_rng(71)
    white = _hex("#F4F1EA")
    cols = [_hex(c) for c in ("#1E5F8E", "#E4685A", "#1FA39A", "#F0B429")]
    out = np.zeros((N, N, 3), np.float32)
    u = np.arange(N) / N
    for i, c in enumerate(cols):
        band = np.where(((u * 7) % 1.0 < 0.5)[:, None], c[None, :], white[None, :])
        band = np.where(((u < 0.07) | (u > 0.93))[:, None], white[None, :], band)
        out[i * N // 4:(i + 1) * N // 4, :, :] = band[None, :, :]
    out *= (1 + rng.normal(0, 0.055, (N, N, 1)))
    return _img("ROOF_毛巾布", "毛巾布.png", np.dstack([np.clip(out, 0, 1), np.ones((N, N))]))


def tex_skymap():
    """观星台地面星图：深蓝圆盘、金色星点和星座连线。"""
    N = 512
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    X, Y = xx - N / 2, yy - N / 2
    r = np.hypot(X, Y)
    col = np.zeros((N, N, 3), np.float32)
    col[:] = _hex("#14244A")
    gold = _hex("#E8C76A")
    col[(np.abs(r - 244) < 4) | (np.abs(r - 226) < 1.5)] = gold
    rng = random.Random(81)

    def dot(px, py, rad, c):
        col[(xx - px) ** 2 + (yy - py) ** 2 <= rad * rad] = c

    for _ in range(170):
        a, d = rng.uniform(0, 6.283), 215 * math.sqrt(rng.random())
        dot(256 + math.cos(a) * d, 256 + math.sin(a) * d, rng.choice((1.2, 1.2, 1.8, 2.5)), _hex("#C9D6F5"))
    cons = [[(110, 330), (150, 350), (185, 338), (222, 320), (232, 282), (290, 275), (300, 318), (222, 320)],
            [(290, 140), (320, 175), (350, 150), (382, 188), (415, 165)],
            [(150, 130), (185, 160), (200, 195), (215, 210), (232, 222)], [(185, 160), (140, 205), (215, 210)],
            [(330, 330), (365, 370), (345, 415), (300, 395), (330, 330)]]
    for pts in cons:
        for (ax, ay), (bx_, by_) in zip(pts, pts[1:]):
            for i in range(120):
                t = i / 119
                dot(ax + (bx_ - ax) * t, ay + (by_ - ay) * t, 0.9, _hex("#9C8650"))
        for px, py in pts:
            dot(px, py, 5.0, gold)
    for i in range(12):
        a = i * math.pi / 6
        dot(256 + math.cos(a) * 235, 256 + math.sin(a) * 235, 5, gold)
    return _img("ROOF_星图", "星图.png", np.dstack([col, (r <= 249).astype(np.float32)]))


# =========================================================================== 通用纹理组
# 一套「灰底颜色图 + 法线 + 粗糙度」几种料共用；料自己的颜色、粗糙度走系数（glTF 的 baseColorFactor / roughnessFactor）。
SETS = {}


def _aniso(n, cx, cy, seed):
    """横纵格数不同的可平铺值噪声。"""
    rng = np.random.default_rng(seed)
    g = rng.random((cy, cx)).astype(np.float32)

    def ax(cells):
        x = np.arange(n) * cells / n
        i0 = x.astype(int)
        f = x - i0
        return i0 % cells, (i0 + 1) % cells, (f * f * (3 - 2 * f)).astype(np.float32)
    x0, x1, fx = ax(cx)
    y0, y1, fy = ax(cy)
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
    b = g[y1][:, x0] * (1 - fx) + g[y1][:, x1] * fx
    return a * (1 - fy[:, None]) + b * fy[:, None]


def _soft(h, k=1):
    for _ in range(k):
        h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5.0
    return h


def _nrm(h, s):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s
    nz = 1.0 / np.sqrt(dx * dx + dy * dy + 1)
    return np.dstack([0.5 - 0.5 * dx * nz, 0.5 - 0.5 * dy * nz, 0.5 + 0.5 * nz, np.ones_like(h)])


def _gray(name, fname, a, data):
    a = np.clip(a, 0, 1).astype(np.float32)
    return _img(name, fname, np.dstack([a, a, a, np.ones_like(a)]), data=data)


def _set(kind):
    if kind in SETS:
        return SETS[kind]
    seed = {"cloth": 101, "paint": 111, "wood": 121, "terra": 131, "stone": 141, "bark": 151, "soil": 161, "metal": 171}[kind]
    rng = np.random.default_rng(seed)
    N = 256 if kind in ("paint", "soil", "metal", "stone") else 512
    yy, xx = np.mgrid[0:N, 0:N]
    if kind == "cloth":
        chk = ((xx // 8) + (yy // 8)) % 2
        h = np.where(chk == 0, np.sin(np.pi * ((xx % 8) + 0.5) / 8), np.sin(np.pi * ((yy % 8) + 0.5) / 8)).astype(np.float32)
        slub = _aniso(N, 128, 16, seed) + _aniso(N, 16, 128, seed + 1) - 1
        g = 0.89 + 0.09 * h + 0.05 * slub + rng.normal(0, 0.012, (N, N))
        ro = 0.97 - 0.07 * h
        ns = 1.3
    elif kind == "paint":
        h = _soft((_noise(N, 80, seed) * 0.7 + rng.random((N, N)) * 0.3).astype(np.float32), 1)
        g = 0.955 + 0.045 * (_noise(N, 5, seed + 1) - 0.5) + 0.02 * (h - 0.5) + rng.normal(0, 0.006, (N, N))
        ro = 0.90 + 0.16 * (_noise(N, 7, seed + 2) - 0.5)
        ns = 1.0
    elif kind == "wood":
        warp = ((_aniso(N, 3, 6, seed + 3) - 0.5) * 26).astype(int)
        grain = _aniso(N, 4, 150, seed)[(yy + warp) % N, xx]
        ring = 0.5 + 0.5 * np.sin(_aniso(N, 3, 40, seed + 1)[(yy + warp) % N, xx] * 28.0)
        g = 0.70 + 0.30 * grain + 0.12 * ring + 0.10 * (_noise(N, 6, seed + 2) - 0.5)
        h = (grain * 0.7 + ring * 0.3).astype(np.float32)
        ro = 0.98 - 0.16 * h
        ns = 1.4
    elif kind == "terra":
        big = _noise(N, 6, seed) - 0.5
        mid = _noise(N, 28, seed + 1) - 0.5
        grit = rng.normal(0, 1, (N, N))
        salt = np.clip((_noise(N, 11, seed + 2) - 0.62) * 4, 0, 1)
        throw = 0.5 + 0.5 * np.sin(2 * np.pi * yy / 36.0)          # 拉坯的圈纹
        g = 0.86 + 0.16 * big + 0.12 * mid + 0.025 * grit + 0.10 * salt + 0.025 * throw
        h = (_soft((_noise(N, 120, seed + 3) + grit * 0.12).astype(np.float32), 1) + 0.25 * throw).astype(np.float32)
        ro = 0.93 + 0.08 * salt
        ns = 1.6
    elif kind == "stone":
        v = _noise(N, 7, seed) - 0.5
        sp = rng.random((N, N))
        pore = (sp > 0.985) & (_noise(N, 13, seed + 1) > 0.4)
        g = 0.90 + 0.11 * v + 0.07 * (_noise(N, 48, seed + 2) - 0.5) + rng.normal(0, 0.016, (N, N))
        g = np.where(pore, g * 0.76, g)
        h = _soft(np.where(pore, 0.0, _noise(N, 60, seed + 3)).astype(np.float32), 1)
        ro = 0.92 + 0.1 * v
        ns = 2.0
    elif kind == "bark":
        warp = ((_aniso(N, 6, 10, seed + 3) - 0.5) * 46).astype(int)
        r1 = _aniso(N, 26, 4, seed)[yy, (xx + warp) % N]
        r2 = _aniso(N, 70, 18, seed + 1)[yy, (xx + warp) % N]
        furrow = np.clip(np.abs(r1 - 0.5) * 5.0, 0, 1)
        h = (furrow * 0.75 + r2 * 0.25).astype(np.float32)
        g = 0.50 + 0.42 * h + 0.14 * (_noise(N, 9, seed + 2) - 0.5) + rng.normal(0, 0.02, (N, N))
        ro = 0.99 - 0.05 * h
        ns = 4.0
    elif kind == "soil":
        h = (_noise(N, 40, seed) * 0.6 + rng.random((N, N)) * 0.4).astype(np.float32)
        g = 0.62 + 0.55 * h
        ro = np.full((N, N), 0.96)
        ns = 3.0
    else:                                                          # metal 拉丝
        line = _aniso(N, 2, 180, seed)
        g = 0.93 + 0.08 * (line - 0.5) + rng.normal(0, 0.008, (N, N))
        h = line.astype(np.float32)
        ro = 0.85 + 0.3 * (line - 0.5)
        ns = 0.8
    g = np.clip(g, 0, 1).astype(np.float32)
    ro = np.clip(ro, 0, 1).astype(np.float32)
    nm = "ROOF_纹_" + kind
    gi = _gray(nm + "_色", "纹_%s_色.png" % kind, g, False)
    ni = _img(nm + "_法", "纹_%s_法.png" % kind, _nrm(h, ns), data=True)
    ri = _gray(nm + "_糙", "纹_%s_糙.png" % kind, ro, True)
    lin = np.where(g <= 0.04045, g / 12.92, ((g + 0.055) / 1.055) ** 2.4)
    SETS[kind] = (gi, ni, ri, float(lin.mean()), float(ro.mean()))
    return SETS[kind]


def _mapped(nt, img, size, label):
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / size[0], 1.0 / size[1], 1.0)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    tx.label = label
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    return tx


def _wire_nrm_rough(nt, bs, nimg, rimg, size, fac, strength=1.0):
    if not bs.inputs["Normal"].is_linked and nimg is not None:
        tn = _mapped(nt, nimg, size, "法线")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = strength
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    if not bs.inputs["Roughness"].is_linked and rimg is not None:
        tr = _mapped(nt, rimg, size, "粗糙度")
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tr.outputs["Color"], sp.inputs["Color"])
        mu = nt.nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        nt.links.new(sp.outputs["Green"], mu.inputs[0])
        mu.inputs[1].default_value = fac
        nt.links.new(mu.outputs[0], bs.inputs["Roughness"])


def skin(m, kind, size):
    """给一种平涂料套上纹理组。颜色、粗糙度保持原来的平均值。"""
    nt = m.node_tree
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bs is None or m.get("x_skin"):
        return
    gi, ni, ri, gmean, rmean = _set(kind)
    size = (size, size) if not isinstance(size, tuple) else size
    if not bs.inputs["Base Color"].is_linked:
        col = list(bs.inputs["Base Color"].default_value)
        tx = _mapped(nt, gi, size, "颜色")
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        ins = [i for i in mx.inputs if i.type == "RGBA"]
        outs = [o for o in mx.outputs if o.type == "RGBA"]
        nt.links.new(tx.outputs["Color"], ins[0])
        ins[1].default_value = (min(col[0] / gmean, 1.0), min(col[1] / gmean, 1.0), min(col[2] / gmean, 1.0), 1.0)
        nt.links.new(outs[0], bs.inputs["Base Color"])
    rough = bs.inputs["Roughness"].default_value
    _wire_nrm_rough(nt, bs, ni, ri, size, min(rough / rmean, 1.0), strength={"ROOF_米石盆": 0.15, "ROOF_陶盆": 0.3}.get(m.name, 0.04 if kind == "paint" else 1.0))   # 漆面要光，盆只留一点颗粒
    m["x_skin"] = kind


# 料名 → (纹理组, 一张图多少米)。没列的：玻璃、水、灯罩、小金属件、小塑料件、水果瓶子，按计划允许纯色。
SKIN = {
    "ROOF_顶棚白漆": ("paint", 0.9), "ROOF_白漆": ("paint", 0.9), "漆_白_半光": ("paint", 0.9), "ROOF_水箱灰": ("paint", 1.2),
    "ROOF_象牙帆布": ("cloth", 0.45), "ROOF_白帆布": ("cloth", 0.45), "ROOF_躺椅软垫": ("cloth", 0.30),
    "ROOF_软垫米白": ("cloth", 0.30), "ROOF_软垫滚边": ("cloth", 0.20), "ROOF_藏青毛巾": ("cloth", 0.22),
    "ROOF_草帽": ("cloth", 0.60), "ROOF_草帽缎带": ("cloth", 0.20),
    "ROOF_家具柚木": ("wood", 0.9), "ROOF_柚木": ("wood", 0.9), "ROOF_白橡": ("wood", 0.9),
    "ROOF_陶盆": ("terra", 0.6), "ROOF_米石盆": ("stone", 0.7), "ROOF_白石台面": ("stone", 0.7),
    "ROOF_树皮": ("bark", 0.45), "ROOF_种植土": ("soil", 0.4), "ROOF_水线深蓝砖": ("stone", 0.3),
    "ROOF_落花": ("cloth", 0.1), "ROOF_书皮": ("cloth", 0.2), "ROOF_书页": ("paint", 0.3), "ROOF_香槟金铝": ("metal", 0.6),
}


def give_maps():
    """收口：地、墙、顶、木、布、石、树皮、水底都带颜色/法线/粗糙度图。"""
    for name, (kind, size) in SKIN.items():
        m = bpy.data.materials.get(name)
        if m:
            skin(m, kind, size)
    # 自带颜色图的几种，补法线和粗糙度
    for name, kind, size in (("ROOF_花叶", "paint", (0.25, 0.25)), ("ROOF_毛巾条纹", "cloth", (0.22, 0.22)),
                             ("ROOF_星图地画", "paint", (0.4, 0.4)), ("ROOF_深灰马赛克", "paint", (0.5, 0.5)),
                             ("ROOF_星星镂空板_网页", "paint", (0.3, 0.3)), ("ROOF_池底拼画", "stone", (0.5, 0.5))):
        m = bpy.data.materials.get(name)
        if not m or m.get("x_skin"):
            continue
        gi, ni, ri, gmean, rmean = _set(kind)
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        _wire_nrm_rough(nt, bs, ni, ri, size, min(bs.inputs["Roughness"].default_value / rmean, 1.0))
        m["x_skin"] = kind


# =========================================================================== 材质
def tmat(name, img, rough=0.5, size=None, alpha=False, normal=None, metal=0.0, nstrength=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    vec = None
    if size:
        uv = nt.nodes.new("ShaderNodeUVMap")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0 / size[0], 1.0 / size[1], 1.0)
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        vec = mp.outputs["Vector"]
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    if vec:
        nt.links.new(vec, tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    if alpha:
        rd = nt.nodes.new("ShaderNodeMath")
        rd.operation = "ROUND"
        nt.links.new(tx.outputs["Alpha"], rd.inputs[0])
        nt.links.new(rd.outputs[0], bs.inputs["Alpha"])
        m.surface_render_method = "DITHERED"
    if normal is not None:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = normal
        if vec:
            nt.links.new(vec, tn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstrength
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return m


def materials():
    os.makedirs(R.TEX, exist_ok=True)
    R.MOSAIC_DARK = R.MOSAIC                                   # 淋浴间墙照旧用深灰马赛克
    R.MOSAIC = tmat("ROOF_蓝马赛克", tex_mosaic(), rough=0.12, size=(2.0, 2.0))
    c, n = tex_teak()
    R.WOOD = tmat("ROOF_柚木地板", c, rough=0.46, size=(2.4, 2.4), normal=n)
    R.LIME = tmat("ROOF_米色石灰石", tex_lime(), rough=0.55, size=(1.2, 1.2))
    for _m, _k, _sz in ((R.MOSAIC, "_mosaic", (2.0, 2.0)), (R.WOOD, "_teak", (2.4, 2.4)), (R.LIME, "_lime", (1.2, 1.2))):
        _nt = _m.node_tree
        _bs = next(n for n in _nt.nodes if n.type == "BSDF_PRINCIPLED")
        _wire_nrm_rough(_nt, _bs, SETS[_k][0], SETS[_k][1], _sz, 1.0)
        _m["x_skin"] = _k
    # 结构混凝土换材质库的光面混凝土（自带颜色/法线/粗糙度图）
    R.CONC = mat.get("混凝土_光面")
    # 水：名字不换（网页认 web_role=water），只把底色调成清透浅蓝
    for nd in R.WATER.node_tree.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            nd.inputs["Base Color"].default_value = (0.66, 0.90, 0.96, 1.0)
    M["medal"] = tmat("ROOF_池底拼画", tex_medallions(), rough=0.12, alpha=True)
    M["leaf"] = tmat("ROOF_花叶", tex_foliage(), rough=0.6, alpha=True)
    M["towel"] = tmat("ROOF_毛巾条纹", tex_towel(), rough=0.95)
    M["sky"] = tmat("ROOF_星图地画", tex_skymap(), rough=0.4, alpha=True)
    M["lip"] = tmat("ROOF_漫水纹", tex_lip(), rough=0.05, alpha=True)
    P_ = mat.paint
    M["white"] = P_("#F4F3EF", 0.32, name="ROOF_顶棚白漆")
    M["cushion"] = P_("#EEE8DA", 0.92, name="ROOF_躺椅软垫")
    M["piping"] = P_("#2C6E8F", 0.8, name="ROOF_软垫滚边")
    M["teak"] = P_("#BD8752", 0.42, name="ROOF_家具柚木")
    M["terra"] = P_("#B8714A", 0.82, name="ROOF_陶盆")
    M["stone_pot"] = P_("#D9D0BE", 0.7, name="ROOF_米石盆")
    M["bark"] = P_("#6E5B45", 0.95, name="ROOF_树皮")
    M["duck"] = P_("#FFC90E", 0.26, name="ROOF_小黄鸭黄")
    M["petal"] = P_("#D9308A", 0.7, name="ROOF_落花")
    M["beak"] = P_("#FF7A1F", 0.3, name="ROOF_小鸭嘴橙")
    M["black"] = P_("#15151A", 0.2, name="ROOF_黑亮")
    M["float_a"] = P_("#FBF8F2", 0.22, name="ROOF_浮床白")
    M["float_b"] = P_("#FF8C82", 0.22, name="ROOF_浮床珊瑚")
    M["float_c"] = P_("#4FC3C9", 0.22, name="ROOF_浮床青")
    M["juice"] = P_("#FF9A1A", 0.18, name="ROOF_橙汁")
    M["juice_r"] = P_("#E8486A", 0.18, name="ROOF_西瓜汁")
    M["orange"] = P_("#F28A14", 0.45, name="ROOF_橙子")
    M["lemon"] = P_("#F6D32D", 0.45, name="ROOF_柠檬")
    M["melon"] = P_("#E5403D", 0.5, name="ROOF_西瓜瓤")
    M["rind"] = P_("#2F7A36", 0.5, name="ROOF_西瓜皮")
    M["ceramic"] = P_("#F7F6F2", 0.12, name="ROOF_白瓷杯盘")
    M["straw"] = P_("#E5484D", 0.4, name="ROOF_吸管红")
    M["hat"] = P_("#D9B777", 0.85, name="ROOF_草帽")
    M["ribbon"] = P_("#D6456B", 0.6, name="ROOF_草帽缎带")
    M["book"] = P_("#2E7D5B", 0.6, name="ROOF_书皮")
    M["page"] = P_("#F8F4E8", 0.85, name="ROOF_书页")
    M["navy"] = P_("#1C4E80", 0.15, name="ROOF_水线深蓝砖")
    M["starlamp"] = mat.lamp(5.0, 2400, name="ROOF_星星灯")
    M["candle"] = mat.lamp(4.0, 2000, name="ROOF_灯笼烛光")


# =========================================================================== 几何小工具
def link(o):
    return o


def mesh_obj(name, bm, m, uv=True, smooth=None):
    if smooth is not None:
        kit._smooth_by_angle(bm, smooth)
    return kit._from_bm(R.P + name, bm, None, m=m, uv=uv)


def sup(name, a, b, c, m, e1=0.3, e2=0.3, nu=24, nv=10, bulge=0.0, loc=(0, 0, 0), rot=None, sm=60):
    """超椭球：圆角软垫、鸭身、轮廓都靠它。"""
    def sp(v, e):
        return math.copysign(abs(v) ** e, v)
    bm = bmesh.new()
    rings = []
    for j in range(1, nv):
        v = -math.pi / 2 + math.pi * j / nv
        ring = []
        for i in range(nu):
            u = -math.pi + 2 * math.pi * (i + 0.5) / nu
            x = a * sp(math.cos(v), e1) * sp(math.cos(u), e2)
            y = b * sp(math.cos(v), e1) * sp(math.sin(u), e2)
            z = c * sp(math.sin(v), e1)
            if z > 0 and bulge:
                z += bulge * max(0, 1 - (x / a) ** 2) * max(0, 1 - (y / b) ** 2)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    bot = bm.verts.new((0, 0, -c))
    top = bm.verts.new((0, 0, c + bulge))
    for i in range(nu):
        k = (i + 1) % nu
        bm.faces.new((bot, rings[0][k], rings[0][i]))
        bm.faces.new((top, rings[-1][i], rings[-1][k]))
        for r0, r1 in zip(rings, rings[1:]):
            bm.faces.new((r0[i], r0[k], r1[k], r1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = mesh_obj(name, bm, m, smooth=sm)
    o.location = loc
    if rot:
        o.rotation_euler = [math.radians(d) for d in rot]
    return o


def tube(name, pts, radii, m, seg=8, closed=False):
    """变径管：pts 一串点，radii 每点半径。"""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    bm = bmesh.new()
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        a = pts[(i - 1) % n] if (closed or i > 0) else p
        b = pts[(i + 1) % n] if (closed or i < n - 1) else p
        t = (b - a).normalized()
        if prev_n is None:
            prev_n = t.orthogonal().normalized()
        nn = (prev_n - t * prev_n.dot(t)).normalized()
        prev_n = nn
        bn = t.cross(nn)
        rr = radii[i] if isinstance(radii, (list, tuple)) else radii
        rings.append([bm.verts.new(p + (nn * math.cos(2 * math.pi * k / seg) + bn * math.sin(2 * math.pi * k / seg)) * rr)
                      for k in range(seg)])
    pairs = list(zip(rings, rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    uvl = bm.loops.layers.uv.new("UVMap")
    rmax = max(radii) if isinstance(radii, (list, tuple)) else radii
    circ = 2 * math.pi * rmax
    acc = 0.0
    for si, (r0, r1) in enumerate(pairs):
        step = (pts[(si + 1) % n] - pts[si]).length
        for k in range(seg):
            j = (k + 1) % seg
            fc = bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
            u0, u1 = circ * k / seg, circ * (k + 1) / seg
            for lp, uvv in zip(fc.loops, ((u0, acc), (u1, acc), (u1, acc + step), (u0, acc + step))):
                lp[uvl].uv = uvv
        acc += step
    if not closed:
        for fc in (bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])):
            for lp in fc.loops:
                lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_obj(name, bm, m, uv=False, smooth=50)


def plane(name, cx, cy, z, w, h, m, uvr=(0, 0, 1, 1), rot=0.0, nx=1, ny=1, zfun=None, ufun=None):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    vs, uvs = {}, {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            lx, ly = -w / 2 + w * i / nx, -h / 2 + h * j / ny
            zz = z + (zfun(lx, ly) if zfun else 0.0)
            vs[i, j] = bm.verts.new((cx + lx * c - ly * s, cy + lx * s + ly * c, zz))
            uvs[i, j] = (uvr[0] + (uvr[2] - uvr[0]) * i / nx, uvr[1] + (uvr[3] - uvr[1]) * j / ny)
    for j in range(ny):
        for i in range(nx):
            ks = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            f = bm.faces.new([vs[k] for k in ks])
            for lp, k in zip(f.loops, ks):
                lp[uvl].uv = uvs[k]
    for f in bm.faces:
        f.smooth = True
    return mesh_obj(name, bm, m, uv=False)


def place(o, loc, rz=0.0, scale=None):
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rz))
    if scale:
        o.scale = (scale, scale, scale)
    return o


def dup(src, loc, rz=0.0, scale=None):
    o = kit.dup(src)
    return place(o, loc, rz, scale)


def furn(o, label, movable=True, **kw):
    R.T(o, role=kw.pop("role", "furniture"), label_zh=label, **kw)
    if movable:
        MOVABLE.append(o)
    return o


def drop(o):
    MOB_DROP.append(o)
    return o


# =========================================================================== 星星顶棚和凉棚
PW, PD = 1.65, 1.575


def bar2(p0, p1, w):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return [(p0[0] - nx, p0[1] - ny), (p1[0] - nx, p1[1] - ny), (p1[0] + nx, p1[1] + ny), (p0[0] + nx, p0[1] + ny)]


def frame_bars(w):
    a, b = PW / 2 - w / 2, PD / 2 - w / 2
    return [bar2((-PW / 2, -b), (PW / 2, -b), w), bar2((-PW / 2, b), (PW / 2, b), w),
            bar2((-a, -b), (-a, b), w), bar2((a, -b), (a, b), w)]


def plate_solids(kind):
    """每块板上「有金属」的多边形（局部坐标，米）。洞 = 其余部分，所以叫镂空。"""
    st = R.star
    s = []
    if kind == "A":
        s += frame_bars(0.045)
        for off in (0.0, math.pi / 4):
            q = [(0.60 * math.cos(off + math.pi / 2 * i), 0.60 * math.sin(off + math.pi / 2 * i)) for i in range(4)]
            for i in range(4):
                s.append(bar2(q[i], q[(i + 1) % 4], 0.022))
        s.append(st(0, 0, 0.23, math.pi / 2))
        for i in range(5):
            a = math.pi / 2 + i * 2 * math.pi / 5
            s.append(bar2((0.09 * math.cos(a), 0.09 * math.sin(a)), (0.43 * math.cos(a), 0.43 * math.sin(a)), 0.014))
        for sx in (-1, 1):
            for sy in (-1, 1):
                if sx * sy > 0:                                # 一条对角放月亮，另一条放星星（导览词：星星、月亮和花窗）
                    s.append(R.moon(sx * 0.615, sy * 0.578, 0.17, 0.7 if sx > 0 else 3.8))
                else:
                    s.append(st(sx * 0.615, sy * 0.578, 0.175, math.pi / 2))
        s += [bar2((-PW / 2, 0), (-0.58, 0), 0.018), bar2((0.58, 0), (PW / 2, 0), 0.018),
              bar2((0, -PD / 2), (0, -0.58), 0.018), bar2((0, 0.58), (0, PD / 2), 0.018)]
    elif kind == "B":
        s += frame_bars(0.045)
        hx, hy = PW / 2 - 0.02, PD / 2 - 0.02
        for p0, p1 in (((-hx, 0), (0, hy)), ((0, hy), (hx, 0)), ((hx, 0), (0, -hy)), ((0, -hy), (-hx, 0))):
            s.append(bar2(p0, p1, 0.018))
        for cx, cy, rr, rot in ((0.02, -0.02, 0.30, 1.57), (-0.50, 0.44, 0.19, 1.2), (0.50, 0.46, 0.15, 2.1)):
            s.append(st(cx, cy, rr, rot))
        s.append(R.quatrefoil(0.52, -0.44, 0.19, n=28))
        s.append(R.moon(-0.52, -0.46, 0.17, 2.4))
        s += [bar2((-0.50, 0.44), (0.02, -0.02), 0.012), bar2((0.50, 0.46), (0.02, -0.02), 0.012),
              bar2((0.52, -0.44), (0.02, -0.02), 0.012), bar2((-0.52, -0.46), (0.02, -0.02), 0.012),
              bar2((-0.50, 0.44), (-hx, hy), 0.014), bar2((0.50, 0.46), (hx, hy), 0.014),
              bar2((0.52, -0.44), (hx, -hy), 0.014), bar2((-0.52, -0.46), (-hx, -hy), 0.014)]
    else:                                   # 顶层：细框 + 一个空心八角星，挡光很少
        s += frame_bars(0.024)
        q = []
        for i in range(16):
            a = i * math.pi / 8
            rr = 0.56 if i % 2 == 0 else 0.30
            q.append((rr * math.cos(a), rr * math.sin(a)))
        for i in range(16):
            s.append(bar2(q[i], q[(i + 1) % 16], 0.016))
        for i in range(0, 16, 4):
            a = i * math.pi / 8
            s.append(bar2((0.55 * math.cos(a), 0.55 * math.sin(a)), (0.80 * math.cos(a), 0.77 * math.sin(a)), 0.014))
    return s


def plate_mesh(kd):
    ps = []
    for i, poly in enumerate(plate_solids(kd)):
        area = sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[(k + 1) % len(poly)][0] * poly[k][1] for k in range(len(poly)))
        if area < 0:
            poly = poly[::-1]
        dz = i * 0.0002                                    # 每块一个高度(不重号)，重叠处不打架
        ps.append(kit.extrude_polygon(poly, -dz, 0.028 + dz, M["white"], R.P + "星片"))
    return R.join(ps, "星星板_" + kd)


def pergola():
    plan = R.plan
    k = kit.collection(R.P + "星星顶棚", R.CODE)
    kit.use(k)
    W_ = M["white"]
    pg = plan.rooftop()["pergola"]
    top = float(pg["top_z"])                                    # 13.75
    FZ = R.FZ
    c0 = None
    for i, (x, y) in enumerate(pg["columns"]):
        if y < 20.0:
            y -= 0.04                                   # v5：北走道让到 ≥0.80（南主梁仍压在柱顶上）
        if c0 is None:
            body = kit.cylinder(0.075, 12.75 - FZ, (0, 0, FZ), mat=W_, name=R.P + "顶棚柱身", segments=40)
            base = kit.beveled_box((0.30, 0.30, 0.03), (0, 0, FZ), None, W_, R.P + "柱础", anchor="bottom", width=0.006)
            capm = kit.cylinder(0.075, 0.12, (0, 0, 12.63), mat=W_, name=R.P + "柱帽", segments=40, r_top=0.14)
            c0 = R.join([body, base, capm], "顶棚柱")
            c0.location = (x, y, 0)
            o = c0
        else:
            o = kit.dup(c0, (x, y, 0))
        # 南边 6 根（y 18.3）顶到南主梁底 12.93；北边 2 根顶到 12.75（上面是桁架）。8 根仍是同一份实例，只改各自的高度比例
        s = (12.93 - FZ) / (12.75 - FZ) if y < 20.0 else 1.0
        o.scale = (1.0, 1.0, s)
        o.location = (x, y, FZ * (1.0 - s))
        R.T(o, role="column", room="RF_POOLDECK", collide=True, label_zh="顶棚柱（8 根，白色圆钢柱）")
    R.bx((27.45, 0.16, 0.22), (0, 18.3, 12.93), W_, "顶棚南主梁", anchor="bottom", bevel=0.01, role="trim", label_zh="顶棚主梁")
    # 北边 27.2 m 无柱：做成镂空钢桁架，看得见天和花园
    ch0 = kit.beveled_box((27.45, 0.14, 0.09), (0, 24.6, 12.75), None, W_, R.P + "桁架下弦", anchor="bottom", width=0.008)
    ch1 = kit.beveled_box((27.45, 0.14, 0.09), (0, 24.6, 13.19), None, W_, R.P + "桁架上弦", anchor="bottom", width=0.008)
    web_ = [ch0, ch1]
    n = 40
    for i in range(n + 1):
        x = -13.6 + 27.2 * i / n
        web_.append(kit.box((0.035, 0.05, 0.36), (x, 24.6, 12.83), None, W_, R.P + "桁架竖杆", anchor="bottom"))
        if i < n:
            x1 = -13.6 + 27.2 * (i + 1) / n
            zz = (12.82, 13.22) if i % 2 == 0 else (13.22, 12.82)
            web_.append(R.rod((x, 24.6, zz[0]), (x1, 24.6, zz[1]), 0.014, W_, "桁架斜杆", seg=6))
    tr = R.join(web_, "顶棚北箱梁")
    NODEC.add(tr.data.name)
    R.T(tr, role="trim", label_zh="北边无柱镂空钢桁架（跨 27.2 m）")
    for sx in (-1, 1):
        R.bx((0.16, 6.3, 0.22), (sx * 13.6, 21.45, 12.93), W_, "顶棚边梁", anchor="bottom", bevel=0.01, role="trim")
    fin = None
    for x in R.FIN_X:
        if fin is None:
            fin = kit.box((0.03, 6.3, top - 13.15), (x, 21.45, 13.15), None, W_, R.P + "顶棚竖鳍", anchor="bottom")
            o = fin
        else:
            o = kit.dup(fin, (x, 21.45, 13.15))
        R.T(o, role="trim", label_zh="顶棚竖鳍")
    R.dev("星星顶棚：8 根白色圆钢柱（总图位置）、南主梁和东西边梁（白色细钢）、北边无柱处改镂空钢桁架；17 道 3 cm 竖鳍挂三层白色星星板，"
          "星星花样是金属、其余镂空，太阳把星星影子投进池里；顶层只是细框空心八角星。北桁架跨 27.2 m，结构要专业核")
    src = {}
    for kd in "ABC":
        src[kd] = plate_mesh(kd)
        src[kd].location = (0, 0, -50)
    zs = {"A": 13.25, "B": 13.38, "C": top - 0.03}
    R.PANELS.clear()
    for i in range(16):
        cx = (R.FIN_X[i] + R.FIN_X[i + 1]) / 2
        for j in range(4):
            cy = 18.3 + PD * (j + 0.5)
            kd = "A" if (i + j) % 2 == 0 else "B"
            o = kit.dup(src[kd], (cx, cy, zs[kd]))
            R.T(o, role="trim", label_zh="星星镂空板", x_panel=kd)
            R.PANELS.append((o, kd))
        for j in range(3):
            if (i + j) % 3 == 0:
                cy = 18.3 + PD * (j + 1.0)
                o = kit.dup(src["C"], (cx, cy, zs["C"]))
                R.T(o, role="trim", label_zh="星星镂空板（顶层）", x_panel="C")
                R.PANELS.append((o, "C"))
    cabana(src)
    for kd in "ABC":
        bpy.data.objects.remove(src[kd], do_unlink=True)
    for i, x in enumerate((-10.2, -6.8, -3.4, 3.4, 6.8, 10.2)):
        kit.light("spot", (x, 21.45, 13.1), 220, 2700, size=0.04, name=R.P + "顶棚筒灯_%d" % i, target=(x, 21.45, FZ),
                  spot_deg=50, room="RF_POOLDECK")
    star_lamps()
    kit.use(R.ROOT_COLL)


def cabana(src):
    """西平台星星凉棚：同一套星星板，躺椅和木地板上落星星影子。四根圆柱带底座法兰，没有可踩的横档。"""
    FZ = R.FZ
    x0, x1, y0, y1 = -12.2, -8.9, 10.9, 14.05
    W_ = M["white"]
    for i, (x, y) in enumerate(((x0, y0), (x1, y0), (x1, y1), (x0, y1))):
        post = kit.cylinder(0.05, 2.62, (x, y, FZ), mat=W_, name=R.P + "凉棚柱身", segments=40)
        base = kit.cylinder(0.12, 0.02, (x, y, FZ), mat=W_, name=R.P + "凉棚柱脚", segments=40)
        o = R.join([post, base], "凉棚柱_%d" % i)
        furn(o, "星星凉棚柱（带底座）", role="column", collide=True)
    fr = []
    for y in (y0, (y0 + y1) / 2, y1):
        fr.append(kit.beveled_box((x1 - x0 + 0.14, 0.07, 0.11), ((x0 + x1) / 2, y, FZ + 2.56), None, W_, R.P + "凉棚横梁",
                                  anchor="bottom", width=0.008))
    for x in (x0, (x0 + x1) / 2, x1):
        fr.append(kit.beveled_box((0.07, y1 - y0 + 0.14, 0.11), (x, (y0 + y1) / 2, FZ + 2.56), None, W_, R.P + "凉棚纵梁",
                                  anchor="bottom", width=0.008))
    f = R.join(fr, "星星凉棚框")
    NODEC.add(f.data.name)
    R.T(f, role="trim", label_zh="星星凉棚")
    for i in range(2):
        for j in range(2):
            kd = "A" if (i + j) % 2 == 0 else "B"
            o = kit.dup(src[kd], (x0 + PW * (i + 0.5), y0 + PD * (j + 0.5), FZ + 2.60))
            R.T(o, role="trim", label_zh="星星镂空板", x_panel=kd)
            R.PANELS.append((o, kd))


def star_lamps():
    """挂在顶棚下的小星星灯：最低点 12.72，离平台 2.37 m。"""
    st = R.star(0, 0, 0.085, math.pi / 2)
    s = kit.extrude_polygon(st, -0.008, 0.008, M["starlamp"], R.P + "星星灯片")
    s.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    wire = None
    i = 0
    for row, (y, z0) in enumerate(((18.36, 12.93), (24.57, 12.75))):   # 南主梁 y 18.22–18.38，北桁架下弦 24.53–24.67
        for k in range(22):
            x = -12.6 + 1.2 * k + (0.35 if row else 0.0)
            if not row and abs(abs(x) - 12.5) < 0.2:    # 两头那颗让开柱帽
                x = math.copysign(12.15, x)
            drop_h = (0.10, 0.22, 0.16, 0.28)[(k + row) % 4]
            z = z0 - drop_h
            o = s if i == 0 else kit.dup(s)
            place(o, (x, y, z), ((k * 37) % 50) - 25)
            R.T(o, role="light_fixture", label_zh="星星灯", float_ok=True)
            w = R.rod((0, 0, 0), (0, 0, 1), 0.003, R.IRON, "星星灯线", seg=3) if wire is None else kit.dup(wire)
            if wire is None:
                wire = w
            w.location = (x, y, z + 0.06)
            w.scale = (1, 1, z0 - z - 0.06)
            w["float_ok"] = True
            i += 1


def pergola_web():
    """网页版：星星板换成带透明贴图的薄板（每块 2 个三角面，同类型实例化）。光照贴图按贴图透明度投影就有星星影子。"""
    N = 512
    arr = np.zeros((N, N * 4, 4), np.float32)
    arr[..., :3] = _hex("#F4F3EF")
    xs = (np.arange(N) + 0.5) / N * PW - PW / 2
    ys = (np.arange(N) + 0.5) / N * PD - PD / 2
    X, Y = np.meshgrid(xs, ys)
    for ci, kd in enumerate("ABC"):
        solid = np.zeros((N, N), bool)
        for pts in plate_solids(kd):
            res = np.zeros((N, N), bool)
            m_ = len(pts)
            for i in range(m_):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % m_]
                if ya == yb:
                    continue
                cond = (ya > Y) != (yb > Y)
                xint = xa + (Y - ya) * (xb - xa) / (yb - ya)
                res ^= cond & (X < xint)
            solid |= res
        arr[:, ci * N:(ci + 1) * N, 3] = solid.astype(np.float32)
    im = _img("ROOF_星星板透明度", "星星镂空板_图集.png", arr)
    m = tmat("ROOF_星星镂空板_网页", im, rough=0.34, alpha=True)
    k = bpy.data.collections.get(R.P + "星星顶棚")
    srcs = {}
    for ci, kd in enumerate("ABC"):
        u0 = ci / 4.0
        o = plane("星星板网页_" + kd, 0, 0, 0.014, PW, PD, m, uvr=(u0, 0, u0 + 0.25, 1))
        for c in list(o.users_collection):
            c.objects.unlink(o)
        k.objects.link(o)
        srcs[kd] = o
        o.location = (0, 0, -50)
    for o, kd in R.PANELS:
        loc = o.location.copy()
        bpy.data.objects.remove(o, do_unlink=True)
        n = kit.dup(srcs[kd], loc, coll=k)
        R.T(n, role="trim", label_zh="星星镂空板", x_panel=kd)
    for kd in "ABC":
        bpy.data.objects.remove(srcs[kd], do_unlink=True)


# =========================================================================== 躺椅
def lounger_mesh():
    """柚木架软垫躺椅，局部坐标：脚朝 +y，靠背在 -y；原点在地面中心。长 1.98、宽 0.72。"""
    TK = M["teak"]
    ps = []
    for sx in (-1, 1):
        ps.append(kit.beveled_box((0.055, 1.96, 0.075), (sx * 0.33, 0, 0.27), None, TK, R.P + "躺椅侧梁", anchor="bottom",
                                  width=0.012))
        for y in (-0.82, 0.86):
            ps.append(kit.beveled_box((0.06, 0.07, 0.28), (sx * 0.31, y, 0.0), None, TK, R.P + "躺椅腿", anchor="bottom",
                                      width=0.012))
        ps.append(kit.cylinder(0.075, 0.035, (sx * 0.37 - 0.0175, -0.82, 0.075), (0, 90, 0), TK, R.P + "躺椅轮", segments=16))
    for i in range(11):
        ps.append(kit.box((0.62, 0.08, 0.022), (0, -0.36 + 0.128 * i, 0.315), None, TK, R.P + "躺椅板条", anchor="bottom"))
    ps.append(sup("躺椅坐垫", 0.315, 0.67, 0.052, M["cushion"], e1=0.35, e2=0.12, nu=28, nv=8, bulge=0.012, loc=(0, 0.29, 0.39)))
    ang = 38
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    hy, hz = -0.38, 0.385                                     # 靠背转轴
    L = 0.72
    cy, cz = hy - ca * L / 2, hz + sa * L / 2
    ps.append(sup("躺椅背垫", 0.315, L / 2, 0.052, M["cushion"], e1=0.35, e2=0.14, nu=28, nv=8, bulge=0.012,
                  loc=(0, cy, cz), rot=(-ang, 0, 0)))
    for sx in (-1, 1):
        ps.append(R.rod((sx * 0.33, hy, 0.34), (sx * 0.33, hy - ca * L, 0.34 + sa * L), 0.022, TK, "靠背框", seg=8))
        ps.append(R.rod((sx * 0.30, -0.80, 0.30), (sx * 0.30, hy - ca * L * 0.62, 0.32 + sa * L * 0.62), 0.012, TK, "靠背撑", seg=6))
    ps.append(sup("躺椅枕", 0.22, 0.075, 0.065, M["piping"], e1=0.8, e2=0.35, nu=20, nv=8,
                  loc=(0, hy - ca * L * 0.80 + sa * 0.085, hz + sa * L * 0.80 + ca * 0.085), rot=(-ang, 0, 0)))
    for o in ps:
        if o.modifiers:
            kit.apply_modifiers(o)
        o.data.transform(o.matrix_basis)
        o.matrix_basis = Matrix.Identity(4)
    return R.join(ps, "软垫躺椅")


def towel(name, band, y0, y1, seed, hang=0.20):
    """搭在躺椅上的毛巾：盖住坐垫、两边垂下来，有褶。"""
    r = random.Random(seed)
    ph = [r.uniform(0, 6.3) for _ in range(4)]
    w = 0.64 + 2 * hang

    def shape(lx, ly):
        over = abs(lx) - 0.325
        z = 0.462 + 0.010 * math.sin(lx * 17 + ph[0]) * math.sin(ly * 13 + ph[1]) + 0.006 * math.sin((lx + ly) * 31 + ph[2])
        if over > 0:
            z -= over * 0.95 + 0.012 * math.sin(ly * 22 + ph[3])
        return z

    cy = (y0 + y1) / 2
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    nx, ny = 14, 12
    vs, uv = {}, {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            s = -w / 2 + w * i / nx
            ly = y0 + (y1 - y0) * j / ny + 0.02 * math.sin(s * 9 + ph[1])
            over = abs(s) - 0.325
            x = s if over <= 0 else math.copysign(0.325 + 0.022 + over * 0.22, s)
            vs[i, j] = bm.verts.new((x, ly, shape(s, ly - cy)))
            uv[i, j] = (j / ny, band * 0.25 + 0.01 + 0.23 * i / nx)
    for j in range(ny):
        for i in range(nx):
            ks = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            f = bm.faces.new([vs[k] for k in ks])
            f.smooth = True
            for lp, k in zip(f.loops, ks):
                lp[uvl].uv = uv[k]
    return mesh_obj(name, bm, M["towel"], uv=False)


# =========================================================================== 花盆和树
def pot(name, x, y, kind):
    """带托盘底座的大花盆。名字沿用旧花箱的。"""
    m = M["terra"] if kind == "boug" else M["stone_pot"]
    prof = [(0.0, 0.0), (0.30, 0.0), (0.31, 0.035), (0.245, 0.04), (0.235, 0.07), (0.27, 0.16), (0.315, 0.38), (0.345, 0.43),
            (0.345, 0.50), (0.305, 0.505), (0.29, 0.455), (0.0, 0.445)]
    b = kit.lathe(prof, 40, (0, 0, 0), mat=m, name=R.P + name + "盆")
    soil = kit.cylinder(0.292, 0.02, (0, 0, 0.438), mat=R.SOIL, name=R.P + name + "土", segments=40)
    o = R.join([b, soil], name)
    o.location = (x, y, R.FZ)
    furn(o, "陶花盆里的三角梅" if kind == "boug" else "米色石盆里的橄榄树", role="planter", collide=True)
    return o


def cards(name, pts, cells, size, seed):
    """叶片卡：每张一个方片（2 三角），朝外带随机。pts = [(位置, 朝外方向)]。"""
    r = random.Random(seed)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for p, out in pts:
        nrm = out + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.6, 1.0))) * 0.8
        nrm.normalize()
        t = nrm.orthogonal().normalized()
        t.rotate(Matrix.Rotation(r.uniform(0, 6.283), 3, nrm))
        b = nrm.cross(t)
        s = size * r.uniform(0.65, 1.3) / 2
        cell = cells[r.randrange(len(cells))]
        u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
        vs = [bm.verts.new(p + t * (a * s) + b * (bb * s)) for a, bb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        face = bm.faces.new(vs)
        face.smooth = True
        for lp, uv_ in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = (u0 + 0.004 + uv_[0] * 0.492, v0 + 0.004 + uv_[1] * 0.492)
    return mesh_obj(name, bm, M["leaf"], uv=False)


def _clumps(r, cr, rad, n_clump, n):
    """树冠 = 几团大小不一的叶团，轮廓高低不齐。返回 (位置, 朝外)。"""
    cl = [(cr.copy(), 0.62)]
    for k in range(n_clump):
        a = k * 6.283 / n_clump + r.uniform(-0.5, 0.5)
        z = r.uniform(-0.55, 0.85)
        d = r.uniform(0.55, 0.95)
        cl.append((cr + Vector((math.cos(a) * rad[0] * d, math.sin(a) * rad[1] * d, z * rad[2])), r.uniform(0.30, 0.52)))
    tot = sum(c[1] ** 2 for c in cl)
    out = []
    for c, k in cl:
        for _ in range(int(round(n * k * k / tot))):
            while True:
                v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
                if 0.05 < v.length <= 1.0:
                    break
            q = v.normalized() * (0.45 + 0.55 * r.random())
            out.append((c + Vector((q.x * rad[0] * k, q.y * rad[1] * k, q.z * rad[2] * k)), v.normalized()))
    return out


def tree(name, x, y, kind, seed, big=1.0):
    r = random.Random(seed)
    z0 = R.FZ + 0.44
    j = lambda a: r.uniform(-a, a)
    ps = []
    if kind == "olive":
        top = Vector((x + j(0.06), y + j(0.06), z0 + 0.72 * big))
        mid = Vector((x + j(0.08), y + j(0.08), z0 + 0.36 * big))
        ps.append(tube(name + "干", [(x, y, z0 - 0.02), (x + j(0.04), y + j(0.04), z0 + 0.15), mid, top], [0.075, 0.055, 0.045, 0.035],
                       M["bark"], seg=6))
        ps.append(tube(name + "干二", [(x + 0.04, y - 0.02, z0), (x + 0.09 + j(0.04), y + j(0.05), z0 + 0.28), top + Vector((0.05, 0, -0.05))],
                       [0.038, 0.03, 0.018], M["bark"], seg=5))
        cr = Vector((x, y, z0 + 1.12 * big))
        rad = (0.52 * big, 0.52 * big, 0.44 * big)
        for k in range(5):
            a = k * 1.2566 + j(0.4)
            end = cr + Vector((math.cos(a) * 0.34 * big, math.sin(a) * 0.34 * big, j(0.22)))
            ps.append(tube(name + "枝", [top, end], [0.026, 0.008], M["bark"], seg=4))
        pts = _clumps(r, cr, rad, 8, 410)
        nsh, csize, cells, base = 6, 0.21, (0, 1), top
    else:
        top = Vector((x + j(0.04), y + j(0.04), z0 + 0.66 * big))
        for k in range(3):
            a = k * 2.094
            pp = [(x + 0.035 * math.cos(a), y + 0.035 * math.sin(a), z0 - 0.02)]
            for q in (0.33, 0.66):
                pp.append((x + 0.035 * math.cos(a + q * 4.5), y + 0.035 * math.sin(a + q * 4.5), z0 + 0.66 * big * q))
            pp.append((top.x, top.y, top.z + 0.05))
            ps.append(tube(name + "干", pp, [0.024, 0.022, 0.02, 0.016], M["bark"], seg=5))
        cr = Vector((x, y, z0 + 0.96 * big))
        rad = (0.42 * big, 0.42 * big, 0.38 * big)
        pts = _clumps(r, cr, rad, 8, 420)
        nsh, csize, cells, base = 7, 0.17, (2, 3, 2), top
    # 伸出树冠的几根长枝条（三角梅往下垂一点）
    for k in range(nsh):
        a = k * 6.283 / nsh + j(0.45)
        d = Vector((math.cos(a), math.sin(a), r.uniform(0.05, 0.9) if kind == "olive" else r.uniform(-0.45, 0.8))).normalized()
        end = cr + Vector((d.x * rad[0] * r.uniform(1.25, 1.55), d.y * rad[1] * r.uniform(1.25, 1.55), d.z * rad[2] * 1.4))
        end.z = max(end.z, z0 + 0.25)
        ps.append(tube(name + "梢", [base, end], [0.012, 0.003], M["bark"], seg=4))
        for q in (0.55, 0.64, 0.73, 0.82, 0.91, 1.0):
            pts.append((base.lerp(end, q) + Vector((j(0.035), j(0.035), j(0.035))), d))
    ps.append(cards(name + ("叶" if kind == "olive" else "花"), pts, cells, csize, seed + 1))
    o = R.join(ps, name)
    NODEC.add(o.data.name)
    FOLIAGE.add(o.data.name)
    R.T(o, role="planter", label_zh="橄榄树" if kind == "olive" else "三角梅", float_ok=True)
    return o


def petals(name, x, y, seed):
    """盆边掉的几片落花：盆沿上几片、地上一圈。2 毫米厚的贴地小片，踩不着。"""
    r = random.Random(seed)
    bm = bmesh.new()
    for k in range(34):
        a = r.uniform(0, 6.283)
        if k < 8:
            d, z = r.uniform(0.10, 0.27), R.FZ + 0.449
        else:
            d, z = 0.37 + abs(r.gauss(0, 0.16)), R.FZ + 0.003 + r.random() * 0.003
        c = Vector((x + math.cos(a) * d, y + math.sin(a) * d, z))
        rot, L = r.uniform(0, 6.283), r.uniform(0.018, 0.03)
        u, v = Vector((math.cos(rot), math.sin(rot), 0)), Vector((-math.sin(rot), math.cos(rot), 0))
        vs = [bm.verts.new(c + u * L), bm.verts.new(c + v * L * 0.62), bm.verts.new(c - u * L), bm.verts.new(c - v * L * 0.62)]
        bm.faces.new(vs)
    o = mesh_obj(name, bm, M["petal"])
    R.T(o, role="decor", label_zh="落花", float_ok=True)
    return o


# =========================================================================== 小东西
def bottom_origin(o):
    """把网格挪到原点在自己底部正中；返回挪掉的量（局部坐标），摆放时加回去。游戏里要按件拿。"""
    co = [v.co for v in o.data.vertices]
    off = Vector(((min(c.x for c in co) + max(c.x for c in co)) / 2, (min(c.y for c in co) + max(c.y for c in co)) / 2,
                  min(c.z for c in co)))
    o.data.transform(Matrix.Translation(-off))
    return off


def duck_mesh():
    ps = [sup("鸭身", 0.105, 0.15, 0.082, M["duck"], e1=1, e2=1, nu=22, nv=12, sm=180)]
    for v in ps[0].data.vertices:
        if v.co.y < -0.05:
            t = (-0.05 - v.co.y) / 0.10
            v.co.z += 0.075 * t * t
    ps.append(sup("鸭头", 0.066, 0.068, 0.064, M["duck"], e1=1, e2=1, nu=18, nv=10, loc=(0, 0.082, 0.118), sm=180))
    ps.append(sup("鸭嘴", 0.033, 0.036, 0.012, M["beak"], e1=0.9, e2=1, nu=10, nv=6, loc=(0, 0.158, 0.104), sm=180))
    for sx in (-1, 1):
        ps.append(sup("鸭眼", 0.010, 0.010, 0.012, M["black"], e1=1, e2=1, nu=6, nv=3, loc=(sx * 0.034, 0.137, 0.136)))
        ps.append(sup("鸭翅", 0.016, 0.082, 0.040, M["duck"], e1=1, e2=1, nu=12, nv=7, loc=(sx * 0.093, -0.012, 0.012), sm=180))
    for o in ps:
        o.data.transform(o.matrix_basis)
        o.matrix_basis = Matrix.Identity(4)
    return R.join(ps, "小黄鸭")


def ducks_and_floats():
    WZ = R.WZ
    d = duck_mesh()
    d_off = bottom_origin(d)
    fam = [(-2.6, 22.6, 105, 2.3), (-3.55, 22.35, 100, 1.15), (-4.25, 22.55, 80, 1.1), (-4.95, 22.3, 95, 1.15),
           (3.4, 23.6, -130, 1.7), (7.8, 22.0, 30, 1.5), (-9.6, 24.2, -60, 1.5), (1.2, 21.9, 160, 1.35)]
    for i, (x, y, rz, s) in enumerate(fam):
        o = d if i == 0 else kit.dup(d)
        if i:
            o.data = d.data.copy()                              # 每只单独一个节点，不合成实例组
        e = Euler((math.radians(3 * math.sin(i * 2.1)), math.radians(2.5 * math.cos(i)), math.radians(rz)))
        place(o, Vector((x, y, WZ + 0.04 * s)) + e.to_matrix() @ (d_off * s), rz, s)
        o.rotation_euler = e
        R.T(o, role="furniture", label_zh="小黄鸭", float_ok=True, room="RF_POOLDECK", x_grab=True)
        if i in (2, 3, 7):
            drop(o)
    # 浮床：五根气囊 + 枕头
    ps = []
    for k in range(5):
        x = -0.36 + 0.18 * k
        pts = [(x, -0.82, 0), (x, -0.79, 0), (x, -0.72, 0), (x, 0.72, 0), (x, 0.79, 0), (x, 0.82, 0)]
        ps.append(tube("浮床气囊", pts, [0.02, 0.07, 0.092, 0.092, 0.07, 0.02], M["float_a" if k % 2 == 0 else "float_c"], seg=12))
    ps.append(tube("浮床枕", [(-0.44, 0.62, 0.11), (-0.38, 0.62, 0.11), (0.38, 0.62, 0.11), (0.44, 0.62, 0.11)],
                   [0.03, 0.10, 0.10, 0.03], M["float_b"], seg=12))
    fl = R.join(ps, "充气浮床")
    off = bottom_origin(fl)
    place(fl, Vector((5.2, 23.8, WZ + 0.035)) + Matrix.Rotation(math.radians(-35), 3, "Z") @ off, -35)
    R.T(fl, role="furniture", label_zh="充气浮床", float_ok=True, room="RF_POOLDECK", x_bounce=True)
    # 甜甜圈泳圈
    ring = [(0.36 * math.cos(2 * math.pi * i / 40), 0.36 * math.sin(2 * math.pi * i / 40), 0) for i in range(40)]
    parts_ = [tube("甜甜圈圈体", ring, 0.125, M["float_b"], seg=36, closed=True)]
    for i in range(22):
        a = i * 2.399
        rr = 0.36 + 0.05 * math.sin(i * 1.7)
        s = sup("糖粒", 0.035, 0.011, 0.008, M[("float_a", "lemon", "float_c")[i % 3]], e1=1, e2=1, nu=6, nv=4,
                loc=(rr * math.cos(a), rr * math.sin(a), 0.122), rot=(0, 0, i * 47))
        parts_.append(s)
    for o in parts_[1:]:
        o.data.transform(o.matrix_basis)
        o.matrix_basis = Matrix.Identity(4)
    donut = R.join(parts_, "甜甜圈泳圈")
    off = bottom_origin(donut)
    place(donut, Vector((-7.6, 22.2, WZ + 0.05)) + Matrix.Rotation(math.radians(20), 3, "Z") @ off, 20)
    R.T(donut, role="furniture", label_zh="甜甜圈泳圈", float_ok=True, room="RF_POOLDECK", x_grab=True)


def tex_lip():
    """漫过池沿的水纹：顺着流向的细亮丝，半透。"""
    W, H = 1024, 64
    a = _aniso(1024, 220, 3, 181)[:H]
    b = _aniso(1024, 70, 5, 182)[:H]
    al = np.clip((a * 0.6 + b * 0.4 - 0.46) * 3.2, 0, 1)
    al = (al > 0.42).astype(np.float32)
    rgba = np.zeros((H, W, 4), np.float32)
    rgba[..., :3] = _hex("#EAFBFF")
    rgba[..., 3] = al
    return _img("ROOF_漫水纹", "漫水纹.png", rgba)


def infinity_lip():
    """水满到外沿、翻过一道圆唇落下去。只加水面造型，堰和护栏的尺寸一点不动。"""
    WZ = R.WZ
    prof = [(26.10, WZ + 0.0062)]
    cy, cz, rr = 26.198, WZ - 0.044, 0.050
    for i in range(9):
        a = math.radians(90 - i * 11.25)
        prof.append((cy + rr * math.cos(a), cz + rr * math.sin(a)))
    prof.append((26.248, WZ - 0.16))
    bm = bmesh.new()
    xs = [-12.6 + 25.2 * i / 2 for i in range(3)]
    grid = [[bm.verts.new((x, y, z)) for x in xs] for y, z in prof]
    for r0, r1 in zip(grid, grid[1:]):
        for i in range(2):
            fc = bm.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))
            fc.smooth = True
    o = mesh_obj("溢水唇", bm, R.WATER)
    R.T(o, role="water", web_role="water", room="RF_POOLDECK", label_zh="漫过池沿的水")
    # 亮纹：唇上一条 7 厘米宽
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    pl = [(26.165, WZ + 0.0085), (26.198, WZ + 0.0085)] + [(cy + 0.0525 * math.cos(math.radians(a)), cz + 0.0525 * math.sin(math.radians(a)))
                                                        for a in (70, 50, 30, 10)]
    acc = 0.0
    for (y0, z0), (y1, z1) in zip(pl, pl[1:]):
        d = math.hypot(y1 - y0, z1 - z0)
        vs = [bm.verts.new((-12.6, y0, z0)), bm.verts.new((12.6, y0, z0)), bm.verts.new((12.6, y1, z1)), bm.verts.new((-12.6, y1, z1))]
        fc = bm.faces.new(vs)
        fc.smooth = True
        v0, v1 = acc / 0.13, (acc + d) / 0.13
        for lp, uv_ in zip(fc.loops, ((0, v0), (21, v0), (21, v1), (0, v1))):
            lp[uvl].uv = uv_
        acc += d
    g = mesh_obj("溢水亮纹", bm, M["lip"], uv=False)
    R.T(g, role="decor", room="RF_POOLDECK", label_zh="水花亮边", float_ok=True)   # 贴在漫水唇面上的亮纹，离面 2 毫米


def guard_edges():
    """护栏玻璃：玻璃略带反光，顶上和两端收一道细不锈钢边。边收在原玻璃里面/顶上，缝不变大、高度只多 8 毫米。"""
    pref = tuple(R.P + n for n in ("护栏玻璃_", "池侧挡板_", "观星台护栏玻璃", "采光井", "自闭门"))   # 接水台北护栏不收边、不换面料
    gm = None
    done, n_panel = set(), 0
    for o in list(bpy.data.objects):
        if o.type != "MESH" or not o.name.startswith(pref) or o.data.name in done or "玻璃顶" in o.name:
            continue
        me = o.data
        gi = [i for i, m_ in enumerate(me.materials) if m_ and ("玻璃_清" in m_.name or "超白玻璃" in m_.name)]
        if not gi:
            continue
        done.add(me.name)
        for i in gi:
            if o.name.startswith(R.P + "池侧挡板"):
                continue                                    # 从果汁台斜看过去，高反光会把它看成一块方叶子：仍用清玻璃
            if gm is None:
                gm = me.materials[i].copy()
                gm.name = "ROOF_护栏玻璃面"
                bs = next(x for x in gm.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
                bs.inputs["Base Color"].default_value = (0.90, 0.975, 0.965, 1.0)
                bs.inputs["IOR"].default_value = 1.85
            me.materials[i] = gm
        if o.name.startswith(R.P + "自闭门"):
            continue                                            # 门扇自带不锈钢框
        si = next((i for i, m_ in enumerate(me.materials) if m_ and m_.name == R.STEEL.name), None)
        if si is None:
            me.materials.append(R.STEEL)
            si = len(me.materials) - 1
        bm = bmesh.new()
        bm.from_mesh(me)
        seen, panels = set(), []
        for f in bm.faces:
            if f in seen or f.material_index not in gi:
                continue
            stack, isl = [f], []
            seen.add(f)
            while stack:
                g = stack.pop()
                isl.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen and h.material_index in gi:
                            seen.add(h)
                            stack.append(h)
            panels.append(list({v.co.copy().freeze() for g in isl for v in g.verts}))
        for pts in panels:
            c = sum(pts, Vector()) / len(pts)
            sxx = sum((p.x - c.x) ** 2 for p in pts)
            syy = sum((p.y - c.y) ** 2 for p in pts)
            sxy = sum((p.x - c.x) * (p.y - c.y) for p in pts)
            ang = 0.5 * math.atan2(2 * sxy, sxx - syy)
            u, v = Vector((math.cos(ang), math.sin(ang), 0)), Vector((-math.sin(ang), math.cos(ang), 0))
            us = [(p - c).dot(u) for p in pts]
            vs_ = [(p - c).dot(v) for p in pts]
            u0, u1, th = min(us), max(us), max(vs_) - min(vs_)
            vm = (max(vs_) + min(vs_)) / 2
            z0, z1 = min(p.z for p in pts), max(p.z for p in pts)
            if u1 - u0 < 0.2 or z1 - z0 < 0.3 or th > 0.08:
                continue
            bars = [(u0, u1, th / 2 + 0.005, z1 - 0.008, z1 + 0.008),
                    (u0, u0 + 0.012, th / 2 + 0.003, z0, z1), (u1 - 0.012, u1, th / 2 + 0.003, z0, z1)]
            for a, b, hv, za, zb in bars:
                q = []
                for z in (za, zb):
                    for uu, vv in ((a, -hv), (b, -hv), (b, hv), (a, hv)):
                        p = c + u * uu + v * (vm + vv)
                        q.append(bm.verts.new((p.x, p.y, z)))
                for ids in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                    fc = bm.faces.new([q[i] for i in ids])
                    fc.material_index = si
            n_panel += 1
        bm.to_mesh(me)
        bm.free()
    kit.log("护栏玻璃收细边 %d 片" % n_panel)
    return n_panel


def pool_decor():
    k = kit.collection(R.P + "泳池装饰", R.CODE)
    kit.use(k)
    zw, ze = 9.75, 10.25
    for cell, cx, cy, sz, rz, z, nm in ((0, 0.0, 23.3, 3.4, 0, zw, "八角星"), (1, -6.6, 23.2, 2.4, -70, zw, "海龟"),
                                        (2, -3.2, 21.9, 1.2, 15, zw, "小鱼一"), (2, 2.7, 24.6, 1.0, 200, zw, "小鱼二"),
                                        (2, -10.3, 22.0, 1.1, -25, zw, "小鱼三"), (3, 9.3, 23.4, 1.6, 12, ze, "海星"),
                                        (1, 11.0, 21.8, 1.1, 130, ze, "小海龟")):
        u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
        o = plane("马赛克拼画_" + nm, cx, cy, z + 0.004, sz, sz, M["medal"], uvr=(u0, v0, u0 + 0.5, v0 + 0.5), rot=rz)
        R.T(o, role="floor", label_zh="池底马赛克拼画（%s）" % nm, room="RF_POOLDECK")
    x0, y0, x1, y1 = R.POOL_IN
    for size, loc in (((x1 - x0, 0.006, 0.12), (0, y0 + 0.003, R.WZ - 0.16)), ((0.006, y1 - y0, 0.12), (x0 + 0.003, (y0 + y1) / 2, R.WZ - 0.16)),
                      ((0.006, y1 - y0, 0.12), (x1 - 0.003, (y0 + y1) / 2, R.WZ - 0.16))):
        o = kit.box(size, loc, None, M["navy"], R.P + "水线砖", anchor="bottom")
        R.T(o, role="trim", label_zh="水线深蓝瓷砖", room="RF_POOLDECK")
    # 池沿石灰石收边（贴在平台面上 5 mm，不抬高任何护栏脚下的站面超过 5 mm）
    FZ = R.FZ
    for poly in (R.rect(-13.0, 20.05, -8.85, 20.4), R.rect(-7.15, 20.05, 7.15, 20.4), R.rect(8.85, 20.05, 13.0, 20.4),
                 R.rect(-13.35, 20.05, -13.0, 24.8), R.rect(13.0, 20.05, 13.35, 24.8)):
        o = kit.extrude_polygon(poly, FZ, FZ + 0.005, R.LIME, R.P + "池沿收边")
        R.T(o, role="floor", label_zh="石灰石池沿收边", room="RF_POOLDECK")
    ducks_and_floats()
    kit.use(R.ROOT_COLL)


# =========================================================================== 家具（西、东平台）
def drink(x, y, z, juice="juice", slice_=True, name="果汁杯"):
    glass = kit.lathe([(0, 0), (0.028, 0.0), (0.030, 0.008), (0.038, 0.13), (0.035, 0.13), (0.028, 0.012), (0, 0.012)], 12,
                      (0, 0, 0), mat=R.GLASS, name=R.P + name + "壳")
    liq = kit.cylinder(0.0285, 0.085, (0, 0, 0.013), mat=M[juice], name=R.P + name + "汁", segments=10, r_top=0.033)
    straw = R.rod((0.0, 0.0, 0.03), (0.035, 0.01, 0.20), 0.0045, M["straw"], name + "吸管", seg=6)
    ps = [glass, liq, straw]
    if slice_:
        ps.append(kit.cylinder(0.030, 0.007, (-0.036, -0.004, 0.128), (90, 0, 0), M["orange"], R.P + name + "橙片", segments=12))
    o = R.join(ps, name)
    o.location = (x, y, z)
    R.T(o, role="furniture", label_zh="鲜榨果汁", float_ok=True, x_grab=True)
    return o


def stool(x, y, i):
    ps = [kit.cylinder(0.17, 0.04, (0, 0, 0.62), mat=M["teak"], name=R.P + "吧凳面", segments=20),
          sup("吧凳垫", 0.16, 0.16, 0.035, M["piping"], e1=0.7, e2=1.0, nu=20, nv=6, loc=(0, 0, 0.69))]
    ps[1].data.transform(ps[1].matrix_basis)
    ps[1].matrix_basis = Matrix.Identity(4)
    for a in (45, 135, 225, 315):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        ps.append(R.rod((0.17 * c, 0.17 * s, 0.0), (0.11 * c, 0.11 * s, 0.62), 0.018, M["teak"], "吧凳腿", seg=8))
    ring = [(0.148 * math.cos(2 * math.pi * k / 24), 0.148 * math.sin(2 * math.pi * k / 24), 0.22) for k in range(24)]
    ps.append(tube("吧凳脚圈", ring, 0.010, R.BRASS, seg=6, closed=True))
    o = R.join(ps, "吧凳_%d" % i)
    o.location = (x, y, R.FZ)
    furn(o, "吧凳", collide=True, x_sit=True)


def bar():
    FZ = R.FZ
    x, y = 10.2, 17.25
    ps = [kit.box((1.56, 0.40, 0.95), (x, y + 0.02, FZ), None, M["teak"], R.P + "吧台身", anchor="bottom")]
    for i in range(19):
        ps.append(kit.box((0.055, 0.03, 0.86), (x - 0.75 + 0.0833 * i, y - 0.19, FZ + 0.05), None, M["teak"],
                          R.P + "吧台竖条", anchor="bottom"))
    o = R.join(ps, "果汁吧台")
    furn(o, "果汁小吧台", collide=True, clickable=True, room="RF_DECK_E")
    top = kit.beveled_box((1.72, 0.58, 0.05), (x, y, FZ + 0.95), None, R.LIME, R.P + "吧台石面", anchor="bottom", width=0.012)
    R.T(top, role="furniture", label_zh="石灰石台面", collide=True)
    z = FZ + 1.0
    # 果汁壶
    pit = kit.lathe([(0, 0), (0.062, 0), (0.078, 0.06), (0.066, 0.17), (0.075, 0.23), (0.07, 0.23), (0.060, 0.17), (0.070, 0.06),
                     (0.056, 0.012), (0, 0.012)], 20, (0, 0, 0), mat=R.GLASS, name=R.P + "果汁壶壳")
    liq = kit.lathe([(0, 0.013), (0.054, 0.013), (0.067, 0.06), (0.060, 0.15), (0, 0.15)], 18, (0, 0, 0), mat=M["juice"],
                    name=R.P + "果汁壶汁")
    hd = tube("果汁壶把", [(0.07, 0, 0.20), (0.125, 0, 0.18), (0.13, 0, 0.09), (0.075, 0, 0.055)], 0.010, R.GLASS, seg=6)
    p = R.join([pit, liq, hd], "果汁壶")
    p.location = (x - 0.45, y, z)
    R.T(p, role="furniture", label_zh="果汁壶", float_ok=True)
    for i, (dx, dy, j) in enumerate(((-0.22, -0.12, "juice"), (-0.08, -0.14, "juice_r"), (0.06, -0.11, "juice"))):
        drink(x + dx, y + dy, z, j, name="果汁杯_%d" % i)
    # 果盘
    bowl = kit.lathe([(0, 0), (0.08, 0), (0.17, 0.07), (0.175, 0.085), (0.158, 0.085), (0.075, 0.018), (0, 0.018)], 40, (0, 0, 0),
                     mat=M["ceramic"], name=R.P + "果盘碗")
    fr = [bowl]
    for i, (dx, dy, dz, m_) in enumerate(((0.0, 0.0, 0.065, "orange"), (0.085, 0.02, 0.085, "orange"), (-0.08, 0.04, 0.085, "lemon"),
                                          (-0.02, -0.085, 0.085, "orange"), (0.04, 0.08, 0.09, "lemon"), (0.0, 0.01, 0.14, "lemon"))):
        s = sup("果子", 0.046, 0.046, 0.044, M[m_], e1=1, e2=1, nu=12, nv=7, loc=(dx, dy, dz))
        s.data.transform(s.matrix_basis)
        s.matrix_basis = Matrix.Identity(4)
        fr.append(s)
    b = R.join(fr, "水果盘")
    b.location = (x + 0.48, y + 0.02, z)
    R.T(b, role="furniture", label_zh="水果盘", float_ok=True)
    # 价牌
    brd = kit.beveled_box((0.40, 0.025, 0.14), (x + 0.20, y + 0.12, z + 0.012), None, M["teak"], R.P + "果汁牌板", anchor="bottom",
                          width=0.004)
    R.T(brd, role="furniture", label_zh="果汁小牌", float_ok=True)
    drop(brd)
    juice_sign((x + 0.20, y + 0.12 - 0.0145, z + 0.012 + 0.07), drop)
    stool(9.75, 16.55, 0)
    stool(10.65, 16.55, 1)


# 「鲜榨果汁」的轮廓：站酷快乐体（ZCOOL KuaiLe，OFL 许可可商用），单位 em，原点在整行正中。
# 直接写在脚本里，建的时候不读任何字体文件，哪台机器建出来字形都一样。
JUICE_RINGS = [[[-1.482,0.192],[-1.436,0.202],[-1.378,0.152],[-1.406,-0.185],[-1.452,-0.227],[-1.703,-0.232],[-1.751,-0.192],[-1.806,0.162],[-1.713,0.175],[-1.708,0.144],[-1.61,0.165],[-1.563,0.24],[-1.67,0.237],[-1.701,0.184],[-1.782,0.233],[-1.667,0.428],[-1.586,0.38],[-1.614,0.333],[-1.478,0.337],[-1.437,0.264]],[[-1.282,0.238],[-1.367,0.342],[-1.293,0.402],[-1.21,0.298]],[[-1.114,-0.279],[-1.117,-0.428],[-1.211,-0.427],[-1.209,-0.293],[-1.365,-0.316],[-1.378,-0.223],[-1.207,-0.197],[-1.205,-0.074],[-1.34,-0.083],[-1.346,0.012],[-1.203,0.021],[-1.201,0.134],[-1.337,0.123],[-1.346,0.217],[-1.183,0.231],[-1.075,0.397],[-0.995,0.345],[-1.062,0.241],[-0.978,0.248],[-0.971,0.154],[-1.106,0.142],[-1.108,0.027],[-1.003,0.034],[-0.997,-0.06],[-1.11,-0.068],[-1.112,-0.183],[-0.946,-0.158],[-0.932,-0.252]],[[-1.539,0.083],[-1.534,0.035],[-1.482,0.045],[-1.478,0.097]],[[-1.686,0.005],[-1.626,0.017],[-1.631,0.063],[-1.693,0.05]],[[-1.496,-0.133],[-1.49,-0.053],[-1.523,-0.06],[-1.514,-0.134]],[[-1.663,-0.137],[-1.609,-0.136],[-1.616,-0.078],[-1.671,-0.089]],[[-1.762,-0.405],[-1.776,-0.313],[-1.406,-0.257],[-1.391,-0.351]],[[-0.574,0.285],[-0.53,0.339],[-0.335,0.349],[-0.345,0.392],[-0.254,0.415],[-0.24,0.354],[-0.059,0.364],[-0.009,0.316],[-0.01,0.21],[-0.104,0.211],[-0.104,0.267],[-0.473,0.247],[-0.466,0.199],[-0.559,0.185]],[[-0.845,0.201],[-0.749,0.202],[-0.754,0.385],[-0.66,0.389],[-0.654,0.204],[-0.584,0.205],[-0.583,0.11],[-0.651,0.109],[-0.65,0.079],[-0.55,-0.025],[-0.616,-0.091],[-0.646,-0.061],[-0.635,-0.414],[-0.73,-0.416],[-0.739,-0.119],[-0.799,-0.325],[-0.889,-0.299],[-0.771,0.108],[-0.844,0.107]],[[-0.238,0.157],[-0.178,0.23],[-0.021,0.101],[-0.081,0.027]],[[-0.535,0.104],[-0.396,0.227],[-0.334,0.156],[-0.473,0.034]],[[-0.559,-0.095],[-0.373,0.08],[-0.308,0.011],[-0.341,-0.019],[-0.045,0.01],[-0.036,-0.084],[-0.324,-0.113],[-0.323,-0.149],[-0.075,-0.129],[-0.068,-0.223],[-0.32,-0.243],[-0.319,-0.27],[-0.083,-0.284],[-0.088,-0.378],[-0.316,-0.364],[-0.314,-0.414],[-0.409,-0.416],[-0.419,-0.092],[-0.495,-0.164]],[[0.415,-0.143],[0.316,-0.157],[0.37,-0.228],[0.144,-0.403],[0.086,-0.328],[0.303,-0.159],[0.132,-0.183],[0.119,-0.09],[0.41,-0.048],[0.408,0.0],[0.205,-0.01],[0.155,0.034],[0.151,0.095],[0.112,0.089],[0.097,0.183],[0.144,0.191],[0.135,0.338],[0.18,0.388],[0.721,0.403],[0.769,0.352],[0.744,0.058],[0.699,0.014],[0.501,0.004],[0.503,-0.035],[0.796,0.007],[0.809,-0.088],[0.509,-0.13],[0.522,-0.37],[0.427,-0.375]],[[0.238,0.206],[0.396,0.233],[0.394,0.272],[0.487,0.277],[0.488,0.248],[0.581,0.264],[0.597,0.17],[0.493,0.152],[0.496,0.1],[0.652,0.108],[0.67,0.307],[0.232,0.294]],[[0.246,0.087],[0.403,0.095],[0.401,0.137],[0.244,0.111]],[[0.529,-0.21],[0.58,-0.13],[0.856,-0.306],[0.805,-0.386]],[[1.015,0.321],[1.074,0.395],[1.233,0.269],[1.174,0.195]],[[1.269,0.12],[1.479,0.141],[1.476,0.389],[1.571,0.39],[1.573,0.151],[1.796,0.174],[1.806,0.08],[1.574,0.056],[1.58,-0.395],[1.486,-0.396],[1.48,0.046],[1.279,0.026]],[[0.979,-0.358],[1.13,-0.016],[0.975,0.114],[1.035,0.186],[1.218,0.032],[1.23,-0.023],[1.065,-0.395]]]
JUICE_EM = 0.080


def juice_sign(loc, drop):
    cu = bpy.data.curves.new(R.P + "果汁字", "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    for ring in JUICE_RINGS:
        sp = cu.splines.new("POLY")
        sp.points.add(len(ring) - 1)
        for p, (u, v) in zip(sp.points, ring):
            p.co = (u * JUICE_EM, v * JUICE_EM, 0.0, 1.0)
        sp.use_cyclic_u = True
    tmp = bpy.data.objects.new("tmp_txt", cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    down = [f for f in bm.faces if f.normal.z < 0]
    if down:
        bmesh.ops.reverse_faces(bm, faces=down)          # 正面朝外（立起来以后朝南）
    bm.to_mesh(me)
    bm.free()
    me.name = R.P + "果汁字"
    me.materials.clear()
    me.materials.append(M["page"])
    t = bpy.data.objects.new(R.P + "果汁字", me)
    kit._coll(None).objects.link(t)
    t.location = loc
    t.rotation_euler = (math.radians(90), 0, 0)
    R.T(t, role="furniture", label_zh="小牌上的字：鲜榨果汁", float_ok=True)
    drop(t)
    NODEC.add(me.name)


def lantern(x, y, i):
    ps = [kit.box((0.19, 0.19, 0.02), (0, 0, 0.0), None, R.IRON, R.P + "灯笼底", anchor="bottom")]
    for sx in (-1, 1):
        for sy in (-1, 1):
            ps.append(kit.box((0.014, 0.014, 0.26), (sx * 0.08, sy * 0.08, 0.02), None, R.IRON, R.P + "灯笼柱", anchor="bottom"))
    ps.append(kit.cylinder(0.135, 0.07, (0, 0, 0.28), mat=R.IRON, name=R.P + "灯笼顶", segments=4, r_top=0.02))
    ps.append(kit.cylinder(0.038, 0.13, (0, 0, 0.02), mat=M["ceramic"], name=R.P + "蜡烛", segments=12))
    ps.append(sup("烛火", 0.015, 0.015, 0.03, M["candle"], e1=1, e2=1, nu=8, nv=5, loc=(0, 0, 0.18)))
    ps[-1].data.transform(ps[-1].matrix_basis)
    ps[-1].matrix_basis = Matrix.Identity(4)
    o = R.join(ps, "地灯笼_%d" % i)
    o.location = (x, y, R.FZ)
    furn(o, "地上的风灯", role="light_fixture", x_switch="lamp")


def sunhat(x, y, z):
    o = kit.lathe([(0.0, 0.0), (0.20, 0.0), (0.205, 0.012), (0.105, 0.018), (0.095, 0.085), (0.06, 0.105), (0.0, 0.11)], 24, (0, 0, 0),
                  mat=M["hat"], name=R.P + "草帽身")
    band = tube("草帽缎带", [(0.102 * math.cos(2 * math.pi * i / 24), 0.102 * math.sin(2 * math.pi * i / 24), 0.032) for i in range(24)],
                0.012, M["ribbon"], seg=6, closed=True)
    h = R.join([o, band], "小草帽")
    h.location = (x, y, z)
    h.rotation_euler = (math.radians(9), math.radians(-6), 0.4)
    R.T(h, role="furniture", label_zh="小草帽", float_ok=True)
    drop(h)


def open_book(x, y, z, rz):
    ps = []
    for sx in (-1, 1):
        ps.append(kit.box((0.15, 0.21, 0.006), (sx * 0.076, 0, 0.004), (0, sx * 6, 0), M["book"], R.P + "书皮页"))
        ps.append(kit.box((0.14, 0.20, 0.012), (sx * 0.072, 0, 0.013), (0, sx * 6, 0), M["page"], R.P + "书内页"))
        for k in range(7):
            ps.append(kit.box((0.10, 0.006, 0.001), (sx * 0.072, -0.065 + 0.021 * k, 0.0198 + 0.0 * k), (0, sx * 6, 0), M["black"],
                              R.P + "书字行"))
    o = R.join(ps, "翻开的书")
    place(o, (x, y, z), rz)
    R.T(o, role="furniture", label_zh="翻开的书", float_ok=True)
    drop(o)


def sunglasses(x, y, z, rz):
    ps = []
    for sx in (-1, 1):
        ring = [(sx * 0.036 + 0.028 * math.cos(2 * math.pi * i / 16), 0.022 * math.sin(2 * math.pi * i / 16), 0.006) for i in range(16)]
        ps.append(tube("墨镜框", ring, 0.004, M["ribbon"], seg=5, closed=True))
        ps.append(kit.cylinder(0.026, 0.002, (sx * 0.036, 0, 0.004), mat=M["black"], name=R.P + "墨镜片", segments=14))
        ps.append(R.rod((sx * 0.066, 0, 0.006), (sx * 0.070, -0.11, 0.008), 0.0035, M["ribbon"], "墨镜腿", seg=5))
    ps.append(R.rod((-0.012, 0.006, 0.006), (0.012, 0.006, 0.006), 0.003, M["ribbon"], "墨镜梁", seg=5))
    o = R.join(ps, "墨镜")
    place(o, (x, y, z), rz)
    R.T(o, role="furniture", label_zh="墨镜", float_ok=True)
    drop(o)


def flipflops(x, y, rz):
    ps = []
    for sx in (-1, 1):
        s = sup("拖鞋底", 0.048, 0.112, 0.012, M["float_c"], e1=0.4, e2=0.75, nu=18, nv=5, loc=(sx * 0.075, sx * 0.02, 0.012))
        s.data.transform(s.matrix_basis)
        s.matrix_basis = Matrix.Identity(4)
        ps.append(s)
        cx, cy = sx * 0.075, sx * 0.02
        ps.append(tube("拖鞋带", [(cx - 0.04, cy, 0.022), (cx, cy + 0.05, 0.046), (cx + 0.04, cy, 0.022)], 0.006, M["float_b"], seg=5))
    o = R.join(ps, "人字拖")
    place(o, (x, y, R.FZ), rz)
    R.T(o, role="furniture", label_zh="小人字拖", float_ok=True)
    drop(o)


def melon_plate(x, y, z):
    plate = kit.lathe([(0, 0), (0.09, 0), (0.135, 0.022), (0.128, 0.024), (0.085, 0.008), (0, 0.008)], 40, (0, 0, 0), mat=M["ceramic"],
                      name=R.P + "瓜盘")
    ps = [plate]
    for k, (dx, dy, rz) in enumerate(((-0.05, 0.02, 20), (0.02, -0.03, -35), (0.055, 0.04, 75))):
        for nm, rad, zz, th, m_ in (("皮", 0.075, 0.009, 0.026, "rind"), ("瓤", 0.064, 0.0095, 0.027, "melon")):
            pts = [(0, 0)] + [(rad * math.cos(a), rad * math.sin(a)) for a in [math.pi * (0.25 + 0.5 * i / 8) for i in range(9)]]
            w = kit.extrude_polygon(pts, 0, th, M[m_], R.P + "西瓜" + nm)
            w.data.transform(w.matrix_basis)
            w.matrix_basis = Matrix.Translation((dx, dy - 0.03, zz)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
            w.data.transform(w.matrix_basis)
            w.matrix_basis = Matrix.Identity(4)
            ps.append(w)
    o = R.join(ps, "西瓜盘")
    o.location = (x, y, z)
    R.T(o, role="furniture", label_zh="吃了一半的西瓜", float_ok=True)
    drop(o)


def furniture():
    k = kit.collection(R.P + "家具", R.CODE)
    kit.use(k)
    FZ = R.FZ
    base = lounger_mesh()
    # (x, y, 朝向, 毛巾配色, 毛巾 y 段)
    spots = [(-11.63, 12.75, 0, 0, (0.30, 0.82)), (-10.05, 12.75, 0, 1, (0.55, 1.0)), (-11.63, 16.25, 0, 2, (0.05, 0.62)),
             (-10.05, 16.25, 0, 3, (0.45, 0.92)), (-8.45, 12.0, 0, 2, (0.5, 0.95)), (-8.45, 14.65, 0, 0, (0.15, 0.7))]
    for i, (x, y, rz, band, (a, b)) in enumerate(spots):
        o = base if i == 0 else kit.dup(base)
        if i:
            o.data = base.data.copy()                           # 每张躺椅单独一个节点
        place(o, (x, y, FZ), rz)
        furn(o, "软垫躺椅", collide=True, room="RF_DECK_W", x_sit=True)
        t = towel("躺椅毛巾_%d" % i, band, a, b, 300 + i)
        place(t, (x, y, FZ), rz)
        R.T(t, role="furniture", label_zh="搭着的毛巾", float_ok=True)
    for x, y in ((-10.84, 11.95), (-10.84, 15.55), (-9.2, 13.6)):
        o = R.table_small((x, y))
        MOVABLE.append(o)
    drink(-10.92, 12.02, FZ + 0.50, "juice", name="边几果汁_0")
    drink(-10.74, 11.86, FZ + 0.50, "juice_r", name="边几果汁_1")
    melon_plate(-10.84, 15.55, FZ + 0.50)
    drink(-9.14, 13.66, FZ + 0.50, "juice", name="边几果汁_2")
    sunglasses(-9.28, 13.52, FZ + 0.50, 35)
    sunhat(-10.07, 13.15, FZ + 0.47)
    open_book(-11.60, 16.6, FZ + 0.475, 15)
    flipflops(-10.84, 13.45, -20)
    flipflops(-9.3, 16.9, 140)
    for i, (x, y) in enumerate(((-8.45, 16.72),)):
        o = R.parasol((x, y), 1.0, "RF_DECK_W")
        MOVABLE.append(o)
    # 花盆和树（名字沿用旧花箱：花箱_西_0…3、花箱_东_0…3）
    plan_ = [("花箱_西_0", -7.38, 9.05, "olive"), ("花箱_西_1", -7.25, 7.48, "boug"), ("花箱_西_2", -7.42, 6.70, "olive"),
             ("花箱_西_3", -7.25, 8.26, "boug"), ("花箱_东_0", 7.3, 12.65, "boug"), ("花箱_东_1", 7.3, 16.68, "olive"),
             ("花箱_东_2", 9.7, 11.7, "boug"), ("花箱_东_3", 12.15, 11.7, "olive"),
             ("花盆_西北角", -12.15, 17.55, "olive"), ("花盆_西躺椅旁", -12.15, 14.9, "boug"),
             ("花盆_东北角", 12.15, 17.45, "boug")]
    for i, (nm, x, y, kind) in enumerate(plan_):
        pot(nm, x, y, kind)
        if kind == "boug":
            petals("落花_%d" % i, x, y, 700 + i)
        tree("花树_" + nm.split("_", 1)[1], x, y, kind, 500 + i * 7, big=1.12 if "角" in nm else 1.0)
    for i, (x, y) in enumerate(((-12.15, 10.7), (-6.75, 15.65), (7.30, 15.98), (12.2, 13.0))):
        lantern(x, y, i)
    # 东平台餐桌（照旧位置）
    tx, ty = 10.9, 14.3
    tt = kit.beveled_box((2.4, 1.0, 0.045), (0, 0, FZ + 0.71), None, M["teak"], R.P + "餐桌面", anchor="bottom", width=0.012)
    legs = [kit.beveled_box((0.08, 0.08, 0.71), (dx, dy, FZ), None, M["teak"], R.P + "餐桌腿", anchor="bottom", width=0.008)
            for dx in (-1.1, 1.1) for dy in (-0.4, 0.4)]
    ap = kit.box((2.2, 0.06, 0.08), (0, 0.0, FZ + 0.62), None, M["teak"], R.P + "餐桌横撑")
    runner = kit.box((2.42, 0.34, 0.004), (0, 0, FZ + 0.755), None, M["piping"], R.P + "桌旗")
    tb = R.join([tt, ap, runner] + legs, "户外餐桌")
    tb.location = (tx, ty, 0)
    furn(tb, "户外餐桌（6 人）", collide=True, clickable=True, room="RF_DECK_E")
    ch = R.dining_chair()
    first = True
    for dx in (-0.75, 0.0, 0.75):
        for sy, rz in ((-0.78, 180), (0.78, 0)):
            if first:
                first = False
                ch.location = (tx + dx, ty + sy, 0)
                ch.rotation_euler = (0, 0, math.radians(rz))
                MOVABLE.append(ch)
                continue
            MOVABLE.append(kit.dup(ch, (tx + dx, ty + sy, 0), rz))
    for i, (dx, dy, j) in enumerate(((-0.7, -0.25, "juice"), (0.05, 0.28, "juice_r"), (0.75, -0.22, "juice"))):
        drink(tx + dx, ty + dy, FZ + 0.76, j, name="餐桌果汁_%d" % i)
    melon_plate(tx + 0.25, ty - 0.05, FZ + 0.76)
    o = R.parasol((tx - 1.55, ty), 1.1, "RF_DECK_E")
    MOVABLE.append(o)
    bar()
    cr = R.bx((0.09, 0.03, 0.14), (0.95, 5.315, FZ + 1.35), R.IRON, "门楼塔门禁读卡器", anchor="bottom", role="wall_mounted",
              label_zh="刷卡门禁（大人刷卡）", room="RF_DECK_S")
    for i, (x, y) in enumerate(((-12.55, 10.3), (-12.55, 17.0), (-7.0, 6.45), (6.80, 6.45), (12.55, 12.4), (12.55, 16.4))):
        b = kit.cylinder(0.06, 0.28, (x, y, FZ), mat=R.IRON, name=R.P + "庭院矮灯", segments=36)
        g = kit.cylinder(0.055, 0.06, (x, y, FZ + 0.20), mat=R.LAMP, name=R.P + "庭院矮灯罩", segments=36)
        o = R.join([b, g], "庭院矮灯_%d" % i)
        R.T(o, role="light_fixture", label_zh="平台矮地灯", x_switch="lamp")
        MOVABLE.append(o)
        kit.light("point", (x, y, FZ + 0.24), 12, 2700, size=0.03, name=R.P + "矮灯光_%d" % i)
    R.dev("平台家具花盆离女儿墙、泳池围栏、采光井栏杆都 ≥1.2 m（x_r5_clearance 逐件量）；矮地灯高降到 0.28")
    kit.use(R.ROOT_COLL)


def observatory():
    k = kit.collection(R.P + "观星装饰", R.CODE)
    kit.use(k)
    o = plane("观星台星图地画", 1.45, 1.9, 18.0 + 0.004, 3.1, 3.1, M["sky"])
    R.T(o, role="floor", label_zh="地上的星图（认星座用）", room="RF_GATE")
    kit.use(R.ROOT_COLL)


# =========================================================================== 量离护栏
def clearance():
    bpy.context.view_layer.update()
    segs = {"西女儿墙": ((-13.85, 5.15), (-13.85, 24.85)), "东女儿墙": ((13.85, 5.15), (13.85, 24.85)),
            "南女儿墙": ((-13.85, 5.15), (13.85, 5.15)), "泳池围栏": ((-13.85, 19.2), (13.85, 19.2)),
            "采光井南": ((-13.845, 6.0), (-9.0, 6.0)), "采光井东": ((-9.0, 6.0), (-9.0, 9.0)),
            "采光井北": ((-13.845, 9.0), (-9.0, 9.0))}
    out = {}
    worst = 99.0
    for o in MOVABLE:
        if o.name not in bpy.data.objects:
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)
        best, who = 99.0, ""
        for nm, ((ax, ay), (bx_, by_)) in segs.items():
            sx0, sx1, sy0, sy1 = min(ax, bx_), max(ax, bx_), min(ay, by_), max(ay, by_)
            d = math.hypot(max(sx0 - x1, x0 - sx1, 0.0), max(sy0 - y1, y0 - sy1, 0.0))
            if d < best:
                best, who = d, nm
        out[o.name] = [round(best, 3), who]
        worst = min(worst, best)
    bad = {k: v for k, v in out.items() if v[0] < 1.2}
    kit.log("家具花盆离护栏/女儿墙：%d 件，最近 %.3f m，不到 1.2 的 %d 件 %s" % (len(out), worst, len(bad), bad))
    return dict(n=len(out), min_m=round(worst, 3), below_1_2=bad, items=out)


# =========================================================================== 手机版
def slim_web(coll):
    """网页档省包：法线、粗糙度图减半，库里两套地面的颜色图收到 1K。高精 .blend 在这之前已经存好。"""
    imgs = set()
    for o in kit._objs(coll):
        if o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.node_tree:
                    imgs.update(nd.image for nd in m_.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image)
    for im in imgs:
        w, h = im.size
        nm = im.name.lower()
        aux = any(k in nm for k in ("_法", "_糙", "法线", "normal", "rough"))
        floor = nm.startswith(("rock_tile_floor_color", "smooth_concrete_floor_color"))
        if (aux and min(w, h) >= 256) or (floor and w > 1024):
            im.scale(w // 2, h // 2)
    for im in imgs:                                         # 网页包超 3.0 MB：占地方最大的几张再减半（计划：超了先降贴图档）
        nm = (os.path.basename(im.filepath_raw.replace("\\", "/")) or im.name).lower()   # 按文件名认，工程里的图名带前缀
        cap = 512 if nm.startswith(("rock_tile_floor_color", "smooth_concrete_floor_color", "深灰马赛克_1m", "池底拼画_图集")) \
            else 256 if nm.startswith(("rock_tile_floor_normal", "蓝马赛克_法")) else 0
        while cap and im.size[0] > cap:
            im.scale(im.size[0] // 2, im.size[1] // 2)


def mobile(coll):
    """删小物件；叶片卡抽掉 55%、剩下的放大。"""
    names = set()
    for o in MOB_DROP:
        try:
            names.add(o.name)
        except ReferenceError:
            pass
    n = 0
    for o in list(kit._objs(coll)):
        if o.name in names:
            bpy.data.objects.remove(o, do_unlink=True)
            n += 1
    done = set()
    for o in kit._objs(coll):
        if o.type != "MESH" or o.data.name not in FOLIAGE or o.data.name in done:
            continue
        done.add(o.data.name)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        leaf_i = [i for i, m_ in enumerate(o.data.materials) if m_ and m_.name == "ROOF_花叶"]
        cardf = [f for f in bm.faces if f.material_index in leaf_i]
        seen, kill, bark_tris = set(), [], 0
        for f in bm.faces:                                  # 树干只留主干，细枝删掉
            if f in seen or f.material_index in leaf_i:
                continue
            stack, isl = [f], []
            seen.add(f)
            while stack:
                g = stack.pop()
                isl.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen:
                            seen.add(h)
                            stack.append(h)
            if len(isl) >= 10:
                bark_tris += sum(len(g.verts) - 2 for g in isl)
            else:
                kill += isl
        r = random.Random(9)
        keep = min(len(cardf), max(0, (296 - bark_tris) // 2))
        kept = set(r.sample(range(len(cardf)), keep))
        for i, f in enumerate(cardf):
            if i not in kept:
                kill.append(f)
            else:
                c = sum((v.co for v in f.verts), Vector()) / len(f.verts)
                for v in f.verts:
                    v.co = c + (v.co - c) * 2.1
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    done = set()
    for o in kit._objs(coll):                                # 护栏竖杆手机版换成外切方柱、去掉两头看不见的盖：
        if o.type != "MESH" or "护栏_竖杆" not in o.data.name or o.data.name in done:   # 根数和高度不变，缝只窄不宽
            continue
        done.add(o.data.name)
        co = [v.co.copy() for v in o.data.vertices]
        rr = max(math.hypot(c.x, c.y) for c in co)
        z0, z1 = min(c.z for c in co), max(c.z for c in co)
        bm = bmesh.new()
        lo = [bm.verts.new((sx * rr, sy * rr, z0)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        hi = [bm.verts.new((v.co.x, v.co.y, z1)) for v in lo]
        for i in range(4):
            bm.faces.new((lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]))
        bm.to_mesh(o.data)
        bm.free()
    cup = re.compile(r"^ROOF_(果汁杯|边几果汁|餐桌果汁)_\d+$")
    for o in kit._objs(coll):                                # 果汁杯手机版换十棱简杯（28 三角），一杯不少
        if o.type != "MESH" or not cup.match(o.name):
            continue
        juice = next((m_ for m_ in o.data.materials if m_ and "汁" in m_.name), o.data.materials[0])
        bm = bmesh.new()
        ring = [(math.cos(math.tau * i / 10), math.sin(math.tau * i / 10)) for i in range(10)]
        lo = [bm.verts.new((0.030 * c, 0.030 * s_, 0.0)) for c, s_ in ring]
        hi = [bm.verts.new((0.038 * c, 0.038 * s_, 0.13)) for c, s_ in ring]
        for i in range(10):
            bm.faces.new((lo[i], lo[(i + 1) % 10], hi[(i + 1) % 10], hi[i]))
        bm.faces.new(hi)
        me = bpy.data.meshes.new(o.data.name + "_简")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(juice)
        o.data = me
    for o in kit._objs(coll):                                # 落花手机版三片留一片
        if o.type != "MESH" or "落花" not in o.data.name:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for i, f in enumerate(bm.faces) if i % 3], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    for o in kit._objs(coll):                                # 手机档不带法线、粗糙度图（计划 2.7 甲第 3 条准许）
        if o.type != "MESH":
            continue
        for m_ in o.data.materials:
            if not m_ or not m_.node_tree:
                continue
            for bs in (n_ for n_ in m_.node_tree.nodes if n_.type == "BSDF_PRINCIPLED"):
                for key in ("Normal", "Roughness"):
                    sock = bs.inputs[key]
                    if sock.is_linked:
                        for lk in list(sock.links):
                            m_.node_tree.links.remove(lk)
                        if key == "Roughness" and abs(sock.default_value - 0.5) < 1e-4:
                            sock.default_value = 0.8
    imgs = set()                                             # 手机档贴图减半（高精 .blend 已经存过，不受影响）
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        for m_ in o.data.materials:
            if m_ and m_.node_tree:
                imgs.update(nd.image for nd in m_.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image)
    for im in imgs:
        w, h = im.size
        if min(w, h) >= 128:
            im.scale(w // 2, h // 2)
    return n

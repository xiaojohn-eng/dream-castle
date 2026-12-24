# -*- coding: utf-8 -*-
"""F1A_tex.py —— 餐厨组第 5 版自做贴图（颜色 / 法线 / 粗糙度）。
用 装了 numpy、Pillow 的 python3 跑（有 numpy、PIL）：python F1A_tex.py
写到 blender/out/F1A_tex/。全部程序生成，本项目自建，无外部版权。"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "out", "F1A_tex")
os.makedirs(OUT, exist_ok=True)
FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
RNG = np.random.default_rng(7)


def noise(size, cells, seed):
    """周期值噪声 0..1（可平铺）。"""
    r = np.random.default_rng(seed)
    g = r.random((cells, cells))
    t = np.arange(size) / size * cells
    i0 = np.floor(t).astype(int) % cells
    i1 = (i0 + 1) % cells
    f = t - np.floor(t)
    f = f * f * (3 - 2 * f)
    a = g[i0][:, i0] * (1 - f)[None, :] + g[i0][:, i1] * f[None, :]
    b = g[i1][:, i0] * (1 - f)[None, :] + g[i1][:, i1] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]


def fbm(size, cells, seed, octv=4, gain=0.55):
    s, amp, tot = 0.0, 1.0, 0.0
    for o in range(octv):
        c = min(cells * 2 ** o, size)
        s = s + noise(size, c, seed + o * 31) * amp
        tot += amp
        amp *= gain
    return s / tot


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def fill(size, h):
    return np.ones((size, size, 3)) * rgb(h)


def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def save(name, col=None, height=None, rough=None, strength=2.0, alpha=None):
    if col is not None:
        arr = np.clip(col, 0, 255).astype(np.uint8)
        if alpha is not None:
            a = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
            Image.fromarray(np.dstack([arr, a]), "RGBA").save(os.path.join(OUT, name + "_c.png"))
        else:
            Image.fromarray(arr, "RGB").save(os.path.join(OUT, name + "_c.jpg"), quality=88)
    if height is not None:
        h = height.astype(float)
        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
        dr = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
        n = np.dstack([-dx, dr, np.ones_like(h)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8), "RGB").save(os.path.join(OUT, name + "_n.jpg"), quality=90)
    if rough is not None:
        g = (np.clip(rough, 0, 1) * 255).astype(np.uint8)
        Image.fromarray(np.dstack([g, g, g]), "RGB").save(os.path.join(OUT, name + "_r.jpg"), quality=85)


# ------------------------------------------------------------------ 凡尔赛拼花（一块 1.1 m）
def parquet():
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    px = 1.1 / S
    x, y = xx * px, yy * px
    fw = 0.085
    frame_v = ((x < fw) | (x > 1.1 - fw))
    frame_h = ((y < fw) | (y > 1.1 - fw)) & ~frame_v
    inside = ~(frame_v | frame_h)
    u = ((x - 0.55) + (y - 0.55)) / math.sqrt(2)
    v = ((x - 0.55) - (y - 0.55)) / math.sqrt(2)
    c = (1.1 - 2 * fw) / math.sqrt(2) / 3.0
    iu, iv = np.floor(u / c + 0.5).astype(int), np.floor(v / c + 0.5).astype(int)
    fu, fv = u / c + 0.5 - iu, v / c + 0.5 - iv
    par = (iu + iv) % 2 == 0
    k = np.where(par, np.floor(fv * 3), np.floor(fu * 3)).astype(int)
    across = np.where(par, fv * 3 - np.floor(fv * 3), fu * 3 - np.floor(fu * 3))
    along = np.where(par, u, v)
    plank = (iu * 37 + iv * 91 + k * 13) % 997
    plank = np.where(frame_v, 500 + (x > 0.55), plank)
    plank = np.where(frame_h, 600 + (y > 0.55), plank)
    along = np.where(frame_v, y, along)
    along = np.where(frame_h, x, along)
    cross = np.where(frame_v, x, np.where(frame_h, y, np.where(par, v, u)))
    tone = np.random.default_rng(3).random(1000)[plank % 1000]
    gr1 = noise(S, 8, 5)
    wav = gr1[(yy.astype(int)) % S, (xx.astype(int)) % S]
    grain = np.sin((cross * 620 + wav * 9 + tone * 40)) * 0.5 + 0.5
    grain2 = np.sin((cross * 190 + along * 3 + wav * 14 + tone * 17)) * 0.5 + 0.5
    base = mix(fill(S, "#A9733F"), fill(S, "#C99A64"), tone)
    base = mix(base, fill(S, "#7E5228"), np.clip(grain ** 6 * 0.55 + grain2 ** 4 * 0.28, 0, 1))
    base *= (0.94 + 0.12 * fbm(S, 6, 11))[..., None]
    # 缝
    e_in = np.minimum(np.minimum(across, 1 - across) * c / 3, np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv)) * c)
    e_fr = np.minimum(np.abs(x - fw), np.abs(x - (1.1 - fw)))
    e_fr = np.minimum(e_fr, np.where(frame_v, 9, np.minimum(np.abs(y - fw), np.abs(y - (1.1 - fw)))))
    edge = np.where(inside, np.minimum(e_in, e_fr), e_fr)
    edge = np.minimum(edge, np.minimum(np.minimum(x, 1.1 - x), np.minimum(y, 1.1 - y)))
    gap = np.clip(1 - edge / 0.0017, 0, 1)
    base = mix(base, fill(S, "#3D2814"), gap * 0.85)
    h = -gap * 1.0 + grain * 0.06
    rough = 0.24 + 0.14 * fbm(S, 9, 23) + gap * 0.4
    save("parquet", base, h, rough, strength=2.2)


# ------------------------------------------------------------------ 墙纸：暖米色暗花缎纹（0.62 m 一个花）
def damask():
    S = 768
    mk = Image.new("L", (S, S), 0)

    def motif(cx, cy, s):
        layer = Image.new("L", (S, S), 0)
        d = ImageDraw.Draw(layer)

        def leaf(x0, y0, ang, ln, wd):
            a = math.radians(ang)
            pts = []
            for i in range(13):
                t = i / 12
                w = math.sin(math.pi * t) * wd
                pts.append((x0 + math.cos(a) * ln * t - math.sin(a) * w, y0 + math.sin(a) * ln * t + math.cos(a) * w))
            for i in range(12, -1, -1):
                t = i / 12
                w = math.sin(math.pi * t) * wd * 0.35
                pts.append((x0 + math.cos(a) * ln * t + math.sin(a) * w, y0 + math.sin(a) * ln * t - math.cos(a) * w))
            d.polygon(pts, fill=255)

        for side in (-1, 1):
            def A(a):
                return a if side > 0 else 180 - a
            leaf(cx, cy + s * 0.55, A(-58), s * 0.62, s * 0.11)
            leaf(cx, cy + s * 0.25, A(-22), s * 0.5, s * 0.09)
            leaf(cx, cy - s * 0.05, A(-70), s * 0.55, s * 0.1)
            leaf(cx, cy + s * 0.75, A(12), s * 0.55, s * 0.1)
            leaf(cx, cy - s * 0.3, A(-35), s * 0.36, s * 0.07)
            for i in range(14):
                t = i / 13
                r = s * (0.5 + 0.22 * math.sin(t * math.pi * 1.6))
                px, py = cx + side * r * math.sin(t * 2.6), cy + s * 0.9 - t * s * 1.55
                rr = s * 0.03 * (1.25 - t * 0.6)
                d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=255)
        for i in range(9):
            a = -90 + (i - 4) * 24
            leaf(cx, cy - s * 0.42, a, s * (0.42 - abs(i - 4) * 0.028), s * 0.055)
        d.ellipse([cx - s * 0.09, cy - s * 0.5, cx + s * 0.09, cy - s * 0.32], fill=255)
        d.ellipse([cx - s * 0.05, cy + s * 0.5, cx + s * 0.05, cy + s * 0.75], fill=255)
        for dx in (-S, 0, S):
            for dy in (-S, 0, S):
                mk.paste(255, (dx, dy), layer)

    motif(S * 0.5, S * 0.5, S * 0.29)
    motif(0, 0, S * 0.29)
    m = np.array(mk.filter(ImageFilter.GaussianBlur(1.0)), float) / 255
    weave = noise(S, 256, 9) * 0.5 + noise(S, 128, 10) * 0.5
    col = mix(fill(S, "#E9DDC2"), fill(S, "#D3BD92"), m * 0.85)
    col *= (0.96 + 0.08 * weave)[..., None] * (0.97 + 0.06 * fbm(S, 4, 12))[..., None]
    save("damask", col, m * 0.7 + weave * 0.5, 0.78 - 0.33 * m, strength=1.6)


# ------------------------------------------------------------------ 漆面木（奶油色柜门、护墙板）：细刷痕
def paintwood(name, hexc, rough=0.36):
    S = 512
    streak = np.zeros((S, S))
    r = np.random.default_rng(21)
    col_n = r.random(S)
    streak = np.tile(col_n, (S, 1))
    streak = streak * 0.6 + np.tile(np.convolve(np.r_[col_n[-3:], col_n, col_n[:3]], np.ones(7) / 7, "same")[3:-3], (S, 1)) * 0.4
    wob = fbm(S, 6, 33)
    yy, xx = np.mgrid[0:S, 0:S]
    streak = streak[yy, (xx + (wob * 9).astype(int)) % S]
    col = fill(S, hexc) * (0.975 + 0.05 * streak)[..., None] * (0.975 + 0.05 * fbm(S, 3, 34))[..., None]
    save(name, col, streak * 0.8 + fbm(S, 40, 35) * 0.3, rough + 0.14 * (fbm(S, 12, 36) - 0.5) + 0.05 * streak, strength=0.55)


def plaster(name, hexc):
    S = 512
    a, b = fbm(S, 5, 41), fbm(S, 48, 43)
    col = fill(S, hexc) * (0.945 + 0.11 * a)[..., None] * (0.985 + 0.03 * b)[..., None]
    save(name, col, b * 1.0 + a * 1.5, 0.82 + 0.12 * (b - 0.5), strength=1.6)


# ------------------------------------------------------------------ 锤纹紫铜
def copper():
    S = 512
    r = np.random.default_rng(51)
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    n = 26
    h = np.zeros((S, S))
    best = np.full((S, S), 1e9)
    for j in range(n):
        for i in range(n):
            cx = (i + 0.5 * (j % 2) + r.uniform(-0.25, 0.25)) * S / n
            cy = (j + r.uniform(-0.25, 0.25)) * S / n
            x0, y0 = int(cx) - 30, int(cy) - 30
            ix = np.arange(x0, x0 + 60) % S
            iy = np.arange(y0, y0 + 60) % S
            dx = np.arange(x0, x0 + 60) - cx
            dy = np.arange(y0, y0 + 60) - cy
            d = np.sqrt(dx[None, :] ** 2 + dy[:, None] ** 2)
            sub = best[np.ix_(iy, ix)]
            best[np.ix_(iy, ix)] = np.minimum(sub, d)
    rad = S / n * 0.62
    h = np.clip(best / rad, 0, 1) ** 2
    pat = fbm(S, 5, 52)
    fine = fbm(S, 60, 53)
    col = mix(fill(S, "#C97F54"), fill(S, "#9C5B39"), np.clip((pat - 0.42) * 3.2, 0, 1))
    col = mix(col, fill(S, "#E5A578"), np.clip((fbm(S, 8, 54) - 0.55) * 3.0, 0, 1) * 0.7)
    col *= (0.93 + 0.12 * h + 0.05 * fine)[..., None]
    save("copper", col, h * 3.5, 0.17 + 0.25 * np.clip((pat - 0.45) * 2.5, 0, 1) + 0.05 * fine, strength=1.5)


# ------------------------------------------------------------------ 白色手工面包砖（0.6 m：15×7.5 cm）
def subway():
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    tw, th = S / 4, S / 8
    row = np.floor(yy / th).astype(int)
    xs = (xx + (row % 2) * tw / 2) % S
    colx = np.floor(xs / tw).astype(int)
    ex = np.minimum(xs % tw, tw - xs % tw)
    ey = np.minimum(yy % th, th - yy % th)
    e = np.minimum(ex, ey)
    grout = np.clip(1 - (e - 1.8) / 1.5, 0, 1)
    bevel = np.clip(e / 16, 0, 1)
    tone = np.random.default_rng(61).random(64)[(row * 7 + colx * 3) % 64]
    col = mix(fill(S, "#EFEBE0"), fill(S, "#FBF9F2"), tone)
    col *= (0.98 + 0.04 * fbm(S, 10, 62))[..., None]
    col = mix(col, fill(S, "#BDB4A2"), grout)
    h = bevel * 2.6 - grout * 1.2 + fbm(S, 14, 63) * 1.1
    save("subway", col, h, 0.1 + 0.06 * fbm(S, 20, 64) + grout * 0.7, strength=1.3)


# ------------------------------------------------------------------ 厨房地：米白 + 鼠尾草灰大理石方砖（0.8 m = 2×2 块）
def kfloor():
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    half = S / 2
    ch = ((xx // half) + (yy // half)) % 2 == 0
    w = fbm(S, 5, 71)
    w2 = fbm(S, 10, 72)
    vein = 1 - np.abs(np.sin((xx / S * 3 + yy / S * 2) * math.pi * 2 + w * 14))
    vein = np.clip(vein, 0, 1) ** 14
    vein2 = np.clip(1 - np.abs(np.sin((xx / S * 2 - yy / S * 5) * math.pi * 2 + w2 * 11)), 0, 1) ** 24
    light = mix(fill(S, "#EDE4D2"), fill(S, "#BFB19A"), vein * 0.6 + vein2 * 0.35)
    dark = mix(fill(S, "#A8B19C"), fill(S, "#E3E6DA"), vein * 0.55 + vein2 * 0.35)
    col = np.where(ch[..., None], light, dark) * (0.93 + 0.14 * fbm(S, 8, 73))[..., None]
    e = np.minimum(np.minimum(xx % half, half - xx % half), np.minimum(yy % half, half - yy % half))
    grout = np.clip(1 - (e - 1.2) / 1.2, 0, 1)
    col = mix(col, fill(S, "#8F8674"), grout)
    save("kfloor", col, -grout * 1.5 + np.clip(e / 8, 0, 1) * 0.6 + w2 * 0.2, 0.2 + 0.12 * w2 + grout * 0.6, strength=1.6)


# ------------------------------------------------------------------ 吃的
def crust():
    S = 512
    a, b, c = fbm(S, 7, 81), fbm(S, 26, 82), fbm(S, 90, 83)
    col = mix(fill(S, "#E8C382"), fill(S, "#B87430"), np.clip((a - 0.35) * 2.4, 0, 1))
    col = mix(col, fill(S, "#7C4518"), np.clip((b - 0.55) * 3.5, 0, 1) * 0.7)
    col = mix(col, fill(S, "#F6E6C4"), np.clip((c - 0.66) * 5, 0, 1) * 0.55)
    save("crust", col, a * 3 + b * 2 + c, 0.62 + 0.2 * b, strength=2.2)


def roast():
    S = 512
    a, b, c = fbm(S, 5, 91), fbm(S, 22, 92), fbm(S, 80, 93)
    col = mix(fill(S, "#D99A3E"), fill(S, "#A1531A"), np.clip((a - 0.34) * 2.6, 0, 1))
    col = mix(col, fill(S, "#5E2A0B"), np.clip((b - 0.54) * 4.2, 0, 1) * 0.85)
    col = mix(col, fill(S, "#F3C76E"), np.clip((fbm(S, 16, 94) - 0.6) * 4, 0, 1) * 0.6)
    herb = np.clip((noise(S, 190, 95) - 0.8) * 9, 0, 1)
    col = mix(col, fill(S, "#46521F"), herb)
    save("roast", col, a * 2 + b * 2.6 + c * 0.9, 0.2 + 0.22 * b + 0.06 * c, strength=2.4)


def baked(name, c0, c1, c2, hstr=2.0, rough=0.7, seed=101):
    S = 256
    a, b, c = fbm(S, 5, seed), fbm(S, 18, seed + 1), fbm(S, 64, seed + 2)
    col = mix(fill(S, c0), fill(S, c1), np.clip((a - 0.38) * 2.6, 0, 1))
    col = mix(col, fill(S, c2), np.clip((b - 0.58) * 4, 0, 1) * 0.6)
    col *= (0.93 + 0.14 * c)[..., None]
    save(name, col, a * 2 + b * 1.5 + c, rough + 0.15 * (b - 0.5), strength=hstr)


def fruitskin(name, c0, c1, speck, seed, streak=0.0, rough=0.3):
    S = 256
    a = fbm(S, 4, seed)
    b = noise(S, 120, seed + 3)
    yy, xx = np.mgrid[0:S, 0:S]
    st = np.sin(xx / S * math.pi * 2 * 30 + fbm(S, 8, seed + 4) * 12) * 0.5 + 0.5
    col = mix(fill(S, c0), fill(S, c1), np.clip((a - 0.4) * 2.8, 0, 1) + st * streak * a)
    col = mix(col, fill(S, speck), np.clip((b - 0.74) * 6, 0, 1) * 0.7)
    col *= (0.94 + 0.12 * fbm(S, 30, seed + 5))[..., None]
    save(name, col, fbm(S, 48, seed + 6) * 1.2, rough + 0.1 * (a - 0.5), strength=1.4)


def strawberry():
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    step = S / 12
    row = np.floor(yy / step)
    dx = ((xx + (row % 2) * step / 2) % step) - step / 2
    dy = (yy % step) - step / 2
    d = np.sqrt(dx ** 2 + (dy * 1.3) ** 2)
    seed = np.clip(1 - (d - 2.6) / 1.2, 0, 1)
    pit = np.clip(1 - d / 8.5, 0, 1)
    col = mix(fill(S, "#D3261C"), fill(S, "#8E120E"), np.clip((fbm(S, 5, 111) - 0.4) * 2.5, 0, 1))
    col = mix(col, fill(S, "#E9C45A"), seed)
    save("strawberry", col, -pit * 3 + seed * 1.5, 0.28 + 0.2 * pit, strength=1.6)


def kiwi():
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    x, y = xx / S * 2 - 1, yy / S * 2 - 1
    r, a = np.sqrt(x * x + y * y), np.arctan2(y, x)
    ray = (np.sin(a * 46 + fbm(S, 8, 121) * 6) * 0.5 + 0.5)
    col = mix(fill(S, "#7FB23A"), fill(S, "#B9D870"), ray * np.clip(1 - r, 0, 1) * 1.3)
    col = mix(col, fill(S, "#EEF1CC"), np.clip((0.3 - r) * 8, 0, 1))
    ring = np.exp(-((r - 0.45) / 0.05) ** 2) * (np.sin(a * 30) > 0.35)
    col = mix(col, fill(S, "#1C1A10"), ring)
    col = mix(col, fill(S, "#7A5A2E"), np.clip((r - 0.9) * 14, 0, 1))
    save("kiwi", col, ray * 0.8 + ring, 0.22 + 0.1 * ray, strength=1.3)


def orange_slice():
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    x, y = xx / S * 2 - 1, yy / S * 2 - 1
    r, a = np.sqrt(x * x + y * y), np.arctan2(y, x)
    seg = np.abs(((a / (2 * math.pi) * 10) % 1) - 0.5)
    col = mix(fill(S, "#F59A1F"), fill(S, "#FFC45A"), fbm(S, 40, 131))
    col = mix(col, fill(S, "#FFF0C8"), np.clip((seg - 0.45) * 30, 0, 1) + np.clip((0.12 - r) * 20, 0, 1))
    col = mix(col, fill(S, "#FFF4D8"), np.clip((r - 0.8) * 25, 0, 1))
    col = mix(col, fill(S, "#E8820C"), np.clip((r - 0.9) * 25, 0, 1))
    save("oslice", col, fbm(S, 40, 132) * 1.5, 0.2 + 0.2 * np.clip((r - 0.9) * 20, 0, 1), strength=1.3)


# ------------------------------------------------------------------ 瓷盘（盘面俯视投影）：金边 + 一圈小花
def china(name, band="#1F3F73", flower=("#C8506A", "#E3A23C", "#5B7FB8"), seed=141):
    S = 512
    im = Image.new("RGB", (S, S), "#F7F4EC")
    d = ImageDraw.Draw(im)
    c = S / 2

    def ring(rr, w, col):
        d.ellipse([c - rr * c, c - rr * c, c + rr * c, c + rr * c], outline=col, width=max(1, int(w * c)))

    ring(1.0, 0.055, "#C9A24A")
    ring(0.925, 0.012, "#C9A24A")
    ring(0.90, 0.07, band)
    ring(0.828, 0.010, "#C9A24A")
    for i in range(48):
        a = i / 48 * math.tau
        px, py = c + math.cos(a) * c * 0.865, c + math.sin(a) * c * 0.865
        d.ellipse([px - 4, py - 4, px + 4, py + 4], fill="#D9B864")
    r = random.Random(seed)
    for i in range(16):
        a = i / 16 * math.tau
        px, py = c + math.cos(a) * c * 0.745, c + math.sin(a) * c * 0.745
        col = flower[i % len(flower)]
        for k in range(5):
            b = k / 5 * math.tau + a
            qx, qy = px + math.cos(b) * 8, py + math.sin(b) * 8
            d.ellipse([qx - 7, qy - 7, qx + 7, qy + 7], fill=col)
        d.ellipse([px - 4, py - 4, px + 4, py + 4], fill="#F4D36A")
        for s in (-1, 1):
            b = a + s * 0.12
            qx, qy = c + math.cos(b) * c * 0.75, c + math.sin(b) * c * 0.75
            d.ellipse([qx - 9, qy - 4, qx + 9, qy + 4], fill="#6E8F5A")
    ring(0.60, 0.006, "#C9A24A")
    col = np.array(im, float) * (0.98 + 0.04 * fbm(S, 10, seed))[..., None]
    save(name, col, fbm(S, 6, seed + 1) * 0.5, 0.08 + 0.05 * fbm(S, 8, seed + 2), strength=1.0)


# ------------------------------------------------------------------ 编织藤篮、牛皮纸、叶子、面粉、烘焙纸、糖霜
def wicker():
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    n = 16
    u, v = xx / S * n, yy / S * n * 2
    row = np.floor(v)
    over = np.sin((u + (row % 2)) * math.pi)
    tube = np.sin((v % 1) * math.pi)
    h = tube * (0.6 + 0.4 * over)
    tone = np.random.default_rng(151).random(64)[(row.astype(int) * 5 + np.floor(u).astype(int)) % 64]
    col = mix(fill(S, "#9A6A33"), fill(S, "#CB9A58"), tone)
    col *= (0.45 + 0.65 * h)[..., None] * (0.92 + 0.16 * fbm(S, 60, 152))[..., None]
    save("wicker", col, h * 5, 0.6 + 0.1 * tone, strength=1.5)


def kraft():
    S = 256
    a = fbm(S, 40, 161)
    col = fill(S, "#B98F5E") * (0.9 + 0.2 * a)[..., None] * (0.96 + 0.08 * fbm(S, 4, 162))[..., None]
    save("kraft", col, a * 1.5, 0.85 + 0.1 * (a - 0.5), strength=1.4)


def leaf():
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    x, y = xx / S - 0.5, yy / S
    mid = np.exp(-(x / 0.012) ** 2)
    side = np.clip(np.cos((y * 9 - np.abs(x) * 9) * math.tau), 0, 1) ** 10 * (np.abs(x) < 0.4)
    col = mix(fill(S, "#3F6B22"), fill(S, "#7BA83E"), np.clip((fbm(S, 5, 171) - 0.35) * 2.2, 0, 1))
    col = mix(col, fill(S, "#B9D37A"), np.clip(mid + side * 0.5, 0, 1) * 0.8)
    col *= (0.93 + 0.14 * fbm(S, 40, 172))[..., None]
    save("leaf", col, mid * 2 + side * 1.2 + fbm(S, 30, 173), 0.42 + 0.1 * fbm(S, 10, 174), strength=1.8)


def flour():
    S = 512
    r = np.random.default_rng(181)
    a = fbm(S, 5, 182)
    sp = np.clip((noise(S, 256, 183) - 0.55) * 3, 0, 1)
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    rr = np.sqrt((xx / S - 0.5) ** 2 + (yy / S - 0.5) ** 2) * 2
    fall = np.clip(1.15 - rr - (fbm(S, 7, 184) - 0.5) * 0.9, 0, 1)
    alpha = np.clip(fall * (np.clip((a - 0.36) * 2.6, 0, 1) * 0.9 + sp * 0.7), 0, 0.93)
    col = fill(S, "#FBF7EC") * (0.97 + 0.05 * r.random((S, S)))[..., None]
    save("flour", col, alpha=alpha)
    save("flour", None, a * 2 + sp, 0.95 * np.ones((S, S)), strength=2.0)


def parchment():
    S = 256
    a, b = fbm(S, 6, 191), fbm(S, 50, 192)
    col = fill(S, "#E9D7B0") * (0.94 + 0.12 * a)[..., None] * (0.97 + 0.06 * b)[..., None]
    save("parchment", col, a * 4 + b, 0.6 + 0.1 * b, strength=1.0)


def fabric(name, hexc, stripe=None):
    """细织布（围裙、餐巾、布盖、面粉袋）。"""
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    wa = np.sin(xx / S * math.tau * 64) * 0.5 + 0.5
    we = np.sin(yy / S * math.tau * 64) * 0.5 + 0.5
    h = np.where(((xx // 4) + (yy // 4)) % 2 == 0, wa, we)
    col = fill(S, hexc)
    if stripe:
        m = (((xx % 64) < 24) * 0.6 + ((yy % 64) < 24) * 0.6)
        col = mix(col, fill(S, stripe), np.clip(m, 0, 1))
    col *= (0.9 + 0.16 * h)[..., None] * (0.95 + 0.1 * fbm(S, 12, 201))[..., None]
    save(name, col, h * 1.5 + fbm(S, 30, 202), 0.9 * np.ones((S, S)), strength=1.3)


# ------------------------------------------------------------------ 画：黑板、孩子的画、标签
def jit(d, pts, fill_, w, r, amp=2.2):
    out = []
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 14))
        for k in range(n):
            t = k / n
            out.append((x0 + (x1 - x0) * t + r.uniform(-amp, amp), y0 + (y1 - y0) * t + r.uniform(-amp, amp)))
    out.append(pts[-1])
    d.line(out, fill=fill_, width=w, joint="curve")


def castle_line(d, x, y, s, col, w, r):
    def L(p):
        jit(d, [(x + a * s, y + b * s) for a, b in p], col, w, r)
    L([(0, 0), (0, -60), (12, -60), (12, -48), (24, -48), (24, -60), (36, -60), (36, -48), (48, -48), (48, -60), (60, -60), (60, 0), (0, 0)])
    for tx in (-22, 60):
        L([(tx, 0), (tx, -85), (tx + 22, -85), (tx + 22, 0), (tx, 0)])
        L([(tx - 5, -85), (tx + 11, -118), (tx + 27, -85), (tx - 5, -85)])
        L([(tx + 11, -118), (tx + 11, -132), (tx + 24, -127), (tx + 11, -122)])
    L([(20, 0), (20, -20), (25, -28), (35, -28), (40, -20), (40, 0)])


def llama_line(d, x, y, s, col, w, r):
    def L(p):
        jit(d, [(x + a * s, y + b * s) for a, b in p], col, w, r)
    L([(0, -30), (45, -30), (48, -40), (50, -70), (48, -82), (52, -72), (57, -83), (58, -70), (68, -66), (66, -58), (57, -58), (55, -30), (55, -8), (52, 0), (48, -8), (48, -18), (14, -18), (14, 0), (8, 0), (8, -18), (0, -22), (0, -30)])
    d.ellipse([x + 57 * s - 2, y - 67 * s - 2, x + 57 * s + 2, y - 67 * s + 2], fill=col)


def chalk():
    W, H = 1024, 576
    r = random.Random(211)
    a = fbm(1024, 6, 212)[:H]
    base = np.ones((H, W, 3)) * rgb("#27352E") * (0.85 + 0.3 * a)[..., None]
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(FONT, 74)
    f2 = ImageFont.truetype(FONT, 46)
    d.text((60, 34), "今天做城堡饼干！", font=f1, fill="#F4F1E4")
    for i, t in enumerate(("面粉 250 克", "黄油 125 克", "鸡蛋 1 个", "糖 80 克", "先洗手，再揉面")):
        d.text((70, 160 + i * 68), t, font=f2, fill=("#F4F1E4", "#F4F1E4", "#F4F1E4", "#F4F1E4", "#F6D36B")[i])
    castle_line(d, 640, 470, 2.2, "#F4F1E4", 4, r)
    llama_line(d, 850, 520, 1.6, "#F6A8B8", 4, r)
    for cx, cy in ((600, 190), (920, 180), (560, 520)):
        jit(d, [(cx, cy - 22), (cx + 7, cy - 6), (cx + 24, cy - 5), (cx + 11, cy + 6), (cx + 15, cy + 23), (cx, cy + 13), (cx - 15, cy + 23), (cx - 11, cy + 6), (cx - 24, cy - 5), (cx - 7, cy - 6), (cx, cy - 22)], "#F6D36B", 4, r)
    arr = np.array(im, float)
    grain = noise(1024, 512, 213)[:H]
    br = (arr.mean(axis=2) > 90)
    arr[br] = arr[br] * (0.72 + 0.4 * grain[br])[:, None]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "chalk_c.jpg"), quality=90)
    save("chalk", None, grain, 0.9 * np.ones((H, W)), strength=1.0)


def crayon(name, kind, seed):
    W, H = 384, 512
    r = random.Random(seed)
    im = Image.new("RGB", (W, H), "#FBF8EF")
    d = ImageDraw.Draw(im)

    def scrib(box, col, n=260):
        x0, y0, x1, y1 = box
        for i in range(n):
            x, y = r.uniform(x0, x1), r.uniform(y0, y1)
            d.line([(x, y), (x + r.uniform(8, 20), y - r.uniform(4, 14))], fill=col, width=4)

    scrib((0, 410, W, H), "#6FB04A", 520)
    d.ellipse([280, 30, 355, 105], fill="#F7C531")
    for i in range(12):
        a = i / 12 * math.tau
        d.line([(317 + 48 * math.cos(a), 67 + 48 * math.sin(a)), (317 + 68 * math.cos(a), 67 + 68 * math.sin(a))], fill="#F29A1F", width=5)
    if kind == "castle":
        scrib((100, 290, 280, 410), "#F3A7C0", 380)
        castle_line(d, 122, 412, 2.3, "#5B3FA0", 6, r)
        d.text((36, 460), "我的城堡", font=ImageFont.truetype(FONT, 40), fill="#C8341F")
    elif kind == "llama":
        scrib((90, 290, 260, 340), "#E8CFA0", 200)
        llama_line(d, 90, 420, 3.3, "#7A4A22", 6, r)
        for fx in (40, 320, 345):
            d.line([(fx, 440), (fx, 400)], fill="#3E8A2F", width=5)
            d.ellipse([fx - 14, 372, fx + 14, 400], fill=r.choice(["#E5485A", "#8A5BD1", "#F29A1F"]))
        d.text((36, 462), "羊驼和花", font=ImageFont.truetype(FONT, 40), fill="#2660B0")
    else:
        pts = []
        for i in range(60):
            t = i / 59
            pts.append((20 + 340 * t, 300 - 130 * abs(math.sin(t * math.pi * 2.3)) * (1 - 0.4 * t)))
        d.line(pts, fill="#D42C24", width=8)
        for i in range(2, 58, 6):
            d.line([pts[i], (pts[i][0], 412)], fill="#4A4A55", width=4)
        cx, cy = pts[14]
        for k in range(3):
            d.rectangle([cx + k * 34 - 34, cy - 30, cx + k * 34 - 6, cy - 6], fill="#2E6FD0")
            d.ellipse([cx + k * 34 - 28, cy - 54, cx + k * 34 - 12, cy - 36], outline="#333", width=4)
        d.text((36, 462), "过山车", font=ImageFont.truetype(FONT, 40), fill="#C8341F")
    arr = np.array(im, float) * (0.93 + 0.12 * noise(512, 256, seed)[:H, :W])[..., None]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(os.path.join(OUT, name + "_c.jpg"), quality=90)
    save(name, None, fbm(512, 90, seed + 1)[:H, :W], 0.9 * np.ones((H, W)), strength=0.8)


def labels():
    """一张 4×2 的标签图集：面粉、糖、燕麦、草莓酱、蓝莓酱、蜂蜜、意面、豆子。"""
    W = 512
    im = Image.new("RGB", (W, W), "#EFE6CF")
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 46)
    for i, (t, c) in enumerate((("面粉", "#5C3A1E"), ("白糖", "#2A4E7A"), ("燕麦", "#6A5A22"), ("草莓酱", "#B02A24"), ("蓝莓酱", "#3C357E"), ("蜂蜜", "#A86A0C"), ("意面", "#8A5A10"), ("红豆", "#7A2418"))):
        x, y = (i % 2) * 256, (i // 2) * 128
        d.rounded_rectangle([x + 14, y + 14, x + 242, y + 114], radius=22, outline=c, width=5)
        d.rounded_rectangle([x + 24, y + 24, x + 232, y + 104], radius=14, outline="#C9A24A", width=2)
        tw = d.textlength(t, font=f)
        d.text((x + 128 - tw / 2, y + 40), t, font=f, fill=c)
    arr = np.array(im, float) * (0.95 + 0.08 * fbm(512, 60, 221))[..., None]
    save("labels", arr, fbm(512, 90, 222), 0.75 * np.ones((W, W)), strength=0.8)


if __name__ == "__main__":
    parquet()
    damask()
    paintwood("cream", "#EFE6D0", 0.34)
    paintwood("white", "#F3EFE6", 0.32)
    paintwood("navy", "#26406A", 0.2)
    plaster("wall_warm", "#F3E9D6")
    plaster("wall_butter", "#F4E3B6")
    plaster("wall_sage", "#CFD9C4")
    plaster("wall_blue", "#D5E1E6")
    copper()
    subway()
    kfloor()
    crust()
    roast()
    baked("cookie", "#E7B76A", "#C2823A", "#8E5520", 1.8, 0.66, 101)
    baked("dough", "#F2DFB0", "#E8CD92", "#FBF2DA", 1.6, 0.8, 105)
    baked("tart", "#DDA75A", "#B4742F", "#83501E", 2.4, 0.66, 109)
    baked("pancake", "#D99B48", "#A96622", "#F0C57A", 1.2, 0.5, 113)
    baked("cream_c", "#FBF3DF", "#F4E6C2", "#FFFDF4", 2.5, 0.45, 117)
    fruitskin("apple_red", "#B81F1A", "#E0A030", "#F3D9A0", 301, streak=0.35, rough=0.24)
    fruitskin("apple_green", "#8FB52E", "#C9CF52", "#EDF0B0", 311, rough=0.26)
    fruitskin("orange", "#F08A12", "#F7A52A", "#C96A05", 321, rough=0.34)
    fruitskin("lemon", "#F2D22C", "#F7E25E", "#CBA60E", 331, rough=0.32)
    fruitskin("pear", "#C9BE48", "#C08A2E", "#7E5A1E", 341, rough=0.4)
    fruitskin("tomato", "#C8261A", "#E0501C", "#A81A10", 351, rough=0.18)
    fruitskin("grape", "#4A2350", "#7A3A6E", "#B9A8C8", 361, rough=0.3)
    fruitskin("blueberry", "#2C3668", "#4C5A92", "#AAB4D2", 371, rough=0.5)
    strawberry()
    kiwi()
    orange_slice()
    china("china")
    china("china_rose", band="#A8384E", flower=("#D4647A", "#E8A0AE", "#C24A62"), seed=143)
    wicker()
    kraft()
    leaf()
    flour()
    parchment()
    fabric("linen_white", "#F1ECDF")
    fabric("gingham", "#F3EEE2", stripe="#B8322A")
    fabric("apron", "#8FA9BF")
    fabric("sack", "#C9B28A")
    chalk()
    crayon("draw_castle", "castle", 401)
    crayon("draw_llama", "llama", 402)
    crayon("draw_coaster", "coaster", 403)
    labels()
    print("贴图写完：", len(os.listdir(OUT)), "个文件")

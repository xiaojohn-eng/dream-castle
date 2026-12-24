# -*- coding: utf-8 -*-
"""F1C 自制贴图（全部程序生成，无外部素材）。用 装了 numpy、Pillow 的 python3 跑：输出到 modules/F1C_tex/。"""
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "F1C_tex")
os.makedirs(D, exist_ok=True)
RNG = np.random.default_rng(11)


def fnoise(h, w, beta=2.0, seed=None):
    """周期（可平铺）分形噪声，0..1。"""
    g = np.random.default_rng(seed) if seed is not None else RNG
    f = np.fft.rfft2(g.standard_normal((h, w)))
    ky = np.fft.fftfreq(h)[:, None] * h
    kx = np.fft.rfftfreq(w)[None, :] * w
    k = np.sqrt(kx * kx + ky * ky)
    k[0, 0] = 1
    f *= k ** (-beta / 2)
    f[0, 0] = 0
    a = np.fft.irfft2(f, s=(h, w))
    a -= a.min()
    return a / a.max()


def save(name, a):
    a = np.clip(a, 0, 255).astype(np.uint8)
    im = Image.fromarray(a)
    p = os.path.join(D, name)
    if name.endswith(".jpg"):
        im.save(p, quality=90)
    else:
        im.save(p)
    print(name, im.size)


def normal_from_height(name, h, strength=2.0):
    """h: 0..1 高度图（周期）。OpenGL 法线。"""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dr = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-dx, dr, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    save(name, (n * 0.5 + 0.5) * 255)


def lerp(c0, c1, t):
    t = t[..., None]
    return np.array(c0, float) * (1 - t) + np.array(c1, float) * t


def marble(h, w, base, vein, dark, seed, veins=5, scale=1.0):
    """大理石：云状底色 + 扭曲脉纹。"""
    n1 = fnoise(h, w, 3.2, seed)
    n2 = fnoise(h, w, 2.6, seed + 1)
    yy, xx = np.mgrid[0:h, 0:w]
    img = lerp(base, dark, np.clip((n1 - 0.45) * 1.8, 0, 1) * 0.45)
    for k in range(veins):
        g = np.random.default_rng(seed * 7 + k)
        fx, fy = g.integers(1, int(4 * scale) + 1), g.integers(1, int(4 * scale) + 1)
        warp = fnoise(h, w, 3.0, seed + 10 + k) * 2.6
        s = np.sin(2 * math.pi * (fx * xx / w + fy * yy / h + warp) + g.uniform(0, 6))
        line = np.clip(1 - np.abs(s) / (0.035 + 0.05 * g.random()), 0, 1) * np.clip((n2 - 0.35) * 2.2, 0, 1)
        img = img * (1 - line[..., None] * 0.55) + np.array(vein, float) * line[..., None] * 0.55
    img += (fnoise(h, w, 0.6, seed + 30)[..., None] - 0.5) * 9
    return img


def mask(w, h, fn, ss=2):
    m = Image.new("L", (w * ss, h * ss), 0)
    fn(ImageDraw.Draw(m), ss)
    return np.asarray(m.resize((w, h), Image.LANCZOS), float) / 255.0


def paint_over(img, m, tex):
    img[:] = img * (1 - m[..., None]) + tex * m[..., None]


# ------------------------------------------------------------------ 门厅拼花地面（整间一张，2048×1122 = 8.4×4.6 m）
def foyer_floor():
    W, H = 2048, 1122
    ppm = W / 8.4
    cx, cy = W / 2, H / 2
    crema = marble(H, W, (236, 226, 205), (176, 150, 112), (214, 196, 165), 3, veins=6, scale=1.6)
    white = marble(H, W, (246, 244, 238), (160, 158, 160), (226, 224, 220), 5, veins=4)
    empe = marble(H, W, (86, 56, 40), (214, 190, 160), (52, 32, 24), 7, veins=7, scale=1.6)
    nero = marble(H, W, (30, 30, 34), (200, 196, 190), (16, 16, 18), 9, veins=4)
    rosso = marble(H, W, (168, 104, 82), (232, 208, 190), (130, 74, 58), 13, veins=5)
    gold = marble(H, W, (196, 158, 92), (240, 222, 170), (150, 112, 56), 15, veins=3)
    img = crema.copy()
    R = lambda r: r * ppm
    # 斜铺方砖格：45°，边长 0.62 m，交点小黑花
    step = R(0.62)

    def grid(d, s):
        for k in range(-30, 31):
            off = k * step * math.sqrt(2)
            d.line([((cx + off - H) * s, 0), ((cx + off + H) * s, 2 * H * s)], fill=255, width=2 * s)
            d.line([((cx + off + H) * s, 0), ((cx + off - H) * s, 2 * H * s)], fill=255, width=2 * s)
    paint_over(img, mask(W, H, grid), np.full_like(img, 0) + (150, 128, 100))

    def dots(d, s):
        a = step * math.sqrt(2)
        for i in range(-14, 15):
            for j in range(-10, 11):
                x = cx + (i + j) * a / 2
                y = cy + (i - j) * a / 2
                q = R(0.075)
                d.polygon([((x - q) * s, y * s), (x * s, (y - q) * s), ((x + q) * s, y * s), (x * s, (y + q) * s)], fill=255)
    paint_over(img, mask(W, H, dots), empe)

    def band(t0, t1, tex):
        def f(d, s):
            d.rectangle([R(t0) * s, R(t0) * s, (W - R(t0)) * s, (H - R(t0)) * s], fill=255)
            d.rectangle([R(t1) * s, R(t1) * s, (W - R(t1)) * s, (H - R(t1)) * s], fill=0)
        paint_over(img, mask(W, H, f), tex)
    band(0.0, 0.10, crema)
    band(0.10, 0.27, empe)
    band(0.27, 0.30, gold)
    band(0.30, 0.42, white)
    band(0.42, 0.45, empe)

    def beads(d, s):
        t = R(0.36)
        q = R(0.035)
        n = int((W - 2 * t) / R(0.14))
        for i in range(n + 1):
            x = t + i * (W - 2 * t) / n
            for y in (t, H - t):
                d.ellipse([(x - q) * s, (y - q) * s, (x + q) * s, (y + q) * s], fill=255)
        m = int((H - 2 * t) / R(0.14))
        for j in range(m + 1):
            y = t + j * (H - 2 * t) / m
            for x in (t, W - t):
                d.ellipse([(x - q) * s, (y - q) * s, (x + q) * s, (y + q) * s], fill=255)
    paint_over(img, mask(W, H, beads), rosso)

    def disc(r, tex):
        paint_over(img, mask(W, H, lambda d, s: d.ellipse([(cx - R(r)) * s, (cy - R(r)) * s, (cx + R(r)) * s, (cy + R(r)) * s], fill=255)), tex)

    def pol(r, a):
        return (cx + R(r) * math.cos(a), cy + R(r) * math.sin(a))
    disc(1.62, gold)
    disc(1.58, nero)
    disc(1.46, white)
    # 回纹圈

    def meander(d, s):
        n = 40
        for i in range(n):
            a0 = 2 * math.pi * i / n
            da = 2 * math.pi / n
            pts = [(1.33, 0.05), (1.43, 0.05), (1.43, 0.8), (1.37, 0.8), (1.37, 0.35), (1.40, 0.35), (1.40, 0.55)]
            d.line([tuple(c * s for c in pol(r, a0 + da * u)) for r, u in pts], fill=255, width=int(R(0.014) * s))
            d.line([tuple(c * s for c in pol(1.33, a0)), tuple(c * s for c in pol(1.33, a0 + da))], fill=255, width=int(R(0.014) * s))
    paint_over(img, mask(W, H, meander), nero)
    disc(1.29, gold)
    disc(1.265, crema)
    # 卷草：八组对称涡卷

    def scroll(d, s, a, mir):
        pts = []
        for i in range(90):
            u = i / 89
            th = u * 3.4 * math.pi
            rr = 0.19 * (1 - u * 0.86)
            lx = 0.93 + rr * math.cos(th)
            ly = mir * (0.20 - rr * math.sin(th))
            x = cx + R(lx) * math.cos(a) - R(ly) * math.sin(a)
            y = cy + R(lx) * math.sin(a) + R(ly) * math.cos(a)
            pts.append((x, y))
        for i in range(len(pts) - 1):
            wdt = R(0.038) * (1 - i / 100)
            d.line([(pts[i][0] * s, pts[i][1] * s), (pts[i + 1][0] * s, pts[i + 1][1] * s)], fill=255, width=max(2, int(wdt * s)))
            d.ellipse([(pts[i][0] - wdt / 2) * s, (pts[i][1] - wdt / 2) * s, (pts[i][0] + wdt / 2) * s, (pts[i][1] + wdt / 2) * s], fill=255)

    def leaf(d, s, r0, r1, a, half):
        L, Rr = [], []
        for i in range(17):
            u = i / 16
            r = r0 + (r1 - r0) * u
            wa = half * math.sin(math.pi * u) ** 0.8
            L.append(pol(r, a - wa / r))
            Rr.append(pol(r, a + wa / r))
        d.polygon([(x * s, y * s) for x, y in L + Rr[::-1]], fill=255)

    def scrolls(d, s):
        for k in range(8):
            a = 2 * math.pi * k / 8
            for mir in (1, -1):
                scroll(d, s, a, mir)
            leaf(d, s, 0.74, 1.24, a, 0.055)
    paint_over(img, mask(W, H, scrolls), empe)
    paint_over(img, mask(W, H, lambda d, s: [leaf(d, s, 0.80, 1.18, 2 * math.pi * (k + .5) / 8, 0.07) for k in range(8)]), rosso)
    disc(0.76, nero)
    disc(0.72, white)
    # 十六角星：两色尖瓣

    def star(half, r_long, r_short, n, off):
        def f(d, s):
            for k in range(n):
                a = 2 * math.pi * k / n + off
                tip = pol(r_long if k % 2 == 0 else r_short, a)
                side = pol(0.17, a + half * math.pi / n * 2)
                d.polygon([(cx * s, cy * s), (tip[0] * s, tip[1] * s), (side[0] * s, side[1] * s)], fill=255)
        return f
    paint_over(img, mask(W, H, star(-0.5, 0.70, 0.48, 16, math.pi / 2)), nero)
    paint_over(img, mask(W, H, star(0.5, 0.70, 0.48, 16, math.pi / 2)), gold)
    disc(0.19, gold)
    disc(0.16, rosso)
    disc(0.07, white)
    save("门厅地面_色.jpg", img)
    lum = img.mean(-1) / 255
    edges = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES), float) / 255
    hh = 1 - np.clip(edges * 3, 0, 1) * 0.6
    small = np.asarray(Image.fromarray((hh * 255).astype(np.uint8)).resize((1024, 561), Image.LANCZOS), float) / 255
    normal_from_height("门厅地面_法.png", small, 0.6)
    rough = 14 + fnoise(561, 1024, 2.0, 77) * 26 + (1 - small) * 90
    save("门厅地面_糙.jpg", rough)


# ------------------------------------------------------------------ 通用漆面颗粒（近白，乘颜色用）
def paint_grain():
    n = fnoise(512, 512, 1.2, 101)
    streak = np.repeat(fnoise(512, 32, 1.0, 102), 16, axis=1)
    big = fnoise(512, 512, 3.0, 103)
    a = 238 + (n - 0.5) * 22 + (streak - 0.5) * 16 + (big - 0.5) * 20
    save("漆面_色.jpg", np.stack([a, a, a], -1))
    normal_from_height("漆面_法.png", n * 0.6 + streak * 0.4, 1.6)
    save("漆面_糙.jpg", 105 + (big - 0.5) * 60 + (n - 0.5) * 30)


# ------------------------------------------------------------------ 暗花墙布（半错位重复）
def damask(name, base, motif, size=1024):
    S = size

    def one(d, s, ox, oy, k):
        def P(x, y):
            return ((ox + x * S * k) * s, (oy + y * S * k) * s)

        def petal(px, py, ang, ln, wd):
            L, R_ = [], []
            for i in range(13):
                u = i / 12
                w = wd * math.sin(math.pi * u) ** 0.7
                x, y = px + math.cos(ang) * ln * u, py + math.sin(ang) * ln * u
                L.append(P(x - math.sin(ang) * w, y + math.cos(ang) * w))
                R_.append(P(x + math.sin(ang) * w, y - math.cos(ang) * w))
            d.polygon(L + R_[::-1], fill=255)

        def curl(px, py, r, a0, turn, mir, wd):
            last = None
            for i in range(50):
                u = i / 49
                th = a0 + mir * turn * u
                rr = r * (1 - u * 0.75)
                q = P(px + rr * math.cos(th), py + rr * math.sin(th))
                if last:
                    d.line([last, q], fill=255, width=max(1, int(wd * S * k * s * (1 - u * 0.6))))
                last = q
        for a in range(5):
            petal(0, -0.17, -math.pi / 2 + (a - 2) * 0.55, 0.14, 0.032)
        for mir in (1, -1):
            curl(mir * 0.10, -0.02, 0.11, math.pi * (0.5 if mir > 0 else 0.5), 4.6, mir, 0.022)
            curl(mir * 0.13, 0.17, 0.08, -math.pi / 2, 4.0, -mir, 0.018)
            petal(0, 0.06, math.pi / 2 - mir * 1.15, 0.19, 0.045)
            petal(0, -0.14, math.pi / 2 + mir * 2.0, 0.12, 0.028)
            petal(mir * 0.04, 0.20, math.pi / 2 - mir * 0.7, 0.13, 0.03)
        petal(0, -0.14, math.pi / 2, 0.40, 0.035)
        for i in range(5):
            x, y = P(0, 0.29 + i * 0.026)
            r = (0.014 - i * 0.002) * S * k * s
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)

    def f(d, s):
        for ox, oy in ((0, 0), (S, 0), (0, S), (S, S), (S / 2, S / 2), (S / 2, -S / 2), (S / 2, 1.5 * S), (-S / 2, S / 2), (1.5 * S, S / 2)):
            one(d, s, ox, oy, 0.82)
    m = mask(S, S, f)
    weave = fnoise(S, S, 0.5, 201)
    thread = np.repeat(fnoise(S, S // 8, 0.8, 202), 8, axis=1)
    img = lerp(base, motif, m)
    img += ((weave - 0.5) * 18 + (thread - 0.5) * 14)[..., None]
    save(name + "_色.jpg", img)
    normal_from_height(name + "_法.png", m * 0.35 + weave * 0.4 + thread * 0.25, 1.4)
    save(name + "_糙.jpg", 200 - m * 90 + (weave - 0.5) * 30)


# ------------------------------------------------------------------ 花纹地毯（4.4×2.9 m）
def rug():
    W, H = 1536, 1012
    cx, cy = W / 2, H / 2
    g = random.Random(5)
    img = np.zeros((H, W, 3)) + (233, 221, 196)
    rose, deep, sage, navy, gold, cream = (176, 82, 84), (122, 44, 52), (130, 148, 112), (44, 62, 92), (188, 150, 90), (240, 232, 212)

    def solid(c):
        return np.zeros((H, W, 3)) + c

    def rect(i0, i1, c):
        def f(d, s):
            d.rectangle([i0 * s, i0 * s, (W - i0) * s, (H - i0) * s], fill=255)
            if i1:
                d.rectangle([i1 * s, i1 * s, (W - i1) * s, (H - i1) * s], fill=0)
        paint_over(img, mask(W, H, f), solid(c))
    rect(0, 22, cream)
    rect(22, 40, navy)
    rect(40, 52, gold)
    rect(52, 180, deep)
    rect(180, 192, gold)
    rect(192, 204, navy)

    layers = {c: [] for c in (rose, cream, sage, gold, navy, deep)}

    def flower(x, y, r, c, core):
        for a in range(8):
            t = a * math.pi / 4 + g.random() * 0.2
            layers[c].append(("e", x + math.cos(t) * r * 0.62, y + math.sin(t) * r * 0.62, r * 0.46))
        layers[core].append(("e", x, y, r * 0.42))
        layers[cream if core != cream else gold].append(("e", x, y, r * 0.18))

    def lf(x, y, ang, ln):
        L, R_ = [], []
        for i in range(9):
            u = i / 8
            w = ln * 0.24 * math.sin(math.pi * u)
            px, py = x + math.cos(ang) * ln * u, y + math.sin(ang) * ln * u
            L.append((px - math.sin(ang) * w, py + math.cos(ang) * w))
            R_.append((px + math.sin(ang) * w, py - math.cos(ang) * w))
        layers[sage].append(("p", L + R_[::-1]))
    # 宽边：花环连枝
    pts = []
    inset = 116
    for x in range(inset, W - inset + 1, 106):
        pts += [(x, inset, 0), (x, H - inset, 0)]
    for y in range(inset + 112, H - inset - 40, 112):
        pts += [(inset, y, 1), (W - inset, y, 1)]
    for i, (x, y, v) in enumerate(pts):
        base = math.pi / 2 if v else 0
        for k in (-1, 1):
            for q in (-0.6, 0.6):
                lf(x, y, base + (0 if k > 0 else math.pi) + q, 56)
        flower(x, y, 34, (rose, cream)[i % 2], gold)
    # 中央团花
    for rr, c in ((300, gold), (288, navy), (262, cream), (232, rose), (216, cream)):
        layers_m = mask(W, H, lambda d, s, rr=rr: d.polygon([(( cx + rr * 1.25 * (1 + 0.07 * math.cos(16 * t)) * math.cos(t)) * s, (cy + rr * 0.86 * (1 + 0.07 * math.cos(16 * t)) * math.sin(t)) * s) for t in [i * math.pi / 180 for i in range(360)]], fill=255))
        paint_over(img, layers_m, solid(c))
    for k in range(12):
        t = k * math.pi / 6
        for q in (-0.5, 0.5):
            lf(cx + math.cos(t) * 80, cy + math.sin(t) * 70, t + q, 108)
        flower(cx + math.cos(t) * 188, cy + math.sin(t) * 140, 26, (rose, navy, gold)[k % 3], cream)
    for k in range(8):
        t = k * math.pi / 4 + 0.39
        flower(cx + math.cos(t) * 100, cy + math.sin(t) * 82, 30, (deep, rose)[k % 2], gold)
    flower(cx, cy, 70, rose, deep)
    # 四角与地子散花
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, y0 = cx + sx * (cx - 300), cy + sy * (cy - 290)
            for k in range(7):
                lf(x0, y0, k * 0.9, 84)
            flower(x0, y0, 48, rose, deep)
            flower(x0 - sx * 76, y0, 24, gold, cream)
            flower(x0, y0 - sy * 74, 24, navy, cream)
    for _ in range(520):
        x, y = g.uniform(230, W - 230), g.uniform(230, H - 230)
        if ((x - cx) / 390) ** 2 + ((y - cy) / 272) ** 2 < 1:
            continue
        lf(x, y, g.random() * 6.28, g.uniform(12, 24))
        if g.random() < 0.28:
            flower(x, y, g.uniform(7, 12), g.choice((rose, navy, gold)), cream)
    for c in (sage, navy, rose, deep, gold, cream):
        def f(d, s, c=c):
            for it in layers[c]:
                if it[0] == "e":
                    _, x, y, r = it
                    d.ellipse([(x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s], fill=255)
                else:
                    d.polygon([(px * s, py * s) for px, py in it[1]], fill=255)
        paint_over(img, mask(W, H, f), solid(c))
    pile = fnoise(H, W, 0.3, 301)
    abrash = fnoise(H, W // 64, 1.5, 302)
    abrash = np.asarray(Image.fromarray((abrash * 255).astype(np.uint8)).resize((W, H)), float) / 255
    img += ((pile - 0.5) * 52 + (abrash - 0.5) * 24)[..., None]
    img = np.asarray(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), float)
    save("地毯_色.jpg", img)
    normal_from_height("地毯_法.png", fnoise(512, 512, 0.4, 303), 3.2)


# ------------------------------------------------------------------ 针织毯、羊毛呢、毛圈
def knit():
    S = 512
    cw, rh = 32, 24
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    u = (xx % cw) / cw
    v = (yy % rh) / rh
    side = np.where(u < 0.5, 1.0, -1.0)
    uu = np.where(u < 0.5, u * 2, (1 - u) * 2)
    vv = (v + (1 - uu) * 0.55) % 1.0
    h = np.sin(np.pi * np.clip(uu * 0.9 + 0.05, 0, 1)) * (0.35 + 0.65 * np.sin(np.pi * vv))
    fz = fnoise(S, S, 0.8, 401)
    a = 168 + h * 82 + (fz - 0.5) * 46
    save("针织_色.jpg", np.stack([a, a, a], -1))
    normal_from_height("针织_法.png", h + fz * 0.25, 3.0)


def wool():
    fz = fnoise(512, 512, 0.5, 411)
    cl = fnoise(512, 512, 2.4, 412)
    a = 222 + (fz - 0.5) * 70 + (cl - 0.5) * 24
    save("呢料_色.jpg", np.stack([a, a, a], -1))
    normal_from_height("呢料_法.png", fz, 2.2)


# ------------------------------------------------------------------ 印花布（抱枕）
def floral_fabric():
    S = 512
    g = random.Random(9)
    img = np.zeros((S, S, 3)) + (240, 231, 214)
    items = {}
    for i in range(5):
        for j in range(5):
            x, y = (i + 0.5 * (j % 2)) * S / 5 + g.uniform(-14, 14), j * S / 5 + g.uniform(-14, 14)
            c = g.choice(((186, 92, 100), (214, 140, 128), (98, 120, 160)))
            for k in range(3):
                t = g.random() * 6.28
                items.setdefault((120, 142, 104), []).append((x + math.cos(t) * 30, y + math.sin(t) * 30, 17, 8, t))
            for k in range(6):
                t = k * 1.047
                items.setdefault(c, []).append((x + math.cos(t) * 13, y + math.sin(t) * 13, 12, 10, t))
            items.setdefault((226, 190, 110), []).append((x, y, 7, 7, 0))
    for c in sorted(items, key=lambda q: 0 if q == (120, 142, 104) else 2 if q == (226, 190, 110) else 1):
        def f(d, s, c=c):
            for x, y, a, b, t in items[c]:
                for dx in (-S, 0, S):
                    for dy in (-S, 0, S):
                        pts = []
                        for k in range(20):
                            q = k * math.pi / 10
                            px, py = a * math.cos(q), b * math.sin(q)
                            pts.append(((x + dx + px * math.cos(t) - py * math.sin(t)) * s, (y + dy + px * math.sin(t) + py * math.cos(t)) * s))
                        d.polygon(pts, fill=255)
        paint_over(img, mask(S, S, f), np.zeros((S, S, 3)) + c)
    wv = fnoise(S, S, 0.3, 421)
    img += ((wv - 0.5) * 30)[..., None]
    save("印花布_色.jpg", img)


# ------------------------------------------------------------------ 书脊图集（32 本）
def book_spines():
    W, H, n = 1024, 512, 32
    g = random.Random(3)
    cols = [(122, 42, 42), (47, 74, 58), (36, 50, 79), (200, 180, 138), (90, 58, 40), (140, 96, 50), (70, 40, 70), (164, 120, 92), (40, 90, 100), (210, 204, 190)]
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for i in range(n):
        c = cols[(i * 7 + i // 10) % len(cols)]
        x0, x1 = i * W // n, (i + 1) * W // n
        d.rectangle([x0, 0, x1, H], fill=c)
        gold = (206, 170, 98) if sum(c) < 420 else (110, 76, 40)
        for y in (26, 36, H - 60, H - 46):
            d.rectangle([x0 + 2, y, x1 - 2, y + 3], fill=gold)
        ly = g.randrange(80, 150)
        d.rectangle([x0 + 4, ly, x1 - 4, ly + 130], fill=tuple(int(v * 0.55) for v in c))
        for k in range(10):
            d.rectangle([x0 + 9 + g.randrange(3), ly + 10 + k * 12, x1 - 9 - g.randrange(5), ly + 15 + k * 12], fill=gold)
        d.ellipse([x0 + 10, H - 110, x1 - 10, H - 98], outline=gold, width=2)
        d.line([x0 + 1, 0, x0 + 1, H], fill=tuple(int(v * 0.4) for v in c), width=3)
    a = np.asarray(im, float)
    u = (np.arange(W) % (W / n)) / (W / n)
    a *= (0.70 + 0.34 * np.sin(np.pi * np.clip(u * 0.92 + 0.04, 0, 1)))[None, :, None]
    a += ((fnoise(H, W, 1.0, 501) - 0.5) * 34)[..., None]
    save("书脊_色.jpg", a)


# ------------------------------------------------------------------ 自己画的风景油画（四幅拼一张）
def paintings():
    W, H = 768, 576
    atlas = Image.new("RGB", (W * 2, H * 2))

    def one(k):
        g = random.Random(40 + k)
        sky_top, sky_bot = [((96, 140, 190), (238, 220, 186)), ((122, 156, 196), (244, 208, 172)), ((88, 134, 196), (214, 228, 236)), ((140, 130, 170), (248, 196, 140))][k]
        a = lerp(sky_top, sky_bot, np.repeat(np.linspace(0, 1, H)[:, None] ** 0.8, W, 1))
        cl = fnoise(H, W, 3.0, 600 + k)
        a = a + np.clip(cl - 0.52, 0, 1)[..., None] * 180 * np.repeat(np.linspace(1, 0, H)[:, None], W, 1)[..., None]
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)

        def ridge(y0, amp, col, f1):
            pts = [(0, H)]
            ph = g.random() * 6
            for x in range(0, W + 8, 8):
                pts.append((x, y0 + amp * math.sin(x / W * f1 + ph) + amp * 0.4 * math.sin(x / W * f1 * 3.1 + ph * 2) + g.uniform(-3, 3)))
            pts.append((W, H))
            d.polygon(pts, fill=col)

        def dab(x, y, r, col, n, spread):
            for _ in range(n):
                t, rr = g.random() * 6.28, g.random() ** 0.5
                px, py = x + math.cos(t) * r * rr, y + math.sin(t) * r * rr * spread
                s = g.uniform(3, 9)
                light = 1.25 if (px - x) - (py - y) < -r * 0.3 else (0.72 if (py - y) > r * 0.3 else 1.0)
                d.ellipse([px - s, py - s * 0.7, px + s, py + s * 0.7], fill=tuple(int(min(255, max(0, v * light + g.uniform(-12, 12)))) for v in col))
        ridge(H * 0.50, 36, (118, 140, 160), 7)
        ridge(H * 0.60, 28, (104, 132, 108) if k != 3 else (150, 106, 80), 9)
        if k in (0, 2):   # 远处城堡
            x, y = W * (0.62 if k == 0 else 0.30), H * 0.53
            stone, roof = (232, 222, 204), (84, 98, 140)
            d.rectangle([x - 70, y - 40, x + 70, y + 30], fill=stone)
            for dx, hh in ((-76, 74), (-30, 96), (30, 84), (76, 68)):
                d.rectangle([x + dx - 15, y - hh, x + dx + 15, y + 30], fill=(214, 204, 186) if dx > 0 else stone)
                d.polygon([(x + dx - 20, y - hh), (x + dx, y - hh - 46), (x + dx + 20, y - hh)], fill=roof)
                d.rectangle([x + dx - 3, y - hh + 12, x + dx + 3, y - hh + 24], fill=(70, 62, 66))
        ridge(H * 0.70, 22, (112, 134, 78) if k != 3 else (164, 122, 62), 5)
        if k in (1, 2):   # 湖
            d.ellipse([W * 0.12, H * 0.70, W * 0.92, H * 0.90], fill=(140, 172, 190))
            for _ in range(240):
                x, y = g.uniform(W * 0.2, W * 0.84), g.uniform(H * 0.73, H * 0.87)
                d.line([x, y, x + g.uniform(8, 34), y], fill=g.choice(((214, 228, 232), (110, 140, 164), (236, 214, 190))), width=3)
            if k == 1:
                for sx, sy in ((W * 0.46, H * 0.79), (W * 0.56, H * 0.82)):
                    d.ellipse([sx - 22, sy - 8, sx + 22, sy + 8], fill=(250, 248, 242))
                    d.line([sx + 14, sy - 2, sx + 24, sy - 26, sx + 34, sy - 24], fill=(250, 248, 242), width=5)
                    d.ellipse([sx + 32, sy - 27, sx + 40, sy - 22], fill=(232, 140, 50))
        greens = [(74, 104, 60), (96, 122, 56), (60, 88, 66)] if k != 3 else [(190, 96, 36), (214, 150, 46), (150, 60, 34)]
        for side in (0.08, 0.93):
            x = W * side
            d.rectangle([x - 9, H * 0.46, x + 9, H * 0.86], fill=(84, 60, 44))
            for i in range(7):
                dab(x + g.uniform(-56, 56), H * 0.42 + g.uniform(-92, 60), g.uniform(34, 62), g.choice(greens), 150, 0.8)
        for _ in range(46):
            dab(g.uniform(0, W), g.uniform(H * 0.66, H * 0.72), g.uniform(8, 20), g.choice(greens), 30, 0.7)
        ridge(H * 0.88, 16, (98, 112, 58), 8)
        for _ in range(900):
            x, y = g.uniform(0, W), g.uniform(H * 0.86, H)
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=g.choice(((230, 208, 90), (214, 92, 90), (244, 240, 230), (150, 110, 180), (90, 110, 50), (126, 146, 66))))
        b = np.asarray(im.filter(ImageFilter.GaussianBlur(0.8)), float)
        br = fnoise(H, W, 0.9, 700 + k)
        br2 = np.asarray(Image.fromarray((fnoise(H // 4, W, 0.5, 710 + k) * 255).astype(np.uint8)).resize((W, H)), float) / 255
        b += ((br - 0.5) * 34 + (br2 - 0.5) * 18)[..., None]
        return Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
    for k in range(4):
        atlas.paste(one(k), ((k % 2) * W, (k // 2) * H))
    atlas.resize((1024, 768), Image.LANCZOS).save(os.path.join(D, "油画_色.jpg"), quality=90)
    print("油画")


# ------------------------------------------------------------------ 书页、曲奇、跳棋盘、藤编、陶砖、花瓣、叶子、火苗
def page():
    W, H = 512, 360
    im = Image.new("RGB", (W, H), (244, 238, 222))
    d = ImageDraw.Draw(im)
    g = random.Random(2)
    for side in (0, 1):
        x0 = 24 + side * 256
        for k in range(17):
            if side == 1 and 3 <= k <= 9:
                continue
            x = x0
            while x < x0 + 200:
                w = g.randrange(8, 24)
                d.rectangle([x, 30 + k * 18, min(x + w, x0 + 208), 35 + k * 18], fill=(92, 84, 78))
                x += w + 6
    d.rectangle([300, 84, 476, 196], fill=(168, 196, 216))
    d.polygon([(300, 196), (360, 150), (420, 180), (476, 140), (476, 196)], fill=(120, 150, 90))
    d.rectangle([368, 122, 420, 170], fill=(230, 218, 200))
    for x in (368, 394, 420):
        d.polygon([(x - 10, 122), (x, 96), (x + 10, 122)], fill=(120, 80, 110))
    d.ellipse([436, 94, 460, 118], fill=(246, 206, 90))
    a = np.asarray(im, float)
    xx = np.arange(W)
    a *= (1 - 0.35 * np.exp(-((xx - 256) / 26.0) ** 2))[None, :, None]
    save("书页_色.jpg", a)


def cookie():
    S = 256
    n = fnoise(S, S, 1.8, 801)
    a = lerp((168, 108, 52), (232, 184, 108), np.clip(fnoise(S, S, 2.4, 802) * 1.3 - 0.15, 0, 1))
    a += ((n - 0.5) * 50)[..., None]
    g = random.Random(4)

    def chips(d, s):
        for _ in range(26):
            x, y = g.uniform(20, S - 20), g.uniform(20, S - 20)
            pts = [((x + math.cos(k) * g.uniform(7, 15)) * s, (y + math.sin(k) * g.uniform(7, 15)) * s) for k in (0, 1.2, 2.3, 3.4, 4.5, 5.5)]
            d.polygon(pts, fill=255)
    m = mask(S, S, chips)
    paint_over(a, m, np.zeros((S, S, 3)) + (70, 38, 24))
    save("曲奇_色.jpg", a)
    normal_from_height("曲奇_法.png", n * 0.5 + m * 0.5, 4.0)


def checkers():
    S = 512
    n = fnoise(S, S, 2.0, 811)
    stripe = np.asarray(Image.fromarray((fnoise(S, 24, 1.2, 812) * 255).astype(np.uint8)).resize((S, S)), float) / 255
    a = lerp((190, 140, 86), (226, 184, 128), np.clip(stripe * 0.7 + n * 0.3, 0, 1))
    c = S / 2
    R = S * 0.47
    tri = lambda off, r=R: [(c + r * math.cos(off + k * 2.0944), c + r * math.sin(off + k * 2.0944)) for k in range(3)]
    for off in (-math.pi / 2, math.pi / 2):
        paint_over(a, mask(S, S, lambda d, s, off=off: d.polygon([(x * s, y * s) for x, y in tri(off)], fill=255)), np.zeros((S, S, 3)) + (238, 214, 170))
    cols = [(188, 52, 48), (40, 100, 160), (58, 130, 76), (222, 170, 40), (120, 70, 140), (60, 60, 60)]
    u = R * 0.5774 / 4
    for k in range(6):
        t = -math.pi / 2 + k * math.pi / 3
        t0, t1 = t - math.pi / 6, t + math.pi / 6
        tip = (c + R * math.cos(t), c + R * math.sin(t))
        ri = R / math.sqrt(3)
        p0, p1 = (c + ri * math.cos(t0), c + ri * math.sin(t0)), (c + ri * math.cos(t1), c + ri * math.sin(t1))
        paint_over(a, mask(S, S, lambda d, s, p0=p0, p1=p1, tip=tip: d.polygon([(p0[0] * s, p0[1] * s), (tip[0] * s, tip[1] * s), (p1[0] * s, p1[1] * s)], fill=255)) * 0.75, np.zeros((S, S, 3)) + cols[k])
    save("跳棋盘_色.jpg", a)


def rattan():
    S = 512
    cell = 32
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    ix, iy = (xx // cell).astype(int), (yy // cell).astype(int)
    u, v = (xx % cell) / cell, (yy % cell) / cell
    horiz = (ix + iy) % 2 == 0
    strand = np.where(horiz, np.sin(np.pi * ((v * 3) % 1.0)), np.sin(np.pi * ((u * 3) % 1.0)))
    arch = np.where(horiz, np.sin(np.pi * u), np.sin(np.pi * v))
    h = np.clip(strand * (0.45 + 0.55 * arch), 0, 1)
    tone = fnoise(S, S, 2.2, 821)
    a = lerp((92, 62, 34), (214, 176, 118), np.clip(h * 0.85 + (tone - 0.5) * 0.6, 0, 1))
    save("藤编_色.jpg", a)
    normal_from_height("藤编_法.png", h, 3.4)


def honey_rattan():
    """浅蜜色藤皮：顺长的细纤维 + 偶尔一道竹节。"""
    S = 512
    g = np.random.default_rng(841)
    f = np.fft.rfft2(g.standard_normal((S, S)))
    ky = np.fft.fftfreq(S)[:, None] * S
    kx = np.fft.rfftfreq(S)[None, :] * S
    k = np.sqrt((kx * 12) ** 2 + ky ** 2)
    k[0, 0] = 1
    f *= k ** -1.0
    f[0, 0] = 0
    fib = np.fft.irfft2(f, s=(S, S))
    fib = np.clip((fib - fib.mean()) / (fib.std() * 4) + 0.5, 0, 1)
    tone = fnoise(S, S, 2.4, 842)
    xx = np.mgrid[0:S, 0:S][1].astype(float)
    node = sum(np.exp(-(((xx - u + S / 2) % S - S / 2) / 3.0) ** 2) for u in (61, 247, 402))
    a = lerp((184, 136, 74), (242, 208, 148), np.clip(fib + (tone - 0.5) * 0.45, 0, 1))
    a -= node[..., None] * np.array((34, 30, 22))
    save("蜜藤_色.jpg", a)
    normal_from_height("蜜藤_法.png", fib * 0.8 + np.clip(node, 0, 1) * 0.3, 2.2)


def pot_clay():
    """红陶花盆：没有砖缝的陶土面。"""
    S = 512
    n1, n2 = fnoise(S, S, 2.4, 851), fnoise(S, S, 0.9, 852)
    a = lerp((150, 80, 50), (192, 114, 78), n1) + ((n2 - 0.5) * 30)[..., None]
    save("陶盆_色.jpg", a)
    normal_from_height("陶盆_法.png", n1 * 0.4 + n2 * 0.6, 1.6)


def terracotta():
    S = 1024
    cell = S // 4
    g = random.Random(8)
    a = np.zeros((S, S, 3))
    n1, n2 = fnoise(S, S, 2.4, 831), fnoise(S, S, 0.8, 832)
    for i in range(4):
        for j in range(4):
            c = np.array(g.choice(((184, 104, 72), (170, 92, 62), (196, 118, 82), (160, 86, 60))), float)
            a[i * cell:(i + 1) * cell, j * cell:(j + 1) * cell] = c
    a += ((n1 - 0.5) * 60 + (n2 - 0.5) * 34)[..., None]
    yy, xx = np.mgrid[0:S, 0:S]
    dist = np.minimum(np.minimum(xx % cell, cell - xx % cell), np.minimum(yy % cell, cell - yy % cell)).astype(float)
    grout = np.clip((8 - dist) / 3, 0, 1)
    a = a * (1 - grout[..., None]) + (np.array((196, 180, 160)) + ((n2 - 0.5) * 30)[..., None]) * grout[..., None]
    save("陶砖_色.jpg", a)
    normal_from_height("陶砖_法.png", np.clip(dist / 14, 0, 1) * 0.7 + n2 * 0.3, 2.6)
    save("陶砖_糙.jpg", 150 + grout * 80 + (n1 - 0.5) * 70)


def petals_leaves():
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    u, v = xx / (S - 1) - 0.5, 1 - yy / (S - 1)
    veins = np.sin((u / (v + 0.25)) * 46) * 0.5 + 0.5
    n = fnoise(S, S, 2.0, 841)
    a = 196 + v * 62 - np.abs(u) * 30 + (veins - 0.5) * 20 + (n - 0.5) * 26
    save("花瓣_色.jpg", np.stack([a, a, a], -1))
    mid = np.exp(-(u / 0.018) ** 2)
    side = np.clip(np.sin((v - np.abs(u) * 0.9) * 52) * 3 - 2, 0, 1)
    b = 184 + (fnoise(S, S, 1.6, 842) - 0.5) * 80 + mid * 66 + side * 30 - np.abs(u) * 40
    save("叶子_色.jpg", np.stack([b, b, b], -1))
    normal_from_height("叶子_法.png", mid * 0.6 + side * 0.4 + n * 0.3, 3.0)


def flame():
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(float)
    u, v = xx / (S - 1) - 0.5, 1 - yy / (S - 1)
    n = fnoise(S, S, 2.4, 851)
    wob = (np.roll(n, 40, 1) - 0.5) * 0.28 * v
    wid = 0.42 * np.sin(np.pi * np.clip(v * 0.82 + 0.14, 0, 1)) * (1 - v * 0.55)
    core = np.clip(1 - np.abs(u + wob) / np.maximum(wid, 0.01), 0, 1)
    alpha = np.clip(core * 1.8, 0, 1) * np.clip((1.05 - v - (n - 0.5) * 0.7) * 2.2, 0, 1)
    t = np.clip(core * (1 - v), 0, 1)
    rgb = lerp((220, 60, 10), (255, 236, 150), np.clip(t * 1.6, 0, 1))
    save("火苗_色.png", np.concatenate([rgb, alpha[..., None] * 255], -1))


if __name__ == "__main__":
    for f in (foyer_floor, paint_grain, lambda: damask("蓝墙布", (170, 188, 200), (196, 210, 218)),
              lambda: damask("暖墙布", (236, 222, 194), (250, 240, 216)), rug, knit, wool, floral_fabric, book_spines,
              paintings, page, cookie, checkers, rattan, honey_rattan, pot_clay, terracotta, petals_leaves, flame):
        f()
    print("总 %.1f MB" % (sum(os.path.getsize(os.path.join(D, f)) for f in os.listdir(D)) / 1e6))

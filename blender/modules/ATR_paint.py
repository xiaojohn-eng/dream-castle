# -*- coding: utf-8 -*-
"""ATR_paint.py —— 中庭自画贴图（CC0，本项目自建）：踏步压花图集、暖白大理石、吊顶花天、轿厢花顶。"""
import math
import os

import bpy
import numpy as np
import kit


def save_png(arr, name, path, alpha=True):
    h, w = arr.shape[:2]
    if arr.shape[2] == 3:
        arr = np.dstack([arr, np.ones((h, w), np.float32)])
    img = bpy.data.images.new(name, w, h, alpha=alpha)
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    out = bpy.data.images.load(path, check_existing=True)
    out.name = name
    return out


class Canvas:
    def __init__(self, W, H, bg=(0.9, 0.86, 0.8), a=0.0):
        self.W, self.H = W, H
        self.rgb = np.zeros((H, W, 3), np.float32) + np.array(bg, np.float32)
        self.a = np.full((H, W), a, np.float32)

    def paint(self, cx, cy, rad, fn, wrap=False):
        r = int(rad) + 3
        x0, x1 = int(cx) - r, int(cx) + r + 1
        y0, y1 = int(cy) - r, int(cy) + r + 1
        if not wrap:
            x0, x1 = max(x0, 0), min(x1, self.W)
            y0, y1 = max(y0, 0), min(y1, self.H)
            if x0 >= x1 or y0 >= y1:
                return
        xs = np.arange(x0, x1)
        ys = np.arange(y0, y1)
        X = (xs[None, :] - cx).astype(np.float32) * np.ones((len(ys), 1), np.float32)
        Y = (ys[:, None] - cy).astype(np.float32) * np.ones((1, len(xs)), np.float32)
        col, al = fn(X, Y)
        ix = np.ix_(ys % self.H, xs % self.W)
        sr, sa = self.rgb[ix], self.a[ix]
        self.rgb[ix] = sr * (1 - al[..., None]) + col * al[..., None]
        self.a[ix] = sa * (1 - al) + al

    def rgba(self):
        return np.dstack([self.rgb, self.a])


def _c(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def petals(cv, rng, cx, cy, R, n, base, tip, rot, wid, inner=0.0, notch=0.0, alpha=0.96, vein=0.12, wrap=False):
    base, tip = _c(base), _c(tip)
    for k in range(n):
        ph = rot + 2 * math.pi * k / n + rng.normal(0, 0.07)
        Lk = R * (1 + rng.normal(0, 0.06))
        bw = R * wid * (1 + rng.normal(0, 0.08))

        def fn(dx, dy, ph=ph, Lk=Lk, bw=bw):
            u = dx * math.cos(ph) + dy * math.sin(ph)
            v = -dx * math.sin(ph) + dy * math.cos(ph)
            a = (Lk - inner * R) / 2
            uc = inner * R + a
            wav = 1 + 0.045 * np.sin(v / max(bw, 1) * 9 + k)
            e = ((u - uc) / (a * wav)) ** 2 + (v / bw) ** 2
            if notch:
                e = e + notch * np.clip((u - Lk * 0.8) / (Lk * 0.2), 0, 1) * np.clip(1 - np.abs(v) / (bw * 0.25), 0, 1)
            m = np.clip((1 - e) * a * 0.45, 0, 1)
            t = np.clip((u - inner * R) / (Lk - inner * R + 1e-6), 0, 1)
            col = base[None, None, :] * (1 - t[..., None]) + tip[None, None, :] * t[..., None]
            ang = np.arctan2(v, np.maximum(u, 1.0))
            stripe = 1 - vein * np.clip(np.cos(ang * 26) - 0.55, 0, 1) * np.clip(1 - t, 0, 1) * 2
            rim = 1 - 0.14 * np.clip((e - 0.6) * 2.5, 0, 1)
            col = col * (stripe * rim)[..., None]
            col = col * (0.95 + 0.07 * rng.random(u.shape))[..., None]
            return np.clip(col, 0, 1), m * alpha
        cv.paint(cx, cy, Lk + 4, fn, wrap)


def disk(cv, rng, cx, cy, R, c1, c2, grain=0.35, alpha=0.98, wrap=False):
    c1, c2 = _c(c1), _c(c2)

    def fn(dx, dy):
        rho = np.hypot(dx, dy)
        m = np.clip(R - rho + 0.5, 0, 1)
        t = np.clip(rho / R, 0, 1)
        col = c1[None, None, :] * (1 - t[..., None]) + c2[None, None, :] * t[..., None]
        dots = (rng.random(rho.shape) > 1 - grain).astype(np.float32)
        col = col * (1 - 0.35 * dots[..., None])
        return col, m * alpha
    cv.paint(cx, cy, R, fn, wrap)


def line(cv, pts, width, col, alpha=0.9, wrap=False):
    col = _c(col)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 1.2))
        for s in np.linspace(0, 1, n):
            cv.paint(x0 + (x1 - x0) * s, y0 + (y1 - y0) * s, width,
                     lambda dx, dy: (np.broadcast_to(col, dx.shape + (3,)),
                                     np.clip(width - np.hypot(dx, dy), 0, 1) * alpha), wrap)


def leaf(cv, rng, cx, cy, L, W, rot, col, serr=0.0, alpha=0.95, wrap=False):
    col = _c(col)

    def fn(dx, dy):
        u = dx * math.cos(rot) + dy * math.sin(rot) + L / 2
        v = -dx * math.sin(rot) + dy * math.cos(rot)
        t = np.clip(u / L, 0, 1)
        w = W * np.maximum(np.sin(np.pi * np.clip(t, 0, 1) ** 0.85), 0) ** 0.8 * (1 + serr * np.abs(np.sin(u / L * 42)))
        m = np.clip((w - np.abs(v)) * 0.9, 0, 1) * ((u > 0) & (u < L))
        mid = np.clip(1.8 - np.abs(v) * 1.2, 0, 1)
        side = np.clip(1 - np.abs(((u - np.abs(v) * 1.5) % (L / 7)) - L / 14) / 1.3, 0, 1) * (np.abs(v) < w * 0.8)
        c = col[None, None, :] * (0.85 + 0.3 * t)[..., None]
        c = c + (mid * 0.22 + side * 0.14)[..., None]
        c = c * (0.93 + 0.1 * rng.random(u.shape))[..., None]
        return np.clip(c, 0, 1), m * alpha
    cv.paint(cx, cy, L / 2 + W + 3, fn, wrap)


def fern_frond(cv, rng, cx, cy, ang, L, col, wrap=False):
    pts = []
    for i in range(21):
        s = i / 20
        a = ang + 0.9 * s
        x = cx + math.cos(ang + 0.45 * s) * L * s
        y = cy + math.sin(ang + 0.45 * s) * L * s
        pts.append((x, y))
    line(cv, pts, 2.2, "#4E6B2A", 0.9, wrap)
    for i in range(2, 20):
        x, y = pts[i]
        dx, dy = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
        d = math.atan2(dy, dx)
        ln = L * 0.17 * (1 - i / 26)
        for s in (-1, 1):
            a = d + s * 1.05
            leaf(cv, rng, x + math.cos(a) * ln / 2, y + math.sin(a) * ln / 2, ln, ln * 0.19, a, col, wrap=wrap)


ROSE = [("#7E0E33", "#D63A62"), ("#C24578", "#FFAFC6"), ("#C84B22", "#FFB07A"), ("#7A4EA8", "#CDAAEF"),
        ("#D8A93A", "#FFE9A0")]


def rose(cv, rng, cx, cy, R, kind):
    b, t = ROSE[kind % len(ROSE)]
    petals(cv, rng, cx, cy, R, 6, b, t, rng.uniform(0, 6.3), 0.62, 0.10, notch=0.8)
    petals(cv, rng, cx, cy, R * 0.74, 5, b, t, rng.uniform(0, 6.3), 0.60, 0.08, notch=0.6)
    petals(cv, rng, cx, cy, R * 0.52, 5, b, b, rng.uniform(0, 6.3), 0.62, 0.02)
    petals(cv, rng, cx, cy, R * 0.34, 4, b, t, rng.uniform(0, 6.3), 0.66, 0.0)
    disk(cv, rng, cx, cy, R * 0.11, "#E9B23C", b, 0.5)


def pansy(cv, rng, cx, cy, R, v):
    pal = [("#3C1E78", "#8E6CE0", "#FFD94A"), ("#B81E5A", "#FF8EB0", "#FFF0B0"), ("#E28A12", "#FFD760", "#7A2F10")]
    b, t, c = pal[v % 3]
    rot = rng.uniform(0, 6.3)
    for k, (ph, sz, w) in enumerate(((-0.55, 0.92, 0.55), (0.55, 0.92, 0.55), (1.95, 0.85, 0.48), (-1.95, 0.85, 0.48),
                                     (3.14, 1.0, 0.72))):
        petals(cv, rng, cx, cy, R * sz, 1, b if k >= 2 else t, t, rot + ph, w, 0.0)
    for ph in (1.95, -1.95, 3.14):
        petals(cv, rng, cx, cy, R * 0.45, 1, "#1C0B35", b, rot + ph, 0.42, 0.0)
    disk(cv, rng, cx, cy, R * 0.12, c, "#FFFFFF", 0.3)


def daisy(cv, rng, cx, cy, R, v):
    pal = [("#F2EAD8", "#FFFFFF"), ("#E86FA0", "#FFC4DA"), ("#F0A030", "#FFE07A")]
    b, t = pal[v % 3]
    petals(cv, rng, cx, cy, R, 17, b, t, rng.uniform(0, 6.3), 0.12, 0.16, vein=0.05)
    petals(cv, rng, cx, cy, R * 0.8, 13, b, t, rng.uniform(0, 6.3), 0.13, 0.18, vein=0.05)
    disk(cv, rng, cx, cy, R * 0.24, "#F7C531", "#B76B12", 0.55)


def cosmos(cv, rng, cx, cy, R, v):
    pal = [("#A31255", "#FF7EB6"), ("#D0352B", "#FF8F70"), ("#5340B8", "#B7A6FF")]
    b, t = pal[v % 3]
    petals(cv, rng, cx, cy, R, 8, b, t, rng.uniform(0, 6.3), 0.34, 0.14, notch=1.0, vein=0.2)
    disk(cv, rng, cx, cy, R * 0.2, "#FFD23C", "#8A4B08", 0.6)


def floret(cv, rng, cx, cy, R, c0, c1):
    petals(cv, rng, cx, cy, R, 4, c0, c1, rng.uniform(0, 1.6), 0.52, 0.04)
    disk(cv, rng, cx, cy, R * 0.16, "#F6E8A0", c0, 0.2)


def hydrangea_bunch(cv, rng, cx, cy, R, v):
    pal = [("#3F64C8", "#A9CBFF"), ("#8A4CC0", "#E0BCFF"), ("#D0447E", "#FFC0D8")]
    b, t = pal[v % 3]
    for _ in range(14):
        a, r = rng.uniform(0, 6.3), R * math.sqrt(rng.random())
        floret(cv, rng, cx + r * math.cos(a), cy + r * math.sin(a), R * rng.uniform(0.24, 0.36), b, t)


def pressed_atlas(path, seed=7):
    """2 列 × 6 行 = 12 格，每格 1.8 m × 0.6 m（1024×341）。透明底；花瓣几乎不透明。"""
    TW, TH = 1024, 341
    atlas = np.zeros((TH * 6, TW * 2, 4), np.float32)
    big = [lambda c, r, x, y, R, i: rose(c, r, x, y, R, i), pansy, daisy, cosmos]
    for t in range(12):
        rng = np.random.default_rng(seed + 31 * t)
        cv = Canvas(TW, TH, (0.94, 0.9, 0.86), 0.0)
        # 藤和蕨做底
        for _ in range(3):
            fern_frond(cv, rng, rng.uniform(40, TW - 40), rng.uniform(40, TH - 40), rng.uniform(0, 6.3),
                       rng.uniform(150, 260), ["#4F8A35", "#2F6B38", "#7BA340"][rng.integers(3)])
        for _ in range(8):
            x, y = rng.uniform(20, TW - 20), rng.uniform(20, TH - 20)
            a = rng.uniform(0, 6.3)
            pts = [(x + math.cos(a + 1.4 * s) * 120 * s, y + math.sin(a + 1.4 * s) * 120 * s) for s in np.linspace(0, 1, 14)]
            line(cv, pts, 2.0, "#5A7A2C", 0.85)
        for _ in range(18):
            L = rng.uniform(55, 105)
            leaf(cv, rng, rng.uniform(30, TW - 30), rng.uniform(30, TH - 30), L, L * rng.uniform(0.2, 0.28),
                 rng.uniform(0, 6.3), ["#3F7A2E", "#5C9A38", "#2E5E34", "#86A83C"][rng.integers(4)], serr=0.08)
        # 主花：沿长边一字铺开，每格的花样不同
        cur = 95.0
        k = 0
        while cur < TW - 80:
            y = TH * (0.34 if k % 2 == 0 else 0.66) + rng.uniform(-28, 28)
            R = rng.uniform(58, 80)
            kind = (t + k * 5 + k // 2) % 4
            v = (t + k) % 5
            if kind == 0:
                rose(cv, rng, cur, y, R, v)
            elif kind == 1:
                pansy(cv, rng, cur, y, R * 0.88, v)
            elif kind == 2:
                daisy(cv, rng, cur, y, R * 0.9, v)
            else:
                cosmos(cv, rng, cur, y, R * 0.92, v)
            cur += rng.uniform(135, 180)
            k += 1
        for i in range(7):
            x, y = rng.uniform(40, TW - 40), rng.uniform(36, TH - 36)
            if i % 2 == 0:
                hydrangea_bunch(cv, rng, x, y, rng.uniform(36, 48), t + i)
            else:
                daisy(cv, rng, x, y, rng.uniform(24, 34), t + i)
        for _ in range(40):
            floret(cv, rng, rng.uniform(15, TW - 15), rng.uniform(15, TH - 15), rng.uniform(9, 15),
                   "#2F6FD8", "#9FD0FF")
        row, col = t // 2, t % 2
        atlas[row * TH:(row + 1) * TH, col * TW:(col + 1) * TW] = cv.rgba()
    # 透明处铺上邻近花色，避免缩图发黑
    rgb, al = atlas[..., :3], atlas[..., 3]
    rgb = np.where(al[..., None] > 0.01, rgb, np.array((0.8, 0.74, 0.7), np.float32))
    # 真的压花是褪了一点色、发暖、薄得透光、带纸纤维的，不是贴纸
    lum = (rgb[..., 0] * 0.3 + rgb[..., 1] * 0.55 + rgb[..., 2] * 0.15)[..., None]
    rgb = (rgb * 0.74 + lum * 0.26) * np.array((1.0, 0.965, 0.9), np.float32)
    g = np.random.default_rng(seed)
    fib = _tn(1024, 180, g)
    H, W = al.shape
    fib = np.tile(fib, (H // 1024 + 1, W // 1024 + 1))[:H, :W]
    rgb = rgb * (0.9 + 0.2 * fib)[..., None]
    al = al * (0.7 + 0.24 * fib)
    return save_png(np.dstack([rgb, al]).astype(np.float32), "ATR_压花图集", path)


def _noise(S, scale, rng):
    n = S // scale + 3
    g = rng.random((n, n)).astype(np.float32)
    x = np.arange(S) / scale
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    a = g[np.ix_(i, i)]
    b = g[np.ix_(i, i + 1)]
    c = g[np.ix_(i + 1, i)]
    d = g[np.ix_(i + 1, i + 1)]
    return (a * (1 - f) + b * f) * (1 - f[:, None]) + (c * (1 - f) + d * f) * f[:, None]


def warm_marble(path, S=1024, seed=3, base="#F3EADB", vein="#C4A474", vein2="#D9CBB4"):
    rng = np.random.default_rng(seed)
    base, vein, vein2 = _c(base), _c(vein), _c(vein2)
    yy, xx = np.meshgrid(np.arange(S, dtype=np.float32), np.arange(S, dtype=np.float32), indexing="ij")
    warp = _noise(S, 180, rng) * 230 + _noise(S, 60, rng) * 70 + _noise(S, 18, rng) * 18
    cloud = _noise(S, 240, rng) * 0.6 + _noise(S, 80, rng) * 0.4
    rgb = base[None, None, :] * (0.95 + 0.09 * cloud)[..., None]
    for ang, per, col, k, th in ((0.7, 300.0, vein, 0.75, 0.035), (2.2, 190.0, vein2, 0.65, 0.07),
                                 (1.35, 120.0, vein, 0.28, 0.02)):
        d = (xx * math.cos(ang) + yy * math.sin(ang) + warp * (1.0 if per > 200 else 0.7))
        s = np.abs(np.sin(d / per * math.pi))
        m = np.clip((th - s) / th, 0, 1) ** 1.4 * (0.45 + 0.55 * _noise(S, 90, rng))
        rgb = rgb * (1 - (m * k)[..., None]) + col[None, None, :] * (m * k)[..., None]
    rgb = rgb * (0.985 + 0.03 * rng.random((S, S)))[..., None]
    return save_png(rgb, "ATR_暖白大理石", path, alpha=False)


def fresco(path, size_m=(13.8, 13.8), S=2048, hole_r=5.186, seed=5):
    """吊顶花天：中心（洞口）往外——金圈、花环、蓝天白云带金星、金边。只画在实心吊顶上。"""
    rng = np.random.default_rng(seed)
    cv = Canvas(S, S, (0.95, 0.9, 0.8), 1.0)
    pxm = S / size_m[0]
    c = S / 2
    yy, xx = np.meshgrid(np.arange(S, dtype=np.float32), np.arange(S, dtype=np.float32), indexing="ij")
    rho = np.hypot(xx - c, yy - c) / pxm
    sky0, sky1 = _c("#BFD9F2"), _c("#6F9BD8")
    t = np.clip((rho - 5.3) / 1.4, 0, 1)
    sky = sky0[None, None, :] * (1 - t[..., None]) + sky1[None, None, :] * t[..., None]
    cl = _noise(S, 190, rng) * 0.55 + _noise(S, 70, rng) * 0.3 + _noise(S, 26, rng) * 0.15
    cl = np.clip((cl - 0.45) * 3.2, 0, 1)
    sky = sky * (1 - cl[..., None]) + _c("#FFF6EA")[None, None, :] * cl[..., None]
    cv.rgb[:] = sky
    cream, gold, gold2 = _c("#F4EBD7"), _c("#C9A24E"), _c("#E6C878")

    def band(r0, r1, col):
        m = np.clip((rho - r0) * pxm + 0.5, 0, 1) * np.clip((r1 - rho) * pxm + 0.5, 0, 1)
        cv.rgb[:] = cv.rgb * (1 - m[..., None]) + col[None, None, :] * m[..., None]
    band(0, 5.62, cream)
    band(5.19, 5.26, gold)
    band(5.56, 5.62, gold)
    band(6.62, 6.68, gold)
    band(6.68, 12, cream)
    band(6.74, 6.76, gold2)
    # 花环（洞口一圈）
    n = 150
    for i in range(n):
        a = 2 * math.pi * i / n
        r = (5.41 + 0.05 * math.sin(a * 24)) * pxm
        x, y = c + r * math.cos(a), c + r * math.sin(a)
        for s in (-1, 1):
            leaf(cv, rng, x + s * 6, y + s * 8, 34, 8, a + 1.57 + s * 0.7, ["#4F8235", "#76A043"][i % 2])
        if i % 3 == 0:
            rose(cv, rng, x, y, 19, i // 3)
        else:
            floret(cv, rng, x + rng.uniform(-7, 7), y + rng.uniform(-7, 7), 9, "#D0567F" if i % 2 else "#7E6CC8", "#FFD2E2")
    # 金星和四角卷草花束
    for _ in range(260):
        a = rng.uniform(0, 6.3)
        r = rng.uniform(5.8, 6.55) * pxm
        petals(cv, rng, c + r * math.cos(a), c + r * math.sin(a), rng.uniform(5, 11), 4, "#E8B93C", "#FFF0B0",
               0.0, 0.2, 0.0, vein=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = c + sx * 5.75 * pxm, c + sy * 5.75 * pxm
            for k in range(14):
                a = rng.uniform(0, 6.3)
                leaf(cv, rng, x + math.cos(a) * 60, y + math.sin(a) * 60, 80, 17, a, ["#4F8235", "#76A043"][k % 2])
            rose(cv, rng, x, y, 62, 1 if sx > 0 else 2)
            for k in range(6):
                a = k * 1.05 + 0.3
                (rose if k % 2 else daisy)(cv, rng, x + math.cos(a) * 78, y + math.sin(a) * 78, 30, k)
    return save_png(cv.rgb, "ATR_吊顶花天", path, alpha=False)


def cab_ceiling(path, W=512, H=384, seed=9):
    """轿厢顶：深蓝底金花。"""
    rng = np.random.default_rng(seed)
    cv = Canvas(W, H, (0.11, 0.18, 0.36), 1.0)
    for x in range(0, W + 1, 96):
        for y in range(0, H + 1, 96):
            petals(cv, rng, x, y, 26, 8, "#C99A3A", "#FFE9A8", 0.0, 0.22, 0.1, vein=0)
            disk(cv, rng, x, y, 7, "#FFF2C0", "#C99A3A", 0.2)
            petals(cv, rng, x + 48, y + 48, 11, 4, "#FFE9A8", "#FFFFFF", 0.0, 0.2, 0.0, vein=0)
    petals(cv, rng, W / 2, H / 2, 70, 12, "#B8861E", "#FFE9A8", 0.0, 0.1, 0.25, vein=0)
    disk(cv, rng, W / 2, H / 2, 16, "#FFF6D0", "#D8A93A", 0.15)
    return save_png(cv.rgb, "ATR_轿厢花顶", path, alpha=False)


def tex_mat(img, name, rough=0.35, emit=0.0, metallic=0.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    if emit > 0:
        nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metallic
    return m


# ================================================================ 网页也看得见的料子：颜色 / 法线 / 粗糙度贴图
def _tn(S, cells, rng):
    """可无缝平铺的值噪声，0..1。"""
    g = rng.random((cells, cells)).astype(np.float32)
    x = np.arange(S) * cells / S
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    a, b, c, d = g[np.ix_(i, i)], g[np.ix_(i, j)], g[np.ix_(j, i)], g[np.ix_(j, j)]
    return (a * (1 - f) + b * f) * (1 - f[:, None]) + (c * (1 - f) + d * f) * f[:, None]


def _normal(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return (n * 0.5 + 0.5).astype(np.float32)


def _data(arr, name, path):
    img = save_png(arr, name, path, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    return img


def _gray(v):
    return np.dstack([v, v, v]).astype(np.float32)


def pbr(m, col=None, nrm=None, rgh=None, repeat=1.0, nstr=1.0):
    """给材质接颜色 / 粗糙度 / 法线图（glTF 认得的接法）。repeat：每个 UV 单位（约 1 m）铺几次。"""
    nt = m.node_tree
    L = nt.links
    bs = nt.nodes.get("Principled BSDF")
    vec = None
    if repeat != 1.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (repeat, repeat, 1.0)
        L.new(tc.outputs["UV"], mp.inputs["Vector"])
        vec = mp.outputs["Vector"]

    def tex(img):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        if vec is not None:
            L.new(vec, n.inputs["Vector"])
        return n

    def cut(sock):
        for l in list(bs.inputs[sock].links):
            L.remove(l)
    if col is not None:
        cut("Base Color")
        L.new(tex(col).outputs["Color"], bs.inputs["Base Color"])
    if rgh is not None:
        cut("Roughness")
        s = nt.nodes.new("ShaderNodeSeparateColor")
        L.new(tex(rgh).outputs["Color"], s.inputs[0])
        L.new(s.outputs["Green"], bs.inputs["Roughness"])
    if nrm is not None:
        cut("Normal")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        L.new(tex(nrm).outputs["Color"], nm.inputs["Color"])
        L.new(nm.outputs["Normal"], bs.inputs["Normal"])


def card_maps(atlas_path, mat_card):
    """花卡图集 → 法线（花瓣起伏）和粗糙度图。"""
    img = bpy.data.images.load(atlas_path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(h, w, 4)[::2, ::2]
    lum = (a[..., 0] * 0.3 + a[..., 1] * 0.55 + a[..., 2] * 0.15) * a[..., 3]
    soft = (lum + np.roll(lum, 1, 0) + np.roll(lum, -1, 0) + np.roll(lum, 1, 1) + np.roll(lum, -1, 1)) / 5
    base = atlas_path[:-4]
    n = _data(_normal(soft, 2.6), "ATR_花卡法线", base + "_法线.png")
    r = _data(_gray(0.72 - 0.26 * soft[::2, ::2]), "ATR_花卡粗糙", base + "_糙.png")
    pbr(mat_card, nrm=n, rgh=r, nstr=0.8)


def texture_pass(objs, d):
    """大面积的料都带图：金属、抹灰墙、白漆、大理石、天花、土。"""
    rng = np.random.default_rng(17)
    p = lambda f: os.path.join(d, f)
    # 香槟金：细锤纹 + 明暗
    S = 512
    low, mid, fine = _tn(S, 4, rng), _tn(S, 24, rng), _tn(S, 200, rng)
    base = np.array([0.925, 0.795, 0.53], np.float32)          # 擦亮的黄铜：亮、干净
    gold_c = save_png(base[None, None, :] * (0.975 + 0.04 * low + 0.008 * (fine - 0.5))[..., None], "ATR_金色", p("金_色.png"), alpha=False)
    gold_n = _data(_normal(mid * 0.85 + fine * 0.15, 0.25), "ATR_金法线", p("金_法线.png"))
    smudge = np.clip((_tn(S, 9, rng) - 0.62) * 3.0, 0, 1) * _tn(S, 60, rng)     # 一点点手印
    gold_r = _data(_gray(0.11 + 0.015 * fine + 0.13 * smudge), "ATR_金粗糙", p("金_糙.png"))
    # 抹灰墙：暖米色带云状深浅，抹子痕 + 细颗粒
    S = 1024
    low, mid, fine = _tn(S, 5, rng), _tn(S, 28, rng), _tn(S, 420, rng)
    mott = (0.93 + 0.085 * low + 0.035 * mid + 0.02 * (fine - 0.5))[..., None]
    wall_c = save_png(np.array([0.945, 0.895, 0.785], np.float32)[None, None, :] * mott, "ATR_墙色", p("墙_色.png"), alpha=False)
    white_c = save_png((np.array([0.945, 0.93, 0.895], np.float32)[None, None, :] * (0.45 + 0.55 * mott))[::2, ::2], "ATR_白漆色", p("白漆_色.png"), alpha=False)
    h = (mid * 0.55 + fine * 0.45)[::2, ::2]
    wall_n = _data(_normal(h, 2.2), "ATR_墙法线", p("墙_法线.png"))
    wall_r = _data(_gray(0.7 + 0.22 * _tn(512, 20, rng)), "ATR_墙粗糙", p("墙_糙.png"))
    # 石面：抛光面极浅的起伏和亮暗
    S = 512
    a, b = _tn(S, 9, rng), _tn(S, 90, rng)
    stone_n = _data(_normal(a * 0.8 + b * 0.2, 0.8), "ATR_石法线", p("石_法线.png"))
    stone_r = _data(_gray(0.09 + 0.17 * a + 0.05 * b), "ATR_石粗糙", p("石_糙.png"))
    # 土
    S = 256
    a, b = _tn(S, 16, rng), _tn(S, 64, rng)
    soil_c = save_png(np.array([0.24, 0.17, 0.12], np.float32)[None, None, :] * (0.6 + 0.6 * a + 0.4 * b)[..., None], "ATR_土色", p("土_色.png"), alpha=False)
    soil_n = _data(_normal(a * 0.5 + b * 0.5, 4.0), "ATR_土法线", p("土_法线.png"))
    soil_r = _data(_gray(0.85 + 0.12 * b), "ATR_土粗糙", p("土_糙.png"))

    done, copies = set(), {}
    COPY = ("黄铜_拉丝", "乳胶漆_白", "漆_白_半光")
    for o in objs:
        if o.type != "MESH" or o.get("role") == "collider":
            continue
        need_uv = False
        for i, m in enumerate(o.data.materials):
            if m is None:
                continue
            nm = m.name
            if nm in COPY:
                if nm not in copies:
                    c = m.copy()
                    c.name = nm + "_ATR"
                    copies[nm] = c
                o.data.materials[i] = m = copies[nm]
                nm = m.name
            if nm in ("香槟金_ATR", "黄铜_拉丝_ATR", "暖米墙_ATR", "乳胶漆_白_ATR", "漆_白_半光_ATR", "花柱土_ATR"):
                need_uv = True
            if nm in done:
                continue
            done.add(nm)
            if nm == "香槟金_ATR" or nm == "黄铜_拉丝_ATR":
                pbr(m, gold_c, gold_n, gold_r, repeat=2.0, nstr=0.5)
            elif nm == "暖米墙_ATR":
                pbr(m, wall_c, wall_n, wall_r, repeat=0.5, nstr=0.6)
            elif nm == "乳胶漆_白_ATR" or nm == "漆_白_半光_ATR":
                pbr(m, white_c, wall_n, None if nm.startswith("漆") else wall_r, repeat=0.7, nstr=0.4)
                if nm.startswith("漆"):
                    pbr(m, rgh=stone_r, repeat=1.0)
            elif nm in ("暖白大理石_ATR", "玫瑰大理石_ATR", "翠绿大理石_ATR"):
                pbr(m, nrm=stone_n, rgh=stone_r, nstr=0.35)
            elif nm in ("吊顶花天_ATR", "轿厢花顶_ATR"):
                pbr(m, nrm=wall_n, rgh=wall_r, repeat=6.0, nstr=0.3)
            elif nm == "花柱土_ATR":
                pbr(m, soil_c, soil_n, soil_r, repeat=3.0)
        if need_uv and not o.data.uv_layers:
            kit.uv_world_box(o)


def mobile_textures(objs, d):
    """手机版：法线、粗糙度图拿掉，颜色图减半。"""
    out = os.path.join(d, "手机")
    os.makedirs(out, exist_ok=True)
    seen, half = set(), {}
    for o in objs:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m is None or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            nt = m.node_tree
            bs = nt.nodes.get("Principled BSDF")
            if bs is None:
                continue
            for sock, val in (("Normal", None), ("Roughness", 0.55)):
                if bs.inputs[sock].is_linked:
                    for l in list(bs.inputs[sock].links):
                        nt.links.remove(l)
                    if val is not None and not m.name.startswith("深色大理石"):
                        bs.inputs[sock].default_value = val if not m.name.startswith("香槟金") else 0.3
            if m.name.startswith("花卡"):
                continue
            for n in nt.nodes:
                if n.type != "TEX_IMAGE" or n.image is None or not n.outputs["Color"].is_linked:
                    continue
                img = n.image
                if img.name not in half:
                    w, h = img.size
                    if w <= 256:
                        half[img.name] = img
                    else:
                        c = img.copy()
                        c.scale(max(256, w // 2), max(256, h // 2))
                        c.filepath_raw = os.path.join(out, "%s.png" % img.name.replace("/", "_"))
                        c.file_format = "PNG"
                        c.save()
                        half[img.name] = c
                n.image = half[img.name]

# -*- coding: utf-8 -*-
"""KID_v5_tex.py —— 圆明园房第 5 版的自绘贴图（PIL + numpy，不用 Blender）。
跑法：python3 <本文件> [只画哪几张，逗号分开]
产物：blender/out/KID_tex/v5_*.jpg|png。颜色：朱红、金、群青、石青、赭石、汉白玉白、墨；不用绿色系。"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "blender", "out", "KID_tex")
os.makedirs(OUT, exist_ok=True)

ZHU = (172, 38, 30)
ZHU_D = (112, 20, 18)
JIN = (214, 166, 66)
JIN_L = (248, 220, 138)
JIN_D = (138, 96, 32)
QUN = (30, 52, 134)
QUN_D = (16, 28, 82)
SHI = (70, 118, 188)
SHI_L = (150, 184, 224)
ZHE = (158, 92, 52)
ZHE_L = (200, 148, 96)
BAI = (244, 238, 224)
MO = (38, 30, 30)
INK = (46, 48, 66)
FONT = "/System/Library/Fonts/Supplemental/Songti.ttc"


def font(sz, idx=0):
    try:
        return ImageFont.truetype(FONT, sz, index=idx)
    except Exception:
        return ImageFont.load_default()


def noise(w, h, cell, seed, tile_x=True):
    """平滑值噪声 0..1（横向可循环）。"""
    r = np.random.RandomState(seed)
    gw, gh = max(2, int(round(w / cell))), max(2, int(round(h / cell)) + 2)
    g = r.rand(gh, gw).astype(np.float32)
    g = np.concatenate([g[:, -2:], g, g[:, :3]], axis=1) if tile_x else np.pad(g, ((0, 0), (2, 3)), mode="edge")
    g = np.pad(g, ((2, 3), (0, 0)), mode="edge")
    xs = np.arange(w) / w * gw + 2
    ys = np.arange(h) / h * (gh - 2) + 2
    x0 = np.floor(xs).astype(int)
    y0 = np.floor(ys).astype(int)
    fx = (xs - x0)[None, :]
    fy = (ys - y0)[:, None]
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = g[np.ix_(y0, x0)]
    b = g[np.ix_(y0, x0 + 1)]
    c = g[np.ix_(y0 + 1, x0)]
    d = g[np.ix_(y0 + 1, x0 + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def img(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def save(im, name, q=90):
    p = os.path.join(OUT, name)
    if name.endswith(".png"):
        im.save(p, optimize=True)
    else:
        im.convert("RGB").save(p, quality=q, optimize=True)
    print(name, im.size, "%.0f KB" % (os.path.getsize(p) / 1024))


def mottle(base_rgb, w, h, seed, amp=10, fine=5, cell=90):
    """带斑驳和细纹的底色。"""
    a = np.zeros((h, w, 3), np.float32) + np.array(base_rgb, np.float32)
    n1 = noise(w, h, cell, seed) - 0.5
    n2 = noise(w, h, cell / 6, seed + 1) - 0.5
    n3 = np.random.RandomState(seed + 2).rand(h, w).astype(np.float32) - 0.5
    a += (n1 * amp * 2 + n2 * amp)[..., None] + (n3 * fine * 2)[..., None]
    return img(a).convert("RGBA")


def layer(size):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def over(base, lay):
    base.alpha_composite(lay)
    return base


def rgba(c, a=255):
    return (c[0], c[1], c[2], a)


# =========================================================================== 山水楼阁长卷
W, H = 4096, 1024
TOP, BOT = 58, 966


def ridge(seed, base, peaks, hmin, hmax, wmin, wmax, jag=6.0):
    r = random.Random(seed)
    xs = np.arange(W, dtype=np.float32)
    y = np.zeros(W, np.float32)
    for k in range(peaks):
        c = (k + r.uniform(0.15, 0.85)) * W / peaks
        hh, ww = r.uniform(hmin, hmax), r.uniform(wmin, wmax)
        dx = np.abs((xs - c + W / 2) % W - W / 2)
        y = np.maximum(y, hh * np.exp(-(dx / ww) ** 1.55))
        for _ in range(3):
            c2 = c + r.uniform(-1.3, 1.3) * ww
            dx = np.abs((xs - c2 + W / 2) % W - W / 2)
            y = np.maximum(y, hh * r.uniform(0.45, 0.8) * np.exp(-(dx / (ww * 0.42)) ** 1.5))
    n = noise(W, 4, 34, seed + 5)[0] - 0.5
    n2 = noise(W, 4, 11, seed + 6)[0] - 0.5
    return base - y + n * jag * 2 + n2 * jag


def mountain(canvas, seed, base, peaks, hmin, hmax, wmin, wmax, top_c, mid_c, depth, gold=True, cun=1800, alpha=1.0):
    ry = ridge(seed, base, peaks, hmin, hmax, wmin, wmax)
    yy = np.arange(H, dtype=np.float32)[:, None]
    t = (yy - ry[None, :]) / depth
    inside = (t >= 0) & (t <= 1)
    tt = np.clip(t, 0, 1)
    k = np.clip(tt / 0.5, 0, 1)[..., None]
    col = np.array(top_c, np.float32) * (1 - k) + np.array(mid_c, np.float32) * k
    col += ((noise(W, H, 26, seed + 9) - 0.5) * 38 + (noise(W, H, 7, seed + 10) - 0.5) * 20)[..., None]
    a = np.where(inside, np.clip((1 - tt) * 2.2, 0, 1) * 255 * alpha, 0)
    rgbaarr = np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(rgbaarr, "RGBA"))
    lay, d = layer((W, H))
    r = random.Random(seed + 11)
    for _ in range(cun):                       # 皴：顺山势的短笔
        x = r.randrange(W)
        y = ry[x] + r.uniform(0.04, 0.55) ** 1.3 * depth
        slope = float(ry[(x + 14) % W] - ry[(x - 14) % W]) / 28.0
        L = r.uniform(8, 26)
        ang = math.atan(slope) + r.uniform(-0.3, 0.3) + (math.pi / 2.6 if slope > 0 else -math.pi / 2.6)
        x2, y2 = x + math.cos(ang) * L, y + math.sin(ang) * L
        d.line([(x, y), ((x + x2) / 2 + r.uniform(-3, 3), (y + y2) / 2), (x2, y2)], fill=rgba(INK, r.randint(40, 100)),
               width=r.choice((1, 2, 2, 3)))
    for j, (off, al, wd) in enumerate(((0, 255, 3), (26, 150, 2), (58, 100, 2))):   # 泥金勾勒
        pts = []
        for x in range(0, W + 8, 6):
            yv = ry[x % W] + off + (math.sin(x * 0.021 + j * 2) * off * 0.35)
            pts.append((x, yv))
        if gold:
            d.line(pts, fill=rgba(JIN_L if j == 0 else JIN, al), width=wd, joint="curve")
        else:
            d.line(pts, fill=rgba(INK, al // 2), width=wd, joint="curve")
    canvas.alpha_composite(lay)
    return ry


def mist(canvas, cy, th, seed, al=190):
    yy = np.arange(H, dtype=np.float32)[:, None]
    wav = (noise(W, 4, 300, seed)[0] - 0.5) * th * 1.6
    g = np.exp(-(((yy - (cy + wav[None, :])) / th) ** 2))
    g *= (0.45 + noise(W, H, 150, seed + 3) * 0.75)
    a = np.clip(g * al, 0, 255)
    col = np.zeros((H, W, 3), np.float32) + np.array((240, 228, 198), np.float32)
    canvas.alpha_composite(Image.fromarray(np.dstack([col, a]).astype(np.uint8), "RGBA"))


def wrapped(fn, x, margin=500):
    """横向循环：靠边的东西在另一头再画一次。"""
    fn(x)
    if x < margin:
        fn(x + W)
    if x > W - margin:
        fn(x - W)


def ruyi(d, cx, cy, s, fill=(246, 238, 214, 235), line=None):
    line = line or rgba(JIN_D, 255)
    blobs = ((-1.25, 0.18, 0.55), (-0.55, -0.18, 0.72), (0.35, -0.32, 0.85), (1.15, 0.05, 0.62), (0.3, 0.3, 0.6), (-0.6, 0.35, 0.5))
    for grow, col in ((3, line), (0, fill)):
        for bx, by, br in blobs:
            rr = br * s + grow
            d.ellipse([cx + bx * s - rr, cy + by * s - rr, cx + bx * s + rr, cy + by * s + rr], fill=col)
    for bx, by, br, sgn in ((-0.55, -0.12, 0.45, 1), (0.35, -0.24, 0.55, -1), (1.1, 0.1, 0.36, -1)):
        pts = []
        for i in range(36):
            t = i / 35
            ang = sgn * t * math.pi * 2.6 + math.pi
            rr = br * s * (1 - t * 0.85)
            pts.append((cx + bx * s + math.cos(ang) * rr, cy + by * s + math.sin(ang) * rr))
        d.line(pts, fill=line, width=2, joint="curve")
    d.line([(cx - 1.7 * s, cy + 0.55 * s), (cx - 0.4 * s, cy + 0.8 * s), (cx + 1.0 * s, cy + 0.62 * s),
            (cx + 2.3 * s, cy + 0.75 * s)], fill=line, width=2, joint="curve")


def roof(d, cx, y, w, h, col=(226, 160, 36)):
    """黄琉璃歇山顶：两端起翘、瓦垄、正脊和吻兽。y = 檐口。"""
    n = 40
    eave = []
    for i in range(n + 1):
        s = -1 + 2 * i / n
        eave.append((cx + s * w / 2, y - (abs(s) ** 4) * h * 0.42))
    top = [(cx + w * 0.24, y - h), (cx - w * 0.24, y - h)]
    right = [(cx + w * (0.5 - 0.26 * t), y - h * 0.42 * (1 - t) - h * t ** 0.62) for t in [k / 8 for k in range(9)]]
    left = [(2 * cx - x, yy) for x, yy in reversed(right)]
    poly = eave + right + top + left
    d.polygon(poly, fill=rgba(col), outline=rgba(JIN_D))
    for k in range(int(w / 11) + 1):
        s = -1 + 2 * k / max(1, int(w / 11))
        d.line([(cx + s * w * 0.485, y - (abs(s) ** 4) * h * 0.4 - 2), (cx + s * w * 0.235, y - h + 3)],
               fill=(150, 92, 22, 255), width=2)
        d.ellipse([cx + s * w / 2 - 3, y - (abs(s) ** 4) * h * 0.42 - 3, cx + s * w / 2 + 3, y - (abs(s) ** 4) * h * 0.42 + 3],
                  fill=rgba(JIN_L), outline=rgba(JIN_D))
    d.line(eave, fill=rgba(JIN_D), width=3)
    d.rectangle([cx - w * 0.26, y - h - h * 0.09, cx + w * 0.26, y - h + 2], fill=rgba((190, 124, 26)), outline=rgba(JIN_L))
    for s in (-1, 1):
        x = cx + s * w * 0.27
        d.polygon([(x - 6, y - h), (x, y - h - h * 0.24), (x + s * 8, y - h - h * 0.13), (x + 6, y - h)], fill=rgba(JIN), outline=rgba(JIN_D))


def pavilion(d, cx, base, w, tiers=1, terrace=True):
    u = w / 200.0
    if terrace:
        for k, (tw, th) in enumerate(((1.36, 20), (1.18, 14))):
            y1 = base - k * 20 * u
            d.rectangle([cx - w * tw / 2, y1 - th * u, cx + w * tw / 2, y1], fill=rgba(BAI), outline=rgba((150, 140, 120)), width=2)
            npost = int(w * tw / (14 * u))
            for i in range(npost + 1):
                x = cx - w * tw / 2 + i * w * tw / max(1, npost)
                d.line([(x, y1 - th * u - 9 * u), (x, y1 - th * u)], fill=rgba(BAI), width=max(2, int(3 * u)))
            d.line([(cx - w * tw / 2, y1 - th * u - 8 * u), (cx + w * tw / 2, y1 - th * u - 8 * u)], fill=rgba(BAI), width=max(2, int(3 * u)))
        base -= 34 * u
    y = base
    tw = w
    for t in range(tiers):
        bh = 66 * u / (1 + t * 0.28)
        d.rectangle([cx - tw * 0.4, y - bh, cx + tw * 0.4, y], fill=rgba((92, 30, 24)))
        for i in range(7):
            x = cx - tw * 0.4 + i * tw * 0.8 / 6
            d.line([(x, y), (x, y - bh)], fill=rgba(ZHU), width=max(3, int(tw * 0.032)))
        for i in range(6):
            x = cx - tw * 0.4 + (i + 0.5) * tw * 0.8 / 6
            d.rectangle([x - tw * 0.045, y - bh * 0.78, x + tw * 0.045, y - bh * 0.12], outline=rgba(JIN, 230), width=max(1, int(2 * u)))
            d.line([(x - tw * 0.045, y - bh * 0.45), (x + tw * 0.045, y - bh * 0.45)], fill=rgba(JIN, 160), width=1)
        y -= bh
        d.rectangle([cx - tw * 0.47, y - 15 * u, cx + tw * 0.47, y], fill=rgba(QUN), outline=rgba(JIN_L), width=max(1, int(2 * u)))
        for i in range(12):
            x = cx - tw * 0.44 + i * tw * 0.88 / 11
            d.ellipse([x - 3 * u, y - 10.5 * u, x + 3 * u, y - 4.5 * u], fill=rgba(JIN_L))
        y -= 15 * u
        for i in range(13):
            x = cx - tw * 0.5 + i * tw / 12
            d.polygon([(x - 6 * u, y), (x + 6 * u, y), (x + 3 * u, y + 6 * u), (x - 3 * u, y + 6 * u)], fill=rgba(SHI), outline=rgba(JIN_D))
        rh = 52 * u / (1 + t * 0.18)
        roof(d, cx, y, tw * 1.42, rh)
        y -= rh
        tw *= 0.72
    d.ellipse([cx - 7 * u, y - 26 * u, cx + 7 * u, y - 10 * u], fill=rgba(JIN), outline=rgba(JIN_D))
    d.line([(cx, y - 26 * u), (cx, y - 38 * u)], fill=rgba(JIN), width=max(2, int(3 * u)))


def pine(d, x, y, s, seed):
    r = random.Random(seed)
    trunk = [(x, y), (x + 8 * s, y - 40 * s), (x - 5 * s, y - 80 * s), (x + 10 * s, y - 122 * s), (x + 2 * s, y - 150 * s)]
    d.line(trunk, fill=rgba((96, 58, 36)), width=max(3, int(9 * s)), joint="curve")
    for i in range(5):
        bx, by = trunk[min(4, 1 + i)] if i < 4 else trunk[4]
        for side in (-1, 1):
            if i == 4 and side < 0:
                continue
            ex, ey = bx + side * r.uniform(22, 62) * s, by - r.uniform(-6, 16) * s
            d.line([(bx, by), ((bx + ex) / 2, ey + 4 * s), (ex, ey)], fill=rgba((96, 58, 36)), width=max(2, int(4 * s)))
            for _ in range(5):
                px, py = ex + r.uniform(-26, 22) * s, ey + r.uniform(-12, 6) * s
                d.ellipse([px - 20 * s, py - 8 * s, px + 20 * s, py + 7 * s], fill=(52, 62, 92, 120))
                for k in range(17):
                    a = math.pi + math.pi * k / 16 + r.uniform(-0.05, 0.05)
                    d.line([(px, py + 4 * s), (px + math.cos(a) * 22 * s, py + 4 * s + math.sin(a) * 15 * s)],
                           fill=rgba(INK if k % 3 else (84, 96, 130), 220), width=1)


def blossom(d, x, y, s, seed, col=(214, 74, 88)):
    r = random.Random(seed)
    pts = [(x, y, -math.pi / 2, 46 * s, 9 * s)]
    ends = []
    for depth in range(4):
        new = []
        for (px, py, a, L, w) in pts:
            qx, qy = px + math.cos(a) * L, py + math.sin(a) * L
            d.line([(px, py), (qx, qy)], fill=rgba((84, 46, 36)), width=max(1, int(w)))
            ends.append((qx, qy))
            for k in (-1, 1):
                new.append((qx, qy, a + k * r.uniform(0.3, 0.8), L * r.uniform(0.62, 0.82), w * 0.6))
        pts = new
    for (ex, ey) in ends:
        for _ in range(9):
            px, py = ex + r.gauss(0, 9 * s), ey + r.gauss(0, 7 * s)
            rr = r.uniform(2.6, 4.8) * s
            c = r.choice((col, col, (236, 140, 150), (248, 214, 208)))
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=rgba(c))
            d.ellipse([px - 1, py - 1, px + 1, py + 1], fill=rgba(JIN_L))


def willow(d, x, y, s, seed):
    r = random.Random(seed)
    d.line([(x, y), (x + 6 * s, y - 60 * s), (x - 2 * s, y - 108 * s)], fill=rgba((110, 70, 40)), width=max(3, int(8 * s)), joint="curve")
    for _ in range(90):
        sx, sy = x + r.gauss(0, 26 * s), y - 108 * s + r.gauss(0, 12 * s)
        L = r.uniform(30, 78) * s
        dx = r.uniform(-14, 14) * s
        d.line([(sx, sy), (sx + dx * 0.6, sy + L * 0.5), (sx + dx, sy + L)], fill=rgba(r.choice((JIN, ZHE_L, JIN_D)), 190), width=1)


def bridge(d, cx, y, w):
    arch = []
    for i in range(61):
        s = -1 + 2 * i / 60
        arch.append((cx + s * w / 2, y - (1 - s * s) * w * 0.17 - 14))
    d.polygon(arch + [(cx + w / 2, y), (cx - w / 2, y)], fill=rgba(BAI), outline=rgba((140, 130, 112)))
    for i, (ox, rr) in enumerate(((-0.3, 0.052), (-0.15, 0.07), (0.02, 0.088), (0.19, 0.07), (0.33, 0.052))):
        ax, R = cx + ox * w, rr * w
        d.pieslice([ax - R, y - R, ax + R, y + R], 180, 360, fill=rgba((52, 74, 120)), outline=rgba(JIN_D))
    for i in range(21):
        s = -1 + 2 * i / 20
        px, py = cx + s * w / 2, y - (1 - s * s) * w * 0.17 - 14
        d.line([(px, py), (px, py - 18)], fill=rgba(BAI), width=4)
        d.ellipse([px - 4, py - 23, px + 4, py - 15], fill=rgba(BAI), outline=rgba((140, 130, 112)))
    d.line([(x, yy - 13) for x, yy in arch], fill=rgba(BAI), width=4)


def xiyanglou(d, cx, base, s):
    """西洋楼大水法的样子：白石大拱、卷涡山花、两侧塔柱、水池和喷水。"""
    st = rgba(BAI)
    ln = rgba((128, 118, 100))
    for side in (-1, 1):
        x = cx + side * 92 * s
        d.rectangle([x - 15 * s, base - 150 * s, x + 15 * s, base], fill=st, outline=ln, width=2)
        for k in range(5):
            d.line([(x - 8 * s + k * 4 * s, base - 140 * s), (x - 8 * s + k * 4 * s, base - 8 * s)], fill=ln, width=1)
        d.rectangle([x - 21 * s, base - 162 * s, x + 21 * s, base - 148 * s], fill=st, outline=ln, width=2)
        d.ellipse([x - 9 * s, base - 184 * s, x + 9 * s, base - 162 * s], fill=st, outline=ln, width=2)
        pts = []
        for i in range(46):
            t = i / 45
            ang = t * math.pi * 3
            rr = 30 * s * (1 - t * 0.8)
            pts.append((cx + side * (138 * s) + side * math.cos(ang) * rr, base - 34 * s - math.sin(ang) * rr))
        d.line([(cx + side * 108 * s, base - 110 * s)] + pts, fill=st, width=max(3, int(9 * s)), joint="curve")
    d.rectangle([cx - 66 * s, base - 140 * s, cx + 66 * s, base], fill=st, outline=ln, width=2)
    d.pieslice([cx - 44 * s, base - 122 * s, cx + 44 * s, base - 34 * s], 180, 360, fill=rgba(QUN_D), outline=ln, width=3)
    d.rectangle([cx - 44 * s, base - 79 * s, cx + 44 * s, base - 10 * s], fill=rgba(QUN_D))
    d.polygon([(cx - 74 * s, base - 140 * s), (cx - 40 * s, base - 176 * s), (cx, base - 196 * s), (cx + 40 * s, base - 176 * s),
               (cx + 74 * s, base - 140 * s)], fill=st, outline=ln)
    d.ellipse([cx - 15 * s, base - 176 * s, cx + 15 * s, base - 148 * s], fill=rgba(JIN), outline=rgba(JIN_D), width=2)
    for k in range(9):                             # 喷水
        x0 = cx + (k - 4) * 16 * s
        pts = [(x0 + (k - 4) * 5 * s * t, base - 10 * s - 52 * s * math.sin(math.pi * t * 0.86) * (1 - abs(k - 4) * 0.09)) for t in [i / 14 for i in range(15)]]
        d.line(pts, fill=(226, 238, 250, 235), width=2, joint="curve")
    d.ellipse([cx - 96 * s, base - 16 * s, cx + 96 * s, base + 16 * s], outline=st, width=max(3, int(7 * s)))
    d.ellipse([cx - 88 * s, base - 11 * s, cx + 88 * s, base + 11 * s], fill=rgba((96, 140, 196), 230))


def boat(d, x, y, s):
    d.polygon([(x - 44 * s, y - 8 * s), (x + 40 * s, y - 8 * s), (x + 56 * s, y - 20 * s), (x + 30 * s, y + 8 * s), (x - 32 * s, y + 8 * s)],
              fill=rgba((126, 66, 36)), outline=rgba(MO))
    d.rectangle([x - 20 * s, y - 28 * s, x + 16 * s, y - 8 * s], fill=rgba(ZHU_D), outline=rgba(JIN))
    d.polygon([(x - 28 * s, y - 28 * s), (x - 2 * s, y - 42 * s), (x + 24 * s, y - 28 * s)], fill=rgba((224, 160, 40)), outline=rgba(JIN_D))
    for k in range(3):
        d.line([(x - 50 * s + k * 8, y + 14 * s + k * 5), (x + 30 * s - k * 6, y + 14 * s + k * 5)], fill=(238, 232, 214, 180), width=2)


def crane(d, x, y, s, flip=1):
    f = flip
    d.polygon([(x - f * 6 * s, y), (x - f * 44 * s, y - 30 * s), (x - f * 36 * s, y - 8 * s), (x - f * 16 * s, y + 4 * s)], fill=rgba(BAI), outline=rgba(MO))
    d.polygon([(x + f * 2 * s, y), (x + f * 18 * s, y - 40 * s), (x + f * 24 * s, y - 14 * s), (x + f * 14 * s, y + 4 * s)], fill=rgba(BAI), outline=rgba(MO))
    d.ellipse([x - 17 * s, y - 6 * s, x + 17 * s, y + 8 * s], fill=rgba(BAI), outline=rgba((110, 100, 90)))
    d.line([(x + f * 14 * s, y), (x + f * 30 * s, y - 8 * s), (x + f * 42 * s, y - 8 * s)], fill=rgba(BAI), width=max(2, int(4 * s)))
    d.ellipse([x + f * 40 * s - 4 * s, y - 12 * s, x + f * 40 * s + 4 * s, y - 4 * s], fill=rgba(ZHU))
    d.line([(x + f * 43 * s, y - 8 * s), (x + f * 52 * s, y - 6 * s)], fill=rgba(MO), width=2)
    d.line([(x - f * 16 * s, y + 3 * s), (x - f * 40 * s, y + 10 * s)], fill=rgba(MO), width=2)
    for k in range(4):
        d.line([(x - f * (44 - k * 5) * s, y - (30 - k * 5) * s), (x - f * (32 - k * 5) * s, y - (13 - k * 4) * s)], fill=rgba(MO), width=2)


def label(d, x, y, text, fs=30):
    f = font(fs, 1)
    n = len(text)
    d.rectangle([x, y, x + fs + 16, y + n * (fs + 4) + 16], fill=rgba((188, 48, 34)), outline=rgba(JIN_L), width=3)
    for i, ch in enumerate(text):
        d.text((x + 8, y + 8 + i * (fs + 4)), ch, font=f, fill=rgba(JIN_L))


def border_band(c, y0, y1):
    d = ImageDraw.Draw(c)
    d.rectangle([0, y0, W, y1], fill=rgba((126, 30, 28)))
    d.line([(0, y0 + 4), (W, y0 + 4)], fill=rgba(JIN), width=4)
    d.line([(0, y1 - 4), (W, y1 - 4)], fill=rgba(JIN), width=4)
    u = 64.0
    h = y1 - y0 - 18
    for i in range(int(W / u)):
        x = i * u
        ya, yb = y0 + 10, y0 + 10 + h
        pts = [(x, yb), (x, ya), (x + 46, ya), (x + 46, yb - 9), (x + 16, yb - 9), (x + 16, ya + 12), (x + 31, ya + 12)]
        d.line(pts, fill=rgba(JIN_L, 230), width=4)
        d.line([(x + 46, yb), (x + u, yb)], fill=rgba(JIN_L, 230), width=4)


def scroll(mid="西洋楼大水法", out="v5_长卷.jpg"):
    c = mottle((226, 200, 154), W, H, 3, amp=9, fine=6, cell=190)
    # 天：上沿淡淡的金赭
    yy = np.arange(H, dtype=np.float32)[:, None]
    a = np.clip((330 - yy) / 330, 0, 1) * 120 * np.ones((1, W), np.float32)
    col = np.zeros((H, W, 3), np.float32) + np.array((206, 156, 92), np.float32)
    c.alpha_composite(Image.fromarray(np.dstack([col, a]).astype(np.uint8), "RGBA"))
    lay, d = layer((W, H))
    r = random.Random(5)
    for k in range(14):
        x = (k + r.uniform(0.1, 0.9)) * W / 14
        y = r.uniform(110, 250)
        s = r.uniform(22, 36)
        wrapped(lambda xx: ruyi(d, xx, y, s), x)
    c.alpha_composite(lay)
    lay, d = layer((W, H))
    for x, y, f in ((520, 190, 1), (610, 235, 1), (708, 180, 1), (2290, 200, -1), (2400, 160, -1), (3540, 230, 1)):
        crane(d, x, y, 1.0, f)
    c.alpha_composite(lay)
    mountain(c, 11, 560, 7, 180, 340, 120, 230, (64, 106, 178), (150, 170, 198), 250, cun=900, alpha=0.9)
    mist(c, 500, 40, 21)
    mountain(c, 12, 670, 6, 190, 390, 100, 200, (28, 62, 140), (170, 116, 70), 300, cun=2600)
    mist(c, 620, 34, 22, 200)
    mountain(c, 13, 760, 9, 60, 210, 80, 170, (48, 96, 166), (176, 116, 66), 190, cun=2200)
    mist(c, 735, 24, 23, 150)
    # 湖面
    wa = np.clip((yy - 744) / 40, 0, 1) * 235 * np.ones((1, W), np.float32)
    k = np.clip((yy - 744) / 220, 0, 1)
    colw = np.array((150, 178, 204), np.float32) * (1 - k[..., None]) + np.array((66, 104, 160), np.float32) * k[..., None]
    colw = colw * np.ones((H, W, 3), np.float32) + ((noise(W, H, 60, 31) - 0.5) * 30)[..., None]
    c.alpha_composite(Image.fromarray(np.dstack([np.clip(colw, 0, 255), wa]).astype(np.uint8), "RGBA"))
    lay, d = layer((W, H))
    for _ in range(1500):                       # 水纹
        x, y = r.randrange(W), r.uniform(765, 962)
        L = r.uniform(18, 60)
        pts = [(x + i * L / 8, y + math.sin(i / 8 * math.pi * 2) * 2.6) for i in range(9)]
        d.line(pts, fill=(240, 236, 220, r.randint(70, 170)), width=2)
    c.alpha_composite(lay)
    # 岸、洲、楼阁
    lay, d = layer((W, H))

    def shore(cx, cy, w, h, seed):
        rr = random.Random(seed)
        pts = []
        for i in range(30):
            a0 = 2 * math.pi * i / 30
            pts.append((cx + math.cos(a0) * w / 2 * rr.uniform(0.86, 1.1), cy + math.sin(a0) * h / 2 * rr.uniform(0.7, 1.25)))
        d.polygon(pts, fill=rgba(ZHE_L), outline=rgba((112, 66, 34)))
        for _ in range(int(w / 9)):
            x, y = cx + rr.uniform(-0.46, 0.46) * w, cy + rr.uniform(-0.28, 0.34) * h
            s = rr.uniform(6, 17)
            d.ellipse([x - s, y - s * 0.6, x + s, y + s * 0.6], fill=rgba(rr.choice((ZHE, (120, 98, 82), SHI, ZHE_L))),
                      outline=rgba(INK, 160))
    groups = [(330, "方壶胜境"), (1210, "九州清晏"), (2050, mid), (2860, "蓬岛瑶台"), (3690, "平湖秋月")]
    for i, (gx, nm) in enumerate(groups):
        def draw(x, i=i, nm=nm):
            if i == 0:
                shore(x, 832, 500, 80, 1)
                willow(d, x - 236, 822, 0.95, 4)
                pavilion(d, x - 142, 822, 130, 1)
                pavilion(d, x + 30, 826, 196, 3)
                pavilion(d, x + 196, 832, 104, 1)
                blossom(d, x + 254, 850, 1.0, 8)
            elif i == 1:
                shore(x, 842, 430, 74, 2)
                pine(d, x - 190, 846, 1.3, 3)
                pavilion(d, x - 16, 834, 236, 2)
                pavilion(d, x + 166, 846, 96, 1)
                blossom(d, x - 136, 860, 0.8, 12, (232, 104, 96))
            elif i == 2 and mid != "西洋楼大水法":
                shore(x, 830, 300, 56, 3)
                willow(d, x - 196, 832, 1.0, 9)
                pavilion(d, x + 10, 824, 170, 2)
                bridge(d, x - 40, 900, 330)
                rr = random.Random(9)
                for k in range(34):
                    px, py = x + rr.uniform(-250, 250), rr.uniform(912, 958)
                    d.ellipse([px - 16, py - 5, px + 16, py + 6], fill=(96, 124, 168, 235), outline=(214, 222, 236, 200))
                    if k % 2:
                        for j in (-1, 0, 1):
                            d.polygon([(px + j * 7 - 5, py - 6), (px + j * 9, py - 20 + abs(j) * 4), (px + j * 7 + 5, py - 6)],
                                      fill=(232, 130, 140, 255), outline=(176, 58, 76, 255))
            elif i == 2:
                shore(x, 836, 420, 66, 3)
                pine(d, x - 200, 836, 1.1, 9)
                xiyanglou(d, x, 832, 1.2)
                pine(d, x + 206, 838, 1.25, 10)
            elif i == 3:
                shore(x - 60, 812, 250, 52, 4)
                shore(x + 130, 852, 210, 46, 5)
                pavilion(d, x - 72, 806, 150, 2)
                pavilion(d, x + 132, 846, 112, 1)
                blossom(d, x + 40, 868, 0.7, 14)
                pine(d, x - 186, 826, 0.85, 15)
            else:
                shore(x, 846, 400, 70, 6)
                willow(d, x - 170, 846, 1.2, 16)
                pavilion(d, x - 12, 840, 186, 2)
                pine(d, x + 140, 842, 1.15, 17)
                willow(d, x + 210, 852, 0.9, 18)
        wrapped(draw, gx)
        wrapped(lambda x: label(d, x - 270 if i != 2 else x - 290, 352 if i % 2 else 392, nm, 27), gx)
    for (bx, by, bw) in ((775, 884, 390), (2470, 892, 330), (3285, 876, 360)):
        wrapped(lambda x: bridge(d, x, by, bw), bx)
    for (bx, by, s) in ((540, 926, 1.0), (1560, 912, 0.8), (1760, 948, 1.1), (3030, 930, 0.9), (3900, 934, 0.85)):
        boat(d, bx, by, s)
    for gx, sd in ((960, 41), (1650, 42), (2620, 43), (3500, 44)):
        wrapped(lambda x: (pine(d, x, 778, 0.66, sd), blossom(d, x + 48, 780, 0.55, sd + 1), pine(d, x - 46, 790, 0.5, sd + 2)), gx)
    c.alpha_composite(lay)
    mist(c, 694, 16, 51, 90)
    # 绢的细纹和老色
    arr = np.array(c.convert("RGB"), np.float32)
    rs = np.random.RandomState(77)
    weave = (rs.rand(H, 1) - 0.5) * 14 + (rs.rand(1, W) - 0.5) * 12
    arr += weave[..., None]
    arr *= (0.94 + 0.09 * noise(W, H, 260, 88))[..., None]
    c = img(arr).convert("RGBA")
    border_band(c, 0, TOP)
    border_band(c, BOT, H)
    save(c, out, 90)


# =========================================================================== 龙
def dragon(d, path, width, seed=0, col=JIN_L, edge=JIN_D, legs=True, head_dir=None, head=True):
    """泥金龙：沿 path（从尾到头）画身子、鳞、脊刺、四爪、角须。"""
    r = random.Random(seed)
    pts = []
    for i in range(len(path) - 1):
        p0, p1 = path[max(0, i - 1)], path[i]
        p2, p3 = path[i + 1], path[min(len(path) - 1, i + 2)]
        for k in range(10):
            t = k / 10
            t2, t3 = t * t, t * t * t
            q = [0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                        (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)]
            pts.append((q[0], q[1]))
    pts.append(path[-1])
    n = len(pts)

    def rad(i):
        t = i / (n - 1)
        return width * (0.16 + 0.84 * min(1.0, t * 1.9)) / 2
    for grow, c in ((2.4, edge), (0, col)):
        for i, (x, y) in enumerate(pts):
            rr = rad(i) + grow
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=rgba(c))
    for i in range(3, n - 3, 3):                      # 鳞和脊刺
        x, y = pts[i]
        tx, ty = pts[i + 2][0] - pts[i - 2][0], pts[i + 2][1] - pts[i - 2][1]
        L = math.hypot(tx, ty) or 1
        tx, ty = tx / L, ty / L
        nx, ny = -ty, tx
        rr = rad(i)
        for off in (-0.45, 0.15):
            cx, cy = x + nx * rr * off, y + ny * rr * off
            a = math.degrees(math.atan2(ty, tx))
            d.arc([cx - rr * 0.42, cy - rr * 0.42, cx + rr * 0.42, cy + rr * 0.42], a - 80, a + 80, fill=rgba(edge), width=max(1, int(rr * 0.13)))
        if i % 6 == 0:
            sx, sy = x + nx * rr, y + ny * rr
            d.polygon([(sx - tx * rr * 0.5, sy - ty * rr * 0.5), (sx + nx * rr * 0.75 - tx * rr * 0.6, sy + ny * rr * 0.75 - ty * rr * 0.6),
                       (sx + tx * rr * 0.4, sy + ty * rr * 0.4)], fill=rgba(col), outline=rgba(edge))
    for i in range(0, n - 1):                          # 背亮腹暗，身子才圆
        x, y = pts[i]
        tx, ty = pts[min(n - 1, i + 2)][0] - pts[max(0, i - 2)][0], pts[min(n - 1, i + 2)][1] - pts[max(0, i - 2)][1]
        L = math.hypot(tx, ty) or 1
        nx, ny = -ty / L, tx / L
        if ny < 0:
            nx, ny = -nx, -ny
        rr = rad(i)
        d.ellipse([x + nx * rr * 0.55 - rr * 0.34, y + ny * rr * 0.55 - rr * 0.34, x + nx * rr * 0.55 + rr * 0.34,
                   y + ny * rr * 0.55 + rr * 0.34], fill=rgba((214, 160, 62)))
        d.ellipse([x - nx * rr * 0.5 - rr * 0.16, y - ny * rr * 0.5 - rr * 0.16, x - nx * rr * 0.5 + rr * 0.16,
                   y - ny * rr * 0.5 + rr * 0.16], fill=rgba((255, 242, 188)))
    if legs:
        for frac, side in ((0.3, 1), (0.45, -1), (0.66, 1), (0.8, -1)):
            i = int(n * frac)
            x, y = pts[i]
            tx, ty = pts[min(n - 1, i + 3)][0] - pts[i - 3][0], pts[min(n - 1, i + 3)][1] - pts[i - 3][1]
            L = math.hypot(tx, ty) or 1
            nx, ny = -ty / L * side, tx / L * side
            k1 = (x + nx * width * 0.85, y + ny * width * 0.85)
            k2 = (k1[0] + tx / L * width * 0.75, k1[1] + ty / L * width * 0.75)
            d.line([(x, y), k1, k2], fill=rgba(edge), width=int(width * 0.34) + 3, joint="curve")
            d.line([(x, y), k1, k2], fill=rgba(col), width=int(width * 0.34), joint="curve")
            base = math.atan2(ty, tx)
            for da in (-1.0, -0.35, 0.35, 1.0):
                e = (k2[0] + math.cos(base + da) * width * 0.5, k2[1] + math.sin(base + da) * width * 0.5)
                d.line([k2, e], fill=rgba(col), width=max(2, int(width * 0.11)))
                d.ellipse([e[0] - 2, e[1] - 2, e[0] + 2, e[1] + 2], fill=rgba(BAI))
    if not head:
        return
    hx, hy = pts[-1]
    if head_dir is None:
        head_dir = math.atan2(pts[-1][1] - pts[-6][1], pts[-1][0] - pts[-6][0])
    ca, sa = math.cos(head_dir), math.sin(head_dir)
    fl = 1 if ca >= 0 else -1

    def P(u, v):
        return (hx + (ca * u - sa * v * fl) * width, hy + (sa * u + ca * v * fl) * width)
    for k in range(5):                                   # 鬃
        d.line([P(-0.2, -0.3 + k * 0.05), P(-0.75 - k * 0.1, -0.65 + k * 0.28), P(-1.15 - k * 0.06, -0.5 + k * 0.3)],
               fill=rgba(col if k % 2 else (236, 122, 60)), width=max(2, int(width * 0.13)), joint="curve")
    head = [P(-0.35, -0.52), P(0.25, -0.62), P(0.62, -0.36), P(1.15, -0.34), P(1.22, -0.05), P(0.6, 0.02), P(1.02, 0.32),
            P(0.85, 0.5), P(0.2, 0.42), P(-0.35, 0.3)]
    d.polygon(head, fill=rgba(col), outline=rgba(edge))
    d.line(head + [head[0]], fill=rgba(edge), width=2)
    for k in range(3):
        d.polygon([P(0.66 + k * 0.17, 0.0), P(0.72 + k * 0.17, 0.14), P(0.79 + k * 0.17, 0.0)], fill=rgba(BAI))
    d.line([P(-0.05, -0.5), P(-0.5, -1.05), P(-1.0, -1.12)], fill=rgba(edge), width=max(3, int(width * 0.2)), joint="curve")
    d.line([P(-0.05, -0.5), P(-0.5, -1.05), P(-1.0, -1.12)], fill=rgba(col), width=max(2, int(width * 0.12)), joint="curve")
    d.line([P(-0.5, -1.05), P(-0.45, -1.4)], fill=rgba(col), width=max(2, int(width * 0.09)))
    for v, up in ((-0.3, -1), (-0.05, 1)):
        d.line([P(1.1, v), P(1.55, v + up * 0.3), P(1.65, v + up * 0.72), P(1.38, v + up * 0.85)], fill=rgba(col),
               width=max(2, int(width * 0.07)), joint="curve")
    ex, ey = P(0.3, -0.27)
    er = width * 0.17
    d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=rgba(BAI), outline=rgba(edge), width=2)
    d.ellipse([ex - er * 0.5, ey - er * 0.5, ex + er * 0.5, ey + er * 0.5], fill=rgba(MO))


def pearl(d, x, y, r):
    for k in range(9):
        a = -math.pi / 2 + (k - 4) * 0.42
        d.line([(x + math.cos(a) * r, y + math.sin(a) * r), (x + math.cos(a + 0.25) * r * 1.7, y + math.sin(a + 0.25) * r * 1.7),
                (x + math.cos(a - 0.05) * r * 2.2, y + math.sin(a - 0.05) * r * 2.2)], fill=rgba((244, 128, 52)), width=max(2, int(r * 0.22)), joint="curve")
    d.ellipse([x - r, y - r, x + r, y + r], fill=rgba(BAI), outline=rgba(JIN_D), width=3)
    d.ellipse([x - r * 0.55, y - r * 0.55, x + r * 0.25, y + r * 0.25], fill=rgba((188, 214, 250)))


def coiled_dragon(d, cx, cy, R, width, seed=0, turns=1.12, a0=math.pi * 0.72):
    path = []
    n = 16
    for i in range(n + 1):
        t = i / n
        a = a0 + t * turns * 2 * math.pi
        rr = R * (0.86 - 0.34 * t + 0.09 * math.sin(t * math.pi * 7))
        path.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    dragon(d, path, width, seed)


def cloudlets(d, pts, s, fill, line):
    for x, y in pts:
        ruyi(d, x, y, s, fill=rgba(fill), line=rgba(line))


# =========================================================================== 和玺彩画
def hexi():
    w, h, s = 2048, 256, 2
    c = mottle(QUN, w * s, h * s, 5, amp=5, fine=3)
    d = ImageDraw.Draw(c)
    W2, H2 = w * s, h * s

    def rect(x0, x1, col, outline=None, lw=4):
        d.rectangle([x0 * s, 0, x1 * s, H2], fill=rgba(col), outline=rgba(outline) if outline else None, width=lw)

    def gui(x, sgn, bg):
        """圭线：《 形的折线边，白-金两道。"""
        pts = [(x, 18), (x + sgn * 38, 72), (x + sgn * 22, 100), (x + sgn * 58, 128), (x + sgn * 22, 156), (x + sgn * 38, 184), (x, 238)]
        P = [(a * s, b * s) for a, b in pts]
        d.polygon(P + [((x - sgn * 60) * s, 238 * s), ((x - sgn * 60) * s, 18 * s)], fill=rgba(bg))
        for off, col, lw in ((0, BAI, 7), (sgn * 11, JIN_L, 6), (sgn * 19, JIN_D, 3)):
            d.line([((a + off) * s, b * s) for a, b in pts], fill=rgba(col), width=lw * s, joint="curve")
    for x0, x1 in ((0, 1024), (1024, 2048)):
        pass
    # 找头（朱红地，行龙）
    for m in (0, 1):
        X = (lambda v: v) if m == 0 else (lambda v: w - v)
        xa, xb = sorted((X(306), X(650)))
        rect(xa, xb, ZHU)
        cl = [(X(350) * s, 62 * s), (X(560) * s, 196 * s)]
        cloudlets(d, cl, 16 * s, (240, 228, 200), JIN_D)
        cx = X(455)
        coiled_dragon(d, cx * s, 128 * s, 92 * s, 22 * s, seed=3 + m, a0=math.pi * (0.72 if m == 0 else 0.28))
        pearl(d, cx * s, 130 * s, 12 * s)
    # 盒子（石青地，团龙）
    for x0, x1 in ((84, 262), (w - 262, w - 84)):
        rect(x0, x1, SHI, JIN_L, 6 * s)
        cx = (x0 + x1) / 2
        d.ellipse([(cx - 80) * s, 48 * s, (cx + 80) * s, 208 * s], fill=rgba(QUN_D), outline=rgba(JIN_L), width=7 * s)
        d.ellipse([(cx - 68) * s, 60 * s, (cx + 68) * s, 196 * s], outline=rgba(JIN_D), width=3 * s)
        coiled_dragon(d, cx * s, 128 * s, 66 * s, 17 * s, seed=8)
        pearl(d, cx * s, 128 * s, 9 * s)
        for qx, qy in ((x0 + 22, 30), (x1 - 22, 30), (x0 + 22, 226), (x1 - 22, 226)):
            d.ellipse([(qx - 12) * s, (qy - 12) * s, (qx + 12) * s, (qy + 12) * s], fill=rgba(ZHU), outline=rgba(JIN_L), width=4 * s)
    # 枋心（群青地，双龙戏珠）
    gui(660, 1, ZHU)
    gui(w - 660, -1, ZHU)
    d.rectangle([724 * s, 30 * s, (w - 724) * s, 226 * s], outline=rgba(JIN_L), width=5 * s)
    for cx, cy in ((790, 70), (900, 205), (w - 790, 196), (w - 900, 66)):
        ruyi(d, cx * s, cy * s, 14 * s, fill=(122, 160, 222, 255), line=rgba(BAI))
    for sgn in (1, -1):
        def X(v):
            return (1024 + sgn * (v - 1024)) * s
        path = [(X(740), 168 * s), (X(775), 108 * s), (X(822), 164 * s), (X(868), 176 * s), (X(892), 112 * s), (X(930), 96 * s)]
        dragon(d, path, 30 * s, seed=1 + sgn, head_dir=0.12 if sgn > 0 else math.pi - 0.12)
    pearl(d, 1024 * s, 128 * s, 20 * s)
    # 箍头
    for x0, x1 in ((0, 84), (262, 306), (w - 306, w - 262), (w - 84, w)):
        rect(x0, x1, QUN_D)
        mid = (x0 + x1) / 2
        ww = (x1 - x0)
        for f, col, lw in ((0.46, BAI, 6), (0.30, SHI, 10), (0.12, ZHU, 10)):
            for sg in (-1, 1):
                d.line([((mid + sg * ww * f) * s, 0), ((mid + sg * ww * f) * s, H2)], fill=rgba(col), width=int(lw * s))
        for k in range(9):
            y = 16 + k * 28
            d.ellipse([(mid - 6) * s, (y - 6) * s, (mid + 6) * s, (y + 6) * s], fill=rgba(JIN_L), outline=rgba(JIN_D), width=s)
    for y0, y1, col in ((0, 7, JIN_L), (7, 15, ZHU), (15, 19, BAI), (237, 241, BAI), (241, 249, ZHU), (249, 256, JIN_L)):
        d.rectangle([0, y0 * s, W2, y1 * s], fill=rgba(col))
    save(c.resize((w, h), Image.LANCZOS), "v5_和玺.jpg", 92)


# =========================================================================== 天花、藻井圆光
def tianhua():
    n, s = 512, 3
    N = n * s
    c = mottle((240, 218, 166), N, N, 9, amp=8, fine=4)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, N, N], outline=rgba(ZHU), width=16 * s)
    d.rectangle([34 * s, 34 * s, N - 34 * s, N - 34 * s], outline=rgba(JIN_L), width=7 * s)
    d.rectangle([52 * s, 52 * s, N - 52 * s, N - 52 * s], outline=rgba(SHI), width=12 * s)
    for sx in (0, 1):
        for sy in (0, 1):
            x = (104 if sx == 0 else n - 104) * s
            y = (100 if sy == 0 else n - 100) * s
            ruyi(d, x, y, 22 * s, fill=rgba((196, 54, 38)), line=rgba(JIN_L))
    R = 172 * s
    cx = cy = N / 2
    for k in range(24):
        a = 2 * math.pi * k / 24
        px, py = cx + math.cos(a) * R, cy + math.sin(a) * R
        d.ellipse([px - 24 * s, py - 24 * s, px + 24 * s, py + 24 * s], fill=rgba(SHI if k % 2 else ZHU), outline=rgba(JIN_L), width=3 * s)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=rgba(QUN), outline=rgba(JIN_L), width=10 * s)
    d.ellipse([cx - R + 20 * s, cy - R + 20 * s, cx + R - 20 * s, cy + R - 20 * s], outline=rgba(JIN_D), width=4 * s)
    coiled_dragon(d, cx, cy, R * 0.82, 38 * s, seed=4)
    pearl(d, cx, cy + 4 * s, 22 * s)
    save(c.resize((n, n), Image.LANCZOS), "v5_天花.jpg", 91)


def yuanguang():
    n, s = 1024, 2
    N = n * s
    c = mottle(QUN_D, N, N, 13, amp=8, fine=3)
    d = ImageDraw.Draw(c)
    cx = cy = N / 2

    def ring(R, col, lw):
        d.ellipse([cx - R * s, cy - R * s, cx + R * s, cy + R * s], outline=rgba(col), width=lw * s)
    ring(506, JIN_L, 14)
    for k in range(32):
        a = 2 * math.pi * k / 32
        pts = []
        for t in [i / 12 for i in range(13)]:
            aa = a + (t - 0.5) * 2 * math.pi / 34
            rr = (436 + 56 * math.sin(math.pi * t)) * s
            pts.append((cx + math.cos(aa) * rr, cy + math.sin(aa) * rr))
        pts += [(cx + math.cos(a + 0.08) * 434 * s, cy + math.sin(a + 0.08) * 434 * s), (cx + math.cos(a - 0.08) * 434 * s, cy + math.sin(a - 0.08) * 434 * s)]
        d.polygon(pts, fill=rgba(ZHU if k % 2 else SHI), outline=rgba(JIN_L))
    ring(434, JIN, 14)
    for k in range(16):
        a = 2 * math.pi * (k + 0.5) / 16
        ruyi(d, cx + math.cos(a) * 384 * s, cy + math.sin(a) * 384 * s, 24 * s, fill=(238, 224, 190, 255), line=rgba(JIN_D))
    ring(336, JIN_L, 16)
    d.ellipse([cx - 326 * s, cy - 326 * s, cx + 326 * s, cy + 326 * s], fill=rgba((40, 66, 156)))
    for k in range(7):
        a = 2 * math.pi * k / 7 + 0.3
        rr = (236 if k % 2 else 126) * s
        ruyi(d, cx + math.cos(a) * rr, cy + math.sin(a) * rr, 26 * s, fill=(112, 150, 216, 255), line=rgba(BAI))
    coiled_dragon(d, cx, cy, 300 * s, 62 * s, seed=2, turns=1.16)
    pearl(d, cx + 10 * s, cy + 6 * s, 40 * s)
    ring(344, JIN_D, 4)
    save(c.resize((n, n), Image.LANCZOS), "v5_圆光.jpg", 91)


# =========================================================================== 盘金地毯、锦被
def gold_line(d, pts, w):
    d.line([(x + 2, y + 3) for x, y in pts], fill=(30, 16, 10, 190), width=w + 2, joint="curve")
    d.line(pts, fill=rgba(JIN), width=w, joint="curve")
    d.line([(x - 1, y - 1) for x, y in pts], fill=rgba(JIN_L), width=max(1, w // 3), joint="curve")


def baoxiang(d, cx, cy, r, core=ZHU):
    for k in range(8):
        a = 2 * math.pi * k / 8
        px, py = cx + math.cos(a) * r * 0.66, cy + math.sin(a) * r * 0.66
        rr = r * 0.34
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=rgba(core), outline=rgba(JIN_L), width=max(2, int(r * 0.07)))
        d.ellipse([px - rr * 0.4, py - rr * 0.4, px + rr * 0.4, py + rr * 0.4], fill=rgba(JIN))
    d.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], fill=rgba(QUN_D), outline=rgba(JIN_L), width=max(2, int(r * 0.09)))
    for k in range(6):
        a = 2 * math.pi * k / 6
        d.ellipse([cx + math.cos(a) * r * 0.24 - r * 0.1, cy + math.sin(a) * r * 0.24 - r * 0.1,
                   cx + math.cos(a) * r * 0.24 + r * 0.1, cy + math.sin(a) * r * 0.24 + r * 0.1], fill=rgba(JIN_L))


def vine(d, pts, amp, w):
    out = []
    for i, (x, y, tx, ty) in enumerate(pts):
        k = math.sin(i * 0.16) * amp
        out.append((x - ty * k, y + tx * k))
    gold_line(d, out, w)
    for i in range(10, len(pts) - 6, 20):
        x, y = out[i]
        sgn = 1 if (i // 20) % 2 else -1
        curl = []
        tx, ty = pts[i][2], pts[i][3]
        for j in range(18):
            t = j / 17
            ang = t * math.pi * 2.2
            rr = amp * 1.15 * (1 - t * 0.7)
            curl.append((x + tx * math.sin(ang) * rr - ty * sgn * (amp * 1.15 - math.cos(ang) * rr),
                         y + ty * math.sin(ang) * rr + tx * sgn * (amp * 1.15 - math.cos(ang) * rr)))
        gold_line(d, curl, max(2, w - 2))


def rug(name, w, h, field, with_dragon=True, seed=1):
    c = mottle(field, w, h, seed, amp=9, fine=11, cell=60)
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, w, h], outline=rgba((124, 26, 24)), width=110)
    d.rectangle([12, 12, w - 12, h - 12], outline=rgba(JIN), width=7)
    d.rectangle([104, 104, w - 104, h - 104], outline=rgba(JIN_L), width=9)
    for (x0, y0, x1, y1) in ((60, 60, w - 60, 60), (w - 60, 60, w - 60, h - 60), (w - 60, h - 60, 60, h - 60), (60, h - 60, 60, 60)):
        L = math.hypot(x1 - x0, y1 - y0)
        tx, ty = (x1 - x0) / L, (y1 - y0) / L
        vine(d, [(x0 + tx * i * 3, y0 + ty * i * 3, tx, ty) for i in range(int(L / 3))], 17, 6)
        for i in range(1, int(L / 190)):
            baoxiang(d, x0 + tx * i * L / int(L / 190), y0 + ty * i * L / int(L / 190), 33)
    for x in range(132, w - 120, 46):
        for y0 in (122, h - 156):
            pts = [(x, y0 + 34), (x, y0), (x + 34, y0), (x + 34, y0 + 25), (x + 11, y0 + 25), (x + 11, y0 + 11), (x + 23, y0 + 11)]
            gold_line(d, pts, 5)
    for y in range(168, h - 200, 46):
        for x0 in (122, w - 156):
            pts = [(x0 + 34, y), (x0, y), (x0, y + 34), (x0 + 25, y + 34), (x0 + 25, y + 11), (x0 + 11, y + 11), (x0 + 11, y + 23)]
            gold_line(d, pts, 5)
    d.rectangle([168, 168, w - 168, h - 168], outline=rgba(JIN), width=6)
    cx, cy = w / 2, h / 2
    R = min(w, h) * 0.24
    r = random.Random(seed + 3)
    for gy in range(5):
        for gx in range(4):
            x = 250 + gx * (w - 500) / 3
            y = 260 + gy * (h - 520) / 4
            if math.hypot(x - cx, y - cy) < R * 1.55:
                continue
            if (gx + gy) % 2:
                ruyi(d, x, y, 24, fill=(228, 204, 140, 255), line=rgba(JIN_D))
            else:
                baoxiang(d, x, y, 40, core=r.choice((ZHU, SHI)))
    for k in range(40):
        a = 2 * math.pi * k / 40
        px, py = cx + math.cos(a) * R * 1.16, cy + math.sin(a) * R * 1.16
        d.ellipse([px - R * 0.11, py - R * 0.11, px + R * 0.11, py + R * 0.11], fill=rgba(ZHU if k % 2 else SHI), outline=rgba(JIN_L), width=4)
    d.ellipse([cx - R * 1.12, cy - R * 1.12, cx + R * 1.12, cy + R * 1.12], fill=rgba(QUN_D), outline=rgba(JIN_L), width=10)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=rgba(JIN), width=5)
    if with_dragon:
        coiled_dragon(d, cx, cy, R * 0.93, R * 0.19, seed=6)
        pearl(d, cx, cy, R * 0.11)
    else:
        baoxiang(d, cx, cy, R * 0.9)
    arr = np.array(c.convert("RGB"), np.float32)
    rs = np.random.RandomState(seed + 9)
    pile = (rs.rand(h // 2, w // 2) - 0.5) * 34
    pile = np.repeat(np.repeat(pile, 2, 0), 2, 1)
    arr += pile[:h, :w, None]
    save(img(arr), name, 89)


# =========================================================================== 三交六椀菱花（带透明）
def linghua():
    S = 3
    s = 256 * S
    w, h = s * 4, int(round(s * math.sqrt(3))) * 2
    lay, d = layer((w, h))
    rowh = h / 4.0
    pts = [(i * s + (s / 2 if j % 2 else 0), j * rowh) for j in range(-1, 6) for i in range(-1, 6)]
    lines = []
    for px, py in pts:
        for dx, dy in ((s, 0), (s / 2, rowh), (-s / 2, rowh)):
            lines.append(((px, py), (px + dx, py + dy)))
    for grow, col in ((0.200, (84, 18, 14)), (0.150, (168, 36, 28)), (0.045, (204, 66, 46))):
        for a, b in lines:
            d.line([a, b], fill=rgba(col), width=int(s * grow))
    for px, py in pts:
        for k in range(6):
            a = math.pi / 6 + k * math.pi / 3
            x, y = px + math.cos(a) * s * 0.17, py + math.sin(a) * s * 0.17
            r = s * 0.115
            d.ellipse([x - r, y - r, x + r, y + r], fill=rgba((168, 36, 28)), outline=rgba((84, 18, 14)), width=int(s * 0.022))
            d.arc([x - r * 0.7, y - r * 0.7, x + r * 0.7, y + r * 0.7], 180, 300, fill=rgba((216, 84, 58)), width=int(s * 0.02))
        r = s * 0.095
        d.ellipse([px - r, py - r, px + r, py + r], fill=rgba(JIN), outline=rgba(JIN_D), width=int(s * 0.02))
        d.ellipse([px - r * 0.5, py - r * 0.6, px + r * 0.1, py], fill=rgba(JIN_L))
    im = lay.resize((1024, 888), Image.LANCZOS)
    a = im.getchannel("A").point(lambda v: 255 if v > 110 else 0)
    bg = Image.new("RGBA", im.size, (140, 30, 24, 255))
    bg.alpha_composite(im)
    bg.putalpha(a)
    save(bg, "v5_菱花.png")


# =========================================================================== 汉白玉云纹栏板（颜色 + 法线）
def normal_from_height(hm, strength):
    gx = np.gradient(hm, axis=1) * strength
    gy = np.gradient(hm, axis=0) * strength
    nz = np.ones_like(hm)
    L = np.sqrt(gx * gx + gy * gy + nz * nz)
    n = np.dstack([-gx / L, gy / L, nz / L])
    return img((n * 0.5 + 0.5) * 255)


def marble_base(w, h, seed):
    a = np.zeros((h, w, 3), np.float32) + np.array((233, 229, 219), np.float32)
    n1 = noise(w, h, 120, seed)
    n2 = noise(w, h, 34, seed + 1)
    n3 = noise(w, h, 9, seed + 2)
    a += ((n1 - 0.5) * 16 + (n3 - 0.5) * 8)[..., None]
    xx, yy = np.meshgrid(np.arange(w), np.arange(h))
    v = np.abs(np.sin((xx * 0.011 + yy * 0.019) + n1 * 9 + n2 * 4))
    vein = np.clip((0.10 - v) / 0.10, 0, 1) * np.clip(noise(w, h, 90, seed + 4) * 2 - 0.7, 0, 1)
    a -= vein[..., None] * np.array((60, 56, 50), np.float32)
    return a


def relief():
    w, h = 1024, 512
    hm = Image.new("L", (w, h), 120)
    d = ImageDraw.Draw(hm)
    d.rectangle([0, 0, w, h], outline=235, width=34)
    d.rectangle([46, 46, w - 46, h - 46], fill=70)
    d.rectangle([60, 60, w - 60, h - 60], outline=130, width=10)

    def scroll_(cx, cy, r, sgn, lw):
        pts = []
        for i in range(70):
            t = i / 69
            a = sgn * t * math.pi * 3.2 + math.pi / 2
            rr = r * (1 - t * 0.82)
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        d.line(pts, fill=222, width=lw, joint="curve")
        for p in (pts[0], pts[-1]):
            d.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=222)

    def cloudhead(cx, cy, r):
        for bx, by, br in ((-0.9, 0.25, 0.55), (0, -0.2, 0.75), (0.9, 0.25, 0.55), (0, 0.35, 0.65)):
            d.ellipse([cx + bx * r - br * r, cy + by * r - br * r, cx + bx * r + br * r, cy + by * r + br * r], fill=168)
        scroll_(cx - r * 0.75, cy + r * 0.15, r * 0.55, 1, int(r * 0.17))
        scroll_(cx + r * 0.75, cy + r * 0.15, r * 0.55, -1, int(r * 0.17))
        scroll_(cx, cy - r * 0.2, r * 0.62, 1, int(r * 0.18))
    cloudhead(512, 250, 120)
    cloudhead(214, 320, 78)
    cloudhead(810, 320, 78)
    cloudhead(230, 150, 50)
    cloudhead(794, 150, 50)
    for x0, x1 in ((110, 430), (600, 915)):
        for y in (404, 430):
            d.line([(x0 + i * (x1 - x0) / 40, y + math.sin(i / 40 * math.pi * 6) * 14) for i in range(41)], fill=196, width=13, joint="curve")
    soft = np.array(hm.filter(ImageFilter.GaussianBlur(5)), np.float32) / 255.0
    wide = np.array(hm.filter(ImageFilter.GaussianBlur(17)), np.float32) / 255.0
    a = marble_base(w, h, 21)
    ao = np.clip(1.0 + (soft - wide) * 1.35, 0.62, 1.1)
    a *= ao[..., None]
    grime = np.clip((np.arange(h)[:, None] - h * 0.55) / (h * 0.45), 0, 1) * noise(w, h, 40, 33)
    a -= grime[..., None] * np.array((16, 20, 28), np.float32)
    save(img(a), "v5_云纹栏板.jpg", 90)
    save(normal_from_height(soft, 9.0), "v5_云纹栏板_法线.png")
    save(img(marble_base(512, 512, 5)), "v5_汉白玉.jpg", 90)


# =========================================================================== 琉璃瓦、毛绒、蟠龙柱、图纸、布标
def glaze():
    n = 256
    a = np.zeros((n, n, 3), np.float32) + np.array((222, 158, 30), np.float32)
    n1 = noise(n, n, 56, 3)
    n2 = noise(n, n, 12, 4)
    a += ((n1 - 0.5) * 2)[..., None] * np.array((40, 34, 12), np.float32) + ((n2 - 0.5) * 24)[..., None]
    pit = (np.random.RandomState(6).rand(n, n) > 0.985)
    a[pit] -= 46
    save(img(a), "v5_琉璃.jpg", 90)


def orm(name, out, base_r, gold_r=0.3, gold_m=0.75, size=None):
    """从彩画颜色图抠出金的地方：金的地方更亮更像金属。G=粗糙度，B=金属度。"""
    im = Image.open(os.path.join(OUT, name)).convert("RGB")
    im = im.resize(size or (im.width // 2, im.height // 2), Image.LANCZOS)
    a = np.array(im, np.float32)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    gold = ((R > 150) & (G > 105) & (B < 175) & (R - B > 62) & (G - B > 30)).astype(np.float32)
    n = noise(im.width, im.height, 12, 61)
    rough = base_r * 255 + (n - 0.5) * 34
    rough = rough * (1 - gold) + gold_r * 255 * gold
    save(img(np.dstack([np.full(R.shape, 255.0), rough, gold * gold_m * 255])), out, 88)


def liao():
    """网页档也看得见的料子图：几类共用的法线、粗糙度，和可乘底色的灰度颜色图。"""
    n = 512
    xx, yy = np.meshgrid(np.arange(n), np.arange(n))
    weave = 0.5 + 0.22 * np.sin(xx * 2 * np.pi / 8) * np.sin(yy * 2 * np.pi / 8) + (noise(n, n, 3, 71, tile_x=False) - 0.5) * 0.25
    save(normal_from_height(weave, 2.4), "v5_法_织.png")
    save(normal_from_height(noise(n, n, 64, 72) * 0.7 + noise(n, n, 9, 73) * 0.3, 2.0), "v5_法_漆.png")
    pl = noise(n, n, 40, 74) * 0.5 + noise(n, n, 8, 75) * 0.35 + noise(n, n, 3, 76) * 0.15
    save(normal_from_height(pl, 4.5), "v5_法_灰泥.png")
    st = noise(n, n, 50, 77) * 0.6 + noise(n, n, 5, 78) * 0.4
    st -= (np.random.RandomState(79).rand(n, n) > 0.992) * 0.35
    save(normal_from_height(st.astype(np.float32), 2.6), "v5_法_石.png")

    def gray(name, base, amp1, cell1, amp2, cell2, seed, size=256):
        a = base + (noise(size, size, cell1, seed) - 0.5) * amp1 + (noise(size, size, cell2, seed + 1) - 0.5) * amp2
        save(img(np.dstack([a, a, a])), name, 90)

    def rough(name, value, amp, seed):
        g = value * 255 + (noise(256, 256, 40, seed) - 0.5) * amp + (noise(256, 256, 7, seed + 1) - 0.5) * amp * 0.5
        b = np.full((256, 256), 255.0 if "铜" in name else 0.0)      # 蓝道 = 金属度：铜件要 1
        save(img(np.dstack([np.full((256, 256), 255.0), g, b])), name, 90)
    gray("v5_毛色.jpg", 228, 56, 14, 44, 4, 81)
    a = 232 + 14 * np.sin(np.arange(256) * 2 * np.pi / 4)[None, :] * np.sin(np.arange(256) * 2 * np.pi / 4)[:, None] + (noise(256, 256, 48, 83) - 0.5) * 34
    save(img(np.dstack([a, a, a])), "v5_缎色.jpg", 90)
    gray("v5_素色.jpg", 240, 26, 60, 12, 8, 85)
    for nm, v, amp, sd in (("v5_糙_漆.jpg", 0.24, 34, 91), ("v5_糙_布.jpg", 0.78, 40, 93), ("v5_糙_毛.jpg", 0.94, 22, 95),
                           ("v5_糙_石.jpg", 0.34, 50, 97), ("v5_糙_泥.jpg", 0.88, 30, 99), ("v5_糙_瓦.jpg", 0.14, 30, 101),
                           ("v5_糙_铜.jpg", 0.36, 46, 103)):
        rough(nm, v, amp, sd)
    # 朱漆：红里透出一点木纹和手摸出来的深浅
    w = 512
    base = np.zeros((w, w, 3), np.float32) + np.array((162, 36, 28), np.float32)
    xs = np.arange(w)[None, :] * np.ones((w, 1))
    grain = np.sin(xs * 2 * np.pi / 37 + noise(w, w, 70, 111, tile_x=False) * 9)
    base += (grain * 5 + (noise(w, w, 110, 112) - 0.5) * 30 + (noise(w, w, 6, 113) - 0.5) * 8)[..., None]
    save(img(base), "v5_朱漆.jpg", 90)
    orm("v5_长卷.jpg", "v5_长卷_orm.jpg", 0.66, 0.36, 0.55, (2048, 512))
    orm("v5_和玺.jpg", "v5_和玺_orm.jpg", 0.46, 0.26, 0.85, (1024, 128))
    orm("v5_天花.jpg", "v5_天花_orm.jpg", 0.55, 0.28, 0.7)
    orm("v5_圆光.jpg", "v5_圆光_orm.jpg", 0.5, 0.26, 0.85)
    orm("v5_地毯.jpg", "v5_地毯_orm.jpg", 0.93, 0.5, 0.35)
    orm("v5_锦被.jpg", "v5_锦被_orm.jpg", 0.55, 0.34, 0.5)
    orm("v5_蟠龙.jpg", "v5_蟠龙_orm.jpg", 0.26, 0.24, 0.8)


def fur():
    n, s = 512, 2
    hm = Image.new("L", (n * s, n * s), 90)
    d = ImageDraw.Draw(hm)
    r = random.Random(4)
    for _ in range(9000):
        x, y = r.uniform(0, n * s), r.uniform(0, n * s)
        a = math.pi / 2 + r.gauss(0, 0.55)
        L = r.uniform(12, 30)
        v = r.randint(110, 255)
        for ox in (-n * s, 0, n * s):
            for oy in (-n * s, 0, n * s):
                if -40 < x + ox < n * s + 40 and -40 < y + oy < n * s + 40:
                    d.line([(x + ox, y + oy), (x + ox + math.cos(a) * L, y + oy + math.sin(a) * L)], fill=v, width=3)
    hm = np.array(hm.resize((n, n), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255.0
    save(normal_from_height(hm, 5.0), "v5_毛_法线.png")


def pillar():
    w, h = 512, 1400
    c = mottle(ZHU, w, h, 17, amp=6, fine=3, cell=70)
    d = ImageDraw.Draw(c)
    for x, y in ((90, 250), (380, 520), (130, 830), (420, 1120), (300, 110), (240, 1320), (20, 560), (492, 910)):
        for ox in (-w, 0, w):
            ruyi(d, x + ox, y, 30, fill=rgba((226, 180, 84)), line=rgba(JIN_D))
    path = [(-160, 1330), (90, 1180), (300, 1180), (520, 1010), (380, 860), (150, 850), (90, 660), (290, 560), (500, 520), (540, 330), (330, 230), (250, 190)]
    for ox in (-w, 0, w):
        dragon(d, [(x + ox, y) for x, y in path], 62, seed=12)
    pearl(d, 330, 100, 30)
    for y0, y1 in ((0, 34), (h - 34, h)):
        d.rectangle([0, y0, w, y1], fill=rgba(JIN), outline=rgba(JIN_D), width=4)
    save(c, "v5_蟠龙.jpg", 91)


def blueprint():
    w, h, s = 1024, 720, 2
    c = mottle((242, 234, 214), w * s, h * s, 23, amp=5, fine=5, cell=80)
    d = ImageDraw.Draw(c)
    r = random.Random(9)
    for x in range(40, w, 40):
        d.line([(x * s, 0), (x * s, h * s)], fill=(150, 170, 200, 90), width=1)
    for y in range(40, h, 40):
        d.line([(0, y * s), (w * s, y * s)], fill=(150, 170, 200, 90), width=1)

    def pen(pts, faint=False, lw=4):
        col = (120, 116, 110, 150) if faint else (52, 48, 52, 255)
        P = []
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            for k in range(8):
                t = k / 8
                P.append(((x0 + (x1 - x0) * t + r.uniform(-1.2, 1.2)) * s, (y0 + (y1 - y0) * t + r.uniform(-1.2, 1.2)) * s))
        P.append((pts[-1][0] * s, pts[-1][1] * s))
        d.line(P, fill=col, width=lw if not faint else 2)

    def fill(pts, col):
        lay, dd = layer((w * s, h * s))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        mask = Image.new("L", (w * s, h * s), 0)
        ImageDraw.Draw(mask).polygon([(x * s, y * s) for x, y in pts], fill=255)
        for k in range(int((max(xs) - min(xs) + max(ys) - min(ys)) / 5)):
            x = min(xs) + k * 5
            dd.line([(x * s, min(ys) * s), ((x - (max(ys) - min(ys)) * 0.55) * s, max(ys) * s)], fill=rgba(col, r.randint(120, 210)), width=8)
        lay.putalpha(ImageChops.multiply(lay.getchannel("A"), mask))
        c.alpha_composite(lay)
    wall = (232, 190, 120)
    for x0, x1, top, done in ((130, 250, 270, True), (250, 440, 350, True), (440, 584, 210, True), (584, 770, 350, False), (770, 894, 270, False)):
        rect = [(x0, top), (x1, top), (x1, 590), (x0, 590), (x0, top)]
        if done:
            fill(rect[:-1], wall)
            d = ImageDraw.Draw(c)
        pen(rect, not done)
    for cx, top, wd, hh, done in ((190, 270, 160, 150, True), (512, 210, 180, 150, True), (832, 270, 160, 150, False)):
        tri = [(cx - wd / 2, top), (cx, top - hh), (cx + wd / 2, top), (cx - wd / 2, top)]
        if done:
            fill(tri[:-1], (50, 84, 180))
            d = ImageDraw.Draw(c)
        pen(tri, not done)
        pen([(cx, top - hh), (cx, top - hh - 46)], not done)
        flag = [(cx, top - hh - 46), (cx + 40, top - hh - 34), (cx, top - hh - 22)]
        if done:
            fill(flag, (206, 44, 36))
            d = ImageDraw.Draw(c)
        pen(flag + [flag[0]], not done)
    for x, y, done in ((165, 330, 1), (165, 440, 1), (300, 410, 1), (368, 410, 1), (300, 500, 1), (368, 500, 1), (640, 410, 0), (708, 410, 0), (832, 330, 0)):
        pen([(x, y + 56), (x, y + 18), (x + 12, y + 2), (x + 24, y + 0), (x + 36, y + 2), (x + 48, y + 18), (x + 48, y + 56), (x, y + 56)], not done)
        pen([(x + 24, y + 2), (x + 24, y + 56)], not done, 2)
    pen([(470, 590), (470, 500), (492, 470), (512, 462), (532, 470), (554, 500), (554, 590)])
    pts = [(512 + 34 * math.cos(a), 300 + 34 * math.sin(a)) for a in [2 * math.pi * k / 20 for k in range(21)]]
    pen(pts)
    pen([(512, 300), (512, 274)])
    pen([(512, 300), (532, 308)])
    pen([(80, 592), (944, 592)])
    for k in range(-3, 4):
        pen([(512, 640), (512 + k * 14, 612), (512 + k * 34, 650)], lw=3)
    pen([(400, 650), (460, 674), (564, 674), (624, 650), (400, 650)])
    for x in (150, 205, 262, 318, 700, 760):
        y = 632 + r.uniform(-8, 8)
        col = r.choice(((206, 44, 36), (232, 170, 40), (214, 90, 140)))
        for k in range(5):
            a = 2 * math.pi * k / 5
            d.ellipse([(x + math.cos(a) * 11 - 8) * s, (y + math.sin(a) * 11 - 8) * s, (x + math.cos(a) * 11 + 8) * s, (y + math.sin(a) * 11 + 8) * s], fill=rgba(col, 220))
        d.ellipse([(x - 6) * s, (y - 6) * s, (x + 6) * s, (y + 6) * s], fill=rgba((244, 200, 60)))
    d.text((64 * s, 30 * s), "我的城堡　设计图", font=font(46 * s, 1), fill=(60, 50, 56, 255))
    d.text((800 * s, 660 * s), "还没画完", font=font(28 * s), fill=(120, 110, 104, 220))
    save(c.resize((w, h), Image.LANCZOS), "v5_图纸.jpg", 90)


def tag_():
    c = Image.new("RGBA", (128, 80), rgba((248, 244, 232)))
    d = ImageDraw.Draw(c)
    d.rectangle([3, 3, 124, 76], outline=rgba(ZHU), width=5)
    d.text((36, 10), "乖", font=font(52, 1), fill=rgba(ZHU))
    for x in range(8, 120, 9):
        d.line([(x, 72), (x + 4, 72)], fill=rgba(QUN), width=2)
    save(c, "v5_布标.jpg", 92)


def floor():
    """暖色楠木人字拼地板，一张 = 1.2 m 见方。"""
    n = 1024
    u = n / 12.0                     # 一块板宽 10 cm
    c = Image.new("RGB", (n * 2, n * 2), (70, 40, 22))
    r = random.Random(31)
    grain = (noise(n * 2, n * 2, 5, 41, tile_x=False) - 0.5)
    plank = {}
    d = ImageDraw.Draw(c)
    cols = ((184, 120, 70), (174, 110, 64), (194, 128, 76), (170, 106, 62), (188, 123, 72))
    L = 6                            # 板长 = 6 个板宽
    for gy in range(-12, 26):
        for gx in range(-12, 26):
            key = (gx - gy) % (2 * L)
            if key == 0:
                x0, y0, w, h = gx * u, gy * u, L * u, u
            elif key == 2 * L - 1:         # 竖板接在横板后面，不留空档
                x0, y0, w, h = gx * u, gy * u, u, L * u
            else:
                continue
            k = ((gx % 12) * 7 + (gy % 12) * 13) % len(cols)
            col = cols[k]
            d.rectangle([x0, y0, x0 + w - 3, y0 + h - 3], fill=col)
            rr = random.Random((gx % 12) * 101 + (gy % 12))
            for _ in range(11):
                if w > h:
                    y = y0 + rr.uniform(4, h - 6)
                    d.line([(x0 + 2, y), (x0 + w * 0.5, y + rr.uniform(-7, 7)), (x0 + w - 5, y + rr.uniform(-5, 5))],
                           fill=tuple(int(v * rr.uniform(0.78, 1.14)) for v in col), width=rr.choice((1, 2, 3)))
                else:
                    x = x0 + rr.uniform(4, w - 6)
                    d.line([(x, y0 + 2), (x + rr.uniform(-7, 7), y0 + h * 0.5), (x + rr.uniform(-5, 5), y0 + h - 5)],
                           fill=tuple(int(v * rr.uniform(0.78, 1.14)) for v in col), width=rr.choice((1, 2, 3)))
    c = c.crop((0, 0, n, n))
    lum = np.array(c.convert("L"), np.float32) / 255.0
    groove = (lum < 0.22).astype(np.float32)
    hm = 1.0 - np.array(Image.fromarray((groove * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255.0
    hm = hm * 0.8 + lum * 0.2 + (noise(n, n, 6, 45) - 0.5) * 0.05
    save(normal_from_height(hm, 3.2), "v5_地板_法线.png")
    rough = 82 + (noise(n, n, 90, 46) - 0.5) * 60 + groove * 120 + (lum - 0.45) * 60
    save(img(np.dstack([np.full((n, n), 255.0), rough, np.zeros((n, n))])).resize((512, 512), Image.LANCZOS), "v5_地板_orm.jpg", 90)
    a = np.array(c, np.float32)
    a *= (0.93 + 0.14 * noise(n, n, 130, 43))[..., None]
    a += ((noise(n, n, 4, 44) - 0.5) * 14)[..., None]
    save(img(a), "v5_地板.jpg", 90)


def jinzhuan():
    """宫里的青灰方砖（金砖）：一张 = 1.2 m 见方，四块 60 cm 的砖，缝很细，磨得微亮。"""
    n = 1024
    half = n // 2
    rs = np.random.RandomState(61)
    a = np.zeros((n, n, 3), np.float32)
    for j in range(2):
        for i in range(2):
            base = np.array((143, 138, 136), np.float32) + rs.uniform(-7, 7)          # 暖灰，不带绿
            a[j * half:(j + 1) * half, i * half:(i + 1) * half] = base
    a += ((noise(n, n, 170, 62) - 0.5) * 22)[..., None] + ((noise(n, n, 46, 63) - 0.5) * 14)[..., None]
    a += ((noise(n, n, 7, 64) - 0.5) * 10)[..., None]
    speck = rs.rand(n, n)
    a[speck > 0.996] += 26
    a[speck < 0.003] -= 24
    seam = np.zeros((n, n), np.float32)
    for k in (0, half):
        seam[k:k + 3, :] = 1
        seam[:, k:k + 3] = 1
    a = a * (1 - seam[..., None] * 0.34)
    save(img(a), "v5_金砖.jpg", 90)
    hm = 1.0 - np.array(Image.fromarray((seam * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255.0
    hm = hm * 0.92 + (noise(n, n, 5, 65) - 0.5) * 0.04
    save(normal_from_height(hm, 2.6), "v5_金砖_法线.png")
    rough = 74 + (noise(n, n, 120, 66) - 0.5) * 46 + seam * 130
    save(img(np.dstack([np.full((n, n), 255.0), rough, np.zeros((n, n))])).resize((512, 512), Image.LANCZOS), "v5_金砖_orm.jpg", 90)


def huali():
    """花梨木：红棕、比胡桃木亮一档，竖纹。一张 = 0.9 m 见方，四边能接上。"""
    n = 1024
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    warp = (noise(n, n, 340, 71) - 0.5) * 2.6 + (noise(n, n, 110, 72) - 0.5) * 0.7
    t = xx * 17 + warp
    ring = 0.5 + 0.5 * np.sin(2 * math.pi * t)
    ring = ring ** 3
    col = np.array((176, 101, 60), np.float32)
    dark = np.array((128, 66, 40), np.float32)
    a = col + (dark - col) * (ring * 0.62)[..., None]
    streak = noise(n, n, 26, 73) - 0.5
    pores = noise(1024, 128, 3, 74)
    pores = np.array(Image.fromarray((pores * 255).astype(np.uint8)).resize((n, n), Image.BILINEAR), np.float32) / 255.0 - 0.5
    a += (streak * 16 + pores * 18)[..., None]
    w = 96
    for c in (a,):
        k = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
        c[:, -w:] = c[:, -w:] * (1 - k) + c[:, :w][:, ::-1] * k
        k2 = np.linspace(0, 1, w, dtype=np.float32)[:, None, None]
        c[-w:, :] = c[-w:, :] * (1 - k2) + c[:w, :][::-1] * k2
    save(img(a), "v5_花梨.jpg", 90)
    lum = a.mean(axis=2) / 255.0
    save(normal_from_height(lum + pores * 0.35, 1.1).resize((512, 512), Image.LANCZOS), "v5_花梨_法线.png")
    rough = 92 + pores * 60 + (noise(n, n, 140, 75) - 0.5) * 36
    save(img(np.dstack([np.full((n, n), 255.0), rough, np.zeros((n, n))])).resize((512, 512), Image.LANCZOS), "v5_花梨_orm.jpg", 90)


def dragon_face(d, cx, cy, s):
    """正龙脸：鹿角、火鬃、大眼、长须、张嘴露牙。s = 半个脸宽（像素）。"""
    def P(u, v):
        return (cx + u * s, cy + v * s)

    def poly(pts, fill, line=MO, w=3):
        q = [P(*p) for p in pts]
        d.polygon(q, fill=rgba(fill))
        d.line(q + [q[0]], fill=rgba(line), width=w, joint="curve")

    def ln(pts, col, w):
        d.line([P(*p) for p in pts], fill=rgba(col), width=w, joint="curve")

    def oval(u, v, ru, rv, fill, line=MO, w=3):
        x, y = P(u, v)
        d.ellipse([x - ru * s, y - rv * s, x + ru * s, y + rv * s], fill=rgba(fill), outline=rgba(line), width=w)
    for k in range(20):                                   # 火鬃
        a = 2 * math.pi * k / 20
        r0, r1 = 0.82, 1.55 if k % 2 else 1.3
        poly([(math.cos(a - 0.2) * r0, math.sin(a - 0.2) * r0), (math.cos(a + 0.12) * r1, math.sin(a + 0.12) * r1),
              (math.cos(a + 0.2) * r0, math.sin(a + 0.2) * r0)], (236, 122, 44) if k % 2 else (248, 182, 60), (150, 60, 20), 2)
    for m in (-1, 1):                                     # 鹿角
        for w, col in ((int(s * 0.24), MO), (int(s * 0.16), (250, 240, 208))):
            ln([(m * 0.35, -0.7), (m * 0.6, -1.25), (m * 1.0, -1.55), (m * 1.02, -1.95)], col, w)
            ln([(m * 0.6, -1.25), (m * 0.45, -1.75)], col, int(w * 0.8))
            ln([(m * 1.0, -1.55), (m * 1.4, -1.62)], col, int(w * 0.8))
        poly([(m * 0.78, -0.5), (m * 1.32, -0.78), (m * 1.02, -0.12)], JIN_L)
    poly([(-0.85, -0.5), (-0.5, -0.85), (0, -0.72), (0.5, -0.85), (0.85, -0.5), (0.95, 0.1), (0.66, 0.5), (0.78, 0.82), (0.4, 1.08),
          (0, 0.98), (-0.4, 1.08), (-0.78, 0.82), (-0.66, 0.5), (-0.95, 0.1)], JIN_L, MO, 5)
    for m in (-1, 1):
        oval(m * 0.4, -0.24, 0.26, 0.23, (255, 255, 250), MO, 4)
        oval(m * 0.36, -0.21, 0.13, 0.14, MO)
        oval(m * 0.31, -0.27, 0.042, 0.046, (255, 255, 255), (255, 255, 255), 1)
        ln([(m * 0.1, -0.42), (m * 0.3, -0.6), (m * 0.58, -0.62), (m * 0.82, -0.44)], (200, 70, 30), int(s * 0.14))
        oval(m * 0.66, 0.22, 0.2, 0.17, (248, 196, 96), MO, 3)
        ln([(m * 0.28, 0.2), (m * 0.9, 0.05), (m * 1.3, 0.3), (m * 1.5, 0.82), (m * 1.3, 1.12), (m * 1.12, 0.96)], MO, int(s * 0.12))
        ln([(m * 0.28, 0.2), (m * 0.9, 0.05), (m * 1.3, 0.3), (m * 1.5, 0.82), (m * 1.3, 1.12), (m * 1.12, 0.96)], (255, 236, 170), int(s * 0.065))
    oval(0, 0.16, 0.36, 0.22, (246, 176, 66), MO, 4)        # 鼻
    for m in (-1, 1):
        oval(m * 0.17, 0.19, 0.075, 0.065, MO)
    poly([(-0.55, 0.46), (0, 0.4), (0.55, 0.46), (0.4, 0.84), (0, 0.93), (-0.4, 0.84)], (130, 22, 20), MO, 4)
    for k in range(5):
        u = -0.36 + 0.18 * k
        poly([(u - 0.07, 0.45), (u + 0.07, 0.45), (u, 0.57)], (255, 255, 248), MO, 2)
    for m in (-1, 1):
        poly([(m * 0.52, 0.46), (m * 0.36, 0.46), (m * 0.42, 0.72)], (255, 255, 248), MO, 2)
    poly([(-0.17, 0.84), (0.17, 0.84), (0.1, 1.2), (-0.1, 1.2)], (222, 66, 56), MO, 3)
    for k in (-2, -1, 1, 2):
        ln([(k * 0.2, 1.05), (k * 0.27, 1.42), (k * 0.2, 1.62)], (248, 182, 60), int(s * 0.09))


def claw(d, x, y, a, s):
    """五爪：掌心 + 五根弯趾和白爪尖。"""
    for w, col in ((int(s * 0.46), MO), (int(s * 0.34), JIN_L)):
        for k in range(5):
            b = a + (k - 2) * 0.55
            m = (x + math.cos(b) * s * 0.75, y + math.sin(b) * s * 0.75)
            e = (x + math.cos(b + 0.3) * s * 1.2, y + math.sin(b + 0.3) * s * 1.2)
            d.line([(x, y), m, e], fill=rgba(col), width=w, joint="curve")
    d.ellipse([x - s * 0.45, y - s * 0.45, x + s * 0.45, y + s * 0.45], fill=rgba(JIN_L), outline=rgba(MO), width=3)
    for k in range(5):
        b = a + (k - 2) * 0.55 + 0.3
        e = (x + math.cos(b) * s * 1.22, y + math.sin(b) * s * 1.22)
        t = (x + math.cos(b + 0.22) * s * 1.62, y + math.sin(b + 0.22) * s * 1.62)
        d.line([e, t], fill=rgba((255, 255, 248)), width=max(3, int(s * 0.16)))


def pillar6():
    """朱柱上平贴的正龙彩画：龙脸正对着人，身子盘在下面，两只大爪张开，四周祥云。一整条在柱子正面，不绕圈。"""
    w, h = 512, 1400
    c = mottle(ZHU, w, h, 17, amp=6, fine=3, cell=70)
    d = ImageDraw.Draw(c)
    for x, y, s in ((100, 130, 30), (420, 230, 26), (60, 820, 30), (456, 900, 30), (90, 1180, 34), (420, 1270, 30), (30, 420, 22), (484, 560, 22)):
        ruyi(d, x, y, s, fill=rgba((236, 196, 100)), line=rgba(JIN_D))
    path = [(150, 1340), (300, 1270), (350, 1140), (230, 1060), (160, 960), (240, 870), (350, 830), (330, 730), (256, 690), (256, 600)]
    dragon(d, path, 62, seed=12, legs=False, head=False)
    for (x0, y0), (x1, y1), a in (((230, 640), (150, 700), 2.4), ((282, 640), (362, 700), 0.74), ((240, 1050), (338, 990), -0.6), ((300, 1250), (188, 1210), 3.5)):
        d.line([(x0, y0), (x1, y1)], fill=rgba(MO), width=34, joint="curve")
        d.line([(x0, y0), (x1, y1)], fill=rgba(JIN_L), width=24, joint="curve")
        claw(d, x1, y1, a, 30)
    dragon_face(d, 256, 470, 92)
    pearl(d, 256, 140, 34)
    for y0, y1 in ((0, 34), (h - 34, h)):
        d.rectangle([0, y0, w, y1], fill=rgba(JIN), outline=rgba(JIN_D), width=4)
    save(c, "v6_蟠龙.jpg", 91)
    orm("v6_蟠龙.jpg", "v6_蟠龙_orm.jpg", 0.3, 0.26, 0.55)


def stone():
    """风化的汉白玉石：灰白、黄渍、黑点、几道细裂纹。"""
    n = 512
    a = np.zeros((n, n, 3), np.float32) + np.array((212, 205, 192), np.float32)
    a += ((noise(n, n, 150, 201) - 0.5) * 46)[..., None] * np.array((1.0, 0.92, 0.7), np.float32)
    a += ((noise(n, n, 34, 202) - 0.5) * 30 + (noise(n, n, 7, 203) - 0.5) * 18)[..., None]
    pit = (np.random.RandomState(204).rand(n, n) > 0.988).astype(np.float32)
    a -= pit[..., None] * 62
    cr = Image.new("L", (n, n), 0)
    dc = ImageDraw.Draw(cr)
    r = random.Random(205)
    for _ in range(9):
        x, y, ang = r.uniform(0, n), r.uniform(0, n), r.uniform(0, 6.3)
        pts = [(x, y)]
        for _k in range(r.randint(4, 9)):
            ang += r.uniform(-0.7, 0.7)
            x, y = x + math.cos(ang) * 16, y + math.sin(ang) * 16
            pts.append((x, y))
        dc.line(pts, fill=200, width=2)
    cr = np.array(cr, np.float32) / 255.0
    a -= cr[..., None] * 66
    save(img(a), "v6_风化石.jpg", 90)
    hm = noise(n, n, 60, 206) * 0.6 + noise(n, n, 9, 207) * 0.3 - pit * 0.25 - cr * 0.5
    save(normal_from_height(hm.astype(np.float32), 3.0), "v6_风化石_法线.png")


def glaze6():
    """明黄琉璃（比第 5 版亮、偏柠檬黄）。"""
    n = 256
    a = np.zeros((n, n, 3), np.float32) + np.array((246, 194, 18), np.float32)
    a += ((noise(n, n, 56, 3) - 0.5) * 2)[..., None] * np.array((18, 20, 8), np.float32) + ((noise(n, n, 12, 4) - 0.5) * 16)[..., None]
    a[np.random.RandomState(6).rand(n, n) > 0.99] -= 34
    save(img(a), "v6_琉璃.jpg", 90)


def scroll6():
    scroll("曲院风荷", "v6_长卷.jpg")
    orm("v6_长卷.jpg", "v6_长卷_orm.jpg", 0.66, 0.36, 0.55, (2048, 512))


def huali6():
    """花梨木第 6 版：细直纹（纹距约 2 厘米）、深浅差压低。一张 = 0.9 m 见方，四边能接上。"""
    n = 1024
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    rs = np.random.RandomState(81)
    line = np.zeros(n, np.float32)
    x1 = np.arange(n, dtype=np.float32) / n
    for f, amp in ((43, 0.55), (71, 0.3), (127, 0.2), (211, 0.12)):
        line += amp * np.sin(2 * math.pi * (f * x1 + rs.rand()))
    line = (line - line.min()) / (line.max() - line.min())
    wob = ((noise(n, n, 256, 82) - 0.5) * 3.0).astype(np.float32)
    idx = ((np.arange(n)[None, :] + wob).astype(np.int32)) % n
    ring = line[idx] ** 2
    col = np.array((172, 100, 60), np.float32)
    dark = np.array((140, 76, 46), np.float32)
    a = col + (dark - col) * (ring * 0.62)[..., None]
    pores = noise(1024, 128, 3, 84)
    pores = np.array(Image.fromarray((pores * 255).astype(np.uint8)).resize((n, n), Image.BILINEAR), np.float32) / 255.0 - 0.5
    a += (pores * 12 + (noise(n, n, 200, 85) - 0.5) * 10)[..., None]
    save(img(a), "v6_花梨.jpg", 88)
    lum = a.mean(axis=2) / 255.0
    save(normal_from_height(lum + pores * 0.2, 0.7).resize((512, 512), Image.LANCZOS), "v6_花梨_法线.png")
    rough = 96 + pores * 40
    save(img(np.dstack([np.full((n, n), 255.0), rough, np.zeros((n, n))])).resize((512, 512), Image.LANCZOS), "v6_花梨_orm.jpg", 90)


def shell6():
    """玩偶毛壳：灰度毛色 + 抠图通道（一根根短毛），四边能接上。一张 = 0.25 m 见方。"""
    n = 512
    r = random.Random(61)
    a = Image.new("L", (n, n), 0)
    g = Image.new("L", (n, n), 214)
    da, dg = ImageDraw.Draw(a), ImageDraw.Draw(g)
    for _ in range(3600):
        x, y = r.uniform(0, n), r.uniform(0, n)
        ang = math.pi / 2 + r.uniform(-1.1, 1.1)
        L = r.uniform(12, 24)
        dx, dy, v = math.cos(ang) * L, math.sin(ang) * L, r.randint(195, 255)
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                p = (x + ox, y + oy, x + ox + dx, y + oy + dy)
                da.line(p, fill=255, width=3)
                dg.line(p, fill=v, width=3)
    im = Image.merge("RGBA", (g, g, g, a))
    im.save(os.path.join(OUT, "v6_毛壳.png"), optimize=True)
    print("v6_毛壳.png", im.size)


ALL = dict(毛壳6=shell6, 长卷6=scroll6, 花梨6=huali6, 琉璃6=glaze6, 正龙=pillar6, 风化石=stone, 地板=floor, 长卷=scroll, 和玺=hexi, 天花=tianhua, 圆光=yuanguang,
           地毯=lambda: rug("v5_地毯.jpg", 1024, 1360, (32, 52, 126), True, 1),
           锦被=lambda: rug("v5_锦被.jpg", 1024, 768, (36, 58, 140), False, 7),
           菱花=linghua, 栏板=relief, 琉璃=glaze, 毛=fur, 蟠龙=pillar, 图纸=blueprint, 布标=tag_, 料=liao, 金砖=jinzhuan, 花梨=huali)

if __name__ == "__main__":
    want = sys.argv[1].split(",") if len(sys.argv) > 1 else list(ALL)
    for k in want:
        ALL[k]()

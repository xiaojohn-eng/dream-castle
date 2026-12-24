# -*- coding: utf-8 -*-
"""SITE_B 自建贴图（PIL，Mac 上几秒跑完）。
跑法：python3 blender/modules/SITE_B_贴图.py
出图到 blender/modules/SITE_B_tex/（真光看和导出都从这里找）。"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "SITE_B_tex")
SS = 2  # 超采样
FONT_HAND = None
FONT_ROUND = None
for base in ("/System/Library/AssetsV2/PreinstalledAssetsV2/InstallWithOs",):
    for r, _d, fs in os.walk(base):
        for f in fs:
            if f == "Hannotate.ttc":
                FONT_HAND = os.path.join(r, f)
            if f == "Yuanti.ttc":
                FONT_ROUND = os.path.join(r, f)
FONT_HAND = FONT_HAND or "/System/Library/Fonts/STHeiti Medium.ttc"
FONT_ROUND = FONT_ROUND or "/System/Library/Fonts/STHeiti Medium.ttc"


def _c(rgb, k=1.0):
    return tuple(max(0, min(255, int(v * k))) for v in rgb)


def _pts(cx, cy, ang, pts):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def leaf_outline(length, width, kind="oak", n=40, rng=None):
    """叶片轮廓（叶柄在原点，沿 +x 伸出）。"""
    rng = rng or random
    up, dn = [], []
    for i in range(n + 1):
        t = i / n
        if kind == "oak":          # 栎叶：波状裂
            w = math.sin(math.pi * min(1.0, t * 1.02)) ** 0.8 * (0.8 + 0.28 * abs(math.sin(t * math.pi * 4.2)))
        elif kind == "serr":       # 锯齿
            w = math.sin(math.pi * t) ** 0.85 * (0.9 + 0.16 * ((i % 3) / 2.0))
        elif kind == "lettuce":    # 宽皱
            w = math.sin(math.pi * t * 0.93 + 0.1) ** 0.6 * (0.93 + 0.11 * math.sin(t * 38 + 1.3))
        elif kind == "heart":      # 心形大叶
            w = (math.sin(math.pi * min(1.0, t * 0.92 + 0.08)) ** 0.62) * (1.0 - 0.25 * t)
        else:                       # 椭圆
            w = math.sin(math.pi * t) ** 0.8
        x = t * length
        up.append((x, w * width / 2))
        dn.append((x, -w * width / 2 * (1 + 0.04 * math.sin(t * 9))))
    return up + dn[::-1]


def draw_leaf(img, cx, cy, ang, length, width, col, kind="oak", vein=True, shade=True, rng=None):
    rng = rng or random
    d = ImageDraw.Draw(img)
    d.polygon(_pts(cx, cy, ang, leaf_outline(length, width, kind, rng=rng)), fill=_c(col) + (255,))
    if shade:  # 上半片亮一点，像折起
        half = leaf_outline(length, width, kind, rng=rng)
        upper = half[: len(half) // 2] + [(length, 0), (0, 0)]
        d.polygon(_pts(cx, cy, ang, upper), fill=_c(col, 1.16) + (255,))
    if vein:
        lw = max(1, int(width * 0.028))
        d.line(_pts(cx, cy, ang, [(0, 0), (length * 0.92, 0)]), fill=_c(col, 1.45) + (255,), width=lw)
        for k in range(1, 6):
            t = k / 6.5
            x = t * length
            for s in (-1, 1):
                d.line(_pts(cx, cy, ang, [(x, 0), (x + length * 0.14, s * width * 0.3 * math.sin(math.pi * t))]),
                       fill=_c(col, 1.32) + (255,), width=max(1, lw // 2))


def new_rgba(s, bg=(0, 0, 0, 0)):
    return Image.new("RGBA", (s, s), bg)


def down(img, s):
    return img.resize((s, s), Image.LANCZOS)


def bleed(img, iters=6):
    """把透明区的颜色从边缘往外垫，免得远看 mip 出黑边。"""
    rgb = img.convert("RGB")
    a = img.getchannel("A")
    acc = rgb.copy()
    mask = a.point(lambda v: 255 if v > 8 else 0)
    for _ in range(iters):
        blur = acc.filter(ImageFilter.BoxBlur(2))
        bm = mask.filter(ImageFilter.MaxFilter(5))
        ring = ImageChops.subtract(bm, mask)
        acc.paste(blur, (0, 0), ring)
        mask = bm
    out = acc.convert("RGBA")
    out.putalpha(a)
    return out


# ------------------------------------------------------------------ 树叶丛图集（2x2，每格一簇）
def tree_atlas():
    S = 1024
    cell = S // 2
    atlas = new_rgba(S)
    for v in range(4):
        rng = random.Random(100 + v)
        c = new_rgba(cell * SS)
        W = cell * SS
        d = ImageDraw.Draw(c)
        mid = W / 2
        # 细枝
        for _ in range(9):
            a = rng.uniform(0, 2 * math.pi)
            L = rng.uniform(0.18, 0.42) * W
            p1 = (mid + math.cos(a) * L, mid + math.sin(a) * L)
            d.line([(mid, mid), p1], fill=(84, 66, 42, 255), width=max(2, W // 140))
        base = [(64, 104, 38), (82, 122, 45), (100, 138, 52), (58, 92, 36), (116, 148, 56), (74, 116, 50)]
        for i in range(190):
            r = rng.random() ** 0.62 * 0.43 * W
            a = rng.uniform(0, 2 * math.pi)
            x, y = mid + math.cos(a) * r, mid + math.sin(a) * r
            L = rng.uniform(0.085, 0.13) * W
            col = _c(rng.choice(base), rng.uniform(0.82, 1.2))
            draw_leaf(c, x, y, a + rng.uniform(-1.0, 1.0), L, L * rng.uniform(0.55, 0.72), col, "oak", vein=(i % 2 == 0),
                      rng=rng)
        atlas.paste(down(c, cell), ((v % 2) * cell, (v // 2) * cell))
    bleed(atlas, 8).save(os.path.join(OUT, "SITE_B_树叶丛.png"))


# ------------------------------------------------------------------ 菜叶图集 4x4
def veg_cell(kind, rng, W):
    c = new_rgba(W)
    d = ImageDraw.Draw(c)
    mx = W / 2
    if kind == "番茄叶":
        d.line([(mx, W * 0.98), (mx, W * 0.1)], fill=(92, 120, 52, 255), width=W // 60)
        for i, t in enumerate((0.74, 0.55, 0.36)):
            y = W * t
            for s in (-1, 1):
                draw_leaf(c, mx, y, (0 if s > 0 else math.pi) - s * 0.55, W * (0.38 - 0.03 * i), W * 0.2,
                          (58, 112, 42), "serr", rng=rng)
        draw_leaf(c, mx, W * 0.32, -math.pi / 2, W * 0.3, W * 0.22, (70, 126, 46), "serr", rng=rng)
    elif kind in ("生菜叶", "紫叶"):
        col = (132, 180, 62) if kind == "生菜叶" else (112, 70, 74)
        draw_leaf(c, mx, W * 0.99, -math.pi / 2, W * 0.97, W * 0.86, col, "lettuce", vein=False, rng=rng)
        draw_leaf(c, mx, W * 0.99, -math.pi / 2, W * 0.8, W * 0.62, _c(col, 1.14), "lettuce", vein=False, rng=rng)
        d = ImageDraw.Draw(c)
        for k in range(9):
            a = -math.pi / 2 + (k - 4) * 0.2
            d.line([(mx, W * 0.98), (mx + math.cos(a) * W * 0.6, W * 0.98 + math.sin(a) * W * 0.7)],
                   fill=_c(col, 1.45) + (255,), width=max(2, W // 110))
    elif kind == "卷心菜叶":
        col = (94, 140, 112)
        draw_leaf(c, mx, W * 0.99, -math.pi / 2, W * 0.97, W * 0.94, col, "heart", vein=False, rng=rng)
        d = ImageDraw.Draw(c)
        d.line([(mx, W * 0.99), (mx, W * 0.16)], fill=(186, 212, 186, 255), width=W // 26)
        for k in range(1, 6):
            y = W * (0.92 - 0.13 * k)
            for s in (-1, 1):
                d.line([(mx, y), (mx + s * W * 0.3, y - W * 0.14)], fill=(168, 200, 170, 255), width=max(2, W // 70))
    elif kind in ("南瓜叶", "向日葵叶"):
        col = (48, 100, 38) if kind == "南瓜叶" else (68, 122, 40)
        pts = []
        for i in range(160):
            a = 2 * math.pi * i / 160
            lobe = 0.47 * (0.78 + 0.22 * abs(math.cos(2.5 * (a + math.pi / 2)))) if kind == "南瓜叶" else 0.46
            lobe *= 1 - 0.035 * (i % 2)
            if kind == "向日葵叶":
                lobe = 0.46 * (0.7 + 0.3 * abs(math.cos(a / 2 + math.pi / 4)))
            pts.append((mx + math.cos(a) * lobe * W, W * 0.52 + math.sin(a) * lobe * W))
        d.polygon(pts, fill=col + (255,))
        root = (mx, W * 0.86)
        for k in range(7):
            a = -math.pi / 2 + (k - 3) * 0.55
            end = (mx + math.cos(a) * W * 0.4, W * 0.52 + math.sin(a) * W * 0.4)
            d.line([root, end], fill=_c(col, 1.75) + (255,), width=max(2, W // 60))
            for j in (0.45, 0.7):
                p = (root[0] + (end[0] - root[0]) * j, root[1] + (end[1] - root[1]) * j)
                for s in (-1, 1):
                    d.line([p, (p[0] + math.cos(a + s * 0.8) * W * 0.11, p[1] + math.sin(a + s * 0.8) * W * 0.11)],
                           fill=_c(col, 1.45) + (255,), width=max(1, W // 120))
    elif kind == "草莓叶":
        for a in (-math.pi / 2, -math.pi / 2 - 1.55, -math.pi / 2 + 1.55):
            draw_leaf(c, mx, W * 0.6, a, W * 0.46, W * 0.36, (52, 116, 44), "serr", rng=rng)
        ImageDraw.Draw(c).line([(mx, W * 0.6), (mx, W * 0.98)], fill=(96, 130, 56, 255), width=W // 50)
    elif kind == "胡萝卜缨":
        for i in range(9):
            a = -math.pi / 2 + (i - 4) * 0.2 + rng.uniform(-0.05, 0.05)
            L = W * rng.uniform(0.66, 0.94)
            p0 = (mx, W * 0.99)
            p1 = (mx + math.cos(a) * L, W * 0.99 + math.sin(a) * L)
            d.line([p0, p1], fill=(98, 140, 50, 255), width=max(2, W // 110))
            for j in range(3, 12):
                t = j / 12
                p = (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)
                for s in (-1, 1):
                    draw_leaf(c, p[0], p[1], a + s * 0.75, W * 0.085 * (1 - t * 0.4), W * 0.038,
                              _c((76, 134, 44), rng.uniform(0.85, 1.25)), "plain", vein=False, rng=rng)
            d = ImageDraw.Draw(c)
    elif kind == "向日葵花":
        for ring, (n, L, col) in enumerate(((22, 0.47, (240, 170, 16)), (22, 0.43, (255, 200, 24)))):
            for k in range(n):
                a = 2 * math.pi * (k + 0.5 * ring) / n
                draw_leaf(c, mx + math.cos(a) * W * 0.13, mx + math.sin(a) * W * 0.13, a, W * (L - 0.12), W * 0.11,
                          col, "plain", vein=False, rng=rng)
        d = ImageDraw.Draw(c)
        R = W * 0.21
        d.ellipse([mx - R, mx - R, mx + R, mx + R], fill=(96, 56, 18, 255))
        R2 = W * 0.17
        d.ellipse([mx - R2, mx - R2, mx + R2, mx + R2], fill=(58, 34, 14, 255))
        for k in range(320):
            r = math.sqrt(k / 320) * R2 * 0.96
            a = k * 2.39996
            x, y = mx + math.cos(a) * r, mx + math.sin(a) * r
            rr = W * 0.007
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=_c((150, 100, 30), 0.55 + 0.7 * (k / 320)) + (255,))
    elif kind in ("万寿菊", "草莓花"):
        petal = (245, 140, 18) if kind == "万寿菊" else (248, 248, 240)
        heart = (196, 90, 10) if kind == "万寿菊" else (240, 196, 30)
        n = 18 if kind == "万寿菊" else 5
        for ring in (1.0, 0.72) if kind == "万寿菊" else (1.0,):
            for k in range(n):
                a = 2 * math.pi * k / n + ring
                draw_leaf(c, mx, mx, a, W * 0.47 * ring, W * (0.16 if n > 6 else 0.34), _c(petal, 0.9 + 0.2 * ring),
                          "plain", vein=False, rng=rng)
        d = ImageDraw.Draw(c)
        R = W * 0.13
        d.ellipse([mx - R, mx - R, mx + R, mx + R], fill=heart + (255,))
    elif kind == "豆叶":
        for a, L in ((-math.pi / 2, 0.55), (-math.pi / 2 - 1.3, 0.45), (-math.pi / 2 + 1.3, 0.45)):
            draw_leaf(c, mx, W * 0.62, a, W * L, W * L * 0.68, (74, 134, 46), "plain", rng=rng)
        ImageDraw.Draw(c).line([(mx, W * 0.62), (mx, W * 0.98)], fill=(98, 138, 56, 255), width=W // 55)
    elif kind == "常春藤":
        for _ in range(16):
            x, y = rng.uniform(0.2, 0.8) * W, rng.uniform(0.2, 0.8) * W
            draw_leaf(c, x, y, rng.uniform(0, 6.3), W * 0.22, W * 0.2, _c((56, 106, 38), rng.uniform(0.85, 1.2)),
                      "heart", rng=rng)
    elif kind == "草簇":
        for _ in range(70):
            x = mx + rng.uniform(-0.2, 0.2) * W
            h = rng.uniform(0.35, 0.95) * W
            tipx = x + rng.uniform(-0.3, 0.3) * W
            d.polygon([(x - W * 0.012, W), (x + W * 0.012, W), (tipx, W - h)],
                      fill=_c((96, 142, 46), rng.uniform(0.75, 1.3)) + (255,))
    elif kind == "落叶":
        for _ in range(14):
            x, y = rng.uniform(0.15, 0.85) * W, rng.uniform(0.15, 0.85) * W
            draw_leaf(c, x, y, rng.uniform(0, 6.3), W * 0.2, W * 0.11,
                      rng.choice([(150, 108, 46), (176, 130, 52), (122, 96, 40), (130, 132, 48)]), "oak", rng=rng)
    return c


VEG_CELLS = ["番茄叶", "生菜叶", "卷心菜叶", "南瓜叶", "草莓叶", "胡萝卜缨", "向日葵叶", "向日葵花",
             "万寿菊", "草莓花", "草簇", "常春藤", "落叶", "紫叶", "豆叶", "草簇"]


def veg_atlas():
    S, n = 1024, 4
    cell = S // n
    atlas = new_rgba(S)
    for i, k in enumerate(VEG_CELLS):
        rng = random.Random(500 + i)
        c = veg_cell(k, rng, cell * SS)
        m = 3
        small = c.resize((cell - 2 * m, cell - 2 * m), Image.LANCZOS)
        atlas.paste(small, ((i % n) * cell + m, (i // n) * cell + m))
    bleed(atlas, 8).save(os.path.join(OUT, "SITE_B_菜叶图集.png"))


# ------------------------------------------------------------------ 车牌、菜名牌
def plate():
    W, H = 512 * SS, 160 * SS
    im = Image.new("RGB", (W, H), (244, 240, 226))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6 * SS, 6 * SS, W - 6 * SS, H - 6 * SS], radius=18 * SS, outline=(30, 90, 62), width=8 * SS)
    f = ImageFont.truetype(FONT_ROUND, 84 * SS)
    t = "梦想城堡"
    bb = d.textbbox((0, 0), t, font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), t, font=f, fill=(24, 78, 54))
    for x in (30 * SS, W - 30 * SS):
        d.ellipse([x - 8 * SS, H / 2 - 8 * SS, x + 8 * SS, H / 2 + 8 * SS], fill=(196, 150, 40))
    im.resize((512, 160), Image.LANCZOS).save(os.path.join(OUT, "SITE_B_车牌.png"))


SIGN_NAMES = ["番茄", "草莓", "南瓜", "向日葵", "生菜", "胡萝卜", "卷心菜", "豆角", "香草", "薰衣草", "小菜园", "请轻轻摸",
              "慢行", "充电位", "工具间", "浇水啦"]


def signs():
    S, n = 1024, 4
    cell = S // n
    im = Image.new("RGB", (S, S), (170, 130, 86))
    for i, t in enumerate(SIGN_NAMES):
        rng = random.Random(900 + i)
        c = Image.new("RGB", (cell * SS, cell * SS), (196, 156, 104))
        d = ImageDraw.Draw(c)
        for _ in range(60):
            y = rng.uniform(0, cell * SS)
            d.line([(0, y), (cell * SS, y + rng.uniform(-12, 12))], fill=_c((168, 128, 84), rng.uniform(0.85, 1.2)),
                   width=rng.randint(2, 5))
        size = (96 if len(t) <= 2 else 70 if len(t) == 3 else 54) * SS
        f = ImageFont.truetype(FONT_HAND, size)
        bb = d.textbbox((0, 0), t, font=f)
        col = [(52, 92, 40), (164, 42, 30), (176, 92, 10), (120, 80, 12), (58, 96, 36), (182, 76, 14)][i % 6]
        txt = Image.new("RGBA", c.size, (0, 0, 0, 0))
        ImageDraw.Draw(txt).text(((cell * SS - (bb[2] - bb[0])) / 2 - bb[0], cell * SS * 0.45 - (bb[3] - bb[1]) / 2 - bb[1]),
                                 t, font=f, fill=col + (255,), stroke_width=2 * SS, stroke_fill=col + (255,))
        txt = txt.rotate(rng.uniform(-4, 4), resample=Image.BICUBIC)
        c.paste(txt, (0, 0), txt)
        d = ImageDraw.Draw(c)
        d.line([(cell * SS * 0.22, cell * SS * 0.76), (cell * SS * 0.78, cell * SS * 0.74)], fill=col, width=5 * SS)
        im.paste(c.resize((cell, cell), Image.LANCZOS), ((i % n) * cell, (i // n) * cell))
    im.save(os.path.join(OUT, "SITE_B_菜名牌.png"))


# ------------------------------------------------------------------ 石块地面（2 m 一张，无缝）
def height_to_normal(h, strength):
    """h：L 图 → 法线图（GL）。"""
    W, H = h.size
    px = h.load()
    out = Image.new("RGB", (W, H))
    o = out.load()
    for y in range(H):
        for x in range(W):
            dx = (px[(x + 1) % W, y] - px[(x - 1) % W, y]) / 255.0 * strength
            dy = (px[x, (y - 1) % H] - px[x, (y + 1) % H]) / 255.0 * strength
            nx, ny, nz = -dx, -dy, 1.0
            L = math.sqrt(nx * nx + ny * ny + nz * nz)
            o[x, y] = (int((nx / L * 0.5 + 0.5) * 255), int((ny / L * 0.5 + 0.5) * 255), int((nz / L * 0.5 + 0.5) * 255))
    return out


def cobble():
    S = 1024
    rng = random.Random(7)
    col = Image.new("RGB", (S, S), (92, 84, 70))
    hgt = Image.new("L", (S, S), 40)
    rgh = Image.new("L", (S, S), 232)
    d = ImageDraw.Draw(col)
    dh = ImageDraw.Draw(hgt)
    dr = ImageDraw.Draw(rgh)
    # 缝里的土和青苔
    for _ in range(9000):
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        r = rng.uniform(1, 3.4)
        c = rng.choice([(104, 92, 70), (76, 66, 52), (82, 106, 46), (100, 124, 50), (128, 112, 88)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    rows = 16                       # 2 m / 16 = 12.5 cm 一行
    rh = S / rows
    tones = [(178, 168, 152), (162, 154, 142), (190, 176, 154), (148, 142, 134), (170, 154, 132), (158, 160, 154),
             (184, 172, 160)]
    for j in range(rows):
        x = rng.uniform(0, 60)
        start = x
        while x < start + S:
            w = rng.uniform(80, 128)
            if start + S - x - w < 60:
                w = start + S - x
            gap = rng.uniform(5, 9)
            y0 = j * rh + gap / 2 + rng.uniform(-1.5, 1.5)
            y1 = (j + 1) * rh - gap / 2 + rng.uniform(-1.5, 1.5)
            x0, x1 = x + gap / 2, x + w - gap / 2
            base = _c(rng.choice(tones), rng.uniform(0.9, 1.08))
            for off in (-S, 0, S):
                box = [x0 + off, y0, x1 + off, y1]
                if box[2] < 0 or box[0] > S:
                    continue
                d.rounded_rectangle(box, radius=15, fill=base)
                dh.rounded_rectangle(box, radius=15, fill=150)
                dh.rounded_rectangle([box[0] + 6, box[1] + 6, box[2] - 6, box[3] - 6], radius=11, fill=205)
                dr.rounded_rectangle(box, radius=15, fill=rng.randint(172, 206))
            x += w
    # 石面颗粒和斑点
    noise = Image.effect_noise((S, S), 34).convert("L")
    col = ImageChops.multiply(col, Image.merge("RGB", [noise.point(lambda v: min(255, int(150 + v * 0.83)))] * 3))
    spots = Image.effect_noise((S // 16, S // 16), 60).resize((S, S), Image.BICUBIC)
    col = ImageChops.multiply(col, Image.merge("RGB", [spots.point(lambda v: min(255, int(182 + v * 0.55)))] * 3))
    col.save(os.path.join(OUT, "SITE_B_石块_色.png"))
    hb = hgt.filter(ImageFilter.GaussianBlur(3.0))
    fine = Image.effect_noise((S, S), 22)
    hb = ImageChops.add(hb, fine.point(lambda v: int((v - 128) * 0.16) + 0), 1.0, 0)
    height_to_normal(hb, 5.0).save(os.path.join(OUT, "SITE_B_石块_法.png"))
    rgh.filter(ImageFilter.GaussianBlur(1.0)).save(os.path.join(OUT, "SITE_B_石块_糙.png"))


# ------------------------------------------------------------------ 轮胎印、磨损车位线（带透明）
def tire_mark():
    W, H = 128, 1024
    rng = random.Random(3)
    a = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(a)
    for x in (20, 36, 52, 68, 84, 100):
        for y in range(0, H, 3):
            t = y / H
            fade = math.sin(math.pi * t) ** 0.6
            d.line([(x, y), (x, y + 3)], fill=int(150 * fade * rng.uniform(0.55, 1.0)), width=rng.randint(8, 11))
    a = a.filter(ImageFilter.GaussianBlur(2.2))
    n = Image.effect_noise((W, H), 70).point(lambda v: min(255, max(0, int((v - 60) * 1.7))))
    a = ImageChops.multiply(a, n)
    im = Image.new("RGBA", (W, H), (36, 32, 28, 0))
    im.putalpha(a)
    im.save(os.path.join(OUT, "SITE_B_轮胎印.png"))


def line_paint():
    W, H = 64, 1024
    rng = random.Random(5)
    a = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(a)
    d.rectangle([8, 6, W - 8, H - 6], fill=246)
    for _ in range(900):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.uniform(1.5, 7) * (2.2 if (y < 130 or y > H - 190) else 1.0)
        d.ellipse([x - r, y - r, x + r, y + r * rng.uniform(1, 2.6)], fill=rng.choice([0, 0, 40, 110]))
    a = a.filter(ImageFilter.GaussianBlur(0.8))
    im = Image.new("RGBA", (W, H), (236, 233, 220, 0))
    im.putalpha(a)
    im.save(os.path.join(OUT, "SITE_B_车位线.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    tree_atlas()
    veg_atlas()
    plate()
    signs()
    cobble()
    tire_mark()
    line_paint()
    for f in sorted(os.listdir(OUT)):
        print(f, os.path.getsize(os.path.join(OUT, f)) // 1024, "KB")

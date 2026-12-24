# -*- coding: utf-8 -*-
"""F2L v5 贴图：地毯、琴谱、画布上的画、走廊和家庭画廊的画、积木说明书、木纹。全部自己画（PIL）。
用法（普通 python + PIL）：python F2L_v5_贴图.py
产物：out/F2L_tex/v5/画册_2048.png、画册_1024.png、画册_512.png、画册.json（每张图在图集里的像素框）"""
import json
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "blender", "out", "F2L_tex", "v5")
os.makedirs(OUT, exist_ok=True)
R = random.Random(55)


def grain(im, amp=14, seed=1):
    """细颗粒：布面 / 画布 / 纸的纹。"""
    n = Image.effect_noise(im.size, amp).convert("L")
    base = Image.merge("RGB", (n, n, n))
    return ImageChops.add(im, base, 1.0, -128)


def persian(w, h, field, border, accent, light, seed=3):
    """波斯式地毯：外流苏边、三道回纹边框、中心团花、四角花、满地小花。"""
    r = random.Random(seed)
    s = 2
    W, H = w * s, h * s
    im = Image.new("RGB", (W, H), light)
    d = ImageDraw.Draw(im)
    u = min(W, H) / 100.0

    def rect(m, col):
        d.rectangle((m * u, m * u, W - m * u, H - m * u), fill=col)

    rect(2.5, border)
    rect(4.0, light)
    rect(5.0, accent)
    rect(11.5, light)
    rect(12.5, border)
    rect(14.0, field)

    def flower(cx, cy, rad, c1, c2, n=8):
        for i in range(n):
            a = 2 * math.pi * i / n
            x, y = cx + rad * 0.62 * math.cos(a), cy + rad * 0.62 * math.sin(a)
            d.ellipse((x - rad * 0.38, y - rad * 0.38, x + rad * 0.38, y + rad * 0.38), fill=c1)
        d.ellipse((cx - rad * 0.4, cy - rad * 0.4, cx + rad * 0.4, cy + rad * 0.4), fill=c2)
        d.ellipse((cx - rad * 0.15, cy - rad * 0.15, cx + rad * 0.15, cy + rad * 0.15), fill=light)

    # 边框上的花和藤
    m = 8.2 * u
    for k in range(int((W - 2 * m) / (7 * u)) + 1):
        x = m + k * (W - 2 * m) / max(1, int((W - 2 * m) / (7 * u)))
        for y in (m, H - m):
            flower(x, y, 2.6 * u, light if k % 2 else border, field)
    for k in range(1, int((H - 2 * m) / (7 * u))):
        y = m + k * (H - 2 * m) / int((H - 2 * m) / (7 * u))
        for x in (m, W - m):
            flower(x, y, 2.6 * u, light if k % 2 else border, field)
    # 满地小花
    for iy in range(int((H - 30 * u) / (6 * u))):
        for ix in range(int((W - 30 * u) / (6 * u))):
            x = 17 * u + ix * 6 * u + (3 * u if iy % 2 else 0)
            y = 17 * u + iy * 6 * u
            if x > W - 17 * u or y > H - 17 * u:
                continue
            c = (accent, border, light)[(ix + iy * 2) % 3]
            flower(x, y, 1.1 * u, c, border if c != border else accent, 5)
    # 中心团花
    cx, cy = W / 2, H / 2
    for rr, col, n in ((27, border, 16), (23, light, 16), (20, accent, 12), (14, field, 12), (11, light, 8),
                       (7, border, 8)):
        pts = []
        for i in range(n * 6):
            a = 2 * math.pi * i / (n * 6)
            k = 1 + 0.12 * abs(math.sin(a * n / 2))
            pts.append((cx + rr * u * k * 1.35 * math.cos(a), cy + rr * u * k * math.sin(a)))
        d.polygon(pts, fill=col)
    flower(cx, cy, 6 * u, accent, light, 10)
    for sx in (-1, 1):
        flower(cx + sx * 45 * u, cy, 4.5 * u, border, light, 8)
        for sy in (-1, 1):
            px, py = cx + sx * (W / 2 - 22 * u), cy + sy * (H / 2 - 22 * u)
            flower(px, py, 7 * u, accent, border, 10)
    im = im.resize((w, h), Image.LANCZOS)
    im = grain(im.filter(ImageFilter.GaussianBlur(0.6)), 30, seed)
    return im


def sheet_music(w, h, seed=8):
    """两页摊开的琴谱：谱表、谱号、符头符干、小节线、书脊阴影。"""
    r = random.Random(seed)
    s = 2
    W, H = w * s, h * s
    im = Image.new("RGB", (W, H), (249, 244, 231))
    d = ImageDraw.Draw(im)
    ink = (28, 24, 22)
    for page in (0, 1):
        x0 = 24 * s + page * W / 2
        x1 = x0 + W / 2 - 48 * s
        # 标题（用短横代替字）
        d.rectangle((x0 + (x1 - x0) * 0.32, 20 * s, x0 + (x1 - x0) * 0.68, 26 * s), fill=ink)
        d.rectangle((x0 + (x1 - x0) * 0.4, 32 * s, x0 + (x1 - x0) * 0.6, 35 * s), fill=(90, 80, 70))
        for sys_ in range(4):
            for staff in (0, 1):
                gap = (h - 70) / 4
                y = int((50 + sys_ * gap + staff * min(50, gap * 0.42)) * s)
                if y + 24 * s > H:
                    continue
                for k in range(5):
                    d.line((x0, y + k * 5 * s, x1, y + k * 5 * s), fill=ink, width=s)
                # 谱号
                if staff == 0:
                    pts = [(x0 + 7 * s + math.cos(t / 3.0) * (6 - t * 0.2) * s, y + 14 * s + math.sin(t / 3.0) * (7 - t * 0.22) * s)
                           for t in range(26)]
                    d.line(pts, fill=ink, width=s + 1)
                    d.line((x0 + 9 * s, y - 6 * s, x0 + 7 * s, y + 27 * s), fill=ink, width=s + 1)
                else:
                    d.arc((x0 + 2 * s, y + 1 * s, x0 + 14 * s, y + 17 * s), 200, 80, fill=ink, width=2 * s)
                    d.ellipse((x0 + 3 * s, y + 4 * s, x0 + 7 * s, y + 8 * s), fill=ink)
                x = x0 + 26 * s
                n = 0
                while x < x1 - 14 * s:
                    step = r.randint(-2, 10)
                    ny = y + 20 * s - step * 2.5 * s
                    hollow = r.random() < 0.15
                    box = (x - 3.6 * s, ny - 2.6 * s, x + 3.6 * s, ny + 2.6 * s)
                    if hollow:
                        d.ellipse(box, outline=ink, width=s + 1)
                    else:
                        d.ellipse(box, fill=ink)
                    up = step < 4
                    sx = x + 3.3 * s if up else x - 3.3 * s
                    d.line((sx, ny, sx, ny + (-17 * s if up else 17 * s)), fill=ink, width=s)
                    if not hollow and r.random() < 0.35 and x + 16 * s < x1 - 14 * s:
                        step2 = step + r.randint(-2, 2)
                        x2 = x + 13 * s
                        ny2 = y + 20 * s - step2 * 2.5 * s
                        d.ellipse((x2 - 3.6 * s, ny2 - 2.6 * s, x2 + 3.6 * s, ny2 + 2.6 * s), fill=ink)
                        sx2 = x2 + 3.3 * s if up else x2 - 3.3 * s
                        d.line((sx2, ny2, sx2, ny2 + (-17 * s if up else 17 * s)), fill=ink, width=s)
                        d.line((sx, ny + (-17 * s if up else 17 * s), sx2, ny2 + (-17 * s if up else 17 * s)), fill=ink,
                               width=3 * s)
                        x = x2
                    x += r.choice((14, 17, 21)) * s
                    n += 1
                    if n % 4 == 0 and x < x1 - 12 * s:
                        d.line((x - 7 * s, y, x - 7 * s, y + 20 * s), fill=ink, width=s)
                        x += 5 * s
                d.line((x1, y, x1, y + 20 * s), fill=ink, width=s + 1)
    # 铅笔圈和指法
    for _ in range(3):
        cx, cy = r.uniform(W * 0.1, W * 0.9), r.uniform(H * 0.2, H * 0.85)
        d.ellipse((cx - 16 * s, cy - 8 * s, cx + 16 * s, cy + 8 * s), outline=(150, 60, 60), width=s)
    # 书脊阴影
    sh = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sh)
    for k in range(40):
        sd.line((W / 2 - k * s, 0, W / 2 - k * s, H), fill=int(80 * (1 - k / 40)), width=s)
        sd.line((W / 2 + k * s, 0, W / 2 + k * s, H), fill=int(80 * (1 - k / 40)), width=s)
    im = Image.composite(Image.new("RGB", (W, H), (120, 100, 70)), im, sh)
    return grain(im.resize((w, h), Image.LANCZOS), 10, seed)


def dab(d, r, x, y, col, ln, wd, ang):
    j = lambda c: max(0, min(255, c + r.randint(-20, 20)))
    c = (j(col[0]), j(col[1]), j(col[2]))
    dx, dy = math.cos(ang) * ln / 2, math.sin(ang) * ln / 2
    d.line((x - dx, y - dy, x + dx, y + dy), fill=c, width=wd)
    d.ellipse((x - dx - wd / 2, y - dy - wd / 2, x - dx + wd / 2, y - dy + wd / 2), fill=c)
    d.ellipse((x + dx - wd / 2, y + dy - wd / 2, x + dx + wd / 2, y + dy + wd / 2), fill=c)


def brush_fill(d, r, inside, box, col, n, ln=26, wd=9, ang=0.3, jit=0.5):
    """按笔触铺色：inside(x,y) 为真的地方才下笔。"""
    x0, y0, x1, y1 = box
    k = 0
    tries = 0
    while k < n and tries < n * 6:
        tries += 1
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        if not inside(x, y):
            continue
        dab(d, r, x, y, col, ln * r.uniform(0.6, 1.3), int(wd * r.uniform(0.7, 1.3)), ang + r.uniform(-jit, jit))
        k += 1


def poly_in(poly):
    def f(x, y):
        c = False
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
                c = not c
        return c
    return f


def painting(kind, w, h, seed, unfinished=False):
    """厚涂风景/静物画（画架上、走廊、画廊用）。unfinished：右边一部分还是铅笔稿。"""
    r = random.Random(seed)
    im = Image.new("RGB", (w, h), (238, 232, 218))
    d = ImageDraw.Draw(im)
    u = w / 100.0
    full = lambda x, y: True
    sky = {"城堡": ((110, 170, 225), (245, 205, 170)), "羊驼": ((120, 190, 235), (215, 235, 245)),
           "过山车": ((80, 150, 225), (175, 215, 245)), "花": ((60, 90, 95), (100, 125, 110)),
           "日落": ((95, 80, 160), (250, 150, 80)), "海": ((130, 185, 230), (230, 230, 215)),
           "山": ((140, 180, 215), (240, 225, 200)), "喷泉": ((120, 180, 230), (225, 235, 240))}[kind]
    for k in range(14):
        t = k / 13
        col = tuple(int(sky[0][i] * (1 - t) + sky[1][i] * t) for i in range(3))
        brush_fill(d, r, full, (0, h * t * 0.66 - 8, w, h * t * 0.66 + h * 0.07), col, 90, 9 * u, int(3.2 * u), 0.05, 0.25)
    if kind != "花":
        for _ in range(3):
            cx, cy = r.uniform(10, 90) * u, r.uniform(0.08, 0.28) * h
            brush_fill(d, r, lambda x, y: ((x - cx) / (13 * u)) ** 2 + ((y - cy) / (4 * u)) ** 2 < 1,
                       (cx - 13 * u, cy - 4 * u, cx + 13 * u, cy + 4 * u), (250, 248, 242), 60, 5 * u, int(3 * u), 0, 0.6)

    def shape(poly, col, n=260, ln=6, wd=2.2, ang=1.5):
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        d.polygon(poly, fill=col)
        brush_fill(d, r, poly_in(poly), (min(xs), min(ys), max(xs), max(ys)), col, n, ln * u, max(2, int(wd * u)), ang)

    def ell(cx, cy, rx, ry, col, n=120, ang=0.8):
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col)
        brush_fill(d, r, lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1, (cx - rx, cy - ry, cx + rx, cy + ry),
                   col, n, 4 * u, max(2, int(1.8 * u)), ang, 1.2)

    gy = h * 0.66
    if kind != "花":
        shape([(0, gy), (w * 0.3, gy - 7 * u), (w * 0.62, gy + 2 * u), (w, gy - 5 * u), (w, h), (0, h)], (105, 160, 70),
              600, 5, 1.6, 1.4)
        for _ in range(160):
            x, y = r.uniform(0, w), r.uniform(gy + 6 * u, h)
            dab(d, r, x, y, r.choice(((235, 90, 110), (250, 215, 70), (245, 245, 240), (190, 110, 210))), 1.2 * u,
                max(2, int(1.3 * u)), 1.0)
    if kind == "城堡":
        for (bx, bw, bh) in ((22, 14, 30), (38, 26, 24), (66, 14, 38)):
            x0, x1 = bx * u, (bx + bw) * u
            top = gy - bh * u
            shape([(x0, top), (x1, top), (x1, gy + 3 * u), (x0, gy + 3 * u)], (232, 218, 196), 220, 5, 2, 1.57)
            shape([(x0 - 2 * u, top), ((x0 + x1) / 2, top - (bw * 0.95) * u), (x1 + 2 * u, top)], (190, 70, 95), 130, 5, 2, 1.1)
            d.line(((x0 + x1) / 2, top - bw * 0.95 * u, (x0 + x1) / 2, top - (bw * 0.95 + 8) * u), fill=(80, 60, 50),
                   width=max(2, int(0.6 * u)))
            shape([((x0 + x1) / 2, top - (bw * 0.95 + 8) * u), ((x0 + x1) / 2 + 6 * u, top - (bw * 0.95 + 6) * u),
                   ((x0 + x1) / 2, top - (bw * 0.95 + 4) * u)], (250, 180, 40), 20, 2, 1, 0)
            for wy in range(2):
                for wx in range(max(1, bw // 9)):
                    cx = x0 + (wx + 0.5) * (x1 - x0) / max(1, bw // 9)
                    cy = top + (6 + wy * 10) * u
                    ell(cx, cy, 2 * u, 3 * u, (70, 90, 140), 14)
        ell(51 * u, gy - 2 * u, 5 * u, 8 * u, (120, 75, 45), 60)
        shape([(46 * u, gy + 2 * u), (56 * u, gy + 2 * u), (72 * u, h), (38 * u, h)], (215, 195, 155), 200, 5, 2, 0.1)
    elif kind == "羊驼":
        for (cx, s_, col) in ((42, 1.0, (248, 240, 224)), (74, 0.62, (196, 140, 90))):
            cy = gy + 2 * u
            k = s_ * u
            for lx in (-13, -7, 7, 13):
                shape([(cx * u + lx * k, cy), (cx * u + (lx + 4) * k, cy), (cx * u + (lx + 4) * k, cy + 17 * k),
                       (cx * u + lx * k, cy + 17 * k)], tuple(int(c * 0.85) for c in col), 30, 3, 1.4, 1.57)
            ell(cx * u, cy, 18 * k, 10 * k, col, 240)
            shape([(cx * u + 9 * k, cy - 2 * k), (cx * u + 17 * k, cy - 2 * k), (cx * u + 19 * k, cy - 27 * k),
                   (cx * u + 11 * k, cy - 27 * k)], col, 90, 4, 2, 1.5)
            ell(cx * u + 17 * k, cy - 29 * k, 8 * k, 6 * k, col, 80)
            for ex in (12, 18):
                shape([(cx * u + ex * k, cy - 33 * k), (cx * u + (ex + 1.5) * k, cy - 42 * k),
                       (cx * u + (ex + 4) * k, cy - 33 * k)], col, 16, 3, 1, 1.5)
            d.ellipse((cx * u + 18 * k, cy - 31 * k, cx * u + 20.4 * k, cy - 28.6 * k), fill=(35, 25, 20))
            d.line((cx * u + 22 * k, cy - 27 * k, cx * u + 24 * k, cy - 26 * k), fill=(120, 70, 60), width=max(2, int(k)))
    elif kind == "过山车":
        pts = []
        for i in range(81):
            t = i / 80
            x = w * (0.04 + 0.92 * t)
            y = gy - (26 * math.sin(t * math.pi * 2.2) ** 2 + 4) * u * (1 - 0.35 * t) - 5 * u
            pts.append((x, y))
        for i in range(0, 81, 4):
            d.line((pts[i][0], pts[i][1], pts[i][0], gy + 6 * u), fill=(235, 235, 240), width=max(2, int(0.9 * u)))
        d.line(pts, fill=(205, 40, 45), width=max(4, int(2.4 * u)), joint="curve")
        for j, i in enumerate((20, 27, 34, 41)):
            x, y = pts[i]
            col = ((60, 170, 80), (250, 200, 40), (240, 120, 40), (90, 110, 220))[j]
            ell(x, y - 4.5 * u, 4.2 * u, 3.6 * u, col, 40)
            ell(x, y - 9.5 * u, 2.2 * u, 2.2 * u, (235, 190, 150), 16)
            for wx in (-2, 2):
                d.ellipse((x + wx * u - u, y - 2 * u, x + wx * u + u, y), fill=(40, 40, 45))
    elif kind == "花":
        shape([(0, h * 0.78), (w, h * 0.76), (w, h), (0, h)], (120, 80, 55), 250, 7, 2.5, 0.0)
        shape([(36 * u, h * 0.56), (64 * u, h * 0.56), (59 * u, h * 0.86), (41 * u, h * 0.86)], (70, 110, 180), 200, 5, 2, 1.57)
        for _ in range(70):
            x, y = r.gauss(50, 15) * u, r.gauss(0.36, 0.11) * h
            dab(d, r, x, y + 6 * u, (80, 135, 70), 8 * u, max(2, int(2.2 * u)), r.uniform(0, 3.14))
        for _ in range(26):
            x, y = r.gauss(50, 14) * u, r.gauss(0.34, 0.1) * h
            col = r.choice(((240, 90, 110), (255, 200, 80), (250, 245, 235), (230, 130, 190), (240, 140, 60)))
            for i in range(7):
                a = i * 0.9
                dab(d, r, x + 2.6 * u * math.cos(a), y + 2.6 * u * math.sin(a), col, 3 * u, max(2, int(2.4 * u)), a)
            ell(x, y, 1.4 * u, 1.4 * u, (245, 190, 40), 10)
    elif kind in ("日落", "海"):
        ell(70 * u, h * 0.5, 9 * u, 9 * u, (255, 214, 110), 80)
        sea = (60, 105, 165) if kind == "海" else (85, 70, 135)
        shape([(0, h * 0.58), (w, h * 0.58), (w, h * 0.82), (0, h * 0.82)], sea, 500, 6, 1.4, 0.0)
        for _ in range(60):
            dab(d, r, r.uniform(60, 80) * u, r.uniform(0.59, 0.8) * h, (255, 190, 100), 4 * u, max(2, int(u)), 0)
        shape([(0, h * 0.8), (w, h * 0.84), (w, h), (0, h)], (225, 195, 135), 300, 5, 2, 0.1)
        shape([(30 * u, h * 0.64), (44 * u, h * 0.64), (40 * u, h * 0.69), (34 * u, h * 0.69)], (190, 70, 60), 30, 3, 1.5, 0)
        shape([(37 * u, h * 0.42), (37 * u, h * 0.63), (48 * u, h * 0.62)], (250, 246, 236), 50, 4, 1.5, 1.4)
    elif kind == "山":
        shape([(0, gy), (28 * u, h * 0.24), (52 * u, gy)], (120, 135, 160), 260, 6, 2, 1.1)
        shape([(30 * u, gy), (68 * u, h * 0.18), (w, gy)], (105, 115, 145), 320, 6, 2, 2.0)
        shape([(59 * u, h * 0.3), (68 * u, h * 0.18), (78 * u, h * 0.31), (70 * u, h * 0.28)], (245, 246, 250), 60, 4, 1.6, 1.2)
        for x in range(6, 96, 11):
            yy = gy + r.uniform(-2, 8) * u
            shape([(x * u - 4 * u, yy), (x * u, yy - 14 * u), (x * u + 4 * u, yy)], (45, 100, 65), 40, 3, 1.4, 1.57)
    elif kind == "喷泉":
        for (ry, rx, col) in ((gy + 10 * u, 34, (222, 214, 200)), (gy - 4 * u, 22, (230, 224, 212)), (gy - 17 * u, 12, (238, 234, 224))):
            ell(50 * u, ry, rx * u, 4.5 * u, col, 150, 0.0)
            ell(50 * u, ry - 1.5 * u, rx * u * 0.85, 2.6 * u, (110, 180, 225), 80, 0.0)
            shape([(47 * u, ry - 12 * u), (53 * u, ry - 12 * u), (52 * u, ry - 2 * u), (48 * u, ry - 2 * u)], col, 40, 3, 1.4, 1.57)
        for sx in (-1, 0, 1):
            pts = [(50 * u + sx * 18 * u * t, gy - 30 * u - (10 * t - 30 * t * t) * u) for t in [i / 20 for i in range(21)]]
            d.line(pts, fill=(235, 248, 255), width=max(2, int(1.2 * u)), joint="curve")
    im = im.filter(ImageFilter.SMOOTH)
    if unfinished:
        sk = Image.new("RGB", (w, h), (244, 240, 230))
        sd = ImageDraw.Draw(sk)
        e = im.convert("L").filter(ImageFilter.FIND_EDGES).point(lambda p: 255 if p > 46 else 0)
        sk.paste(Image.new("RGB", (w, h), (130, 128, 125)), (0, 0), e)
        m = Image.new("L", (w, h), 0)
        md = ImageDraw.Draw(m)
        md.polygon([(w * 0.66, 0), (w, 0), (w, h), (w * 0.52, h)], fill=255)
        for _ in range(90):
            t = r.random()
            x, y = w * (0.66 - 0.14 * t), h * t
            md.line((x - r.uniform(2, 9) * u, y, x + r.uniform(0, 3) * u, y + r.uniform(-2, 2) * u), fill=255, width=int(2.4 * u))
        im = Image.composite(sk, im, m)
    return grain(im, 22, seed)


def booklet(w, h):
    """积木拼搭说明书摊开页。"""
    r = random.Random(4)
    im = Image.new("RGB", (w, h), (250, 250, 246))
    d = ImageDraw.Draw(im)
    for k in range(4):
        x0, y0 = 14 + (k % 2) * w / 2, 14 + (k // 2) * h / 2
        d.rectangle((x0, y0, x0 + w / 2 - 28, y0 + h / 2 - 28), outline=(60, 110, 190), width=3)
        d.ellipse((x0 + 8, y0 + 8, x0 + 30, y0 + 30), fill=(250, 205, 40))
        for j in range(3 + k * 2):
            bx, by = x0 + 40 + (j % 4) * 28, y0 + h / 2 - 60 - (j // 4) * 22
            col = r.choice(((210, 50, 45), (50, 100, 200), (245, 200, 40), (190, 190, 195)))
            d.rectangle((bx, by, bx + 26, by + 20), fill=col, outline=(40, 40, 40))
            for s in range(2):
                d.ellipse((bx + 4 + s * 12, by - 5, bx + 12 + s * 12, by + 1), fill=col, outline=(40, 40, 40))
    d.line((w / 2, 0, w / 2, h), fill=(180, 180, 175), width=3)
    return im


def wood(w, h, base=(176, 96, 40), seed=9):
    """提琴的琥珀色漆面：竖纹 + 虎皮纹 + 边缘压深。"""
    r = random.Random(seed)
    im = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(im)
    x = 0
    while x < w:
        k = r.uniform(0.72, 1.16)
        wd = r.randint(1, 4)
        d.line([(x + math.sin(y / 60.0) * 3, y) for y in range(0, h + 20, 20)],
               fill=tuple(min(255, int(c * k)) for c in base), width=wd)
        x += wd
    fl = Image.new("L", (w, h), 128)
    fd = ImageDraw.Draw(fl)
    y = 0
    while y < h:
        fd.line([(0, y), (w / 2, y + r.randint(-8, 8)), (w, y)], fill=r.randint(100, 170), width=r.randint(5, 11))
        y += r.randint(12, 22)
    fl = fl.filter(ImageFilter.GaussianBlur(3))
    im = ImageChops.add(im, Image.merge("RGB", (fl, fl, fl)), 1.0, -128)
    vg = Image.new("L", (w, h), 0)
    vd = ImageDraw.Draw(vg)
    vd.ellipse((w * 0.08, h * 0.06, w * 0.92, h * 0.94), fill=255)
    vg = vg.filter(ImageFilter.GaussianBlur(w * 0.12))
    return Image.composite(im, Image.new("RGB", (w, h), tuple(int(c * 0.45) for c in base)), vg)


S = 2048
atlas = Image.new("RGB", (S, S), (120, 110, 100))
rects = {}


def put(nm, im, x, y):
    atlas.paste(im, (x, y))
    rects[nm] = [x, y, im.width, im.height]


def painting(kind, w, h, seed, unfinished=False):
    """小朋友的蜡笔、水粉画：纸白底，一道道看得见的笔触，边上没涂满，歪歪的深色轮廓线。"""
    import math
    import numpy as np
    r = random.Random(seed)
    W, H = w * 3, h * 3
    u = W / 100.0
    im = Image.new("RGB", (W, H), (247, 243, 232))
    g = np.random.default_rng(seed).standard_normal((H // 4 + 1, W // 4 + 1))
    g = np.clip(0.93 + 0.30 * g, 0.15, 1.0)
    grain_ = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255.0
    cut = W * 0.66 if unfinished else W * 2

    def wob(pts, amp=0.9):
        out = []
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            for k in range(5):
                f = k / 5
                out.append((a[0] + (b[0] - a[0]) * f + r.uniform(-amp, amp) * u, a[1] + (b[1] - a[1]) * f + r.uniform(-amp, amp) * u))
        return out

    def ellp(cx, cy, rx, ry, n=14):
        return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def rect(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def fill(poly, col, ang=0.7, gap=2.0, wd=2.6, edge=True, ink=(78, 56, 50)):
        poly = [(x * u, y * u) for x, y in poly]
        wp = wob(poly)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).polygon(wp, fill=255)
        lay = Image.new("RGB", (W, H), col)
        al = Image.new("L", (W, H), 0)
        dl, da = ImageDraw.Draw(lay), ImageDraw.Draw(al)
        xs, ys = [p[0] for p in wp], [p[1] for p in wp]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        R = math.hypot(max(xs) - min(xs), max(ys) - min(ys)) / 2 + 2 * u
        ca, sa = math.cos(ang), math.sin(ang)
        off = -R
        while off < R:
            a, b = -R + r.uniform(-2, 2) * u, R + r.uniform(-2, 2) * u
            pts = [(cx + ca * (a + (b - a) * k / 10) - sa * (off + r.uniform(-0.4, 0.4) * u),
                    cy + sa * (a + (b - a) * k / 10) + ca * (off + r.uniform(-0.4, 0.4) * u)) for k in range(11)]
            sh = r.uniform(0.84, 1.14)
            c = tuple(max(0, min(255, int(v * sh))) for v in col)
            dl.line(pts, fill=c, width=max(2, int(wd * u)), joint="curve")
            da.line(pts, fill=int(r.uniform(190, 255)), width=max(2, int(wd * u * r.uniform(0.75, 1.0))), joint="curve")
            off += gap * u
        a_ = np.minimum(np.asarray(al, np.float32), np.asarray(mask, np.float32)) * grain_
        a_[:, int(min(cut, W)):] = 0
        im.paste(lay, (0, 0), Image.fromarray(a_.astype(np.uint8)))
        if edge:
            line(wp + [wp[0]], ink, 0.75, raw_=True)

    def line(pts, col=(78, 56, 50), wd=0.8, raw_=False):
        d = ImageDraw.Draw(im)
        if not raw_:
            p2 = []
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                for k in range(6):
                    f = k / 6
                    p2.append(((a[0] + (b[0] - a[0]) * f + r.uniform(-0.4, 0.4)) * u, (a[1] + (b[1] - a[1]) * f + r.uniform(-0.4, 0.4)) * u))
            p2.append((pts[-1][0] * u, pts[-1][1] * u))
            pts = p2
        for i in range(len(pts) - 1):
            pencil = (pts[i][0] + pts[i + 1][0]) / 2 > cut
            d.line([pts[i], pts[i + 1]], fill=(150, 148, 146) if pencil else col, width=max(1, int((0.3 if pencil else wd) * u)))

    V = 100.0 * H / W
    gy = V * 0.68
    sky = {"日落": (242, 140, 66), "花": (250, 214, 120)}.get(kind, (98, 178, 232))
    fill(rect(3, 3, 97, gy - 2), sky, 0.08, 2.7, 2.7, edge=False)
    if kind == "日落":
        fill(rect(3, 3, 97, gy * 0.38), (176, 96, 170), 0.05, 3.0, 2.8, edge=False)
    if kind != "花":
        fill(rect(3, gy - 2, 97, V - 3), (60, 130, 214) if kind in ("海", "日落") else (104, 176, 66),
             0.12 if kind in ("海", "日落") else 1.45, 2.1, 2.4, edge=False)
        sx = 15 if kind != "日落" else 50
        sy = 13 if kind != "日落" else gy - 4
        fill(ellp(sx, sy, 8, 8), (253, 204, 40), 0.9, 1.6, 2.2, ink=(230, 130, 30))
        for k in range(9):
            a = k * 0.7
            line([(sx + 10 * math.cos(a), sy + 10 * math.sin(a)), (sx + 15 * math.cos(a), sy + 15 * math.sin(a))], (236, 150, 30), 1.2)
        for cx, cy in ((48, 12), (80, 19)):
            for dx, dy, rr in ((-5, 1, 4.5), (0, -1.5, 5.5), (6, 1, 4.5)):
                fill(ellp(cx + dx, cy + dy, rr, rr * 0.75), (250, 250, 248), 0.4, 1.5, 2.0, ink=(120, 150, 200))
    if kind == "城堡":
        for bx, bw, bh in ((20, 15, 28), (37, 28, 22), (68, 15, 36)):
            fill(rect(bx, gy - bh, bx + bw, gy + 4), (232, 208, 176), 1.57, 1.9, 2.3)
            fill([(bx - 2, gy - bh), (bx + bw / 2, gy - bh - bw * 0.8), (bx + bw + 2, gy - bh)], (222, 62, 70), 1.0, 1.6, 2.2)
            tip = gy - bh - bw * 0.8
            line([(bx + bw / 2, tip), (bx + bw / 2, tip - 7)], wd=0.7)
            fill([(bx + bw / 2, tip - 7), (bx + bw / 2 + 7, tip - 5), (bx + bw / 2, tip - 3)], (150, 80, 200), 0.3, 1.0, 1.4)
            for k in range(max(1, bw // 10)):
                x = bx + (k + 0.5) * bw / max(1, bw // 10)
                fill(rect(x - 2.2, gy - bh + 6, x + 2.2, gy - bh + 12), (64, 96, 188), 0.8, 1.0, 1.4)
        fill([(46, gy + 4), (46, gy - 5), (51, gy - 9), (56, gy - 5), (56, gy + 4)], (150, 92, 48), 1.57, 1.4, 1.8)
        fill([(46, gy + 4), (56, gy + 4), (68, V - 3), (38, V - 3)], (222, 190, 132), 0.2, 1.8, 2.2, edge=False)
    elif kind == "羊驼":
        for cx, s, col in ((36, 1.0, (248, 232, 204)), (74, 0.68, (196, 132, 76))):
            base = gy + 14 * s
            for lx in (-11, -5, 5, 11):
                fill(rect(cx + lx * s, base - 16 * s, cx + (lx + 4) * s, base), col, 1.5, 1.4, 1.8)
            fill(ellp(cx, base - 19 * s, 17 * s, 10 * s), col, 0.9, 1.5, 2.2)
            fill(rect(cx + 7 * s, base - 43 * s, cx + 16 * s, base - 20 * s), col, 1.5, 1.4, 2.0)
            fill(ellp(cx + 14 * s, base - 45 * s, 9 * s, 6.5 * s), col, 0.4, 1.4, 2.0)
            for ex in (9, 16):
                fill([(cx + ex * s, base - 50 * s), (cx + (ex + 2) * s, base - 59 * s), (cx + (ex + 5) * s, base - 50 * s)], col, 1.2, 1.2, 1.6)
            line([(cx + 15 * s, base - 46 * s), (cx + 16 * s, base - 46 * s)], (30, 22, 20), 2.2 * s)
            line([(cx + 19 * s, base - 43 * s), (cx + 22 * s, base - 42 * s)], wd=0.7)
            fill(rect(cx - 9 * s, base - 28 * s, cx + 6 * s, base - 16 * s), (228, 60, 80), 0.6, 1.3, 1.6)
    elif kind == "过山车":
        track = [(4, gy - 6), (14, gy - 34), (24, gy - 40), (34, gy - 14), (44, gy - 6)]
        loop = [(58 + 14 * math.sin(a), gy - 20 + 14 * math.cos(a)) for a in [i * math.pi / 9 for i in range(19)]]
        path = track + [(58, gy - 6)] + loop + [(70, gy - 8), (82, gy - 30), (96, gy - 12)]
        for x, y in ((14, gy - 34), (24, gy - 40), (34, gy - 14), (58, gy - 34), (82, gy - 30)):
            line([(x, y), (x, gy + 6)], (150, 96, 50), 1.4)
        line(path, (214, 44, 44), 2.4)
        line([(x, y - 3) for x, y in path], (214, 44, 44), 1.0)
        for x, y, col in ((15, gy - 39, (250, 190, 40)), (25, gy - 44, (60, 90, 200)), (80, gy - 33, (60, 160, 80))):
            fill(rect(x - 4.5, y - 5, x + 4.5, y + 1), col, 0.7, 1.1, 1.5)
            fill(ellp(x, y - 8, 2.4, 2.8), (246, 206, 170), 0.7, 1.0, 1.3)
    elif kind == "花":
        fill(rect(3, V * 0.74, 97, V - 3), (178, 116, 68), 0.1, 2.2, 2.6, edge=False)
        for x, y in ((32, 22), (50, 14), (68, 23), (40, 34), (62, 36)):
            line([(50, V * 0.66), (x, y)], (60, 140, 60), 1.6)
        for i, (x, y) in enumerate(((32, 22), (50, 14), (68, 23), (40, 34), (62, 36))):
            col = ((232, 66, 72), (250, 140, 40), (206, 70, 170), (250, 250, 244), (240, 80, 110))[i]
            for k in range(6):
                a = k * math.pi / 3 + i
                fill(ellp(x + 5.5 * math.cos(a), y + 5.5 * math.sin(a), 4.4, 4.4), col, a, 1.3, 1.7)
            fill(ellp(x, y, 3.6, 3.6), (252, 200, 40), 0.5, 1.0, 1.4)
        fill([(38, V * 0.6), (62, V * 0.6), (58, V * 0.9), (42, V * 0.9)], (54, 108, 190), 1.3, 1.6, 2.1)
    elif kind == "山":
        for pts, col in (([(8, gy), (34, gy - 38), (60, gy)], (122, 104, 160)), ([(38, gy + 2), (68, gy - 46), (96, gy + 2)], (96, 122, 170))):
            fill(pts, col, 1.1, 1.8, 2.3)
            x, y = pts[1]
            fill([(x - 9, y + 13), (x, y), (x + 9, y + 13), (x + 3, y + 10), (x - 3, y + 14)], (250, 250, 250), 0.6, 1.2, 1.6)
        for x in (12, 22, 84, 92):
            fill([(x - 5, gy + 10), (x, gy - 7), (x + 5, gy + 10)], (40, 110, 60), 1.3, 1.3, 1.8)
    elif kind in ("海", "日落"):
        for y in (gy + 5, gy + 13, gy + 20):
            line([(6 + k * 8, y + (2 if k % 2 else -1)) for k in range(12)], (232, 244, 252), 1.0)
        fill([(52, gy + 2), (86, gy + 2), (78, gy + 13), (60, gy + 13)], (164, 84, 44), 0.2, 1.4, 1.8)
        line([(69, gy + 2), (69, gy - 27)], wd=1.0)
        fill([(70, gy - 26), (88, gy - 3), (70, gy - 3)], (232, 58, 66), 1.0, 1.4, 1.9)
        fill([(68, gy - 22), (55, gy - 3), (68, gy - 3)], (250, 248, 240), 1.1, 1.4, 1.9)
    elif kind == "喷泉":
        fill([(24, gy + 4), (76, gy + 4), (68, gy + 18), (32, gy + 18)], (200, 196, 190), 0.3, 1.5, 2.0)
        fill(rect(46, gy - 18, 54, gy + 4), (214, 208, 198), 1.5, 1.4, 1.8)
        fill(ellp(50, gy - 18, 13, 3.5), (200, 196, 190), 0.2, 1.3, 1.7)
        for sx_ in (-1, 1):
            for reach, top in ((14, 30), (24, 22)):
                line([(50 + sx_ * reach * f, gy - 19 - 4 * top * f * (1 - f) + 22 * f * f) for f in [i / 8 for i in range(9)]], (60, 150, 232), 1.5)
        for x in (14, 86):
            line([(x, gy + 12), (x, gy)], (60, 140, 60), 1.2)
            fill(ellp(x, gy - 2, 4.5, 4.5), (232, 66, 100), 0.8, 1.1, 1.5)
    return im.resize((w, h), Image.LANCZOS)


put("地毯_琴", persian(1120, 840, (122, 30, 38), (28, 40, 74), (176, 132, 76), (228, 212, 180)), 0, 0)
put("地毯_听", persian(900, 600, (36, 66, 92), (116, 34, 40), (188, 150, 92), (232, 220, 192), 11), 1128, 0)
put("琴谱", sheet_music(880, 620), 1128, 608)
put("提琴木", wood(256, 512), 0, 848)
put("吉他面", wood(256, 512, (214, 160, 88), 17), 264, 848)
put("说明书", booklet(440, 300), 528, 848)
put("琴谱小", sheet_music(440, 310, 21), 528, 1156)
put("地毯_廊", persian(2040, 232, (112, 36, 42), (32, 46, 72), (180, 140, 82), (226, 210, 176), 23), 0, 1808)
put("画_城堡大", painting("城堡", 500, 400, 3, True), 0, 1368)
PAINTS = [("画_城堡", "城堡", 31, False), ("画_羊驼", "羊驼", 5, False), ("画_过山车", "过山车", 7, False),
          ("画_花", "花", 9, False), ("画_日落", "日落", 11, False), ("画_山", "山", 13, False),
          ("画_海", "海", 15, False), ("画_喷泉", "喷泉", 17, False)]
for i, (nm, kind, sd_, un) in enumerate(PAINTS):
    put(nm, painting(kind, 524, 420, sd_, un).resize((262, 210), Image.LANCZOS), 976 + (i % 4) * 268, 1236 + (i // 4) * 220)
atlas.save(os.path.join(OUT, "画册_2048.png"))
atlas.resize((1024, 1024), Image.LANCZOS).save(os.path.join(OUT, "画册_1024.png"))
atlas.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, "画册_512.png"))
json.dump(dict(size=S, rects=rects), open(os.path.join(OUT, "画册.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
# 重叠检查
ks = list(rects)
bad = []
for i, a in enumerate(ks):
    ax, ay, aw, ah = rects[a]
    if ax + aw > S or ay + ah > S:
        bad.append((a, "出界"))
    for b in ks[i + 1:]:
        bx, by, bw, bh = rects[b]
        if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
            bad.append((a, b))
print("图", len(rects), "重叠或出界", bad)

# -*- coding: utf-8 -*-
"""PLAY_tex.py —— 游乐场自绘贴图（用带 PIL 的 python 在 Mac 上跑，不进 Blender）。
产物在 assets/r5/PLAY/tex/：花簇图集、设施图集、广场铺装、花草地。全部本脚本程序绘制，CC0。
图集坐标（像素，左上角原点）写在 layout.json，Blender 脚本照它取 UV。"""
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "r5", "PLAY", "tex")
os.makedirs(OUT, exist_ok=True)
FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
LAYOUT = {}
rnd = random.Random(7)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3])


def leaf(d, x, y, l, w, ang, col):
    """一片叶：纺锤形 + 中脉。"""
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for t, s in ((0, 0), (0.25, 0.8), (0.55, 1.0), (0.82, 0.6), (1, 0), (0.82, -0.6), (0.55, -1.0), (0.25, -0.8)):
        px, py = t * l, s * w / 2
        pts.append((x + px * ca - py * sa, y + px * sa + py * ca))
    d.polygon(pts, fill=col + (255,))
    d.line([(x, y), (x + l * 0.9 * ca, y + l * 0.9 * sa)], fill=shade(col, 1.35) + (255,), width=2)


def petal_flower(d, x, y, r, col, n=6, center=(250, 200, 40), squash=1.0, rot=0.0):
    for i in range(n):
        a = rot + 2 * math.pi * i / n
        pts = []
        for t, s in ((0, 0.12), (0.45, 0.5), (0.85, 0.45), (1, 0), (0.85, -0.45), (0.45, -0.5), (0, -0.12)):
            px, py = t * r, s * r * 0.95
            qx = px * math.cos(a) - py * math.sin(a)
            qy = px * math.sin(a) + py * math.cos(a)
            pts.append((x + qx, y + qy * squash))
        d.polygon(pts, fill=shade(col, 0.88 + 0.24 * ((i * 7) % 5) / 4) + (255,))
    cr = r * 0.3
    d.ellipse([x - cr, y - cr * squash, x + cr, y + cr * squash], fill=center + (255,))
    d.ellipse([x - cr * 0.5, y - cr * 0.7 * squash, x + cr * 0.1, y - cr * 0.1 * squash], fill=shade(center, 1.25) + (255,))


def tulip(d, x, y, r, col):
    d.pieslice([x - r, y - r * 1.2, x + r, y + r * 1.2], 0, 180, fill=shade(col, 0.82) + (255,))
    for k, dx in enumerate((-0.62, 0.62, 0.0)):
        d.polygon([(x + dx * r - r * 0.45, y + 2), (x + dx * r - r * 0.3, y - r * 0.8), (x + dx * r * 1.15, y - r * 1.35),
                   (x + dx * r + r * 0.3, y - r * 0.8), (x + dx * r + r * 0.45, y + 2)],
                  fill=shade(col, 1.12 if k == 2 else 0.95) + (255,))


def rose(d, x, y, r, col):
    d.ellipse([x - r, y - r, x + r, y + r], fill=shade(col, 0.78) + (255,))
    for i, k in enumerate((0.82, 0.62, 0.45, 0.3, 0.17)):
        a0 = i * 77
        rr = r * k
        d.pieslice([x - rr, y - rr, x + rr, y + rr], a0, a0 + 250, fill=shade(col, 0.95 + 0.07 * i) + (255,))
        d.arc([x - rr, y - rr, x + rr, y + rr], a0, a0 + 250, fill=shade(col, 0.7) + (255,), width=3)


def hydrangea(d, x, y, r, col):
    for _ in range(46):
        a, q = rnd.random() * 6.283, math.sqrt(rnd.random()) * r
        px, py = x + q * math.cos(a), y + q * math.sin(a) * 0.85
        k = 0.82 + 0.4 * (1 - (py - y + r) / (2 * r))
        petal_flower(d, px, py, r * 0.22, shade(col, k), 4, (245, 245, 230), rot=rnd.random() * 3)


GREENS = [(52, 112, 36), (68, 134, 40), (84, 150, 48), (46, 98, 40), (106, 160, 52)]


def flower_clump(kind, cell=512):
    """侧视花簇：底下一团叶子，上面几十个花头；下沿贴地。"""
    im = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(760):
        u = rnd.gauss(0, 0.2)
        u = max(-0.45, min(0.45, u))
        x = cell * (0.5 + u)
        base = cell - 8
        h = cell * (0.55 - abs(u) * 0.65) * rnd.random() ** 0.6
        y = base - h
        ang = -math.pi / 2 + u * 1.9 + rnd.uniform(-0.8, 0.8)
        k = 0.7 + 0.55 * h / (cell * 0.55)
        leaf(d, x, y, rnd.uniform(20, 40), rnd.uniform(9, 16), ang, shade(rnd.choice(GREENS), k))
    heads = []
    n = {"tulip": 24, "daisy_y": 34, "rose": 22, "lavender": 40, "daisy_w": 34, "hydrangea": 6, "marigold": 30,
         "mixed": 38}[kind]
    n = int(n * (2.6 if kind == "hydrangea" else 3.0))
    Q = 0.6          # 花头缩小
    for i in range(n):
        u = rnd.uniform(-0.38, 0.38)
        top = 0.78 - u * u * 1.7
        y = cell * (1 - top * rnd.uniform(0.62, 1.0))
        heads.append((cell * (0.5 + u), y))
    heads.sort(key=lambda p: p[1])
    for x, y in heads:
        d.line([(x, y), (cell / 2 + (x - cell / 2) * 0.55, cell - 40)], fill=(60, 116, 40, 255), width=3)
    for x, y in heads:
        r = rnd.uniform(0.85, 1.15) * Q
        if kind == "tulip":
            tulip(d, x, y, 22 * r, rnd.choice([(228, 40, 52), (240, 62, 60), (214, 28, 70)]))
        elif kind == "daisy_y":
            petal_flower(d, x, y, 30 * r, (255, 208, 30), 10, (150, 84, 20), 0.8, rnd.random())
        elif kind == "rose":
            rose(d, x, y, 27 * r, rnd.choice([(240, 98, 150), (248, 140, 178), (228, 66, 126)]))
        elif kind == "lavender":
            for j in range(9):
                yy = y + j * 6 - 12
                rr = 4 + j * 0.4
                d.ellipse([x - rr + rnd.uniform(-2, 2), yy - rr, x + rr + 1.5, yy + rr],
                          fill=shade((142, 92, 205), 1.3 - j * 0.05) + (255,))
        elif kind == "daisy_w":
            petal_flower(d, x, y, 27 * r, (250, 250, 244), 11, (250, 196, 30), 0.8, rnd.random())
        elif kind == "hydrangea":
            hydrangea(d, x, y + 30, 62 * r, rnd.choice([(88, 140, 232), (130, 120, 228), (96, 170, 236)]))
        elif kind == "marigold":
            rose(d, x, y, 24 * r, rnd.choice([(250, 140, 18), (255, 170, 24), (240, 110, 14)]))
        else:
            c = rnd.choice([(236, 50, 70), (255, 210, 40), (250, 250, 244), (160, 100, 220), (250, 130, 170), (80, 150, 236)])
            petal_flower(d, x, y, 23 * r, c, rnd.choice([5, 6, 8]), (250, 200, 40), 0.85, rnd.random())
    return im


def top_patch(cols, cell=512):
    """俯视一片花：叶铺底 + 花头。"""
    im = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = cell / 2
    for i in range(950):
        a, q = rnd.random() * 6.283, math.sqrt(rnd.random()) * c * 0.86
        leaf(d, c + q * math.cos(a), c + q * math.sin(a), rnd.uniform(18, 32), rnd.uniform(8, 14),
             a + rnd.uniform(-1, 1), shade(rnd.choice(GREENS), rnd.uniform(0.75, 1.1)))
    for i in range(170):
        a, q = rnd.random() * 6.283, math.sqrt(rnd.random()) * c * 0.82
        petal_flower(d, c + q * math.cos(a), c + q * math.sin(a), rnd.uniform(12, 20), rnd.choice(cols),
                     rnd.choice([5, 6, 8]), (250, 200, 40), 1.0, rnd.random())
    return im


def leaf_ball(cols, blossom=None, cell=512, n=520):
    im = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = cell / 2
    for i in range(n):
        a, q = rnd.random() * 6.283, math.sqrt(rnd.random()) * c * 0.86
        x, y = c + q * math.cos(a), c + q * math.sin(a)
        k = 1.2 - 0.55 * (y / cell)
        leaf(d, x, y, rnd.uniform(30, 58), rnd.uniform(17, 28), a + rnd.uniform(-1.2, 1.2), shade(rnd.choice(cols), k))
    if blossom:
        for i in range(150):
            a, q = rnd.random() * 6.283, math.sqrt(rnd.random()) * c * 0.82
            y = c + q * math.sin(a)
            petal_flower(d, c + q * math.cos(a), y, rnd.uniform(16, 25), shade(rnd.choice(blossom), 1.12 - 0.3 * y / cell),
                         5, (250, 190, 60), 1.0, rnd.random())
    return im


def leaf_tile(cell=512):
    """不透明密叶（绿雕、绿篱面用），可平铺。"""
    im = Image.new("RGBA", (cell, cell), (38, 84, 30, 255))
    d = ImageDraw.Draw(im)
    for i in range(1100):
        x, y = rnd.random() * cell, rnd.random() * cell
        col = shade(rnd.choice(GREENS), rnd.uniform(0.75, 1.2))
        a = rnd.random() * 6.283
        for dx in (-cell, 0, cell):
            for dy in (-cell, 0, cell):
                if -60 < x + dx < cell + 60 and -60 < y + dy < cell + 60:
                    leaf(d, x + dx, y + dy, 30, 17, a, col)
    return im


def flowers_atlas():
    atlas = Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
    cells = [flower_clump(k) for k in ("tulip", "daisy_y", "rose", "lavender", "daisy_w", "hydrangea", "marigold", "mixed")]
    cells.append(top_patch([(248, 110, 160), (250, 250, 244), (240, 70, 120)]))
    cells.append(top_patch([(255, 205, 30), (250, 140, 20), (250, 250, 244)]))
    cells.append(top_patch([(150, 96, 220), (84, 140, 232), (250, 250, 244)]))
    cells.append(top_patch([(232, 42, 56), (255, 120, 60), (255, 210, 40)]))
    cells.append(leaf_ball(GREENS))
    cells.append(leaf_tile())
    cells.append(leaf_ball([(90, 140, 50), (120, 160, 60)], blossom=[(255, 170, 200), (255, 205, 222), (244, 130, 175)]))
    cells.append(leaf_ball([(36, 80, 26), (52, 104, 30), (80, 126, 38)], n=620))
    names = ["tulip", "daisy_y", "rose", "lavender", "daisy_w", "hydrangea", "marigold", "mixed",
             "top_pink", "top_yellow", "top_blue", "top_red", "leafball", "leaftile", "blossom", "tree"]
    for i, c in enumerate(cells):
        x, y = (i % 4) * 512, (i // 4) * 512
        atlas.paste(c, (x, y))
        pad = 3 if names[i] == "leaftile" else 1
        LAYOUT["fl_" + names[i]] = [x + pad, y + pad, x + 512 - pad, y + 512 - pad]
    # 透明处填深绿的 RGB，缩小时边缘不发白
    bg = Image.new("RGBA", atlas.size, (60, 110, 40, 0))
    bg.paste(atlas, (0, 0), atlas)
    r, g, b, _ = bg.split()
    Image.merge("RGBA", (r, g, b, atlas.split()[3])).save(os.path.join(OUT, "flowers.png"))


def font(sz):
    return ImageFont.truetype(FONT, sz)


def center_text(d, box, text, fill, sz, stroke=0, stroke_fill=None):
    x0, y0, x1, y1 = box
    f = font(sz)
    while True:
        bb = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
        if (bb[2] - bb[0]) <= (x1 - x0) * 0.9 or sz < 12:
            break
        sz -= 4
        f = font(sz)
    d.text(((x0 + x1) / 2 - (bb[0] + bb[2]) / 2, (y0 + y1) / 2 - (bb[1] + bb[3]) / 2), text, font=f, fill=fill,
           stroke_width=stroke, stroke_fill=stroke_fill)


GOLD = (214, 166, 62)


def scroll(d, x, y, r, col, w, flip=1):
    pts = []
    for i in range(40):
        t = i / 39
        a = t * 4.6
        rr = r * (1 - 0.8 * t)
        pts.append((x + flip * rr * math.cos(a), y + rr * math.sin(a)))
    d.line(pts, fill=col, width=w)


def scene(idx, w=512, h=384):
    """木马顶上的手绘风景画（圆角金框）。"""
    im = Image.new("RGB", (w, h), (120, 26, 40))
    art = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(art)
    skies = [((110, 180, 240), (232, 244, 255)), ((250, 160, 130), (255, 226, 176)), ((90, 110, 200), (240, 190, 220)),
             ((130, 200, 235), (250, 250, 220))]
    top, bot = skies[idx % 4]
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bot)))
    for _ in range(5):
        cx, cy = rnd.uniform(40, w - 40), rnd.uniform(40, 150)
        for k in range(5):
            d.ellipse([cx + k * 16 - 50, cy - 16 - (k % 2) * 10, cx + k * 16 - 6, cy + 16], fill=(255, 255, 255))
    for k, col in enumerate([(120, 170, 190), (110, 180, 110), (84, 156, 66)]):
        base = 215 + k * 45
        pts = [(0, h)] + [(x, base + 30 * math.sin(x / (60 + 20 * k) + idx + k * 2)) for x in range(0, w + 16, 16)] + [(w, h)]
        d.polygon(pts, fill=col)
    kind = idx % 4
    if kind == 0:  # 城堡
        for x0, hh in ((190, 120), (235, 170), (290, 130)):
            d.rectangle([x0, 250 - hh, x0 + 42, 270], fill=(246, 232, 220))
            d.polygon([(x0 - 8, 250 - hh), (x0 + 21, 250 - hh - 55), (x0 + 50, 250 - hh)], fill=(214, 66, 90))
            d.rectangle([x0 + 15, 250 - hh + 20, x0 + 27, 250 - hh + 42], fill=(110, 90, 140))
    elif kind == 1:  # 热气球
        for cx, cy, r, c in ((150, 120, 58, (228, 60, 70)), (340, 90, 42, (60, 130, 220)), (290, 190, 28, (250, 190, 40))):
            d.ellipse([cx - r, cy - r, cx + r, cy + r * 1.1], fill=c)
            d.pieslice([cx - r * 0.45, cy - r, cx + r * 0.45, cy + r * 1.1], 0, 360, fill=(255, 240, 200))
            d.line([(cx - r * 0.6, cy + r * 0.8), (cx - 8, cy + r * 1.6)], fill=(90, 60, 40), width=3)
            d.line([(cx + r * 0.6, cy + r * 0.8), (cx + 8, cy + r * 1.6)], fill=(90, 60, 40), width=3)
            d.rectangle([cx - 12, cy + r * 1.6, cx + 12, cy + r * 1.6 + 16], fill=(150, 96, 50))
    elif kind == 2:  # 帆船和海
        d.rectangle([0, 250, w, h], fill=(48, 110, 180))
        for k in range(30):
            x, y = rnd.uniform(0, w), rnd.uniform(260, h)
            d.arc([x, y, x + 34, y + 12], 180, 360, fill=(190, 225, 250), width=3)
        d.polygon([(170, 250), (340, 250), (310, 296), (200, 296)], fill=(140, 72, 40))
        d.polygon([(250, 80), (250, 236), (150, 236)], fill=(252, 246, 232))
        d.polygon([(262, 100), (262, 236), (340, 236)], fill=(240, 90, 90))
    else:  # 花树和小兔
        for cx in (110, 400):
            d.rectangle([cx - 9, 190, cx + 9, 300], fill=(120, 80, 50))
            for _ in range(70):
                a, q = rnd.random() * 6.28, rnd.random() * 62
                d.ellipse([cx + q * math.cos(a) - 17, 160 + q * math.sin(a) - 17, cx + q * math.cos(a) + 17,
                           160 + q * math.sin(a) + 17], fill=rnd.choice([(255, 170, 200), (255, 205, 222), (240, 130, 170)]))
        d.ellipse([220, 250, 290, 320], fill=(250, 248, 244))
        d.ellipse([232, 205, 278, 260], fill=(250, 248, 244))
        for x in (238, 260):
            d.ellipse([x, 160, x + 14, 220], fill=(250, 248, 244))
            d.ellipse([x + 4, 170, x + 10, 210], fill=(248, 170, 185))
        d.ellipse([242, 225, 248, 232], fill=(40, 30, 30))
        d.ellipse([262, 225, 268, 232], fill=(40, 30, 30))
    for _ in range(70):
        x, y = rnd.uniform(0, w), rnd.uniform(300, h)
        if kind != 2:
            petal_flower(ImageDraw.Draw(art), x, y, rnd.uniform(6, 11), rnd.choice([(240, 70, 90), (255, 220, 60), (255, 255, 255)]))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([34, 34, w - 34, h - 34], radius=90, fill=255)
    im.paste(art, (0, 0), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([34, 34, w - 34, h - 34], radius=90, outline=GOLD, width=13)
    d.rounded_rectangle([22, 22, w - 22, h - 22], radius=100, outline=(250, 214, 120), width=4)
    for x, fx in ((40, 1), (w - 40, -1)):
        for y in (40, h - 40):
            scroll(d, x + fx * 10, y, 30, (250, 214, 120), 7, fx)
    d.rectangle([0, 0, w - 1, h - 1], outline=GOLD, width=9)
    return im


def rides_atlas():
    atlas = Image.new("RGB", (2048, 2048), (240, 232, 214))
    for i in range(8):  # 8 幅画 512×384，两排
        x, y = (i % 4) * 512, (i // 4) * 384
        atlas.paste(scene(i), (x, y))
        LAYOUT["scene%d" % i] = [x, y, x + 512, y + 384]
    d = ImageDraw.Draw(atlas)
    # 金色卷草花边 2048×128
    y = 768
    d.rectangle([0, y, 2048, y + 128], fill=(34, 70, 120))
    d.line([(0, y + 8), (2048, y + 8)], fill=GOLD, width=10)
    d.line([(0, y + 119), (2048, y + 119)], fill=GOLD, width=10)
    for k in range(16):
        cx = k * 128 + 64
        scroll(d, cx - 28, y + 62, 34, (240, 196, 88), 9, 1)
        scroll(d, cx + 28, y + 62, 34, (240, 196, 88), 9, -1)
        petal_flower(d, cx, y + 64, 20, (250, 220, 130), 8, (190, 40, 50))
        petal_flower(d, cx + 64, y + 64, 11, (240, 196, 88), 6, (255, 244, 200))
    LAYOUT["frieze"] = [0, y, 2048, y + 128]
    # 条纹（红白、蓝白、粉白）各 256×256
    for k, (name, c) in enumerate((("stripe_red", (206, 36, 48)), ("stripe_blue", (38, 100, 180)),
                                   ("stripe_pink", (238, 108, 150)), ("stripe_green", (40, 140, 92)))):
        x0, y0 = k * 256, 896
        for s in range(4):
            d.rectangle([x0 + s * 64, y0, x0 + s * 64 + 31, y0 + 255], fill=c)
            d.rectangle([x0 + s * 64 + 32, y0, x0 + s * 64 + 63, y0 + 255], fill=(252, 244, 226))
        LAYOUT[name] = [x0 + 1, y0 + 1, x0 + 255, y0 + 255]
    # 招牌：每块 1024×192
    signs = [("sign_park", "梦想游乐园", (150, 24, 48)), ("sign_coaster", "小毛毛虫过山车", (36, 112, 66)),
             ("sign_ticket", "售票处", (36, 84, 156)), ("sign_ice", "冰淇淋", (226, 90, 136)),
             ("sign_pop", "爆米花", (196, 38, 38)), ("sign_carousel", "旋转木马", (110, 42, 130)),
             ("sign_wheel", "小摩天轮", (30, 120, 140)), ("sign_cup", "咖啡杯", (176, 98, 30))]
    for i, (name, text, col) in enumerate(signs):
        x0, y0 = (i % 2) * 1024, 1152 + (i // 2) * 192
        d.rectangle([x0, y0, x0 + 1024, y0 + 192], fill=(96, 60, 24))
        d.rounded_rectangle([x0 + 8, y0 + 8, x0 + 1015, y0 + 183], radius=60, fill=col, outline=GOLD, width=14)
        d.rounded_rectangle([x0 + 30, y0 + 28, x0 + 993, y0 + 163], radius=44, outline=(250, 220, 130), width=4)
        for xx, fx in ((x0 + 90, 1), (x0 + 934, -1)):
            scroll(d, xx, y0 + 96, 44, (250, 214, 120), 9, fx)
            petal_flower(d, xx + fx * 62, y0 + 96, 24, (255, 236, 170), 8, (190, 40, 50))
        center_text(d, (x0 + 170, y0, x0 + 854, y0 + 192), text, (255, 248, 222), 120, 6, (90, 40, 10))
        LAYOUT[name] = [x0 + 6, y0 + 6, x0 + 1018, y0 + 186]
    # 木地板 512×256
    x0, y0 = 0, 1920 - 0
    for k in range(8):
        col = shade((168, 112, 64), 0.85 + 0.3 * rnd.random())
        d.rectangle([x0, y0 + k * 16, x0 + 511, y0 + k * 16 + 15], fill=col, outline=shade(col, 0.6))
    LAYOUT["wood"] = [1, 1921, 511, 2047]
    # 钟面 128×128
    cx, cy = 576, 1984
    d.ellipse([cx - 62, cy - 62, cx + 62, cy + 62], fill=(250, 245, 230), outline=GOLD, width=8)
    for h in range(12):
        a = h * math.pi / 6
        d.line([(cx + 44 * math.sin(a), cy - 44 * math.cos(a)), (cx + 52 * math.sin(a), cy - 52 * math.cos(a))],
               fill=(30, 30, 30), width=5)
    d.line([(cx, cy), (cx - 24, cy - 18)], fill=(30, 30, 30), width=7)
    d.line([(cx, cy), (cx + 8, cy - 44)], fill=(30, 30, 30), width=5)
    LAYOUT["clock"] = [512, 1920, 640, 2048]
    atlas.save(os.path.join(OUT, "rides.png"))


def plaza_tile():
    """广场铺装 4 m × 4 m：暖色扇形小方石 + 彩色圆花，可平铺。"""
    S = 1024
    im = Image.new("RGB", (S, S), (150, 132, 112))
    d = ImageDraw.Draw(im)
    step = 32
    for j in range(S // step):
        off = (j % 2) * step // 2
        for i in range(-1, S // step + 1):
            c = shade(rnd.choice([(214, 186, 150), (226, 202, 168), (204, 170, 138), (232, 214, 184)]), rnd.uniform(0.9, 1.06))
            d.rounded_rectangle([i * step + off + 2, j * step + 2, i * step + off + step - 2, j * step + step - 2], 6, fill=c)

    def ring(cx, cy, r0, r1, col, n):
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n + 0.02, 2 * math.pi * (k + 1) / n - 0.02
            pts = [(cx + r * math.cos(a), cy + r * math.sin(a)) for r, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))]
            d.polygon(pts, fill=shade(col, rnd.uniform(0.9, 1.08)), outline=(150, 132, 112))

    for cx, cy in ((0, 0), (S, 0), (0, S), (S, S), (S // 2, S // 2)):
        big = 250 if cx == S // 2 else 200
        ring(cx, cy, big - 36, big, (192, 84, 74), 44)
        ring(cx, cy, big - 72, big - 36, (236, 222, 190), 36)
        ring(cx, cy, big - 108, big - 72, (222, 164, 72), 28)
        ring(cx, cy, big - 144, big - 108, (236, 222, 190), 20)
        ring(cx, cy, 24, big - 144, (92, 140, 150), 10)
        d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=(214, 166, 62))
    im.save(os.path.join(OUT, "plaza.png"))


def meadow_tile():
    """花草地 6 m × 6 m 可平铺：深浅草丝、枯黄斑、小野花、几片落叶。"""
    S = 1024
    im = Image.new("RGB", (S, S), (74, 138, 34))
    d = ImageDraw.Draw(im)

    def wrap(fn, x, y, m=30):
        for dx in (-S, 0, S):
            for dy in (-S, 0, S):
                if -m < x + dx < S + m and -m < y + dy < S + m:
                    fn(x + dx, y + dy)

    for _ in range(90):
        x, y, r = rnd.random() * S, rnd.random() * S, rnd.uniform(30, 90)
        c = rnd.choice([(76, 140, 34), (68, 130, 30), (84, 148, 38), (80, 142, 32), (72, 134, 34)])
        wrap(lambda a, b: d.ellipse([a - r, b - r * 0.7, a + r, b + r * 0.7], fill=c), x, y, 100)
    im = im.filter(ImageFilter.GaussianBlur(14))
    d = ImageDraw.Draw(im)
    for _ in range(26000):
        x, y = rnd.random() * S, rnd.random() * S
        c = shade(rnd.choice([(84, 154, 34), (100, 170, 42), (68, 132, 30), (108, 166, 46), (78, 146, 34)]), rnd.uniform(0.9, 1.1))
        a = rnd.uniform(-2.2, -0.9)
        ln = rnd.uniform(5, 13)
        wrap(lambda p, q: d.line([(p, q), (p + ln * math.cos(a), q + ln * math.sin(a))], fill=c, width=2), x, y)
    for _ in range(36):
        x, y = rnd.random() * S, rnd.random() * S
        c = rnd.choice([(255, 214, 50), (248, 130, 170), (170, 120, 224)])
        r = rnd.uniform(3, 5)
        wrap(lambda p, q: petal_flower(d, p, q, r, c, 5, (240, 190, 40)), x, y)
    im.save(os.path.join(OUT, "meadow.png"))


def blankets():
    """木马鞍毯两款：贴在 rides.png 右下空白处。左右两边是下摆（流苏），上下两边是前后沿。"""
    im = Image.open(os.path.join(OUT, "rides.png")).convert("RGB")
    W, H = 510, 254
    for i, (name, base, a, b) in enumerate((("blanket_a", (176, 24, 44), (240, 190, 50), (34, 128, 92)),
                                            ("blanket_b", (30, 74, 160), (240, 190, 50), (214, 46, 90)))):
        c = Image.new("RGB", (W, H), base)
        d = ImageDraw.Draw(c)
        for x, sgn in ((0, 1), (W - 1, -1)):          # 下摆：金边 + 流苏
            d.rectangle([min(x, x + sgn * 26), 0, max(x, x + sgn * 26), H], fill=a)
            for y in range(6, H, 16):
                d.polygon([(x + sgn * 28, y - 7), (x + sgn * 48, y), (x + sgn * 28, y + 7)], fill=a)
                d.ellipse([x + sgn * 52 - 5, y - 5, x + sgn * 52 + 5, y + 5], fill=b)
        for y0 in (0, H - 22):                          # 前后沿：彩色三角
            d.rectangle([0, y0, W, y0 + 22], fill=b)
            for x in range(0, W, 26):
                d.polygon([(x, y0 + 20), (x + 13, y0 + 3), (x + 26, y0 + 20)], fill=a)
        for k, x in enumerate(range(100, W - 60, 76)):    # 中间：菱形和团花
            y = H // 2 + (-34 if k % 2 else 34)
            d.polygon([(x, y - 34), (x + 30, y), (x, y + 34), (x - 30, y)], fill=a)
            d.polygon([(x, y - 22), (x + 19, y), (x, y + 22), (x - 19, y)], fill=b)
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(255, 246, 225))
            petal_flower(d, x + 38, H // 2 + (34 if k % 2 else -34), 17, (250, 236, 210), 8, (200, 30, 50))
        x0 = 1025 + i * 512
        im.paste(c, (x0, 898))
        LAYOUT[name] = [x0 + 1, 899, x0 + W - 1, 897 + H - 1]
    b = Image.new("RGB", (254, 126), (110, 70, 26))          # 售票亭价目牌
    d = ImageDraw.Draw(b)
    d.rounded_rectangle([5, 5, 248, 120], radius=18, fill=(255, 246, 222), outline=(240, 190, 50), width=5)
    center_text(d, (0, 8, 254, 46), "价目牌", (36, 84, 156), 30)
    center_text(d, (0, 44, 254, 118), "免费", (206, 30, 46), 68)
    im.paste(b, (641, 1921))
    LAYOUT["sign_free"] = [642, 1922, 894, 2046]
    im.save(os.path.join(OUT, "rides.png"))


def chalk():
    """孩子在地上画的粉笔画：跳房子、太阳、爱心。透底。"""
    S = 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r_ = random.Random(31)

    def line(pts, col, w=9):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = int(math.hypot(bx - ax, by - ay) / 3) + 1
            for k in range(n):
                t = k / n
                for _ in range(3):
                    x = ax + (bx - ax) * t + r_.uniform(-w / 2, w / 2)
                    y = ay + (by - ay) * t + r_.uniform(-w / 2, w / 2)
                    d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=col + (255,))

    f = ImageFont.truetype(FONT, 42)
    cells = [(70, 420), (70, 340), (30, 260), (110, 260), (70, 180), (30, 100), (110, 100), (70, 20)]
    cols = [(245, 120, 160), (90, 150, 240), (250, 170, 40), (70, 180, 110)]
    for i, (x, y) in enumerate(cells):
        line([(x, y), (x + 80, y), (x + 80, y + 80), (x, y + 80), (x, y)], cols[i % 4])
        d.text((x + 28, y + 16), str(i + 1), font=f, fill=cols[(i + 1) % 4] + (255,))
    sun = [(360 + 62 * math.cos(a / 30 * 6.283), 120 + 62 * math.sin(a / 30 * 6.283)) for a in range(31)]
    line(sun, (250, 190, 30))
    for k in range(10):
        a = k / 10 * 6.283
        line([(360 + 80 * math.cos(a), 120 + 80 * math.sin(a)), (360 + 118 * math.cos(a), 120 + 118 * math.sin(a))], (250, 190, 30))
    heart = []
    for k in range(41):
        a = k / 40 * 6.283
        heart.append((360 + 5.2 * 16 * math.sin(a) ** 3, 370 - 5.2 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))))
    line(heart, (236, 80, 130), 11)
    d.text((300, 352), "开心", font=ImageFont.truetype(FONT, 56), fill=(90, 150, 240, 255))
    im.save(os.path.join(OUT, "chalk.png"))


def carpets():
    """花毯 1.2 m × 1.2 m 可平铺：绿叶打底，密花在上，留一点透空让边缘毛糙。"""
    S = 512
    fam = {"pink": [(236, 66, 130), (250, 112, 166), (214, 34, 100), (255, 166, 198)],
           "yellow": [(255, 204, 26), (255, 160, 20), (255, 228, 70), (240, 130, 20)],
           "blue": [(86, 122, 236), (138, 92, 214), (96, 160, 248), (170, 140, 240)],
           "red": [(222, 30, 44), (244, 74, 30), (190, 20, 60), (250, 108, 50)],
           "white": [(232, 230, 218), (222, 212, 228), (255, 190, 212), (232, 224, 180)]}
    for name, cols in fam.items():
        r_ = random.Random(len(name) * 17 + ord(name[0]))
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)

        def wrap(fn, x, y, m=44):
            for dx in (-S, 0, S):
                for dy in (-S, 0, S):
                    if -m < x + dx < S + m and -m < y + dy < S + m:
                        fn(x + dx, y + dy)

        for _ in range(3200):
            x, y = r_.random() * S, r_.random() * S
            c = shade(r_.choice(GREENS), r_.uniform(0.75, 1.15))
            ln, w, a = r_.uniform(15, 27), r_.uniform(7, 12), r_.uniform(0, 6.283)
            wrap(lambda p, q: leaf(d, p, q, ln, w, a, c), x, y)
        for _ in range(760):
            x, y = r_.random() * S, r_.random() * S
            c, r = r_.choice(cols), r_.uniform(7, 12)
            a = r_.uniform(0, 6.283)
            eye = (250, 196, 30) if name != "yellow" else (150, 84, 20)
            wrap(lambda p, q: petal_flower(d, p, q, r, c, 6, eye, 0.9, a), x, y)
        im.save(os.path.join(OUT, "carpet_%s.png" % name))
        # 稀的一版：一撮一撮，中间透出草
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for _ in range(70):
            cx, cy = r_.random() * S, r_.random() * S
            for _ in range(r_.randint(6, 22)):
                x, y = cx + r_.gauss(0, 16), cy + r_.gauss(0, 16)
                c = shade(r_.choice(GREENS), r_.uniform(0.75, 1.15))
                ln, w, a = r_.uniform(13, 24), r_.uniform(6, 11), r_.uniform(0, 6.283)
                wrap(lambda p, q: leaf(d, p, q, ln, w, a, c), x, y)
            for _ in range(r_.randint(2, 8)):
                x, y = cx + r_.gauss(0, 13), cy + r_.gauss(0, 13)
                c, r = r_.choice(cols), r_.uniform(6, 11)
                a = r_.uniform(0, 6.283)
                eye = (250, 196, 30) if name != "yellow" else (150, 84, 20)
                wrap(lambda p, q: petal_flower(d, p, q, r, c, 6, eye, 0.9, a), x, y)
        im.save(os.path.join(OUT, "carpet_%s_thin.png" % name))


def height_board():
    W, H = 768, 512
    im = Image.new("RGB", (W, H), (255, 250, 236))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W - 1, H - 1], outline=(206, 40, 52), width=22)
    f1 = ImageFont.truetype(FONT, 64)
    f2 = ImageFont.truetype(FONT, 56)
    rows = [("身高0.9米以上才能坐", (190, 24, 40), f1), ("小朋友要大人陪着坐", (30, 34, 44), f2),
            ("坐好·扶稳·不站起来", (30, 34, 44), f2), ("帽子零食先放下", (30, 34, 44), f2)]
    for i, (txt, col, f) in enumerate(rows):
        y = 52 + i * 110
        cx, cy = 92, y + 36
        d.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=[(216, 40, 52), (244, 160, 20), (40, 150, 76), (40, 110, 200)][i])
        if i == 0:          # 小人 + 尺
            d.ellipse([cx - 9, cy - 28, cx + 9, cy - 10], fill="white")
            d.rectangle([cx - 8, cy - 9, cx + 8, cy + 26], fill="white")
        elif i == 1:        # 一大一小
            d.ellipse([cx - 22, cy - 26, cx - 4, cy - 8], fill="white")
            d.rectangle([cx - 20, cy - 7, cx - 6, cy + 26], fill="white")
            d.ellipse([cx + 6, cy - 8, cx + 20, cy + 6], fill="white")
            d.rectangle([cx + 8, cy + 7, cx + 18, cy + 26], fill="white")
        elif i == 2:        # 扶杠
            d.rounded_rectangle([cx - 24, cy - 6, cx + 24, cy + 8], 6, fill="white")
            d.ellipse([cx - 22, cy - 22, cx - 6, cy - 6], fill="white")
            d.ellipse([cx + 6, cy - 22, cx + 22, cy - 6], fill="white")
        else:               # 禁止
            d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], outline="white", width=8)
            d.line([(cx - 17, cy - 17), (cx + 17, cy + 17)], fill="white", width=8)
        while d.textlength(txt, font=f) > W - 160 - 50:        # 红框里放得下
            f = ImageFont.truetype(FONT, f.size - 2)
        d.text((160, y), txt, font=f, fill=col)
    im.save(os.path.join(OUT, "board_height.png"))


height_board()
flowers_atlas()
carpets()
rides_atlas()
blankets()
chalk()
plaza_tile()
meadow_tile()
json.dump(LAYOUT, open(os.path.join(OUT, "layout.json"), "w"), indent=0)
with open(os.path.join(os.path.dirname(OUT), "来源.json"), "w", encoding="utf-8") as f:
    json.dump([{"名字": n, "作者": "本项目程序绘制（blender/modules/PLAY_tex.py）", "许可": "CC0", "网址": "", "用在哪": u}
               for n, u in (("tex/flowers.png", "花丛、树冠、绿雕"), ("tex/rides.png", "木马彩画、花边、条纹、招牌、木地板、钟面"),
                            ("tex/plaza.png", "广场铺装"), ("tex/meadow.png", "花草地"), ("tex/bars.png", "手机版栏杆薄片"), ("tex/board_height.png", "身高规则牌"), ("tex/chalk.png", "地上粉笔画"),
                             ("tex/carpet_pink.png", "花海花毯"), ("tex/carpet_yellow.png", "花海花毯"), ("tex/carpet_blue.png", "花海花毯"),
                             ("tex/carpet_red.png", "花海花毯"), ("tex/carpet_white.png", "花海花毯"), ("tex/carpet_*_thin.png", "花海边上的稀花"))], f, ensure_ascii=False, indent=1)
print("贴图好了：", sorted(os.listdir(OUT)))


# ---- 手机版栏杆薄片：8 行，每行一种漆色；横向 256 px = 1 m（10 根，净缝 8 cm）
def bars_png():
    from PIL import Image as _I, ImageDraw as _D
    cols = ["#2A2C30", "#2E5E3C", "#B81F35", "#1F6E78", "#8A4FB0", "#1F4A3A", "#F2B01E", "#F4EEE0"]
    im = _I.new("RGBA", (256, 512), (0, 0, 0, 0))
    d = _D.Draw(im)
    for r, c in enumerate(cols):
        y = r * 64
        d.rectangle([0, y, 255, y + 6], fill=c)
        d.rectangle([0, y + 57, 255, y + 60], fill=c)
        for k in range(10):
            x = int(k * 25.6 + 10)
            d.rectangle([x, y, x + 4, y + 61], fill=c)
    im.save(os.path.join(OUT, "bars.png"))


bars_png()

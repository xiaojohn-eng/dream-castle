# -*- coding: utf-8 -*-
# 游戏件的贴图：地板大钢琴的琴键（磨旧漆面）、画架画布、大画布。用 PIL 画，只跑一次。
import json, math, os, random
from PIL import Image, ImageDraw, ImageFilter

R = (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))) + "/blender/out/F2L_tex/v5"
atlas = Image.open(os.path.join(R, "画册_2048.png")).convert("RGB")
rects = json.load(open(os.path.join(R, "画册.json"), encoding="utf-8"))["rects"]


def key_tex(base, edge, wood, seed, W=256, H=1024):
    rnd = random.Random(seed)
    im = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(9000):                       # 细颗粒
        x, y = rnd.randrange(W), rnd.randrange(H)
        k = rnd.randrange(-9, 10)
        d.point((x, y), fill=tuple(max(0, min(255, c + k)) for c in base) + (255,))
    for _ in range(170):                        # 鞋底蹭的划痕
        x, y = rnd.uniform(0, W), rnd.triangular(0, H, H * 0.62)
        a, L = rnd.uniform(-0.5, 0.5) + math.pi / 2, rnd.uniform(8, 60)
        d.line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], fill=edge + (rnd.randrange(25, 80),), width=1)
    halo = Image.new("L", (W, H), 0)
    hd = ImageDraw.Draw(halo)
    hd.rectangle([0, 0, W - 1, H - 1], outline=255, width=14)
    halo = halo.filter(ImageFilter.GaussianBlur(9))
    im = Image.composite(Image.new("RGB", (W, H), edge), im, halo.point(lambda v: int(v * 0.8)))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(210):                        # 边角掉漆露木头
        side = rnd.randrange(4)
        t = rnd.random()
        x, y = ((t * W, rnd.uniform(0, 7)), (t * W, H - rnd.uniform(0, 7)), (rnd.uniform(0, 7), t * H), (W - rnd.uniform(0, 7), t * H))[side]
        rr = rnd.uniform(1.0, 5.5)
        pts = [(x + math.cos(i) * rr * rnd.uniform(0.4, 1.6), y + math.sin(i) * rr * rnd.uniform(0.4, 1.6)) for i in range(7)]
        d.polygon(pts, fill=wood + (rnd.randrange(150, 245),))
    return im


white = Image.new("RGB", (256, 1024), (244, 241, 234))       # 干净白漆：只留极细的颗粒
_r, _d = random.Random(3), ImageDraw.Draw(white)
for _ in range(6000):
    _k = _r.randrange(-3, 4)
    _d.point((_r.randrange(256), _r.randrange(1024)), fill=(244 + _k, 241 + _k, 234 + _k))
black = key_tex((30, 27, 26), (86, 66, 50), (146, 108, 68), 4)
both = Image.new("RGB", (512, 1024))
both.paste(white, (0, 0))
both.paste(black, (256, 0))
both.save(os.path.join(R, "地琴键.png"))


def crop(name, size):
    x, y, w, h = rects[name]
    return atlas.crop((x, y, x + w, y + h)).resize(size, Image.LANCZOS)


def weave(size, seed):
    rnd = random.Random(seed)
    w, h = size
    im = Image.new("RGB", size, (238, 232, 216))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 3):
        k = rnd.randrange(-6, 4)
        d.line([(0, y), (w, y)], fill=(236 + k, 230 + k, 213 + k))
    for x in range(0, w, 3):
        k = rnd.randrange(-6, 4)
        for y in range(rnd.randrange(3), h, 6):
            d.point((x, y), fill=(233 + k, 226 + k, 208 + k))
    return im


def stroke(d, pts, col, width, rnd):
    """蜡笔味的一笔：一束略错开的细线。"""
    for _ in range(max(3, width // 2)):
        ox, oy = rnd.uniform(-width / 2, width / 2), rnd.uniform(-width / 2, width / 2)
        d.line([(x + ox + rnd.uniform(-1.5, 1.5), y + oy + rnd.uniform(-1.5, 1.5)) for x, y in pts],
               fill=col + (rnd.randrange(150, 235),), width=rnd.randrange(2, max(3, width // 3)))


def splat(d, x, y, r, col, rnd):
    pts = [(x + math.cos(i / 14 * 6.283) * r * rnd.uniform(0.55, 1.35), y + math.sin(i / 14 * 6.283) * r * rnd.uniform(0.55, 1.35))
           for i in range(14)]
    d.polygon(pts, fill=col + (235,))
    for _ in range(rnd.randrange(4, 14)):
        a, L = rnd.uniform(0, 6.283), r * rnd.uniform(1.3, 2.6)
        q = r * rnd.uniform(0.06, 0.2)
        cx, cy = x + math.cos(a) * L, y + math.sin(a) * L
        d.ellipse([cx - q, cy - q, cx + q, cy + q], fill=col + (225,))


def hand(d, x, y, s, a, col):
    ca, sa = math.cos(a), math.sin(a)

    def oval(px, py, rx, ry, t):
        pts = []
        for i in range(16):
            u = i / 16 * 6.283
            qx, qy = rx * math.cos(u), ry * math.sin(u)
            qx, qy = qx * math.cos(t) - qy * math.sin(t) + px, qx * math.sin(t) + qy * math.cos(t) + py
            pts.append((x + (ca * qx - sa * qy) * s, y + (sa * qx + ca * qy) * s))
        d.polygon(pts, fill=col + (225,))

    oval(0, 0, 34, 38, 0)
    for dx, dy, L in ((-50, -12, 24), (-24, -62, 28), (2, -70, 31), (27, -62, 28), (46, -38, 22)):
        oval(dx, dy, 9.5, L, dx * 0.012)


RED, ORG, YEL, GRN, SKY, BLU, PUR, PINK = ((214, 52, 44), (236, 128, 34), (246, 201, 45), (64, 150, 72),
                                          (86, 172, 220), (44, 84, 170), (128, 78, 160), (236, 120, 150))


def mural(size=(1536, 845)):
    rnd = random.Random(21)
    W, H = size
    im = weave(size, 9)
    d = ImageDraw.Draw(im, "RGBA")
    for k, col in enumerate((RED, ORG, YEL, GRN, BLU, PUR)):      # 彩虹画到一半
        r = 430 - k * 34
        pts = [(560 + math.cos(math.radians(a)) * r, 640 + math.sin(math.radians(a)) * r) for a in range(180, 318 - k * 6, 4)]
        stroke(d, pts, col, 26, rnd)
    for i in range(70):                                           # 草地
        x = rnd.uniform(30, 980)
        y = 700 + 40 * math.sin(x / 170) + rnd.uniform(-10, 70)
        stroke(d, [(x, y + rnd.uniform(30, 80)), (x + rnd.uniform(-14, 14), y)], GRN, 14, rnd)
    for i in range(14):                                           # 太阳
        a = i / 14 * 6.283
        stroke(d, [(160 + math.cos(a) * 92, 160 + math.sin(a) * 92), (160 + math.cos(a) * 138, 160 + math.sin(a) * 138)], ORG, 12, rnd)
    for r in range(8, 80, 9):
        stroke(d, [(160 + math.cos(a / 20 * 6.283) * r, 160 + math.sin(a / 20 * 6.283) * r) for a in range(21)], YEL, 14, rnd)
    for x, y, r, col in ((1210, 250, 62, BLU), (1340, 470, 46, PINK), (1120, 560, 34, PUR), (1420, 170, 26, RED),
                         (980, 130, 30, SKY), (1290, 690, 54, YEL), (90, 500, 24, RED)):
        splat(d, x, y, r, col, rnd)
    for x, y, s, a, col in ((1180, 420, 0.9, -0.3, RED), (1265, 372, 0.72, 0.25, GRN), (1090, 330, 0.8, -0.1, ORG),
                            (850, 470, 0.66, 0.4, PUR), (1395, 330, 0.62, -0.5, SKY)):
        hand(d, x, y, s, a, col)
    for x in (1210, 1340, 160):                                   # 流下来的颜料道
        col = {1210: BLU, 1340: PINK, 160: YEL}[x]
        y = {1210: 300, 1340: 500, 160: 220}[x]
        L = rnd.randrange(90, 170)
        d.line([(x + 18, y), (x + 20, y + L)], fill=col + (215,), width=9)
        d.ellipse([x + 13, y + L - 4, x + 27, y + L + 13], fill=col + (225,))
    return im


def canvas_half():
    rnd = random.Random(5)
    im = weave((512, 416), 4)
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(8):
        a = i / 8 * 6.283
        stroke(d, [(92 + math.cos(a) * 46, 88 + math.sin(a) * 46), (92 + math.cos(a) * 72, 88 + math.sin(a) * 72)], ORG, 8, rnd)
    for r in range(6, 40, 6):
        stroke(d, [(92 + math.cos(a / 16 * 6.283) * r, 88 + math.sin(a / 16 * 6.283) * r) for a in range(17)], YEL, 9, rnd)
    for i in range(30):
        x = rnd.uniform(14, 300)
        stroke(d, [(x, 400), (x + rnd.uniform(-9, 9), 372 - rnd.uniform(0, 26))], GRN, 9, rnd)
    stroke(d, [(250, 330), (250, 262), (300, 222), (350, 262), (350, 330), (250, 330)], BLU, 7, rnd)
    return im


crop("画_城堡大", (512, 416)).save(os.path.join(R, "画布_01.png"))
crop("画_羊驼", (512, 416)).save(os.path.join(R, "画布_02.png"))
crop("画_花", (512, 416)).save(os.path.join(R, "画布_03.png"))
crop("画_过山车", (512, 416)).save(os.path.join(R, "画布_04.png"))
canvas_half().save(os.path.join(R, "画布_05.png"))
mural().save(os.path.join(R, "大画布.png"))
sheet = Image.new("RGB", (1536, 845 + 416), (60, 60, 60))
sheet.paste(mural(), (0, 0))
for i in range(3):
    sheet.paste(Image.open(os.path.join(R, "画布_%02d.png" % (i + 3))), (i * 512, 845))
sheet.resize((768, (845 + 416) // 2)).save(os.path.join(R, "v6_总览.jpg"), quality=85)
print("贴图好了")

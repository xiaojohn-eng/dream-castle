"""F2L v4b：绘本角的绘本封面（自己用 PIL 画的简单插图，不写书名、不用别人的封面）+ 豆袋布纹块。
   python F2L_绘本封面.py  → ROOT/blender/out/F2L_tex/books/cover_*.png、fabric_*.png、books.json，
   并把它们并进现有图集 atlas_1024.png / atlas_512.png 左下角空条（y 900–1022，原来空着），kids.json 的 atlas_rects_px 加上这几格。
   注意：F2L_孩子画.py 重跑会重写图集和 kids.json，之后要再跑一次本脚本。
"""
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "blender", "out", "F2L_tex")
BD = os.path.join(OUT, "books")
KJ = os.path.join(OUT, "kids", "kids.json")
W, H = 350, 500          # 高精封面像素（宽:高 = 0.7）


def base(bg, seed):
    r = random.Random(seed)
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    # 纸面细颗粒
    for _ in range(2500):
        x, y = r.randrange(W), r.randrange(H)
        c = tuple(max(0, min(255, v + r.randint(-10, 10))) for v in bg)
        d.point((x, y), c)
    return im, d, r


def title_band(d, r, col, y0=28):
    """书名位置只画几块圆角色块（不写字）。"""
    x = 40
    for k in range(r.randint(2, 4)):
        w = r.randint(40, 90)
        d.rounded_rectangle((x, y0, x + w, y0 + 34), 12, fill=col)
        x += w + 12
        if x > W - 60:
            break
    d.rounded_rectangle((40, y0 + 46, 40 + r.randint(80, 160), y0 + 60), 6, fill=col)


def frame(d, col):
    d.rectangle((0, 0, W - 1, H - 1), outline=col, width=10)


def cover_animal():
    im, d, r = base((250, 236, 200), 1)
    title_band(d, r, (214, 96, 64))
    d.rectangle((0, 380, W, H), fill=(150, 200, 110))
    # 小兔子
    d.ellipse((110, 230, 240, 400), fill=(255, 255, 255), outline=(90, 70, 60), width=4)
    d.ellipse((125, 150, 225, 250), fill=(255, 255, 255), outline=(90, 70, 60), width=4)
    for ex in (140, 190):
        d.ellipse((ex - 2, 60, ex + 28, 175), fill=(255, 255, 255), outline=(90, 70, 60), width=4)
        d.ellipse((ex + 7, 80, ex + 19, 160), fill=(250, 190, 200))
    d.ellipse((150, 190, 160, 202), fill=(40, 30, 30))
    d.ellipse((190, 190, 200, 202), fill=(40, 30, 30))
    d.ellipse((168, 208, 182, 218), fill=(240, 130, 150))
    # 胡萝卜
    d.polygon([(250, 300), (300, 280), (262, 330)], fill=(240, 140, 40))
    d.line([(300, 280), (318, 262)], fill=(80, 160, 60), width=6)
    # 小鸟
    d.ellipse((50, 120, 90, 150), fill=(100, 160, 230))
    d.polygon([(90, 132), (102, 136), (90, 140)], fill=(240, 180, 40))
    frame(d, (214, 96, 64))
    return im


def cover_star():
    im, d, r = base((30, 44, 96), 2)
    title_band(d, r, (250, 220, 110))
    d.ellipse((210, 110, 300, 200), fill=(252, 236, 160))
    d.ellipse((235, 100, 315, 185), fill=(30, 44, 96))
    for _ in range(22):
        x, y, s = r.randint(20, W - 20), r.randint(110, 360), r.randint(5, 14)
        pts = []
        for k in range(10):
            a = -math.pi / 2 + k * math.pi / 5
            rr = s if k % 2 == 0 else s * 0.45
            pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
        d.polygon(pts, fill=(255, 230, 120))
    # 山坡上的小房子和看星星的小熊
    d.ellipse((-60, 380, 420, 620), fill=(60, 90, 70))
    d.rectangle((60, 350, 120, 400), fill=(230, 180, 120))
    d.polygon([(52, 352), (90, 318), (128, 352)], fill=(190, 70, 60))
    d.rectangle((82, 370, 98, 386), fill=(255, 220, 120))
    d.ellipse((220, 330, 280, 390), fill=(150, 100, 60))
    d.ellipse((215, 322, 235, 342), fill=(150, 100, 60))
    d.ellipse((265, 322, 285, 342), fill=(150, 100, 60))
    frame(d, (250, 220, 110))
    return im


def cover_castle():
    im, d, r = base((196, 222, 246), 3)
    title_band(d, r, (120, 80, 170))
    for cx, cy, rr in ((80, 130, 26), (130, 120, 34), (260, 150, 28)):
        d.ellipse((cx - rr, cy - rr * 0.6, cx + rr, cy + rr * 0.6), fill=(255, 255, 255))
    d.rectangle((0, 400, W, H), fill=(130, 190, 100))
    # 城堡
    d.rectangle((90, 240, 260, 410), fill=(236, 226, 210), outline=(120, 100, 90), width=3)
    for tx in (60, 240):
        d.rectangle((tx, 200, tx + 50, 410), fill=(236, 226, 210), outline=(120, 100, 90), width=3)
        d.polygon([(tx - 8, 202), (tx + 25, 140), (tx + 58, 202)], fill=(120, 80, 170))
        d.line([(tx + 25, 140), (tx + 25, 115)], fill=(90, 70, 60), width=3)
        d.polygon([(tx + 25, 115), (tx + 48, 122), (tx + 25, 129)], fill=(230, 80, 80))
    d.rectangle((150, 170, 200, 240), fill=(236, 226, 210), outline=(120, 100, 90), width=3)
    d.polygon([(142, 172), (175, 110), (208, 172)], fill=(220, 90, 120))
    for wx in (110, 225):
        d.rounded_rectangle((wx, 270, wx + 18, 300), 8, fill=(255, 215, 120))
    d.pieslice((145, 330, 205, 420), 180, 360, fill=(140, 90, 60))
    d.rectangle((145, 375, 205, 410), fill=(140, 90, 60))
    frame(d, (120, 80, 170))
    return im


def cover_flower():
    im, d, r = base((252, 246, 236), 4)
    title_band(d, r, (70, 150, 90))
    d.rectangle((0, 420, W, H), fill=(140, 110, 80))
    cols = [(240, 100, 120), (250, 190, 60), (150, 110, 220), (250, 140, 60), (240, 120, 180)]
    for k in range(6):
        x = 40 + k * 55 + r.randint(-8, 8)
        top = r.randint(190, 300)
        d.line([(x, 425), (x + r.randint(-10, 10), top)], fill=(70, 150, 70), width=6)
        d.ellipse((x - 26, top + 40, x - 2, top + 56), fill=(90, 170, 80))
        c = cols[k % len(cols)]
        for a in range(6):
            ang = a * math.pi / 3
            px, py = x + 22 * math.cos(ang), top + 22 * math.sin(ang)
            d.ellipse((px - 15, py - 15, px + 15, py + 15), fill=c)
        d.ellipse((x - 10, top - 10, x + 10, top + 10), fill=(255, 230, 90))
    # 蝴蝶和瓢虫
    d.ellipse((240, 120, 270, 150), fill=(120, 190, 240))
    d.ellipse((268, 120, 298, 150), fill=(120, 190, 240))
    d.line([(269, 115), (269, 158)], fill=(50, 40, 40), width=4)
    d.ellipse((60, 140, 90, 165), fill=(220, 50, 50))
    d.line([(75, 140), (75, 165)], fill=(30, 20, 20), width=2)
    frame(d, (70, 150, 90))
    return im


def cover_sea():
    im, d, r = base((170, 220, 240), 5)
    title_band(d, r, (30, 90, 160))
    d.rectangle((0, 210, W, H), fill=(60, 140, 200))
    for k in range(5):
        y = 210 + k * 50
        for x in range(-20, W, 50):
            d.arc((x, y - 14, x + 50, y + 14), 200, 340, fill=(200, 235, 250), width=3)
    # 小帆船
    d.polygon([(110, 200), (230, 200), (210, 228), (130, 228)], fill=(200, 90, 60))
    d.line([(170, 200), (170, 110)], fill=(90, 60, 40), width=4)
    d.polygon([(172, 112), (172, 196), (226, 196)], fill=(255, 255, 255))
    d.polygon([(168, 125), (168, 196), (128, 196)], fill=(250, 210, 90))
    # 鱼和鲸
    for k in range(4):
        fx, fy = r.randint(40, 280), r.randint(280, 440)
        c = r.choice([(250, 160, 50), (250, 110, 110), (250, 220, 80)])
        d.ellipse((fx, fy, fx + 44, fy + 22), fill=c)
        d.polygon([(fx, fy + 11), (fx - 16, fy), (fx - 16, fy + 22)], fill=c)
        d.ellipse((fx + 32, fy + 6, fx + 37, fy + 11), fill=(20, 20, 30))
    d.ellipse((200, 380, 320, 450), fill=(90, 110, 160))
    d.ellipse((290, 400, 298, 408), fill=(255, 255, 255))
    d.ellipse((60, 40, 120, 100), fill=(255, 220, 90))
    frame(d, (30, 90, 160))
    return im


COVERS = [("动物", cover_animal, (214, 96, 64)), ("星星", cover_star, (30, 44, 96)),
          ("城堡", cover_castle, (120, 80, 170)), ("花", cover_flower, (70, 150, 90)),
          ("海", cover_sea, (30, 90, 160))]


def fabric(col, seed, n=120, period=20):
    """平纹布：经纬线明暗交替 + 细绒点；n 是 period 的整数倍，四边能无缝接上。"""
    r = random.Random(seed)
    im = Image.new("RGB", (n, n), col)
    px = im.load()
    for y in range(n):
        for x in range(n):
            cx, cy = (x // (period // 2)) % 2, (y // (period // 2)) % 2
            warp = 0.5 + 0.5 * math.cos(2 * math.pi * (x % period) / period)
            weft = 0.5 + 0.5 * math.cos(2 * math.pi * (y % period) / period)
            k = (warp if cx == cy else weft) * 0.30 - 0.15 + r.uniform(-0.04, 0.04)
            px[x, y] = tuple(max(0, min(255, int(v * (1 + k)))) for v in col)
    return im


def main():
    os.makedirs(BD, exist_ok=True)
    meta = {}
    at = Image.open(os.path.join(OUT, "atlas_1024.png")).convert("RGB")
    kj = json.load(open(KJ, encoding="utf-8"))
    rects = kj["atlas_rects_px"]
    for k in [k for k in rects if k.startswith(("book_", "布_"))]:
        del rects[k]
    for i, (theme, fn, spine) in enumerate(COVERS):
        im = fn()
        im = im.filter(ImageFilter.SMOOTH)
        f = "cover_%d.png" % i
        im.save(os.path.join(BD, f))
        meta["book_" + theme] = dict(file="books/" + f, spine=list(spine))
        x0, y0 = 2 + i * 84, 901
        at.paste(im.resize((80, 120), Image.LANCZOS), (x0, y0))
        rects["book_" + theme] = [x0, y0, 80, 120]
    for j, (name, col) in enumerate((("布_黄", (226, 188, 92)), ("布_绿", (138, 168, 112)))):
        fb = fabric(col, 7 + j)
        f = "fabric_%d.png" % j
        fb.save(os.path.join(BD, f))
        meta[name] = dict(file="books/" + f, color=list(col))
        x0, y0 = 424, 901 + j * 61
        at.paste(fb.resize((60, 60), Image.LANCZOS), (x0, y0))
        rects[name] = [x0 + 3, y0 + 3, 54, 54]        # 往里收 3 像素：图集缩小取样时不串到格外的底色（网页版格边白线）
    at.save(os.path.join(OUT, "atlas_1024.png"))
    at.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, "atlas_512.png"))
    json.dump(kj, open(KJ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(meta, open(os.path.join(BD, "books.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("绘本封面 %d 张、布纹 2 块，并进图集：%s" % (len(COVERS), sorted(meta)))


main()

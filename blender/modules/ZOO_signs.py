# -*- coding: utf-8 -*-
"""画小动物园的牌子图集 blender/out/ZOO_tex/r5_signs.png（1024×1024）。用 Pillow 跑，不进 Blender。"""
import os
import math
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "blender", "out", "ZOO_tex", "r5_signs.png")
FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
S = 2
GREEN, CREAM, BROWN, GOLD = (43, 88, 60), (250, 240, 214), (110, 70, 40), (222, 172, 64)


def font(px):
    return ImageFont.truetype(FONT, px * S)


def E(d, x, y, rx, ry, c):
    d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=c)


def L(d, pts, w, c):
    d.line([(x * S, y * S) for x, y in pts], fill=c, width=int(w * S), joint="curve")
    for x, y in pts:
        E(d, x, y, w / 2, w / 2, c)


def P(d, pts, c):
    d.polygon([(x * S, y * S) for x, y in pts], fill=c)


def icon(d, kind, cx, cy, h, c):
    """h = 图标高。脸朝右。"""
    k = h / 100.0

    def q(x, y):
        return (cx + x * k, cy + y * k)

    def e(x, y, rx, ry):
        E(d, *q(x, y), rx * k, ry * k, c)

    def l(pts, w):
        L(d, [q(*p) for p in pts], w * k, c)

    if kind == "alpaca":
        e(-8, 8, 30, 21)
        for x, y in ((-30, -2), (-14, -12), (6, -10), (18, 2), (-34, 12)):
            e(x, y, 11, 11)
        l([(16, 2), (24, -28)], 17)
        e(28, -33, 14, 11)
        e(39, -30, 8, 6)
        e(23, -44, 10, 8)
        l([(21, -48), (17, -60)], 6)
        l([(30, -46), (31, -59)], 6)
        for x in (-28, -13, 6, 17):
            l([(x, 18), (x, 46)], 8)
    elif kind == "deer":
        e(-6, 4, 28, 14)
        l([(14, 0), (27, -24)], 11)
        e(30, -27, 10, 8)
        e(40, -24, 8, 5)
        l([(24, -33), (14, -38)], 5)
        l([(27, -34), (22, -48), (26, -58)], 3.5)
        l([(22, -48), (12, -55)], 3.5)
        l([(31, -35), (38, -49), (36, -60)], 3.5)
        l([(38, -49), (47, -54)], 3.5)
        for x, t in ((-25, -4), (-15, 3), (9, -3), (17, 4)):
            l([(x, 10), (x + t * 0.4, 46)], 5)
        for x, y in ((-20, -2), (-10, -4), (0, -2), (-15, 6), (-4, 5), (8, 3)):
            E(d, *q(x, y), 2.4 * k, 2.4 * k, CREAM if c != CREAM else BROWN)
    elif kind == "rabbit":
        e(-8, 20, 27, 24)
        e(20, -2, 18, 17)
        l([(12, -14), (4, -48)], 11)
        l([(24, -15), (28, -50)], 11)
        e(-36, 22, 9, 9)
        e(8, 40, 14, 6)
        e(-18, 42, 18, 6)
    elif kind == "cat":
        e(-4, 18, 22, 26)
        e(12, -16, 19, 17)
        P(d, [q(-5, -22), q(-2, -46), q(12, -30)], c)
        P(d, [q(14, -30), q(29, -45), q(30, -18)], c)
        l([(-20, 36), (-40, 28), (-44, 6), (-34, -6)], 9)
        l([(8, 30), (10, 44)], 9)
    elif kind == "dog":
        e(-10, 12, 28, 18)
        e(20, -16, 17, 16)
        e(35, -10, 12, 8)
        l([(12, -26), (5, -6)], 11)
        l([(12, 0), (18, -10)], 18)
        l([(-35, 6), (-46, -16)], 8)
        for x in (-28, -14, 6, 15):
            l([(x, 20), (x, 46)], 9)
    elif kind == "fish":
        e(2, 0, 34, 18)
        P(d, [q(-26, 0), q(-48, -20), q(-43, 0), q(-48, 20)], c)
        E(d, *q(22, -5), 3.5 * k, 3.5 * k, GREEN if c == CREAM else CREAM)
    elif kind == "duck":
        e(-6, 16, 30, 18)
        e(18, -14, 14, 13)
        P(d, [q(28, -16), q(47, -10), q(28, -6)], GOLD)
        l([(14, -2), (18, -10)], 14)
        P(d, [q(-32, 8), q(-46, -4), q(-26, 22)], c)


def text(d, x, y, s, px, c, anchor="mm"):
    d.text((x * S, y * S), s, font=font(px), fill=c, anchor=anchor)


def main():
    W = H = 1024
    im = Image.new("RGB", (W * S, H * S), GREEN)
    d = ImageDraw.Draw(im)

    def frame(x0, y0, x1, y1, bg, edge):
        d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=edge)
        d.rounded_rectangle([(x0 + 10) * S, (y0 + 10) * S, (x1 - 10) * S, (y1 - 10) * S], radius=18 * S, fill=bg)

    # 园名牌 0..256
    frame(0, 0, 1024, 256, GREEN, BROWN)
    text(d, 512, 96, "小 动 物 园", 118, CREAM)
    for i, k in enumerate(("alpaca", "deer", "rabbit", "cat", "dog", "duck", "fish")):
        icon(d, k, 182 + i * 110, 198, 66, GOLD)
    # 六块栏前牌：2 列 × 3 行，每块 512×160，y 从 256
    cells = [("alpaca", "羊驼"), ("deer", "梅花鹿"), ("rabbit", "小兔村"), ("cat", "小猫乐园"), ("dog", "小狗跑道"),
             ("fish", "鱼鸭池")]
    for i, (k, zh) in enumerate(cells):
        x0, y0 = (i % 2) * 512, 256 + (i // 2) * 160
        frame(x0, y0, x0 + 512, y0 + 160, CREAM, BROWN)
        icon(d, k, x0 + 100, y0 + 84, 112, GREEN)
        text(d, x0 + 326, y0 + 80, zh, 70 if len(zh) <= 3 else 60, BROWN)
    # 导览图 1024×288，y 736..1024。左=西，上=北
    y0 = 736
    frame(0, y0, 1024, y0 + 288, CREAM, BROWN)
    text(d, 112, y0 + 60, "导览图", 44, BROWN)

    def mx(x):
        return 230 + (x + 127) / 85.0 * 760

    def my(y):
        return y0 + 268 - (y - 40) / 96.0 * 248

    areas = [(-125, 98, -70, 136, (214, 190, 150), "alpaca"), (-125, 42, -92, 94, (172, 200, 140), "deer"),
             (-88, 42, -75, 78, (232, 196, 150), "cat"), (-75, 42, -62, 78, (196, 214, 160), "dog"),
             (-68, 118, -46, 135, (230, 216, 160), "rabbit"), (-56, 73, -48, 80, (150, 200, 220), "fish")]
    for x0_, ya, x1_, yb, col, k in areas:
        d.rounded_rectangle([mx(x0_) * S, my(yb) * S, mx(x1_) * S, my(ya) * S], radius=8 * S, fill=col)
        icon(d, k, (mx(x0_) + mx(x1_)) / 2, (my(ya) + my(yb)) / 2, min(56, (my(ya) - my(yb)) * 0.9), BROWN)
    for x0_, ya, x1_, yb in ((-91.75, 40, -88.25, 98), (-88.25, 80.5, -42, 83.5), (-45, 83.5, -43, 102)):
        d.rectangle([mx(x0_) * S, my(yb) * S, mx(x1_) * S, my(ya) * S], fill=(196, 160, 116))
    d.rectangle([mx(-63) * S, my(98) * S, mx(-50) * S, my(85) * S], fill=(178, 70, 56))
    E(d, mx(-44), my(82), 11, 11, (200, 40, 40))
    text(d, 112, y0 + 130, "● 你在这里", 28, (180, 40, 40))
    text(d, 112, y0 + 190, "摸完要洗手", 28, GREEN)
    text(d, 112, y0 + 232, "进出请关门", 28, GREEN)
    im.resize((W, H), Image.LANCZOS).save(OUT)
    print(OUT)


main()

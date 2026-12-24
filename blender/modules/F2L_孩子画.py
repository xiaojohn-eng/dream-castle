# -*- coding: utf-8 -*-
"""
F2L_孩子画.py —— 画室墙上和桌上的孩子画（PIL 程序画，像 6–9 岁孩子用蜡笔/水彩笔画的）+ 网页图集。
画的是小设计师自己想要的东西（00-设计/孩子原话.md）：城堡和塔、喷泉、羊驼、兔子、梅花鹿、猫、狗、鱼、过山车、
雨林、钢琴、彩虹泳池、花园、旋转楼梯、透明电梯、双层床、玩偶沙发、太阳、星星……
人只画火柴人/圆脸小人，不写名字、不写字母。
用法（普通 python + PIL，不进 Blender）：
  python F2L_孩子画.py   → ROOT/blender/out/F2L_tex/kids/*.png、kids.json、atlas_1024.png、atlas_512.png
"""
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "blender", "out", "F2L_tex")
KD = os.path.join(OUT, "kids")

CRAYON = {"红": (222, 52, 44), "橙": (246, 140, 40), "黄": (250, 210, 40), "绿": (70, 170, 70), "深绿": (30, 110, 50),
          "蓝": (40, 110, 210), "天蓝": (110, 190, 240), "紫": (140, 80, 190), "粉": (240, 120, 170), "棕": (140, 90, 50),
          "黑": (40, 40, 40), "灰": (140, 140, 140), "白": (250, 250, 250)}
PAPERS = {"白纸": (250, 248, 240), "米黄卡纸": (246, 232, 196), "粉卡纸": (250, 214, 222), "浅蓝卡纸": (206, 228, 246),
          "浅绿卡纸": (214, 238, 208)}


class Kid:
    """一支「蜡笔」：线条抖动、粗细不匀、涂色出界、留白，最后压一层蜡笔颗粒。"""

    def __init__(self, w, h, paper, seed, water=False):
        self.w, self.h = w, h
        self.r = random.Random(seed)
        self.ink = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.ink)
        self.paper = paper
        self.water = water          # 水彩笔：线更顺、颜色更透

    def _j(self, p, a=None):
        a = a if a is not None else self.w * 0.006
        return (p[0] + self.r.uniform(-a, a), p[1] + self.r.uniform(-a, a))

    def line(self, pts, col, wd=None):
        wd = wd or self.r.randint(3, 6)
        c = CRAYON[col] + (230 if not self.water else 200,)
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
            n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 6))
            seg = [self._j((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n)) for t in range(n + 1)]
            self.d.line(seg, fill=c, width=wd, joint="curve")

    def poly(self, pts, col, closed=True):
        self.line(list(pts) + ([pts[0]] if closed else []), col)

    def circle(self, cx, cy, rx, ry=None, col="黑", n=28):
        ry = ry or rx
        pts = [(cx + rx * math.cos(2 * math.pi * i / n) * self.r.uniform(0.92, 1.08),
                cy + ry * math.sin(2 * math.pi * i / n) * self.r.uniform(0.92, 1.08)) for i in range(n)]
        self.poly(pts, col)
        return pts

    def fill(self, box, col, dens=0.75, over=0.08):
        """来回涂色：斜着来回划，会涂出边一点，也会漏白。box = (x0,y0,x1,y1)。"""
        x0, y0, x1, y1 = box
        ow, oh = (x1 - x0) * over, (y1 - y0) * over
        x0, y0, x1, y1 = x0 - ow * self.r.random(), y0 - oh * self.r.random(), x1 + ow * self.r.random(), y1 + oh * self.r.random()
        step = max(4, int(9 * (1.2 - dens)))
        c = CRAYON[col] + ((150, 200)[self.r.random() < 0.5] if not self.water else 120,)
        y = y0
        while y < y1:
            if self.r.random() < dens:
                xa = x0 + self.r.uniform(0, (x1 - x0) * 0.1)
                xb = x1 - self.r.uniform(0, (x1 - x0) * 0.1)
                self.d.line([self._j((xa, y)), self._j((xb, y + step * 1.5))], fill=c, width=self.r.randint(4, 7))
            y += step

    def fill_ellipse(self, cx, cy, rx, ry, col, dens=0.8):
        c = CRAYON[col] + (170,)
        yy = cy - ry
        while yy < cy + ry:
            t = (yy - cy) / ry
            hw = rx * math.sqrt(max(0.0, 1 - t * t)) * self.r.uniform(0.95, 1.12)
            if self.r.random() < dens:
                self.d.line([self._j((cx - hw, yy)), self._j((cx + hw, yy + 4))], fill=c, width=self.r.randint(4, 7))
            yy += 6

    def stick(self, x, y, s, col="黑", shirt="红"):
        """火柴人 / 圆脸小人：只画圆圈当头（不画五官以外的东西，不写字）。"""
        self.circle(x, y, s * 0.18, col=col, n=16)
        self.d.point([(x - s * 0.06, y - s * 0.02), (x + s * 0.06, y - s * 0.02)], fill=CRAYON["黑"] + (255,))
        self.line([(x - s * 0.07, y + s * 0.07), (x, y + s * 0.1), (x + s * 0.07, y + s * 0.07)], "黑", 2)
        self.line([(x, y + s * 0.18), (x, y + s * 0.6)], shirt, 5)
        self.line([(x - s * 0.25, y + s * 0.3), (x, y + s * 0.35), (x + s * 0.25, y + s * 0.28)], shirt, 4)
        self.line([(x, y + s * 0.6), (x - s * 0.15, y + s * 0.95)], col, 4)
        self.line([(x, y + s * 0.6), (x + s * 0.15, y + s * 0.95)], col, 4)

    def sun(self, x, y, r):
        self.fill_ellipse(x, y, r, r, "黄")
        self.circle(x, y, r, col="橙")
        for i in range(9):
            a = 2 * math.pi * i / 9 + self.r.uniform(-0.15, 0.15)
            self.line([(x + r * 1.25 * math.cos(a), y + r * 1.25 * math.sin(a)),
                       (x + r * 1.8 * math.cos(a), y + r * 1.8 * math.sin(a))], "橙", 4)

    def ground(self, col="绿"):
        y = self.h * self.r.uniform(0.8, 0.88)
        self.fill((0, y, self.w, self.h * 0.97), col, 0.7, 0.0)

    def sky_strip(self):
        self.fill((0, 0, self.w, self.h * 0.08), "天蓝", 0.6, 0.0)

    def done(self):
        """压蜡笔颗粒（纸纹把颜色打断）+ 水彩笔稍微晕开，合到纸上。"""
        a = self.ink.split()[3]
        grain = Image.effect_noise((self.w, self.h), 70).point(lambda v: 255 if v > (95 if not self.water else 60) else 0)
        a = Image.composite(a, Image.new("L", a.size, 0), grain)
        if self.water:
            a = a.filter(ImageFilter.GaussianBlur(0.8))
        ink = self.ink.copy()
        ink.putalpha(a)
        base = Image.new("RGBA", (self.w, self.h), PAPERS[self.paper] + (255,))
        tex = Image.effect_noise((self.w, self.h), 12).convert("RGBA")
        tex.putalpha(18)
        base = Image.alpha_composite(base, tex)
        return Image.alpha_composite(base, ink).convert("RGB")


# ---------------------------------------------------------------- 画什么（每个函数画一张主题，参数随机）
def castle(k):
    w, h, r = k.w, k.h, k.r
    k.sky_strip(); k.ground()
    bx0, bx1, by = w * 0.22, w * 0.78, h * 0.5
    k.fill((bx0, by, bx1, h * 0.84), r.choice(("灰", "紫", "粉")), 0.6)
    k.poly([(bx0, h * 0.84), (bx0, by), (bx1, by), (bx1, h * 0.84)], "黑", False)
    for tx in (bx0 - w * 0.06, bx1 + w * 0.06 - w * 0.12):
        k.fill((tx, h * 0.32, tx + w * 0.12, h * 0.84), "粉", 0.6)
        k.poly([(tx, h * 0.84), (tx, h * 0.32), (tx + w * 0.12, h * 0.32), (tx + w * 0.12, h * 0.84)], "黑", False)
        k.poly([(tx - w * 0.02, h * 0.32), (tx + w * 0.06, h * 0.16), (tx + w * 0.14, h * 0.32)], "蓝")
        k.line([(tx + w * 0.06, h * 0.16), (tx + w * 0.06, h * 0.08), (tx + w * 0.11, h * 0.1), (tx + w * 0.06, h * 0.12)], "红")
    k.fill((w * 0.44, h * 0.64, w * 0.56, h * 0.84), "棕", 0.9)
    k.sun(w * 0.86, h * 0.14, w * 0.06)


def fountain(k):
    w, h, r = k.w, k.h, k.r
    k.ground()
    k.fill_ellipse(w * 0.5, h * 0.75, w * 0.35, h * 0.07, "天蓝")
    k.circle(w * 0.5, h * 0.75, w * 0.35, h * 0.07, "蓝")
    k.fill((w * 0.46, h * 0.45, w * 0.54, h * 0.74), "灰", 0.8)
    for i in range(7):
        a = math.pi * (0.15 + 0.7 * i / 6)
        pts = [(w * 0.5 + w * 0.3 * math.cos(a) * t, h * 0.42 - h * 0.25 * math.sin(math.pi * t) + h * 0.3 * t) for t in
               (0, 0.25, 0.5, 0.75, 1.0)]
        k.line(pts, "天蓝", 3)
    for x in (0.1, 0.85):
        for j in range(3):
            k.circle(w * x + j * 12, h * 0.83, 9, col=r.choice(("红", "粉", "紫", "黄")), n=10)


def animal(k, kind):
    w, h, r = k.w, k.h, k.r
    k.ground(); k.sun(w * 0.15, h * 0.15, w * 0.06)
    col = {"羊驼": "白", "兔子": "白", "梅花鹿": "棕", "猫": "橙", "狗": "棕", "鱼": "橙"}[kind]
    line = "黑" if col == "白" else "棕"
    cx, cy = w * 0.5, h * 0.58
    if kind == "鱼":
        k.fill((0, h * 0.25, w, h * 0.95), "天蓝", 0.55, 0)
        for j in range(r.randint(3, 5)):
            fx, fy, s = r.uniform(0.2, 0.8) * w, r.uniform(0.35, 0.85) * h, r.uniform(0.05, 0.1) * w
            c = r.choice(("橙", "红", "黄"))
            k.fill_ellipse(fx, fy, s, s * 0.55, c); k.circle(fx, fy, s, s * 0.55, "黑", 14)
            k.poly([(fx + s, fy), (fx + s * 1.6, fy - s * 0.5), (fx + s * 1.6, fy + s * 0.5)], c)
        return
    k.fill_ellipse(cx, cy, w * 0.22, h * 0.1, col); k.circle(cx, cy, w * 0.22, h * 0.1, line)
    for dx in (-0.14, -0.06, 0.06, 0.14):
        k.line([(cx + w * dx, cy + h * 0.08), (cx + w * dx, cy + h * 0.22)], line, 5)
    neck = {"羊驼": 0.22, "梅花鹿": 0.15, "兔子": 0.04, "猫": 0.04, "狗": 0.05}[kind]
    hx, hy = cx + w * 0.2, cy - h * (0.08 + neck)
    if neck > 0.1:
        k.line([(cx + w * 0.16, cy - h * 0.05), (hx, hy)], line, 9)
    k.fill_ellipse(hx, hy, w * 0.08, h * 0.06, col); k.circle(hx, hy, w * 0.08, h * 0.06, line, 16)
    k.d.point([(hx + 4, hy - 3)], fill=(0, 0, 0, 255))
    if kind == "兔子":
        for dx in (-8, 8):
            k.circle(hx + dx, hy - h * 0.12, w * 0.018, h * 0.07, line, 12)
    elif kind in ("猫",):
        k.poly([(hx - 18, hy - 12), (hx - 12, hy - 34), (hx - 2, hy - 16)], line)
        k.poly([(hx + 2, hy - 16), (hx + 12, hy - 34), (hx + 18, hy - 12)], line)
    elif kind == "狗":
        k.circle(hx - 20, hy + 6, 10, 18, "棕", 12)
    elif kind == "梅花鹿":
        for dx in (-10, 10):
            k.line([(hx + dx, hy - 14), (hx + dx * 1.6, hy - 40), (hx + dx * 2.4, hy - 46)], "棕", 4)
        for j in range(7):
            k.circle(cx + r.uniform(-0.15, 0.15) * w, cy + r.uniform(-0.05, 0.04) * h, 5, col="白", n=8)
    elif kind == "羊驼":
        for dx in (-7, 7):
            k.line([(hx + dx, hy - 12), (hx + dx, hy - 28)], line, 5)
    if r.random() < 0.6:
        k.stick(w * 0.18, h * 0.5, h * 0.35, shirt=r.choice(("红", "蓝", "紫")))


def coaster(k):
    w, h, r = k.w, k.h, k.r
    k.ground(); k.sun(w * 0.85, h * 0.12, w * 0.05)
    pts = [(w * x, h * (0.75 - 0.5 * math.sin(math.pi * x * r.uniform(1.6, 2.4)) ** 2)) for x in [i / 14 for i in range(15)]]
    k.line(pts, "红", 7)
    k.line([(p[0], p[1] + 14) for p in pts], "红", 4)
    for p in pts[::2]:
        k.line([(p[0], p[1] + 14), (p[0], h * 0.84)], "灰", 3)
    for j in range(3):
        p = pts[4 + j]
        k.fill((p[0] - 14, p[1] - 22, p[0] + 14, p[1]), r.choice(("黄", "蓝", "绿")), 0.9)
        k.circle(p[0], p[1] - 30, 7, col="黑", n=10)


def rainforest(k):
    w, h, r = k.w, k.h, k.r
    k.fill((0, h * 0.55, w, h), "深绿", 0.55, 0)
    for i in range(6):
        x = r.uniform(0.05, 0.95) * w
        k.line([(x, h), (x + r.uniform(-20, 20), h * 0.45)], "棕", 8)
        for j in range(5):
            a = r.uniform(-2.8, -0.3)
            k.line([(x, h * 0.45), (x + 60 * math.cos(a), h * 0.45 + 60 * math.sin(a))], "绿", 6)
    for i in range(5):
        k.circle(r.uniform(0.1, 0.9) * w, r.uniform(0.6, 0.9) * h, 10, col=r.choice(("红", "粉", "橙", "紫")), n=8)
    k.line([(0, h * 0.5), (w, h * 0.5)], "天蓝", 4)            # 玻璃地板
    k.stick(w * 0.5, h * 0.12, h * 0.36, shirt="橙")


def piano(k):
    w, h, r = k.w, k.h, k.r
    body = [(w * 0.15, h * 0.4), (w * 0.85, h * 0.4), (w * 0.85, h * 0.5), (w * 0.6, h * 0.62), (w * 0.15, h * 0.62)]
    k.fill((w * 0.15, h * 0.4, w * 0.85, h * 0.62), r.choice(("黑", "白", "粉")), 0.7)
    k.poly(body, "黑")
    for i in range(10):
        x = w * (0.17 + 0.04 * i)
        k.line([(x, h * 0.62), (x, h * 0.7)], "黑", 3)
    for x in (0.2, 0.55, 0.8):
        k.line([(w * x, h * 0.62), (w * x, h * 0.85)], "黑", 6)
    for i in range(5):
        x, y = r.uniform(0.2, 0.8) * w, r.uniform(0.1, 0.3) * h
        k.circle(x, y, 8, col=r.choice(("紫", "蓝", "红")), n=8); k.line([(x + 8, y), (x + 8, y - 30)], "紫", 3)
    k.stick(w * 0.08, h * 0.45, h * 0.4, shirt="粉")


def pool(k):
    w, h, r = k.w, k.h, k.r
    k.fill((w * 0.08, h * 0.45, w * 0.92, h * 0.85), "天蓝", 0.8)
    for i, c in enumerate(("红", "橙", "黄", "绿", "蓝", "紫")):
        rr = w * (0.42 - i * 0.04)
        k.line([(w * 0.5 + rr * math.cos(math.pi + math.pi * t / 20), h * 0.45 + rr * 0.8 * math.sin(math.pi + math.pi * t / 20))
                for t in range(21)], c, 7)
    k.poly([(w * 0.08, h * 0.45), (w * 0.92, h * 0.45), (w * 0.92, h * 0.85), (w * 0.08, h * 0.85)], "蓝")
    for j in range(3):
        k.circle(r.uniform(0.2, 0.8) * w, r.uniform(0.55, 0.75) * h, 14, col="黑", n=12)


def garden(k):
    w, h, r = k.w, k.h, k.r
    k.ground(); k.sun(w * 0.8, h * 0.15, w * 0.07)
    for i in range(r.randint(5, 8)):
        x = w * (0.08 + 0.85 * i / 7) + r.uniform(-10, 10)
        top = h * r.uniform(0.45, 0.65)
        k.line([(x, h * 0.85), (x, top)], "绿", 4)
        c = r.choice(("红", "粉", "紫", "黄", "橙"))
        for a in range(5):
            aa = 2 * math.pi * a / 5
            k.fill_ellipse(x + 14 * math.cos(aa), top + 14 * math.sin(aa), 10, 10, c)
        k.circle(x, top, 7, col="黄", n=8)
    if r.random() < 0.5:
        k.stick(w * 0.5, h * 0.4, h * 0.38, shirt="绿")


def stairs(k):
    w, h, r = k.w, k.h, k.r
    for i in range(10):
        y = h * (0.9 - 0.08 * i)
        x = w * 0.5 + w * 0.25 * math.sin(i * 0.9)
        k.fill((x - w * 0.12, y - 8, x + w * 0.12, y + 8), "天蓝", 0.9)
        k.circle(x + r.uniform(-30, 30), y - 14, 7, col=r.choice(("红", "粉", "黄")), n=8)
    k.line([(w * 0.5, h * 0.95), (w * 0.5, h * 0.1)], "灰", 5)
    k.fill((w * 0.82, h * 0.1, w * 0.95, h * 0.95), "白", 0.3)
    k.poly([(w * 0.82, h * 0.1), (w * 0.95, h * 0.1), (w * 0.95, h * 0.95), (w * 0.82, h * 0.95)], "蓝")
    k.stick(w * 0.885, h * 0.45, h * 0.3, shirt="红")


def bed(k):
    w, h, r = k.w, k.h, k.r
    k.poly([(w * 0.15, h * 0.2), (w * 0.15, h * 0.9)], "棕", False); k.poly([(w * 0.85, h * 0.2), (w * 0.85, h * 0.9)], "棕", False)
    k.fill((w * 0.15, h * 0.35, w * 0.85, h * 0.45), "紫", 0.8)
    k.fill((w * 0.2, h * 0.68, w * 0.6, h * 0.72), "棕", 0.9)
    for i in range(6):
        k.circle(w * (0.65 + r.uniform(0, 0.15)), h * (0.6 + r.uniform(0, 0.25)), 16, col=r.choice(("粉", "黄", "橙", "棕")), n=12)
    k.stick(w * 0.45, h * 0.15, h * 0.22, shirt="蓝")


def night(k):
    w, h, r = k.w, k.h, k.r
    k.fill((0, 0, w, h * 0.7), "蓝", 0.85, 0)
    for i in range(r.randint(8, 13)):
        x, y, s = r.uniform(0.05, 0.95) * w, r.uniform(0.05, 0.6) * h, r.uniform(8, 18)
        k.poly([(x + s * math.cos(math.pi / 2 + i2 * math.pi * 4 / 5), y - s * math.sin(math.pi / 2 + i2 * math.pi * 4 / 5))
                for i2 in range(5)], "黄")
    k.fill_ellipse(w * 0.8, h * 0.18, 26, 26, "黄")
    k.ground()
    k.poly([(w * 0.3, h * 0.82), (w * 0.3, h * 0.6), (w * 0.4, h * 0.5), (w * 0.5, h * 0.6), (w * 0.5, h * 0.82)], "白", False)


THEMES = [("城堡和塔", castle), ("大喷泉", fountain), ("羊驼", lambda k: animal(k, "羊驼")),
          ("小兔子", lambda k: animal(k, "兔子")), ("梅花鹿", lambda k: animal(k, "梅花鹿")),
          ("小猫", lambda k: animal(k, "猫")), ("小狗", lambda k: animal(k, "狗")), ("鱼池", lambda k: animal(k, "鱼")),
          ("过山车", coaster), ("雨林玻璃地板", rainforest), ("钢琴", piano), ("彩虹泳池", pool), ("大花园", garden),
          ("玻璃旋转楼梯和电梯", stairs), ("双层床和玩偶沙发", bed), ("星星夜晚", night)]
SIZES = {"A4竖": (0.21, 0.297), "A4横": (0.297, 0.21), "A3横": (0.42, 0.297), "方形": (0.3, 0.3), "卡纸": (0.35, 0.25),
         "八开横": (0.39, 0.27), "四开横": (0.54, 0.39), "四开竖": (0.39, 0.54)}
WALL_SIZES = ["四开横"] * 5 + ["四开竖"] * 3 + ["八开横"] * 3 + ["A3横", "方形", "卡纸", "A4竖", "A4横"]   # 墙上大画纸多


def extras(k, n):
    """同主题第二、三张：随机加几样小东西，保证每张都不一样。"""
    w, h, r = k.w, k.h, k.r
    for _ in range(n):
        e = r.choice(("云", "爱心", "蝴蝶", "一家", "鸟"))
        x, y = r.uniform(0.1, 0.9) * w, r.uniform(0.08, 0.35) * h
        if e == "云":
            for dx in (-14, 0, 14):
                k.circle(x + dx, y, 14, col="天蓝", n=10)
        elif e == "爱心":
            c = r.choice(("红", "粉"))
            k.fill_ellipse(x, y, 12, 10, c)
            k.poly([(x - 14, y), (x, y + 20), (x + 14, y)], c)
        elif e == "蝴蝶":
            c = r.choice(("紫", "橙", "粉"))
            k.circle(x - 9, y, 9, col=c, n=8); k.circle(x + 9, y, 9, col=c, n=8); k.line([(x, y - 8), (x, y + 8)], "黑", 3)
        elif e == "一家":
            for j in range(r.randint(2, 4)):
                k.stick(w * (0.12 + 0.12 * j), h * 0.55, h * r.uniform(0.22, 0.32), shirt=r.choice(("红", "蓝", "绿", "粉")))
        else:
            k.line([(x - 12, y), (x, y + 6), (x + 12, y)], "黑", 3)


def make(i, theme, size, paper, water, unfinished=False, occ=0):
    sw, sh = SIZES[size]
    px = 512
    w, h = (px, int(px * sh / sw)) if sw >= sh else (int(px * sw / sh), px)
    k = Kid(w, h, paper, 1000 + i, water)
    THEMES[theme][1](k)
    if occ:
        extras(k, 1 + occ)
    img = k.done()
    if occ % 2 == 1:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    if unfinished:                                   # 没画完：右半边只有铅笔样的浅线
        blank = Image.new("RGB", (w // 2, h), PAPERS[paper])
        d = ImageDraw.Draw(blank)
        rr = random.Random(i)
        for j in range(6):
            d.line([(rr.randint(0, w // 2), rr.randint(0, h)), (rr.randint(0, w // 2), rr.randint(0, h))], fill=(170, 170, 170),
                   width=1)
        img.paste(blank, (w - w // 2, 0))
    return img, (sw, sh)


def main():
    os.makedirs(KD, exist_ok=True)
    rnd = random.Random(2026)
    items = []
    n_wall, n_table = 26, 6
    # 先每个主题各一张，再轮第二遍（第二遍加小东西并左右翻），墙上 26 张最多两张同主题
    t1 = list(range(len(THEMES)))
    t2 = list(range(len(THEMES)))
    rnd.shuffle(t1)
    rnd.shuffle(t2)
    themes = t1 + t2
    seen = {}
    for i in range(n_wall + n_table):
        th = themes[i]
        occ = seen.get(th, 0)
        seen[th] = occ + 1
        size = rnd.choice(WALL_SIZES) if i < n_wall else rnd.choice(("A4横", "A3横", "卡纸"))
        paper = rnd.choice(list(PAPERS)) if rnd.random() < 0.45 else "白纸"
        water = rnd.random() < 0.35
        unfinished = (i == n_wall + 2)
        img, (sw, sh) = make(i, th, size, paper, water, unfinished, occ)
        fn = "kid_%02d.png" % i
        img.save(os.path.join(KD, fn))
        items.append(dict(file=fn, theme=THEMES[th][0], size=size, w=sw, h=sh, paper=paper,
                          tool="水彩笔" if water else "蜡笔", unfinished=unfinished, px=list(img.size),
                          where="wall" if i < n_wall else "table"))
    # 网页图集 1024：左半莫奈两幅，右半 32 格孩子画（4×8，每格 128）
    at = Image.new("RGB", (1024, 1024), (240, 238, 232))
    rects = {}
    for key, fn, y0, hh in (("睡莲", "monet_water_lilies_1906.jpg", 0, 492), ("日出印象", "monet_impression_sunrise.jpg", 500, 398)):
        im = Image.open(os.path.join(OUT, fn)).convert("RGB").resize((512, hh))
        at.paste(im, (0, y0))
        rects[key] = [0, y0, 512, hh]
    for i, it in enumerate(items):
        cx, cy = 512 + (i % 4) * 128, (i // 4) * 128
        im = Image.open(os.path.join(KD, it["file"])).resize((124, 124))
        at.paste(im, (cx + 2, cy + 2))
        rects[it["file"]] = [cx + 2, cy + 2, 124, 124]
    at.save(os.path.join(OUT, "atlas_1024.png"))
    at.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, "atlas_512.png"))
    json.dump(dict(items=items, atlas_rects_px=rects, atlas_size=1024), open(os.path.join(KD, "kids.json"), "w",
                                                                             encoding="utf-8"), ensure_ascii=False, indent=1)
    print("孩子画 %d 张（墙 %d、桌 %d），主题：%s" % (len(items), n_wall, n_table,
                                              sorted(set(it["theme"] for it in items))))


main()

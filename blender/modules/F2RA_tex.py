# -*- coding: utf-8 -*-
"""F2RA_tex.py —— 妹妹房、主卧、两间卫生间用的贴图（本项目脚本自制 + 材质库贴图缩小调色）。
用法：python F2RA_tex.py   （要带 PIL、numpy 的 python）。产物写 ROOT/assets/r5/F2RA/，并写 来源.json。"""
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = os.path.join(ROOT, "assets", "textures")
OUT = os.path.join(ROOT, "assets", "r5", "F2RA")
os.makedirs(OUT, exist_ok=True)
FONT = next((f for f in __import__("glob").glob(
    "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/STFANGSO.ttf")), None) \
    or os.path.expanduser("~/Library/Fonts/NotoSansSC.ttf")
SRC = []          # 来源记录


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def save(im, name, q=86, note=""):
    p = os.path.join(OUT, name)
    im.convert("RGB").save(p, quality=q)
    SRC.append(dict(file=name, note=note))
    return p


def noise(w, h, scale, seed):
    """可平铺的值噪声 0..1（周期噪声：在小格上取随机，双三次放大，首尾相接）。"""
    rs = np.random.RandomState(seed)
    n = max(2, int(w / scale))
    g = rs.rand(n, n).astype(np.float32)
    g3 = np.tile(g, (3, 3))
    im = Image.fromarray((g3 * 255).astype(np.uint8)).resize((w * 3, h * 3), Image.BICUBIC)
    a = np.asarray(im, np.float32)[h:2 * h, w:2 * w] / 255.0
    return a


def fbm(w, h, base, seed, octaves=4):
    a = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        a += amp * noise(w, h, max(2, base / (2 ** o)), seed + o * 17)
        tot += amp
        amp *= 0.55
    return a / tot


def normal_from_height(hm, strength):
    dx = (np.roll(hm, -1, 1) - np.roll(hm, 1, 1)) * strength
    dy = (np.roll(hm, -1, 0) - np.roll(hm, 1, 0)) * strength
    nz = np.ones_like(hm)
    ln = np.sqrt(dx * dx + dy * dy + nz * nz)
    n = np.stack([-dx / ln, dy / ln, nz / ln], -1)          # OpenGL：绿朝上
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8), "RGB")


def gray_img(a):
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "L")


# ------------------------------------------------------------------ 可平铺画布
class Tile:
    def __init__(self, w, h, base):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w, h), rgb(base) + (255,))

    def paint(self, fn, x, y, pad):
        """fn(draw, x, y) 在透明图层画一个元素；超出边界的部分从另一边接回来。"""
        lay = Image.new("RGBA", (pad * 2, pad * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay, "RGBA")
        fn(d, pad, pad)
        for ox in (-self.w, 0, self.w):
            for oy in (-self.h, 0, self.h):
                px, py = int(x - pad + ox), int(y - pad + oy)
                if px + pad * 2 < 0 or py + pad * 2 < 0 or px > self.w or py > self.h:
                    continue
                self.im.alpha_composite(lay, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))


def ellipse_pts(cx, cy, a, b, ang, n=24):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + a * math.cos(t) * c - b * math.sin(t) * s, cy + a * math.cos(t) * s + b * math.sin(t) * c)
            for t in [2 * math.pi * i / n for i in range(n)]]


def leaf(d, x, y, L, ang, col, vein):
    c, s = math.cos(ang), math.sin(ang)
    pts_u, pts_d = [], []
    for i in range(13):
        u = i / 12
        hw = L * 0.22 * math.sin(math.pi * u) * (1 - 0.3 * u)
        px, py = x + c * L * u, y + s * L * u
        pts_u.append((px - s * hw, py + c * hw))
        pts_d.append((px + s * hw, py - c * hw))
    d.polygon(pts_u + pts_d[::-1], fill=col)
    d.line([(x, y), (x + c * L * 0.82, y + s * L * 0.82)], fill=vein, width=max(2, int(L * 0.025)))


def rose(d, x, y, R, pal, rnd):
    deep, mid, light = pal
    for i in range(7):
        a = 2 * math.pi * i / 7 + rnd.uniform(-0.2, 0.2)
        d.polygon(ellipse_pts(x + math.cos(a) * R * 0.52, y + math.sin(a) * R * 0.52, R * 0.55, R * 0.46, a), fill=light + (235,))
    for i in range(6):
        a = 2 * math.pi * i / 6 + 0.45 + rnd.uniform(-0.2, 0.2)
        d.polygon(ellipse_pts(x + math.cos(a) * R * 0.3, y + math.sin(a) * R * 0.3, R * 0.42, R * 0.34, a), fill=mid + (240,))
    d.polygon(ellipse_pts(x, y, R * 0.36, R * 0.34, 0), fill=deep + (245,))
    for i in range(3):
        r_ = R * (0.3 - i * 0.08)
        st = rnd.uniform(0, 360)
        d.arc([x - r_, y - r_, x + r_, y + r_], st, st + 230, fill=light + (230,), width=max(2, int(R * 0.05)))
    for i in range(7):
        a = 2 * math.pi * i / 7
        d.arc([x + math.cos(a) * R * 0.55 - R * 0.4, y + math.sin(a) * R * 0.55 - R * 0.4,
               x + math.cos(a) * R * 0.55 + R * 0.4, y + math.sin(a) * R * 0.55 + R * 0.4],
              math.degrees(a) - 55, math.degrees(a) + 55, fill=deep + (110,), width=max(2, int(R * 0.04)))


def daisy(d, x, y, R, petal, center, rnd):
    n = 11
    for i in range(n):
        a = 2 * math.pi * i / n + rnd.uniform(-0.1, 0.1)
        d.polygon(ellipse_pts(x + math.cos(a) * R * 0.55, y + math.sin(a) * R * 0.55, R * 0.46, R * 0.17, a), fill=petal + (245,),
                  outline=(214, 196, 180, 200))
    d.ellipse([x - R * 0.25, y - R * 0.25, x + R * 0.25, y + R * 0.25], fill=center + (255,))
    for i in range(10):
        px, py = x + rnd.uniform(-1, 1) * R * 0.15, y + rnd.uniform(-1, 1) * R * 0.15
        d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(176, 126, 44, 200))


def bird(d, x, y, S, body, wing, flip):
    f = -1 if flip else 1
    d.polygon([(x - f * S * 0.55, y + S * 0.02), (x - f * S * 1.25, y - S * 0.22), (x - f * S * 1.15, y + S * 0.18)], fill=wing)
    d.polygon(ellipse_pts(x, y, S * 0.65, S * 0.36, -0.18 * f), fill=body)
    d.ellipse([x + f * S * 0.45 - S * 0.25, y - S * 0.48, x + f * S * 0.45 + S * 0.25, y + S * 0.02], fill=body)
    d.polygon(ellipse_pts(x - f * S * 0.05, y - S * 0.06, S * 0.42, S * 0.18, 0.35 * f), fill=wing)
    d.polygon([(x + f * S * 0.68, y - S * 0.27), (x + f * S * 0.92, y - S * 0.2), (x + f * S * 0.68, y - S * 0.13)],
              fill=(201, 150, 60, 255))
    ex = x + f * S * 0.52
    d.ellipse([ex - S * 0.045, y - S * 0.32, ex + S * 0.045, y - S * 0.23], fill=(55, 45, 45, 255))
    d.polygon(ellipse_pts(x + f * S * 0.2, y + S * 0.1, S * 0.3, S * 0.14, -0.2 * f), fill=(247, 236, 224, 210))


def butterfly(d, x, y, S, c1, c2, ang):
    for sg in (-1, 1):
        a = ang + sg * 1.15
        d.polygon(ellipse_pts(x + math.cos(a) * S * 0.5, y + math.sin(a) * S * 0.5, S * 0.55, S * 0.38, a), fill=c1)
        a2 = ang + sg * 2.3
        d.polygon(ellipse_pts(x + math.cos(a2) * S * 0.35, y + math.sin(a2) * S * 0.35, S * 0.36, S * 0.25, a2), fill=c2)
        d.ellipse([x + math.cos(a) * S * 0.65 - S * 0.09, y + math.sin(a) * S * 0.65 - S * 0.09,
                   x + math.cos(a) * S * 0.65 + S * 0.09, y + math.sin(a) * S * 0.65 + S * 0.09], fill=(250, 240, 220, 220))
    d.line([(x - math.cos(ang) * S * 0.45, y - math.sin(ang) * S * 0.45), (x + math.cos(ang) * S * 0.45, y + math.sin(ang) * S * 0.45)],
           fill=(92, 66, 58, 255), width=max(3, int(S * 0.09)))


def wallpaper():
    """妹妹房手绘花草小鸟墙纸：奶白底，粉、薄荷、金点缀。一张 = 1.2 m。"""
    rnd = random.Random(11)
    W = 2048
    T = Tile(W, W, "#F6EFE1")
    greens = [rgb("#8DAE8A"), rgb("#A9CDB4"), rgb("#6F9474"), rgb("#B9D5C0")]
    pinks = [(rgb("#C96A7C"), rgb("#DF8D9A"), rgb("#F0B9BF")), (rgb("#D97D73"), rgb("#EBA392"), rgb("#F5C9B8")),
             (rgb("#B9688F"), rgb("#D38FB0"), rgb("#EDBFD2"))]
    # 藤蔓：几条弯枝，带叶
    for k in range(12):
        x0, y0 = rnd.uniform(0, W), rnd.uniform(0, W)
        heading = rnd.uniform(-math.pi, math.pi)

        def vine(d, cx, cy, x0=x0, y0=y0, heading=heading):
            x, y, h = cx, cy, heading
            pts = [(x, y)]
            for i in range(26):
                h += math.sin(i * 0.33 + k) * 0.13
                x += math.cos(h) * 20
                y += math.sin(h) * 20
                pts.append((x, y))
            d.line(pts, fill=rgb("#86A079") + (255,), width=7, joint="curve")
            for i in range(2, len(pts) - 1, 2):
                x1, y1 = pts[i]
                hh = math.atan2(pts[i + 1][1] - y1, pts[i + 1][0] - x1)
                for sg in (-1, 1) if i % 4 == 2 else (1 if i % 8 == 0 else -1,):
                    g = greens[(i + k) % 4]
                    leaf(d, x1, y1, 80 + 30 * math.sin(i), hh + sg * 0.85, g + (235,), rgb("#E7EFDD") + (170,))
            for i in (8, 18, 26):
                x1, y1 = pts[min(i, len(pts) - 1)]
                for j in range(5):
                    a = 2 * math.pi * j / 5
                    d.ellipse([x1 + math.cos(a) * 9 - 7, y1 + math.sin(a) * 9 - 7, x1 + math.cos(a) * 9 + 7, y1 + math.sin(a) * 9 + 7],
                              fill=rgb("#F3C3C8") + (245,))
                d.ellipse([x1 - 6, y1 - 6, x1 + 6, y1 + 6], fill=rgb("#C9A24A") + (255,))
        T.paint(vine, x0, y0, 640)
    # 花丛：抖动网格，保证匀
    cells = [(0.14, 0.18), (0.62, 0.1), (0.38, 0.47), (0.87, 0.43), (0.13, 0.68), (0.62, 0.73), (0.36, 0.92), (0.9, 0.93)]
    for i, (fx, fy) in enumerate(cells):
        x, y = fx * W + rnd.uniform(-40, 40), fy * W + rnd.uniform(-40, 40)
        R = rnd.uniform(122, 150) if i % 3 != 2 else rnd.uniform(94, 110)
        pal = pinks[i % 3]

        def cluster(d, cx, cy, R=R, pal=pal, i=i):
            for j in range(9):
                a = 2 * math.pi * j / 9 + i
                leaf(d, cx + math.cos(a) * R * 0.55, cy + math.sin(a) * R * 0.55, R * rnd.uniform(1.0, 1.45), a + rnd.uniform(-0.3, 0.3),
                     greens[(j + i) % 4] + (240,), rgb("#EDF2E2") + (150,))
            rose(d, cx, cy, R, pal, rnd)
            for j in range(2):
                a = rnd.uniform(0, 2 * math.pi)
                daisy(d, cx + math.cos(a) * R * 1.45, cy + math.sin(a) * R * 1.45, R * 0.42, rgb("#FFFAF2"), rgb("#D8A93F"), rnd)
            for j in range(3):
                a = rnd.uniform(0, 2 * math.pi)
                bx, by = cx + math.cos(a) * R * 1.75, cy + math.sin(a) * R * 1.75
                d.line([(cx + math.cos(a) * R, cy + math.sin(a) * R), (bx, by)], fill=rgb("#86A079") + (230,), width=4)
                d.polygon(ellipse_pts(bx, by, R * 0.17, R * 0.11, a), fill=pal[1] + (245,))
        T.paint(cluster, x, y, 460)
    # 小鸟和蝴蝶
    for (fx, fy, bc, wc, fl) in ((0.37, 0.2, "#86AFC9", "#5E89A8", False), (0.77, 0.26, "#E9A7A0", "#C97B78", True),
                                 (0.12, 0.44, "#E9C77B", "#B98F3E", True), (0.55, 0.54, "#86AFC9", "#5E89A8", True),
                                 (0.82, 0.69, "#A9CDB4", "#6F9474", False), (0.17, 0.9, "#E9A7A0", "#C97B78", False)):
        T.paint(lambda d, cx, cy, bc=bc, wc=wc, fl=fl: bird(d, cx, cy, 78, rgb(bc) + (255,), rgb(wc) + (255,), fl), fx * W, fy * W, 200)
    for i, (fx, fy) in enumerate(((0.25, 0.3), (0.73, 0.55), (0.5, 0.82), (0.93, 0.13), (0.05, 0.02), (0.47, 0.03))):
        c1 = [rgb("#D9B25A"), rgb("#E7A3B6"), rgb("#9DBFD6")][i % 3]
        T.paint(lambda d, cx, cy, c1=c1, i=i: butterfly(d, cx, cy, 54, c1 + (240,), tuple(min(255, v + 30) for v in c1) + (240,), -1.57 + (i % 3 - 1) * 0.5),
                fx * W, fy * W, 100)
    # 金点
    for i in range(520):
        x, y = rnd.uniform(0, W), rnd.uniform(0, W)
        r_ = rnd.choice((2, 2, 3, 4))
        T.paint(lambda d, cx, cy, r_=r_: d.ellipse([cx - r_, cy - r_, cx + r_, cy + r_], fill=rgb("#C9A24A") + (150,)), x, y, 8)
    im = T.im.convert("RGB").resize((1024, 1024), Image.LANCZOS)
    # 手绘的纸感
    a = np.asarray(im, np.float32)
    grain = (fbm(1024, 1024, 6, 3, 3) - 0.5) * 14 + (fbm(1024, 1024, 90, 5, 2) - 0.5) * 8
    a = np.clip(a + grain[..., None], 0, 255)
    save(Image.fromarray(a.astype(np.uint8)), "墙纸_花鸟_color.jpg", 88, "手绘花鸟墙纸（脚本自绘）")
    h = fbm(512, 512, 5, 21, 3)
    save(normal_from_height(h, 1.2), "纸纹_normal.jpg", 80, "纸纹法线（脚本自制）")
    save(gray_img(0.78 + (fbm(512, 512, 12, 22, 3) - 0.5) * 0.18), "纸纹_rough.jpg", 80, "纸纹粗糙度（脚本自制）")


def damask():
    """主卧香槟锦缎墙布：同色系对称花纹，半错位排列。一张 = 0.9 m。"""
    W = 2048
    base, fig, fig2 = rgb("#D6C29B"), rgb("#E8D9B7"), rgb("#C4AC80")
    mask = Image.new("L", (W, W), 0)
    mask2 = Image.new("L", (W, W), 0)

    def motif(cx, cy, S):
        for ox in (-W, 0, W):
            for oy in (-W, 0, W):
                x, y = cx + ox, cy + oy
                if x < -S * 2 or y < -S * 2 or x > W + S * 2 or y > W + S * 2:
                    continue
                d = ImageDraw.Draw(mask)
                d2 = ImageDraw.Draw(mask2)
                for sg in (-1, 1):
                    d.polygon(ellipse_pts(x + sg * S * 0.16, y - S * 0.62, S * 0.34, S * 0.13, -sg * 1.0), fill=255)
                    d.polygon(ellipse_pts(x + sg * S * 0.34, y - S * 0.25, S * 0.36, S * 0.15, -sg * 0.5), fill=255)
                    d.polygon(ellipse_pts(x + sg * S * 0.45, y + S * 0.12, S * 0.3, S * 0.12, sg * 0.25), fill=255)
                    d.arc([x + sg * S * 0.3 - S * 0.42, y + S * 0.1 - S * 0.02, x + sg * S * 0.3 + S * 0.42, y + S * 0.82],
                          20 if sg > 0 else 20, 340 if sg > 0 else 160, fill=255, width=int(S * 0.07))
                    d.polygon(ellipse_pts(x + sg * S * 0.22, y + S * 0.55, S * 0.28, S * 0.09, -sg * 0.9), fill=255)
                    d2.polygon(ellipse_pts(x + sg * S * 0.6, y - S * 0.52, S * 0.14, S * 0.06, -sg * 0.7), fill=255)
                    d2.polygon(ellipse_pts(x + sg * S * 0.7, y + S * 0.45, S * 0.16, S * 0.07, sg * 0.8), fill=255)
                d.polygon(ellipse_pts(x, y - S * 0.92, S * 0.2, S * 0.09, math.pi / 2), fill=255)
                for i in range(6):
                    a = i * math.pi / 3 + math.pi / 6
                    d.polygon(ellipse_pts(x + math.cos(a) * S * 0.13, y - S * 0.12 + math.sin(a) * S * 0.13, S * 0.14, S * 0.08, a), fill=255)
                d2.ellipse([x - S * 0.07, y - S * 0.19, x + S * 0.07, y - S * 0.05], fill=255)
                d.polygon([(x - S * 0.06, y), (x + S * 0.06, y), (x + S * 0.02, y + S * 0.8), (x - S * 0.02, y + S * 0.8)], fill=255)
                for i in range(5):
                    d2.ellipse([x - S * 0.035, y + S * (0.9 + i * 0.1) - S * 0.035, x + S * 0.035, y + S * (0.9 + i * 0.1) + S * 0.035],
                               fill=255)

    motif(W * 0.25, W * 0.25, W * 0.17)
    motif(W * 0.75, W * 0.75, W * 0.17)
    motif(W * 0.75, W * 0.25, W * 0.085)
    motif(W * 0.25, W * 0.75, W * 0.085)
    m1 = np.asarray(mask.filter(ImageFilter.GaussianBlur(1.4)).resize((1024, 1024), Image.LANCZOS), np.float32) / 255
    m2 = np.asarray(mask2.filter(ImageFilter.GaussianBlur(1.4)).resize((1024, 1024), Image.LANCZOS), np.float32) / 255
    a = np.array(base, np.float32)[None, None] * np.ones((1024, 1024, 3), np.float32)
    a = a * (1 - m1[..., None]) + np.array(fig, np.float32) * m1[..., None]
    a = a * (1 - m2[..., None]) + np.array(fig2, np.float32) * m2[..., None]
    silk = (noise(1024, 1024, 3, 31) - 0.5)
    silk = np.asarray(Image.fromarray(((silk + 0.5) * 255).astype(np.uint8)).resize((1024, 128)).resize((1024, 1024)), np.float32) / 255 - 0.5
    a = np.clip(a + silk[..., None] * 16 + (fbm(1024, 1024, 200, 33, 2) - 0.5)[..., None] * 9, 0, 255)
    save(Image.fromarray(a.astype(np.uint8)), "锦缎_香槟_color.jpg", 86, "香槟锦缎墙布（脚本自绘）")
    h = m1 * 0.7 + m2 * 0.7 + fbm(1024, 1024, 4, 34, 2) * 0.25
    save(normal_from_height(h, 1.6).resize((512, 512), Image.LANCZOS), "锦缎_normal.jpg", 80, "锦缎法线")
    r = 0.55 - m1 * 0.18 + (fbm(1024, 1024, 8, 35, 2) - 0.5) * 0.1
    save(gray_img(r).resize((512, 512), Image.LANCZOS), "锦缎_rough.jpg", 80, "锦缎粗糙度")


def lib(folder, suffix, size=512):
    p = os.path.join(LIB, folder, "%s_%s.jpg" % (folder, suffix))
    return Image.open(p).convert("RGB").resize((size, size), Image.LANCZOS)


def tint(img, col, contrast=1.0, mean=None):
    """按灰度起伏调色：平均亮度对到目标颜色。"""
    g = np.asarray(img.convert("L"), np.float32)
    m = g.mean()
    rel = 1 + (g / max(m, 1) - 1) * contrast
    a = np.clip(np.array(rgb(col), np.float32)[None, None] * rel[..., None], 0, 255)
    return Image.fromarray(a.astype(np.uint8))


def fabrics():
    lin = lib("rough_linen", "color", 512)
    for name, col in (("亚麻_白", "#F2EEE6"), ("亚麻_米", "#E8DCC4"), ("亚麻_粉", "#EDB9C0"), ("亚麻_浅粉", "#F6D8DA"),
                      ("亚麻_薄荷", "#B7DCC9"), ("亚麻_玫瑰", "#B9797C"), ("亚麻_鼠尾草", "#9DAE94"), ("亚麻_雾蓝", "#9FB6C8"),
                      ("亚麻_淡紫", "#C9B6D8"), ("亚麻_香槟", "#D9C193"), ("亚麻_深棕", "#6C5044"), ("亚麻_墨绿", "#4E6250"),
                      ("亚麻_藏青", "#394864"), ("亚麻_黑", "#35333A")):
        save(tint(lin, col, 0.9), name + "_color.jpg", 82, "rough_linen（Poly Haven CC0）缩小调色")
    save(lib("rough_linen", "normal_gl", 512), "亚麻_normal.jpg", 80, "rough_linen 法线缩小")
    save(lib("rough_linen", "rough", 256), "亚麻_rough.jpg", 80, "rough_linen 粗糙度缩小")
    vel = lib("velour_velvet", "color", 512)
    for name, col in (("丝绒_香槟", "#C9AA74"), ("丝绒_玫瑰灰", "#B68B8A"), ("丝绒_奶油", "#E6D7B8"), ("丝绒_鼠尾草", "#8FA390")):
        save(tint(vel, col, 0.55), name + "_color.jpg", 82, "velour_velvet（Poly Haven CC0）缩小调色")
    save(lib("velour_velvet", "normal_gl", 512), "丝绒_normal.jpg", 78, "velour_velvet 法线缩小")
    save(lib("velour_velvet", "rough", 256), "丝绒_rough.jpg", 78, "velour_velvet 粗糙度缩小")
    ted = lib("curly_teddy_natural", "color", 512)
    for name, col in (("羊羔绒_奶白", "#EFE7D8"), ("羊羔绒_粉", "#F0C9CB")):
        save(tint(ted, col, 0.8), name + "_color.jpg", 82, "curly_teddy_natural（Poly Haven CC0）缩小调色")
    save(lib("curly_teddy_natural", "normal_gl", 512), "羊羔绒_normal.jpg", 80, "curly_teddy 法线缩小")
    save(lib("curly_teddy_natural", "rough", 256), "羊羔绒_rough.jpg", 80, "curly_teddy 粗糙度缩小")


def woods_marble():
    for n, src in (("橡木地板", "laminate_floor"),):
        col = lib(src, "color", 1024)
        col = Image.fromarray(np.clip(np.asarray(col, np.float32) * np.array([1.07, 1.02, 0.96], np.float32), 0, 255).astype(np.uint8))
        save(col, n + "_color.jpg", 86, "laminate_floor（Poly Haven CC0）1K")
        save(lib(src, "normal_gl", 1024).resize((512, 512), Image.LANCZOS), n + "_normal.jpg", 80, "laminate_floor 法线")
        save(lib(src, "rough", 512), n + "_rough.jpg", 80, "laminate_floor 粗糙度")
    w = lib("smoked_walnut_veneer", "color", 512)
    save(w, "胡桃木_color.jpg", 84, "smoked_walnut_veneer（Poly Haven CC0）缩小")
    save(tint(lib("oak_veneer_01", "color", 512), "#C9A57A", 1.0), "浅橡木_color.jpg", 84, "oak_veneer_01 调色")
    save(lib("smoked_walnut_veneer", "normal_gl", 512), "胡桃木_normal.jpg", 80, "胡桃木法线")
    save(lib("smoked_walnut_veneer", "rough", 256), "胡桃木_rough.jpg", 80, "胡桃木粗糙度")
    mc = Image.open(os.path.join(LIB, "Marble012", "Marble012_color.jpg")).convert("RGB").resize((1024, 1024), Image.LANCZOS)
    mc = Image.blend(mc, Image.new("RGB", mc.size, rgb("#F4F1EC")), 0.55)
    save(mc, "大理石_color.jpg", 84, "ambientCG Marble012（CC0）1K，调亮偏暖")
    save(lib("Marble012", "normal_gl", 512), "大理石_normal.jpg", 78, "Marble012 法线")
    save(lib("Marble012", "rough", 256), "大理石_rough.jpg", 80, "Marble012 粗糙度")
    # 白漆木：刷痕
    h = np.asarray(Image.fromarray((noise(512, 64, 3, 41) * 255).astype(np.uint8)).resize((512, 512), Image.BICUBIC), np.float32) / 255
    h = h * 0.7 + fbm(512, 512, 6, 42, 2) * 0.3
    base = np.array(rgb("#F3EEE2"), np.float32) + ((fbm(512, 512, 120, 43, 2) - 0.5) * 12)[..., None] + ((h - 0.5) * 8)[..., None]
    save(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)), "白漆木_color.jpg", 84, "白漆木器（脚本自制）")
    save(normal_from_height(h, 1.0).resize((256, 256), Image.LANCZOS), "白漆木_normal.jpg", 80, "漆面刷痕法线")
    save(gray_img(0.36 + (fbm(256, 256, 20, 44, 3) - 0.5) * 0.16), "白漆木_rough.jpg", 80, "漆面粗糙度")
    # 抹灰
    h = fbm(512, 512, 14, 45, 4)
    base = np.array(rgb("#F5F1E8"), np.float32) + ((fbm(512, 512, 160, 46, 2) - 0.5) * 10)[..., None]
    save(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)), "抹灰_color.jpg", 84, "抹灰（脚本自制）")
    save(normal_from_height(h, 2.2).resize((256, 256), Image.LANCZOS), "抹灰_normal.jpg", 80, "抹灰法线")
    save(gray_img(0.85 + (fbm(256, 256, 20, 47, 3) - 0.5) * 0.12), "抹灰_rough.jpg", 80, "抹灰粗糙度")
    # 毛巾
    h = fbm(256, 256, 5, 48, 2)
    for n, col in (("毛巾_白", "#F4F0E8"), ("毛巾_粉", "#F2CDD0"), ("毛巾_灰", "#CFC6BA")):
        a = np.array(rgb(col), np.float32) * (0.92 + h[..., None] * 0.16)
        save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), n + "_color.jpg", 82, "毛巾（脚本自制）")
    save(normal_from_height(h, 4.0), "毛巾_normal.jpg", 80, "毛巾毛圈法线")


def tiles(name, size_m, nx, ny, col, grout, gw, bond=False, seed=51, bevel=10):
    W = 1024
    hm = Image.new("L", (W, W), 0)
    d = ImageDraw.Draw(hm)
    cw, ch = W / nx, W / ny
    cols = Image.new("RGB", (W, W), rgb(grout))
    dc = ImageDraw.Draw(cols)
    rnd = random.Random(seed)
    for j in range(ny):
        off = (cw / 2) if (bond and j % 2) else 0
        for i in range(-1, nx + 1):
            x0, y0 = i * cw + off + gw / 2, j * ch + gw / 2
            x1, y1 = x0 + cw - gw, y0 + ch - gw
            v = rnd.uniform(-9, 9)
            dc.rounded_rectangle([x0, y0, x1, y1], 6, fill=tuple(int(max(0, min(255, c + v))) for c in rgb(col)))
            d.rounded_rectangle([x0, y0, x1, y1], 8, fill=255)
    hm = hm.filter(ImageFilter.GaussianBlur(bevel / 2))
    h = np.asarray(hm, np.float32) / 255 + (fbm(W, W, 200, seed + 1, 2) - 0.5) * 0.12
    a = np.asarray(cols, np.float32) + ((fbm(W, W, 60, seed + 2, 3) - 0.5) * 10)[..., None]
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), name + "_color.jpg", 86, "瓷砖（脚本自制），一张 %.2f m" % size_m)
    save(normal_from_height(h, 5.0).resize((512, 512), Image.LANCZOS), name + "_normal.jpg", 82, "瓷砖缝法线")
    ro = 0.16 + (1 - np.clip(np.asarray(hm, np.float32) / 255, 0, 1)) * 0.6 + (fbm(W, W, 30, seed + 3, 2) - 0.5) * 0.06
    save(gray_img(ro).resize((512, 512), Image.LANCZOS), name + "_rough.jpg", 80, "瓷砖粗糙度")


def rug_round():
    """妹妹房厚圆地毯：俯视一张（直径铺满），奶白底、粉和薄荷花瓣、金边点。"""
    W = 1024
    rnd = random.Random(61)
    im = Image.new("RGB", (W, W), rgb("#F4ECDD"))
    d = ImageDraw.Draw(im)
    c = W / 2

    def ring(r, col, w):
        d.ellipse([c - r, c - r, c + r, c + r], outline=rgb(col), width=w)
    d.ellipse([c - 510, c - 510, c + 510, c + 510], fill=rgb("#EFC3C6"))
    for i in range(40):
        a = 2 * math.pi * i / 40
        d.ellipse([c + math.cos(a) * 448 - 36, c + math.sin(a) * 448 - 36, c + math.cos(a) * 448 + 36, c + math.sin(a) * 448 + 36],
                  fill=rgb("#F4ECDD"))
    d.ellipse([c - 448, c - 448, c + 448, c + 448], fill=rgb("#F4ECDD"))
    ring(408, "#BEDCCB", 26)
    ring(372, "#D6B66A", 7)
    for i in range(16):
        a = 2 * math.pi * i / 16
        x, y = c + math.cos(a) * 320, c + math.sin(a) * 320
        col = ("#E69AA6", "#A9CFBB", "#F3C9A8", "#C9B6D8")[i % 4]
        for j in range(5):
            b = 2 * math.pi * j / 5 + a
            d.ellipse([x + math.cos(b) * 17 - 17, y + math.sin(b) * 17 - 17, x + math.cos(b) * 17 + 17, y + math.sin(b) * 17 + 17],
                      fill=rgb(col))
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=rgb("#D6B66A"))
    for i in range(8):
        a = 2 * math.pi * i / 8
        d.polygon(ellipse_pts(c + math.cos(a) * 135, c + math.sin(a) * 135, 120, 52, a, 32), fill=rgb("#EDAFB7" if i % 2 == 0 else "#F5CFD2"))
    for i in range(8):
        a = 2 * math.pi * i / 8 + math.pi / 8
        d.polygon(ellipse_pts(c + math.cos(a) * 200, c + math.sin(a) * 200, 58, 22, a, 24), fill=rgb("#A9CFBB"))
    d.ellipse([c - 62, c - 62, c + 62, c + 62], fill=rgb("#D6B66A"))
    d.ellipse([c - 42, c - 42, c + 42, c + 42], fill=rgb("#FFF3D9"))
    pile = fbm(W, W, 6, 62, 2)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(2.2)), np.float32) * (0.9 + pile[..., None] * 0.2)
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), "地毯_妹妹_color.jpg", 84, "妹妹房花形圆地毯（脚本自绘）")


def rug_master():
    """主卧欧式花毯：奶油底、玫瑰与鼠尾草绿卷草、深色边框。一张 = 整块地毯。"""
    W = 1024
    rnd = random.Random(71)
    T = Tile(W, W, "#E9DDC2")
    d = ImageDraw.Draw(T.im, "RGBA")
    c = W / 2
    d.rectangle([0, 0, W - 1, W - 1], fill=rgb("#8E5F62") + (255,))
    d.rectangle([28, 28, W - 29, W - 29], fill=rgb("#C9AF78") + (255,))
    d.rectangle([40, 40, W - 41, W - 41], fill=rgb("#5F6F62") + (255,))
    d.rectangle([118, 118, W - 119, W - 119], fill=rgb("#C9AF78") + (255,))
    d.rectangle([130, 130, W - 131, W - 131], fill=rgb("#EBE0C6") + (255,))
    for side in range(4):
        for i in range(11):
            t = 80 + i * (W - 160) / 10
            x, y = [(t, 79), (W - 79, t), (t, W - 79), (79, t)][side]
            rose(d, x, y, 22, (rgb("#A9646C"), rgb("#C98A8C"), rgb("#E3B7B0")), rnd)
            for sg in (-1, 1):
                ang = (0 if side in (0, 2) else math.pi / 2) + (math.pi if sg < 0 else 0)
                leaf(d, x + math.cos(ang) * 24, y + math.sin(ang) * 24, 34, ang + 0.35, rgb("#B5C3A6") + (240,), rgb("#EBE0C6") + (160,))
    for r_, col, w in ((250, "#C9AF78", 7), (234, "#A9646C", 4)):
        d.ellipse([c - r_, c - r_ * 1.0, c + r_, c + r_ * 1.0], outline=rgb(col) + (255,), width=w)
    for i in range(12):
        a = 2 * math.pi * i / 12
        x, y = c + math.cos(a) * 190, c + math.sin(a) * 190
        leaf(d, x, y, 62, a + 1.9, rgb("#8FA38A") + (245,), rgb("#EBE0C6") + (160,))
        leaf(d, x, y, 62, a - 1.9, rgb("#A8B89C") + (245,), rgb("#EBE0C6") + (160,))
        rose(d, x, y, 30, (rgb("#A9646C"), rgb("#C98A8C"), rgb("#E3B7B0")), rnd)
    for i in range(8):
        a = 2 * math.pi * i / 8 + 0.39
        leaf(d, c + math.cos(a) * 45, c + math.sin(a) * 45, 95, a, rgb("#8FA38A") + (245,), rgb("#EBE0C6") + (160,))
    rose(d, c, c, 82, (rgb("#99565F"), rgb("#BE7A80"), rgb("#E0AEA8")), rnd)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = c + sx * 300, c + sy * 300
            for j in range(5):
                a = math.atan2(sy, sx) + math.pi + (j - 2) * 0.55
                leaf(d, x, y, 90 - abs(j - 2) * 12, a, rgb("#8FA38A" if j % 2 else "#A8B89C") + (240,), rgb("#EBE0C6") + (160,))
            rose(d, x, y, 44, (rgb("#A9646C"), rgb("#C98A8C"), rgb("#E3B7B0")), rnd)
    pile = fbm(W, W, 4, 72, 2)
    wear = fbm(W, W, 220, 73, 3)
    a = np.asarray(T.im.convert("RGB").filter(ImageFilter.GaussianBlur(1.2)), np.float32)
    a = a * (0.9 + pile[..., None] * 0.2)
    a = a * (1 - (wear[..., None] - 0.4).clip(0, 1) * 0.18) + np.array(rgb("#E9DDC2"), np.float32) * ((wear[..., None] - 0.4).clip(0, 1) * 0.18)
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), "地毯_主卧_color.jpg", 84, "主卧花毯（脚本自绘）")
    h = fbm(512, 512, 5, 74, 2)
    save(normal_from_height(h, 3.5), "地毯_normal.jpg", 80, "地毯绒面法线")
    save(gray_img(0.93 + (fbm(256, 256, 20, 75, 2) - 0.5) * 0.08), "地毯_rough.jpg", 80, "地毯粗糙度")


def stripes():
    """帐篷帆布：奶白和粉的宽细条。一张 = 0.4 m。"""
    W = 512
    a = np.zeros((W, W, 3), np.float32)
    a[:] = rgb("#F5ECDC")
    for x0, x1, col in ((0, 120, "#E9AEB6"), (132, 142, "#D9B45F"), (256, 376, "#F5ECDC"), (388, 398, "#A9CDB9"), (430, 512, "#F3CFD2")):
        a[:, x0:x1] = rgb(col)
    lin = np.asarray(lib("rough_linen", "color", 512).convert("L"), np.float32)
    a *= (1 + (lin / lin.mean() - 1) * 0.7)[..., None]
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), "帆布条纹_color.jpg", 84, "帐篷条纹帆布（脚本自绘 + rough_linen 织纹）")


def bedding_print():
    """小床床品：奶白底碎花小玫瑰。一张 = 0.4 m。"""
    rnd = random.Random(81)
    T = Tile(1024, 1024, "#F6F1E6")
    for i, (fx, fy) in enumerate(((0.12, 0.14), (0.55, 0.08), (0.34, 0.4), (0.8, 0.34), (0.1, 0.62), (0.57, 0.62), (0.3, 0.86), (0.82, 0.84))):
        x, y = fx * 1024 + rnd.uniform(-25, 25), fy * 1024 + rnd.uniform(-25, 25)

        def f(d, cx, cy, i=i):
            for j in range(3):
                leaf(d, cx, cy, 64, i + j * 2.1, rgb("#9DBDA2") + (235,), rgb("#E7EFDD") + (150,))
            rose(d, cx, cy, 34, (rgb("#CF7686"), rgb("#E598A3"), rgb("#F3C3C8")), rnd)
        T.paint(f, x, y, 120)
    for i in range(160):
        x, y = rnd.uniform(0, 1024), rnd.uniform(0, 1024)
        T.paint(lambda d, cx, cy: d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=rgb("#A9CDB4") + (200,)), x, y, 10)
    lin = np.asarray(lib("rough_linen", "color", 1024).convert("L"), np.float32)
    a = np.asarray(T.im.convert("RGB"), np.float32) * (1 + (lin / lin.mean() - 1) * 0.45)[..., None]
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS), "碎花布_color.jpg", 86, "碎花床品（脚本自绘）")


def knit():
    W = 512
    h = Image.new("L", (W, W), 90)
    d = ImageDraw.Draw(h)
    for i in range(16):
        x = i * 32 + 16
        for j in range(-1, 33):
            y = j * 16
            for sg in (-1, 1):
                d.polygon(ellipse_pts(x + sg * 7, y + 8, 14, 6, sg * 1.05, 16), fill=230)
    hm = np.asarray(h.filter(ImageFilter.GaussianBlur(2.0)), np.float32) / 255
    for name, col in (("针织_玫瑰", "#BC8280"), ("针织_奶油", "#E4D4B4")):
        a = np.array(rgb(col), np.float32) * (0.72 + hm[..., None] * 0.4) + ((fbm(W, W, 40, 91, 2) - 0.5) * 14)[..., None]
        save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), name + "_color.jpg", 82, "针织（脚本自制），一张 0.25 m")
    save(normal_from_height(hm, 3.0), "针织_normal.jpg", 80, "针织法线")


def castle_skins():
    """城堡娃娃屋：小石块墙和蓝灰鱼鳞瓦。"""
    W = 512
    rnd = random.Random(95)
    im = Image.new("RGB", (W, W), rgb("#CDBF9F"))
    d = ImageDraw.Draw(im)
    for j in range(16):
        x = -(j % 2) * 24
        while x < W:
            w = rnd.choice((44, 52, 60))
            v = rnd.uniform(-10, 10)
            d.rounded_rectangle([x + 2, j * 32 + 2, x + w - 2, j * 32 + 30], 4,
                                fill=tuple(int(max(0, min(255, c + v))) for c in rgb("#E9DDBF")))
            x += w
    a = np.asarray(im, np.float32) + ((fbm(W, W, 14, 96, 3) - 0.5) * 18)[..., None]
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), "城堡石_color.jpg", 84, "娃娃屋石墙（脚本自绘），一张 0.3 m")
    im = Image.new("RGB", (W, W), rgb("#56708C"))
    d = ImageDraw.Draw(im)
    for j in range(16, -2, -1):
        for i in range(-1, 17):
            x, y = i * 32 + (j % 2) * 16, j * 32
            v = rnd.uniform(-16, 16)
            d.pieslice([x, y - 8, x + 32, y + 40], 0, 180, fill=tuple(int(max(0, min(255, c + v))) for c in rgb("#6F8AA8")),
                       outline=rgb("#4A627D"))
            d.rectangle([x, y - 8, x + 32, y + 16], fill=tuple(int(max(0, min(255, c + v))) for c in rgb("#6F8AA8")))
    save(im, "城堡瓦_color.jpg", 84, "娃娃屋瓦顶（脚本自绘），一张 0.3 m")


def crayon_line(d, pts, col, w, rnd, jitter=2.2):
    for k in range(3):
        q = [(x + rnd.uniform(-jitter, jitter), y + rnd.uniform(-jitter, jitter)) for x, y in pts]
        d.line(q, fill=col + (150,), width=w, joint="curve")


def crayon_fill(d, box, col, rnd, n=120, ang=0.7):
    x0, y0, x1, y1 = box
    for i in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        L = rnd.uniform(14, 34)
        ex, ey = x + math.cos(ang) * L, y - math.sin(ang) * L
        d.line([(x, y), (min(x1, max(x0, ex)), min(y1, max(y0, ey)))], fill=col + (90,), width=5)


def resample(pts, step=18):
    out = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / step))
        out += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
    out.append(pts[-1])
    return out


def drawing():
    """孩子手画的城堡图纸（蜡笔风）+「送给爸爸妈妈」的卡片。不画人脸、不写真名。"""
    rnd = random.Random(101)
    W, H = 1200, 850
    paper = np.array(rgb("#FBF8EF"), np.float32) + ((fbm(1200, 1200, 5, 102, 3)[:H, :] - 0.5) * 14)[..., None]
    im = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8)).convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    ink, red, blue, pink, green, yellow = rgb("#5B4A45"), rgb("#D9534F"), rgb("#4F7FBF"), rgb("#E88AA0"), rgb("#5FA05A"), rgb("#F0B93A")
    # 草地、太阳、云
    crayon_fill(d, (30, 700, W - 30, 800), green, rnd, 650, 1.2)
    crayon_line(d, resample([(30, 705), (W - 30, 700)]), green, 8, rnd)
    for i in range(14):
        a = 2 * math.pi * i / 14
        crayon_line(d, resample([(1050 + math.cos(a) * 70, 130 + math.sin(a) * 70), (1050 + math.cos(a) * 110, 130 + math.sin(a) * 110)]), yellow, 9, rnd)
    crayon_fill(d, (995, 75, 1105, 185), yellow, rnd, 200)
    d.ellipse([990, 70, 1110, 190], outline=yellow + (255,), width=8)
    for cx in (90, 1180 - 420):
        for dx, r_ in ((0, 40), (45, 52), (95, 36)):
            d.arc([cx + dx - r_, 110 - r_, cx + dx + r_, 110 + r_], 160, 380, fill=blue + (200,), width=6)
    # 城堡：中间钟楼 + 两翼 + 两座圆塔
    def box(x0, y0, x1, y1, col):
        crayon_fill(d, (x0, y0, x1, y1), col, rnd, int((x1 - x0) * (y1 - y0) / 320))
        crayon_line(d, resample([(x0, y1), (x0, y0), (x1, y0), (x1, y1), (x0, y1)]), ink, 6, rnd)

    def roof(x0, x1, y, top, col):
        for i in range(int((x1 - x0) / 7)):
            u = i / ((x1 - x0) / 7)
            x = x0 + (x1 - x0) * u
            yt = y - (y - top) * (1 - abs(2 * u - 1))
            d.line([(x, y), (x + 6, yt + 6)], fill=col + (110,), width=6)
        crayon_line(d, resample([(x0, y), ((x0 + x1) / 2, top), (x1, y), (x0, y)]), ink, 6, rnd)

    def flag(x, y, col):
        crayon_line(d, resample([(x, y), (x, y - 62)]), ink, 5, rnd)
        d.polygon([(x, y - 62), (x + 46, y - 48), (x, y - 34)], fill=col + (230,))
    stone = rgb("#E8C9A0")
    box(330, 450, 870, 700, stone)
    box(500, 300, 700, 700, stone)
    box(230, 380, 340, 700, stone)
    box(860, 380, 970, 700, stone)
    roof(215, 355, 380, 225, blue)
    roof(845, 985, 380, 225, blue)
    roof(485, 715, 300, 170, red)
    roof(330, 500, 450, 380, blue)
    roof(700, 870, 450, 380, blue)
    flag(285, 225, red)
    flag(915, 225, pink)
    flag(600, 170, yellow)
    d.ellipse([565, 330, 635, 400], fill=(255, 255, 255, 230), outline=ink + (255,), width=7)
    crayon_line(d, [(600, 365), (600, 342)], ink, 5, rnd, 1)
    crayon_line(d, [(600, 365), (620, 372)], ink, 5, rnd, 1)
    for wx, wy in ((265, 430), (265, 530), (895, 430), (895, 530), (380, 500), (440, 500), (730, 500), (790, 500), (380, 590), (440, 590),
                   (730, 590), (790, 590), (540, 450), (625, 450)):
        d.pieslice([wx, wy - 18, wx + 38, wy + 20], 180, 360, fill=yellow + (220,))
        d.rectangle([wx, wy, wx + 38, wy + 40], fill=yellow + (200,))
        crayon_line(d, resample([(wx, wy + 40), (wx, wy), (wx + 38, wy), (wx + 38, wy + 40), (wx, wy + 40)]), ink, 4, rnd, 1.4)
    d.pieslice([555, 565, 645, 660], 180, 360, fill=rgb("#8A5A3C") + (240,))
    d.rectangle([555, 612, 645, 700], fill=rgb("#8A5A3C") + (230,))
    crayon_line(d, resample([(600, 570), (600, 700)]), ink, 4, rnd)
    # 喷泉、花、爱心、树
    for i in range(36):
        x = rnd.uniform(50, W - 50)
        if 520 < x < 690:
            continue
        y = rnd.uniform(720, 790)
        col = rnd.choice((red, pink, yellow, blue))
        for j in range(5):
            a = 2 * math.pi * j / 5
            d.ellipse([x + math.cos(a) * 8 - 6, y + math.sin(a) * 8 - 6, x + math.cos(a) * 8 + 6, y + math.sin(a) * 8 + 6], fill=col + (230,))
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=yellow + (255,))
    for tx in (110, 1100):
        box(tx - 14, 600, tx + 14, 700, rgb("#A0714B"))
        for dx, dy, r_ in ((-35, 580, 45), (35, 580, 45), (0, 540, 55)):
            crayon_fill(d, (tx + dx - r_, dy - r_, tx + dx + r_, dy + r_), green, rnd, 130)
            d.arc([tx + dx - r_, dy - r_, tx + dx + r_, dy + r_], 0, 360, fill=green + (230,), width=6)

    def heart(x, y, s, col):
        pts = []
        for i in range(40):
            t = 2 * math.pi * i / 40
            pts.append((x + s * 16 * math.sin(t) ** 3 / 16, y - s * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16))
        d.polygon(pts, fill=col + (215,))
    heart(160, 300, 45, pink)
    heart(760, 180, 34, red)
    heart(1090, 320, 28, pink)
    font = ImageFont.truetype(FONT, 64)
    font_s = ImageFont.truetype(FONT, 46)

    def write(txt, x, y, f, col):
        for ch in txt:
            ly = Image.new("RGBA", (110, 110), (0, 0, 0, 0))
            ImageDraw.Draw(ly).text((20, 14), ch, font=f, fill=col + (255,), stroke_width=1, stroke_fill=col + (255,))
            ly = ly.rotate(rnd.uniform(-7, 7), Image.BICUBIC)
            lay.alpha_composite(ly, (int(x), int(y + rnd.uniform(-4, 4))))
            x += f.size * 0.95
    write("我设计的城堡", 330, 24, font, rgb("#B0435A"))
    write("大花园在后面", 70, 800 - 14, font_s, green)
    im.alpha_composite(lay)
    save(im.convert("RGB").resize((768, 544), Image.LANCZOS), "城堡图纸_color.jpg", 90, "孩子画风的城堡图纸（脚本自绘）")
    # 卡片
    W, H = 640, 460
    paper = np.array(rgb("#FCEFE6"), np.float32) + ((fbm(1024, 1024, 5, 103, 3)[:H, :W] - 0.5) * 12)[..., None]
    im = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8)).convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    d.rounded_rectangle([16, 16, W - 17, H - 17], 22, outline=rgb("#C9A24A") + (255,), width=7)
    heart(W / 2, 112, 56, red)
    heart(W / 2 - 110, 140, 26, pink)
    heart(W / 2 + 110, 140, 26, pink)
    f1 = ImageFont.truetype(FONT, 92)
    x = (W - 6 * 92 * 0.95) / 2
    for ch in "送给爸爸妈妈":
        ly = Image.new("RGBA", (130, 130), (0, 0, 0, 0))
        ImageDraw.Draw(ly).text((19, 14), ch, font=f1, fill=rgb("#B03A55") + (255,), stroke_width=3, stroke_fill=rgb("#B03A55") + (255,))
        ly = ly.rotate(rnd.uniform(-8, 8), Image.BICUBIC)
        lay.alpha_composite(ly, (int(x - 10), int(205 + rnd.uniform(-6, 6))))
        x += 92 * 0.95
    for i in range(9):
        fx = 70 + i * 62
        col = (red, pink, yellow, blue)[i % 4]
        d.line([(fx, 420), (fx, 385)], fill=green + (255,), width=6)
        for j in range(5):
            a = 2 * math.pi * j / 5
            d.ellipse([fx + math.cos(a) * 11 - 9, 378 + math.sin(a) * 11 - 9, fx + math.cos(a) * 11 + 9, 378 + math.sin(a) * 11 + 9], fill=col + (235,))
        d.ellipse([fx - 6, 372, fx + 6, 384], fill=yellow + (255,))
    im.alpha_composite(lay)
    save(im.convert("RGB").resize((512, 368), Image.LANCZOS), "送爸妈卡片_color.jpg", 92, "「送给爸爸妈妈」卡片（脚本自绘）")


def clock_face_and_prints():
    """娃娃屋里房间墙纸（三种小图案），一张三联。"""
    W = 512
    rnd = random.Random(111)
    im = Image.new("RGB", (W, W), rgb("#F4E4DA"))
    d = ImageDraw.Draw(im)
    bands = (("#F4DCE0", "#D9909E"), ("#D8EBDD", "#7FAE8C"), ("#DCE7F4", "#7C9FC6"), ("#F6EBC8", "#C9A24A"))
    for i, (bg, fg) in enumerate(bands):
        x0, x1 = i * W // 4, (i + 1) * W // 4
        d.rectangle([x0, 0, x1, W], fill=rgb(bg))
        for y in range(12, W, 36):
            for x in range(x0 + 14 + (y // 36 % 2) * 16, x1 - 6, 34):
                for j in range(5):
                    a = 2 * math.pi * j / 5
                    d.ellipse([x + math.cos(a) * 5 - 4, y + math.sin(a) * 5 - 4, x + math.cos(a) * 5 + 4, y + math.sin(a) * 5 + 4], fill=rgb(fg))
    save(im, "娃娃屋房间_color.jpg", 84, "娃娃屋房间墙纸（脚本自绘）")


def main():
    wallpaper()
    damask()
    fabrics()
    woods_marble()
    tiles("粉瓷砖", 0.8, 4, 8, "#F4D5D8", "#FBF7F2", 7, True, 52, 14)
    tiles("防滑砖", 0.6, 6, 6, "#E9E2D6", "#BFB4A6", 8, False, 56, 8)
    rug_round()
    rug_master()
    stripes()
    bedding_print()
    knit()
    castle_skins()
    drawing()
    clock_face_and_prints()
    json.dump(dict(说明="本目录贴图由 blender/modules/F2RA_tex.py 生成：脚本自绘的归本项目；标了 Poly Haven / ambientCG 的是库里 CC0 贴图缩小调色。",
                   许可="CC0 / 本项目自制", 用在="F2RA 妹妹房、主卧、两间卫生间", 文件=SRC),
              open(os.path.join(OUT, "来源.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print("贴图 %d 张，共 %.1f MB" % (len(SRC), tot / 1e6))


if __name__ == "__main__":
    main()

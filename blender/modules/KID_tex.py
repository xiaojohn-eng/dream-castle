# -*- coding: utf-8 -*-
"""
KID_tex.py —— 孩子圆明园房的自绘贴图图集（系统 python3 + PIL 跑，不用 Blender）

一张 2048×2048 JPG，五块（UV 原点在左下）：
  壁画   福海楼阁（金碧山水，群青+金+朱红，不用绿）  UV x0-1,     y0-0.5
  青花砖 一块 15 cm 瓷砖（四角纹拼起来成团花）       UV x0-0.25,  y0.5-0.75
  圆光   藻井正中的金色团花                           UV x0.25-0.5,y0.5-0.75
  彩画带 旋子彩画一个单元（0.7×0.35 m）               UV x0.5-1,   y0.5-0.75
  地毯   群青底金色祥云纹，回纹边（3.2×1.6 m）        UV x0-0.5,   y0.75-1
  天花   井口天花一格（群青底金圆光团花，红岔角）     UV x0.5-0.75,y0.75-1
  钟面   十二生肖钟面                                 UV x0.75-1,  y0.75-1
跑法：nice -n 10 python3 "ROOT/blender/modules/KID_tex.py"
"""
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "blender", "out", "KID_tex")
os.makedirs(OUT, exist_ok=True)
S = 2048
SS = 2  # 超采样倍数

# 颜色（圆明园宫廷色）
ZHU = (168, 36, 30)        # 朱红
ZHU_D = (118, 22, 20)
JIN = (214, 168, 72)       # 金
JIN_L = (240, 210, 130)
JIN_D = (150, 108, 40)
QUN = (28, 48, 128)        # 群青
QUN_D = (16, 26, 74)
SHI = (74, 116, 186)       # 石青（浅蓝）
BAI = (244, 238, 226)      # 汉白玉白
MO = (34, 28, 26)          # 墨
QH = (30, 56, 150)         # 青花钴蓝
QH_L = (120, 150, 210)

FONT_SONG = "/System/Library/Fonts/Supplemental/Songti.ttc"


def font(size):
    for p in (FONT_SONG, "/System/Library/Fonts/Hiragino Sans GB.ttc", "/Library/Fonts/Arial Unicode.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def canvas(w, h, col):
    im = Image.new("RGB", (w * SS, h * SS), col)
    return im, ImageDraw.Draw(im)


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(d, x0, y0, x1, y1, c0, c1):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        d.line([(x0, y), (x1, y)], fill=lerp(c0, c1, t))


def cloud(d, cx, cy, r, fill, outline=None, w=2):
    """祥云：三个圆叠一个卷尾。"""
    for dx, dy, rr in ((-1.0, 0.15, 0.62), (0.0, -0.25, 0.8), (1.0, 0.1, 0.66), (0.45, 0.35, 0.55), (-0.45, 0.4, 0.5)):
        d.ellipse([cx + dx * r - rr * r, cy + dy * r - rr * r, cx + dx * r + rr * r, cy + dy * r + rr * r],
                  fill=fill, outline=outline, width=w)
    if outline:
        # 卷云纹的小旋
        for dx, dy, rr in ((-1.0, 0.15, 0.32), (0.0, -0.25, 0.42), (1.0, 0.1, 0.34)):
            d.arc([cx + dx * r - rr * r, cy + dy * r - rr * r, cx + dx * r + rr * r, cy + dy * r + rr * r],
                  200, 520, fill=outline, width=w)


def flower(d, cx, cy, r, n, petal_col, edge_col, core_col, w=3):
    """团花：n 瓣花，金边。"""
    for k in range(n):
        a = 2 * math.pi * k / n
        px, py = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
        rr = r * 0.42
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=petal_col, outline=edge_col, width=w)
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n
        px, py = cx + math.cos(a) * r * 0.42, cy + math.sin(a) * r * 0.42
        rr = r * 0.22
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=edge_col)
    rr = r * 0.3
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=core_col, outline=edge_col, width=w)
    rr = r * 0.12
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=edge_col)


def huiwen_band(d, x0, y0, x1, y1, fg, bg, unit):
    """回纹（雷纹）横带。"""
    d.rectangle([x0, y0, x1, y1], fill=bg)
    h = y1 - y0
    u = unit
    lw = max(2, int(u * 0.14))
    x = x0
    while x < x1:
        # 一个回字：方螺旋
        pts = [(x, y1 - h * 0.15), (x, y0 + h * 0.15), (x + u * 0.85, y0 + h * 0.15), (x + u * 0.85, y1 - h * 0.35),
               (x + u * 0.3, y1 - h * 0.35), (x + u * 0.3, y0 + h * 0.4), (x + u * 0.6, y0 + h * 0.4)]
        d.line(pts, fill=fg, width=lw, joint="curve")
        d.line([(x + u * 0.85, y1 - h * 0.15), (x + u * 1.0, y1 - h * 0.15)], fill=fg, width=lw)
        x += u


# ---------------------------------------------------------------- 壁画：福海楼阁
def pavilion(d, cx, base_y, w, h, tiers=2):
    """亭台楼阁：汉白玉台基 + 朱红柱 + 金/群青屋顶起翘。"""
    # 台基
    d.rectangle([cx - w * 0.62, base_y - h * 0.12, cx + w * 0.62, base_y], fill=BAI, outline=JIN_D, width=2)
    for k in range(9):
        x = cx - w * 0.6 + k * w * 0.15
        d.line([(x, base_y - h * 0.12), (x, base_y - h * 0.2)], fill=BAI, width=3)
    d.line([(cx - w * 0.6, base_y - h * 0.2), (cx + w * 0.6, base_y - h * 0.2)], fill=BAI, width=3)
    y = base_y - h * 0.12
    tw = w
    for t in range(tiers):
        bh = h * 0.28 / (1 + t * 0.25)
        # 柱身
        d.rectangle([cx - tw * 0.45, y - bh, cx + tw * 0.45, y], fill=(90, 30, 26))
        ncol = 6
        for k in range(ncol):
            x = cx - tw * 0.45 + k * (tw * 0.9) / (ncol - 1)
            d.line([(x, y), (x, y - bh)], fill=ZHU, width=max(3, int(tw * 0.04)))
        # 窗格金线
        d.rectangle([cx - tw * 0.4, y - bh * 0.85, cx + tw * 0.4, y - bh * 0.25], outline=JIN, width=2)
        # 额枋群青彩画
        d.rectangle([cx - tw * 0.5, y - bh - h * 0.04, cx + tw * 0.5, y - bh], fill=QUN, outline=JIN, width=2)
        y = y - bh - h * 0.04
        # 屋顶：两端起翘的曲线
        rh = h * 0.2 / (1 + t * 0.2)
        ow = tw * 0.78
        pts = []
        for i in range(41):
            s = -1 + 2 * i / 40
            x = cx + s * ow
            lift = (abs(s) ** 4) * rh * 0.45
            pts.append((x, y - lift))
        pts += [(cx + tw * 0.28, y - rh), (cx - tw * 0.28, y - rh)]
        d.polygon(pts, fill=JIN if t == tiers - 1 else QUN_D, outline=JIN_D)
        # 瓦垄线
        for k in range(14):
            s = -0.9 + 1.8 * k / 13
            d.line([(cx + s * ow * 0.95, y - (abs(s) ** 4) * rh * 0.4), (cx + s * tw * 0.3, y - rh)], fill=JIN_D, width=1)
        y = y - rh
        tw *= 0.72
    # 宝顶
    d.ellipse([cx - w * 0.04, y - w * 0.1, cx + w * 0.04, y], fill=JIN, outline=JIN_D)
    d.line([(cx, y - w * 0.1), (cx, y - w * 0.18)], fill=JIN, width=3)


def mural(w, h):
    im, d = canvas(w, h, BAI)
    W, H = w * SS, h * SS
    rnd = random.Random(7)
    # 天：上金下暖白
    vgrad(d, 0, 0, W, int(H * 0.5), (228, 196, 120), (246, 232, 200))
    # 金色祥云
    for k in range(9):
        cloud(d, rnd.uniform(0.05, 0.95) * W, rnd.uniform(0.05, 0.25) * H, rnd.uniform(0.025, 0.045) * W,
              (250, 236, 196), JIN_D, 3)
    # 远山：群青到石青，金线勾边（金碧山水）
    for layer, (col, top, amp) in enumerate(((SHI, 0.30, 0.10), (QUN, 0.36, 0.12), (QUN_D, 0.43, 0.08))):
        pts = [(0, H * 0.62)]
        x = 0
        ph = rnd.uniform(0, 6)
        while x <= W:
            y = H * top + math.sin(x / W * 9 + ph) * H * amp * 0.5 + math.sin(x / W * 23 + ph * 2) * H * amp * 0.25
            y += rnd.uniform(-1, 1) * H * 0.01
            pts.append((x, y))
            x += W / 90
        pts.append((W, H * 0.62))
        d.polygon(pts, fill=col)
        d.line(pts[1:-1], fill=JIN, width=4)
        # 山上的金色皴线
        for k in range(30):
            px = rnd.uniform(0, W)
            py = H * (top + amp * 0.6) + rnd.uniform(0, H * 0.06)
            d.line([(px, py), (px + rnd.uniform(10, 40), py + rnd.uniform(20, 60))], fill=JIN_D, width=2)
    # 福海：浅群青水面 + 金色水波纹
    vgrad(d, 0, int(H * 0.52), W, H, (120, 150, 205), (60, 92, 170))
    for row in range(26):
        yy = H * 0.54 + row * H * 0.018 + (row ** 1.4) * 0.6
        if yy > H:
            break
        x = rnd.uniform(-40, 0)
        while x < W:
            ww = 26 + row * 3
            d.arc([x, yy, x + ww, yy + ww * 0.5], 200, 340, fill=(226, 200, 130), width=2)
            x += ww * 1.15
    # 岛（汉白玉驳岸）和楼阁
    islands = [(0.22, 0.66, 0.30, 2), (0.56, 0.61, 0.22, 3), (0.84, 0.70, 0.26, 2)]
    for ix, iy, iw, tiers in islands:
        cx, cy, ww = ix * W, iy * H, iw * W
        d.ellipse([cx - ww * 0.55, cy - ww * 0.05, cx + ww * 0.55, cy + ww * 0.12], fill=(200, 170, 110), outline=JIN_D, width=3)
        d.rectangle([cx - ww * 0.5, cy - ww * 0.02, cx + ww * 0.5, cy + ww * 0.05], fill=BAI, outline=(180, 170, 150), width=2)
        # 粉色桃花树（不用绿）
        for s in (-0.38, 0.4):
            tx = cx + s * ww
            d.line([(tx, cy - ww * 0.02), (tx + 6, cy - ww * 0.18)], fill=(90, 50, 40), width=6)
            for k in range(14):
                r = rnd.uniform(0.02, 0.04) * ww
                bx, by = tx + rnd.uniform(-0.08, 0.08) * ww, cy - ww * rnd.uniform(0.15, 0.27)
                d.ellipse([bx - r, by - r, bx + r, by + r], fill=(236, 170, 180), outline=(200, 120, 140))
        pavilion(d, cx, cy - ww * 0.02, ww * 0.42, ww * 0.85, tiers)
    # 汉白玉拱桥连岛
    for (a, b) in ((0, 1), (1, 2)):
        x0 = islands[a][0] * W + islands[a][2] * W * 0.45
        x1 = islands[b][0] * W - islands[b][2] * W * 0.45
        y0 = islands[a][1] * H
        y1 = islands[b][1] * H
        ym = min(y0, y1) - H * 0.05
        pts = []
        for i in range(31):
            t = i / 30
            x = x0 + (x1 - x0) * t
            y = (1 - t) * y0 + t * y1 - math.sin(math.pi * t) * (min(y0, y1) - ym + H * 0.02)
            pts.append((x, y))
        d.line(pts, fill=BAI, width=14)
        d.line([(p[0], p[1] - 12) for p in pts], fill=BAI, width=4)
        for i in range(0, 31, 3):
            d.line([pts[i], (pts[i][0], pts[i][1] - 12)], fill=(200, 190, 170), width=3)
    # 小船
    bx, by = 0.38 * W, 0.83 * H
    d.polygon([(bx - 60, by), (bx + 70, by), (bx + 50, by + 18), (bx - 45, by + 18)], fill=ZHU_D, outline=JIN)
    d.rectangle([bx - 20, by - 36, bx + 26, by], fill=ZHU, outline=JIN, width=2)
    d.polygon([(bx - 30, by - 36), (bx + 36, by - 36), (bx + 18, by - 52), (bx - 12, by - 52)], fill=JIN)
    # 金色飞鹤（白鹤）
    for k in range(5):
        hx, hy = rnd.uniform(0.1, 0.9) * W, rnd.uniform(0.12, 0.28) * H
        d.line([(hx - 30, hy + 8), (hx, hy), (hx + 30, hy + 10)], fill=BAI, width=7)
        d.line([(hx, hy), (hx + 16, hy - 4)], fill=MO, width=3)
    # 题款红章
    d.rectangle([W * 0.92, H * 0.06, W * 0.95, H * 0.12], fill=ZHU)
    f = font(int(H * 0.035))
    d.text((W * 0.875, H * 0.06), "福\n海", font=f, fill=MO, spacing=6)
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    # 绢本微暖底：轻微颗粒
    px = im.load()
    for k in range(int(W * H * 0.004)):
        x, y = rnd.randrange(W), rnd.randrange(H)
        c = px[x, y]
        px[x, y] = tuple(max(0, min(255, v + rnd.randint(-12, 12))) for v in c)
    return down(im, w, h)


# ---------------------------------------------------------------- 青花砖
def qinghua_tile(n):
    im, d = canvas(n, n, (240, 242, 246))
    N = n * SS
    c = N / 2
    # 中心缠枝莲
    flower(d, c, c, N * 0.26, 8, QH_L, QH, (250, 250, 252), 4)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        x, y = c + math.cos(a) * N * 0.34, c + math.sin(a) * N * 0.34
        d.ellipse([x - N * 0.035, y - N * 0.035, x + N * 0.035, y + N * 0.035], fill=QH)
    d.ellipse([c - N * 0.4, c - N * 0.4, c + N * 0.4, c + N * 0.4], outline=QH, width=5)
    # 四角各四分之一团花（拼起来成整朵）
    for cx, cy in ((0, 0), (N, 0), (0, N), (N, N)):
        d.ellipse([cx - N * 0.18, cy - N * 0.18, cx + N * 0.18, cy + N * 0.18], fill=QH_L, outline=QH, width=4)
        d.ellipse([cx - N * 0.08, cy - N * 0.08, cx + N * 0.08, cy + N * 0.08], fill=QH)
    # 灰缝
    d.rectangle([0, 0, N - 1, N - 1], outline=(196, 198, 200), width=int(N * 0.018))
    return down(im, n, n)


# ---------------------------------------------------------------- 圆光（藻井正中）
def yuanguang(n):
    im, d = canvas(n, n, QUN_D)
    N = n * SS
    c = N / 2
    for k, (r, col) in enumerate(((0.49, JIN), (0.45, ZHU), (0.41, JIN), (0.38, QUN))):
        d.ellipse([c - N * r, c - N * r, c + N * r, c + N * r], fill=col)
    # 放射莲瓣
    for k in range(16):
        a = 2 * math.pi * k / 16
        p = [(c + math.cos(a - 0.12) * N * 0.2, c + math.sin(a - 0.12) * N * 0.2),
             (c + math.cos(a) * N * 0.37, c + math.sin(a) * N * 0.37),
             (c + math.cos(a + 0.12) * N * 0.2, c + math.sin(a + 0.12) * N * 0.2)]
        d.polygon(p, fill=JIN, outline=JIN_D)
    # 旋纹
    for k in range(4):
        a0 = k * 90
        d.arc([c - N * 0.3, c - N * 0.3, c + N * 0.3, c + N * 0.3], a0, a0 + 60, fill=JIN_L, width=8)
    flower(d, c, c, N * 0.17, 8, (232, 190, 90), JIN_D, ZHU, 4)
    # 宝珠
    d.ellipse([c - N * 0.05, c - N * 0.05, c + N * 0.05, c + N * 0.05], fill=(255, 236, 180), outline=JIN_D, width=3)
    return down(im, n, n)


# ---------------------------------------------------------------- 旋子彩画带（一个单元，左右可接）
def frieze(w, h):
    im, d = canvas(w, h, QUN)
    W, H = w * SS, h * SS
    # 上下金线 + 石青边
    d.rectangle([0, 0, W, H * 0.12], fill=SHI)
    d.rectangle([0, H * 0.88, W, H], fill=SHI)
    for y in (H * 0.12, H * 0.88):
        d.line([(0, y), (W, y)], fill=JIN, width=8)
    # 中间盒子（枋心）：朱红底金色团花
    d.rounded_rectangle([W * 0.3, H * 0.2, W * 0.7, H * 0.8], radius=H * 0.25, fill=ZHU, outline=JIN, width=8)
    flower(d, W * 0.5, H * 0.5, H * 0.24, 8, (232, 190, 90), JIN_D, QUN, 4)
    for s in (-1, 1):
        cloud(d, W * 0.5 + s * W * 0.12, H * 0.5, H * 0.08, (240, 200, 110), JIN_D, 3)
    # 两头旋花（半朵，左右单元拼接成整朵）
    for cx in (0, W):
        for k, (r, col) in enumerate(((0.36, JIN), (0.31, SHI), (0.22, JIN), (0.17, QUN_D))):
            d.ellipse([cx - H * r, H * 0.5 - H * r, cx + H * r, H * 0.5 + H * r], fill=col)
        for k in range(10):
            a = 2 * math.pi * k / 10
            x, y = cx + math.cos(a) * H * 0.27, H * 0.5 + math.sin(a) * H * 0.27
            d.ellipse([x - H * 0.04, y - H * 0.04, x + H * 0.04, y + H * 0.04], fill=BAI)
        d.ellipse([cx - H * 0.08, H * 0.5 - H * 0.08, cx + H * 0.08, H * 0.5 + H * 0.08], fill=ZHU)
    # 金色卷草连枝
    for s in (0.18, 0.82):
        d.arc([W * s - H * 0.2, H * 0.25, W * s + H * 0.2, H * 0.75], 30, 330, fill=JIN, width=6)
    return down(im, w, h)


# ---------------------------------------------------------------- 云纹地毯
def rug(w, h):
    im, d = canvas(w, h, QUN)
    W, H = w * SS, h * SS
    rnd = random.Random(3)
    # 外边朱红 + 金回纹
    d.rectangle([0, 0, W, H], fill=ZHU_D)
    bw = H * 0.09
    huiwen_band(d, bw * 0.3, bw * 0.3, W - bw * 0.3, bw * 0.3 + bw, JIN, ZHU_D, bw)
    huiwen_band(d, bw * 0.3, H - bw * 1.3, W - bw * 0.3, H - bw * 0.3, JIN, ZHU_D, bw)
    d.rectangle([bw * 1.6, bw * 1.6, W - bw * 1.6, H - bw * 1.6], fill=QUN, outline=JIN, width=8)
    # 内场祥云
    for k in range(22):
        x = rnd.uniform(0.12, 0.88) * W
        y = rnd.uniform(0.25, 0.75) * H
        cloud(d, x, y, rnd.uniform(0.025, 0.04) * W, (60, 84, 160), JIN, 4)
    # 正中金团花
    flower(d, W / 2, H / 2, H * 0.2, 10, (60, 84, 160), JIN, ZHU, 6)
    d.ellipse([W / 2 - H * 0.28, H / 2 - H * 0.28, W / 2 + H * 0.28, H / 2 + H * 0.28], outline=JIN, width=6)
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    # 羊毛颗粒
    px = im.load()
    for k in range(int(W * H * 0.05)):
        x, y = rnd.randrange(W), rnd.randrange(H)
        c = px[x, y]
        px[x, y] = tuple(max(0, min(255, v + rnd.randint(-18, 18))) for v in c)
    return down(im, w, h)


# ---------------------------------------------------------------- 井口天花一格
def coffer(n):
    im, d = canvas(n, n, QUN_D)
    N = n * SS
    c = N / 2
    d.rectangle([N * 0.03, N * 0.03, N * 0.97, N * 0.97], fill=QUN, outline=JIN, width=10)
    # 四角岔角云（朱红+金）
    for cx, cy, a in ((0, 0, 0), (N, 0, 90), (N, N, 180), (0, N, 270)):
        pts = []
        for i in range(21):
            t = math.radians(a + i * 90 / 20)
            pts.append((cx + math.cos(t) * N * 0.26, cy + math.sin(t) * N * 0.26))
        pts.append((cx, cy))
        d.polygon(pts, fill=ZHU, outline=JIN)
        cloud(d, cx + (N * 0.1 if cx == 0 else -N * 0.1), cy + (N * 0.1 if cy == 0 else -N * 0.1), N * 0.04, JIN, JIN_D, 3)
    # 圆光
    for r, col in ((0.36, JIN), (0.33, SHI), (0.3, QUN_D)):
        d.ellipse([c - N * r, c - N * r, c + N * r, c + N * r], fill=col)
    flower(d, c, c, N * 0.22, 8, (232, 190, 90), JIN_D, ZHU, 5)
    return down(im, n, n)


# ---------------------------------------------------------------- 十二生肖钟面
def clock_face(n):
    im, d = canvas(n, n, (0, 0, 0))
    N = n * SS
    c = N / 2
    d.ellipse([0, 0, N, N], fill=JIN)
    d.ellipse([N * 0.03, N * 0.03, N * 0.97, N * 0.97], fill=ZHU_D)
    d.ellipse([N * 0.06, N * 0.06, N * 0.94, N * 0.94], fill=(250, 244, 230))
    d.ellipse([N * 0.3, N * 0.3, N * 0.7, N * 0.7], fill=QUN, outline=JIN, width=8)
    flower(d, c, c, N * 0.14, 12, (60, 84, 160), JIN, ZHU, 4)
    zhi = "子丑寅卯辰巳午未申酉戌亥"
    shu = "鼠牛虎兔龙蛇马羊猴鸡狗猪"
    f1 = font(int(N * 0.07))
    f2 = font(int(N * 0.05))
    for k in range(12):
        a = math.radians(-90 + k * 30)
        x, y = c + math.cos(a) * N * 0.4, c + math.sin(a) * N * 0.4
        d.text((x, y), zhi[k], font=f1, fill=ZHU_D, anchor="mm")
        x, y = c + math.cos(a) * N * 0.32, c + math.sin(a) * N * 0.32
        d.text((x, y), shu[k], font=f2, fill=QUN_D, anchor="mm")
        # 刻度
        a2 = math.radians(-90 + k * 30 + 15)
        d.line([(c + math.cos(a2) * N * 0.36, c + math.sin(a2) * N * 0.36),
                (c + math.cos(a2) * N * 0.45, c + math.sin(a2) * N * 0.45)], fill=JIN_D, width=5)
    return down(im, n, n)


def grey_brick(w, h):
    """月洞门灰砖：代表 6.4×0.4 m 的青灰砖墙，顺砖错缝，白灰缝，每块砖深浅不一。"""
    im, d = canvas(w, h, (178, 176, 168))
    W, H = w * SS, h * SS
    rnd = random.Random(11)
    bl, bh, j = 0.24, 0.053, 0.008          # 砖长、砖高、灰缝（米）
    sx, sy = W / 6.4, H / 0.4
    row = 0
    y = 0.0
    while y < 0.4:
        x = -(bl / 2 if row % 2 else 0.0)
        while x < 6.4:
            g = rnd.randint(-14, 14)
            base = (118 + g, 122 + g, 128 + g)
            d.rectangle([x * sx + j * sx / 2, y * sy + j * sy / 2, (x + bl) * sx - j * sx / 2, (y + bh) * sy - j * sy / 2],
                        fill=base)
            # 砖面细斑
            for k in range(3):
                px = rnd.uniform(x + 0.02, x + bl - 0.02) * sx
                py = rnd.uniform(y + 0.01, y + bh - 0.01) * sy
                d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=tuple(max(0, c - 18) for c in base))
            x += bl + j
        y += bh + j
        row += 1
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    return down(im, w, h)


def main():
    atlas = Image.new("RGB", (S, S), (128, 128, 128))
    H = S // 2
    q = S // 4
    sb = S // 16                                      # 灰砖带高 128 px
    # 注意：PIL 原点在左上，UV 原点在左下
    atlas.paste(mural(S, H - sb), (0, H))            # UV y 0.0625-0.5（壁画 2048×896）
    atlas.paste(grey_brick(S, sb), (0, S - sb))      # UV y 0-0.0625（灰砖带）
    atlas.paste(qinghua_tile(q), (0, q))             # UV x 0-0.25, y 0.5-0.75
    atlas.paste(yuanguang(q), (q, q))                # UV x 0.25-0.5
    atlas.paste(frieze(2 * q, q), (2 * q, q))        # UV x 0.5-1
    atlas.paste(rug(2 * q, q), (0, 0))               # UV x 0-0.5, y 0.75-1
    atlas.paste(coffer(q), (2 * q, 0))               # UV x 0.5-0.75
    atlas.paste(clock_face(q), (3 * q, 0))           # UV x 0.75-1
    p = os.path.join(OUT, "KID_图集.jpg")
    atlas.save(p, quality=86, optimize=True)
    rects = {"壁画": [0, 0.0625, 1, 0.5], "灰砖": [0, 0, 1, 0.0625], "青花砖": [0, 0.5, 0.25, 0.75], "圆光": [0.25, 0.5, 0.5, 0.75],
             "彩画带": [0.5, 0.5, 1, 0.75], "地毯": [0, 0.75, 0.5, 1], "天花": [0.5, 0.75, 0.75, 1],
             "钟面": [0.75, 0.75, 1, 1]}
    json.dump({"file": "blender/out/KID_tex/KID_图集.jpg", "size": S, "uv_rects": rects,
               "license": "本项目自绘（PIL 程序画），CC0"}, open(os.path.join(OUT, "KID_图集.json"), "w"),
              ensure_ascii=False, indent=1)
    atlas.resize((1024, 1024), Image.LANCZOS).save(os.path.join(OUT, "KID_图集_预览.jpg"), quality=85)
    print("写出", p, os.path.getsize(p) // 1024, "KB")


main()

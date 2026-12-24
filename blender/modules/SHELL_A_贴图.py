# -*- coding: utf-8 -*-
"""SHELL_A/B 第 5 版自制贴图：石墙、板岩、窗上天空倒影、窗帘、雨痕、常春藤叶。全部程序生成，本项目自建。
跑：python3 SHELL_A_贴图.py"""
import os, json, math, random, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DA = os.path.join(ROOT, "assets", "r5", "SHELL_A")
DB = os.path.join(ROOT, "assets", "r5", "SHELL_B")
rng = np.random.default_rng(20261222)
random.seed(20261222)


def vnoise(h, w, cy, cx, seed):
    """周期值噪声：格子 cy×cx，左右上下都接得上。"""
    r = np.random.default_rng(seed)
    g = r.random((cy, cx)).astype(np.float32)
    ys = np.arange(h) * cy / h
    xs = np.arange(w) * cx / w
    y0 = ys.astype(int) % cy
    x0 = xs.astype(int) % cx
    fy = (ys % 1).astype(np.float32)[:, None]
    fx = (xs % 1).astype(np.float32)[None, :]
    fy = fy * fy * (3 - 2 * fy)
    fx = fx * fx * (3 - 2 * fx)
    a = g[np.ix_(y0, x0)]
    b = g[np.ix_(y0, (x0 + 1) % cx)]
    c = g[np.ix_((y0 + 1) % cy, x0)]
    d = g[np.ix_((y0 + 1) % cy, (x0 + 1) % cx)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def normal_from_height(hm, mpx_x, mpx_y, strength=1.0):
    """hm 单位米；行 0 在图顶。输出 OpenGL 法线图（+Y 朝图顶）。"""
    dx = (np.roll(hm, -1, 1) - np.roll(hm, 1, 1)) / (2 * mpx_x)
    dy = (np.roll(hm, 1, 0) - np.roll(hm, -1, 0)) / (2 * mpx_y)     # 图顶方向为正
    n = np.dstack([-dx * strength, -dy * strength, np.ones_like(hm)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8), "RGB")


def save_jpg(arr, p, q=88):
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(p, quality=q, subsampling=0)


def save_gray(arr, p, size):
    Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), "L").resize((size, size), Image.LANCZOS).save(p, quality=86)


# ---------------------------------------------------------------- 老橡木门：1.2 m 宽 × 2.4 m 高一张，竖向木板
def oak():
    W, H, LU, LV = 512, 1024, 1.2, 2.4
    px, py = LU / W, LV / H
    g1 = vnoise(H, W, 10, 220, 31) - 0.5          # 竖向长纹
    g2 = vnoise(H, W, 30, 110, 32) - 0.5
    g3 = vnoise(H, W, 500, 260, 33) - 0.5
    big = vnoise(H, W, 6, 5, 34) - 0.5
    u = (np.arange(W) + 0.5) * px
    plank = 0.2
    pid = (u / plank).astype(int)
    r = np.random.default_rng(35)
    tone = r.uniform(-12, 12, pid.max() + 1)[pid]
    col = np.array([112, 76, 46], np.float32) + tone[None, :, None] * np.array([1.0, 0.8, 0.6])
    col = col + (g1 * 62 + g2 * 30 + g3 * 18 + big * 26)[:, :, None] * np.array([1.0, 0.78, 0.55])
    du = np.minimum(u % plank, plank - (u % plank))
    gap = (du < 0.0045)[None, :]
    col = np.where(gap[:, :, None], col * 0.45, col)
    z = LV - (np.arange(H) + 0.5) * py
    weather = np.clip(1 - z / 0.7, 0, 1)[:, None] * (0.6 + g2)
    col = col * (1 - 0.4 * np.clip(weather, 0, 1)[:, :, None]) + np.array([120, 112, 98]) * 0.4 * np.clip(weather, 0, 1)[:, :, None]
    hm = np.zeros((H, W), np.float32) + g1 * 0.0022 + g2 * 0.001 + np.clip(du / 0.012, 0, 1)[None, :] * 0.004
    save_jpg(col, os.path.join(DB, "城堡橡木_color.jpg"), 86)
    normal_from_height(hm, px, py, 1.3).resize((256, 512), Image.LANCZOS).save(
        os.path.join(DB, "城堡橡木_normal.jpg"), quality=88, subsampling=0)
    save_gray(0.55 - g1 * 0.35 + g3 * 0.1 + np.clip(weather, 0, 1) * 0.3, os.path.join(DB, "城堡橡木_rough.jpg"), 256)


def curtain_normal():
    a = np.asarray(Image.open(os.path.join(DB, "窗帘布褶_color.jpg")).convert("L")).astype(np.float32) / 255.0
    h, w = a.shape
    weave = vnoise(h, w, 128, 128, 36) - 0.5
    normal_from_height(a * 0.02 + weave * 0.0008, 0.6 / w, 2.0 / h, 0.8).save(
        os.path.join(DB, "窗帘布褶_normal.jpg"), quality=88, subsampling=0)


# ---------------------------------------------------------------- 石墙：U 6 m × V 10 m（不竖向循环，V = 离地高度 / 10）
def stone():
    W, H, LU, LV = 2048, 2048, 6.0, 10.0
    px, py = LU / W, LV / H
    x = (np.arange(W) + 0.5) * px
    z = LV - (np.arange(H) + 0.5) * py          # 行 0 = 10 m
    course = 0.3125
    col = np.zeros((H, W, 3), np.float32)
    hm = np.zeros((H, W), np.float32)
    warm = vnoise(H, W, 40, 64, 1) - 0.5
    grain = vnoise(H, W, 700, 1500, 2) - 0.5
    grain2 = vnoise(H, W, 250, 500, 3) - 0.5
    mott = vnoise(H, W, 90, 140, 4) - 0.5
    pit = vnoise(H, W, 900, 1800, 5)
    base = np.array([234, 223, 196], np.float32)   # 奶白
    ncourse = int(round(LV / course))
    for ci in range(ncourse):
        za, zb = ci * course, (ci + 1) * course
        rows = np.where((z >= za) & (z < zb))[0]
        if not len(rows):
            continue
        # 一皮里的竖缝（周期）
        cuts, s = [], random.uniform(0, 0.5)
        start = s
        while s < start + LU - 0.3:
            cuts.append(s)
            s += random.uniform(0.42, 0.98)
        cuts.append(start + LU)
        for a, b in zip(cuts, cuts[1:]):
            u = ((x - a) % LU)
            cols = np.where(u < (b - a))[0]
            if not len(cols):
                continue
            r = random.random()
            if r < 0.09:
                tone = base + np.array([-16, -18, -20])      # 深一点的老石
            elif r < 0.17:
                tone = base + np.array([9, 10, 10])          # 新补的浅石
            elif r < 0.27:
                tone = base + np.array([2, -3, -10])         # 偏黄
            elif r < 0.35:
                tone = base + np.array([-6, -8, -10])        # 略深
            else:
                tone = base + random.uniform(-6, 6)
            du = np.minimum(u[cols], (b - a) - u[cols])[None, :]
            dv = np.minimum(z[rows] - za, zb - z[rows])[:, None]
            jag = (grain2[np.ix_(rows, cols)]) * 0.006
            d = np.minimum(du, dv) + jag                      # 到缝的距离，边缘略毛
            block = tone[None, None, :] + 0
            block = np.broadcast_to(block, (len(rows), len(cols), 3)).copy()
            tilt = random.uniform(-5, 5)
            block += ((z[rows] - za) / course - 0.5)[:, None, None] * tilt
            edge = np.clip((d - 0.004) / 0.022, 0, 1)         # 倒角
            hh = 0.012 * np.sqrt(edge) + random.uniform(-0.002, 0.002)
            joint = d < 0.0072
            block[joint] = np.array([188, 174, 147])
            hh[joint] = -0.008
            block *= (0.94 + 0.06 * np.clip(d / 0.03, 0, 1))[:, :, None]   # 缝边略暗
            col[np.ix_(rows, cols)] = block
            hm[np.ix_(rows, cols)] = hh
    col += (warm * 8)[:, :, None] * np.array([1.0, 0.7, 0.1])
    col += (mott * 10 + grain * 11 + grain2 * 5)[:, :, None] * np.array([1.0, 0.98, 0.94])
    col[pit > 0.83] *= 0.86
    hm += grain * 0.0035 + grain2 * 0.003 + mott * 0.002
    zz = z[:, None]
    # 雨水竖纹：细长噪声
    st = vnoise(H, W, 14, 170, 11)
    st2 = vnoise(H, W, 5, 60, 12)
    streak = np.clip((st - 0.56) * 3.2, 0, 1) * np.clip((st2 - 0.40) * 2.5, 0, 1)

    def band(top, depth):
        return np.clip(1 - (top - zz) / depth, 0, 1) * (zz <= top)
    wet = np.clip(band(9.15, 1.5) * 1.0 + band(4.95, 1.0) * 0.85 + 0.16, 0, 1)
    k = (streak * wet)[:, :, None]
    col = col * (1 - 0.42 * k) + np.array([128, 114, 90], np.float32) * 0.42 * k
    # 檐下、腰线下的一道阴潮
    shade = (band(9.15, 0.35) * 0.55 + band(4.95, 0.22) * 0.45)[:, :, None]
    col *= 1 - 0.28 * shade
    # 墙脚：返潮、溅泥、青苔
    n1 = vnoise(H, W, 60, 45, 13)
    n2 = vnoise(H, W, 70, 48, 14)
    damp = np.clip(1.25 - zz / 0.9, 0, 1) * np.clip(0.45 + (n1 - 0.5) * 1.8 + (n2 - 0.5), 0, 1)
    col = col * (1 - 0.55 * damp[:, :, None]) + np.array([140, 126, 100], np.float32) * 0.55 * damp[:, :, None]
    moss = np.clip((n2 - 0.52) * 2.2 + (grain2 * 1.2), 0, 1) * np.clip(1 - zz / 0.45, 0, 1)
    col = col * (1 - 0.42 * moss[:, :, None]) + np.array([120, 114, 82], np.float32) * 0.42 * moss[:, :, None]
    # 地衣斑
    l1 = vnoise(H, W, 130, 110, 15)
    l2 = vnoise(H, W, 420, 340, 16)
    lich = np.clip((l1 - 0.72) * 5, 0, 1) * np.clip((l2 - 0.45) * 4, 0, 1)
    col = col * (1 - 0.35 * lich[:, :, None]) + np.array([182, 172, 146], np.float32) * 0.35 * lich[:, :, None]
    save_jpg(col, os.path.join(DA, "城堡石墙_color.jpg"), 86)
    ro = 0.86 + grain * 0.10 + mott * 0.08
    ro[hm < -0.0045] = 0.97
    ro = ro - 0.22 * k[:, :, 0] + 0.08 * moss
    save_gray(ro, os.path.join(DA, "城堡石墙_rough.jpg"), 512)
    nm = normal_from_height(hm, px, py, 1.5).resize((1024, 1024), Image.LANCZOS)
    nm.save(os.path.join(DA, "城堡石墙_normal.jpg"), quality=88, subsampling=0)


# ---------------------------------------------------------------- 板岩：1.5 m 见方，11 皮，和屋面锯齿瓦层对齐
def slate():
    W = H = 1024
    L = 1.5
    course = L / 11
    phase = 0.0854 * 1.5
    p = L / W
    x = (np.arange(W) + 0.5) * p
    v = L - (np.arange(H) + 0.5) * p
    col = np.zeros((H, W, 3), np.float32)
    hm = np.zeros((H, W), np.float32)
    grain = vnoise(H, W, 340, 512, 21) - 0.5
    cleave = vnoise(H, W, 60, 420, 22) - 0.5
    big = vnoise(H, W, 7, 7, 23) - 0.5
    base = np.array([80, 88, 102], np.float32)
    rel = (v - phase) % L
    ci_of = (rel / course).astype(int) % 11
    pos = (rel % course) / course        # 0 = 瓦下口, 1 = 上口
    for ci in range(11):
        rows = np.where(ci_of == ci)[0]
        cuts, s = [], random.uniform(0, 0.2)
        start = s
        while s < start + L - 0.1:
            cuts.append(s)
            s += random.uniform(0.15, 0.23)
        cuts.append(start + L)
        for a, b in zip(cuts, cuts[1:]):
            u = (x - a) % L
            cols = np.where(u < (b - a))[0]
            r = random.random()
            if r < 0.10:
                tone = np.array([122, 130, 142])
            elif r < 0.22:
                tone = np.array([90, 82, 100])
            elif r < 0.34:
                tone = np.array([56, 62, 76])
            elif r < 0.38:
                tone = np.array([92, 101, 84])
            else:
                tone = base + random.uniform(-9, 11)
            w = b - a
            uu = u[cols][None, :]
            du = np.minimum(uu, w - uu)
            pv = pos[rows][:, None]
            vm = pv * course
            # 圆下角（鱼鳞感）
            rad = 0.035
            corner = np.sqrt(np.maximum(rad - du, 0) ** 2 + np.maximum(rad - vm, 0) ** 2)
            cut_c = corner > rad
            block = np.broadcast_to(tone.astype(np.float32), (len(rows), len(cols), 3)).copy()
            block *= (0.90 + 0.14 * (1 - pv))[:, :, None]            # 下口亮、往上暗
            block[np.broadcast_to(du < 0.0028, block.shape[:2])] *= 0.55
            lip = np.broadcast_to(vm < 0.006, block.shape[:2])
            block[lip] *= 1.28
            sh = np.broadcast_to(pv > 0.86, block.shape[:2])
            block[sh] *= 0.55                                      # 上一皮压下来的影
            block[cut_c] *= 0.45
            col[np.ix_(rows, cols)] = block
            hh = 0.010 * (1 - pv) * np.ones((1, len(cols))) + random.uniform(-0.0015, 0.0015)
            hh = np.where(du < 0.0028, hh - 0.004, hh)
            hh = np.where(cut_c, -0.002, hh)
            hm[np.ix_(rows, cols)] = hh
    col += (grain * 24 + cleave * 18 + big * 16)[:, :, None]
    l1 = vnoise(H, W, 26, 26, 24)
    l2 = vnoise(H, W, 190, 190, 25)
    moss = np.clip((l1 - 0.68) * 5, 0, 1) * np.clip((l2 - 0.5) * 5, 0, 1)
    col = col * (1 - 0.55 * moss[:, :, None]) + np.array([104, 112, 70], np.float32) * 0.55 * moss[:, :, None]
    spot = vnoise(H, W, 300, 300, 26) > 0.82
    col[spot & (l1 > 0.55)] = col[spot & (l1 > 0.55)] * 0.6 + np.array([168, 170, 150]) * 0.4
    hm += grain * 0.0015 + cleave * 0.002
    save_jpg(col, os.path.join(DB, "城堡板岩_color.jpg"), 86)
    lum = col.mean(axis=2)
    save_gray(0.50 + (lum - 84) * 0.0016 + cleave * 0.25 + moss * 0.35, os.path.join(DB, "城堡板岩_rough.jpg"), 512)
    normal_from_height(hm, p, p, 1.0).resize((512, 512), Image.LANCZOS).save(
        os.path.join(DB, "城堡板岩_normal.jpg"), quality=88, subsampling=0)


# ---------------------------------------------------------------- 窗上的天空倒影（只给网页版）
def glassfilm():
    W = H = 256
    t = np.linspace(0, 1, H)[:, None]                  # 0 = 顶
    sky_top = np.array([104, 152, 208], np.float32)
    sky_low = np.array([196, 214, 230], np.float32)
    col = sky_top + (sky_low - sky_top) * np.clip(t / 0.62, 0, 1)[:, :, None]
    col = np.broadcast_to(col, (H, W, 3)).copy()
    cl = vnoise(H, W, 5, 4, 31) * 0.65 + vnoise(H, W, 17, 13, 32) * 0.35
    cm = np.clip((cl - 0.52) * 4, 0, 1) * np.clip(1 - (t - 0.1) / 0.5, 0, 1)
    col += (np.array([246, 244, 240]) - col) * cm[:, :, None] * 0.85
    tree = vnoise(H, W, 1, 9, 33) * 0.14 + vnoise(H, W, 1, 31, 34) * 0.05
    horizon = 0.66 - tree[:, :].mean(axis=0)[None, :] + 0.06
    under = np.clip((t - horizon) * 40, 0, 1)
    green = np.array([52, 68, 58], np.float32) + (vnoise(H, W, 40, 40, 35) - 0.5)[:, :, None] * 46
    col = col * (1 - under[:, :, None]) + green * under[:, :, None]
    a = 118 - 38 * np.clip(t * 1.2, 0, 1)
    a = np.broadcast_to(a, (H, W)).copy()
    a += cm * 45
    diag = np.clip(1 - np.abs((np.arange(W)[None, :] / W + t * 0.6 - 0.75) * 7), 0, 1)
    a += diag * 36
    col += (diag * 34)[:, :, None]
    rgba = np.dstack([np.clip(col, 0, 255), np.clip(a, 0, 255)]).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(DB, "窗上天光.png"))


# ---------------------------------------------------------------- 窗帘布褶
def curtain():
    W, H = 256, 256
    u = (np.arange(W) + 0.5) / W
    fold = 0.62 + 0.38 * np.abs(np.sin(u * math.pi * 7 + 0.7 * np.sin(u * math.pi * 3))) ** 0.6
    col = np.broadcast_to(fold[None, :], (H, W)).copy()
    col *= (0.93 + 0.14 * vnoise(H, W, 90, 130, 41))
    col *= np.linspace(0.86, 1.04, H)[:, None]
    g = np.clip(col * 236, 0, 255)
    save_jpg(np.dstack([g, g * 0.985, g * 0.95]), os.path.join(DB, "窗帘布褶_color.jpg"), 86)


# ---------------------------------------------------------------- 窗台下雨痕（4 款并排）
def streaks():
    W, H = 512, 512
    a = np.zeros((H, W), np.float32)
    t = np.linspace(0, 1, H)[:, None]               # 0 = 窗台处
    for k in range(4):
        x0 = k * 128
        s1 = vnoise(H, 128, 3, 26, 51 + k)
        s2 = vnoise(H, 128, 9, 11, 61 + k)
        s = np.clip((s1 - 0.42) * 2.6, 0, 1) * (0.55 + 0.6 * s2)
        u = np.linspace(-1, 1, 128)[None, :]
        side = np.clip((1 - np.abs(u)) * 4, 0, 1)
        ends = 0.55 + 0.75 * np.abs(u) ** 3               # 窗台两头流得最重
        fade = np.clip(1 - t / (0.55 + 0.45 * vnoise(H, 128, 2, 9, 71 + k)), 0, 1) ** 0.8
        top = np.clip(1 - t / 0.035, 0, 1) * 0.55
        a[:, x0:x0 + 128] = np.clip(s * ends * fade + top, 0, 1) * side
    rgb = np.broadcast_to(np.array([78, 70, 56], np.float32), (H, W, 3))
    rgba = np.dstack([rgb, a * 150]).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(DB, "雨痕.png"))


# ---------------------------------------------------------------- 常春藤叶簇
def leaf_poly(cx, cy, r, ang):
    base = [(0, -1.0), (0.34, -0.55), (0.92, -0.5), (0.66, -0.06), (0.98, 0.34), (0.42, 0.36),
            (0.2, 0.86), (0, 0.62), (-0.2, 0.86), (-0.42, 0.36), (-0.98, 0.34), (-0.66, -0.06), (-0.92, -0.5), (-0.34, -0.55)]
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + r * (px * ca - py * sa), cy + r * (px * sa + py * ca)) for px, py in base]


def ivy():
    S = 512
    im = Image.new("RGBA", (S * 2, S * 2), (40, 70, 30, 0))
    d = ImageDraw.Draw(im)
    for i in range(115):
        rr = math.sqrt(random.random()) * S * 0.86
        th = random.random() * 2 * math.pi
        cx, cy = S + rr * math.cos(th), S + rr * math.sin(th)
        r = random.uniform(56, 100)
        ang = random.uniform(-1.0, 1.0)
        shade = random.random()
        g = (int(38 + 52 * shade), int(76 + 66 * shade), int(30 + 24 * shade), 255)
        if random.random() < 0.06:
            g = (132, 118, 44, 255)
        d.polygon(leaf_poly(cx + 8, cy + 10, r, ang), fill=(20, 36, 16, 255))
        d.polygon(leaf_poly(cx, cy, r, ang), fill=g)
        tip = leaf_poly(cx, cy, r * 0.85, ang)
        for j in (0, 4, 10):
            d.line([(cx, cy), tip[j]], fill=(min(g[0] + 40, 255), min(g[1] + 40, 255), g[2] + 20, 255), width=4)
    im.resize((S, S), Image.LANCZOS).save(os.path.join(DB, "常春藤叶.png"))


if __name__ == "__main__":
    os.makedirs(DA, exist_ok=True)
    os.makedirs(DB, exist_ok=True)
    stone(); slate(); curtain(); curtain_normal(); oak(); streaks(); ivy()
    for f in ("城堡石墙_color.jpg", "城堡石墙_normal.jpg", "城堡石墙_rough.jpg"):
        shutil.copy2(os.path.join(DA, f), os.path.join(DB, f))
    src = dict(author="本项目程序生成", license="本项目自建", url="", made_by="blender/modules/SHELL_A_贴图.py")
    for d_, names in ((DA, ["城堡石墙_color.jpg", "城堡石墙_normal.jpg", "城堡石墙_rough.jpg", "雨痕.png"]),
                      (DB, ["城堡石墙_color.jpg", "城堡石墙_normal.jpg", "城堡板岩_color.jpg", "城堡板岩_normal.jpg",
                            "窗帘布褶_color.jpg", "雨痕.png", "常春藤叶.png",
                            "城堡石墙_rough.jpg", "城堡板岩_rough.jpg", "城堡橡木_color.jpg", "城堡橡木_normal.jpg",
                            "城堡橡木_rough.jpg", "窗帘布褶_normal.jpg"])):
        with open(os.path.join(d_, "来源.json"), "w", encoding="utf-8") as fh:
            json.dump([dict(name=n, **src, used_in="城堡外墙") for n in names], fh, ensure_ascii=False, indent=1)
    shutil.copy2(os.path.join(DB, "雨痕.png"), os.path.join(DA, "雨痕.png"))
    print("贴图好了")

# -*- coding: utf-8 -*-
"""F1B_play.py —— 打闹区第 5 版重做的部分：软体城堡、海洋球池、壁画、吊环、蹦跳垫、云朵热气球、有人住的小东西。
h = F1B 主模块（借它的 tg / M / bbox_soft / rods / cuboids / place / pt / face_by_wall）。"""
import math
import random

import bpy
import numpy as np

import kit
import mat
import F1B_game
import F1B_kit as K

F = 0.15
R = "F1_PLAY"
RNG = random.Random(1222)
INFO = {}


# ------------------------------------------------------------------ 贴图
def block_tex():
    """软包石块墙：米色软皮块，缝里凹，每块深浅不一。一张 = 1.2 m × 1.2 m。"""
    S = 1024
    Y, X = np.mgrid[0:S, 0:S].astype(np.float32) / S
    rows, cols = 6, 4
    ry = np.floor(Y * rows)
    off = (ry % 2) * 0.5
    cx = X * cols + off
    ci = np.floor(cx) % cols
    fx, fy = cx - np.floor(cx), Y * rows - ry
    rng = np.random.default_rng(4)
    tone = rng.random((rows, cols)).astype(np.float32)
    t = tone[ry.astype(int) % rows, ci.astype(int)]
    base = K.hx("#EFE0C2")[None, None, :] * (1 - t[..., None]) + K.hx("#DFC7A6")[None, None, :] * t[..., None]
    edge = np.minimum(np.minimum(fx, 1 - fx) * (S / cols), np.minimum(fy, 1 - fy) * (S / rows))
    bulge = np.clip(edge / 34.0, 0, 1) ** 0.5
    img = base * (0.72 + 0.3 * bulge)[..., None]
    st = ((np.abs(edge - 15) < 2.0) & (((X * S + Y * S) // 9) % 2 == 0))
    img = img * (1 - 0.28 * st[..., None])
    img = img * (0.95 + 0.1 * K.fbm(S, S, 6, 8))[..., None]
    return K.save_img("软石块", img, "JPEG", 90)


def speckle_tex(name, base, seed):
    """橡胶软垫（旧一点）：颗粒、磨痕、缝线、接缝里的灰。一张 = 1 m，缝对齐地垫拼缝（世界坐标小数 0.65）。
    返回 (颜色图, 法线图)。"""
    S = 512
    img = K.hx(base)[None, None, :] * (0.9 + 0.2 * K.fbm(S, S, 120, seed))[..., None]
    rng = np.random.default_rng(seed)
    for col, p in (("#FFFFFF", 0.035), ("#5F5246", 0.02), ("#E7A27C", 0.012), ("#7FA7C4", 0.012)):
        m = K.vnoise(S, S, 3.0, seed + int(p * 1000)) > (1 - p * 6)
        m &= rng.random((S, S)) < 0.6
        img = img * (1 - 0.45 * m[..., None]) + K.hx(col) * 0.45 * m[..., None]
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    mid, fine = K.fbm(S, S, 34, seed + 5), K.fbm(S, S, 4, seed + 9)
    worn = np.clip((K.fbm(S, S, 150, seed + 21) - 0.52) * 3.2, 0, 1)[..., None]         # 踩白的地方
    img = img * (1 - 0.22 * worn) + np.array((0.9, 0.88, 0.83), np.float32) * 0.22 * worn
    d = np.minimum(np.minimum(xx, S - xx), np.minimum(yy, S - yy))
    along = np.where(np.minimum(xx, S - xx) < np.minimum(yy, S - yy), yy, xx)
    dust = np.clip(1 - (d - 4) / 26.0, 0, 1) * np.clip(mid * 2.2 - 0.55, 0, 1)
    img = img * (1 - 0.5 * dust[..., None]) + K.hx("#6F5F4A") * 0.5 * dust[..., None]
    st = (np.abs(d - 17) < 2.0) & ((along // 9) % 2 == 0)
    img = np.where(st[..., None], img * 0.7, img)
    for _ in range(26):                                                                   # 灰印子
        cx, cy, r = rng.uniform(0, S), rng.uniform(0, S), rng.uniform(6, 30)
        m = np.clip(1 - np.hypot(xx - cx, yy - cy) / r, 0, 1) * np.clip(fine * 2 - 0.6, 0, 1) * 0.22
        img = img * (1 - m[..., None]) + K.hx("#776650") * m[..., None]
    h = fine * 0.45 + mid * 0.25 - np.clip(1 - d / 10.0, 0, 1) * 1.8 - st * 0.5
    dx = np.roll(h, -1, 1) - np.roll(h, 1, 1)
    dv = np.roll(h, 1, 0) - np.roll(h, -1, 0)
    n = np.stack([-dx * 1.4, -dv * 1.4, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    n = n * 0.5 + 0.5
    ox, oy = int(0.65 * S), int(0.35 * S)
    img, n = np.roll(np.roll(img, ox, 1), oy, 0), np.roll(np.roll(n, ox, 1), oy, 0)
    return K.save_img(name, img, "JPEG", 88), K.save_img(name + "_法线", n, "PNG")


def footprints(h):
    """软垫上几串小脚印（淡淡的灰印）。"""
    S = 128
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    def oval(cx, cy, rx, ry):
        return np.clip((1 - np.hypot((xx - cx) / rx, (yy - cy) / ry)) * 5, 0, 1)
    a = np.maximum.reduce([oval(64, 90, 22, 30), oval(62, 50, 30, 24), oval(38, 18, 10, 11), oval(58, 12, 8, 10),
                           oval(75, 14, 7, 9), oval(89, 20, 6, 8), oval(100, 29, 5, 7)])
    a = a * np.clip(K.fbm(S, S, 9, 5) * 2.0 - 0.3, 0, 1) * 0.5
    img = np.zeros((S, S, 4), np.float32)
    img[..., :3] = K.hx("#5E503F")
    img[..., 3] = a
    path = K.save_img("小脚印", img, "PNG")
    m = bpy.data.materials.new("F1B_小脚印")
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tx.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.8
    m.surface_render_method = "BLENDED"
    vs, fs, uvs = [], [], []
    for (x0, y0, x1, y1) in ((-9.6, 11.4, -12.0, 11.25), (-18.9, 4.3, -17.5, 3.3), (-8.9, 4.5, -9.3, 3.6),
                             (-17.6, 7.4, -16.3, 6.2)):
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        k = 0
        s = 0.0
        while s <= L:
            side = 1 if k % 2 else -1
            cx, cy = x0 + ux * s - uy * side * 0.065, y0 + uy * s + ux * side * 0.065
            w, ln = 0.042, 0.075
            i0 = len(vs)
            for (du, dv) in ((-w, -ln), (w, -ln), (w, ln), (-w, ln)):
                vs.append((cx + uy * du + ux * dv, cy - ux * du + uy * dv, F + 0.0252))
            fs.append((i0, i0 + 1, i0 + 2, i0 + 3))
            uvs.append([(0, 0), (1, 0), (1, 1), (0, 1)] if side > 0 else [(1, 0), (0, 0), (0, 1), (1, 1)])
            s += 0.27
            k += 1
    o = K.mesh("F1B_小脚印", vs, fs, m, uvs=uvs)
    h.tg(o, "F1_PLAY", float_ok=True, x_ground=True)


def disk(X, Y, cx, cy, r, soft=1.5):
    return np.clip((r - np.hypot(X - cx, Y - cy)) / soft + 0.5, 0, 1)


def over(img, m, col, a=1.0):
    m = (np.clip(m, 0, 1) * a)[..., None]
    img[:] = img * (1 - m) + (K.hx(col) if isinstance(col, str) else col) * m


def mural_paint():
    """打闹区整面壁画（自己画的）：天、远山、树林、小河、城堡、热气球、小动物、花。宽 4.1 : 高 1。"""
    W, H = 4096, 1024
    A = W / H
    Y = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    X = np.linspace(0.0, A, W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
    n1 = K.fbm(H, W, 260, 31, 5)
    n2 = K.fbm(H, W, 40, 57, 4)
    rng = np.random.default_rng(11)
    img = np.zeros((H, W, 3), np.float32)
    t = np.clip((Y - 0.28) / 0.72, 0, 1)[..., None]
    img[:] = K.hx("#FCEBD6") * (1 - t) + K.hx("#7FBBE8") * t
    px = 1.0 / H
    # 云：噪声团 + 底面阴影
    for (cx, cy, s) in ((0.45, 0.86, 1.0), (1.35, 0.93, 0.7), (2.05, 0.82, 1.15), (2.9, 0.91, 0.8), (3.55, 0.84, 1.0),
                        (3.95, 0.95, 0.6)):
        d = np.sqrt(((X - cx) / (0.22 * s)) ** 2 + ((Y - cy) / (0.075 * s)) ** 2) + (n2 - 0.5) * 1.3
        c = np.clip((1.0 - d) * 2.2, 0, 1)
        shade = np.clip((cy - Y) / (0.07 * s) + 0.3, 0, 1)
        col = K.hx("#FFFFFF")[None, None, :] * (1 - shade[..., None]) + K.hx("#D6E4F5")[None, None, :] * shade[..., None]
        img[:] = img * (1 - c[..., None] * 0.95) + col * (c[..., None] * 0.95)
    # 彩虹
    rr = np.hypot(X - 1.15, Y + 0.22)
    for k, c in enumerate(("#E5766B", "#F2AE68", "#F6DC76", "#96D08C", "#7FBEE2", "#B49CD8")):
        r0 = 1.06 - k * 0.022
        over(img, np.clip((r0 - rr) / px, 0, 1) * np.clip((rr - (r0 - 0.024)) / px, 0, 1), c, 0.5)
    # 太阳
    over(img, np.exp(-((X - 3.2) ** 2 + (Y - 0.9) ** 2) / 0.006), "#FFE9A8", 0.7)
    over(img, disk(X, Y, 3.2, 0.9, 0.055, px), "#FFD36B")

    def ridge(base, a1, f1, a2, f2, ph):
        return base + a1 * np.sin(X * f1 + ph) + a2 * np.sin(X * f2 + ph * 2.3) + (n2 - 0.5) * 0.018

    def land(h, top, bot, grain=0.12):
        m = np.clip((h - Y) / px, 0, 1)
        g = np.clip((h - Y) / 0.18, 0, 1)[..., None]
        c = K.hx(top) * (1 - g) + K.hx(bot) * g
        c = c * (1 - grain / 2 + grain * n1[..., None]) * (1 - grain / 3 + grain * 0.66 * n2[..., None])
        img[:] = img * (1 - m[..., None]) + c * m[..., None]

    def tree(tx, ty, r, dark, light, trunk="#8A6342"):
        x0, x1 = max(0, int((tx - r * 2.2) / A * W)), min(W, int((tx + r * 2.2) / A * W) + 2)
        y0, y1 = max(0, int((1 - ty - r * 3.4) * H)), min(H, int((1 - ty + r * 0.6) * H) + 2)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        xs, ys, sub = X[y0:y1, x0:x1], Y[y0:y1, x0:x1], img[y0:y1, x0:x1]
        over(sub, np.clip((r * 0.16 - np.abs(xs - tx)) / px, 0, 1) * ((ys > ty - r * 0.1) & (ys < ty + r * 1.3)), trunk)
        for (dx, dy, rr_) in ((0, 1.9, 1.0), (-0.75, 1.45, 0.72), (0.75, 1.45, 0.72), (0, 2.55, 0.66), (-0.45, 2.2, 0.7),
                              (0.45, 2.2, 0.7)):
            over(sub, disk(xs, ys, tx + dx * r, ty + dy * r, rr_ * r, px), dark)
        for _ in range(30):
            a, d = rng.uniform(0, 6.28), rng.uniform(0, 1.0)
            cx, cy = tx + math.cos(a) * d * r * 1.1, ty + (1.95 + math.sin(a) * d * 0.9) * r
            over(sub, disk(xs, ys, cx - 0.1 * r, cy + 0.1 * r, r * rng.uniform(0.09, 0.2), px), light,
                 rng.uniform(0.4, 0.9))

    land(ridge(0.50, 0.075, 2.1, 0.035, 5.3, 0.7), "#B7CFE6", "#CFE0EC", 0.08)
    over(img, np.clip((ridge(0.50, 0.075, 2.1, 0.035, 5.3, 0.7) - Y) / px, 0, 1) *
         np.clip((Y - ridge(0.50, 0.075, 2.1, 0.035, 5.3, 0.7) + 0.045) * 30, 0, 1), "#F4F8FF", 0.55)
    land(ridge(0.39, 0.05, 2.9, 0.028, 7.0, 2.1), "#9FCB9A", "#BCDCA8")
    for _ in range(170):
        tx = rng.uniform(0, A)
        ty = 0.39 + 0.05 * math.sin(tx * 2.9 + 2.1) + 0.028 * math.sin(tx * 7.0 + 4.83) - rng.uniform(0.025, 0.09)
        tree(tx, ty, rng.uniform(0.012, 0.02), "#5E9B72", "#8CC196")
    land(ridge(0.265, 0.045, 1.7, 0.022, 6.1, 4.0), "#8CC56F", "#A9D581")
    # 小河
    cx = 2.55 + 0.32 * np.sin(Y * 17.0) * (0.3 - Y) / 0.3
    w = 0.012 + np.clip(0.27 - Y, 0, 1) * 0.55
    riv = np.clip((w - np.abs(X - cx)) / px, 0, 1) * (Y < 0.262)
    over(img, riv, "#7EC3E6")
    over(img, riv * (K.fbm(H, W, 14, 77) > 0.62), "#E8F7FF", 0.7)

    def castle(cx, base, s):
        wall, shade, roof, roof2 = "#FBF0DC", "#E3CDB0", "#D9698A", "#5F7FBF"
        def rect(x0, x1, y0, y1):
            return np.clip((X - x0) / px, 0, 1) * np.clip((x1 - X) / px, 0, 1) * np.clip((Y - y0) / px, 0, 1) * np.clip((y1 - Y) / px, 0, 1)
        body = rect(cx - 0.27 * s, cx + 0.27 * s, base, base + 0.27 * s)
        over(img, body, wall)
        over(img, rect(cx + 0.1 * s, cx + 0.27 * s, base, base + 0.27 * s), shade, 0.55)
        for k in range(-6, 7):
            over(img, rect(cx + (k * 0.044 - 0.012) * s, cx + (k * 0.044 + 0.012) * s, base + 0.27 * s, base + 0.305 * s), wall)
        brick = body * ((np.abs(((Y - base) / (0.03 * s)) % 1 - 0.5) > 0.44) |
                        (np.abs(((X + np.floor((Y - base) / (0.03 * s)) * 0.025 * s) / (0.05 * s)) % 1 - 0.5) > 0.46))
        over(img, brick, shade, 0.5)
        for (tx, tw, th, rh, rc) in ((-0.3, 0.07, 0.44, 0.19, roof2), (0.3, 0.07, 0.44, 0.19, roof2),
                                     (-0.13, 0.055, 0.4, 0.14, roof), (0.13, 0.055, 0.4, 0.14, roof),
                                     (0.0, 0.085, 0.56, 0.27, roof)):
            x0 = cx + tx * s
            tower = rect(x0 - tw * s, x0 + tw * s, base, base + th * s)
            over(img, tower, wall)
            over(img, tower * np.clip((X - x0 - tw * 0.2 * s) / px, 0, 1), shade, 0.6)
            yb = base + th * s
            ww = tw * 1.35 * s * np.clip(1 - (Y - yb) / (rh * s), 0, 1) ** 1.15
            cone = np.clip((ww - np.abs(X - x0)) / px, 0, 1) * ((Y >= yb) & (Y < yb + rh * s))
            over(img, cone, rc)
            over(img, cone * (X > x0), "#2E2A55", 0.18)
            over(img, cone * (np.abs(((Y - yb) / (0.022 * s)) % 1 - 0.5) > 0.4), "#FFFFFF", 0.25)
            over(img, rect(x0 - 0.004, x0 + 0.004, yb + rh * s - 0.01, yb + (rh + 0.09) * s), "#7A664C")
            over(img, rect(x0, x0 + 0.075 * s, yb + (rh + 0.045) * s, yb + (rh + 0.09) * s), "#F2B33D")
            for wy in (0.55, 0.78):
                over(img, rect(x0 - 0.017 * s, x0 + 0.017 * s, base + th * s * wy, base + th * s * wy + 0.045 * s), "#4A5E8C")
                over(img, disk(X, Y, x0, base + th * s * wy + 0.045 * s, 0.017 * s, px), "#4A5E8C")
        dr = np.maximum(rect(cx - 0.065 * s, cx + 0.065 * s, base, base + 0.09 * s),
                        disk(X, Y, cx, base + 0.09 * s, 0.065 * s, px))
        over(img, dr, "#8A5A34")
        over(img, dr * (np.abs((X - cx) / (0.022 * s) % 1 - 0.5) > 0.42), "#5E3A20", 0.7)
        for k in (-0.2, -0.11, 0.11, 0.2):
            over(img, rect(cx + (k - 0.017) * s, cx + (k + 0.017) * s, base + 0.12 * s, base + 0.19 * s), "#4A5E8C")

    castle(2.05, 0.255, 0.56)
    for _ in range(90):
        tx = rng.uniform(0, A)
        if abs(tx - 2.05) < 0.25 or abs(tx - 2.55) < 0.1:
            continue
        ty = 0.265 + 0.045 * math.sin(tx * 1.7 + 4.0) - rng.uniform(0.02, 0.07)
        tree(tx, ty, rng.uniform(0.022, 0.036), "#3F8B4F", "#84C16B")
    land(ridge(0.125, 0.028, 2.4, 0.016, 8.0, 1.2), "#6FB257", "#4F9445", 0.2)
    for _ in range(26):
        tx = rng.uniform(0, A)
        if abs(tx - 2.55) < 0.22:
            continue
        tree(tx, 0.07 + rng.uniform(-0.02, 0.04), rng.uniform(0.04, 0.062), "#2F7A45", "#7DBE5C", "#6E4A2E")
    # 热气球
    for (bx, by, s, c1, c2) in ((0.72, 0.72, 1.0, "#E8705E", "#FFF1D0"), (2.62, 0.7, 0.7, "#5E9BD6", "#FFF1D0"),
                                (3.75, 0.68, 0.85, "#F2C14E", "#D9698A")):
        body = np.clip((1 - np.sqrt(((X - bx) / (0.075 * s)) ** 2 + ((Y - by) / (0.095 * s)) ** 2)) * 0.075 * s / px, 0, 1)
        over(img, body, c1)
        u = (X - bx) / (0.075 * s) / np.sqrt(np.clip(1 - ((Y - by) / (0.095 * s)) ** 2, 0.02, 1))
        over(img, body * (np.sin(np.arcsin(np.clip(u, -1, 1)) * 4.0) > 0), c2)
        over(img, body * np.clip((X - bx) / (0.075 * s), 0, 1), "#3A2A40", 0.22)
        for sgn in (-1, 1):
            xx = bx + sgn * (0.05 * s - np.clip((by - 0.07 * s - Y) / (0.07 * s), 0, 1) * 0.028 * s)
            over(img, np.clip(1.5 - np.abs(X - xx) / px, 0, 1) * ((Y < by - 0.07 * s) & (Y > by - 0.14 * s)), "#6B5238")
        over(img, ((np.abs(X - bx) < 0.024 * s) & (Y < by - 0.135 * s) & (Y > by - 0.175 * s)).astype(np.float32), "#9A6B3E")
    # 鸟
    for (bx, by, s) in ((1.55, 0.72, 1.0), (1.66, 0.76, 0.7), (3.05, 0.72, 0.8), (0.25, 0.66, 0.7)):
        for sgn in (-1, 1):
            u = (X - bx) * sgn / (0.035 * s)
            over(img, ((u > 0) & (u < 1) & (np.abs(Y - by - 0.012 * s * np.sin(u * math.pi)) < 0.0035)).astype(np.float32),
                 "#3D4A66")

    def bunny(bx, by, s, col="#FFF6EC"):
        for (dx, dy, rx, ry) in ((0, 0.04, 0.05, 0.042), (0.038, 0.095, 0.03, 0.028), (0.028, 0.15, 0.009, 0.036),
                                 (0.055, 0.147, 0.009, 0.034), (-0.048, 0.05, 0.015, 0.015)):
            d = np.sqrt(((X - bx - dx * s) / (rx * s)) ** 2 + ((Y - by - dy * s) / (ry * s)) ** 2)
            over(img, np.clip((1 - d) * rx * s / px, 0, 1), col)
        over(img, disk(X, Y, bx + 0.048 * s, by + 0.102 * s, 0.005 * s, px), "#3A2A20")

    def deer(bx, by, s):
        col = "#C98A52"
        for dx in (-0.055, -0.025, 0.03, 0.058):
            over(img, ((np.abs(X - bx - dx * s) < 0.006 * s) & (Y > by) & (Y < by + 0.09 * s)).astype(np.float32), "#A86E3E")
        for (dx, dy, rx, ry) in ((0, 0.11, 0.085, 0.045), (0.075, 0.165, 0.022, 0.05), (0.098, 0.205, 0.032, 0.025)):
            d = np.sqrt(((X - bx - dx * s) / (rx * s)) ** 2 + ((Y - by - dy * s) / (ry * s)) ** 2)
            over(img, np.clip((1 - d) * rx * s / px, 0, 1), col)
        for (dx, dy) in ((-0.04, 0.125), (-0.01, 0.135), (0.02, 0.12), (-0.02, 0.1), (0.035, 0.11)):
            over(img, disk(X, Y, bx + dx * s, by + dy * s, 0.007 * s, px), "#FFF3E0")
        for (ax, ay, bx2, by2) in ((0.085, 0.225, 0.065, 0.285), (0.072, 0.262, 0.045, 0.27), (0.1, 0.225, 0.115, 0.285),
                                   (0.108, 0.256, 0.135, 0.268)):
            x0_, y0_, x1_, y1_ = bx + ax * s, by + ay * s, bx + bx2 * s, by + by2 * s
            tt = np.clip(((X - x0_) * (x1_ - x0_) + (Y - y0_) * (y1_ - y0_)) / ((x1_ - x0_) ** 2 + (y1_ - y0_) ** 2), 0, 1)
            over(img, np.clip(2.0 - np.hypot(X - x0_ - tt * (x1_ - x0_), Y - y0_ - tt * (y1_ - y0_)) / px, 0, 1), "#7A5130")
        over(img, disk(X, Y, bx + 0.105 * s, by + 0.212 * s, 0.005 * s, px), "#2A1A10")

    deer(1.05, 0.075, 0.95)
    deer(3.42, 0.09, 0.75)
    for (bx, by, s) in ((0.45, 0.05, 1.0), (1.62, 0.04, 0.8), (2.95, 0.06, 0.9), (3.85, 0.04, 1.0)):
        bunny(bx, by, s)
    for _ in range(700):
        fx, fy = rng.uniform(0, A), rng.uniform(0.0, 0.12)
        r = rng.uniform(0.004, 0.011)
        col = ("#F4D35E", "#FFF7EA", "#EE8E8A", "#C7A4E0", "#F6A8C4")[rng.integers(5)]
        x0, x1 = max(0, int((fx - 3 * r) / A * W)), min(W, int((fx + 3 * r) / A * W) + 2)
        y0, y1 = max(0, int((1 - fy - 3 * r) * H)), min(H, int((1 - fy + 3 * r) * H) + 2)
        xs, ys, sub = X[y0:y1, x0:x1], Y[y0:y1, x0:x1], img[y0:y1, x0:x1]
        for k in range(5):
            a = k * 1.2566
            over(sub, disk(xs, ys, fx + r * math.cos(a), fy + r * math.sin(a), r * 0.75, px), col)
        over(sub, disk(xs, ys, fx, fy, r * 0.55, px), "#F2B33D")
    img *= (0.955 + 0.09 * K.fbm(H, W, 9, 91))[..., None]
    return K.save_img("打闹区壁画", img, "JPEG", 90)


def mountain_paint():
    W, H = 1024, 896
    Y = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
    X = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :] * np.ones((H, 1), np.float32)
    grain = K.fbm(H, W, 6, 5)
    img = np.zeros((H, W, 3), np.float32)
    img[:] = K.hx("#E8D3A8")
    img *= (0.9 + 0.2 * K.fbm(H, W, 160, 6))[..., None]
    for (peaks, col) in ((((0.18, 0.72), (0.62, 0.93), (0.92, 0.6)), "#8FB7C9"), (((0.0, 0.5), (0.35, 0.68), (0.8, 0.52)), "#6F9E8E"),
                         (((0.15, 0.3), (0.55, 0.4), (1.0, 0.33)), "#5C8A5A")):
        h = np.zeros_like(X)
        for (px_, py) in peaks:
            h = np.maximum(h, py - np.abs(X - px_) * 1.25 + (K.fbm(H, W, 60, 12) - 0.5) * 0.05)
        over(img, np.clip((h - Y) * H, 0, 1), col)
        over(img, np.clip((h - Y) * H, 0, 1) * np.clip((Y - h + 0.07) * 40, 0, 1) * (h > 0.55), "#F7F5EF")
    over(img, disk(X, Y, 0.86, 0.88, 0.06, 0.002), "#F6C95A")
    img *= (0.93 + 0.14 * grain)[..., None]
    rng = np.random.default_rng(2)
    for i in range(7):
        for j in range(6):
            cx, cy = (i + 0.5 + rng.uniform(-0.1, 0.1)) / 7, (j + 0.5 + rng.uniform(-0.1, 0.1)) / 6
            over(img, disk(X, Y, cx, cy, 0.008, 0.002), "#4A4038")
            over(img, disk(X, Y, cx, cy, 0.0045, 0.002), "#BDB7AC")
    return K.save_img("攀岩山", img, "JPEG", 88)


def rug_paint():
    """中间的游戏地垫：一座小岛地图（路、河、房子、树），孩子在上面推小车。"""
    W, H = 1024, 868
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    img[:] = K.hx("#A8D5E8")
    n = K.fbm(H, W, 110, 44)
    island = np.clip((1 - np.sqrt(((X - 512) / 470) ** 2 + ((Y - 434) / 390) ** 2) + (n - 0.5) * 0.3) * 40, 0, 1)
    over(img, np.clip(island * 1.0, 0, 1), "#F3DFA8")
    inner = np.clip((1 - np.sqrt(((X - 512) / 430) ** 2 + ((Y - 434) / 352) ** 2) + (n - 0.5) * 0.3) * 40, 0, 1)
    over(img, inner, "#A9D48A")
    road = np.abs(np.sqrt(((X - 512) / 300) ** 2 + ((Y - 434) / 230) ** 2) - 1) * 250
    over(img, np.clip(26 - road, 0, 1), "#8C8F99")
    over(img, np.clip(2.5 - road, 0, 1) * ((np.arctan2(Y - 434, X - 512) * 24) % 2 < 1), "#FFFFFF")
    riv = np.abs(X - 512 - 70 * np.sin(Y / 70.0))
    over(img, np.clip(20 - riv, 0, 1) * inner, "#6FBBE0")
    for (bx, by) in ((250, 420), (770, 450)):
        over(img, ((np.abs(X - bx) < 45) & (np.abs(Y - by) < 30)).astype(np.float32), "#FFF2DC")
        over(img, ((Y < by - 30) & (Y > by - 75) & (np.abs(X - bx) < (Y - by + 75) * 1.3)).astype(np.float32), "#E0705C")
        over(img, ((np.abs(X - bx) < 11) & (Y > by) & (Y < by + 30)).astype(np.float32), "#7A5536")
    rng = np.random.default_rng(8)
    for _ in range(60):
        tx, ty = rng.uniform(120, 900), rng.uniform(110, 760)
        if abs(np.sqrt(((tx - 512) / 300) ** 2 + ((ty - 434) / 230) ** 2) - 1) < 0.18 or abs(tx - 512 - 70 * math.sin(ty / 70)) < 50:
            continue
        over(img, disk(X, Y, tx, ty, rng.uniform(13, 24)), ("#4E9457", "#6BAA55", "#E79BB4")[rng.integers(3)])
    img *= (0.9 + 0.2 * K.fbm(H, W, 4, 3))[..., None]
    return K.save_img("游戏地垫", img, "JPEG", 88)


def drawing_paint():
    """四张孩子气的蜡笔画（自己画的：房子、花、猫、城堡），拼 2×2。"""
    S = 1024
    img = np.zeros((S, S, 3), np.float32)
    img[:] = K.hx("#FBF8F0")
    img *= (0.96 + 0.08 * K.fbm(S, S, 5, 1))[..., None]
    rng = np.random.default_rng(3)

    def stroke(pts, col, w=7):
        layer = np.zeros((S, S, 4), np.float32)
        for a, b in zip(pts[:-1], pts[1:]):
            a2 = (a[0] + rng.uniform(-3, 3), a[1] + rng.uniform(-3, 3))
            b2 = (b[0] + rng.uniform(-3, 3), b[1] + rng.uniform(-3, 3))
            K._line(layer, a2, b2, w, w, K.hx(col))
        over(img, layer[..., 3] * (0.55 + 0.45 * K.vnoise(S, S, 3, 7)), col)

    def circ(cx, cy, r, col, w=7):
        stroke([(cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.linspace(0, 6.4, 26)], col, w)

    # 左上：房子太阳
    stroke([(110, 420), (110, 250), (360, 250), (360, 420), (110, 420)], "#D9573F")
    stroke([(90, 260), (235, 130), (380, 260)], "#5A7BD0", 10)
    stroke([(210, 420), (210, 330), (260, 330), (260, 420)], "#8A5A34")
    circ(420, 90, 45, "#F2B821", 12)
    stroke([(20, 450), (490, 440)], "#4FA64F", 14)
    # 右上：花
    for (fx, fy, c) in ((640, 200, "#E05C8A"), (780, 260, "#8E6AD0"), (900, 180, "#F08A24")):
        stroke([(fx, fy), (fx - 6, 440)], "#4FA64F", 8)
        for a in range(6):
            circ(fx + 44 * math.cos(a), fy + 44 * math.sin(a), 24, c, 10)
        circ(fx, fy, 18, "#F2B821", 14)
    # 左下：猫
    circ(250, 790, 120, "#E8892C", 10)
    circ(250, 640, 75, "#E8892C", 10)
    stroke([(190, 600), (185, 520), (235, 570)], "#E8892C", 10)
    stroke([(270, 570), (320, 520), (312, 602)], "#E8892C", 10)
    for dx in (-28, 28):
        circ(250 + dx, 630, 9, "#333333", 9)
    stroke([(365, 800), (440, 750), (420, 660)], "#E8892C", 14)
    for dy in (655, 672):
        stroke([(160, dy - 8), (225, dy)], "#555555", 3)
        stroke([(275, dy), (340, dy - 8)], "#555555", 3)
    # 右下：城堡
    stroke([(600, 930), (600, 720), (900, 720), (900, 930), (600, 930)], "#8E6AD0", 9)
    for x in (600, 900):
        stroke([(x - 45, 720), (x, 600), (x + 45, 720), (x - 45, 720)], "#D9573F", 9)
    stroke([(710, 930), (710, 840), (750, 810), (790, 840), (790, 930)], "#8A5A34", 9)
    stroke([(680, 720), (750, 580), (820, 720)], "#5A7BD0", 9)
    stroke([(750, 580), (750, 530), (800, 545), (750, 562)], "#F08A24", 8)
    return K.save_img("蜡笔画", img, "JPEG", 88)


# ------------------------------------------------------------------ 壁画和立体浮雕
def mural(h):
    img = mural_paint()
    m = K.img_mat("F1B_打闹区壁画", img, rough=0.85)
    f = h.face_by_wall(R, "WF1_014")
    z0, z1 = F + 0.96, 4.53
    L = f["L"]
    wins = [(o["s"] - o["w"] / 2 - 0.02, o["s"] + o["w"] / 2 + 0.02, F + o["sill"] + o["h"] + 0.02) for o in f["ops"]]
    ztop = max(w[2] for w in wins)
    rects = [(0.0, L, ztop, z1)]
    cur = 0.0
    for a, b_, _ in sorted(wins):
        if a > cur:
            rects.append((cur, a, z0, ztop))
        cur = b_
    if cur < L:
        rects.append((cur, L, z0, ztop))
    vs, fs, uvs = [], [], []
    ss = lambda s: s / L
    zz = lambda z: (z - z0) / (z1 - z0)
    for (s0, s1, za, zb) in rects:
        b0 = len(vs)
        quad = ((s0, za), (s1, za), (s1, zb), (s0, zb))
        for (s, z) in quad:
            p_ = h.pt(f, s, h.FT + 0.004)
            vs.append((p_[0], p_[1], z))
        fs.append((b0, b0 + 1, b0 + 2, b0 + 3))
        uvs.append([(ss(s), zz(z)) for (s, z) in quad])
    o = K.mesh("F1B_城堡壁画", vs, fs, m, uvs=uvs)
    n = o.data.polygons[0].normal
    if n.x * f["n"][0] + n.y * f["n"][1] < 0:
        o.data.flip_normals()
    h.tg(o, R, "整面城堡壁画", role="wall_mounted")

    # 立体浮雕：软云、软山、软树（软包板切出来的样子，贴在墙上，下沿高过 1.1 m 的墙裙不给踩）
    def s_of(x):
        return (x - f["A"][0]) / f["u"][0]

    def relief(name, poly_sz, off0, off1, mm):
        vs, fs = [], []
        n = len(poly_sz)
        for off in (off0, off1):
            for (s, z) in poly_sz:
                p = h.pt(f, s, off)
                vs.append((p[0], p[1], z))
        for i in range(n):
            j = (i + 1) % n
            fs.append((i, j, j + n, i + n))
        fs.append(tuple(range(n, 2 * n)))
        fs.append(tuple(range(n - 1, -1, -1)))
        o = K.mesh(name, vs, fs, mm)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        kit.bevel(o, 0.012, 2)
        h.tg(o, R, role="wall_mounted", **({"x_nodec": True} if "树冠" in name else {}))
        return o

    def circle(s, z, r, n=18):
        return [(s + r * math.cos(2 * math.pi * k / n), z + r * math.sin(2 * math.pi * k / n)) for k in range(n)]

    white = K.flat_mat("F1B_浮雕云白", "#FDFBF6", 0.9)
    leaf = [K.flat_mat("F1B_浮雕绿%d" % i, c, 0.85) for i, c in enumerate(("#5C9E58", "#7DB864", "#9CCB6E"))]
    trunk = K.flat_mat("F1B_浮雕树干", "#9A6B45", 0.8)
    for k, (x, z, s) in enumerate(((-19.4, 4.12, 1.0), (-15.9, 4.18, 1.25), (-11.7, 4.1, 0.9), (-8.2, 4.16, 1.1))):
        for j, (dx, dz, r) in enumerate(((0, 0, 0.2), (0.2, 0.03, 0.14), (-0.21, -0.02, 0.15), (0.07, 0.12, 0.13),
                                         (-0.09, 0.09, 0.12))):
            relief("F1B_壁画软云_%d_%d" % (k, j), circle(s_of(x + dx * s), z + dz * s, r * s), h.FT + 0.004,
                   h.FT + 0.045 + 0.006 * j, white)
    for k, (x, hh, s) in enumerate(((-20.05, 2.5, 0.9), (-12.35, 3.0, 1.0), (-11.0, 2.35, 0.8), (-7.65, 2.75, 0.95))):
        sx = s_of(x)
        relief("F1B_壁画软树干_%d" % k, [(sx - 0.05, F + 0.96), (sx + 0.05, F + 0.96), (sx + 0.035, hh - 0.2),
                                        (sx - 0.035, hh - 0.2)], h.FT + 0.004, h.FT + 0.03, trunk)
        for j, (dx, dz, r) in enumerate(((0, 0, 0.34), (-0.22, -0.2, 0.24), (0.22, -0.18, 0.23), (0.02, 0.27, 0.22))):
            rr = r * s
            sx2 = min(max(sx + dx * s, rr + 0.02), L - rr - 0.02)
            relief("F1B_壁画软树冠_%d_%d" % (k, j), circle(sx2, hh + dz * s, rr), h.FT + 0.004,
                   h.FT + 0.038 + 0.008 * j, leaf[(k + j) % 3])


# ------------------------------------------------------------------ 软体城堡
def scallop_cone(name, cx, cy, z0, r, hgt, m, n=48, lobes=12):
    vs = [(cx, cy, z0 + hgt)]
    rings = ((0.34, 0.62), (0.68, 0.28), (1.0, 0.0))
    for (rf, zf) in rings:
        for k in range(n):
            a = 2 * math.pi * k / n
            sag = -0.055 * abs(math.sin(a * lobes / 2)) if zf == 0.0 else 0.0
            vs.append((cx + r * rf * math.cos(a), cy + r * rf * math.sin(a), z0 + hgt * zf + sag))
    fs = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    for j in range(2):
        a0, a1 = 1 + j * n, 1 + (j + 1) * n
        fs += [(a0 + k, a1 + k, a1 + (k + 1) % n, a0 + (k + 1) % n) for k in range(n)]
    return K.mesh(name, vs, fs, m, smooth=True)


def arch_frame(name, x, y, z0, w, hgt, th, m):
    """立在 x=常数面上的软拱圈（隧道口）。"""
    pts = [(x, y - w / 2, z0)]
    rz = hgt - w / 2
    for k in range(13):
        a = math.pi * (1 - k / 12)
        pts.append((x, y + w / 2 * math.cos(a), z0 + rz + w / 2 * math.sin(a)))
    pts.append((x, y + w / 2, z0))
    return K.tube(name, pts, [th] * len(pts), m, sides=8)


def castle(h):
    stone = K.img_mat("F1B_软石块布", block_tex(), size_m=(1.2, 1.2), rough=0.8)
    coral, mint = h.M("垫_珊瑚"), h.M("垫_鼠尾草绿")
    blue, yellow, cream = h.M("垫_雾蓝"), h.M("垫_芥末黄"), h.M("垫_奶油")
    lilac = K.flat_mat("F1B_软包丁香紫", "#B9A2D4", 0.75)
    dark = K.flat_mat("F1B_城堡窗里", "#3B3350", 0.9)
    glow = K.flat_mat("F1B_城堡窗暖光", "#FFC266", 0.6, emit=1.6)
    z = F + 0.03
    x0, x1 = -17.05, -15.05
    top = z + 0.8

    def soft(size, loc, mm, name, label=None, w=0.05, **kw):
        o = kit.beveled_box(size, loc, 0, mat=mm, name=name, anchor="bottom", width=w, segments=3)
        return h.tg(o, R, label, **kw)

    # 保护垫：城堡四周铺满
    for i, (cx, cy, sx, sy) in enumerate(((-17.9, 2.25, 1.55, 1.9), (-16.4, 3.55, 1.45, 0.9), (-14.35, 1.3, 1.35, 1.75))):
        soft((sx - 0.02, sy - 0.02, 0.06), (cx, cy, F), (blue, mint, yellow)[i], "F1B_城堡保护垫_%d" % i, "城堡保护垫",
             w=0.02)
    # 平台：后墙块 + 前墙块 + 顶板，中间一条能钻的隧道
    soft((x1 - x0, 0.53, 0.55), ((x0 + x1) / 2, 0.665, z), stone, "F1B_城堡后墙", w=0.04)
    soft((x1 - x0, 0.2, 0.55), ((x0 + x1) / 2, 1.65, z), stone, "F1B_城堡小屋_城墙", "城堡小软屋", w=0.04,
         clickable=True, collide=True)
    soft((x1 - x0, 1.35, 0.25), ((x0 + x1) / 2, 1.075, z + 0.55), stone, "F1B_城堡平台", "城堡平台（离地 0.83）", w=0.05,
         collide=True)
    # 洞底只铺一层薄软垫（名字沿用“实心芯”，里头现在是空的）：y 0.93~1.55，两头通
    soft((x1 - x0 - 0.006, 0.62, 0.03), ((x0 + x1) / 2, 1.24, F), mint, "F1B_城堡实心芯", w=0.01)
    for sx in (x0, x1):
        arch_frame("F1B_隧道软拱", sx, 1.24, z, 0.70, 0.59, 0.04, yellow)
        kx = sx + (-0.016 if sx == x0 else 0.016)
        vs, fs = [], []
        for side in (-1, 1):                               # 门帘向两边束起，中间敞开
            edge, base = 1.24 + side * 0.31, len(vs)
            rows = ((0.50, -0.01, 0.08), (0.40, 0.0, 0.075), (0.25, 0.012, 0.05), (0.13, 0.0, 0.07), (0.02, -0.01, 0.09))
            for zz_, oi, oo in rows:
                for c in range(5):
                    o_ = oi + (oo - oi) * c / 4
                    vs.append((kx + 0.012 * math.sin(c * 1.6), edge + side * o_, z + zz_))
            fs += [(base + r * 5 + c, base + r * 5 + c + 1, base + (r + 1) * 5 + c + 1, base + (r + 1) * 5 + c)
                   for r in range(4) for c in range(4)]
        h.tg(K.mesh("F1B_城堡门帘", vs, fs, lilac, smooth=True), R, float_ok=True)
    # 城垛（圆头软垛，前面留滑梯口和上台阶口）
    mer = []
    for k in range(6):
        mer.append((x0 + 0.42 + k * 0.232, 0.49, 0.15, 0.17))
    for x in (x0 + 0.08, x1 - 0.08):
        for y in (1.05, 1.31, 1.6):
            mer.append((x, y, 0.15, 0.17))
    mer.append((-16.1, 1.66, 0.3, 0.16))
    for i, (x, y, sx, sy) in enumerate(mer):
        soft((sx, sy, 0.24), (x, y, top), (coral, cream, blue)[i % 3], "F1B_城堡软垛", w=0.055)
    # 两座圆塔
    for i, (tx, ty, roof) in enumerate(((-17.17, 0.66, coral), (-14.93, 0.66, mint))):
        t = kit.cylinder(0.29, 1.85, (tx, ty, z), 0, stone, "F1B_城堡小屋_圆塔", segments=28)
        kit.bevel(t, 0.035, 2)
        h.tg(t, R)
        for zz_, mm in ((z + 0.95, yellow), (z + 1.8, cream)):
            r = kit.cylinder(0.325, 0.09, (tx, ty, zz_), 0, mm, "F1B_城堡塔腰线", segments=28)
            kit.bevel(r, 0.035, 2)
            h.tg(r, R, float_ok=True)
        h.tg(scallop_cone("F1B_城堡小屋_尖顶", tx, ty, z + 1.87, 0.42, 0.72, roof), R, float_ok=True)
        h.tg(K.blob("F1B_城堡塔顶球", 0.055, yellow, sub=2, noise=0.0, loc=(tx, ty, z + 2.62)), R, float_ok=True)
        h.tg(kit.cylinder(0.01, 0.34, (tx, ty, z + 2.6), 0, h.M("黑框"), "F1B_城堡小屋_旗杆", segments=6), R, float_ok=True)
        fl = K.mesh("F1B_城堡小屋_旗", [(tx, ty, z + 2.94), (tx + 0.3, ty + 0.02, z + 2.87), (tx, ty, z + 2.78)], [(0, 1, 2)],
                    (yellow, blue)[i])
        h.tg(fl, R, float_ok=True)
        # 拱窗：暖光从里面透出来
        for ang, zz_ in ((90, z + 1.3), (50 if i == 0 else 130, z + 0.45), (125 if i == 0 else 55, z + 1.35)):
            a = math.radians(ang)
            cxw, cyw = tx + 0.292 * math.cos(a), ty + 0.292 * math.sin(a)
            tn = (-math.sin(a), math.cos(a))
            outline = [(-0.075, 0.0), (0.075, 0.0), (0.075, 0.14)] + \
                      [(0.075 * math.cos(math.pi * k / 8), 0.14 + 0.075 * math.sin(math.pi * k / 8)) for k in range(1, 9)]
            vs = [(cxw + tn[0] * u, cyw + tn[1] * u, zz_ + v) for (u, v) in outline]
            w_ = K.mesh("F1B_城堡小屋_塔窗", vs, [tuple(range(len(vs)))], glow if ang == 90 else dark)
            h.tg(w_, R, float_ok=True)
            ring = vs + [vs[0]]
            h.tg(K.tube("F1B_城堡窗框", ring, [0.018] * len(ring), cream, sides=6, cap=False), R, float_ok=True)
    # 正面徽章：星星和小书（软布贴）
    star = [(-16.05 + (0.11 if k % 2 == 0 else 0.048) * math.cos(math.pi / 2 + k * math.pi / 5),
             1.755, z + 0.3 + (0.11 if k % 2 == 0 else 0.048) * math.sin(math.pi / 2 + k * math.pi / 5)) for k in range(10)]
    h.tg(K.mesh("F1B_城堡星章", star, [tuple(range(10))], yellow), R, float_ok=True)
    for x in (-16.6, -15.5):
        h.tg(K.mesh("F1B_城堡布挂旗", [(x - 0.13, 1.757, z + 0.53), (x + 0.13, 1.757, z + 0.53), (x + 0.13, 1.757, z + 0.19),
                                     (x, 1.757, z + 0.08), (x - 0.13, 1.757, z + 0.19)], [(4, 3, 2, 1, 0)], lilac), R,
             float_ok=True)
    # 软台阶（北面西侧，上平台）
    for k, hgt in enumerate((0.2, 0.4, 0.6)):
        soft((0.95, 0.3, hgt), (-16.6, 2.5 - 0.3 * k, F + 0.03), (blue, coral, yellow)[k], "F1B_城堡软台阶_%d" % k,
             "城堡软台阶" if k == 0 else None, w=0.045, collide=True)
    # 小软滑梯：平台北沿滑进球池
    prof = [(-0.52, 0.14), (-0.52, 0.05), (-0.46, 0.0), (0.46, 0.0), (0.52, 0.05), (0.52, 0.14), (0.47, 0.155),
            (0.43, 0.06), (-0.43, 0.06), (-0.47, 0.155)]
    path = []
    for k in range(11):
        t = k / 10
        y = 1.72 + 1.5 * t
        zz_ = top - 0.06 - (top - 0.06 - (F + 0.45)) * (3 * t * t - 2 * t * t * t)
        path.append((y, zz_))
    m_ = len(prof)
    vs, fs = [], []
    for (y, zz_) in path:
        vs += [(-15.5 + u, y, zz_ + v) for (u, v) in prof]
    for i in range(len(path) - 1):
        for k in range(m_):
            k2 = (k + 1) % m_
            fs.append((i * m_ + k, i * m_ + k2, (i + 1) * m_ + k2, (i + 1) * m_ + k))
    fs.append(tuple(range(m_)))
    fs.append(tuple((len(path) - 1) * m_ + k for k in range(m_ - 1, -1, -1)))
    import bmesh
    sl = K.mesh("F1B_城堡小滑梯", vs, fs, K.flat_mat("F1B_滑梯软胶黄", "#F6BE45", 0.35), smooth=True)
    bm = bmesh.new()
    bm.from_mesh(sl.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(sl.data)
    bm.free()
    h.tg(sl, R, "城堡小滑梯（滑进球池）", float_ok=True, x_nodec=True, collide=True)
    INFO.update(castle_platform_above_floor=round(top - F, 3), merlon_top=round(top + 0.24 - F, 3),
                castle_x=[-17.46, -14.64], castle_y=[0.38, 1.75])


# ------------------------------------------------------------------ 海洋球池
def ball_pit(h):
    cx, cy, W, D = -14.95, 3.7, 3.3, 2.0
    t, hh = 0.24, 0.4
    cols = ("垫_雾蓝", "垫_珊瑚", "垫_芥末黄", "垫_鼠尾草绿")
    for k, (dx, dy, sx, sy) in enumerate(((0, -D / 2 + t / 2, W, t), (0, D / 2 - t / 2, W, t),
                                          (-W / 2 + t / 2, 0, t, D - 2 * t), (W / 2 - t / 2, 0, t, D - 2 * t))):
        o = kit.beveled_box((sx, sy, hh), (cx + dx, cy + dy, F), 0, mat=h.M(cols[k]), name="F1B_球池围垫", anchor="bottom",
                            width=0.1, segments=4)
        h.tg(o, R, "海洋球池")
    iw, idp = W - 2 * t, D - 2 * t
    bed = kit.box((iw, idp, 0.14), (cx, cy, F), 0, h.M("垫_雾蓝"), "F1B_球池底层", anchor="bottom")
    h.tg(bed, R)
    palette = ("#EF5B4C", "#FFC93C", "#3FA7E0", "#5CC46B", "#F58BB8", "#FBF7EE")
    srcs = []
    for i, c in enumerate(palette):
        me = h.icosphere_mesh("F1B_球网格_%d" % i, 0.047, 2)
        me.materials.append(mat.plastic(c, name="F1B_海洋球_%d" % i))
        srcs.append(me)
    n = 0
    step = 0.096
    for layer, zz_ in enumerate((0.175, 0.245, 0.31)):
        y = cy - idp / 2 + 0.05 + (0.03 if layer % 2 else 0)
        row = 0
        while y < cy + idp / 2 - 0.04:
            x = cx - iw / 2 + 0.05 + (step / 2 if (row + layer) % 2 else 0)
            while x < cx + iw / 2 - 0.04:
                mound = 0.035 * math.sin(x * 5.3) * math.cos(y * 4.1) if layer == 2 else 0.0
                o = K.inst(srcs[RNG.randrange(6)], "F1B_海洋球_%d层" % layer, (x + RNG.uniform(-0.012, 0.012),
                                                             y + RNG.uniform(-0.012, 0.012),
                                                             F + zz_ + mound + RNG.uniform(-0.012, 0.02)))
                h.tg(o, R, float_ok=True, x_nodec=True)
                n += 1
                x += step
            y += step * 0.88
            row += 1
    for k in range(14):
        a = RNG.uniform(0, 6.28)
        o = K.inst(srcs[RNG.randrange(6)], "F1B_海洋球_2层", (cx + W * 0.62 * math.cos(a), cy + D * 0.68 * math.sin(a), F + 0.085))
        if o.location.y < 2.6 or (o.location.x < -16.6):
            o.location = (-13.0 - RNG.random() * 0.5, 3.0 + RNG.random() * 1.6, F + 0.085)
        h.tg(o, R, float_ok=True, x_nodec=True)
    INFO.update(pit_depth=round(hh, 2), pit_x=[cx - W / 2, cx + W / 2], pit_y=[cy - D / 2, cy + D / 2], balls_hi=n + 14)


# ------------------------------------------------------------------ 吊环、蹦跳垫
def rings(h):
    cx, cy = -19.35, 6.0
    wood = h.M("橡木")
    zt = F + 2.25
    for sx in (-0.85, 0.85):
        for sy in (-0.6, 0.6):
            h.tg(K.tube("F1B_吊环架腿", [(cx + sx, cy + sy, F + 0.12), (cx + sx * 0.93, cy, zt)], [0.055, 0.045], wood, sides=10),
                 R, float_ok=True, collide=True)
    h.tg(K.tube("F1B_吊环架横梁", [(cx - 0.92, cy, zt), (cx + 0.92, cy, zt)], [0.06, 0.06], wood, sides=12), R,
         "吊环架", float_ok=True)
    strap = h.M("垫_雾蓝")
    for sx, c in ((-0.28, "垫_珊瑚"), (0.28, "垫_芥末黄")):
        hang = (cx + sx, cy, zt)
        rr, rt, zc = 0.138, 0.019, F + 1.438               # 内径 ≥0.23 防卡头；环底离垫面仍是 1.16
        belt = K.tube("F1B_吊环带", [(0, 0, 0), (0, 0, zc + rr - zt)], [0.014, 0.014], strap, sides=5)
        belt.location = hang
        h.tg(belt, R, "吊环（会晃）", float_ok=True, x_nodec=True)
        ring = [(rr * math.cos(a), 0.0, zc + rr * math.sin(a) - zt) for a in np.linspace(0, 2 * math.pi, 41)]
        ro = K.tube("F1B_吊环", ring, [rt] * len(ring), h.M(c), sides=8, cap=False)
        ro.parent = belt
        h.tg(ro, R, "吊环", float_ok=True, x_nodec=True)
        rlo = K.tube("F1B_吊环_低", [(rr * math.cos(q), 0.0, zc + rr * math.sin(q) - zt)
                                   for q in np.linspace(0, 2 * math.pi, 37)], [rt] * 37, h.M(c), sides=4, cap=False)
        F1B_game.MOBILE_ME[ro.data.name] = rlo.data
        bpy.data.objects.remove(rlo, do_unlink=True)
    o = kit.beveled_box((2.5, 2.3, 0.12), (cx, cy, F), 0, mat=h.M("垫_鼠尾草绿"), name="F1B_吊环软垫", anchor="bottom",
                        width=0.04, segments=2)
    h.tg(o, R, "吊环软垫", collide=True)
    INFO.update(ring_bottom_above_floor=1.28, ring_inner_dia=0.237, ring_mat=[2.5, 2.3, 0.12])


def trampoline(h):
    cx, cy, r = -10.35, 2.5, 0.8
    mm = K.flat_mat("F1B_蹦垫网布", "#2E3F66", 0.9)
    ns, rr = 40, r - 0.16
    vs, fs = [(0.0, 0.0, 0.0)], []
    for q in range(1, 7):
        vs += [(rr * q / 6 * math.cos(2 * math.pi * i / ns), rr * q / 6 * math.sin(2 * math.pi * i / ns), 0.0) for i in range(ns)]
    fs += [(0, 1 + i, 1 + (i + 1) % ns) for i in range(ns)]
    for q in range(5):
        a0, a1 = 1 + q * ns, 1 + (q + 1) * ns
        fs += [(a0 + i, a1 + i, a1 + (i + 1) % ns, a0 + (i + 1) % ns) for i in range(ns)]
    d = K.mesh("F1B_蹦垫面", vs, fs, mm, loc=(cx, cy, F + 0.21))
    lv = [(0.0, 0.0, 0.0)]
    for q in range(1, 4):
        lv += [(rr * q / 3 * math.cos(2 * math.pi * i / 20), rr * q / 3 * math.sin(2 * math.pi * i / 20), 0.0) for i in range(20)]
    lf = [(0, 1 + i, 1 + (i + 1) % 20) for i in range(20)]
    for q in range(2):
        a0, a1 = 1 + q * 20, 1 + (q + 1) * 20
        lf += [(a0 + i, a1 + i, a1 + (i + 1) % 20, a0 + (i + 1) % 20) for i in range(20)]
    lo = K.mesh("F1B_蹦垫面_低", lv, lf, mm, loc=(cx, cy, F + 0.21))
    F1B_game.MOBILE_ME["F1B_蹦垫面"] = lo.data
    bpy.data.objects.remove(lo, do_unlink=True)
    h.tg(d, R, "蹦床弹面", float_ok=True, x_bounce=True, x_nodec=True)
    star = [((0.24 if k % 2 == 0 else 0.1) * math.cos(math.pi / 2 + k * math.pi / 5),
             (0.24 if k % 2 == 0 else 0.1) * math.sin(math.pi / 2 + k * math.pi / 5), 0.002) for k in range(10)]
    st_ = K.mesh("F1B_蹦垫星", star, [tuple(range(10))], h.M("垫_芥末黄"))
    st_.parent = d
    h.tg(st_, R, float_ok=True)
    cols = ("垫_珊瑚", "垫_芥末黄", "垫_雾蓝", "垫_鼠尾草绿")
    for k in range(8):
        a0, a1 = 2 * math.pi * k / 8 + 0.01, 2 * math.pi * (k + 1) / 8 - 0.01
        poly = [(cx + r * math.cos(a0 + (a1 - a0) * i / 6), cy + r * math.sin(a0 + (a1 - a0) * i / 6)) for i in range(7)]
        poly += [(cx + (r - 0.22) * math.cos(a1 - (a1 - a0) * i / 6), cy + (r - 0.22) * math.sin(a1 - (a1 - a0) * i / 6))
                 for i in range(7)]
        o = kit.extrude_polygon(poly, F + 0.13, F + 0.25, h.M(cols[k % 4]), "F1B_蹦垫包边")
        kit.bevel(o, 0.04, 3)
        h.tg(o, R, "蹦跳垫" if k == 0 else None, float_ok=True, collide=True)
        a = (a0 + a1) / 2
        h.tg(kit.cylinder(0.035, 0.14, (cx + (r - 0.1) * math.cos(a), cy + (r - 0.1) * math.sin(a), F), 0, h.M("黑框"),
                          "F1B_蹦垫脚", segments=8), R)
    INFO.update(trampoline_top=0.25)


# ------------------------------------------------------------------ 头顶：云、热气球、彩旗
def sky(h):
    cloud = K.flat_mat("F1B_软云", "#FFFFFF", 1.0, emit=0.22)
    for k, (x, y, z, s) in enumerate(((-18.6, 3.4, 4.12, 1.0), (-13.4, 8.9, 4.15, 1.15), (-9.8, 3.2, 4.1, 0.85),
                                      (-16.0, 6.6, 4.2, 0.75), (-10.6, 7.2, 4.18, 0.9))):
        parts_ = []
        for j, (dx, dy, dz, r) in enumerate(((0, 0, 0, 0.27), (0.3, 0.02, -0.02, 0.19), (-0.3, -0.02, -0.02, 0.2),
                                             (0.1, 0.05, 0.12, 0.18), (-0.13, -0.05, 0.1, 0.17), (0.48, 0, -0.06, 0.11),
                                             (-0.48, 0, -0.06, 0.12))):
            parts_.append(K.blob("F1B_云块", r * s, cloud, sub=2, noise=0.08, seed=k * 9 + j,
                                 loc=(x + dx * s, y + dy * s, z + dz * s), link=False))
        o = K.join_meshes("F1B_软云朵", parts_)
        h.tg(o, R, "软云朵" if k == 0 else None, role="hanging")
        h.tg(kit.cylinder(0.004, 4.55 - z - 0.2 * s, (x, y, z + 0.2 * s), 0, h.M("黑框"), "F1B_云吊线", segments=4), R,
             role="hanging")
    for k, (x, y, z, c1, c2) in enumerate(((-22.6, 7.2, 3.75, "#E8705E", "#FFF1D0"), (-12.2, 2.3, 3.85, "#4E9AD6", "#FFF1D0"),
                                           (-8.6, 6.6, 3.7, "#F2B33D", "#D9698A"), (-19.0, 1.6, 3.95, "#69BE7B", "#FFF1D0"))):
        a_ = K.flat_mat("F1B_气球色%d" % k, c1, 0.55, emit=0.35)
        b_ = K.flat_mat("F1B_气球白%d" % k, c2, 0.55, emit=0.35)
        o = kit.lathe([(0.001, -0.27), (0.09, -0.24), (0.21, -0.11), (0.27, 0.06), (0.24, 0.2), (0.14, 0.28), (0.001, 0.31)],
                      32, (x, y, z), 0, a_, "F1B_热气球灯")
        o.data.materials.append(b_)
        for p in o.data.polygons:
            c = p.center
            p.material_index = int((math.atan2(c.y, c.x) + math.pi) / (math.pi / 6)) % 2
            p.use_smooth = True
        h.tg(o, R, "热气球灯" if k == 0 else None, role="hanging")
        for sx, sy in ((-0.06, -0.06), (0.06, -0.06), (-0.06, 0.06), (0.06, 0.06)):
            h.tg(K.tube("F1B_气球绳", [(x + sx * 1.3, y + sy * 1.3, z - 0.22), (x + sx, y + sy, z - 0.4)], [0.004, 0.004],
                        h.M("黑框"), sides=4, cap=False), R, role="hanging")
        bk = kit.beveled_box((0.15, 0.15, 0.11), (x, y, z - 0.5), 0, mat=h.M("橡木"), name="F1B_气球篮", anchor="bottom",
                             width=0.02)
        h.tg(bk, R, role="hanging")
        h.tg(kit.cylinder(0.004, 4.55 - z - 0.3, (x, y, z + 0.3), 0, h.M("黑框"), "F1B_气球吊线", segments=4), R, role="hanging")
    flags = [K.flat_mat("F1B_彩旗%d" % i, c, 0.8) for i, c in enumerate(("#E8705E", "#F6C04A", "#6FB7DA", "#86C47A", "#F3A5C0", "#B39CD9"))]
    by = {i: ([], []) for i in range(6)}
    k = 0
    for (p, q) in (((-20.3, 0.45, 4.42), (-13.2, 6.2, 4.42)), ((-13.2, 6.2, 4.42), (-7.2, 1.0, 4.42)),
                   ((-23.8, 11.8, 4.42), (-13.2, 6.2, 4.42)), ((-13.2, 6.2, 4.42), (-7.2, 11.8, 4.42))):
        pts = []
        n = 24
        for i in range(n + 1):
            t = i / n
            pts.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] - 0.34 * math.sin(math.pi * t)))
        h.tg(K.tube("F1B_彩旗绳", pts, [0.006] * len(pts), h.M("绳"), sides=4, cap=False), R, role="hanging")
        L = math.dist(p[:2], q[:2])
        d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        s = 0.25
        while s < L - 0.2:
            t = s / L
            x, y, z = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] - 0.34 * math.sin(math.pi * t)
            vs, fs = by[k % 6]
            b = len(vs)
            vs += [(x - d[0] * 0.11, y - d[1] * 0.11, z), (x + d[0] * 0.11, y + d[1] * 0.11, z), (x, y, z - 0.25)]
            fs.append((b, b + 1, b + 2))
            k += 1
            s += 0.3
    for i, (vs, fs) in by.items():
        h.tg(K.mesh("F1B_彩旗_%d" % i, vs, fs, flags[i]), R, role="hanging")


# ------------------------------------------------------------------ 有人住的样子
def lived_in(h):
    draw = K.img_mat("F1B_蜡笔画", drawing_paint(), rough=0.9)
    paper_uv = [[(0, 0.5), (0.5, 0.5), (0.5, 1), (0, 1)], [(0.5, 0.5), (1, 0.5), (1, 1), (0.5, 1)],
                [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5)], [(0.5, 0), (1, 0), (1, 0.5), (0.5, 0.5)]]

    def sheet(name, cx, cy, z, w, d, yaw, i):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        vs = [(cx + x * c - y * s, cy + x * s + y * c, z) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
        return K.mesh(name, vs, [(0, 1, 2, 3)], draw, uvs=[paper_uv[i]])

    tx, ty = -7.75, 9.25
    top = kit.cylinder(0.42, 0.04, (tx, ty, F + 0.44), 0, h.M("橡木"), "F1B_画画小桌", segments=36)
    kit.bevel(top, 0.01, 2)
    h.tg(top, R, "画画小桌", float_ok=True)
    for a in (0.6, 2.7, 4.8):
        h.tg(K.tube("F1B_画桌腿", [(tx + 0.3 * math.cos(a), ty + 0.3 * math.sin(a), F),
                                 (tx + 0.24 * math.cos(a), ty + 0.24 * math.sin(a), F + 0.45)], [0.022, 0.028], h.M("橡木"),
                    sides=8), R)
    sheet("F1B_画纸", tx - 0.08, ty + 0.03, F + 0.482, 0.3, 0.22, 14, 0)
    h.tg(bpy.data.objects["F1B_画纸"], R, "没画完的画", float_ok=True)
    for k in range(7):
        a = RNG.uniform(-0.5, 0.9)
        x, y = tx + 0.14 + 0.026 * k, ty - 0.12 + 0.012 * (k % 3)
        h.tg(K.tube("F1B_蜡笔", [(x, y, F + 0.488), (x + 0.1 * math.sin(a), y + 0.1 * math.cos(a), F + 0.488)], [0.008, 0.008],
                    K.flat_mat("F1B_蜡笔%d" % (k % 6), ("#E8433A", "#F59E2C", "#F5D53C", "#4CAF50", "#3D8FE0", "#9B59B6")[k % 6], 0.5),
                    sides=6), R, float_ok=True)
    for k, (dx, dy) in enumerate(((-0.6, 0.1), (0.1, -0.62))):
        s = kit.cylinder(0.15, 0.27, (tx + dx, ty + dy, F), 0, h.M(("垫_珊瑚", "垫_雾蓝")[k]), "F1B_画桌小凳", segments=24)
        kit.bevel(s, 0.035, 3)
        h.tg(s, R, "小圆凳")
    for i, (x, y, yaw) in enumerate(((-7.8, 8.55, 35), (-7.45, 6.75, -20))):
        sheet("F1B_掉地上的画_%d" % i, x, y, F + 0.028, 0.3, 0.22, yaw, i + 1)
        h.tg(bpy.data.objects["F1B_掉地上的画_%d" % i], R, float_ok=True)
    # 东墙挂一绳孩子的画
    xw = -7.1 - 0.035
    line = [(xw, 10.4 + 1.4 * i / 12, F + 2.25 - 0.06 * math.sin(math.pi * i / 12)) for i in range(13)]
    h.tg(K.tube("F1B_画绳", line, [0.005] * 13, h.M("绳"), sides=4, cap=False), R, role="wall_mounted")
    for k in range(3):
        t = (k + 0.5) / 3
        y = 10.4 + 1.4 * t
        z = F + 2.25 - 0.06 * math.sin(math.pi * t)
        vs = [(xw - 0.004, y + 0.19, z - 0.3), (xw - 0.004, y - 0.19, z - 0.3), (xw - 0.004, y - 0.19, z - 0.01), (xw - 0.004, y + 0.19, z - 0.01)]
        h.tg(K.mesh("F1B_墙上的画", vs, [(0, 1, 2, 3)], draw, uvs=[paper_uv[k]]), R, role="wall_mounted")
    # 翻开的绘本
    page = K.flat_mat("F1B_书页", "#FBF5E6", 0.9)
    cover = K.flat_mat("F1B_绘本封皮", "#D9605A", 0.6)
    for i, (x, y, yaw) in enumerate(((-11.4, 11.45, 20), (-17.55, 4.95, -35))):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        z = F + (0.028 if i == 0 else 0.028)

        def P(u, v, w):
            return (x + u * c - v * s, y + u * s + v * c, z + w)
        for sg in (-1, 1):
            vs = [P(0, -0.13, 0.012), P(sg * 0.09, -0.13, 0.034), P(sg * 0.19, -0.13, 0.014), P(sg * 0.19, 0.13, 0.014),
                  P(sg * 0.09, 0.13, 0.034), P(0, 0.13, 0.012)]
            fs = [(0, 1, 4, 5), (1, 2, 3, 4)] if sg > 0 else [(5, 4, 1, 0), (4, 3, 2, 1)]
            h.tg(K.mesh("F1B_翻开的绘本", vs, fs, page), R, "翻开的绘本", float_ok=True)
            pic = [P(sg * 0.03, -0.08, 0.04), P(sg * 0.16, -0.08, 0.03), P(sg * 0.16, 0.05, 0.03), P(sg * 0.03, 0.05, 0.04)]
            if sg < 0:
                pic = [pic[1], pic[0], pic[3], pic[2]]
            h.tg(K.mesh("F1B_绘本插图", pic, [(0, 1, 2, 3)], draw, uvs=[paper_uv[(i * 2 + (sg > 0)) % 4]]), R, float_ok=True)
            h.tg(K.mesh("F1B_绘本封皮", [P(0, -0.14, 0.0), P(sg * 0.2, -0.14, 0.002), P(sg * 0.2, 0.14, 0.002), P(0, 0.14, 0.0)],
                        [(0, 1, 2, 3) if sg > 0 else (3, 2, 1, 0)], cover), R, float_ok=True)
    # 小火车
    cx, cy, rr = -7.82, 7.6, 0.42
    wood = h.M("橡木")
    for off in (-0.04, 0.04):
        ring = [(cx + (rr + off) * math.cos(a), cy + (rr + off) * math.sin(a), F + 0.06) for a in np.linspace(0, 2 * math.pi, 49)]
        h.tg(K.tube("F1B_小火车轨", ring, [0.012] * len(ring), wood, sides=6, cap=False), R, float_ok=True)
    for k in range(4):
        a = 0.6 + k * 0.27
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        col = ("垫_珊瑚", "垫_雾蓝", "垫_芥末黄", "垫_鼠尾草绿")[k]
        o = kit.beveled_box((0.07, 0.12, 0.06), (x, y, F + 0.085), math.degrees(a), mat=h.M(col), name="F1B_小火车厢",
                            anchor="bottom", width=0.012)
        h.tg(o, R, "小火车" if k == 0 else None, float_ok=True)
        if k == 0:
            h.tg(kit.cylinder(0.018, 0.05, (x, y, F + 0.145), 0, h.M("黑框"), "F1B_小火车烟囱", segments=10), R, float_ok=True)
        for dd in (-0.04, 0.04):
            tx_, ty_ = -math.sin(a) * dd, math.cos(a) * dd
            h.tg(K.tube("F1B_小火车轮", [(x - 0.045 * math.cos(a) + tx_, y - 0.045 * math.sin(a) + ty_, F + 0.083),
                                       (x + 0.045 * math.cos(a) + tx_, y + 0.045 * math.sin(a) + ty_, F + 0.083)], [0.022, 0.022],
                        h.M("胡桃"), sides=8), R, float_ok=True)
    # 玩偶角（东北角，离玻璃隔墙 ≥0.6）
    for k, (x, y, r_, c) in enumerate(((-8.05, 10.75, 0.46, "垫_芥末黄"), (-8.7, 11.35, 0.36, "垫_雾蓝"))):
        o = kit.lathe([(0.001, 0), (r_ * 0.85, 0.01), (r_, r_ * 0.3), (r_ * 0.86, r_ * 0.62), (r_ * 0.5, r_ * 0.8), (0.001, r_ * 0.74)],
                      32, (x, y, F), 0, h.M(c), "F1B_豆袋沙发")
        h.tg(o, R, "豆袋沙发")
    for (aid, x, y, z, rot, sc) in (("plush_teddy_brown", -8.05, 10.75, F + 0.33, 215, 1.9),
                                    ("plush_elephant", -7.55, 10.0, F, 250, 1.1),
                                    ("plush_panda", -8.7, 11.35, F + 0.26, 190, 1.0),
                                    ("plush_rabbit", -9.4, 11.45, F, 170, 1.1),
                                    ("plush_whale", -14.3, 3.4, F + 0.34, 40, 0.9),
                                    ("plush_llama", -15.95, 1.2, F + 0.83, 30, 0.8)):
        o = h.place(aid, (x, y, z), rot, sc, R, "玩偶", float_ok=True)
        if o is not None and aid == "plush_panda":         # 身上一条面朝里，看得穿：料子两面都画
            for c in [o] + list(o.children_recursive):
                for mm_ in (c.data.materials if c.type == "MESH" else []):
                    if mm_:
                        mm_.use_backface_culling = False
                if c.type == "MESH":                             # v4c：外面的黑壳 lambert2 盖住白身子，整层删掉
                    import bmesh
                    names = [mm_.name if mm_ else "" for mm_ in c.data.materials]
                    bm = bmesh.new()
                    bm.from_mesh(c.data)
                    bmesh.ops.delete(bm, geom=[f for f in bm.faces if names[f.material_index].startswith("lambert2")], context="FACES")
                    bm.to_mesh(c.data)
                    bm.free()


def tile_mats():
    out = {}
    for k, (nm, base, seed) in {"垫_鼠尾草绿": ("地垫绿", "#A2BD94", 3), "垫_奶油": ("地垫米", "#E0D3B8", 4),
                                "垫_雾蓝": ("地垫蓝", "#98B4C8", 5), "垫_芥末黄": ("地垫黄", "#DDBE74", 6)}.items():
        c, n = speckle_tex(nm, base, seed)
        m = K.img_mat("F1B_" + nm, c, size_m=(1.0, 1.0), rough=0.85)
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        if not b.inputs["Normal"].is_linked:
            tx = nt.nodes.new("ShaderNodeTexImage")
            tx.image = bpy.data.images.load(n, check_existing=True)
            tx.image.colorspace_settings.name = "Non-Color"
            mp = next(x for x in nt.nodes if x.type == "MAPPING")
            nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
            nm_ = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tx.outputs["Color"], nm_.inputs["Color"])
            nt.links.new(nm_.outputs["Normal"], b.inputs["Normal"])
        out[k] = m
    return out


def rug_and_wall(h):
    rug = K.img_mat("F1B_游戏地垫图", rug_paint(), rough=0.9)
    cx, cy, w, d, z = -7.82, 7.6, 1.3, 1.5, F + 0.03
    o = K.mesh("F1B_游戏地垫", [(cx - w / 2, cy - d / 2, z), (cx + w / 2, cy - d / 2, z), (cx + w / 2, cy + d / 2, z),
                               (cx - w / 2, cy + d / 2, z)], [(0, 1, 2, 3)], rug, uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]])
    h.tg(o, R, "小岛游戏地垫", role="floor", float_ok=True)
    mt = K.img_mat("F1B_攀岩山画", mountain_paint(), rough=0.6)
    f = h.face_by_wall(R, "WF1_141")
    s0, s1 = 0.17, f["L"] - 0.17
    quad = ((s0, F + 0.14), (s1, F + 0.14), (s1, F + 2.85), (s0, F + 2.85))
    vs = []
    for (s, z_) in quad:
        p = h.pt(f, s, h.FT + 0.047)
        vs.append((p[0], p[1], z_))
    o = K.mesh("F1B_攀岩山画", vs, [(0, 1, 2, 3)], mt, uvs=[[(0, 0), (1, 0), (1, 1), (0, 1)]])
    n = o.data.polygons[0].normal
    if n.x * f["n"][0] + n.y * f["n"][1] < 0:
        o.data.flip_normals()
        uv = o.data.uv_layers.active
        for li, l in enumerate(o.data.loops):
            u = uv.data[li].uv
            uv.data[li].uv = (1 - u[0], u[1])
    h.tg(o, R, role="wall_mounted")


def build(h):
    footprints(h)
    castle(h)
    ball_pit(h)
    rings(h)
    trampoline(h)
    sky(h)
    lived_in(h)
    rug_and_wall(h)
    # 打闹区的光：从窗那边进来的暖日光 + 城堡前一盏
    return INFO

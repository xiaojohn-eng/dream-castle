# -*- coding: utf-8 -*-
"""F1B_extras.py —— 影音室、故事塔、玩具间、卫生间顺手补的生活小物（第 5 版 v4）。全是小件，不加碰撞、不加灯。"""
import math
import random

import numpy as np

import kit
import plan
import F1B_kit as K

F = 0.15
rng = random.Random(77)


def _stripe_mat():
    S = 256
    x = np.arange(S)[None, :] * np.ones((S, 1))
    img = np.where(((x // 32) % 2 == 0)[..., None], K.hx("#D23B33"), K.hx("#FBF4E6"))
    return K.img_mat("F1B_爆米花桶", K.save_img("爆米花桶", img.astype(np.float32), "JPEG", 90), size_m=(0.2, 0.2), rough=0.6)


def build(h):
    cols = [K.flat_mat("F1B_积木_%d" % i, c, 0.55) for i, c in enumerate(("#E86A5E", "#F2C14E", "#5AA7D8", "#7CC47A"))]
    # ---- 影音室：爆米花、杯子、靠垫旁的玩偶
    R = "F1_MEDIA"
    stripe = _stripe_mat()
    corn = K.flat_mat("F1B_爆米花", "#FCEBB5", 0.8)
    xc = -17.65
    for k, sx in enumerate((-2.5, 2.5)):
        x, y, z = xc + 0.2 + sx, 21.75, F + 0.5
        b = kit.cylinder(0.075, 0.16, (x - 0.05, y, z), 0, stripe, "F1B_爆米花桶", segments=20, r_top=0.095)
        kit.uv_world_box(b)
        h.tg(b, R, float_ok=True)
        for q in range(34):
            a, r = rng.random() * 6.28, rng.random() ** 0.5 * 0.08
            p = K.blob("F1B_爆米花粒", 0.018, corn, sub=1, noise=0.4, seed=q, loc=(x - 0.05 + r * math.cos(a), y + r * math.sin(a),
                                                                                   z + 0.16 + rng.random() * 0.035 * (1 - r / 0.09)))
            h.tg(p, R, float_ok=True)
        cup = kit.cylinder(0.035, 0.09, (x + 0.11, y - 0.06, z), 0, cols[k], "F1B_儿童水杯", segments=14, r_top=0.045)
        h.tg(cup, R, float_ok=True)
    h.place("plush_rabbit", (xc + 1.3, 21.62, F + 0.42), 200, 1.0, R)
    h.place("plush_elephant", (xc - 2.6, 23.4, F + 0.45), 160, 0.9, R)
    # ---- 故事塔：地毯上摞着和翻开的书、书架顶一圈小串灯
    R = "F1_TNW"
    tc = plan.tower("T_NW")["center"]
    cx, cy = tc[0] + 0.3, tc[1] - 0.3
    cover = [K.flat_mat("F1B_绘本_%d" % i, c, 0.5) for i, c in enumerate(("#C8503F", "#3E7FB0", "#E3A93B", "#4E8C5A"))]
    page = K.flat_mat("F1B_书页", "#F6F0DF", 0.85)
    for (dx, dy, n) in ((-0.55, -0.7, 5), (0.75, -0.35, 3)):
        z = F + 0.012
        for q in range(n):
            w, d, t = rng.uniform(0.18, 0.26), rng.uniform(0.14, 0.2), rng.uniform(0.02, 0.035)
            yaw = rng.uniform(-25, 25)
            h.tg(kit.box((w, d, t), (cx + dx, cy + dy, z), yaw, cover[(q + n) % 4], "F1B_地上绘本", anchor="bottom"), R,
                 float_ok=True)
            h.tg(kit.box((w - 0.012, d + 0.001, t * 0.6), (cx + dx + 0.006, cy + dy, z + t * 0.2), yaw, page, "F1B_地上书页",
                         anchor="bottom"), R, float_ok=True)
            z += t + 0.001
    pts = [(tc[0] + 2.05 * math.cos(a), tc[1] + 2.05 * math.sin(a), F + 2.42 - 0.07 * abs(math.sin(a * 6)))
           for a in np.linspace(0, 2 * math.pi, 61)]
    h.tg(h.rods("F1B_串灯线", list(zip(pts[:-1], pts[1:])), 0.004, "黑框", sides=3), R, float_ok=True, role="hanging")
    bulb = K.flat_mat("F1B_串灯泡", "#FFD58A", 0.4, emit=5.0)
    me = K.proto(K.blob("F1B_串灯泡样", 0.018, bulb, sub=1, noise=0.0))
    for i in range(0, 60, 2):
        p = pts[i]
        h.tg(K.inst(me, "F1B_串灯泡", (p[0], p[1], p[2] - 0.02)), R, float_ok=True)
    # ---- 玩具间：柜前散落的积木
    R = "F1_TOYS"
    for q in range(22):
        s = rng.uniform(0.045, 0.075)
        x, y = -11.9 + rng.gauss(0, 0.28), 13.7 + rng.gauss(0, 0.45)
        o = kit.box((s, s, s), (x, y, F + 0.012), rng.uniform(0, 90), cols[q % 4], "F1B_散落积木", anchor="bottom")
        h.tg(o, R, float_ok=True)
    # ---- 卫生间：东墙砖上的小鱼和泡泡贴、身高尺
    R = "F1_WC3"
    ex = -7.1 - h.FT - 0.012
    for q, (y, z, s) in enumerate(((16.55, 0.82, 0.13), (17.35, 0.98, 0.1), (18.3, 0.72, 0.15))):
        m = cols[q % 3]
        vs = [(ex, y + s * math.cos(a), F + z + s * 0.55 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 15)[:-1]]
        o = K.mesh("F1B_小鱼墙贴", vs, [tuple(range(14))[::-1]], m)
        h.tg(o, R, role="wall_mounted")
        t = K.mesh("F1B_小鱼尾贴", [(ex, y + s * 0.9, F + z), (ex, y + s * 1.6, F + z + s * 0.5), (ex, y + s * 1.6, F + z - s * 0.5)],
                   [(0, 1, 2)], m)
        h.tg(t, R, role="wall_mounted")
        for b in range(4):
            r = rng.uniform(0.018, 0.034)
            by, bz = y - s - rng.uniform(0.02, 0.14), F + z + 0.06 + b * 0.07
            vs = [(ex, by + r * math.cos(a), bz + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)[:-1]]
            h.tg(K.mesh("F1B_泡泡贴", vs, [tuple(range(10))[::-1]], K.flat_mat("F1B_泡泡", "#BFE6F5", 0.2)), R,
                 role="wall_mounted")

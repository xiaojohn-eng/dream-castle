# -*- coding: utf-8 -*-
"""淡边.py <间_d/出> <间_m/出> —— 新旧两间隔着敞口相接：把新的一边，在离敞口 1.5 米内慢慢过渡到旧的那么亮。
读 烘焙/全屋/淡.json：{"间": [{"中": [x, y], "法": [朝新的一边], "宽": 米, "地": 米, "day": 敞口处乘几, "lamp": 乘几}]}。
配压.py 在配光后叫它；直接改 *.配.png 和 配光.json。旧的一边烘好以后，把那条从 淡.json 去掉，重跑 配压.py 就还原。"""
import json, os, sys
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__))
远 = 1.5
g = {"__file__": H + "/配光.py", "__name__": "借"}
s = open(H + "/配光.py", encoding="utf-8").read().rstrip(); assert s.endswith("main()")
exec(compile(s[:-6], "配光.py", "exec"), g)          # 只借它读包的那段，不跑


def raster(im, uv, q):
    """一块三角面：每个点的倍数按位置算，写进图（边上多涂一点）。q(位置数组) → 倍数。"""
    h = im.shape[0]
    for t, P in zip(uv[0] * h - 0.5, uv[1]):
        lo, hi = np.floor(t.min(0) - 1).astype(int).clip(0, h - 1), np.ceil(t.max(0) + 1).astype(int).clip(0, h - 1)
        a, b, c = t
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9:
            continue
        X, Z = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        u = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Z - a[1])) / d; w = ((b[0] - a[0]) * (Z - a[1]) - (X - a[0]) * (b[1] - a[1])) / d
        k = 1.5 * np.sqrt(((t - np.roll(t, 1, 0)) ** 2).sum(1)).max() / abs(d)
        ok = (u >= -k) & (w >= -k) & (u + w <= 1 + k)
        if ok.any():
            u, w = u[ok][:, None], w[ok][:, None]
            im[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][ok] = q(P[0] + (P[1] - P[0]) * u + (P[2] - P[0]) * w)


def 近(L, p):
    """平面上离敞口那条线多远；不在新的一边、不在这一层的给很远。"""
    m, n = np.array(L["中"]), np.array(L["法"], float); t = np.array([-n[1], n[0]])
    v = np.stack([p[..., 0], -p[..., 2]], -1) - m
    f, l = v @ n, np.maximum(np.abs(v @ t) - L["宽"] / 2, 0)
    return np.where((f > -0.3) & (np.abs(p[..., 1] - L["地"] - 2) < 4), np.hypot(f.clip(0), l), 99.0)


for d, tier in zip(sys.argv[1:3], "dm"):
    rec = json.load(open(d + "/配光.json", encoding="utf-8")); r = rec["room"]; Ls = json.load(open(H + "/../全屋/淡.json", encoding="utf-8")).get(r, [])
    F = [x for tag in ("shell", "furn") for x in g["faces"]("%s/%s_%s.lm.%s.glb" % (d, tag, r, tier))] if Ls else []
    n改 = 0
    for no, p in enumerate(rec["parts"] if Ls else []):
        for k, l in p["layers"].items():
            f = os.path.join(d, os.path.basename(l["png"])); a = (np.asarray(Image.open(f).convert("RGB")).astype(np.float32) / 255) ** 2.2 * l["full"]
            M = np.ones(a.shape[:2], np.float32)

            def q(pos):
                v = np.ones(pos.shape[:-1])
                for L in Ls:
                    x = np.clip(近(L, pos) / 远, 0, 1); x = x * x * (3 - 2 * x)
                    v = v * (L[k] + (1 - L[k]) * x)
                return v
            for lm, _, _, T, uv in F:
                if lm != no:
                    continue
                # 大三角面的角可能都在远处、身子却盖着敞口：按外框离敞口多近来挑
                lo, hi = T.min(1), T.max(1); hit = np.zeros(len(T), bool)
                for L in Ls:
                    c = np.array([L["中"][0], L["地"] + 2, -L["中"][1]]); e = np.array([1, 0, 1]) * (远 + L["宽"] / 2) + np.array([0, 4, 0])
                    hit |= ((lo <= c + e) & (hi >= c - e)).all(1)
                if hit.any():
                    raster(M, (uv[hit], T[hit]), q)
            n改 += int((abs(M - 1) > 0.01).sum())
            a = a * M[..., None]; full = l["full"] * max(1.0, float(M.max()))
            Image.fromarray((np.clip(a / full, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(f)
            l["full"] = round(full, 5)
    json.dump(rec, open(d + "/配光.json.new", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(d + "/配光.json.new", d + "/配光.json")
    print("淡边", r, tier, "%d 处敞口，改了 %d 点" % (len(Ls), n改))

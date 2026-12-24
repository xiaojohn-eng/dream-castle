# -*- coding: utf-8 -*-
"""配光.py <间_d/出> <间_m/出> [灯倍数修正 日光倍数修正] —— 照「室内光.py」的数，给一间的日光层、灯光层配好亮度和颜色，写 *.配.png 和 配光.json。

数只有一处：出图/脚本/室内光.py 里的「数」（只读字面，不运行它）。算法同它的「定」：
  日光倍数 K = 灯均 × 灯 × (1−灯占比) / 灯占比 / 日均，夹在上下限里；平均都按第 92 百分位封顶，太阳斑不作数。
  它一张图定一次曝光；网页没有这一步，所以把曝光并进图里：每间白天配到一样亮。A 是在客厅真网页里量着定的。
白平衡也并进图里：灯光层配到夜晚的「红减蓝」，日光层配到「白天日光加灯光」合起来的「红减蓝」。
没窗、窗小的房间：K 到了上限还不够，缺的用灯光层补进日光层（颜色按白天的配），网页不用另外处理。"""
import ast
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../出图/脚本/室内光.py")      # Mac 和算图的电脑都能跑
A = 0.37                                    # 灯光层配到的平均值；一处改，全屋一起亮暗
Y = np.array([0.2126, 0.7152, 0.0722])
肩 = {"day": (1.8, 4.0), "lamp": (1.4, 2.8)}   # 墙顶和家具同一套：吊顶花盘算在家具里，两套不一样会一深一浅
# 亮过「大面平常亮度」（墙、地、顶这张图亮着的点取第 65 百分位）的几倍开始收、最亮到几倍。拿整间平均当尺，平均被藏着的暗面拉低，整片地都压平了，太阳斑和影子全没。太阳斑本来比屋里亮几十倍，照实贴上去地板白成一片；收住了木纹、石纹还在，斑还是斑
白 = 175.0                                   # 白墙在屏幕上大约多亮；红减蓝照它折成颜色比


def numbers():
    for n in ast.parse(open(SRC, encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "数":
            return ast.literal_eval(n.value)


def tint_of(diff):
    """屏幕上白东西红减蓝要到 diff，对应光的颜色（亮度归一）。屏幕曲线会把颜色压淡，所以多给 1.25 倍。"""
    d = diff * 1.25 / 2
    c = np.array([白 + d, 白, 白 - d]) / 白
    c = c ** 2.2
    return c / (c @ Y)


def load(d):
    rec = json.load(open(os.path.join(d, "记录.json"), encoding="utf-8"))
    for p in rec["parts"]:
        for l in p["layers"].values():
            l["file"] = os.path.join(d, os.path.basename(l["png"]))
    return rec


def lin(l):
    return (np.asarray(Image.open(l["file"]).convert("RGB")).astype(np.float32) / 255.0) ** 2.2 * l["full"]


def mean_of(a):
    y = a @ Y.astype(np.float32)
    ok = y > 1e-3 * max(float(y.mean()), 1e-7)
    if ok.sum() < 50:
        return 0.0, np.ones(3)
    cap = np.percentile(y[ok], 92)
    ok2 = ok & (y <= cap)
    c = a[ok2].mean(0)
    return float(np.minimum(y[ok], cap).mean()), c / max(float(c @ Y), 1e-9)


偏色留 = {"day": 0.35, "lamp": 0.15}                                 # 木地板、绿墙会把白吊顶映黄映绿；照片里也有，但留三成多点就够，吊顶才是暖白
托底 = 0.2                                   # 缝里、贴着的边全黑，远看成一段段黑虚线；最暗处托到平均的两成，亮处不动


门底 = {"day": (0.0, 0.7), "lamp": (0.6, 0.6)}      # 门扇最暗托到「大面平常亮度」的几倍：朝本屋的面、朝隔壁的面
# 门归一间，朝隔壁那面照不到隔壁的灯（烘的时候隔壁只有墙没有灯），夜里从隔壁看是一块黑灰
单件 = {"F2_PIANO": ("白漆钢琴", (0.7, 0.95), {"day": 0.43, "lamp": 1.7})}      # 间: (材质, 面朝上几分, 每层乘几)：斜开的琴盖正对天窗，白天挤在屏幕最亮处没层次，压一半；夜里灯照不到，提一点


def faces(path):
    """一个包里每块三角面：(第几张光影图, 材质, 是不是门, 三个点, 三个光影坐标)。"""
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j, bn = json.loads(b[20:20 + n]), memoryview(b)[28 + n:]
    ty = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}

    def acc(i):
        a = j["accessors"][i]
        v, c = j["bufferViews"][a["bufferView"]], {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        z = np.dtype(ty[a["componentType"]]).itemsize * c
        st = v.get("byteStride", z)
        raw = np.frombuffer(bn, "u1", st * (a["count"] - 1) + z, v.get("byteOffset", 0) + a.get("byteOffset", 0))
        return np.lib.stride_tricks.as_strided(raw, (a["count"], z), (st, 1)).copy().view(ty[a["componentType"]]).reshape(-1, c)

    def mat(nd):
        if "matrix" in nd:
            return np.array(nd["matrix"], float).reshape(4, 4).T
        m = np.eye(4)
        x, y, z, w = nd.get("rotation", (0, 0, 0, 1))
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                              [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(nd.get("scale", (1, 1, 1)))
        m[:3, 3] = nd.get("translation", (0, 0, 0))
        return m
    out, todo = [], [(i, np.eye(4), None, False) for i in j["scenes"][j.get("scene", 0)]["nodes"]]
    while todo:
        i, up, lm, door = todo.pop()
        nd = j["nodes"][i]
        e, m = nd.get("extras") or {}, up @ mat(nd)
        lm, door = e.get("x_lm", lm), door or e.get("role") == "door"
        todo += [(c, m, lm, door) for c in nd.get("children", ())]
        for p in j["meshes"][nd["mesh"]]["primitives"] if "mesh" in nd and lm is not None else ():
            if "TEXCOORD_1" in p["attributes"]:
                q, ix = acc(p["attributes"]["POSITION"]), acc(p["indices"]).ravel().reshape(-1, 3)
                out.append((lm, j["materials"][p["material"]]["name"] if "material" in p else "", door, (q @ m[:3, :3].T + m[:3, 3])[ix], acc(p["attributes"]["TEXCOORD_1"])[ix]))
    return out


def inside(x, y, P):
    c = np.zeros(x.shape, bool)
    for (a, b), (e, f) in zip(P, P[-1:] + P[:-1]):
        if b != f:
            c ^= ((b > y) != (f > y)) & (x < (e - a) * (y - b) / (f - b) + a)
    return c


def paint(im, uv, v):
    """把几块三角面涂到图上（往外多涂一点，盖住接边）。"""
    h = im.shape[0]
    for t in uv * h - 0.5:
        lo, hi = np.floor(t.min(0) - 1).astype(int).clip(0, h - 1), np.ceil(t.max(0) + 1).astype(int).clip(0, h - 1)
        (ax, ay), (bx, by), (cx, cy) = t
        d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(d) < 1e-9:
            continue
        X, Y_ = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        u, w = ((X - ax) * (cy - ay) - (cx - ax) * (Y_ - ay)) / d, ((bx - ax) * (Y_ - ay) - (X - ax) * (by - ay)) / d
        k = 1.5 * np.sqrt(((t - np.roll(t, 1, 0)) ** 2).sum(1)).max() / abs(d)      # 一个半点那么宽
        im[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1][(u >= -k) & (w >= -k) & (u + w <= 1 + k)] = v


def special(d, room, tier, res):
    """门扇、单件在每张光影图上占哪些点。res[第几张][层] = 边长。回 (托底倍数图, 乘数图)，没有就不给。"""
    polys = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../in/_多边形.json"), encoding="utf-8"))
    near = {r: P for r, P in polys.items() if r[:2] == room[:2] and r != room and "DECK" not in r}
    low, mul = {}, {}
    for tag in ("shell", "furn"):
        f = os.path.join(d, "%s_%s.lm.%s.glb" % (tag, room, tier))
        for lm, name, door, T, uv in faces(f) if os.path.exists(f) else ():      # 外门皮只有一个包
            one = 单件.get(room)
            one = one if one and one[0] in name else None
            if not (door or one) or lm >= len(res):
                continue
            N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
            c = T.mean(1) + N * 0.4
            away = np.zeros(len(T), bool)
            for P in near.values() if door else ():
                away |= inside(c[:, 0], -c[:, 2], P)
            for k in res[lm]:
                n = max(res[lm].values())                     # 没窗的房间日光图只有 8 点占位，照大的那张涂
                if door:
                    im = low.setdefault((lm, k), np.zeros((n, n), np.float32))
                    for sel, v in ((~away, 门底[k][0]), (away, 门底[k][1])):
                        paint(im, uv[sel], v)
                if one:
                    paint(mul.setdefault((lm, k), np.ones((n, n), np.float32)), uv[(N[:, 1] > one[1][0]) & (N[:, 1] < one[1][1])], one[2][k])
    return low, mul


def calm(a, ref, tint, keep, low=None):
    """颜色往这一层该有的光色收，再托一点底。亮度先不变。low：有的地方（门扇）要托得高一些。"""
    y = np.maximum(a @ Y.astype(np.float32), 1e-7)[..., None]
    a = a * keep + y * tint.astype(np.float32) * (1 - keep)
    b = 托底 * ref if low is None else np.maximum(low, 托底 * ref)[..., None]
    return a * (1 + b * np.exp(-y / b) / y)


def shoulder(a, ref, k):
    """亮处收肩：ref×k0 以下一点不动，往上慢慢收到 ref×k1，三个颜色一起乘，不偏色。"""
    lo, hi = k[0] * ref, k[1] * ref
    y = a @ Y.astype(np.float32)
    s = np.where(y > lo, (lo + (hi - lo) * (1 - np.exp(-(np.maximum(y, lo) - lo) / (hi - lo)))) / np.maximum(y, 1e-9), 1.0)
    return a * s[..., None].astype(np.float32)


def main():
    lead = [x[3:] for x in sys.argv if x.startswith("同组=")]      # 同组=<目录>,<目录>：上下通着的几间照同一个曝光（中庭：一楼、二楼回廊），接缝处才不会一深一浅
    sys.argv = [x for x in sys.argv if not x.startswith("同组=")]
    dirs, fix = sys.argv[1:3], [float(x) for x in sys.argv[3:5]] or [1.0, 1.0]
    q = numbers()
    day, dusk, night = q["白天"], q["傍晚"], q["夜晚"]
    recs = [load(d) for d in dirs]
    big = recs[0]["parts"][0]["layers"]
    if lead:
        bs = [load(d)["parts"][0]["layers"] for d in lead[0].split(",")]
        D, cd = mean_of(np.concatenate([lin(b["day"]).reshape(-1, 3) for b in bs]))
        L, cl = mean_of(np.concatenate([lin(b["lamp"]).reshape(-1, 3) for b in bs if "lamp" in b]))
    else:
        D, cd = mean_of(lin(big["day"]))
        L, cl = mean_of(lin(big["lamp"])) if "lamp" in big else (0.0, np.ones(3))
    share = day["灯占比"]
    want = day["灯"] * (1 - share) / share                       # 日光要到灯光层的几倍
    K = float(np.clip(want * L / max(D, 1e-9), *day["日光"])) if D > 1e-5 else 0.0
    kl = A / max(L, 1e-6)
    kd = K * kl
    short = max(0.0, want * A - kd * D)                          # 白天还缺多少
    if short < 0.05 * want * A or L <= 0:
        short = 0.0
    tl = tint_of(night["红减蓝"])
    goal = tint_of(day["红减蓝"])
    lamp_part = day["灯"] * A
    td = (goal * (want * A + lamp_part) - tl * lamp_part) / (want * A)
    gl, gd = tl / cl * kl * fix[0], td / cd * kd * fix[1]        # 每个颜色各乘多少
    gs = td / cl * (short / max(L, 1e-6)) * fix[1]
    # 傍晚：两层各占一半，合起来和白天一样多再按约定的亮度走；夜晚只有灯
    ku = dusk["灯"] * (1 - dusk["灯占比"]) / dusk["灯占比"] / want
    usual = {}                                                    # 大面平常亮度：每层一个数，两档、两张图共用
    for k, g in (("day", gd), ("lamp", gl)):
        ys = [((lin(b[k]) * g.astype(np.float32)) @ Y.astype(np.float32)).ravel() for b in (bs if lead else [big]) if k in b]
        y = np.concatenate(ys) if ys else np.zeros(1)
        y = y[y > 0.02 * max(float(y.max()), 1e-7)]
        usual[k] = max(float(np.percentile(y, 65)), 1e-3) if y.size > 50 else (want * A if k == "day" else A)
    if short:                                                     # 没窗的房间，日光层是拿灯光层补的
        usual["day"] = max(usual["day"], want * A)
    out = {"大面平常亮度": {k: round(v, 3) for k, v in usual.items()}, "间": recs[0]["room"], "日均": round(D, 5), "灯均": round(L, 5), "日光倍数": round(K, 2), "灯光层乘": round(kl, 3), "日光层乘": round(kd, 3),
           "灯补进白天": round(short / (want * A), 2), "傍晚日光比": round(ku, 3), "日光颜色": [round(float(x), 3) for x in cd], "灯光颜色": [round(float(x), 3) for x in cl]}
    for d, rec, tier in zip(dirs, recs, "dm"):
        low, mul = special(d, rec["room"], tier, [{k: l["res"] for k, l in p["layers"].items()} for p in rec["parts"]])
        for no, p in enumerate(rec["parts"]):
            ls, K2 = p["layers"], 肩
            for k, l in ls.items():
                a = lin(l) * (gd if k == "day" else gl).astype(np.float32)
                if k == "day" and short and "lamp" in ls:
                    b = lin(ls["lamp"]) * gs.astype(np.float32)
                    n = b.shape[0] // a.shape[0]
                    if n >= 1:                                   # 日光层只是 8 点占位：直接用灯光层那么大
                        a = np.asarray(Image.fromarray(np.zeros((1, 1), np.uint8)).resize(b.shape[1::-1]))[..., None] * 0.0 + b
                    else:
                        r = a.shape[0] // b.shape[0]
                        a = a + np.stack([np.asarray(Image.fromarray(b[..., i]).resize((b.shape[1] * r, b.shape[0] * r), Image.BILINEAR)) for i in range(3)], -1)
                fit = lambda g: np.asarray(Image.fromarray(g).resize(a.shape[1::-1], Image.NEAREST))
                if (no, k) in mul:
                    a = a * fit(mul[no, k])[..., None]
                if a.max() > 1e-5:
                    a = calm(a, want * A if k == "day" else A, td if k == "day" else tl, 偏色留[k], fit(low[no, k]) * usual[k] if (no, k) in low else None)
                a = shoulder(a, usual[k], K2[k])
                m = a.max(-1)
                seen = m[m > 1e-3 * max(float(m.mean()), 1e-7)]
                full = float(max(1e-3, min(np.percentile(seen, 99.8), usual[k] * K2[k][1] * 1.1))) if seen.size else 1e-3      # 别拿中位数定：藏着的暗面占一多半，满格会低到把整片地削平
                a = a * np.minimum(1.0, full / np.maximum(m, 1e-7))[..., None]
                f = l["file"][:-4] + ".配.png"
                Image.fromarray((np.clip(a / full, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(f)
                l.update(png=f, full=round(full, 5), res=a.shape[0])
                l.pop("file")
        json.dump(rec, open(os.path.join(d, "配光.json.new"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(os.path.join(d, "配光.json.new"), os.path.join(d, "配光.json"))
    print(json.dumps(out, ensure_ascii=False))


main()

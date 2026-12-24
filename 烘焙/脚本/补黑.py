# -*- coding: utf-8 -*-
"""补黑.py <间_档/出> … —— 光影图里偶尔有几片面整块没烘上（两层都纯黑），旁边同一平面却是亮的（城堡大门右边一块拱石）。
找出来，用紧挨着的亮面补。判法：两层都黑、和亮的邻面同一平面共一条边、而且一过那条边就从黑变亮；连成一片的、面前没东西挡着的大于 100 平方厘米才算数。
原图留一份 *.烘.png，每次都从它开始，重跑不会越补越多。结果写 补黑.json。"""
import json, os, shutil, sys
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__))
# 只补点名的这几块（前逐条看过清单）；别的黑面多半是家具底、柜子背、两层墙中间，本来就该暗，自动补会补过头
准 = {("F1_FOYER", "F1C_拱券_F1_FOYER_OF1_006")}      # 只补这一块
g = {"__file__": H + "/配光.py", "__name__": "借"}
s = open(H + "/配光.py", encoding="utf-8").read().rstrip(); assert s.endswith("main()")
s = s[:-6]; k_ = 'out.append((lm, j["materials"]'; assert s.count(k_) == 1
exec(compile(s.replace(k_, 'out.append((nd.get("name") or "", lm, j["materials"]'), "配光.py", "exec"), g)      # 借读包那段，多带一个件名


def one(d):
    rec = json.load(open(d + "/记录.json", encoding="utf-8")); r = rec["room"]; tier = os.path.basename(os.path.dirname(d.rstrip("/")))[-1]
    图 = {}
    for no, p in enumerate(rec["parts"]):
        for k, l in p["layers"].items():
            f = os.path.join(d, os.path.basename(l["png"])); 原 = f[:-4] + ".烘.png"
            if not os.path.exists(原):
                shutil.copyfile(f, 原)
            图[no, k] = [f, np.asarray(Image.open(原).convert("RGB")).copy(), False]
    报 = []
    F = [x for tag in ("shell", "furn") for x in g["faces"]("%s/%s_%s.lm.%s.glb" % (d, tag, r, tier))]
    全 = np.concatenate([x[4] for x in F]); O_, E1, E2 = 全[:, 0], 全[:, 1] - 全[:, 0], 全[:, 2] - 全[:, 0]

    def 露(p, n):
        """面前 25 厘米里没别的面挡着：藏在护墙板、柜子后面的墙本来就黑，不用管。"""
        o = p + n * .002; h = np.cross(n, E2); det = (E1 * h).sum(1); iv = 1 / np.where(np.abs(det) > 1e-12, det, 1e12); s = o - O_
        u = (s * h).sum(1) * iv; q = np.cross(s, E1); w = (q * n).sum(1) * iv; t = (E2 * q).sum(1) * iv
        return not ((u >= 0) & (w >= 0) & (u + w <= 1) & (np.abs(det) > 1e-12) & (t > 1e-4) & (t < .25)).any()
    for no in range(len(rec["parts"])):
        ls = [k for k in rec["parts"][no]["layers"] if max(图[no, k][1].shape) > 16]
        for 件, lm, 料, _, T, uv in F:
            if lm != no or not ls or (r, 件) not in 准:
                continue
            e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; N = np.cross(e1, e2); A = np.linalg.norm(N, axis=1) / 2; N = N / np.maximum(2 * A, 1e-12)[:, None]
            def 亮(P):                                    # 几处取样里最亮的一层，P [n, 2]
                v = np.zeros(len(P))
                for k in ls:
                    a = 图[no, k][1]; h = a.shape[0]
                    q = (P * h).astype(int).clip(0, h - 1); v = np.maximum(v, a[q[:, 1], q[:, 0]].max(-1))
                return v
            c = uv.mean(1); h0 = max(图[no, k][1].shape[0] for k in ls)
            ua = np.abs((uv[:, 1, 0] - uv[:, 0, 0]) * (uv[:, 2, 1] - uv[:, 0, 1]) - (uv[:, 2, 0] - uv[:, 0, 0]) * (uv[:, 1, 1] - uv[:, 0, 1])) / 2 * h0 * h0
            v = np.maximum.reduce([亮(c)] + [亮(c * .7 + uv[:, i] * .3) for i in range(3)])
            黑 = (v < 30) & (ua > 2)                        # 看不见的面都收在同一格，图上没有面积，不算
            if not (黑 & (v < 4)).any():
                continue
            K = np.round(T * 2000).astype(np.int64); 边 = {}
            for i in range(len(T)):
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    边.setdefault(frozenset((tuple(K[i, a]), tuple(K[i, b]))), []).append((i, a, b))
            邻, 种 = {}, {}
            for L in 边.values():
                for i, a, b in L:
                    for j, a2, b2 in L:
                        if i == j or not 黑[i]:
                            continue
                        if 黑[j]:                    # 同一块石头的侧面也一起补
                            邻.setdefault(i, []).append(j)
                        elif ua[j] > 2 and N[i] @ N[j] > .97:
                            in_ = lambda t, x, y, f: (uv[t, x] + uv[t, y]) / 2 * (1 - f) + c[t] * f      # 过了边往里一点
                            if max(亮(in_(j, a2, b2, .3)[None])[0], 亮(c[j][None])[0]) > max(60, 5 * v[i]):
                                种.setdefault(i, []).append(j)
            过 = set()
            for i0 in list(种):
                if i0 in 过:
                    continue
                片, 待 = [], [i0]; 过.add(i0)
                while 待:
                    i = 待.pop(); 片.append(i)
                    for j in 邻.get(i, ()):
                        if j not in 过:
                            过.add(j); 待.append(j)
                cm2 = A[片].sum() * 1e4
                if not 100 <= cm2 <= 2000 or A[[i for i in 片 if v[i] < 4]].sum() * 2e4 < cm2 or sum(A[i] for i in sorted(片, key=lambda i: -A[i])[:30] if 露(T[i].mean(0), N[i])) * 1e4 < 100:
                    continue
                源 = sorted({j for i in 片 for j in 种.get(i, ())})
                报.append({"件": 件, "料": 料, "平方厘米": round(float(cm2)), "心": [round(float(x), 2) for x in (np.average(T[片].mean(1), axis=0, weights=A[片]) * [1, 1, -1])[[0, 2, 1]]]})
                for k in ls:
                    x = 图[no, k]; a = x[1]; h = a.shape[0]
                    q = (np.concatenate([c[源]] + [c[源] * .6 + uv[源][:, n] * .4 for n in range(3)]) * h).astype(int).clip(0, h - 1)
                    m = ((a[q[:, 1], q[:, 0]].astype(float) / 255) ** 2.2).mean(0) ** (1 / 2.2) * 255
                    w = np.zeros((h, h), np.float32); g["paint"](w, uv[片], 1.0)
                    补 = (w > 0) & (a.max(-1) < .85 * m.max())
                    for _ in range(2):                              # 边外再填两圈，免得贴图取样吃进黑
                        w = np.maximum.reduce([w] + [np.roll(w, d_, x_) for d_ in (1, -1) for x_ in (0, 1)])
                    a[补 | ((w > 0) & (a.max(-1) < 30))] = np.round(m).astype(np.uint8); x[2] = True
    for f, a, 改 in 图.values():
        b = Image.fromarray(a); 旧 = np.asarray(Image.open(f).convert("RGB"))
        if not np.array_equal(旧, a):
            b.save(f)
    json.dump(报, open(d + "/补黑.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("补黑", r, tier, "%d 处" % len(报), 报[:12], flush=True)


for d in sys.argv[1:]:
    one(d.rstrip("/"))

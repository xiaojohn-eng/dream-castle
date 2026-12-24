# -*- coding: utf-8 -*-
"""老爷车的圆大灯、小灯、前杠圆头、尾灯、后视镜、胎侧白圈。只用标准库，用 glb 局部坐标（x 车左、y 上、z 车头）。
qa/modules/SITE_B/工具/改老爷车.py（直接改 glb）和 SITE_B_开车.py（重建）都用它。"""
import math

M = "SITE_B_老爷车"
CHROME, SILVER, LENS, RED, PAINT, GLASS = M + "镀铬", M + "亮银", M + "灯罩", M + "尾灯", M + "漆", "SITE_B_车玻璃_老爷车"


def face_out(P, N, tris):
    """绕向按法线摆正。"""
    out = []
    for a, b, c in tris:
        u = [P[b][k] - P[a][k] for k in range(3)]
        v = [P[c][k] - P[a][k] for k in range(3)]
        g = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        out.append((a, b, c) if sum(g[k] * (N[a][k] + N[b][k] + N[c][k]) for k in range(3)) >= 0 else (a, c, b))
    return out


def revolve(cx, cy, d, prof, seg):
    """绕前后轴转一圈。prof = [(半径, 沿轴距离)] 从外到里，末项半径 0 就收尖；d=1 朝车头，-1 朝车尾。"""
    segn = []
    for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
        nr, nh = h1 - h0, r0 - r1
        L = math.hypot(nr, nh)
        segn.append((nr / L, nh / L))
    P, N, rows = [], [], []
    for i, (r, h) in enumerate(prof):
        near = segn[max(0, i - 1):i + 1]
        nr, nh = sum(x for x, _ in near), sum(y for _, y in near)
        L = math.hypot(nr, nh)
        nr, nh = (nr / L, nh / L) if r > 0 else (0.0, 1.0)
        row = []
        for k in range(seg if r > 0 else 1):
            t = 2 * math.pi * k / seg
            row.append(len(P))
            P.append((cx + r * math.cos(t), cy + r * math.sin(t), d * h))
            N.append((nr * math.cos(t), nr * math.sin(t), d * nh))
        rows.append(row)
    tris = []
    for o, i in zip(rows, rows[1:]):
        for k in range(seg):
            n = (k + 1) % seg
            if len(i) == 1:
                tris.append((o[k], o[n], i[0]))
            else:
                tris += [(o[k], o[n], i[n]), (o[k], i[n], i[k])]
    return P, N, face_out(P, N, tris)


def lamps():
    """[(料名, 点, 法线, 三角)]。大灯一个 228 面、36 边。"""
    out = []
    z, R = 1.816, 0.085
    for sx in (-1, 1):
        x, y = sx * 0.682, 0.635
        out.append((CHROME,) + revolve(x, y, 1, [(R, z - 0.002), (0.93 * R, z + 0.028), (0.82 * R, z + 0.016)], 36))   # 镀铬圈
        out.append((SILVER,) + revolve(x, y, 1, [(0.83 * R, z + 0.017), (0.0, z + 0.002)], 36))                        # 微凹灯碗
        out.append((LENS,) + revolve(x, y, 1, [(0.022, z + 0.004), (0.0, z + 0.018)], 12))                             # 中间亮点
        out.append((GLASS,) + revolve(x, y, 1, [(0.83 * R, z + 0.019), (0.0, z + 0.036)], 36))                         # 弧面玻璃
        out.append((CHROME,) + revolve(x, 0.515, 1, [(0.032, z), (0.024, z + 0.014)], 24))                             # 小灯
        out.append((LENS,) + revolve(x, 0.515, 1, [(0.025, z + 0.012), (0.0, z + 0.022)], 24))
        out.append((CHROME,) + revolve(sx * 0.412, 0.355, 1, [(0.083, 1.89), (0.079, 1.975), (0.052, 2.032), (0.0, 2.054)], 24))  # 前杠圆头
        for ty in (0.595, 0.757):                                                                                      # 尾灯
            out.append((CHROME,) + revolve(sx * 0.734, ty, -1, [(0.041, 2.195), (0.033, 2.230)], 24))
            out.append((RED,) + revolve(sx * 0.734, ty, -1, [(0.034, 2.228), (0.0, 2.248)], 24))
    out.append((CHROME,) + revolve(0.0, 0.393, 1, [(0.052, 2.000), (0.046, 2.035), (0.0, 2.048)], 24))            # 前杠正中小圆盖
    return out


def mirrors():
    """风挡两边的圆后视镜：镀铬壳加一面平镜，一个 96 面。"""
    out = []
    for sx in (-1, 1):
        x, y = sx * 0.733, 0.979
        out.append((CHROME,) + revolve(x, y, 1, [(0.047, 0.400), (0.052, 0.406), (0.041, 0.438), (0.0, 0.453)], 16))
        out.append((SILVER,) + revolve(x, y, -1, [(0.047, -0.400), (0.0, -0.401)], 16))
    return out


def gone(mat, lo, hi):
    """这一块（某料里连着的一撮面）是不是要换掉的碎件。返回种类或 None。"""
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    s = [b - a for a, b in zip(lo, hi)]
    x = abs(c[0])
    if mat == RED:
        return "尾灯"
    if mat == LENS and x < 0.03 and c[2] > 2.0:
        return "中灯"
    if mat != CHROME:
        return None
    if 0.62 < x < 0.74 and 0.47 < c[1] < 0.69 and 1.74 < c[2] < 1.87 and s[0] < 0.2:
        return "大灯"
    if 0.39 < x < 0.44 and c[2] > 1.9 and s[2] > 0.15:
        return "圆球"
    if 0.70 < x < 0.78 and 0.92 < c[1] < 1.04 and 0.39 < c[2] < 0.43 and s[2] < 0.03:
        return "后视镜"
    if 0.70 < x < 0.77 and c[2] < -2.18 and 0.55 < c[1] < 0.80 and s[0] < 0.1:
        return "尾灯圈"
    return None


def in_opening(sx, p):
    """大灯背后的漆面开口（sx=±1 哪一边）。"""
    return 0.55 < p[0] * sx < 0.80 and 0.44 < p[1] < 0.75 and abs(p[2] - 1.816) < 0.006


def white_ring(sx, t0, seg=36):
    """胎侧一道白圈，贴在外侧胎壁上、抬高 2 毫米。轮轴是 x，sx=±1 朝外那边。"""
    P, N, rows = [], [], []
    for r in (0.222, 0.250):
        x = sx * (0.1 - (r - 0.204) / 0.105 * 0.028 + 0.002)
        row = []
        for k in range(seg):
            t = t0 + 2 * math.pi * k / seg
            row.append(len(P))
            P.append((x, r * math.cos(t), r * math.sin(t)))
            N.append((sx * 0.966, 0.258 * math.cos(t), 0.258 * math.sin(t)))
        rows.append(row)
    o, i = rows[1], rows[0]
    tris = []
    for k in range(seg):
        n = (k + 1) % seg
        tris += [(o[k], o[n], i[n]), (o[k], i[n], i[k])]
    return P, N, face_out(P, N, tris)

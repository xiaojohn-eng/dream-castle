# -*- coding: utf-8 -*-
"""v6 的车轮：胎壁、轮辋、辐条、轮毂盖。只用标准库。轮心在原点，轮轴沿 X，sx=±1 是朝外那一面。
返回 [(料名, 点, 法线, 三角)]。qa/modules/SITE_B/工具/改v6.py 用它。"""
import math

TIRE, RIM, DARK, WHITE, CHROME = "SITE_B_车轮胎", "SITE_B_车轮圈", "SITE_B_车轮深", "SITE_B_车轮白壁", "SITE_B_老爷车镀铬"
SEG = 36


def _face_out(P, N, tris):
    out = []
    for a, b, c in tris:
        u = [P[b][k] - P[a][k] for k in range(3)]
        v = [P[c][k] - P[a][k] for k in range(3)]
        g = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        out.append((a, b, c) if sum(g[k] * (N[a][k] + N[b][k] + N[c][k]) for k in range(3)) >= 0 else (a, c, b))
    return out


def lathe(sx, prof, seg=SEG, inward=False):
    """绕 X 轴转一圈。prof=[(半径, 朝外的距离)]，沿着轮廓走；末项半径 0 就收尖。
    法线取轮廓走向的左侧（从里往外走胎面时朝外）；inward 反过来。"""
    segn = []
    for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
        dr, dh = r1 - r0, h1 - h0
        L = math.hypot(dr, dh) or 1.0
        nr, nh = dh / L, -dr / L
        segn.append((-nr, -nh) if inward else (nr, nh))
    P, N, rows = [], [], []
    for i, (r, h) in enumerate(prof):
        near = segn[max(0, i - 1):i + 1]
        nr, nh = sum(x for x, _ in near), sum(y for _, y in near)
        L = math.hypot(nr, nh) or 1.0
        nr, nh = (nr / L, nh / L) if r > 0 else (0.0, 1.0 if nh >= 0 else -1.0)
        row = []
        for k in range(seg if r > 0 else 1):
            t = 2 * math.pi * k / seg
            row.append(len(P))
            P.append((sx * h, r * math.cos(t), r * math.sin(t)))
            N.append((sx * nh, nr * math.cos(t), nr * math.sin(t)))
        rows.append(row)
    tris = []
    for o, i in zip(rows, rows[1:]):
        for k in range(seg):
            n = (k + 1) % seg
            if len(i) == 1:
                tris.append((o[k], o[n], i[0]))
            elif len(o) == 1:
                tris.append((o[0], i[k], i[n]))
            else:
                tris += [(o[k], o[n], i[n]), (o[k], i[n], i[k])]
    return P, N, _face_out(P, N, tris)


def spokes(sx, n, r0, r1, a0, a1, h0, h1, back, t0=0.0):
    """n 根辐条：正面一片斜面、两侧各一片。a0/a1 里外两头的半宽（米）。"""
    P, N, T = [], [], []

    def quad(pts, nor):
        b = len(P)
        P.extend(pts)
        N.extend([nor] * 4)
        T.extend(((b, b + 1, b + 2), (b, b + 2, b + 3)))

    for k in range(n):
        t = t0 + 2 * math.pi * k / n
        u, v = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
        def pt(r, w, h):
            return (sx * h, u[0] * r + v[0] * w, u[1] * r + v[1] * w)
        quad([pt(r0, -a0, h0), pt(r1, -a1, h1), pt(r1, a1, h1), pt(r0, a0, h0)], (sx, 0.0, 0.0))
        for s in (-1, 1):
            quad([pt(r0, s * a0, h0), pt(r1, s * a1, h1), pt(r1, s * a1 * 1.25, back), pt(r0, s * a0 * 1.25, back)],
                 (sx * 0.25, v[0] * s * 0.97, v[1] * s * 0.97))
    return P, N, _face_out(P, N, T)


def car(R, hw, sx, style, mob=False, parked=False):
    """汽车轮。style: 老爷车 / 小巴士 / 小电车 / 轿车 / 旅行车 / 电车。mob 手机档少几圈；parked 停着的车里侧看不见，不做。"""
    out = []
    add = lambda m, g: out.append((m,) + g)
    old = style == "老爷车"
    rim = CHROME if old else RIM
    # 胎：内胎壁、胎面、胎肩、外胎壁、胎唇
    if not parked:
        add(TIRE, lathe(sx, [(0.66 * R, -0.80 * hw), (R, -0.68 * hw)] if mob else
                        [(0.66 * R, -0.80 * hw), (0.90 * R, -1.00 * hw), (R, -0.68 * hw)]))
    add(TIRE, lathe(sx, [(R, -0.68 * hw), (R, 0.68 * hw)]))
    add(TIRE, lathe(sx, [(R, 0.68 * hw), (0.84 * R, 1.00 * hw)] if mob else
                    [(R, 0.68 * hw), (0.93 * R, 0.97 * hw), (0.83 * R, 1.00 * hw)]))
    r_w = 0.84 if mob else 0.83
    if old:                                                              # 胎侧一道 2 厘米宽的白圈
        for m, r0, r1 in (((TIRE, r_w, 0.80), (WHITE, 0.80, 0.70)) if mob else
                          ((TIRE, r_w, 0.80), (WHITE, 0.80, 0.735), (TIRE, 0.735, 0.70))):
            h = lambda r: (0.90 + 0.10 * (r - 0.70) / (r_w - 0.70)) * hw
            add(m, lathe(sx, [(r0 * R, h(r0)), (r1 * R, h(r1))]))
    else:
        add(TIRE, lathe(sx, [(r_w * R, 1.00 * hw), (0.70 * R, 0.90 * hw)]))
    add(rim, lathe(sx, [(0.70 * R, 0.90 * hw), (0.61 * R, 1.00 * hw)] if mob else
                   [(0.70 * R, 0.90 * hw), (0.65 * R, 1.00 * hw), (0.59 * R, 0.92 * hw)]))             # 轮辋外沿
    if not parked:                                                       # 停着的车两档都少这一圈
        add(rim, lathe(sx, [(0.61 * R if mob else 0.59 * R, 1.00 * hw if mob else 0.92 * hw), (0.55 * R, 0.34 * hw)]))
    add(DARK, lathe(sx, [(0.55 * R, 0.34 * hw), (0.0, 0.34 * hw)]))                                   # 底盘
    n, a0, a1 = {"老爷车": (16, 0.030, 0.014), "小巴士": (6, 0.085, 0.085), "小电车": (4, 0.11, 0.10),
                 "轿车": (5, 0.11, 0.075), "旅行车": (8, 0.065, 0.055), "电车": (7, 0.075, 0.065)}[style]
    add(rim, spokes(sx, n, 0.18 * R, 0.57 * R, a0 * R, a1 * R, 0.66 * hw, 0.80 * hw, 0.34 * hw))
    if old:
        cap = [(0.30, 0.55), (0.0, 1.0)] if mob or parked else [(0.30, 0.55), (0.27, 0.84), (0.15, 0.96), (0.0, 1.0)]   # 不超出原来轮宽
    else:
        cap = [(0.22, 0.70), (0.0, 0.94)] if mob or parked else [(0.22, 0.55), (0.18, 0.82), (0.0, 0.92)]
    add(rim, lathe(sx, [(r * R, h * hw) for r, h in cap]))
    if not parked:
        add(DARK, lathe(sx, [(0.66 * R, -0.80 * hw), (0.0, -0.80 * hw)], inward=True))                # 里面那一面封上
    return out


def light(R, hw, rim_mat=RIM, n=8, hub=0.16, mob=False):
    """自行车、滑板车、独轮车的轮：圆胎（两面都看得见）、轮辋圈、细辐条、花鼓。"""
    out = []
    add = lambda m, g: out.append((m,) + g)
    t = min(hw, 0.2 * R)                                                 # 胎的半厚
    rc = R - t
    m = 3 if mob else 5
    add(TIRE, lathe(1, [(rc + t * math.cos(a), t * math.sin(a)) for a in (2 * math.pi * k / m - math.pi for k in range(m + 1))]))
    rr = rc - t * 0.9
    for s in (-1, 1):                                                    # 轮辋两面
        add(rim_mat, lathe(s, [(rr + 0.15 * t, 0.0), (rr - 0.07 * R, 0.6 * t)]))
        add(rim_mat, spokes(s, n, hub * R * 0.8, rr - 0.05 * R, 0.016 * R, 0.016 * R, 0.6 * t, 0.2 * t, 0.0,
                            t0=0.0 if s > 0 else math.pi / n))
        add(rim_mat, lathe(s, [(hub * R, 0.0), (hub * R, 0.9 * t), (0.0, 1.15 * t)], seg=18))
    return out

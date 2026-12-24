# -*- coding: utf-8 -*-
"""PLAY_flowers.py —— 花坛刺绣花边：前院那张花头图集拼的花卡 + 一层叶子花地。纯 python，建模源码和改包脚本共用。
坐标：Blender 世界坐标（z 朝上），uv 的 v 朝上。"""
import math
import random

HEAD, FLOOR = "PLAY_刺绣花头", "PLAY_刺绣花地"
# (x0, y0, x1, y1, 是不是主路口那两条)
RECT = [(-51.9, -16.2, -45.0, -15.2, True), (-50.0, -22.95, -45.4, -22.32, True),
        (-61.5, -27.35, -53.5, -25.55, False), (-72.0, -27.35, -63.5, -25.55, False), (-84.5, -27.35, -74.0, -25.55, False),
        (-97.5, -27.35, -87.5, -25.55, False), (-51.0, -9.25, -45.5, -8.45, False), (-60.0, -9.25, -56.2, -8.45, False),
        (-72.0, -9.25, -67.5, -8.45, False), (-106.0, -9.25, -101.0, -8.45, False), (-86.0, -9.25, -82.0, -8.45, False)]
ROUND = [(-45.3, -11.0, 0.8), (-45.3, -25.9, 0.75), (-64.0, -20.6, 0.95),
         (-43.25, -92.6, 0.62), (-43.25, -89.0, 0.62), (-43.25, -85.8, 0.62)]
Z = 0.156                                   # 花土面是 0.15
# lod: (丛距, 花卡半宽, 第二张半宽)
LOD = {"web": (0.235, 0.15, 0.11), "mob": (0.348, 0.216, 0.157)}


def tile_uv(i):
    """图集 4x2（第一行在图上沿）：0 紫三色堇 1 蓝白三色堇 2 勿忘我 3 雏菊 5 单朵紫堇 7 单朵白堇"""
    u0, v1 = (i % 4) * .25, 1 - (i // 4) * .5
    return [(u0 + .004, v1 - .492), (u0 + .246, v1 - .492), (u0 + .246, v1 - .008), (u0 + .004, v1 - .008)]


def _quad(c, r, yaw, tilt, az):
    ex = (math.cos(yaw), math.sin(yaw))
    ey = (-ex[1], ex[0])
    out = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        dx, dy = (sx * ex[0] + sy * ey[0]) * r, (sx * ex[1] + sy * ey[1]) * r
        out.append((c[0] + dx, c[1] + dy, c[2] + tilt * (dx * math.cos(az) + dy * math.sin(az))))
    return out


# 每格实心部分的外沿点（花卡坐标 -1..1，从花头图集量的），收花头用
HULL = {
    0: [(.79, -.13), (.66, .5), (.64, .54), (.5, .7), (.13, .94), (-.76, .66), (-.85, -.15), (-.57, -.8), (-.21, -.9), (.48, -.89), (.71, -.57)],
    1: [(.97, .27), (.52, .67), (.07, .92), (-.52, .73), (-.59, .67), (-.71, .49), (-.87, .2), (-.84, -.21), (-.59, -.77), (-.13, -.86), (.72, -.67), (.77, -.55)],
    2: [(.88, -.21), (.8, .29), (.42, .79), (.32, .84), (-.28, .92), (-.94, -.04), (-.43, -.71), (-.13, -.86), (.38, -.84), (.84, -.35)],
    3: [(.86, -.28), (.73, .65), (-.28, 1.0), (-.89, .5), (-.93, -.48), (-.21, -1.0), (.65, -.51)],
    5: [(.88, .13), (.63, .68), (.43, .88), (.05, .96), (-.49, .83), (-.67, .72), (-.84, .46), (-.87, -.08), (-.79, -.4), (-.48, -.74), (-.21, -.94), (.28, -.93), (.54, -.79), (.71, -.62), (.88, -.05)],
    7: [(.89, .05), (.68, .63), (.47, .87), (.11, .96), (-.47, .85), (-.62, .77), (-.81, .5), (-.88, -.03), (-.8, -.36), (-.54, -.7), (-.28, -.92), (.25, -.94), (.45, -.86), (.67, -.66), (.88, -.08)],
}
GAP = 0.028                                 # 花头离石沿内边（要 ≥2 厘米；外沿点和缩图有几毫米误差，多留 8 毫米）


def _tuck(x, y, r, yaw, tile, bed):
    """花卡挪进坛里：实心部分不过 bed 这条线；长坛太窄挪不下就缩小。返回 (x, y, r)。"""
    c, s = math.cos(yaw), math.sin(yaw)
    pts = [(a * c - b * s, a * s + b * c) for a, b in HULL[tile]]
    if len(bed) == 3:                       # 圆坛：(cx, cy, 半径)
        cx, cy, lim = bed
        for _ in range(200):
            px, py = max(((x + r * a - cx, y + r * b - cy) for a, b in pts), key=lambda p: math.hypot(*p))
            d = math.hypot(px, py)
            if d <= lim:
                return x, y, r
            x, y = x - px / d * (d - lim + 1e-3), y - py / d * (d - lim + 1e-3)
        raise ValueError("花头收不进圆坛")
    xa, ya, xb, yb = bed                    # 长坛
    lo_x, hi_x = min(a for a, _ in pts), max(a for a, _ in pts)
    lo_y, hi_y = min(b for _, b in pts), max(b for _, b in pts)
    r = min(r, (xb - xa) / (hi_x - lo_x), (yb - ya) / (hi_y - lo_y))
    return min(max(x, xa - r * lo_x), xb - r * hi_x), min(max(y, ya - r * lo_y), yb - r * hi_y), r


def cards(lod):
    """返回 {"入口": [(料, 四角, 四个uv)], "花坛": [...]}。"""
    step, r1, r2 = LOD[lod]
    rnd = random.Random(61 if lod == "web" else 62)
    out = {"入口": [], "花坛": []}

    def card(g, bed, x, y, z, r, yaw, tilt, az, tile):
        x, y, r = _tuck(x, y, r, yaw, tile, bed)
        q = _quad((x, y, z), r, yaw, tilt, az)
        # 靠边的花头压到石沿顶以下，从外面看不会浮在石沿上；越往里可以越高
        c, sn = math.cos(yaw), math.sin(yaw)
        pts = [(x + r * (a * c - b * sn), y + r * (a * sn + b * c)) for a, b in HULL[tile]]
        if len(bed) == 3:
            d = bed[2] - max(math.hypot(a - bed[0], b - bed[1]) for a, b in pts)
        else:
            d = min(min(min(a - bed[0], bed[2] - a), min(b - bed[1], bed[3] - b)) for a, b in pts)
        cap = (0.262 if len(bed) == 3 else 0.215) + 0.3 * max(0.0, d)     # 石沿顶：圆坛 0.28，长坛 0.232
        hi, lo = max(v[2] for v in q), min(v[2] for v in q)
        if hi > cap:
            k = min(1.0, (cap - Z - 0.004) / max(hi - lo, 1e-9))
            q = _quad((x, y, cap - (hi - z) * k), r, yaw, tilt * k, az)
        out[g].append((HEAD, q, tile_uv(tile)))

    def clump(g, bed, x, y):
        # 颜色一段一段地换，像绣出来的花边
        tile = (0, 3, 1, 2)[int(math.floor((x + 0.22 * math.sin(y * 5.0)) / 0.62)) % 4]
        k = rnd.uniform(0.88, 1.16)
        z = 0.19 + rnd.uniform(-0.008, 0.022)
        yaw, tilt, az = rnd.uniform(0, 6.283), rnd.uniform(-0.12, 0.12), rnd.uniform(0, 6.283)
        card(g, bed, x, y, z, r1 * k, yaw, tilt, az, tile)
        a = rnd.uniform(0, 6.283)
        yaw, tilt = rnd.uniform(0, 6.283), rnd.uniform(0.3, 0.6)
        card(g, bed, x + 0.06 * math.cos(a), y + 0.06 * math.sin(a), z + 0.05, r2 * k, yaw, tilt, a + math.pi, tile)
        if lod == "web":
            a = rnd.uniform(0, 6.283)
            yaw, tilt = rnd.uniform(0, 6.283), rnd.uniform(0.3, 0.7)
            card(g, bed, x + 0.09 * math.cos(a), y + 0.09 * math.sin(a), z + 0.095, 0.045 * k, yaw, tilt, a,
                 5 if tile in (0, 2) else 7)

    def floor(g, pts):
        out[g].append((FLOOR, [(x, y, Z) for x, y in pts], [(x / 0.7, y / 0.7) for x, y in pts]))

    for x0, y0, x1, y1, near in RECT:
        g = "入口" if near else "花坛"
        a0, b0, a1, b1 = x0 + 0.07, y0 + 0.07, x1 - 0.07, y1 - 0.07
        floor(g, [(a0, b0), (a1, b0), (a1, b1), (a0, b1)])
        e = 0.09 + GAP                      # 长坛压顶石宽 18 厘米
        bed = (x0 + e, y0 + e, x1 - e, y1 - e)
        nx, ny = max(1, round((a1 - a0) / step)), max(2, round((b1 - b0) / step))
        for j in range(ny):
            for i in range(nx):
                x = a0 + (a1 - a0) * (i + (0.3 if j % 2 else 0.7)) / nx + rnd.uniform(-0.05, 0.05)
                y = b0 + 0.06 + (b1 - b0 - 0.12) * (j + 0.5) / ny + rnd.uniform(-0.04, 0.04)
                clump(g, bed, x, y)
    for cx, cy, r in ROUND:
        ri = r - 0.07
        seg = 40                               # 圆坛砖圈两档都 40 段，花地跟着
        bed = (cx, cy, (r - 0.05) * math.cos(math.pi / seg) - GAP)     # 石沿是半径 5 厘米的圆管
        for i in range(0, seg, 2):          # 圆盘拆成四边形
            p = [(cx + ri * math.cos(6.283185 * q / seg), cy + ri * math.sin(6.283185 * q / seg)) for q in (i, i + 1, i + 2)]
            floor("花坛", [(cx, cy)] + p)
        x0 = cx - ri
        j = 0
        y = cy - ri + step / 2
        while y < cy + ri:
            x = x0 + (step * 0.25 if j % 2 else step * 0.7)
            while x < cx + ri:
                if (x - cx) ** 2 + (y - cy) ** 2 < (ri - 0.07) ** 2:
                    clump("花坛", bed, x + rnd.uniform(-0.04, 0.04), y + rnd.uniform(-0.04, 0.04))
                x += step
            y += step
            j += 1
    return out


def in_bed(x, y, z):
    """旧花丛是不是长在这些砖花坛里。"""
    if not 0.05 < z < 0.3:
        return False
    if any(a - 0.06 < x < c + 0.06 and b - 0.06 < y < d + 0.06 for a, b, c, d, _ in RECT):
        return True
    return any(math.hypot(x - cx, y - cy) < r for cx, cy, r in ROUND)

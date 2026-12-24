# -*- coding: utf-8 -*-
"""PLAY_rides.py —— 小摩天轮（总高 ≤8 m，座舱全围）、咖啡杯转盘，以及设施用的竖杆围栏。"""
import math

from mathutils import Matrix, Vector

import kit
import PLAY_mb as P
from PLAY_mb import MB, TAU


BAR_ROW = {"#B81F35": 2, "#1F6E78": 3, "#8A4FB0": 4}


def fence(mb, path, color, lo, h=1.1, ground=0.03, gate=True, door=None):
    """竖杆围栏：杆缝 ≤0.09，只有顶上和贴地两道横档（不当梯子用）。path=[(x,y)...]。"""
    iron = P.paint(color, 0.42, metallic=0.45, key="围" + color.lstrip("#"))
    gold = P.paint("#D9A93C", 0.28, metallic=0.85, key="金漆")
    segs = list(zip(path, path[1:]))
    if gate and 0.3 < math.dist(path[0], path[-1]) < 2.6:      # 开口处一扇关着的门（金框）
        a, b = Vector((*path[-1], ground)), Vector((*path[0], ground))
        d = (b - a).normalized() * 0.06
        _gate(mb, a, b, d, h, ground, iron, gold, color, lo, door)
    for k_, (a, b) in enumerate(segs):
        a, b = Vector((a[0], a[1], ground)), Vector((b[0], b[1], ground))
        L = (b - a).length
        if L < 0.02:
            continue
        if lo:
            P.bar_panel(mb, a, b, h, BAR_ROW.get(color, 0))
            if k_ % 3 == 0:
                mb.tube([a, a + Vector((0, 0, h + 0.03))], 0.028, iron, 3, caps=False)
            continue
        nb = max(1, int(math.ceil(L / 0.1)))
        for i in range(nb):
            p = a.lerp(b, (i + 0.5) / nb)
            mb.tube([p, p + Vector((0, 0, h - 0.02))], 0.008, iron, 3, caps=False)
        mb.tube([a + Vector((0, 0, h)), b + Vector((0, 0, h))], 0.025, iron, 5)
        mb.tube([a + Vector((0, 0, 0.07)), b + Vector((0, 0, 0.07))], 0.014, iron, 4)
        mb.tube([a, a + Vector((0, 0, h + 0.03))], 0.028, iron, 6)
        mb.gem((a.x, a.y, ground + h + 0.07), 0.045, gold)
    mb.tube([(path[-1][0], path[-1][1], ground), (path[-1][0], path[-1][1], ground + h + 0.03)], 0.028, iron, 6)


def _gate(post_mb, a, b, d, h, ground, iron, gold, color, lo, door):
    """开口处的门：单独一件（能开，原点在合页）。a、b 是两根门柱脚。"""
    gm = MB()
    p, q = a + d, b - d                  # 门扇两端
    frame = [p + Vector((0, 0, 0.08)), p + Vector((0, 0, h + 0.012)), q + Vector((0, 0, h + 0.012)), q + Vector((0, 0, 0.08))]
    gm.tube(frame + [frame[0]], 0.022, gold, 4, caps=False)
    gm.gem(tuple(q - d + Vector((0, 0, h * 0.62))), 0.05, gold)
    L = (q - p).length
    if lo:
        P.bar_panel(gm, p, q, h + 0.012, BAR_ROW.get(color, 0))
        post_mb.tube([a, a + Vector((0, 0, h + 0.03))], 0.028, iron, 3, caps=False)
    else:
        nb = max(1, int(math.ceil(L / 0.1)))
        for i in range(nb):
            c = p.lerp(q, (i + 0.5) / nb)
            gm.tube([c + Vector((0, 0, 0.08)), c + Vector((0, 0, h + 0.012))], 0.008, iron, 3, caps=False)
        post_mb.tube([a, a + Vector((0, 0, h + 0.03))], 0.028, iron, 6)
        post_mb.gem((a.x, a.y, ground + h + 0.07), 0.045, gold)
    name, center, label = door
    o = gm.build(name, float_ok=True)
    hinge = Vector((q.x, q.y, ground))              # 合页在 b 柱这头
    v = p - q
    out = (a + b) / 2 - Vector((center[0], center[1], ground))
    o.data.transform(Matrix.Translation(-hinge))
    o.location = hinge
    kit.tag(o, anim="door", role="door", clickable=True, label_zh=label,
            x_open_deg=90 if v.x * out.y - v.y * out.x > 0 else -90)


def ring_boxes(path):
    """沿围栏走一圈的薄墙碰撞盒，门口留空。"""
    out = []
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        out.append((((x0 + x1) / 2, (y0 + y1) / 2, 0.6), (math.hypot(x1 - x0, y1 - y0), 0.06, 1.14),
                    math.atan2(y1 - y0, x1 - x0)))
    return out


def ring_path(cx, cy, r, gap_at, gap=1.4, n=28):
    """圆围栏，gap_at（弧度）处开口 gap 米。"""
    half = gap / 2 / r
    a0, a1 = gap_at + half, gap_at + TAU - half
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# =========================================================================== 摩天轮
def ferris(cx, cy, lo):
    hz, R, Rp = 4.15, 2.6, 2.45
    white = P.paint("#F4EEE0", 0.3, coat=0.3, key="象牙白")
    teal = P.paint("#1F8C99", 0.35, metallic=0.3, coat=0.3, key="轮青")
    pink = P.paint("#E9658F", 0.35, coat=0.3, key="轮粉")
    gold = P.paint("#D9A93C", 0.28, metallic=0.85, key="金漆")
    wood = P.paint("#A8723F", 0.7, key="木台")
    dark = P.paint("#2B3038", 0.6, key="车架黑")
    bulbs = [P.glow("#FFD98A", 5.0, "暖白"), P.glow("#FF7FA8", 4.0, "粉"), P.glow("#7FD4FF", 4.0, "蓝")]
    hub = Vector((cx, cy, hz))
    rd = P.rides()

    def on(r, a, dx=0.0):
        return Vector((cx + dx, cy + r * math.cos(a), hz + r * math.sin(a)))

    # ---- 轮盘（会转）
    mb = MB()
    nseg = 24 if lo else 44
    for dx in (-0.6, 0.6):
        mb.tube([on(R, TAU * i / nseg, dx) for i in range(nseg + 1)], 0.05, white, 4 if lo else 6, caps=False)
        mb.tube([on(1.95, TAU * i / nseg, dx) for i in range(nseg + 1)], 0.028, teal, 3 if lo else 5, caps=False)
        for i in range(0, 16, 2 if lo else 1):
            a = TAU * i / 16
            mb.tube([on(0.25, a, dx), on(R, a, dx)], 0.022, white if i % 2 == 0 else teal, 3 if lo else 5)
            if not lo:
                mb.tube([on(1.95, a, dx), on(R, a + TAU / 16, dx)], 0.012, teal, 3, caps=False)
                mb.tube([on(1.95, a + TAU / 16, dx), on(R, a, dx)], 0.012, teal, 3, caps=False)
        sx = 1 if dx > 0 else -1
        for i in range(16 if lo else 48):
            a = TAU * i / (16 if lo else 48)
            mb.gem(tuple(on(R, a, dx + sx * 0.075)), 0.045, bulbs[i % 3])
        if not lo:
            for i in range(16):
                a = TAU * i / 16
                for r in (1.4,):
                    mb.gem(tuple(on(r, a, dx + sx * 0.045)), 0.032, bulbs[(i + int(r)) % 3])
    for i in range(8):
        a = TAU * i / 8
        for s_ in (-1, 1):          # 吊轴分两截，不从座舱里穿过去
            mb.tube([on(Rp, a, s_ * 0.62), on(Rp, a, s_ * 0.53)], 0.028, gold, 6)
    for dx, sx in ((0.68, 1), (-0.68, -1)):
        pts = [on(0.55 if q % 2 == 0 else 0.26, TAU * q / 16, dx) for q in range(16)]
        mb.poly(pts if sx > 0 else pts[::-1], gold)
        mb.ball((cx + dx + sx * 0.05, cy, hz), (0.08, 0.16, 0.16), pink, 8, 5)
    wheel = mb.build("PLAY_摩天轮_轮盘", float_ok=True, label_zh="小摩天轮", clickable=True)
    P.spin(wheel, hub, axis="x", rpm=1.5, group="ferris")
    # ---- 8 个座舱（跟着转、自己不歪；下半实墙 + 上半密栏杆 + 顶）
    cols = [("#E8432F", "stripe_red"), ("#2A86D8", "stripe_blue"), ("#F28CB0", "stripe_pink"), ("#3FA66B", "stripe_green")]
    for i in range(8):
        a = TAU * i / 8 - math.pi / 2
        c = on(Rp, a)
        col, stripe = cols[i % 4]
        body = P.paint(col, 0.3, coat=0.45, key="舱" + col.lstrip("#"))
        mb = MB()
        zf, zw, zr = c.z - 1.22, c.z - 0.68, c.z + 0.07
        rx = 0.48
        # 八角舱
        ring = lambda r, z: [Vector((c.x + r * math.cos(TAU * (q + 0.5) / 8), c.y + r * math.sin(TAU * (q + 0.5) / 8), z))
                             for q in range(8)]
        mb.loft([ring(0.34, zf - 0.08), ring(rx, zf + 0.02), ring(rx + 0.02, zw)], body, smooth=False, cap0=True)
        mb.tube(ring(rx + 0.02, zw) + [ring(rx + 0.02, zw)[0]], 0.025, gold, 4, caps=False)
        mb.poly(ring(rx - 0.02, zf + 0.04), wood)
        nb = 5
        low, high = ring(rx, zw), ring(rx, zr)
        for q in range(8):
            if lo:
                P.bar_panel(mb, low[q], low[(q + 1) % 8], zr - zw, 7)
                continue
            for s in range(nb):
                t = s / nb
                mb.tube([low[q].lerp(low[(q + 1) % 8], t), high[q].lerp(high[(q + 1) % 8], t)],
                        0.018 if s == 0 else 0.008, white, 4 if s == 0 else 3, caps=False)
        mb.tube(ring(rx, zr) + [ring(rx, zr)[0]], 0.025, gold, 4, caps=False)
        apex = Vector((c.x, c.y, zr + 0.2))
        eave = ring(rx + 0.09, zr)
        for q in range(8):
            mb.poly([eave[q], eave[(q + 1) % 8], apex], rd,
                    [P.uvr(stripe, 0, 0), P.uvr(stripe, 0.5, 0), P.uvr(stripe, 0.25, 1)])
        mb.poly(eave[::-1], white)
        mb.gem((c.x, c.y, apex.z + 0.04), 0.06, gold)
        for sx_ in (-1, 1):             # 两侧吊耳接吊轴
            mb.box((c.x + sx_ * 0.455, c.y, c.z + 0.02), (0.03, 0.16, 0.14), gold)
            mb.tube([(c.x + sx_ * 0.45, c.y, c.z), (c.x + sx_ * 0.55, c.y, c.z)], 0.045, dark, 6)
        if lo:              # 手机档座舱由补件整件换成电脑档的
            for sy in (-1, 1):
                mb.box((c.x, c.y + sy * 0.28, zf + 0.26), (0.5, 0.18, 0.06), white)
            o = mb.build("PLAY_摩天轮_座舱_%02d" % (i + 1), float_ok=True, label_zh="摩天轮座舱")
            o.data.transform(Matrix.Translation(-c))
            o.location = c
            P.spin(o, hub, axis="x", rpm=1.5, upright=True, group="ferris")
            continue
        side_ = ((0.452, zf + 0.07), (0.47, zw), (0.458, zw + 0.04), (0.452, c.z - 0.14))
        for yy in (-0.165, 0.165):      # 朝外一面画门缝
            mb.tube([(c.x + dx_, c.y + yy, z_) for dx_, z_ in side_], 0.011, dark, 3, caps=False)
        for dx_, z_ in (side_[0], side_[-1]):
            mb.tube([(c.x + dx_, c.y - 0.165, z_), (c.x + dx_, c.y + 0.165, z_)], 0.011, dark, 3, caps=False)
        mb.tube([(c.x + 0.468, c.y + 0.05, zw - 0.1), (c.x + 0.505, c.y + 0.06, zw - 0.1),
                 (c.x + 0.505, c.y + 0.13, zw - 0.1), (c.x + 0.468, c.y + 0.14, zw - 0.1)], 0.014, gold, 4)
        # 座凳
        for sy in (-1, 1):
            mb.box((c.x, c.y + sy * 0.28, zf + 0.26), (0.5, 0.18, 0.06), white)
        o = mb.build("PLAY_摩天轮_座舱_%02d" % (i + 1), float_ok=True, label_zh="摩天轮座舱")
        o.data.transform(Matrix.Translation(-c))          # 原点放在吊轴上
        o.location = c
        P.spin(o, hub, axis="x", rpm=1.5, upright=True, group="ferris")
    # ---- 支架、站台、轴
    mb = MB()
    for dx in (-0.95, 0.95):
        for sy in (-1, 1):
            mb.tube([(cx + dx * 1.15, cy + sy * 2.0, 0.03), (cx + dx, cy + sy * 0.05, hz)], 0.11, pink, 6 if lo else 10)
            mb.box((cx + dx * 1.15, cy + sy * 2.0, 0.08), (0.42, 0.42, 0.14), dark)
        mb.tube([(cx + dx * 1.07, cy - 1.0, 2.05), (cx + dx * 1.07, cy + 1.0, 2.05)], 0.055, pink, 6)
        mb.ball((cx + dx, cy, hz), (0.14, 0.24, 0.24), gold, 10, 6)
    mb.tube([(cx - 0.98, cy, hz), (cx + 0.98, cy, hz)], 0.1, dark, 8)
    mb.box((cx, cy, 0.14), (1.7, 3.0, 0.22), wood)
    mb.box((cx + 0.98, cy, 0.09), (0.3, 1.2, 0.12), wood)
    # 招牌
    y0, y1 = cy - 1.0, cy + 1.0
    sx_ = cx + 1.2
    mb.poly([(sx_, y0, 1.86), (sx_, y1, 1.86), (sx_, y1, 2.24), (sx_, y0, 2.24)], rd, P.rect_uv("sign_wheel"))
    mb.poly([(sx_ - 0.02, y1, 1.86), (sx_ - 0.02, y0, 1.86), (sx_ - 0.02, y0, 2.24), (sx_ - 0.02, y1, 2.24)], gold)
    fence(mb, [(cx + 1.65, cy + 0.8), (cx + 1.65, cy + 3.3), (cx - 1.65, cy + 3.3), (cx - 1.65, cy - 3.3), (cx + 1.65, cy - 3.3),
               (cx + 1.65, cy - 0.8)], "#1F6E78", lo, door=("PLAY_摩天轮围栏门", (cx, cy), "摩天轮围栏门"))
    mb.build("PLAY_摩天轮_支架和围栏", float_ok=True, label_zh="小摩天轮支架和围栏")
    kit.light("point", (cx + 1.4, cy, 3.2), 60, 2700, size=0.1, name="PLAY_摩天轮灯", web_role="night_light")
    P.collider("PLAY_碰撞_摩天轮围栏", ring_boxes([(cx + 1.65, cy + 0.8), (cx + 1.65, cy + 3.3), (cx - 1.65, cy + 3.3),
                                          (cx - 1.65, cy - 3.3), (cx + 1.65, cy - 3.3), (cx + 1.65, cy - 0.8)]))


# =========================================================================== 咖啡杯
def teacups(cx, cy, lo):
    white = P.paint("#FBF6EC", 0.18, coat=0.5, key="瓷白")
    gold = P.paint("#D9A93C", 0.28, metallic=0.85, key="金漆")
    red = P.paint("#B81F35", 0.35, coat=0.3, key="朱红")
    mint = P.paint("#9ED9C3", 0.4, key="薄荷")
    wood = P.paint("#A8723F", 0.7, key="木台")
    rd = P.rides()
    fm = P.flowers()
    seg = 14 if lo else 28
    ctr = (cx, cy, 0.0)

    def pt(r, a, z):
        return (cx + r * math.cos(a), cy + r * math.sin(a), z)

    mb = MB()
    mb.lathe([(2.72, 0.03), (2.72, 0.14), (2.6, 0.19)], 40, red, ctr, False)
    for i in range(16):
        a0, a1 = TAU * i / 16, TAU * (i + 1) / 16
        mb.poly([pt(0.28, a0, 0.19), pt(2.6, a0, 0.19), pt(2.6, a1, 0.19), pt(0.28, a1, 0.19)], mint if i % 2 else white)
        mb.gem(pt(2.66, a0, 0.19), 0.05, P.glow("#FFD98A", 5.0, "暖白"))
    deck = mb.build("PLAY_咖啡杯_转盘", float_ok=True, label_zh="咖啡杯", clickable=True, collide=True)
    P.spin(deck, ctr, rpm=2.0, group="teacups")
    # 中间大茶壶
    mb = MB()
    mb.lathe([(0.3, 0.19), (0.34, 0.3), (0.56, 0.55), (0.6, 0.82), (0.46, 1.08), (0.24, 1.2), (0.27, 1.24), (0.2, 1.36),
              (0.0, 1.42)], seg, white, ctr)
    mb.lathe([(0.605, 0.68), (0.605, 0.9)], seg, rd, ctr, uv="frieze")
    mb.ball((cx, cy, 1.47), 0.075, gold, 8, 5)
    mb.tube([(cx + 0.5, cy, 0.66), (cx + 0.86, cy, 0.83), (cx + 0.92, cy, 1.08), (cx + 1.05, cy, 1.18)],
            [0.13, 0.09, 0.06, 0.04], white, 8)
    mb.tube([(cx - 0.52, cy, 1.0), (cx - 0.9, cy, 1.02), (cx - 0.92, cy, 0.66), (cx - 0.55, cy, 0.55)], 0.06, gold, 8)
    pot = mb.build("PLAY_咖啡杯_茶壶", float_ok=True)
    P.spin(pot, ctr, rpm=2.0, group="teacups", label="大茶壶")
    cols = [("#F28CB0", "top_pink"), ("#5FA8E8", "top_blue"), ("#FFC93C", "top_yellow"), ("#B589E0", "top_red")]
    for i in range(4):
        a = TAU * i / 4 + TAU / 8        # 南边大门正对两只杯中间
        col, flw = cols[i]
        body = P.paint(col, 0.2, coat=0.55, key="杯" + col.lstrip("#"))
        x, y = cx + 1.45 * math.cos(a), cy + 1.45 * math.sin(a)
        c = (x, y, 0.0)
        door = a                # 开口朝外，对着走道
        mb = MB()
        mb.lathe([(0.55, 0.19), (0.82, 0.23), (0.86, 0.29), (0.8, 0.29), (0.6, 0.25)], seg, white, c)
        a0, a1 = door + 0.65, door + TAU - 0.65
        mb.lathe([(0.34, 0.25), (0.56, 0.36), (0.70, 0.62), (0.75, 0.98)], seg, body, c, a0=a0, a1=a1)
        mb.lathe([(0.71, 0.98), (0.66, 0.62), (0.53, 0.38), (0.0, 0.34)], seg, white, c, a0=a0, a1=a1)
        mb.tube([(x + 0.73 * math.cos(a0 + (a1 - a0) * q / seg), y + 0.73 * math.sin(a0 + (a1 - a0) * q / seg), 0.98)
                 for q in range(seg + 1)], 0.035, gold, 5)
        # 杯身花
        for q in range(7):
            u = a0 + (a1 - a0) * (q + 0.5) / 7
            o = Vector((math.cos(u), math.sin(u), 0))
            s = Vector((-math.sin(u), math.cos(u), 0)) * 0.15
            p = Vector((x, y, 0.64)) + o * 0.725
            up = Vector((0, 0, 0.15)) + o * 0.02
            mb.poly([p - s - up, p + s - up, p + s + up, p - s + up], fm, P.rect_uv("fl_" + flw))
        # 杯把
        h = Vector((-math.sin(a), math.cos(a), 0))      # 把手在侧面
        base = Vector((x, y, 0))
        mb.tube([base + h * 0.72 + Vector((0, 0, 0.9)), base + h * 1.02 + Vector((0, 0, 0.9)),
                 base + h * 1.02 + Vector((0, 0, 0.55)), base + h * 0.66 + Vector((0, 0, 0.5))], 0.055, gold, 6)
        # 座圈和中间方向盘
        mb.lathe([(0.62, 0.55), (0.62, 0.62), (0.45, 0.62), (0.45, 0.36)], seg, red, c, False, a0=a0 + 0.1, a1=a1 - 0.1)
        mb.tube([(x, y, 0.34), (x, y, 0.78)], 0.03, gold, 6)
        mb.tube([(x + 0.22 * math.cos(TAU * q / 16), y + 0.22 * math.sin(TAU * q / 16), 0.78) for q in range(17)], 0.025, gold, 5)
        for q in range(3):
            mb.tube([(x, y, 0.78), (x + 0.22 * math.cos(TAU * q / 3), y + 0.22 * math.sin(TAU * q / 3), 0.78)], 0.015, gold, 4)
        cup = mb.build("PLAY_咖啡杯_杯_%d" % (i + 1), float_ok=True, label_zh="咖啡杯")
        P.spin(cup, ctr, rpm=2.0, group="teacups")
    mb = MB()
    fence(mb, ring_path(cx, cy, 3.2, -math.pi / 2, 1.4), "#8A4FB0", lo, door=("PLAY_咖啡杯围栏门", (cx, cy), "咖啡杯围栏门"))
    P.collider("PLAY_碰撞_咖啡杯围栏", ring_boxes(ring_path(cx, cy, 3.2, -math.pi / 2, 1.4, 7)))
    mb.build("PLAY_咖啡杯_围栏", float_ok=True, label_zh="咖啡杯围栏")
    kit.light("point", (cx, cy, 2.4), 45, 2700, size=0.1, name="PLAY_咖啡杯灯", web_role="night_light")

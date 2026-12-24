#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""梦想城堡别墅 · 按 master_plan.json 画 总平面、一层、二层、屋顶 四张图（png+svg）
用法（在项目根下跑）：
  nice -n 10 env OMP_NUM_THREADS=2 .venv-design/bin/python 00-设计/画平面图.py
"""
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, FancyArrow, Polygon as MPoly, Rectangle

HERE = Path(__file__).resolve().parent
OUTDIR = HERE / "平面图"
OUTDIR.mkdir(exist_ok=True)
plan = json.loads((HERE / "master_plan.json").read_text(encoding="utf-8"))
B = plan["building"]

# 中文字体按路径加载，不扫系统字体
FONT = next((p for p in ("/System/Library/Fonts/STHeiti Medium.ttc", "/System/Library/Fonts/PingFang.ttc",
                         "/System/Library/Fonts/Hiragino Sans GB.ttc", "/Library/Fonts/Arial Unicode.ttf")
             if Path(p).exists()), None)
FP = font_manager.FontProperties(fname=FONT) if FONT else font_manager.FontProperties()
plt.rcParams["svg.fonttype"] = "path"
plt.rcParams["axes.unicode_minus"] = False

MOD_COLOR = {"F1": "#f6e7c8", "ATR": "#dfe9f5", "F2R": "#f3d9d9", "KID": "#f7c9a8", "F2L": "#d9ecd6",
             "ROOF": "#d6e8ef"}


def T(ax, x, y, s, size=7, **kw):
    ax.text(x, y, s, fontproperties=FP, fontsize=size, ha=kw.pop("ha", "center"), va=kw.pop("va", "center"),
            **kw)


def poly(ax, pts, fc="none", ec="k", lw=0.6, alpha=1.0, z=1, ls="-"):
    ax.add_patch(MPoly(pts, closed=True, fc=fc, ec=ec, lw=lw, alpha=alpha, zorder=z, ls=ls))


def centroid(pts):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    a /= 2
    return (cx / (6 * a), cy / (6 * a)) if abs(a) > 1e-9 else pts[0]


def decorate(ax, title, scale_len, scale_at, arrow_at, arrow_len, label_dx, door_at):
    """比例尺、指北针、进门方向、左右手标注。"""
    x0, y0 = scale_at
    for i in range(4):
        ax.add_patch(Rectangle((x0 + i * scale_len / 4, y0), scale_len / 4, scale_len / 40,
                               fc="k" if i % 2 == 0 else "w", ec="k", lw=0.6, zorder=9))
    for i, v in enumerate((0, scale_len / 2, scale_len)):
        T(ax, x0 + v, y0 - scale_len / 18, f"{v:g} m", 7, zorder=9)
    T(ax, x0 + scale_len / 2, y0 + scale_len / 10, "比例尺", 7, zorder=9)
    ax_, ay_ = arrow_at
    ax.add_patch(FancyArrow(ax_, ay_, 0, arrow_len, width=arrow_len / 10, head_width=arrow_len / 3.5,
                            head_length=arrow_len / 3, fc="k", ec="k", zorder=9, length_includes_head=True))
    T(ax, ax_, ay_ + arrow_len * 1.25, "北（+Y）", 9, zorder=9, weight="bold")
    dx, dy = door_at
    ax.add_patch(FancyArrow(dx, dy - arrow_len * 1.6, 0, arrow_len * 1.2, width=arrow_len / 12,
                            head_width=arrow_len / 4, head_length=arrow_len / 4, fc="#c0392b", ec="#c0392b",
                            zorder=9, length_includes_head=True))
    T(ax, dx, dy - arrow_len * 1.9, "进门方向（面朝屋里）", 9, color="#c0392b", zorder=9, weight="bold")
    T(ax, dx + label_dx, dy - arrow_len * 1.0, "右手（东，+X）→", 10, color="#1f5fa8", zorder=9, weight="bold")
    T(ax, dx - label_dx, dy - arrow_len * 1.0, "← 左手（西，-X）", 10, color="#1f5fa8", zorder=9, weight="bold")
    ax.set_title(title, fontproperties=FP, fontsize=14)
    ax.set_aspect("equal")
    ax.axis("off")


def save(fig, name):
    for ext in ("png", "svg"):
        fig.savefig(OUTDIR / f"{name}.{ext}", dpi=170 if ext == "png" else None, bbox_inches="tight")
    plt.close(fig)


def wall_xy(w, off0, off1):
    (x0, y0), (x1, y1) = w["p0"], w["p1"]
    L = math.dist(w["p0"], w["p1"])
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    return (x0 + ux * off0, y0 + uy * off0), (x0 + ux * off1, y0 + uy * off1)


def draw_level(lv, title, name):
    fig, ax = plt.subplots(figsize=(16, 11))
    poly(ax, B["footprint"], fc="#efefef", ec="#888", lw=0.5, z=0)
    if lv == "RF":
        for pr in B["roof"]["pitched"]:
            poly(ax, pr["polygon"], fc="#9aa5b1", ec="#55606b", lw=0.8, z=1, alpha=0.8)
            c = centroid(pr["polygon"])
            T(ax, c[0], c[1], pr["name_zh"] + f"\n屋脊 {pr['ridge_z']} m", 8, color="w", zorder=8)
            ax.plot(*zip(*pr["ridge"]), color="w", lw=1.2, zorder=2)
        for t in B["towers"]:
            if t["kind"] == "round":
                ax.add_patch(Circle(t["center"], t["roof_base_radius"], fc="#6d7a88", ec="#333", lw=0.8, zorder=3))
                T(ax, t["center"][0], t["center"][1], f"{t['name_zh']}\n尖顶 {t['roof_top_z']} m", 6.5, color="w",
                  zorder=8)
            else:
                for tt in t["turrets"]:
                    ax.add_patch(Circle(tt["center"], tt["radius"], fc="#6d7a88", ec="#333", lw=0.6, zorder=9))
        for ch in B["roof"]["chimneys"]:
            ax.add_patch(Rectangle((ch["center"][0] - 0.6, ch["center"][1] - 0.4), 1.2, 0.8, fc="#8d6e63", ec="k", lw=0.5, zorder=4))
        for d in B["roof"]["dormers"]:
            ax.plot(*d["center"], marker="^", ms=5, color="#f4d03f", mec="k", mew=0.4, zorder=5)
    rooms = [r for r in plan["rooms"] if r["level"] == lv]
    for r in rooms:
        poly(ax, r["polygon"], fc=MOD_COLOR.get(r["module"], "#eee"), ec="none", z=2)
    walls = [w for w in B["walls"] if w["level"] == lv]
    for w in walls:
        lw = {"exterior": 3.2, "interior": 1.2, "glass": 1.6, "parapet": 2.2, "virtual": 0.6, "weir": 2.4,
              "pool_wall": 2.0}[w["kind"]]
        col = {"glass": "#2e86c1", "virtual": "#999", "weir": "#f1c40f", "pool_wall": "#1b4f72"}.get(w["kind"], "#222")
        ls = ":" if w["kind"] == "virtual" else "-"
        ax.plot([w["p0"][0], w["p1"][0]], [w["p0"][1], w["p1"][1]], color=col, lw=lw, ls=ls, zorder=4,
                solid_capstyle="butt")
    wmap = {w["id"]: w for w in walls}
    for o in B["openings"]:
        w = wmap.get(o["wall"])
        if not w:
            continue
        a, b = wall_xy(w, o["center_offset"] - o["width"] / 2, o["center_offset"] + o["width"] / 2)
        if o["kind"] == "window":
            ax.plot([a[0], b[0]], [a[1], b[1]], color="#7fb3d5", lw=3.0, zorder=5, solid_capstyle="butt")
        else:
            ax.plot([a[0], b[0]], [a[1], b[1]], color="w", lw=3.6, zorder=5, solid_capstyle="butt")
            ax.plot([a[0], b[0]], [a[1], b[1]], color="#c0392b", lw=1.0, zorder=6)
    at = B["atrium"]
    ax.add_patch(Circle(at["center"], at["radius"], fc="none", ec="#2e86c1", lw=1.0, ls="--", zorder=6))
    st = B["stair"]
    ax.add_patch(Circle(st["center"], st["r_outer"], fc="#ffffffaa", ec="#2e86c1", lw=1.2, zorder=6))
    ax.add_patch(Circle(st["center"], st["r_inner"], fc="#f5b7b1", ec="#c0392b", lw=0.8, zorder=7))
    for k in range(0, 360, 18):
        a = math.radians(k)
        ax.plot([st["center"][0] + st["r_inner"] * math.cos(a), st["center"][0] + st["r_outer"] * math.cos(a)],
                [st["center"][1] + st["r_inner"] * math.sin(a), st["center"][1] + st["r_outer"] * math.sin(a)],
                color="#2e86c1", lw=0.4, zorder=6)
    el = B["elevator"]
    ax.add_patch(Rectangle((el["center"][0] - el["size"][0] / 2, el["center"][1] - el["size"][1] / 2),
                           el["size"][0], el["size"][1], fc="#d6eaf8", ec="#1b4f72", lw=1.2, zorder=7))
    T(ax, el["center"][0], el["center"][1], "电梯", 6, zorder=8)
    T(ax, st["center"][0], st["center"][1] - st["r_outer"] - 0.5, "玻璃旋转楼梯", 6, zorder=8, color="#1b4f72")
    if lv == "RF":
        rt = plan["rooftop"]
        poly(ax, rt["infinity_pool"]["polygon"], fc="#5dade2", ec="#1b4f72", lw=1.0, z=5)
        ip = rt["infinity_pool"]["polygon"]
        c = centroid(ip)
        T(ax, c[0], c[1] - 0.6, "屋顶无边泳池（26×5.8 m，水面 +10.75）", 8, zorder=8, color="w", weight="bold")
        e = rt["infinity_pool"]["infinity_edges"][0]
        ax.plot([e["p0"][0], e["p1"][0]], [e["p0"][1], e["p1"][1]], color="#f1c40f", lw=2.0, zorder=6)
        poly(ax, rt["infinity_pool"]["catch_deck"]["polygon"], fc="#aed6f1", ec="#1b4f72", lw=0.6, z=5)
        cdk = rt["infinity_pool"]["catch_deck"]
        T(ax, 0, 28.3, f"溢水堰 → 下沉接水台（+{cdk['deck_z']:.2f}）→ 低护栏（+{cdk['guard_top_z']:.2f}）→ 大花园", 7,
          zorder=8, color="#7d6608")
        poly(ax, rt["pergola"]["polygon"], fc="none", ec="#b7950b", lw=0.8, z=6, ls="--")
        fl = rt["pool_fence"]["line"]
        ax.plot([fl[0][0], fl[1][0]], [fl[0][1], fl[1][1]], color="#117864", lw=1.4, ls="-.", zorder=7)
        for cpt in rt["pergola"]["columns"]:
            ax.plot(*cpt, marker="s", ms=3.5, color="#7d6608", zorder=8)
    for b in B.get("balconies", []):
        if b["level"] == lv:
            poly(ax, b["polygon"], fc="#f9e79f", ec="#7d6608", lw=0.8, z=3)
            c = centroid(b["polygon"])
            T(ax, c[0], c[1], b["name_zh"], 6, zorder=8)
    for r in rooms:
        c = centroid(r["polygon"])
        if r["id"] == "F1_HALL":
            c = (0, 6.0)
        if r["id"] == "F2_GALLERY":
            c = (0, 5.8)
        if r["id"] == "RF_PAVILION":
            c = (0, 5.8)
        if r["id"] == "RF_POOLDECK":
            c = (-9.5, 18.9)
        T(ax, c[0], c[1], f"{r['name_zh']}\n{r['area_m2']:.0f} m²", 6.5, zorder=8)
    for p in plan["panoramas"]:
        if p["room"] != "outdoor" and any(r["id"] == p["room"] for r in rooms):
            ax.plot(p["pos"][0], p["pos"][1], marker="o", ms=4, color="#8e44ad", zorder=9)
            T(ax, p["pos"][0] + 0.6, p["pos"][1] + 0.5, p["id"], 5.5, color="#8e44ad", zorder=9, ha="left")
    if lv == "F1":
        T(ax, 0, -0.9, "正门（原点）", 7, color="#c0392b", zorder=9)
    leg = "图例：粗黑线=外墙  细黑线=内墙  蓝线=玻璃墙  红线=门  浅蓝=窗  紫点=360°全景点  虚线圆=中庭"
    T(ax, 0, -14.5, leg, 8, zorder=9)
    decorate(ax, title, 10, (18, -12.5), (33, 14), 3.0, 14, (0, -2.5))
    ax.set_xlim(-36, 38)
    ax.set_ylim(-16, 31)
    save(fig, name)


def draw_site():
    od = plan["outdoor"]
    fig, ax = plt.subplots(figsize=(16, 16))
    x0, y0, x1, y1 = plan["site"]["bounds"]
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#e8f3df", ec="none", zorder=0))
    ax.plot(*zip(*(od["perimeter"]["path"] + od["perimeter"]["path"][:1])), color="#7f8c8d", lw=2.4, zorder=2)
    for z in od["garden"]["zones"]:
        col = {"lawn": "#cde8b5", "maze": "#7dbb6a", "flower": "#f5c6d6", "grove": "#9fcf8c",
               "vegetable": "#d9c48a", "hedge": "#5e9e4f"}.get(z["kind"], "#cde8b5")
        poly(ax, z["polygon"], fc=col, ec="#5a7d4a", lw=0.4, z=1)
        c = centroid(z["polygon"])
        if z["id"] != "GZ_HEDGE":
            T(ax, c[0], c[1], z["name_zh"], 7, zorder=8)
    for p in od["paths"]:
        ax.plot(*zip(*p["centerline"]), color="#e5d3b3", lw=max(1.0, p["width"] * 0.9), zorder=3,
                solid_capstyle="round")
    ax.plot(*zip(*od["driveway"]["centerline"]), color="#c8b48c", lw=5.5, zorder=3, solid_capstyle="round")
    for br in od["driveway_branches"]:
        ax.plot(*zip(*br["centerline"]), color="#c8b48c", lw=5.5, zorder=3)
    for fb in od["flowerbeds"]:
        poly(ax, fb["polygon"], fc="#e59866", ec="#5a7d4a", lw=0.5, z=4)
    f = od["fountain"]
    ax.add_patch(Circle(f["center"], f["basin_radius"], fc="#85c1e9", ec="#1b4f72", lw=1.0, zorder=5))
    T(ax, f["center"][0], f["center"][1], "巴洛克\n三层喷泉", 7, zorder=8)
    poly(ax, od["parking"]["polygon"], fc="#d5d8dc", ec="#555", z=4)
    c = centroid(od["parking"]["polygon"])
    T(ax, c[0], c[1], f"停车场 {od['parking']['spaces']} 位", 7, zorder=8)
    poly(ax, od["garage"]["polygon"], fc="#aab7b8", ec="#333", z=4)
    c = centroid(od["garage"]["polygon"])
    T(ax, c[0], c[1], "车库 6 位\n（屋顶太阳能）", 7, zorder=8)
    poly(ax, od["playground"]["polygon"], fc="#f9e79f", ec="#b7950b", z=4)
    tr = od["coaster"]["track"]
    ax.plot([p[0] for p in tr] + [tr[0][0]], [p[1] for p in tr] + [tr[0][1]], color="#c0392b", lw=1.8, zorder=6)
    poly(ax, od["coaster"]["station"]["polygon"], fc="#c0392b", ec="k", lw=0.5, z=6)
    T(ax, -76, -63, f"小过山车\n（{od['coaster']['length_m']:.0f} m，最高 7.5 m）", 7, zorder=8)
    T(ax, -70, -30, "游乐场", 9, zorder=8, weight="bold")
    for it in od["playground"]["items"]:
        ax.plot(*it["location"], marker="s", ms=4, color="#7d6608", zorder=7)
    zoo = od["zoo"]
    poly(ax, zoo["polygon"], fc="#f0e6d2", ec="#7e5109", lw=1.0, z=4)
    for pd in zoo["paddocks"]:
        poly(ax, pd["polygon"], fc="#d4efc4", ec="#7e5109", lw=0.8, z=5)
        poly(ax, pd["shelter"]["polygon"], fc="#a04000", ec="k", lw=0.4, z=6)
        c = centroid(pd["polygon"])
        T(ax, c[0], c[1], f"{pd['animal_zh']}\n×{pd['count']}", 8, zorder=8)
    poly(ax, zoo["barn"]["polygon"], fc="#a04000", ec="k", lw=0.5, z=6)
    c = centroid(zoo["barn"]["polygon"])
    T(ax, c[0], c[1], "谷仓\n饲养小屋", 7, color="w", zorder=8)
    poly(ax, zoo["feeding_deck"]["polygon"], fc="#d7bde2", ec="k", lw=0.4, z=6)
    T(ax, -70, 110, "小动物园", 10, zorder=8, weight="bold")
    fp = od["fish_pool"]
    poly(ax, fp["fence"]["polygon"], fc="#eaf2f8", ec="#1b4f72", lw=0.6, z=4, ls="--")
    poly(ax, fp["polygon"], fc="#5dade2", ec="#1b4f72", lw=1.0, z=5)
    poly(ax, fp["aquarium"]["polygon"], fc="#1f618d", ec="#1b4f72", lw=1.0, z=5)
    T(ax, 0, 65, "有鱼的大泳池 30×14 m", 8, zorder=8, color="w", weight="bold")
    T(ax, 0, 74.3, "玻璃墙大鱼缸", 7, zorder=8, color="w")
    poly(ax, od["koi_pond"]["polygon"], fc="#76d7c4", ec="#117864", lw=1.0, z=5)
    T(ax, 52, 100, "锦鲤池", 8, zorder=8)
    poly(ax, B["footprint"], fc="#fdfefe", ec="#222", lw=1.2, z=6)
    for t in B["towers"]:
        if t["kind"] == "round":
            ax.add_patch(Circle(t["center"], t["radius"], fc="#5d6d7e", ec="k", lw=0.6, zorder=7))
        else:
            poly(ax, t["polygon"], fc="#5d6d7e", ec="k", lw=0.6, z=7)
    poly(ax, od["arrival_court"]["polygon"], fc="#e5d3b3", ec="#7d6608", lw=0.6, z=4)
    T(ax, 0, -12, "落客广场", 7, zorder=8)
    sr = od["service_road"]["centerline"]
    ax.plot([p[0] for p in sr], [p[1] for p in sr], color="#a1887f", lw=2.2, ls="--", zorder=3)
    T(ax, -118, -20, "服务车道", 7, zorder=8, color="#5d4037", rotation=90)
    for row in od["allee"]["rows"]:
        for p in row:
            ax.add_patch(Circle(p, 2.0, fc="#52be80", ec="#1e8449", lw=0.4, zorder=5))
    poly(ax, od["fish_pool"]["touch_pond"]["polygon"], fc="#a9dfbf", ec="#1b4f72", lw=0.8, z=5)
    poly(ax, od["fish_pool"]["cabana"]["polygon"], fc="#aab7b8", ec="#333", lw=0.6, z=5)
    poly(ax, od["zoo"]["feeding_deck"]["polygon"], fc="#d7bde2", ec="k", lw=0.4, z=6)
    T(ax, 0, 12, "城堡", 11, zorder=8, weight="bold")
    for e in od["extras"]:
        ax.plot(*e["location"], marker="*", ms=10, color="#d4ac0d", mec="k", mew=0.4, zorder=9)
        T(ax, e["location"][0] + 2, e["location"][1] - 3.5, e["name_zh"] + "★", 6.5, color="#7d6608", zorder=9,
          ha="left")
    g = od["gate"]
    ax.plot([g["center"][0] - g["width"] / 2, g["center"][0] + g["width"] / 2], [g["center"][1]] * 2,
            color="#111", lw=4, zorder=8)
    T(ax, 0, g["center"][1] + 4, "欧式大铁门", 9, zorder=9, weight="bold")
    for c in plan["cameras"]:
        if c["kind"] == "exterior":
            ax.plot(c["pos"][0], c["pos"][1], marker="^", ms=5, color="#1f618d", zorder=9)
            T(ax, c["pos"][0] + 1.5, c["pos"][1] + 1.5, c["id"], 6, color="#1f618d", zorder=9, ha="left")
    T(ax, 0, y0 - 30, "★=设计师加的   三角=效果图机位   白砖围墙+铸铁栏杆围合全庄园", 9, zorder=9)
    area = (x1 - x0) * (y1 - y0) / 10000
    decorate(ax, f"梦想城堡庄园 · 总平面图（{x1 - x0:.0f}×{y1 - y0:.0f} m，约 {area:.1f} 公顷）",
             50, (70, -128), (118, 100), 12, 45, (0, -116))
    ax.set_xlim(x0 - 6, x1 + 6)
    ax.set_ylim(y0 - 34, y1 + 6)
    save(fig, "总平面")


draw_site()
draw_level("F1", "一层平面图（地面 +0.15，层高 4.8 m）", "一层")
draw_level("F2", "二层平面图（地面 +4.95，层高 4.2 m）", "二层")
draw_level("RF", "屋顶平面图（平台 +10.35；正面和两翼为板岩坡屋顶）", "屋顶")
print("字体：", FONT)
print("已出：", sorted(p.name for p in OUTDIR.iterdir()))

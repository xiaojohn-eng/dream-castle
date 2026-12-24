#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""梦想城堡别墅 · master_plan.json 校验（v1）
全部通过退出码 0；有一条不过退出码 1，并逐条打印不过的项。
v1 新增：外窗与采光、≥2 部楼梯和疏散距离、屋顶 2 个出口、泳池构件高度、正背立面对称、过山车物理、
步行路线不穿车道、预算合计、机位视线、全景点间距、模块波次和依赖、规范数字（踏步、轿厢、鹿栏、锦鲤池浅滩）。
用法（在项目根下跑）：
  .venv-design/bin/python 00-设计/校验总图.py [master_plan.json 路径]
"""
import itertools
import json
import math
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "master_plan.json"
EPS_A = 0.05
FAILS, PASSES = [], []


def check(ok, name, detail=""):
    (PASSES if ok else FAILS).append(name + ("" if ok else f"：{detail}"))


def poly(pts):
    p = Polygon(pts)
    return p if p.is_valid else p.buffer(0)


plan = json.loads(PATH.read_text(encoding="utf-8"))
B = plan["building"]
OD = plan["outdoor"]
RT = plan["rooftop"]

# 1 字段 ---------------------------------------------------------------
TOP = ["version", "units", "axes", "site", "levels", "interfaces", "budget", "modules", "building", "rooms", "outdoor",
       "rooftop", "wishes", "cameras", "panoramas"]
SUB = {"site": ["bounds", "ground_z"],
       "building": ["footprint", "level_outlines", "towers", "exterior_wall_thickness", "walls", "openings", "atrium",
                    "stair", "elevator", "roof", "facade", "vertical_circulation"],
       "outdoor": ["perimeter", "gate", "driveway", "arrival_court", "service_road", "parking", "garage", "forecourt",
                   "fountain", "flowerbeds", "paths", "playground", "coaster", "zoo", "fish_pool", "koi_pond", "garden", "extras"],
       "rooftop": ["infinity_pool", "pool_fence", "pergola", "pool_house", "pavilion", "gate_deck"]}
ITEM = {"levels": ["id", "name_zh", "floor_z"],
        "modules": ["code", "name_zh", "wave", "depends", "zones", "rooms", "wishes", "tri_budget", "tri_budget_mobile",
                    "tex_sets", "tex_budget_mb", "web_mb", "first_screen_mb", "load_group", "style_zh", "must_zh", "refs",
                    "key_dims_zh", "check_cams"],
        "rooms": ["id", "level", "name_zh", "side", "polygon", "area_m2", "module", "wish_ids", "style_zh", "floor_finish", "notes_zh"],
        "wishes": ["id", "child_zh", "design_zh", "change", "why_zh", "modules", "rooms"],
        "cameras": ["id", "name_zh", "kind", "pos", "target", "lens_mm", "time"],
        "panoramas": ["id", "name_zh", "pos", "room", "links"]}
miss = [k for k in TOP if k not in plan]
for k, subs in SUB.items():
    miss += [f"{k}.{s}" for s in subs if s not in plan.get(k, {})]
for k, keys in ITEM.items():
    for i, it in enumerate(plan.get(k, [])):
        miss += [f"{k}[{it.get('id', it.get('code', i))}].{s}" for s in keys if s not in it]
miss += [f"stair.{s}" for s in ["kind", "center", "r_inner", "r_outer", "from", "to", "clockwise", "start_angle_deg", "deg_per_tread", "flights"] if s not in B["stair"]]
miss += [f"elevator.{s}" for s in ["center", "size", "car_size", "stops", "door_angle_deg"] if s not in B["elevator"]]
for t in B["towers"]:
    miss += [f"towers[{t.get('id')}].{s}" for s in ["id", "name_zh", "base_z", "wall_top_z", "roof"] if s not in t]
for w in B["walls"]:
    miss += [f"walls[{w.get('id')}].{s}" for s in ["id", "level", "p0", "p1", "thickness", "kind", "z"] if s not in w]
for o in B["openings"]:
    miss += [f"openings[{o.get('id')}].{s}" for s in ["id", "wall", "kind", "center_offset", "width", "height", "sill", "rooms", "name_zh", "shape"] if s not in o]
check(not miss, "1 字段齐全", "缺 " + "、".join(miss[:20]))
check(plan["version"] == "v1-定稿", "1b 版本号是 v1-定稿", plan["version"])
LEVEL_IDS = [lv["id"] for lv in plan["levels"]]
check(LEVEL_IDS == ["F1", "F2", "RF"], "1c 三个层")
MODS = {m["code"]: m for m in plan["modules"]}
check(15 <= len(MODS) <= 18, f"1d 建模块 {len(MODS)} 块（15~18）")
check(len(plan["interfaces"]) >= 5 and all("rule_zh" in x for x in plan["interfaces"]), "1e 约定面 interfaces 写全")

# 2 房间 --------------------------------------------------------------
rooms = plan["rooms"]
RP = {r["id"]: poly(r["polygon"]) for r in rooms}
RL = {r["id"]: r["level"] for r in rooms}
ids = [r["id"] for r in rooms]
check(len(ids) == len(set(ids)), "2a 房间 id 不重复")
OUTL = {k: poly(v) for k, v in B["level_outlines"].items()}
bad_ov, bad_out, bad_area = [], [], []
for lv in LEVEL_IDS:
    lr = [r for r in rooms if r["level"] == lv]
    for a, b in itertools.combinations(lr, 2):
        ov = RP[a["id"]].intersection(RP[b["id"]]).area
        if ov > EPS_A:
            bad_ov.append(f"{a['id']}×{b['id']} {ov:.2f}")
    for r in lr:
        out = RP[r["id"]].difference(OUTL[lv]).area
        if out > EPS_A:
            bad_out.append(f"{r['id']} 出界 {out:.2f}")
        if abs(RP[r["id"]].area - r["area_m2"]) > 0.5:
            bad_area.append(r["id"])
check(not bad_ov, "2b 同层房间互不重叠", "；".join(bad_ov[:10]))
check(not bad_out, "2c 房间都在本层外轮廓内", "；".join(bad_out[:10]))
check(not bad_area, "2d 房间面积和多边形一致", "、".join(bad_area))
for lv in ("F1", "F2"):
    a = sum(RP[r["id"]].area for r in rooms if r["level"] == lv)
    check(900 <= a <= 1400, f"2e {lv} 面积 {a:.0f} m²（900~1400）")
bm = [r["id"] for r in rooms if r["module"] not in MODS]
check(not bm, "2f 每个房间都归一个存在的模块", "、".join(bm))

# 3 墙门窗 ------------------------------------------------------------
walls = {w["id"]: w for w in B["walls"]}
wb = [w["id"] for w in walls.values() if math.dist(w["p0"], w["p1"]) < 0.05 or
      w["kind"] not in ("exterior", "interior", "glass", "parapet", "virtual", "weir", "pool_wall")]
check(not wb, "3a 墙段合法", "、".join(wb[:10]))
ob, by_wall = [], {}
for o in B["openings"]:
    w = walls.get(o["wall"])
    if not w:
        ob.append(f"{o['id']} 墙不存在")
        continue
    L = math.dist(w["p0"], w["p1"])
    if o["center_offset"] - o["width"] / 2 < -1e-6 or o["center_offset"] + o["width"] / 2 > L + 1e-6:
        ob.append(f"{o['id']} 超出墙")
    if sorted(o["rooms"]) != sorted(w["rooms"]):
        ob.append(f"{o['id']} 两侧房间和墙不符")
    by_wall.setdefault(o["wall"], []).append(o)
for wid, ops in by_wall.items():
    ops = sorted(ops, key=lambda o: o["center_offset"])
    for a, b in zip(ops, ops[1:]):
        if a["center_offset"] + a["width"] / 2 > b["center_offset"] - b["width"] / 2 + 1e-6:
            ob.append(f"{a['id']}×{b['id']} 重叠")
check(not ob, "3b 门窗落在墙上、互不重叠、两侧房间对得上", "；".join(ob[:10]))
DOOR_KINDS = {"door", "arch", "french_door", "glass_door", "open", "glass_wall"}
has_door = {r: 0 for r in ids}
for o in B["openings"]:
    if o["kind"] in DOOR_KINDS:
        for rid in o["rooms"]:
            if rid in has_door:
                has_door[rid] += 1
check(all(has_door.values()), "3c 每个房间至少一扇门", "、".join(r for r, n in has_door.items() if not n))


def opening_xy(o):
    w = walls[o["wall"]]
    (x0, y0), (x1, y1) = w["p0"], w["p1"]
    L = math.dist(w["p0"], w["p1"])
    return x0 + (x1 - x0) * o["center_offset"] / L, y0 + (y1 - y0) * o["center_offset"] / L


main = [o for o in B["openings"] if o["kind"] == "door" and "F1_FOYER" in o["rooms"] and "outside" in o["rooms"]]
check(any(math.hypot(*opening_xy(o)) < 0.01 for o in main), "3e 正门中心在原点")
adj = {r: set() for r in ids + ["outside"]}
for o in B["openings"]:
    if o["kind"] in DOOR_KINDS:
        a, b = o["rooms"]
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
for a, b in (("F1_HALL", "F2_GALLERY"), ("F2_GALLERY", "RF_PAVILION"), ("F1_STAIR_E", "F2_STAIR_E"),
             ("F1_STAIR_W", "F2_STAIR_W"), ("F2_GATE", "RF_GATE")):
    adj[a].add(b)
    adj[b].add(a)
seen, stack = {"outside"}, ["outside"]
while stack:
    for nb in adj.get(stack.pop(), ()):
        if nb not in seen:
            seen.add(nb)
            stack.append(nb)
check(all(r in seen for r in ids), "3f 从正门能走到每个房间", "、".join(r for r in ids if r not in seen))

# 4 愿望 --------------------------------------------------------------
wbad = [w["id"] for w in plan["wishes"] if not w["modules"] or any(m not in MODS for m in w["modules"])]
check(not wbad, f"4 每条愿望至少对应一个有效模块（{len(plan['wishes'])} 条）", "、".join(wbad))
check(all(r in RP for w in plan["wishes"] for r in w["rooms"]), "4b 愿望引用的房间都存在")

# 5 中庭楼梯电梯 + 规范 ---------------------------------------------------
at, st, el = B["atrium"], B["stair"], B["elevator"]
d_st = math.dist(st["center"], at["center"]) + st["r_outer"]
check(d_st <= at["radius"] + 1e-6, f"5a 楼梯在中庭内（外缘 {d_st:.2f} ≤ {at['radius']}）")
ex, ey = el["center"]
hw, hd = el["size"][0] / 2, el["size"][1] / 2
d_el = max(math.dist((ex + sx * hw, ey + sy * hd), at["center"]) for sx in (-1, 1) for sy in (-1, 1))
check(d_el <= at["radius"] + 1e-6, f"5b 电梯在中庭内（最远角 {d_el:.2f}）")
check(Point(st["center"]).buffer(st["r_outer"]).intersection(box(ex - hw, ey - hd, ex + hw, ey + hd)).area < 1e-6, "5c 楼梯电梯不相撞")
check(el["stops"] == ["F1", "F2", "RF"], "5d 电梯停一层、二层、屋顶")
tread = (st["r_inner"] + 0.25) * math.radians(st["deg_per_tread"])
check(tread >= 0.22, f"5e 旋转楼梯离内侧 0.25 m 处踏步深 {tread:.3f} ≥ 0.22（GB 50096 5.7.4）")
runs = [r for f in st["flights"] for r in f["runs"]]
check(max(runs) <= 18, f"5f 每段连续踏步 ≤18（最多 {max(runs)}）")
risers = [sum(f["runs"]) * f["riser_h"] for f in st["flights"]]
lz = {lv["id"]: lv["floor_z"] for lv in plan["levels"]}
check(abs(risers[0] - (lz["F2"] - lz["F1"])) < 0.05 and abs(risers[1] - (lz["RF"] - lz["F2"])) < 0.05, "5g 踏步高合起来等于层高")
car = el["car_size"][0] * el["car_size"][1]
check(car <= 1.6 + 1e-6 and min(el["car_size"]) >= 1.1 - 1e-6 and max(el["car_size"]) >= 1.4 - 1e-6,
      f"5h 家用电梯轿厢 {car:.2f} m² ≤1.6 且能进轮椅（GB/T 21739、GB 55019）")
check(at["rotunda_columns"].get("start_angle_deg", 0) % 90 != 0, "5i 柱环不落在正南北东西")

# 6 模块范围 ------------------------------------------------------------
zs = [(m["code"], i, poly(z["polygon"]), z["z"]) for m in plan["modules"] for i, z in enumerate(m["zones"])]
zbad = []
for (ma, ia, pa, za), (mb, ib, pb, zb) in itertools.combinations(zs, 2):
    if ma == mb or min(za[1], zb[1]) - max(za[0], zb[0]) <= 1e-6:
        continue
    if pa.intersects(pb):
        ov = pa.intersection(pb).area
        if ov > 0.1:
            zbad.append(f"{ma}#{ia}×{mb}#{ib} {ov:.1f}")
check(not zbad, f"6 各模块范围互不重叠（{len(zs)} 块）", "；".join(zbad[:10]))
site = box(*plan["site"]["bounds"])
check(all(p.difference(site).area <= 0.1 for c, i, p, z in zs), "6b 模块范围都在庄园内")
cover = unary_union([p for c, i, p, z in zs if z[0] <= 0.5])
check(abs(cover.area - site.area) < 5.0, f"6c 地面层模块铺满庄园（差 {site.area - cover.area:.1f} m²）")
wv = {}
for m in plan["modules"]:
    wv.setdefault(m["wave"], []).append(m["code"])
check(all(len(v) <= 5 for v in wv.values()), "6d 每个波次 ≤5 块", str(wv))
dbad = [f"{m['code']}->{d}" for m in plan["modules"] for d in m["depends"] if d not in MODS or MODS[d]["wave"] >= m["wave"]]
check(not dbad, "6e 依赖都在更早的波次", "、".join(dbad))
cb = [m["code"] for m in plan["modules"] if not 2 <= len(m["check_cams"]) <= 4]
check(not cb, "6f 每块 2~4 个检查图机位", "、".join(cb))
rb = []
for m in plan["modules"]:
    for ref in m["refs"]:
        p = ROOT / ref.split("（")[0]
        if not p.exists():
            rb.append(f"{m['code']}:{ref}")
check(not rb, "6g 说明书参考图路径都在盘上", "、".join(rb[:5]))

# 7 机位和全景点 ----------------------------------------------------------
site15 = site.buffer(15, join_style=2)
obst = [poly(OD["zoo"]["barn"]["polygon"]), poly(OD["garage"]["polygon"]), poly(OD["fish_pool"]["cabana"]["polygon"])]
castle = poly(B["footprint"])
cb = []
for c in plan["cameras"]:
    if not (site15.contains(Point(c["pos"][:2])) and site15.contains(Point(c["target"][:2]))):
        cb.append(f"{c['id']} 出界")
    if c["kind"] == "interior":
        lvl = max(lv["id"] for lv in plan["levels"] if lv["floor_z"] <= c["pos"][2]) if c["pos"][2] >= lz["F1"] else "F1"
        inside = [r for r in rooms if r["level"] == lvl and RP[r["id"]].contains(Point(c["pos"][:2]))]
        if not inside:
            cb.append(f"{c['id']} 不在 {lvl} 任何房间里")
        elif RP[inside[0]["id"]].exterior.distance(Point(c["pos"][:2])) < 0.8:
            cb.append(f"{c['id']} 离墙 <0.8")
    else:
        p0, p1 = c["pos"][:2], c["target"][:2]
        seg = LineString([p0, (p0[0] + (p1[0] - p0[0]) * 0.85, p0[1] + (p1[1] - p0[1]) * 0.85)])
        obs = list(obst)
        if not castle.buffer(3).contains(Point(p1)) and not castle.contains(Point(p0)):
            obs.append(castle)
        if any(seg.intersects(o) for o in obs if not o.contains(Point(p0))):
            cb.append(f"{c['id']} 视线被挡")
check(not cb and len(plan["cameras"]) >= 16, f"7a 机位 ≥16，都在庄园内（门外 ≤15 m），室内离墙 ≥0.8，室外视线不穿实体（{len(plan['cameras'])} 个）", "；".join(cb))
pb = []
P = {p["id"]: p for p in plan["panoramas"]}
for p in plan["panoramas"]:
    pt = Point(p["pos"][:2])
    if not site15.contains(pt):
        pb.append(f"{p['id']} 出界")
    if p["room"] != "outdoor":
        rp = RP.get(p["room"])
        if rp is None or not rp.contains(pt):
            pb.append(f"{p['id']} 不在 {p['room']}")
        elif rp.exterior.distance(pt) < 0.5:
            pb.append(f"{p['id']} 离墙 <0.5")
        else:
            base = lz[RL[p["room"]]]
            top = 10.0 if RL[p["room"]] == "RF" else 5.0
            if not (base + 0.5 <= p["pos"][2] <= base + top):
                pb.append(f"{p['id']} 高度不对")
    elif OUTL["F1"].contains(pt):
        pb.append(f"{p['id']} 标室外却在城堡里")
    for l in p["links"]:
        if l not in P or p["id"] not in P[l]["links"]:
            pb.append(f"{p['id']}->{l} 不双向")
        elif p["room"] == "outdoor" and P[l]["room"] == "outdoor" and math.dist(p["pos"][:2], P[l]["pos"][:2]) > 40:
            pb.append(f"{p['id']}->{l} 超 40 m")
seen, stack = {plan["panoramas"][0]["id"]}, [plan["panoramas"][0]["id"]]
while stack:
    for nb in P[stack.pop()]["links"]:
        if nb in P and nb not in seen:
            seen.add(nb)
            stack.append(nb)
if len(seen) != len(P):
    pb.append(f"有 {len(P) - len(seen)} 个点连不上")
check(not pb and len(P) >= 40, f"7b 全景点 ≥40、在房间内离墙 ≥0.5、互链双向、室外相邻 ≤40 m、全部连通（{len(P)} 个）", "；".join(pb[:10]))

# 8 过山车 -----------------------------------------------------------------
co = OD["coaster"]
tr, bank, segl = co["track"], co["bank_deg"], co["seg"]
n = len(tr)
check(len(bank) == n and len(segl) == n, "8a 轨道每点都有 bank_deg 和 seg")
pg = poly(OD["playground"]["polygon"])
check(all(pg.contains(Point(p[:2])) for p in tr), f"8b 轨道在游乐场内（{n} 点）")
check(pg.contains(LineString([p[:2] for p in tr] + [tr[0][:2]]).buffer(co["fence"]["offset_m"])), "8c 轨道外 2 m 围栏在游乐场内")


def kap(i):
    a, b_, c = tr[i - 1][:2], tr[i][:2], tr[(i + 1) % n][:2]
    A, Bv, C = math.dist(b_, c), math.dist(a, c), math.dist(a, b_)
    ar = abs((b_[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b_[1] - a[1]))
    return 0.0 if ar < 1e-9 else 2 * ar / (A * Bv * C)


K = [kap(i) for i in range(n)]
rmin = 1 / max(K)
check(rmin >= 4.0 - 1e-6, f"8d 最小转弯半径 {rmin:.2f} ≥4")
check(max(p[2] for p in tr) <= 8.0 and min(p[2] for p in tr) >= 0.5, "8e 最高 ≤8 m、最低 ≥0.5 m")
G, FR = 9.81, co.get("friction_equiv_grade", 0.015)
LV = co.get("lift_speed_mps", 2.0)
s = [0.0]
for i in range(1, n):
    s.append(s[-1] + math.dist(tr[i - 1], tr[i]))
r0 = next(i for i in range(n) if segl[i] == "run")
v = []
for i in range(n):
    if segl[i] == "station":
        v.append(1.5)
    elif segl[i] == "lift":
        v.append(LV)
    elif segl[i] == "run":
        v.append(math.sqrt(max(LV ** 2 + 2 * G * (tr[r0 - 1][2] - tr[i][2]) - 2 * G * FR * (s[i] - s[r0 - 1]), 0)))
    else:
        v.append(None)
br = [i for i in range(n) if segl[i] == "brake"]
for k, i in enumerate(br):
    v[i] = v[br[0] - 1] + (1.5 - v[br[0] - 1]) * k / max(len(br) - 1, 1)
lat_bad, ver_bad, slope_bad, spd_bad = [], [], [], []
for i in range(n):
    ip, inx = i - 1, (i + 1) % n
    ds1, ds2 = math.dist(tr[ip][:2], tr[i][:2]), math.dist(tr[i][:2], tr[inx][:2])
    a_lat = v[i] ** 2 * K[i]
    b = math.radians(bank[i])
    resid = abs(a_lat * math.cos(b) - G * math.sin(b)) / G
    if resid > 0.3:
        lat_bad.append(f"{i}:{resid:.2f}")
    slope1 = (tr[i][2] - tr[ip][2]) / max(ds1, 1e-6)
    slope2 = (tr[inx][2] - tr[i][2]) / max(ds2, 1e-6)
    kv = (slope2 - slope1) / max((ds1 + ds2) / 2, 1e-6)
    nz = (math.cos(b) + a_lat / G * math.sin(b)) + v[i] ** 2 * kv / G
    if segl[i] in ("run", "brake") and not 0.3 <= nz <= 2.2:
        ver_bad.append(f"{i}:{nz:.2f}")
    ang = math.degrees(math.atan(abs(slope2)))
    lim = 20 if segl[i] == "lift" else 32
    if ang > lim + 0.05:
        slope_bad.append(f"{i}:{ang:.1f}°")
    if segl[i] == "run" and v[i] < 3.0 - 0.01:
        spd_bad.append(f"{i}:{v[i]:.1f}")
check(not lat_bad, "8f 未被倾斜抵消的侧向 ≤0.3 g", "、".join(lat_bad[:8]))
check(not ver_bad, "8g 竖向 0.3~2.2 g", "、".join(ver_bad[:8]))
check(not slope_bad, "8h 提升坡 ≤20°、其余坡 ≤32°", "、".join(slope_bad[:8]))
check(not spd_bad, "8i 除提升、站台、刹车外车速 ≥3 m/s", "、".join(spd_bad[:8]))
clr = []
for i in range(n):
    for j in range(i + 1, n):
        sep = min(abs(s[i] - s[j]), s[-1] - abs(s[i] - s[j]))
        if sep > 10 and math.dist(tr[i][:2], tr[j][:2]) < 1.5 and abs(tr[i][2] - tr[j][2]) < 3.2:
            clr.append(f"{i}/{j}")
check(not clr, "8j 上下交叉处净空 ≥3.2 m", "、".join(clr[:8]))
blen = sum(math.dist(tr[i], tr[(i + 1) % n]) for i in br)
check(blen >= 14, f"8k 磁力刹车直道 {blen:.1f} m ≥14")
check(max(v) * 3.6 <= 45, f"8l 最快 {max(v) * 3.6:.0f} km/h（家庭款）")

# 9 室外 -----------------------------------------------------------------
items = {"停车场": OD["parking"]["polygon"], "车库": OD["garage"]["polygon"], "前庭": OD["forecourt"]["polygon"],
         "游乐场": OD["playground"]["polygon"], "动物园": OD["zoo"]["polygon"], "大泳池护栏": OD["fish_pool"]["fence"]["polygon"],
         "锦鲤池": OD["koi_pond"]["polygon"], "落客广场": OD["arrival_court"]["polygon"]}
check(all(site.contains(poly(v)) for v in items.values()), "9a 室外各项都在庄园内")
ib = [k for k, v in items.items() if poly(v).intersection(castle).area > 0.1]
ib += [f"{a}×{b}" for a, b in itertools.combinations(items, 2) if poly(items[a]).intersection(poly(items[b])).area > 0.1]
check(not ib, "9b 室外各项不压城堡、互不重叠", "、".join(ib))
zoo = poly(OD["zoo"]["polygon"])
pk = [pd["id"] for pd in OD["zoo"]["paddocks"] if not zoo.contains(poly(pd["polygon"])) or not poly(pd["polygon"]).contains(poly(pd["shelter"]["polygon"]))]
check(not pk, "9c 动物分区和棚舍都在动物园内", "、".join(pk))
txt = "".join(pd["animal_zh"] for pd in OD["zoo"]["paddocks"])
check(all(a in txt for a in ["羊驼", "梅花鹿", "兔子", "小猫", "小狗"]), "9d 孩子要的动物都有分区")
pdm = {pd["animal_zh"]: pd for pd in OD["zoo"]["paddocks"]}
check(pdm["梅花鹿"]["fence_h"] >= 2.4 and poly(pdm["羊驼"]["polygon"]).area >= 2000,
      f"9e 梅花鹿围栏 ≥2.4 m、羊驼 ≥2000 m²（{poly(pdm['羊驼']['polygon']).area:.0f}）")
check(pdm["兔子"].get("roof_net") and pdm["小猫"].get("roof_net"), "9f 兔子区和猫院加顶网")
check(sum(1 for g in OD["zoo"]["gates"] if g.get("double_gate")) >= 3, "9g 动物园 ≥3 道双重门（主门、猫狗门、服务车门）")
ks = OD["koi_pond"]["safety_shelf"]
check(ks["width"] >= 2.0 and ks["max_depth"] <= 0.5 and OD["koi_pond"]["bridge_rail_h"] >= 1.05,
      "9h 锦鲤池岸边 2 m 内水深 ≤0.5、桥栏 ≥1.05（GB 51192 5.3.3）")
fc = poly(OD["forecourt"]["polygon"])
check(fc.contains(Point(OD["fountain"]["center"]).buffer(OD["fountain"]["basin_radius"])), "9i 喷泉在前庭里")
fb = [b["id"] for b in OD["flowerbeds"] if not fc.contains(poly(b["polygon"])) or len(b.get("inner_paths", [])) < 2]
check(not fb and len(OD["flowerbeds"]) >= 4, f"9j 花坛 {len(OD['flowerbeds'])} 块在前庭里、每块 ≥2 条走得进去的小径", "、".join(fb))
drv = LineString(OD["driveway"]["centerline"]).buffer(OD["driveway"]["width"] / 2)
kid = [p for p in OD["paths"] if p.get("kid_route")]
kb = [p["zh"] for p in kid if LineString(p["centerline"]).buffer(p["width"] / 2, cap_style=2).intersection(drv).area > 0.01]
check(len(kid) >= 3 and not kb, f"9k 正门、前庭、游乐场之间的步行路线不穿车道（{len(kid)} 条）", "、".join(kb))
check(OD["playground"]["polygon"] and Point(OD["fountain"]["center"]).distance(pg) <= 45,
      f"9l 游乐场就在喷泉旁（距喷泉中心 {Point(OD['fountain']['center']).distance(pg):.0f} m）")

# 10 卧室、厕所、方位、老人房 ----------------------------------------------
beds = ["F2_MASTER", "F2_SISTER", "F2_GP1", "F2_GP2", "F2_KID", "F2_GUEST"]
check(all(b in RP and RP[b].centroid.x > 7 for b in beds), "10a 二楼右手（+X）6 间卧室")
for lv in LEVEL_IDS:
    wc = [r for r in ids if RL[r] == lv and any(k in r for k in ("WC", "BATH", "POOLHOUSE"))]
    check(len(wc) >= 1, f"10b {lv} 有厕所（{len(wc)} 处）")
side = {"F1_PLAY": "-", "F1_DINING": "+", "F1_KITCHEN": "+", "F2_PIANO": "-", "F2_ART": "-", "F2_RAIN": "-", "F2_STORE": "-"}
check(all((RP[k].centroid.x < 0) == (s_ == "-") for k, s_ in side.items()), "10c 左右手方位对")
edoor = (B["elevator"]["center"][0] + B["elevator"]["size"][0] / 2 + 0.1, B["elevator"]["center"][1])
gd = []
for g in ("F2_GP1", "F2_GP2"):
    ds = [math.dist(opening_xy(o), edoor) for o in B["openings"] if o["kind"] == "door" and g in o["rooms"] and "F2_GALLERY" in o["rooms"]]
    if not ds or min(ds) > 7.0:
        gd.append(g)
check(not gd, "10d 老人房门开在回廊上、离电梯门 ≤7 m", "、".join(gd))

# 11 外窗与采光（窗地比 ≥1/7） -------------------------------------------
LIVE = ["F2_GP1", "F2_GP2", "F2_GUEST", "F2_KID", "F2_MASTER", "F2_SISTER", "F1_LIVING", "F1_DINING", "F1_KITCHEN",
        "F1_PLAY", "F1_PETS", "F1_SUN", "F2_PIANO", "F2_ART", "F2_RAIN", "F2_CRAFT", "F2_REAR", "F2_FRONT_E", "F2_FRONT_W"]
GL = {"window", "french_door", "glass_wall", "glass_door"}
lb = []
for r in LIVE:
    ops = [o for o in B["openings"] if r in o["rooms"] and "outside" in o["rooms"] and o["kind"] in GL]
    area = sum(o["width"] * o["height"] for o in ops) + sum(x["area_m2"] for x in B.get("rooflights", []) if x["room"] == r)
    need = RP[r].area / 7
    if not ops or area < need - 0.05:
        lb.append(f"{r} {area:.1f}/{need:.1f}")
check(not lb, f"11 卧室和久留房间都有外窗，窗地比 ≥1/7（{len(LIVE)} 间）", "；".join(lb))

# 12 疏散 ------------------------------------------------------------------
vc = B["vertical_circulation"]
stairs = [x for x in vc if x["kind"] == "stair"]
for lv in ("F1", "F2"):
    k = sum(1 for x in stairs if lv in x["levels"] and x["id"] != "GATE_STAIR")
    check(k >= 2, f"12a {lv} 有 ≥2 部楼梯（{k} 部）")
k = sum(1 for x in stairs if "RF" in x["levels"])
check(k >= 2, f"12b 屋顶层 ≥2 个出口（{k} 个）")
eb = []
for bd in beds:
    for o in B["openings"]:
        if bd in o["rooms"] and o["kind"] == "door" and any(x in o["rooms"] for x in ("F2_GALLERY", "F2_CORR_E", "F2_PASS_S", "F2_PASS_N")):
            d = min(math.dist(opening_xy(o), x["entries"]["F2"]) for x in stairs if "F2" in x["entries"])
            if d > 20:
                eb.append(f"{bd} {d:.1f}")
check(not eb, "12c 每间卧室门到最近楼梯口 ≤20 m", "、".join(eb))
check(all(t.get("stair") for t in B["towers"] if t["id"].startswith("T_STAIR")), "12d 两座楼梯塔都有塔内楼梯数据")

# 13 屋顶泳池 ----------------------------------------------------------------
ip = RT["infinity_pool"]
check(ip["basin_bottom_z"] >= ip["structure_z"] + 0.3 - 1e-6, f"13a 池底板底 {ip['basin_bottom_z']} ≥ 结构板顶+0.3")
cd = ip["catch_deck"]
check(cd["deck_z"] < ip["water_z"] and cd["guard_top_z"] < ip["water_z"], "13b 溢水堰外的接水台和护栏顶面都低于水面")
check(cd["guard_top_z"] - cd["deck_z"] >= 1.1 - 1e-6,
      f"13h 接水台外护栏高出台面 {cd['guard_top_z'] - cd['deck_z']:.2f} m ≥1.1（GB 55031 6.6.1）")
weirs = [w for w in walls.values() if w["kind"] == "weir"]
check(weirs and all(abs(w["z"][1] - ip["water_z"]) < 1e-6 for w in weirs), "13c 溢水堰顶 = 水面")
edge_y = ip["infinity_edges"][0]["p0"][1]
pb2 = [w["id"] for w in walls.values() if w["level"] == "RF" and w["kind"] in ("parapet", "exterior") and
       min(w["p0"][1], w["p1"][1]) > edge_y - 0.01 and w["z"][1] >= ip["water_z"]]
check(not pb2, "13d 无边那一面没有高过水面的墙", "、".join(pb2))
check(RT["pool_fence"]["height"] >= 1.2 and all(g["latch_h"] >= 1.5 for g in RT["pool_fence"]["gates"]), "13e 屋顶泳池护栏 ≥1.2 m、门闩 ≥1.5 m")
check(poly(ip["polygon"]).difference(OUTL["RF"]).area < 0.05, "13f 泳池在屋顶轮廓内")
check(B["stair"].get("rf_child_lock") and B["elevator"].get("rf_child_lock"), "13g 楼梯和电梯到屋顶有儿童门禁")

# 14 正背立面对称 -------------------------------------------------------------
fac = {}
for o in B["openings"]:
    w = walls[o["wall"]]
    if "outside" not in o["rooms"] or w["level"] not in ("F1", "F2") or abs(w["p0"][1] - w["p1"][1]) > 1e-6:
        continue
    y = w["p0"][1]
    side_ = "front" if y <= 1e-6 else ("back" if abs(y - 25) < 1e-6 else None)
    if side_:
        x, _ = opening_xy(o)
        fac.setdefault((side_, w["level"]), []).append((round(x, 2), o["kind"], o["width"], o["height"], o["sill"]))
sb = []
for key, ops in fac.items():
    pos = sorted((abs(x), k, w, h, s_) for x, k, w, h, s_ in ops if x > 0.05)
    neg = sorted((abs(x), k, w, h, s_) for x, k, w, h, s_ in ops if x < -0.05)
    if pos != neg:
        sb.append(f"{key} 左右不对称")
for side_ in ("front", "back"):
    xs1 = sorted({abs(x) for x, *_ in fac.get((side_, "F1"), [])})
    xs2 = sorted({abs(x) for x, *_ in fac.get((side_, "F2"), [])})
    if len(xs1) != len(xs2) or any(abs(a - b) > 0.1 for a, b in zip(xs1, xs2)):
        sb.append(f"{side_} 上下层窗轴不对位 {xs1} / {xs2}")
check(not sb and fac, "14 正立面、背立面左右镜像，上下层窗中心对位", "；".join(sb))

# 15 预算 -----------------------------------------------------------------
bg = plan["budget"]
tri = sum(m["tri_budget"] for m in plan["modules"])
mob = sum(m["tri_budget_mobile"] for m in plan["modules"])
tex = sum(m["tex_sets"] for m in plan["modules"])
check(tri <= bg["desktop_tri_max"], f"15a 桌面三角形合计 {tri:,} ≤ {bg['desktop_tri_max']:,}")
check(mob <= bg["mobile_tri_max"], f"15b 手机合计 {mob:,} ≤ {bg['mobile_tri_max']:,}")
check(tex <= bg["tex_sets_max"], f"15c 贴图 {tex} 套 ≤ {bg['tex_sets_max']}")
first = sum(m["first_screen_mb"] for m in plan["modules"])
outd = sum(m["web_mb"] for m in plan["modules"] if m["load_group"] == "outdoor")
shared = sum(m["web_mb"] for m in plan["modules"] if m["load_group"] == "shared")
f1 = sum(m["web_mb"] for m in plan["modules"] if m["load_group"] == "F1") + shared
f2 = sum(m["web_mb"] for m in plan["modules"] if m["load_group"] == "F2") + shared
check(first <= bg["first_screen_mb_max"] + 1e-6, f"15d 首屏 {first:.2f} MB ≤ {bg['first_screen_mb_max']}")
check(outd <= bg["outdoor_mb_max"] + 1e-6, f"15e 整个室外 {outd:.1f} MB ≤ {bg['outdoor_mb_max']}")
check(max(f1, f2) <= bg["per_level_mb_max"] + 1e-6, f"15f 每层室内 一层 {f1:.1f} / 二层 {f2:.1f} MB ≤ {bg['per_level_mb_max']}")
check(all(m["tex_budget_mb"] <= m["web_mb"] for m in plan["modules"]), "15g 每块贴图下载 ≤ 本块网页下载")

print(f"校验 {PATH.name}（version {plan['version']}）")
for p in PASSES:
    print("  过  ", p)
for f in FAILS:
    print("  不过", f)
print(f"合计：过 {len(PASSES)} 项，不过 {len(FAILS)} 项")
sys.exit(1 if FAILS else 0)

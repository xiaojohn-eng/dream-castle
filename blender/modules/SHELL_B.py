# -*- coding: utf-8 -*-
"""
SHELL_B.py —— 梦想城堡别墅 · 外壳·屋顶门窗线脚（第 2 波）

跑法（路径有空格，一律加引号）：
  python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SHELL_B.py" -- --lod near    # 高精版 SHELL_B.blend + 对齐检查 + 检查图
  python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SHELL_B.py" -- --lod far     # 网页桌面版 SHELL_B.glb
  python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/SHELL_B.py" -- --lod mobile  # 手机版 SHELL_B-手机.glb

做的东西：四块 55° 板岩陡坡（近景锯齿瓦层）、屋脊和斜脊、金色尖饰、8 个老虎窗、6 座高烟囱、3 条檐沟和落水管；
四座角塔和两座楼梯塔的托架环和尖顶、门楼塔四个小角塔尖顶、角塔上段窗；十二生肖大钟；
200 个洞口里除了虚洞和月洞门以外的全部门窗框扇、十字石棂、窗套、二层窗外铁艺护栏；3 个阳台和牛腿；
基座、腰线、檐口（带齿饰）、门楼塔墙角石和塔顶线脚。
改动照做：E1（窗台从完成面量，plan 已算 bottom_center）、E3/E10（楼梯塔墙按 0.3 读）、E6（小角塔尖顶 20.0 起、托架环归本块）、E7（越界留 0.5 m 外凸余量）。
"""
import os
import sys
import math
import json
import time
import hashlib

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
from mathutils import Vector, Matrix   # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402
import parts    # noqa: E402

CODE = "SHELL_B"
NAME_ZH = "外壳·屋顶门窗线脚"
P = "SHELL_B_"
OUT = os.path.join(ROOT, "blender", "out")
WORK = os.path.join(OUT, "_SHELL_B")

STONE = "石灰岩_光面"
SLATE = "板岩瓦_蓝灰"
GOLD = "金属_金色_亮"
IRON = "铸铁_黑"
WOOD = "胡桃木_深"
BRASS = "黄铜_拉丝"
STEEL = "漆金属_黑"
GLASS = "玻璃_清"
PAINT_W = "漆_白_半光"

STAIR_T = 0.3                                   # 改动/E10：楼梯塔墙厚 0.3（外皮半径 2.5，中线不动）
STAIR_C = [(26.7, 12.0), (-26.7, 12.0)]
RV_STAIR = (2.35 * math.cos(math.radians(15)) + STAIR_T / 2) / math.cos(math.radians(15))   # 12 边外皮顶点半径
RV_CORNER = 3.806                               # 16 边角塔外皮顶点半径（= footprint）
EAVE_Z = 9.15
REP = dict(notes=[], skipped=[], deviations=[], counts={})


def note(s):
    REP["notes"].append(s)
    kit.log(s)


def lead():
    return mat.paint("#5F656B", 0.42, name="铅皮_灰", metallic=0.6)


# =========================================================================== 小工具
def L2W(O, yaw_deg, lx, ly, lz):
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    return (O[0] + c * lx - s * ly, O[1] + s * lx + c * ly, O[2] + lz)


def bm_boxes(boxes, bm=None):
    """boxes=[(中心xyz, 尺寸xyz, 绕Z度)] -> bmesh。"""
    bm = bm or bmesh.new()
    for c, s, yaw in boxes:
        M = Matrix.Translation(Vector(c)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ \
            Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    return bm


def boxes_obj(name, boxes, m, bevel=0.0, role="trim", **tags):
    o = kit._from_bm(name, bm_boxes(boxes), None, (0, 0, 0), None, m)
    if bevel > 0:
        kit.bevel(o, bevel, 1)
        kit.apply_modifiers(o)
    kit.tag(o, role=role, **tags)
    return o


def plate_xz(outer, y0, y1, m, name, holes=None):
    """立面板：outer=[(x,z)…]，厚度占 y0..y1（构件本地，-Y 朝外）。"""
    o = kit.extrude_polygon(outer, -y1, -y0, m, name, holes=holes)
    me = o.data
    me.transform(Matrix.Translation(o.location))
    me.transform(Matrix.Rotation(math.radians(90.0), 4, "X"))
    o.location = (0, 0, 0)
    kit.uv_world_box(o)
    return o


def join(objs, name):
    objs = [o for o in objs if o is not None]
    vl = bpy.context.view_layer
    vl.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            o.modifiers.clear()
            o.data = me
    base = objs[0]
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=base, object=base, selected_objects=objs,
                                       selected_editable_objects=objs):
            bpy.ops.object.join()
    me = base.data
    me.transform(base.matrix_basis)
    base.matrix_basis = Matrix.Identity(4)
    base.name = name
    me.name = name
    if me.uv_layers:
        uv = me.uv_layers.get("UVMap") or me.uv_layers[0]
        me.uv_layers.active = uv
        uv.active_render = True
    return base


_MC = {}


def comp(key, builder, name, loc, rot_deg, role, **tags):
    """本脚本自己的构件：按 key 缓存网格（同参数 = 链接复制 = 网页实例）。builder() 在原点建好返回一个物体。"""
    me = _MC.get(key)
    if me is None:
        o = builder()
        kit.apply_modifiers(o)
        _MC[key] = o.data
        o.name = name
    else:
        o = bpy.data.objects.new(name, me)
        kit._coll(None).objects.link(o)
    o.location = Vector(loc)
    o.rotation_euler = kit._rot(rot_deg)
    kit.tag(o, role=role, **tags)
    return o


def clip_poly(poly, axis_fn, lo, hi):
    """凸/凹多边形按 lo <= f(p) <= hi 裁（Sutherland–Hodgman 两刀）。poly=[(u,v)]，axis_fn 取比较值。"""
    def cut(pts, keep):
        out = []
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            ka, kb = keep(a), keep(b)
            if ka >= 0:
                out.append(a)
            if (ka >= 0) != (kb >= 0):
                t = ka / (ka - kb)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        return out
    pts = cut(poly, lambda p: axis_fn(p) - lo)
    if len(pts) < 3:
        return []
    pts = cut(pts, lambda p: hi - axis_fn(p))
    return pts if len(pts) >= 3 else []


# =========================================================================== 外皮多边形、周长切段
def skin_poly():
    """城堡外皮：footprint（角塔已是外皮），楼梯塔弧段按改动 墙厚 0.3 重算到外皮半径 2.505。"""
    out = []
    for p in plan.building()["footprint"]:
        q = (float(p[0]), float(p[1]))
        for c in STAIR_C:
            d = math.dist(q, c)
            if 2.0 < d < 2.8 and abs(q[0]) > 24.35:
                q = (c[0] + (q[0] - c[0]) * RV_STAIR / d, c[1] + (q[1] - c[1]) * RV_STAIR / d)
        if out and math.dist(out[-1], q) < 0.06:
            continue
        out.append(q)
    if math.dist(out[0], out[-1]) < 0.06:
        out.pop()
    return out


class Perim:
    def __init__(self, poly):
        self.P = [Vector(p) for p in poly]
        n = len(self.P)
        self.n = n
        self.L = [(self.P[(i + 1) % n] - self.P[i]).length for i in range(n)]
        self.cum = [0.0]
        for x in self.L:
            self.cum.append(self.cum[-1] + x)
        self.total = self.cum[-1]

    def at(self, s):
        s %= self.total
        for i in range(self.n):
            if s <= self.cum[i + 1] + 1e-9:
                t = (s - self.cum[i]) / max(self.L[i], 1e-9)
                return self.P[i].lerp(self.P[(i + 1) % self.n], t)
        return self.P[0].copy()

    def project(self, xy):
        q = Vector(xy)
        best = None
        for i in range(self.n):
            a, b = self.P[i], self.P[(i + 1) % self.n]
            d = b - a
            t = max(0.0, min(1.0, (q - a).dot(d) / max(d.length_squared, 1e-12)))
            dist = (a + d * t - q).length
            if best is None or dist < best[0]:
                best = (dist, self.cum[i] + t * self.L[i])
        return best[1], best[0]

    def runs(self, cuts):
        """去掉 cuts=[(s0,s1)] 后剩下的开口折线 [[Vector2]…]；没有切口返回 None（整圈闭合）。"""
        T = self.total
        segs = []
        for a, b in cuts:
            a0 = a % T
            w = b - a
            if a0 + w > T:
                segs += [(a0, T), (0.0, a0 + w - T)]
            else:
                segs.append((a0, a0 + w))
        if not segs:
            return None
        segs.sort()
        merged = [list(segs[0])]
        for a, b in segs[1:]:
            if a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        keeps = []
        for i in range(len(merged)):
            a = merged[i][1]
            b = merged[(i + 1) % len(merged)][0] + (T if i == len(merged) - 1 else 0.0)
            if b - a > 0.05:
                keeps.append((a, b))
        out = []
        for a, b in keeps:
            pts = [self.at(a)]
            for k in range(2 * self.n):
                pos = self.cum[k % self.n] + (T if k >= self.n else 0.0)
                if a + 1e-6 < pos < b - 1e-6:
                    pts.append(self.P[k % self.n].copy())
            pts.append(self.at(b))
            out.append(pts)
        return out


# =========================================================================== 洞口小工具
def outside_room(r):
    return r is None or str(r).startswith("RF_DECK") or r == "RF_POOLDECK"


def ext_side(op):
    sr = op.get("side_rooms") or {}
    if outside_room(sr.get("right")) and not outside_room(sr.get("left")):
        return "right"
    if outside_room(sr.get("left")) and not outside_room(sr.get("right")):
        return "left"
    return "right"


def on_stair_tower(op):
    w = plan.wall(op["wall"])
    mx, my = (w["p0"][0] + w["p1"][0]) / 2, (w["p0"][1] + w["p1"][1]) / 2
    return any(math.dist((mx, my), c) < 2.8 for c in STAIR_C)


def wall_t(op):
    return STAIR_T if on_stair_tower(op) else float(op["wall_thickness"])


def placement(op, side=None):
    side = side or ext_side(op)
    n = Vector((op["normal"][0], op["normal"][1], 0.0))
    ne = -n if side == "right" else n
    t = wall_t(op)
    bc = op["bottom_center"]
    loc = (bc[0] + ne.x * t / 2, bc[1] + ne.y * t / 2, bc[2])
    return loc, parts.yaw_for_outward(ne.x, ne.y), ne, t


# =========================================================================== v2 补丁：改动、E22 盲窗填块
WALL_STONE = "石灰岩_米白"                      # 填块内外都是石面，用外墙同一套石材
STRIP_OPS = ("OF1_009", "OF1_021", "OF1_020")
STRIP_GAP = 0.5                                 # 窗外皮到楼梯塔外皮净距 < 0.5 m 的那一条算被挡
STRIP_MIN = 0.1                                 # 被挡的条再窄也至少封 0.1 m（留一条看得清的石边）


def stair_skin(c):
    return [(c[0] + RV_STAIR * math.cos(math.radians(30 * k)), c[1] + RV_STAIR * math.sin(math.radians(30 * k)))
            for k in range(12)]


def ray_poly(o, d, poly):
    """平面射线 o + t·d（t>0）打多边形各边，返回最近的 t；没打到返回 None。"""
    best = None
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        wx, wy = a[0] - o[0], a[1] - o[1]
        t = (wx * ey - wy * ex) / den
        u = (wx * d[1] - wy * d[0]) / den
        if t > 1e-6 and -1e-9 <= u <= 1 + 1e-9:
            best = t if best is None else min(best, t)
    return best


def strip_info(op):
    """沿窗宽每 1 cm 从窗外皮往外打射线，到楼梯塔外皮 < 0.5 m 的算被挡。返回封宽和在构件本地 x 的哪一侧。"""
    loc, rot, ne, t = placement(op)
    W = float(op["width"])
    polys = [stair_skin(c) for c in STAIR_C]
    blocked = []
    n = int(round(W / 0.01))
    for i in range(n + 1):
        x = -W / 2 + W * i / n
        p = L2W(loc, rot, x, 0, 0)
        q = L2W(loc, rot, x, -1, 0)
        ts = [ray_poly(p, (q[0] - p[0], q[1] - p[1]), pl) for pl in polys]
        ts = [v for v in ts if v is not None]
        if ts and min(ts) < STRIP_GAP:
            blocked.append(x)
    if not blocked:
        return None
    side = 1 if sum(blocked) > 0 else -1
    raw = (W / 2 - min(blocked)) if side > 0 else (max(blocked) + W / 2)
    return dict(sw=round(max(raw, STRIP_MIN), 3), raw=round(raw, 3), side=side, loc=loc, rot=rot, t=t)


def seal_strip(op, si, tags):
    """封被挡的那一条（同墙厚石块，内外石面），返回露出部分的 (宽, 构件原点)。"""
    W, H = float(op["width"]), float(op["height"])
    sw, side, loc, rot, t = si["sw"], si["side"], si["loc"], si["rot"], si["t"]
    c = L2W(loc, rot, side * (W / 2 - sw / 2), t / 2, H / 2)
    COLL_BOXES.append((c, (sw, t, H), rot))
    boxes_obj(P + "盲窗填块_" + op["id"], [(c, (sw, t, H), rot)], WALL_STONE, role="wall",
              label_zh="盲窗填块（改动）", x_opening=op["id"], room=tags.get("room"))
    REP.setdefault("patch", []).append(dict(id=op["id"], what="封楼梯塔挡住的一条", sealed_w=sw, measured_w=si["raw"],
                                             sealed_h=H, wall_t=t, frame_w=round(W - sw, 3)))
    return W - sw, L2W(loc, rot, -side * sw / 2, 0, 0)


# =========================================================================== v3 补丁：气窗、防撞条、限位器
VENT_OPS = ("OF1_016", "OF1_017", "OF1_018", "OF1_020")        # 3.55 加气窗横档，3.55–3.75 背漆磨砂气窗板
VENT_Z = 3.55
BAND_ROOMS_WIN = ("F1_SUN",)                                    # 阳光房大窗
BAND_Z = ((0.90, 1.00), (1.45, 1.55))                           # 离完成面 0.9–1.0、1.4–1.6 各一道
LIMIT_ROOMS = ("F2_KID", "F2_KID_BATH", "F2_KID_TOWER")         # 孩子房三间 + 妹妹房 OF2_127
LIMIT_OPS = ("OF2_127",)
LIMIT_SILL_V4 = 0.9                                             # v4：二层窗台 <0.9 的能开窗全加
LIMIT_ROOMS_V4 = ("F2_MASTER_TOWER",)                           # v4：东北塔圆浴室，浴缸在窗下


def vent_mat():
    return mat.paint("#D8DDDF", 0.45, name="背漆磨砂玻璃")


def band_mat():
    return mat.paint("#F3F6F6", 0.55, name="防撞贴_磨砂白")


def vent_window(w, h, t, base_z):
    """castle_window 上加气窗：横档中心在 3.55（高 0.06），上面到窗框内顶装背漆磨砂玻璃板（贴在玻璃外侧，竖棂照样穿过）。"""
    fd = min(0.12, t * 0.4)
    gy = fd + 0.035
    fw = 0.07
    zt = VENT_Z - base_z
    top = h - fw

    def b():
        o1 = boxes_obj("气窗横档", [((0, gy, zt), (w - 2 * fw, 0.063, 0.06), 0)], PAINT_W)
        o2 = boxes_obj("气窗板", [((0, gy - 0.012, (zt + 0.03 + top) / 2), (w - 2 * fw, 0.012, top - zt - 0.03), 0)],
                       vent_mat())
        return join([o1, o2], "气窗")
    return b, ("vent", round(w, 3), round(h, 3), round(t, 3), round(base_z, 3))


def band_comp(kind, w, h, t, z_off):
    """防撞条：一层玻璃上两道磨砂白条，贴玻璃外侧。kind 定玻璃面位置；z_off = 构件原点离完成面的高（窗是 0.6）。"""
    if kind == "french":
        y, wi = min(0.12, t * 0.4) + 0.04 - 0.009, w - 0.16
    elif kind == "gdoor":
        y, wi = t / 2 - 0.009, w - 0.1
    else:                                                      # castle_window
        y, wi = min(0.12, t * 0.4) + 0.035 - 0.009, w - 0.14

    def b():
        bx = [((0, y, (z0 + z1) / 2 - z_off), (wi, 0.003, z1 - z0), 0) for z0, z1 in BAND_Z]
        return boxes_obj("防撞条", bx, band_mat(), role="glass")
    return b, ("band", kind, round(w, 3), round(h, 3), round(t, 3), round(z_off, 3))


def restrictor(w, h, t):
    """窗扇开启限位器（开 ≤10 cm）：两扇各一个，装在窗框里侧靠两边立框，底座 + 撑杆 + 止挡，黄铜。"""
    fd = min(0.12, t * 0.4)
    yi = fd + 0.07
    zr = min(1.05, 0.45 * h)

    def b():
        bx = []
        for s in (-1, 1):
            x = s * (w / 2 - 0.11)
            bx += [((x, yi + 0.005, zr), (0.03, 0.01, 0.09), 0), ((x, yi + 0.06, zr), (0.014, 0.11, 0.014), 0),
                   ((x, yi + 0.115, zr), (0.03, 0.02, 0.03), 0)]
        return boxes_obj("限位器", bx, BRASS, role="window")
    return b, ("limit", round(w, 3), round(h, 3), round(t, 3))


# =========================================================================== 自己的门窗构件
def stone_cross(w, h, t):
    """十字石棂：一竖一横石条，装在窗框外侧（墙外皮往里 0.015..fd），和 castle_window 的竖棂、横档对齐。"""
    fd = min(0.12, t * 0.4)
    tz = h - 0.55

    def b():
        arm = (w - 0.01 - 0.14) / 2
        bx = [((0, (0.015 + fd) / 2, h / 2), (0.14, fd - 0.015, h - 0.01), 0)] + \
             [((sx * (0.07 + arm / 2), (0.015 + fd) / 2, tz), (arm, fd - 0.015, 0.14), 0) for sx in (-1, 1)]
        o = boxes_obj("石棂", bx, STONE)
        if PL == "near":
            kit.bevel(o, 0.012, 2)
        flower = [(0.095 * math.cos(math.pi * i / 8) * (1 if i % 2 == 0 else 0.72),
                   tz + 0.095 * math.sin(math.pi * i / 8) * (1 if i % 2 == 0 else 0.72)) for i in range(16)]
        boss = [(0.034 * math.cos(math.pi * i / 4), tz + 0.034 * math.sin(math.pi * i / 4)) for i in range(8)]
        return join([o, plate_xz(flower, -0.006, 0.02, STONE, "石花"), plate_xz(boss, -0.022, -0.006, STONE, "石花心")],
                    "石棂")
    return b, ("cross", round(w, 3), round(h, 3), round(t, 3), PL)


def mobile_window(w, h, t, arch, frosted):
    """手机版外窗（约 120 面）：平石窗套 + 白窗框 + 玻璃 + 窗台石，宽窗加十字石棂。"""
    shape = "arch" if arch else "rect"

    def b():
        fd = min(0.12, t * 0.4)
        W = w + 0.36
        outer = kit.arch_outline(W, h + 0.18, 6, shape, 0.0)
        inner = kit.arch_outline(w, h, 6, shape, 0.0)
        u = [(-W / 2, 0)] + outer[1:-1] + [(W / 2, 0), (w / 2, 0)] + list(reversed(inner[1:-1])) + [(-w / 2, 0)]
        objs = [plate_xz(u, -0.05, 0.0, STONE, "窗套")]
        inner2 = kit.arch_outline(w - 0.14, h - 0.14, 6, shape, 0.07)
        objs.append(plate_xz(inner, fd, fd + 0.07, PAINT_W, "窗框", holes=[inner2]))
        objs.append(plate_xz(inner2, fd + 0.029, fd + 0.041, "玻璃_磨砂" if frosted else GLASS, "玻璃"))
        bx = [((0, (fd - 0.08) / 2, -0.035), (w + 0.22, fd + 0.08, 0.09), 0)]
        if w >= 1.45 and h >= 2.5 and not arch:
            arm = (w - 0.01 - 0.14) / 2
            bx += [((0, (0.015 + fd) / 2, h / 2), (0.14, fd - 0.015, h - 0.01), 0)] + \
                  [((sx * (0.07 + arm / 2), (0.015 + fd) / 2, h - 0.55), (arm, fd - 0.015, 0.14), 0) for sx in (-1, 1)]
        objs.append(boxes_obj("窗台石棂", bx, STONE))
        return join(objs, "手机窗")
    return b, ("mwin", round(w, 3), round(h, 3), round(t, 3), arch, bool(frosted))


def small_pediment(w, h):
    """二层窗「平顶+小山花」：窗楣上加一个扁三角山花（顶到 9.12，不碰 9.15 起的檐口）。"""
    L = w / 2 + 0.26
    z0 = h + 0.365
    rise = 0.2

    def b():
        o1 = plate_xz([(-L, z0), (L, z0), (0, z0 + rise)], -0.1, 0.0, STONE, "山花板")
        o2 = kit.sweep([(-L - 0.04, -0.005, z0 - 0.01), (0, -0.005, z0 + rise + 0.03), (L + 0.04, -0.005, z0 - 0.01)],
                       parts.profile("窗楣", 0.32, PL), mat=STONE, name="山花斜檐", smooth_deg=35)
        return join([o1, o2], "小山花")
    return b, ("ped", round(w, 3), round(h, 3), PL)


# 窄门收门框（只收框，墙洞不动），让看得见的净宽 ≥0.80；默认框宽 0.09
NARROW_FW = {"OF1_031": 0.025, "OF1_033": 0.025, "ORF_191": 0.075}


def wood_door(w, h, arch, nleaf, t, leaf_m, rich, fw=0.09):
    """实木门（城堡正门、楼梯塔逃生门、门楼塔顶门、更衣间门）：门框 + 1/2 扇门扇随洞口外形（拱形也行）。
    rich=True：凸镶板、铁艺长铰链、门钉、金色门环（正门）。原点 = 洞口底边中点、墙外皮，-Y 朝外。"""
    shape = "arch" if arch else "rect"
    seg = 16 if PL == "near" else 8

    def b():
        fd = min(0.2, t * 0.4)
        objs = []
        outer = kit.arch_outline(w, h, seg, shape, 0.0)
        inner = kit.arch_outline(w - 2 * fw, h - fw, seg, shape, 0.0)
        inner = [(x, max(z, 0.0)) for x, z in inner]
        u = [(-w / 2, 0)] + outer[1:-1] + [(w / 2, 0), ((w - 2 * fw) / 2, 0)] + list(reversed(inner[1:-1])) + \
            [(-(w - 2 * fw) / 2, 0)]
        objs.append(plate_xz(u, fd - 0.02, fd + 0.12, leaf_m, "门框"))
        wi = w - 2 * fw
        gap = 0.004
        for i in range(nleaf):
            n0 = len(objs)
            if nleaf == 1:
                lo, hi = -wi / 2 + gap, wi / 2 - gap
            else:
                lo, hi = (-wi / 2 + gap, -gap) if i == 0 else (gap, wi / 2 - gap)
            poly = clip_poly(inner, lambda p: p[0], lo, hi)
            poly = [(x, max(z, 0.01)) for x, z in poly]
            leaf = plate_xz(poly, fd, fd + 0.08, leaf_m, "门扇")
            objs.append(leaf)
            cx = (lo + hi) / 2
            lw = hi - lo
            top = max(z for _, z in poly)
            if rich:
                spring = (h - fw) - (wi / 2 if arch else 0.0)
                for z0, z1 in ((0.3, spring * 0.42), (spring * 0.42 + 0.18, spring - 0.15)):
                    if z1 - z0 > 0.2:
                        objs.append(boxes_obj("镶板", [((cx, fd - 0.012, (z0 + z1) / 2), (lw - 0.26, 0.025, z1 - z0), 0)],
                                              leaf_m, bevel=0.01 if PL == "near" else 0))
                for z in (0.45, spring * 0.5, spring - 0.35):
                    objs.append(boxes_obj("铰链条", [((cx - (lw * 0.06 if i == 0 else -lw * 0.06), fd - 0.03, z),
                                                     (lw * 0.86, 0.014, 0.055), 0)], IRON))
                if PL == "near":
                    stud = []
                    for zz in range(5):
                        z = 0.7 + zz * (spring - 1.2) / 4
                        for xx in (-1, 1):
                            stud.append(((cx + xx * (lw / 2 - 0.22), fd - 0.03, z), (0.035, 0.02, 0.035), 0))
                    objs.append(boxes_obj("门钉", stud, IRON, bevel=0.006))
                    ring = [(0.08 * math.sin(2 * math.pi * k / 16), 0, 0.08 * math.cos(2 * math.pi * k / 16)) for k in range(16)]
                    tube = [(0.01 * math.cos(2 * math.pi * k / 6), 0.01 * math.sin(2 * math.pi * k / 6)) for k in range(6)]
                    r = kit.sweep(ring, tube, closed=True, mat=GOLD, name="门环", up=(0, -1, 0))
                    r.location = (cx + (lw / 2 - 0.25) * (1 if i == 0 else -1), fd - 0.06, 1.2)
                    objs.append(r)
                else:
                    objs.append(boxes_obj("门环", [((cx + (lw / 2 - 0.25) * (1 if i == 0 else -1), fd - 0.04, 1.2),
                                                   (0.16, 0.03, 0.16), 0)], GOLD))
            else:
                for z0, z1 in ((0.25, min(1.0, top * 0.4)), (min(1.0, top * 0.4) + 0.15, top - (wi / 2 if arch else 0) - 0.15)):
                    if z1 - z0 > 0.2 and lw > 0.4:
                        objs.append(boxes_obj("镶板", [((cx, fd - 0.01, (z0 + z1) / 2), (lw - 0.2, 0.02, z1 - z0), 0)],
                                              leaf_m, bevel=0.006 if PL == "near" else 0))
                hx = cx + (lw / 2 - 0.09) * (1 if (nleaf == 1 or i == 0) else -1)
                objs.append(boxes_obj("把手", [((hx, fd - 0.04, 1.05), (0.03, 0.05, 0.16), 0)], BRASS))
            for o in objs[n0:]:
                o["_门"] = "L%d" % i
    return b, ("wdoor", round(w, 3), round(h, 3), arch, nleaf, round(t, 3), str(leaf_m), rich, PL, fw)


def glass_door(w, h, t):
    """玻璃墙上的玻璃门（中庭、玻璃亭、雨林房）：细黄铜框 + 夹胶玻璃门扇 + 竖拉手。"""
    def b():
        fd = t / 2
        fw = 0.05
        objs = [boxes_obj("门框", [((-w / 2 + fw / 2, fd, h / 2), (fw, 0.08, h), 0),
                                  ((w / 2 - fw / 2, fd, h / 2), (fw, 0.08, h), 0),
                                  ((0, fd, h - fw / 2), (w, 0.08, fw), 0)], BRASS)]
        nl = 2 if w >= 1.5 else 1
        lw = (w - 2 * fw) / nl
        hh = h - fw
        for i in range(nl):
            n0 = len(objs)
            cx = -w / 2 + fw + lw * (i + 0.5)
            objs.append(boxes_obj("门玻璃", [((cx, fd, hh / 2 + 0.03), (lw - 0.06, 0.012, hh - 0.14), 0)], GLASS,
                                  role="glass"))
            objs.append(boxes_obj("门扇框", [((cx, fd, 0.06), (lw - 0.01, 0.035, 0.11), 0),
                                           ((cx, fd, hh - 0.03), (lw - 0.01, 0.035, 0.05), 0),
                                           ((cx - lw / 2 + 0.02, fd, hh / 2), (0.035, 0.035, hh - 0.02), 0),
                                           ((cx + lw / 2 - 0.02, fd, hh / 2), (0.035, 0.035, hh - 0.02), 0)], BRASS))
            hx = cx + (lw / 2 - 0.12) * (1 if (nl == 1 or i == 0) else -1)
            objs.append(boxes_obj("拉手", [((hx, fd - 0.06, 1.05), (0.025, 0.025, 0.7), 0),
                                         ((hx, fd + 0.06, 1.05), (0.025, 0.025, 0.7), 0)], BRASS))
            for o in objs[n0:]:
                o["_门"] = "L%d" % i
    return b, ("gdoor", round(w, 3), round(h, 3), round(t, 3), PL)


def glass_wall(w, h, t, extra=False, hinge_left=False):
    """整面落地玻璃墙（宠物角西墙）：黑钢框 5 格、横档、0.9 m 玻璃门（扇单独成节点）、宠物门。"""
    def b():
        fd = min(0.12, t * 0.4)
        y = fd + 0.04
        fw = 0.06
        bx = [((-w / 2 + fw / 2, y, h / 2), (fw, 0.08, h), 0), ((w / 2 - fw / 2, y, h / 2), (fw, 0.08, h), 0),
              ((0, y, h - fw / 2), (w, 0.08, fw), 0), ((0, y, fw / 2), (w, 0.08, fw), 0)]
        nb = 5
        bw = w / nb
        for k in range(1, nb):
            bx.append(((-w / 2 + k * bw, y, h / 2), (0.05, 0.08, h - 0.02), 0))
        bx.append(((0, y, 2.75), (w - 0.02, 0.08, 0.05), 0))
        dx = w / 2 - bw / 2                                  # 最右一格是 0.9 m 玻璃门
        leaf = [((dx - bw / 2 + 0.05, y - 0.01, 1.4), (0.05, 0.06, 2.7), 0), ((dx + bw / 2 - 0.05, y - 0.01, 1.4), (0.05, 0.06, 2.7), 0),
                ((dx, y - 0.01, 2.68), (bw - 0.06, 0.06, 0.05), 0), ((dx, y - 0.01, 0.1), (bw - 0.06, 0.06, 0.1), 0)]
        px = -w / 2 + bw / 2                                 # 最左一格底部宠物门
        bx += [((px - 0.19, y - 0.01, 0.28), (0.04, 0.06, 0.44), 0), ((px + 0.19, y - 0.01, 0.28), (0.04, 0.06, 0.44), 0),
               ((px, y - 0.01, 0.5), (0.42, 0.06, 0.04), 0)]
        boxes_obj("钢框", bx, STEEL)
        x0, g0, g1 = -(w - 0.1) / 2, dx - bw / 2 + 0.05, (w - 0.1) / 2
        boxes_obj("玻璃", [(((x0 + g0) / 2, y, h / 2), (g0 - x0, 0.012, h - 0.1), 0),
                         (((g0 + g1) / 2, y, (2.68 + h - 0.05) / 2), (g1 - g0, 0.012, h - 0.05 - 2.68), 0)], GLASS, role="glass")
        o1 = boxes_obj("门扇钢框", leaf, STEEL)
        o2 = boxes_obj("门扇玻璃", [(((g0 + g1) / 2, y, (0.1 + 2.68) / 2), (g1 - g0, 0.012, 2.58), 0)], GLASS, role="glass")
        boxes_obj("宠物门板", [((px, y - 0.012, 0.28), (0.34, 0.01, 0.4), 0)], "玻璃_磨砂")
        hx = dx + bw / 2 - 0.14 if hinge_left else dx - bw / 2 + 0.14
        o3 = boxes_obj("门拉手", [((hx, y - 0.07, 1.05), (0.025, 0.025, 0.6), 0)], BRASS)
        for o in (o1, o2, o3):
            o["_门"] = "L0"
        if extra:
            # 3.55（本地 3.40）一道气窗横档，上面到框内顶背漆磨砂玻璃；两道防撞条（门上那段跟着门扇走）
            zt = VENT_Z - 0.15
            boxes_obj("气窗横档", [((0, y, zt), (w - 0.02, 0.08, 0.06), 0)], STEEL)
            boxes_obj("气窗板", [((0, y - 0.014, (zt + 0.03 + h - fw) / 2), (w - 2 * fw, 0.012, h - fw - zt - 0.03), 0)],
                      vent_mat())
            band_strips(x0, g0, y - 0.009)
            band_strips(g0, g1, y - 0.009)["_门"] = "L0"
    return b, ("gwall", round(w, 3), round(h, 3), round(t, 3), PL, extra, hinge_left, MOB)


def _baluster_round(h, lod, coll, name):
    """三座阳台同一种细瓶柱：一圈 16 边、法线打圆（检查 乙-6；parts 里的远景样子只有 6 边）。两档一样。"""
    def build():
        prof = [(0, 0), (0.07, 0), (0.07, 0.05), (0.06, 0.06), (0.062, 0.075), (0.048, 0.09), (0.05, 0.12),
                (0.072, 0.25), (0.07, 0.31), (0.055, 0.38), (0.036, 0.47), (0.034, 0.50), (0.05, 0.52), (0.04, 0.545),
                (0.065, 0.56), (0.07, 0.60), (0.07, 0.65), (0, 0.65)]
        sc = h / 0.65
        kit.lathe([(r, z * sc) for r, z in prof], 16, (0, 0, 0), None, parts.STONE, "瓶式柱", smooth_deg=40)
    return parts._component(name, parts._k("bal", h, lod), build, (0, 0, 0), 0, coll, "railing", lod, {})


def _balustrade_round(*args, **kw):
    orig = parts._baluster
    parts._baluster = _baluster_round
    try:
        return parts.stone_balustrade(*args, **kw)
    finally:
        parts._baluster = orig


def band_strips(x0, x1, y):
    """一段防撞条（两道）。手机版用前后两张面片（省面），电脑版是 3 mm 薄板。"""
    if not MOB:
        return boxes_obj("防撞条", [(((x0 + x1) / 2, y, (z0 + z1) / 2), (x1 - x0, 0.003, z1 - z0), 0) for z0, z1 in BAND_Z],
                         band_mat(), role="glass")
    V, F = [], []
    for z0, z1 in BAND_Z:
        for dy, order in ((-0.0015, (0, 1, 2, 3)), (0.0015, (0, 3, 2, 1))):
            q = [(x0, y + dy, z0), (x1, y + dy, z0), (x1, y + dy, z1), (x0, y + dy, z1)]
            n = len(V)
            V += [q[i] for i in order]
            F.append((n, n + 1, n + 2, n + 3))
    me = bpy.data.meshes.new("防撞条")
    me.from_pydata(V, [], F)
    me.materials.append(band_mat())
    o = bpy.data.objects.new("防撞条", me)
    kit._coll(None).objects.link(o)
    return o


def build_juliet(op, loc, rot):
    """二层窗外小阳台：石挑台（坐在腰线上）+ 1.1 m 高铁艺护栏（立杆中距 0.1，净距 0.082 m ≤ 0.09）。
    本地：原点 = 窗洞底边中点、墙外皮；挑台顶 = 窗台石底（-0.08），护栏顶 = 楼面 +1.1。"""
    w = float(op["width"])
    L = w / 2 + 0.2
    ledge_k = ("ledge", round(w, 3), PL)

    def bl():
        return boxes_obj("挑台", [((0, -0.16, -0.14), (w + 0.5, 0.34, 0.12), 0)], STONE,
                         bevel=0.01 if PL == "near" else 0)
    comp(ledge_k, bl, P + "窗外挑台_" + op["id"], loc, rot, "trim", room=op["rooms"][0], label_zh="窗外石挑台")
    hr = 1.1 - float(op["sill"]) + 0.14           # 栏杆片底比原点高 0.06，原点放到挑台顶下 0.06
    sp = 0.1
    z = -0.14
    gaps = []
    for ln in (2 * L, 0.25, 0.25):                  # iron_panel：立杆数 = round(长/间距)，杆宽 0.018
        nb = max(2, int(round(ln / sp)))
        gaps.append(round(ln / nb - 0.018, 3))
    REP.setdefault("juliet", []).append(dict(id=op["id"], room=op["rooms"][0], top_z=round(loc[2] - float(op["sill"]) + 1.1, 3),
                                             floor_z=round(loc[2] - float(op["sill"]), 3), gap_max=max(gaps),
                                             front_len=round(2 * L, 2)))
    if MOB:                                        # 手机版：上下横杆 + 0.3 m 一根立杆（只看样子）
        def bj(L=L, hr=hr):
            zt = z + hr
            bx = [((0, -0.27, zt), (2 * L, 0.03, 0.03), 0), ((0, -0.27, z + 0.14), (2 * L, 0.025, 0.025), 0),
                  ((-L, -0.145, zt), (0.03, 0.25, 0.03), 0), ((L, -0.145, zt), (0.03, 0.25, 0.03), 0)]
            n = int(2 * L / 0.3)
            for i in range(n + 1):
                bx.append(((-L + 2 * L * i / n, -0.27, (z + 0.08 + zt) / 2), (0.02, 0.02, zt - z - 0.08), 0))
            return boxes_obj("护栏", bx, STEEL)
        comp(("mjul", round(w, 3)), bj, P + "窗外护栏_" + op["id"], loc, rot, "railing", room=op["rooms"][0],
             label_zh="窗外铁艺护栏")
        return
    pieces = [((-L, -0.27, z), 0, 2 * L), ((-L, -0.02, z), -90, 0.25), ((L, -0.27, z), 90, 0.25)]
    for (lx, ly, lz), yaw, ln in pieces:
        o = parts.iron_panel(ln, hr, PL, spacing=sp, loc=L2W(loc, rot, lx, ly, lz), rot_deg=rot + yaw,
                             name=P + "窗外护栏_" + op["id"], room=op["rooms"][0])
        kit.tag(o, label_zh="窗外铁艺护栏")


def french_with_band(op, W, H, t, arch, loc, rot, name, tags, level):
    """落地门（双扇）：框留原名，两扇各一个节点；一层的防撞条随扇走，原防撞条节点留空。"""
    band = PATCH and level == "F1"
    wi = W - 0.16
    y = min(0.12, t * 0.4) + 0.04 - 0.009

    def extra():
        for x0, x1, g in ((-wi / 2, -0.001, "L0"), (0.001, wi / 2, "L1")):
            band_strips(x0, x1, y)["_门"] = g
    doors.french(op, W, H, t, arch, PL, loc, rot, name, tags, extra=extra if band else None,
                 fan=bool(arch) and op["id"] in ("OF1_013", "OF2_096"))
    if band:
        doors.node(P + "防撞条_" + op["id"], None, loc, rot, "glass", dict(tags, label_zh="玻璃防撞条"))
        REP.setdefault("v3", []).append(dict(id=op["id"], what="防撞条 离地 0.90–1.00、1.45–1.55（条在门扇上）"))


def wood_split(op, W, H, arch, nleaf, t, leaf_m, rich, name, loc, rot, tags):
    fw = NARROW_FW.get(op["id"], 0.09)
    b, k = wood_door(W, H, arch, nleaf, t, leaf_m, rich, fw)
    wi = W - 2 * fw
    pv = {"L0": (-wi / 2 + 0.004, 1)}
    if nleaf == 2:
        pv["L1"] = (wi / 2 - 0.004, -1)
    doors.own(op, b, k, name, loc, rot, "door", tags, pv, min(0.2, t * 0.4) + 0.04)


# =========================================================================== 门窗：全部洞口
def build_openings():
    cnt = {}
    for op in plan.openings():
        w = plan.wall(op["wall"])
        kind, shape = op["kind"], op.get("shape") or "rect"
        wk = w["kind"]
        tags = dict(room=(op.get("rooms") or [None])[0], label_zh=op.get("name_zh") or kind, x_opening=op["id"],
                    level=w["level"])
        if wk == "virtual" or kind == "open":
            REP["skipped"].append("%s 虚洞（开敞，不装门窗）" % op["id"])
            continue
        if shape == "round":
            REP["skipped"].append("%s 月洞门（圆洞无门扇；灰砖门框按说明书 2.8 归 KID）" % op["id"])
            continue
        if PATCH and op["id"] == "OF2_176":
            REP["skipped"].append("OF2_176 博古架暗门（改动：门框门扇和门套归 KID，本块不装）")
            continue
        arch = shape == "arch" or kind == "arch"
        W, H = float(op["width"]), float(op["height"])
        if PATCH and kind in ("french_door", "glass_door", "door"):
            # 碰撞：门框两侧立框 + 门头（各 0.08），门扇不进（数据约定 4.3：门洞留空，人能穿门）
            # v3 起每樘门框单独一个碰撞件 SHELL_B_碰撞_门框_<洞口号>（v2 混在「填块烟囱玻璃墙」里，检查没认出）
            dl, dr, _, dt = placement(op)
            post = 0.02 if (kind == "door" and (wk not in ("exterior", "parapet") or op["id"] in ("OF1_031", "OF1_033"))) else 0.08
            fb = [(L2W(dl, dr, xx, dt / 2, H / 2), (post, dt, H), dr) for xx in (-(W / 2 - post / 2), W / 2 - post / 2)]
            fb.append((L2W(dl, dr, 0, dt / 2, H - 0.04), (W, dt, 0.08), dr))
            DOOR_FRAMES.append((op["id"], op.get("name_zh") or kind, fb))
            REP["counts"]["碰撞门框"] = REP["counts"].get("碰撞门框", 0) + 1
        if wk in ("exterior", "parapet") and kind == "window":
            loc, rot, ne, t = placement(op)
            Wf, locf = W, loc
            if PATCH and op["id"] in STRIP_OPS:
                si = strip_info(op)
                if si:
                    Wf, locf = seal_strip(op, si, tags)
            if MOB:
                b, k = mobile_window(Wf, H, t, arch, op.get("frosted"))
                comp(k, b, P + "窗", locf, rot, "window", **tags)
            else:
                # 桌面版：正立面（朝南）的窗用近景版，首屏和正门一路看得最清楚；其他立面远景版
                wl = "near" if (PL == "near" or ne.y < -0.7) else PL
                o = parts.castle_window(Wf, H, t, arch=arch, lod=wl, frosted=bool(op.get("frosted")),
                                        loc=locf, rot_deg=rot, name=P + "窗", **tags)
            if W >= 1.45 and H >= 2.5 and not arch and not MOB:
                b, k = stone_cross(Wf, H, t)
                comp(k, b, P + "十字石棂", locf, rot, "window", **tags)
            if PATCH and op["id"] in VENT_OPS:
                b, k = vent_window(Wf, H, t, locf[2])
                comp(k, b, P + "气窗_" + op["id"], locf, rot, "window", **dict(tags, label_zh="背漆磨砂气窗（改动）"))
                REP.setdefault("v3", []).append(dict(id=op["id"], what="气窗横档 3.55 + 背漆磨砂气窗板 3.58–3.68"))
            if PATCH and (op.get("rooms") or [None])[0] in BAND_ROOMS_WIN and w["level"] == "F1":
                b, k = band_comp("win", Wf, H, t, locf[2] - plan.floor_z("F1"))
                comp(k, b, P + "防撞条_" + op["id"], locf, rot, "glass", **dict(tags, label_zh="玻璃防撞条"))
                REP.setdefault("v3", []).append(dict(id=op["id"], what="防撞条 离地 0.90–1.00、1.45–1.55"))
            rm0 = (op.get("rooms") or [None])[0]
            lim3 = rm0 in LIMIT_ROOMS or op["id"] in LIMIT_OPS
            lim4 = w["level"] == "F2" and (float(op["sill"]) < LIMIT_SILL_V4 or rm0 in LIMIT_ROOMS_V4)
            if PATCH and (lim3 or lim4):
                b, k = restrictor(Wf, H, t)
                comp(k, b, P + "限位器_" + op["id"], locf, rot, "window", **dict(tags, label_zh="窗扇开启限位器（开 ≤10 cm）"))
                REP.setdefault("v3" if lim3 else "v4", []).append(dict(id=op["id"], room=rm0, sill=float(op["sill"]),
                                                                       what="窗扇开启限位器 2 个（开 ≤10 cm）"))
            if w["level"] == "F2" and abs(W - 1.6) < 0.01 and abs(float(op["sill"]) - 0.5) < 0.01:
                if not MOB:
                    b, k = small_pediment(W, H)
                    comp(k, b, P + "窗顶小山花", loc, rot, "trim", **tags)
                build_juliet(op, loc, rot)
                cnt["二层窗外护栏"] = cnt.get("二层窗外护栏", 0) + 1
            cnt["外窗"] = cnt.get("外窗", 0) + 1
        elif kind == "french_door":
            loc, rot, ne, t = placement(op)
            french_with_band(op, W, H, t, arch, loc, rot, P + "法式落地门", tags, w["level"])
            cnt["法式落地门"] = cnt.get("法式落地门", 0) + 1
        elif kind == "glass_wall":
            loc, rot, ne, t = placement(op)
            Wf, locf = W, loc
            if PATCH and op["id"] in STRIP_OPS:
                si = strip_info(op)
                if si:
                    Wf, locf = seal_strip(op, si, tags)
            ex = PATCH and op["id"] in VENT_OPS
            flip = bool(doors.SW[op["id"]].get("flip"))
            b, k = glass_wall(Wf, H, t, extra=ex, hinge_left=flip)
            cw = Wf / 5
            cx = Wf / 2 - cw / 2
            px = (cx - cw / 2 + 0.05, 1) if flip else (cx + cw / 2 - 0.05, -1)
            doors.own(op, b, k, P + "落地玻璃墙", locf, rot, "door", tags, {"L0": px}, min(0.12, t * 0.4) + 0.03)
            if ex:
                REP.setdefault("v3", []).append(dict(id=op["id"], what="气窗横档 3.55 + 背漆磨砂气窗板；防撞条 离地 0.90–1.00、1.45–1.55"))
            bw = Wf / 5                                      # 最右一格是门，留空；其余 4 格固定玻璃进碰撞
            COLL_BOXES.append((L2W(locf, rot, -bw / 2, min(0.12, t * 0.4) + 0.04, H / 2), (Wf - bw, 0.1, H), rot))
            cnt["落地玻璃墙"] = cnt.get("落地玻璃墙", 0) + 1
        elif kind == "glass_door":
            loc, rot, ne, t = placement(op)
            b, k = glass_door(W, H, t)
            pv = {"L0": (-W / 2 + 0.055, 1)}
            spans = [(-W / 2 + 0.05, W / 2 - 0.05, "L0")]
            if W >= 1.5:
                pv["L1"] = (W / 2 - 0.055, -1)
                spans = [(-W / 2 + 0.05, -0.001, "L0"), (0.001, W / 2 - 0.05, "L1")]
            if PATCH:                                        # 所有玻璃门扇都贴两道防撞条（P2：玻璃亭、雨林房的门全透明看不见）
                def bb(b=b, spans=spans, t=t):
                    b()
                    for x0, x1, g in spans:
                        for y in (t / 2 - 0.009, t / 2 + 0.009):     # 玻璃两面各两道
                            band_strips(x0, x1, y)["_门"] = g
                doors.own(op, bb, k + ("band", MOB, w["level"] == "F1"), P + "玻璃门", loc, rot, "door", tags, pv, t / 2)
                if w["level"] == "F1":
                    doors.node(P + "防撞条_" + op["id"], None, loc, rot, "glass", dict(tags, label_zh="玻璃防撞条"))
                    REP.setdefault("v3", []).append(dict(id=op["id"], what="防撞条 离地 0.90–1.00、1.45–1.55（条在门扇上）"))
                else:
                    REP.setdefault("v5", []).append(dict(id=op["id"], what="门扇防撞条 离地 0.90–1.00、1.45–1.55"))
            else:
                doors.own(op, b, k, P + "玻璃门", loc, rot, "door", tags, pv, t / 2)
            cnt["玻璃门"] = cnt.get("玻璃门", 0) + 1
        elif kind == "door" and wk in ("exterior", "parapet"):
            loc, rot, ne, t = placement(op)
            if op["id"] == "OF1_006":
                wood_split(op, W, H, arch, 2, t, WOOD, True, P + "城堡正门", loc, rot, dict(tags, clickable=True))
            elif "更衣" in (op.get("name_zh") or ""):
                wood_split(op, W, H, arch, 1, t, PAINT_W, False, P + "外门", loc, rot, tags)
            elif W >= 1.4:
                french_with_band(op, W, H, t, arch, loc, rot, P + "后门", tags, w["level"])
            else:
                wood_split(op, W, H, arch, 1, t, WOOD, False, P + "外门", loc, rot, tags)
            cnt["外门"] = cnt.get("外门", 0) + 1
        elif kind == "door":
            loc, rot, ne, t = placement(op, "left")
            if MOB:
                doors.interior_mobile(op, W, H, t, loc, rot, P + "室内门", tags, boxes_obj, PAINT_W)
            else:
                doors.interior(op, W, H, t, PL, loc, rot, P + "室内门", tags)
            cnt["室内门"] = cnt.get("室内门", 0) + 1
        elif kind == "arch":
            if MOB:
                continue                                    # 手机版不做室内拱洞套线
            loc, rot, ne, t = placement(op, "left")
            parts.casing(W, H, arch=True, wall_t=t, lod=PL, loc=loc, rot_deg=rot, name=P + "拱洞套线", **tags)
            cnt["拱洞套线"] = cnt.get("拱洞套线", 0) + 1
        else:
            REP["skipped"].append("%s 没认出的洞口类型 %s/%s" % (op["id"], wk, kind))
    REP["counts"].update(cnt)
    REP["门扇"] = list(doors.REP)
    note("门扇：%d 樘、%d 扇" % (len(doors.REP), sum(len(d["leaves"]) for d in doors.REP)))
    note("洞口装配：%s" % json.dumps(cnt, ensure_ascii=False))


def build_tower_upper_windows():
    """角塔上段窗：SHELL_A 每隔一边开 1 个（宽 0.6、z 9.6–11.4、半圆拱），共 4×8 = 32 个。"""
    n = 0
    buried = []
    for t in plan.towers():
        uw = t.get("upper_windows")
        if not uw or t.get("kind") != "round":
            continue
        c = t["center"]
        sides = int(t["sides"])
        R = float(t["radius"])
        th = float(plan.building()["exterior_wall_thickness"])
        ap = R * math.cos(math.pi / sides) + th / 2
        step = max(1, sides // int(uw["count"]))
        for k in range(0, sides, step):
            a = 2 * math.pi * (k + 0.5) / sides
            d = (math.cos(a), math.sin(a))
            loc = (c[0] + ap * d[0], c[1] + ap * d[1], float(uw["z"][0]))
            rot = parts.yaw_for_outward(d[0], d[1])
            hgt = float(uw["z"][1]) - float(uw["z"][0])
            z0w, z1w, ww = float(uw["z"][0]), float(uw["z"][1]), float(uw["width"])
            if PATCH:
                # 沿窗宽 5 点、墙外皮和外 5 cm 两排取屋面最高处，再加 5 cm 泛水，以下用同墙厚石块封
                zs = []
                for xx in (-ww / 2, -ww / 4, 0.0, ww / 4, ww / 2):
                    for off in (0.0, 0.05):
                        p = L2W(loc, rot, xx, -off, 0)
                        v = roof_z(p[0], p[1])
                        if v is not None:
                            zs.append(v)
                zr = max(zs) if zs else None
                if zr is not None and zr > z0w + 0.02:
                    zc = min(zr + 0.05, z1w)
                    rec = dict(id="%s_上窗%02d" % (t["id"], k), roof_max=round(zr, 3), wall_t=th)
                    tg = dict(label_zh="盲窗填块（改动）", x_tower=t["id"])
                    if z1w - zc < 0.8:
                        def bf(ww=ww, hgt=hgt, th=th):
                            return plate_xz(kit.arch_outline(ww, hgt, 16, "arch", 0.0), 0.0, th, WALL_STONE, "塔窗填块")
                        comp(("tfill", ww, hgt, th), bf, P + "盲窗填块_" + rec["id"], loc, rot, "wall", **tg)
                        rec.update(what="整樘封死", sealed_z=[z0w, z1w], frame="不装",
                                   why="露出 %.2f m < 0.8" % max(0.0, z1w - zc) if zc < z1w else "整扇在屋面下")
                        REP.setdefault("patch", []).append(rec)
                        buried.append("%s 第%02d边：屋面最高 %.2f，整樘封死" % (t["id"], k, zr))
                        continue
                    boxes_obj(P + "盲窗填块_" + rec["id"], [(L2W(loc, rot, 0, th / 2, (zc - z0w) / 2), (ww, th, zc - z0w), rot)],
                              WALL_STONE, role="wall", **tg)
                    rec.update(what="封下半、上半装框", sealed_z=[z0w, round(zc, 3)], frame_z=[round(zc, 3), z1w],
                               frame_h=round(z1w - zc, 3))
                    REP.setdefault("patch", []).append(rec)
                    buried.append("%s 第%02d边：屋面最高 %.2f，封到 %.2f，上面 %.2f m 装框" % (t["id"], k, zr, zc, z1w - zc))
                    if MOB:
                        b, kk = mobile_window(ww, z1w - zc, th, True, False)
                        comp(kk, b, P + "塔上窗", (loc[0], loc[1], zc), rot, "window", label_zh=t["name_zh"] + "上段窗",
                             x_tower=t["id"])
                    else:
                        parts.castle_window(ww, z1w - zc, th, arch=True, lod=PL, loc=(loc[0], loc[1], zc), rot_deg=rot,
                                            name=P + "塔上窗", label_zh=t["name_zh"] + "上段窗", x_tower=t["id"])
                    n += 1
                    continue
                rz = None
            else:
                rz = roof_z(c[0] + (ap + 0.3) * d[0], c[1] + (ap + 0.3) * d[1])
            if rz is not None and rz > float(uw["z"][0]) + 0.05:
                buried.append("%s 第%02d边（屋面 %.2f 高过窗底 %.2f%s）" % (t["id"], k, rz, float(uw["z"][0]),
                                                                    "，整扇埋住不装" if rz >= float(uw["z"][1]) - 0.1 else "，下半截被挡"))
                if rz >= float(uw["z"][1]) - 0.1:
                    continue
            if MOB:
                b, kk = mobile_window(float(uw["width"]), hgt, th, True, False)
                comp(kk, b, P + "塔上窗", loc, rot, "window", label_zh=t["name_zh"] + "上段窗", x_tower=t["id"])
            else:
                parts.castle_window(float(uw["width"]), hgt, th, arch=True, lod=PL, loc=loc, rot_deg=rot,
                                    name=P + "塔上窗", label_zh=t["name_zh"] + "上段窗", x_tower=t["id"])
            n += 1
    REP["counts"]["角塔上段窗"] = n
    REP["tower_windows_under_roof"] = buried
    if buried:
        note("角塔上段窗有 %d 个被两翼坡屋面部分或全部挡住：%s" % (len(buried), "；".join(buried)))


# =========================================================================== 屋顶
ROOFS = []          # [(roof, faces[[Vector]], planes[(eave_a, eave_b, inward, tan)])]


def roof_setup():
    R = plan.building()["roof"]
    for r in R["pitched"]:
        xs = [p[0] for p in r["polygon"]]
        ys = [p[1] for p in r["polygon"]]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        (ax, ay), (bx, by) = r["ridge"]
        zr, ze = float(r["ridge_z"]), float(r["eave_z"])
        A, B = Vector((ax, ay, zr)), Vector((bx, by, zr))
        C = [Vector((x0, y0, ze)), Vector((x1, y0, ze)), Vector((x1, y1, ze)), Vector((x0, y1, ze))]
        along_x = abs(by - ay) < 1e-6
        faces, planes = [], []
        for i in range(4):
            e0, e1 = C[i], C[(i + 1) % 4]
            d = e1 - e0
            par = (abs(d.y) < 1e-6) == along_x
            mid = (e0 + e1) / 2
            inward = Vector((-d.y, d.x, 0)).normalized()      # 逆时针走，左手 = 往里
            if par:
                r1 = min((A, B), key=lambda p: (p.xy - e1.xy).length)
                r0 = min((A, B), key=lambda p: (p.xy - e0.xy).length)
                f = [e0, e1, r1, r0] if (r1 - r0).length > 1e-6 else [e0, e1, r1]
                rn = r0
            else:
                rn = min((A, B), key=lambda p: (p.xy - mid.xy).length)
                if abs((rn.xy - e0.xy).dot(inward.xy)) < 0.05:
                    continue                                    # 脊端落在这条边上 = 顶进门楼塔，不出面
                f = [e0, e1, rn]
            run = (rn.xy - e0.xy).dot(inward.xy)
            faces.append(f)
            planes.append((e0.xy.copy(), inward.xy.copy(), (zr - ze) / run, ze, r["id"]))
        ROOFS.append((r, faces, planes, (A, B), C))


def tower_cut_poly(t):
    """角塔外皮 16 边形（逆时针，顶点在 22.5° 整数倍；外接半径取总图 footprint 上这座塔的顶点，约 3.806）。"""
    cx, cy = float(t["center"][0]), float(t["center"][1])
    rs = [math.dist(p, (cx, cy)) for p in plan.building()["footprint"]
          if math.dist(p, (cx, cy)) < float(t["outer_radius"]) + 0.2]
    rv = max(rs) if rs else float(t["outer_radius"])
    n = int(t.get("sides", 16))
    return [Vector((cx + rv * math.cos(2 * math.pi * k / n), cy + rv * math.sin(2 * math.pi * k / n))) for k in range(n)]


def corner_towers():
    return [t for t in plan.towers() if t.get("kind") == "round" and int(t.get("sides", 0)) == 16]


def in_poly(poly, p, eps=1e-6):
    """p 在凸多边形 poly（逆时针）里面（离每条边都 > eps）。"""
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        el = (b - a).length
        if ((b.x - a.x) * (p[1] - a.y) - (b.y - a.y) * (p[0] - a.x)) / el <= eps:
            return False
    return True


def cut_towers(bm, rid):
    """v4（合装 A1）：坡屋面在四个角塔外皮处切掉。沿 16 条边的竖直面逐刀切开，再删面心落在塔外皮里的面。"""
    removed = 0
    for t in corner_towers():
        poly = tower_cut_poly(t)
        bx0, bx1 = min(p.x for p in poly) - 0.01, max(p.x for p in poly) + 0.01
        by0, by1 = min(p.y for p in poly) - 0.01, max(p.y for p in poly) + 0.01

        def near():
            out = []
            for f in bm.faces:
                fx = [v.co.x for v in f.verts]
                fy = [v.co.y for v in f.verts]
                if max(fx) >= bx0 and min(fx) <= bx1 and max(fy) >= by0 and min(fy) <= by1:
                    out.append(f)
            return out
        if not near():
            continue
        n = len(poly)
        for k in range(n):
            fs = near()
            a, b = poly[k], poly[(k + 1) % n]
            no = Vector((b.y - a.y, -(b.x - a.x), 0.0)).normalized()
            geom = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=Vector((a.x, a.y, 0.0)), plane_no=no)
        dead = [f for f in bm.faces if in_poly(poly, f.calc_center_median())]
        if dead:
            bmesh.ops.delete(bm, geom=dead, context="FACES")
            removed += len(dead)
            REP.setdefault("v4_roof_cut", []).append(dict(roof=rid, tower=t["id"], faces_removed=len(dead)))
    return removed


def clip_hip(c, rn):
    """斜脊起点在角塔里时，从塔外皮起头（二分找出塔点）。"""
    for t in corner_towers():
        poly = tower_cut_poly(t)
        if in_poly(poly, c, eps=-1e-6) and not in_poly(poly, rn, eps=-1e-6):
            lo, hi = 0.0, 1.0
            for _ in range(48):
                m = (lo + hi) / 2
                if in_poly(poly, c.lerp(rn, m), eps=-1e-9):
                    lo = m
                else:
                    hi = m
            return c.lerp(rn, hi)
    return c


def roof_z(x, y):
    """总图坡屋面在 (x,y) 的面高（在哪块屋顶多边形里就取那块各坡面的最小值）；不在任何坡屋顶上返回 None。"""
    best = None
    q = Vector((x, y))
    for r, faces, planes, _, C in ROOFS:
        if not (C[0].x - 1e-6 <= x <= C[2].x + 1e-6 and C[0].y - 1e-6 <= y <= C[2].y + 1e-6):
            continue
        z = min(ze + max(0.0, (q - e0).dot(inw)) * tn for e0, inw, tn, ze, _ in planes)
        best = z if best is None else max(best, z)
    return best


def face_mesh(bm, uvl, face, stepped):
    e0, e1 = face[0], face[1]
    u = (e1 - e0).normalized()
    n = (e1 - e0).cross(face[-1] - e0).normalized()
    if n.z < 0:
        n = -n
    v = n.cross(u)
    uo = e0.dot(u)
    poly = [((p - e0).dot(u), (p - e0).dot(v)) for p in face]
    vmax = max(pv for _, pv in poly)

    def W(pu, pv, d):
        return e0 + u * pu + v * pv + n * d

    def add(pts2, dfun):
        vs = [bm.verts.new(W(pu, pv, dfun(pv))) for pu, pv in pts2]
        try:
            f = bm.faces.new(vs)
        except ValueError:
            return
        for l, (pu, pv) in zip(f.loops, pts2):
            l[uvl].uv = (pu + uo, pv)
    if not stepped:
        add(poly, lambda pv: 0.0)
        return
    tt = 0.014
    steps = []
    s = parts.SLATE_PHASE
    while s < vmax - 0.02:
        steps.append(s)
        s += parts.SLATE_COURSE
    bands = [(0.0, steps[0] if steps else vmax, None)]
    for i, s in enumerate(steps):
        bands.append((s, steps[i + 1] if i + 1 < len(steps) else vmax, s))
    for va, vb, st in bands:
        pts = clip_poly(poly, lambda p: p[1], va, vb)
        if not pts:
            continue
        if st is None:
            add(pts, lambda pv: 0.0)
        else:
            add(pts, lambda pv, va=va: tt * max(0.0, 1.0 - (pv - va) / parts.SLATE_COURSE))
            seg = [p for p in pts if abs(p[1] - va) < 1e-6]
            if len(seg) >= 2:
                ua, ub = min(p[0] for p in seg), max(p[0] for p in seg)
                quad = [W(ua, va, 0.0), W(ub, va, 0.0), W(ub, va, tt), W(ua, va, tt)]
                vs = [bm.verts.new(q) for q in quad]
                try:
                    f = bm.faces.new(vs)
                    for l, uv in zip(f.loops, ((ua + uo, va), (ub + uo, va), (ub + uo, va + 0.01), (ua + uo, va + 0.01))):
                        l[uvl].uv = uv
                except ValueError:
                    pass


def build_roofs():
    stepped = LOD == "near"                                 # 高精做锯齿瓦层；网页两档平面+贴图+法线（细瓦缝远看会闪）
    hips = []
    for r, faces, planes, (A, B), C in ROOFS:
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new("UVMap")
        for f in faces:
            face_mesh(bm, uvl, f, stepped)
        cut_towers(bm, r["id"])                             # v4（合装 A1）：角塔外皮里不留屋面
        bm.normal_update()
        o = kit._from_bm(P + "板岩屋面_" + r["id"], bm, None, (0, 0, 0), None, SLATE, uv=False)
        kit.tag(o, role="roof", label_zh=r["name_zh"], x_roof=r["id"])
        # 屋脊、斜脊
        if (A - B).length > 0.01:
            hips.append([tuple(A), tuple(B)])
        for c in C:
            rn = min((A, B), key=lambda p: (p.xy - c.xy).length)
            shared = sum(1 for f in faces if any((q - c).length < 1e-6 for q in f) and any((q - rn).length < 1e-6 for q in f))
            if shared >= 2:
                hips.append([tuple(clip_hip(c, rn)), tuple(rn)])
    nseg = 8 if PL == "near" else 3
    prof = [(0.12 * math.cos(math.pi * i / nseg), 0.02 + 0.07 * math.sin(math.pi * i / nseg)) for i in range(nseg + 1)]
    objs = [kit.sweep(h, prof, mat=lead(), name="脊", smooth_deg=50) for h in hips]
    o = join(objs, P + "屋脊斜脊")
    kit.tag(o, role="roof", label_zh="铅皮屋脊和斜脊")
    # 金色尖饰（屋脊两端）
    fprof = [(0, 0), (0.09, 0), (0.07, 0.08), (0.05, 0.14), (0.12, 0.3), (0.05, 0.45), (0.03, 0.5), (0.03, 0.85),
             (0.07, 0.9), (0.02, 1.15), (0.06, 1.25), (0.012, 1.55), (0, 1.6)]
    src = None
    for r, faces, planes, (A, B), C in ROOFS:
        for e in (A, B):
            if abs(abs(e.x) - 4.3) < 0.05:
                continue                                    # 顶进门楼塔的脊端不放
            if src is None:
                src = kit.lathe(fprof, 16 if PL == "near" else 8, tuple(e), None, GOLD, P + "屋脊尖饰")
                kit.tag(src, role="roof", label_zh="金色尖饰")
            else:
                kit.dup(src, tuple(e), name=P + "屋脊尖饰")
    note("坡屋面：4 块，%s；屋脊+斜脊 %d 条" % ("近景锯齿瓦层（层距 0.1364 m，和板岩贴图对齐）" if stepped else "平面+石板瓦贴图和法线", len(hips)))


def build_dormers():
    R = plan.building()["roof"]
    n = 0
    for d in R["dormers"]:
        cx, cy = d["center"]
        # 朝向：落在外墙中线上，朝外 = 离开建筑中心的那个轴向
        if abs(abs(cx) - 24.0) < 0.01:
            ne = (1.0 if cx > 0 else -1.0, 0.0)
        else:
            ne = (0.0, -1.0 if cy < 12 else 1.0)
        t = 0.6
        loc = (cx + ne[0] * t / 2, cy + ne[1] * t / 2, float(d["sill_z"]) - 0.25)
        rot = parts.yaw_for_outward(*ne)
        Wd = float(d["width"])
        win_w = Wd - 0.7
        # 顶（含尖饰）= top_z：H + rise + 0.46 = top_z - 原点
        rise = (Wd / 2) * math.tan(math.radians(40))
        H = float(d["top_z"]) - loc[2] - 0.46 - rise
        parts.dormer(win_w, H - 0.35, 2.2, 40.0, lod=HL, loc=loc, rot_deg=rot, name=P + "老虎窗",
                     label_zh="老虎窗（" + d.get("pediment_zh", "三角山花") + "）", x_roof=d["roof"])
        b = lambda Wd=Wd: boxes_obj("老虎窗底座", [((0, 0.3, (EAVE_Z - 0.01 + loc[2] + 0.02) / 2 - loc[2]),
                                                  (Wd + 0.04, 0.6, loc[2] + 0.02 - EAVE_Z + 0.01), 0)], STONE)
        comp(("dbase", Wd, PL), b, P + "老虎窗底座", loc, rot, "trim")
        n += 1
        if "弧形" in d.get("pediment_zh", ""):
            REP["deviations"].append("老虎窗 (%.2f, %.2f) 总图写「弧形山花」，构件库只有三角山花，按说明书「老虎窗（三角山花）」做三角" % (cx, cy))
    REP["counts"]["老虎窗"] = n
    note("老虎窗 %d 个：窗宽 %.2f、窗台 9.5（原点 9.25）、山花 40°、含尖饰顶 = top_z 11.9；正面贴外墙皮，后部插进主屋面" % (n, 1.6 - 0.7))


def build_chimneys():
    R = plan.building()["roof"]
    n = 0
    for c in R["chimneys"]:
        x, y = c["center"]
        sw, sd = c["section"]
        zs = [roof_z(x + dx * sw / 2, y + dy * sd / 2) for dx in (-1, 1) for dy in (-1, 1)]
        zs = [z for z in zs if z is not None]
        base = min(zs) - 0.35
        h = float(c["top_z"]) - 0.52 - base
        parts.chimney(sw, sd, h, pots=2, lod=HL, loc=(x, y, base), name=P + "烟囱", label_zh="石砌高烟囱")
        COLL_BOXES.append(((x, y, (base + float(c["top_z"])) / 2), (sw + 0.16, sd + 0.16, float(c["top_z"]) - base), 0.0))
        n += 1
    REP["counts"]["烟囱"] = n
    note("烟囱 %d 座：截面 1.2×0.8，烟囱帽顶 18.5，底插进屋面 0.35 m" % n)


def build_gutters():
    """3 条檐沟：铅皮衬里檐沟贴在坡屋面脚（靠女儿墙那 0.6 m），出水口接落水管。"""
    R = plan.building()["roof"]
    tn = math.tan(math.radians(55))
    strips = []
    # G_W / G_E：两翼内坡脚，x=±14 女儿墙外 0.15 起 0.6 宽；y 5..24.25（北端让北坡）
    for sg in (-1, 1):
        xa, xb = sg * 14.15, sg * 14.75
        y0, y1 = 5.05, 24.25
        z = lambda xx: EAVE_Z + (abs(xx) - 14.0) * tn + 0.02
        strips.append([(xa, y0, z(xa)), (xb, y0, z(xb)), (xb, y1, z(xb)), (xa, y1, z(xa))])
    # G_S：正面两段北坡脚，y=5 女儿墙前
    for sg in (-1, 1):
        x0, x1 = sg * 4.6, sg * 13.3
        za = EAVE_Z + 0.15 * tn + 0.02
        zb = EAVE_Z + 0.75 * tn + 0.02
        strips.append([(x0, 4.85, za), (x1, 4.85, za), (x1, 4.25, zb), (x0, 4.25, zb)])
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for s in strips:
        vs = [bm.verts.new(p) for p in s]
        f = bm.faces.new(vs)
        for l, p in zip(f.loops, s):
            l[uvl].uv = (p[0] + p[1], p[2])
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    o = kit._from_bm(P + "檐沟铅皮", bm, None, (0, 0, 0), None, lead(), uv=False)
    kit.tag(o, role="roof", label_zh="铅皮檐沟（G_W、G_E、G_S）")
    # 落水管：北立面 2 根 + 东西立面各 1 根（避开洞口），顶上雨水斗
    sk = SKIN
    pipes = []
    for target in ((15.5, 25.3, "N"), (-15.5, 25.3, "N"), (24.3, 19.6, "E"), (-24.3, 19.6, "W")):
        x, y, side = target
        free = free_spot(x, y, side)
        if free is None:
            free = tower_face_spot(x, y)
        pipes.append(free)
        REP.setdefault("v4_pipes", []).append(dict(side=side, x=round(free[0], 3), y=round(free[1], 3)))
    src_pipe = None
    for (x, y, nx, ny) in pipes:
        off = 0.2
        px, py = x + nx * off, y + ny * off
        rot = parts.yaw_for_outward(nx, ny)
        objs = [kit.cylinder(0.055, 8.55, (px, py, 0.05), None, IRON, "管"),
                boxes_obj("雨水斗", [((px, py, 8.85), (0.34, 0.28, 0.32), rot)], lead(), bevel=0.0),
                boxes_obj("管卡", [((px - nx * 0.1, py - ny * 0.1, z), (0.08 if nx == 0 else 0.2, 0.2 if nx == 0 else 0.08, 0.05), 0)
                                  if (abs(nx) < 1e-6 or abs(ny) < 1e-6) else
                                  ((px - nx * 0.1, py - ny * 0.1, z), (0.08, 0.2, 0.05), rot)      # v4：装在塔面上斜着朝外
                                  for z in (1.5, 3.5, 5.5, 7.5)], IRON),
                boxes_obj("出水口", [((px, py, 0.08), (0.16, 0.16, 0.06), 0)], IRON)]
        o = join(objs, P + "落水管")
        kit.tag(o, role="wall_mounted", label_zh="铸铁落水管")
    REP["counts"]["落水管"] = len(pipes)
    note("檐沟 3 条（铅皮，G_S 被门楼塔分两段）、落水管 %d 根（北立面 2、东西立面各 1，管中心离墙 0.2）" % len(pipes))


def free_spot(x, y, side):
    """在立面上离 (x,y) 最近、离洞口和老虎窗边 ≥0.5 m 的位置。返回 (x, y, 外法线x, 外法线y)。"""
    if side in ("N", "S"):
        nx, ny = 0.0, (1.0 if side == "N" else -1.0)
        line = lambda s: (s, y)
        s0 = x
        coord = 0
    else:
        nx, ny = (1.0 if side == "E" else -1.0), 0.0
        line = lambda s: (x, s)
        s0 = y
        coord = 1
    blocks = []
    for op in plan.openings():
        wl = plan.wall(op["wall"])
        if wl["kind"] != "exterior":
            continue
        bc = op["bottom_center"]
        if abs(bc[1 - coord] - (y if coord == 0 else x)) < 0.7:
            blocks.append((bc[coord] - op["width"] / 2 - 0.5, bc[coord] + op["width"] / 2 + 0.5))
    for b in [(16.4 - 0.4, 20.1 + 0.4), (-20.1 - 0.4, -16.4 + 0.4)] if side == "N" else []:
        blocks.append(b)
    # v4（合装：落水管 .003 插进 T_NW）：管中心（离墙 0.2）离圆塔外皮要 ≥0.25（管、雨水斗、管卡都在外面）
    for t in plan.towers():
        if t.get("kind") != "round":
            continue
        tx, ty = float(t["center"][0]), float(t["center"][1])
        rt = RV_STAIR if int(t.get("sides", 0)) == 12 else math.dist(tower_cut_poly(t)[0], (tx, ty))
        pcx, pcy = x + nx * 0.2, y + ny * 0.2
        dperp, along = (abs(pcy - ty), tx) if coord == 0 else (abs(pcx - tx), ty)
        Rr = rt + 0.25
        if dperp < Rr:
            hh = math.sqrt(Rr * Rr - dperp * dperp)
            blocks.append((along - hh, along + hh))
    for dd in range(0, 80):
        for sg in (1, -1):
            s = s0 + sg * dd * 0.1
            if not any(a < s < b for a, b in blocks):
                px, py = line(s)
                return (px, py, nx, ny)
    return None             # v4：整面墙 ±8 m 找不到合规位置（原来退回原点，会挡在窗前）


def pip2(poly, p):
    """点在任意简单多边形里（射线法）。"""
    x, y = p[0], p[1]
    ins = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ins = not ins
    return ins


def tower_face_spot(x, y):
    """v4（合装：落水管 .003 插进 T_NW）：墙上找不到位置时，落水管装到最近角塔外皮的一个面正中——
    这个面露在外面（不贴主楼）、离塔窗 ≥0.5 m、离原位最近。返回 (x, y, 外法线x, 外法线y)。"""
    t = min(corner_towers(), key=lambda tt: math.dist(tt["center"], (x, y)))
    poly = tower_cut_poly(t)
    cx, cy = float(t["center"][0]), float(t["center"][1])
    sk = skin_poly()
    ops = []
    for op in plan.openings():
        if plan.wall(op["wall"])["kind"] != "exterior":
            continue
        bc = op["bottom_center"]
        if abs(math.dist(bc[:2], (cx, cy)) - 3.6) < 0.5:
            ops.append((math.atan2(bc[1] - cy, bc[0] - cx), float(op["width"])))
    best = None
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        m = (a + b) / 2
        nrm = Vector((b.y - a.y, -(b.x - a.x))).normalized()
        if pip2(sk, m + nrm * 0.3):
            continue
        ang = math.atan2(m.y - cy, m.x - cx)
        apo = (m - Vector((cx, cy))).length
        if any(abs(math.remainder(ang - oa, 2 * math.pi)) * apo < ow / 2 + 0.56 for oa, ow in ops):
            continue
        dd = math.dist((m.x, m.y), (x, y))
        if best is None or dd < best[0]:
            best = (dd, m, nrm, math.degrees(ang) % 360)
    _, m, nrm, deg = best
    REP.setdefault("v4_pipe_moved", []).append(dict(target=[x, y], tower=t["id"], face_deg=round(deg, 2),
                                                    at=[round(m.x, 3), round(m.y, 3)]))
    return (m.x, m.y, nrm.x, nrm.y)


# =========================================================================== 塔：托架环、尖顶
def build_towers():
    n_sp = 0
    for t in plan.towers():
        if t.get("kind") != "round":
            continue
        c = t["center"]
        stair = "STAIR" in t["id"]
        sides = int(t["sides"])
        rv = RV_STAIR if stair else RV_CORNER
        top = float(t["wall_top_z"])
        cr = t.get("corbel_ring") or {"z": [top - 0.6, top], "projection": 0.25}
        z0, z1 = float(cr["z"][0]), float(cr["z"][1])
        pj = float(cr["projection"])
        H = z1 - z0
        ring = [(c[0] + rv * math.cos(2 * math.pi * k / sides), c[1] + rv * math.sin(2 * math.pi * k / sides), z0)
                for k in range(sides)]
        hb = H * 0.45                                       # 托架高
        prof = [(-0.05, hb), (pj, hb), (pj, H - 0.08), (pj + 0.03, H - 0.06), (pj + 0.03, H), (-0.05, H)]
        band = kit.sweep(ring, prof, closed=True, mat=STONE, name="托架环带", smooth_deg=35)
        # 托架（每边 2 个，三层叠涩）
        ap = rv * math.cos(math.pi / sides)
        bx = []
        for k in range(sides):
            for f in (0.27, 0.73):
                a = 2 * math.pi * (k + f) / sides
                dirv = Vector((math.cos(2 * math.pi * (k + 0.5) / sides), math.sin(2 * math.pi * (k + 0.5) / sides), 0))
                pk0 = Vector(ring[k])
                pk1 = Vector(ring[(k + 1) % sides])
                base = pk0.lerp(pk1, f)
                yaw = math.degrees(math.atan2(dirv.y, dirv.x))
                tiers = 1 if MOB else 3
                for j in range(tiers):
                    pp = pj * (0.4 + 0.3 * j) if tiers == 3 else pj * 0.7
                    zc = z0 + hb * (j + 0.5) / tiers
                    cc = base + dirv * (pp / 2 - 0.02)
                    bx.append(((cc.x, cc.y, zc), (pp + 0.04, 0.2 if not stair else 0.16, hb / tiers), yaw))
        corb = boxes_obj("托架", bx, STONE, bevel=0.008 if PL == "near" else 0)
        o = join([band, corb], P + "托架环_" + t["id"])
        kit.tag(o, role="trim", label_zh=t["name_zh"] + "托架环", x_tower=t["id"])
        # 尖顶：尖饰顶 = roof_top_z（spire 的尖饰顶 = 锥顶 + 1.25）
        Rb = float(t.get("roof_base_radius", rv + pj + 0.05))
        rad = ap + pj - 0.02                                # 檐口环外凸 0.15，收进 0.02 让它不超外皮 +0.5
        ov = max(0.04, Rb - rad)
        hh = float(t["roof_top_z"]) - 1.25 - top
        parts.spire(rad, hh, lod=HL, overhang=ov, loc=(c[0], c[1], top), name=P + "尖顶_" + t["id"],
                    label_zh=t["name_zh"] + "圆锥尖顶", x_tower=t["id"])
        SPIRES.append((c[0], c[1], top, rad + ov, hh))
        n_sp += 1
        if "风向旗" in (t.get("finial_zh") or ""):
            def bv():
                fl = plate_xz([(0.08, 0.02), (0.46, 0.02), (0.4, 0.13), (0.46, 0.24), (0.08, 0.24)], -0.005, 0.005, GOLD, "旗")
                sh = boxes_obj("旗杆横", [((0.1, 0, 0.0), (0.72, 0.014, 0.014), 0)], GOLD)
                hd = plate_xz([(-0.26, 0.0), (-0.16, -0.06), (-0.16, 0.06)], -0.006, 0.006, GOLD, "箭头")
                return join([fl, sh, hd], "风向旗")
            comp(("vane", HL), bv, P + "风向旗_" + t["id"], (c[0], c[1], top + hh + 0.5), 35.0, "roof",
                 label_zh=t["name_zh"] + "风向旗", x_tower=t["id"])
    # 门楼塔四个小角塔尖顶（改动：20.0 起，尖饰顶 23.5）
    g = plan.tower("T_GATE")
    for i, tu in enumerate(g.get("turrets") or []):
        r = float(tu["radius"])
        hh = float(tu["roof_top_z"]) - 1.25 - 20.0
        parts.spire(r + 0.05, hh, lod=HL, overhang=0.12, loc=(tu["center"][0], tu["center"][1], 20.0),
                    name=P + "小角塔尖顶", label_zh="门楼塔小角塔尖顶", x_tower="T_GATE_turret_%d" % i)
        SPIRES.append((tu["center"][0], tu["center"][1], 20.0, r + 0.17, hh))
        n_sp += 1
    REP["counts"]["尖顶"] = n_sp
    note("尖顶 %d 个（角塔 4、楼梯塔 2、门楼小角塔 4）：尖饰顶 = roof_top_z（角塔 22.0、楼梯塔 17.5、小角塔 23.5）；"
         "托架环 6 圈（角塔 12.1–12.9 外挑 0.35；楼梯塔总图没给，按 11.4–12.0 外挑 0.25）" % n_sp)


def build_gate_tower_trim():
    """门楼塔：9.15 处腰线（接主楼檐口）、塔顶 17.4–18.0 叠涩线脚、四个外角墙角石。"""
    sprof = [(-0.02, 0)] + [(a * 1.6, b * 1.5) for a, b in parts.profile("腰线", 1.0, PL)] + [(-0.02, 0.27)]
    path = [(-4.6, -0.8, EAVE_Z), (-4.6, -1.5, EAVE_Z), (4.6, -1.5, EAVE_Z), (4.6, -0.8, EAVE_Z)]
    o1 = kit.sweep(path, sprof, mat=STONE, name="门楼塔腰线", smooth_deg=35)
    # 塔顶叠涩线脚：四面在小角塔之间
    tp = [(-0.02, 0), (0.04, 0), (0.08, 0.05), (0.12, 0.12), (0.16, 0.2), (0.2, 0.26), (0.2, 0.5), (0.23, 0.52),
          (0.23, 0.6), (-0.02, 0.6)]
    runs = [[(-3.45, -1.5), (3.45, -1.5)], [(4.6, -0.35), (4.6, 4.15)], [(3.45, 5.3), (-3.45, 5.3)],
            [(-4.6, 4.15), (-4.6, -0.35)]]
    objs = [o1]
    for rr in runs:
        objs.append(kit.sweep([(x, y, 17.4) for x, y in rr], tp, mat=STONE, name="塔顶线脚", smooth_deg=35))
    o = join(objs, P + "门楼塔线脚")
    kit.tag(o, role="trim", label_zh="门楼塔腰线和塔顶线脚")
    if MOB:
        return
    # 墙角石：0.6/0.4 交替，块高 0.36，凸出 0.025，比墙面亮（石灰岩_光面）
    bx = []
    corners = [((-4.6, -1.5), (1, 0), (0, 1), 0.9, 17.3), ((4.6, -1.5), (-1, 0), (0, 1), 0.9, 17.3),
               ((-4.6, 5.3), (1, 0), (0, -1), 11.75, 17.3), ((4.6, 5.3), (-1, 0), (0, -1), 11.75, 17.3)]
    for (cx, cy), da, db, za, zb in corners:
        oa = (0.0, -0.0125 if db[1] > 0 else 0.0125)       # 正面（沿 x）外凸方向
        k = 0
        z = za
        while z + 0.36 <= zb:
            if not (4.85 < z + 0.36 and z < 5.3) and not (9.05 < z + 0.36 and z < 9.5):
                la, lb = (0.6, 0.4) if k % 2 == 0 else (0.4, 0.6)
                # 沿 x 那面（多伸 0.025 包住墙角棱）
                bx.append(((cx + da[0] * (la - 0.025) / 2, cy - db[1] * 0.0125, z + 0.17), (la + 0.025, 0.025, 0.34), 0))
                # 沿 y 那面
                bx.append(((cx - da[0] * 0.0125, cy + db[1] * lb / 2, z + 0.17), (0.025, lb, 0.34), 0))
            z += 0.36
            k += 1
    q = boxes_obj(P + "门楼塔墙角石", bx, STONE, bevel=0.006 if PL == "near" else 0, label_zh="墙角石")
    REP["counts"]["墙角石块"] = len(bx) // 2


# =========================================================================== 线脚：基座、腰线、檐口
def build_mouldings():
    pm = Perim(SKIN)
    # ---- 切口
    plinth_all, plinth_up, string_cut = [], [], []
    for op in plan.openings():
        w = plan.wall(op["wall"])
        if w["kind"] not in ("exterior",):
            continue
        s, dist = pm.project(op["bottom_center"][:2])
        if dist > 0.7:
            continue
        hw = op["width"] / 2
        if w["level"] == "F1":
            if op["kind"] == "window":
                if op["bottom_center"][2] - 0.09 < 0.92:
                    plinth_up.append((s - hw - 0.25, s + hw + 0.25))
            else:
                plinth_all.append((s - hw - 0.22, s + hw + 0.22))
        if w["level"] == "F2" and op["kind"] in ("french_door", "door"):
            string_cut.append((s - hw - 0.22, s + hw + 0.22))
    s, _ = pm.project((0.0, -1.5))
    plinth_all.append((s - 2.0, s + 2.0))                 # 门楼塔石拱门洞（门廊）
    for b in plan.building()["balconies"]:
        xs = [p[0] for p in b["polygon"]]
        ys = [p[1] for p in b["polygon"]]
        yw = min(ys) if min(ys) > 20 else max(ys)
        s0, _ = pm.project((min(xs), yw))
        s1, _ = pm.project((max(xs), yw))
        string_cut.append((min(s0, s1) - 0.05, max(s0, s1) + 0.05))
    lower = [(-0.02, 0), (0.1, 0), (0.1, 0.6), (-0.02, 0.6)]
    upper = [(-0.02, 0.6), (0.1, 0.6), (0.1, 0.82), (0.05, 0.9), (-0.02, 0.9)]
    sprof = [(-0.02, 0)] + [(a * 1.6, b * 1.667) for a, b in parts.profile("腰线", 1.0, PL)] + [(-0.02, 0.3)]
    if MOB:
        sprof = [(-0.02, 0), (0.06, 0), (0.19, 0.14), (0.19, 0.24), (-0.02, 0.3)]
    objs = []

    def sweep_runs(cuts, z, prof, nm):
        rs = pm.runs(cuts)
        if rs is None:
            objs.append(kit.sweep([(p.x, p.y, z) for p in pm.P], prof, closed=True, mat=STONE, name=nm, smooth_deg=35))
            return 1
        for r in rs:
            objs.append(kit.sweep([(p.x, p.y, z) for p in r], prof, mat=STONE, name=nm, smooth_deg=35))
        return len(rs)
    a = sweep_runs(plinth_all, 0.0, lower, "基座下段")
    b = sweep_runs(plinth_all + plinth_up, 0.0, upper, "基座上段")
    c = sweep_runs(string_cut, 4.95, sprof, "腰线")
    o = join(objs, P + "基座腰线")
    kit.tag(o, role="trim", label_zh="浅灰粗面石基座和一二层腰线")
    note("基座 0–0.9 外凸 0.1：下段 0–0.6 %d 段、上段 0.6–0.9 %d 段（一层窗下降到 0.6，门洞断开）；腰线 4.95–5.25 外凸 0.12，%d 段（二层落地门、阳台处断开）" % (a, b, c))
    # ---- 檐口（9.15–9.75，外凸 0.45，带齿饰）：主楼各立面直段，两端伸进塔 0.3
    cprof = [(-0.3, 0), (0, 0), (0.04, 0), (0.04, 0.05), (0.07, 0.07), (0.09, 0.1), (0.1, 0.13), (0.1, 0.25),
             (0.13, 0.26), (0.24, 0.27), (0.36, 0.29), (0.4, 0.3), (0.4, 0.42), (0.42, 0.43), (0.43, 0.46),
             (0.45, 0.5), (0.45, 0.56), (0.43, 0.58), (0.43, 0.6), (-0.3, 0.6)]
    if PL != "near":
        cprof = [(-0.3, 0), (0, 0), (0.06, 0.06), (0.1, 0.13), (0.1, 0.25), (0.36, 0.29), (0.4, 0.3), (0.4, 0.44),
                 (0.45, 0.5), (0.45, 0.6), (-0.3, 0.6)]
    D = plan.building()["roof"]["dormers"]
    lines = [((-20.55, -0.3), (-4.35, -0.3)), ((4.35, -0.3), (20.55, -0.3)),
             ((24.3, 3.45), (24.3, 10.55)), ((24.3, 13.45), (24.3, 21.55)),
             ((20.55, 25.3), (-20.55, 25.3)),
             ((-24.3, 21.55), (-24.3, 13.45)), ((-24.3, 10.55), (-24.3, 3.45))]
    cobjs, dent = [], []
    nrun = 0
    for a0, a1 in lines:
        A, B = Vector(a0), Vector(a1)
        d = (B - A)
        L = d.length
        dn = d.normalized()
        cuts = []
        for dm in D:
            q = Vector(dm["center"])
            off = (q - A)
            if abs(off.cross(dn)) < 0.4:
                s = off.dot(dn)
                cuts.append((s - dm["width"] / 2 - 0.02, s + dm["width"] / 2 + 0.02))
        if abs(A.y - 25.3) < 0.01:
            s0 = (Vector((13.2, 25.3)) - A).dot(dn)
            s1 = (Vector((-13.2, 25.3)) - A).dot(dn)
            cuts.append((min(s0, s1), max(s0, s1)))            # 屋顶泳池挑出段（ROOF 的 POOL_OVER）
        cuts.sort()
        keep = []
        cur = 0.0
        for c0, c1 in cuts:
            if c0 > cur + 0.05:
                keep.append((cur, c0))
            cur = max(cur, c1)
        if L > cur + 0.05:
            keep.append((cur, L))
        for k0, k1 in keep:
            pa, pb = A + dn * k0, A + dn * k1
            cobjs.append(kit.sweep([(pa.x, pa.y, EAVE_Z), (pb.x, pb.y, EAVE_Z)], cprof, mat=STONE, name="檐口", smooth_deg=35))
            nrun += 1
            if not MOB:
                outn = Vector((dn.y, -dn.x))
                yaw = math.degrees(math.atan2(dn.y, dn.x))
                s = k0 + 0.45
                while s < k1 - 0.45:
                    p = A + dn * s
                    # 埋进塔里的那 0.3 不放
                    if s > 0.3 and s < L - 0.3:
                        cc = p + outn * 0.15
                        dent.append(((cc.x, cc.y, EAVE_Z + 0.19), (0.07, 0.1, 0.1), yaw))
                    s += 0.15
    if dent:
        cobjs.append(boxes_obj("齿饰", dent, STONE))
    o = join(cobjs, P + "檐口")
    kit.tag(o, role="trim", label_zh="檐口线脚带齿饰")
    REP["counts"]["檐口段"] = nrun
    REP["counts"]["齿饰块"] = len(dent)
    note("檐口 9.15–9.75 外凸 0.45（压墙顶、往里盖到墙中线）%d 段，齿饰 %d 块；老虎窗处断开，北立面泳池挑出段 |x|<13.2 不做（ROOF 的 POOL_OVER）" % (nrun, len(dent)))


# =========================================================================== 阳台
def corbel_mesh(proj, hgt, wid):
    prof = [(0, 0), (0.1, 0), (0.16, 0.05), (0.24, 0.16), (0.36 * proj, 0.32 * hgt), (0.6 * proj, 0.62 * hgt),
            (0.85 * proj, 0.8 * hgt), (proj, 0.86 * hgt), (proj, hgt), (0, hgt)]
    # 本地：a = 出墙（-Y），b = 向上；厚 wid 沿 X
    def b():
        o = kit.extrude_polygon([(a, z) for a, z in prof], -wid / 2, wid / 2, STONE, "牛腿")
        me = o.data
        me.transform(Matrix.Translation(o.location))
        # (a, z, t) -> (t, -a, z)
        M = Matrix(((0, 0, 1, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        me.transform(M)
        o.location = (0, 0, 0)
        kit.uv_world_box(o)
        if PL == "near":
            kit.bevel(o, 0.01, 2)
        return o
    return b, ("corbel", round(proj, 3), round(hgt, 3), round(wid, 3), PL)


def build_balconies():
    for b in plan.building()["balconies"]:
        poly = b["polygon"]
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        fz = float(b["floor_z"])
        south = y1 < 0
        wall_y = y1 if south else y0
        far_y = y0 if south else y1
        sg = -1 if south else 1                              # 朝外 y 方向
        slab = kit.extrude_polygon(poly, fz - 0.25, fz, STONE, P + "阳台板_" + b["id"])
        kit.tag(slab, role="floor", label_zh=b["name_zh"], room=b["rooms"][0], level="F2", collide=True)
        ie = 0.07                                            # 板边线脚收进板边，不出阳台范围
        ze = fz - 0.35                                       # 挂在板底下的一道小线脚
        edge = [(x0 + ie, wall_y, ze), (x0 + ie, far_y - sg * ie, ze), (x1 - ie, far_y - sg * ie, ze), (x1 - ie, wall_y, ze)]
        if not south:
            edge = edge[::-1]
        eprof = [(-0.01, 0), (0.04, 0), (0.06, 0.03), (0.06, 0.08), (0.03, 0.1), (-0.01, 0.1)]
        eo = kit.sweep(edge, eprof, mat=STONE, name=P + "阳台板边线脚", smooth_deg=35)
        kit.tag(eo, role="trim")
        depth = abs(far_y - wall_y)
        n = 4 if "4" in b.get("supports_zh", "") else 2
        if n == 4:
            xs_c = [-3.15, -2.25, 2.25, 3.15]
        else:
            xs_c = [x0 + 0.55, x1 - 0.55]
        rot = parts.yaw_for_outward(0, sg)
        bfn, k = corbel_mesh(min(depth - 0.3, 1.4), 0.7, 0.32)
        for cx in xs_c:
            comp(k, bfn, P + "牛腿", (cx, wall_y, fz - 0.25 - 0.7), rot, "trim", label_zh="石雕牛腿")
        ins = 0.23                                           # 望柱帽半宽 0.22，整个栏杆落在阳台板里
        path =[(x0 + ins, wall_y, fz), (x0 + ins, far_y - sg * ins, fz), (x1 - ins, far_y - sg * ins, fz), (x1 - ins, wall_y, fz)]
        _balustrade_round(path, float(b["guard_h"]), "near", spacing=0.22, name=P + "石栏杆_" + b["id"],
                               label_zh=b["name_zh"] + "石栏杆", room=b["rooms"][0])
        if PATCH:
            # 改动：瓶柱内侧一道 10 mm 夹层透明玻璃挡板，下压底座顶（+0.16）、上顶扶手底（+1.06），栏杆间距不改
            gh = float(b["guard_h"])
            ctr = Vector(((x0 + x1) / 2, (wall_y + far_y) / 2))
            gb = []
            for a, c2 in zip(path, path[1:]):
                A, B = Vector(a[:2]), Vector(c2[:2])
                dvec = B - A
                L = dvec.length
                nin = Vector((-dvec.y, dvec.x)) / L
                if nin.dot(ctr - (A + B) / 2) < 0:
                    nin = -nin
                m = (A + B) / 2 + nin * 0.1
                gb.append(((m.x, m.y, fz + 0.16 + (gh - 0.14 - 0.16) / 2), (L, 0.01, gh - 0.14 - 0.16),
                           math.degrees(math.atan2(dvec.y, dvec.x))))
            boxes_obj(P + "阳台玻璃挡板_" + b["id"], gb, GLASS, role="railing", web_role="glass",
                      label_zh=b["name_zh"] + "夹层玻璃挡板（改动）", room=b["rooms"][0])
            REP.setdefault("patch", []).append(dict(id=b["id"], what="石栏杆内侧加 10 mm 夹层玻璃挡板",
                                                     glass_z=[round(fz + 0.16, 3), round(fz + gh - 0.14, 3)],
                                                     glass_len=round(sum(x[1][0] for x in gb), 2), offset_in=0.1))
        BALC_COLL.append((b, path, fz))
    REP["counts"]["阳台"] = len(plan.building()["balconies"])
    note("阳台 3 个：石板厚 0.25（顶 = 4.95）、板边线脚、石雕牛腿（门楼 4 个避开门洞拱、两个花园阳台各 2 个）；"
         "石栏杆高 1.2，瓶柱中距 0.22（最宽处净距 0.076 ≤ 0.09）")


# =========================================================================== 十二生肖大钟
def font():
    for p in ("/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
              "/System/Library/Fonts/STHeiti Medium.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc"):
        if os.path.exists(p):
            try:
                return bpy.data.fonts.load(p, check_existing=True)
            except Exception as e:      # noqa: BLE001
                kit.warn("字体载不进：%s %s" % (p, e))
    return None


def text_mesh(ch, size, f, m, name):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = ch
    cu.font = f
    cu.size = size
    cu.extrude = 0.006
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 3 if PL == "near" else 2
    o = bpy.data.objects.new(name, cu)
    kit._coll(None).objects.link(o)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(o, do_unlink=True)
    if len(me.vertices) == 0:
        bpy.data.meshes.remove(me)
        return None
    ob = bpy.data.objects.new(name, me)
    kit._coll(None).objects.link(ob)
    kit._assign(ob, [m])
    return ob


def build_clock():
    g = plan.tower("T_GATE")["clock"]
    cx, cy, cz = g["center"]
    R = float(g["diameter"]) / 2
    seg = 64 if PL == "near" else 32
    blue = mat.paint("#1F3768", 0.35, name="珐琅_宝蓝")
    cream = mat.paint("#F0E6C9", 0.3, name="珐琅_米白")
    objs = []
    # 本地：钟面在 XY，+Z 朝外；最后转到立面（Rx 90°：本地 z -> 世界 -y）
    objs.append(kit.lathe([(R - 0.12, 0.0), (R + 0.16, 0.0), (R + 0.16, 0.06), (R + 0.1, 0.13), (R + 0.02, 0.16),
                           (R - 0.06, 0.15), (R - 0.12, 0.1)], seg, (0, 0, 0), None, STONE, "钟框"))
    objs.append(kit.lathe([(0, 0), (R - 0.1, 0), (R - 0.1, 0.05), (0, 0.05)], seg, (0, 0, 0), None, blue, "钟面"))
    objs.append(kit.lathe([(0, 0.05), (R * 0.56, 0.05), (R * 0.56, 0.065), (0, 0.065)], seg, (0, 0, 0), None, cream, "内圈"))
    names = "鼠牛虎兔龙蛇马羊猴鸡狗猪"
    f = None if MOB else font()
    rm = R * 0.76
    med = kit.lathe([(0, 0.05), (0.17, 0.05), (0.17, 0.07), (0.14, 0.09), (0, 0.095)], 24 if PL == "near" else 12,
                    (0, 0, 0), None, GOLD, "生肖圆章")
    objs.append(med)
    for i in range(12):
        a = math.radians(90 - 30 * i)
        x, y = rm * math.cos(a), rm * math.sin(a)
        if i == 0:
            med.location = (x, y, 0)
        else:
            m2 = med.copy()
            m2.data = med.data.copy()
            m2.location = (x, y, 0)
            kit._coll(None).objects.link(m2)
            objs.append(m2)
        if f is not None:
            t = text_mesh(names[i], 0.2, f, blue, "生肖字")
            if t is not None:
                t.location = (x, y, 0.1)
                objs.append(t)
        tick = boxes_obj("刻度", [((R * 0.5 * math.cos(a), R * 0.5 * math.sin(a), 0.075), (0.04, 0.12, 0.02), 90 - 30 * i + 90)], GOLD)
        objs.append(tick)
    if f is None and not MOB:
        kit.warn("十二生肖字没做成（没有可用的中文字体），只有金色圆章")
    clock = join(objs, P + "十二生肖大钟")
    clock.location = (cx, cy, cz)
    clock.rotation_euler = (math.radians(90), 0, 0)
    kit.tag(clock, role="wall_mounted", label_zh="十二生肖大钟", clickable=True, room="RF_GATE")
    # 指针（单独物体，原点在钟心，网页可绕本地 Z 转）
    for nm, ln, wd, ang, zz in (("时针", 0.5, 0.07, 60, 0.1), ("分针", 0.78, 0.045, -60, 0.12)):
        h = boxes_obj(nm, [((0, ln / 2 - 0.08, zz), (wd, ln, 0.015), 0)], GOLD)
        h2 = kit.lathe([(0, zz - 0.01), (0.07, zz - 0.01), (0.07, zz + 0.012), (0, zz + 0.012)], 16, (0, 0, 0), None, GOLD, "钟心")
        hh = join([h, h2], P + "大钟_" + nm)
        hh.data.transform(Matrix.Rotation(math.radians(ang), 4, "Z"))
        hh.location = (cx, cy, cz)
        hh.rotation_euler = (math.radians(90), 0, 0)
        kit.tag(hh, role="wall_mounted", label_zh="大钟" + nm, anim="clock_hand", x_rot_axis="local_z")
    note("十二生肖大钟：直径 2.6、中心 (0,-1.5,12.3)，石框 + 宝蓝珐琅钟面 + 12 个金色圆章%s + 金色指针（单独物体，原点在钟心）"
         % ("（刻生肖字）" if f is not None else ""))


# =========================================================================== 越界自查（改动/E7）
def zone_selfcheck(coll):
    poly = SKIN
    balc = [b["polygon"] for b in plan.building()["balconies"]]
    tur = [(tu["center"][0], tu["center"][1], float(tu["radius"])) for tu in plan.tower("T_GATE").get("turrets") or []]
    bad = []
    nv = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        M = o.matrix_world
        corners = [M @ Vector(c) for c in o.bound_box]
        def ok(p):
            if p.z < -0.05 or p.z > 23.55:
                return False
            if plan.point_in_polygon((p.x, p.y), poly, 0.0):
                return True
            if any(plan.point_in_polygon((p.x, p.y), b, 0.05) for b in balc):
                return True
            if any(math.hypot(p.x - tx, p.y - ty) <= tr + 0.5 for tx, ty, tr in tur):
                return True                                  # 门楼小角塔外皮 + 0.5（同 SHELL_A 的口径）
            return plan.dist_point_polygon((p.x, p.y), poly) <= 0.5 + 1e-3
        if all(ok(p) for p in corners):
            continue
        me = o.evaluated_get(dg).data
        out = 0
        worst = None
        for v in me.vertices:
            p = M @ v.co
            nv += 1
            if not ok(p):
                out += 1
                worst = (round(p.x, 2), round(p.y, 2), round(p.z, 2))
        if out:
            bad.append(dict(name=o.name, verts_out=out, e_g=worst))
    return dict(rule="城堡外皮多边形（楼梯塔按改动 外皮半径 2.505）+ 0.5 m 外凸余量（改动）+ 门楼小角塔外皮 + 0.5 + 三个阳台多边形；z 0–23.5；按网格顶点查",
                outside=bad, ok=not bad)


# =========================================================================== 和 SHELL_A 对齐检查（near 跑）
def append_shell_a():
    p = os.path.join(OUT, "SHELL_A.blend")
    if not os.path.exists(p):
        return None
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        dst.objects = list(src.objects)
    c = bpy.data.collections.new("_SHELL_A参考")
    bpy.context.scene.collection.children.link(c)
    n = 0
    for o in dst.objects:
        if o is None:
            continue
        if o.type in ("CAMERA",):
            continue
        c.objects.link(o)
        n += 1
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()[:8]
    return dict(path=p, sha8=h, objects=n, mtime=time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p))),
                coll=c)


def align_check(coll):
    sc = bpy.context.scene
    lc = bpy.context.view_layer.layer_collection.children.get(coll.name)
    lc.exclude = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    def hit(org, dvec, dist):
        h, loc, nrm, idx, ob, mx = sc.ray_cast(dg, Vector(org), Vector(dvec).normalized(), distance=dist)
        return (loc, ob) if h else (None, None)
    res = dict(openings_checked=0, holes_ok=0, mismatch=[])
    for op in plan.openings():
        w = plan.wall(op["wall"])
        if w["kind"] == "virtual" or op["kind"] == "open":
            continue
        loc, rot, ne, t = placement(op)
        W, H = float(op["width"]), float(op["height"])
        bc = Vector(op["bottom_center"])
        tan = Vector((-ne.y, ne.x, 0))
        start_off = 0.6
        probes_in = [(0, 0.5 * H), (W / 2 - 0.06, min(0.4, H * 0.3)), (-(W / 2 - 0.06), min(0.4, H * 0.3)),
                     (0, (H - 0.06) if op.get("shape") != "round" else H * 0.5)]
        probes_out = [(W / 2 + 0.08, H * 0.4), (-(W / 2 + 0.08), H * 0.4)]
        if op.get("shape") in ("rect", None):
            probes_out.append((0, H + 0.08))
        bad = []
        for (s, z) in probes_in:
            org = bc + tan * s + Vector((0, 0, z)) + ne * (t / 2 + start_off)
            p, ob = hit(org, -ne, start_off + t + 0.02)
            if p is not None:
                bad.append("洞里探到墙(%s,%.2f)" % (ob.name[:28], z))
        for (s, z) in probes_out:
            org = bc + tan * s + Vector((0, 0, z)) + ne * (t / 2 + start_off)
            p, ob = hit(org, -ne, start_off + t + 0.02)
            if p is None:
                bad.append("洞外没墙(s=%.2f,z=%.2f)" % (s, z))
        res["openings_checked"] += 1
        if bad:
            res["mismatch"].append(dict(id=op["id"], kind=op["kind"], issues=bad))
        else:
            res["holes_ok"] += 1
    # 塔上窗洞
    tw_ok = tw_n = 0
    for tw in plan.towers():
        uw = tw.get("upper_windows")
        if not uw:
            continue
        c = tw["center"]
        sides = int(tw["sides"])
        ap = float(tw["radius"]) * math.cos(math.pi / sides) + 0.3
        for k in range(0, sides, max(1, sides // int(uw["count"]))):
            a = 2 * math.pi * (k + 0.5) / sides
            d = Vector((math.cos(a), math.sin(a), 0))
            org = Vector((c[0], c[1], (uw["z"][0] + uw["z"][1]) / 2 - 0.3)) + d * (ap + 0.5)
            p, ob = hit(org, -d, 1.15)
            tw_n += 1
            if p is None or (ob is not None and "塔身" not in ob.name):
                tw_ok += 1
    res["tower_upper_windows"] = "%d/%d 个洞对上" % (tw_ok, tw_n)
    # 墙顶、塔顶高度
    tops = []
    for name, x, y, want in (("南立面西段墙顶", -9.0, 0.0, 9.15), ("南立面东段墙顶", 9.0, 0.0, 9.15), ("北立面墙顶", 17.0, 25.0, 9.15),
                             ("西立面墙顶", -24.0, 7.0, 9.15), ("东立面墙顶", 24.0, 18.0, 9.15),
                             ("西南角塔墙顶", -24.0 + 3.43, 0.0, 12.9), ("东北角塔墙顶", 24.0 - 3.43, 25.0, 12.9),
                             ("东楼梯塔墙顶", 26.7 + 2.27, 12.0, 12.0), ("西楼梯塔墙顶", -26.7 - 2.27, 12.0, 12.0),
                             ("门楼小角塔顶", -4.3, -1.2, 20.0), ("门楼小角塔顶", 4.3, 5.0, 20.0)):
        p, ob = hit((x, y, 40.0), (0, 0, -1), 40.0)
        z = round(p.z, 3) if p is not None else None
        tops.append(dict(where=name, x=x, y=y, want=want, got=z, ok=(z is not None and abs(z - want) < 0.03),
                         obj=(ob.name if ob else None)))
    res["tops"] = tops
    lc.exclude = False
    bpy.context.view_layer.update()
    return res


def qa_scene():
    c = bpy.data.collections.new("_QA地面")
    bpy.context.scene.collection.children.link(c)
    g = kit.box((400, 400, 0.1), (0, 0, -0.05), None, "草坪", "QA草地", c)
    return c


# =========================================================================== 主流程
def build(coll):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import SHELL_B_r5 as r5
    global R5, doors
    R5 = r5
    import importlib
    doors = importlib.import_module("SHELL_B_门")
    doors.reset()
    roof_setup()
    build_roofs()
    build_dormers()
    build_chimneys()
    build_gutters()
    build_towers()
    build_tower_upper_windows()
    build_gate_tower_trim()
    build_mouldings()
    build_balconies()
    build_clock()
    build_openings()
    # 第 5 版：换料、窗帘、石雕、家徽、正门、壁灯等（全在 SHELL_B_r5.py，洞口和碰撞不动）
    REP["r5"] = r5.apply(sys.modules[__name__], coll)
    note("第 5 版补充：%s" % json.dumps(REP["r5"], ensure_ascii=False))


R5 = None
doors = None


def main():
    global PL, MOB, LOD, SKIN, HL, PATCH, OUT, WORK
    args = kit.parse_args([("code", CODE), ("lod", "near"), ("tag", ""), ("patch", "1"), ("views", "all"),
                           ("qadir", ""), ("nosave", "0")])
    PATCH = args.patch == "1"
    TAG = args.tag
    LOD = args.lod
    PL = "near" if LOD == "near" else "far"
    MOB = LOD == "mobile"
    HL = "far" if MOB else "near"                 # 主角构件（尖顶、老虎窗、烟囱）桌面也用近景
    if getattr(args, "out", None):
        OUT = args.out
        WORK = os.path.join(OUT, "_SHELL_B")
    os.makedirs(WORK, exist_ok=True)
    t0 = time.time()
    kit.reset_scene()
    parts._CACHE.clear()
    SKIN = skin_poly()
    coll = kit.use(kit.collection(CODE))
    build(coll)
    # 清掉 parts 的临时集合（若有）
    tc = bpy.data.collections.get(parts.TMP)
    if tc is not None:
        for o in list(tc.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(tc)
    if LOD != "near":
        # 网页版控贴图套数：铸铁_黑（带贴图）换成漆金属_黑（常数），铁艺栏杆、落水管、门铰链都按黑漆铁件
        swap = mat.get("漆金属_黑")
        nsw = 0
        for me in {o.data for o in kit._objs(coll) if o.type == "MESH"}:
            for i, m in enumerate(me.materials):
                if m is not None and m.name.split(".")[0] == IRON:
                    me.materials[i] = swap
                    nsw += 1
        note("网页版：铸铁_黑 换成 漆金属_黑（%d 个材质槽），控贴图套数" % nsw)
    kit.tag_all(coll, module=CODE)
    st = kit.stats(coll)
    # 按类统计三角形（去掉 .001 后缀和洞口号）
    dg = bpy.context.evaluated_depsgraph_get()
    cat = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        k = o.name.split(".")[0].replace(P, "")
        for sep in ("_O", "_B_", "_T_", "_R_"):
            if sep in k:
                k = k.split(sep)[0]
        t = sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
        cat[k] = cat.get(k, 0) + t
    st["tris_by_kind"] = dict(sorted(cat.items(), key=lambda x: -x[1]))
    zc = zone_selfcheck(coll)
    st["zone_selfcheck"] = zc
    st["lod"] = LOD
    st["build_s"] = round(time.time() - t0, 1)
    st["report"] = {k: v for k, v in REP.items()}
    st["parts_tri"] = dict(parts.TRI)
    kit.log("%s 三角面 %d（去重 %d），材质 %d，贴图 %d，越界 %d" % (LOD, st["tris_total"], st["tris_unique"],
                                                             st["n_materials"], st["n_images"], len(zc["outside"])))
    st["patch"] = PATCH
    st["tag"] = TAG
    st["juliet_audit"] = juliet_audit()
    st["tower_roof_check"] = tower_roof_check()
    if LOD == "near":
        if args.nosave != "1":
            R5.sq.pack_all()
            st["blend"] = kit.save_blend(os.path.join(OUT, CODE + TAG + ".blend"))
        a = append_shell_a()
        if a:
            st["shell_a"] = {k: v for k, v in a.items() if k != "coll"}
            st["align"] = align_check(coll)
            if getattr(args, "out", None):              # 草稿：连外墙一起存一份给真光看
                R5.sq.pack_all()
                kit.save_blend(os.path.join(OUT, "合看_SHELL_AB.blend"))
        st["floating"] = kit.floating_check(coll)
        qa_scene()
        qa = os.path.join(ROOT, "qa", "modules", CODE, args.qadir) if args.qadir else os.path.join(ROOT, "qa", "modules", CODE)
        cmp_views = [("对比_西南角塔上段窗", (-14.5, -3.5, 12.5), (-20.3, 0.7, 10.5), 40.0),
                     ("对比_东墙窗贴楼梯塔", (26.2, 5.0, 2.2), (24.3, 10.5, 2.2), 28.0)]
        views = [("屋顶天际线_山字形", (30, -35, 3), (0, 5, 13), 26.0),
                 ("西翼屋顶老虎窗烟囱", (-30, -10, 14), (-19, 10, 14), 26.0),
                 ("近景_正门门楼阳台大钟", (6.5, -13.5, 2.2), (0, -1.5, 7.5), 24.0),
                 ("近景_东南角塔托架环尖顶", (33.0, -9.0, 13.0), (23.5, 0.5, 15.5), 30.0),
                 ("正立面全景", (0, -40, 1.7), (0, 5, 7), 24.0),
                 ("北立面阳台落水管", (6, 52, 5), (0, 22, 7), 26.0),
                 ("近景_十二生肖大钟", (0.0, -7.5, 12.3), (0.0, -1.5, 12.3), 55.0)]
        if PATCH and args.views == "all":
            for nm, oid, dist, lens, ins, dz, aim in (("近景_影音室气窗_OF1_017", "OF1_017", 5.0, 30.0, False, -0.9, 0.85),
                                                      ("近景_宠物角玻璃墙气窗防撞条_OF1_020", "OF1_020", 7.0, 30.0, False, 0.3, 0.45),
                                                      ("近景_客厅落地门防撞条_OF1_013", "OF1_013", 4.5, 30.0, False, 0.3, 0.45),
                                                      ("近景_主卧窗外护栏_OF2_110", "OF2_110", 4.0, 30.0, False, 0.3, 0.45),
                                                      ("近景_孩子房窗限位器_OF2_100", "OF2_100", 1.6, 24.0, True, 0.0, 0.45)):
                c, tg, ln = op_view(oid, dist, lens, ins, dz=dz, aim=aim)
                views.append((nm, c, tg, ln))
        if args.views == "v4":
            c, tg, ln = op_view("OF2_090", 1.6, 24.0, True, dz=0.0, aim=0.45)
            views = [("近景_画室窗限位器_OF2_090", c, tg, ln)]
        if args.views == "cmp":
            views = cmp_views
        elif args.views == "allcmp":
            views = views + cmp_views
        if getattr(args, "quick", False):
            views = views[:1]
        st["renders"] = []
        if not getattr(args, "no_render", False):
            for nm, loc, tgt, lens in views:
                st["renders"].append(kit.qa_render(os.path.join(qa, nm + ".png"), loc, tgt, lens, world="day"))
            # 前后对比：左 = 补丁前（_v2对比/前/），右 = 补丁后，中间 8 像素白缝
            if PATCH and args.views in ("allcmp", "cmp"):
                cdir = os.path.join(ROOT, "qa", "modules", CODE, "_v2对比")
                for nm, _, _, _ in cmp_views:
                    a, b = os.path.join(cdir, "前", nm + ".png"), os.path.join(qa, nm + ".png")
                    if os.path.exists(a) and os.path.exists(b):
                        st["renders"].append(compose(a, b, os.path.join(cdir, "前后对比_" + nm.replace("对比_", "") + ".png")))
    else:
        st["floating"] = kit.floating_check(coll)
        name = CODE + TAG + (".glb" if LOD == "far" else "-手机.glb")
        if not getattr(args, "no_export", False):
            st["glb"] = kit.export_glb(os.path.join(OUT, name), coll, root=CODE)
            st["r5_emissive_patched"] = R5.patch_glb(os.path.join(OUT, name))
        if LOD == "far" and PATCH:
            cc = build_colliders()
            cs = kit.stats(cc)
            st["collider"] = dict(objects=cs["mesh_objects"], tris=cs["tris_total"], bbox=cs["bbox"])
            if not getattr(args, "no_export", False):
                st["collider"]["glb"] = kit.export_glb(os.path.join(OUT, CODE + TAG + "-碰撞.glb"), cc, lights=False,
                                                        anim=False, instancing=False, root=CODE)
            note("碰撞件 %d 个、%d 三角" % (cs["mesh_objects"], cs["tris_total"]))
    st["warnings"] = list(kit.WARNINGS)
    st["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(WORK, "stats_%s%s.json" % (LOD, TAG)), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    kit.log("完成 %s，用时 %.1f s" % (LOD, time.time() - t0))


DOOR_FRAMES = []    # [(洞口号, 名, [(中心, 尺寸, 绕Z度)])]：每樘门框单独一个碰撞件
BALC_COLL = []      # [(阳台, 栏杆折线, 楼面z)]
COLL_BOXES = []     # [(中心, 尺寸, 绕Z度)]：填块、玻璃墙固定格、烟囱
SPIRES = []         # [(cx, cy, 檐口z, 檐口半径, 锥高)]


def build_colliders():
    """碰撞件（web/数据约定 4.3，role=collider）：阳台板、阳台栏杆（含玻璃挡板，整段一个长方体）、E22 填块、
    玻璃墙固定格、四块坡屋面（平面）、烟囱、尖顶（8 边锥）。门扇不进（门洞留空，网页能穿门）。"""
    cc = kit.collection(CODE + "_碰撞")
    prev = kit._DEFAULT_COLL
    kit.use(cc)
    objs = []
    for b, path, fz in BALC_COLL:
        objs.append(kit.extrude_polygon(b["polygon"], fz - 0.25, fz, None, P + "碰撞_阳台板_" + b["id"]))
        gh = float(b["guard_h"])
        bx = []
        for a, c2 in zip(path, path[1:]):
            A, B = Vector(a[:2]), Vector(c2[:2])
            d = B - A
            m = (A + B) / 2
            bx.append(((m.x, m.y, fz + gh / 2), (d.length + 0.32, 0.32, gh), math.degrees(math.atan2(d.y, d.x))))
        objs.append(boxes_obj(P + "碰撞_阳台栏杆_" + b["id"], bx, None, role="collider"))
    objs.append(boxes_obj(P + "碰撞_填块烟囱玻璃墙", COLL_BOXES, None, role="collider"))
    for oid, nm, fb in DOOR_FRAMES:
        o = boxes_obj(P + "碰撞_门框_" + oid, fb, None, role="collider", label_zh="门框（碰撞，门扇不进）", x_opening=oid)
        objs.append(o)
    bm = bmesh.new()
    for r, faces, planes, _, C in ROOFS:
        for f in faces:
            bm.faces.new([bm.verts.new(tuple(p)) for p in f])
    cut_towers(bm, "碰撞_坡屋面")                           # v4（合装 A1）：塔顶秘密基地能走进去
    objs.append(kit._from_bm(P + "碰撞_坡屋面", bm, None, (0, 0, 0), None, None))
    for i, (x, y, z, R, hh) in enumerate(SPIRES):
        objs.append(kit.lathe([(0, 0), (R, 0), (0, hh)], 8, (x, y, z), None, None, P + "碰撞_尖顶"))
    for o in objs:
        kit.tag(o, role="collider", collide=True, module=CODE)
    kit._DEFAULT_COLL = prev
    return cc


def tower_roof_check():
    """v4 自查（合装 A1）：四个角塔外皮里、9.15–12.9（塔墙顶）打竖直射线（上下各一遍）+ 查顶点，看有没有屋面件。"""
    from mathutils.bvhtree import BVHTree
    keys = ("板岩屋面", "屋脊斜脊", "屋脊尖饰", "檐沟", "老虎窗", "烟囱", "碰撞_坡屋面")
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(P) and any(k in o.name for k in keys)]
    verts, polys = [], []
    for o in objs:
        mw = o.matrix_world
        base = len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys) if polys else None
    z0, z1 = EAVE_Z, 12.9
    out = []
    for t in corner_towers():
        poly = tower_cut_poly(t)
        cx, cy = float(t["center"][0]), float(t["center"][1])
        r_in = math.dist(poly[0], (cx, cy)) * math.cos(math.pi / 16) - 0.02
        rays = hits = 0
        pts = []
        nstep = int(r_in / 0.1)
        for i in range(-nstep, nstep + 1):
            for j in range(-nstep, nstep + 1):
                x, y = cx + i * 0.1, cy + j * 0.1
                if math.dist((x, y), (cx, cy)) > r_in:
                    continue
                rays += 2
                if tree is None:
                    continue
                for org, dn in (((x, y, z0 + 0.001), (0, 0, 1)), ((x, y, z1), (0, 0, -1))):
                    loc, nrm, idx, dd = tree.ray_cast(Vector(org), Vector(dn), z1 - z0 - 0.001)
                    if loc is not None:
                        hits += 1
                        if len(pts) < 5:
                            pts.append([round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)])
        nv = sum(1 for v in verts if z0 + 0.001 < v.z < z1 and in_poly(poly, v, eps=0.005))
        out.append(dict(tower=t["id"], rays=rays, hits=hits, verts_inside=nv, sample_hits=pts, z=[z0, z1],
                        r_check=round(r_in, 3), objs=len(objs)))
    return out


def juliet_audit():
    """自查：二层以上外窗窗台 < 0.9 的逐扇查窗外护栏在不在、顶多高（不算尖饰）、立杆缝多宽。"""
    rec = {r["id"]: r for r in REP.get("juliet", [])}
    out = []
    for op in plan.openings(kind="window"):
        w = plan.wall(op["wall"])
        if w["level"] not in ("F2", "RF") or w["kind"] != "exterior" or float(op["sill"]) >= 0.9:
            continue
        objs = [o for o in bpy.data.objects if o.name.startswith(P + "窗外护栏_" + op["id"])]
        tops = []
        for o in objs:
            if o.type == "MESH":
                hr = rec.get(op["id"], {}).get("top_z")
                tops.append(round(max((o.matrix_world @ v.co).z for v in o.data.vertices), 3))
        r = rec.get(op["id"], {})
        out.append(dict(id=op["id"], room=op["rooms"][0], sill=float(op["sill"]), railing=bool(objs), pieces=len(objs),
                        top_rail_z=r.get("top_z"), floor_z=r.get("floor_z"), max_z_with_finial=max(tops) if tops else None,
                        gap_max=r.get("gap_max"),
                        ok=bool(objs) and r.get("top_z", 0) - r.get("floor_z", 0) >= 1.1 - 1e-6 and (r.get("gap_max") or 1) <= 0.11))
    return out


def op_view(oid, dist, lens, inside=False, dz=0.3, aim=0.45):
    op = plan.opening(oid)
    loc, rot, ne, t = placement(op)
    bc = op["bottom_center"]
    mid = bc[2] + float(op["height"]) * aim
    s = -1 if inside else 1
    cam = (bc[0] + s * ne.x * (t / 2 + dist) + 0.35 * -ne.y, bc[1] + s * ne.y * (t / 2 + dist) + 0.35 * ne.x, mid + dz)
    return cam, (bc[0], bc[1], mid), lens


def compose(a, b, out):
    import numpy as np
    ia, ib = bpy.data.images.load(a), bpy.data.images.load(b)
    w, h = ia.size
    pa = np.empty(w * h * 4, np.float32)
    pb = np.empty(w * h * 4, np.float32)
    ia.pixels.foreach_get(pa)
    ib.pixels.foreach_get(pb)
    c = np.concatenate([pa.reshape(h, w, 4), np.ones((h, 8, 4), np.float32), pb.reshape(h, w, 4)], axis=1)
    im = bpy.data.images.new("前后对比", w * 2 + 8, h, alpha=False)
    im.pixels.foreach_set(c.ravel())
    im.filepath_raw = out
    im.file_format = "PNG"
    im.save()
    kit.log("对比图 %s" % out)
    return out


PL = "near"
HL = "near"
PATCH = True
MOB = False
LOD = "near"
SKIN = []
main()

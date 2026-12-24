# -*- coding: utf-8 -*-
"""
plan.py —— 读取总图 master_plan.json，给建模脚本提供查询函数。

不依赖 bpy：在 Blender 里和普通 python3 里都能用。

总图路径：默认 <ROOT>/00-设计/master_plan.json；环境变量 CASTLE_PLAN 可覆盖；
也可以在代码里 plan.load("路径") 显式指定（之后所有模块级函数都用它）。

坐标约定（全项目统一）：单位米，Z 朝上；原点 = 城堡正门门槛中心；+Y = 进门面朝屋里（"北"）；
+X = 进屋后右手边（"东"）；-X = 左手边（"西"）。

模块级常用函数（内部用一个缓存的默认总图）：
    level(id) / levels()                 楼层
    room(id) / rooms(level=, module=)    房间（自动补 area_m2、centroid、bbox）
    walls(level=None) / wall(id)         墙（自动补 length、dir、normal、angle_deg）
    openings(wall_id=None, room_id=None) 洞口（算出世界坐标、朝向、两侧房间）
    module(code) / modules() / zones(code)
    wish(id) / wishes() / cameras(...) / panoramas() / building() / outdoor() / rooftop() / site()
几何小工具：point_in_polygon、polygon_area、polygon_centroid、polygon_bbox、dist_point_polygon
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(HERE))
DEFAULT_PLAN = os.path.join(ROOT, "00-设计", "master_plan.json")


class PlanError(Exception):
    """总图缺字段、找不到 id 等错误（信息里写明文件、位置、可选 id）。"""


# ---------------------------------------------------------------- 几何小工具
def polygon_area(poly):
    """多边形面积（m²，取绝对值）。poly = [[x,y],...]，首尾不必重复。"""
    s = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i][0], poly[i][1]
        x1, y1 = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        s += x0 * y1 - x1 * y0
    return abs(s) * 0.5


def polygon_signed_area(poly):
    s = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i][0], poly[i][1]
        x1, y1 = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        s += x0 * y1 - x1 * y0
    return s * 0.5


def polygon_centroid(poly):
    """多边形形心 [x, y]（面积为 0 时退化为顶点平均）。"""
    a = polygon_signed_area(poly)
    n = len(poly)
    if abs(a) < 1e-12:
        return [sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n]
    cx = cy = 0.0
    for i in range(n):
        x0, y0 = poly[i][0], poly[i][1]
        x1, y1 = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        c = x0 * y1 - x1 * y0
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return [cx / (6 * a), cy / (6 * a)]


def polygon_bbox(poly):
    """[xmin, ymin, xmax, ymax]"""
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return [min(xs), min(ys), max(xs), max(ys)]


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-18:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_point_polygon(pt, poly):
    """点到多边形边界的最短距离（不分内外）。"""
    px, py = pt[0], pt[1]
    n = len(poly)
    return min(_seg_dist(px, py, poly[i][0], poly[i][1], poly[(i + 1) % n][0], poly[(i + 1) % n][1])
               for i in range(n))


def point_in_polygon(pt, poly, tol=0.0):
    """点是否在多边形内（射线法）。tol>0 时：在边界外 tol 米以内也算在内。"""
    x, y = pt[0], pt[1]
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i][0], poly[i][1]
        xj, yj = poly[j][0], poly[j][1]
        if (yi > y) != (yj > y):
            xc = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < xc:
                inside = not inside
        j = i
    if inside:
        return True
    if tol > 0:
        return dist_point_polygon(pt, poly) <= tol
    return False


def circle_polygon(center, radius, segments=48):
    """圆 → 多边形点列（逆时针）。"""
    cx, cy = center[0], center[1]
    return [[cx + radius * math.cos(2 * math.pi * i / segments),
             cy + radius * math.sin(2 * math.pi * i / segments)] for i in range(segments)]


# ---------------------------------------------------------------- 总图对象
class Plan(object):
    def __init__(self, path=None, data=None):
        self.path = path or "<内存>"
        if data is None:
            if not os.path.isfile(path):
                raise PlanError("找不到总图文件：%s（可设环境变量 CASTLE_PLAN 指定）" % path)
            with open(path, "r", encoding="utf-8") as f:
                try:
                    data = json.load(f)
                except ValueError as e:
                    raise PlanError("总图 JSON 格式错误：%s：%s" % (path, e))
        self.data = data
        self._walls = None
        self._openings = None

    # ---- 内部：取字段，缺了给清楚的报错
    def _req(self, d, key, where):
        if not isinstance(d, dict) or key not in d:
            have = ", ".join(sorted(d.keys())) if isinstance(d, dict) else type(d).__name__
            raise PlanError("总图缺字段：%s.%s（文件 %s；该处现有字段：%s）" % (where, key, self.path, have))
        return d[key]

    def _list(self, key, where="根"):
        v = self.data.get(key)
        if v is None:
            raise PlanError("总图缺字段：%s.%s（文件 %s）" % (where, key, self.path))
        return v

    def _find(self, items, id_, kind, idkey="id"):
        for it in items:
            if it.get(idkey) == id_:
                return it
        ids = [str(it.get(idkey)) for it in items]
        import difflib
        near = difflib.get_close_matches(str(id_), ids, n=5, cutoff=0.3)
        raise PlanError("总图里没有%s「%s」（文件 %s）。相近：%s；全部：%s" % (
            kind, id_, self.path, near or "无", ", ".join(ids[:60]) + (" …" if len(ids) > 60 else "")))

    # ---- 基本段
    @property
    def version(self):
        return self.data.get("version")

    def site(self):
        return self._req(self.data, "site", "根")

    def building(self):
        return self._req(self.data, "building", "根")

    def outdoor(self):
        return self._req(self.data, "outdoor", "根")

    def rooftop(self):
        return self._req(self.data, "rooftop", "根")

    # ---- 楼层
    def levels(self):
        return self._list("levels")

    def level(self, id_):
        lv = self._find(self.levels(), id_, "楼层")
        self._req(lv, "floor_z", "levels[%s]" % id_)
        return lv

    def floor_z(self, level_id):
        return float(self.level(level_id)["floor_z"])

    def ceiling_z(self, level_id):
        lv = self.level(level_id)
        if "ceiling_z" not in lv:
            raise PlanError("楼层 %s 没有 ceiling_z（文件 %s）" % (level_id, self.path))
        return float(lv["ceiling_z"])

    # ---- 房间
    def _room_aug(self, r):
        where = "rooms[%s]" % r.get("id")
        poly = self._req(r, "polygon", where)
        if len(poly) < 3:
            raise PlanError("%s.polygon 至少要 3 个点（文件 %s）" % (where, self.path))
        r.setdefault("area_m2", round(polygon_area(poly), 2))
        r["_area_calc"] = round(polygon_area(poly), 3)
        r["_centroid"] = polygon_centroid(poly)
        r["_bbox"] = polygon_bbox(poly)
        return r

    def rooms(self, level=None, module=None, side=None):
        out = []
        for r in self._list("rooms"):
            if level is not None and r.get("level") != level:
                continue
            if module is not None and r.get("module") != module:
                continue
            if side is not None and r.get("side") != side:
                continue
            out.append(self._room_aug(r))
        return out

    def room(self, id_):
        return self._room_aug(self._find(self._list("rooms"), id_, "房间"))

    def room_at(self, xy, level):
        """给一个平面点和楼层，返回所在房间（没有返回 None）。"""
        for r in self.rooms(level=level):
            if point_in_polygon(xy, r["polygon"]):
                return r
        return None

    def room_z(self, room_or_id):
        """房间的 [地面 z, 吊顶 z]（按所在楼层；楼层缺 ceiling_z 时吊顶取 None）。"""
        r = self.room(room_or_id) if isinstance(room_or_id, str) else room_or_id
        lv = self.level(self._req(r, "level", "rooms[%s]" % r.get("id")))
        return [float(lv["floor_z"]), float(lv["ceiling_z"]) if "ceiling_z" in lv else None]

    # ---- 模块
    def modules(self):
        return self._list("modules")

    def module(self, code):
        return self._find(self.modules(), code, "模块", idkey="code")

    def zones(self, code):
        """模块范围：[{"polygon":..,"z":[z0,z1]}...]。
        模块没写 zones 时，用它名下房间的多边形 + 楼层 floor_z..ceiling_z（屋顶层到 floor_z+6）兜底。"""
        m = self.module(code)
        zs = m.get("zones")
        if zs:
            out = []
            for i, z in enumerate(zs):
                where = "modules[%s].zones[%d]" % (code, i)
                poly = self._req(z, "polygon", where)
                zr = z.get("z", [-1e9, 1e9])
                out.append({"polygon": poly, "z": [float(zr[0]), float(zr[1])]})
            return out
        rids = m.get("rooms") or [r["id"] for r in self.rooms(module=code)]
        out = []
        for rid in rids:
            r = self.room(rid)
            lv = self.level(r["level"])
            z0 = float(lv["floor_z"])
            z1 = float(lv.get("ceiling_z", z0 + 6.0))
            out.append({"polygon": r["polygon"], "z": [z0, z1], "room": rid})
        if not out:
            raise PlanError("模块 %s 既没有 zones 也没有 rooms，无法确定范围（文件 %s）" % (code, self.path))
        return out

    # ---- 墙与洞口
    def walls(self, level=None):
        if self._walls is None:
            b = self.building()
            ws = self._req(b, "walls", "building")
            out = []
            for w in ws:
                where = "building.walls[%s]" % w.get("id")
                p0 = self._req(w, "p0", where)
                p1 = self._req(w, "p1", where)
                self._req(w, "thickness", where)
                self._req(w, "z", where)
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                L = math.hypot(dx, dy)
                if L < 1e-6:
                    raise PlanError("%s 长度为 0（文件 %s）" % (where, self.path))
                w["length"] = L
                w["dir"] = [dx / L, dy / L]
                w["normal"] = [-dy / L, dx / L]   # p0→p1 的左侧法线
                w["angle_deg"] = math.degrees(math.atan2(dy, dx))
                out.append(w)
            self._walls = out
        if level is None:
            return list(self._walls)
        return [w for w in self._walls if w.get("level") == level]

    def wall(self, id_):
        return self._find(self.walls(), id_, "墙")

    def _opening_aug(self, o):
        where = "building.openings[%s]" % o.get("id")
        w = self.wall(self._req(o, "wall", where))
        off = float(self._req(o, "center_offset", where))
        width = float(self._req(o, "width", where))
        height = float(self._req(o, "height", where))
        sill = float(o.get("sill", 0.0))
        p0 = w["p0"]
        d = w["dir"]
        n = w["normal"]
        wz0 = float(w["z"][0])
        # 窗台高 sill 从该层楼面完成面 floor_z 量（v1：一层外墙墙底 0.0、完成面 0.15）；
        # 墙底高于完成面或楼层查不到时退回墙底。sill_wall = 从墙底量的窗台高（kit.wall 用它开洞）。
        z0 = wz0
        lvid = w.get("level")
        if lvid is not None:
            try:
                fz = float(self.level(lvid)["floor_z"])
                if wz0 - 1e-6 <= fz <= float(w["z"][1]):
                    z0 = fz
            except PlanError:
                pass
        cx, cy = p0[0] + d[0] * off, p0[1] + d[1] * off
        o["sill"] = sill
        o["base_z"] = z0                                       # 窗台高的起算面（世界 z）
        o["sill_wall"] = round(z0 - wz0 + sill, 6)             # 从墙底量的窗台高
        o["center"] = [cx, cy, z0 + sill + height / 2.0]      # 洞口中心（世界坐标）
        o["bottom_center"] = [cx, cy, z0 + sill]               # 洞口底边中心
        o["start"] = [cx - d[0] * width / 2, cy - d[1] * width / 2]   # 洞口在墙中线上的两端
        o["end"] = [cx + d[0] * width / 2, cy + d[1] * width / 2]
        o["z"] = [z0 + sill, z0 + sill + height]
        o["normal"] = list(n)                                  # 墙的左法线（p0→p1 左侧）
        o["angle_deg"] = w["angle_deg"]                        # 墙方向角（从 +X 逆时针）
        o["facing_deg"] = math.degrees(math.atan2(n[1], n[0])) # 法线方向角
        o["wall_length"] = w["length"]
        o["wall_thickness"] = float(w["thickness"])
        # 洞口两侧各是哪个房间（左法线一侧 = "left"，另一侧 = "right"）
        probe = float(w["thickness"]) / 2 + 0.25
        lv = w.get("level")
        left = right = None
        if lv is not None and self.data.get("rooms"):
            rl = self.room_at([cx + n[0] * probe, cy + n[1] * probe], lv)
            rr = self.room_at([cx - n[0] * probe, cy - n[1] * probe], lv)
            left = rl["id"] if rl else None
            right = rr["id"] if rr else None
        o["side_rooms"] = {"left": left, "right": right}
        if not o.get("rooms"):
            o["rooms"] = [r for r in (left, right) if r]
        # 合理性检查
        warn = []
        if off - width / 2 < -1e-6 or off + width / 2 > w["length"] + 1e-6:
            warn.append("洞口超出墙长（墙长 %.2f，洞口 %.2f–%.2f）" % (w["length"], off - width / 2, off + width / 2))
        wz = float(w["z"][1]) - wz0
        if o["sill_wall"] + height > wz + 1e-6:
            warn.append("洞口顶 %.2f（从墙底量）高过墙高 %.2f" % (o["sill_wall"] + height, wz))
        o["warnings"] = warn
        return o

    def openings(self, wall_id=None, room_id=None, kind=None):
        if self._openings is None:
            b = self.building()
            ops = b.get("openings", [])
            self._openings = [self._opening_aug(o) for o in ops]
        out = []
        for o in self._openings:
            if wall_id is not None and o.get("wall") != wall_id:
                continue
            if room_id is not None and room_id not in (o.get("rooms") or []):
                continue
            if kind is not None and o.get("kind") != kind:
                continue
            out.append(o)
        return out

    def opening(self, id_):
        self.openings()
        return self._find(self._openings, id_, "洞口")

    # ---- 其它
    def towers(self, kind=None):
        """塔：kind = 'round' / 'square' / ...（v1 有 4 座角塔、T_STAIR_E/W 楼梯塔、T_GATE 门楼主塔，小角塔在 T_GATE.turrets）。"""
        ts = self.building().get("towers", [])
        return [t for t in ts if kind is None or t.get("kind") == kind]

    def tower(self, id_):
        return self._find(self.building().get("towers", []), id_, "塔")

    def turrets(self):
        """所有小角塔（各塔的 turrets 展开），每项补 parent = 所属塔 id。"""
        out = []
        for t in self.towers():
            for i, u in enumerate(t.get("turrets") or []):
                u = dict(u)
                u.setdefault("id", "%s_turret%d" % (t["id"], i))
                u["parent"] = t["id"]
                out.append(u)
        return out

    def wall_fixed(self, w):
        """按 00-设计/总图改动.md 改过的墙（返回新 dict，原墙和 walls() 不变）：
        楼梯塔外墙厚 0.6→0.3、外皮不动（中线往外挪 0.15，墙长按比例变，_k = 比例，洞口 center_offset 要乘它）；
        屋顶玻璃亭玻璃墙 WRF_020/026/027/029 顶 14.35→13.95。改了哪条记在 _errata。"""
        w2 = dict(w)
        w2["_errata"] = []
        w2["_k"] = 1.0
        if w.get("id") in ("WRF_020", "WRF_026", "WRF_027", "WRF_029") and float(w["z"][1]) > 13.95 + 1e-6:
            w2["z"] = [w["z"][0], 13.95]
            w2["_errata"].append("E11")
        rooms = w.get("rooms") or []
        if "outside" in rooms and abs(float(w["thickness"]) - 0.3) > 1e-6:
            for t in self.towers():
                if t.get("id") in ("T_STAIR_E", "T_STAIR_W") and any(r in (t.get("rooms") or []) for r in rooms):
                    cx, cy = t["center"][0], t["center"][1]
                    mx, my = (w["p0"][0] + w["p1"][0]) / 2, (w["p0"][1] + w["p1"][1]) / 2
                    a = math.hypot(mx - cx, my - cy)
                    if a < 1e-6:
                        break
                    k = (a + (float(w["thickness"]) - 0.3) / 2) / a
                    w2["p0"] = [cx + (w["p0"][0] - cx) * k, cy + (w["p0"][1] - cy) * k]
                    w2["p1"] = [cx + (w["p1"][0] - cx) * k, cy + (w["p1"][1] - cy) * k]
                    w2["thickness"] = 0.3
                    dx, dy = w2["p1"][0] - w2["p0"][0], w2["p1"][1] - w2["p0"][1]
                    L = math.hypot(dx, dy)
                    w2["length"] = L
                    w2["dir"] = [dx / L, dy / L]
                    w2["normal"] = [-dy / L, dx / L]
                    w2["_k"] = k
                    w2["_errata"].append("E3/E10")
                    break
        return w2

    def walls_fixed(self, level=None):
        """walls(level) 套上总图改动（见 wall_fixed）。"""
        return [self.wall_fixed(w) for w in self.walls(level)]

    def interfaces(self):
        """模块约定规矩 [{what, rule_zh}]。"""
        return self.data.get("interfaces", [])

    def interface(self, what):
        return self._find(self.interfaces(), what, "约定规矩", idkey="what")

    def budget(self):
        """全庄园预算（三角形、贴图、首屏 MB…）。各块预算在 module(code) 的 tri_budget / tex_budget_mb 等。"""
        return self._req(self.data, "budget", "根")

    def section(self, path):
        """按点号路径取任意段落，如 section('building.facade')、section('rooftop.infinity_pool')；缺了报清楚。"""
        cur = self.data
        done = "根"
        for k in path.split("."):
            if isinstance(cur, list):
                try:
                    cur = cur[int(k)]
                except (ValueError, IndexError):
                    raise PlanError("总图 %s 是列表，取不到 [%s]（文件 %s）" % (done, k, self.path))
            else:
                cur = self._req(cur, k, done)
            done = done + "." + k if done != "根" else k
        return cur

    def coaster(self):
        """过山车：原样字段 + points = [{x,y,z,bank_deg,seg}…]（track / bank_deg / seg 逐点对齐）。"""
        c = dict(self._req(self.outdoor(), "coaster", "outdoor"))
        tr = self._req(c, "track", "outdoor.coaster")
        bank = c.get("bank_deg")
        seg = c.get("seg")
        pts = []
        for i, p in enumerate(tr):
            pts.append(dict(x=p[0], y=p[1], z=p[2] if len(p) > 2 else 0.0,
                            bank_deg=(bank[i] if isinstance(bank, list) and i < len(bank) else (bank or 0.0)),
                            seg=(seg[i] if isinstance(seg, list) and i < len(seg) else seg)))
        c["points"] = pts
        return c

    def atrium(self):
        return self._req(self.building(), "atrium", "building")

    def stair(self):
        return self._req(self.building(), "stair", "building")

    def elevator(self):
        return self._req(self.building(), "elevator", "building")

    def wishes(self):
        return self._list("wishes")

    def wish(self, id_):
        return self._find(self.wishes(), id_, "心愿")

    def cameras(self, kind=None, module=None, room=None):
        out = []
        for c in self.data.get("cameras", []):
            if kind is not None and c.get("kind") != kind:
                continue
            if module is not None and c.get("module") not in (None, module):
                continue
            if room is not None and c.get("room") != room:
                continue
            out.append(c)
        return out

    def camera(self, id_):
        return self._find(self.data.get("cameras", []), id_, "机位")

    def panoramas(self):
        return self.data.get("panoramas", [])

    def panorama(self, id_):
        return self._find(self.panoramas(), id_, "全景点")


# ---------------------------------------------------------------- 模块级默认总图
_PLAN = None


def plan_path():
    return os.environ.get("CASTLE_PLAN") or DEFAULT_PLAN


def load(path=None):
    """加载总图并设为默认（path=None 时用 CASTLE_PLAN 或默认路径）。返回 Plan 对象。"""
    global _PLAN
    _PLAN = Plan(path or plan_path())
    return _PLAN


def get():
    """取默认总图（第一次调用时自动加载）。"""
    global _PLAN
    if _PLAN is None:
        load()
    return _PLAN


def available():
    """总图文件是否存在（不抛错）。"""
    return _PLAN is not None or os.path.isfile(plan_path())


def _wrap(name):
    def f(*a, **k):
        return getattr(get(), name)(*a, **k)
    f.__name__ = name
    f.__doc__ = getattr(Plan, name).__doc__
    return f


for _n in ["site", "building", "outdoor", "rooftop", "levels", "level", "floor_z", "ceiling_z",
           "rooms", "room", "room_at", "room_z", "modules", "module", "zones", "walls", "wall",
           "openings", "opening", "towers", "tower", "turrets", "atrium", "stair", "elevator", "wishes", "wish",
           "cameras", "camera", "panoramas", "panorama", "interfaces", "interface", "budget", "section", "coaster",
           "wall_fixed", "walls_fixed"]:
    globals()[_n] = _wrap(_n)
del _n


if __name__ == "__main__":
    # 命令行自检：python3 plan.py [总图路径]
    import sys
    p = load(sys.argv[1] if len(sys.argv) > 1 else None)
    print("总图", p.path, "版本", p.version)
    print("楼层", [(l["id"], l.get("floor_z"), l.get("ceiling_z")) for l in p.levels()])
    print("模块", [m.get("code") for m in p.modules()])
    print("房间", len(p.rooms()), "墙", len(p.walls()), "洞口", len(p.openings()))
    for o in p.openings():
        if o["warnings"]:
            print("  洞口警告", o["id"], o["warnings"])

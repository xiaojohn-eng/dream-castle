# -*- coding: utf-8 -*-
"""
SHELL_B 第 5 版补充（由 SHELL_B.py 的 build() 末尾调用，SHELL_B 自己的洞口、碰撞、节点名一件不动）：
换料（石板瓦、城堡石墙、基座深一号、窗玻璃朝外那面映天、橡木门）、窗帘（暖光灯）、北墙壁柱和弧形石楣、
窗台牛腿、屋脊铁花、老虎窗石雕、烟囱红砖箍、塔尖三角旗、门楼家徽和门廊拱心石、正门雕花和盖缝条、壁灯和灯光、
门口盆栽、角塔常春藤。
"""
import os
import math
import json
import random
import struct
import bpy
import bmesh
from mathutils import Vector

import kit
import mat
import plan
import parts
import SHELL_A_石墙 as sq

P = "SHELL_B_"
DB = sq.DB
S = None                       # SHELL_B 模块本身（借它的 L2W / placement / strip_info / ROOFS）


def tex(n):
    return os.path.join(DB, n)


# =========================================================================== 材质
def slate_m():
    return sq.tex_material("城堡板岩", tex("城堡板岩_color.jpg"), tex("城堡板岩_normal.jpg"), rough=0.55, spec=0.45,
                           strength=1.0, scale=(1 / 1.5, 1 / 1.5), rough_path=tex("城堡板岩_rough.jpg"))


def stone_m():
    return sq.wall_material(d=DB)


def plinth_m():
    return sq.wall_material(tint=(0.74, 0.72, 0.69), name="城堡石墙_基座", d=DB)


def oak_m():
    return sq.tex_material("城堡橡木", tex("城堡橡木_color.jpg"), tex("城堡橡木_normal.jpg"), rough=0.55, spec=0.35,
                           strength=1.0, rough_path=tex("城堡橡木_rough.jpg"))


def _backface_clear(m):
    """只给高精版 .blend：从背面（屋里）看过去这层是全透明的，房间里一点不变。"""
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    src = out.inputs["Surface"].links[0].from_socket
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Backfacing"], mx.inputs["Fac"])
    nt.links.new(src, mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])


def curtain_m(kind):
    name = "城堡窗帘_" + kind
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    tint = {"米": (0.93, 0.84, 0.68), "粉": (0.91, 0.62, 0.64), "绿": (0.56, 0.66, 0.56)}[kind]
    m = sq.tex_material(name, tex("窗帘布褶_color.jpg"), tex("窗帘布褶_normal.jpg"), rough=0.9, spec=0.2,
                        tint=tint, strength=0.8, cull=True)
    if S.PL == "near":
        _backface_clear(m)
    return m


def lamp_glass_m():
    m = bpy.data.materials.get("城堡壁灯_暖光")
    if m is None:
        m = bpy.data.materials.new("城堡壁灯_暖光")
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (0.95, 0.78, 0.5, 1)
        b.inputs["Roughness"].default_value = 0.15
        b.inputs["Emission Color"].default_value = (1.0, 0.66, 0.34, 1)
        b.inputs["Emission Strength"].default_value = 0.6
    return m


def iron_m():
    return mat.get("漆金属_黑")


def brick_m():
    return mat.paint("#96503C", 0.82, name="旧红砖")


def blue_m():
    return mat.paint("#1F3768", 0.35, name="珐琅_宝蓝")


def red_m():
    return mat.paint("#8E3230", 0.65, name="旗_酒红")


def leaf_m():
    m = bpy.data.materials.get("城堡常春藤叶")
    if m is None:
        m = bpy.data.materials.new("城堡常春藤叶")
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = sq.image(tex("常春藤叶.png"))
        clip = nt.nodes.new("ShaderNodeMath")
        clip.operation = "GREATER_THAN"
        clip.inputs[1].default_value = 0.5
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(t.outputs["Alpha"], clip.inputs[0])
        nt.links.new(clip.outputs[0], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.6
    return m


# =========================================================================== 几何小工具（构件本地：-Y 朝外）
class B:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []
        self.loc, self.rot = (0, 0, 0), 0.0

    def at(self, loc, rot=0.0):
        self.loc, self.rot = loc, rot
        return self

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def W(self, p):
        return S.L2W(self.loc, self.rot, *p)

    def face(self, pts, m, uvs=None, world=False):
        cos = [Vector(p) if world else Vector(self.W(p)) for p in pts]
        try:
            f = self.bm.faces.new([self.bm.verts.new(c) for c in cos])
        except ValueError:
            return None
        f.material_index = self.mi(m)
        if uvs is None:
            f.normal_update()
            n = f.normal
            if abs(n.z) > 0.7:
                uvs = [(c.x, c.y) for c in cos]
            else:
                t = Vector((-n.y, n.x, 0))
                t = t.normalized() if t.length > 1e-6 else Vector((1, 0, 0))
                uvs = [(c.dot(t), c.z) for c in cos]
        for lp, q in zip(f.loops, uvs):
            lp[self.uv].uv = q
        return f

    def box(self, c, s, m, skip=()):
        x, y, z = c
        a, b_, h = s[0] / 2, s[1] / 2, s[2] / 2
        v = [(x + i * a, y + j * b_, z + k * h) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        for name, idx in (("-x", (0, 1, 3, 2)), ("+x", (4, 6, 7, 5)), ("-y", (0, 4, 5, 1)), ("+y", (2, 3, 7, 6)),
                          ("-z", (0, 2, 6, 4)), ("+z", (1, 5, 7, 3))):
            if name not in skip:
                self.face([v[i] for i in idx], m)

    def prism(self, pts, y0, y1, m, sides=True):
        """pts=[(x,z)] 从外面看逆时针；正面在 y0（朝外），厚到 y1。"""
        self.face([(x, y0, z) for x, z in pts], m)
        if sides:
            n = len(pts)
            for i in range(n):
                (ax, az), (bx, bz) = pts[i], pts[(i + 1) % n]
                self.face([(ax, y0, az), (ax, y1, az), (bx, y1, bz), (bx, y0, bz)], m)

    def band(self, inner, outer, y0, y1, m):
        """两条等点数折线之间的条带（从左到右给点），正面 + 上下两边。"""
        for i in range(len(inner) - 1):
            a, b_, c, d = inner[i], inner[i + 1], outer[i + 1], outer[i]
            self.face([(a[0], y0, a[1]), (b_[0], y0, b_[1]), (c[0], y0, c[1]), (d[0], y0, d[1])], m)
            self.face([(d[0], y0, d[1]), (c[0], y0, c[1]), (c[0], y1, c[1]), (d[0], y1, d[1])], m)
            self.face([(a[0], y1, a[1]), (b_[0], y1, b_[1]), (b_[0], y0, b_[1]), (a[0], y0, a[1])], m)

    def stroke(self, path, half, y0, y1, m):
        """(x,z) 折线加粗成一条浮雕线。"""
        L, R = [], []
        for i, p in enumerate(path):
            a, b_ = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
            d = Vector((b_[0] - a[0], b_[1] - a[1])).normalized()
            nx, nz = -d.y * half, d.x * half
            L.append((p[0] + nx, p[1] + nz))
            R.append((p[0] - nx, p[1] - nz))
        self.band(R, L, y0, y1, m)

    def obj(self, name, role, label, **tags):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        kit._coll(None).objects.link(o)
        kit.tag(o, role=role, label_zh=label, **tags)
        o["float_ok"] = True
        return o


def circle_pts(cx, cz, r, n, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cz + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def star_pts(cx, cz, R, r, n=5):
    out = []
    for i in range(2 * n):
        a = math.pi / 2 + i * math.pi / n
        q = R if i % 2 == 0 else r
        out.append((cx + q * math.cos(a), cz + q * math.sin(a)))
    return out


# =========================================================================== 换料
def _slot(me, m):
    for i, x in enumerate(me.materials):
        if x == m:
            return i
    me.materials.append(m)
    return len(me.materials) - 1


def _base(x):
    return x.name.split(".")[0] if x else ""


def restyle(coll):
    objs = [o for o in kit._objs(coll) if o.type == "MESH"]
    slate, stone, rounds = slate_m(), stone_m(), sq.plan_rounds()
    done = set()
    for o in objs:
        me = o.data
        for i, x in enumerate(me.materials):
            if _base(x) == "板岩瓦_蓝灰":
                me.materials[i] = slate
        if me.name in done:
            continue
        done.add(me.name)
        nm = o.name
        if "烟囱" in nm:
            hit = False
            for i, x in enumerate(me.materials):
                if _base(x) == "石灰岩_米白":
                    me.materials[i] = stone
                    hit = True
            if hit:
                bpy.context.view_layer.update()
                sq.stone_uv(o, stone, rounds)
        if "基座腰线" in nm:
            bpy.context.view_layer.update()
            pm = plinth_m()
            k = _slot(me, pm)
            M = o.matrix_world
            for poly in me.polygons:
                if (M @ poly.center).z < 0.905:
                    poly.material_index = k
            sq.stone_uv(o, pm, rounds)
        if "盲窗填块" in nm or "塔窗填块" in nm:
            bpy.context.view_layer.update()
            M = o.matrix_world
            N = M.to_3x3()
            out = None
            if "盲窗填块" in nm and o.get("x_opening"):
                op = next(q for q in plan.openings() if q["id"] == o["x_opening"])
                out = S.placement(op)[2]
            k = _slot(me, stone)
            n_out = 0
            for poly in me.polygons:
                n = (N @ poly.normal).normalized()
                c = M @ poly.center
                ref = out
                if ref is None:
                    t = min((t for t in plan.towers() if t.get("center")), key=lambda t: math.dist(t["center"], (c.x, c.y)))
                    ref = Vector((c.x - t["center"][0], c.y - t["center"][1], 0)).normalized()
                if n.dot(ref) > 0.8:
                    poly.material_index = k
                    n_out += 1
            if n_out:
                sq.stone_uv(o, stone, rounds)
    # 橡木门
    for o in objs:
        if o.get("role") == "door" and ("城堡正门" in o.name or "外门" in o.name):
            _oak(o)


def _oak(o):
    me = o.data
    wood = {i for i, x in enumerate(me.materials) if _base(x) == "胡桃木_深"}
    if not wood:
        return
    om = oak_m()
    for i in wood:
        me.materials[i] = om
    uvl = me.uv_layers.active or me.uv_layers[0]
    for p in me.polygons:
        if p.material_index not in wood:
            continue
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            n = p.normal
            if abs(n.y) > 0.6:
                uv = (v.x / 1.2, v.z / 2.4)
            elif abs(n.x) > 0.6:
                uv = (v.y / 1.2, v.z / 2.4)
            else:
                uv = (v.x / 1.2, v.y / 2.4)
            uvl.data[li].uv = uv


# =========================================================================== 外窗清单
def outer_openings():
    for op in plan.openings():
        w = plan.wall(op["wall"])
        if w["kind"] not in ("exterior", "parapet") or op["kind"] not in ("window", "french_door"):
            continue
        yield op, w


def frame_of(op):
    loc, rot, ne, t = S.placement(op)
    W = float(op["width"])
    if S.PATCH and op["id"] in S.STRIP_OPS:
        si = S.strip_info(op)
        if si:
            W, loc = W - si["sw"], S.L2W(loc, rot, -si["side"] * si["sw"] / 2, 0, 0)
    return loc, rot, ne, t, W, float(op["height"])


# =========================================================================== 窗帘（按立面合成几件灯，晚上透暖光）
def curtains():
    groups = {}
    rng = random.Random(51)
    n = 0
    for op, w in outer_openings():
        if op.get("frosted") or float(op["width"]) < 0.7 or op["id"] == "OF1_006":
            continue
        loc, rot, ne, t, W, H = frame_of(op)
        key = ("南" if ne.y < -0.7 else "北" if ne.y > 0.7 else "东" if ne.x > 0 else "西") + \
              (("西" if loc[0] < 0 else "东") if abs(ne.y) > 0.7 else "")
        g = groups.setdefault(key, B()).at(loc, rot)
        room = str((op.get("rooms") or [""])[0])
        m = curtain_m("粉" if ("KID" in room or "SIS" in room) else ("绿" if op["kind"] == "french_door" else "米"))
        fd = min(0.12, t * 0.4)
        arch = (op.get("shape") == "arch") or op["kind"] == "arch"
        top = (H - W / 2 + 0.12) if arch else H - 0.09
        fw = 0.07
        half = W / 2 - fw
        frac = 0.25 if op["kind"] == "window" else 0.17
        tie = top * (0.34 + 0.08 * rng.random())
        base_y = fd + 0.115
        cols = 5
        for sgn in (-1, 1):
            rows = [(top, half * frac * 1.3), (tie, half * frac * 0.55), (0.04, half * frac * 0.95)]
            grid = []
            for z, wid in rows:
                line = []
                for i in range(cols):
                    f = i / (cols - 1)
                    x = sgn * (half - wid * f)
                    y = base_y + (0.022 if i % 2 else -0.018) * (0.5 if z == tie else 1.0)
                    line.append(((x, y, z), (f * wid / 0.45, z / 1.6)))
                grid.append(line)
            for r in range(2):
                for i in range(cols - 1):
                    a, b_, c, d = grid[r][i], grid[r][i + 1], grid[r + 1][i + 1], grid[r + 1][i]
                    q = [d, c, b_, a] if sgn < 0 else [c, d, a, b_]
                    if sgn < 0:
                        q = [a, d, c, b_] if False else q
                    f_ = g.face([p[0] for p in q], m, [p[1] for p in q])
                    if f_ is not None:
                        f_.normal_update()
                        nw = f_.normal
                        if nw.dot(ne) < 0:
                            f_.normal_flip()
        # 帘头
        q = [(-half, base_y - 0.03, top - 0.11), (half, base_y - 0.03, top - 0.11), (half, base_y - 0.03, top + 0.02),
             (-half, base_y - 0.03, top + 0.02)]
        g.face(q, m, [(0, 0), (2 * half / 0.45, 0), (2 * half / 0.45, 0.15), (0, 0.15)])
        n += 1
    for k, g in groups.items():
        o = g.obj(P + "窗帘灯_" + k, "trim", "窗帘（晚上透暖光）", web_role="lamp")
        if S.PL == "near":
            o.visible_shadow = False                      # 不挡进屋的天光
    return n, len(groups)


# =========================================================================== 后墙壁柱、弧形石楣、窗台牛腿
def facade():
    stone = mat.get(S.STONE)
    g = B()
    nh = nb = 0
    for op, w in outer_openings():
        if w["kind"] != "exterior":
            continue
        loc, rot, ne, t, W, H = frame_of(op)
        g.at(loc, rot)
        z0 = float(op["bottom_center"][2])
        top = z0 + H
        lv = w["level"]
        arch = op.get("shape") == "arch"
        pedi = lv == "F2" and abs(W - 1.6) < 0.01 and abs(float(op["sill"]) - 0.5) < 0.01
        near_stair = S.on_stair_tower(op)
        if not arch and not pedi and not near_stair and W >= 0.7 and (ne.y > 0.7 or ne.y < -0.7):
            limit = 4.9 if lv == "F1" else 9.08
            r = min(0.45 if lv == "F1" else 0.3, limit - top - 0.43)
            if r >= 0.14:
                L = W / 2 + 0.24
                h0 = H + 0.29
                R = (L * L + r * r) / (2 * r)
                cz = h0 + r - R
                a0 = math.asin(L / R)
                nseg = 8
                inner = [(R * math.sin(a), cz + R * math.cos(a)) for a in [-a0 + 2 * a0 * i / nseg for i in range(nseg + 1)]]
                outer = [((R + 0.12) * math.sin(a), cz + (R + 0.12) * math.cos(a)) for a in
                         [-a0 + 2 * a0 * i / nseg for i in range(nseg + 1)]]
                g.band(inner, outer, -0.11, 0.0, stone)
                g.face([(x, -0.025, z) for x, z in [(-L, h0)] + [(L, h0)] + list(reversed(inner[1:-1]))], stone)
                ktop = h0 + r + 0.15
                g.prism([(-0.07, h0 + r - 0.06), (0.07, h0 + r - 0.06), (0.11, ktop), (-0.11, ktop)], -0.15, -0.02, stone)
                g.prism(circle_pts(0, h0 + r * 0.42, min(0.11, r * 0.3), 8), -0.06, -0.025, stone)
                for sx in (-1, 1):
                    g.box((sx * (L + 0.04), -0.055, h0 - 0.02), (0.14, 0.11, 0.14), stone, skip=("+y",))
                nh += 1
        if op["kind"] == "window" and z0 >= 2.2:
            for sx in (-1, 1):
                cx = sx * (W / 2 - 0.02)
                a, b_ = cx - 0.055, cx + 0.055
                zt, zb = -0.08, -0.27
                g.face([(a, -0.075, zt), (a, -0.022, zb), (b_, -0.022, zb), (b_, -0.075, zt)], stone)
                g.face([(a, -0.022, zb), (a, 0, zb), (b_, 0, zb), (b_, -0.022, zb)], stone)
                g.face([(a, 0, zt), (a, 0, zb), (a, -0.022, zb), (a, -0.075, zt)], stone)
                g.face([(b_, -0.075, zt), (b_, -0.022, zb), (b_, 0, zb), (b_, 0, zt)], stone)
                nb += 1
    g.obj(P + "窗楣石雕", "trim", "窗上弧形石楣、拱心石和窗台牛腿")
    # 北墙壁柱：放在上下两层窗间距都够的地方
    spans = []
    for op, w in outer_openings():
        bc = op["bottom_center"]
        if bc[1] > 24.8 and abs(op["normal"][1]) > 0.7:
            hw = float(op["width"]) / 2 + 0.24
            spans.append((bc[0] - hw, bc[0] + hw))
    spans += [(16.35, 20.15), (-20.15, -16.35)]
    spans.sort()
    xs = []
    cur = -20.55
    for a, b_ in spans + [(20.55, 20.55)]:
        if a - cur >= 0.44:
            xs.append((cur + min(a, 20.55)) / 2)
        cur = max(cur, b_)
    g = B().at((0.0, 25.3, 0.0), parts.yaw_for_outward(0.0, 1.0))
    xs = [x for x in xs if abs(x) <= 20.4]
    for x in xs:
        lx = -x                                      # 本地 x 和世界 x 反向
        wd = 0.4
        for z0, z1 in ((0.9, 4.93), (5.26, 9.12)):
            g.box((lx, -0.04, (z0 + z1) / 2), (wd, 0.08, z1 - z0), stone, skip=("+y", "-z"))
            if z1 < 6 and 15.3 < abs(x) < 21.2:           # 阳台外 1 米内：和阳台面齐高的地方不出柱头
                continue
            g.box((lx, -0.055, z1 - 0.3), (wd + 0.07, 0.11, 0.08), stone, skip=("+y",))
            g.box((lx, -0.065, z1 - 0.09), (wd + 0.13, 0.13, 0.12), stone, skip=("+y",))
            g.prism([(lx, z1 - 0.95), (lx + 0.09, z1 - 0.72), (lx, z1 - 0.49), (lx - 0.09, z1 - 0.72)], -0.11, -0.08, stone)
    g.obj(P + "北立面壁柱", "trim", "北立面石壁柱")
    return nh, nb, [round(x, 2) for x in xs]


# =========================================================================== 屋顶：铁花脊、老虎窗石雕、烟囱红砖箍、塔尖三角旗
def roof_deco(coll):
    iron = iron_m()
    g = B()
    n = 0
    for r, faces, planes, (A, Bp), C in S.ROOFS:
        d = Bp - A
        L = d.length
        if L < 1.0:
            continue
        u = d / L
        z = A.z + 0.09
        k = int((L - 0.5) / 0.26)
        for i in range(k):
            c = A + u * (0.25 + (L - 0.5) * (i + 0.5) / k)
            pts = [(-0.085, 0.0), (0.085, 0.0), (0.014, 0.05), (0.07, 0.17), (0.013, 0.14), (0.0, 0.32), (-0.013, 0.14),
                   (-0.07, 0.17), (-0.014, 0.05)]
            g.face([(c.x + u.x * a, c.y + u.y * a, z + b_) for a, b_ in pts], iron, world=True)
            n += 1
    g.obj(P + "屋脊铁花", "roof", "屋脊上的铁花")
    stone = mat.get(S.STONE)
    g = B()
    for d in plan.building()["roof"]["dormers"]:
        cx, cy = d["center"]
        ne = (1.0 if cx > 0 else -1.0, 0.0) if abs(abs(cx) - 24.0) < 0.01 else (0.0, -1.0 if cy < 12 else 1.0)
        loc = (cx + ne[0] * 0.3, cy + ne[1] * 0.3, float(d["sill_z"]) - 0.25)
        g.at(loc, parts.yaw_for_outward(*ne))
        Wd = float(d["width"])
        rise = (Wd / 2) * math.tan(math.radians(40))
        H = float(d["top_z"]) - loc[2] - 0.46 - rise
        for sx in (-1, 1):
            path = []
            for i in range(13):
                t = i / 12
                a = -math.pi / 2 + t * 2.4 * math.pi
                rr = 0.17 * (1 - 0.72 * t)
                path.append((sx * (Wd / 2 + 0.1 + rr * math.cos(a)), H + 0.25 + rr * math.sin(a)))
            g.stroke(path, 0.028, -0.09, -0.02, stone)
            bx = sx * (Wd / 2 + 0.08)
            g.prism([(bx - 0.035, H + 0.42), (bx + 0.035, H + 0.42), (bx + 0.02, H + 0.6), (bx - 0.02, H + 0.6)], -0.07, -0.01,
                    stone)
            g.prism(circle_pts(bx, H + 0.66, 0.065, 8), -0.075, -0.01, stone)
        zc = H + rise * 0.36
        g.prism(star_pts(0, zc, 0.19, 0.11, 8), -0.075, -0.04, stone)
        g.prism(circle_pts(0, zc, 0.075, 8), -0.11, -0.075, stone)
    g.obj(P + "老虎窗石雕", "trim", "老虎窗上的石卷花和石花")
    g = B()
    brick = brick_m()
    for c in plan.building()["roof"]["chimneys"]:
        x, y = c["center"]
        sw, sd = c["section"]
        for dz in (0.98, 1.42):
            g.box((x, y, float(c["top_z"]) - dz), (sw + 0.03, sd + 0.03, 0.17), brick, skip=("+z", "-z"))
    g.obj(P + "烟囱砖箍", "roof", "烟囱上的红砖箍")
    bpy.context.view_layer.update()
    g = B()
    nf = 0
    for o in [o for o in kit._objs(coll) if o.type == "MESH" and "小角塔尖顶" in o.name]:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        c = sum(bb, Vector()) / 8
        if c.y > 0:
            continue
        zt = max(v.z for v in bb)
        sx = 1 if c.x > 0 else -1
        a = [(c.x, c.y, zt - 0.34), (c.x + sx * 0.3, c.y, zt - 0.3), (c.x + sx * 0.66, c.y, zt - 0.22),
             (c.x + sx * 0.3, c.y, zt - 0.1), (c.x, c.y, zt - 0.08)]
        g.face(a if sx > 0 else a[::-1], red_m(), world=True)
        nf += 1
    if nf:
        g.obj(P + "塔尖小旗", "roof", "塔尖小旗")
    else:
        g.bm.free()
    return n, nf


# =========================================================================== 门楼家徽、门廊拱心石
def crest():
    stone, gold, blue, cream = mat.get(S.STONE), mat.get(S.GOLD), blue_m(), mat.paint("#E9DFC2", 0.45, name="珐琅_米白")
    mob = S.MOB
    g = B().at((0.0, -1.5, 0.0), 0.0)
    shield = [(0.0, 8.19), (0.21, 8.29), (0.35, 8.43), (0.41, 8.62), (0.41, 8.99), (-0.41, 8.99), (-0.41, 8.62),
              (-0.35, 8.43), (-0.21, 8.29)]
    g.prism(shield, -0.07, 0.0, stone)
    z_mid = 8.66
    quads = {"tl": [(-0.35, z_mid), (-0.015, z_mid), (-0.015, 8.93), (-0.35, 8.93)],
             "tr": [(0.015, z_mid), (0.35, z_mid), (0.35, 8.93), (0.015, 8.93)],
             "bl": [(-0.015, 8.26), (-0.015, z_mid - 0.03), (-0.35, z_mid - 0.03), (-0.31, 8.46), (-0.18, 8.34)],
             "br": [(0.015, 8.26), (0.18, 8.34), (0.31, 8.46), (0.35, z_mid - 0.03), (0.015, z_mid - 0.03)]}
    for k, q in quads.items():
        g.prism(q, -0.085, -0.07, blue if k in ("tl", "br") else cream, sides=False)
    g.box((0, -0.092, (8.22 + 8.95) / 2), (0.028, 0.014, 0.73), gold, skip=("+y",))
    g.box((0, -0.092, z_mid - 0.015), (0.74, 0.014, 0.028), gold, skip=("+y",))
    y0, y1 = -0.11, -0.085
    # 左下：星星；上排中间：王冠
    g.prism(star_pts(-0.17, 8.51, 0.11, 0.046), y0, y1, gold, sides=not mob)
    crown = [(-0.24, 9.0), (0.24, 9.0), (0.27, 9.13), (0.16, 9.06), (0.09, 9.14), (0.0, 9.06), (-0.09, 9.14), (-0.16, 9.06),
             (-0.27, 9.13)]
    g.prism(crown, -0.1, -0.02, gold, sides=not mob)
    if not mob:
        # 左上：翻开的书
        g.prism([(-0.31, 8.73), (-0.185, 8.76), (-0.185, 8.87), (-0.31, 8.84)], y0, y1, gold)
        g.prism([(-0.175, 8.76), (-0.05, 8.73), (-0.05, 8.84), (-0.175, 8.87)], y0, y1, gold)
        g.box((-0.18, -0.098, 8.805), (0.012, 0.02, 0.13), gold)
        # 右上：画笔
        g.stroke([(0.08, 8.72), (0.24, 8.85)], 0.014, y0, y1, gold)
        g.prism([(0.232, 8.838), (0.262, 8.842), (0.315, 8.905), (0.3, 8.92), (0.236, 8.872)], y0, y1, gold)
        # 右下：喷泉
        g.prism([(0.07, 8.45), (0.12, 8.4), (0.22, 8.4), (0.27, 8.45)], y0, y1, gold)
        g.box((0.17, -0.098, 8.5), (0.022, 0.02, 0.1), gold)
        for sx in (-1, 1):
            g.stroke([(0.17, 8.54), (0.17 + sx * 0.035, 8.6), (0.17 + sx * 0.075, 8.57), (0.17 + sx * 0.092, 8.5)], 0.008,
                     y0, y1, gold)
        g.stroke([(0.17, 8.54), (0.17, 8.62)], 0.008, y0, y1, gold)
        # 盾边金线、两侧月桂、下面飘带
        g.stroke([(-0.41, 8.99), (-0.41, 8.62), (-0.35, 8.43), (-0.21, 8.29), (0, 8.19), (0.21, 8.29), (0.35, 8.43),
                  (0.41, 8.62), (0.41, 8.99), (-0.41, 8.99)], 0.018, -0.1, -0.07, gold)
        for sx in (-1, 1):
            stem = [(sx * (0.36 + 0.2 * math.sin(math.pi * 0.5 * i / 5)), 8.24 + 0.13 * i) for i in range(6)]
            g.stroke(stem, 0.012, -0.05, -0.01, stone)
            for i in range(1, 6):
                x, z = stem[i]
                for s2 in (-1, 1):
                    ux, uz = sx * s2 * 0.7, 0.72
                    pts = [(x, z), (x + ux * 0.07 - uz * 0.028, z + uz * 0.07 + ux * 0.028), (x + ux * 0.14, z + uz * 0.14),
                           (x + ux * 0.07 + uz * 0.028, z + uz * 0.07 - ux * 0.028)]
                    area = sum(pts[j][0] * pts[(j + 1) % 4][1] - pts[(j + 1) % 4][0] * pts[j][1] for j in range(4))
                    g.prism(pts if area > 0 else pts[::-1], -0.055, -0.01, stone, sides=False)
            ribbon = [(sx * 0.2, 8.24), (sx * 0.42, 8.19), (sx * 0.62, 8.27), (sx * 0.8, 8.2)]
            g.stroke(ribbon if sx > 0 else ribbon[::-1], 0.035, -0.06, -0.02, stone)
    # 门廊拱顶拱心石 + 小金星
    g.prism([(-0.14, 4.21), (0.14, 4.21), (0.21, 4.66), (-0.21, 4.66)], -0.1, 0.0, stone, sides=not mob)
    g.prism(star_pts(0, 4.45, 0.11, 0.046), -0.125, -0.1, gold, sides=False)
    g.obj(P + "门楼家徽", "trim", "门楼上的家徽（书、画笔、星星、喷泉）")


# =========================================================================== 正门：盖缝条、压边条、门槛；高档加雕花
def door_extras(coll):
    frame = next((o for o in kit._objs(coll) if o.type == "MESH" and o.name == S.P + "城堡正门"), None)
    if frame is None:
        return 0
    bpy.context.view_layer.update()
    back = frame.matrix_world.inverted()
    leaves = {}                                  # "L" = 本地 -x 那扇，"R" = +x 那扇
    for o in kit._objs(coll):
        if o.get("x_frame") == frame.name:
            leaves["L" if (back @ o.matrix_world.translation).x < 0 else "R"] = o
    assert len(leaves) == 2, "正门要有两扇门扇"
    op = next(q for q in plan.openings() if q["id"] == "OF1_006")
    t = S.wall_t(op)
    W, H = float(op["width"]), float(op["height"])
    fd = min(0.2, t * 0.4)
    fw = 0.09
    wi = W - 2 * fw
    spring = (H - fw) - wi / 2
    top = H - fw
    oak, gold, iron = oak_m(), mat.get(S.GOLD), iron_m()
    mob = S.MOB
    g, g_frame, g_l, g_r = B(), B(), B(), B()    # 坐标按门框本地写；下面按归属并进门框或某一扇
    for q in (g, g_frame, g_l, g_r):
        q.at((0, 0, 0), 0.0)
    g_l.box((0, fd - 0.03, top / 2 + 0.005), (0.07, 0.035, top - 0.01), oak, skip=("+y",))    # 中缝盖缝条（外）跟左扇
    g_r.box((0, fd + 0.092, top / 2 + 0.005), (0.07, 0.024, top - 0.01), oak, skip=("-y",))   # 中缝盖缝条（内）跟右扇
    g_frame.box((0, fd + 0.03, 0.014), (wi, 0.13, 0.028), iron)                              # 门槛压条留在框上
    r = wi / 2
    nseg = 6 if mob else 14
    arc = [(r * math.cos(math.pi - math.pi * i / nseg), spring + r * math.sin(math.pi - math.pi * i / nseg)) for i in
           range(nseg + 1)]
    path = [(-r, 0.02)] + arc + [(r, 0.02)]
    g.stroke(path, 0.022, fd + 0.081, fd + 0.098, oak)                                        # 门后压边条，挡住四周缝
    if not mob:
        g.stroke(path, 0.018, fd - 0.026, fd - 0.012, oak)
        brass = mat.get(S.BRASS)
        for sx in (-1, 1):                                # 黄铜长拉手
            g.box((sx * 0.13, fd - 0.085, 1.22), (0.035, 0.035, 0.62), brass)
            for z in (0.95, 1.49):
                g.box((sx * 0.13, fd - 0.05, z), (0.03, 0.05, 0.03), brass)
                g.prism(circle_pts(sx * 0.13, z, 0.055, 10), fd - 0.04, fd - 0.022, brass)
        for sx in (-1, 1):
            cx = sx * wi / 4
            for z0, z1 in ((0.3, spring * 0.42), (spring * 0.42 + 0.18, spring - 0.15)):
                zc, hw, hh = (z0 + z1) / 2, wi / 4 - 0.13, (z1 - z0) / 2
                yf = fd - 0.025
                # 菱形尖凸雕
                q = [(cx - hw * 0.6, yf, zc), (cx, yf, zc - hh * 0.72), (cx + hw * 0.6, yf, zc), (cx, yf, zc + hh * 0.72)]
                tip = (cx, yf - 0.035, zc)
                for i in range(4):
                    g.face([q[i], q[(i + 1) % 4], tip], oak)
                for bx, bz, sw, sh in ((cx, z0 + 0.025, 2 * hw + 0.05, 0.035), (cx, z1 - 0.025, 2 * hw + 0.05, 0.035),
                                       (cx - hw, zc, 0.035, 2 * hh - 0.08), (cx + hw, zc, 0.035, 2 * hh - 0.08)):
                    g.box((bx, yf - 0.008, bz), (sw, 0.022, sh), oak, skip=("+y",))
                # 背面凸板
                g.box((cx, fd + 0.087, zc), (2 * hw, 0.016, 2 * hh - 0.1), oak, skip=("-y",))
            # 上部扇形雕肋
            for a in (100, 122, 146):
                a = math.radians(a if sx < 0 else 180 - a)
                g.stroke([(0.12 * math.cos(a) + sx * 0.05, spring + 0.02 + 0.12 * math.sin(a)),
                          (0.82 * math.cos(a) + sx * 0.04, spring + 0.02 + 0.82 * math.sin(a))], 0.022, fd - 0.022, fd, oak)
            g.stroke([(sx * 0.07 + sx * 0.0, spring - 0.02), (sx * (r - 0.14), spring - 0.02)], 0.028, fd - 0.028, fd, oak)
            g.prism(star_pts(sx * 0.27, spring + 0.5, 0.07, 0.03), fd - 0.04, fd - 0.02, gold, sides=False)
            # 铁铰链的卷头
            for z in (0.45, spring * 0.5, spring - 0.35):
                xe = sx * (wi / 4 - wi / 2 * 0.36)
                path2 = [(xe + sx * 0.0, z), (xe - sx * 0.05, z + 0.05), (xe - sx * 0.02, z + 0.09), (xe + sx * 0.025, z + 0.065)]
                g.stroke(path2, 0.011, fd - 0.038, fd - 0.022, iron)
                path3 = [(p[0], 2 * z - p[1]) for p in path2]
                g.stroke(path3, 0.011, fd - 0.038, fd - 0.022, iron)
    # 铜件、雕花跟着门扇走：按面心在左半还是右半分给两扇
    added = 0
    for q, obj, keep in ((g_frame, frame, None), (g_l, leaves["L"], None), (g_r, leaves["R"], None),
                         (g, leaves["L"], lambda c: c < 0), (g, leaves["R"], lambda c: c >= 0)):
        added += _merge_into(q, obj, frame, keep)
    for q in (g, g_frame, g_l, g_r):
        q.bm.free()
    return added


def _merge_into(q, obj, frame, keep):
    """把 B() 里（门框本地坐标）面心 x 满足 keep 的面并进 obj 的网格。"""
    me_new = bpy.data.meshes.new("门雕")
    q.bm.to_mesh(me_new)
    for m in q.mats:
        me_new.materials.append(m)
    M = obj.matrix_world.inverted() @ frame.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uvl = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    remap = [_slot(obj.data, m) for m in q.mats]
    added = 0
    for p in me_new.polygons:
        if keep is not None and not keep(p.center.x):
            continue
        cos = [me_new.vertices[i].co.copy() for i in p.vertices]
        vs = [bm.verts.new(M @ c) for c in cos]
        f = bm.faces.new(vs)
        f.material_index = remap[p.material_index]
        f.normal_update()
        for lp, c in zip(f.loops, cos):
            lp[uvl].uv = (c.x / 1.2 + 0.31, c.z / 2.4)
        added += len(p.vertices) - 2
    bm.to_mesh(obj.data)
    bm.free()
    bpy.data.meshes.remove(me_new)
    return added


# =========================================================================== 壁灯、灯光
def lanterns():
    iron, glass, gold = iron_m(), lamp_glass_m(), mat.get(S.GOLD)
    mob = S.MOB
    g = B().at((0.0, -1.5, 0.0), 0.0)
    for x in (-2.7, 2.7):
        y = -0.2
        g.box((x, -0.016, 2.55), (0.15, 0.03, 0.42), iron, skip=("+y",))
        g.box((x, -0.11, 2.86), (0.035, 0.2, 0.035), iron)
        g.box((x, y, 2.55), (0.17, 0.17, 0.3), glass, skip=("+z", "-z"))
        top = [(x - 0.14, y - 0.14, 2.7), (x + 0.14, y - 0.14, 2.7), (x + 0.14, y + 0.14, 2.7), (x - 0.14, y + 0.14, 2.7)]
        tip = (x, y, 2.86)
        for i in range(4):
            g.face([top[i], top[(i + 1) % 4], tip], iron)
        if not mob:
            g.face(top[::-1], iron)
            g.box((x, y, 2.39), (0.2, 0.2, 0.025), iron)
            for dx in (-1, 1):
                for dy in (-1, 1):
                    g.box((x + dx * 0.092, y + dy * 0.092, 2.55), (0.016, 0.016, 0.31), iron, skip=("+z", "-z"))
            bot = [(x - 0.07, y - 0.07, 2.377), (x + 0.07, y - 0.07, 2.377), (x + 0.07, y + 0.07, 2.377),
                   (x - 0.07, y + 0.07, 2.377)]
            for i in range(4):
                g.face([bot[(i + 1) % 4], bot[i], (x, y, 2.27)], gold)
    g.obj(P + "壁灯", "trim", "门廊两边的壁灯", web_role="lamp")
    if not mob:
        for i, x in enumerate((-2.7, 2.7)):
            o = kit.light("POINT", (x, -1.98, 2.55), 3.0, 2600, 0.12, name=P + "壁灯光_%d" % i)
        for i, x in enumerate((-24.0, 24.0, -11.5, 11.5)):
            yy = -4.35 if abs(x) > 20 else -1.0
            kit.light("POINT", (x, yy, 0.25), 9.0 if abs(x) > 20 else 5.0, 2800, 0.15, name=P + "地灯光_%d" % i)


# =========================================================================== 正门门面：四根石柱、雕花门楣、两只大花钵
def lathe_w(g, x, y, prof, n, m):
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            g.face([(x + r0 * math.cos(a0), y + r0 * math.sin(a0), z0), (x + r0 * math.cos(a1), y + r0 * math.sin(a1), z0),
                    (x + r1 * math.cos(a1), y + r1 * math.sin(a1), z1), (x + r1 * math.cos(a0), y + r1 * math.sin(a0), z1)],
                   m, world=True)


def lathe_s(g, x, y, prof, n, m):
    """柱身：一段一圈共点，四周法线圆滑过渡，段与段之间仍是硬边。"""
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        lo, hi = ([g.bm.verts.new((x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), z))
                   for i in range(n)] for r, z in ((r0, z0), (r1, z1)))
        for i in range(n):
            j = (i + 1) % n
            f = g.bm.faces.new([lo[i], lo[j], hi[j], hi[i]])
            f.material_index = g.mi(m)
            f.smooth = True
            f.normal_update()
            a = 2 * math.pi * (i + 0.5) / n
            t = Vector((-math.sin(a), math.cos(a), 0))
            for lp in f.loops:
                c = lp.vert.co
                lp[g.uv].uv = (c.x, c.y) if abs(f.normal.z) > 0.7 else (c.dot(t), c.z)


def entrance():
    stone, gold = mat.get(S.STONE), mat.get(S.GOLD)
    mob = S.MOB
    g = B()
    n = 16 if mob else 36
    prof = [(0.2, 0.14), (0.2, 0.25), (0.168, 0.3), (0.152, 0.34), (0.15, 1.6), (0.133, 3.68), (0.172, 3.73), (0.14, 3.77),
            (0.205, 3.9)]
    if mob:
        prof = [(0.2, 0.14), (0.155, 0.32), (0.135, 3.7), (0.2, 3.9)]
    for x in (-3.15, -2.25, 2.25, 3.15):                 # 正对阳台四个石牛腿
        lathe_s(g, x, -1.68, prof, n, stone)
        g.box((x, -1.69, 3.95), (0.43, 0.38, 0.1), stone, skip=("+y",))
    # 两柱之间的额枋 + 拱上雕花门楣
    for x in (-2.7, 2.7):
        g.box((x, -1.58, 3.83), (0.62, 0.16, 0.24), stone, skip=("+y",))
    g.box((0, -1.56, 4.42), (4.3, 0.12, 0.4), stone, skip=("+y",))
    g.box((0, -1.59, 4.655), (4.46, 0.18, 0.07), stone, skip=("+y",))
    g.at((0.0, -1.5, 0.0), 0.0)
    if not mob:
        k = -2.07
        while k <= 2.08:                                  # 齿饰
            if abs(k) > 0.3:
                g.box((k, -0.15, 4.59), (0.07, 0.07, 0.06), stone, skip=("+y",))
            k += 0.18
        for x in (-1.72, -1.16, -0.6, 0.6, 1.16, 1.72):   # 玫瑰花饰
            g.prism(star_pts(x, 4.4, 0.13, 0.09, 8), -0.145, -0.12, stone)
            g.prism(circle_pts(x, 4.4, 0.045, 8), -0.17, -0.145, stone if abs(x) != 1.16 else gold)
        for sx in (-1, 1):                                # 拱肩的卷草
            path = [(sx * (1.95 - 1.0 * i / 10), 3.5 + 0.55 * math.sin(math.pi * i / 20)) for i in range(11)]
            g.stroke(path if sx < 0 else path[::-1], 0.022, -0.05, -0.0, stone)
            cx, cz = sx * 1.78, 3.82
            spiral = [(cx + sx * (0.17 - 0.012 * i) * math.cos(i * 0.62), cz + (0.17 - 0.012 * i) * math.sin(i * 0.62))
                      for i in range(12)]
            g.stroke(spiral, 0.02, -0.055, -0.0, stone)
            g.prism(circle_pts(cx, cz, 0.055, 8), -0.07, -0.0, stone)
    # 不做台阶：门前和平台一样平（老人、推车进出方便，也不绊小朋友）
    # 两只大花钵 + 修剪球
    pm = mat.paint("#E4DBC6", 0.75, name="石钵_米白")
    green = mat.paint("#2F4A26", 0.8, name="修剪叶_深绿")
    leaf = leaf_m()
    rng = random.Random(77)
    urn = [(0.17, 0.14), (0.17, 0.23), (0.09, 0.33), (0.075, 0.45), (0.135, 0.5), (0.22, 0.66), (0.25, 0.92), (0.2, 0.96),
           (0.248, 1.01), (0.248, 1.05), (0.19, 1.05), (0.17, 0.97)]
    cone = [(0.19, 1.0), (0.235, 1.15), (0.2, 1.42), (0.13, 1.72), (0.015, 2.02)]     # 修剪成锥形的小树，盖住钵口
    if mob:
        urn = [(0.17, 0.14), (0.075, 0.42), (0.25, 0.92), (0.2, 1.02)]
        cone = [(0.23, 1.0), (0.015, 2.0)]
    for sx in (-1, 1):
        x, y = sx * 3.72, -1.74
        lathe_w(g, x, y, urn, 6 if mob else 14, pm)
        lathe_w(g, x, y, [(r * (1.0 if mob else 0.86), z) for r, z in cone], 6 if mob else 12, green)
        if mob:
            continue
        for i in range(170):
            z = 1.04 + 0.9 * (rng.random() ** 1.25)
            (r0, z0), (r1, z1) = next((u, v) for u, v in zip(cone, cone[1:]) if u[1] <= z <= v[1])
            r = (r0 + (r1 - r0) * (z - z0) / (z1 - z0)) * rng.uniform(0.86, 0.97)
            a = rng.uniform(0, 2 * math.pi)
            nrm = Vector((math.cos(a), math.sin(a), 0.32)).normalized()
            c = Vector((x + r * math.cos(a), y + r * math.sin(a), z))
            t1 = nrm.orthogonal().normalized()
            t2 = nrm.cross(t1)
            q = rng.uniform(0.038, 0.055)
            g.face([c - t1 * q - t2 * q, c + t1 * q - t2 * q, c + t1 * q + t2 * q, c - t1 * q + t2 * q], leaf,
                   [(0.15, 0.15), (0.85, 0.15), (0.85, 0.85), (0.15, 0.85)], world=True)
    g.obj(P + "正门门面", "trim", "正门石柱、雕花门楣和两只大花钵")


# =========================================================================== 总入口
def apply(shell_b, coll):
    global S
    S = shell_b
    restyle(coll)
    out = {}
    crest()
    out["door_tris"] = door_extras(coll)
    lanterns()
    entrance()
    if not S.MOB:
        out["curtains"], out["curtain_groups"] = curtains()
        out["hoods"], out["brackets"], out["pilasters"] = facade()
        out["ridge_crests"], out["flags"] = roof_deco(coll)
    return out


# =========================================================================== 导出后改 glb：窗帘、壁灯的自发光（网页按时段开关）
def patch_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    js = json.loads(data[20:20 + jlen].decode("utf-8"))
    rest = data[20 + jlen:]
    n = 0
    for m in js.get("materials", []):
        nm = m.get("name", "")
        if nm.startswith("城堡窗帘"):
            m["emissiveFactor"] = [0.34, 0.21, 0.11]
            bt = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")
            if bt:
                m["emissiveTexture"] = dict(bt)
        elif nm.startswith("城堡壁灯_暖光"):
            m["emissiveFactor"] = [1.0, 0.66, 0.34]
        else:
            continue
        m.setdefault("extensions", {})["KHR_materials_emissive_strength"] = {"emissiveStrength": 0.05}
        n += 1
    if n:
        used = js.setdefault("extensionsUsed", [])
        if "KHR_materials_emissive_strength" not in used:
            used.append("KHR_materials_emissive_strength")
    body = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body += b" " * (-len(body) % 4)
    total = 12 + 8 + len(body) + len(rest)
    with open(path + ".tmp", "wb") as f:
        f.write(data[:8] + struct.pack("<I", total) + struct.pack("<II", len(body), 0x4E4F534A) + body + rest)
    os.replace(path + ".tmp", path)
    return n

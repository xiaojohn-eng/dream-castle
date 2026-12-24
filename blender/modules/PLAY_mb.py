# -*- coding: utf-8 -*-
"""PLAY_mb.py —— 游乐场用的小网格生成器：直接拼顶点和面（不挂修改器，三角数可控），带图集 UV。"""
import json
import math
import os

import bpy
from mathutils import Matrix, Vector

import kit
import mat

ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "r5", "PLAY", "tex")
LAYOUT = json.load(open(os.path.join(TEX, "layout.json"), encoding="utf-8"))
TAU = 2 * math.pi


def V(*a):
    return Vector(a[0]) if len(a) == 1 else Vector(a)


# ------------------------------------------------------------------ 材质
_MC = {}


def clear():
    _MC.clear()


def tex_mat(key, png, rough=0.75, alpha=False, emit=0.0, metallic=0.0):
    name = "PLAY_" + key
    if name in _MC:
        return _MC[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, png), check_existing=True)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Specular IOR Level"].default_value = 0.25
    if alpha:
        # 大于阈值 → glTF 导出成 alphaMode=MASK
        g = nt.nodes.new("ShaderNodeMath")
        g.operation = "GREATER_THAN"
        g.inputs[1].default_value = 0.4
        nt.links.new(t.outputs["Alpha"], g.inputs[0])
        nt.links.new(g.outputs[0], b.inputs["Alpha"])
        m.use_backface_culling = False
        # 花叶背光面不发黑：自带一点自发光（用同一张图）
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.06
    if emit:
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    _MC[name] = m
    return m


def paint(hexc, rough=0.4, metallic=0.0, coat=0.0, key=None):
    return mat.paint(hexc, rough, name="PLAY_" + (key or hexc.lstrip("#")), metallic=metallic, coat=coat)


def glow_raw(hexc, strength, key):
    """彩色小灯泡（自发光）。"""
    name = "PLAY_灯_" + key
    if name in _MC:
        return _MC[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = mat.hex2lin(hexc)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = strength
    _MC[name] = m
    return m


def flowers():
    return tex_mat("花叶图集", "flowers.png", rough=0.85, alpha=True)


def rides():
    return tex_mat("彩画图集", "rides.png", rough=0.42)


def uvr(name, u, v):
    """图集里名为 name 的区域内 (u,v)∈[0,1]，v=0 在区域下沿。"""
    x0, y0, x1, y1 = LAYOUT[name]
    return ((x0 + (x1 - x0) * u) / 2048.0, 1.0 - (y1 - (y1 - y0) * v) / 2048.0)


def rect_uv(name, u0=0.0, v0=0.0, u1=1.0, v1=1.0):
    return [uvr(name, u0, v0), uvr(name, u1, v0), uvr(name, u1, v1), uvr(name, u0, v1)]


# ------------------------------------------------------------------ 网格生成器
LOW = False          # 手机版：基元自动少分段
_BULB_N = [0]


class MB:
    def __init__(self):
        self.v, self.f, self.uv, self.mi, self.sm, self.mats = [], [], [], [], [], []

    def midx(self, m):
        m = kit._mat(m)
        for i, q in enumerate(self.mats):
            if q == m:
                return i
        self.mats.append(m)
        return len(self.mats) - 1

    def add(self, pts, M=None):
        b = len(self.v)
        self.v.extend([(M @ Vector(p)) if M else Vector(p) for p in pts])
        return b

    def face(self, idx, m, uv=None, smooth=False):
        self.f.append(tuple(idx))
        self.mi.append(self.midx(m))
        self.sm.append(smooth)
        if uv is None:
            # 世界尺寸盒式 UV
            p = [self.v[i] for i in idx]
            n = (p[1] - p[0]).cross(p[2] - p[0])
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if az >= ax and az >= ay:
                uv = [(q.x, q.y) for q in p]
            elif ax >= ay:
                uv = [(q.y, q.z) for q in p]
            else:
                uv = [(q.x, q.z) for q in p]
        self.uv.append(list(uv))

    def poly(self, pts, m, uv=None, M=None, smooth=False):
        b = self.add(pts, M)
        self.face(range(b, b + len(pts)), m, uv, smooth)

    def box(self, c, s, m, M=None, uv=None, rz=0.0):
        cx, cy, cz = c
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        R = Matrix.Translation(c) @ Matrix.Rotation(rz, 4, "Z")
        if M:
            R = M @ R
        b = self.add([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                      (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], R)
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face([b + i for i in q], m, uv)

    def loft(self, rings, m, smooth=True, closed=True, cap0=False, cap1=False, uv=None, M=None):
        """rings：一串点圈（点数相同）。uv=区域名时 u 沿圈、v 沿长度。"""
        k = len(rings[0])
        nr = len(rings)
        b = self.add([p for r in rings for p in r], M)
        nk = k if closed else k - 1
        for i in range(nr - 1):
            for j in range(nk):
                a0, a1 = b + i * k + j, b + i * k + (j + 1) % k
                c1, c0 = a1 + k, a0 + k
                t = None
                if uv:
                    u0, u1 = j / nk, (j + 1) / nk
                    v0, v1 = i / (nr - 1), (i + 1) / (nr - 1)
                    t = [uvr(uv, u0, v0), uvr(uv, u1, v0), uvr(uv, u1, v1), uvr(uv, u0, v1)]
                self.face((a0, a1, c1, c0), m, t, smooth)
        if cap0:
            self.face([b + j for j in reversed(range(k))], m, None, False)
        if cap1:
            self.face([b + (nr - 1) * k + j for j in range(k)], m, None, False)

    def tube(self, path, radii, m, segs=8, smooth=True, caps=True, M=None):
        P = [Vector(p) for p in path]
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * len(P)
        if LOW:
            segs = min(segs, 3 if max(radii) < 0.04 else 5)
        rings = []
        prev_n = None
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            if prev_n is None:
                ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                n = (ref - t * ref.dot(t)).normalized()
            else:
                n = (prev_n - t * prev_n.dot(t)).normalized()
            prev_n = n
            bi = t.cross(n)
            r = radii[i]
            rings.append([p + (n * math.cos(TAU * j / segs) + bi * math.sin(TAU * j / segs)) * r for j in range(segs)])
        self.loft(rings, m, smooth=smooth, cap0=caps, cap1=caps, M=M)

    def lathe(self, profile, segs, m, c=(0, 0, 0), smooth=True, a0=0.0, a1=TAU, uv=None, M=None, ripple=None):
        """profile=[(r,z)...]，绕竖轴。ripple(a)→半径系数。"""
        full = abs(a1 - a0 - TAU) < 1e-6
        if LOW and full and segs > 8:
            segs = max(8, int(segs * 0.7))
        n = segs if full else segs + 1
        rings = []
        for r, z in profile:
            ring = []
            for j in range(n):
                a = a0 + (a1 - a0) * j / segs
                k = ripple(a) if ripple else 1.0
                ring.append(Vector((c[0] + r * k * math.cos(a), c[1] + r * k * math.sin(a), c[2] + z)))
            rings.append(ring)
        self.loft(rings, m, smooth=smooth, closed=full, uv=uv, M=M)

    def ball(self, c, r, m, segs=10, rings=6, smooth=True, M=None, noise=0.0, seed=0):
        rx, ry, rz = (r, r, r) if not isinstance(r, (list, tuple)) else r
        if LOW:
            segs, rings = max(5, segs - 3), max(3, rings - 2)
        rr = []
        for i in range(rings + 1):
            ph = -math.pi / 2 + math.pi * i / rings
            ring = []
            for j in range(segs):
                th = TAU * j / segs
                k = 1.0
                if noise:
                    k = 1.0 + noise * math.sin(3.1 * th + seed + 2.3 * i) * math.cos(2.0 * ph + seed + j)
                ph2 = max(-1.535, min(1.535, ph))
                ring.append(Vector((c[0] + rx * k * math.cos(ph2) * math.cos(th),
                                    c[1] + ry * k * math.cos(ph2) * math.sin(th), c[2] + rz * k * math.sin(ph2))))
            rr.append(ring)
        self.loft(rr, m, smooth=smooth, cap0=True, cap1=True, M=M)

    def gem(self, c, r, m, M=None):
        """小灯泡是八棱双锥；别的小颗粒 8 面（手机 4 面）。"""
        cx, cy, cz = c
        bulb = getattr(m, "name", str(m)).startswith("PLAY_灯_")
        if bulb:
            r *= 0.7
        if bulb and LOW:             # 手机版灯泡隔一个放一个
            _BULB_N[0] += 1
            if _BULB_N[0] % 2:
                return
        if bulb:                     # 上下尖 + 两圈错开：侧看近圆，面数和双锥一样（电脑 16，手机 12）
            n = 3 if LOW else 4
            lat = math.radians(27 if LOW else 34)
            rr_, hz = r * math.cos(lat), r * math.sin(lat)
            up = [(cx + rr_ * math.cos(TAU * k / n), cy + rr_ * math.sin(TAU * k / n), cz + hz) for k in range(n)]
            dn = [(cx + rr_ * math.cos(TAU * (k + 0.5) / n), cy + rr_ * math.sin(TAU * (k + 0.5) / n), cz - hz)
                  for k in range(n)]
            b = self.add(up + dn + [(cx, cy, cz + r), (cx, cy, cz - r)], M)
            uv3 = [(0, 0), (1, 0), (0, 1)]
            for k in range(n):
                j = (k + 1) % n
                self.face((b + k, b + j, b + 2 * n), m, uv3, True)
                self.face((b + n + k, b + j, b + k), m, uv3, True)
                self.face((b + n + k, b + n + j, b + j), m, uv3, True)
                self.face((b + n + j, b + n + k, b + 2 * n + 1), m, uv3, True)
            return
        if LOW:          # 4 面小四面体
            k = r * 0.8
            b = self.add([(cx + k, cy + k, cz + k), (cx - k, cy - k, cz + k), (cx - k, cy + k, cz - k), (cx + k, cy - k, cz - k)], M)
            for f_ in ((0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)):
                self.face([b + q for q in f_], m, [(0, 0), (1, 0), (0, 1)])
            return
        b = self.add([(cx + r, cy, cz), (cx, cy + r, cz), (cx - r, cy, cz), (cx, cy - r, cz), (cx, cy, cz + r),
                      (cx, cy, cz - r)], M)
        for a, d in ((0, 1), (1, 2), (2, 3), (3, 0)):
            self.face((b + a, b + d, b + 4), m, [(0, 0), (1, 0), (0, 1)])
            self.face((b + d, b + a, b + 5), m, [(0, 0), (1, 0), (0, 1)])

    def disc(self, c, r, m, segs=16, M=None, uv=None):
        cx, cy, cz = c
        pts = [(cx + r * math.cos(TAU * j / segs), cy + r * math.sin(TAU * j / segs), cz) for j in range(segs)]
        t = None
        if uv:
            t = [uvr(uv, 0.5 + 0.5 * math.cos(TAU * j / segs), 0.5 + 0.5 * math.sin(TAU * j / segs)) for j in range(segs)]
        self.poly(pts, m, t, M)

    def build(self, name, coll=None, **tags):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        uvl = me.uv_layers.new(name="UVMap")
        for i, p in enumerate(me.polygons):
            p.material_index = self.mi[i]
            p.use_smooth = self.sm[i]
            for k, li in enumerate(p.loop_indices):
                uvl.data[li].uv = self.uv[i][k]
        me.update()
        me.validate()
        o = bpy.data.objects.new(name, me)
        kit._coll(coll).objects.link(o)
        if tags:
            kit.tag(o, **tags)
        return o


BULB = {"暖白": ("#FFAE52", 2.6), "粉": ("#FF5F95", 2.2), "蓝": ("#55BCFF", 2.2)}


def glow(hexc, strength, key):
    hexc, strength = BULB.get(key, (hexc, strength))
    return glow_raw(hexc, strength, key)


def bar_mat():
    return tex_mat("栏杆贴图", "bars.png", rough=0.45, alpha=True)


def bar_panel(mb, a, b, h, row):
    """手机版一段栏杆 = 一片带透贴图（2 三角）。a、b 是贴地两端点。"""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    v1, v0 = 1 - row / 8 - 0.003, 1 - (row + 1) / 8 + 0.003
    up = Vector((0, 0, h))
    mb.poly([a, b, b + up, a + up], bar_mat(), [(0, v0), (L, v0), (L, v1), (0, v1)])


def collider(name, boxes):
    """简化碰撞盒 [(中心, 尺寸, 绕 z 弧度)]：role=collider，网页不显示，出图不渲。"""
    mb = MB()
    m = paint("#FF00FF", 1.0, key="碰撞代理")
    for c, s, rz in boxes:
        mb.box(c, s, m, rz=rz)
    o = mb.build(name, role="collider", float_ok=True)
    o.hide_render = True
    return o


def spin(o, center, axis="z", rpm=3.0, upright=False, bob=0.0, period=3.0, phase=0.0, group="", label=None, note=None):
    kit.tag(o, anim="spin", x_spin_center=[round(float(v), 3) for v in center], x_spin_axis=axis, x_rpm=rpm,
            x_spin_group=group)
    if label and not o.get("label_zh"):
        kit.tag(o, label_zh=label)
    if note:
        kit.tag(o, x_spin_note=note)
    if upright:
        kit.tag(o, x_upright=True)
    if bob:
        kit.tag(o, x_bob_m=bob, x_bob_period_s=period, x_phase_deg=phase)
    return o


# ------------------------------------------------------------------ 花丛、树冠、绿雕
def clump_src(name, cell, w, h, top=None, z_top=0.55, tags=None, carpet=None, n_cross=3):
    """三片交叉的立片 + 一片俯视顶片（8 三角），做实例源。原点在地面中心。"""
    mb = MB()
    fm = flowers()
    for k in range(n_cross):
        a = math.pi * k / n_cross
        dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
        mb.poly([(-dx, -dy, 0), (dx, dy, 0), (dx, dy, h), (-dx, -dy, h)], fm, rect_uv("fl_" + cell))
    if top:
        s = w * 0.37
        mb.poly([(-s, -s, h * z_top - 0.02), (s, -s, h * z_top + 0.02), (s, s, h * z_top + 0.05),
                 (-s, s, h * z_top + 0.01)], fm, rect_uv("fl_" + top))
    if carpet:          # 贴地花毯：相邻花丛叠起来连成片
        s = w * 0.74
        mb.poly([(-s, -s, 0.05), (s, -s, 0.075), (s, s, 0.1), (-s, s, 0.08)], fm, rect_uv("fl_" + carpet))
    return mb.build(name, **(tags or {}))


def cross_crown(mb, c, rx, rz, cell, n, rnd):
    """树冠：很多朝向不一的叶团片。"""
    fm = flowers()
    for i in range(n):
        while True:
            u, v, w = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)
            if u * u + v * v + w * w <= 1:
                break
        p = Vector((c[0] + u * rx, c[1] + v * rx, c[2] + w * rz))
        s = rx * rnd.uniform(0.42, 0.62)
        a = rnd.uniform(0, TAU)
        ex = Vector((math.cos(a), math.sin(a), 0)) * s
        tilt = rnd.uniform(-0.7, 0.7)
        ey = Vector((-math.sin(a) * math.sin(tilt), math.cos(a) * math.sin(tilt), math.cos(tilt))) * s
        mb.poly([p - ex - ey, p + ex - ey, p + ex + ey, p - ex + ey], fm, rect_uv("fl_" + cell))


def leaf_blob(mb, c, r, segs=12, rings=8, noise=0.07, seed=0, M=None):
    """绿雕的一团：带起伏的椭球 + 密叶贴图（按面贴块）。"""
    rx, ry, rz = (r, r, r) if not isinstance(r, (list, tuple)) else r
    fm = flowers()
    b0 = len(mb.f)
    mb.ball(c, (rx, ry, rz), fm, segs, rings, True, M, noise, seed)
    for i in range(b0, len(mb.f)):
        n = len(mb.f[i])
        u = (i * 0.37) % 0.45
        v = (i * 0.61) % 0.45
        if n == 4:
            mb.uv[i] = rect_uv("fl_leaftile", u, v, u + 0.5, v + 0.5)
        else:
            mb.uv[i] = [uvr("fl_leaftile", u + 0.25 + 0.25 * math.cos(TAU * j / n), v + 0.25 + 0.25 * math.sin(TAU * j / n))
                        for j in range(n)]

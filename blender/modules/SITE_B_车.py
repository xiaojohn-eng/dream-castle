# -*- coding: utf-8 -*-
"""SITE_B 的车：全部程序建模（不带任何车标）。车身是沿车长放样的截面，窗、门缝、灯、镜子、内饰、车轮都单独做。
局部坐标：+X 车头，Y 左右，Z 向上，原点 = 车身中心正下方地面。
build(kind, res, mats) → bpy 网格物体（不挂集合，调用方自己 link）。res: "hi" / "web" / "mob"。"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


# --------------------------------------------------------------------------- 网格收集器
class B:
    def __init__(self):
        self.v, self.f, self.m, self.uv, self.sm = [], [], [], [], []
        self.mats = []

    def mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, pts, mat, uv=None, smooth=True):
        n = len(self.v)
        self.v.extend([tuple(p) for p in pts])
        self.f.append(list(range(n, n + len(pts))))
        self.m.append(self.mi(mat))
        self.uv.append(uv)
        self.sm.append(smooth)

    def quad(self, a, b, c, d, mat, uv=None, smooth=True):
        self.add([a, b, c, d], mat, uv, smooth)

    def box(self, c, s, mat, rot=None, smooth=False, chamfer=0.0):
        cx, cy, cz = c
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        R = Matrix.Identity(3)
        if rot:
            R = (Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y")
                 @ Matrix.Rotation(math.radians(rot[0]), 3, "X"))
        C = Vector(c)

        def P(x, y, z):
            return C + R @ Vector((x, y, z))
        if chamfer > 0:
            ch = min(chamfer, hx * 0.9, hy * 0.9, hz * 0.9)
            # 上下两圈八边形（俯视倒角），再收一点顶
            def ring(z, inset):
                a, b = hx - inset, hy - inset
                return [P(-a + ch, -b, z), P(a - ch, -b, z), P(a, -b + ch, z), P(a, b - ch, z),
                        P(a - ch, b, z), P(-a + ch, b, z), P(-a, b - ch, z), P(-a, -b + ch, z)]
            r0, r1, r2, r3 = ring(-hz, ch), ring(-hz + ch, 0), ring(hz - ch, 0), ring(hz, ch)
            for lo, hi in ((r0, r1), (r1, r2), (r2, r3)):
                for i in range(8):
                    j = (i + 1) % 8
                    self.quad(lo[i], lo[j], hi[j], hi[i], mat)
            self.add(r3, mat)
            self.add(r0[::-1], mat)
            return
        v = [P(-hx, -hy, -hz), P(hx, -hy, -hz), P(hx, hy, -hz), P(-hx, hy, -hz),
             P(-hx, -hy, hz), P(hx, -hy, hz), P(hx, hy, hz), P(-hx, hy, hz)]
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.add([v[i] for i in q], mat, None, smooth)

    def revolve(self, profile, center, seg, mat_of_band, axis="y", smooth=True, a0=0.0, a1=360.0, flip=False):
        """profile: [(r, h)] 沿轴 h；mat_of_band: 函数 band_index → 材质。"""
        cx, cy, cz = center
        full = abs(a1 - a0 - 360.0) < 1e-6
        n = seg if full else seg + 1
        rings = []
        for i in range(n):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            ca, sa = math.cos(a), math.sin(a)
            ring = []
            for r, h in profile:
                if axis == "y":
                    ring.append((cx + r * ca, cy + h, cz + r * sa))
                elif axis == "x":
                    ring.append((cx + h, cy + r * ca, cz + r * sa))
                else:
                    ring.append((cx + r * ca, cy + r * sa, cz + h))
            rings.append(ring)
        for i in range(seg):
            j = (i + 1) % len(rings) if full else i + 1
            for k in range(len(profile) - 1):
                q = [rings[i][k], rings[j][k], rings[j][k + 1], rings[i][k + 1]]
                if flip:
                    q = q[::-1]
                self.add(q, mat_of_band(k), None, smooth)

    def tube(self, path, r, sides, mat, caps=False):
        pts = [Vector(p) for p in path]
        rings = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
            u = d.cross(up).normalized()
            w = d.cross(u).normalized()
            rings.append([p + (u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) * r
                          for k in range(sides)])
        for i in range(len(rings) - 1):
            for k in range(sides):
                j = (k + 1) % sides
                self.quad(rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k], mat)
        if caps:
            self.add(rings[0][::-1], mat)
            self.add(rings[-1], mat)

    def obj(self, name, sharp_deg=35.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        for p, mi, sm in zip(me.polygons, self.m, self.sm):
            p.material_index = mi
            p.use_smooth = sm
        uvl = me.uv_layers.new(name="UVMap")
        for p, uv in zip(me.polygons, self.uv):
            if uv:
                for li, c in zip(p.loop_indices, uv):
                    uvl.data[li].uv = c
            else:
                for li in p.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    uvl.data[li].uv = (co.x, co.z)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(me)
        bm.free()
        try:
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
        except Exception:
            pass
        me.update()
        return bpy.data.objects.new(name, me)


# --------------------------------------------------------------------------- 车身放样
def lerp_profile(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            t = 0 if x1 == x0 else (x - x0) / (x1 - x0)
            return z0 + (z1 - z0) * t
    return pts[-1][1]


class Body:
    def __init__(self, sp):
        self.sp = sp
        self.L = sp["L"]
        self.W = sp["W"]

    def halfw(self, x):
        sp = self.sp
        hw = self.W / 2
        xf = self.L / 2 - sp.get("nose_taper", 0.55)
        xr = -self.L / 2 + sp.get("tail_taper", 0.45)
        if x > xf:
            t = (x - xf) / (self.L / 2 - xf)
            hw *= 1 - sp.get("nose_k", 0.14) * t * t
        if x < xr:
            t = (xr - x) / (xr + self.L / 2)
            hw *= 1 - sp.get("tail_k", 0.1) * t * t
        return hw

    def top(self, x):
        return lerp_profile(self.sp["top"], x)

    def bottom(self, x):
        sp = self.sp
        zb = lerp_profile(sp["bottom"], x)
        for xw in sp.get("arches", ()):
            R = sp["wheel_r"] + sp.get("arch_gap", 0.07)
            d = abs(x - xw)
            if d < R:
                zb = max(zb, sp["wheel_r"] + math.sqrt(max(R * R - d * d, 0.0)))
        return zb

    def section(self, x):
        """半截面 10 个点 (y, z)：底中 → 侧 → 腰线 → 窗 → 顶中。"""
        sp = self.sp
        w = self.halfw(x)
        zt = self.top(x)
        zb = min(self.bottom(x), zt - 0.04)
        belt = lerp_profile(sp["belt"], x)
        zs = min(belt, zt - 0.015)
        zs = max(zs, zb + 0.03)
        h = max(0.0, zt - zs)
        tumble = sp.get("tumble", 0.34)
        k = min(1.0, h / 0.3)
        zm = zb + (zs - zb) * 0.55
        p = [(0.0, zb), (w - 0.11, zb), (w - 0.025, zb + min(0.08, (zm - zb) * 0.6)), (w, zm),
             (w - 0.012, max(zm, zs - 0.045)), (w - 0.05, zs)]
        y6 = w - 0.085
        z6 = zs + min(0.014, h * 0.5)
        y7 = y6 - tumble * max(0.0, h - 0.06) - (1 - k) * 0.06
        z7 = zs + max(h * 0.35 if h < 0.1 else h - 0.07, 0.012)
        z7 = min(z7, zt - 0.004)
        y8 = y7 - 0.085 - (1 - k) * w * 0.28
        z8 = zt - 0.01 * k - (1 - k) * 0.002
        p += [(y6, z6), (y7, max(z6, z7)), (max(y8, 0.1), max(z6, z7, z8)), (0.0, max(zt + 0.012, z6))]
        return p

    def y_at(self, x, z):
        """车身外表面在 (x, z) 处的半宽（贴门缝、把手用）。"""
        p = self.section(x)
        best = 0.0
        for (y0, z0), (y1, z1) in zip(p[1:], p[2:]):
            lo, hi = min(z0, z1), max(z0, z1)
            if lo - 1e-6 <= z <= hi + 1e-6:
                t = 0 if abs(z1 - z0) < 1e-9 else (z - z0) / (z1 - z0)
                best = max(best, y0 + (y1 - y0) * max(0, min(1, t)))
        return best or self.halfw(x)


def stations(sp, step, arch_step):
    L = sp["L"]
    xs = {-L / 2, L / 2, -L / 2 + 0.04, L / 2 - 0.04, -L / 2 + 0.14, L / 2 - 0.14}
    for x, _z in sp["top"] + sp["bottom"]:
        if -L / 2 < x < L / 2:
            xs.add(x)
    for a, b in sp.get("side_glass", ()) + sp.get("front_glass", ()) + sp.get("rear_glass", ()):
        xs.add(a)
        xs.add(b)
    for xw in sp.get("arches", ()):
        R = sp["wheel_r"] + sp.get("arch_gap", 0.07)
        ang = 0
        while ang <= 180:
            xs.add(round(xw + R * math.cos(math.radians(ang)), 4))
            ang += arch_step
    x = -L / 2
    while x < L / 2:
        xs.add(round(x, 4))
        x += step
    res = []
    for x in sorted(xs):
        if -L / 2 - 1e-6 <= x <= L / 2 + 1e-6 and (not res or x - res[-1] > min(step * 0.25, 0.035)):
            res.append(x)
    if res[-1] < L / 2 - 1e-6:
        res[-1] = L / 2
    return res


def in_any(x, ranges):
    return any(a - 1e-6 <= x <= b + 1e-6 for a, b in ranges)


def build_body(g, body, sp, res, M):
    step = {"hi": 0.09, "web": 0.3, "mob": 0.55}[res]
    arch_step = {"hi": 10, "web": 30, "mob": 45}[res]
    xs = stations(sp, step, arch_step)
    paint = M[sp["paint"]]
    upper = M[sp.get("upper", sp["paint"])]
    glass = M["glass"]
    dark = M["plastic"]
    rings = []
    for x in xs:
        half = body.section(x)
        loop = [(x, y, z) for y, z in half] + [(x, -y, z) for y, z in half[-2:0:-1]]
        rings.append(loop)
    n = len(rings[0])                 # 18
    for i in range(len(xs) - 1):
        xm = (xs[i] + xs[i + 1]) / 2
        hm = body.top(xm) - min(lerp_profile(sp["belt"], xm), body.top(xm))
        side = in_any(xm, sp.get("side_glass", ())) and hm > 0.16
        fg = in_any(xm, sp.get("front_glass", ()))
        rg = in_any(xm, sp.get("rear_glass", ()))
        for j in range(n):
            k = j if j < 9 else (n - 1 - j)     # 段号 0..8（左右对称）
            m = paint
            if k == 0:
                m = dark
            elif k == 1:
                m = dark if sp.get("rocker", True) else paint
            elif k == 5 and hm > 0.16:
                m = dark
            elif k == 6:
                m = glass if side else (upper if hm > 0.1 else paint)
            elif k in (7, 8):
                if (fg or rg) and hm > 0.06:
                    m = glass
                else:
                    m = upper if hm > 0.1 else paint
            a, b = rings[i], rings[i + 1]
            g.quad(a[j], a[(j + 1) % n], b[(j + 1) % n], b[j], m)
    g.add(list(rings[0]), paint, smooth=False)
    g.add(list(rings[-1])[::-1], paint, smooth=False)


# --------------------------------------------------------------------------- 车轮
def wheel(g, c, r, wd, side, res, M, style="alloy"):
    """side = +1 左（外面朝 +Y），-1 右。"""
    seg = {"hi": 40, "web": 16, "mob": 8}[res]
    cx, cy, cz = c
    ri = r * 0.66
    hw = wd / 2
    tire = M["rubber"]
    white = M["whitewall"]
    if res == "mob":
        g.revolve([(ri, -hw), (r, -hw * 0.7), (r, hw * 0.7), (ri, hw)], c, seg, lambda k: tire)
        g.revolve([(0.0, side * hw * 0.8), (ri, side * hw * 0.92)], c, seg, lambda k: M["rim"])
        return
    prof = [(ri, -hw * 0.82), (r * 0.9, -hw), (r * 0.985, -hw * 0.66), (r, 0.0), (r * 0.985, hw * 0.66), (r * 0.9, hw),
            (ri, hw * 0.82)]
    g.revolve(prof, c, seg, lambda k: tire)
    face = side * hw * 0.82
    if style == "vintage":
        g.revolve([(ri * 1.2, face + side * 0.012), (ri * 1.0, face + side * 0.012)], c, seg, lambda k: white, flip=side > 0)
    # 轮圈边沿 + 里面的暗盘
    g.revolve([(ri, face), (ri * 0.9, face + side * 0.008), (ri * 0.82, face - side * 0.02), (ri * 0.8, face - side * 0.07)],
              c, seg, lambda k: M["rim"], flip=side < 0)
    g.revolve([(ri * 0.82, face - side * 0.07), (0.0, face - side * 0.06)], c, seg, lambda k: M["rim_dark"], flip=side < 0)
    # 辐条
    nsp = {"alloy": 5, "vintage": 14, "steel": 0, "multi": 7}[style]
    for s in range(nsp):
        a = 2 * math.pi * s / nsp + 0.3
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = r * 0.12, ri * 0.86
        w0, w1 = (0.012, 0.012) if style == "vintage" else (r * 0.1, r * 0.075)
        y = cy + face - side * 0.012
        y_in = cy + face - side * 0.05

        def P(rr, off, yy):
            return (cx + rr * ca - off * sa, yy, cz + rr * sa + off * ca)
        f = [P(r0, -w0, y), P(r1, -w1, y), P(r1, w1, y), P(r0, w0, y)]
        g.add(f if side > 0 else f[::-1], M["rim"], None, False)
        for o0, o1 in ((-w0, -w1), (w1, w0)):
            q = [P(r0, o0 if o0 < 0 else w0, y_in), P(r1, o0 if o0 < 0 else w1, y_in),
                 P(r1, o0 if o0 < 0 else w1, y), P(r0, o0 if o0 < 0 else w0, y)]
            if res == "hi" or style != "vintage":
                g.add(q, M["rim"], None, False)
    if style == "steel":
        g.revolve([(ri * 0.8, face - side * 0.015), (ri * 0.55, face + side * 0.005), (0.0, face + side * 0.01)], c, seg,
                  lambda k: M["rim"], flip=side < 0)
    g.revolve([(r * 0.14, face - side * 0.04), (r * 0.13, face + side * 0.008), (r * 0.07, face + side * 0.022),
               (0.0, face + side * 0.024)], c, seg if res == "hi" else 8, lambda k: M["chrome"], flip=side < 0)


# --------------------------------------------------------------------------- 细节
def plate(g, M, x, z, facing, w=0.44, h=0.138):
    """车牌：facing = +1 车头 / -1 车尾。"""
    y0, y1 = -w / 2 * facing, w / 2 * facing
    g.box((x - 0.006 * facing, 0, z), (0.012, w + 0.02, h + 0.02), M["plastic"])
    X = x + 0.004 * facing
    g.add([(X, y0, z - h / 2), (X, y1, z - h / 2), (X, y1, z + h / 2), (X, y0, z + h / 2)], M["plate"],
          [(0, 0), (1, 0), (1, 1), (0, 1)], False)


def mirrors(g, body, sp, res, M):
    x = sp["mirror_x"]
    z = lerp_profile(sp["belt"], x) + 0.08
    for s in (1, -1):
        y = body.halfw(x)
        g.box((x, s * (y + 0.03), z - 0.03), (0.05, 0.1, 0.03), M["plastic"])
        g.box((x - 0.01, s * (y + 0.11), z), (0.11, 0.16, 0.12), M[sp["paint"]], chamfer=0.035 if res != "mob" else 0.0)
        g.box((x - 0.07, s * (y + 0.11), z), (0.006, 0.13, 0.09), M["chrome"])


def seams_handles(g, body, sp, res, M):
    if res == "mob":
        return
    zt = lerp_profile(sp["belt"], 0.0) - 0.04
    for x in sp.get("seams", ()):
        zb = body.bottom(x) + 0.09
        n = 6 if res == "web" else 16
        for s in (1, -1):
            prev = None
            for i in range(n + 1):
                z = zb + (zt - zb) * i / n
                y = body.y_at(x, z) + 0.004
                cur = ((x - 0.006, s * y, z), (x + 0.006, s * y, z))
                if prev:
                    q = [prev[0], prev[1], cur[1], cur[0]]
                    g.add(q if s < 0 else q[::-1], M["seam"], None, False)
                prev = cur
    for x in sp.get("handles", ()):
        z = lerp_profile(sp["belt"], x) - 0.11
        for s in (1, -1):
            y = body.y_at(x, z) + 0.014
            g.box((x, s * y, z), (0.14, 0.022, 0.03), M["chrome"], chamfer=0.008 if res == "hi" else 0.0)
    # 轮拱黑边
    for xw in sp.get("arches", ()):
        R = sp["wheel_r"] + sp.get("arch_gap", 0.07) + 0.012
        for s in (1, -1):
            pts = []
            steps = 8 if res == "web" else 18
            for i in range(steps + 1):
                a = math.radians(12 + 156 * i / steps)
                x = xw + R * math.cos(a)
                z = sp["wheel_r"] + R * math.sin(a)
                pts.append((x, s * (body.y_at(x, z) + 0.004), z))
            g.tube(pts, 0.018, 4 if res == "web" else 8, M["plastic"])


def interior(g, sp, res, M):
    """透过玻璃看得见的座椅、仪表台、方向盘、地板。"""
    leather = M[sp.get("seat", "seat_dark")]
    rows = sp["seat_rows"]                  # [(x, z, 宽, 个数)]
    zf = sp.get("floor", 0.45)
    w = sp["W"] / 2 - 0.16
    if res != "mob":
        a, b = sp["cabin"]
        g.quad((a, -w, zf), (b, -w, zf), (b, w, zf), (a, w, zf), M["floor"])
    for x, z, sw, n in rows:
        ys = [-sw / 2 + sw / n * (i + 0.5) for i in range(n)] if n > 1 else [0.0]
        for y in ys:
            cw = min(sw / n - 0.04, 0.54)
            if res == "mob":
                g.box((x - 0.14, y, z + 0.24), (0.12, cw, 0.55), leather)
                continue
            ch = 0.04 if res == "hi" else 0.035
            g.box((x + 0.06, y, z - 0.05), (0.42, cw, 0.13), leather, chamfer=ch)
            g.box((x - 0.17, y, z + 0.25), (0.13, cw, 0.55), leather, rot=(0, -12, 0), chamfer=ch)
            g.box((x - 0.24, y, z + 0.63), (0.09, cw * 0.55, 0.17), leather, chamfer=ch)
    if res == "mob":
        return
    xd, zd = sp["dash"]
    g.box((xd, 0, zd), (0.34, 2 * w, 0.16), M["dash"], chamfer=0.05)
    # 方向盘
    cx, cy, cz = xd - 0.27, w * 0.5, zd + 0.04
    R = 0.17
    path = [(cx - 0.06 * math.sin(a), cy + R * math.cos(a), cz + R * math.sin(a)) for a in
            [2 * math.pi * i / (12 if res == "web" else 28) for i in range((12 if res == "web" else 28) + 1)]]
    g.tube(path, 0.018, 5 if res == "web" else 10, M["dash"])
    g.tube([(cx + 0.12, cy, cz - 0.05), (cx, cy, cz)], 0.028, 6, M["dash"])
    for a in (math.pi * 0.5, math.pi * 1.17, math.pi * 1.83):
        g.tube([(cx, cy, cz), (cx - 0.06 * math.sin(a), cy + R * math.cos(a), cz + R * math.sin(a))], 0.012, 4, M["dash"])


def lamps_modern(g, body, sp, res, M):
    L = sp["L"]
    xf = L / 2 - 0.045
    w = body.halfw(xf) - 0.04
    zh = sp.get("head_z", 0.66)
    for s in (1, -1):
        y = s * (w - 0.17)
        g.box((xf + 0.012, y, zh), (0.07, 0.3, 0.13), M["chrome"], rot=(0, -8, s * -9), chamfer=0.03 if res != "mob" else 0)
        g.box((xf + 0.052, y, zh), (0.02, 0.25, 0.095), M["lens"], rot=(0, -8, s * -9), chamfer=0.028 if res != "mob" else 0)
        if res != "mob":
            g.revolve([(0.0, 0.07), (0.024, 0.066), (0.038, 0.055)], (xf, y - s * 0.05, zh), 8, lambda k: M["bulb"], axis="x")
            g.box((xf + 0.064, y + s * 0.02, zh - 0.055), (0.012, 0.2, 0.014), M["drl"], rot=(0, 0, s * -9))
    zt = sp.get("tail_z", 0.82)
    xr = -L / 2 + 0.03
    wr = body.halfw(xr) - 0.03
    for s in (1, -1):
        g.box((xr - 0.02, s * (wr - 0.1), zt), (0.07, 0.2, 0.2), M["tail"], chamfer=0.035 if res != "mob" else 0)
        if res != "mob":
            g.box((xr - 0.058, s * (wr - 0.1), zt - 0.05), (0.012, 0.14, 0.04), M["amber"])
    # 进气格栅
    if not sp.get("no_grille"):
        gz = sp.get("grille_z", 0.5)
        gw = sp.get("grille_w", 0.66)
        g.box((L / 2 + 0.004, 0, gz), (0.03, gw, 0.19), M["plastic"], chamfer=0.01 if res != "mob" else 0)
        for i in range(4 if res != "mob" else 0):
            g.box((L / 2 + 0.022, 0, gz - 0.065 + 0.043 * i), (0.012, gw - 0.04, 0.012), M["chrome"])
    g.box((L / 2 - 0.015, 0, 0.34), (0.08, 2 * body.halfw(L / 2 - 0.05) - 0.14, 0.08), M["plastic"])
    g.box((-L / 2 + 0.015, 0, 0.36), (0.08, 2 * body.halfw(-L / 2 + 0.05) - 0.14, 0.09), M["plastic"])


def wipers_roofrack(g, body, sp, res, M):
    if res == "mob":
        return
    if sp.get("rails"):
        a, b = sp["rails"]
        for s in (1, -1):
            y = s * (body.halfw(0) - 0.3)
            g.tube([(a, y, body.top(a) + 0.01), (a + 0.12, y, body.top(a) + 0.1), (b - 0.12, y, body.top(b) + 0.1),
                    (b, y, body.top(b) + 0.01)], 0.018, 5, M["chrome"])
    if sp.get("front_glass"):
        a, b = sp["front_glass"][0]
        for y in (-0.3, 0.25):
            x0 = b - 0.02
            g.tube([(x0 + 0.01, y, body.top(x0) + 0.02), (x0 - 0.08, y + 0.4, body.top(x0 - 0.08) + 0.028)], 0.008, 4,
                   M["plastic"])


# --------------------------------------------------------------------------- 各车型
def spec_sedan():
    L = 4.5
    return dict(L=L, W=1.84, wheel_r=0.34, wheel_w=0.23, axles=(1.38, -1.35), arches=(1.38, -1.35), paint="green",
                top=[(-2.25, 0.86), (-2.17, 1.0), (-1.55, 1.04), (-1.0, 1.36), (-0.55, 1.47), (0.25, 1.45), (1.02, 1.01),
                     (1.75, 0.88), (2.15, 0.76), (2.25, 0.62)],
                bottom=[(-2.25, 0.36), (-1.9, 0.26), (1.9, 0.24), (2.25, 0.32)], belt=[(-2.25, 0.99), (0, 0.94), (1.2, 0.93)],
                side_glass=((-1.12, -0.36), (-0.27, 0.72)), front_glass=((0.3, 0.98),), rear_glass=((-1.5, -1.02),),
                seams=(0.82, -0.31, -1.12), handles=(-0.12, -0.94), mirror_x=0.86, cabin=(-1.45, 0.95), dash=(0.86, 0.84),
                seat_rows=[(0.25, 0.55, 1.4, 2), (-0.68, 0.57, 1.45, 1)], seat="seat_tan", head_z=0.68, tail_z=0.88,
                grille_z=0.52)


def spec_suv():
    L = 4.45
    return dict(L=L, W=1.9, wheel_r=0.37, wheel_w=0.25, axles=(1.37, -1.33), arches=(1.37, -1.33), paint="silver",
                top=[(-2.225, 1.02), (-2.16, 1.5), (-1.85, 1.72), (-0.9, 1.78), (0.35, 1.74), (1.12, 1.17), (1.85, 1.02),
                     (2.14, 0.9), (2.225, 0.68)],
                bottom=[(-2.225, 0.45), (-1.9, 0.34), (1.9, 0.32), (2.225, 0.42)], belt=[(-2.225, 1.14), (1.2, 1.1)],
                side_glass=((-1.88, -1.28), (-1.17, -0.3), (-0.21, 0.78)), front_glass=((0.4, 1.08),), rear_glass=((-2.14, -1.92),),
                seams=(0.88, -0.25, -1.22), handles=(-0.06, -1.04), mirror_x=0.94, cabin=(-2.05, 1.0), dash=(0.95, 1.0),
                seat_rows=[(0.3, 0.68, 1.45, 2), (-0.62, 0.7, 1.5, 1), (-1.55, 0.7, 1.4, 1)], head_z=0.82, tail_z=1.14,
                grille_z=0.62, grille_w=0.8, rails=(-1.7, 0.1), arch_gap=0.08)


def spec_hatch():
    L = 3.85
    return dict(L=L, W=1.72, wheel_r=0.31, wheel_w=0.2, axles=(1.24, -1.2), arches=(1.24, -1.2), paint="yellow",
                upper="cream",
                top=[(-1.925, 0.8), (-1.89, 1.06), (-1.6, 1.46), (-1.0, 1.54), (0.15, 1.52), (0.92, 1.01), (1.55, 0.86),
                     (1.84, 0.74), (1.925, 0.58)],
                bottom=[(-1.925, 0.36), (-1.65, 0.25), (1.65, 0.24), (1.925, 0.32)], belt=[(-1.925, 0.98), (1.0, 0.93)],
                side_glass=((-1.45, -0.42), (-0.32, 0.6)), front_glass=((0.2, 0.9),), rear_glass=((-1.86, -1.64),),
                seams=(0.72, -0.36), handles=(-0.16,), mirror_x=0.74, cabin=(-1.7, 0.85), dash=(0.76, 0.83),
                seat_rows=[(0.14, 0.54, 1.3, 2), (-0.78, 0.57, 1.3, 1)], seat="seat_red", head_z=0.66, tail_z=0.93,
                grille_z=0.47, grille_w=0.5, nose_k=0.2)


def spec_ev():
    L = 4.4
    return dict(L=L, W=1.87, wheel_r=0.36, wheel_w=0.23, axles=(1.42, -1.38), arches=(1.42, -1.38), paint="blue",
                top=[(-2.2, 0.92), (-2.13, 1.12), (-1.75, 1.3), (-1.05, 1.52), (-0.35, 1.58), (0.35, 1.53), (1.22, 1.03),
                     (1.85, 0.86), (2.13, 0.72), (2.2, 0.54)],
                bottom=[(-2.2, 0.38), (-1.9, 0.27), (1.9, 0.26), (2.2, 0.34)], belt=[(-2.2, 1.06), (-1.2, 1.01), (1.3, 0.95)],
                side_glass=((-1.3, -0.3), (-0.21, 0.92)), front_glass=((0.42, 1.18),), rear_glass=((-1.95, -1.2),),
                seams=(1.0, -0.25, -1.3), handles=(-0.05, -1.08), mirror_x=1.06, cabin=(-1.7, 1.1), dash=(1.03, 0.86),
                seat_rows=[(0.38, 0.55, 1.45, 2), (-0.62, 0.58, 1.45, 1)], seat="seat_cream", head_z=0.66, tail_z=1.0,
                no_grille=True, nose_k=0.2, nose_taper=0.7, tumble=0.4, rocker=True)


def spec_van():
    L = 4.6
    return dict(L=L, W=1.94, wheel_r=0.36, wheel_w=0.23, axles=(1.5, -1.45), arches=(1.5, -1.45), paint="teal",
                upper="cream",
                top=[(-2.3, 1.45), (-2.22, 1.9), (-1.9, 2.06), (-0.8, 2.11), (1.35, 2.09), (1.88, 1.98), (2.14, 1.35),
                     (2.25, 1.08), (2.3, 0.72)],
                bottom=[(-2.3, 0.46), (-2.0, 0.33), (2.0, 0.33), (2.3, 0.46)], belt=[(-2.3, 1.2), (2.3, 1.18)],
                side_glass=((-2.02, -1.3), (-1.17, -0.4), (-0.27, 0.5), (0.63, 1.42)), front_glass=((1.89, 2.14),),
                rear_glass=(), seams=(1.55, 0.56, -0.34, -1.24), handles=(0.72, -0.18), mirror_x=1.72, cabin=(-2.05, 1.95),
                dash=(1.82, 1.07), seat_rows=[(1.25, 0.78, 1.5, 2), (0.1, 0.78, 1.55, 3), (-1.0, 0.78, 1.55, 3)],
                seat="seat_tan", floor=0.55, head_z=0.82, tail_z=1.0, grille_z=0.6, grille_w=0.5, tumble=0.12, nose_k=0.1,
                nose_taper=0.6, tail_k=0.07, rocker=False)


MODERN = {"sedan": spec_sedan, "suv": spec_suv, "hatch": spec_hatch, "ev": spec_ev, "van": spec_van}


def build_modern(g, sp, res, M):
    body = Body(sp)
    build_body(g, body, sp, res, M)
    for xw in sp["axles"]:
        for s in (1, -1):
            wheel(g, (xw, s * (sp["W"] / 2 - sp["wheel_w"] / 2 - 0.02), sp["wheel_r"]), sp["wheel_r"], sp["wheel_w"], s, res,
                  M, "steel" if sp is None else ("multi" if sp["paint"] in ("blue", "silver") else
                                                 "steel" if sp["paint"] in ("teal", "yellow") else "alloy"))
    interior(g, sp, res, M)
    seams_handles(g, body, sp, res, M)
    mirrors(g, body, sp, res, M)
    lamps_modern(g, body, sp, res, M)
    wipers_roofrack(g, body, sp, res, M)
    plate(g, M, sp["L"] / 2 + 0.035, 0.34 if sp["paint"] != "teal" else 0.45, 1)
    plate(g, M, -sp["L"] / 2 - 0.035, sp.get("tail_z", 0.82) - 0.2, -1)
    if sp["paint"] == "teal" and res != "mob":
        # 小巴：圆头灯圈、前脸奶油色腰线、车顶行李架
        for s in (1, -1):
            g.revolve([(0.13, 0.0), (0.135, 0.03), (0.11, 0.045)], (sp["L"] / 2 - 0.02, s * 0.6, 0.82), 14,
                      lambda k: M["chrome"], axis="x")
        g.box((sp["L"] / 2 - 0.02, 0, 1.12), (0.05, 1.7, 0.07), M["chrome"], chamfer=0.01)
        for x in (-1.6, -0.8, 0.0, 0.8):
            g.box((x, 0, 2.17), (0.07, 1.4, 0.04), M["chrome"])
        for s in (1, -1):
            g.tube([(-1.75, s * 0.7, 2.16), (0.95, s * 0.7, 2.16)], 0.022, 6, M["chrome"])
        g.box((-1.2, 0.05, 2.33), (0.75, 0.55, 0.28), M["suitcase"], chamfer=0.06)
        g.box((-0.3, -0.1, 2.28), (0.62, 0.7, 0.18), M["suitcase2"], chamfer=0.05)


def build_vintage(g, res, M):
    """1930 年代样子的老爷车：高直车厢 + 长发动机盖 + 外露翼子板 + 踏脚板 + 圆灯 + 辐条轮 + 备胎。"""
    paint = M["maroon"]
    fender = M["black"]
    chrome = M["chrome"]
    r = 0.4
    # 车厢（放样：后圆、前直）
    sp = dict(L=4.25, W=1.42, wheel_r=r, paint="maroon", upper="maroon",
              top=[(-1.55, 0.98), (-1.45, 1.45), (-1.22, 1.72), (-0.6, 1.8), (0.3, 1.78), (0.45, 1.7), (0.62, 1.2),
                   (0.66, 1.18), (1.7, 1.12), (1.74, 1.1)],
              bottom=[(-1.55, 0.6), (-1.2, 0.5), (1.74, 0.5)], belt=[(-2.0, 1.17), (1.74, 1.1)],
              side_glass=((-1.12, -0.52), (-0.4, 0.34)), front_glass=((0.46, 0.62),), rear_glass=((-1.46, -1.3),),
              tumble=0.14, nose_k=0.3, nose_taper=1.2, tail_k=0.12, tail_taper=0.5, rocker=False, arches=())

    class Shift(Body):
        def halfw(self, x):
            w = 0.71
            if x > 0.62:
                w = 0.44 - 0.07 * min(1.0, (x - 0.62) / 1.1)
            if x < -1.2:
                w *= 1 - 0.14 * ((-1.2 - x) / 0.35) ** 2
            return w
    body = Shift(sp)
    xs = [-1.55, -1.45, -1.3, -1.22, -1.12, -0.9, -0.6, -0.52, -0.4, -0.05, 0.3, 0.34, 0.46, 0.62, 0.66, 0.95, 1.3, 1.7]
    if res == "mob":
        xs = [-1.55, -1.45, -1.22, -1.12, -0.52, -0.4, 0.34, 0.46, 0.62, 0.66, 1.7]
    elif res == "hi":
        xs = sorted(set(xs + [-1.38, -1.05, -0.75, -0.25, 0.1, 0.4, 0.54, 0.8, 1.1, 1.5]))
    rings = []
    for x in xs:
        half = body.section(x)
        rings.append([(x, y, z) for y, z in half] + [(x, -y, z) for y, z in half[-2:0:-1]])
    n = len(rings[0])
    for i in range(len(xs) - 1):
        xm = (xs[i] + xs[i + 1]) / 2
        cab = xm < 0.62
        side = in_any(xm, sp["side_glass"])
        fg = in_any(xm, sp["front_glass"])
        rg = in_any(xm, sp["rear_glass"])
        for j in range(n):
            k = j if j < 9 else n - 1 - j
            m = paint
            if k == 0:
                m = M["plastic"]
            elif k == 5 and cab:
                m = chrome if res != "mob" else paint
            elif k == 6 and cab:
                m = M["glass"] if side else paint
            elif k in (7, 8):
                if fg or rg:
                    m = M["glass"]
                elif cab and xm > -1.25:
                    m = M["black"]            # 黑帆布车顶
            a, b = rings[i], rings[i + 1]
            g.quad(a[j], a[(j + 1) % n], b[(j + 1) % n], b[j], m)
    g.add(list(rings[0]), paint, smooth=False)
    g.add(list(rings[-1])[::-1], chrome, smooth=False)
    # 散热器护栅
    g.box((1.77, 0, 0.82), (0.1, 0.74, 0.66), chrome, chamfer=0.07 if res != "mob" else 0.0)
    g.box((1.825, 0, 0.8), (0.02, 0.62, 0.54), M["plastic"])
    for i in range(9 if res != "mob" else 0):
        g.box((1.842, -0.27 + 0.0675 * i, 0.8), (0.018, 0.018, 0.54), chrome)
    if res != "mob":
        g.revolve([(0.0, 0.13), (0.035, 0.1), (0.055, 0.04), (0.06, 0.0)], (1.77, 0, 1.15), 10, lambda k: chrome, axis="z")
        for i in range(7):                     # 发动机盖百叶
            for s in (1, -1):
                x = 0.82 + 0.09 * i
                g.box((x, s * (body.halfw(x) + 0.004), 0.86), (0.028, 0.012, 0.24), M["plastic"])
        g.box((1.18, 0, 1.135), (1.05, 0.025, 0.018), chrome)
    # 翼子板
    wy = 0.79
    steps = {"hi": 20, "web": 9, "mob": 5}[res]

    def fender_arc(xw, a0, a1, tail=None):
        pts = []
        R = r + 0.085
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((xw + R * math.cos(a), r + R * math.sin(a)))
        if tail:
            pts += tail
        return pts

    def ribbon(pts, y0, y1, mat, lip=0.06):
        for s in (1, -1):
            for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
                q = [(x0, s * y0, z0), (x1, s * y0, z1), (x1, s * (y1 - 0.07), z1 + 0.035), (x0, s * (y1 - 0.07), z0 + 0.035)]
                g.add(q if s < 0 else q[::-1], mat)
                q = [(x0, s * (y1 - 0.07), z0 + 0.035), (x1, s * (y1 - 0.07), z1 + 0.035), (x1, s * y1, z1), (x0, s * y1, z0)]
                g.add(q if s < 0 else q[::-1], mat)
                q = [(x0, s * y1, z0), (x1, s * y1, z1), (x1, s * y1, z1 - lip), (x0, s * y1, z0 - lip)]
                g.add(q if s < 0 else q[::-1], mat)
    front = fender_arc(1.42, -5, 165)
    front = [(2.02, 0.42)] + front[1:]
    ribbon(front + [(0.86, 0.36)], 0.42, 0.94, fender)
    rear = [(-0.7, 0.36)] + fender_arc(-1.38, 15, 170)
    ribbon(rear, 0.5, 0.94, fender)
    for s in (1, -1):                               # 踏脚板
        g.box((0.08, s * 0.8, 0.34), (1.6, 0.28, 0.05), fender, chamfer=0.012 if res == "hi" else 0.0)
        for i in range(5 if res != "mob" else 0):
            g.box((0.08, s * (0.71 + 0.045 * i), 0.368), (1.56, 0.012, 0.008), chrome)
    for x in (1.42, -1.38):
        for s in (1, -1):
            wheel(g, (x, s * wy, r), r, 0.15, s, res, M, "vintage")
    # 圆头灯
    for s in (1, -1):
        c = (1.78, s * 0.54, 0.9)
        g.revolve([(0.0, -0.14), (0.08, -0.11), (0.115, -0.04), (0.125, 0.02)], c, {"hi": 24, "web": 12, "mob": 8}[res],
                  lambda k: chrome, axis="x")
        g.revolve([(0.125, 0.02), (0.085, 0.048), (0.0, 0.062)], c, {"hi": 24, "web": 12, "mob": 8}[res], lambda k: M["lens"],
                  axis="x", flip=True)
        g.tube([(1.74, s * 0.54, 0.79), (1.74, s * 0.4, 0.62)], 0.022, 5, chrome)
    g.tube([(1.98, -0.72, 0.46), (2.04, -0.45, 0.43), (2.04, 0.45, 0.43), (1.98, 0.72, 0.46)], 0.035, 6, chrome)
    g.tube([(-1.76, -0.72, 0.52), (-1.8, -0.4, 0.5), (-1.8, 0.4, 0.5), (-1.76, 0.72, 0.52)], 0.032, 6, chrome)
    for s in (1, -1):
        g.box((-1.58, s * 0.55, 1.0), (0.07, 0.11, 0.11), M["tail"], chamfer=0.025 if res != "mob" else 0.0)
    # 车尾备胎
    seg = {"hi": 36, "web": 14, "mob": 8}[res]
    g.revolve([(0.23, -0.06), (0.36, -0.075), (0.4, 0.0), (0.36, 0.075), (0.23, 0.06)], (-1.67, 0, 0.92), seg,
              lambda k: M["rubber"], axis="x")
    g.revolve([(0.23, -0.06), (0.1, -0.08), (0.0, -0.085)], (-1.67, 0, 0.92), seg, lambda k: M["cream"], axis="x", flip=True)
    plate(g, M, 2.075, 0.43, 1, 0.4, 0.125)
    plate(g, M, -1.84, 0.56, -1, 0.4, 0.125)
    # 门缝、把手、车外后视镜
    if res != "mob":
        for x in (-1.16, -0.47, 0.4):
            for s in (1, -1):
                prev = None
                for i in range(7):
                    z = 0.55 + (1.13 - 0.55) * i / 6
                    y = body.y_at(x, z) + 0.005
                    cur = ((x - 0.006, s * y, z), (x + 0.006, s * y, z))
                    if prev:
                        q = [prev[0], prev[1], cur[1], cur[0]]
                        g.add(q if s < 0 else q[::-1], M["seam"], None, False)
                    prev = cur
        for x in (-0.6, -0.28):
            for s in (1, -1):
                g.box((x, s * (body.y_at(x, 1.03) + 0.015), 1.03), (0.12, 0.022, 0.025), chrome)
        for s in (1, -1):
            g.tube([(0.62, s * 0.66, 1.2), (0.7, s * 0.8, 1.34)], 0.012, 5, chrome)
            g.revolve([(0.0, -0.035), (0.05, -0.02), (0.062, 0.01), (0.0, 0.012)], (0.71, s * 0.81, 1.37), 10,
                      lambda k: chrome, axis="x")
    isp = dict(W=1.42, seat="seat_tan", floor=0.62, cabin=(-1.35, 0.6), seat_rows=[(0.06, 0.72, 1.1, 2),
                                                                                  (-0.86, 0.74, 1.1, 1)], dash=(0.5, 1.06))
    interior(g, isp, res, M)


def build(kind, res, M, name=None):
    g = B()
    if kind == "vintage":
        build_vintage(g, res, M)
    else:
        build_modern(g, MODERN[kind](), res, M)
    return g.obj(name or ("car_%s_%s" % (kind, res)))


LENGTH = {"vintage": 4.0, "van": 4.6, "ev": 4.4, "sedan": 4.5, "suv": 4.45, "hatch": 3.85}


# --------------------------------------------------------------------------- 材质
def _new(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name], False
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, True


def _pr(name, hexc, rough=0.4, metal=0.0, coat=0.0, emit=None, spec=0.5):
    m, fresh = _new(name)
    if not fresh:
        return m
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    r, g, bl = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = tuple((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in (r, g, bl))
    b.inputs["Base Color"].default_value = (*lin, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.04
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = spec
    if emit:
        b.inputs["Emission Color"].default_value = (*lin, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*lin, 1.0)
    return m


def thin_glass(name="SITE_B_车玻璃", tint=(0.62, 0.72, 0.78), min_ref=0.06):
    """薄玻璃：透明 + 按视角加反光（不折射，座椅看得清）。导出网页前换成半透明（to_web_glass）。"""
    m, fresh = _new(name)
    if not fresh:
        return m
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1.0)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.015
    gl.inputs["Color"].default_value = (0.95, 0.97, 1.0, 1.0)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.28
    mx = nt.nodes.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    mx.inputs[1].default_value = min_ref
    nt.links.new(lw.outputs["Fresnel"], mx.inputs[0])
    nt.links.new(mx.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.2, 0.25, 0.3, 0.35)
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    m.use_backface_culling = False
    return m


def to_web_glass(m, color=(0.035, 0.055, 0.075), alpha=0.34):
    """导出前：节点换成 Principled 半透明（glTF alphaMode BLEND）。"""
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = 0.03
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Alpha"].default_value = alpha
    nt.links.new(b.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    m["x_alpha"] = "blend"


def plate_mat(path, name="SITE_B_车牌"):
    m, fresh = _new(name)
    if not fresh:
        return m
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.6
    return m


def materials(texdir):
    import os
    M = {
        "maroon": _pr("SITE_B_漆_枣红", "#6E1620", 0.28, 0.35, 1.0),
        "black": _pr("SITE_B_漆_黑", "#141416", 0.22, 0.2, 1.0),
        "green": _pr("SITE_B_漆_墨绿", "#1F5A40", 0.28, 0.55, 1.0),
        "silver": _pr("SITE_B_漆_银灰", "#AEB6BE", 0.26, 0.85, 1.0),
        "blue": _pr("SITE_B_漆_天蓝", "#2F6FB8", 0.26, 0.6, 1.0),
        "yellow": _pr("SITE_B_漆_葵黄", "#E9A91B", 0.3, 0.2, 1.0),
        "teal": _pr("SITE_B_漆_湖蓝", "#2F8F8C", 0.28, 0.25, 1.0),
        "red": _pr("SITE_B_漆_车红", "#B3261E", 0.28, 0.35, 1.0),
        "cream": _pr("SITE_B_漆_奶油", "#ECE4C8", 0.3, 0.05, 1.0),
        "glass": thin_glass(),
        "lens": thin_glass("SITE_B_车灯罩", (0.95, 0.97, 1.0), 0.12),
        "rubber": _pr("SITE_B_车胎", "#17171A", 0.82, 0.0, spec=0.2),
        "whitewall": _pr("SITE_B_白胎圈", "#E8E2D0", 0.6),
        "rim": _pr("SITE_B_轮毂铝", "#C9CDD2", 0.24, 0.95),
        "rim_dark": _pr("SITE_B_刹车盘暗", "#3A3D42", 0.55, 0.7),
        "chrome": _pr("SITE_B_镀铬", "#E4E6E8", 0.1, 1.0),
        "plastic": _pr("SITE_B_车黑塑料", "#1D1E20", 0.55, 0.0, spec=0.35),
        "seam": _pr("SITE_B_车门缝", "#0A0A0B", 0.6),
        "floor": _pr("SITE_B_车内地板", "#202022", 0.9),
        "dash": _pr("SITE_B_车内饰黑", "#26262A", 0.45),
        "seat_dark": _pr("SITE_B_座椅深灰", "#34363C", 0.6),
        "seat_tan": _pr("SITE_B_座椅驼皮", "#A9713E", 0.45),
        "seat_red": _pr("SITE_B_座椅红皮", "#8E2A24", 0.45),
        "seat_cream": _pr("SITE_B_座椅米白", "#D9CDB2", 0.5),
        "tail": _pr("SITE_B_尾灯红", "#B0101A", 0.08, 0.1, 1.0, emit=0.25),
        "amber": _pr("SITE_B_转向灯", "#F09018", 0.12, 0.1, 1.0, emit=0.15),
        "bulb": _pr("SITE_B_灯芯", "#FFF6DC", 0.3, 0.0, emit=1.2),
        "drl": _pr("SITE_B_日行灯", "#EAF4FF", 0.2, 0.0, emit=0.8),
        "plate": plate_mat(os.path.join(texdir, "SITE_B_车牌.png")),
        "suitcase": _pr("SITE_B_行李箱棕", "#8A4E26", 0.45),
        "suitcase2": _pr("SITE_B_行李箱绿", "#3F5B45", 0.55),
    }
    return M

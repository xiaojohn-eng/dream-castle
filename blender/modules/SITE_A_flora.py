# -*- coding: utf-8 -*-
"""SITE_A 第 5 版：花草小库（真花瓣几何）。只给本块用。
   plant(kind, seed) 返回一个网格（米），原点在根部中心；材质两个：SITE_A_花瓣(顶点色) / SITE_A_叶茎(顶点色)。"""
import math
import random
import bpy
from mathutils import Vector, Matrix


def lin(h):
    """sRGB 十六进制 -> 线性 RGB。"""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


class Builder:
    def __init__(self):
        self.v, self.f, self.c, self.m = [], [], [], []

    def add(self, verts, faces, cols, mi):
        n = len(self.v)
        self.v += verts
        self.c += cols
        for fc in faces:
            self.f.append(tuple(i + n for i in fc))
            self.m.append(mi)

    def mesh(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", [True] * len(self.f))
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        flat = []
        for c in self.c:
            flat += [c[0], c[1], c[2], 1.0]
        ca.data.foreach_set("color", flat)
        me.update()
        return me


def _prof(pts, u):
    for (u0, w0), (u1, w1) in zip(pts, pts[1:]):
        if u <= u1:
            return w0 + (w1 - w0) * ((u - u0) / (u1 - u0 + 1e-9))
    return pts[-1][1]


ROUND = [(0, .20), (.25, .66), (.5, .93), (.72, 1.0), (.9, .84), (1.0, .28)]
POINT = [(0, .10), (.25, .70), (.5, 1.0), (.75, .78), (.92, .40), (1.0, .02)]
STRAP = [(0, .30), (.3, .85), (.6, 1.0), (.85, .62), (1.0, .03)]


def petal(B, M, az, L, W, th0, th1, curl, cup, r0, z0, cb, ct, nu=5, nv=3, prof=ROUND, mi=0, fold=0.0, colfn=None):
    """一片花瓣/叶：沿长度方向的仰角从 th0 变到 th1（度），末端外翻 curl。M 是整朵花的局部 -> 世界。"""
    verts, cols = [], []
    r, z = r0, z0
    ds = L / nu
    ca, sa = math.cos(az), math.sin(az)
    for i in range(nu + 1):
        u = i / nu
        k = max(0.0, (u - 0.62) / 0.38)
        th = math.radians(th0 + (th1 - th0) * u - curl * k * k)
        if i:
            r += math.cos(th) * ds
            z += math.sin(th) * ds
        hw = W * 0.5 * _prof(prof, u)
        for j in range(nv + 1):
            v = j / nv * 2 - 1
            lift = cup * hw * v * v + fold * hw * (abs(v) - 0.5)
            rr = r - math.sin(th) * lift
            zz = z + math.cos(th) * lift
            p = Vector((ca * rr - sa * v * hw, sa * rr + ca * v * hw, zz))
            verts.append(tuple(M @ p))
            c = colfn(u, v) if colfn else mix(cb, ct, u ** 0.8)
            cols.append(c)
    faces = []
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            faces.append((a, a + nv + 1, a + nv + 2, a + 1))
    B.add(verts, faces, cols, mi)


def tube(B, pts, r, col, mi=1, sides=3):
    verts, cols, faces = [], [], []
    for k, p in enumerate(pts):
        p = Vector(p)
        d = (Vector(pts[min(k + 1, len(pts) - 1)]) - Vector(pts[max(k - 1, 0)])).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        for s in range(sides):
            t = 2 * math.pi * s / sides
            verts.append(tuple(p + (a * math.cos(t) + b * math.sin(t)) * r))
            cols.append(col)
    for k in range(len(pts) - 1):
        for s in range(sides):
            a0 = k * sides + s
            a1 = k * sides + (s + 1) % sides
            faces.append((a0, a1, a1 + sides, a0 + sides))
    B.add(verts, faces, cols, mi)


def tilt_matrix(pos, tilt_deg, az, spin=0.0, s=1.0):
    ax = Vector((-math.sin(az), math.cos(az), 0))
    return (Matrix.Translation(pos) @ Matrix.Rotation(math.radians(tilt_deg), 4, ax) @
            Matrix.Rotation(spin, 4, "Z") @ Matrix.Scale(s, 4))


ROSE_COL = {"red": ("#5E0008", "#D0101F"), "crimson": ("#4A0014", "#A80A3C"), "pink": ("#C23A6C", "#F79AB8"),
            "blush": ("#E79AA8", "#FCE0E4"), "white": ("#E8DDB8", "#FBFAF4"), "apricot": ("#D8641C", "#FFC27A"),
            "yellow": ("#C99100", "#FFE24A")}
TULIP_COL = {"red": ("#7A0007", "#E0201C"), "yellow": ("#E09A00", "#FFDD30"), "pink": ("#D8367A", "#F9A8CB"),
             "white": ("#DCDCB0", "#FDFDF6"), "orange": ("#C23E00", "#FF9A1E"), "purple": ("#3A0A52", "#8A2AA8")}
PANSY_COL = {"violet": ("#2A0F6A", "#6C3BD0"), "yellow": ("#D98E00", "#FFD21C"), "white": ("#B9A9E0", "#F6F3FB"),
             "blue": ("#1C2C9C", "#5A7CF0")}


def rose_head(B, M, col, rng):
    cb, ct = lin(ROSE_COL[col][0]), lin(ROSE_COL[col][1])
    layers = [(5, .046, .052, 2, 28, 34, .35), (5, .043, .046, 28, 62, 22, .48), (5, .037, .038, 48, 86, 12, .6),
              (4, .030, .030, 64, 100, 4, .75), (3, .023, .026, 72, 112, 0, .9)]
    off = rng.uniform(0, 6.28)
    for li, (n, L, W, t0, t1, curl, cup) in enumerate(layers):
        for i in range(n):
            az = off + li * 0.66 + 2 * math.pi * i / n + rng.uniform(-.12, .12)
            sh = 1.0 - 0.07 * li
            petal(B, M, az, L * rng.uniform(.92, 1.08), W * rng.uniform(.92, 1.08), t0 + rng.uniform(-6, 6),
                  t1 + rng.uniform(-6, 6), curl, cup, .004, -.006 + .002 * li,
                  mix(cb, ct, 0.12 * (4 - li) * 0.5), tuple(c * (sh + (1 - sh) * .5) for c in ct), nu=5, nv=3)
    # 花萼
    g = lin("#2F5A1E")
    for i in range(5):
        petal(B, M, off + 2 * math.pi * i / 5 + .3, .034, .012, -18, -42, 0, .2, .006, -.008, g, g, nu=3, nv=1,
              prof=POINT, mi=1)


def tulip_head(B, M, col, rng):
    cb, ct = lin(TULIP_COL[col][0]), lin(TULIP_COL[col][1])
    off = rng.uniform(0, 6.28)
    for layer, (L, t0, t1, rad) in enumerate(((.072, 48, 96, .010), (.068, 62, 103, .006))):
        for i in range(3):
            az = off + layer * math.pi / 3 + 2 * math.pi * i / 3
            petal(B, M, az, L * rng.uniform(.93, 1.07), .048, t0 + rng.uniform(-5, 8), t1, -4, .7, rad, 0.0,
                  cb, ct, nu=6, nv=4, prof=[(0, .35), (.25, .85), (.5, 1.0), (.75, .85), (.92, .5), (1.0, .05)])


def pansy_head(B, M, col, rng):
    cb, ct = lin(PANSY_COL[col][0]), lin(PANSY_COL[col][1])
    dark = lin("#12082A")
    eye = lin("#FFC400")

    def fn_low(u, v):
        if u < .28:
            return eye
        if u < .62 and abs(v) < .7:
            return mix(dark, cb, (u - .28) / .34)
        return mix(cb, ct, (u - .5) * 2)

    def fn_up(u, v):
        return mix(cb, ct, u ** .7)
    off = rng.uniform(-.3, .3)
    for az, L, W, fn in ((math.pi * 1.5, .030, .040, fn_low), (math.pi * 1.5 - 1.1, .028, .032, fn_low),
                         (math.pi * 1.5 + 1.1, .028, .032, fn_low), (math.pi / 2 - .55, .030, .034, fn_up),
                         (math.pi / 2 + .55, .030, .034, fn_up)):
        petal(B, M, az + off, L, W, 8, 16, 10, .18, .001, rng.uniform(0, .002), cb, ct, nu=4, nv=3, colfn=fn)


def daisy_head(B, M, rng, petal_col="#FBFAF2", center="#F2B400", n=13, L=.022):
    pc, cc = lin(petal_col), lin(center)
    off = rng.uniform(0, 6.28)
    for i in range(n):
        petal(B, M, off + 2 * math.pi * i / n, L * rng.uniform(.9, 1.08), .0085, 14, 6, 6, .25, .006, 0,
              pc, pc, nu=3, nv=1, prof=STRAP)
    for i in range(7):
        petal(B, M, off + 2 * math.pi * i / 7, .008, .007, 50, -10, 0, .3, 0, .002, cc, cc, nu=2, nv=1)


def leaf(B, M, az, L, W, th0, th1, col, rng, fold=.55):
    c0 = tuple(x * .7 for x in col)
    petal(B, M, az, L, W, th0, th1, rng.uniform(0, 30), .1, 0.0, 0.0, c0, col, nu=4, nv=2, prof=POINT, mi=1, fold=fold)


GREENS = ["#2E5F22", "#3A7229", "#27501F", "#4A7E2C"]


def _green(rng):
    return lin(rng.choice(GREENS))


def _bush_leaves(B, rng, n, rad, z0, z1, L, W):
    for _ in range(n):
        a = rng.uniform(0, 6.28)
        r = rad * math.sqrt(rng.random())
        M = tilt_matrix((r * math.cos(a), r * math.sin(a), rng.uniform(z0, z1)), 0, 0)
        leaf(B, M, a + rng.uniform(-.8, .8), L * rng.uniform(.75, 1.2), W * rng.uniform(.8, 1.15),
             rng.uniform(5, 45), rng.uniform(-25, 15), _green(rng), rng)


def _stem(B, top, rng, r=.0035, base_r=.04):
    a = rng.uniform(0, 6.28)
    p0 = Vector((base_r * rng.random() * math.cos(a), base_r * rng.random() * math.sin(a), 0))
    p2 = Vector(top)
    p1 = p0.lerp(p2, .55) + Vector((0, 0, p2.z * .12))
    p1.x = p0.x * .5 + p2.x * .35
    p1.y = p0.y * .5 + p2.y * .35
    tube(B, [p0, p1, p2 - Vector((0, 0, .006))], r, lin("#3C6B24"))


def plant(kind, seed, mats):
    """kind = rose:red / tulip:yellow / pansy:violet / lavender / daisy / forget / foliage"""
    rng = random.Random(seed * 7919 + sum(map(ord, kind)))
    B = Builder()
    typ, _, col = kind.partition(":")
    if typ == "rose":
        heads = [(0, 0, .34)] + [(.11 * math.cos(a), .11 * math.sin(a), rng.uniform(.24, .33))
                                 for a in (rng.uniform(0, 1) + i * 6.283 / 6 for i in range(6))]
        for i, (x, y, z) in enumerate(heads):
            _stem(B, (x, y, z), rng, .0042)
            az = math.atan2(y, x) if i else rng.uniform(0, 6.28)
            rose_head(B, tilt_matrix((x, y, z), (8 if i == 0 else rng.uniform(16, 34)), az, rng.uniform(0, 6.28),
                                     rng.uniform(.9, 1.15)), col, rng)
        _bush_leaves(B, rng, 70, .15, .03, .27, .062, .036)
        _bush_leaves(B, rng, 45, .17, .0, .12, .065, .042)
    elif typ == "tulip":
        for i in range(8):
            a = i * 2.39996
            r = .025 + .15 * math.sqrt((i + .5) / 8)
            x, y, z = r * math.cos(a), r * math.sin(a), rng.uniform(.27, .40)
            _stem(B, (x, y, z), rng, .0045, .1)
            tulip_head(B, tilt_matrix((x, y, z), rng.uniform(2, 14), a, rng.uniform(0, 6.28), rng.uniform(.9, 1.1)),
                       col, rng)
        for i in range(20):
            a = rng.uniform(0, 6.28)
            r = .14 * rng.random()
            M = tilt_matrix((r * math.cos(a), r * math.sin(a), 0), 0, 0)
            leaf(B, M, a + rng.uniform(-.6, .6), rng.uniform(.16, .27), .05, rng.uniform(70, 85), rng.uniform(25, 60),
                 lin(rng.choice(["#3F7A3A", "#4D8A40", "#356B33"])), rng, fold=.8)
    elif typ == "pansy":
        _bush_leaves(B, rng, 55, .15, .0, .09, .05, .036)
        for i in range(24):
            a = i * 2.39996
            r = .16 * math.sqrt((i + .5) / 24)
            x, y, z = r * math.cos(a), r * math.sin(a), rng.uniform(.085, .14) - r * .2
            tube(B, [(x * .7, y * .7, .0), (x, y, z - .004)], .0018, lin("#3C6B24"))
            pansy_head(B, tilt_matrix((x, y, z), rng.uniform(10, 34), a, rng.uniform(-.5, .5),
                                      rng.uniform(.95, 1.2)), col, rng)
    elif typ == "daisy":
        _bush_leaves(B, rng, 45, .15, .0, .11, .048, .022)
        for i in range(24):
            a = i * 2.39996
            r = .17 * math.sqrt((i + .5) / 24)
            x, y, z = r * math.cos(a), r * math.sin(a), rng.uniform(.13, .21)
            tube(B, [(x * .5, y * .5, .0), (x, y, z - .003)], .0016, lin("#4A7A2A"))
            daisy_head(B, tilt_matrix((x, y, z), rng.uniform(6, 28), a, rng.uniform(0, 6.28), rng.uniform(.9, 1.2)), rng)
    elif typ == "forget":
        _bush_leaves(B, rng, 40, .15, .0, .12, .046, .02)
        for i in range(30):
            a = i * 2.39996
            r = .17 * math.sqrt((i + .5) / 30)
            x, y, z = r * math.cos(a), r * math.sin(a), rng.uniform(.12, .22)
            tube(B, [(x * .5, y * .5, .0), (x, y, z - .003)], .0012, lin("#4A7A2A"))
            for k in range(5):
                q = (x + rng.uniform(-.022, .022), y + rng.uniform(-.022, .022), z + rng.uniform(-.008, .008))
                M = tilt_matrix(q, rng.uniform(0, 30), a)
                o = rng.uniform(0, 6.28)
                pc = lin(rng.choice(["#4F7FE8", "#6FA0F5", "#8AB6FF"]))
                for j in range(5):
                    petal(B, M, o + j * 6.283 / 5, .009, .009, 10, 16, 0, .1, .0015, 0, lin("#FFE060"), pc, nu=2, nv=1)
    elif typ == "lavender":
        for i in range(70):
            a = rng.uniform(0, 6.28)
            lean = rng.uniform(0, .17)
            h = rng.uniform(.30, .47)
            top = Vector((lean * math.cos(a), lean * math.sin(a), h))
            base = Vector((.03 * math.cos(a), .03 * math.sin(a), 0))
            tube(B, [base, base.lerp(top, .5) + Vector((0, 0, .02)), top], .0017, lin("#6E8A5A"))
            d = (top - base).normalized()
            pc = lin(rng.choice(["#6A4FC0", "#7E62D4", "#5A3FA8", "#9B86E0"]))
            for k in range(11):
                q = top - d * (k * .0085)
                az = k * 2.4
                M = tilt_matrix(q, lean * 100, a)
                for j in (0, math.pi):
                    petal(B, M, az + j, .012, .008, 45, 10, 0, .5, .001, 0, tuple(c * .6 for c in pc), pc, nu=2, nv=1)
        for i in range(90):
            a = rng.uniform(0, 6.28)
            r = .12 * math.sqrt(rng.random())
            M = tilt_matrix((r * math.cos(a), r * math.sin(a), rng.uniform(0, .09)), 0, 0)
            leaf(B, M, a, rng.uniform(.06, .11), .009, rng.uniform(40, 80), rng.uniform(10, 50),
                 lin(rng.choice(["#6F8C66", "#829C74", "#5E7A55"])), rng)
    elif typ == "foliage":
        _bush_leaves(B, rng, 120, .2, .0, .11, .06, .038)
    elif typ == "tuft":
        greens = ["#6FA836", "#84BC42", "#9ACB50"] if col == "light" else ["#2F6420", "#427A2A", "#56902F", "#38702A"]
        for i in range(16):
            a = rng.uniform(0, 6.28)
            r = .045 * math.sqrt(rng.random())
            Mx = tilt_matrix((r * math.cos(a), r * math.sin(a), rng.uniform(-.012, .03) - r * .2), 0, 0)
            leaf(B, Mx, a + rng.uniform(-.9, .9), rng.uniform(.028, .046), rng.uniform(.018, .027), rng.uniform(5, 80),
                 rng.uniform(-15, 45), lin(rng.choice(greens)), rng)
    elif typ == "boxlight":
        for _ in range(150):
            a = rng.uniform(0, 6.28)
            r = .12 * math.sqrt(rng.random())
            Mx = tilt_matrix((r * math.cos(a), r * math.sin(a), rng.uniform(0, .11)), 0, 0)
            leaf(B, Mx, a + rng.uniform(-.9, .9), rng.uniform(.035, .055), rng.uniform(.022, .032), rng.uniform(10, 75),
                 rng.uniform(-20, 40), lin(rng.choice(["#4F8A28", "#66A034", "#3F7522", "#7BB040"])), rng)
    else:
        raise ValueError(kind)
    return B.mesh("SITE_A_花_%s_%d" % (kind.replace(":", "_"), seed), mats)


def materials():
    """两个顶点色材质（花瓣带透光）。"""
    out = []
    for nm, rough, tr in (("SITE_A_花瓣色", .55, .28), ("SITE_A_叶茎色", .48, .18)):
        m = bpy.data.materials.get(nm)
        if m is None:
            m = bpy.data.materials.new(nm)
            m.use_nodes = True
            nt = m.node_tree
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name = "Col"
            pb = nt.nodes.new("ShaderNodeBsdfPrincipled")
            pb.inputs["Roughness"].default_value = rough
            pb.inputs["Specular IOR Level"].default_value = 0.25
            nt.links.new(at.outputs["Color"], pb.inputs["Base Color"])
            tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
            nt.links.new(at.outputs["Color"], tl.inputs["Color"])
            mx = nt.nodes.new("ShaderNodeMixShader")
            mx.inputs[0].default_value = tr
            nt.links.new(pb.outputs[0], mx.inputs[1])
            nt.links.new(tl.outputs[0], mx.inputs[2])
            out_n = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(mx.outputs[0], out_n.inputs["Surface"])
            m.use_backface_culling = False
        out.append(m)
    return out


def vine(seed, col, mats):
    """墙面爬藤（宽约 1.5、高约 1.6，贴着 XZ 面长，正面朝 -Y）。"""
    rng = random.Random(77 + seed)
    B = Builder()
    g = lin("#4A3B22")
    for _ in range(9):
        x0 = rng.uniform(-.25, .25)
        pts = [Vector((x0 * .3, 0, 0))]
        x, z = x0 * .3, 0.0
        for k in range(9):
            x = max(-.68, min(.68, x + rng.uniform(-.11, .11) + x0 * .12))
            z = min(z + rng.uniform(.11, .2), 1.48)
            pts.append(Vector((x, rng.uniform(-.03, .03), z)))
        tube(B, pts, .006, g)
        for p in pts[1:]:
            for _ in range(20):
                q = (p.x + rng.gauss(0, .075), rng.uniform(-.09, .03), max(.03, p.z + rng.gauss(0, .07)))
                leaf(B, tilt_matrix(q, rng.uniform(55, 100), -math.pi / 2, rng.uniform(0, 6.28)), rng.uniform(0, 6.28),
                     .062, .042, rng.uniform(-10, 30), rng.uniform(-30, 10), _green(rng), rng)
            if rng.random() < (.85 if p.z > .5 else .35):
                for _ in range(rng.randint(1, 3)):
                    q = (p.x + rng.gauss(0, .07), rng.uniform(-.13, -.07), p.z + rng.gauss(0, .06))
                    rose_head(B, tilt_matrix(q, rng.uniform(70, 100), -math.pi / 2 + rng.uniform(-.6, .6),
                                             rng.uniform(0, 6.28), rng.uniform(.8, 1.15)), col, rng)
    return B.mesh("SITE_A_爬藤_%s_%d" % (col, seed), mats)


def cluster(seed, col, mats):
    """拱门上的一团藤花：半径约 0.2 的叶团 + 几朵朝外的玫瑰。"""
    rng = random.Random(31 + seed)
    B = Builder()
    for _ in range(80):
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        q = d * (.17 * rng.random() ** .4)
        leaf(B, tilt_matrix(q, rng.uniform(-60, 60), rng.uniform(0, 6.28)), rng.uniform(0, 6.28), .06, .04,
             rng.uniform(-10, 30), rng.uniform(-40, 10), _green(rng), rng)
    for i in range(7):
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        az = math.atan2(d.y, d.x)
        rose_head(B, tilt_matrix(d * .2, math.degrees(math.acos(max(-1, min(1, d.z)))), az, rng.uniform(0, 6.28),
                                 rng.uniform(.8, 1.1)), col, rng)
    return B.mesh("SITE_A_藤团_%s_%d" % (col, seed), mats)

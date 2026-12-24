# -*- coding: utf-8 -*-
"""停着的车：从高精版重新减面。
看不见的面去掉 → 焊缝 → 按料分开减 → 法线从高精传回；车轮、方向盘用能开车那套 36 段的，车里换成干净的大形。
build(hi_me, total, drive, name) → 网格（和高精版同一套坐标：车头 +X、原点在车身正中地面）。"""
import heapq
import math
import re

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

WHEEL = re.compile(r"tire|tier|rim", re.I)
GLASS = ("UCB_GLASS", "w451_glass")          # w451_glass_secondary 是不透明的黑边
INNER = ("INTERIOR",)
UNDER = ("UCB_BOTTOM",)


def _is_glass(n):
    return n.startswith(GLASS) and "secondary" not in n


def _read(me):
    me.calc_loop_triangles()
    nv, nt = len(me.vertices), len(me.loop_triangles)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    T = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    L = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", L)
    M = np.empty(nt, np.int32)
    me.loop_triangles.foreach_get("material_index", M)
    cn = np.array([c.vector[:] for c in me.corner_normals], np.float32)
    uvl = me.uv_layers.active
    uv = np.zeros((len(me.loops), 2), np.float32)
    if uvl:
        uvl.data.foreach_get("uv", uv.ravel())
    return co.reshape(-1, 3), T.reshape(-1, 3), L.reshape(-1, 3), M, cn, uv


def _views(lo, hi):
    """孩子绕车走能站的地方：贴身一圈、三米一圈、三种眼高，再加从高处往下的几个。"""
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    ax, ay = (hi[0] - lo[0]) / 2, (hi[1] - lo[1]) / 2
    out = []
    for gap, n in ((0.7, 16), (3.0, 16)):
        for z in (0.35, 1.05, 1.75):
            for k in range(n):
                a = 2 * math.pi * (k + 0.5 * (gap > 1)) / n
                out.append(Vector((cx + (ax + gap) * math.cos(a), cy + (ay + gap) * math.sin(a), z)))
    for k in range(6):
        a = math.pi * k / 3
        out.append(Vector((cx + 2.0 * math.cos(a), cy + 1.6 * math.sin(a), 3.0)))
    return out


def _visible(V, T, sel, block, views):
    """sel 里哪些三角能从某个机位直接看到（玻璃不挡、地面挡）。"""
    pts = [Vector(p) for p in V]
    faces = [list(map(int, T[i])) for i in block]
    n0 = len(pts)
    pts += [Vector((-9, -9, 0)), Vector((9, -9, 0)), Vector((9, 9, 0)), Vector((-9, 9, 0))]
    faces.append([n0, n0 + 1, n0 + 2, n0 + 3])
    bvh = BVHTree.FromPolygons(pts, faces)
    seen = []
    for i in sel:
        a, b, c = (pts[int(k)] for k in T[i])
        nr = (b - a).cross(c - a)
        if nr.length < 1e-12:
            continue
        nr.normalize()
        cen = (a + b + c) / 3
        samples = [cen, cen.lerp(a, 0.8), cen.lerp(b, 0.8), cen.lerp(c, 0.8)]
        order = sorted(views, key=lambda v: -abs(nr.dot((v - cen).normalized())))
        hit = False
        for v in order:
            side = 0.002 if nr.dot(v - cen) > 0 else -0.002
            for s in samples:
                o = s + nr * side
                d = v - o
                dist = d.length
                if bvh.ray_cast(o, d / dist, dist)[0] is None:
                    hit = True
                    break
            if hit:
                break
        if hit:
            seen.append(i)
    return seen


def _part(V, T, L, uv, idx, weld, small):
    """一组三角 → 焊好缝：点表、三角、每角展开坐标；碎渣丢掉。"""
    vmap, P, F, C, seen = {}, [], [], [], set()
    for i in idx:
        vs = []
        for k in range(3):
            p = V[T[i][k]]
            key = (int(round(p[0] / weld)), int(round(p[1] / weld)), int(round(p[2] / weld)))
            if key not in vmap:
                vmap[key] = len(P)
                P.append((float(p[0]), float(p[1]), float(p[2])))
            vs.append(vmap[key])
        if len(set(vs)) < 3 or frozenset(vs) in seen:
            continue
        seen.add(frozenset(vs))
        F.append(vs)
        C.append([(float(uv[L[i][k]][0]), float(uv[L[i][k]][1])) for k in range(3)])
    if small:
        root = list(range(len(P)))

        def find(a):
            while root[a] != a:
                root[a] = root[root[a]]
                a = root[a]
            return a
        for a, b, c in F:
            root[find(b)] = find(a)
            root[find(c)] = find(a)
        comp = {}
        for v in range(len(P)):
            comp.setdefault(find(v), []).append(P[v])
        big = {r for r, q in comp.items() if max(max(x[k] for x in q) - min(x[k] for x in q) for k in range(3)) >= small}
        keep = [n for n, f in enumerate(F) if find(f[0]) in big]
        F, C = [F[n] for n in keep], [C[n] for n in keep]
    return P, F, C


def _area(P, F):
    tot = 0.0
    for a, b, c in F:
        tot += (Vector(P[b]) - Vector(P[a])).cross(Vector(P[c]) - Vector(P[a])).length / 2
    return tot


def _simplify(P, F, C, target):
    """点只往现成的点上并（不造新点，不会翘出去）；开口边加罚（窗框、轮拱、杠边不走样）；翻面、成针的不做。"""
    if len(F) <= target:
        return F, C
    P = [Vector(p) for p in P]
    F, C = [list(f) for f in F], [list(c) for c in C]
    vf = [set() for _ in P]
    edges = {}
    for n, f in enumerate(F):
        for k in range(3):
            vf[f[k]].add(n)
            edges.setdefault(frozenset((f[k], f[(k + 1) % 3])), []).append(n)
    Q = [np.zeros((4, 4)) for _ in P]

    def plane(nr, pt, w):
        q = np.array((nr.x, nr.y, nr.z, -nr.dot(pt)))
        return np.outer(q, q) * w
    for f in F:
        a, b, c = (P[i] for i in f)
        nr = (b - a).cross(c - a)
        ar = nr.length / 2
        if ar < 1e-12:
            continue
        m = plane(nr.normalized(), a, ar)
        for i in f:
            Q[i] += m
    bnd = set()
    for e, fs in edges.items():
        if len(fs) == 2:
            continue
        a, b = tuple(e)
        bnd.update(e)
        f = F[fs[0]]
        fn = (P[f[1]] - P[f[0]]).cross(P[f[2]] - P[f[0]])
        nr = (P[b] - P[a]).cross(fn)
        if nr.length < 1e-12:
            continue
        m = plane(nr.normalized(), P[a], 4.0 * (P[b] - P[a]).length_squared)
        Q[a] += m
        Q[b] += m
    ver = [0] * len(P)
    heap = []

    def push(u, v):
        h = np.array((*P[v], 1.0))
        heapq.heappush(heap, (float(h @ (Q[u] + Q[v]) @ h) + 1e-9 * (P[u] - P[v]).length_squared, u, v, ver[u], ver[v]))
    for e in edges:
        a, b = tuple(e)
        push(a, b)
        push(b, a)

    def quality(a, b, c):
        s = (b - a).length_squared + (c - b).length_squared + (a - c).length_squared
        return 3.4641 * (b - a).cross(c - a).length / s if s > 0 else 0.0
    alive = [True] * len(F)
    count = len(F)
    while heap and count > target:
        _c, u, v, au, av = heapq.heappop(heap)
        if au != ver[u] or av != ver[v]:
            continue
        shared = vf[u] & vf[v]
        if not shared or (u in bnd and len(shared) != 1):
            continue
        nu = {i for n in vf[u] for i in F[n]} - {u, v}
        nv = {i for n in vf[v] for i in F[n]} - {u, v}
        if nu & nv != {i for n in shared for i in F[n]} - {u, v}:
            continue
        ok = True
        for n in vf[u] - shared:
            old = [P[i] for i in F[n]]
            new = [P[v] if i == u else P[i] for i in F[n]]
            n0 = (old[1] - old[0]).cross(old[2] - old[0])
            n1 = (new[1] - new[0]).cross(new[2] - new[0])
            if n1.length < 1e-10 or (n0.length > 1e-10 and n0.normalized().dot(n1.normalized()) < 0.35):
                ok = False
                break
            if quality(*new) < min(0.08, quality(*old)):
                ok = False
                break
        if not ok:
            continue
        uvmap = [(C[n][F[n].index(u)], C[n][F[n].index(v)]) for n in shared]
        for n in list(vf[u] - shared):
            k = F[n].index(u)
            was = C[n][k]
            C[n][k] = min(uvmap, key=lambda m: (m[0][0] - was[0]) ** 2 + (m[0][1] - was[1]) ** 2)[1]
            F[n][k] = v
            vf[v].add(n)
        for n in shared:
            alive[n] = False
            count -= 1
            for i in F[n]:
                vf[i].discard(n)
        vf[u] = set()
        ver[u] += 1
        ver[v] += 1
        Q[v] = Q[v] + Q[u]
        for i in {i for n in vf[v] for i in F[n]} - {v}:
            push(v, i)
            push(i, v)
    return [F[n] for n in range(len(F)) if alive[n]], [C[n] for n in range(len(F)) if alive[n]]


class _Out:
    def __init__(self):
        self.v, self.f, self.fm, self.uv, self.n, self.mats = [], [], [], [], [], []

    def slot(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def face(self, pts, m, uvs=None, nors=None):
        n0 = len(self.v)
        self.v.extend(Vector(p) for p in pts)
        self.f.append(list(range(n0, n0 + len(pts))))
        self.fm.append(self.slot(m))
        if nors is None:
            nr = (self.v[n0 + 1] - self.v[n0]).cross(self.v[n0 + 2] - self.v[n0]).normalized()
            nors = [nr] * len(pts)
        self.n.extend(nors)
        self.uv.extend(uvs or [(0.0, 0.0)] * len(pts))

    def box(self, c, size, m, tilt=0.0, taper=1.0):
        R = Matrix.Rotation(tilt, 3, "Y")
        c = Vector(c)
        hx, hy, hz = (s / 2 for s in size)
        p = [c + R @ Vector((sx * hx * (taper if sz > 0 else 1), sy * hy * (taper if sz > 0 else 1), sz * hz))
             for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
        for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            self.face([p[i] for i in q], m)

    def add_mesh(self, me, M4):
        """现成网格（圆轮、方向盘）按变换拼进来，带它自己的平滑法线。"""
        rot = M4.to_3x3()
        cn = [c.vector.copy() for c in me.corner_normals]
        for p in me.polygons:
            self.face([M4 @ me.vertices[i].co for i in p.vertices], me.materials[p.material_index],
                      nors=[(rot @ cn[li]).normalized() for li in p.loop_indices])

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        lay = me.uv_layers.new(name="UVMap")
        li = 0
        for p, i in zip(me.polygons, self.fm):
            p.material_index = i
            p.use_smooth = True
            for k in p.loop_indices:
                lay.data[k].uv = self.uv[li]
                li += 1
        me.update()
        me.normals_split_custom_set([tuple(n) for n in self.n])
        return me


KIND_CN = {"car_white": "电车", "car_sedan": "轿车", "car_wagon": "旅行车"}


def rename(me, mesh_name):
    """网格名、材质名里不带车厂的字（素材原来的料名是车型代号）。"""
    me.name = mesh_name
    for m in me.materials:
        if m.name.startswith("w451_"):
            m.name = "SITE_B_白电车_" + m.name[5:]


def build(hi, total, drive, name, log=print):
    V, T, L, M, cn, uv = _read(hi)
    names = [m.name for m in hi.materials]
    mat = drive._paint
    black = mat("SITE_B_车轮胎", (30, 30, 32), 0.85)
    dark = mat("SITE_B_车轮深", (70, 72, 76), 0.4, 0.7)
    trim = mat("SITE_B_老爷车黑件", (22, 22, 24), 0.35, 0.3)
    seat = mat("SITE_B_老爷车皮座", (168, 112, 68), 0.55)
    tris = {i: np.nonzero(M == i)[0] for i in range(len(names))}
    cen = V[T].mean(axis=1)
    # 轮子：从轮胎、轮圈那几组量出四个轮心、半径、宽
    wv = np.unique(T[np.concatenate([tris[i] for i, n in enumerate(names) if WHEEL.search(n)])])
    wheels = []
    mx = float((V[wv, 0].max() + V[wv, 0].min()) / 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = V[wv][((V[wv, 0] - mx) * sx > 0) & (V[wv, 1] * sy > 0)]
            lo_, hi_ = q.min(0), q.max(0)
            R = float(hi_[2] - lo_[2]) / 2
            w = min(0.27, max(0.17, float(hi_[1] - lo_[1])))
            cy = float(hi_[1]) - w / 2 if sy > 0 else float(lo_[1]) + w / 2
            wheels.append((float(lo_[0] + hi_[0]) / 2, cy, float(lo_[2]) + R, R, w, sy))
    inwheel = np.zeros(len(T), bool)
    for x, y, z, R, w, sy in wheels:
        inwheel |= (np.hypot(cen[:, 0] - x, cen[:, 2] - z) < R * 1.02) & (np.abs(cen[:, 1] - y) < w / 2 + 0.07)
    plate = [i for i, n in enumerate(names) if "车牌" in n]
    gi = np.concatenate([tris[i] for i, n in enumerate(names) if _is_glass(n)])
    g = V[np.unique(T[gi])]
    x0, x1, sill = float(g[:, 0].min()), float(g[:, 0].max()), float(np.percentile(g[:, 2], 8))
    half = min(float(np.abs(g[:, 1]).max()), 0.72)
    top = float(g[:, 2].max())
    # 内饰那组料里也有车外的格栅、大灯：只丢车厢里面的
    cabin = (cen[:, 0] > x0 - 0.25) & (cen[:, 0] < x1 + 0.1) & (np.abs(cen[:, 1]) < half + 0.06) & (cen[:, 2] < top + 0.05)
    inner = np.zeros(len(T), bool)
    for i, n in enumerate(names):
        if any(k in n for k in INNER):
            inner |= (M == i) & cabin
    skip = {i for i, n in enumerate(names) if WHEEL.search(n) or i in plate}
    body = [i for i in np.nonzero(~inwheel & ~inner)[0] if M[i] not in skip]
    # 旅行车车头车尾保险杠下面挂着底盘细架子，不要（别的车没有，按高度切反而切出锯齿）
    wagon = any(n.startswith("wp_tire") for n in names)
    end = max(abs(w_[0] - mx) for w_ in wheels) + wheels[0][3] * 0.9
    body = [i for i in body if not (wagon and (names[M[i]].startswith(UNDER) or any(k in names[M[i]] for k in INNER))
                                    and cen[i, 2] < 0.40 and abs(cen[i, 0] - mx) > end)]
    block = [i for i in body if not _is_glass(names[M[i]])]
    # 两辆轿车引擎盖上的小立标不要（白电车、旅行车那个位置没有东西）
    body = [i for i in body if not (names[M[i]].startswith("UCB_BOTTOM") and cen[i, 0] > 1.9 and abs(cen[i, 1]) < 0.04
                                    and cen[i, 2] > 0.74)]
    lo, hiv = V.min(0), V.max(0)
    seen = _visible(V, T, body, block, _views(lo, hiv))
    log("  %s：高精 %d 三角，车身类 %d，看得见 %d" % (name, len(T), len(body), len(seen)))
    groups = {}
    for i in seen:
        groups.setdefault(int(M[i]), []).append(i)
    parts = {}
    for s, idx in groups.items():
        n = names[s]
        small = 0.0 if ("lights" in n) else 0.05
        parts[s] = _part(V, T, L, uv, idx, 0.0015, small)
    # 面数分配：车轮、方向盘、车里先扣掉，剩下按「面积×看重」分给各料
    seg_tube = 24 if total < 5000 else 36
    imp = {}
    for s, me in parts.items():
        n = names[s]
        k = 1.5 if n.startswith(UNDER) else 2.2 if "lights" in n else 0.6 if _is_glass(n) else 1.8 if "车漆" in n else 1.0
        imp[s] = k * math.sqrt(_area(me[0], me[1]) + 1e-6)
    have = {s: len(me[1]) for s, me in parts.items()}

    def share(tot_all):
        fixed = 4 * 432 + (24 if tot_all < 5000 else 36) * 8 + 260
        give, left, pool = {}, max(1500, tot_all - fixed), dict(imp)
        while pool:
            tot = sum(pool.values())
            full = [s for s in pool if have[s] <= left * pool[s] / tot]
            if not full:
                for s in pool:
                    give[s] = max(24, int(left * pool[s] / tot))
                break
            for s in full:
                give[s] = have[s]
                left -= have[s]
                del pool[s]
        return give
    give = share(total)
    if total < 6500:
        # 手机档的黑件组（保险杠、后视镜）按电脑档的面数减：按手机的数减，后视镜没了、轿车前杠短 7 厘米
        give.update({s: v for s, v in share(6500).items() if names[s].startswith("UCB_BOTTOM")})
    out = _Out()
    for s, me in parts.items():
        P, F, C = me[0], *_simplify(me[0], me[1], me[2], give[s])
        full_idx = tris[s]
        vco = [Vector(p) for p in V]
        polys = [list(map(int, T[i])) for i in full_idx]
        bvh = BVHTree.FromPolygons(vco, polys)
        for f, uvs in zip(F, C):
            pts = [Vector(P[i]) for i in f]
            c = (pts[0] + pts[1] + pts[2]) / 3
            flat = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
            nors = []
            for q in pts:
                loc, _n, k, _d = bvh.find_nearest(q.lerp(c, 0.12))
                nr = flat
                if k is not None:
                    wts = poly_3d_calc([vco[j] for j in polys[k]], loc)
                    acc = Vector((0, 0, 0))
                    for j, wt in enumerate(wts):
                        acc += Vector(cn[L[full_idx[k]][j]]) * wt
                    acc.normalize()
                    if acc.dot(flat) > 0.5:
                        nr = acc
                    elif acc.dot(flat) < -0.5:
                        nr = -acc
                nors.append(nr)
            out.face(pts, hi.materials[s], uvs, nors)
        log("    %-28s %5d → %d" % (names[s], have[s], len(F)))
    for s in plate:
        for i in tris[s]:
            out.face([V[k] for k in T[i]], hi.materials[s], [tuple(float(a) for a in uv[L[i][k]]) for k in range(3)])
    # 圆轮（能开车同一套，轴沿 X，转到沿车宽）+ 轮拱里的黑衬
    spin = Matrix.Rotation(math.pi / 2, 4, "Z")
    for x, y, z, R, w, sy in wheels:
        wm = drive._wheel36("_park_wheel", R, w)
        out.add_mesh(wm, Matrix.Translation((x, y, z)) @ spin)
        bpy.data.meshes.remove(wm)
        r2, ya, yb = R * 1.13, y - sy * (w / 2 + 0.05), y + sy * (w / 2 - 0.05)
        arc = [(x + r2 * math.cos(a), z + r2 * math.sin(a)) for a in (math.pi * k / 10 for k in range(11))]
        for k in range(10):
            (x0, z0), (x1, z1) = arc[k], arc[k + 1]
            out.face([(x0, ya, z0), (x1, ya, z1), (x1, yb, z1), (x0, yb, z0)], black)
            out.face([(x, ya, z), (x0, ya, z0), (x1, ya, z1)], black)
    # 车里：地板、仪表台、座椅、方向盘，尺寸照车窗量
    floor = max(0.3, sill - 0.55)
    long_cab = (x1 - x0) > 2.0
    rx = [w_[0] for w_ in wheels]
    ax, bx = min(rx) + wheels[0][3] * 1.15, max(rx) - wheels[0][3] * 1.15
    out.box(((ax + bx) / 2, 0, floor - 0.03), (bx - ax, 2 * half + 0.1, 0.06), dark)
    out.box((x1 - 0.42, 0, sill - 0.13), (0.34, 2 * half - 0.06, 0.2), trim, taper=0.9)
    front = x1 - (1.15 if long_cab else 1.05)
    back_h = min(0.56, top - sill + 0.16)
    for y in (-half * 0.52, half * 0.52):
        out.box((front, y, floor + 0.17), (0.46, 0.46, 0.16), seat, taper=0.9)
        out.box((front - 0.24, y, floor + 0.17 + back_h / 2), (0.13, 0.44, back_h), seat, tilt=-0.2, taper=0.85)
        out.box((front - 0.33, y, floor + 0.2 + back_h + 0.06), (0.09, 0.22, 0.15), seat, tilt=-0.2, taper=0.8)
    if long_cab:
        r = max(front - 0.85, x0 + 0.85)
        low = min(back_h, max(0.3, sill - floor - 0.08))
        out.box((r, 0, floor + 0.17), (0.46, 2 * half - 0.16, 0.16), seat, taper=0.93)
        out.box((r - 0.23, 0, floor + 0.17 + low / 2), (0.12, 2 * half - 0.18, low), seat, tilt=-0.15, taper=0.9)
    # 方向盘：圆环 + 一根横辐，朝后上方斜
    Rw, rt, n, k = 0.18, 0.018, seg_tube, 4
    Mw = Matrix.Translation((x1 - 0.68 if long_cab else x1 - 0.6, half * 0.52, sill - 0.02)) @ Matrix.Rotation(math.radians(-70), 4, "Y")
    ring = [[Mw @ Vector(((Rw + rt * math.cos(2 * math.pi * j / k)) * math.cos(2 * math.pi * i / n),
                          (Rw + rt * math.cos(2 * math.pi * j / k)) * math.sin(2 * math.pi * i / n),
                          rt * math.sin(2 * math.pi * j / k))) for j in range(k)] for i in range(n)]
    for i in range(n):
        for j in range(k):
            out.face([ring[i][j], ring[(i + 1) % n][j], ring[(i + 1) % n][(j + 1) % k], ring[i][(j + 1) % k]], trim)
    for a, b in ((Vector((-Rw, -0.02, 0)), Vector((Rw, 0.02, 0))), (Vector((-0.02, -Rw, 0)), Vector((0.02, 0, 0)))):
        out.face([Mw @ Vector((a.x, a.y, 0.006)), Mw @ Vector((b.x, a.y, 0.006)), Mw @ Vector((b.x, b.y, 0.006)),
                  Mw @ Vector((a.x, b.y, 0.006))], trim)
    # 大灯灯芯缩得太深（看着像两个洞）：在洞口补灯框和两个圆灯
    li = [tris[i] for i, n in enumerate(names) if "lights" in n]
    if li:
        lv = V[np.unique(T[np.concatenate(li)])]
        front_x = float(V[:, 0].max())
        for sy in (-1, 1):
            q = lv[(lv[:, 0] > mx + (front_x - mx) * 0.6) & (lv[:, 1] * sy > 0.2)]
            if not len(q) or front_x - float(q[:, 0].max()) < 0.2:
                continue
            ya, yb = float(q[:, 1].min()) - 0.04, float(q[:, 1].max()) + 0.04
            za, zb = float(q[:, 2].min()) - 0.05, float(q[:, 2].max()) + 0.03
            near = V[(V[:, 1] > ya) & (V[:, 1] < yb) & (V[:, 2] > za) & (V[:, 2] < zb)]
            x = float(near[:, 0].max()) - 0.1
            frame = mat("SITE_B_老爷车亮银", (205, 208, 212), 0.2, 1.0)
            lamp = mat("SITE_B_老爷车灯罩", (235, 238, 240), 0.21, 1.0)
            out.face([(x, ya, za), (x, yb, za), (x, yb, zb), (x, ya, zb)], frame)
            r = min((zb - za) * 0.42, (yb - ya) * 0.23)
            for yc in (ya + (yb - ya) * 0.27, ya + (yb - ya) * 0.73):
                zc = (za + zb) / 2
                ring = [(x + 0.015, yc + r * math.cos(2 * math.pi * k / 20), zc + r * math.sin(2 * math.pi * k / 20)) for k in range(20)]
                for k in range(20):
                    out.face([(x + 0.035, yc, zc), ring[k], ring[(k + 1) % 20]], lamp)
    me = out.mesh(name)
    log("  %s：成件 %d 三角" % (name, sum(len(p.vertices) - 2 for p in me.polygons)))
    return me

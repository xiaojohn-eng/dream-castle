"""手机档的弯件、立柱、走道边：不走自动减面，按段数重做。
管件（扶手、金圈、金线）照原轴线重扫完整截面；立柱重做成方柱；放样件和拉伸件只抽掉多余分段。
一整圈至少 36 段（弦对圆心角 ≤10°），弦和原弧的最大距离 ≤3 厘米。"""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

TOL = 0.030                     # 弦和原弧的最大距离（米）
STEP = 10.0                     # 一段弦最多跨过的圆心角（度）：一圈至少 36 段

# 检查时发现会坏的件加上同样会坏的几件；键是去掉 .001 的件名
TUBE4 = ("ATR_圆厅顶金圈", "ATR_回廊顶金圈", "ATR_圆洞口金线", "ATR_圆洞口金线_一层",
         "ATR_楼梯内扶手", "ATR_楼梯外扶手_一二层", "ATR_楼梯外扶手_二层以上", "ATR_回廊栏板_扶手",
         "ATR_玻璃亭洞口栏杆_扶手", "ATR_玻璃亭洞口栏杆_底杆")
POST4 = ("ATR_楼梯护栏金色立柱", "ATR_玻璃亭洞口栏杆_立柱", "ATR_楼梯内扶手立柱")
SLIM = ("ATR_楼梯外钢梁", "ATR_楼梯内钢梁", "ATR_回廊栏板_卡槽", "ATR_圆厅地面_外黑环", "ATR_回廊地面_黑边",
        "ATR_玻璃亭地面_黑边", "ATR_圆洞口饰面_一层", "ATR_圆洞口饰面_二层到屋顶", "ATR_回廊吊顶", "ATR_圆厅吊顶",
        "ATR_回廊地面", "ATR_圆厅地面_白场", "ATR_圆厅地面_内黑环", "ATR_玻璃亭地面", "ATR_圆厅地面_铜嵌线",
        "ATR_圆厅地花_铜边", "ATR_穹顶纬环", "ATR_圆厅柱头_金环", "ATR_踏步内沿挡边")
KEEP = ("ATR_圆厅地面_放射白", "ATR_圆厅地面_放射黑", "ATR_排风窗竖框")
RING = {"ATR_花柱金箍": 36, "ATR_花柱玻璃筒": 36, "ATR_排风窗座圈": 20, "ATR_排风窗顶圈": 20}
PROF = {}                       # 网格名 -> (旋转体轮廓, 手机档段数)；建模时记下
CYLS = {}                       # 网格名 -> 圆柱规格（夹扣、蜡盘）；建模时记下
ARCH_SEG = 36                   # v6b：半圆拱的段数（两档一样）
ASIS = set()                    # v6b：拱券类网格名，手机档不删不减，照电脑档放
LEAF = {}                       # v6c：网格名 -> 手机档弯叶的生成函数（柱头金叶）
TREAD = "ATR_踏步玻璃"
STRIP = "ATR_踏步压花层"
COLUMN = "ATR_圆厅大理石柱"
DOME = "ATR_穹顶玻璃"


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def _segdist(p, a, b):
    ab = b - a
    L2 = ab.length_squared
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / L2))
    return (p - a - ab * t).length


def _plan(points, c):
    """各站绕中心 c 的方位角（度，连续展开）。"""
    out, last = [], None
    for p in points:
        t = math.degrees(math.atan2(p.y - c[1], p.x - c[0]))
        if last is not None:
            t = last + (t - last + 180.0) % 360.0 - 180.0
        out.append(t)
        last = t
    return out


def _reach(R, ids, c, tol=TOL, step=STEP):
    """ids：依次的点号；R[i]：这一站的所有点。贪心往前够，偏差和圆心角都不超才跨过去。返回留下的下标。"""
    n = len(R[ids[0]])
    ang = _plan([sum((Vector(p) for p in R[i]), Vector()) / n for i in ids], c)
    keep, a = [0], 0
    while a < len(ids) - 1:
        b = a + 1
        while b + 1 < len(ids):
            d = b + 1
            if abs(ang[d] - ang[a]) > step + 0.05:
                break
            if any(_segdist(R[ids[k]][j], R[ids[a]][j], R[ids[d]][j]) > tol
                   for k in range(a + 1, d) for j in range(n)):
                break
            b = d
        keep.append(b)
        a = b
    return keep


def _loft(me):
    nv, P = len(me.vertices), me.polygons
    if len(P) < 6 or len(P[0].vertices) != 4:
        return None
    f = sorted(P[0].vertices)
    n = f[2]
    if f[0] != 0 or f[1] != 1 or n < 3 or f[3] != n + 1 or nv % n:
        return None
    K = nv // n
    if K < 3:
        return None
    faces = {frozenset(p.vertices): p.index for p in P}
    if len(faces) != len(P):
        return None
    side = {}
    for i in range(K):
        for j in range(n):
            k = (i + 1) % K
            s = frozenset((i * n + j, i * n + (j + 1) % n, k * n + (j + 1) % n, k * n + j))
            if s in faces:
                side[(i, j)] = faces[s]
    closed = len(side) == K * n
    if not closed and not all((i, j) in side for i in range(K - 1) for j in range(n)):
        return None
    caps = []
    if not closed:
        caps = [c for c in (faces.get(frozenset(range(n))), faces.get(frozenset(range((K - 1) * n, K * n)))) if c is not None]
    if len(P) != len(side) + len(caps):
        return None
    return n, K, closed, side, caps


def _uvs(me):
    lay = me.uv_layers.active
    if lay is None:
        return None, None
    return lay.name, [tuple(d.uv) for d in lay.data]


def _face_uv(me, uv, fi):
    p = me.polygons[fi]
    return {me.loops[li].vertex_index: (uv[li] if uv else (0.0, 0.0)) for li in p.loop_indices}


def _build(me, faces, uvname):
    """faces：[(原网格点号列表, uv 列表, 抄哪个原面的材质/平滑)]。"""
    used = sorted({v for f, _, _ in faces for v in f})
    idx = {v: i for i, v in enumerate(used)}
    new = bpy.data.meshes.new(me.name + "_手机")
    new.from_pydata([tuple(me.vertices[v].co) for v in used], [], [[idx[v] for v in f] for f, _, _ in faces])
    for m in me.materials:
        new.materials.append(m)
    if uvname:
        lay = new.uv_layers.new(name=uvname)
        k = 0
        for _, uvl, _ in faces:
            for u in uvl:
                lay.data[k].uv = u
                k += 1
    for p, (_, _, src) in zip(new.polygons, faces):
        p.material_index = me.polygons[src].material_index
        p.use_smooth = me.polygons[src].use_smooth
    new.update()
    new.set_sharp_from_angle(angle=math.radians(46.0))
    return new


def slim_loft(me, info, c, step=STEP):
    n, K, closed, side, caps = info
    R = [[me.vertices[i * n + j].co.copy() for j in range(n)] for i in range(K)]
    ids = list(range(K)) + ([0] if closed else [])
    keep = [ids[k] for k in _reach(R, ids, c, TOL, step)]
    if len(keep) >= len(ids) or (closed and len(keep) < 9):
        return None
    uvname, uv = _uvs(me)
    faces = []
    for a, b in zip(keep[:-1], keep[1:]):
        last = (b - 1) % K
        for j in range(n):
            fa, fb = side[(a, j)], side[(last, j)]
            ua, ub = _face_uv(me, uv, fa), _face_uv(me, uv, fb)
            vs, us = [], []
            for v in me.polygons[fa].vertices:
                ring, col = divmod(v, n)
                if ring == a:
                    vs.append(v)
                    us.append(ua[v])
                else:
                    vs.append(b * n + col)
                    us.append(ub[b * n + col])
            faces.append((vs, us, fa))
    for c in caps:
        d = _face_uv(me, uv, c)
        vs = list(me.polygons[c].vertices)
        faces.append((vs, [d[v] for v in vs], c))
    return _build(me, faces, uvname)


def _extrude(me):
    nv = len(me.vertices)
    if nv % 2 or nv < 16:
        return None
    P, V = nv // 2, me.vertices
    z0, z1 = V[0].co.z, V[P].co.z
    if abs(z1 - z0) < 1e-5:
        return None
    for i in range(P):
        a, b = V[i].co, V[i + P].co
        if abs(a.x - b.x) > 1e-5 or abs(a.y - b.y) > 1e-5 or abs(a.z - z0) > 1e-5 or abs(b.z - z1) > 1e-5:
            return None
    nxt, side, top, bot = {}, {}, [], []
    for p in me.polygons:
        vs = list(p.vertices)
        lo = sum(v < P for v in vs)
        if lo == 0:
            top.append(p.index)
        elif lo == len(vs):
            bot.append(p.index)
        elif len(vs) == 4 and lo == 2:
            k = next((i for i in range(4) if vs[i] < P and vs[(i + 1) % 4] < P), None)
            if k is None:
                return None
            nxt[vs[k]] = vs[(k + 1) % 4]
            side[vs[k]] = p.index
        else:
            return None
    if len(nxt) != P or set(nxt.values()) != set(range(P)) or not top or not bot:
        return None
    loops, seen = [], set()
    for s in range(P):
        L, a = [], s
        while a not in seen:
            seen.add(a)
            L.append(a)
            a = nxt[a]
        if L:
            loops.append(L)
    return P, loops, side, top, bot


def _area2(pts):
    return sum(pts[i - 1].x * pts[i].y - pts[i].x * pts[i - 1].y for i in range(len(pts)))


def slim_extrude(me, info, c, step=STEP):
    P, loops, side, top, bot = info
    V = me.vertices
    new_loops, changed = [], False
    for L in loops:
        if len(L) < 16:
            new_loops.append(L)
            continue
        t = [(V[L[i]].co - V[L[i - 1]].co).angle(V[L[(i + 1) % len(L)]].co - V[L[i]].co, 0.0) for i in range(len(L))]
        k0 = max(range(len(L)), key=lambda i: round(t[i], 3))
        ids = L[k0:] + L[:k0] + [L[k0]]
        R = {i: [V[i].co.copy()] for i in L}
        keep = [ids[k] for k in _reach(R, ids, c, TOL, step)][:-1]
        if len(keep) < 8:
            keep = L
        changed = changed or len(keep) < len(L)
        new_loops.append(keep)
    if not changed:
        return None
    flat2 = lambda L: [Vector((V[i].co.x, V[i].co.y, 0.0)) for i in L]
    order = sorted(range(len(new_loops)), key=lambda k: -abs(_area2(flat2(new_loops[k]))))
    polys = []
    for rank, k in enumerate(order):
        L = new_loops[k]
        if (_area2(flat2(L)) > 0) != (rank == 0):
            L = L[::-1]
        polys.append(L)
    flat = [i for L in polys for i in L]
    tri = tessellate_polygon([flat2(L) for L in polys])
    uvname, uv = _uvs(me)
    faces = []
    for group, off in ((top, P), (bot, 0)):
        d = {}
        for fi in group:
            for v, u in _face_uv(me, uv, fi).items():
                d.setdefault(v, u)
        up = me.polygons[group[0]].normal.z > 0
        src = group[0]
        for a, b, c in tri:
            a, b, c = flat[a], flat[b], flat[c]
            cr = (V[b].co.x - V[a].co.x) * (V[c].co.y - V[a].co.y) - (V[b].co.y - V[a].co.y) * (V[c].co.x - V[a].co.x)
            if abs(cr) < 1e-10:
                continue
            if (cr > 0) != up:
                b, c = c, b
            vs = [a + off, b + off, c + off]
            faces.append((vs, [d.get(v, (0.0, 0.0)) for v in vs], src))
    prev = {}
    for L in loops:
        for i, a in enumerate(L):
            prev[a] = L[i - 1]
    for k, L in enumerate(loops):
        K = new_loops[k]
        for i, a in enumerate(K):
            c = K[(i + 1) % len(K)]
            fa, fc = side[a], side[prev[c]]
            ua, uc = _face_uv(me, uv, fa), _face_uv(me, uv, fc)
            vs, us = [], []
            for v in me.polygons[fa].vertices:
                if v == a or v == a + P:
                    vs.append(v)
                    us.append(ua[v])
                else:
                    w = c if v < P else c + P
                    vs.append(w)
                    us.append(uc[w])
            faces.append((vs, us, fa))
    return _build(me, faces, uvname)


def slim(me, c, step=STEP):
    """认得出结构又确实能少段就返回新网格，否则 None（原样用）。"""
    info = _loft(me)
    if info:
        return slim_loft(me, info, c, step)
    info = _extrude(me)
    if info:
        return slim_extrude(me, info, c, step)
    return None


def tube_mesh(kit, o, c, sides, step=STEP, keep=False, pick=None):
    """管件照原轴线重扫：每一段都是完整的方管/六角管。整圈的圆按角度均分，螺旋按站抽。"""
    me = o.data
    info = _loft(me)
    if not info:
        return None
    n, K, closed, _, _ = info
    C = [sum((me.vertices[i * n + j].co for j in range(n)), Vector()) / n for i in range(K)]
    r = sum((me.vertices[j].co - C[0]).length for j in range(n)) / n
    rad = [math.hypot(p.x - c[0], p.y - c[1]) for p in C]
    zz = [p.z for p in C]
    if max(rad) - min(rad) < 0.008 and max(zz) - min(zz) < 0.003:          # 水平圆弧：按角度均分
        ang = _plan(C, c)
        span = 360.0 * (1 if ang[-1] > ang[0] else -1) if closed else ang[-1] - ang[0]
        loop = closed or abs(span) >= 359.0
        N = max(2, int(math.ceil(abs(span) / step - 1e-3)))
        R = sum(rad) / K
        path = [Vector((c[0] + R * math.cos(math.radians(ang[0] + span * k / N)),
                        c[1] + R * math.sin(math.radians(ang[0] + span * k / N)), zz[0])) for k in range(N + 1)]
        if loop:
            path = path[:-1]
    else:                                                                  # 螺旋：按站抽
        loop = closed
        ids = list(range(K)) + ([0] if closed else [])
        S = {i: [C[i].copy()] for i in range(K)}
        path = [C[i].copy() for i in ids] if keep else [C[ids[k]].copy() for k in _reach(S, ids, c, TOL, STEP)]
        if loop:
            path = path[:-1]
    if pick:                                                              # 只取这几站（弯臂）
        path = [path[i] for i in pick if i < len(path)]
    if sides == 4:
        prof = [(1.1 * r * math.cos(math.pi / 4 + i * math.pi / 2), 1.1 * r * math.sin(math.pi / 4 + i * math.pi / 2))
                for i in range(4)]
    else:
        prof = [(r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    loc = o.location.copy()
    t = kit.sweep([tuple(p + loc) for p in path], prof, closed=loop, mat=None, name="管_手机",
                  smooth_deg=75.0 if sides > 4 else 40.0)
    new = t.data
    new.transform(Matrix.Translation(t.location - loc))
    bpy.data.objects.remove(t, do_unlink=True)
    new.materials.clear()
    for m in me.materials:
        new.materials.append(m)
    for p in new.polygons:
        p.material_index = 0
    new.name = me.name + "_手机"
    return new


def post_mesh(o, sides=4):
    """竖立柱一根一根认出来，重做成方柱（根数、位置、高度不变）。"""
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    seen, parts = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        seen.add(v)
        st, isle = [v], []
        while st:
            x = st.pop()
            isle.append(x.co.copy())
            for e in x.link_edges:
                y = e.other_vert(x)
                if y not in seen:
                    seen.add(y)
                    st.append(y)
        parts.append(isle)
    bm.free()
    out = bmesh.new()
    for isle in parts:
        xs, ys, zs = [p.x for p in isle], [p.y for p in isle], [p.z for p in isle]
        if len({round(z, 4) for z in zs}) != 2:
            out.free()
            return None
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        r = max(math.hypot(p.x - cx, p.y - cy) for p in isle)
        bmesh.ops.create_cone(out, cap_ends=True, cap_tris=False, segments=sides, radius1=1.1 * r, radius2=1.1 * r,
                              depth=max(zs) - min(zs),
                              matrix=Matrix.Translation((cx, cy, (min(zs) + max(zs)) / 2)) @ Matrix.Rotation(math.pi / sides, 4, "Z"))
    new = bpy.data.meshes.new(me.name + "_手机")
    out.to_mesh(new)
    out.free()
    for m in me.materials:
        new.materials.append(m)
    new.update()
    return new


def dome_mesh(me, c, rows=14):
    """穹顶玻璃（内外两层 rows 圈）：经向、纬向都抽站，转角和肋处不跨。"""
    nv = len(me.vertices)
    if nv % (2 * rows):
        return None
    na = nv // (2 * rows)
    V = me.vertices
    at = lambda L, i, j: V[L * rows * na + i * na + j % na].co
    cols = {j: [at(0, i, j).copy() for i in range(rows)] for j in range(na)}
    kc = [k % na for k in _reach(cols, list(range(na)) + [0], c, TOL, STEP)[:-1]]
    rr = {i: [at(0, i, j).copy() for j in kc] for i in range(rows)}
    kr, a = [0], 0
    while a < rows - 1:
        b = a + 1
        while b + 1 < rows and all(_segdist(rr[k][j], rr[a][j], rr[b + 1][j]) <= 0.045
                                   for k in range(a + 1, b + 1) for j in range(len(kc))):
            b += 1
        kr.append(b)
        a = b
    vid = lambda L, i, j: L * rows * na + i * na + j
    faces = []
    m = len(kc)
    for L in (0, 1):
        for x in range(len(kr) - 1):
            for y in range(m):
                i0, i1, j0, j1 = kr[x], kr[x + 1], kc[y], kc[(y + 1) % m]
                faces.append([vid(L, i0, j0), vid(L, i0, j1), vid(L, i1, j1), vid(L, i1, j0)])
    for i in (0, rows - 1):
        for y in range(m):
            j0, j1 = kc[y], kc[(y + 1) % m]
            faces.append([vid(0, i, j0), vid(0, i, j1), vid(1, i, j1), vid(1, i, j0)])
    used = sorted({v for f in faces for v in f})
    idx = {v: k for k, v in enumerate(used)}
    new = bpy.data.meshes.new(me.name + "_手机")
    new.from_pydata([tuple(V[v].co) for v in used], [], [[idx[v] for v in f] for f in faces])
    for mm in me.materials:
        new.materials.append(mm)
    for p in new.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(new)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(new)
    bm.free()
    new.update()
    new.set_sharp_from_angle(angle=math.radians(46.0))
    return new


def flat_card(me):
    """花团薄片：鼓起的 2×2 格压成一张（花卡允许省面）。"""
    if len(me.vertices) != 13 or len(me.polygons) != 5:
        return None
    lay = me.uv_layers.active
    uv = {me.loops[li].vertex_index: tuple(lay.data[li].uv) for li in range(len(me.loops))}
    faces = [[0, 2, 8, 6], list(me.polygons[4].vertices)]
    used = sorted({v for f in faces for v in f})
    idx = {v: k for k, v in enumerate(used)}
    new = bpy.data.meshes.new(me.name + "_省")
    new.from_pydata([tuple(me.vertices[v].co) for v in used], [], [[idx[v] for v in f] for f in faces])
    for m in me.materials:
        new.materials.append(m)
    nl = new.uv_layers.new(name=lay.name)
    k = 0
    for f in faces:
        for v in f:
            nl.data[k].uv = uv[v]
            k += 1
    new.update()
    return new


def base_name(n):
    return n.split(".")[0] if n.rsplit(".", 1)[-1].isdigit() and len(n.rsplit(".", 1)[-1]) == 3 else n


def kind_of(name):
    b = base_name(name)
    if b.startswith("ATR_花柱金箍"):
        b = "ATR_花柱金箍"
    if b.startswith(COLUMN) or b.startswith("构件_" + COLUMN):
        return "column", b
    for k, t in (("tube4", TUBE4), ("post", POST4), ("slim", SLIM), ("keep", KEEP)):
        if b in t:
            return k, b
    if b in RING:
        return "ring", b
    if b == TREAD:
        return "tread", b
    if b.startswith(STRIP):
        return "strip", STRIP
    if b == DOME:
        return "dome", b
    return None, b


def protect(kit, objs, center, log=None):
    """把点名的件按段数重做（或原样留住），返回件名集合：这些不许再自动减面。"""
    bpy.context.view_layer.update()
    done, held, count = {}, set(), {}
    for o in list(objs):
        if o.type != "MESH" or o.get("role") == "collider":
            continue
        kind, b = kind_of(o.name)
        if kind is None:
            continue
        held.add(o.name)
        o.modifiers.clear()                     # 倒角只有几毫米，手机上看不见
        me = o.data
        if me.name not in done:
            c = (center[0] - o.location.x, center[1] - o.location.y)
            new = None
            if kind == "tube4":
                new = tube_mesh(kit, o, c, 4)
            elif kind == "post":
                new = post_mesh(o)
            elif kind == "slim":
                new = slim(me, c)
            elif kind == "ring":
                new = ring_mesh(me, RING[b])
            elif kind == "tread":
                new = tread_mesh(me)
            elif kind == "strip":
                new = strip_mesh(me)
            elif kind == "dome":
                new = dome_mesh(me, c)
            elif kind == "column":
                h = max(v.co.z for v in me.vertices)
                new = column_mesh(kit, me, h, max(abs(v.co.x) for v in me.vertices) / 1.35, seg=12)
            count[kind] = count.get(kind, 0) + 1
            if new is None and kind not in ("keep", "slim") and log:
                log("手机版保形：%s 认不出结构，原样留着" % o.name)
            done[me.name] = new or me
            done[(new or me).name] = new or me
        o.data = done[me.name]
        if kind in ("post", "ring") and o.data is not me:
            kit.uv_world_box(o)                 # 新网格补贴图坐标（金色带图）
    if log:
        log("手机版保形：%d 件不走自动减面 %s" % (len(held), count))
    return held


def column_mesh(kit, old, height, radius, seg=12):
    """圆柱按段数重做（照 parts.column 的轮廓，周向 24→seg，轮廓点抽稀），柱础板、顶板照旧不倒角。"""
    r = radius
    prof = [(0, 0.12), (1.25 * r, 0.12)]
    prof += [(1.13 * r + 0.12 * r * math.cos(math.radians(a)), 0.12 + 0.12 * r + 0.12 * r * math.sin(math.radians(a)))
             for a in range(-90, 91, 45)]
    prof += [(1.06 * r, 0.12 + 0.3 * r), (r, 0.12 + 0.36 * r)]
    top = height - 0.55 * r - 0.12
    for i in (2, 4, 5, 6):
        t = i / 6
        prof.append((r * (1 - 0.14 * max(0.0, (t - 0.33) / 0.67) ** 1.5), 0.12 + 0.36 * r + (top - 0.12 - 0.36 * r) * t))
    rt = prof[-1][0]
    prof += [(rt * 1.08, top + 0.03), (rt * 1.02, top + 0.06)]
    prof += [(rt * 1.05 + 0.25 * r * math.sin(math.radians(a)), top + 0.06 + 0.3 * r * (1 - math.cos(math.radians(a))))
             for a in range(30, 91, 30)]
    prof += [(0, prof[-1][1])]
    parts = [kit.lathe(prof, seg, name="柱身_手机"),
             kit.box((2.7 * r, 2.7 * r, 0.12), (0, 0, 0.06), name="柱础板_手机"),
             kit.box((2.6 * r, 2.6 * r, 0.12), (0, 0, height - 0.06), name="顶板_手机")]
    bm = bmesh.new()
    for o in parts:
        me = o.data.copy()
        me.transform(Matrix.Translation(o.location))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    new = bpy.data.meshes.new(old.name + "_手机")
    bm.to_mesh(new)
    bm.free()
    for o in parts:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in old.materials:
        new.materials.append(m)
    for p in new.polygons:
        p.material_index = 0
    new.update()
    return new


def box_uv(me):
    """v6d：按面朝向三向盒投影（1 单位 = 1 米）。"""
    lay = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        i, j = ((1, 2), (0, 2), (0, 1))[ax]
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            lay.data[li].uv = (co[i], co[j])


def ring_mesh(me, N):
    """整圈的环（放样件）按 N 段重做，截面原样。"""
    info = _loft(me)
    if not info:
        return None
    n, K, closed, side, _ = info
    if not closed or N >= K:
        return None
    V = me.vertices
    C = [sum((V[i * n + j].co for j in range(n)), Vector()) / n for i in range(K)]
    cx, cy = sum(p.x for p in C) / K, sum(p.y for p in C) / K
    rad = [math.hypot(p.x - cx, p.y - cy) for p in C]
    if max(rad) - min(rad) > 0.005 or max(p.z for p in C) - min(p.z for p in C) > 0.002:
        return None
    a0 = math.atan2(C[0].y - cy, C[0].x - cx)
    a1 = math.atan2(C[1].y - cy, C[1].x - cx)
    sg = 1.0 if (a1 - a0 + math.pi) % (2 * math.pi) - math.pi > 0 else -1.0
    prof = [(math.hypot(V[j].co.x - cx, V[j].co.y - cy), V[j].co.z) for j in range(n)]
    vs = [(cx + r * math.cos(a0 + sg * 2 * math.pi * i / N), cy + r * math.sin(a0 + sg * 2 * math.pi * i / N), z)
          for i in range(N) for r, z in prof]
    fs, src = [], []
    for i in range(N):
        for j in range(n):
            f = me.polygons[side[(0, j)]]
            fs.append([((i + v // n) % N) * n + v % n for v in f.vertices])
            src.append(side[(0, j)])
    new = bpy.data.meshes.new(me.name + "_手机")
    new.from_pydata(vs, [], fs)
    for m in me.materials:
        new.materials.append(m)
    for p, s in zip(new.polygons, src):
        p.material_index = me.polygons[s].material_index
        p.use_smooth = me.polygons[s].use_smooth
    new.update()
    new.set_sharp_from_angle(angle=math.radians(46.0))
    box_uv(new)
    return new


def tread_mesh(me, segs=2):
    """踏步玻璃：扇形板弧向 2 段、不倒角；侧面仍是发绿的边料。"""
    rs = [math.hypot(v.co.x, v.co.y) for v in me.vertices]
    ans = [math.atan2(v.co.y, v.co.x) for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    r0, r1, a0, a1, z0, z1 = min(rs), max(rs), min(ans), max(ans), min(zs), max(zs)
    prof = ((r0, z0), (r1, z0), (r1, z1), (r0, z1))
    vs = [(r * math.cos(a0 + (a1 - a0) * i / segs), r * math.sin(a0 + (a1 - a0) * i / segs), z)
          for i in range(segs + 1) for r, z in prof]
    fs = [(i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + (j + 1) % 4, (i + 1) * 4 + j)
          for i in range(segs) for j in range(4)]
    fs += [(0, 1, 2, 3), tuple(range(segs * 4, segs * 4 + 4))]
    new = bpy.data.meshes.new(me.name + "_手机")
    new.from_pydata(vs, [], fs)
    for m in me.materials:
        new.materials.append(m)
    bm = bmesh.new()
    bm.from_mesh(new)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(new)
    bm.free()
    lay = new.uv_layers.new(name="UVMap")
    for p in new.polygons:
        if len(new.materials) > 1 and abs(p.normal.z) < 0.5:
            p.material_index = len(new.materials) - 1
        for li in p.loop_indices:
            co = new.vertices[new.loops[li].vertex_index].co
            lay.data[li].uv = (co.x, co.y) if abs(p.normal.z) >= 0.5 else (math.hypot(co.x, co.y), co.z)
    new.update()
    return new


def strip_mesh(me):
    """压花层：7 站的扇形薄片抽成 3 站（花卡类，弧向 4.5° 一段）。"""
    if len(me.vertices) != 14 or len(me.polygons) != 6:
        return None
    lay = me.uv_layers.active
    uv = {me.loops[i].vertex_index: tuple(lay.data[i].uv) for i in range(len(me.loops))} if lay else {}
    vids = [0, 1, 6, 7, 12, 13]
    new = bpy.data.meshes.new(me.name + "_手机")
    new.from_pydata([tuple(me.vertices[v].co) for v in vids], [], [(0, 1, 3, 2), (2, 3, 5, 4)])
    for m in me.materials:
        new.materials.append(m)
    if lay:
        nl = new.uv_layers.new(name=lay.name)
        for i, l in enumerate(new.loops):
            nl.data[i].uv = uv[vids[l.vertex_index]]
    for p in new.polygons:
        p.material_index = me.polygons[0].material_index
        p.use_smooth = me.polygons[0].use_smooth
    new.update()
    return new


RINGS36 = ("ATR_圆厅柱头_金环",)
RINGS48 = ("ATR_花柱玻璃筒", "ATR_排风窗座圈", "ATR_排风窗顶圈")
AS_DESK = ("ATR_圆厅地面_内黑环", "ATR_圆厅地面_外黑环", "ATR_圆厅地面_铜嵌线", "ATR_圆厅地面_白场",
           "ATR_穹顶纬环", "ATR_楼梯内钢梁", "ATR_楼梯外钢梁")
RAILS = ("ATR_圆厅顶金圈", "ATR_回廊顶金圈", "ATR_圆洞口金线", "ATR_圆洞口金线_一层", "ATR_楼梯内扶手",
         "ATR_楼梯外扶手_一二层", "ATR_楼梯外扶手_二层以上", "ATR_回廊栏板_扶手", "ATR_玻璃亭洞口栏杆_扶手")
ARM = "ATR_壁灯_弯臂"


def is_round(o):
    """这件是不是 v6 要做圆的。"""
    if o.type != "MESH" or o.get("role") == "collider":
        return False
    b = base_name(o.name)
    return (b.startswith((COLUMN, "构件_" + COLUMN, "ATR_花柱金箍")) or b in RINGS36 + RINGS48 + AS_DESK + RAILS + (ARM,)
            or o.data.name in CYLS or o.data.name in PROF
            or o.data.name in ASIS or o.data.name in LEAF)


def round_off(kit, objs, desk, center, log=None):
    """v6：手机档看得见的圆件做圆。原来的减面流程跑完以后再换网格；desk = 减面前（电脑档）的网格。
    管件沿电脑档原轴线重扫（水平圆弧每 5 度一段），环 36 到 48 段，圆柱 36 段，位置朝向照旧。"""
    bpy.context.view_layer.update()
    done, count = {}, {}
    for o in list(objs):
        if o.type != "MESH" or o.get("role") == "collider" or o.name not in desk:
            continue
        b, me = base_name(o.name), desk[o.name]
        c = (center[0] - o.location.x, center[1] - o.location.y)
        key, new = me.name, None
        if key in done:
            o.data = done[key]
            continue
        if b.startswith((COLUMN, "构件_" + COLUMN)):
            o.data = me
            new = column_mesh(kit, me, max(v.co.z for v in me.vertices), max(abs(v.co.x) for v in me.vertices) / 1.35, seg=36)
            for p in new.polygons:
                p.use_smooth = True
            new.set_sharp_from_angle(angle=math.radians(46.0))
            kind = "圆柱36"
        elif b in RINGS36:
            new, kind = ring_mesh(me, 36), "柱环36"
        elif b.startswith("ATR_花柱金箍") or b in RINGS48:
            new, kind = ring_mesh(me, 48), "花柱和排风窗环48"
        elif b == "ATR_圆厅拱券金线":      # 36 段照旧，截面 6 边改 5 边：省的面留给补件
            o.data = me
            new, kind = tube_mesh(kit, o, c, 5, keep=True), "拱金线5边"
        elif key in LEAF:
            new, kind = LEAF[key](), "手机另做"
        elif key in ASIS:
            new, kind = me, "拱照电脑档"
            if b.startswith("ATR_壁龛拱块"):   # v6d：去了倒角要自己标硬边，不然抹成一片灰影
                new = me.copy()
                new.set_sharp_from_angle(angle=math.radians(30.0))
        elif b in AS_DESK:
            new, kind = me, "照电脑档"
            if "钢梁" in b:                 # 电脑档靠倒角出棱；手机档去了倒角，要自己标锐边，不然抹成圆管
                new = me.copy()
                new.set_sharp_from_angle(angle=math.radians(46.0))
        elif b in RAILS:
            o.data = me
            new, kind = tube_mesh(kit, o, c, 6, step=5.0, keep=True), "扶手金圈"
        elif b == ARM:
            o.data = me
            new, kind = tube_mesh(kit, o, c, 5, keep=True, pick=(0, 2, 3, 4, 6, 7, 9)), "弯臂"
        elif key in CYLS:
            new, kind = cyl_mesh(me, CYLS[key], 12 if "蜡盘" in b else 16), "夹扣16蜡盘12"
        elif key in PROF:
            prof, n = PROF[key]
            t = kit.lathe(prof, n, mat=None, name="旋转体_手机")
            new = t.data
            bpy.data.objects.remove(t, do_unlink=True)
            new.materials.clear()
            for m in me.materials:
                new.materials.append(m)
            kind = "旋转体"
        else:
            continue
        if new is None:
            o.data = me
            if log:
                log("v6 做圆：%s 认不出结构" % o.name)
            continue
        o.modifiers.clear()
        o.data = new
        done[key] = new
        count[kind] = count.get(kind, 0) + 1
    if log:
        log("v6 做圆（手机档）：%s；轮廓记录 %d，圆柱规格 %d" % (count, len(PROF), len(CYLS)))


def cyl_mesh(old, specs, seg):
    bm = bmesh.new()
    for s in specs:
        if isinstance(s[0], Matrix):
            mtx, r, h = s
        else:
            x, y, z0, z1, r = s
            h, mtx = z1 - z0, Matrix.Translation((x, y, (z0 + z1) / 2))
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=h, matrix=mtx)
    new = bpy.data.meshes.new(old.name + "_手机")
    bm.to_mesh(new)
    bm.free()
    for m in old.materials:
        new.materials.append(m)
    for p in new.polygons:
        p.use_smooth = True
    new.set_sharp_from_angle(angle=math.radians(46.0))
    lay = new.uv_layers.new(name="UVMap")
    for p in new.polygons:
        for li in p.loop_indices:
            co = new.vertices[new.loops[li].vertex_index].co
            lay.data[li].uv = (co.x + co.y, co.z)
    return new

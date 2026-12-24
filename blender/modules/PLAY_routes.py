# 量游乐场各设施从大路走到座位的最窄净宽。用法：python3 PLAY_routes.py PLAY.glb [输出.json]
# 规则：每步高差 ≤0.30；离脚面 0.31~1.30 m 有东西就算挡；花草离脚面 0.06 起就算挡；能开的门按开着量。
import json, math, os, re, struct, sys
import numpy as np

C = 0.02        # 格子边长
ZB = 0.02       # 高度分层
NZ = 160        # 0~3.2 m

raw = open(sys.argv[1], "rb").read()
jl = struct.unpack("<I", raw[12:16])[0]
J = json.loads(raw[20:20 + jl])
BIN = 20 + jl + 8
TYP = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32, 5120: np.int8, 5122: np.int16}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def acc(i):
    a = J["accessors"][i]
    v = J["bufferViews"][a["bufferView"]]
    off = BIN + v.get("byteOffset", 0) + a.get("byteOffset", 0)
    dt = np.dtype(TYP[a["componentType"]])
    n = NC[a["type"]]
    st = v.get("byteStride", dt.itemsize * n)
    if st == dt.itemsize * n:
        out = np.frombuffer(raw, dt, a["count"] * n, off).reshape(a["count"], n)
    else:
        out = np.stack([np.frombuffer(raw, dt, n, off + k * st) for k in range(a["count"])])
    return out


def local(nd):
    if "matrix" in nd:
        return np.array(nd["matrix"], float).reshape(4, 4).T
    x, y, z, w = nd.get("rotation", [0, 0, 0, 1])
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3] = R * np.array(nd.get("scale", [1, 1, 1]))
    M[:3, 3] = nd.get("translation", [0, 0, 0])
    return M


OBJ = []        # (名, 三角 (n,3,3) 项目坐标)
DOORS = []      # 写了 anim="door" 的件，按开着量


def walk(i, P):
    nd = J["nodes"][i]
    M = P @ local(nd)
    ex = nd.get("extras", {})
    if "mesh" in nd and ex.get("role") != "collider":
        tris = []
        for p in J["meshes"][nd["mesh"]]["primitives"]:
            pos = acc(p["attributes"]["POSITION"]).astype(float)
            ind = acc(p["indices"]).ravel().astype(np.int64) if "indices" in p else np.arange(len(pos))
            tris.append(pos[ind].reshape(-1, 3, 3))
        T = np.concatenate(tris)
        inst = nd.get("extensions", {}).get("EXT_mesh_gpu_instancing")
        Ms = [M]
        if inst:
            at = inst["attributes"]
            tr = acc(at["TRANSLATION"]).astype(float)
            ro = acc(at["ROTATION"]).astype(float) if "ROTATION" in at else np.tile([0, 0, 0, 1.0], (len(tr), 1))
            sc = acc(at["SCALE"]).astype(float) if "SCALE" in at else np.ones((len(tr), 3))
            Ms = [M @ local({"translation": tr[k], "rotation": ro[k], "scale": sc[k]}) for k in range(len(tr))]
        for Mi in Ms:
            W = T @ Mi[:3, :3].T + Mi[:3, 3]
            V = np.stack([W[..., 0], -W[..., 2], W[..., 1]], axis=-1)
            if ex.get("anim") == "door":
                o = np.array([Mi[0, 3], -Mi[2, 3], Mi[1, 3]])
                a = math.radians(ex.get("x_open_deg", 90))
                R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
                V = (V - o) @ R.T + o
                DOORS.append(nd.get("name", ""))
            OBJ.append((nd.get("name", ""), V))
    for c in nd.get("children", ()):
        walk(c, M)


for r in J["scenes"][J.get("scene", 0)]["nodes"]:
    walk(r, np.eye(4))
BOUNDS = [(T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)) for _, T in OBJ]

PLANT = re.compile(r"花坛|花境|花毯|花丛|_树_|_高树|绿雕|灌木")


def open_doors(name, T):
    """能开的门：按开着量，门扇三角去掉，门柱留着。"""
    c = T.mean(1)
    if DOORS:               # 新版：门都是单独一件，已经转开
        return T
    if "儿童区门扇" in name:
        return T[:0]
    if "闸门" in name and "护栏" not in name:
        lo, hi = T[..., 0].min(), T[..., 0].max()
        return T[~((c[:, 0] > lo + 0.065) & (c[:, 0] < hi - 0.065))]
    for key, cx, cy, rr, ang in (("木马围栏", -58.5, -19.5, 3.52, -12.0), ("咖啡杯_围栏", -69.0, -14.6, 3.2, -90.0)):
        if key in name:
            half = (1.6 if key == "木马围栏" else 1.4) / 2 / rr - 0.013
            a = np.arctan2(c[:, 1] - cy, c[:, 0] - cx) - math.radians(ang)
            a = (a + math.pi) % (2 * math.pi) - math.pi
            r = np.hypot(c[:, 0] - cx, c[:, 1] - cy)
            return T[~((np.abs(a) < half) & (np.abs(r - rr) < 0.12) & (c[:, 2] < 1.25))]
    if "摩天轮_支架和围栏" in name:
        return T[~((np.abs(c[:, 0] - (-63.6 + 1.65)) < 0.1) & (np.abs(c[:, 1] - (-13.1)) < 0.755) & (c[:, 2] < 1.25)
                   & (c[:, 2] > 0.06))]
    return T


def raster(win, T, nx, ny):
    """把一批三角落到格子上，返回 (k, j, i)。"""
    x0, y0 = win[0], win[2]
    out = []
    e = np.stack([T[:, 1] - T[:, 0], T[:, 2] - T[:, 1], T[:, 0] - T[:, 2]], 1)
    L = np.linalg.norm(e, axis=2).max(1)
    area = np.abs(e[:, 0, 0] * e[:, 1, 1] - e[:, 0, 1] * e[:, 1, 0]) / 2
    big = (L > 0.6) & (area > 0.02)
    S = T[~big]
    if len(S):
        E = np.stack([S[:, 1] - S[:, 0], S[:, 2] - S[:, 1], S[:, 0] - S[:, 2]], 1)
        ln = np.linalg.norm(E, axis=2)
        k0 = ln.argmax(1)
        r = np.arange(len(S))
        A, B, Cc = S[r, k0], S[r, (k0 + 1) % 3], S[r, (k0 + 2) % 3]
        base = np.maximum(ln[r, k0], 1e-9)
        high = np.linalg.norm(np.cross(B - A, Cc - A), axis=1) / base
        nu = np.maximum(1, np.ceil(base / 0.012)).astype(int)
        nv = np.maximum(1, np.ceil(high / 0.012)).astype(int)
        key = nu * 4096 + nv
        for kk in np.unique(key):
            m = key == kk
            u, v = np.meshgrid(np.linspace(0, 1, kk // 4096 + 1), np.linspace(0, 1, kk % 4096 + 1))
            u, v = u.ravel(), v.ravel()
            a_, b_, c_ = A[m], B[m], Cc[m]
            for q in range(0, len(a_), 2000):
                e0 = a_[q:q + 2000][:, None]
                e1 = b_[q:q + 2000][:, None] - e0
                e2 = c_[q:q + 2000][:, None] - e0
                P = e0 + (u * (1 - v))[None, :, None] * e1 + v[None, :, None] * e2
                out.append(P.reshape(-1, 3))
    for t in T[big]:
        xa, xb = max(win[0], t[:, 0].min()), min(win[1], t[:, 0].max())
        ya, yb = max(win[2], t[:, 1].min()), min(win[3], t[:, 1].max())
        if xa <= xb and ya <= yb:
            i = np.arange(int((xa - x0) / C), min(nx, int((xb - x0) / C) + 1))
            j = np.arange(int((ya - y0) / C), min(ny, int((yb - y0) / C) + 1))
            X, Y = np.meshgrid(x0 + (i + 0.5) * C, y0 + (j + 0.5) * C)
            d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            u = ((X - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (Y - t[0, 1])) / d
            v = ((t[1, 0] - t[0, 0]) * (Y - t[0, 1]) - (X - t[0, 0]) * (t[1, 1] - t[0, 1])) / d
            m = (u >= 0) & (v >= 0) & (u + v <= 1)
            Z = t[0, 2] + u * (t[1, 2] - t[0, 2]) + v * (t[2, 2] - t[0, 2])
            out.append(np.c_[X[m], Y[m], Z[m]])
        for p, q in ((0, 1), (1, 2), (2, 0)):
            ln = np.linalg.norm(t[q] - t[p])
            f = np.linspace(0, 1, int(ln / 0.012) + 2)[:, None]
            out.append(t[p] + f * (t[q] - t[p]))
    if not out:
        return None
    P = np.concatenate(out)
    i = np.floor((P[:, 0] - x0) / C).astype(int)
    j = np.floor((P[:, 1] - y0) / C).astype(int)
    k = np.round(P[:, 2] / ZB).astype(int)
    m = (i >= 0) & (i < nx) & (j >= 0) & (j < ny) & (k >= 0) & (k < NZ)
    return k[m], j[m], i[m]


def spread(free, seed, nx):
    """在 free（一维）里从 seed 铺开。"""
    seen = np.zeros_like(free)
    front = np.flatnonzero(free & seed)
    seen[front] = True
    while len(front):
        nb = np.concatenate([front - 1, front + 1, front - nx, front + nx])
        nb = nb[free[nb] & ~seen[nb]]
        nb = np.unique(nb)
        seen[nb] = True
        front = nb
    return seen


def dilate(obs, r):
    R = int(r / C)
    ny, nx = obs.shape
    cs = np.zeros((ny, nx + 1), np.int32)
    np.cumsum(obs, axis=1, out=cs[:, 1:])
    out = obs.copy()
    idx = np.arange(nx)
    for dy in range(-R, R + 1):
        hw = int(math.sqrt(max(0.0, (r / C) ** 2 - dy * dy)))
        h = (cs[:, np.minimum(nx, idx + hw + 1)] - cs[:, np.maximum(0, idx - hw)]) > 0
        if dy >= 0:
            out[dy:] |= h[:ny - dy]
        else:
            out[:dy] |= h[-dy:]
    return out


def measure(win, start, goal, goal_r=0.3):
    nx, ny = int((win[1] - win[0]) / C), int((win[3] - win[2]) / C)
    occ = np.zeros((NZ, ny, nx), bool)
    plant = np.zeros((NZ, ny, nx), bool)
    surf = np.zeros((NZ, ny, nx), bool)
    who = np.full((ny, nx), -1, np.int32)
    names = []
    for (name, T), (lo, hi) in zip(OBJ, BOUNDS):
        if hi[0] < win[0] or lo[0] > win[1] or hi[1] < win[2] or lo[1] > win[3] or lo[2] > 3.2:
            continue
        T = open_doors(name, T)
        if not len(T):
            continue
        isp = bool(PLANT.search(name)) and "土路" not in name and "树皮" not in name
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        flat = np.abs(nrm[:, 2]) > 0.7 * (np.linalg.norm(nrm, axis=1) + 1e-12)
        names.append(name)
        for isflat in (True, False):
            S = T[flat == isflat]
            if not len(S):
                continue
            got = raster(win, S, nx, ny)
            if got is None:
                continue
            k, j, i = got
            (plant if isp else occ)[k, j, i] = True
            if isflat and not isp:
                surf[k, j, i] = True
            high = (k > 20) & (k < 75)
            who[j[high], i[high]] = len(names) - 1
    surf[int(round(0.03 / ZB))] = True          # 没铺东西的地方按地面算
    last = np.where(surf, np.arange(NZ, dtype=np.int16)[:, None, None], -1).astype(np.int16)
    last = np.maximum.accumulate(last, axis=0).reshape(NZ, -1)
    co = np.concatenate([np.zeros((1, ny, nx), np.int16), np.cumsum(occ, axis=0, dtype=np.int16)]).reshape(NZ + 1, -1)
    cp = np.concatenate([np.zeros((1, ny, nx), np.int16), np.cumsum(plant, axis=0, dtype=np.int16)]).reshape(NZ + 1, -1)
    STEP, HEAD = int(round(0.31 / ZB)), int(round(1.30 / ZB))

    def blocked(cell, h):
        a = co[np.minimum(NZ, h + HEAD), cell] - co[np.minimum(NZ, h + STEP + 1), cell]
        b = cp[np.minimum(NZ, h + HEAD), cell] - cp[np.minimum(NZ, h + 4), cell]
        return (a > 0) | (b > 0)

    X = win[0] + (np.arange(nx) + 0.5) * C
    Y = win[2] + (np.arange(ny) + 0.5) * C
    disc = lambda p, r: (((X[None, :] - p[0]) ** 2 + (Y[:, None] - p[1]) ** 2) <= r * r).ravel()
    inner = np.zeros((ny, nx), bool)
    inner[1:-1, 1:-1] = True
    inner = inner.ravel()
    F = np.full(nx * ny, -1, np.int16)
    front = np.flatnonzero(disc(start, 0.3) & inner)
    F[front] = int(round(0.03 / ZB))
    front = front[~blocked(front, F[front])]
    F[F >= 0] = -1
    F[front] = int(round(0.03 / ZB))
    bad = np.zeros(nx * ny, bool)
    while len(front):
        new = []
        for d in (-1, 1, -nx, nx):
            n = front + d
            m = inner[n] & (F[n] < 0)
            n, f = n[m], F[front[m]]
            h = last[np.minimum(NZ - 1, f + STEP), n]
            ok = (h >= f - STEP) & (h >= 0) & ~blocked(n, h)
            n, h = n[ok], h[ok]
            n, u = np.unique(n, return_index=True)
            F[n] = h[u]
            new.append(n)
        front = np.concatenate(new)
    F2 = F.reshape(ny, nx)
    obs = F2 < 0
    for ax in (0, 1):       # 落差 >0.3 的边也算墙
        a = [slice(None)] * 2
        b = [slice(None)] * 2
        a[ax], b[ax] = slice(1, None), slice(None, -1)
        a, b = tuple(a), tuple(b)
        cliff = (F2[a] >= 0) & (F2[b] >= 0) & (np.abs(F2[a].astype(int) - F2[b]) > STEP)
        obs[a] |= cliff
    obs[0] = obs[-1] = True
    obs[:, 0] = obs[:, -1] = True
    S0, G0 = disc(start, 0.35), disc(goal, goal_r)
    if os.environ.get("RT_DUMP"):
        np.savez_compressed(os.environ["RT_DUMP"], obs=obs, F=F2)

    def connected(r):
        free = ~dilate(obs, r).ravel() if r > 0 else ~obs.ravel()
        free &= inner
        seen = spread(free, S0, nx)
        return (seen & G0).any(), free, seen

    if not connected(0.0)[0]:
        ok, free, seen = connected(0.0)
        reach = np.flatnonzero(seen)
        if len(reach):
            jj, ii = np.divmod(reach, nx)
            k = np.argmin((X[ii] - goal[0]) ** 2 + (Y[jj] - goal[1]) ** 2)
            at = (float(X[ii[k]]), float(Y[jj[k]]))
        else:
            at = start
        return dict(width=0.0, at=[round(at[0], 2), round(at[1], 2)], by="走不通", step=None)
    lo, hi = 0.0, 0.8
    while hi - lo > 0.008:
        mid = (lo + hi) / 2
        if connected(mid)[0]:
            lo = mid
        else:
            hi = mid
    # 最窄处：从起点和终点两片同时往外长，头一次碰上的地方
    _, free, seen = connected(lo)
    _, free2, seen2 = connected(hi)
    other = spread(free2, G0 & free2, nx)
    la = np.zeros(nx * ny, np.int8)
    la[seen2] = 1
    la[other] = 2
    at = list(goal)
    fa, fb = np.flatnonzero(la == 1), np.flatnonzero(la == 2)
    while len(fa) and len(fb):
        out, hit = [], None
        for front, me in ((fa, 1), (fb, 2)):
            nb = np.unique(np.concatenate([front - 1, front + 1, front - nx, front + nx]))
            nb = nb[seen[nb]]
            met = nb[la[nb] == 3 - me]
            if len(met):
                hit = met
                break
            nb = nb[la[nb] == 0]
            la[nb] = me
            out.append(nb)
        if hit is not None:
            narrow = hit[~free2[hit]]
            c = (narrow if len(narrow) else hit)
            j, i = divmod(int(c[len(c) // 2]), nx)
            at = [float(X[i]), float(Y[j])]
            break
        fa, fb = out
    by = ""
    j, i = int((at[1] - win[2]) / C), int((at[0] - win[0]) / C)
    jj, ii = np.nonzero(obs)
    d = (ii - i) ** 2 + (jj - j) ** 2
    for k in np.argsort(d)[:600]:
        if who[jj[k], ii[k]] >= 0:
            by = names[who[jj[k], ii[k]]]
            break
    path_step = 0
    s = seen.reshape(ny, nx)
    for ax in (0, 1):
        a = [slice(None)] * 2
        b = [slice(None)] * 2
        a[ax], b[ax] = slice(1, None), slice(None, -1)
        a, b = tuple(a), tuple(b)
        m = s[a] & s[b]
        if m.any():
            path_step = max(path_step, int(np.abs(F2[a].astype(int) - F2[b])[m].max()))
    return dict(width=round(2 * lo + C, 2), at=[round(at[0], 2), round(at[1], 2)], by=by, step=round(path_step * ZB, 2))


def cup(i, off, r, d_off, outward):
    a = 2 * math.pi * i / 4 + off
    c = (-69.0 + r * math.cos(a), -14.6 + r * math.sin(a))
    d = a if outward else a + math.pi
    return (c[0] + d_off * math.cos(d), c[1] + d_off * math.sin(d))


def routes(v):
    """v=3 改前，v=4 改后（只有咖啡杯门口的位置不同）。"""
    off, r, d_off, out = (0.6, 1.68, 0.9, False) if v == 3 else (math.pi / 4, 1.45, 1.2, True)
    cups = [("咖啡杯%s（到杯门口）" % n, (-73.6, -64.4, -25.2, -9.6), (-69.8, -24.0), cup(i, off, r, d_off, out))
            for n, i in (("西南", 2), ("东南", 3), ("西北", 1), ("东北", 0))]
    return cups + [
        ("过山车·入口（大路→闸门→梯→站台）", (-46.3, -40.8, -80.0, -57.5), (-41.4, -75.9), (-44.55, -65.0)),
        ("过山车·排队栏杆里", (-46.3, -41.98, -80.3, -77.0), (-42.5, -77.2), (-43.5, -77.2)),
        ("过山车·出口（大路→梯→站台）", (-46.3, -40.8, -66.0, -52.0), (-41.4, -54.4), (-44.55, -61.5)),
        ("儿童区→过山车小路", (-46.3, -42.33, -56.0, -19.0), (-43.0, -20.5), (-43.0, -54.0)),
        ("旋转木马", (-63.0, -52.0, -25.2, -15.0), (-55.0, -24.0), (-55.52, -19.55)),
        ("摩天轮（到座舱边）", (-67.0, -59.0, -25.2, -8.6), (-61.5, -24.0), (-62.55, -13.1)),
        ("秋千", (-109.0, -99.0, -25.2, -10.0), (-103.0, -24.0), (-104.8, -14.2)),
        ("滑梯（爬梯上塔到滑口）", (-97.0, -86.0, -25.2, -9.0), (-92.0, -24.0), (-92.0, -14.1)),
        ("小吃·冰淇淋车", (-57.0, -46.0, -25.2, -18.0), (-49.0, -23.8), (-52.7, -21.85)),
        ("小吃·爆米花车", (-57.0, -46.0, -25.2, -9.0), (-49.0, -23.8), (-52.9, -14.2)),
        ("售票亭", (-57.0, -46.0, -25.2, -8.6), (-49.0, -23.8), (-52.5, -12.3)),
        ("阳伞座位", (-52.0, -46.5, -27.6, -23.0), (-47.5, -23.8), (-48.5, -25.6)),
    ]


if __name__ == "__main__":
    ver = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    only = sys.argv[4] if len(sys.argv) > 4 else ""
    res = []
    for name, win, s, g in routes(ver):
        if only and not re.search(only, name):
            continue
        r = measure(win, s, g)
        r["route"] = name
        res.append(r)
        print("%-26s 最窄 %.2f  在(%.2f, %.2f) %s 最大台阶 %s" % (name, r["width"], r["at"][0], r["at"][1], r["by"], r["step"]), flush=True)
    if len(sys.argv) > 2:
        json.dump(res, open(sys.argv[2] + ".new", "w"), ensure_ascii=False, indent=1)
        os.replace(sys.argv[2] + ".new", sys.argv[2])

# -*- coding: utf-8 -*-
"""FTN 大鱼缸第三版（照海洋馆）：礁石墙、带纹理的珊瑚、软珊瑚/海扇透明贴图片、光束、沙底光纹、
三群小鱼（贴图片）、海龟、蝠鲼。"""
import math
import random

import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, noise

import FTN_tex as T
import FTN_garden as G


# ------------------------------------------------------------ 画贴图片
def _grid(h, w):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return (x + 0.5) / w, (y + 0.5) / h


def _stroke(rgb, al, p0, p1, r0, r1, col, a=1.0):
    """在画布上画一段粗细渐变的线（像素坐标）。"""
    h, w = al.shape
    x0 = max(0, int(min(p0[0], p1[0]) - max(r0, r1) - 2))
    x1 = min(w, int(max(p0[0], p1[0]) + max(r0, r1) + 3))
    y0 = max(0, int(min(p0[1], p1[1]) - max(r0, r1) - 2))
    y1 = min(h, int(max(p0[1], p1[1]) + max(r0, r1) + 3))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L2 = max(dx * dx + dy * dy, 1e-6)
    t = np.clip(((xx - p0[0]) * dx + (yy - p0[1]) * dy) / L2, 0, 1)
    d = np.sqrt((xx - p0[0] - t * dx) ** 2 + (yy - p0[1] - t * dy) ** 2)
    r = r0 + (r1 - r0) * t
    m = np.clip(r - d + 0.5, 0, 1) * a
    sh = 1.0 - 0.25 * np.clip(d / np.maximum(r, 0.5), 0, 1)
    sub = rgb[y0:y1, x0:x1]
    sub[:] = sub * (1 - m[..., None]) + np.array(col, np.float32) * sh[..., None] * m[..., None]
    al[y0:y1, x0:x1] = np.maximum(al[y0:y1, x0:x1], m)


def soft_atlas():
    """四格：红海扇、粉软珊瑚、橄榄海带、黄丛珊瑚。"""
    s = 256
    out_rgb, out_a = np.zeros((s * 2, s * 2, 3), np.float32), np.zeros((s * 2, s * 2), np.float32)
    for q in range(4):
        rr = random.Random(900 + q)
        rgb, al = np.zeros((s, s, 3), np.float32), np.zeros((s, s), np.float32)
        base = (s / 2, s - 4)
        if q == 0:                                   # 海扇：细枝分叉成一把扇子
            def br(p, ang, ln, r, d):
                q_ = (p[0] + math.cos(ang) * ln, p[1] - math.sin(ang) * ln)
                _stroke(rgb, al, p, q_, r, r * 0.75, (0.95, 0.28 + 0.06 * (5 - d), 0.2))
                if d:
                    for k in (-1, 1):
                        br(q_, ang + k * rr.uniform(0.18, 0.5), ln * rr.uniform(0.7, 0.86), r * 0.72, d - 1)
                    if d > 2:
                        br(q_, ang + rr.uniform(-0.12, 0.12), ln * 0.7, r * 0.6, d - 2)
            for a0 in (1.0, 1.57, 2.14):
                br(base, a0 + rr.uniform(-0.1, 0.1), 56, 5.0, 5)
        elif q in (1, 3):                            # 软珊瑚：一丛粗枝挂满小团
            col = (1.0, 0.45, 0.68) if q == 1 else (1.0, 0.8, 0.22)
            for k in range(9):
                p = base
                ang = 1.57 + rr.uniform(-0.95, 0.95)
                for j in range(4):
                    ang += rr.uniform(-0.3, 0.3)
                    q_ = (p[0] + math.cos(ang) * 40, p[1] - math.sin(ang) * 40)
                    _stroke(rgb, al, p, q_, 8 - j * 1.4, 6.5 - j * 1.4, [c * 0.62 for c in col])
                    for _ in range(12):
                        c_ = (q_[0] + rr.gauss(0, 9), q_[1] + rr.gauss(0, 9))
                        rad = rr.uniform(2.2, 5.2)
                        _stroke(rgb, al, c_, (c_[0] + 0.1, c_[1]), rad, rad,
                                [min(1, c * rr.uniform(0.85, 1.2)) for c in col])
                    p = q_
        else:                                        # 海带
            for k in range(11):
                x = s / 2 + rr.uniform(-60, 60)
                p = (x, s - 4)
                ph, hh = rr.uniform(0, 6.3), rr.uniform(0.55, 0.98) * (s - 12)
                col = (0.35 + rr.uniform(-0.05, 0.1), 0.55 + rr.uniform(-0.1, 0.12), 0.14)
                for j in range(1, 17):
                    t = j / 16
                    q_ = (x + 14 * math.sin(6 * t + ph) * t, s - 4 - hh * t)
                    _stroke(rgb, al, p, q_, 6.5 * (1 - 0.6 * t) + 1, 6.5 * (1 - 0.65 * t) + 1, col)
                    p = q_
        oy, ox = (q // 2) * s, (q % 2) * s
        out_rgb[oy:oy + s, ox:ox + s] = rgb
        out_a[oy:oy + s, ox:ox + s] = al
    return out_rgb, out_a


def fish_sprites():
    """四行鱼（头朝左）：银蓝沙丁、黄条纹、橙红花鮨、蓝魔。鳍半透明，身上有鳞光。"""
    W, H = 512, 128
    rgb, al = np.zeros((H * 4, W, 3), np.float32), np.zeros((H * 4, W), np.float32)
    u, v = _grid(H, W)
    sty = [((0.12, 0.3, 0.55), (0.72, 0.84, 0.9), (0.92, 0.97, 1.0)), ((0.85, 0.62, 0.0), (1.0, 0.92, 0.3), (1.0, 0.95, 0.55)),
           ((0.9, 0.24, 0.08), (1.0, 0.62, 0.35), (1.0, 0.75, 0.5)), ((0.03, 0.14, 0.62), (0.2, 0.55, 1.0), (0.55, 0.8, 1.0))]
    for i, (dark, mid, lite) in enumerate(sty):
        body_u = (u - 0.40) / 0.36
        prof = np.sqrt(np.clip(1 - body_u ** 2, 0, 1)) * (1 - 0.28 * np.clip(body_u, 0, 1))
        half = 0.34 * prof
        body = np.clip((half - np.abs(v - 0.52)) * H, 0, 1) * (np.abs(body_u) < 1)
        t = np.clip((v - 0.2) / 0.62, 0, 1)[..., None]
        col = np.where(t < 0.5, np.array(dark, np.float32) * (1 - t * 2) + np.array(mid, np.float32) * t * 2,
                       np.array(mid, np.float32) * (2 - t * 2) + np.array(lite, np.float32) * (t * 2 - 1))
        sc = np.sin((u * 46 + 0.5 * np.floor(v * 16)) * 2 * np.pi) * np.sin(v * 16 * np.pi)
        col = col * (1 + 0.13 * sc[..., None])
        col += (np.exp(-((v - 0.47) / 0.035) ** 2) * 0.28)[..., None]         # 侧线高光
        if i == 1:
            stripe = (np.abs(np.sin((u - 0.1) * 24)) < 0.35) & (u > 0.24) & (u < 0.68)
            col = np.where(stripe[..., None], col * 0.25, col)
        gill = np.exp(-((u - 0.19 - 0.1 * (v - 0.52) ** 2 * 6) / 0.006) ** 2)
        col *= (1 - 0.35 * gill)[..., None]
        # 鳍
        tail = (u > 0.69) & (u < 0.99) & (np.abs(v - 0.52) < 0.06 + (u - 0.69) * 1.25) & \
               (np.abs(v - 0.52) > np.clip(u - 0.84, 0, 1) * 1.6)
        dorsal = (u > 0.26) & (u < 0.62) & (v > 0.52 - half - 0.14 * np.clip(1 - np.abs(u - 0.4) * 4, 0, 1)) & \
                 (v < 0.52 - half + 0.02)
        belly = (u > 0.42) & (u < 0.62) & (v < 0.52 + half + 0.1 * np.clip(1 - np.abs(u - 0.5) * 8, 0, 1)) & \
                (v > 0.52 + half - 0.02)
        fin = tail | dorsal | belly
        rays = 0.8 + 0.3 * np.sin((v * 34 + u * 14) * np.pi)
        fcol = np.array(mid, np.float32) * rays[..., None]
        a_ = np.where(fin, 0.62, 0.0).astype(np.float32)
        c_ = np.where(fin[..., None], fcol, 0)
        c_ = c_ * (1 - body[..., None]) + col * body[..., None]
        a_ = np.maximum(a_, body)
        ed = np.sqrt(((u - 0.14) * 4) ** 2 + (v - 0.45) ** 2)                   # 眼
        c_ = np.where((ed < 0.075)[..., None], np.array((0.95, 0.95, 0.9), np.float32), c_)
        c_ = np.where((ed < 0.045)[..., None], np.array((0.02, 0.02, 0.03), np.float32), c_)
        rgb[i * H:(i + 1) * H] = np.clip(c_, 0, 1)
        al[i * H:(i + 1) * H] = np.clip(a_, 0, 1)
    return rgb, al


def cardmat(name, rgb, al, mask, emit=0.18, rough=0.45):
    m = bpy.data.materials.get(name)
    if m:
        return m
    rgba = np.dstack((rgb, al)).astype(np.float32)
    m = T.mat_tex(name, T._img(name + "图", rgba, alpha=True), rough=rough, emit=emit, alpha=True)
    if mask:
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        src = bs.inputs["Alpha"].links[0].from_socket
        rd = nt.nodes.new("ShaderNodeMath")
        rd.operation = "ROUND"
        nt.links.new(src, rd.inputs[0])
        nt.links.new(rd.outputs[0], bs.inputs["Alpha"])
        m.surface_render_method = "DITHERED"
    m.use_backface_culling = False
    return m


def card_obj(F, name, m, quads):
    """quads = [(四个顶点, 四个 uv)]。"""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for vs, uvs in quads:
        f = bm.faces.new([bm.verts.new(p) for p in vs])
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv
    return G.raw_obj(F, name, bm, m)


def soft_protos(F):
    rgb, al = soft_atlas()
    m = cardmat("FTN_软珊瑚片", rgb, al, True, 0.3)
    out = []
    for q in range(4):
        u0, v0 = (q % 2) * 0.5, 0.5 - (q // 2) * 0.5
        quads = []
        for k in range(3):
            a = math.pi * k / 3
            d = Vector((math.cos(a), math.sin(a), 0)) * 0.3
            n = Vector((-math.sin(a), math.cos(a), 0)) * 0.05
            h = Vector((0, 0, 0.62))
            quads.append(([-d, d, d + h + n, -d + h + n], [(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)]))
        out.append(card_obj(F, "FTN_鱼缸_软珊瑚_%s" % ("海扇", "粉", "海带", "黄")[q], m, quads))
    return out


# ------------------------------------------------------------ 珊瑚（立体、带纹理、深浅色）
def _skin(kind):
    """珊瑚表皮：brain = 弯弯绕绕的沟回；polyp = 一粒粒的珊瑚虫。返回 (灰图, 法线图)。"""
    n = 256
    if kind == "brain":
        f = T.fbm(n, n, 7, 61, 3)
        band = np.abs(((f * 9) % 1.0) - 0.5) * 2
        h = np.clip(band * 1.7, 0, 1)
        g = 0.5 + 0.5 * h
    else:
        d = T.vnoise(n, n, 34, 34, 62)
        h = np.clip((d - 0.42) * 3, 0, 1)
        g = 0.66 + 0.34 * h + 0.1 * (T.fbm(n, n, 6, 63, 4) - 0.5)
    g = np.clip(g, 0, 1).astype(np.float32)
    col = T._img("FTN_珊瑚皮_%s" % kind, np.dstack((g, g, g, np.ones_like(g))).astype(np.float32))
    k = 3.2
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dr = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    nr = np.dstack((-dx * k * 3, dr * k * 3, np.ones_like(h)))
    nr /= np.linalg.norm(nr, axis=2, keepdims=True)
    nimg = T._img("FTN_珊瑚皮_%s_法" % kind, np.dstack((nr * 0.5 + 0.5, np.ones_like(h))).astype(np.float32),
                  noncolor=True)
    return col, nimg


def _lin(hexc):
    c = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [((x + 0.055) / 1.055) ** 2.4 if x > 0.04 else x / 12.92 for x in c]


def coral_mat(F, hexc, kind):
    """颜色图 ×（顶点深浅）× 本种颜色；颜色图 × 本种颜色 做微微自发光（水下不发黑）。"""
    nm = "FTN_珊瑚料_%s_%s" % (hexc[1:], kind)
    m = bpy.data.materials.get(nm)
    if m:
        return m
    ci = bpy.data.images.get("FTN_珊瑚皮_%s" % kind)
    col, nimg = (ci, bpy.data.images["FTN_珊瑚皮_%s_法" % kind]) if ci else _skin(kind)
    m = bpy.data.materials.new(nm)
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = col
    va = nt.nodes.new("ShaderNodeVertexColor")
    va.layer_name = "cc"

    def mul(a, b):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        ins = {s.identifier: s for s in mx.inputs}
        ins["Factor_Float"].default_value = 1.0
        nt.links.new(a, ins["A_Color"])
        if isinstance(b, tuple):
            ins["B_Color"].default_value = b
        else:
            nt.links.new(b, ins["B_Color"])
        return next(o for o in mx.outputs if o.identifier == "Result_Color")
    c = tuple(min(1.0, x * 1.25) for x in _lin(hexc)) + (1.0,)
    nt.links.new(mul(mul(tx.outputs["Color"], va.outputs["Color"]), c), bs.inputs["Base Color"])
    nt.links.new(mul(tx.outputs["Color"], c), bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.13
    bs.inputs["Roughness"].default_value = 0.55
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = nimg
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tn.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bs.inputs["Normal"])
    return m


def coral(F, name, kind, hexc, seed, lod=0):
    rr = random.Random(seed)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    col = bm.verts.layers.float_color.new("cc")

    def paint(vs, k):
        for v in vs:
            v[col] = (k, k, k, 1.0)

    def tube(path, radii, shades, sides, cap=True):
        rows = []
        for i, (p, r) in enumerate(zip(path, radii)):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            s = d.orthogonal().normalized()
            t = d.cross(s)
            row = [bm.verts.new(p + (s * math.cos(6.2832 * k / sides) + t * math.sin(6.2832 * k / sides)) * r)
                   for k in range(sides)]
            paint(row, shades[i])
            rows.append(row)
        vv = 0.0
        for i in range(len(rows) - 1):
            v1 = vv + (path[i + 1] - path[i]).length * 4
            for k in range(sides):
                f = bm.faces.new((rows[i][k], rows[i][(k + 1) % sides], rows[i + 1][(k + 1) % sides], rows[i + 1][k]))
                f.smooth = True
                for lp, uv in zip(f.loops, ((k / sides * 2, vv), ((k + 1) / sides * 2, vv), ((k + 1) / sides * 2, v1),
                                            (k / sides * 2, v1))):
                    lp[uvl].uv = uv
            vv = v1
        if cap:
            tip = bm.verts.new(path[-1] + (path[-1] - path[-2]).normalized() * radii[-1] * 0.9)
            paint([tip], shades[-1])
            for k in range(sides):
                f = bm.faces.new((rows[-1][k], rows[-1][(k + 1) % sides], tip))
                f.smooth = True
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.x * 4, lp.vert.co.y * 4)

    if kind == "brain":
        res = bmesh.ops.create_icosphere(bm, subdivisions=(4, 2, 1)[lod], radius=1.0)
        off = Vector((rr.uniform(0, 9), rr.uniform(0, 9), rr.uniform(0, 9)))
        for v in res["verts"]:
            c = v.co.copy()
            n = noise.noise(c * 2.6 + off)
            band = min(1.0, abs(((n * 4.2) % 1.0) - 0.5) * 3.2)
            lump = 1 + 0.2 * noise.noise(c * 1.4 + off)
            k = lump * (0.9 + 0.1 * band)
            v.co = Vector((c.x * 0.33 * k, c.y * 0.3 * k, max(c.z, -0.2) * 0.26 * k + 0.05))
            sh = (0.45 + 0.55 * band) * (0.55 + 0.45 * max(0.0, min(1.0, c.z + 0.55)))
            v[col] = (sh, sh, sh, 1.0)
        for f in bm.faces:
            f.smooth = True
            for lp in f.loops:
                p = lp.vert.co
                lp[uvl].uv = (math.atan2(p.y, p.x) / 6.2832 * 3, p.z * 3.2)
    elif kind == "stag":
        sides, depth = (7, 4, 3)[lod], (3, 2, 1)[lod]

        def branch(p, d, ln, r, dep, lvl):
            mid = p + d * ln * 0.55 + Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.3, 1))) * ln * 0.12
            q = p + d * ln
            k0 = 0.35 + 0.2 * lvl
            tube([p, mid, q], [r, r * 0.86, r * (0.72 if dep else 0.5)], [k0, k0 + 0.12, min(1.0, k0 + 0.25)], sides,
                 cap=not dep)
            if dep:
                for i in range(2 if dep > 1 else 3):
                    nd = d + Vector((rr.uniform(-0.8, 0.8), rr.uniform(-0.55, 0.55), rr.uniform(0.0, 0.7)))
                    branch(q if i else mid, nd.normalized(), ln * rr.uniform(0.66, 0.86), r * 0.68, dep - 1, lvl + 1)
        for i in range((4, 3, 3)[lod]):
            branch(Vector((rr.uniform(-0.08, 0.08), rr.uniform(-0.08, 0.08), 0)),
                   Vector((rr.uniform(-0.7, 0.7), rr.uniform(-0.45, 0.45), 1)).normalized(), 0.17 * (1 + 0.35 * lod),
                   0.042 * (1 + 0.4 * lod), depth, 0)
    else:                                            # anemone 海葵
        sides = (5, 3, 3)[lod]
        tube([Vector((0, 0, 0)), Vector((0, 0, 0.07)), Vector((0, 0, 0.12))], [0.15, 0.19, 0.12], [0.3, 0.4, 0.45],
             (12, 7, 5)[lod])
        for i in range((70, 22, 9)[lod]):
            a = rr.uniform(0, 6.28)
            rad = math.sqrt(rr.random()) * 0.17
            p = Vector((rad * math.cos(a), rad * math.sin(a), 0.1))
            out_ = Vector((p.x, p.y, 0)) * 0.75
            m1 = p + out_ * 0.6 + Vector((rr.uniform(-0.03, 0.03), rr.uniform(-0.03, 0.03), 0.1))
            q = m1 + out_ * 0.8 + Vector((rr.uniform(-0.07, 0.07), rr.uniform(-0.07, 0.07), rr.uniform(0.0, 0.09)))
            w_ = 1 + 0.9 * lod
            tube([p, m1, q], [0.018 * w_, 0.012 * w_, 0.014 * w_], [0.45, 0.72, 1.0], sides)
    o = G.raw_obj(F, name, bm, coral_mat(F, hexc, "brain" if kind == "brain" else "polyp"))
    o.data["ftn_proto"] = "reef|%s|%s|%d" % (kind, hexc, seed)
    return o


# ------------------------------------------------------------ 沙底光纹、光束、蓝水背景
def caustic_sand():
    m = bpy.data.materials.get("FTN_沙光纹")
    if m:
        return m
    n = 512
    rr = random.Random(5)
    pts = [((i + rr.uniform(0.1, 0.9)) / 6, (j + rr.uniform(0.1, 0.9)) / 6) for i in range(6) for j in range(6)]
    u, v = _grid(n, n)
    wu = u + 0.03 * (T.fbm(n, n, 4, 31, 3) - 0.5) * 2
    wv = v + 0.03 * (T.fbm(n, n, 4, 32, 3) - 0.5) * 2
    d1 = np.full((n, n), 9.0, np.float32)
    d2 = np.full((n, n), 9.0, np.float32)
    for px, py in pts:
        dx = np.abs(wu - px) % 1.0
        dy = np.abs(wv - py) % 1.0
        d = np.sqrt(np.minimum(dx, 1 - dx) ** 2 + np.minimum(dy, 1 - dy) ** 2).astype(np.float32)
        m1 = d < d1
        d2 = np.where(m1, d1, np.minimum(d2, d))
        d1 = np.where(m1, d, d1)
    c = np.clip(1 - (d2 - d1) * 26, 0, 1) ** 2
    grain = T.vnoise(n, n, 200, 200, 33)
    col = np.array((0.66, 0.60, 0.46), np.float32) * (0.82 + 0.3 * grain)[..., None]
    col = col + c[..., None] * np.array((0.34, 0.38, 0.34), np.float32)
    col = np.clip(col, 0, 1).astype(np.float32)
    return T.mat_tex("FTN_沙光纹", T._img("FTN_沙光纹图", np.dstack((col, np.ones((n, n), np.float32))).astype(np.float32)),
                     rough=0.9, emit=0.22)


def beams(F, rng):
    n = 128
    u, v = _grid(n, n)
    a = np.exp(-((u - 0.5) / 0.2) ** 2) * np.clip(1 - v * 0.95, 0, 1) ** 0.8 * (0.6 + 0.4 * T.vnoise(n, n, 9, 2, 44)) * 0.2
    rgb = np.ones((n, n, 3), np.float32) * np.array((0.75, 0.95, 1.0), np.float32)
    m = cardmat("FTN_光束", rgb, a.astype(np.float32), False, 0.9, 1.0)
    m["web_role"] = "water"
    quads = []
    for x in (-7.6, -5.9, -3.7, -2.1, -0.2, 1.5, 3.0, 4.8, 6.3, 7.9):
        yy = rng.uniform(75.0, 76.05)
        w = rng.uniform(0.35, 0.9)
        z0, z1 = F.TANK_FLOOR + 0.4, 1.58
        lean = rng.uniform(0.6, 1.1)
        quads.append(([(x + lean - w * 0.7, yy, z0), (x + lean + w * 0.7, yy, z0), (x + w / 2, yy, z1), (x - w / 2, yy, z1)],
                      [(0, 0), (1, 0), (1, 1), (0, 1)]))
    o = card_obj(F, "FTN_鱼缸_光束", m, quads)
    F.tg(o, role="water", web_role="water", float_ok=True)
    o.visible_shadow = False
    return o


# ------------------------------------------------------------ 礁石墙
def deep_rocks(F):
    """远处那层礁石：压暗发蓝，和水色化在一起。"""
    rocks = G.reef_rocks(F)
    out = []
    for i, src in enumerate(rocks):
        nm = "FTN_远礁_网格_%d" % i
        me = bpy.data.meshes.get(nm)
        if not me:
            me = src.copy()
            me.name = nm
            m = G.tinted(G.rock_protos(F)[2 * i].materials[0], "FTN_远礁蓝_%d" % (i % 2), (0.34, 0.56, 0.86))
            bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            for l in list(bs.inputs["Emission Color"].links):
                m.node_tree.links.remove(l)
            bs.inputs["Emission Color"].default_value = (0.005, 0.045, 0.11, 1.0)
            bs.inputs["Emission Strength"].default_value = 1.0
            me.materials[0] = m
        out.append(me)
    return out


def reef(F, rng):
    """北面观景一侧：背后一整面带洞带缝的礁石墙，前面高低错落的珊瑚、软珊瑚。"""
    TF = F.TANK_FLOOR
    zf = TF + 0.06
    near, far = G.reef_rocks(F), deep_rocks(F)
    pl = G.Placer(F)
    tops = []
    n = 0
    # 远层（蓝）：高一些，贴着蓝背景
    x = -8.4
    while x < 8.5:
        h = rng.uniform(1.9, 3.1) + 0.5 * math.sin(x * 0.9)
        pl.put(far[n % len(far)], "FTN_鱼缸_礁石", (x, rng.uniform(74.56, 74.66), zf), rng.uniform(-30, 30),
               (rng.uniform(1.2, 1.9), 0.34, h))
        x += rng.uniform(0.75, 1.15)
        n += 1
    # 近层：一摞摞石柱，留洞留缝；两柱之间搭石梁成拱洞
    x = -8.3
    col_i = 0
    while x < 8.4:
        col_h = max(0.5, rng.uniform(0.8, 1.7) + 0.85 * math.sin(x * 0.75 + 1.3))
        if col_i % 5 == 4:                          # 空一段看得见远层
            x += rng.uniform(0.9, 1.4)
            col_i += 1
            continue
        z = zf
        while z < zf + col_h - 0.2:
            h = min(rng.uniform(0.45, 0.85), zf + col_h - z + 0.2)
            w = rng.uniform(0.6, 1.15)
            xx, yy = x + rng.uniform(-0.18, 0.18), rng.uniform(74.76, 74.92)
            pl.put(near[n % len(near)], "FTN_鱼缸_礁石", (xx, yy, z), rng.uniform(-40, 40), (w, rng.uniform(0.34, 0.5), h),
                   (rng.uniform(-9, 9), rng.uniform(-9, 9)))
            z += h * 0.8
            n += 1
        tops.append((x, 74.86, z + 0.04, w))
        if col_i % 5 == 1:
            pl.put(near[n % len(near)], "FTN_鱼缸_礁石", (x + 0.55, 74.84, zf + col_h * 0.62), 0.0, (1.45, 0.4, 0.34), (0, 8))
            tops.append((x + 0.55, 74.84, zf + col_h * 0.62 + 0.3, 0.9))
            n += 1
        x += rng.uniform(0.75, 1.05)
        col_i += 1
    # 泳池那一面（南）和两头浅槽
    x = -8.2
    while x < 8.3:
        h = rng.choice((1.5, 2.2, 2.7, 1.9, 3.0))
        pl.put(near[n % len(near)], "FTN_鱼缸_礁石", (x, rng.uniform(73.98, 74.08), zf), rng.uniform(-30, 30),
               (rng.uniform(1.3, 2.0), 0.45, h))
        tops.append((x, 73.9, zf + h - 0.12, 1.0))
        x += rng.uniform(1.6, 2.2)
        n += 1
    for x in (-13.6, -11.4, 11.2, 13.4):
        pl.put(near[n % len(near)], "FTN_鱼缸_礁石", (x, rng.uniform(74.8, 75.6), zf), rng.uniform(0, 360),
               (1.5, 1.0, rng.uniform(0.7, 1.2)))
        tops.append((x, 75.2, zf + 0.7, 1.0))
        n += 1
    # 珊瑚
    specs = [("stag", "#FF8A5B"), ("brain", "#8DBA45"), ("stag", "#A96BF0"), ("anemone", "#FF6FAE"), ("stag", "#FFD45E"),
             ("brain", "#E8A23A"), ("stag", "#6F8BFF"), ("anemone", "#6FE08C"), ("stag", "#FF5A6E"),
             ("brain", "#C98BE0")]
    protos = [coral(F, "FTN_鱼缸_珊瑚_%02d" % i, k, c, 100 + i) for i, (k, c) in enumerate(specs)]
    cp = G.Placer(F)
    k = 0

    def put(x, y, z, s):
        nonlocal k
        cp.put(protos[k % len(protos)], None, (x, y, z), rng.uniform(-60, 60), (s, s * 0.85, s))
        k += 3
    for x, y, z, w in tops:                          # 石顶
        put(x + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.04, 0.08), z - 0.1, rng.uniform(1.0, 1.7))
    for _ in range(16):                              # 沙地前排
        put(rng.uniform(-8.4, 8.4), rng.uniform(75.25, 75.95), zf, rng.uniform(0.9, 1.5))
    for _ in range(8):
        put(rng.choice((-1, 1)) * rng.uniform(9.8, 14.4), rng.uniform(73.0, 75.6), zf, rng.uniform(1.2, 2.0))
    soft = soft_protos(F)
    sp = G.Placer(F)
    for i in range(78):
        pr = soft[i % 4]
        if i < 40 and tops:                          # 石缝、石腰上
            x, y, z, w = tops[rng.randrange(len(tops))]
            north = y > 74.4
            z = zf + (z - zf) * rng.uniform(0.35, 0.92)
            x += rng.uniform(-0.45, 0.45)
            y = (rng.uniform(75.02, 75.14) if north else rng.uniform(73.72, 73.84))
            s = rng.uniform(0.6, 1.15)
        elif i < 66:                                 # 沙地
            x, y, z = rng.uniform(-8.6, 8.6), rng.uniform(75.2, 76.05), zf
            s = rng.uniform(0.7, 1.5) if i % 4 != 2 else rng.uniform(1.4, 2.4)
        else:
            x, y, z = rng.choice((-1, 1)) * rng.uniform(9.6, 14.6), rng.uniform(72.7, 75.9), zf
            s = rng.uniform(1.0, 2.0)
        o = sp.put(pr, None, (x, y, z), rng.uniform(-28, 28), (s, s, s))
        o["float_ok"] = True                         # 长在礁石侧面上
    beams(F, rng)


# ------------------------------------------------------------ 鱼群（贴图片）、海龟、蝠鲼
def school_card(F, name, row, count, L, spread, seed, m):
    """一群朝同一方向（-Y）游的鱼：每条两侧鼓起的两张片，12 三角。"""
    rr = random.Random(seed)
    quads = []
    v0, v1 = 1 - (row + 1) / 4, 1 - row / 4
    for i in range(count):
        while True:
            c = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1)))
            if c.length <= 1:
                break
        c = Vector((c.x * spread[0], c.y * spread[1], c.z * spread[2]))
        ln = L * rr.uniform(0.78, 1.18)
        h = ln * 0.36
        yaw = Matrix.Rotation(math.radians(rr.uniform(-9, 9)), 3, "Z")
        pitch = Matrix.Rotation(math.radians(rr.uniform(-8, 8)), 3, "X")
        ss = (0.0, 0.22, 0.66, 1.0)
        th = (0.004, 0.075, 0.05, 0.004)
        bend = rr.uniform(-0.04, 0.04)
        for side in (-1, 1):
            for k in range(3):
                pts, uvs = [], []
                for a, b in ((k, 0), (k + 1, 0), (k + 1, 1), (k, 1)):
                    s = ss[a]
                    p = Vector((side * th[a] * ln + bend * ln * s * s * 2, (s - 0.5) * ln, (b - 0.5) * h))
                    pts.append(c + yaw @ (pitch @ p))
                    uvs.append((s, v0 + (v1 - v0) * b))
                quads.append((pts, uvs))
    return card_obj(F, name, m, quads)


def _shell_tex():
    n = 256
    u, v = _grid(n, n)
    seeds = [(0.5, y) for y in (0.14, 0.32, 0.5, 0.68, 0.86)]
    seeds += [(x, y) for x in (0.24, 0.76) for y in (0.22, 0.41, 0.6, 0.79)]
    seeds += [(0.5 + 0.47 * math.cos(a), 0.5 + 0.47 * math.sin(a)) for a in [6.283 * i / 22 for i in range(22)]]
    d = np.stack([np.sqrt((u - x) ** 2 + (v - y) ** 2) for x, y in seeds])
    d.sort(axis=0)
    edge = np.clip((d[1] - d[0]) * 34, 0, 1)
    rad = 0.5 + 0.5 * np.sin(d[0] * 160 + T.fbm(n, n, 9, 71, 3) * 9)
    col = np.array((0.36, 0.27, 0.10), np.float32) * (0.75 + 0.5 * rad)[..., None]
    col += (np.clip(1 - d[0] * 11, 0, 1) * 0.22)[..., None] * np.array((1.0, 0.75, 0.3), np.float32)
    col = col * edge[..., None] + np.array((0.62, 0.55, 0.32), np.float32) * (1 - edge)[..., None]
    return np.clip(col, 0, 1).astype(np.float32)


def _skin_tex():
    n = 256
    d = T.vnoise(n, n, 22, 22, 72)
    k = np.clip((d - 0.5) * 6, 0, 1)[..., None]
    col = np.array((0.78, 0.74, 0.52), np.float32) * (1 - k) + np.array((0.24, 0.30, 0.18), np.float32) * k
    return col.astype(np.float32)


def _m(name, rgb, rough=0.4, emit=0.1):
    m = bpy.data.materials.get(name)
    if m:
        return m
    a = np.ones(rgb.shape[:2], np.float32)
    m = T.mat_tex(name, T._img(name + "图", np.dstack((rgb, a)).astype(np.float32)), rough=rough, emit=emit)
    m.use_backface_culling = False
    return m


def turtle(F, name, lod=0):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")

    def ball(c, r, mi, u=14, v=9, dome=False):
        res = bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
        fs = {f for vv in res["verts"] for f in vv.link_faces}
        for vv in res["verts"]:
            p = vv.co.copy()
            z = p.z * r[2]
            if dome and p.z < 0:
                z *= 0.35
            vv.co = Vector((c[0] + p.x * r[0], c[1] + p.y * r[1], c[2] + z))
        for f in fs:
            f.material_index = mi
            f.smooth = True
            for lp in f.loops:
                p = lp.vert.co
                lp[uvl].uv = (0.5 + (p.x - c[0]) / (2.05 * r[0]), 0.5 + (p.y - c[1]) / (2.05 * r[1]))
    ball((0, 0.02, 0), (0.30, 0.38, 0.15), 0, 22, 13, True)
    ball((0, 0.02, -0.025), (0.27, 0.35, 0.06), 1, 14, 7)
    ball((0, -0.45, 0.02), (0.085, 0.13, 0.075), 1, 12, 8)
    for s in (-1, 1):
        ball((s * 0.07, -0.49, 0.045), (0.017, 0.019, 0.017), 2, 6, 5)

    def spline(pts, k=14):                   # v8b：鳍缘走样条，14 段
        pts = [Vector(p) for p in pts]
        pts = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]
        segs, out = len(pts) - 3, []
        for i in range(k + 1):
            t = i / k * segs
            a = min(int(t), segs - 1)
            u = t - a
            p0, p1, p2, p3 = pts[a:a + 4]
            out.append(0.5 * (2 * p1 + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u))
        return out

    def flipper(root, pts_out, pts_back):
        e, g = spline(pts_out), spline(pts_back)
        rows = [e, [(p + q) / 2 for p, q in zip(e, g)], g]
        vs = [[bm.verts.new(Vector(root) + p) for p in r] for r in rows]
        for a, b in zip(vs, vs[1:]):
            for i in range(len(e) - 1):
                q = []
                for v in (a[i], a[i + 1], b[i + 1], b[i]):     # 翼尖两条缘收到一点
                    if all((v.co - w.co).length > 1e-6 for w in q):
                        q.append(v)
                if len(q) < 3:
                    continue
                f = bm.faces.new(q)
                f.material_index = 1
                f.smooth = True
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.x * 2.4, lp.vert.co.y * 2.4)
    for s in (-1, 1):
        flipper((s * 0.2, -0.22, 0.0), [(0, -0.06, 0), (s * 0.16, -0.12, 0.05), (s * 0.34, -0.04, 0.08), (s * 0.48, 0.14, 0.06), (s * 0.55, 0.3, 0.03)],
                [(0, 0.07, 0), (s * 0.13, 0.04, 0.03), (s * 0.26, 0.09, 0.06), (s * 0.4, 0.22, 0.05), (s * 0.55, 0.3, 0.03)])
        flipper((s * 0.17, 0.3, -0.01), [(0, -0.05, 0), (s * 0.11, 0.0, 0.0), (s * 0.18, 0.12, -0.01), (s * 0.17, 0.2, -0.02)],
                [(0, 0.06, 0), (s * 0.03, 0.12, 0), (s * 0.08, 0.19, -0.01), (s * 0.17, 0.2, -0.02)])
    eye = F.P("#101010", 0.15)
    o = G.raw_obj(F, name, bm, _m("FTN_龟甲", _shell_tex(), 0.32, 0.14))
    o.data.materials.append(_m("FTN_龟皮", _skin_tex(), 0.5, 0.12))
    o.data.materials.append(eye)
    return o


def manta(F, name):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    nu, nv = 16, 6
    for side in (1, -1):
        grid = []
        for i in range(nu + 1):
            uu = -1 + 2 * i / nu
            a = abs(uu)
            le = -0.27 + 0.30 * a ** 1.6
            te = 0.24 - 0.02 * a - 0.18 * max(0.0, 0.45 - abs(a - 0.45))
            te = max(te, le + 0.015)
            row = []
            for j in range(nv + 1):
                v = j / nv
                th = (0.10 if side > 0 else 0.055) * max(0.0, 1 - a ** 1.3) * math.sin(math.pi * min(0.96, v * 0.9 + 0.05))
                z = 0.13 * a ** 3 + side * th
                row.append(bm.verts.new((uu * 0.66, le + v * (te - le), z)))
            grid.append(row)
        for i in range(nu):
            for j in range(nv):
                vs = (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
                f = bm.faces.new(vs if side > 0 else vs[::-1])
                f.smooth = True
                for lp in f.loops:
                    p = lp.vert.co
                    lp[uvl].uv = ((p.x + 0.7) / 1.4 * 0.5 + (0.0 if side > 0 else 0.5), (p.y + 0.35) / 0.7)
    for s in (-1, 1):
        F.cyl_bm(bm, (s * 0.09, -0.25, 0.01), (s * 0.12, -0.42, -0.02), 0.032, 0.012, 7)
        F.ellipsoid(bm, (s * 0.135, -0.24, 0.02), (0.022, 0.026, 0.022), 6, 5)
    F.cyl_bm(bm, (0, 0.2, 0), (0, 0.85, 0.03), 0.022, 0.003, 6)
    n = 256
    u, v = _grid(n, n)
    spots = np.clip((T.vnoise(n, n, 26, 26, 75) - 0.73) * 9, 0, 1) * np.clip((v - 0.3) * 3, 0, 1)
    top = np.array((0.035, 0.06, 0.12), np.float32) * (0.8 + 0.5 * T.fbm(n, n, 7, 76, 4))[..., None]
    top = top * (1 - spots[..., None]) + np.array((0.85, 0.9, 0.95), np.float32) * spots[..., None]
    patch = np.exp(-(((u - 0.25) / 0.1) ** 2 + ((v - 0.62) / 0.1) ** 2))
    top += patch[..., None] * np.array((0.3, 0.34, 0.4), np.float32)
    bel = np.ones((n, n, 3), np.float32) * np.array((0.9, 0.92, 0.93), np.float32)
    bsp = np.clip((T.vnoise(n, n, 20, 20, 77) - 0.78) * 9, 0, 1)
    edge = np.clip((np.abs(u - 0.75) - 0.15) * 14, 0, 1)
    bel = bel * (1 - np.maximum(bsp, edge)[..., None]) + np.array((0.1, 0.13, 0.2), np.float32) * np.maximum(bsp, edge)[..., None]
    rgb = np.where((u < 0.5)[..., None], top, bel)
    tilt = Matrix.Rotation(math.radians(38), 4, "Y")
    bmesh.ops.transform(bm, matrix=tilt, verts=bm.verts)
    return G.raw_obj(F, name, bm, _m("FTN_蝠鲼皮", np.clip(rgb, 0, 1).astype(np.float32), 0.3, 0.14))


def sea_life(F, rng):
    kit = F.kit
    rgb, al = fish_sprites()
    m = cardmat("FTN_小鱼片", rgb, al, False, 0.22, 0.3)
    bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Metallic"].default_value = 0.25

    def rect(a, b, c, d):
        return [(a, c), (b, c), (b, d), (a, d)]

    def swim(o, sp, poly, zr, label, nodes_with=()):
        F.tg(o, anim="fish", species=sp, label_zh=label, float_ok=True, role="fish",
             x_swim_range=F.json.dumps([[round(x, 2), round(y, 2)] for x, y in poly]), x_swim_z=F.json.dumps(list(zr)),
             x_water="FISHPOOL_WATER")
        F.FISH.append((o, sp, poly, zr, "FISHPOOL_WATER"))
    north = rect(-6.6, 6.6, 75.42, 75.62)
    south = rect(-6.6, 6.6, 73.25, 73.45)
    schools = [("大_银蓝", 0, 30, 0.2, (0.17, 0.85, 0.3), (-2.6, 75.5, 1.0), north, (0.7, 1.2), "silverfish", "一群银蓝小鱼"),
               ("大_黄纹", 1, 24, 0.21, (0.17, 0.8, 0.26), (3.4, 75.5, 0.25), north, (0.0, 0.5), "stripefish", "一群黄条纹小鱼"),
               ("大_橙红", 2, 22, 0.2, (0.2, 0.8, 0.3), (-4.6, 75.45, -0.05), north, (-0.3, 0.2), "redfish", "一群橙红小鱼"),
               ("大_蓝魔", 3, 26, 0.19, (0.2, 0.85, 0.4), (1.0, 73.35, 0.7), south, (0.3, 1.1), "bluefish", "一群蓝色小鱼")]
    for i, (zh, row, cnt, L, sp_, at, poly, zr, sp, label) in enumerate(schools):
        o = school_card(F, "FTN_鱼缸_鱼群_" + zh, row, cnt, L, sp_, 500 + i, m)
        o.location = at
        o.rotation_euler = (0, 0, math.radians(rng.choice((90, -90))))
        swim(o, sp, poly, zr, label)
    t = turtle(F, "FTN_鱼缸_海龟")
    t.location = (1.9, 75.38, 0.75)
    t.rotation_euler = (math.radians(12), math.radians(-6), math.radians(-72))
    t.scale = (1.15, 1.15, 1.15)
    swim(t, "turtle", rect(-6.0, 6.0, 75.3, 75.4), (0.45, 1.0), "海龟")   # v8：鳍加长，离玻璃远一点
    mn = manta(F, "FTN_鱼缸_蝠鲼")
    mn.location = (-1.0, 75.45, 1.18)
    mn.rotation_euler = (0, 0, math.radians(90))
    mn.scale = (1.15, 1.15, 1.15)
    swim(mn, "manta", rect(-6.0, 6.0, 75.4, 75.55), (1.05, 1.22), "蝠鲼")

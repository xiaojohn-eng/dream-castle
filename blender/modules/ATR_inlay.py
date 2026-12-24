# -*- coding: utf-8 -*-
"""ATR_inlay.py —— 踏步玻璃里封着的小花小叶（2–6 cm，有厚度、带弯度的花瓣和叶子）。
高精版是实体几何 + 下层玻璃上的淡影；网页版把同一摆法从正上方拍成图集（花 + 影）贴在夹层上。"""
import math
import os
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import ATR_flora as F
import ATR_paint as PT

Rz = F.Rz
T = F.T
TW, TH = 1024, 341          # 一格 = 半径方向 1.8 m × 弧长 0.6 m
NV = 12


def _disc(bd, R, col, h, n=8):
    pts = [(0, 0, h)]
    cols = [F.lerp(col, (1, 1, 1), 0.25)]
    for k in range(n):
        a = 2 * math.pi * k / n
        pts.append((R * math.cos(a), R * math.sin(a), h * 0.35))
        cols.append(tuple(v * 0.8 for v in col))
    bd.add(pts, cols, [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)], T(0, 0, 0.002))


def blossom(rng, R, c0, c1, center, n=5, wk=0.95, lift=20):
    bd = F.B()
    for k in range(n):
        F.petal(bd, Rz(360.0 * k / n + rng.uniform(-7, 7)), R * rng.uniform(0.92, 1.08), R * wk, lift + rng.uniform(-8, 8),
                -0.08, 0.3, c0, c1, 2, 2, rng, rib=0.18)
    _disc(bd, R * 0.2, center, R * 0.22)
    return bd


def daisy(rng, R, c0, c1, center):
    bd = F.B()
    n = 14
    for k in range(n):
        F.petal(bd, Rz(360.0 * k / n + rng.uniform(-5, 5)), R * rng.uniform(0.9, 1.05), R * 0.3, rng.uniform(6, 20), -0.1, 0.25,
                c0, c1, 2, 1, rng, rib=0.0)
    _disc(bd, R * 0.3, center, R * 0.26, 10)
    return bd


def viola(rng, R, dark, light, eye):
    bd = F.B()
    for a, L, c0, c1 in ((60, 1.0, dark, dark), (120, 1.0, dark, dark), (200, 0.95, eye, light), (340, 0.95, eye, light),
                         (270, 1.1, eye, light)):
        F.petal(bd, Rz(a + rng.uniform(-6, 6)), R * L, R * 1.05, 14 + rng.uniform(-6, 8), -0.1, 0.25, c0, c1, 3, 2, rng, rib=0.06)
    _disc(bd, R * 0.13, (0.95, 0.75, 0.2), R * 0.2, 6)
    return bd


def rosebud(rng, R, c0, c1):
    bd = F.B()
    off = rng.uniform(0, 60)
    for ri, (n, lk, lift, curl) in enumerate(((3, 0.5, 74, 0.2), (4, 0.72, 50, 0.04), (5, 1.0, 20, -0.22))):
        for k in range(n):
            F.petal(bd, Rz(off + ri * 37 + 360.0 * k / n) @ T(R * 0.06 * ri, 0, -0.0015 * ri), R * lk, R * lk * 0.95,
                    lift + rng.uniform(-7, 7), curl, 0.55, F.lerp(c0, c1, ri * 0.2), F.lerp(c0, c1, 0.45 + ri * 0.25), 3, 2, rng,
                    rib=0.04)
    return bd


GREENS = (((0.16, 0.36, 0.14), (0.34, 0.56, 0.22)), ((0.24, 0.42, 0.12), (0.52, 0.66, 0.24)),
          ((0.12, 0.30, 0.20), (0.30, 0.50, 0.32)), ((0.36, 0.45, 0.16), (0.60, 0.62, 0.28)))


def leaf(bd, rng, M, L, g=None, nu=3, nv=2):
    c0, c1 = GREENS[rng.randrange(4) if g is None else g]
    F.petal(bd, M, L, L * rng.uniform(0.38, 0.52), rng.uniform(2, 14), -0.1, 0.3, c0, c1, nu, nv, rng, rib=0.34)


def stem(bd, pts, w, col=(0.28, 0.45, 0.16)):
    for p, q in zip(pts[:-1], pts[1:]):
        d = Vector((q[0] - p[0], q[1] - p[1], 0))
        if d.length < 1e-6:
            continue
        s = Vector((-d.y, d.x, 0)).normalized() * (w / 2)
        bd.add([Vector(p) + s, Vector(p) - s, Vector(q) - s, Vector(q) + s], [col] * 4, [(0, 1, 2, 3)])


def fern(rng, L):
    bd = F.B()
    bend = rng.uniform(-0.35, 0.35)
    pts = [(L * t, bend * L * t * t, 0.001) for t in np.linspace(0, 1, 7)]
    stem(bd, pts, 0.0014)
    g = rng.randrange(3)
    for i in range(1, 7):
        t = i / 7.0
        p = (L * t, bend * L * t * t, 0.001)
        for sgn in (-1, 1):
            leaf(bd, rng, T(*p) @ Rz(sgn * rng.uniform(48, 68)), L * 0.22 * (1 - t * 0.6), g, 2, 1)
    return bd


def _items(rng, variant, a0, a1, ri, ro):
    """一级踏步里的摆法：[(件, r, a(度), 自转, z偏移)]。"""
    st = [F.STAGES[(variant + k) % 6] for k in (0, 2, 4)]
    hx = F.hexc
    out = []

    def put(it, r, a, rot=None, dz=0.0):
        # 花叶整个收在玻璃里：按转过以后的实际外形夹住半径和角度；踏步窄处放不下的就不放
        rot = rng.uniform(0, 360) if rot is None else rot
        c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        xs = [v.x * c - v.y * s_ for v in it.v]
        ys = [v.x * s_ + v.y * c for v in it.v]
        r = min(ro - 0.014 - max(xs), max(ri + 0.014 - min(xs), r))
        lo = a0 + math.degrees((0.007 - min(ys)) / (r + min(xs)))
        hi = a1 - math.degrees((0.007 + max(ys)) / (r + min(xs)))
        if lo > hi:
            return
        out.append((it, r, min(hi, max(lo, a)), rot, dz))
    r = ri + 0.11
    k = 0
    while r < ro - 0.07:
        span = math.radians(a1 - a0) * r
        nac = max(1, int(round(span / 0.2)))
        for j in range(nac):
            am = a0 + (a1 - a0) * (j + 0.5) / nac + rng.uniform(-1.2, 1.2)
            da = lambda d: math.degrees(d / r)
            sx = st[(k + j) % 3]
            kind = (k + j * 2 + variant) % 4
            # 底下先垫叶子和蕨
            for _ in range(3):
                b = F.B()
                leaf(b, rng, Matrix.Identity(4), rng.uniform(0.038, 0.056))
                put(b, r + rng.uniform(-0.06, 0.06), am + da(rng.uniform(-0.07, 0.07)), dz=-0.004)
            put(fern(rng, rng.uniform(0.07, 0.11)), r + rng.uniform(-0.05, 0.02), am + da(rng.uniform(-0.06, 0.06)), dz=-0.003)
            # 主花
            if kind == 0:
                h = rosebud(rng, rng.uniform(0.026, 0.031), hx(sx["rose"][0]), hx(sx["rose"][1]))
            elif kind == 1:
                h = daisy(rng, rng.uniform(0.026, 0.03), hx(sx["lily"][1]), (1, 1, 1), (0.95, 0.72, 0.12))
            elif kind == 2:
                h = viola(rng, rng.uniform(0.024, 0.029), hx(sx["orchid"][0]), hx(sx["orchid"][1]), (0.98, 0.86, 0.3))
            else:
                h = blossom(rng, rng.uniform(0.024, 0.029), hx(sx["alt"][0]), hx(sx["alt"][1]), (0.96, 0.8, 0.25), 6, 0.8, 26)
            put(h, r + rng.uniform(-0.02, 0.02), am + da(rng.uniform(-0.03, 0.03)), dz=0.002)
            # 周围的小花
            for _ in range(4):
                sm = st[rng.randrange(3)]
                q = rng.random()
                if q < 0.34:
                    h = blossom(rng, rng.uniform(0.011, 0.014), (0.27, 0.45, 0.82), (0.66, 0.8, 0.98), (1.0, 0.9, 0.35))
                elif q < 0.67:
                    h = blossom(rng, rng.uniform(0.014, 0.019), hx(sm["alt"][0]), hx(sm["alt"][1]), hx(sm["tiny"]))
                else:
                    h = blossom(rng, rng.uniform(0.011, 0.015), (0.92, 0.9, 0.82), (1, 1, 1), (0.95, 0.75, 0.2), 4, 1.05)
                put(h, r + rng.uniform(-0.075, 0.075), am + da(rng.uniform(-0.085, 0.085)))
            # 散瓣
            for _ in range(2):
                b = F.B()
                F.petal(b, Matrix.Identity(4), rng.uniform(0.018, 0.026), rng.uniform(0.014, 0.02), rng.uniform(4, 22), -0.15, 0.45,
                        hx(sx["rose"][0]), hx(sx["rose"][1]), 3, 2, rng)
                put(b, r + rng.uniform(-0.08, 0.08), am + da(rng.uniform(-0.09, 0.09)), dz=-0.002)
        r += rng.uniform(0.115, 0.14)
        k += 1
    return out


def build(variant, a0, a1, ri, ro, seed=311, flat=True):
    """返回 (踏步本地系的 B（z=0 是玻璃顶面）, 摊平到图集格子里的 B 或 None)。"""
    rng = random.Random(seed + 97 * variant)
    bd3, bd2 = F.B(), (F.B() if flat else None)
    for it, r, a, rot, dz in _items(rng, variant, a0, a1, ri, ro):
        ar = math.radians(a)
        z = -0.0285 + dz + rng.uniform(-0.0015, 0.0015)
        tilt = F.Rx(rng.uniform(-6, 6)) @ F.Ry(rng.uniform(-6, 6))
        bd3.merge(it, T(r * math.cos(ar), r * math.sin(ar), z) @ Rz(a) @ tilt @ Rz(rot))
        if flat:
            bd2.merge(it, T(r - ri, r * ar, dz) @ tilt @ Rz(rot))
    return bd3, bd2


def atlases(flats, mat, out_color, out_shadow):
    """flats：12 个摊平的 B。正上方拍成 2 列 × 6 行；出两张：花+影（网页用）、只有影（高精版下层玻璃用）。"""
    sc = bpy.data.scenes.new("_inlay")
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 32
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    wd = bpy.data.worlds.new("_inlay_w")
    bg = wd.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.92, 0.93, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.6
    sc.world = wd
    sun = bpy.data.objects.new("_inlay_sun", bpy.data.lights.new("_inlay_sun", "SUN"))
    sun.data.energy = 2.0
    sun.rotation_euler = (math.radians(38), math.radians(30), 0)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("_inlay_cam", bpy.data.cameras.new("_inlay_cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.8
    cam.location = (0.9, 0.3, 3.0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = TW, TH
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    atlas = np.zeros((TH * 6, TW * 2, 4), np.float32)
    tmp = out_color + ".tmp.png"
    for t, b in enumerate(flats):
        ob = bpy.data.objects.new("_inlay_o", b.mesh("_inlay_me", mat))
        sc.collection.objects.link(ob)
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True, scene=sc.name)
        img = bpy.data.images.load(tmp, check_existing=False)
        px = np.empty(TW * TH * 4, np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        row, col = t // 2, t % 2
        atlas[row * TH:(row + 1) * TH, col * TW:(col + 1) * TW] = px.reshape(TH, TW, 4)
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    os.remove(tmp)
    bpy.data.scenes.remove(sc)
    rgb, al = atlas[..., :3], atlas[..., 3]
    s = np.roll(al, (-9, 9), (0, 1))
    for _ in range(3):
        for ax in (0, 1):
            s = sum(np.roll(s, d, ax) for d in range(-4, 5)) / 9.0
    s = np.clip(s * 0.8, 0, 0.64)
    shade = np.array((0.09, 0.11, 0.09), np.float32)
    oa = al + s * (1 - al)
    oc = (rgb * al[..., None] + shade[None, None, :] * (s * (1 - al))[..., None]) / np.maximum(oa, 1e-4)[..., None]
    oc = np.where(oa[..., None] > 0.02, oc, np.array((0.55, 0.55, 0.45), np.float32))
    color = PT.save_png(np.dstack([oc, oa]).astype(np.float32), "ATR_压花图集", out_color)
    sh = np.dstack([np.broadcast_to(shade, rgb.shape), s]).astype(np.float32)
    shadow = PT.save_png(sh, "ATR_压花影", out_shadow)
    return color, shadow

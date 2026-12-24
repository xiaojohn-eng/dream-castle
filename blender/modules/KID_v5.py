# -*- coding: utf-8 -*-
"""KID_v5.py —— 圆明园房第 5 版的新东西（由 KID.py 调用）：长卷墙、和玺梁、黄琉璃檐和斗拱、汉白玉云纹栏板、
菱花格、大水法石拱和十二兽首水钟、盘金地毯、锦被和枕、蟠龙柱、井口天花、更多玩偶和细毛、网页档料子贴图。
颜色不用绿色系。安全：栏顶高、竖杆净距照旧或更密（≤0.09）；不加能踩着往上爬的件。"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

G = None
HAIR_HEX = {}
SCW, SC_Z0, SC_Z1 = 9.36, 5.90, 8.24


def bind(g):
    global G
    G = g


def low():
    return G["LOW"]


def tp(name):
    return os.path.join(G["ROOT"], "blender", "out", "KID_tex", name)


def V(*a):
    return Vector(a)


# =========================================================================== 材质（颜色 + 法线 + 粗糙度）
def _img(name, noncolor=False):
    if low():                       # 手机档：颜色图减半
        base, ext = os.path.splitext(name)
        if os.path.exists(tp(base + "_m" + ext)):
            name = base + "_m" + ext
    im = bpy.data.images.load(tp(name), check_existing=True)
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    return im


def _texnode(nt, im, scale):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = im
    if scale and tuple(scale) != (1.0, 1.0):
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale[0], scale[1], 1.0)
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    return t


def dress(m, color=None, cscale=None, tint=None, normal=None, nscale=None, nstr=1.0, orm=None, oscale=None,
          alpha=False):
    """给一个 Principled 材质接上颜色图（可乘底色）、法线图、粗糙度/金属度图。手机档不带法线、粗糙度。"""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for sock in ("Base Color", "Roughness", "Metallic", "Normal"):
        for l in list(b.inputs[sock].links):
            nt.links.remove(l)
    if color:
        t = _texnode(nt, _img(color), cscale)
        out = t.outputs["Color"]
        if tint is not None:
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
            mx.inputs["Factor"].default_value = 1.0
            nt.links.new(out, mx.inputs[6])
            mx.inputs[7].default_value = tint
            out = mx.outputs[2]
        nt.links.new(out, b.inputs["Base Color"])
        if alpha:
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.5
            nt.links.new(t.outputs["Alpha"], gt.inputs[0])
            nt.links.new(gt.outputs[0], b.inputs["Alpha"])
    if normal and not low():
        t = _texnode(nt, _img(normal, True), nscale)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstr
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if orm and not low():
        t = _texnode(nt, _img(orm, True), oscale)
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sp.inputs["Color"])
        nt.links.new(sp.outputs["Green"], b.inputs["Roughness"])
        nt.links.new(sp.outputs["Blue"], b.inputs["Metallic"])
    return m


def new_mat(name, rough=0.5, metal=0.0, coat=0.0, sheen=0.0, **kw):
    m = bpy.data.materials.new(name)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Sheen Weight"].default_value = sheen
    if sheen:
        b.inputs["Sheen Tint"].default_value = (0.09, 0.08, 0.09, 1.0)
    return dress(m, **kw) if kw else m


def mats():
    M, mat = G["M"], G["mat"]
    HAIR_HEX.clear()
    M["长卷"] = new_mat("KID5_长卷画", 0.66, color="v6_长卷.jpg", normal="v5_法_织.png", nscale=(36, 9), nstr=0.35,
                      orm="v6_长卷_orm.jpg")
    M["和玺"] = new_mat("KID5_和玺彩画", 0.45, coat=0.25, color="v5_和玺.jpg", normal="v5_法_漆.png", nscale=(4, 0.6),
                      nstr=0.35, orm="v5_和玺_orm.jpg")
    M["天花5"] = new_mat("KID5_龙纹天花", 0.55, color="v5_天花.jpg", normal="v5_法_漆.png", nstr=0.4, orm="v5_天花_orm.jpg")
    M["圆光5"] = new_mat("KID5_藻井团龙", 0.5, color="v5_圆光.jpg", normal="v5_法_漆.png", nstr=0.4, orm="v5_圆光_orm.jpg")
    M["红毯"] = new_mat("KID6_引路红毯", 0.93, sheen=0.2, color="v5_素色.jpg", tint=G["mat"].hex2lin("#9E1E1C"), normal="v5_毛_法线.png", nscale=(3, 3), nstr=0.6)
    M["地毯5"] = new_mat("KID5_盘金地毯", 0.93, sheen=0.0, color="v5_地毯.jpg", normal="v5_毛_法线.png", nscale=(9, 12),
                       nstr=0.9, orm="v5_地毯_orm.jpg")
    M["锦被"] = new_mat("KID5_群青锦缎被面", 0.55, sheen=0.0, color="v5_锦被.jpg", normal="v5_法_织.png", nscale=(16, 12),
                      nstr=0.6, orm="v5_锦被_orm.jpg")
    M["菱花"] = new_mat("KID5_三交六椀菱花", 0.3, coat=0.4, color="v5_菱花.png", alpha=True)
    M["栏板"] = new_mat("KID5_云纹白玉", 0.34, coat=0.15, color="v5_云纹栏板.jpg", normal="v5_云纹栏板_法线.png", nstr=1.0,
                      orm="v5_糙_石.jpg")
    M["白玉"] = new_mat("KID5_汉白玉石", 0.34, coat=0.15, color="v5_汉白玉.jpg", normal="v5_法_石.png", nstr=0.5,
                      orm="v5_糙_石.jpg")
    M["琉璃"] = new_mat("KID5_黄琉璃", 0.2, coat=0.35, color="v6_琉璃.jpg", cscale=(2.5, 2.5), normal="v5_法_漆.png",
                      nscale=(3, 3), nstr=0.6, orm="v5_糙_瓦.jpg", oscale=(3, 3))
    M["蟠龙"] = new_mat("KID5_蟠龙柱", 0.26, coat=0.5, color="v6_蟠龙.jpg", normal="v5_法_漆.png", nscale=(2, 5), nstr=0.35,
                      orm="v6_蟠龙_orm.jpg")
    M["图纸"] = new_mat("KID5_图纸", 0.82, color="v5_图纸.jpg", normal="v5_法_灰泥.png", nscale=(2, 1.5), nstr=0.25,
                      orm="v5_糙_泥.jpg")
    M["布标"] = new_mat("KID5_布标", 0.8, color="v5_布标.jpg", normal="v5_法_织.png", nstr=0.5, orm="v5_糙_布.jpg")
    M["花梨"] = new_mat("KID5_花梨木", 0.38, coat=0.25, color="v6_花梨.jpg", cscale=(1 / 0.9, 1 / 0.9),
                      normal="v6_花梨_法线.png", nscale=(1 / 0.9, 1 / 0.9), nstr=0.5, orm="v6_花梨_orm.jpg",
                      oscale=(1 / 0.9, 1 / 0.9))
    M["木"] = M["花梨"]            # 柜子、墙裙、平台：原来的深胡桃换成亮一档的花梨
    M["金砖"] = new_mat("KID5_金砖地面", 0.3, coat=0.12, color="v5_金砖.jpg", cscale=(1 / 1.2, 1 / 1.2),
                      normal="v5_金砖_法线.png", nscale=(1 / 1.2, 1 / 1.2), nstr=0.8, orm="v5_金砖_orm.jpg",
                      oscale=(1 / 1.2, 1 / 1.2))
    M["水"] = new_mat("KID5_水钟的水", 0.2)
    b = next(n for n in M["水"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = mat.hex2lin("#1D5C96")
    b.inputs["Alpha"].default_value = 0.86
    b.inputs["Specular IOR Level"].default_value = 0.25
    if hasattr(M["水"], "surface_render_method"):
        M["水"].surface_render_method = "BLENDED"
    dress(M["水"], normal="v5_法_漆.png", nscale=(2.5, 2.5), nstr=0.35)
    M["水花"] = new_mat("KID6_水花", 0.15)
    b = next(n for n in M["水花"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = mat.hex2lin("#C6E2FA")
    b.inputs["Alpha"].default_value = 0.42
    if hasattr(M["水花"], "surface_render_method"):
        M["水花"].surface_render_method = "BLENDED"
    M["兽铜"] = mat.paint("#80501F", 0.36, name="KID5_兽首铜", metallic=1.0)
    M["兽金"] = mat.paint("#D9A84E", 0.28, name="KID5_兽首亮铜", metallic=1.0)
    M["风化石"] = new_mat("KID6_风化汉白玉", 0.8, color="v6_风化石.jpg", cscale=(1.6, 1.6), normal="v6_风化石_法线.png",
                        nscale=(1.6, 1.6), nstr=0.9, orm="v5_糙_泥.jpg", oscale=(2, 2))
    M["月帘"] = mat.paint("#B8362A", 0.6, name="KID5_朱红绸帘")
    for k, h in (("笔红", "#C8322A"), ("笔蓝", "#2F55B0"), ("笔黄", "#E8B030"), ("笔橙", "#E47A2A"), ("笔粉", "#E283A0"),
                 ("纸", "#F4EEDD"), ("果红", "#B22A20"), ("果肉", "#F2E2B4")):
        M[k] = mat.paint(h, 0.45, name="KID5_" + k)


def plush_mat(key, hexc, sheen_hex=None):
    """短毛绒：不反光（粗糙 0.95、高光压低）、绒面微光、毛绒法线、灰度绒色图乘底色。"""
    nm = "KID_毛绒_" + key
    HAIR_HEX[nm] = hexc
    if nm in bpy.data.materials:
        return bpy.data.materials[nm]
    m = new_mat(nm, 0.95, sheen=0.35)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Specular IOR Level"].default_value = 0.12
    b.inputs["Sheen Roughness"].default_value = 0.55
    lin = G["mat"].hex2lin(hexc)
    b.inputs["Sheen Tint"].default_value = tuple(min(1.0, c * 1.4 + 0.12) for c in lin[:3]) + (1.0,)
    return dress(m, color="v5_毛色.jpg", cscale=(5, 5), tint=lin, normal="v5_毛_法线.png", nscale=(6, 6), nstr=1.0,
                 orm="v5_糙_毛.jpg", oscale=(4, 4))


# =========================================================================== 网格小工具
def lathe(mb, c, prof, m, seg=8, sy=1.0):
    """绕竖轴回转面，prof = [(半径, 高)...]（相对 c）。"""
    rings = []
    for r, z in prof:
        rings.append([mb.bm.verts.new((c[0] + r * math.cos(2 * math.pi * k / seg), c[1] + r * sy * math.sin(2 * math.pi * k / seg),
                                       c[2] + z)) for k in range(seg)])
    verts = [v for ring in rings for v in ring]
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            mb.bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        mb.bm.faces.new(list(reversed(ring)) if flip else ring)
    mb.bm.normal_update()
    mb._finish_geom(verts, m)


def uvquad(mb, pts, uvs, m):
    mb.quad(pts, None, m, uvs=uvs)


def tube(mb, pts, r, m, seg=4):
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        d = (Vector(pts[min(len(pts) - 1, i + 1)]) - Vector(pts[max(0, i - 1)])).normalized()
        a = d.orthogonal().normalized()
        b = d.cross(a)
        rings.append([mb.bm.verts.new(p + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * r) for k in range(seg)])
    verts = [v for ring in rings for v in ring]
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            mb.bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    mb.bm.normal_update()
    mb._finish_geom(verts, m)


def facing(face):
    """站在屋里看这面墙：u 往右增。返回 +1 / -1（沿 d 是不是往右）。"""
    right = (-Vector((face["n"].x, face["n"].y, 0))).cross(Vector((0, 0, 1)))
    return 1 if right.x * face["d"].x + right.y * face["d"].y > 0 else -1


# =========================================================================== 和玺梁
def frieze_quads(mb, face, s0, s1, z0, z1, off, unit):
    """彩画带：金龙和玺，2.4 m 一个循环（按世界位置接得上）。"""
    a, d, n = face["a"], face["d"], face["n"]
    wpt = G["wpt"]
    sg = facing(face)
    base = (a.x * d.x + a.y * d.y)
    step = 2.4 if abs(z1 - G["ZC"]) < 0.01 else max(0.8, (z1 - z0) * 7.0)      # 窄带按高度缩花纹，龙不拉扁
    s = s0
    while s < s1 - 0.005:
        e = min(s1, s + step)
        u0, u1 = sg * (base + s) / step, sg * (base + e) / step
        if sg > 0:
            pts = [wpt(a, d, n, s, off, z0), wpt(a, d, n, e, off, z0), wpt(a, d, n, e, off, z1), wpt(a, d, n, s, off, z1)]
        else:
            pts = [wpt(a, d, n, e, off, z0), wpt(a, d, n, s, off, z0), wpt(a, d, n, s, off, z1), wpt(a, d, n, e, off, z1)]
            u0, u1 = u1, u0
        v0 = max(0.0, (z0 - (G["ZC"] - 0.45)) / 0.45) if abs(z1 - G["ZC"]) < 0.01 else 0.0
        uvquad(mb, pts, [(u0, v0), (u1, v0), (u1, 1.0), (u0, 1.0)], G["M"]["和玺"])
        s = e


# =========================================================================== 长卷墙
def scroll_walls(rid):
    MB, M, wpt = G["MB"], G["M"], G["wpt"]
    faces, _ = G["room_faces"](rid)
    mb = MB()
    order = list(range(len(faces)))
    if facing(faces[0]) < 0:
        order.reverse()
    off = 0.0 if rid == G["ROOM"] else 3.1
    for i in order:
        f = faces[i]
        a, d, n, L = f["a"], f["d"], f["n"], f["L"]
        sg = facing(f)

        def uv(s, z):
            return ((off + (s if sg > 0 else L - s)) / SCW, (z - SC_Z0) / (SC_Z1 - SC_Z0))
        rounds = [o for o in f["ops"] if o["shape"] == "round"]
        if rounds:
            sc, zc, R = rounds[0]["s"], G["ZS"] + 1.0, 1.215
            a0 = math.asin((SC_Z0 - zc) / R)
            hole = [(sc + R * math.cos(t), zc + R * math.sin(t)) for t in [math.pi - a0 + (a0 - (math.pi - a0)) * k / 32 for k in range(33)]]
            poly = [(0.0, SC_Z0)] + hole + [(L, SC_Z0), (L, SC_Z1), (0.0, SC_Z1)]
            vs = [mb.bm.verts.new(wpt(a, d, n, s, 0.0215, z)) for s, z in poly]
            fc = mb.bm.faces.new(vs)
            mb.bm.normal_update()
            if fc.normal.dot(Vector((n.x, n.y, 0))) < 0:
                fc.normal_flip()
            fc.material_index = mb.mi(M["长卷"])
            for lp in fc.loops:
                s = (lp.vert.co.x - a.x) * d.x + (lp.vert.co.y - a.y) * d.y
                lp[mb.uv].uv = uv(s, lp.vert.co.z)
        else:
            for (s0, s1, z0, z1) in G["free_rects"](f, SC_Z0, SC_Z1, pad=0.03):
                p = [wpt(a, d, n, s0, 0.0215, z0), wpt(a, d, n, s1, 0.0215, z0), wpt(a, d, n, s1, 0.0215, z1), wpt(a, d, n, s0, 0.0215, z1)]
                u = [uv(s0, z0), uv(s1, z0), uv(s1, z1), uv(s0, z1)]
                if (p[1] - p[0]).cross(p[3] - p[0]).dot(Vector((n.x, n.y, 0))) < 0:
                    p = [p[1], p[0], p[3], p[2]]
                    u = [u[1], u[0], u[3], u[2]]
                uvquad(mb, p, u, M["长卷"])
        for z0, z1, o1, m in ((SC_Z0 - 0.045, SC_Z0, 0.040, M["朱红"]), (SC_Z0 - 0.006, SC_Z0 + 0.008, 0.044, M["金"]),
                              (SC_Z1, SC_Z1 + 0.055, 0.040, M["朱红"]), (SC_Z1 - 0.008, SC_Z1 + 0.006, 0.044, M["金"])):
            if low() and (m is M["金"] or rid != G["ROOM"]):
                continue
            for (s0, s1, za, zb) in G["free_rects"](f, z0, z1):
                if zb - za > 0.004:
                    G["rect_box"](mb, f, s0, s1, 0.02, o1, za, zb, m)
        off += L
    mb.obj("KID_长卷画_" + rid, role="wall_mounted", room=rid, label_zh="山水楼阁长卷（圆明园四十景样子）", clickable=True)


# =========================================================================== 汉白玉云纹栏板
def marble_rail(mb, p0, p1, z0, top):
    """地栿 + 望柱（云头）+ 云纹实心栏板（到 z0+0.46）+ 净瓶（净距 ≤0.085）+ 寻杖扶手（顶 = top，和旧版同高）。"""
    M, MB = G["M"], G["MB"]
    V2 = G["V2"]
    p0, p1 = V2(p0), V2(p1)
    d = p1 - p0
    L = d.length
    d.normalize()
    n = Vector((-d.y, d.x))
    ang = math.degrees(math.atan2(d.y, d.x))
    mid = (p0 + p1) / 2
    w = M["白玉"]
    see = abs(p0.y - G["PY"][2]) < 0.01 and abs(p1.y - G["PY"][2]) < 0.01          # 朝门的北面：透空
    mb.box((mid.x, mid.y, z0 + 0.03), (L, 0.085, 0.06), ang, w)
    mb.box((mid.x, mid.y, top - 0.035), (L + 0.04, 0.085, 0.07), ang, w)
    mb.box((mid.x, mid.y, top - 0.078), (L, 0.05, 0.016), ang, M["金"])
    k = max(1, int(math.ceil(L / 0.95)))
    seg = L / k
    for i in range(k + 1):
        q = p0 + d * min(L - 0.045, max(0.045, seg * i))
        mb.box((q.x, q.y, (z0 + top + 0.02) / 2), (0.09, 0.092, top + 0.02 - z0), ang, w)
        lathe(mb, (q.x, q.y, top + 0.02), [(0.036, 0), (0.024, 0.025), (0.05, 0.06), (0.052, 0.095), (0.034, 0.125), (0.012, 0.15)], w,
              seg=8 if low() else 12)
        if i == k:
            break
        sa, sb = seg * i + 0.09, seg * (i + 1) - 0.09
        if i == 0:
            sa = 0.09
        if sb - sa < 0.05:
            continue
        qa, qb = p0 + d * sa, p0 + d * sb
        qm = (qa + qb) / 2
        zlo, zhi = z0 + 0.06, z0 + 0.46
        if see:
            span = seg * (i + 1) - seg * i - 0.09
            nv = max(1, int(math.ceil(span / 0.105)) - 1)
            h = (top - 0.085) - zlo
            for j in range(nv):
                q = p0 + d * (seg * i + 0.045 + span * (j + 1) / (nv + 1))
                lathe(mb, (q.x, q.y, zlo), [(0.022, 0), (0.03, h * 0.2), (0.017, h * 0.5), (0.017, h * 0.78), (0.026, h)], w, seg=6)
            continue
        mb.box((qm.x, qm.y, (zlo + zhi) / 2), (sb - sa, 0.05, zhi - zlo), ang, w)
        for side in (1, -1):
            o = n * (0.0265 * side)
            a_, b_ = (qa, qb) if side < 0 else (qb, qa)
            uvquad(mb, [(a_.x + o.x, a_.y + o.y, zlo), (b_.x + o.x, b_.y + o.y, zlo), (b_.x + o.x, b_.y + o.y, zhi),
                        (a_.x + o.x, a_.y + o.y, zhi)], [(0, 0), (1, 0), (1, 1), (0, 1)], M["栏板"])
        mb.box((qm.x, qm.y, zhi + 0.008), (sb - sa, 0.066, 0.016), ang, w)
        h = (top - 0.085) - (zhi + 0.016)
        span = seg * (i + 1) - seg * i - 0.09
        nv = max(1, int(math.ceil(span / 0.105)) - 1)
        for j in range(nv):
            s = seg * i + 0.045 + span * (j + 1) / (nv + 1)
            q = p0 + d * s
            lathe(mb, (q.x, q.y, zhi + 0.016), [(0.022, 0), (0.031, h * 0.24), (0.018, h * 0.52), (0.016, h * 0.74), (0.026, h)], w,
                  seg=6)


# =========================================================================== 黄琉璃瓦小檐 + 斗拱
def _tile(mb, p_in, p_out, t, r=0.040):
    """一垄筒瓦：半圆截面从里坡到檐口，檐口一个圆瓦当。t = 沿檐方向。"""
    M = G["M"]
    a = (p_out - p_in).normalized()
    side = Vector((t.x, t.y, 0)).normalized()
    up = side.cross(a)
    if up.z < 0:
        up = -up
    n = 3 if low() else 5
    rings = []
    for p in (p_in, p_out):
        rings.append([mb.bm.verts.new(p + side * (r * math.cos(math.pi * k / (n - 1))) + up * (r * math.sin(math.pi * k / (n - 1)))) for k in range(n)])
    verts = rings[0] + rings[1]
    for k in range(n - 1):
        mb.bm.faces.new((rings[0][k], rings[0][k + 1], rings[1][k + 1], rings[1][k]))
    mb.bm.normal_update()
    mb._finish_geom(verts, M["琉璃"])
    m = 6 if low() else 10
    c = p_out + up * 0.01
    rd = r * 1.3
    disc = [mb.bm.verts.new(c + side * (rd * math.cos(2 * math.pi * k / m)) + up * (rd * math.sin(2 * math.pi * k / m))) for k in range(m)]
    mb.bm.faces.new(disc)
    mb.bm.normal_update()
    mb._finish_geom(disc, M["琉璃"])
    if not low():
        lathe_dot = [mb.bm.verts.new(c + a * 0.004 + side * (r * 0.42 * math.cos(2 * math.pi * k / 6)) + up * (r * 0.42 * math.sin(2 * math.pi * k / 6))) for k in range(6)]
        mb.bm.faces.new(lathe_dot)
        mb.bm.normal_update()
        mb._finish_geom(lathe_dot, M["金"])


def _eave_side(mb, p0, p1, nrm, z_in=8.73, z_out=8.37, depth=0.47, upturn=0.09):
    M = G["M"]
    p0, p1, nrm = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0)), Vector((nrm[0], nrm[1], 0))
    d = p1 - p0
    L = d.length
    d.normalize()
    ang = math.degrees(math.atan2(d.y, d.x))

    def lift(s):
        k = max(0.0, (abs(s - L / 2) / (L / 2) - 0.68) / 0.32)
        return upturn * k * k

    def P(s, out, under=0.0):
        f = out / depth
        lf = lift(s)
        return p0 + d * s + nrm * out + Vector((0, 0, z_in + lf * 0.3 + (z_out + lf - z_in - lf * 0.3) * f - under))
    nt = int(round(L / (0.34 if low() else 0.155)))
    for i in range(nt):
        s = L * (i + 0.5) / nt
        _tile(mb, P(s, 0.0), P(s, depth), d, 0.072 if low() else 0.05)
    ns = max(6, nt // (2 if low() else 3))
    for i in range(ns):
        sa, sb = L * i / ns, L * (i + 1) / ns
        for under, m, flip in ((0.004, M["琉璃"], False), (0.032, M["朱红"], True)):
            q = [P(sa, 0, under), P(sb, 0, under), P(sb, depth - 0.008, under), P(sa, depth - 0.008, under)]
            vs = [mb.bm.verts.new(v) for v in q]
            f = mb.bm.faces.new(vs)
            mb.bm.normal_update()
            if (f.normal.z > 0) == flip:
                f.normal_flip()
            mb._finish_geom(vs, m)
        # 檐口一道黄连檐（从下面看是一整条黄）
        q = [P(sa, depth - 0.006, 0.075), P(sb, depth - 0.006, 0.075), P(sb, depth - 0.006, -0.048), P(sa, depth - 0.006, -0.048)]
        vs = [mb.bm.verts.new(v) for v in q]
        f = mb.bm.faces.new(vs)
        mb.bm.normal_update()
        if f.normal.dot(nrm) < 0:
            f.normal_flip()
        mb._finish_geom(vs, M["琉璃"])
        if low():
            continue
        qa, qb = P(sa, depth - 0.003, 0.078), P(sb, depth - 0.003, 0.078)
        mb.seg(qa, qb, 0.012, 0.016, M["金"])
        mb.seg(P(sa, 0.035, -0.02), P(sb, 0.035, -0.02), 0.07, 0.075, M["琉璃"])
    if not low():
        for i in range(nt + 1):
            s = min(L - 0.02, max(0.02, L * i / nt))
            c = P(s, depth - 0.008, 0.008)
            c = c + nrm * 0.012
            vs = [mb.bm.verts.new(c + d * u + Vector((0, 0, w))) for u, w in
                  ((-0.05, 0.0), (-0.042, -0.05), (-0.018, -0.062), (0.0, -0.096), (0.018, -0.062), (0.042, -0.05), (0.05, 0.0))]
            f = mb.bm.faces.new(vs)
            mb.bm.normal_update()
            if f.normal.dot(nrm) < 0:
                f.normal_flip()
            mb._finish_geom(vs, M["琉璃"])
            q = P(s, depth - 0.07, 0.052)
            mb.box(q, (0.036, 0.05, 0.036), ang, M["石青"])
            mb.box(q + nrm * 0.027, (0.022, 0.006, 0.022), ang, M["金"])


def _beast(mb, p, f):
    """脊上蹲着的琉璃小兽。"""
    M = G["M"]
    m = M["琉璃"]
    up = Vector((0, 0, 1))
    side = f.cross(up)
    mb.sphere(p + up * 0.026, 0.03, m, 10, 7, (1, 1, 1.05))
    h = p + up * 0.07 + f * 0.018
    mb.sphere(h, 0.022, m, 10, 7)
    mb.sphere(h + f * 0.022 - up * 0.006, 0.012, m, 8, 5)
    if low():
        return
    for s_ in (-1, 1):
        _horn(mb, [h + side * s_ * 0.012 + up * 0.012, h + side * s_ * 0.022 + up * 0.04], [0.008, 0.001], m, 5)
        mb.sphere(p + f * 0.028 + side * s_ * 0.016 + up * 0.006, 0.01, m, 6, 4)
        mb.sphere(h + f * 0.018 + side * s_ * 0.009 + up * 0.006, 0.0045, M["眼"], 6, 4)
    _horn(mb, [p - f * 0.026 + up * 0.02, p - f * 0.048 + up * 0.055, p - f * 0.03 + up * 0.082], [0.012, 0.008, 0.001], m, 5)


def _corner(mb, c, n1, n2):
    """转角：扇形瓦 + 戗脊（尖上翘）+ 脊上三只小兽。"""
    M = G["M"]
    c, n1, n2 = Vector((c[0], c[1], 0)), Vector((n1[0], n1[1], 0)), Vector((n2[0], n2[1], 0))
    for k in range(1, 6):
        a = math.pi / 2 * k / 6
        dr = n1 * math.cos(a) + n2 * math.sin(a)
        ln = 0.36 / max(math.cos(a), math.sin(a))
        lf = 0.09 * (1 - abs(a - math.pi / 4) / (math.pi / 4)) * 0.5 + 0.09
        _tile(mb, c + dr * 0.02 + Vector((0, 0, 8.727)), c + dr * ln + Vector((0, 0, 8.37 + lf)), Vector((-dr.y, dr.x, 0)), 0.05)
    diag = (n1 + n2).normalized()
    ps = [c + Vector((0, 0, 8.715)), c + diag * 0.27 + Vector((0, 0, 8.60)), c + diag * 0.50 + Vector((0, 0, 8.555)),
          c + diag * 0.61 + Vector((0, 0, 8.63))]
    for a_, b_, w in zip(ps[:-1], ps[1:], (0.085, 0.07, 0.048)):
        mb.seg(a_, b_, w, w, M["琉璃"])
    mb.sphere(ps[-1], 0.035, M["金"], 8, 6)
    for t, z in ((0.22, 8.655), (0.34, 8.615), (0.46, 8.597)):
        _beast(mb, c + diag * t + Vector((0, 0, z)), diag)


def _dougong(mb, p, nrm, t, k):
    M = G["M"]
    ang = math.degrees(math.atan2(t.y, t.x))
    c1, c2 = (M["群青"], M["石青"]) if k % 2 else (M["石青"], M["群青"])

    def bx(s, out, z, w, dp, h, m):
        q = p + t * s + nrm * out
        mb.box((q.x, q.y, z + h / 2), (w, dp, h), ang, m)
    bx(0, 0.032, 8.418, 0.085, 0.065, 0.042, c1)
    bx(0, 0.085, 8.460, 0.036, 0.17, 0.036, c2)
    bx(0, 0.028, 8.460, 0.21, 0.036, 0.036, c2)
    if low():
        return
    bx(0, 0.150, 8.522, 0.25, 0.034, 0.034, c1)
    bx(0, 0.150, 8.515, 0.25, 0.040, 0.008, M["金"])
    for s in (-0.085, 0.085):
        bx(s, 0.028, 8.496, 0.044, 0.044, 0.026, M["金"])
    for s in (-0.10, 0, 0.10):
        bx(s, 0.150, 8.556, 0.044, 0.044, 0.024, M["金"])
    bx(0, 0.150, 8.496, 0.046, 0.046, 0.026, M["金"])


def canopy():
    """小楼阁顶上：东、北、南三面黄琉璃瓦小檐 + 斗拱；床顶下面一层龙纹天花和团龙藻井。"""
    MB, M = G["MB"], G["M"]
    PX_E, PX_W, PY = G["PX_E"], G["PX_W"], G["PY"]
    xf, yn, ys = PX_E + 0.062, PY[2] + 0.062, PY[0] - 0.062
    mb = MB()
    _eave_side(mb, (xf, ys), (xf, yn), (1, 0))
    _eave_side(mb, (PX_W - 0.06, yn), (xf, yn), (0, 1))
    _eave_side(mb, (PX_W - 0.06, ys), (xf, ys), (0, -1))
    _corner(mb, (xf, yn), (1, 0), (0, 1))
    _corner(mb, (xf, ys), (0, -1), (1, 0))
    mb.obj("KID_楼阁_琉璃檐", role="trim", room=G["ROOM"], label_zh="黄琉璃瓦小檐", clickable=True)
    mb = MB()
    k = 0
    for (a, b, nr) in (((xf, ys), (xf, yn), (1, 0)), ((PX_W - 0.06, yn), (xf, yn), (0, 1)), ((PX_W - 0.06, ys), (xf, ys), (0, -1))):
        a, b, nr = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0)), Vector((nr[0], nr[1], 0))
        d = (b - a)
        L = d.length
        d.normalize()
        cnt = int(L / (0.8 if low() else 0.46))
        for i in range(cnt):
            _dougong(mb, a + d * (L * (i + 0.5) / cnt), nr, d, k)
            k += 1
    mb.obj("KID_楼阁_斗拱", role="trim", room=G["ROOM"], label_zh="斗拱")
    mb = MB()
    x0, x1, y0, y1, z = 16.14, PX_E - 0.06, PY[0] + 0.06, PY[2] - 0.06, 8.60
    c = 0.6
    uvquad(mb, [(x0, y1, z), (x1, y1, z), (x1, y0, z), (x0, y0, z)],
           [(0, (y1 - y0) / c), ((x1 - x0) / c, (y1 - y0) / c), ((x1 - x0) / c, 0), (0, 0)], M["天花5"])
    for i in range(0 if low() else int((x1 - x0) / c) + 1):
        mb.box((x0 + i * c, (y0 + y1) / 2, z - 0.008), (0.03, y1 - y0, 0.016), 0, M["金"])
    for j in range(0 if low() else int((y1 - y0) / c) + 1):
        mb.box(((x0 + x1) / 2, y0 + j * c, z - 0.008), (x1 - x0, 0.03, 0.016), 0, M["金"])
    cx, cy, R, m = 17.52, 8.22, 0.46, 24
    vs = [mb.bm.verts.new((cx + R * math.cos(-2 * math.pi * k / m), cy + R * math.sin(-2 * math.pi * k / m), z - 0.02)) for k in range(m)]
    f = mb.bm.faces.new(vs)
    f.material_index = mb.mi(M["圆光5"])
    for lp in f.loops:
        lp[mb.uv].uv = (0.5 + (lp.vert.co.x - cx) / (2 * R), 0.5 + (lp.vert.co.y - cy) / (2 * R))
    for k in range(m):
        a0, a1 = 2 * math.pi * k / m, 2 * math.pi * (k + 1) / m
        mb.seg((cx + R * math.cos(a0), cy + R * math.sin(a0), z - 0.022), (cx + R * math.cos(a1), cy + R * math.sin(a1), z - 0.022), 0.028, 0.028, M["金"])
    mb.obj("KID_楼阁_床顶藻井", role="ceiling", room=G["ROOM"], label_zh="床顶龙纹藻井")


def dragon_posts(posts, columns):
    """柱子套一层蟠龙彩画皮（朱红地金龙）。"""
    MB, M = G["MB"], G["M"]
    mb = MB()
    seg = 36
    for (x, y, r, z0, z1) in [(p[0], p[1], 0.0766) + (tuple(p[2:]) or (G["Z0"] + 0.075, 8.29)) for p in posts] + \
                             [(px, py, 0.1166, G["Z0"] + 0.085, 8.29) for px, py in columns]:
        th = 2 * math.pi * r * 1400 / 512
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            # 龙脸（贴图正中）朝：床柱朝东北（进门看得见），北墙柱朝南，南柱朝北
            front = 0.25 * math.pi if r < 0.1 else (-0.5 * math.pi if y > 7 else 0.5 * math.pi)
            u0 = k / seg + 0.5 - front / (2 * math.pi)
            u1 = u0 + 1 / seg
            uvquad(mb, [(x + r * math.cos(a0), y + r * math.sin(a0), z0), (x + r * math.cos(a1), y + r * math.sin(a1), z0),
                        (x + r * math.cos(a1), y + r * math.sin(a1), z1), (x + r * math.cos(a0), y + r * math.sin(a0), z1)],
                   [(u0, 0), (u1, 0), (u1, (z1 - z0) / th), (u0, (z1 - z0) / th)], M["蟠龙"])
    bmesh.ops.remove_doubles(mb.bm, verts=mb.bm.verts, dist=0.0004)
    mb.obj("KID_蟠龙柱皮", smooth=True, role="trim", room=G["ROOM"], label_zh="蟠龙金柱")


# =========================================================================== 菱花格扇
def linghua_panel(name, w, h, seed, frame_m, bar_m, solid_low=0.0, depth=0.03):
    """三交六椀菱花一扇（原点左下）：朱红边框 + 金线 + 前后两层菱花（看得见厚度）+ 可带裙板。"""
    MB, M = G["MB"], G["M"]
    mb = MB()
    fw = min(0.045, w * 0.22)
    for c, s in (((w / 2, 0, fw / 2), (w, depth, fw)), ((w / 2, 0, h - fw / 2), (w, depth, fw)),
                 ((fw / 2, 0, h / 2), (fw, depth, h - 2 * fw)), ((w - fw / 2, 0, h / 2), (fw, depth, h - 2 * fw))):
        mb.box(c, s, 0, frame_m)
    z_l = fw
    if solid_low > 0:
        mb.box((w / 2, 0, solid_low), (w - 2 * fw, depth, fw), 0, frame_m)
        mb.box((w / 2, 0, (fw + solid_low) / 2), (w - 2 * fw, depth * 0.5, solid_low - fw), 0, frame_m)
        for s in (1, -1):
            y = s * (depth * 0.25 + 0.003)
            x0, x1, z0, z1 = fw + 0.04, w - fw - 0.04, fw + 0.04, solid_low - 0.06
            a, b = (x0, x1) if s < 0 else (x1, x0)
            uvquad(mb, [(a, y, z0), (b, y, z0), (b, y, z1), (a, y, z1)], [(0.2, 0), (0.8, 0), (0.8, 1), (0.2, 1)], M["蟠龙"])
            for za, zb, xa, xb in ((z0 - 0.012, z0, x0 - 0.012, x1 + 0.012), (z1, z1 + 0.012, x0 - 0.012, x1 + 0.012),
                                   (z0, z1, x0 - 0.012, x0), (z0, z1, x1, x1 + 0.012)):
                mb.box(((xa + xb) / 2, y, (za + zb) / 2), (xb - xa, 0.006, zb - za), 0, M["金"])
        z_l = solid_low + fw / 2
    x0, x1, z0, z1 = fw, w - fw, z_l, h - fw
    for y in ((0.0,) if low() else (-depth * 0.22, depth * 0.22)):
        uvquad(mb, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)],
               [(x0 / 0.3, z0 / 0.26), (x1 / 0.3, z0 / 0.26), (x1 / 0.3, z1 / 0.26), (x0 / 0.3, z1 / 0.26)], M["菱花"])
    for c, s in (((w / 2, 0, z0 + 0.005), (x1 - x0, depth * 0.8, 0.01)), ((w / 2, 0, z1 - 0.005), (x1 - x0, depth * 0.8, 0.01)),
                 ((x0 + 0.005, 0, (z0 + z1) / 2), (0.01, depth * 0.8, z1 - z0)), ((x1 - 0.005, 0, (z0 + z1) / 2), (0.01, depth * 0.8, z1 - z0))):
        mb.box(c, s, 0, M["金"])
    return mb.obj(name)


# =========================================================================== 大水法石浮雕 + 十二兽首水钟（v6）
def _horn(mb, pts, rads, m, seg=6):
    """渐细的弯管，两头带盖。rads = 每个点的半径。"""
    pts = [Vector(p) for p in pts]
    if not isinstance(rads, (list, tuple)):
        rads = [rads] * len(pts)
    seg = max(3, seg // 2 + 1) if low() else seg
    rings, a = [], None
    for i, p in enumerate(pts):
        d = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        a = d.orthogonal().normalized() if a is None else (a - d * a.dot(d)).normalized()
        b = d.cross(a)
        rings.append([mb.bm.verts.new(p + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * rads[i])
                      for k in range(seg)])
    verts = [v for r_ in rings for v in r_]
    for q, w in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            mb.bm.faces.new((q[k], q[(k + 1) % seg], w[(k + 1) % seg], w[k]))
    mb.bm.faces.new(list(reversed(rings[0])))
    mb.bm.faces.new(rings[-1])
    mb.bm.normal_update()
    mb._finish_geom(verts, m)


def _prism(mb, front, back, m):
    """两圈一一对应的点围成实心块（front 从 -Y 看逆时针）。"""
    f = [mb.bm.verts.new(Vector(p)) for p in front]
    b = [mb.bm.verts.new(Vector(p)) for p in back]
    n = len(f)
    mb.bm.faces.new(f)
    mb.bm.faces.new(list(reversed(b)))
    for k in range(n):
        mb.bm.faces.new((f[(k + 1) % n], f[k], b[k], b[(k + 1) % n]))
    bmesh.ops.recalc_face_normals(mb.bm, faces=list({fc for v in f + b for fc in v.link_faces}))
    mb.bm.normal_update()
    mb._finish_geom(f + b, m)


def _leaf(mb, x, y, z, a, h, out, w, r0, m):
    """柱头上的一片卷叶：沿高度往外翻、叶尖下垂。"""
    ra, ta = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    nr = 3 if low() else 6
    rows = []
    for i in range(nr + 1):
        t = i / nr
        rr = r0 + out * t * t
        zz = z + h * t - (0.028 * max(0.0, t - 0.75) * 4)
        ww = w * math.sin(math.pi * (0.2 + 0.78 * t))
        c = Vector((x, y, zz)) + ra * rr
        rows.append([mb.bm.verts.new(c - ta * ww / 2), mb.bm.verts.new(c + ra * 0.007), mb.bm.verts.new(c + ta * ww / 2)])
    for p, q in zip(rows[:-1], rows[1:]):
        for k in range(2):
            mb.bm.faces.new((p[k], p[k + 1], q[k + 1], q[k]))
    mb.bm.normal_update()
    mb._finish_geom([v for r_ in rows for v in r_], m)


def _column(mb, x, y, z0, ztop, r, m, broken=False, seed=0):
    """粗石柱：方座、圆础、14 道凹槽、花叶柱头；broken = 顶上断一截。"""
    rr = random.Random(seed)
    mb.box((x, y, z0 + 0.03), (2.25 * r, 2.25 * r, 0.06), 0, m)
    lathe(mb, (x, y, z0 + 0.06), [(r * 1.1, 0), (r * 1.18, 0.018), (r * 1.08, 0.034), (r * 0.96, 0.044), (r * 1.05, 0.058), (r, 0.072)],
          m, 10 if low() else 20)
    zs0, zs1 = z0 + 0.128, (ztop if broken else ztop - 0.215)
    nf, per = 12, (2 if low() else 4)
    n = nf * per
    rows = 4 if low() else 9
    jag = [rr.uniform(-0.11, 0.02) for _ in range(nf)]
    chips = [] if low() else [(rr.randrange(1, rows), rr.randrange(n), rr.uniform(0.012, 0.022)) for _ in range(5)]
    rings = []
    for j in range(rows + 1):
        t = j / rows
        z = zs0 + (zs1 - zs0) * t
        rad = r * (1.0 - 0.09 * t)
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            ph = (k % per) / per
            rk = rad - (0.014 * math.sin(math.pi * ph) if not low() else (0.012 if k % 2 else 0.0))
            for cj, ck, dep in chips:
                if abs(cj - j) <= 0 and abs(ck - k) <= 1:
                    rk -= dep
            zz = z + (jag[k // per] + 0.03 * math.sin(k * 1.7) if broken and j == rows else 0.0)
            ring.append(mb.bm.verts.new((x + rk * math.cos(a), y + rk * math.sin(a), zz)))
        rings.append(ring)
    verts = [v for r_ in rings for v in r_]
    for p, q in zip(rings[:-1], rings[1:]):
        for k in range(n):
            mb.bm.faces.new((p[k], p[(k + 1) % n], q[(k + 1) % n], q[k]))
    top = mb.bm.verts.new((x + 0.012, y, zs1 - (0.02 if broken else 0.0)))
    for k in range(n):
        mb.bm.faces.new((rings[-1][k], rings[-1][(k + 1) % n], top))
    mb.bm.normal_update()
    mb._finish_geom(verts + [top], m)
    if broken:
        return
    z = zs1
    lathe(mb, (x, y, z), [(r * 1.02, 0), (r * 1.06, 0.014), (r * 0.9, 0.022), (r * 0.94, 0.11), (r * 1.22, 0.172)], m, 10 if low() else 20)
    for row, (dz, h, out, w) in enumerate(((0.02, 0.085, 0.042, 0.05), (0.07, 0.1, 0.06, 0.046))):
        for k in range(8):
            if low() and k % 2:
                continue
            _leaf(mb, x, y, z + dz, 2 * math.pi * (k + 0.5 * row) / 8, h, out, w, r * 0.95, m)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.sphere((x + sx * r * 1.08, y + sy * r * 1.08, z + 0.158), 0.022, m, 10, 6)
    mb.box((x, y, z + 0.195), (r * 2.75, r * 2.75, 0.04), 0, m)


def _shell(mb, cx, yb, hz, R, m, ribs=11, depth=0.075):
    """扇贝壳：一瓣一瓣鼓出来，边缘花边；yb = 背面所在的 y，铰合部在下（高 hz）。"""
    na = ribs * (2 if low() else 6)
    nr = 3 if low() else 7
    a0, a1 = math.radians(-4), math.radians(184)
    front, edge = [], []
    for i in range(nr + 1):
        t = i / nr
        row = []
        for j in range(na + 1):
            a = a0 + (a1 - a0) * j / na
            rib = abs(math.sin(math.pi * j / na * ribs)) ** 0.6
            rr = 0.03 + (R * (0.88 + 0.12 * rib) - 0.03) * t
            d = 0.02 + depth * math.sin(math.pi * min(1.0, 0.12 + t * 0.72)) + 0.032 * rib * min(1.0, t * 1.6)
            row.append(mb.bm.verts.new((cx + rr * math.cos(a), yb - d, hz + rr * math.sin(a) * 0.95)))
        front.append(row)
    verts = [v for r_ in front for v in r_]
    for p, q in zip(front[:-1], front[1:]):
        for j in range(na):
            mb.bm.faces.new((p[j], q[j], q[j + 1], p[j + 1]))
    back = [mb.bm.verts.new((v.co.x, yb, v.co.z)) for v in front[-1]]
    for j in range(na):
        mb.bm.faces.new((front[-1][j], back[j], back[j + 1], front[-1][j + 1]))
    bmesh.ops.recalc_face_normals(mb.bm, faces=list({f for v in verts + back for f in v.link_faces}))
    mb.bm.normal_update()
    mb._finish_geom(verts + back, m)
    for sg_ in (-1, 1):                                    # 两只壳耳
        _prism(mb, [(cx, yb - 0.04, hz + 0.02), (cx, yb - 0.04, hz - 0.045), (cx + sg_ * R * 0.42, yb - 0.035, hz - 0.035),
                    (cx + sg_ * R * 0.36, yb - 0.035, hz + 0.028)][::sg_],
               [(cx, yb, hz + 0.02), (cx, yb, hz - 0.045), (cx + sg_ * R * 0.42, yb, hz - 0.035), (cx + sg_ * R * 0.36, yb, hz + 0.028)][::sg_], m)
    mb.sphere((cx, yb - 0.05, hz - 0.008), 0.038, m, 12, 8, (1.25, 0.8, 0.9))


def ring_x(mb, x, yc, zc, R, r, m, n, seg):
    """YZ 平面上的一整圈圆管（法向 X），首尾相接不断口。"""
    rows = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rows.append([mb.bm.verts.new((x + r * math.sin(2 * math.pi * k / seg), yc + (R + r * math.cos(2 * math.pi * k / seg)) * math.cos(a),
                                      zc + (R + r * math.cos(2 * math.pi * k / seg)) * math.sin(a))) for k in range(seg)])
    verts = [v for row in rows for v in row]
    for i in range(n):
        a, b = rows[i], rows[(i + 1) % n]
        for k in range(seg):
            mb.bm.faces.new((a[k], b[k], b[(k + 1) % seg], a[(k + 1) % seg]))
    mb.bm.normal_update()
    mb._finish_geom(verts, m)


def stair_niche(x0, x1, yf):
    """台阶北头的西洋楼石龛（正对门）：两根刻花石柱、拱、三层水盘、顶上白石大贝壳、两边卷草。
    按朝 -Y 做，再绕竖轴转 180° 朝门。"""
    MB, M, Z0 = G["MB"], G["M"], G["Z0"]
    st = M["风化石"]
    cx, w = (x0 + x1) / 2, x1 - x0
    mb = MB()
    rr = random.Random(11)
    z, row = Z0, 0
    while z < Z0 + 1.89 - 0.01:                              # 错缝石块墙
        zt = min(Z0 + 1.89, z + 0.21)
        cut = [x0, x0 + w * (0.38 if row % 2 else 0.6), x1]
        for a, b in zip(cut[:-1], cut[1:]):
            th = 0.02 + rr.uniform(0, 0.008)
            mb.box(((a + b) / 2, yf - th / 2, (z + zt) / 2), (b - a - 0.005, th, zt - z - 0.005), 0, st)
        z, row = zt, row + 1
    mb.box((cx, yf - 0.095, Z0 + 0.05), (w, 0.19, 0.10), 0, st)                       # 须弥座
    mb.box((cx, yf - 0.085, Z0 + 0.115), (w - 0.02, 0.17, 0.03), 0, st)
    yc = yf - 0.095
    for i, x in enumerate((x0 + 0.095, x1 - 0.095)):
        _column(mb, x, yc, Z0 + 0.13, Z0 + 1.40, 0.082, st, broken=False, seed=51 + i)
        for zf in (Z0 + 0.50, Z0 + 0.95):                    # 柱身刻花：一圈花朵
            for dx in (-0.04, 0.04):
                px, py, pz = x + dx, yc - 0.077, zf + (0.05 if dx > 0 else -0.05)
                mb.sphere((px, py, pz), 0.017, st, 6, 4)
                for k in range(6):
                    a = math.pi * k / 3
                    mb.sphere((px + 0.028 * math.cos(a), py + 0.006, pz + 0.028 * math.sin(a)), 0.015, st, 6, 4, (1, 0.55, 1))
    mb.box((cx, yf - 0.095, Z0 + 1.43), (w, 0.19, 0.06), 0, st)                       # 额枋
    mb.box((cx, yf - 0.105, Z0 + 1.475), (w + 0.01, 0.21, 0.03), 0, st)
    # 拱里：深蓝底衬白石水盘
    zs, r0, r1 = Z0 + 1.07, 0.19, 0.25
    n = 8 if low() else 20
    pts = [(cx - r0, yf - 0.034, Z0 + 0.13), (cx + r0, yf - 0.034, Z0 + 0.13)] + \
          [(cx + r0 * math.cos(math.pi * i / n), yf - 0.034, zs + r0 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    mb.poly(pts, M["群青"])
    for k in range(9):
        a0, a1 = math.pi * k / 9 + 0.012, math.pi * (k + 1) / 9 - 0.012
        am = [a0, (a0 + a1) / 2, a1]
        ro = r1 + (0.025 if k == 4 else 0.0)
        ring = [(cx + r0 * math.cos(a), zs + r0 * math.sin(a)) for a in am] + [(cx + ro * math.cos(a), zs + ro * math.sin(a)) for a in am[::-1]]
        _prism(mb, [(x, yf - 0.095, z) for x, z in ring], [(x, yf - 0.02, z) for x, z in ring], st)
    for s in (-1, 1):
        mb.box((cx + s * (r0 + r1) / 2, yf - 0.057, (Z0 + 0.13 + zs) / 2), (r1 - r0, 0.075, zs - Z0 - 0.13), 0, st)
    for z, r_ in ((Z0 + 0.40, 0.165), (Z0 + 0.70, 0.12), (Z0 + 0.96, 0.078)):
        yb = yf - 0.03 - r_ * 0.55
        lathe(mb, (cx, yb, z), [(0.028, 0.0), (r_ * 0.55, 0.016), (r_, 0.05), (r_ * 1.07, 0.068), (r_ * 0.93, 0.07), (r_ * 0.5, 0.042)],
              st, 12 if low() else 28, sy=0.55)
    _horn(mb, [(cx, yf - 0.07, Z0 + 0.13), (cx, yf - 0.075, Z0 + 0.98)], [0.045, 0.018], st, 8)
    mb.sphere((cx, yf - 0.075, Z0 + 1.02), 0.026, st, 10, 6)
    if not low():
        for z, r_, zb_ in ((Z0 + 1.02, 0.078, Z0 + 0.76), (Z0 + 0.755, 0.12, Z0 + 0.46), (Z0 + 0.455, 0.165, Z0 + 0.16)):
            for u in (-0.75, -0.3, 0.3, 0.75):
                x = cx + u * r_
                ya = yf - 0.03 - r_ * 0.55 - r_ * 0.55 * math.sqrt(1 - u * u)
                _horn(mb, [(x, ya, z), (x + u * 0.012, ya - 0.02, (z + zb_) / 2 + 0.04), (x + u * 0.02, ya - 0.028, zb_)],
                      [0.0045, 0.0035, 0.0028], M["水花"], 4)
    # 顶上白石大贝壳和两边卷草
    _shell(mb, cx, yf - 0.045, Z0 + 1.52, 0.285, st, ribs=11, depth=0.09)
    for s in (-1, 1):
        ns = 12 if low() else 28
        sp, rd = [], []
        for i in range(ns):
            t = i / (ns - 1)
            a = -math.pi / 2 + t * math.pi * 2.4
            q = 0.085 * (1 - t * 0.75)
            sp.append((cx + s * (0.355 + q * math.cos(a)), yf - 0.07, Z0 + 1.60 + q * math.sin(a)))
            rd.append(0.028 * (1 - t * 0.65))
        _horn(mb, sp, rd, st, 8)
        mb.sphere(sp[-1], 0.02, st, 10, 6)
    mb.box((cx, yf - 0.04, Z0 + 1.87), (w + 0.02, 0.08, 0.04), 0, st)
    o = mb.obj("KID_大水法台阶石龛", role="trim", room=G["ROOM"], label_zh="西洋楼石龛（刻花石柱、大贝壳、水法）", clickable=True, collide=True)
    o.location = (2 * cx, 2 * yf, 0)
    o.rotation_euler = (0, 0, math.pi)
    return o


def fold_soft():
    """被头翻出的一道白布软边：鼓起来、有起伏，不是硬板。"""
    M, Z0 = G["M"], G["Z0"]
    zq = G["DECK_T"] + 0.215
    x0, x1 = 16.47, 18.575
    nx, ny = (12, 5) if low() else (36, 10)
    mb = G["MB"]()
    grid = []
    for j in range(ny + 1):
        v = j / ny
        y = 8.60 + 0.26 * v
        row = []
        for i in range(nx + 1):
            u = i / nx
            x = x0 + (x1 - x0) * u
            puff = math.sin(math.pi * min(1.0, max(0.0, v))) ** 0.6
            end = min(1.0, min(u, 1 - u) / 0.04)
            z = zq + 0.035 + 0.085 * puff * (0.55 + 0.45 * end) + 0.008 * math.sin(x * 9.0 + v * 2) + 0.005 * math.sin(x * 23.0)
            row.append(mb.bm.verts.new((x, y + 0.012 * math.sin(x * 7.0), z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            f = mb.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            f.material_index = mb.mi(M["枕"] if j == 0 else M["床垫"])
            f.smooth = True
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[mb.uv].uv = (ii / nx * 4, jj / ny * 0.6)
    mb.obj("KID_被子翻边", room=G["ROOM"], label_zh="白布被头", smooth=True, float_ok=True)


def red_runner():
    """门口一条红毯把人引到台阶脚。"""
    MB, M, Z0 = G["MB"], G["M"], G["Z0"]
    mb = MB()
    z = Z0 + 0.0145
    mat_ = M["朱红"]
    for (ax, bx, ay, by) in ((19.72, 20.16, 4.50, 10.70), (18.78, 20.16, 4.06, 4.50)):
        uvquad(mb, [(ax, ay, z), (bx, ay, z), (bx, by, z), (ax, by, z)], [(0, 0), (1, 0), (1, (by - ay) / 0.5), (0, (by - ay) / 0.5)], M["红毯"])
    g = 0.022
    for (ax, bx, ay, by) in ((19.72, 19.72 + g, 4.50, 10.70), (20.16 - g, 20.16, 4.06, 10.70), (18.78, 20.16, 4.06, 4.06 + g),
                             (18.78, 19.72 + g, 4.50 - g, 4.50), (19.72, 20.16, 10.70 - g, 10.70), (18.78, 18.78 + g, 4.06, 4.50)):
        uvquad(mb, [(ax, ay, z + 0.0012), (bx, ay, z + 0.0012), (bx, by, z + 0.0012), (ax, by, z + 0.0012)], [(0, 0), (1, 0), (1, 1), (0, 1)], M["金"])
    mb.obj("KID_引路红毯", role="floor", room=G["ROOM"], label_zh="引路红毯（通到上床台阶）")


def dashuifa():
    """西洋楼大水法样子的石浮雕：两对粗石柱（一根断头）、石块墙、拱券、拱顶大贝壳、卷草、三层水盘。"""
    MB, M = G["MB"], G["M"]
    y1, cx, z0 = 10.874, 22.22, 5.70
    st = M["风化石"]
    # 拱里透出去的山水（原壁画节点沿用），做成拱形
    mb = MB()
    y, rin, zs = 10.866, 0.50, 7.38
    n = 8 if low() else 24
    pts = [(cx - rin, y, z0 + 0.05), (cx + rin, y, z0 + 0.05)] + \
          [(cx + rin * math.cos(math.pi * i / n), y, zs + rin * math.sin(math.pi * i / n)) for i in range(n + 1)]

    def uv(p):
        return (0.665 + 0.08 * (p[0] - (cx - rin)) / (2 * rin), 0.06 + 0.86 * (p[2] - z0) / (zs + rin - z0))
    mb.quad(pts, None, M["长卷"], uvs=[uv(p) for p in pts])
    mb.obj("KID_福海楼阁壁画", role="wall_mounted", room=G["ROOM"], label_zh="大水法拱里的山水", clickable=True)
    mb = MB()
    rr = random.Random(7)
    # 两边石块墙（错缝）
    for side in (-1, 1):
        xa, xb = (21.30, cx - rin) if side < 0 else (cx + rin, 23.14)
        z = z0
        row = 0
        while z < 7.38 - 0.01:
            zt = min(7.38, z + 0.24)
            cut = [xa, xa + (xb - xa) * (0.45 if row % 2 else 0.66), xb]
            for a, b in zip(cut[:-1], cut[1:]):
                th = 0.03 + rr.uniform(0, 0.01)
                mb.box(((a + b) / 2, y1 - th / 2, (z + zt) / 2), (b - a - 0.006, th, zt - z - 0.006), 0, st)
            z = zt
            row += 1
    z = 7.38
    row = 0
    while z < 8.30 - 0.01:                                  # v6：拱上面的石墙，把后面长卷露出的红签、山尖盖住
        zt = min(8.30, z + 0.23)
        cut = [21.30, 21.30 + (0.36 if row % 2 else 0.22), 21.9, 22.54, 23.14 - (0.22 if row % 2 else 0.36), 23.14]
        for a, b in zip(cut[:-1], cut[1:]):
            mb.box(((a + b) / 2, y1 - 0.014, (z + zt) / 2), (b - a - 0.006, 0.028, zt - z - 0.006), 0, st)
        z = zt
        row += 1
    mb.box((cx, y1 - 0.045, 8.33), (1.90, 0.09, 0.06), 0, st)
    # 两对粗石柱（直径 0.16），最左那根顶上断一截
    yc = y1 - 0.13
    for i, x in enumerate((21.40, 21.60, 22.84, 23.04)):
        _column(mb, x, yc, z0, 6.83 if i == 0 else 7.38, 0.08, st, broken=(i == 0), seed=31 + i)
    for k, (x, z, s, rz) in enumerate(((21.29, 5.73, 0.05, 25), (21.34, 5.715, 0.033, -40), (21.27, 5.71, 0.024, 10))):
        mb.box((x, 10.60 + k * 0.03, z), (s * 1.6, s, s * 0.8), rz, st)          # 掉下来的碎石
    # 柱上的额枋
    for xa, xb in ((21.51, 21.72), (22.72, 23.17)):
        for za, h, dp, ex in ((7.38, 0.065, 0.225, 0.0), (7.445, 0.03, 0.255, 0.018), (7.475, 0.022, 0.235, 0.006)):
            mb.box(((xa + xb) / 2, y1 - dp / 2, za + h / 2), (xb - xa + 2 * ex, dp, h), 0, st)
    # 拱券：11 块楔形石
    r0, r1, nv = 0.50, 0.66, 11
    for k in range(nv):
        a0, a1 = math.pi * k / nv + 0.008, math.pi * (k + 1) / nv - 0.008
        key = k == nv // 2
        ro, dp = (r1 + 0.035, 0.19) if key else (r1 + rr.uniform(-0.006, 0.006), 0.16)
        am = [a0, (a0 + a1) / 2, a1]
        ring = [(cx + r0 * math.cos(a), zs + r0 * math.sin(a)) for a in am] + [(cx + ro * math.cos(a), zs + ro * math.sin(a)) for a in am[::-1]]
        _prism(mb, [(x, y1 - dp, z) for x, z in ring], [(x, y1, z) for x, z in ring], st)
    for rad, t in ((0.505, 0.016), (0.652, 0.022)):          # 拱券内外的线脚
        nn = 10 if low() else 30
        _horn(mb, [(cx + rad * math.cos(math.pi * i / nn), y1 - 0.168, zs + rad * math.sin(math.pi * i / nn)) for i in range(nn + 1)],
              t, st, 6)
    _shell(mb, cx, y1 - 0.19, 7.99, 0.25, st, depth=0.07)          # 拱顶正中的大贝壳
    # 两边卷草
    for s in (-1, 1):
        ns = 12 if low() else 34
        sp, rd = [], []
        for i in range(ns):
            t = i / (ns - 1)
            a = -math.pi / 2 + s * 0 + t * math.pi * 2.5
            q = 0.135 * (1 - t * 0.78)
            sp.append((cx + s * (0.73 + q * math.cos(a)), y1 - 0.075, 7.64 + q * math.sin(a)))
            rd.append(0.034 * (1 - t * 0.7))
        _horn(mb, sp, rd, st, 8)
        mb.sphere(sp[-1], 0.026, st, 10, 6)
        ten = [sp[0], (cx + s * 0.66, y1 - 0.08, 7.75), (cx + s * 0.55, y1 - 0.09, 7.95), (cx + s * 0.40, y1 - 0.10, 8.04), (cx + s * 0.29, y1 - 0.11, 8.03)]
        _horn(mb, ten, [0.032, 0.027, 0.022, 0.017, 0.01], st, 8)
        for x, z, a in ((0.84, 7.80, 40), (0.63, 7.88, 75), (0.47, 8.09, 100), (0.90, 7.55, 5), (0.56, 7.53, 160)):
            aa = math.radians(a if s > 0 else 180 - a)
            tip = (cx + s * x + math.cos(aa) * 0.10, y1 - 0.055, z + math.sin(aa) * 0.10)
            mid = (cx + s * x + math.cos(aa) * 0.045, y1 - 0.095, z + math.sin(aa) * 0.045)
            _horn(mb, [(cx + s * x, y1 - 0.06, z), mid, tip], [0.012, 0.03, 0.003], st, 6)
    # 三层水盘（水法），挂在拱里
    for z, r_ in ((6.22, 0.22), (6.52, 0.155), (6.79, 0.095)):
        yb = y1 - 0.01 - r_ * 0.5
        lathe(mb, (cx, yb, z), [(0.03, 0.0), (r_ * 0.55, 0.018), (r_, 0.062), (r_ * 1.07, 0.082), (r_ * 0.93, 0.084), (r_ * 0.5, 0.05)],
              st, 12 if low() else 28, sy=0.55)
        for k in range(12 if low() else 24):
            a = math.pi + math.pi * (k + 0.5) / (12 if low() else 24)
            mb.sphere((cx + r_ * 1.03 * math.cos(a), yb + r_ * 0.57 * math.sin(a), z + 0.07), 0.013, st, 6, 4)
    _horn(mb, [(cx, y1 - 0.04, 5.9), (cx, y1 - 0.05, 6.23)], [0.055, 0.035], st, 10)
    _horn(mb, [(cx, y1 - 0.04, 6.3), (cx, y1 - 0.045, 6.53)], [0.035, 0.025], st, 8)
    _horn(mb, [(cx, y1 - 0.03, 6.6), (cx, y1 - 0.035, 6.80)], [0.025, 0.018], st, 8)
    _shell(mb, cx, y1 - 0.012, 6.95, 0.13, st, ribs=9, depth=0.035)
    if not low():
        for z, r_, zb_ in ((6.86, 0.095, 6.60), (6.59, 0.155, 6.30), (6.29, 0.22, 5.95)):   # 一层层往下淌的水
            for u in (-0.8, -0.35, 0.35, 0.8):
                x = cx + u * r_
                ya = y1 - 0.01 - r_ * 0.5 - r_ * 0.55 * math.sqrt(1 - u * u)
                _horn(mb, [(x, ya, z), (x + u * 0.012, ya - 0.025, (z + zb_) / 2 + 0.04), (x + u * 0.02, ya - 0.035, zb_)],
                      [0.0045, 0.0035, 0.0028], M["水花"], 4)
    mb.obj("KID_大水法石拱", role="trim", room=G["ROOM"], label_zh="西洋楼大水法石浮雕（石柱、贝壳、卷草）", clickable=True)
    water_clock()


def _head(kind):
    """一个铜兽首，局部坐标：脖子底在原点，脸朝 -Y。高约 0.15（不算耳朵犄角）。返回 (网格, 嘴的位置)。"""
    MB, M = G["MB"], G["M"]
    mb = MB()
    b, g, k = M["兽铜"], M["兽金"], M["眼"]

    def S(c, r, sc=(1, 1, 1), m=None, u=14, v=9):
        mb.sphere(c, r, m or b, u, v, sc)

    def H(pts, rads, m=None, seg=7):
        _horn(mb, pts, rads, m or b, seg)

    def eyes(x=0.024, y=-0.042, z=0.118, r=0.0095):
        for s in (-1, 1):
            S((s * x, y, z), r * 1.55, (1, 0.6, 1), g, 10, 6)
            S((s * x, y - 0.006, z), r, (1, 0.7, 1), k, 10, 6)

    H([(0, 0.008, 0.0), (0, 0.004, 0.035), (0, 0.0, 0.075)], [0.038, 0.029, 0.033], seg=10)
    lathe(mb, (0, 0.008, 0.0), [(0.043, 0), (0.046, 0.008), (0.036, 0.016)], g, 8 if low() else 16)
    mouth = (0, -0.075, 0.072)
    if kind != "蛇":
        S((0, 0, 0.102), 0.047)
    if kind == "鼠":
        H([(0, -0.025, 0.098), (0, -0.065, 0.088), (0, -0.105, 0.084)], [0.033, 0.018, 0.006], seg=10)
        S((0, -0.108, 0.085), 0.009, m=g)
        for s in (-1, 1):
            S((s * 0.048, 0.004, 0.15), 0.036, (1, 0.28, 1))
            S((s * 0.048, -0.008, 0.15), 0.022, (1, 0.2, 1), g)
            for dz, ex in ((0.012, 0.02), (0.0, 0.0), (-0.012, 0.01)):
                H([(s * 0.012, -0.09, 0.086), (s * (0.07 + ex), -0.09, 0.086 + dz * 2)], 0.0022, g, 4)
        eyes()
        mouth = (0, -0.11, 0.076)
    elif kind == "牛":
        S((0, -0.048, 0.08), 0.033, (1.3, 1.0, 0.85))
        for s in (-1, 1):
            S((s * 0.018, -0.079, 0.085), 0.0075, m=k)
            H([(s * 0.03, 0.0, 0.135), (s * 0.072, -0.004, 0.142), (s * 0.092, -0.006, 0.17), (s * 0.082, -0.008, 0.205)],
              [0.016, 0.013, 0.009, 0.002], g, 8)
            S((s * 0.062, 0.006, 0.108), 0.024, (1.25, 0.45, 0.65))
        eyes(y=-0.043, z=0.12)
        H([(-0.014, -0.082, 0.066), (0, -0.09, 0.048), (0.014, -0.082, 0.066)], 0.0038, g, 5)
    elif kind == "虎":
        S((0, 0.0, 0.102), 0.052, (1.14, 0.95, 0.98))
        for s in (-1, 1):
            S((s * 0.043, 0.004, 0.147), 0.021, (1, 0.5, 1))
            S((s * 0.043, -0.008, 0.147), 0.011, (1, 0.4, 1), g)
            S((s * 0.017, -0.05, 0.078), 0.022, (1, 0.85, 0.85))
            H([(s * 0.012, -0.066, 0.062), (s * 0.012, -0.068, 0.045)], [0.0055, 0.001], g, 5)
            for dz in (0.008, -0.008):
                H([(s * 0.028, -0.066, 0.079), (s * 0.085, -0.055, 0.079 + dz * 2.5)], 0.0022, g, 4)
            H([(s * 0.036, -0.038, 0.092), (s * 0.062, -0.022, 0.098)], 0.0045, g, 5)
        for z, w in ((0.147, 0.022), (0.136, 0.018), (0.125, 0.026)):           # 王
            H([(-w, -0.046, z), (w, -0.046, z)], 0.0038, g, 5)
        H([(0, -0.047, 0.125), (0, -0.04, 0.149)], 0.0038, g, 5)
        S((0, -0.074, 0.086), 0.009, (1.4, 0.8, 0.9), k)
        eyes(0.027, -0.048, 0.108)
        mouth = (0, -0.072, 0.062)
    elif kind == "兔":
        for s in (-1, 1):
            H([(s * 0.018, 0.006, 0.138), (s * 0.028, 0.01, 0.175), (s * 0.036, 0.012, 0.215), (s * 0.04, 0.012, 0.243)],
              [0.012, 0.021, 0.019, 0.005], seg=10)
            H([(s * 0.022, -0.009, 0.155), (s * 0.032, -0.007, 0.19), (s * 0.037, -0.005, 0.225)], [0.004, 0.009, 0.003], g, 6)
            S((s * 0.015, -0.047, 0.083), 0.019, (1, 0.8, 0.8))
            for dz in (0.006, -0.008):
                H([(s * 0.022, -0.062, 0.083), (s * 0.072, -0.055, 0.083 + dz * 2)], 0.002, g, 4)
        S((0, -0.065, 0.092), 0.0075, m=g)
        S((0, -0.052, 0.068), 0.012, m=g)
        eyes(0.027, -0.04, 0.115, 0.011)
        mouth = (0, -0.064, 0.074)
    elif kind == "龙":
        H([(0, -0.02, 0.104), (0, -0.065, 0.095), (0, -0.108, 0.098)], [0.036, 0.022, 0.019], seg=10)
        H([(0, -0.02, 0.072), (0, -0.065, 0.058), (0, -0.098, 0.052)], [0.024, 0.015, 0.009], seg=8)
        for s in (-1, 1):
            S((s * 0.013, -0.116, 0.112), 0.0105, m=g)
            H([(s * 0.026, 0.0, 0.14), (s * 0.044, 0.02, 0.182), (s * 0.058, 0.045, 0.213), (s * 0.052, 0.062, 0.235)],
              [0.01, 0.0085, 0.006, 0.0015], g, 6)                                # 鹿角
            H([(s * 0.044, 0.02, 0.182), (s * 0.08, 0.018, 0.206)], [0.0065, 0.0012], g, 5)
            H([(s * 0.014, -0.108, 0.098), (s * 0.06, -0.105, 0.09), (s * 0.095, -0.082, 0.112), (s * 0.103, -0.062, 0.145),
               (s * 0.086, -0.052, 0.16)], [0.0045, 0.004, 0.0033, 0.0025, 0.001], g, 5)          # 长须
            for dz, ln in ((0.028, 0.05), (0.0, 0.062), (-0.03, 0.05)):
                H([(s * 0.04, 0.0, 0.1 + dz), (s * (0.045 + ln * 0.7), 0.028, 0.1 + dz * 1.6), (s * (0.04 + ln), 0.062, 0.11 + dz * 1.9)],
                  [0.014, 0.008, 0.001], g, 5)                                     # 鬃
            for t in (-0.06, -0.082):
                H([(s * 0.012, t, 0.078), (s * 0.012, t - 0.002, 0.065)], [0.0042, 0.0008], g, 4)
            S((s * 0.026, -0.036, 0.135), 0.015, (1.3, 0.8, 0.7))
        H([(0, -0.075, 0.05), (0.004, -0.085, 0.025), (0.0, -0.08, 0.005)], [0.007, 0.005, 0.001], g, 5)
        eyes(0.028, -0.042, 0.122, 0.0105)
        mouth = (0, -0.11, 0.072)
    elif kind == "蛇":
        ring = [(0.045 * math.cos(a), 0.01 + 0.045 * math.sin(a), 0.028) for a in [2 * math.pi * i / 14 for i in range(15)]]
        H(ring, [0.019] * 15, seg=8)
        H([(0.04, 0.02, 0.035), (0.05, 0.02, 0.075), (0.008, 0.018, 0.1), (-0.04, 0.012, 0.125), (-0.02, 0.0, 0.158), (0.0, -0.022, 0.17)],
          [0.022, 0.021, 0.02, 0.019, 0.019, 0.02], seg=10)
        S((0, -0.045, 0.172), 0.033, (1.0, 1.6, 0.6))
        for s in (-1, 1):
            H([(0, -0.092, 0.167), (0, -0.118, 0.158), (s * 0.03, -0.142, 0.162)], [0.0048, 0.0038, 0.0012], g, 5)
        eyes(0.022, -0.068, 0.184, 0.0085)
        mouth = (0, -0.098, 0.167)
    elif kind == "马":
        H([(0, -0.012, 0.125), (0, -0.05, 0.098), (0, -0.082, 0.064), (0, -0.096, 0.05)], [0.04, 0.028, 0.025, 0.018], seg=10)
        for s in (-1, 1):
            H([(s * 0.026, 0.006, 0.138), (s * 0.033, 0.006, 0.17), (s * 0.038, 0.004, 0.198)], [0.015, 0.012, 0.001], seg=7)
            S((s * 0.014, -0.109, 0.06), 0.0072, m=k)
        for i in range(8):
            t = i / 7
            S((0, 0.03 + 0.018 * math.sin(t * 3), 0.155 - 0.135 * t), 0.022 - 0.006 * t, (0.7, 1.2, 1.2), g, 10, 6)
        H([(0, -0.02, 0.15), (0, -0.046, 0.128)], [0.011, 0.002], g, 6)
        eyes(0.033, -0.034, 0.118)
        mouth = (0, -0.103, 0.042)
    elif kind == "羊":
        H([(0, -0.02, 0.1), (0, -0.06, 0.078)], [0.034, 0.022], seg=10)
        S((0, -0.068, 0.074), 0.024, (1, 0.9, 0.9))
        for s in (-1, 1):
            sp, rd = [], []
            for i in range(14):
                t = i / 13
                a = math.radians(100 + 400 * t)
                q = 0.047 * (1 - 0.55 * t)
                sp.append((s * (0.04 + 0.042 * t), 0.012 - q * math.cos(a) * 0.9, 0.112 + q * math.sin(a)))
                rd.append(0.017 * (1 - 0.75 * t))
            H(sp, rd, g, 8)
        H([(0, -0.06, 0.055), (0, -0.064, 0.025), (0, -0.056, 0.004)], [0.012, 0.008, 0.001], g, 6)
        eyes(0.025, -0.043, 0.112)
        mouth = (0, -0.092, 0.068)
    elif kind == "猴":
        S((0, -0.026, 0.098), 0.041, (1.12, 0.62, 1.02), g)
        S((0, -0.048, 0.078), 0.024, (1.25, 0.9, 0.85), g)
        for s in (-1, 1):
            S((s * 0.064, 0.002, 0.103), 0.028, (0.85, 0.35, 1.05))
            S((s * 0.064, -0.009, 0.103), 0.015, (0.85, 0.3, 1.05), g)
            H([(s * 0.006, -0.05, 0.134), (s * 0.03, -0.047, 0.14), (s * 0.046, -0.032, 0.126)], 0.0062, b, 6)
        S((0, -0.069, 0.086), 0.0065, (1.5, 0.8, 0.8), k)
        H([(-0.018, -0.067, 0.07), (0, -0.072, 0.064), (0.018, -0.067, 0.07)], 0.0024, k, 4)
        H([(0, -0.01, 0.148), (0.006, -0.012, 0.172), (0.02, -0.014, 0.178)], [0.01, 0.005, 0.001], b, 6)
        eyes(0.021, -0.05, 0.113, 0.009)
        mouth = (0, -0.072, 0.066)
    elif kind == "鸡":
        H([(0, -0.035, 0.11), (0, -0.07, 0.1), (0, -0.098, 0.086)], [0.022, 0.011, 0.001], g, 8)
        H([(0, -0.035, 0.092), (0, -0.064, 0.084), (0, -0.082, 0.08)], [0.015, 0.007, 0.001], g, 8)
        for y_, z_, r_ in ((-0.026, 0.152, 0.018), (-0.002, 0.168, 0.023), (0.024, 0.163, 0.02), (0.044, 0.147, 0.015)):
            S((0, y_, z_), r_, (0.42, 1, 1.15), g)
        for s in (-1, 1):
            H([(s * 0.01, -0.043, 0.08), (s * 0.012, -0.047, 0.056), (s * 0.012, -0.045, 0.038)], [0.004, 0.0105, 0.006], g, 6)
        for i in range(6):
            a = math.radians(-60 + 24 * i)
            H([(math.sin(a) * 0.028, 0.012, 0.062), (math.sin(a) * 0.05, 0.026, 0.028), (math.sin(a) * 0.058, 0.034, 0.008)],
              [0.009, 0.007, 0.001], g, 5)
        eyes(0.034, -0.026, 0.116)
        mouth = (0, -0.098, 0.084)
    elif kind == "狗":
        S((0, -0.05, 0.085), 0.031, (1.0, 1.05, 0.85))
        S((0, -0.082, 0.096), 0.0125, (1.35, 0.8, 0.95), k)
        for s in (-1, 1):
            H([(s * 0.036, 0.004, 0.138), (s * 0.062, -0.002, 0.118), (s * 0.068, -0.01, 0.082), (s * 0.06, -0.016, 0.058)],
              [0.012, 0.023, 0.025, 0.009], g, 9)
        H([(0, -0.066, 0.06), (0, -0.082, 0.045), (0, -0.084, 0.032)], [0.009, 0.01, 0.004], g, 6)
        eyes(0.024, -0.043, 0.118, 0.01)
        mouth = (0, -0.08, 0.07)
    elif kind == "猪":
        H([(0, -0.03, 0.09), (0, -0.082, 0.086)], [0.034, 0.028], seg=12)
        H([(0, -0.08, 0.086), (0, -0.092, 0.086)], [0.033, 0.032], g, 14)
        for s in (-1, 1):
            S((s * 0.012, -0.094, 0.086), 0.0065, (0.8, 0.6, 1.3), k)
            H([(s * 0.03, 0.0, 0.138), (s * 0.052, -0.006, 0.166), (s * 0.062, -0.032, 0.162)], [0.022, 0.016, 0.001], seg=7)
            H([(s * 0.024, -0.072, 0.064), (s * 0.04, -0.082, 0.074), (s * 0.044, -0.08, 0.092)], [0.0065, 0.0045, 0.001], g, 5)
        eyes(0.026, -0.042, 0.122, 0.0085)
        mouth = (0, -0.094, 0.066)
    return mb, mouth


def water_clock():
    """汉白玉大水盘 + 十二个石座排成八字（左右各六）；铜兽首一只一件（KID_兽首_鼠…），游戏里摸一下从嘴里喷水。
    午时的马首平时就在喷（和生肖钟亮着的午时一致）。"""
    MB, M = G["MB"], G["M"]
    cx, z = 22.22, G["Z0"] + 0.75
    st = M["风化石"]
    mb = MB()
    pool = [(cx - 0.20, 10.845), (cx - 0.90, 10.47), (cx - 0.90, 10.33), (cx + 0.90, 10.33), (cx + 0.90, 10.47), (cx + 0.20, 10.845)]
    mb.quad([(x, y, z + 0.022) for x, y in pool], None, M["水"], uvs=[(x, y) for x, y in pool])
    for (ax, ay), (bx, by) in zip(pool, pool[1:] + pool[:1]):
        _horn(mb, [(ax, ay, z + 0.03), (bx, by, z + 0.03)], [0.034, 0.034], st, 8)
        mb.sphere((ax, ay, z + 0.038), 0.044, st, 10, 6)
    heads = []
    for i, kind in enumerate("鼠牛虎兔龙蛇马羊猴鸡狗猪"):
        s = -1 if i % 2 == 0 else 1            # 鼠虎龙马猴狗在左（西），牛兔蛇羊鸡猪在右
        j = i // 2
        t = j / 5.0
        x = cx + s * (0.155 + 0.64 * t)
        y = 10.775 - 0.36 * t
        h = 0.125 - 0.072 * t
        mb.box((x, y, z + 0.012), (0.118, 0.105, 0.024), 0, st)
        lathe(mb, (x, y, z + 0.024), [(0.044, 0), (0.032, 0.012), (0.03, max(0.014, h - 0.042)), (0.05, max(0.018, h - 0.026)), (0.052, h - 0.024)],
              st, 6 if low() else 8)
        heads.append((kind, s, Vector((x, y, z + h))))
    _shell(mb, cx, 10.838, z + 0.06, 0.095, st, ribs=9, depth=0.025)
    for k in range(3 if low() else 6):                        # 中间水盘的喷泉
        a = 2 * math.pi * k / (3 if low() else 6)
        c = Vector((cx, 10.52, z + 0.03))
        d = Vector((math.cos(a), math.sin(a) * 0.6, 0))
        _horn(mb, [c, c + d * 0.04 + Vector((0, 0, 0.1)), c + d * 0.095 + Vector((0, 0, 0.0))], [0.0048, 0.0036, 0.0025], M["水花"], 4)
    lathe(mb, (cx, 10.52, z), [(0.05, 0), (0.028, 0.02), (0.052, 0.042), (0.01, 0.05)], st, 8 if low() else 14)
    made = []
    for kind, s, base in heads:
        f = Vector((-s * 0.42, -1.0, 0)).normalized()
        hm, mouth = _head(kind)
        th = math.atan2(f.x, -f.y)
        o = hm.obj("KID_兽首_" + kind, origin=None, smooth=True, role="trim", room=G["ROOM"], clickable=True,
                   label_zh="兽首·%s（摸一下会喷水）" % kind, x_spray=True, x_zodiac="鼠牛虎兔龙蛇马羊猴鸡狗猪".index(kind) + 1)
        o.data.transform(Matrix.Translation(-Vector(mouth)))
        o.location = base + Matrix.Rotation(th, 3, "Z") @ Vector(mouth)
        o.rotation_euler = (0, 0, th)
        made.append(o)
        if kind == "马":
            p = o.location.copy()
            q = p + f * 0.13
            q.z = z + 0.024
            mid = (p + q) / 2 + Vector((0, 0, 0.075))
            _horn(mb, [p * (1 - u) ** 2 + mid * 2 * u * (1 - u) + q * u * u for u in [j / 6 for j in range(7)]], 0.0045, M["水花"], 4)
    mb.obj("KID_十二兽首水钟", role="trim", room=G["ROOM"], label_zh="十二生肖兽首水钟（大水盘和石座）", clickable=True)


# =========================================================================== 地毯、床品、书桌上的东西
def rug():
    MB, M, Z0 = G["MB"], G["M"], G["Z0"]
    rx0, rx1, ry0, ry1 = 19.90, 22.40, 5.55, 8.87
    z = Z0 + 0.012
    mb = MB()
    uvquad(mb, [(rx0, ry0, z), (rx1, ry0, z), (rx1, ry1, z), (rx0, ry1, z)], [(0, 0), (1, 0), (1, 1), (0, 1)], M["地毯5"])
    mb.obj("KID_云纹地毯", role="floor", room=G["ROOM"], label_zh="盘金团龙地毯")
    G["kit"].box((rx1 - rx0, ry1 - ry0, 0.011), ((rx0 + rx1) / 2, (ry0 + ry1) / 2, Z0), mat=M["枣红"], name="KID_地毯底", anchor="bottom")
    if not low():
        mb = MB()
        for y, sg in ((ry0, -1), (ry1, 1)):
            x = rx0 + 0.012
            i = 0
            while x < rx1:
                dx = (i % 5 - 2) * 0.003
                ya, yb = (y, y + sg * 0.06) if sg > 0 else (y + sg * 0.06, y)
                lo_, hi_ = (dx if sg < 0 else 0.0), (dx if sg > 0 else 0.0)
                mb.poly([(x - 0.006 + lo_, ya, Z0 + 0.006), (x + 0.006 + lo_, ya, Z0 + 0.006),
                         (x + 0.006 + hi_, yb, Z0 + 0.006), (x - 0.006 + hi_, yb, Z0 + 0.006)], M["垫"])
                x += 0.03
                i += 1
        mb.obj("KID_地毯穗", role="floor", room=G["ROOM"])


def quilt():
    """有褶的锦被：盖到枕头下，两边垂下床沿。"""
    M, Z0 = G["M"], G["Z0"]
    zq = G["DECK_T"] + 0.215
    x0, x1, y0, y1 = 16.44, 18.585, 7.20, 8.70
    nx, ny = (10, 8) if low() else (30, 22)
    r = random.Random(3)
    waves = [(r.uniform(3, 9), r.uniform(3, 11), r.uniform(0, 6.3), r.uniform(0.002, 0.009)) for _ in range(9)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * v
            z = zq + 0.066 + 0.026 * abs(math.sin(math.pi * (x - x0) / 0.43) * math.sin(math.pi * (y - y0) / 0.375)) ** 0.4 + sum(a * math.sin(fx * x + p) * math.sin(fy * y + p * 1.7) for fx, fy, p, a in waves)
            z += 0.022 * math.exp(-((x - 17.55) ** 2 + (y - 7.85) ** 2) / 0.12)
            z += 0.012 * math.sin((x + y * 1.6) * 11) * math.exp(-((x - 17.2) ** 2) / 0.3)
            edge = min((x - x0) / 0.09, (x1 - x) / 0.09, (y - y0) / 0.09, 1.0)
            z -= (1 - max(0.0, edge)) ** 2 * 0.11
            row.append((bm.verts.new((x, y, max(z, zq - 0.075))), (u, v)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            q = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            f = bm.faces.new([a[0] for a in q])
            for lp, a in zip(f.loops, q):
                lp[uvl].uv = a[1]
    me = bpy.data.meshes.new("KID_群青锦被")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["锦被"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new("KID_群青锦被", me)
    G["COLL"].objects.link(o)
    G["kit"].tag(o, room=G["ROOM"], label_zh="群青金云锦被", float_ok=True)
    return o


def pillow(x, y, z):
    """软枕：四角尖、中间压出一个脑袋窝。"""
    M = G["M"]
    nx, ny = (6, 4) if low() else (14, 10)
    hx, hy, h = 0.31, 0.19, 0.21
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    layers = []
    for top in (1, 0):
        g = []
        for j in range(ny + 1):
            row = []
            for i in range(nx + 1):
                u, v = -1 + 2 * i / nx, -1 + 2 * j / ny
                bulge = max(0.0, (1 - abs(u) ** 2.6) * (1 - abs(v) ** 2.6)) ** 0.55
                pinch = 1 - 0.07 * (1 - abs(u)) * abs(v) ** 3 - 0.05 * (1 - abs(v)) * abs(u) ** 3
                if top:
                    zz = h * 0.42 + h * 0.58 * bulge - 0.042 * math.exp(-(u * u * 2.6 + v * v * 3.4)) + 0.004 * math.sin(u * 9) * math.sin(v * 7)
                else:
                    zz = h * 0.42 - h * 0.42 * bulge
                row.append(bm.verts.new((x + u * hx * pinch, y + v * hy * pinch, z + zz)))
            g.append(row)
        layers.append(g)
    for k, g in enumerate(layers):
        for j in range(ny):
            for i in range(nx):
                q = [g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]]
                if k:
                    q.reverse()
                f = bm.faces.new(q)
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.x, lp.vert.co.y)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    me = bpy.data.meshes.new("KID_枕头")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["床垫"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new("KID_枕头", me)
    G["COLL"].objects.link(o)
    G["kit"].tag(o, room=G["ROOM"], label_zh="枕头（有脑袋窝）")
    return o


def lived_in():
    """刚用过的痕迹：画了一半的城堡图纸、彩笔、摊开的书、钉在墙上的画、吃了一半的苹果。"""
    MB, M, Z0 = G["MB"], G["M"], G["Z0"]
    h = Z0 + 0.68
    mb = MB()
    uvquad(mb, [(17.62, 5.16, h + 0.003), (17.04, 5.16, h + 0.003), (17.04, 4.75, h + 0.003), (17.62, 4.75, h + 0.003)],
           [(0, 0), (1, 0), (1, 1), (0, 1)], M["图纸"])
    r = random.Random(12)
    for k, c in enumerate(("笔红", "笔蓝", "笔黄", "笔橙", "笔粉", "笔蓝", "笔红", "笔黄")[:4 if low() else 8]):
        cx, cy = 17.70 + k * 0.016, 4.93 + r.uniform(-0.05, 0.05)
        a = math.pi / 2 + r.uniform(-0.3, 0.3) + (0.9 if k == 3 else 0)
        d = V(math.cos(a), math.sin(a), 0)
        p = V(cx, cy, h + 0.007)
        mb.seg(p - d * 0.07, p + d * 0.065, 0.009, 0.009, M[c])
        mb.seg(p + d * 0.065, p + d * 0.085, 0.004, 0.004, M["木"])
    mb.seg((17.10, 5.185, h + 0.004), (17.50, 5.18, h + 0.004), 0.026, 0.004, M["垫"])
    lathe(mb, (17.98, 4.75, h), [(0.038, 0), (0.042, 0.09), (0.036, 0.09), (0.033, 0.012)], M["瓷白"], 8 if low() else 16)
    for k, c in enumerate(("笔红", "笔蓝", "笔黄")):
        mb.seg((17.98, 4.75, h + 0.012), (17.98 + (k - 1) * 0.035, 4.75 + (k % 2) * 0.03, h + 0.16), 0.008, 0.008, M[c])
    yw = 4.602                                             # 钉在书桌后面画屏上的图纸
    uvquad(mb, [(16.74, yw, 6.06), (16.32, yw, 6.06), (16.32, yw, 6.36), (16.74, yw, 6.36)], [(0, 0), (1, 0), (1, 1), (0, 1)], M["图纸"])
    mb.sphere((16.53, yw + 0.006, 6.36), 0.012, M["笔红"], 8, 6)
    mb.obj("KID_书桌上的图纸彩笔", role="trim", room=G["ROOM"], label_zh="画了一半的城堡图纸和彩笔", clickable=True)
    mb = MB()
    bx, by = 22.12, 6.86
    mb.box((bx, by, Z0 + 0.018), (0.34, 0.25, 0.008), 18, M["群青"])
    a = math.radians(18)
    d = V(math.cos(a), math.sin(a), 0)
    for sg in (-1, 1):
        pts = [V(bx, by, Z0 + 0.036) + d * (sg * s) + V(0, 0, -0.012 * (s / 0.16) ** 2) for s in (0.004, 0.06, 0.158)]
        for p0, p1 in zip(pts[:-1], pts[1:]):
            mb.seg(p0, p1, 0.228, 0.01, M["纸"])
    mb.obj("KID_摊开的书", role="trim", room=G["ROOM"], label_zh="看到一半的书")
    if low():
        return
    mb = MB()
    tz = Z0 + 0.012 + 0.56
    px, py = 20.80, 7.72      # v7：跟着小圆桌往西 25 厘米
    lathe(mb, (px, py, tz), [(0.075, 0), (0.105, 0.012), (0.098, 0.016), (0.07, 0.006)], M["钴蓝"], 10 if low() else 24)
    mb.sphere((px - 0.028, py + 0.01, tz + 0.05), 0.043, M["果红"], 8 if low() else 12, 6 if low() else 8, (1, 1, 0.92))
    mb.sphere((px + 0.005, py + 0.022, tz + 0.056), 0.022, M["果肉"], 8, 6, (0.6, 1, 1.1))
    mb.seg((px - 0.028, py + 0.01, tz + 0.088), (px - 0.022, py + 0.012, tz + 0.112), 0.005, 0.005, M["木"])
    for k, (ox, oy) in enumerate(() if low() else ((0.035, -0.035), (0.055, 0.0))):
        mb.sphere((px + ox, py + oy, tz + 0.022), 0.03, M["果肉"], 8, 6, (1, 0.38, 0.55))
        mb.sphere((px + ox, py + oy, tz + 0.012), 0.031, M["果红"], 8, 6, (1, 0.4, 0.35))
    mb.obj("KID_切开的苹果", role="trim", room=G["ROOM"], label_zh="吃了一半的苹果")


def moon_gate_and_ceiling():
    MB, M, ZS, ZC = G["MB"], G["M"], G["ZS"], G["ZC"]
    ring = bpy.data.objects.get("KID_月洞门灰砖框")
    if ring:
        ring.data.materials.clear()
        ring.data.materials.append(M["白玉"])
        G["kit"].tag(ring, label_zh="月洞门（汉白玉云纹圆门）")
    face = bpy.data.objects.get("KID_月洞门灰砖面和内衬")
    if face:
        me = face.data
        uvl = me.uv_layers[0]
        for lp in uvl.data:
            u, v = lp.uv
            lp.uv = (u * 14.0, 0.05 + min(1.0, max(0.0, (v - 0.0015) / 0.027)) * 0.9)
        for i in range(len(me.materials)):
            me.materials[i] = M["栏板"]
    # 两幅束起来的朱红绸帘（中间留出走路的宽度）
    xc, zc = 19.5, ZS + 1.0
    mb = MB()
    nc, nr = (6, 8) if low() else (12, 18)
    for sg in (-1, 1):
        grid = []
        for j in range(nr + 1):
            t = j / nr
            row = []
            for i in range(nc + 1):
                s = i / nc
                dx_top = 0.08 + 0.90 * s
                z_top = zc + math.sqrt(max(0.0, 0.985 ** 2 - dx_top ** 2))
                z_tie, z_bot = zc + 0.10, G["Z0"] + 0.03
                if t <= 0.55:
                    k = t / 0.55
                    z = z_top + (z_tie - z_top) * k
                    dx = dx_top + (0.88 + 0.07 * s - dx_top) * k ** 1.6
                else:
                    k = (t - 0.55) / 0.45
                    z = z_tie + (z_bot - z_tie) * k
                    dx = 0.88 + 0.07 * s - 0.20 * (1 - s) * k
                    dx = min(dx, 0.86 + 0.02 * s + 0.0)
                y = 10.955 + 0.022 * math.sin(s * math.pi * 7) * (0.5 + 0.5 * min(1.0, t * 3))
                row.append(mb.bm.verts.new((xc + sg * dx, y, z)))
            grid.append(row)
        vs = [v for r_ in grid for v in r_]
        for j in range(nr):
            for i in range(nc):
                mb.bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
        mb.bm.normal_update()
        mb._finish_geom(vs, M["月帘"])
        mb.box((xc + sg * 0.905, 10.93, zc + 0.10), (0.15, 0.05, 0.055), 0, M["金"])
    mb.obj("KID_月洞门绸帘", smooth=True, role="hanging", room=G["ROOM"], label_zh="月洞门朱红绸帘")
    # 井口天花：原来的白吊顶换成龙纹天花格
    cx, cy, cell = 20.9, 7.25, 0.75
    ox, oy = cx - 1.5, cy - 1.5
    for rid in (G["ROOM"], G["TOWER"]):
        o = bpy.data.objects.get("KID_吊顶_" + rid)
        if not o:
            continue
        o.data.materials.clear()
        o.data.materials.append(M["天花5"])
        uvl = o.data.uv_layers[0] if o.data.uv_layers else o.data.uv_layers.new(name="UVMap")
        for poly in o.data.polygons:
            for li in poly.loop_indices:
                p = o.matrix_world @ o.data.vertices[o.data.loops[li].vertex_index].co
                uvl.data[li].uv = ((p.x - ox) / cell, (p.y - oy) / cell)
    mb = MB()
    zz = ZC - 0.012
    xs = [ox + k * cell for k in range(-6, 8) if 16.15 < ox + k * cell < 23.85]
    ys = [oy + k * cell for k in range(-4, 9) if 3.65 < oy + k * cell < 10.85]
    for x in xs:
        spans = [(3.6, 10.9)] if abs(x - cx) > 1.81 else [(3.6, cy - 1.8), (cy + 1.8, 10.9)]
        for a, b in spans:
            mb.box((x, (a + b) / 2, zz), (0.036, b - a, 0.026), 0, M["金"])
    for y in ys:
        spans = [(16.1, 23.9)] if abs(y - cy) > 1.81 else [(16.1, cx - 1.8), (cx + 1.8, 23.9)]
        for a, b in spans:
            mb.box(((a + b) / 2, y, zz - 0.001), (b - a, 0.036, 0.026), 0, M["金"])
    if low():
        mb.bm.free()
    else:
        mb.obj("KID_天花支条", role="ceiling", room=G["ROOM"])
    for rid in (G["ROOM"], G["TOWER"]):
        o = bpy.data.objects.get("KID_地面_" + rid)
        if o:
            o.data.materials.clear()
            o.data.materials.append(M["金砖"])
            G["kit"].uv_world_box(o)
            G["kit"].tag(o, label_zh="青灰金砖地面")


# =========================================================================== 更多玩偶
def add_animals():
    A, E, sit, chain, PAL = G["ANIMALS"], G["E"], G["sit_body"], G["chain"], G["PAL"]
    PAL.update({"熊猫": ("#EDE8DF", "#FFFFFF"), "黑": ("#2A2422", "#6A5A55"), "猫": ("#DE8A3C", "#FFD9A0"),
                "白猫": ("#EFE9DE", "#FFFFFF"), "象": ("#9EA8BC", "#DCE4F4"), "狮": ("#E2AE4E", "#FFE9B0"),
                "企鹅": ("#2E3A5C", "#8090C0"), "鹿": ("#E6B856", "#FFF0B8"), "狐": ("#D86A2C", "#FFC090"),
                "鲸": ("#4E86C4", "#BCDCFF"), "鸭": ("#F2C944", "#FFF3B0"), "熊": PAL.get("熊", ("#8C5C3C", "#D9B48F"))})

    def ears(x, z, rx, rz, y=0.0):
        return [E(-x, y, z, rx, rx * 0.55, rz), E(x, y, z, rx, rx * 0.55, rz)]
    A["熊猫"] = dict(pose="sit", h=0.42, body=sit("熊猫", [E(0, -0.2, 0.63, 0.1, 0.08, 0.07)]),
                   parts=[("黑", ears(0.19, 0.9, 0.085, 0.085) + [E(-0.19, -0.09, 0.36, 0.085, 0.085, 0.17), E(0.19, -0.09, 0.36, 0.085, 0.085, 0.17),
                                 E(-0.17, -0.06, 0.1, 0.12, 0.17, 0.11), E(0.17, -0.06, 0.1, 0.12, 0.17, 0.11),
                                 E(-0.095, -0.215, 0.73, 0.06, 0.035, 0.07), E(0.095, -0.215, 0.73, 0.06, 0.035, 0.07),
                                 E(0, -0.28, 0.66, 0.03, 0.02, 0.022)])], eyes=[(-0.085, -0.2, 0.74), (0.085, -0.2, 0.74)])
    for nm in ("猫", "白猫"):
        A[nm] = dict(pose="sit", h=0.36, body=sit(nm, [E(0, -0.2, 0.62, 0.1, 0.07, 0.06)] + ears(0.16, 0.92, 0.065, 0.1)
                     + chain([(0.1, 0.22, 0.06), (0.24, 0.18, 0.07), (0.3, 0.02, 0.08), (0.24, -0.12, 0.09)], 0.05)),
                     parts=[("米" if nm == "猫" else "粉", ears(0.16, 0.9, 0.035, 0.06, -0.04)), ("白" if nm == "猫" else "米", [E(0, -0.22, 0.6, 0.09, 0.05, 0.05)]),
                            ("粉", [E(0, -0.275, 0.64, 0.025, 0.015, 0.018)])], eyes=[(-0.09, -0.19, 0.72), (0.09, -0.19, 0.72)])
    A["象"] = dict(pose="sit", h=0.42, body=sit("象", [E(-0.28, 0.0, 0.7, 0.16, 0.045, 0.19), E(0.28, 0.0, 0.7, 0.16, 0.045, 0.19)]
                  + chain([(0, -0.24, 0.66), (0, -0.31, 0.55), (0, -0.33, 0.43), (0, -0.33, 0.32)], 0.062)),
                  parts=[("粉", [E(-0.29, -0.035, 0.69, 0.1, 0.025, 0.13), E(0.29, -0.035, 0.69, 0.1, 0.025, 0.13)])],
                  eyes=[(-0.1, -0.2, 0.76), (0.1, -0.2, 0.76)])
    A["狮"] = dict(pose="sit", h=0.46, body=sit("狮", [E(0, -0.19, 0.62, 0.11, 0.08, 0.075)] + ears(0.17, 0.92, 0.065, 0.065)),
                  parts=[("橙", [E(0.27 * math.cos(a), 0.02, 0.71 + 0.27 * math.sin(a), 0.095) for a in [2 * math.pi * k / 14 for k in range(14)]]),
                         ("米", [E(0, -0.21, 0.6, 0.08, 0.05, 0.05)]), ("深", [E(0, -0.265, 0.64, 0.03, 0.018, 0.022)])],
                  eyes=[(-0.09, -0.2, 0.74), (0.09, -0.2, 0.74)])
    A["企鹅"] = dict(pose="sit", h=0.38, body=[E(0, 0, 0.38, 0.24, 0.21, 0.36), E(0, -0.01, 0.74, 0.2, 0.19, 0.18),
                   E(-0.24, -0.02, 0.38, 0.05, 0.08, 0.2), E(0.24, -0.02, 0.38, 0.05, 0.08, 0.2)],
                   parts=[("白", [E(0, -0.14, 0.34, 0.17, 0.09, 0.27), E(-0.07, -0.15, 0.76, 0.08, 0.05, 0.08), E(0.07, -0.15, 0.76, 0.08, 0.05, 0.08)]),
                          ("橙", [E(0, -0.21, 0.69, 0.055, 0.07, 0.035), E(-0.09, -0.16, 0.03, 0.09, 0.1, 0.035), E(0.09, -0.16, 0.03, 0.09, 0.1, 0.035)])],
                   eyes=[(-0.075, -0.18, 0.78), (0.075, -0.18, 0.78)])
    A["鹿"] = dict(pose="sit", h=0.55, body=sit("鹿", [E(0, -0.21, 0.66, 0.085, 0.09, 0.065)] + ears(0.2, 0.86, 0.085, 0.045)),
                  parts=[("深", [E(-0.07, 0.0, 0.93, 0.022, 0.022, 0.085), E(0.07, 0.0, 0.93, 0.022, 0.022, 0.085), E(-0.07, 0, 1.02, 0.038), E(0.07, 0, 1.02, 0.038),
                                 E(-0.17, -0.09, 0.45, 0.035, 0.02, 0.04), E(0.14, -0.13, 0.33, 0.03, 0.02, 0.035), E(-0.08, -0.14, 0.2, 0.04, 0.02, 0.035)]),
                         ("米", [E(0, -0.26, 0.64, 0.07, 0.04, 0.045)])], eyes=[(-0.09, -0.19, 0.75), (0.09, -0.19, 0.75)])
    A["狐"] = dict(pose="sit", h=0.4, body=sit("狐", [E(0, -0.22, 0.62, 0.08, 0.1, 0.055)] + ears(0.17, 0.95, 0.075, 0.12)
                  + chain([(0.12, 0.22, 0.08), (0.27, 0.16, 0.11), (0.33, 0.0, 0.15)], 0.095)),
                  parts=[("白", [E(0, -0.2, 0.58, 0.11, 0.07, 0.06), E(0, -0.13, 0.33, 0.11, 0.07, 0.14), E(0.33, -0.05, 0.2, 0.07)]),
                         ("深", [E(0, -0.32, 0.63, 0.028, 0.022, 0.022)] + ears(0.18, 1.03, 0.028, 0.04))], eyes=[(-0.085, -0.2, 0.73), (0.085, -0.2, 0.73)])
    A["鲸"] = dict(pose="lie", h=0.24, body=[E(0, -0.05, 0.19, 0.26, 0.34, 0.19), E(0, 0.3, 0.15, 0.11, 0.18, 0.09),
                   E(-0.12, 0.48, 0.17, 0.13, 0.07, 0.035), E(0.12, 0.48, 0.17, 0.13, 0.07, 0.035), E(-0.27, -0.05, 0.08, 0.1, 0.07, 0.035), E(0.27, -0.05, 0.08, 0.1, 0.07, 0.035)],
                   parts=[("白", [E(0, -0.13, 0.08, 0.2, 0.26, 0.08)])], eyes=[(-0.13, -0.34, 0.22), (0.13, -0.34, 0.22)])
    A["鸭"] = dict(pose="sit", h=0.3, body=[E(0, 0.03, 0.27, 0.24, 0.26, 0.25), E(0, -0.07, 0.68, 0.21, 0.2, 0.2), E(0, 0.26, 0.34, 0.09, 0.09, 0.09),
                  E(-0.24, 0.04, 0.29, 0.05, 0.14, 0.11), E(0.24, 0.04, 0.29, 0.05, 0.14, 0.11)],
                  parts=[("橙", [E(0, -0.29, 0.64, 0.1, 0.09, 0.04), E(-0.1, -0.18, 0.035, 0.08, 0.11, 0.035), E(0.1, -0.18, 0.035, 0.08, 0.11, 0.035)])],
                  eyes=[(-0.085, -0.22, 0.74), (0.085, -0.22, 0.74)])


def more_toys():
    """再添十只（合起来二十四只）：堆到沙发上、脚边和床上。高过 0.3 的都在两窗之间（y 6.41~8.09）。"""
    add_animals()
    Z0, drop, kit, ROOM = G["Z0"], G["drop"], G["kit"], G["ROOM"]
    out = []

    def put(key, x, y, rot, h, z_from=None, floor=None, sink=0.035, tri=750, clamp=True):
        t = G["make_plush"](key, h=h, name="KID_玩偶_" + key, target=tri)
        drop(t, x, y, rot, sink, floor_z=floor, z_from=z_from)
        kit.tag(t, room=ROOM, label_zh="毛绒玩偶·" + key, clickable=True, float_ok=True, x_group="玩偶堆")
        if clamp:
            bpy.context.view_layer.update()
            ys = [(t.matrix_world @ v.co).y for v in t.data.vertices]
            if min(ys) < 6.41:
                t.location.y += 6.41 - min(ys)
            elif max(ys) > 8.09:
                t.location.y -= max(ys) - 8.09
        out.append(t)
        return t
    zb = G["DECK_T"]
    put("熊猫", 17.45, 7.62, -130, 0.34, z_from=zb + 1.0, floor=zb, sink=0.03, clamp=False)      # 楼上大床上
    put("象", 18.0, 6.5, -120, 0.32, z_from=zb + 0.6, floor=zb, sink=0.01, clamp=False)          # 楼上软垫上

    def heap(key, nm, x, y, h, rz, rx=0, ry=0, top_=False):
        t = G["make_plush"](key, h=h * 1.18, name="KID_玩偶_" + nm, target=1150)
        pile_put(t, x, y, rx, ry, rz, 0.022, top_)
        kit.tag(t, room=ROOM, label_zh="毛绒玩偶·" + key, clickable=True, float_ok=True, x_group="玩偶堆")
        out.append(t)

    def zodiac(key, x, y, h, rz, rx=0, ry=0, top_=False):
        t = G["make_plush"](key, h=h * 1.18, target=1150)
        pile_put(t, x, y, rx, ry, rz, 0.022, top_)
        kit.tag(t, room=ROOM, label_zh="毛绒玩偶·" + key, clickable=True, float_ok=True,
                x_zodiac=G["ZODIAC_ORDER"].index(key) + 1, x_group="十二生肖玩偶沙发")

    def lib_rabbit(x, y, rz, top_=True):
        o = G["place"]("plush_rabbit", (x, y, Z0 + 2.0), rz, 1.15, name="KID_毛绒生肖_兔", room=ROOM)
        G["decimate_to"](o, 300 if low() else 1400)
        pile_put(o, x, y, 0, 0, rz, 0.022, top_)
        kit.tag(o, room=ROOM, label_zh="毛绒玩偶·兔", clickable=True, float_ok=True,
                x_zodiac=G["ZODIAC_ORDER"].index("兔") + 1, x_group="十二生肖玩偶沙发")
        G["lib_eyes"](o, "兔")
    # 底层补齐（两边靠窗一侧和背后）
    heap("熊猫", "熊猫_2", 22.55, 5.92, 0.43, -62, ry=6)
    heap("象", "象_2", 22.10, 5.92, 0.36, -52, rx=-5)
    heap("鹿", "鹿_2", 22.60, 8.62, 0.45, -112, ry=-6)
    heap("熊猫", "熊猫_3", 22.12, 8.58, 0.39, -122)
    # 前面、缝里的小只（先落地，好给上层垫着）
    heap("猫", "猫", 22.06, 6.44, 0.28, -76, rx=8)
    heap("鸭", "鸭_2", 22.08, 8.50, 0.24, -126, ry=-10)
    # 第二层：爬到大只身上和大熊胳膊上，挤着、歪着
    heap("熊", "小熊_2", 22.56, 6.04, 0.37, -66, rx=-8, ry=8, top_=True)
    zodiac("猴", 22.80, 6.50, 0.36, -74, rx=-6, ry=8, top_=True)
    lib_rabbit(22.98, 6.42, -80)
    heap("狐", "狐", 22.30, 6.22, 0.34, -84, ry=-12, top_=True)
    heap("狮", "狮", 22.62, 8.30, 0.39, -116, rx=6, top_=True)
    heap("熊", "小熊_1", 22.26, 8.46, 0.36, -122, ry=-10, top_=True)
    heap("狐", "狐_2", 22.84, 8.02, 0.34, -102, ry=12, top_=True)
    zodiac("蛇", 22.36, 8.06, 0.26, -112, rx=-5, top_=True)
    heap("猫", "猫_2", 22.66, 7.94, 0.31, -104, rx=8, ry=-8, top_=True)
    heap("企鹅", "企鹅", 23.04, 7.90, 0.33, -108, ry=7, top_=True)
    zodiac("鸡", 22.96, 6.62, 0.27, -82, ry=10, top_=True)
    # 第三层：大熊肩上
    heap("白猫", "白猫_2", 23.14, 6.90, 0.31, -86, top_=True)
    heap("鸭", "鸭", 23.14, 7.60, 0.27, -100, top_=True)
    heap("鲸", "鲸", 22.20, 8.66, 0.13, -112, rx=6, top_=True)
    bpy.context.view_layer.update()
    kit.log("玩偶沙发一堆：大熊之外 %d 只" % (len(PILE) - 3))
    put("鹿", 18.24, 8.92, -115, 0.36, z_from=zb + 1.0, floor=zb, sink=0.03, clamp=False)
    put("白猫", 16.95, 5.55, 45, 0.28, z_from=zb + 0.6, floor=zb, sink=0.008, clamp=False)
    return out


def toy_objects():
    pre = ("KID_毛绒生肖_", "KID_床上小玩偶_", "KID_玩偶_")
    return [o for o in G["COLL"].all_objects if o.type == "MESH" and o.name.startswith(pre) and "绣眼" not in o.name]


def tags_and_fur():
    """每只玩偶缝一个布标（网页也有）；高精版再长细毛、缝一道线（只在 .blend 里，不导网页）。"""
    MB, M = G["MB"], G["M"]
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    toys = toy_objects()
    stitch = []
    for o in toys:
        mw = o.matrix_world
        vs = [mw @ v.co for v in o.data.vertices]
        tree = BVHTree.FromPolygons(vs, [list(p.vertices) for p in o.data.polygons])
        lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
        hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
        c = (lo + hi) / 2
        fwd = (mw.to_3x3() @ Vector((0, -1, 0)))
        fwd.z = 0
        fwd.normalize()
        side = Vector((-fwd.y, fwd.x, 0))
        hit = tree.ray_cast(Vector((c.x, c.y, lo.z + (hi.z - lo.z) * 0.22)) + (side + fwd * 0.6).normalized() * 1.0, -(side + fwd * 0.6).normalized())
        if hit[0] is not None:
            p, nr = hit[0], hit[1].normalized()
            r = Vector((0, 0, 1)).cross(nr).normalized()
            up = nr.cross(r)
            q = [p + nr * 0.006 + r * sx * 0.022 + up * sz * 0.015 for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            _sew(o, q, M["布标"])
        for k in range(8):
            z = lo.z + (hi.z - lo.z) * (0.16 + 0.26 * k / 7)
            h2 = tree.ray_cast(Vector((c.x, c.y, z)) + fwd * 1.0, -fwd)
            if h2[0] is not None:
                stitch.append((h2[0] + h2[1].normalized() * 0.011, side))
    if low():
        return
    coll = bpy.data.collections.new("KID_毛")
    bpy.context.scene.collection.children.link(coll)
    r = random.Random(77)
    skip = ("玩偶绣眼", "玩偶眼光", "玩偶腮红", "布标")
    eyes = []
    groups = {}
    cush = bpy.data.objects.get("KID_玩偶沙发_大坐垫")
    for o in toys + ([cush] if cush else []):
        mw = o.matrix_world
        me = o.data
        me.calc_loop_triangles()
        names = [m.name if m else "" for m in me.materials]
        eye = [mw @ me.vertices[v].co for p in me.polygons if any(s in names[p.material_index] for s in skip[:2]) for v in p.vertices]
        cell = {}
        for e in eye:
            cell.setdefault((int(e.x * 25), int(e.y * 25), int(e.z * 25)), True)
        dens = 5200 if o is cush else 15000
        ln = 0.0075 if o is cush else 0.013
        for t in me.loop_triangles:
            mn = names[me.polygons[t.polygon_index].material_index]
            if any(s in mn for s in skip):
                continue
            a, b, c = (mw @ me.vertices[i].co for i in t.vertices)
            cr = (b - a).cross(c - a)
            area = cr.length / 2
            if area < 1e-9:
                continue
            nr = cr.normalized()
            k = area * dens
            cnt = int(k) + (1 if r.random() < k - int(k) else 0)
            for _ in range(cnt):
                u, v = r.random(), r.random()
                if u + v > 1:
                    u, v = 1 - u, 1 - v
                p = a + (b - a) * u + (c - a) * v
                if (int(p.x * 25), int(p.y * 25), int(p.z * 25)) in cell:
                    continue
                tang = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
                tang -= nr * tang.dot(nr)
                d = (nr * 0.62 + tang * 0.75 + Vector((0, 0, -0.3))).normalized()
                L = ln * r.uniform(0.65, 1.35)
                p1 = p + d * L * 0.55
                p2 = p1 + (d * 0.55 + Vector((0, 0, -0.45))) * L * 0.5
                groups.setdefault(mn, []).extend((p, p1, p2))
    mat = G["mat"]
    for mn, pts in groups.items():
        n = len(pts) // 3
        if not n:
            continue
        crv = bpy.data.hair_curves.new("KID_毛_" + mn)
        crv.add_curves([3] * n)
        crv.attributes["position"].data.foreach_set("vector", [c for p in pts for c in p])
        rad = crv.attributes.get("radius") or crv.attributes.new("radius", "FLOAT", "POINT")
        rad.data.foreach_set("value", [0.00062, 0.00042, 0.00012] * n)
        hexc = HAIR_HEX.get(mn) or ("#EFE6D6" if ("羊" in mn or "Material" in mn) else "#D8CEC4")
        m = bpy.data.materials.new("KID5_细毛_" + mn)
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        lin = mat.hex2lin(hexc)
        b.inputs["Base Color"].default_value = tuple(min(1.0, c * 1.08) for c in lin[:3]) + (1.0,)
        b.inputs["Roughness"].default_value = 0.85
        b.inputs["Specular IOR Level"].default_value = 0.15
        crv.materials.append(m)
        coll.objects.link(bpy.data.objects.new("KID_毛_" + mn, crv))
    mb = MB()
    mb.mats = []
    for p, side in stitch:
        mb.seg(p - side * 0.006 + Vector((0, 0, -0.002)), p + side * 0.006 + Vector((0, 0, 0.002)), 0.0022, 0.0022, M["深线"])
    so = mb.obj("KID_玩偶缝线")
    if so:
        G["COLL"].objects.unlink(so)
        coll.objects.link(so)
    print("细毛根数：%d，缝线 %d 针" % (sum(len(v) // 3 for v in groups.values()), len(stitch)))


# =========================================================================== 网页档料子贴图
RULES = (  # (名字里含, 颜色图, 一张图几米, 要不要乘底色, 法线, 法线几米, 强度, 粗糙度图)
    ("Ceramic", "v5_素色.jpg", 0.4, True, "v5_法_漆.png", 0.3, 0.2, "v5_糙_瓦.jpg"),
    ("花梨浅", "v5_素色.jpg", 0.6, True, "v6_花梨_法线.png", 0.9, 0.5, "v6_花梨_orm.jpg"),
    ("朱红漆", "v5_朱漆.jpg", 0.7, False, "v5_法_漆.png", 0.35, 0.35, "v5_糙_漆.jpg"),
    ("枣红漆", "v5_素色.jpg", 0.6, True, "v5_法_漆.png", 0.35, 0.35, "v5_糙_漆.jpg"),
    ("群青漆", "v5_素色.jpg", 0.6, True, "v5_法_漆.png", 0.35, 0.35, "v5_糙_漆.jpg"),
    ("石青漆", "v5_素色.jpg", 0.6, True, "v5_法_漆.png", 0.35, 0.35, "v5_糙_漆.jpg"),
    ("黑漆", "v5_素色.jpg", 0.6, True, "v5_法_漆.png", 0.35, 0.35, "v5_糙_漆.jpg"),
    ("汉白玉", "v5_汉白玉.jpg", 1.0, False, "v5_法_石.png", 0.4, 0.5, "v5_糙_石.jpg"),
    ("缎", "v5_缎色.jpg", 0.16, True, "v5_法_织.png", 0.12, 0.6, "v5_糙_布.jpg"),
    ("床垫布", "v5_缎色.jpg", 0.16, True, "v5_法_织.png", 0.12, 0.7, "v5_糙_布.jpg"),
    ("纱幔", "v5_缎色.jpg", 0.16, True, "v5_法_织.png", 0.12, 0.6, "v5_糙_布.jpg"),
    ("绸帘", "v5_缎色.jpg", 0.2, True, "v5_法_织.png", 0.12, 0.6, "v5_糙_布.jpg"),
    ("乳胶漆", "v5_素色.jpg", 1.2, True, "v5_法_灰泥.png", 0.8, 0.45, "v5_糙_泥.jpg"),
    ("天花白", "v5_素色.jpg", 1.2, True, "v5_法_灰泥.png", 0.8, 0.45, "v5_糙_泥.jpg"),
    ("灰砖", "v5_素色.jpg", 0.5, True, "v5_法_石.png", 0.4, 0.8, "v5_糙_泥.jpg"),
    ("砖缝", "v5_素色.jpg", 0.5, True, "v5_法_石.png", 0.4, 0.8, "v5_糙_泥.jpg"),
    ("防滑地砖", "v5_素色.jpg", 0.5, True, "v5_法_石.png", 0.3, 0.6, "v5_糙_石.jpg"),
    ("白瓷", "v5_素色.jpg", 0.4, True, "v5_法_漆.png", 0.3, 0.2, "v5_糙_瓦.jpg"),
    ("钴蓝釉", "v5_素色.jpg", 0.4, True, "v5_法_漆.png", 0.3, 0.3, "v5_糙_瓦.jpg"),
    ("金属_金色", "v5_素色.jpg", 0.25, True, "v5_法_漆.png", 0.12, 0.5, "v5_糙_铜.jpg"),
    ("黄铜", "v5_素色.jpg", 0.25, True, "v5_法_漆.png", 0.12, 0.5, "v5_糙_铜.jpg"),
    ("兽首铜", "v5_素色.jpg", 0.2, True, "v5_法_石.png", 0.12, 0.4, "v5_糙_铜.jpg"),
)


def face_spots(me, k):
    """v6b：眼、鼻、嘴（绣眼、眼光）每块一个 (心, 朝外方向, 半径)，网格本地坐标。k = 1 / 物体缩放。"""
    names = [m.name if m else "" for m in me.materials]
    feat = [p for p in me.polygons if "玩偶绣眼" in names[p.material_index] or "玩偶眼光" in names[p.material_index]]
    body = {i for p in me.polygons if "毛绒" in names[p.material_index] for i in p.vertices}
    body = body or {i for p in me.polygons if "毛壳" not in names[p.material_index] for i in p.vertices}
    link = {}
    for p in feat:
        for i in p.vertices:
            link.setdefault(i, set()).update(p.vertices)
    spots, seen = [], set()
    for i in link:
        if i in seen:
            continue
        group, todo = [], [i]
        seen.add(i)
        while todo:
            a = todo.pop()
            group.append(a)
            for b in link[a] - seen:
                seen.add(b)
                todo.append(b)
        pts = [me.vertices[a].co for a in group]
        c = sum(pts, Vector()) / len(pts)
        near = sorted(body, key=lambda a: (me.vertices[a].co - c).length)
        near = [a for a in near if (me.vertices[a].co - c).length < 0.035 * k] or near[:12]
        n = sum((me.vertices[a].normal for a in near), Vector()).normalized()
        r = max((q - c - n * (q - c).dot(n)).length for q in pts)
        spots.append((c, n, r))
    return spots


def cut_face_fur(bm, faces, spots, k):
    """faces（毛壳面）里挡在五官正前方的删掉，边上多让 5 毫米。返回删了几面。"""
    from mathutils.geometry import closest_point_on_tri
    cut = set()
    for c, n, r in spots:
        for f in faces:
            rel = [v.co - c for v in f.verts]
            h = [q.dot(n) for q in rel]
            if max(h) < -0.015 * k or min(h) > 0.05 * k or (sum(rel, Vector()) / len(rel)).length > r + 0.09 * k:
                continue
            flat = [q - n * x for q, x in zip(rel, h)]
            if any(closest_point_on_tri(Vector(), flat[0], flat[i], flat[i + 1]).length < r + 0.005 * k
                   for i in range(1, len(flat) - 1)):
                cut.add(f)
    if cut:
        bmesh.ops.delete(bm, geom=list(cut), context="FACES")
    return len(cut)


def fur_shell():
    """网页和手机也看得见绒毛边：每只玩偶外面套一层抠图毛壳，并进同一件里（抓起来一起走）。本体减面，总面数基本不变。"""
    if low():
        return
    mat = G["mat"]
    skip = ("玩偶绣眼", "玩偶眼光", "玩偶腮红", "布标", "缝线")

    def shell_mat(src):
        nm = "KID_毛壳_" + src.split("毛绒_")[-1]
        if nm not in bpy.data.materials:
            hexc = HAIR_HEX.get(src) or ("#EFE6D6" if ("羊" in src or "Material" in src) else "#D8CEC4")
            lin = mat.hex2lin(hexc)
            m = new_mat(nm, 0.95)
            b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            b.inputs["Specular IOR Level"].default_value = 0.1
            dress(m, color="v6_毛壳.png", cscale=(4, 4), tint=tuple(min(1.0, c * 1.12 + 0.01) for c in lin[:3]) + (1.0,), alpha=True)
            m.use_backface_culling = False
        return bpy.data.materials[nm]
    toys = toy_objects()
    bear = bpy.data.objects.get("KID_玩偶_大熊")
    done = 0
    for o in ([bear] if bear else []) + [t for t in toys if t is not bear]:
        big = o is bear
        G["decimate_to"](o, 6000 if big else 780)
        base = o.data
        sh = base.copy()
        tmp = bpy.data.objects.new("tmp_毛壳", sh)
        G["decimate_to"](tmp, 1400 if big else 380)
        sh = tmp.data
        bpy.data.objects.remove(tmp, do_unlink=True)
        names = [m.name if m else "" for m in base.materials]
        bm = bmesh.new()
        bm.from_mesh(sh)
        bm.faces.ensure_lookup_table()
        drop_ = [f for f in bm.faces if any(k in names[f.material_index] for k in skip)]
        if drop_:
            bmesh.ops.delete(bm, geom=drop_, context="FACES")
        bm.normal_update()
        off = (0.012 if big else 0.009) / max(0.05, max(o.matrix_world.to_scale()))
        move = {v: v.normal.copy() * off for v in bm.verts}
        for v, d in move.items():
            v.co += d
        k = 1.0 / max(0.05, max(o.matrix_world.to_scale()))
        cut_face_fur(bm, list(bm.faces), face_spots(base, k), k)          # v6b：五官露出来
        add = []
        for f in bm.faces:
            sm = shell_mat(names[f.material_index])
            if sm not in add:
                add.append(sm)
            f.material_index = len(names) + add.index(sm)
            f.smooth = True
        bm.to_mesh(sh)
        bm.free()
        both = bmesh.new()
        both.from_mesh(base)
        both.from_mesh(sh)
        new = base.copy()
        new.name = base.name + "_毛"
        for m in add:
            new.materials.append(m)
        both.to_mesh(new)
        both.free()
        o.data = new
        done += 1
    G["kit"].log("毛壳：%d 只" % done)


def _islands(me, key):
    """料名带 key 的面（不算毛壳）按共点连成块。回 [(心, 最大半宽, 顶点坐标, 面号)]。"""
    names = [m.name if m else "" for m in me.materials]
    faces = [p for p in me.polygons if key in names[p.material_index] and "毛壳" not in names[p.material_index]]
    root = {}

    def find(a):
        while root.setdefault(a, a) != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    for p in faces:
        for b in p.vertices[1:]:
            root[find(b)] = find(p.vertices[0])
    groups = {}
    for p in faces:
        groups.setdefault(find(p.vertices[0]), []).append(p.index)
    out = []
    for ids in groups.values():
        vs = [me.vertices[i].co.copy() for i in {i for f in ids for i in me.polygons[f].vertices}]
        lo, hi = Vector([min(v[a] for v in vs) for a in range(3)]), Vector([max(v[a] for v in vs) for a in range(3)])
        out.append(((lo + hi) / 2, max(hi - lo) / 2, vs, ids))
    return out


def _face_frame(me, body, tree, c0, mid, reach, k):
    """脸上一点的切面：返回 (面心, 朝外, 右, 上, 贴皮函数)。"""
    order = sorted(body, key=lambda i: (me.polygons[i].center - c0).length)
    near = [i for i in order if (me.polygons[i].center - c0).length < reach]
    near = near if len(near) >= 8 else order[:8]
    n = Vector()
    for i in near:
        v = me.polygons[i].normal * me.polygons[i].area
        n += v if v.dot(c0 - mid) >= 0 else -v
    n.normalize()
    right = Vector((0, 0, 1)).cross(n).normalized()
    up = n.cross(right)
    hit = tree.ray_cast(c0 + n * 0.05 * k, -n, 0.1 * k)
    face = hit[0] if hit[0] is not None else c0

    def surf(u, v):
        start = face + right * u + up * v + n * 0.04 * k
        h = tree.ray_cast(start, -n, 0.08 * k)
        t = h[3] if h[0] is not None and abs(h[3] - 0.04 * k) < 0.016 * k else 0.04 * k
        return start - n * t
    return face, n, right, up, surf


def _disc_mesh(bm, point, seg, rings, mi, n, uvmap=None):
    """中心 + 几圈拼成的小鼓面；point(相对半径, 角) 给坐标；面一律朝外。"""
    c = bm.verts.new(point(0.0, 0.0))
    loops = [[bm.verts.new(point(q, 2 * math.pi * i / seg)) for i in range(seg)] for q in rings]
    faces = [bm.faces.new((c, loops[0][i], loops[0][(i + 1) % seg])) for i in range(seg)]
    for a, b in zip(loops[:-1], loops[1:]):
        faces += [bm.faces.new((a[i], b[i], b[(i + 1) % seg], a[(i + 1) % seg])) for i in range(seg)]
    for f in faces:
        f.normal_update()
        if f.normal.dot(n) < 0:
            f.normal_flip()
        f.material_index = mi
        f.smooth = True
        lay = bm.loops.layers.uv.active
        if uvmap and lay:                      # (原点, 右, 上, 基准 UV, 每米多少 UV)
            o, right, up, base, dens = uvmap
            for lp in f.loops:
                lp[lay].uv = (base[0] + (lp.vert.co - o).dot(right) * dens, base[1] + (lp.vert.co - o).dot(up) * dens)


def _uv_of(me, ids):
    """一组面的 UV 中心和密度（UV / 米）。"""
    lay = me.uv_layers.active
    if not lay:
        return (0.0, 0.0), 0.0
    pts, ratio = [], []
    for i in ids:
        lp = list(me.polygons[i].loop_indices)
        for a, b in zip(lp, lp[1:] + lp[:1]):
            u, v = lay.data[a].uv, lay.data[b].uv
            e = (me.vertices[me.loops[a].vertex_index].co - me.vertices[me.loops[b].vertex_index].co).length
            pts.append(u.copy())
            if e > 1e-6:
                ratio.append((u - v).length / e)
    ratio.sort()
    mid = sum(pts, pts[0] * 0) / len(pts)
    return (mid.x, mid.y), ratio[len(ratio) // 2] if ratio else 0.0


MOUTH = {"猫": ("米", "白"), "猫_2": ("米", "白"), "白猫": ("米",), "白猫_2": ("米",), "狐": ("白",), "狐_2": ("白",),
         "鹿": ("米",), "鹿_2": ("米",), "狮": ("米",)}
NOSE = {"猫": "粉", "猫_2": "粉", "白猫": "粉", "白猫_2": "粉", "狐": "深", "狐_2": "深", "鹿": "深", "鹿_2": "深", "狮": "深"}


def _mouth_blush(o, k):
    """v7：陷进毛壳里的嘴换成鼓起的整块圆嘴 + 一粒小鼻子；腮红换成两个圆粉团；猪原来没有腮红，添上。"""
    me = o.data
    names = [m.name if m else "" for m in me.materials]
    short = o.name.split("玩偶_")[-1].split("生肖_")[-1]
    eyes = [e[0] for e in _islands(me, "玩偶绣眼")]
    if len(eyes) != 2:
        return
    UP = Vector((0, 0, 1))
    mideye, d = (eyes[0] + eyes[1]) / 2, (eyes[0] - eyes[1]).length
    side = (eyes[0] - eyes[1]).normalized()
    eye_r = min(0.019 * k, max(0.011 * k, 0.18 * d))
    blush = _islands(me, "玩偶腮红")
    mouth, nose = [], []
    if short in MOUTH:
        cand = [b for key in MOUTH[short] for b in _islands(me, "毛绒_" + key) if mideye.z - b[0].z > 0.01 * k
                and (b[0] - mideye).length < 1.3 * d + 0.03 * k and 2 * b[1] < 0.1 * k and len(b[3]) >= 8]
        if cand:
            mouth = [min(cand, key=lambda b: (b[0] - mideye).length)]
            reach = (0.09 if short.startswith("狐") else 0.045) * k
            near = [b for b in _islands(me, "毛绒_" + NOSE[short]) if len(b[3]) <= 12 and 2 * b[1] < 0.02 * k
                    and (b[0] - mouth[0][0]).length < reach and mideye.z - b[0].z > 0.005 * k and abs((b[0] - mideye).dot(side)) < 0.012 * k]
            nose = sorted(near, key=lambda b: (b[0] - mouth[0][0]).length)[:1]
        else:
            G["kit"].log("嘴没认出来：%s" % o.name)
    add_blush = "猪" in short and not blush
    if not blush and not mouth and not add_blush:
        return
    old = [i for b in blush + mouth + nose for i in b[3]]
    body, tree, mid = _body_tree(me, set(old))
    r = min(0.0135 * k, max(0.0095 * k, 0.16 * d))
    if add_blush:
        if G["M"]["腮红"].name not in names:
            me.materials.append(G["M"]["腮红"])
            names.append(G["M"]["腮红"].name)
        mi_blush, uv_blush = names.index(G["M"]["腮红"].name), ((0.0, 0.0), 0.0)
        spots_b = [(mi_blush, uv_blush, e + side * s_ * 0.024 * k - UP * 0.022 * k) for s_, e in zip((1, -1), eyes)]
    else:
        spots_b = [(me.polygons[b[3][0]].material_index, _uv_of(me, b[3]), b[0]) for b in blush]
        if short == "猴" and len(spots_b) == 2:        # 猴脸是贴片，原腮红在边上鼓出轮廓：按两眼往下定位
            spots_b.sort(key=lambda x: (x[2] - mideye).dot(side), reverse=True)
            spots_b = [(x[0], x[1], e + side * s_ * 0.004 * k - UP * 0.029 * k) for x, s_, e in zip(spots_b, (1, -1), eyes)]
    todo, spots, mc, ma = [], [], None, 0.0      # todo: (点函数, 段, 圈, 料号, 朝向, UV)
    if mouth:
        mi_m, uv_m = me.polygons[mouth[0][3][0]].material_index, _uv_of(me, mouth[0][3])
        if nose:
            mi_n, uv_n = me.polygons[nose[0][3][0]].material_index, _uv_of(me, nose[0][3])
        else:
            mi_n = next((i for i, m in enumerate(names) if m.endswith("毛绒_" + NOSE[short])), mi_m)
            uv_n = uv_m
    if mouth and short.startswith("狐") and nose:
        # 狐是尖嘴：贴皮会起刺，扣一个扁圆球在嘴尖上
        n = _face_frame(me, body, tree, eyes[0], mid, 0.03 * k, k)[1] + _face_frame(me, body, tree, eyes[1], mid, 0.03 * k, k)[1]
        n.normalize()
        right = UP.cross(n).normalized()
        up = n.cross(right)
        a = min(0.026 * k, max(0.022 * k, 0.38 * d))
        b = 0.80 * a
        c = nose[0][0] - n * 0.006 * k - up * 0.28 * b
        for sg, depth in ((1, 0.012 * k), (-1, 0.009 * k)):
            def ball(q, t, c=c, n=n, right=right, up=up, a=a, b=b, sg=sg, depth=depth):
                return c + right * (q * a * math.cos(t)) + up * (q * b * math.sin(t)) + n * (sg * depth * math.sqrt(max(1 - q * q, 0)))
            todo.append((ball, 24, (0.5, 0.8, 0.95, 1.0), mi_m, n * sg, (c, right, up) + uv_m))

        def tip(q, t, c=c, n=n, right=right, up=up, a=a, b=b):
            u, v = q * 0.0085 * k * math.cos(t), 0.28 * b + q * 0.0065 * k * math.sin(t)
            base = 0.012 * k * math.sqrt(max(1 - (u / a) ** 2 - (v / b) ** 2, 0))
            return c + right * u + up * v + n * (base - 0.0004 * k + 0.0045 * k * math.sqrt(max(1 - q * q, 0)))
        todo.append((tip, 20, (0.5, 0.85, 1.0), mi_n, n, (c, right, up) + uv_n))
        mc, ma = c, a
        spots.append((c, n, a - 0.002 * k))
    elif mouth:
        a = min(0.031 * k, max(0.022 * k, 0.40 * d))
        b = 0.80 * a
        c0 = nose[0][0] - UP * 0.35 * b if nose else mouth[0][0]
        face, n, right, up, surf = _face_frame(me, body, tree, c0, mid, a, k)

        def lip(u, v, surf=surf, n=n, a=a, b=b):
            q = min(math.hypot(u / a, v / b), 1.0)
            return surf(u, v) + n * (-0.0005 * k + 0.0065 * k * math.sqrt(max(1 - q ** 4, 0)))
        todo.append((lambda q, t, lip=lip, a=a, b=b: lip(q * a * math.cos(t), q * b * math.sin(t)),
                     28, (0.45, 0.75, 0.92, 1.0), mi_m, n, (face, right, up) + uv_m))
        nr = min(0.0075 * k, max(0.0058 * k, 0.11 * d))

        def tip(q, t, lip=lip, n=n, b=b, nr=nr):
            p = lip(q * 1.25 * nr * math.cos(t), 0.30 * b + q * 0.9 * nr * math.sin(t))
            return p + n * (-0.0003 * k + 0.0045 * k * math.sqrt(max(1 - q * q, 0)))
        todo.append((tip, 20, (0.5, 0.85, 1.0), mi_n, n, (face, right, up) + uv_n))
        mc, ma = face, a
        spots.append((face, n, a - 0.002 * k))
    for mi_b, uv_b, c0 in spots_b:
        n = _face_frame(me, body, tree, c0, mid, 0.02 * k, k)[1]
        for c_, gap in [(e, eye_r + r + 0.001 * k) for e in eyes] + ([(mc, ma + 0.9 * r)] if mc is not None else []):
            v = c0 - c_
            v -= n * v.dot(n)
            if v.length < gap:
                c0 = c0 + v.normalized() * (gap - v.length)
        face, n, right, up, surf = _face_frame(me, body, tree, c0, mid, 0.02 * k, k)

        def puff(q, t, surf=surf, n=n):
            return surf(q * r * math.cos(t), q * r * math.sin(t)) + n * (-0.0005 * k + 0.006 * k * math.sqrt(max(1 - q * q, 0)))
        todo.append((puff, 20, (0.6, 0.9, 1.0), mi_b, n, (face, right, up) + uv_b))
        spots.append((face, n, r - 0.003 * k))

    def add(bm):
        for point, seg, rings, mi, n, uvmap in todo:
            _disc_mesh(bm, point, seg, rings, mi, n, uvmap)
    _swap(o, old, spots, add, k)


def _body_tree(me, skip_ids=()):
    from mathutils.bvhtree import BVHTree
    names = [m.name if m else "" for m in me.materials]
    body = [p.index for p in me.polygons if p.index not in skip_ids and "毛绒" in names[p.material_index] and "毛壳" not in names[p.material_index]]
    body = body or [p.index for p in me.polygons if not any(x in names[p.material_index] for x in ("毛壳", "眼", "腮红", "布标"))]
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(me.polygons[i].vertices) for i in body])
    mid = sum((me.polygons[i].center for i in body), Vector()) / len(body)
    return body, tree, mid


def _swap(o, old_ids, spots, add, k):
    """删旧面 → 毛壳在 spots 处让开 → add(bm) 建新面。"""
    me = o.data
    names = [m.name if m else "" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    old = [bm.faces[i] for i in old_ids]
    shell = [f for f in bm.faces if "毛壳" in names[f.material_index]]
    bmesh.ops.delete(bm, geom=old, context="FACES")
    cut_face_fur(bm, shell, spots, k)
    add(bm)
    bm.to_mesh(me)
    bm.free()


def _round_patches(o, k):
    """熊猫的黑眼圈（低面数六角块）换成 28 边的圆滑椭圆。"""
    import numpy as np
    me = o.data
    eyes = _islands(me, "玩偶绣眼")
    patches = [b for b in _islands(me, "毛绒_黑") if 8 <= len(b[3]) <= 24 and 2 * b[1] < 0.08 * k
               and min((b[0] - e[0]).length for e in eyes) < 0.05 * k]
    if len(patches) != 2:
        G["kit"].log("熊猫眼圈没认出来：%s %d" % (o.name, len(patches)))
        return
    old = [i for b in patches for i in b[3]]
    mi = me.polygons[old[0]].material_index
    body, tree, mid = _body_tree(me, set(old))
    todo, spots = [], []
    for c0, _, vs, _ids in patches:
        face, n, right, up, surf = _face_frame(me, body, tree, c0, mid, 0.035 * k, k)
        uv = np.array([((v - c0).dot(right), (v - c0).dot(up)) for v in vs])
        _, axes = np.linalg.eigh(np.cov(uv.T))
        half = np.abs(uv @ axes).max(0) * 0.96
        h = min(0.0055 * k, max(0.003 * k, max((v - face).dot(n) for v in vs)))

        def point(q, a, surf=surf, n=n, axes=axes, half=half, h=h):
            u, v = axes @ (half * np.array((q * math.cos(a), q * math.sin(a))))
            return surf(float(u), float(v)) + n * (-0.0006 * k + (h + 0.0006 * k) * math.sqrt(max(1 - q ** 4, 0)))
        todo.append((point, n))
        spots.append((face, n, float(half.max()) - 0.003 * k))

    def add(bm):
        for point, n in todo:
            _disc_mesh(bm, point, 28, (0.47, 0.83, 0.95, 1.0), mi, n)
    _swap(o, old, spots, add, k)


def round_eyes():
    """v7：小玩偶减面以后眼睛成了菱形、三角。套完毛壳再换成贴脸的圆眼（24 边黑眼珠 + 白高光）。
    大熊、兔、羊的眼睛是单独的绣眼件，本来就圆，不动。现成网页 GLB 的同一改法在 qa/modules/KID/v7/圆圈.py、圆眼.py、嘴腮.py。"""
    keep = ("KID_玩偶_大熊", "KID_毛绒生肖_兔", "KID_毛绒生肖_羊")
    done = 0
    for o in toy_objects():
        if o.name in keep:
            continue
        if o.data.users > 1:
            o.data = o.data.copy()
        k = 1.0 / max(0.05, max(o.matrix_world.to_scale()))
        if "熊猫" in o.name:
            _round_patches(o, k)
        me = o.data
        lights = _islands(me, "玩偶眼光")
        eyes = [e for e in _islands(me, "玩偶绣眼") if any((g[0] - e[0]).length < e[1] + 0.015 * k for g in lights)]
        if len(eyes) != 2:
            G["kit"].log("圆眼跳过：%s 认出 %d 只眼" % (o.name, len(eyes)))
            continue
        lights = [g for g in lights if any((g[0] - e[0]).length < e[1] + 0.015 * k for e in eyes)]
        old = [i for x in eyes + lights for i in x[3]]
        mi_eye, mi_light = me.polygons[eyes[0][3][0]].material_index, me.polygons[lights[0][3][0]].material_index
        body, tree, mid = _body_tree(me)
        d = (eyes[0][0] - eyes[1][0]).length / k
        r = min(0.019, max(0.011, 0.18 * d))
        h = min(0.010, max(0.006, 0.6 * r)) * k
        r *= k
        todo, spots = [], []
        for c0, *_ in eyes:
            face, n, right, up, surf = _face_frame(me, body, tree, c0, mid, 1.8 * r, k)

            def ball(u, v, surf=surf, n=n, r=r, h=h):
                q = min(math.hypot(u, v) / r, 1.0)
                return surf(u, v) + n * (-0.0006 * k + (h + 0.0006 * k) * math.sqrt(1 - q * q))

            def eye(q, a, ball=ball, r=r):
                return ball(q * r * math.cos(a), q * r * math.sin(a))

            def glint(q, a, ball=ball, n=n, r=r):
                rh = 0.30 * r
                p = ball(-0.32 * r + q * rh * math.cos(a), 0.36 * r + q * rh * math.sin(a))
                return p + n * (0.0005 * k + 0.35 * rh * math.sqrt(max(1 - q * q, 0)))
            todo.append((eye, glint, n))
            spots.append((face, n, r - 0.002 * k))

        def add(bm, todo=todo, mi_eye=mi_eye, mi_light=mi_light):
            for eye, glint, n in todo:
                _disc_mesh(bm, eye, 24, (0.383, 0.707, 0.924, 1.0), mi_eye, n)
                _disc_mesh(bm, glint, 16, (0.707, 1.0), mi_light, n)
        _swap(o, old, spots, add, k)
        _mouth_blush(o, k)
        done += 1
    G["kit"].log("圆眼（含嘴和腮红）：%d 只" % done)


def add_relief(m, normal, nscale, nstr, rough):
    """保留原来的颜色图，只补法线图和粗糙度图。"""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = _texnode(nt, _img(normal, True), nscale)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = nstr
    nt.links.new(t.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    t = _texnode(nt, _img(rough, True), nscale)
    sp = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t.outputs["Color"], sp.inputs["Color"])
    nt.links.new(sp.outputs["Green"], b.inputs["Roughness"])


def dress_plain():
    """还是平涂颜色的料，按名字接上颜色图、法线图、粗糙度图（按真尺寸铺）。"""
    seen = set()
    for o in list(G["COLL"].all_objects):
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m is None or m.name in seen:
                continue
            seen.add(m.name)
            nt = m.node_tree
            if not nt:
                continue
            b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not b:
                continue
            if b.inputs["Base Color"].is_linked:           # 已有颜色图
                if not low() and not b.inputs["Normal"].is_linked:
                    for key, nrm, nsize, nstr, rgh in (("图集_青花砖", "v5_法_漆.png", 0.3, 0.3, "v5_糙_瓦.jpg"),
                                                       ("图集_彩画", "v5_法_漆.png", 0.35, 0.35, "v5_糙_漆.jpg"),
                                                       ("菱花", "v5_法_漆.png", 0.35, 0.3, "v5_糙_漆.jpg")):
                        if key in m.name:
                            add_relief(m, nrm, (1 / nsize, 1 / nsize), nstr, rgh)
                continue
            for key, col, size, tinted, nrm, nsize, nstr, rgh in RULES:
                if key in m.name:
                    tint = tuple(b.inputs["Base Color"].default_value) if tinted else None
                    dress(m, color=col, cscale=(1 / size, 1 / size), tint=tint, normal=nrm, nscale=(1 / nsize, 1 / nsize), nstr=nstr,
                          orm=rgh, oscale=(1 / size, 1 / size))
                    break


def slim():
    """给新东西腾三角：几件很费面的减一减（同一份网格的副本一起换）。"""
    want = {"KID_藻井宫灯": (4200, 300), "KID_兰花": (2000, 220), "KID_宝贝_宝塔": (1000, 220), "KID_宝贝_青花瓶": (1200, 200),
            "KID_宝贝_梅瓶": (1200, 220), "KID_塔_绣墩": (1200, 1200), "KID_卫_浴缸": (1800, 360),
            "KID_书房_官帽椅": (2200, 380), "KID_塔_茶桌": (1800, 300), "KID_宫灯_4": (1000, 220), "KID_塔_宫灯": (1000, 220),
            "KID_宫灯_9": (1412, 220), "KID_基地_小宫灯": (900, 220), "KID_炕桌小宫灯": (900, 220),
            "KID_毛绒生肖_羊": (2600, 340), "KID_毛绒生肖_兔": (2600, 340), "KID_鼓凳": (1500, 1500),
            "KID_基地_豆袋": (700, 120), "KID_蒲团": (600, 600), "KID_基地_蒲团": (600, 600), "KID_基地_圆软垫": (900, 900),
            "KID_基地_星星和串灯": (3100, 420), "KID_卫_青花圆盆": (900, 260), "KID_卫_马桶": (900, 300)}
    a, b_ = bpy.data.objects.get("KID_兰花"), bpy.data.objects.get("KID_兰花_矮柜")
    done = {}
    for o in list(G["COLL"].all_objects):
        base = o.name.split(".")[0]
        if base not in want or o.type != "MESH":
            continue
        old = o.data.name
        if old in done:
            o.data = done[old]
            continue
        G["decimate_to"](o, want[base][1 if low() else 0])
        done[old] = o.data
    if a and b_:
        b_.data = a.data


def extras():
    scroll_walls(G["ROOM"])
    scroll_walls(G["TOWER"])
    PX_E, PY = G["PX_E"], G["PY"]
    dragon_posts([(PX_E, PY[0] + 0.22, G["Z0"] + 0.075, G["DECK_B"] - 0.02), (PX_E, PY[0], G["DECK_T"], 8.29), (PX_E, PY[1]), (PX_E, PY[2])], [(23.56, 10.76), (18.12, 10.76), (20.88, 10.76), (20.36, 3.74)])
    moon_gate_and_ceiling()
    lived_in()
    bed_dressing()
    more_toys()
    red_runner()
    slim()
    G["M"]["深线"] = G["mat"].paint("#7A5236", 0.8, name="KID5_缝线")
    tags_and_fur()
    dress_plain()
    tag_interact()
    fur_shell()
    round_eyes()      # v7：小玩偶换圆眼（放在减面和毛壳之后）


# =========================================================================== 游戏互动属性（第 6 版接口约定第四节）
def _sew(o, q, m):
    """布标缝进玩偶自己的网格：游戏里抱起来时跟着走。"""
    me = o.data
    if m not in list(me.materials):
        me.materials.append(m)
    idx = list(me.materials).index(m)
    inv = o.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(inv @ p) for p in q])
    f.material_index = idx
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uvl].uv = uv
    bm.to_mesh(me)
    bm.free()


def _foot_origin(o):
    """原点挪到自己底部正中（外形一点不动）；斜着放的（圆枕）把旋转缩放烘进网格；挂在身上的绣眼跟着挪。"""
    if o.type != "MESH":
        return
    if o.data.users > 1:
        o.data = o.data.copy()
    bpy.context.view_layer.update()
    mw = o.matrix_world.copy()
    vs = [mw @ v.co for v in o.data.vertices]
    p = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2, (min(v.y for v in vs) + max(v.y for v in vs)) / 2,
                min(v.z for v in vs)))
    bake = abs(o.rotation_euler.x) > 1e-4 or abs(o.rotation_euler.y) > 1e-4
    t = Matrix.Translation(-p) @ mw if bake else Matrix.Translation(-(mw.inverted() @ p))
    o.data.transform(t)
    for c in o.children:
        if c.type == "MESH":
            if c.data.users > 1:
                c.data = c.data.copy()
            c.data.transform(t)
    o.location = p
    if bake:
        o.rotation_euler = (0, 0, 0)
        o.scale = (1, 1, 1)


SIT = ("KID_玩偶沙发_大坐垫", "KID_书房_官帽椅", "KID_小天地软垫_1", "KID_小天地软垫_2", "KID_蒲团", "KID_基地_蒲团", "KID_基地_豆袋")
PILLOW = ("KID_枕头", "KID_圆枕", "KID_小天地靠枕_1", "KID_小天地靠枕_2")
LAMPS = ("KID_宫灯台灯", "KID_落地宫灯", "KID_藻井宫灯", "KID_宫灯_4", "KID_宫灯_9", "KID_炕桌小宫灯", "KID_基地_小宫灯",
         "KID_塔_宫灯", "KID_小天地灯", "KID_书房吸顶灯", "KID_床头宫灯")


def tag_interact():
    """能抱、能坐、能弹、能开关：游戏认这几个键。抽屉没拆开，不写 x_open_dist。"""
    kit = G["kit"]
    toys = [o for o in toy_objects() if not o.name.startswith("KID_玩偶_大熊")]     # 大熊就是沙发，抱不走
    count = {"x_grab": 0, "x_sit": 0, "x_bounce": 0, "x_switch": 0}
    for o in list(G["COLL"].all_objects):
        base = o.name.split(".")[0]
        kw = {}
        if o in toys or base in PILLOW:
            kw["x_grab"] = True
        if base in SIT:
            kw["x_sit"] = True
        if base == "KID_床垫":
            kw["x_bounce"] = True
        if base in LAMPS and o.type != "LIGHT":
            kw["x_switch"] = "lamp"
        if not kw:
            continue
        for c in [o] + list(o.children_recursive):     # 库件是链接复制的：不各给一份网格，导出后名字会丢
            if c.type == "MESH" and c.data.users > 1:
                c.data = c.data.copy()
        if "x_grab" in kw or "x_sit" in kw:
            _foot_origin(o)
        kit.tag(o, **kw)
        for k in kw:
            count[k] += 1
    bpy.context.view_layer.update()
    kit.log("互动属性：能抱 %d、能坐 %d、能弹 %d、能开关的灯 %d" % (count["x_grab"], count["x_sit"], count["x_bounce"], count["x_switch"]))


# =========================================================================== 书房（第 5 版第二稿）
def study():
    """床底下的学习角：书案靠南、脸朝门，亮着台灯；后面一扇山水画屏；书架和矮柜挪到西墙，不挡在正前面。"""
    MB, M, Z0, DECK_B, ROOM = G["MB"], G["M"], G["Z0"], G["DECK_B"], G["ROOM"]
    books, kit, place, put_light = G["books"], G["kit"], G["place"], G["put_light"]
    mb = MB()
    h = Z0 + 0.68
    dx0, dx1, dy0, dy1 = 16.62, 18.14, 4.61, 5.21      # v6：往里 7 厘米，去卫生间 ≥0.90
    cx, cy = (dx0 + dx1) / 2, (dy0 + dy1) / 2
    mb.box((cx, cy, h - 0.02), (dx1 - dx0, dy1 - dy0, 0.04), 0, M["木"])
    mb.box((cx, cy, h - 0.062), (dx1 - dx0 - 0.07, dy1 - dy0 - 0.07, 0.044), 0, M["朱红"])
    mb.box((cx, dy1 - 0.032, h - 0.062), (0.34, 0.008, 0.026), 0, M["铜"])
    for x in (dx0 + 0.045, dx1 - 0.045):
        for y in (dy0 + 0.045, dy1 - 0.045):
            mb.box((x, y, (Z0 + h - 0.04) / 2), (0.052, 0.052, h - 0.04 - Z0), 0, M["木"])
            mb.box((x, y, Z0 + 0.02), (0.06, 0.06, 0.04), 0, M["铜"])
    books(mb, 16.66, 4.64, h, 0.30, (1, 0), (0, 1), 0.24, 3)
    # 画屏：花梨框，里面一段山水长卷（脸朝北，从门口看得见）
    px0, px1, pz0, pz1 = 16.24, 18.52, Z0 + 0.02, DECK_B - 0.02
    mb.box(((px0 + px1) / 2, 4.576, (pz0 + pz1) / 2), (px1 - px0, 0.016, pz1 - pz0), 0, M["木"])
    a0, a1, b0, b1 = px0 + 0.07, px1 - 0.07, Z0 + 0.74, pz1 - 0.08
    uvquad(mb, [(a1, 4.588, b0), (a0, 4.588, b0), (a0, 4.588, b1), (a1, 4.588, b1)],
           [(0.045, 0.14), (0.375, 0.14), (0.375, 0.86), (0.045, 0.86)], M["长卷"])
    for z_ in (b0 - 0.012, b1 + 0.012):
        mb.box(((a0 + a1) / 2, 4.594, z_), (a1 - a0 + 0.05, 0.016, 0.024), 0, M["金"])
    for x_ in (a0 - 0.012, a1 + 0.012):
        mb.box((x_, 4.594, (b0 + b1) / 2), (0.024, 0.016, b1 - b0 + 0.05), 0, M["金"])
    # 西墙书架：下面柜门（带铜拉手），上面三层书和小玩具
    wx0, wx1, wy0, wy1 = 16.13, 16.43, 6.78, 8.56
    top = DECK_B - 0.02
    mb.box((wx0 + 0.008, (wy0 + wy1) / 2, (Z0 + top) / 2), (0.016, wy1 - wy0, top - Z0), 0, M["墙"])
    ncol = 3
    cw = (wy1 - wy0) / ncol
    for i in range(ncol + 1):
        y = wy0 + 0.014 + (wy1 - wy0 - 0.028) * i / ncol
        mb.box(((wx0 + wx1) / 2, y, (Z0 + top) / 2), (wx1 - wx0, 0.028, top - Z0), 0, M["木"])
    for i in range(ncol):
        yc = wy0 + cw * (i + 0.5)
        mb.box((wx1 - 0.008, yc, Z0 + 0.33), (0.016, cw - 0.05, 0.52), 0, M["木"])
        mb.box((wx1 + 0.002, yc, Z0 + 0.33), (0.006, cw - 0.15, 0.40), 0, M["朱红"])
        mb.box((wx1 + 0.009, yc, Z0 + 0.42), (0.01, 0.07, 0.022), 0, M["铜"])
    for k, zz in enumerate((Z0 + 0.04, Z0 + 0.62, Z0 + 1.04, Z0 + 1.46, top - 0.015)):
        mb.box(((wx0 + wx1) / 2, (wy0 + wy1) / 2, zz), (wx1 - wx0, wy1 - wy0, 0.028), 0, M["木"])
        if 0 < k < 4:
            for i in range(ncol):
                ya = wy0 + cw * i + 0.035
                if (i + k) % 3 == 2:                       # 这一格放小玩具
                    yc = ya + cw / 2 - 0.04
                    mb.box((16.30, yc - 0.12, zz + 0.06), (0.09, 0.09, 0.09), 14, M["笔黄"])
                    mb.box((16.30, yc - 0.02, zz + 0.055), (0.08, 0.08, 0.08), -10, M["笔蓝"])
                    mb.sphere((16.31, yc + 0.14, zz + 0.082), 0.068, M["笔红"], 12, 8)
                elif low():
                    for j, c in enumerate(("笔红", "笔蓝", "纸")):
                        mb.box((16.29, ya + 0.09 + j * 0.2, zz + 0.014 + 0.12), (0.2, 0.17, 0.24 - j * 0.03), 0, M[c])
                else:
                    books(mb, 16.17, ya, zz + 0.014, cw - 0.07, (0, 1), (1, 0), 0.3, seed=k * 5 + i)
    # 床下小天地（挨着书桌，书架在它北边）：圆窗里一片园林，下面软垫靠枕，墙上一盏小灯
    nook(mb)
    # 平台底吸顶灯
    mb.obj("KID_下层书房", room=ROOM, label_zh="下层书房", clickable=True, collide=True)
    cl = MB()
    cl.cyl((17.4, 6.2, DECK_B - 0.03), 0.16, 0.03, M["灯罩暖"], 24)
    cl.cyl((17.4, 6.2, DECK_B - 0.008), 0.18, 0.008, M["金"], 24)
    cl.obj("KID_书房吸顶灯", room=ROOM, label_zh="书房吸顶灯", clickable=True, float_ok=True)
    kit.light("point", (17.4, 6.2, DECK_B - 0.12), 25, 3000, size=0.1, name="KID_书房吸顶光", room=ROOM)
    place("cn_armchair", (18.12, 5.57, Z0), -35, 0.88, name="KID_书房_官帽椅", room=ROOM,
          label_zh="书桌椅", clickable=True, collide=True)
    # 宫灯台灯
    lamp = MB()
    lx, ly, lz = 16.92, 4.81, h
    lamp.cyl((lx, ly, lz), 0.07, 0.02, M["木"], 16)
    lamp.cyl((lx, ly, lz + 0.02), 0.012, 0.18, M["金"], 8)
    for k in range(6):
        t0 = math.radians(60 * k)
        t1 = math.radians(60 * (k + 1))
        r = 0.1
        p0 = (lx + r * math.cos(t0), ly + r * math.sin(t0))
        p1 = (lx + r * math.cos(t1), ly + r * math.sin(t1))
        lamp.poly([(p0[0], p0[1], lz + 0.2), (p1[0], p1[1], lz + 0.2), (p1[0], p1[1], lz + 0.44), (p0[0], p0[1], lz + 0.44)],
                  M["灯罩红"])
        lamp.seg((p0[0], p0[1], lz + 0.19), (p0[0], p0[1], lz + 0.45), 0.012, 0.012, M["朱红"])
    lamp.cyl((lx, ly, lz + 0.44), 0.115, 0.02, M["朱红"], 6)
    lamp.cyl((lx, ly, lz + 0.19), 0.115, 0.015, M["朱红"], 6)
    lamp.sphere((lx, ly, lz + 0.48), 0.025, M["金"], 10, 6)
    lamp.obj("KID_宫灯台灯", room=ROOM, label_zh="台灯", clickable=True)
    put_light("KID_台灯光", (lx + 0.05, ly, lz + 0.165), 20, 2700, 0.03, ROOM, old=(8, (lx, ly, lz + 0.32), 2600))


# =========================================================================== 大熊玩偶沙发
def _blob(name, groups, tri, res=0.026):
    """groups = [(料子, [元球...], 分辨率)]：每组元球合成一块，再并成一个物体。"""
    bm = bmesh.new()
    mats_ = []
    for k, (m, els, r_) in enumerate(groups):
        me = G["mb_mesh"]("KIDmb_%s_%d" % (name, k), els, r_ or res)
        if m not in mats_:
            mats_.append(m)
        me.polygons.foreach_set("material_index", [mats_.index(m)] * len(me.polygons))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats_:
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    G["COLL"].objects.link(o)
    G["decimate_to"](o, tri)
    o.data.validate()
    G["kit"].uv_world_box(o)
    return o


PILE = []
PILE_AT = {}                                   # 电脑档的落点，手机档照抄（两档位置一致）


def _support_tree():
    from mathutils.bvhtree import BVHTree
    vs, fs = [], []
    for o in PILE:
        mw, n = o.matrix_world, len(vs)
        vs += [mw @ v.co for v in o.data.vertices]
        fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


def _win_max_x(Y):
    """离两扇矮窗（x 23.70，y 4.575~6.175 和 8.325~9.925）≥0.61 时，这个 y 上最东能到哪。"""
    d = min(max(0.0, Y - 6.175), max(0.0, 8.325 - Y))
    return 23.70 - math.sqrt(max(0.0, 0.61 ** 2 - d ** 2))


def pile_put(o, x, y, rx, ry, rz, sink=0.022, top_=False):
    """放进沙发堆：在想放的地方周围找又低又稳的位置。下半身打射线落到第一个碰上的东西上，压进去不超过 2.2 厘米；
    接触点的中心要在玩偶身子正下方（偏出去就换地方）。两边的堆不进坐垫；离矮窗 ≥0.61；堆高离地 ≤1.22。
    top_=True：放大熊肩上、头上、胳膊上的小只，只在原地附近找。"""
    Z0 = G["Z0"]
    key_ = o.name.split(".")[0]
    if low() and key_ in PILE_AT:
        o.location, o.rotation_euler = PILE_AT[key_]
        bpy.context.view_layer.update()
        PILE.append(o)
        return o
    bpy.context.view_layer.update()
    tree = _support_tree()
    o.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    o.location = (0, 0, 0)
    bpy.context.view_layer.update()
    rel = [o.matrix_world @ v.co for v in o.data.vertices]
    za, zt = min(p.z for p in rel), max(p.z for p in rel)
    xa = min(p.x for p in rel)
    ya, yb = min(p.y for p in rel), max(p.y for p in rel)
    cxr = sum(p.x for p in rel) / len(rel)
    cyr = sum(p.y for p in rel) / len(rel)
    low_ = [p for p in rel if p.z < za + 0.6 * (zt - za)]
    low_ = low_[::max(1, len(low_) // 220)]
    edge = rel[::max(1, len(rel) // 400)]

    def fit(px, py):
        if not top_:
            if y < 7.0:
                py = min(py, 6.755 - yb)
                py = max(py, 5.60 - ya)
            else:
                py = max(py, 7.745 - ya)
                py = min(py, 8.90 - yb)
        px = max(px, 21.86 - xa)
        px = min(px, min(_win_max_x(py + p.y) - p.x for p in edge))
        gaps = []
        for p in low_:
            q = Vector((p.x + px, p.y + py, p.z + 20.0))
            hit = tree.ray_cast(q, Vector((0, 0, -1)))
            base = max(hit[0].z, Z0 + 0.012) if hit[0] is not None else Z0 + 0.012
            gaps.append((q.z - base, q.x, q.y))
        best = min(g[0] for g in gaps)
        near = [g for g in gaps if g[0] - best < 0.03]
        off = math.hypot(sum(g[1] for g in near) / len(near) - (px + cxr), sum(g[2] for g in near) / len(near) - (py + cyr))
        return px, py, 20.0 - best - sink, off, len(near) / len(gaps)
    step = (-0.08, -0.04, 0.0, 0.04, 0.08) if top_ else (-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3)
    cands = []
    for dx in step:
        for dy in step:
            px, py, pz, off, frac = fit(x + dx, y + dy)
            top = pz + zt - Z0
            cost = 0.6 * pz + 0.35 * math.hypot(px - x, py - y) + 2.2 * max(0.0, off - 0.05) + (0.12 if frac < 0.05 else 0.0) \
                + (10 + top if (top > 1.22 and not top_) else 0)
            cands.append((cost, px, py, pz, off))
    _, px, py, pz, off = min(cands)
    o.location = (px, py, pz)
    bpy.context.view_layer.update()
    PILE.append(o)
    PILE_AT[key_] = (o.location.copy(), o.rotation_euler.copy())
    dim = max(max(p.x for p in rel) - xa, yb - ya, zt - za)
    G["kit"].log("堆 %s 长边 %.2f 顶离地 %.2f 托偏 %.2f" % (o.name[4:], dim, pz + zt - Z0, off))
    return o


def bear_sofa():
    """一只靠墙半躺的大熊当沙发：肚子是坐垫、胳膊是扶手，小玩偶挤在它身上和脚边。
    占地和上一版一样（东墙两扇低窗之间 y 6.41~8.09），坐面 0.42。"""
    MB, M, Z0, kit, ROOM = G["MB"], G["M"], G["Z0"], G["kit"], G["ROOM"]
    E, drop, place = G["E"], G["drop"], G["place"]
    x0, x1, y0, y1 = 22.35, 23.56, 6.40, 8.10      # v6：整套西移 0.10，离矮窗 ≥0.60
    yc = 7.25
    zb = Z0 + 0.12
    mb = MB()
    mb.box(((x0 + x1) / 2, (y0 + y1) / 2, Z0 + 0.03 + 0.045), (x1 - x0, y1 - y0, 0.09), 0, M["朱红"])
    for x in (x0 + 0.06, x1 - 0.06):
        for y in (y0 + 0.06, y1 - 0.06):
            mb.box((x, y, Z0 + 0.015), (0.07, 0.07, 0.03), 0, M["木"])
    mb.box((x0 - 0.004, yc, Z0 + 0.115), (0.008, y1 - y0, 0.01), 0, M["金"])
    fz = dict(a=Vector((x0 - 0.009, y1)), d=Vector((0, -1)), n=Vector((-1, 0)), L=y1 - y0)
    frieze_quads(mb, fz, 0, fz["L"], Z0 + 0.04, Z0 + 0.10, 0.0, 0.12)
    mb.obj("KID_玩偶沙发_底座骨架", room=ROOM, collide=True, label_zh="玩偶沙发底座")
    fur = plush_mat("大熊", "#C28A50")
    belly = plush_mat("熊肚", "#EFD6A8")
    dark = plush_mat("熊鼻", "#3D281C")
    pink = plush_mat("熊耳", "#EBA896")
    # 肚子 = 坐垫（节点名沿用）
    cush = _blob("KID_玩偶沙发_大坐垫", [(belly, [E(22.800, yc, 0, 0.36, 0.46, 0.14), E(22.860, yc, 0.04, 0.30, 0.38, 0.13)], 0.04 if low() else 0.022)],
                 180 if low() else 1800)
    vs = [v.co for v in cush.data.vertices]
    lo_ = [min(v[i] for v in vs) for i in range(3)]
    hi_ = [max(v[i] for v in vs) for i in range(3)]
    want_lo, want_hi = (22.400, 6.74, zb - 0.006), (23.240, 7.76, Z0 + 0.418)
    for v in cush.data.vertices:
        v.co = Vector([want_lo[i] + (v.co[i] - lo_[i]) / (hi_[i] - lo_[i]) * (want_hi[i] - want_lo[i]) for i in range(3)])
    for v in cush.data.vertices:                       # v6：坐窝——中间压下去一块
        if v.co.z > Z0 + 0.3:
            v.co.z -= 0.045 * math.exp(-((v.co.x - 22.75) ** 2 / 0.035 + (v.co.y - 7.25) ** 2 / 0.08))
    kit.uv_world_box(cush)
    kit.tag(cush, room=ROOM, collide=True, label_zh="大熊的肚子（坐垫，能坐两三个小孩）", clickable=True)
    from mathutils.bvhtree import BVHTree as _B                 # v6：坐垫一圈缝线
    ct = _B.FromPolygons([v.co.copy() for v in cush.data.vertices], [list(q.vertices) for q in cush.data.polygons])
    ring = []
    for i in range(24 if low() else 48):
        a = 2 * math.pi * i / (24 if low() else 48)
        hit = ct.ray_cast(Vector((22.82 + 0.31 * math.cos(a), 7.25 + 0.40 * math.sin(a), Z0 + 2.0)), Vector((0, 0, -1)))
        if hit[0] is not None:
            ring.append((hit[0].x, hit[0].y, hit[0].z + 0.002))
    sm = MB()
    tube(sm, ring + ring[:2], 0.007, G["M"]["朱红"], 4 if low() else 6)
    kit.tag(sm.obj("KID_大坐垫_缝线", room=ROOM), room=ROOM, role="trim", float_ok=True, label_zh="坐垫缝线")
    # 身子、头、耳朵、胳膊、腿
    def Z(z):
        return Z0 + z
    body = [E(23.320, yc, Z(0.55), 0.22, 0.45, 0.43), E(23.350, 6.93, Z(0.72), 0.17, 0.17, 0.2), E(23.350, 7.57, Z(0.72), 0.17, 0.17, 0.2),
            E(23.240, yc, Z(1.14), 0.245, 0.28, 0.245), E(23.300, 7.02, Z(1.37), 0.07, 0.105, 0.105), E(23.300, 7.48, Z(1.37), 0.07, 0.105, 0.105)]
    for sg in (-1, 1):
        arm = [(23.300, 6.82, 0.74), (23.190, 6.68, 0.68), (23.070, 6.59, 0.61), (22.930, 6.555, 0.54), (22.790, 6.55, 0.50), (22.660, 6.57, 0.48)]
        leg = [(22.860, 6.70, 0.24), (22.720, 6.62, 0.22), (22.580, 6.575, 0.175), (22.440, 6.565, 0.142)]
        for pts, r_ in ((arm, 0.128), (leg, 0.14)):
            for (x, y, z) in pts:
                body.append(E(x, y if sg < 0 else 2 * yc - y, Z(z), r_))
    face = [E(23.035, yc, Z(1.065), 0.11, 0.135, 0.095)]
    nose = [E(22.930, yc, Z(1.11), 0.032, 0.052, 0.036)]
    ears = [E(23.238, 7.02, Z(1.37), 0.022, 0.06, 0.06), E(23.238, 7.48, Z(1.37), 0.022, 0.06, 0.06)]
    pads = []
    for y in (6.57, 2 * yc - 6.57):
        pads.append(E(22.545, y, Z(0.48), 0.025, 0.075, 0.075))
        pads.append(E(22.315, y, Z(0.145), 0.025, 0.085, 0.09))
    bear = _blob("KID_玩偶_大熊", [(fur, body, 0.05 if low() else 0.028), (belly, face + pads, 0.03 if low() else 0.014),
                                   (dark, nose, 0.02 if low() else 0.01), (pink, ears, 0.02 if low() else 0.01)],
                 800 if low() else 7000)
    kit.tag(bear, room=ROOM, collide=True, label_zh="大熊玩偶沙发（肚子是坐垫、胳膊是扶手）", clickable=True, x_group="十二生肖玩偶沙发")
    # 小小的绣眼和嘴
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    tree = BVHTree.FromPolygons([v.co.copy() for v in bear.data.vertices], [list(p.vertices) for p in bear.data.polygons])
    fm = MB()
    for y in (yc - 0.095, yc + 0.095):
        hit = tree.ray_cast(Vector((21.0, y, Z(1.19))), Vector((1, 0, 0)))
        if hit[0] is None:
            continue
        p = hit[0]
        fm.sphere((p.x + 0.002, y, p.z), 0.024, M["眼"], 10, 6, (0.35, 1, 1.15))
        if not low():
            fm.sphere((p.x - 0.008, y - 0.007, p.z + 0.009), 0.007, M["眼光"], 8, 5, (0.5, 1, 1))
    if not low():
        mouth = []
        for dy, z in ((-0.055, 1.035), (-0.028, 1.018), (0.0, 1.032), (0.028, 1.018), (0.055, 1.035)):
            hit = tree.ray_cast(Vector((21.0, yc + dy, Z(z))), Vector((1, 0, 0)))
            if hit[0] is not None:
                mouth.append((hit[0].x - 0.004, yc + dy, hit[0].z))
        if len(mouth) > 2:
            tube(fm, mouth, 0.0045, dark, 4)
    eo = fm.obj("KID_大熊_绣眼", room=ROOM)
    if eo:
        kit.tag(eo, room=ROOM, role="trim", float_ok=True, label_zh="大熊的眼睛和嘴")
    bear.location.x -= 0.02                  # v6：套了毛壳后离矮窗仍 ≥0.60
    if eo:
        eo.location.x -= 0.02
    bpy.context.view_layer.update()
    # 十二生肖小玩偶：挤在大熊身上和脚边
    made = {}

    def clamp_y(o):
        bpy.context.view_layer.update()
        ys = [(o.matrix_world @ v.co).y for v in o.data.vertices]
        if min(ys) < 6.41:
            o.location.y += 6.41 - min(ys)
        elif max(ys) > 8.09:
            o.location.y -= max(ys) - 8.09

    def tagz(o, zk):
        kit.tag(o, room=ROOM, label_zh="毛绒玩偶·" + zk, clickable=True, float_ok=True,
                x_zodiac=G["ZODIAC_ORDER"].index(zk) + 1, x_group="十二生肖玩偶沙发")

    PILE.clear()
    PILE.extend([o for o in (bpy.data.objects.get("KID_玩偶沙发_底座骨架"), cush, bear) if o])

    def put(key, x, y, h, rz, rx=0, ry=0, zk=None, sink=0.022, top_=False):
        o = G["make_plush"](key, h=h * 1.18, target=1250)
        pile_put(o, x, y, rx, ry, rz, sink, top_)
        tagz(o, zk or key)
        made[zk or key] = o
        return o

    def lib(key, zk, x, y, rz, sc, rx=0, ry=0):
        o = place(key, (x, y, Z0 + 2.0), rz, sc, name="KID_毛绒生肖_" + zk, room=ROOM)
        G["decimate_to"](o, 300 if low() else 1400)
        pile_put(o, x, y, rx, ry, rz)
        tagz(o, zk)
        G["lib_eyes"](o, zk)
    # 底层：两边各几只大的，靠后靠里；脸朝屋里、朝门
    put("龙", 22.78, 6.20, 0.46, -80, ry=5)
    put("牛", 22.24, 6.34, 0.18, -68, ry=-5)
    put("马", 22.78, 8.28, 0.47, -108, ry=-5)
    put("狗", 22.22, 8.24, 0.40, -114, rx=4)
    lib("plush_sheep", "羊", 22.12, 6.66, -74, 1.25)
    put("猪", 22.16, 7.92, 0.17, -100, ry=6)
    put("虎卧", 22.50, 6.30, 0.17, -70, rx=-6, zk="虎")           # 第二层，趴在龙和牛上
    made["虎"].name = "KID_毛绒生肖_虎"
    put("鼠", 23.24, 7.25, 0.19, -90, sink=0.004, top_=True)                    # 大熊头顶
    bpy.context.view_layer.update()
    seat = [max((cush.matrix_world @ Vector(c)).z for c in cush.bound_box) - Z0]
    kit.log("玩偶沙发座面高（大熊肚子顶，离地）：%s" % ", ".join("%.3f" % v for v in seat))
    return seat


def nook(mb):
    """床底下的小天地：西墙上一扇画着园林的圆窗景，地上软垫和靠枕，旁边一盏小灯。"""
    M, Z0, ROOM, MB = G["M"], G["Z0"], G["ROOM"], G["MB"]
    yc, zc, R = 5.86, Z0 + 0.98, 0.54
    x = 16.170
    n = 36 if low() else 48
    ang = [2 * math.pi * k / n for k in range(n)]
    vs = [mb.bm.verts.new((x, yc + R * math.cos(a), zc + R * math.sin(a))) for a in ang]
    f = mb.bm.faces.new(vs)
    mb.bm.normal_update()
    if f.normal.x < 0:
        f.normal_flip()
    f.material_index = mb.mi(M["长卷"])
    for lp in f.loops:
        lp[mb.uv].uv = (0.89 + (lp.vert.co.y - yc) / 6.0, 0.46 + (lp.vert.co.z - zc) / 1.5)
    for rr, th, m in ((R + 0.035, 0.045, M["白玉"]), (R - 0.004, 0.012, M["金"])):
        ring_x(mb, x + 0.012, yc, zc, rr, th, m, n, 6 if low() else 10)
    u, v = (8, 5) if low() else (20, 12)

    def own(name, fill, **tg):          # 单独成件：游戏里能坐、能抱、能开关
        b = MB()
        fill(b)
        b.obj(name, room=ROOM, **tg)
    own("KID_小天地软垫_1", lambda b: b.sphere((16.55, 5.58, Z0 + 0.055), 0.33, M["枕"], u, v, (1.1, 1.0, 0.2)),
        label_zh="朱红大软垫", collide=True)
    own("KID_小天地软垫_2", lambda b: b.sphere((16.62, 6.22, Z0 + 0.052), 0.31, M["垫"], u, v, (1.1, 1.0, 0.2)),
        label_zh="香槟金大软垫", collide=True)
    own("KID_小天地靠枕_1", lambda b: b.sphere((16.27, 5.54, Z0 + 0.27), 0.19, M["被"], u, v, (0.62, 1.15, 0.95)), label_zh="靠枕")
    own("KID_小天地靠枕_2", lambda b: b.sphere((16.27, 6.16, Z0 + 0.168), 0.17, M["枕"], u, v, (0.62, 1.15, 0.95)), label_zh="靠枕")
    lx, ly, top = 16.55, yc, G["DECK_B"]                       # 贴着楼板底的吸顶小灯，没有垂挂物

    def lamp_(b):
        b.cyl((lx, ly, top - 0.035), 0.1, 0.035, M["灯罩暖"], 10 if low() else 20)
        b.cyl((lx, ly, top - 0.008), 0.118, 0.008, M["金"], 10 if low() else 20)
    own("KID_小天地灯", lamp_, label_zh="小天地吸顶灯", clickable=True, float_ok=True)
    G["put_light"]("KID_小天地灯光", (lx, ly, top - 0.09), 8, 2700, 0.05, ROOM)


def bed_dressing():
    """上铺从门口就看得出是床：两边束起的香槟金帐子（缝死的束带，没有绳）、搭在栏杆上的一角锦被。
    枕头和被子从北面透空的栏杆里看得见。"""
    MB, M, ROOM, DECK_T = G["MB"], G["M"], G["ROOM"], G["DECK_T"]
    kit = G["kit"]
    nx, nz = (4, 8) if low() else (14, 22)
    mb = MB()
    z_top, z_tie, z_bot = 8.355, 7.92, 7.46

    def curtain(P, flip):
        """P(u, w) 给平面上的点：u 沿栏杆（0 = 靠柱子一侧），w = 离栏杆面。"""
        grid = []
        for j in range(nz + 1):
            z = z_top + (z_bot - z_top) * j / nz
            if z >= z_tie:
                k = (z_top - z) / (z_top - z_tie)
                wide = 0.46 + (0.11 - 0.46) * k ** 1.5
            else:
                k = (z_tie - z) / (z_tie - z_bot)
                wide = 0.11 + 0.15 * k ** 0.7
            row = []
            for i in range(nx + 1):
                t = i / nx
                pt = P(t * wide, 0.018 * math.sin(t * math.pi * 6) * (0.45 + 0.55 * min(1.0, wide / 0.3)))
                v = mb.bm.verts.new((pt[0], pt[1], z - (0.025 * t if z < z_tie else 0.0)))
                row.append(v)
            grid.append(row)
        vs = [v for r_ in grid for v in r_]
        for j in range(nz):
            for i in range(nx):
                q = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
                mb.bm.faces.new(q if not flip else q[::-1])
        mb.bm.normal_update()
        mb._finish_geom(vs, M["被"])
        ring = [P(u_, w_) for u_, w_ in ((-0.006, -0.028), (0.118, -0.028), (0.118, 0.032), (-0.006, 0.032))]     # 缝死的宽布带
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
            mb.seg((ax, ay, z_tie), (bx, by, z_tie), 0.008, 0.05, M["枕"])
    curtain(lambda u, w: (18.56 - u, 9.425 + w), False)        # 北面东头
    curtain(lambda u, w: (16.22 + u, 9.425 + w), True)         # 北面西头
    curtain(lambda u, w: (18.715 + w, 9.29 - u), True)         # 东面北头
    mb.obj("KID_床帐", smooth=True, role="hanging", room=ROOM, label_zh="束起来的群青缎床帐", float_ok=True)
    # 搭在北栏杆上的一角锦被
    prof = [(9.15, DECK_T + 0.30), (9.23, DECK_T + 0.60), (9.262, DECK_T + 0.775), (9.32, DECK_T + 0.795), (9.385, DECK_T + 0.762),
            (9.432, DECK_T + 0.62), (9.446, DECK_T + 0.45), (9.452, DECK_T + 0.32), (9.456, DECK_T + 0.21)]
    lens = [0.0]
    for (ay, az), (by, bz) in zip(prof[:-1], prof[1:]):
        lens.append(lens[-1] + math.hypot(by - ay, bz - az))
    x0, x1 = 16.95, 18.12
    mx = 8 if low() else 34
    mb = MB()
    grid = []
    for j, (y, z) in enumerate(prof):
        row = []
        for i in range(mx + 1):
            t = i / mx
            x = x0 + (x1 - x0) * t
            wave = 0.016 * math.sin(t * 17.0) * (j / (len(prof) - 1))
            hang = 0.03 * math.sin(t * 9.0 + 0.6) if j >= len(prof) - 2 else 0.0
            row.append(mb.bm.verts.new((x, y + wave, z + hang)))
        grid.append(row)
    for j in range(len(prof) - 1):
        for i in range(mx):
            f = mb.bm.faces.new((grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1]))
            f.material_index = mb.mi(M["垫"] if j == len(prof) - 2 else M["锦被"])     # 下摆一道香槟金翻边
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                lp[mb.uv].uv = (ii / mx, lens[jj] / 0.75)
    mb.obj("KID_栏上锦被角", smooth=True, role="trim", room=ROOM, label_zh="搭在栏杆上晾着的锦被", float_ok=True)

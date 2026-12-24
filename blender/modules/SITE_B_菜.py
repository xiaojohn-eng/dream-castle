# -*- coding: utf-8 -*-
"""SITE_B 菜园的作物和小物件。叶子是带透明边的薄片（SITE_B_菜叶图集.png 4×4 格），果子是实体。
build(kind, seed, res, M, T) → 网格物体（原点在土面）。res: hi / web / mob。
M = SITE_B 主程序的材质表；T = materials(texdir) 的返回值。"""
import math
import os
import random

import bpy
from mathutils import Matrix, Vector

CELLS = ["番茄叶", "生菜叶", "卷心菜叶", "南瓜叶", "草莓叶", "胡萝卜缨", "向日葵叶", "向日葵花", "万寿菊", "草莓花",
         "草簇", "常春藤", "落叶", "紫叶", "豆叶", "草簇2"]
SIGNS = ["番茄", "草莓", "南瓜", "向日葵", "生菜", "胡萝卜", "卷心菜", "豆角", "香草", "薰衣草", "小菜园", "请轻轻摸",
         "慢行", "充电位", "工具间", "浇水啦"]


def _clip_mat(name, path, cutoff=0.45, rough=0.6, glow=0.06):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path, check_existing=True)
    tx.extension = "EXTEND"
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if cutoff:
        lt = nt.nodes.new("ShaderNodeMath")
        lt.operation = "GREATER_THAN"
        lt.inputs[1].default_value = cutoff
        nt.links.new(tx.outputs["Alpha"], lt.inputs[0])
        nt.links.new(lt.outputs[0], b.inputs["Alpha"])
        m.use_backface_culling = False
    if glow:
        nt.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = glow
    return m


def materials(texdir, mat):
    T = {"leaf": _clip_mat("SITE_B_菜叶卡", os.path.join(texdir, "SITE_B_菜叶图集.png")),
         "sign": _clip_mat("SITE_B_菜名牌字", os.path.join(texdir, "SITE_B_菜名牌.png"), cutoff=0, rough=0.7, glow=0),
         "red": mat.paint("#C9251A", 0.3, name="SITE_B_番茄红亮", coat=0.7),
         "orange": mat.paint("#E4701C", 0.45, name="SITE_B_胡萝卜橙"),
         "pumpkin": mat.paint("#DF761A", 0.42, name="SITE_B_南瓜皮", coat=0.2),
         "stalk": mat.paint("#56702C", 0.65, name="SITE_B_瓜蒂绿"),
         "cab": mat.paint("#9FBE86", 0.55, name="SITE_B_包菜芯"),
         "seed": mat.paint("#4A2E14", 0.8, name="SITE_B_葵花盘"),
         "purple": mat.paint("#7E5CC0", 0.7, name="SITE_B_薰衣草紫"),
         "terra": mat.paint("#B5643C", 0.75, name="SITE_B_陶盆"),
         "zinc": mat.paint("#9AA4A8", 0.32, name="SITE_B_白铁皮", metallic=0.9),
         "yellow": mat.paint("#E8B820", 0.3, name="SITE_B_黄喷壶", coat=0.6),
         "wicker": mat.paint("#A67C45", 0.75, name="SITE_B_藤篮"),
         "stick": mat.paint("#B99A62", 0.65, name="SITE_B_细竹")}
    return T


class G:
    def __init__(self):
        self.v, self.f, self.mi, self.uv, self.nor = [], [], [], [], []
        self.mats = []

    def m(self, material):
        if material not in self.mats:
            self.mats.append(material)
        return self.mats.index(material)

    def face(self, pts, mi, uv, nors):
        n = len(self.v)
        self.v.extend([tuple(p) for p in pts])
        self.nor.extend([tuple(x) for x in nors])
        self.f.append(list(range(n, n + len(pts))))
        self.mi.append(mi)
        self.uv.append(uv)

    def tube(self, pts, radii, sides, material, cap=False):
        mi = self.m(material)
        rings = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
            u = d.cross(up).normalized()
            w = d.cross(u).normalized()
            ring = []
            for k in range(sides):
                a = 2 * math.pi * k / sides
                n = u * math.cos(a) + w * math.sin(a)
                ring.append((p + n * radii[i], n))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for k in range(sides):
                q = [rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]]
                self.face([x[0] for x in q], mi, [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)], [x[1] for x in q])
        if cap:
            top = rings[-1]
            self.face([x[0] for x in top], mi, [(0, 0)] * sides, [Vector((0, 0, 1))] * sides)

    def blob(self, c, r, material, lon=8, lat=4, sz=1.0, ribs=0, rib_depth=0.0, rot=None):
        """椭球（可带棱）：法线取球面方向，看起来圆滑。"""
        mi = self.m(material)

        def pt(i, k):
            th = math.pi * i / lat
            ph = 2 * math.pi * k / lon
            rr = r * (1.0 - (rib_depth if (ribs and k % 2) else 0.0) * math.sin(th))
            d = Vector((math.sin(th) * math.cos(ph) * rr, math.sin(th) * math.sin(ph) * rr, -math.cos(th) * r * sz))
            if ribs and i in (0, lat):
                d.z *= 0.78
            n = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), -math.cos(th) / max(sz, 0.3))).normalized()
            if rot is not None:
                d, n = rot @ d, rot @ n
            return c + d, n
        for i in range(lat):
            for k in range(lon):
                if i == 0:
                    q = [pt(0, k), pt(1, k + 1), pt(1, k)]
                elif i == lat - 1:
                    q = [pt(i, k), pt(i, k + 1), pt(lat, k)]
                else:
                    q = [pt(i, k), pt(i, k + 1), pt(i + 1, k + 1), pt(i + 1, k)]
                self.face([x[0] for x in q], mi, [(0, 0)] * len(q), [x[1] for x in q])

    def card(self, c, u, v, cell, material, nor=None):
        """以 c 为中心、半宽向量 u、半高向量 v 的一片；cell = 图集格号。"""
        mi = self.m(material)
        col, row = cell % 4, cell // 4
        u0, v0 = col / 4.0, 1 - (row + 1) / 4.0
        pts = [c - u - v, c + u - v, c + u + v, c - u + v]
        uv = [(u0, v0), (u0 + 0.25, v0), (u0 + 0.25, v0 + 0.25), (u0, v0 + 0.25)]
        if nor is None:
            nor = u.cross(v).normalized()
            if nor.z < 0:
                nor = -nor
        self.face(pts, mi, uv, [nor] * 4)

    def leaf(self, base, az, el, length, width, cell, material, fold=False):
        """从 base 长出去的一片叶：az 方位、el 仰角（度）。"""
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        side = Vector((-math.sin(a), math.cos(a), 0))
        nor = (Vector((0, 0, 1)) * 0.85 + Vector((math.cos(a), math.sin(a), 0)) * 0.3).normalized()
        if not fold:
            self.card(base + d * length / 2, side * width / 2, d * length / 2, cell, material, nor)
            return
        mi = self.m(material)
        col, row = cell % 4, cell // 4
        u0, v0 = col / 4.0, 1 - (row + 1) / 4.0
        mid = base + d * length * 0.55 + Vector((0, 0, length * 0.12))
        tip = base + d * length + Vector((0, 0, -length * 0.02))
        rows = [(base, 0.0), (mid, 0.55), (tip, 1.0)]
        for i in range(2):
            (p0, t0), (p1, t1) = rows[i], rows[i + 1]
            s = side * width / 2
            self.face([p0 - s, p0 + s, p1 + s, p1 - s], mi,
                      [(u0, v0 + 0.25 * t0), (u0 + 0.25, v0 + 0.25 * t0), (u0 + 0.25, v0 + 0.25 * t1), (u0, v0 + 0.25 * t1)],
                      [nor] * 4)

    def obj(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        uvl = me.uv_layers.new(name="UVMap")
        for p, mi, uv in zip(me.polygons, self.mi, self.uv):
            p.material_index = mi
            p.use_smooth = True
            for li, c in zip(p.loop_indices, uv):
                uvl.data[li].uv = c
        me.update()
        try:
            me.normals_split_custom_set_from_vertices(self.nor)
        except Exception:
            pass
        return bpy.data.objects.new(name, me)


V = Vector
C = CELLS.index


def build(kind, seed, res, M, T, name=None):
    rng = random.Random(seed * 7 + len(kind))
    g = G()
    L = T["leaf"]
    hi, mob = res == "hi", res == "mob"

    def pick(a, b, c):
        return a if hi else (c if mob else b)

    def around(n, r0, r1, z0, z1):
        for i in range(n):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(r0, r1)
            yield V((math.cos(a) * r, math.sin(a) * r, rng.uniform(z0, z1))), math.degrees(a)

    if kind == "tomato":
        g.tube([V((0.02, 0, -0.05)), V((0.02, 0, 1.55))], [0.013, 0.011], pick(8, 4, 3), T["stick"])
        g.tube([V((0, 0, 0)), V((-0.02, 0.01, 0.6)), V((0.0, -0.01, 1.2))], [0.014, 0.01, 0.005], pick(6, 3, 3), T["stalk"])
        n = pick(60, 11, 6)
        size = pick(0.2, 0.34, 0.5)
        for p, az in around(n, 0.0, 0.14, 0.12, 1.25):
            g.leaf(p, az + rng.uniform(-30, 30), rng.uniform(-25, 40), size * rng.uniform(0.8, 1.15),
                   size * rng.uniform(0.75, 1.0), C("番茄叶"), L, fold=hi)
        for k in range(pick(7, 3, 2)):
            a = k * 2.4 + rng.uniform(-0.4, 0.4)
            z = 0.32 + k * pick(0.14, 0.3, 0.45) + rng.uniform(-0.05, 0.05)
            q = V((math.cos(a) * 0.17, math.sin(a) * 0.17, z))
            for j in range(pick(4, 2, 2)):
                m = T["red"] if rng.random() < 0.8 else (M["tomato_o"] if rng.random() < 0.6 else M["tomato_g"])
                g.blob(q + V((rng.uniform(-0.035, 0.035), rng.uniform(-0.035, 0.035), -j * 0.038)),
                       rng.uniform(0.034, 0.044), m, pick(12, 5, 4), pick(8, 3, 2))
    elif kind == "strawberry":
        for i in range(pick(14, 6, 3)):
            az = i * 137.5 + rng.uniform(-20, 20)
            ln = pick(0.14, 0.17, 0.22) * rng.uniform(0.85, 1.15)
            g.leaf(V((0, 0, 0.02 + rng.uniform(0, 0.05))), az, rng.uniform(8, 45), ln, ln * 0.95, C("草莓叶"), L, fold=hi)
        for i in range(pick(6, 3, 2)):
            a = rng.uniform(0, 2 * math.pi)
            q = V((math.cos(a) * 0.14, math.sin(a) * 0.14, rng.uniform(0.03, 0.08)))
            g.blob(q, 0.027, T["red"], pick(10, 4, 4), pick(6, 2, 2), sz=1.35)
        for i in range(pick(4, 2, 0)):
            a = rng.uniform(0, 2 * math.pi)
            q = V((math.cos(a) * 0.08, math.sin(a) * 0.08, 0.13))
            g.card(q, V((0.033, 0, 0)), V((0, 0.033, 0.008)), C("草莓花"), L)
    elif kind in ("lettuce", "lettuce_p"):
        cell = C("紫叶") if kind == "lettuce_p" else C("生菜叶")
        n = pick(30, 11, 6)
        for i in range(n):
            t = i / n
            az = i * 137.5 + rng.uniform(-12, 12)
            ln = (0.17 - 0.08 * t) * pick(1.0, 1.1, 1.3)
            g.leaf(V((0, 0, 0.005 + 0.04 * t)), az, 12 + 62 * t + rng.uniform(-8, 8), ln, ln * 0.95, cell, L, fold=hi)
    elif kind == "cabbage":
        g.blob(V((0, 0, 0.11)), 0.1, T["cab"], pick(20, 8, 6), pick(12, 4, 3), sz=0.95)
        for i in range(pick(14, 7, 4)):
            az = i * 137.5 + rng.uniform(-10, 10)
            g.leaf(V((0, 0, 0.01)), az, rng.uniform(15, 45), 0.22, 0.2, C("卷心菜叶"), L, fold=hi)
        for i in range(pick(6, 3, 0)):
            az = i * 120 + 60
            g.leaf(V((0, 0, 0.03)), az, rng.uniform(58, 72), 0.19, 0.18, C("卷心菜叶"), L, fold=hi)
    elif kind == "carrot":
        for i in range(pick(7, 3, 2)):
            az = i * (180.0 / pick(7, 3, 2)) + rng.uniform(-20, 20)
            a = math.radians(az)
            h = rng.uniform(0.2, 0.28)
            g.card(V((0, 0, h / 2)), V((math.cos(a) * 0.075, math.sin(a) * 0.075, 0)),
                   V((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), h / 2)), C("胡萝卜缨"), L, V((0, 0, 1)))
        g.blob(V((0, 0, 0.0)), 0.03, T["orange"], pick(10, 5, 4), pick(6, 2, 2), sz=1.2)
    elif kind in ("pumpkin", "pumpkin_leaf"):
        for i in range(pick(48, 17, 8)):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(0.05, 0.5)
            p = V((math.cos(a) * r, math.sin(a) * r * 1.3, rng.uniform(0.02, 0.2)))
            ln = pick(0.24, 0.32, 0.44) * rng.uniform(0.8, 1.15)
            g.leaf(p, math.degrees(a) + rng.uniform(-60, 60), rng.uniform(-5, 35), ln, ln, C("南瓜叶"), L, fold=hi)
        for (x, y, r) in ((0.3, 0.22, 0.2), (-0.26, -0.34, 0.145), (0.05, -0.62, 0.105))[: 0 if kind == "pumpkin_leaf" else pick(3, 2, 1)]:
            c = V((x, y, r * 0.66))
            g.blob(c, r, T["pumpkin"], pick(32, 16, 10), pick(14, 5, 3), sz=0.72, ribs=1, rib_depth=0.1)
            g.tube([c + V((0, 0, r * 0.5)), c + V((0.01, 0.01, r * 0.82)), c + V((0.05, 0.02, r * 0.98))],
                   [r * 0.13, r * 0.09, r * 0.07], pick(8, 4, 3), T["stalk"], cap=not mob)
    elif kind == "sunflower":
        h = rng.uniform(1.55, 2.05)
        lean = V((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0))
        top = V((0, 0, h)) + lean
        g.tube([V((0, 0, -0.03)), V((0, 0, h * 0.55)) + lean * 0.3, top], [0.022, 0.017, 0.012], pick(8, 4, 3), T["stalk"])
        for i in range(pick(12, 7, 4)):
            z = h * (0.18 + 0.7 * i / pick(12, 7, 4))
            az = i * 137.5 + rng.uniform(-20, 20)
            ln = pick(0.27, 0.32, 0.4) * rng.uniform(0.85, 1.1)
            g.leaf(V((0, 0, z)), az, rng.uniform(-15, 25), ln, ln * 0.85, C("向日葵叶"), L, fold=hi)
        # 花盘朝南偏西（菜园太阳那一侧），略低头
        face = V((rng.uniform(-0.35, 0.15), -1.0, rng.uniform(0.0, 0.35))).normalized()
        side = face.cross(V((0, 0, 1))).normalized()
        up = side.cross(face).normalized()
        r = rng.uniform(0.15, 0.2)
        c = top + face * 0.03
        g.card(c, side * r, up * r, C("向日葵花"), L, face)
        if hi:
            g.card(c - face * 0.02, side * r * 0.9, (up * r * 0.9), C("向日葵花"), L, face)
        rot = face.to_track_quat("Z", "Y").to_matrix()
        g.blob(c + face * 0.008, r * 0.4, T["seed"], pick(16, 7, 5), pick(6, 2, 2), sz=0.35, rot=rot)
    elif kind == "bean":
        apex = V((0, 0, 1.75))
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            foot = V((math.cos(a) * 0.34, math.sin(a) * 0.34, -0.03))
            g.tube([foot, apex + (apex - foot) * 0.1], [0.012, 0.009], pick(6, 3, 3), T["stick"])
        n = pick(110, 34, 14)
        for i in range(n):
            z = rng.uniform(0.1, 1.55)
            rr = 0.34 * (1 - z / 1.85)
            a = math.pi / 4 + rng.randrange(4) * math.pi / 2 + rng.uniform(-0.45, 0.45)
            p = V((math.cos(a) * rr, math.sin(a) * rr, z))
            ln = pick(0.13, 0.18, 0.27) * rng.uniform(0.8, 1.2)
            g.leaf(p, math.degrees(a) + rng.uniform(-50, 50), rng.uniform(-35, 30), ln, ln * 0.9, C("豆叶"), L)
        for i in range(pick(16, 7, 0)):
            z = rng.uniform(0.35, 1.2)
            rr = 0.34 * (1 - z / 1.85) + 0.05
            a = rng.uniform(0, 2 * math.pi)
            p = V((math.cos(a) * rr, math.sin(a) * rr, z))
            g.tube([p, p + V((0.005, 0.0, -0.08)), p + V((0.02, 0.0, -0.16))], [0.006, 0.009, 0.003], 3, T["stalk"])
    elif kind == "marigold":
        for i in range(pick(12, 5, 3)):
            az = i * 72 + rng.uniform(-30, 30)
            g.leaf(V((0, 0, 0.0)), az, rng.uniform(25, 60), 0.17, 0.13, C("草簇"), L)
        for p, az in around(pick(11, 6, 3), 0.0, 0.13, 0.12, 0.19):
            r = pick(0.04, 0.047, 0.065)
            a = math.radians(az)
            g.card(p, V((r, 0, 0)), V((0, r, rng.uniform(0.005, 0.03))), C("万寿菊"), L)
    elif kind == "lavender":
        for i in range(pick(10, 3, 2)):
            a = math.pi * i / pick(10, 3, 2) + rng.uniform(-0.2, 0.2)
            g.card(V((0, 0, 0.15)), V((math.cos(a) * 0.2, math.sin(a) * 0.2, 0)), V((0, 0, 0.16)), C("草簇"), L, V((0, 0, 1)))
        for p, az in around(pick(34, 6, 3), 0.01, 0.17, 0.27, 0.4):
            tip = p + V((p.x * 0.2, p.y * 0.2, 0.11))
            if hi:
                g.tube([V((p.x * 0.5, p.y * 0.5, 0.1)), p], [0.004, 0.003], 3, T["stalk"])
                g.tube([p, p.lerp(tip, 0.5), tip], [0.008, 0.015, 0.003], 6, T["purple"])
            else:
                g.tube([p, tip], [pick(0.0, 0.022, 0.032), 0.004], 3, T["purple"])
    elif kind == "tuft":
        for i in range(pick(5, 2, 1)):
            a = math.pi * i / pick(5, 2, 1) + rng.uniform(-0.3, 0.3)
            h = rng.uniform(0.09, 0.17)
            g.card(V((0, 0, h / 2 - 0.01)), V((math.cos(a) * 0.12, math.sin(a) * 0.12, 0)), V((0, 0, h / 2)),
                   C("草簇") if seed % 2 else C("草簇2"), L, V((0, 0, 1)))
    elif kind == "seedling_pot":
        g.tube([V((0, 0, 0)), V((0, 0, 0.14)), V((0, 0, 0.17))], [0.07, 0.098, 0.108], pick(16, 7, 5), T["terra"])
        g.blob(V((0, 0, 0.145)), 0.092, M["compost"], pick(12, 6, 5), 2, sz=0.25)
        leafc = [C("草莓叶"), C("生菜叶"), C("番茄叶"), C("胡萝卜缨")][seed % 4]
        for i in range(pick(14, 6, 3)):
            ln = 0.17 * rng.uniform(0.8, 1.3)
            g.leaf(V((0, 0, 0.15)), i * 137.5, rng.uniform(25, 70), ln, ln * 0.85, leafc, L, fold=hi)
        if seed % 4 == 0:
            for i in range(3):
                a = i * 2.1
                g.blob(V((math.cos(a) * 0.11, math.sin(a) * 0.11, 0.15)), 0.022, T["red"], pick(10, 4, 4), pick(6, 2, 2), sz=1.3)
    elif kind == "watering_can":
        body = T["yellow"] if seed % 2 else T["zinc"]
        n = pick(24, 10, 6)
        g.tube([V((0, 0, 0)), V((0, 0, 0.02)), V((0, 0, 0.24)), V((0, 0, 0.27))], [0.105, 0.12, 0.115, 0.075], n, body)
        g.tube([V((0, 0, 0.27)), V((0, 0, 0.275))], [0.075, 0.07], n, body, cap=True)
        sp = [V((0.1, 0, 0.06)), V((0.2, 0, 0.14)), V((0.33, 0, 0.29))]
        g.tube(sp, [0.026, 0.018, 0.014], pick(10, 5, 4), body)
        g.tube([sp[-1], sp[-1] + V((0.035, 0, 0.033))], [0.016, 0.043], pick(14, 6, 5), body, cap=True)
        hd = [V((-0.11, 0, 0.07)), V((-0.21, 0, 0.14)), V((-0.19, 0, 0.29)), V((-0.06, 0, 0.35)), V((0.06, 0, 0.27))]
        g.tube(hd, [0.013] * 5, pick(8, 4, 3), body)
    elif kind == "basket":
        n = pick(28, 12, 8)
        g.tube([V((0, 0, 0)), V((0, 0, 0.09)), V((0, 0, 0.17))], [0.17, 0.22, 0.235], n, T["wicker"])
        g.tube([V((0, 0, 0.17)), V((0, 0, 0.195))], [0.245, 0.228], n, T["wicker"])
        g.blob(V((0, 0, 0.08)), 0.2, M["straw"], n, 2, sz=0.18)
        hd = [V((-0.22, 0, 0.17)), V((-0.17, 0, 0.34)), V((0, 0, 0.42)), V((0.17, 0, 0.34)), V((0.22, 0, 0.17))]
        g.tube(hd, [0.014] * 5, pick(8, 4, 3), T["wicker"])
        for i in range(pick(12, 8, 5)):
            a = i * 2.39
            r = 0.05 + 0.1 * ((i * 0.37) % 1)
            g.blob(V((math.cos(a) * r, math.sin(a) * r, 0.15 + 0.02 * (i % 3))), 0.048, T["red"], pick(12, 6, 4),
                   pick(8, 3, 2))
        for i in range(pick(5, 3, 2)):
            a = 0.3 * i - 0.3
            c = V((-0.02 + 0.03 * i, 0.06, 0.19))
            g.tube([c, c + V((math.cos(a) * 0.13, math.sin(a) * 0.13, 0.015)), c + V((math.cos(a) * 0.22, math.sin(a) * 0.22, 0.02))],
                   [0.024, 0.017, 0.004], pick(8, 4, 3), T["orange"], cap=False)
            g.card(c - V((math.cos(a) * 0.07, math.sin(a) * 0.07, 0)), V((0, 0.05, 0)), V((math.cos(a) * 0.08, math.sin(a) * 0.08, 0.02)),
                   C("胡萝卜缨"), L)
    elif kind.startswith("sign:"):
        idx = SIGNS.index(kind[5:])
        S = T["sign"]
        mi = g.m(S)
        col, row = idx % 4, idx // 4
        u0, v0 = col / 4.0 + 0.004, 1 - (row + 1) / 4.0 + 0.045
        du, dv = 0.25 - 0.008, 0.25 - 0.09
        g.tube([V((0, 0, -0.08)), V((0, 0, 0.3))], [0.016, 0.014], 4, M["bamboo"])
        w, h, z, t = 0.19, 0.12, 0.38, 0.011
        for s in (-1, 1):
            y = s * t
            pts = [V((-w * -s, y, z - h)), V((w * -s, y, z - h)), V((w * -s, y, z + h)), V((-w * -s, y, z + h))]
            if s < 0:
                pts = [V((-w, y, z - h)), V((w, y, z - h)), V((w, y, z + h)), V((-w, y, z + h))]
            else:
                pts = [V((w, y, z - h)), V((-w, y, z - h)), V((-w, y, z + h)), V((w, y, z + h))]
            g.face(pts, mi, [(u0, v0), (u0 + du, v0), (u0 + du, v0 + dv), (u0, v0 + dv)], [V((0, s, 0))] * 4)
        ew = g.m(M["bamboo"])
        for a, b_, n_ in (((-w, z + h), (w, z + h), V((0, 0, 1))), ((w, z - h), (-w, z - h), V((0, 0, -1))),
                          ((-w, z - h), (-w, z + h), V((-1, 0, 0))), ((w, z + h), (w, z - h), V((1, 0, 0)))):
            g.face([V((a[0], -t, a[1])), V((b_[0], -t, b_[1])), V((b_[0], t, b_[1])), V((a[0], t, a[1]))], ew,
                   [(0, 0), (0.3, 0), (0.3, 0.02), (0, 0.02)], [n_] * 4)
    # ---- 能拔能抱的单颗（原点＝自己底部正中）
    elif kind == "pumpkin_fruit":
        r = 0.17
        g.blob(V((0, 0, r * 0.72)), r, T["pumpkin"], pick(24, 14, 9), pick(12, 6, 4), sz=0.72, ribs=1, rib_depth=0.1)
        g.tube([V((0, 0, r * 1.34)), V((0.012, 0.01, r * 1.62)), V((0.05, 0.02, r * 1.76))],
               [r * 0.13, r * 0.09, r * 0.07], pick(8, 5, 3), T["stalk"], cap=True)
    elif kind in ("carrot_pull", "radish_pull"):
        if kind == "carrot_pull":
            g.tube([V((0, 0, 0)), V((0, 0, 0.07)), V((0, 0, 0.15)), V((0, 0, 0.165))], [0.004, 0.024, 0.036, 0.022],
                   pick(12, 7, 4), T["orange"], cap=True)
            top = 0.16
        else:
            g.blob(V((0, 0, 0.085)), 0.058, M["radish"], pick(16, 8, 5), pick(12, 5, 3), sz=1.45)
            g.blob(V((0, 0, 0.14)), 0.042, M["radish_top"], pick(14, 8, 5), pick(8, 3, 2), sz=0.6)
            top = 0.16
        n = pick(8, 4, 3)
        for i in range(n):
            a = math.radians(i * 180.0 / n + rng.uniform(-15, 15))
            h = rng.uniform(0.2, 0.27)
            g.card(V((0, 0, top + h / 2 - 0.01)), V((math.cos(a) * 0.08, math.sin(a) * 0.08, 0)),
                   V((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), h / 2)), C("胡萝卜缨"), L, V((0, 0, 1)))
    elif kind == "tomato_fruit":
        g.blob(V((0, 0, 0.052)), 0.058, T["red"], pick(20, 10, 6), pick(12, 6, 4), sz=0.9)
        for i in range(pick(5, 4, 3)):
            g.leaf(V((0, 0, 0.103)), i * 360.0 / pick(5, 4, 3), 12, 0.045, 0.026, C("番茄叶"), L)
    elif kind == "strawberry_fruit":
        g.blob(V((0, 0, 0.056)), 0.042, T["red"], pick(16, 8, 5), pick(10, 5, 3), sz=1.32)
        for i in range(pick(6, 4, 3)):
            g.leaf(V((0, 0, 0.108)), i * 360.0 / pick(6, 4, 3), 8, 0.042, 0.028, C("草莓叶"), L)
    else:
        raise ValueError(kind)
    return g.obj(name or "%s_%d_%s" % (kind, seed, res))

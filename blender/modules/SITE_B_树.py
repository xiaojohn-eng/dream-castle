# -*- coding: utf-8 -*-
"""SITE_B 的树：树干 + 分枝（树皮贴图）+ 带透明边的叶丛薄片，两三层、轮廓透光。原点在树根地面。
build(seed, res, M) → 网格物体。res: hi（约 3 万三角）/ web（≤1,500）/ mob（≤300）。"""
import math
import os
import random

import bpy
from mathutils import Matrix, Vector


def leaf_material(texdir, name="SITE_B_树叶"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(texdir, "SITE_B_树叶丛.png"), check_existing=True)
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "GREATER_THAN"
    lt.inputs[1].default_value = 0.45
    nt.links.new(tx.outputs["Alpha"], lt.inputs[0])
    nt.links.new(lt.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.62
    # 叶子背光也透亮一点
    nt.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.07
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    m.use_backface_culling = False
    return m


class G:
    def __init__(self):
        self.v, self.f, self.mi, self.uv, self.nor = [], [], [], [], []

    def face(self, pts, m, uv, nors):
        n = len(self.v)
        self.v.extend([tuple(p) for p in pts])
        self.nor.extend([tuple(x) for x in nors])
        self.f.append(list(range(n, n + len(pts))))
        self.mi.append(m)
        self.uv.append(uv)

    def tube(self, pts, radii, sides, m, vscale=1.0):
        rings = []
        dist = 0.0
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
            u = d.cross(up).normalized()
            w = d.cross(u).normalized()
            if i:
                dist += (p - pts[i - 1]).length
            ring = []
            for k in range(sides + 1):
                a = 2 * math.pi * k / sides
                n = u * math.cos(a) + w * math.sin(a)
                ring.append((p + n * radii[i], n, (k / sides * 2 * math.pi * radii[0], dist * vscale)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for k in range(sides):
                q = [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
                self.face([x[0] for x in q], m, [x[2] for x in q], [x[1] for x in q])

    def obj(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in mats:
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


def build(seed, res, M, name=None, height=6.6, radius=3.0):
    """M = (树皮材质, 树叶材质)。叶冠离地最低 2.3 m（不碍人、不挡车）。"""
    rng = random.Random(seed)
    g = G()
    sides = {"hi": 12, "web": 5, "mob": 4}[res]
    fork = 2.35 + rng.uniform(-0.1, 0.15)
    lean = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0))
    trunk = [Vector((0, 0, -0.05)), Vector((0, 0, 0.3)), Vector((lean.x * 0.5, lean.y * 0.5, fork * 0.6)),
             Vector((lean.x, lean.y, fork))]
    rad = [0.27, 0.19, 0.16, 0.145]
    if res == "mob":
        trunk, rad = [trunk[0], trunk[3]], [0.22, 0.14]
    g.tube(trunk, rad, sides, 0)
    cz = fork + (height - fork) * 0.55
    centre = Vector((lean.x, lean.y, cz))
    # 叶团中心：一圈 + 上层 + 中心，参差不齐
    clumps = []
    for i in range(6):
        a = 2 * math.pi * i / 6 + rng.uniform(-0.35, 0.35)
        rr = radius * rng.uniform(0.52, 0.72)
        clumps.append((Vector((math.cos(a) * rr, math.sin(a) * rr, rng.uniform(-0.75, 0.25))) + centre,
                       radius * rng.uniform(0.38, 0.52)))
    for i in range(3):
        a = 2 * math.pi * i / 3 + rng.uniform(-0.5, 0.5)
        clumps.append((Vector((math.cos(a) * radius * 0.32, math.sin(a) * radius * 0.32, rng.uniform(0.6, 1.15))) + centre,
                       radius * rng.uniform(0.4, 0.55)))
    clumps.append((centre + Vector((0, 0, 0.1)), radius * 0.6))
    # 分枝
    nb = {"hi": len(clumps), "web": 7, "mob": 0}[res]
    base = trunk[-1]
    for i in range(nb):
        c, r = clumps[i]
        mid = base.lerp(c, 0.5) + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0.0, 0.35)))
        if res == "web":
            g.tube([base - Vector((0, 0, 0.15)), mid, c], [0.1, 0.06, 0.02], 4, 0)
        else:
            g.tube([base - Vector((0, 0, 0.15)), mid, c], [0.11, 0.065, 0.025], 7, 0)
            for _ in range(5):
                t = c + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1))).normalized() * r * 0.8
                g.tube([mid.lerp(c, rng.uniform(0.2, 0.9)), t], [0.035, 0.008], 5, 0)
    # 叶丛薄片
    ncards, size = {"hi": (2400, 0.56), "web": (270, 1.18), "mob": (125, 1.55)}[res]
    total = sum(r * r for _c, r in clumps)
    for c, r in clumps:
        k = max(3, int(round(ncards * r * r / total)))
        for _ in range(k):
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            rad_ = r * (0.45 + 0.58 * rng.random() ** 0.45)
            p = c + Vector((d.x, d.y, d.z * 0.78)) * rad_
            if p.z < 2.3 + size * 0.35:
                p.z = 2.3 + size * 0.35 + rng.random() * 0.25
            # 朝向：大体朝外朝上，带随机
            n = (d * 0.7 + Vector((0, 0, 0.55)) + Vector((rng.gauss(0, 0.45), rng.gauss(0, 0.45), rng.gauss(0, 0.3))))
            n.normalize()
            t = n.orthogonal().normalized()
            t = Matrix.Rotation(rng.uniform(0, 2 * math.pi), 3, n) @ t
            b = n.cross(t)
            h = size * rng.uniform(0.78, 1.2) / 2
            pts = [p - t * h - b * h, p + t * h - b * h, p + t * h + b * h, p - t * h + b * h]
            v = rng.randrange(4)
            u0, v0 = (v % 2) * 0.5, 0.5 - (v // 2) * 0.5
            uv = [(u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5)]
            soft = ((p - centre).normalized() * 0.8 + Vector((0, 0, 0.55))).normalized()
            g.face(pts, 1, uv, [soft] * 4)
    return g.obj(name or "tree_%d_%s" % (seed, res), M)

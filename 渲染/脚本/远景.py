# -*- coding: utf-8 -*-
"""远景.py —— 庄园围墙外的一圈（替掉 外围地面.py 那块平地）。存成自带贴图的 .blend，集合仍叫「渲染_外围地面」，真光看和正式图都载它。
    CASTLE_ROOT=<项目根，只读素材> blender -b --factory-startup -t 4 --python 远景.py -- <出.blend> <出.json>
  1. 地：从围墙一直铺到 4 公里外，近处是深浅不一的草地，200 米外渐渐变成一块块田，颜色各不同；离墙 12 米起慢慢有起伏；
  2. 树林：墙外 20–150 米一圈，三种树，疏密有空地，林边有矮树；再远处田埂上零散一丛丛；
  3. 山：三层，北和西北最高、东南最低。越远越透，透出后面的天，所以白天、傍晚、夜里颜色自己就对；
  4. 车道：大门外往南一直弯到远处。
树影只落在 45 米以内：不然傍晚太阳低，一圈树会把整个庄园遮黑。"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector, noise

ROOT = os.environ["CASTLE_ROOT"]
sys.path.insert(0, ROOT + "/blender/lib")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
import mat  # noqa: E402

OUT, INFO = sys.argv[sys.argv.index("--") + 1:][:2]
C, H = (0.0, 14.0), (130.0, 126.0)
TREES = [("tree_ash_large", "大白蜡", 0.40), ("tree_oak_large", "大橡树", 0.32), ("tree_oak_medium", "中橡树", 0.28)]
RIDGES = [(1500.0, 95.0, 0.62, 11), (2300.0, 210.0, 0.40, 22), (3500.0, 420.0, 0.24, 33)]       # 距离、最高、实几成、种子
rnd = random.Random(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
coll = bpy.data.collections.new("渲染_外围地面")
sc.collection.children.link(coll)


def fbm(x, y, s, seed=0.0, octv=4):
    return noise.fractal(Vector((x / s, y / s, seed)), 1.0, 2.0, octv)


def step(v, a, b):
    t = max(0.0, min(1.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def dist(x, y):
    """离庄园边界多远（里面是 0）。"""
    return math.hypot(max(abs(x - C[0]) - H[0], 0.0), max(abs(y - C[1]) - H[1], 0.0))


def road_x(y):
    """车道中线：大门外 90 米直，往后慢慢弯。"""
    t = max(0.0, -201.0 - y)
    return 55.0 * math.sin(t / 230.0) * step(t, 0, 160)


def height(x, y):
    d = dist(x, y)
    z = -0.03 + step(d, 12, 150) * 2.4 * fbm(x, y, 85.0, 1.0) + step(d, 180, 1200) * 20.0 * fbm(x, y, 430.0, 2.0) + max(0.0, d - 150) * 0.011
    if y < -111:
        flat = -0.03 + max(0.0, d - 150) * 0.011 + step(d, 180, 1200) * 8.0 * fbm(0.0, y, 430.0, 2.0)
        w = 1.0 - step(abs(x - road_x(y)), 9.0, 42.0)
        z = z * (1 - w) + flat * w
    return z


# ---------------------------------------------------------------- 地
def rim(n_edge=44, n_cor=9):
    """边界一圈的点和朝外的方向（四角走圆弧）。"""
    x0, y0, x1, y1 = C[0] - H[0], C[1] - H[1], C[0] + H[0], C[1] + H[1]
    out = []
    for (ax, ay), (bx, by), nx, ny in (((x1, y0), (x1, y1), 1, 0), ((x1, y1), (x0, y1), 0, 1), ((x0, y1), (x0, y0), -1, 0), ((x0, y0), (x1, y0), 0, -1)):
        for i in range(n_edge):
            t = i / n_edge
            out.append((ax + (bx - ax) * t, ay + (by - ay) * t, nx, ny))
        a0 = math.atan2(ny, nx)
        for i in range(n_cor):
            a = a0 + (i / n_cor) * math.pi / 2
            out.append((bx, by, math.cos(a), math.sin(a)))
    return out


R = rim()
ds, d = [0.0, 3.0, 7.0, 12.0], 12.0
while d < 4300:
    d = d * 1.13 + 2.0
    ds.append(d)
vs, fs = [], []
for d in ds:
    for px, py, nx, ny in R:
        x, y = px + nx * d, py + ny * d
        vs.append((x, y, height(x, y)))
n = len(R)
for k in range(len(ds) - 1):
    for i in range(n):
        j = (i + 1) % n
        fs.append((k * n + i, (k + 1) * n + i, (k + 1) * n + j, k * n + j))
me = bpy.data.meshes.new("外围_草地")
me.from_pydata(vs, [], fs)
me.polygons.foreach_set("use_smooth", [True] * len(fs))
a = me.attributes.new("d", "FLOAT", "POINT")
a.data.foreach_set("value", [d for d in ds for _ in R])
me.update()
ground = bpy.data.objects.new("外围_草地", me)
coll.objects.link(ground)
ground.visible_shadow = False


def node(nt, t, **kw):
    x = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(x, k, v)
    return x


def mixc(nt, f, a, b, blend="MIX"):
    m = node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    for i, v in ((0, f), (6, a), (7, b)):
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        elif isinstance(v, tuple):
            m.inputs[i].default_value = v + (1.0,)
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[2]


def maprange(nt, v, a, b, c=0.0, d=1.0):
    m = node(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    for i, x in ((1, a), (2, b), (3, c), (4, d)):
        m.inputs[i].default_value = x
    nt.links.new(v, m.inputs[0])
    return m.outputs[0]


g = bpy.data.materials.new("外围_草地")
nt, L = g.node_tree, g.node_tree.links
nt.nodes.clear()
geo = node(nt, "ShaderNodeNewGeometry")
da = node(nt, "ShaderNodeAttribute", attribute_name="d").outputs["Fac"]
src = mat.get("草坪")
im = next(x.image for x in src.node_tree.nodes if x.type == "TEX_IMAGE" and "color" in os.path.basename(x.image.filepath))


def tex(size, rot):
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size, 1 / size, 1)
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    L.new(geo.outputs["Position"], mp.inputs[0])
    t = node(nt, "ShaderNodeTexImage", image=im)
    L.new(mp.outputs[0], t.inputs[0])
    return t.outputs["Color"]


def noi(scale, detail=4.0, dist_=0.0):
    x = node(nt, "ShaderNodeTexNoise")
    x.inputs["Scale"].default_value, x.inputs["Detail"].default_value, x.inputs["Distortion"].default_value = scale, detail, dist_
    L.new(geo.outputs["Position"], x.inputs["Vector"])
    return x.outputs["Fac"]


base = mixc(nt, maprange(nt, noi(0.05), 0.4, 0.6), tex(2.2, 0.0), tex(3.1, 0.7))              # 两种大小错开，看不出重复
base = mixc(nt, maprange(nt, noi(0.018, 6.0, 0.6), 0.36, 0.66), base, mixc(nt, 1.0, base, (0.62, 0.72, 0.55), "MULTIPLY"))    # 深绿的片
base = mixc(nt, maprange(nt, noi(0.027, 5.0, 1.0), 0.52, 0.72, 0.0, 0.62), base, (0.235, 0.215, 0.085))                       # 发黄的片
base = mixc(nt, maprange(nt, noi(0.009, 3.0, 0.4), 0.50, 0.70, 0.0, 0.5), base, (0.125, 0.185, 0.045))                        # 嫩绿的片
# 田：一格一个颜色，格子边是深色田埂
warp = node(nt, "ShaderNodeVectorMath", operation="ADD")
wn = node(nt, "ShaderNodeTexNoise")
wn.inputs["Scale"].default_value = 0.004
L.new(geo.outputs["Position"], wn.inputs["Vector"])
ws = node(nt, "ShaderNodeVectorMath", operation="SCALE")
ws.inputs["Scale"].default_value = 90.0
L.new(wn.outputs["Color"], ws.inputs[0])
L.new(geo.outputs["Position"], warp.inputs[0])
L.new(ws.outputs[0], warp.inputs[1])
mp = node(nt, "ShaderNodeMapping")
mp.inputs["Scale"].default_value, mp.inputs["Rotation"].default_value = (1 / 210.0, 1 / 135.0, 0.0), (0, 0, 0.35)
L.new(warp.outputs[0], mp.inputs[0])
vo = node(nt, "ShaderNodeTexVoronoi", distance="CHEBYCHEV")
vo.inputs["Scale"].default_value, vo.inputs["Randomness"].default_value = 1.0, 0.55
L.new(mp.outputs[0], vo.inputs["Vector"])
ve = node(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
ve.inputs["Scale"].default_value, ve.inputs["Randomness"].default_value = 1.0, 0.55
L.new(mp.outputs[0], ve.inputs["Vector"])
se = node(nt, "ShaderNodeSeparateColor")
L.new(vo.outputs["Color"], se.inputs[0])
cr = node(nt, "ShaderNodeValToRGB")
cr.color_ramp.interpolation = "CONSTANT"
cols = [(0.0, (0.085, 0.140, 0.035)), (0.2, (0.250, 0.215, 0.085)), (0.36, (0.060, 0.105, 0.028)), (0.54, (0.150, 0.185, 0.055)),
        (0.7, (0.170, 0.125, 0.070)), (0.8, (0.105, 0.170, 0.050)), (0.92, (0.300, 0.265, 0.075))]
el = cr.color_ramp.elements
el[0].position, el[0].color = cols[0][0], cols[0][1] + (1,)
el[1].position, el[1].color = cols[1][0], cols[1][1] + (1,)
for p, c in cols[2:]:
    e = el.new(p)
    e.color = c + (1,)
L.new(se.outputs[0], cr.inputs[0])
field = mixc(nt, maprange(nt, noi(0.03, 5.0), 0.3, 0.7, 0.0, 0.35), cr.outputs[0], (0.10, 0.12, 0.04))
field = mixc(nt, maprange(nt, ve.outputs["Distance"], 0.012, 0.035, 1.0, 0.0), field, (0.030, 0.050, 0.018))
col = mixc(nt, maprange(nt, da, 150.0, 330.0), base, field)
col = mixc(nt, maprange(nt, da, 500.0, 3200.0, 0.0, 0.80), col, (0.27, 0.33, 0.36))              # 越远越淡越蓝：空气
p = node(nt, "ShaderNodeBsdfPrincipled")
L.new(col, p.inputs["Base Color"])
p.inputs["Roughness"].default_value = 0.95
p.inputs["Specular IOR Level"].default_value = 0.1
L.new(p.outputs[0], node(nt, "ShaderNodeOutputMaterial").inputs["Surface"])
me.materials.append(g)

# ---------------------------------------------------------------- 车道
rv, rf, ys = [], [], [-111.0 - 6.0 * i for i in range(130)]
for y in ys:
    for s in (-3.0, 3.0):
        x = road_x(y) + s
        rv.append((x, y, height(road_x(y), y) + 0.02))
for i in range(len(ys) - 1):
    rf.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
rm = bpy.data.meshes.new("外围_车道")
rm.from_pydata(rv, [], rf)
uv = rm.uv_layers.new(name="UVMap")
for li, lp in enumerate(rm.loops):
    v = rm.vertices[lp.vertex_index].co
    uv.data[li].uv = (v.x - road_x(v.y), v.y)
r = mat.get("石板铺地").copy()
r.name = "外围_车道"
rm.materials.append(r)
road = bpy.data.objects.new("外围_车道", rm)
coll.objects.link(road)
road.visible_shadow = False


# ---------------------------------------------------------------- 树
def tree_material(m, leafish):
    """每棵颜色差一点；树影只管 45 米。"""
    if m.get("远景"):
        return
    m["远景"] = 1
    nt, L = m.node_tree, m.node_tree.links
    b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
    out = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL")
    if b is not None:
        bc = b.inputs["Base Color"]
        oi = node(nt, "ShaderNodeObjectInfo")
        hs = node(nt, "ShaderNodeHueSaturation")
        L.new(maprange(nt, oi.outputs["Random"], 0, 1, 0.478, 0.512), hs.inputs["Hue"])
        L.new(maprange(nt, oi.outputs["Random"], 0, 1, 0.92, 0.70), hs.inputs["Saturation"])
        L.new(maprange(nt, oi.outputs["Random"], 0, 1, 0.80, 1.30), hs.inputs["Value"])
        if bc.is_linked:
            L.new(bc.links[0].from_socket, hs.inputs["Color"])
        else:
            hs.inputs["Color"].default_value = bc.default_value
        L.new(hs.outputs["Color"], bc)
    surf = out.inputs["Surface"].links[0].from_socket
    if b is not None and b.inputs["Alpha"].is_linked:                # 叶子：逆光时透一点亮，不然背光一面发黑
        tl, t0 = node(nt, "ShaderNodeBsdfTranslucent"), node(nt, "ShaderNodeBsdfTransparent")
        L.new(mixc(nt, 1.0, b.inputs["Base Color"].links[0].from_socket, (1.5, 1.6, 0.8), "MULTIPLY"), tl.inputs[0])
        cut, half = node(nt, "ShaderNodeMixShader"), node(nt, "ShaderNodeMixShader")
        L.new(b.inputs["Alpha"].links[0].from_socket, cut.inputs[0])
        L.new(t0.outputs[0], cut.inputs[1])
        L.new(tl.outputs[0], cut.inputs[2])
        half.inputs[0].default_value = 0.38
        L.new(surf, half.inputs[1])
        L.new(cut.outputs[0], half.inputs[2])
        surf = half.outputs[0]
    lp = node(nt, "ShaderNodeLightPath")
    gt = node(nt, "ShaderNodeMath", operation="GREATER_THAN")
    gt.inputs[1].default_value = 45.0
    L.new(lp.outputs["Ray Length"], gt.inputs[0])
    mu = node(nt, "ShaderNodeMath", operation="MULTIPLY")
    L.new(lp.outputs["Is Shadow Ray"], mu.inputs[0])
    L.new(gt.outputs[0], mu.inputs[1])
    mx, tr = node(nt, "ShaderNodeMixShader"), node(nt, "ShaderNodeBsdfTransparent")
    L.new(mu.outputs[0], mx.inputs[0])
    L.new(surf, mx.inputs[1])
    L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])


kinds = bpy.data.collections.new("外围_树种")
for i, (aid, _zh, _w) in enumerate(TREES):
    before = set(bpy.data.objects)
    o = kit.place(aid, (0, 0, 0), 0.0, 1.0, coll=coll)
    bpy.context.view_layer.update()
    parts = [x for x in [o] + list(o.children_recursive) if x.type == "MESH"]
    bm_v, bm_f, mats, midx, uvs = [], [], [], [], []
    for x in parts:                                       # 一棵树并成一个网格，坐标归到树根
        mw = x.matrix_world
        base_i = len(bm_v)
        bm_v += [tuple(mw @ v.co) for v in x.data.vertices]
        off = len(mats)
        mats += [s.material for s in x.material_slots]
        ul = x.data.uv_layers.active
        for pl in x.data.polygons:
            bm_f.append([base_i + v for v in pl.vertices])
            midx.append(off + pl.material_index)
            uvs += [tuple(ul.data[li].uv) if ul else (0, 0) for li in pl.loop_indices]
    m2 = bpy.data.meshes.new("外围树_%d" % i)
    m2.from_pydata(bm_v, [], bm_f)
    for m in mats:
        m2.materials.append(m)
        tree_material(m, True)
    m2.polygons.foreach_set("material_index", midx)
    m2.polygons.foreach_set("use_smooth", [True] * len(bm_f))
    u2 = m2.uv_layers.new(name="UVMap")
    u2.data.foreach_set("uv", [c for t in uvs for c in t])
    m2.update()
    kinds.objects.link(bpy.data.objects.new("外围树_%d_%s" % (i, aid), m2))
    for x in [o] + list(o.children_recursive):
        bpy.data.objects.remove(x, do_unlink=True)

pts = []
cell = {}


def put(x, y, k, s, gap):
    kx, ky = int(x // 8), int(y // 8)
    for i in range(kx - 1, kx + 2):
        for j in range(ky - 1, ky + 2):
            for (u, v, gg) in cell.get((i, j), ()):
                if (u - x) ** 2 + (v - y) ** 2 < (min(gap, gg)) ** 2:
                    return False
    cell.setdefault((kx, ky), []).append((x, y, gap))
    pts.append((x, y, height(x, y) - 0.15, k, s, rnd.uniform(0, 6.283)))
    return True


def pick():
    r = rnd.random()
    return 0 if r < TREES[0][2] else 1 if r < TREES[0][2] + TREES[1][2] else 2


for _ in range(45000):
    x, y = rnd.uniform(C[0] - H[0] - 155, C[0] + H[0] + 155), rnd.uniform(C[1] - H[1] - 155, C[1] + H[1] + 155)
    d = dist(x, y)
    if not 18 <= d <= 152 or (y < -105 and abs(x - road_x(y)) < 13):
        continue
    w = fbm(x, y, 58.0, 5.0, 3) * 1.15 + 0.34 + 0.20 * step(d, 40, 95) - 0.35 * step(d, 105, 152)     # 有密有空：空地能看出去，看得见后面的田和山
    if rnd.random() > max(0.0, min(1.0, w * 1.7)):
        continue
    edge = d < 34 or w < 0.28
    if edge and rnd.random() < 0.65:
        put(x, y, 2, rnd.uniform(0.32, 0.75), 3.6)                                # 林边矮树
    else:
        k = pick()
        put(x, y, k, rnd.uniform(0.58, 1.02) if rnd.random() < 0.7 else rnd.uniform(0.95, 1.28), 7.2 if k < 2 else 5.0)
n_ring = len(pts)
for _ in range(150):                                                              # 田埂上一丛丛
    a, d0 = rnd.uniform(0, 6.283), rnd.uniform(330, 1150)
    cx, cy, dr = C[0] + math.cos(a) * d0, C[1] + math.sin(a) * d0, rnd.uniform(0, math.pi)
    if cy < -105 and abs(cx - road_x(cy)) < 45:
        continue
    for i in range(rnd.randint(3, 13)):
        t = rnd.uniform(-55, 55)
        x, y = cx + math.cos(dr) * t + rnd.uniform(-7, 7), cy + math.sin(dr) * t + rnd.uniform(-7, 7)
        if dist(x, y) > 165:
            put(x, y, pick(), rnd.uniform(0.7, 1.25), 5.0)
tm = bpy.data.meshes.new("外围_树林")
tm.vertices.add(len(pts))
tm.vertices.foreach_set("co", [c for q in pts for c in q[:3]])
tm.attributes.new("k", "INT", "POINT").data.foreach_set("value", [q[3] for q in pts])
tm.attributes.new("s", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [c for q in pts for c in (q[4] * rnd.uniform(0.92, 1.1), q[4] * rnd.uniform(0.92, 1.1), q[4])])
tm.attributes.new("r", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", [c for q in pts for c in (rnd.uniform(-.03, .03), rnd.uniform(-.03, .03), q[5])])
tm.update()
to = bpy.data.objects.new("外围_树林", tm)
coll.objects.link(to)
ng = bpy.data.node_groups.new("外围_种树", "GeometryNodeTree")
ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
ci = ng.nodes.new("GeometryNodeCollectionInfo")
ci.inputs["Collection"].default_value = kinds
ci.inputs["Separate Children"].default_value = True
ci.inputs["Reset Children"].default_value = True
io = ng.nodes.new("GeometryNodeInstanceOnPoints")
io.inputs["Pick Instance"].default_value = True
ng.links.new(gi.outputs[0], io.inputs["Points"])
ng.links.new(ci.outputs[0], io.inputs["Instance"])
for nm, typ, sk in (("k", "INT", "Instance Index"), ("r", "FLOAT_VECTOR", "Rotation"), ("s", "FLOAT_VECTOR", "Scale")):
    na = ng.nodes.new("GeometryNodeInputNamedAttribute")
    na.data_type = typ
    na.inputs["Name"].default_value = nm
    ng.links.new(next(s for s in na.outputs if s.name == "Attribute" and s.enabled), io.inputs[sk])
ng.links.new(io.outputs[0], go.inputs[0])
to.modifiers.new("种树", "NODES").node_group = ng


# ---------------------------------------------------------------- 山
def lift(az):
    """方位（北 0、东 90）→ 高低 0–1：北偏西和西北最高，东南最低。"""
    a = math.radians(az)
    return max(0.0, min(1.0, 0.56 + 0.34 * math.cos(a - math.radians(335)) + 0.12 * math.cos(2 * (a - math.radians(300)))))


prof = {}
for li, (dist_, top, solid, seed) in enumerate(RIDGES):
    n = 540
    v, f = [], []
    rows = 5
    line = []
    for i in range(n):
        az = 360.0 * i / n
        a = math.radians(az)
        ux, uy = math.sin(a), math.cos(a)
        rid = 0.5 + 0.5 * fbm(ux * 5.2, uy * 5.2, 1.0, seed, 6)
        h = top * lift(az) * (0.34 + 0.86 * max(0.0, rid))
        line.append(h)
        for k in range(rows):
            t = k / (rows - 1)
            rr = dist_ + t * dist_ * 0.16
            hh = h * (t ** 0.8) * (1 + 0.10 * fbm(ux * 16, uy * 16, 1.0, seed + k, 3) * (1 - t)) + dist_ * 0.0085 * (1 - t) - 4 * (1 - t)
            v.append((C[0] + ux * rr, C[1] + uy * rr, hh))
    for i in range(n):
        j = (i + 1) % n
        for k in range(rows - 1):
            f.append((i * rows + k, j * rows + k, j * rows + k + 1, i * rows + k + 1))
    mm = bpy.data.meshes.new("外围_山_%d" % (li + 1))
    mm.from_pydata(v, [], f)
    mm.polygons.foreach_set("use_smooth", [True] * len(f))
    mt = bpy.data.materials.new("外围_山_%d" % (li + 1))
    nt, L = mt.node_tree, mt.node_tree.links
    nt.nodes.clear()
    geo = node(nt, "ShaderNodeNewGeometry")
    nn = node(nt, "ShaderNodeTexNoise")
    nn.inputs["Scale"].default_value, nn.inputs["Detail"].default_value = 0.008, 7.0
    L.new(geo.outputs["Position"], nn.inputs["Vector"])
    c = mixc(nt, maprange(nt, nn.outputs["Fac"], 0.35, 0.65), (0.055, 0.080, 0.050), (0.105, 0.125, 0.085))
    df, tr, mx = node(nt, "ShaderNodeBsdfDiffuse"), node(nt, "ShaderNodeBsdfTransparent"), node(nt, "ShaderNodeMixShader")
    L.new(c, df.inputs[0])
    sx = node(nt, "ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sx.inputs[0])
    L.new(maprange(nt, sx.outputs[2], 0.0, top * 0.55, solid * 0.55, solid), mx.inputs[0])       # 山脚雾重、山头清楚一点
    L.new(tr.outputs[0], mx.inputs[1])
    L.new(df.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], node(nt, "ShaderNodeOutputMaterial").inputs["Surface"])
    mm.materials.append(mt)
    mo = bpy.data.objects.new("外围_山_%d" % (li + 1), mm)
    coll.objects.link(mo)
    mo.visible_shadow = False
    prof["第%d层" % (li + 1)] = {"离中心_m": dist_, "最高_m": round(max(line)), "每30度高_m（北0东90）": [round(max(line[int(n * q / 12) - 8:int(n * q / 12) + 9] or line[:9] + line[-8:])) for q in range(12)]}

for m in bpy.data.materials:                              # 颜色已经调好，出图时别再套草坪、做旧那几道
    m["h24"] = m["ggr_grass"] = m["rp_realism"] = 1
bpy.ops.file.pack_all()
for x in list(bpy.data.images):
    if not x.users:
        bpy.data.images.remove(x)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT + ".new.blend", compress=False)
os.replace(OUT + ".new.blend", OUT)
info = {"树": {"一圈_棵": n_ring, "田埂_棵": len(pts) - n_ring, "种": [[a, z, w] for a, z, w in TREES], "每种棵数": [sum(q[3] == k for q in pts) for k in range(3)]},
        "山": prof, "MB": round(os.path.getsize(OUT) / 1e6, 1), "地面三角": 2 * len(fs), "贴图": len(bpy.data.images)}
json.dump(info, open(INFO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("远景存好", OUT, json.dumps(info, ensure_ascii=False), flush=True)
os._exit(0)

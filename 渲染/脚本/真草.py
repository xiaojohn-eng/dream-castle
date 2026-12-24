# -*- coding: utf-8 -*-
"""真草.py —— 新的近处细草，真光看和正式图用同一套（替掉 草坪h24.lawn_patch/scatter 和 共用草.apply 的老铺法）。
    import 真草; 真草.apply(机位, 看向或 None, R=32)      # 看向给 None 就铺一整圈（全景）
每张图现找现铺：从上往下打射线，落在「草坪 / 草地」材质上的地方长草，不靠事先存好的草地块，所以换了模型不会从新花坛里穿出来。
  · 一簇约 150 根，叶宽 2–3.5 毫米、长 3–6 厘米、有弯有直；近处每平米约 1.3 万根，密到看不见底；
  · 先从正上方拍一张地面颜色图，每簇草照自己脚下那点的颜色长，往嫩绿偏一半；泥地、黄土上自动变稀；每根深浅不一，根暗尖亮；
  · 物体带 x_no_auto_grass = True 的不铺（自己做了真草的块用）；
  · 路、石头、花坛边：离边越近越疏越矮；花和叶子不算挡路的，草一直长到花脚下，不留圈；
  · 越远越疏、越矮、颜色越靠近地面贴图，到 R 处正好没了，没有分界线。"""
import math
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LAWN = ("草坪", "草地")
SOFT = ("花", "叶", "草", "蕨", "藤", "苔", "leaf", "flower", "grass", "petal", "plant")
HARD = ("坛", "岗", "砖", "箱", "盆", "石", "岩", "木", "路", "边")
NAME = "渲染_真草"
CLUMP_R, BLADES, KINDS = 0.11, 150, 6
_CACHE = {}
BIG = 12000                       # 面数超过这么多的硬东西（树、雕像、整片栏杆）不取网格，只算落脚的一小圈


def log(m):
    print("[真草 %s] %s" % (time.strftime("%H:%M:%S"), m), flush=True)


def _is_lawn(m):
    return bool(m) and any(w in m.name for w in LAWN)


def _soft(m):
    return bool(m) and any(w in m.name for w in SOFT) and not any(w in m.name for w in HARD)


def _up_image(node, depth=0):
    if node is None or depth > 8:
        return None
    if node.type == "TEX_IMAGE":
        return node.image
    for i in node.inputs:
        if i.is_linked:
            r = _up_image(i.links[0].from_node, depth + 1)
            if r:
                return r
    return None


_MAPS = []


def colour_map(cx, cy, half, z, lawns):
    """从 z 高往下正投影拍一张「底色」（不含光影），线性颜色。返回 {中心, 半宽, 数组[行=y 从南到北, 列=x]}。
    另开一个场景、只放草坪那几个物体：别的都不进来，不然等于把整个园子又装一遍内存。"""
    import os
    import tempfile
    for m in _MAPS:
        if abs(m["cx"] - cx) + half <= m["half"] + 0.5 and abs(m["cy"] - cy) + half <= m["half"] + 0.5 and abs(m["z"] - z) < 1.5:
            return m
    t0 = time.time()
    main = bpy.context.scene
    sc = bpy.data.scenes.new("取地面色")
    for o in lawns:
        sc.collection.objects.link(o)
    cd = bpy.data.cameras.new("俯拍")
    cd.type, cd.ortho_scale, cd.clip_start, cd.clip_end = "ORTHO", 2 * half, 0.01, 60
    cam = bpy.data.objects.new("俯拍", cd)
    cam.location = (cx, cy, z)
    sc.collection.objects.link(cam)
    sc.camera = cam
    n = int(min(1024, max(256, 2 * half / 0.15)))
    r = sc.render
    r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage = "CYCLES", n, n, 100
    r.use_persistent_data = False
    sc.cycles.device = main.cycles.device
    sc.cycles.samples, sc.cycles.use_adaptive_sampling, sc.cycles.use_denoising = 6, False, False
    sc.cycles.max_bounces = 0
    vl = sc.view_layers[0]
    vl.use_pass_diffuse_color = True
    ng = bpy.data.node_groups.new("取地面色", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl, go = ng.nodes.new("CompositorNodeRLayers"), ng.nodes.new("NodeGroupOutput")
    rl.scene = sc
    out = next(s for s in rl.outputs if s.name in ("Diffuse Color", "DiffCol"))
    ng.links.new(out, go.inputs[0])
    sc.compositing_node_group = ng
    r.use_compositing = True
    r.image_settings.file_format, r.image_settings.color_depth = "OPEN_EXR", "32"
    fd, tmp = tempfile.mkstemp(suffix=".exr", dir=os.environ.get("CASTLE_ROOT"))
    os.close(fd)
    r.filepath = tmp
    bpy.ops.render.render(scene=sc.name, write_still=True)
    im = bpy.data.images.load(tmp, check_existing=False)
    px = np.empty(n * n * im.channels, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    os.remove(tmp)
    bpy.data.scenes.remove(sc)
    bpy.data.node_groups.remove(ng)
    a = np.nan_to_num(px.reshape(n, n, -1)[:, :, :3].astype(np.float64))
    k = max(1, int(round(0.45 / (2 * half / n))))                    # 半米内抹匀：不要让一个小石子把一簇草染灰
    for c in range(3):
        a[:, :, c] = _blur(a[:, :, c], k)
    m = {"cx": cx, "cy": cy, "half": half, "z": z, "a": np.clip(a, 0, 1), "n": n}
    _MAPS.append(m)
    log("地面颜色图 %d×%d，%.0f 米见方，%.1f 秒" % (n, n, 2 * half, time.time() - t0))
    return m


def ground_colour(m):
    """这种草坪材质的平均底色（线性）。有贴图就缩小了取平均，没有就用底色数值。"""
    if m.get("真草底色"):
        return tuple(m["真草底色"])
    col = (0.058, 0.106, 0.022)
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
    if b:
        s = b.inputs["Base Color"]
        im = _up_image(s.links[0].from_node) if s.is_linked else None
        if im is not None and im.size[0]:
            c = im.copy()
            c.scale(64, 64)
            px = np.empty(64 * 64 * 4, dtype=np.float32)
            c.pixels.foreach_get(px)
            bpy.data.images.remove(c)
            a = px.reshape(-1, 4)[:, :3]
            a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
            col = tuple(float(x) for x in a.mean(0))
        elif not s.is_linked:
            col = tuple(s.default_value)[:3]
    m["真草底色"] = col
    return col


def _visible_meshes():
    sc = bpy.context.scene
    hidden = set()

    def walk(c, off):
        off = off or c.hide_render
        if off:
            hidden.add(c.name)
        for ch in c.children:
            walk(ch, off)
    for ch in sc.collection.children:
        walk(ch, False)
    seen = {o.name for o in sc.collection.objects}
    for c in sc.collection.children_recursive:
        if c.name not in hidden:
            seen.update(o.name for o in c.objects)
    return [o for o in sc.objects if o.type == "MESH" and not o.hide_render and o.name in seen
            and not o.name.startswith("渲染_")]


def _tris(o, dg):
    """物体的世界坐标三角和每个三角是什么：2 草坪、1 花叶（不挡草）、0 硬东西。草坪的留着下一张用，别的用完就扔。"""
    if o.name in _CACHE:
        return _CACHE[o.name]
    lawn = any(_is_lawn(s.material) for s in o.material_slots)
    ev = o.evaluated_get(dg) if o.modifiers else o
    try:
        me = ev.to_mesh() if o.modifiers else o.data
    except RuntimeError:
        return None
    me.calc_loop_triangles()
    nv, nt = len(me.vertices), len(me.loop_triangles)
    r = None
    if nt:
        co = np.empty(nv * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        mw = np.array(o.matrix_world, dtype=np.float32)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        tri = np.empty(nt * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        mi = np.empty(nt, dtype=np.int32)
        me.loop_triangles.foreach_get("material_index", mi)
        mats = [s.material for s in o.material_slots] or [None]
        own = bool(o.get("x_no_auto_grass"))
        kind = np.array([2 if _is_lawn(m) and not own else 1 if _soft(m) else 0 for m in mats], dtype=np.int8)
        mi = np.clip(mi, 0, len(mats) - 1)
        r = (co, tri.reshape(-1, 3), kind[mi], mi, [m.name if m else "" for m in mats])
    if o.modifiers:
        ev.to_mesh_clear()
    if lawn:
        _CACHE[o.name] = r
    return r


def _foot(o, bb):
    """落脚的一小圈 (x, y, 半径 x, 半径 y, 底高)：高过 1.5 米的当树、柱子，只算根部；矮的算外框的八成。"""
    lo = [min(v[k] for v in bb) for k in range(3)]
    hi = [max(v[k] for v in bb) for k in range(3)]
    if hi[2] - lo[2] > 1.5:
        p, r = o.matrix_world.translation, min(0.5, max(0.12, 0.03 * (hi[2] - lo[2])))
        inside = lo[0] <= p.x <= hi[0] and lo[1] <= p.y <= hi[1]
        x, y = (p.x, p.y) if inside else ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
        return x, y, r, r, lo[2]
    return (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0.4 * (hi[0] - lo[0]), 0.4 * (hi[1] - lo[1]), lo[2]


def _lawns_all(pts, R):
    """几个机位合起来那一片里的草坪物体。"""
    x0, x1, y0, y1 = min(p.x for p in pts) - R, max(p.x for p in pts) + R, min(p.y for p in pts) - R, max(p.y for p in pts) + R
    out = []
    for o in _visible_meshes():
        if any(_is_lawn(s.material) for s in o.material_slots):
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            if max(v.x for v in bb) > x0 and min(v.x for v in bb) < x1 and max(v.y for v in bb) > y0 and min(v.y for v in bb) < y1:
                out.append(o)
    return out


def _bvh(cam, R):
    """机位 R 米内：草坪面、和草坪上半米以内的东西建一棵树。返回 (树, 每个三角的类, 每个三角的材质名号, 材质名表, 起射高度, 大件的落脚圈, 草坪物体)。"""
    dg = bpy.context.evaluated_depsgraph_get()
    x0, x1, y0, y1 = cam.x - R, cam.x + R, cam.y - R, cam.y + R
    objs = []
    top = -1e9
    for o in _visible_meshes():
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if max(v.x for v in bb) < x0 or min(v.x for v in bb) > x1 or max(v.y for v in bb) < y0 or min(v.y for v in bb) > y1:
            continue
        lawn = any(_is_lawn(s.material) for s in o.material_slots)
        if not lawn:
            ms = [s.material for s in o.material_slots if s.material]
            if (ms and all(_soft(m) for m in ms)) or any(q.type == "NODES" for q in o.modifiers):
                continue                                        # 花、叶、用几何节点撒的：不挡草，看都不用看
        objs.append((o, bb, lawn))
    feet = []
    for o, bb, lawn in objs:
        if lawn:
            t = _tris(o, dg)
            if t is None:
                continue
            co, tri, kind, _mi, _n = t
            p = co[tri[kind == 2]]
            ok = (p[:, :, 0].max(1) > x0) & (p[:, :, 0].min(1) < x1) & (p[:, :, 1].max(1) > y0) & (p[:, :, 1].min(1) < y1)
            if ok.any():
                top = max(top, float(p[ok][:, :, 2].max()))
    if top < -1e8:
        return None
    names, V, T, F, M, base = [], [], [], [], [], 0
    for o, bb, lawn in objs:
        if min(v.z for v in bb) > top + 0.5:
            continue
        if not lawn and len(o.data.polygons) > BIG:
            feet.append(_foot(o, bb))
            continue
        t = _tris(o, dg)
        if t is None:
            continue
        co, tri, kind, mi, mn = t
        p = co[tri]
        ok = (p[:, :, 0].max(1) > x0) & (p[:, :, 0].min(1) < x1) & (p[:, :, 1].max(1) > y0) & (p[:, :, 1].min(1) < y1) & \
             (p[:, :, 2].min(1) < top + 0.5) & (kind != 1)              # 花叶不进树：草长到花脚下
        if not ok.any():
            continue
        tr = tri[ok]
        used, inv = np.unique(tr, return_inverse=True)
        V.append(co[used])
        T.append(inv.reshape(-1, 3) + base)
        base += len(used)
        F.append(kind[ok])
        ids = []
        for n in mn:
            if n not in names:
                names.append(n)
            ids.append(names.index(n))
        M.append(np.array(ids)[mi[ok]])
    V, T = np.concatenate(V), np.concatenate(T)
    return BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True), np.concatenate(F), np.concatenate(M), names, top + 0.6, feet, [o for o, _b, lawn in objs if lawn]


def _grid(cam, fwd, r0, r1, step, tree, kind, mat, top, feet):
    """一圈（r0–r1）里每格：草坪高度（没有草坪是 nan）、材质号、知不知道。"""
    n = int(math.ceil(r1 / step)) + 2
    z = np.full((2 * n + 1, 2 * n + 1), np.nan)
    m = np.zeros((2 * n + 1, 2 * n + 1), dtype=np.int64)
    known = np.zeros((2 * n + 1, 2 * n + 1), dtype=bool)
    down = Vector((0, 0, -1))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            dx, dy = i * step, j * step
            d = math.hypot(dx, dy)
            if d > r1 + step or d < r0 - 2 * step:
                continue
            if fwd is not None and d > 2.0 and (dx * fwd[0] + dy * fwd[1]) / d < 0.15:
                continue
            known[i + n, j + n] = True
            p = Vector((cam.x + dx, cam.y + dy, top))
            above = []
            for _ in range(12):
                loc, _nor, idx, _d = tree.ray_cast(p, down)
                if loc is None or kind[idx] == 2:
                    break
                above.append(loc.z)
                p = Vector((p.x, p.y, loc.z - 0.003))
            if loc is None or any(a - loc.z < 0.35 for a in above):
                continue
            z[i + n, j + n], m[i + n, j + n] = loc.z, mat[idx]
    for fx, fy, rx, ry, zl in feet:                                  # 树根、大件脚下不长草
        i0, i1 = int((fx - rx - cam.x) / step) - 1 + n, int((fx + rx - cam.x) / step) + 2 + n
        j0, j1 = int((fy - ry - cam.y) / step) - 1 + n, int((fy + ry - cam.y) / step) + 2 + n
        i0, j0, i1, j1 = max(0, i0), max(0, j0), min(2 * n + 1, i1), min(2 * n + 1, j1)
        if i0 >= i1 or j0 >= j1:
            continue
        gx = (np.arange(i0, i1) - n) * step + cam.x - fx
        gy = (np.arange(j0, j1) - n) * step + cam.y - fy
        inside = (gx[:, None] / max(rx, step / 2)) ** 2 + (gy[None, :] / max(ry, step / 2)) ** 2 <= 1.0
        sub_ = z[i0:i1, j0:j1]
        sub_[inside & (zl - np.nan_to_num(sub_, nan=1e9) < 0.4)] = np.nan
    return n, z, m, known


def _blur(a, k):
    for _ in range(k):
        p = np.pad(a, 1)
        a = sum(p[1 + i:p.shape[0] - 1 + i, 1 + j:p.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9.0
    return a


def _clumps():
    c = bpy.data.collections.get(NAME + "簇")
    if c:
        return c
    c = bpy.data.collections.new(NAME + "簇")
    mt = _blade_mat()
    for k in range(KINDS):
        rnd = np.random.default_rng(100 + k)
        n = BLADES
        a, r = rnd.uniform(0, 2 * math.pi, n), CLUMP_R * np.sqrt(rnd.uniform(0, 1, n))
        h = np.clip(rnd.normal(0.045, 0.009, n), 0.026, 0.066) * (1.0 - 0.18 * (r / CLUMP_R) ** 2)
        wd = rnd.uniform(0.0020, 0.0035, n)
        la, lean, bend = rnd.uniform(0, 2 * math.pi, n), rnd.uniform(0.05, 0.45, n), rnd.uniform(0.1, 0.9, n)
        fa = la + math.pi / 2 + rnd.uniform(-0.5, 0.5, n)
        rv, dry = rnd.uniform(0, 1, n), (rnd.uniform(0, 1, n) < 0.05).astype(float)
        seg = 3
        vs, fs, col = [], [], []
        for b in range(n):
            x0, y0 = r[b] * math.cos(a[b]), r[b] * math.sin(a[b])
            o = len(vs)
            for s in range(seg + 1):
                t = s / seg
                off = h[b] * (lean[b] * t + bend[b] * t * t * 0.6)
                w = wd[b] * (0.5 if t < 0.01 else 0.5 * (1.0 - t ** 2.2)) + 0.00015
                zz = h[b] * (t - 0.16 * bend[b] * t * t)
                cx, cy = x0 + off * math.cos(la[b]), y0 + off * math.sin(la[b])
                for sg in (-1, 1):
                    vs.append((cx + sg * w * math.cos(fa[b]), cy + sg * w * math.sin(fa[b]), zz))
                    col.append((t, rv[b], dry[b], 1.0))
            for s in range(seg):
                q = o + 2 * s
                fs.append((q, q + 1, q + 3, q + 2))
        me = bpy.data.meshes.new("%s_%d" % (NAME, k))
        me.from_pydata(vs, [], fs)
        at = me.attributes.new("blade", "FLOAT_COLOR", "POINT")
        at.data.foreach_set("color", np.array(col, dtype=np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(fs))
        me.materials.append(mt)
        me.update()
        c.objects.link(bpy.data.objects.new("%s簇_%d" % (NAME, k), me))
    return c


def _blade_mat():
    m = bpy.data.materials.new(NAME + "叶")
    nt, L = m.node_tree, m.node_tree.links
    nt.nodes.clear()
    N = nt.nodes.new

    def attr(name, typ):
        a = N("ShaderNodeAttribute")
        a.attribute_name, a.attribute_type = name, typ
        return a

    def math_(op, a, b=None, clamp=False):
        n = N("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                L.new(v, n.inputs[k])
        return n.outputs[0]

    def mix(f, a, b, blend="MIX"):
        n = N("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", blend
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif isinstance(v, tuple):
                n.inputs[i].default_value = v + (1.0,)
            else:
                L.new(v, n.inputs[i])
        return n.outputs[2]
    bl = attr("blade", "GEOMETRY")
    sp = N("ShaderNodeSeparateColor")
    L.new(bl.outputs["Color"], sp.inputs[0])
    t, rv, dry = sp.outputs[0], sp.outputs[1], sp.outputs[2]
    ground = attr("g_col", "INSTANCER").outputs["Color"]
    far = attr("g_far", "INSTANCER").outputs["Fac"]
    patch = attr("g_var", "INSTANCER").outputs["Fac"]                     # 大片深浅，几米一换
    fresh = mix(0.5, ground, (0.170, 0.280, 0.055))                       # 往嫩绿偏一半
    # 根暗尖亮、每根不一、成片深浅
    lit = math_("ADD", 0.62, math_("MULTIPLY", t, 0.95))
    lit = math_("MULTIPLY", lit, math_("ADD", 0.72, math_("MULTIPLY", rv, 0.6)))
    lit = math_("MULTIPLY", lit, math_("ADD", 0.82, math_("MULTIPLY", patch, 0.36)))
    cc = N("ShaderNodeCombineColor")
    for k in range(3):
        L.new(lit, cc.inputs[k])
    c = mix(1.0, fresh, cc.outputs[0], "MULTIPLY")
    c = mix(math_("MULTIPLY", t, 0.22), c, (0.23, 0.29, 0.085))           # 尖上淡一点
    c = mix(math_("MULTIPLY", dry, 0.75), c, (0.27, 0.225, 0.10))         # 零星枯叶
    c = mix(math_("MULTIPLY", far, 0.75), c, mix(1.0, ground, (1.2, 1.2, 1.2), "MULTIPLY"))    # 远处靠近地面贴图的颜色
    p = N("ShaderNodeBsdfPrincipled")
    L.new(c, p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.5
    p.inputs["Specular IOR Level"].default_value = 0.3
    tl = N("ShaderNodeBsdfTranslucent")
    L.new(mix(1.0, c, (1.25, 1.3, 0.8), "MULTIPLY"), tl.inputs["Color"])
    ms = N("ShaderNodeMixShader")
    ms.inputs[0].default_value = 0.42
    L.new(p.outputs[0], ms.inputs[1])
    L.new(tl.outputs[0], ms.inputs[2])
    L.new(ms.outputs[0], N("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def _nodes(coll):
    ng = bpy.data.node_groups.get(NAME)
    if ng:
        return ng
    ng = bpy.data.node_groups.new(NAME, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = coll
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True

    def named(name, typ):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = typ
        n.inputs["Name"].default_value = name
        return next(s for s in n.outputs if s.name == "Attribute" and s.enabled)
    io = N.new("GeometryNodeInstanceOnPoints")
    io.inputs["Pick Instance"].default_value = True
    L.new(gi.outputs[0], io.inputs["Points"])
    L.new(ci.outputs[0], io.inputs["Instance"])
    L.new(named("g_pick", "INT"), io.inputs["Instance Index"])
    L.new(named("g_rot", "FLOAT_VECTOR"), io.inputs["Rotation"])
    L.new(named("g_scale", "FLOAT_VECTOR"), io.inputs["Scale"])
    L.new(io.outputs[0], go.inputs[0])
    return ng


def remove():
    o = bpy.data.objects.get(NAME)
    if o:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)


def new_scene():
    """换了场景（重新打开 .blend）要清掉存着的三角和颜色图。"""
    _CACHE.clear()
    _MAPS.clear()


def _noise(x, y, cell, seed):
    """平滑噪声 0–1：格点随机数双线性插值，给成片深浅用。"""
    g = np.random.default_rng(seed).uniform(0, 1, (257, 257))
    u, v = x / cell, y / cell
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i, v - j
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    a = lambda p, q: g[p % 257, q % 257]  # noqa: E731
    return (a(i, j) * (1 - fu) + a(i + 1, j) * fu) * (1 - fv) + (a(i, j + 1) * (1 - fu) + a(i + 1, j + 1) * fu) * fv


def apply(cam_pos, target=None, R=32.0, dens=96.0, seed=5, cams=None):
    """cams：这一次所有机位；离得近的话颜色图只拍一张大的，大家共用。"""
    t0 = time.time()
    remove()
    cam = Vector(cam_pos)
    fwd = None
    if target is not None:
        f = Vector(target) - cam
        f.z = 0
        if f.length > 0.3:                        # 几乎垂直往下看的，也铺一圈
            f.normalize()
            fwd = (f.x, f.y)
    b = _bvh(cam, R)
    if b is None:
        log("机位 %s 周围 %.0f 米没有草坪" % ([round(v, 1) for v in cam], R))
        return {"草_m2": 0}
    tree, kind, mat, names, top, feet, lawns = b
    rng = np.random.default_rng(seed)
    pts = [Vector(c) for c in (cams or [])] + [cam]
    hx = [min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts)]
    half = max(hx[1] - hx[0], hx[3] - hx[2]) / 2 + R
    gm = colour_map((hx[0] + hx[1]) / 2, (hx[2] + hx[3]) / 2, half, top, _lawns_all(pts, R)) if half <= 85 else colour_map(cam.x, cam.y, R, top, lawns)
    cols = {i: ground_colour(bpy.data.materials[n]) for i, n in enumerate(names) if n and _is_lawn(bpy.data.materials.get(n))}
    P, S, C, FAR = [], [], [], []
    area = 0.0
    t1 = time.time()
    for r0, r1, step in ((0.0, 9.0, 0.12), (9.0, R, 0.34)):
        n, z, m, known = _grid(cam, fwd, r0, r1, step, tree, kind, mat, top, feet)
        lawn = np.isfinite(z)
        k = _blur(known.astype(float), 2)
        near = _blur(lawn.astype(float), 2) / np.maximum(k, 1e-6)      # 周围有几成是草坪：里头 1，边上约一半
        edge = np.clip((near - 0.42) / 0.5, 0.0, 1.0)
        ii, jj = np.nonzero(lawn)
        dx, dy = (ii - n) * step, (jj - n) * step
        dist = np.hypot(dx, dy)
        ok = (dist >= r0) & (dist < r1)
        ii, jj, dx, dy, dist = ii[ok], jj[ok], dx[ok], dy[ok], dist[ok]
        if not len(ii):
            continue
        area += len(ii) * step * step
        d3 = np.sqrt(dist ** 2 + max(cam.z - top + 0.6, 0.0) ** 2)      # 镜头高就按斜距算远近
        lod = np.minimum(1.0, (7.0 / np.maximum(d3, 1e-3)) ** 1.15)
        fade = np.clip((R - dist) / (0.45 * R), 0.0, 1.0)
        fade = fade * fade * (3 - 2 * fade)
        px = gm["n"] / (2 * gm["half"])
        gi = np.clip(((cam.x + dx - gm["cx"] + gm["half"]) * px).astype(int), 0, gm["n"] - 1)
        gj = np.clip(((cam.y + dy - gm["cy"] + gm["half"]) * px).astype(int), 0, gm["n"] - 1)
        gc = gm["a"][gj, gi]
        bad = gc.sum(1) < 0.01                                          # 被长凳之类盖住、拍不到地面的，用材质平均色
        base = np.zeros((len(names), 3))
        for q, v in cols.items():
            base[q] = v
        gc = np.where(bad[:, None], base[m[ii, jj]], gc)
        green = np.clip((gc[:, 1] / np.maximum(gc[:, 0], 1e-3) - 0.92) / 0.22, 0.1, 1.0)      # 不绿的地（泥、黄土）少长
        cnt = rng.poisson(dens * step * step * lod * fade * green * (0.12 + 0.88 * edge[ii, jj]))
        ix = np.repeat(np.arange(len(ii)), cnt)
        if not len(ix):
            continue
        jx, jy = rng.uniform(-0.5, 0.5, len(ix)) * step, rng.uniform(-0.5, 0.5, len(ix)) * step
        zz = z[ii, jj]
        gx = np.nan_to_num((z[np.minimum(ii + 1, 2 * n), jj] - z[np.maximum(ii - 1, 0), jj]) / (2 * step))
        gy = np.nan_to_num((z[ii, np.minimum(jj + 1, 2 * n)] - z[ii, np.maximum(jj - 1, 0)]) / (2 * step))
        gx, gy = np.clip(gx, -0.8, 0.8), np.clip(gy, -0.8, 0.8)
        x, y = cam.x + dx[ix] + jx, cam.y + dy[ix] + jy
        P.append(np.column_stack([x, y, zz[ix] + gx[ix] * jx + gy[ix] * jy - 0.002]))
        e, f = edge[ii, jj][ix], fade[ix]
        big = np.minimum(1.7, 1.0 / np.sqrt(np.maximum(lod[ix], 0.05)))   # 远处簇少一点、摊大一点，盖得住
        hgt = (0.72 + 0.28 * e) * (0.35 + 0.65 * f) * rng.uniform(0.8, 1.2, len(ix)) * (0.85 + 0.3 * _noise(x, y, 1.7, 3))
        wid = big * (0.7 + 0.3 * e) * rng.uniform(0.85, 1.15, len(ix))
        S.append(np.column_stack([wid, wid, hgt]))
        C.append(gc[ix])
        FAR.append(np.clip((d3[ix] - 8.0) / 22.0, 0, 1))
    if not P:
        return {"草_m2": 0}
    P, S, C, FAR = np.concatenate(P), np.concatenate(S), np.concatenate(C), np.concatenate(FAR)
    N = len(P)
    me = bpy.data.meshes.new(NAME)
    me.vertices.add(N)
    me.vertices.foreach_set("co", P.astype(np.float32).ravel())

    def put(name, typ, prop, arr):
        me.attributes.new(name, typ, "POINT").data.foreach_set(prop, arr)
    rot = np.column_stack([rng.uniform(-0.12, 0.12, N), rng.uniform(-0.12, 0.12, N), rng.uniform(0, 2 * math.pi, N)])
    put("g_rot", "FLOAT_VECTOR", "vector", rot.astype(np.float32).ravel())
    put("g_scale", "FLOAT_VECTOR", "vector", S.astype(np.float32).ravel())
    put("g_pick", "INT", "value", rng.integers(0, KINDS, N).astype(np.int32))
    put("g_col", "FLOAT_COLOR", "color", np.column_stack([C, np.ones(N)]).astype(np.float32).ravel())
    put("g_far", "FLOAT", "value", FAR.astype(np.float32))
    put("g_var", "FLOAT", "value", (0.6 * _noise(P[:, 0], P[:, 1], 3.1, 1) + 0.4 * _noise(P[:, 0], P[:, 1], 0.7, 2)).astype(np.float32))
    me.update()
    o = bpy.data.objects.new(NAME, me)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("撒草", "NODES").node_group = _nodes(_clumps())
    res = {"草_m2": round(area), "簇": N, "根": N * BLADES, "找地秒": round(t1 - t0, 1), "共秒": round(time.time() - t0, 1),
           "底色": {names[i]: [round(v, 3) for v in c] for i, c in cols.items()}}
    log(str(res))
    return res

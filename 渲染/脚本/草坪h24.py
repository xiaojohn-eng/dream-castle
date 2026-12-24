# -*- coding: utf-8 -*-
"""草坪h24.py —— 第 3 版的出图试做（只改出图场景副本，不动 blender/out）：
  1. 草坪材质（Grass001 扫描贴图）加细微位移（同一套 UV 的 disp 图，凹凸法，约 3 cm）；
  2. 颜色降饱和、带一点枯黄：底色按大尺度噪声混入枯草色；
  3. 离镜头 15 m 内（且在镜头前方）的草坪上撒密集细草：几何节点在一块贴地小网格上撒点，实例化一簇细草叶；
  4. 稀疏立体草簇：名字或材质命中 clump_words 的小物体全场不渲染。
    import 草坪h24; 草坪h24.apply(cam_pos, cam_target)
返回各项个数。"""
import math
import random
import time

import bpy
from mathutils import Vector

LAWN_WORDS = ("草坪", "草地")


def log(msg):
    print("[草坪h24 %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def _principled(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def _find_image_node(node, depth=0):
    """顺着连线往上找第一张贴图节点。"""
    if node is None or depth > 6:
        return None
    if node.type == "TEX_IMAGE":
        return node
    for i in node.inputs:
        if i.is_linked:
            r = _find_image_node(i.links[0].from_node, depth + 1)
            if r:
                return r
    return None


def lawn_material(m, disp_scale=0.03, dry=(0.36, 0.31, 0.15), dry_max=0.35):
    """草坪材质：枯黄混色 + 细微位移。返回 True 表示改了。"""
    if m.node_tree is None or m.get("h24"):
        return False
    nt, L = m.node_tree, m.node_tree.links
    b = _principled(m)
    if b is None:
        return False
    bc = b.inputs["Base Color"]
    img = _find_image_node(bc.links[0].from_node) if bc.is_linked else None
    # 枯黄：世界坐标大尺度噪声（约 6-10 m 一片）做遮罩
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 0.12
    ns.inputs["Detail"].default_value = 4.0
    L.new(tc.outputs["Object"], ns.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.45
    mr.inputs["From Max"].default_value = 0.70
    mr.inputs["To Min"].default_value = 0.06
    mr.inputs["To Max"].default_value = dry_max
    L.new(ns.outputs["Fac"], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    L.new(mr.outputs["Result"], mix.inputs[0])
    if bc.is_linked:
        L.new(bc.links[0].from_socket, mix.inputs[6])
    else:
        mix.inputs[6].default_value = bc.default_value
    mix.inputs[7].default_value = (dry[0], dry[1], dry[2], 1.0)
    hsv = nt.nodes.new("ShaderNodeHueSaturation")       # 再整体降一点饱和
    hsv.inputs["Saturation"].default_value = 0.85
    L.new(mix.outputs[2], hsv.inputs["Color"])
    L.new(hsv.outputs["Color"], bc)
    # 细微位移：用和底色同一套坐标的 disp 图
    did = False
    if img is not None and img.image is not None:
        path = img.image.filepath.replace("_color.", "_disp.")
        try:
            dimg = bpy.data.images.load(bpy.path.abspath(path), check_existing=True)
            dimg.colorspace_settings.name = "Non-Color"
            dn = nt.nodes.new("ShaderNodeTexImage")
            dn.image = dimg
            if img.inputs["Vector"].is_linked:
                L.new(img.inputs["Vector"].links[0].from_socket, dn.inputs["Vector"])
            dp = nt.nodes.new("ShaderNodeDisplacement")
            dp.inputs["Scale"].default_value = disp_scale
            dp.inputs["Midlevel"].default_value = 0.5
            L.new(dn.outputs["Color"], dp.inputs["Height"])
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            L.new(dp.outputs["Displacement"], out.inputs["Displacement"])
            for owner in (m, getattr(m, "cycles", None)):
                if owner is not None and hasattr(owner, "displacement_method"):
                    owner.displacement_method = "BUMP"
            did = True
        except Exception as e:  # noqa: BLE001
            log("警告：%s 没加上位移：%s" % (m.name, e))
    m["h24"] = 1
    log("草坪材质 %s：枯黄混色、降饱和，位移 %s" % (m.name, did))
    return True


def blade_material():
    m = bpy.data.materials.get("渲染_细草叶")
    if m:
        return m
    m = bpy.data.materials.new("渲染_细草叶")
    if hasattr(m, "use_nodes") and not m.use_nodes:
        m.use_nodes = True
    nt, L = m.node_tree, m.node_tree.links
    b = _principled(m) or nt.nodes.new("ShaderNodeBsdfPrincipled")
    if not any(n.type == "OUTPUT_MATERIAL" for n in nt.nodes):
        nt.nodes.new("ShaderNodeOutputMaterial")
    oi = nt.nodes.new("ShaderNodeObjectInfo")             # 每个实例一个随机数：青绿到枯黄
    cr = nt.nodes.new("ShaderNodeValToRGB")
    el = cr.color_ramp.elements
    # 第二版：压暗、少黄（第一版草叶比平地亮、偏稻草色，接缝很显）
    el[0].position, el[0].color = 0.0, (0.030, 0.052, 0.014, 1)
    el[1].position, el[1].color = 0.85, (0.050, 0.072, 0.018, 1)
    e3 = el.new(1.0)
    e3.color = (0.13, 0.115, 0.05, 1)
    L.new(oi.outputs["Random"], cr.inputs["Fac"])
    L.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    for nm, v in (("Subsurface Weight", 0.0), ("Transmission Weight", 0.0)):
        if nm in b.inputs:
            b.inputs[nm].default_value = v
    # 叶片透光：和半透明混 0.3
    tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    L.new(cr.outputs["Color"], tl.inputs["Color"])
    ms = nt.nodes.new("ShaderNodeMixShader")
    ms.inputs[0].default_value = 0.3
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    L.new(b.outputs["BSDF"], ms.inputs[1])
    L.new(tl.outputs["BSDF"], ms.inputs[2])
    L.new(ms.outputs["Shader"], out.inputs["Surface"])
    return m


def blade_clump(n=9, seed=3):
    """一簇细草：n 片叶，每片 3 段、根宽 4 mm、高 5-11 cm、略弯。"""
    rnd = random.Random(seed)
    verts, faces = [], []
    for i in range(n):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.0, 0.035)
        x0, y0 = r * math.cos(a), r * math.sin(a)
        h = rnd.uniform(0.03, 0.07)                  # 第二版：修剪过的草坪，3-7 cm（第一版 5-11 cm 偏高）
        w = rnd.uniform(0.003, 0.005)
        lean = rnd.uniform(0.10, 0.35)
        la = rnd.uniform(0, 2 * math.pi)
        fa = rnd.uniform(0, math.pi)                 # 叶面朝向
        px, py = -math.sin(fa), math.cos(fa)
        base = len(verts)
        segs = 3
        for s in range(segs + 1):
            t = s / segs
            ww = w * (1 - t) * 0.5 + 0.0003
            off = lean * h * t * t
            cx = x0 + off * math.cos(la)
            cy = y0 + off * math.sin(la)
            z = h * t - 0.006 * t * t
            verts.append((cx - px * ww, cy - py * ww, z))
            verts.append((cx + px * ww, cy + py * ww, z))
        for s in range(segs):
            q = base + 2 * s
            faces.append((q, q + 1, q + 3, q + 2))
    me = bpy.data.meshes.new("渲染_细草簇")
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(blade_material())
    o = bpy.data.objects.new("渲染_细草簇", me)
    bpy.context.scene.collection.objects.link(o)
    o.hide_render = True                             # 原件不渲，只渲实例
    o.hide_viewport = False
    o.location = (0, 0, -500)
    return o


def lawn_patch(cam_pos, cam_target, radius=15.0, step=0.5, lift=0.002, only=None):
    """only 给一组物体名，就只认这些物体的草坪；草坪上 0.4 m 内压着东西（路、花坛、石头）的格子不铺。
    镜头 radius 内、前方的草坪：从上往下打射线，命中草坪材质面的格点连成一块贴地网格。"""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    cam = Vector(cam_pos)
    fwd = Vector(cam_target) - cam
    fwd.z = 0
    fwd.normalize()
    nx = int(2 * radius / step) + 1
    # 改：scene.ray_cast 每打一次都重建加速结构，3.7 万物体时太慢（试跑卡住）。
    # 这里一次建好：区域内看得见的网格三角形放进一棵 BVH 树，每个三角形记是不是草坪材质。
    import numpy as np
    from mathutils.bvhtree import BVHTree
    x0, x1, y0, y1 = cam.x - radius, cam.x + radius, cam.y - radius, cam.y + radius
    all_v, all_t, flag = [], [], []
    nv = 0
    n_obj = 0
    # 第三版：不渲染的集合（如 SITE_A_网页 的远景树）里的物体不算，先把集合的不渲染往下传
    hidden = set()

    def walk(c, off):
        off = off or c.hide_render
        if off:
            hidden.add(c.name)
        for ch in c.children:
            walk(ch, off)
    for ch in sc.collection.children:
        walk(ch, False)
    # 原来每个物体问一次 o.users_collection，每问一次都翻遍全场集合，3 万物体一张图白等 20–45 秒。
    # 改成先把「至少在一个看得见的集合里」的物体名一次收齐，判法一样。
    seen = {o.name for o in sc.collection.objects}
    for c in sc.collection.children_recursive:
        if c.name not in hidden:
            seen.update(o.name for o in c.objects)
    objs = [o for o in sc.objects if o.type == "MESH" and not o.hide_render and o.name in seen]
    if only is not None and not any(o.name in only and any(s.material and any(w in s.material.name for w in LAWN_WORDS)
                                                            for s in o.material_slots) for o in objs):
        log("这块没有草坪材质的面，细草不铺")
        return None, 0.0
    for o in objs:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if max(v.x for v in bb) < x0 or min(v.x for v in bb) > x1 or max(v.y for v in bb) < y0 or min(v.y for v in bb) > y1:
            continue
        ev = o.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except RuntimeError:
            continue
        me.calc_loop_triangles()
        nvo, nto = len(me.vertices), len(me.loop_triangles)
        if nto == 0:
            ev.to_mesh_clear()
            continue
        co = np.empty(nvo * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(o.matrix_world, dtype=np.float64)
        co = co @ mw[:3, :3].T + mw[:3, 3]
        tri = np.empty(nto * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("vertices", tri)
        tri = tri.reshape(-1, 3)
        mi = np.empty(nto, dtype=np.int64)
        me.loop_triangles.foreach_get("material_index", mi)
        lawn_slots = [i for i, s in enumerate(o.material_slots)
                      if s.material and any(w in s.material.name for w in LAWN_WORDS) and (only is None or o.name in only)]
        txy = co[tri][:, :, :2]
        keep = ~((txy[:, :, 0].max(1) < x0) | (txy[:, :, 0].min(1) > x1) |
                 (txy[:, :, 1].max(1) < y0) | (txy[:, :, 1].min(1) > y1))
        ev.to_mesh_clear()
        if not keep.any():
            continue
        tri, mi = tri[keep], mi[keep]
        used = np.unique(tri)
        remap = np.full(nvo, -1, dtype=np.int64)
        remap[used] = np.arange(len(used)) + nv
        all_v.append(co[used])
        all_t.append(remap[tri])
        flag.append(np.isin(mi, lawn_slots))
        nv += len(used)
        n_obj += 1
    if not all_t:
        log("警告：区域内没有网格，近处细草跳过")
        return None, 0.0
    V = np.concatenate(all_v)
    T = np.concatenate(all_t)
    F = np.concatenate(flag)
    bvh = BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)
    log("近处 BVH：%d 个物体、%d 个三角形（草坪 %d）" % (n_obj, len(T), int(F.sum())))
    ground_z = cam.z - 1.7
    grid = {}
    verts = []
    hits = 0
    for i in range(nx):
        for j in range(nx):
            x = cam.x - radius + i * step
            y = cam.y - radius + j * step
            d = Vector((x - cam.x, y - cam.y, 0))
            if d.length > radius or (d.length > 1.0 and d.normalized().dot(fwd) < -0.2):
                continue
            # 第三版：撞到离地 0.4 m 以上的东西（树冠、花、绿篱顶）就穿过去接着往下找；地面高按镜头高减 1.7 m 估
            org = Vector((x, y, cam.z + 60.0))
            loc = idx = None
            above = []
            for _ in range(24 if only is None else 40):
                loc, nor, idx, dist = bvh.ray_cast(org, Vector((0, 0, -1)))
                if loc is None or idx is None or F[idx] or (only is None and loc.z <= ground_z + 0.4):
                    break
                above.append(loc.z)
                org = Vector((x, y, loc.z - 0.002))
            if loc is None or idx is None or not F[idx]:
                continue
            if only is not None and any(0.0 < z - loc.z < 0.4 for z in above):
                continue
            grid[(i, j)] = len(verts)
            verts.append((x, y, loc.z + lift))
            hits += 1
    faces = []
    for (i, j), a in grid.items():
        b, c, d = grid.get((i + 1, j)), grid.get((i + 1, j + 1)), grid.get((i, j + 1))
        if b is not None and c is not None and d is not None:
            faces.append((a, b, c, d))
    me = bpy.data.meshes.new("渲染_近处草地块")
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new("渲染_近处细草", me)
    sc.collection.objects.link(o)
    area = sum(p.area for p in me.polygons)
    log("近处草地块：命中草坪格点 %d，面 %d，面积 %.0f m²" % (hits, len(faces), area))
    return o, area


def _sock(socks, name, typ=None):
    for s in socks:
        if s.name == name and (typ is None or s.type == typ) and s.enabled:
            return s
    for s in socks:
        if s.name == name:
            return s
    raise KeyError(name)


def scatter(patch, clump, density=260.0, seed=11):
    """几何节点：贴地网格上随机撒点，每点一簇细草（随机朝向、略倾、大小 0.7-1.35）；只输出实例，不渲网格本身。"""
    ng = bpy.data.node_groups.new("渲染_撒细草", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    _sock(dist.inputs, "Density").default_value = density
    _sock(dist.inputs, "Seed").default_value = seed
    oi = N.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = clump
    oi.transform_space = "ORIGINAL"
    inst = N.new("GeometryNodeInstanceOnPoints")
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    _sock(rr.inputs, "Min", "VECTOR").default_value = (-0.18, -0.18, 0.0)
    _sock(rr.inputs, "Max", "VECTOR").default_value = (0.18, 0.18, 6.2832)
    _sock(rr.inputs, "Seed", "INT").default_value = seed + 1
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    _sock(rs.inputs, "Min", "VALUE").default_value = 0.7
    _sock(rs.inputs, "Max", "VALUE").default_value = 1.35
    _sock(rs.inputs, "Seed", "INT").default_value = seed + 2
    L.new(gi.outputs[0], _sock(dist.inputs, "Mesh"))
    L.new(_sock(dist.outputs, "Points"), _sock(inst.inputs, "Points"))
    L.new(_sock(oi.outputs, "Geometry"), _sock(inst.inputs, "Instance"))
    L.new(_sock(rr.outputs, "Value", "VECTOR"), _sock(inst.inputs, "Rotation"))
    L.new(_sock(rs.outputs, "Value", "VALUE"), _sock(inst.inputs, "Scale"))
    L.new(_sock(inst.outputs, "Instances"), go.inputs[0])
    md = patch.modifiers.new("撒细草", "NODES")
    md.node_group = ng
    return md


def hide_clumps(words):
    """稀疏立体草簇不渲染：物体名或材质名命中 words、且最大尺寸 < 1.5 m 的网格。"""
    n = 0
    if not words:
        return 0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render or max(o.dimensions) >= 1.5:
            continue
        names = [o.name, o.data.name] + [s.material.name for s in o.material_slots if s.material]
        if any(w in nm for w in words for nm in names):
            o.hide_render = True
            n += 1
    log("稀疏立体草簇不渲染 %d 个（命中 %s）" % (n, list(words)))
    return n


def apply(cam_pos, cam_target, radius=15.0, density=260.0, clump_words=(), disp_scale=0.03, step=0.5):
    t0 = time.time()
    n_mat = sum(lawn_material(m, disp_scale=disp_scale) for m in list(bpy.data.materials)
                if any(w in m.name for w in LAWN_WORDS) and m.users)
    n_clump = hide_clumps(clump_words)
    patch, area = lawn_patch(cam_pos, cam_target, radius=radius, step=step)
    if patch is not None:
        clump = blade_clump()
        scatter(patch, clump, density=density)
    res = {"lawn_mats": n_mat, "clumps_hidden": n_clump, "patch_m2": round(area, 1),
           "est_clumps": int(area * density), "est_blades": int(area * density * 9),
           "seconds": round(time.time() - t0, 1)}
    log("草坪：%s" % res)
    return res

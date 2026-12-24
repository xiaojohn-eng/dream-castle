# -*- coding: utf-8 -*-
"""连出.py —— 一个 Blender 进程载一次块，连出同块的 4–5 张。

    CASTLE_ROOT=<项目根> blender -b --factory-startup -t 8 --python 连出.py -- --batch <批.json>
    CASTLE_ROOT=<项目根> blender -b --factory-startup -t 16 --python 连出.py -- --build-grass <批.json>   # 铺共用细草（CPU）

批.json：
  id, blocks: [块], expect_sha: {块: sha8}, hide: [集合名前缀], material_table: {材质替换表内容},
  grass_npz: 共用细草 npz 路径, out_dir: 出图目录, result_json: 结果写哪,
  shots: [{id, type: render|pano, pos, target, heading_deg, lens, fstop, shift_y, res, preset, max_samples, threshold,
           time_limit, exposure, wb, hdri, hdri_strength, hdri_rotation, sky_split, haze, hide_near, lawn: {radius, ring},
           far_trees, tex_limit}]
出图前三道闸（任一不过就写结果、退非 0）：
  1. 指纹闸：各块 .blend 的 sha256 前 8 位 = expect_sha，不然退 3；
  2. 缺图闸：载块、换根、换材质之后，有用户的贴图文件找不到的 > 0，退 4；
  3. 每张出图失败不拖累下一张，最后有失败就退 1。
"""
import hashlib
import json
import os
import sys
import time
import traceback

sys.stdout.reconfigure(line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import render_preset  # noqa: E402,F401  本目录的版本，必须先于 ggr
import ggr  # noqa: E402

MAC_ROOT = os.environ.get("CASTLE_OLD_ROOT", "//没有")   # 模型是在别的位置做的：把那边的根写进这个变量，贴图路径会换成这边的


def log(msg):
    print("[连出 %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def sha8(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:8]


def remap_and_missing():
    """库、贴图里写死的旧根换成现在的根；返回 (换了几个, 缺的贴图名)。只数有用户的贴图。"""
    new_root = ggr.ROOT
    n, miss = 0, []
    for lib in bpy.data.libraries:
        if lib.filepath.startswith(MAC_ROOT):
            lib.filepath = new_root + lib.filepath[len(MAC_ROOT):]
            n += 1
    for im in bpy.data.images:
        if im.source not in ("FILE", "TILED") or im.packed_file or not im.filepath:
            continue
        if im.filepath.startswith(MAC_ROOT):
            im.filepath = new_root + im.filepath[len(MAC_ROOT):]
            n += 1
        if im.users > 0 and not os.path.exists(bpy.path.abspath(im.filepath)):
            miss.append("%s <- %s" % (im.name, im.filepath))
    return n, miss


def obj_block_map(loaded):
    m = {}
    for code, info in loaded.items():
        for cn in info.get("collections") or []:
            c = bpy.data.collections.get(cn)
            if c is None:
                continue
            for o in c.all_objects:
                m.setdefault(o.name, code)
    return m


def _mat_textures(m):
    out = []
    if m and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                out.append(os.path.basename(n.image.filepath or n.image.name))
    return out


def _mat_match(m, match):
    if m is None:
        return False
    if any(w in m.name for w in match.get("material_name_contains", [])):
        return True
    tx = _mat_textures(m)
    return any(w in t for w in match.get("texture_contains", []) for t in tx)


def _indoor_tile(spec):
    import mat
    base = mat.get(spec.get("库材质", "大理石拼花_灰白"))
    nm = spec.get("名", "渲染_室内哑光石砖")
    m = bpy.data.materials.get(nm)
    if m:
        return m
    m = base.copy()
    m.name = nm
    rmin = spec.get("粗糙度下限")
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is not None and rmin:
        r = b.inputs["Roughness"]
        if r.is_linked:
            mx = m.node_tree.nodes.new("ShaderNodeMath")
            mx.operation = "MAXIMUM"
            mx.inputs[1].default_value = rmin
            m.node_tree.links.new(r.links[0].from_socket, mx.inputs[0])
            m.node_tree.links.new(mx.outputs[0], r)
        else:
            r.default_value = max(r.default_value, rmin)
    return m


def apply_material_table(table, loaded):
    """照 渲染/材质替换表.json 换：只换范围内物体的槽；草坪改共享材质本身；草簇不渲染。返回每条规则改了几处。"""
    import 草坪h24
    res = {}
    if not table:
        return res
    ob = obj_block_map(loaded)
    for rule in table.get("rules", []):
        rid = rule.get("id", "?")
        match = rule.get("match", {})
        scope = rule.get("scope", {})
        n = 0
        if rule.get("action") == "透影":                         # 暗房：玻璃、灯罩对阴影射线透明（不加灯）
            for m in list(bpy.data.materials):
                if not (m.users and m.node_tree) or m.get("shadow_pass"):
                    continue
                hit = (match.get("透射材质") and ggr.rp._is_glassy(m)) or any(
                    w in m.name for w in match.get("material_name_contains", []))
                if not hit:
                    continue
                nt = m.node_tree
                out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None) or \
                    next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)
                if out is None or not out.inputs["Surface"].is_linked:
                    continue
                surf = out.inputs["Surface"].links[0].from_socket
                lp = nt.nodes.new("ShaderNodeLightPath")
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                mix = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs[0])
                nt.links.new(surf, mix.inputs[1])
                nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
                nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
                m["shadow_pass"] = 1
                n += 1
        elif rule.get("action") == "盒投影":                     # 岩石：贴图改三向投影，坐标改物体坐标
            blend = (rule.get("new") or {}).get("混合", 0.25)
            for m in list(bpy.data.materials):
                if not (m.users and m.node_tree and _mat_match(m, match)) or m.get("box_proj"):
                    continue
                nt = m.node_tree
                tc = nt.nodes.new("ShaderNodeTexCoord")
                for nd in nt.nodes:
                    if nd.type != "TEX_IMAGE":
                        continue
                    nd.projection = "BOX"
                    nd.projection_blend = blend
                    v = nd.inputs["Vector"]
                    src = v.links[0].from_node if v.is_linked else None
                    if src is not None and src.type == "MAPPING":   # 保留原缩放，只把它的输入从 UV 换成物体坐标
                        nt.links.new(tc.outputs["Object"], src.inputs["Vector"])
                    else:
                        nt.links.new(tc.outputs["Object"], v)
                m["box_proj"] = 1
                n += 1
        elif rule.get("action"):                                 # 草簇：不渲染
            words = match.get("object_name_contains", [])
            mwords = match.get("mesh_name_contains", [])
            lim = match.get("最大尺寸_m", 1.5)
            excl = match.get("排除名含", [])
            for o in bpy.context.scene.objects:
                if o.type != "MESH" or o.hide_render or max(o.dimensions) >= lim:
                    continue
                if any(w in o.name for w in excl):
                    continue
                if any(w in o.name for w in words) or any(w in o.data.name for w in mwords):
                    o.hide_render = True
                    n += 1
        elif scope.get("all"):                                   # 草坪：改共享材质
            for m in list(bpy.data.materials):
                if m.users and _mat_match(m, match):
                    n += bool(草坪h24.lawn_material(m))
        else:                                                    # 室内石砖：只换范围内物体的槽
            hit = {m.name for m in bpy.data.materials if m.users and _mat_match(m, match)}
            if hit:
                new = _indoor_tile(rule.get("new", {}))
                blocks = set(scope.get("blocks", []))
                rooms = tuple(scope.get("or_room_prefix", []))
                labels = scope.get("or_label_contains", [])
                for o in bpy.context.scene.objects:
                    if o.type != "MESH" or not o.material_slots:
                        continue
                    inside = (ob.get(o.name) in blocks or (rooms and str(o.get("room", "")).startswith(rooms))
                              or any(w in str(o.get("label_zh", "")) for w in labels))
                    if not inside:
                        continue
                    for s in o.material_slots:
                        if s.material and s.material.name in hit:
                            s.link = "OBJECT"
                            s.material = new
                            n += 1
        res[rid] = n
    log("材质替换：%s" % res)
    return res


def load_scene(b):
    """载块。批单写了 base_scene（底场景.py 存的 .blend）就直接打开它，再追加底场景里没有的块。返回 (loaded, 各块 sha)。"""
    hide = tuple(b.get("hide", ()))
    if not b.get("base_scene"):
        ggr.new_scene()
        loaded = ggr.load_blocks(b["blocks"], hide=hide)
        return loaded, {c: sha8(ggr.block_path(c)) for c in b["blocks"] if os.path.exists(ggr.block_path(c))}
    meta = json.load(open(os.path.splitext(b["base_scene"])[0] + ".json", encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=b["base_scene"], load_ui=False)
    ggr._scene_defaults(bpy.context.scene)
    loaded = {k: dict(v) for k, v in meta["loaded"].items()}
    ggr.LOADED.clear()
    ggr.LOADED.update(loaded)
    got = {c: meta["sha"][c] for c in meta["blocks"]}
    extra = [c for c in b["blocks"] if c not in meta["blocks"]]
    if extra:
        loaded.update(ggr.load_blocks(extra, hide=hide, base=None))
        got.update({c: sha8(ggr.block_path(c)) for c in extra if os.path.exists(ggr.block_path(c))})
    if hide:
        for c in bpy.context.scene.collection.children_recursive:
            if any(c.name.startswith(h) for h in hide):
                c.hide_render = True
    log("打开底场景 %s（%s），另追加 %s" % (b["base_scene"], meta["built"], extra))
    return loaded, got


def look_at_material(s):
    """镜头写了 look_at_material：找用这个材质、体积最大的物体，机位放在它斜前方 dist 米、高 h 米，对着它中心。"""
    # 加：look_at_name 按物体名找（如 ZOO_梅花鹿）；offset=[dx,dy,dz] 给了就机位 = 目标中心 + offset
    want = s.get("look_at_material")
    wname = s.get("look_at_name")
    best, bv = None, 0.0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        if want and not any(sl.material and want in sl.material.name for sl in o.material_slots):
            continue
        if wname and wname not in o.name:
            continue
        d = o.dimensions
        v = d.x * d.y * d.z
        if v > bv:
            best, bv = o, v
    if best is None:
        raise RuntimeError("场景里没有「%s」的物体" % (want or wname))
    bb = [best.matrix_world @ Vector(c) for c in best.bound_box]
    c = sum(bb, Vector()) / 8.0
    s["target"] = [c.x, c.y, c.z]
    if s.get("offset"):
        dx, dy, dz = s["offset"]
        s["pos"] = [c.x + dx, c.y + dy, c.z + dz]
    else:
        dist = s.get("dist", 3.0)
        s["pos"] = [c.x + dist * 0.7, c.y - dist * 0.7, c.z + s.get("h", 0.6)]
    return best.name


def window_glow(spec):
    """夜景窗里开暖灯：名字含 spec['match'] 的玻璃材质加一层暖色自发光（只在本场景副本里改）。返回改了几种。"""
    n = 0
    for m in list(bpy.data.materials):
        if not (m.users and m.node_tree) or spec.get("match", "玻璃_清") not in m.name or m.get("night_glow"):
            continue
        nt = m.node_tree
        out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None) or \
            next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)
        if out is None or not out.inputs["Surface"].is_linked:
            continue
        surf = out.inputs["Surface"].links[0].from_socket
        em = nt.nodes.new("ShaderNodeEmission")
        col = spec.get("color", [1.0, 0.72, 0.45])
        em.inputs["Color"].default_value = (col[0], col[1], col[2], 1.0)
        em.inputs["Strength"].default_value = spec.get("strength", 3.0)
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(surf, add.inputs[0])
        nt.links.new(em.outputs["Emission"], add.inputs[1])
        nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
        m["night_glow"] = 1
        n += 1
    return n


def release_lights(min_blocked=45):
    """灯被灯具本体（金属、灯罩）四面包住、光出不来时，把包住它的那几个物体换成「阴影射线透明」的材质副本。
    只改包住灯的物体（OBJECT 槽），同材质的别的物体照常投影；不加灯、不加补光。返回 (放出的灯数, 改的物体数)。"""
    import math as _m
    from mathutils.bvhtree import BVHTree
    dirs = []
    for i in range(50):
        z = 1 - 2 * (i + 0.5) / 50
        r = _m.sqrt(1 - z * z)
        a = i * _m.pi * (3 - _m.sqrt(5))
        dirs.append(Vector((r * _m.cos(a), r * _m.sin(a), z)))
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render]
    boxes = {}
    for o in meshes:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        boxes[o.name] = (min(v.x for v in bb), max(v.x for v in bb), min(v.y for v in bb), max(v.y for v in bb),
                         min(v.z for v in bb), max(v.z for v in bb))
    fix, n_l = set(), 0
    for L in bpy.context.scene.objects:
        if L.type != "LIGHT" or L.hide_render or L.data.type not in ("POINT", "SPOT"):
            continue
        p = L.matrix_world.translation
        near = [o for o in meshes if boxes[o.name][0] - 0.6 <= p.x <= boxes[o.name][1] + 0.6 and boxes[o.name][2] - 0.6 <= p.y <= boxes[o.name][3] + 0.6
                and boxes[o.name][4] - 0.6 <= p.z <= boxes[o.name][5] + 0.6]
        if not near:
            continue
        V, T, own = [], [], []
        for o in near:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            base = len(V)
            mw = o.matrix_world
            V.extend([tuple(mw @ v.co) for v in me.vertices])
            for tr in me.loop_triangles:
                T.append(tuple(base + i for i in tr.vertices))
                own.append(o.name)
            ev.to_mesh_clear()
        if not T:
            continue
        bvh = BVHTree.FromPolygons(V, T, all_triangles=True)
        who = {}
        for d in dirs:
            hit = bvh.ray_cast(p + d * 0.01, d, 0.5)
            if hit[0] is not None:
                who[own[hit[2]]] = who.get(own[hit[2]], 0) + 1
        if sum(who.values()) >= min_blocked:
            n_l += 1
            fix |= set(who)
    cache = {}
    for name in fix:
        o = bpy.data.objects[name]
        for s in o.material_slots:
            m = s.material
            if m is None or m.node_tree is None:
                continue
            if m.name not in cache:
                c = m.copy()
                c.name = m.name + "_放光"
                nt = c.node_tree
                out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None) or \
                    next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)
                if out is not None and out.inputs["Surface"].is_linked and not c.get("shadow_pass"):
                    surf = out.inputs["Surface"].links[0].from_socket
                    lp = nt.nodes.new("ShaderNodeLightPath")
                    tb = nt.nodes.new("ShaderNodeBsdfTransparent")
                    mx = nt.nodes.new("ShaderNodeMixShader")
                    nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0])
                    nt.links.new(surf, mx.inputs[1])
                    nt.links.new(tb.outputs["BSDF"], mx.inputs[2])
                    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
                    c["shadow_pass"] = 1
                cache[m.name] = c
            s.link = "OBJECT"
            s.material = cache[m.name]
    log("放光：%d 盏被灯具包住的灯放出来，改了 %d 个物体" % (n_l, len(fix)))
    return n_l, len(fix)


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _catmull(pts, u):
    """一串点上 u∈[0,1] 处的 Catmull-Rom 插值（键等时距）。"""
    n = len(pts) - 1
    if n <= 0:
        return Vector(pts[0])
    x = u * n
    i = min(int(x), n - 1)
    t = x - i
    p0, p1, p2, p3 = (Vector(pts[max(0, i - 1)]), Vector(pts[i]), Vector(pts[i + 1]), Vector(pts[min(n, i + 2)]))
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


def _coaster(spec, n, fps):
    """过山车车上视角：照 PLAY-coaster.json 的轨面中心线和每点车速逐帧推进；眼在轨面法向 1.35 m，看前方 look_ahead 米。
    返回每帧 (眼, 目标, 车厢摆放用的 [(车名, 轨点, 前向, 法向)])。"""
    d = json.load(open(spec["json"], encoding="utf-8"))
    tr = [Vector(p) for p in d["track"]]
    sm, vm, L = d["s_m"], d["speed_mps"], d["length_m"]
    nt = len(tr)

    def at(s):
        s %= L
        k = next((i for i in range(nt - 1) if sm[i + 1] > s), nt - 1)
        k2 = (k + 1) % nt
        seg = (sm[k2] if k2 else L) - sm[k]
        u = (s - sm[k]) / max(1e-6, seg)
        p = tr[k].lerp(tr[k2], u)
        f = (tr[k2] - tr[k]).normalized()
        up = Vector((0, 0, 1))
        nrm = (up - f * up.dot(f)).normalized()
        v = vm[k] + (vm[k2] - vm[k]) * u
        return p, f, nrm, max(0.5, v)
    eye_h = spec.get("eye", d.get("rider_eye_above_rail_m", 1.35))
    ahead = spec.get("look_ahead", 10.0)
    s = spec["s_start"]
    out = []
    dt = 1.0 / fps
    for _ in range(n):
        p, f, nrm, v = at(s)
        eye = p + nrm * eye_h
        pa, fa, na, _v = at(s + ahead)
        tgt = pa + na * spec.get("target_h", 1.0)
        cars = []
        for k in range(len(d.get("cars", []))):
            pc, fc, nc, _v = at(s + spec.get("car1_ahead", 0.2) - k * d.get("car_spacing_m", 1.75))
            cars.append((d["cars"][k], pc, fc, nc))
        out.append((eye, tgt, cars))
        s += v * dt
    return out


def video_poses(s):
    """视频每帧机位 [(pos, target, 车厢)]：path.kind = keys（几个键等时距、整段缓入缓出）/ orbit（绕中心转一段弧）/ coaster。"""
    import math as _m
    fps = s.get("fps", 24)
    n = int(round(s["seconds"] * fps))
    pa = s["path"]
    if pa["kind"] == "coaster":
        return _coaster(pa, n, fps)
    out = []
    for f in range(n):
        u = _ease(f / max(1, n - 1)) if pa.get("ease", True) else f / max(1, n - 1)
        if pa["kind"] == "keys":
            pos = _catmull([k[0] for k in pa["keys"]], u)
            tgt = _catmull([k[1] for k in pa["keys"]], u)
        else:                                            # orbit
            a = _m.radians(pa["a0"] + (pa["a1"] - pa["a0"]) * u)
            r = pa["r0"] + (pa.get("r1", pa["r0"]) - pa["r0"]) * u
            cx, cy = pa["center"]
            pos = Vector((cx + r * _m.cos(a), cy + r * _m.sin(a), pa["z0"] + (pa.get("z1", pa["z0"]) - pa["z0"]) * u))
            tgt = Vector((cx, cy, pa["tz0"] + (pa.get("tz1", pa["tz0"]) - pa["tz0"]) * u))
        out.append((pos, tgt, []))
    return out


def _root(word):
    """名字含 word、没有父物体的那个（车厢、门扇的根）；有几个取名字最短的。"""
    c = [o for o in bpy.context.scene.objects if word in o.name and o.parent is None]
    if not c:                                            # 挂在别的物体下（如门组）就取名字最短的那个
        c = [o for o in bpy.context.scene.objects if word in o.name]
    c.sort(key=lambda o: len(o.name))
    return c[0] if c else None


def render_video(b, s, r, cam, poses):
    """逐帧出 PNG 到 out_dir/<id>/帧_0001.png…；frames=[起, 止) 只出这一段；已有的帧跳过（分批续出）。
    机位离最近的面 <0.25 m 的帧记进 r["贴近"]（不改机位）。"""
    import math as _m
    from mathutils import Matrix
    from mathutils.bvhtree import BVHTree
    fps = s.get("fps", 24)
    n = len(poses)
    f0, f1 = s.get("frames", [0, n])
    f1 = min(f1, n)
    vdir = os.path.join(b["out_dir"], s["id"])
    os.makedirs(vdir, exist_ok=True)
    cam.data.dof.use_dof = False
    anims = []
    for a in s.get("animate", []):
        o = _root(a["name"])
        if o is None:
            r.setdefault("缺物体", []).append(a["name"])
            continue
        anims.append((o, o.rotation_euler.copy(), a))
    cars = {}
    for f in range(f0, f1):
        for name, _p, _f, _n in poses[f][2]:
            if name not in cars:
                cars[name] = _root(name)
                if cars[name] is None:
                    r.setdefault("缺物体", []).append(name)
    skip = set()
    for o in cars.values():
        if o is not None:
            skip.add(o.name)
            skip.update(c.name for c in o.children_recursive)
    # 贴近检查：只拿机位一路 2 m 外框里的物体建树
    dg = bpy.context.evaluated_depsgraph_get()
    pts = [poses[f][0] for f in range(f0, f1)]
    lo = Vector((min(p.x for p in pts) - 2, min(p.y for p in pts) - 2, min(p.z for p in pts) - 2))
    hi = Vector((max(p.x for p in pts) + 2, max(p.y for p in pts) + 2, max(p.z for p in pts) + 2))
    V, T = [], []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render or o.name in skip:
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if max(v.x for v in bb) < lo.x or min(v.x for v in bb) > hi.x or max(v.y for v in bb) < lo.y or \
                min(v.y for v in bb) > hi.y or max(v.z for v in bb) < lo.z or min(v.z for v in bb) > hi.z:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        base = len(V)
        V.extend([tuple(o.matrix_world @ v.co) for v in me.vertices])
        T.extend([tuple(base + i for i in t.vertices) for t in me.loop_triangles])
        ev.to_mesh_clear()
    near = []
    if T:
        bvh = BVHTree.FromPolygons(V, T, all_triangles=True)
        for f in range(f0, f1):
            hit = bvh.find_nearest(poses[f][0], 0.25)
            if hit[0] is not None:
                near.append((f + 1, round(hit[3], 2)))
    r["贴近"] = near[:20]
    r["贴近帧数"] = len(near)
    secs = []
    for f in range(f0, f1):
        png = os.path.join(vdir, "帧_%04d.png" % (f + 1))
        if os.path.exists(png) and os.path.getsize(png) > 0:
            continue
        pos, tgt, cl = poses[f]
        d = tgt - pos
        cam.matrix_world = Matrix.Translation(pos) @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4()
        t = f / fps
        for o, base, a in anims:
            u = _ease((t - a.get("t0", 0.0)) / max(1e-6, a.get("t1", 1.0) - a.get("t0", 0.0)))
            o.rotation_euler = base.copy()
            o.rotation_euler[{"X": 0, "Y": 1, "Z": 2}[a.get("axis", "Z")]] += _m.radians(a["deg"] * u)
        for name, pc, fc, nc in cl:
            o = cars.get(name)
            if o is None:
                continue
            yv = -fc                                     # 车头朝本地 -Y
            xv = yv.cross(nc)
            m = Matrix((xv, yv, nc)).transposed().to_4x4()
            m.translation = pc
            o.matrix_world = m
        rec = ggr.render(png, label="%s_%04d" % (s["id"], f + 1), log_json=os.path.join(vdir, "帧记录.json"))
        secs.append(rec.get("seconds") or 0)
    have = [f for f in range(f0, f1) if os.path.exists(os.path.join(vdir, "帧_%04d.png" % (f + 1)))]
    r["frames"] = [f0, f1]
    r["本批出帧"] = len(secs)
    r["每帧秒"] = round(sum(secs) / len(secs), 2) if secs else None
    r["ok"] = len(have) == f1 - f0
    r["png"] = vdir


def indoor_light(day, s):
    """给「室内光」留的口：旁边有 室内光.py 就叫它的 apply(天, 镜头)，没有就照旧。只有室内镜头会叫；它出错这张就算没出成，不悄悄用旧光。
    叫的时候天空、相机、预设（曝光、白平衡、采样）都已设好，它在上面改；每张图叫一次。约定见 室内光-接口.md。"""
    if not os.path.exists(os.path.join(HERE, "室内光.py")):
        return None
    import 室内光
    return 室内光.apply(day, s)


def run_batch(b):
    import 真草
    真草.new_scene()
    T0 = time.time()
    res = {"id": b["id"], "ok": False, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "shots": []}
    loaded, got = load_scene(b)
    res["base_scene"] = b.get("base_scene")
    if any(h.startswith("SITE_C_高精_萤火虫") for h in b.get("hide", ())):
        # SITE_C 每 4 只萤火虫有 1 只放在主集合里（给网页用），只藏集合藏不全；白天镜头按名字一起藏，木栈道除外
        n_ff = 0
        for o in bpy.context.scene.objects:
            if o.name.startswith("SITE_C_萤火虫") and "木栈道" not in o.name and not o.hide_render:
                o.hide_render = True
                n_ff += 1
        res["fireflies_hidden"] = n_ff
    res["blocks_loaded"] = {k: v.get("objects") for k, v in loaded.items()}
    # 闸 1：sha（底场景里的块比底场景旁 json 记的 sha，其余块现算）
    res["blocks_sha"] = got
    bad = {c: (got.get(c), s) for c, s in (b.get("expect_sha") or {}).items() if got.get(c) != s}
    if bad:
        res["error"] = "指纹闸：模型和批单里写的不一样（现在, 期望）%s" % bad
        return res, 3
    # 只出图用的外围地面（ROOT/渲染/外围地面.blend，集合「渲染_外围地面」）：室外批追加
    og = b.get("outer_ground")
    if og:
        if not os.path.exists(og):
            res["error"] = "外围地面文件不在：%s，先跑 远景.py" % og
            return res, 5
        with bpy.data.libraries.load(og, link=False) as (src, dst):
            dst.collections = [n for n in src.collections if n == "渲染_外围地面"]
        for c in dst.collections:
            if c is not None:
                bpy.context.scene.collection.children.link(c)
        res["outer_ground"] = og
    # 换材质（会载新贴图），再数缺图
    res["material_table"] = apply_material_table(b.get("material_table"), loaded)
    n_remap, miss = remap_and_missing()
    res["remap"] = {"changed": n_remap, "missing": len(miss), "missing_names": miss[:40]}
    if miss:
        res["error"] = "缺图闸：%d 张贴图找不到：%s" % (len(miss), miss[:8])
        return res, 4
    res["load_seconds"] = round(time.time() - T0, 1)
    res["dress"] = ggr.dress(water="FTN" in b["blocks"])
    if b.get("放光"):
        res["放光"] = release_lights()
    ft_done = False
    n_fail = 0
    for s in b["shots"]:
        t1 = time.time()
        r = {"id": s["id"], "ok": False}
        try:
            if s.get("look_at_material") or s.get("look_at_name"):
                r["look_at"] = look_at_material(s)
            if s.get("窗暖光"):
                r["窗暖光"] = window_glow(s["窗暖光"])
            if s.get("sky_split"):
                ggr.sky_split(**s["sky_split"])
            else:
                ggr.sky(s.get("hdri", "晴天正午_少云"), strength=s.get("hdri_strength"),
                        rotation_deg=s.get("hdri_rotation"))
            poses = None
            if s.get("type") == "video":                  # 短片：先算全段机位，首帧当机位建相机（不摆平）
                poses = video_poses(s)
                s["pos"], s["target"] = list(poses[0][0]), list(poses[0][1])
                cam = ggr.camera_from(s["pos"], s["target"], lens=s.get("lens", 24), fstop=16.0, level=False, shift_y=0.0)
            elif s.get("type") == "pano":
                ggr.panorama(s["pos"], s.get("heading_deg", 0.0))
            else:
                ggr.camera_from(s["pos"], s["target"], lens=s.get("lens", 24), fstop=s.get("fstop", 8.0),
                                focus=s.get("focus"), shift_y=s.get("shift_y"))
            kw = {k: s[k] for k in ("threshold", "max_samples", "exposure", "wb", "tex_limit") if k in s}
            p = ggr.preset(s.get("preset", "exterior_day"), res=tuple(s["res"]), time_limit=s.get("time_limit"), **kw)
            if b.get("处理器"):
                bpy.context.scene.cycles.device = "CPU"      # 试样用：不占显卡
            if not b.get("outdoor") and s.get("type") != "video":
                r["室内光"] = indoor_light({"夜晚_星空": "夜景", "黄昏_金色": "傍晚"}.get(s.get("hdri"), "白天"), s)
            if s.get("haze") and s.get("hdri") != "夜晚_星空":     # 雾的颜色是白天的，夜里会给树和房子描一圈白边
                r["haze"] = ggr.add_haze(**(s["haze"] if isinstance(s["haze"], dict) else {}))
            # 室内暗房（第⑤条）：窗口加光门户（只引导采样，不加光）；漏判的窗玻璃设成不挡光
            for k, pt in enumerate(s.get("portals", [])):
                ggr.rp.portal(pt["center"], pt["normal_in"], pt["width"], pt["height"], name="门户_%s_%d" % (s["id"], k))
            if s.get("shadowless"):
                n_sl = 0
                for o in bpy.context.scene.objects:
                    if o.type == "MESH" and any(w in o.name for w in s["shadowless"]) and o.visible_shadow:
                        o.visible_shadow = False
                        n_sl += 1
                r["shadowless"] = n_sl
            if s.get("hide_near") and s.get("type") not in ("pano", "video"):
                r["hide_near"] = ggr.hide_near(s["pos"][:2], **s["hide_near"])
            lw = s.get("lawn")                               # 换成 真草.py，照眼前的草坪现铺，不再用存好的草地块
            if lw:
                near = [x["pos"] for x in b["shots"] if x.get("lawn") and x.get("pos")]
                if poses is not None:                        # 短片机位在动：以半路为中心铺一整圈
                    r["lawn"] = 真草.apply(poses[len(poses) // 2][0], None, R=45.0)
                elif lw.get("ring", s.get("type") == "pano"):
                    r["lawn"] = 真草.apply(s["pos"], None, R=32.0, cams=near)
                else:
                    r["lawn"] = 真草.apply(s["pos"], s.get("target"), R=40.0, cams=near)
            else:
                真草.remove()
            if s.get("far_trees") and not ft_done:
                r["far_trees"] = ggr.far_trees(**s["far_trees"])
                ft_done = True
            if poses is not None:
                bpy.context.scene.render.use_persistent_data = True
                render_video(b, s, r, cam, poses)
                r["preset"] = {k: p.get(k) for k in ("kind", "max_samples", "time_limit", "threshold")}
                r["seconds"] = round(time.time() - t1, 1)
                n_fail += not r["ok"]
                res["shots"].append(r)
                log("%s 帧 %s %s %.1f 秒" % (s["id"], r.get("frames"), "好" if r["ok"] else "失败", r["seconds"]))
                continue
            png = os.path.join(b["out_dir"], s["id"] + ".png")
            rec = ggr.render(png, label=s["id"])
            r["render"] = {k: rec.get(k) for k in ("seconds", "cycles_samples", "cycles_sync_time", "cycles_render_time",
                                                    "res", "process_max_rss_gb")}
            r["png"] = png
            r["ok"] = os.path.exists(png)
            r["preset"] = {k: p.get(k) for k in ("kind", "max_samples", "time_limit", "threshold")}
        except Exception as e:  # noqa: BLE001
            r["error"] = "%s: %s" % (type(e).__name__, e)
            r["trace"] = traceback.format_exc()[-2000:]
            print(r["trace"], flush=True)
        r["seconds"] = round(time.time() - t1, 1)
        n_fail += not r["ok"]
        res["shots"].append(r)
        log("%s %s %.1f 秒" % (s["id"], "好" if r["ok"] else "失败", r["seconds"]))
    res["ok"] = n_fail == 0
    res["seconds_total"] = round(time.time() - T0, 1)
    return res, (0 if n_fail == 0 else 1)


def run_build_grass(b):
    import 共用草
    T0 = time.time()
    res = {"id": b["id"], "ok": False}
    loaded, got = load_scene(b)
    res["blocks_loaded"] = {k: v.get("objects") for k, v in loaded.items()}
    res["blocks_sha"] = got
    res["base_scene"] = b.get("base_scene")
    res["material_table"] = apply_material_table(b.get("material_table"), loaded)   # 草簇先藏掉，不挡射线
    res["grass"] = 共用草.build(b["grass_npz"], step=b.get("step", 0.5))
    res["ok"] = True
    res["seconds_total"] = round(time.time() - T0, 1)
    return res, 0


if __name__ == "__main__":                              # 包起来，真光看_出图.py 要 import 本文件的函数
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = "grass" if "--build-grass" in argv else "batch"
    bp = argv[argv.index("--build-grass" if mode == "grass" else "--batch") + 1]
    B = json.load(open(bp, encoding="utf-8"))
    os.makedirs(B.get("out_dir") or os.path.dirname(bp), exist_ok=True)
    try:
        RES, RC = run_build_grass(B) if mode == "grass" else run_batch(B)
    except Exception as e:  # noqa: BLE001
        RES, RC = {"id": B.get("id"), "ok": False, "error": "%s: %s" % (type(e).__name__, e),
                   "trace": traceback.format_exc()[-3000:]}, 2
        print(RES["trace"], flush=True)
    RES["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    rj = B.get("result_json") or os.path.splitext(bp)[0] + ".result.json"
    with open(rj + ".tmp", "w", encoding="utf-8") as f:
        json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
    os.replace(rj + ".tmp", rj)
    print("结果", rj, "ok=", RES.get("ok"), "退出码", RC, RES.get("error", ""), flush=True)
    sys.stdout.flush()
    os._exit(RC)

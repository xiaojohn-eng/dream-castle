# -*- coding: utf-8 -*-
"""
bake_fine.py —— 光影加细：大面、小件各一张；按真实面积重摆；看不见的面不占地方；整组并成一件用显卡烘；邻间外壳可挡光。
帮手函数照抄 bake_room2.py。以下是原说明：
bake_room2.py —— 其余房间：在 bake_pkg.py（孩子房说明版）上加「一间拆 2、3 张」（--parts），每张各展各烘，x_lm = 第几张。
以下是 bake_pkg.py 原说明：
bake_pkg.py —— 按间烘光照图，输入是合装的两个包：shell_<间>.<档>.glb + furn_<间>.<档>.glb。
做法照抄 渲染/脚本/bake_room.py（DEMO）的只烘光照、降噪、编码，改成从 glb 进、glb 出：
  1. 导入两个包，记每个物体来自哪个包；
  2. 拆共用网格（GPU 实例导入后共用网格，dup 成各自一份）；
  3. 玻璃、水先藏起来不挡光，也不贴光照图；实时灯全关（烘的是白天）；
  4. 全间物体一起展第二套 UV「UV_光照」（多物体编辑里 smart project，排进同一张图）；
  5. Cycles 只烘光照（DIFFUSE direct+indirect，use_pass_color=False）；
  6. OIDN 降噪；
  7. 存 EXR（线性原值）和 PNG（线性 ÷ 4 再开 2.2 次方；网页 lightMapIntensity = 4π，sRGB，flipY=false，channel=1）；
  8. 网格节点 extras 写 x_lm=0，按来源包各导一个 glb（TEXCOORD_1 = 光照 UV，不再做 GPU 实例）；
  9. 写 记录.json（用时、设备、物体数、拆开的共用网格数）。
用法：blender -b --factory-startup -t N --python bake_pkg.py -- --room F2_KID --tier d \
        --shell in/shell_F2_KID.d.glb --furn in/furn_F2_KID.d.glb --hdri in/x.hdr --hdri-rot 9 \
        --res 1024 --samples 64 --device CPU|OPTIX --out out/F2_KID_d_cpu
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy

sys.stdout.reconfigure(line_buffering=True)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None, conv=str):
    return conv(argv[argv.index(name) + 1]) if name in argv else default


ROOM = arg("--room", "F2_KID")
TIER = arg("--tier", "d")
SHELL = arg("--shell")
FURN = arg("--furn")
HDRI = arg("--hdri")
HDRI_ROT = arg("--hdri-rot", 9.0, float)
RES = arg("--res", 1024, int)
SAMPLES = arg("--samples", 64, int)
DEVICE = arg("--device", "CPU")
OUTD = os.path.abspath(arg("--out"))
NO_EXPORT = "--no-export" in argv
LAMPS = "--lamps" in argv                  # 室内灯一起烘（白天也开着的样板间灯）
LAMP_K = arg("--lamp-k", 1.0, float)       # 灯强度倍数
SKY_K = arg("--sky-k", 1.0, float)         # 天空强度倍数（室内曝光补偿）
MERGE = "--no-merge" not in argv          # 展 UV 前并重合顶点
SCALE = 4.0
MARGIN_PX = 4
os.makedirs(OUTD, exist_ok=True)
T = {}
t_all = time.time()


def log(s):
    print("[烘焙] %s %s" % (time.strftime("%H:%M:%S"), s))


def lap(k, t0):
    T[k] = round(time.time() - t0, 1)
    log("%s：%.1f 秒" % (k, T[k]))


def principled(m):
    if not m or not m.use_nodes:
        return None
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    return None


def is_glassy(o):
    for s in o.material_slots:
        m = s.material
        b = principled(m)
        if b is not None:
            tw = b.inputs.get("Transmission Weight")
            if tw is not None and not tw.is_linked and tw.default_value > 0.5:
                return True
            al = b.inputs.get("Alpha")
            if al is not None and not al.is_linked and al.default_value < 0.5:
                return True
        if m and ("水" in m.name or "玻璃" in m.name or "glass" in m.name.lower() or "water" in m.name.lower()):
            return True
    return False


def split_glass(o):
    """一件里又有玻璃又有实料（酒柜、餐具、座钟）：玻璃分出去当子件，实料照样烘。不分的话整件都不贴光照图，网页里吃着实时灯，夜里黑柜子变大红、白盘子发亮。"""
    import bmesh
    import numpy as np
    me = o.data
    idx = np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", idx)
    class One:
        pass
    gi = []
    for i, s in enumerate(o.material_slots):
        q = One(); q.material_slots = [s]
        if s.material and is_glassy(q):
            gi.append(i)
    g = np.isin(idx, gi)
    if not g.any() or g.all():
        return None
    c = o.copy()
    c.data = me.copy()
    for k in list(c.keys()):
        if k not in ("_src", "room", "level", "module"):
            del c[k]
    c.name = o.name + "_玻璃片"
    for u in o.users_collection:
        u.objects.link(c)
    c.animation_data_clear()
    c.parent = o
    c.matrix_parent_inverse.identity()
    c.matrix_basis.identity()
    for x, drop in ((o, g), (c, ~g)):
        mats = [s.material for s in x.material_slots]
        bm = bmesh.new(); bm.from_mesh(x.data); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[int(i)] for i in np.nonzero(drop)[0]], context="FACES")
        bm.to_mesh(x.data); bm.free()
        used = sorted({p.material_index for p in x.data.polygons})
        new = np.array([used.index(p.material_index) for p in x.data.polygons], np.int32)
        x.data.materials.clear()
        for i in used:
            x.data.materials.append(mats[i])
        x.data.polygons.foreach_set("material_index", new)
        x.data.update()
    return c


def shade_key(m):
    """照 渲染/材质替换表.json 第 4 版「暗房_透影」：透射材质（玻璃、水）、名字含灯罩的材质；另加网页里半透明的纱幔（BLEND）。"""
    if not m:
        return False
    n = m.name
    if any(k in n for k in ("玻璃", "水", "灯罩")) or "glass" in n.lower():
        return True
    b = principled(m)
    if b is not None:
        tw = b.inputs.get("Transmission Weight")
        if tw is not None and not tw.is_linked and tw.default_value > 0.5:
            return True
    return getattr(m, "surface_render_method", "") == "BLENDED" or getattr(m, "blend_method", "") == "BLEND"


def shadow_pass(m):
    """材质输出前加一层：是阴影射线时换成透明 BSDF。返回还原用的记录。"""
    nt = m.node_tree
    out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None)
    if out is None or not out.inputs["Surface"].is_linked:
        return None
    lk = out.inputs["Surface"].links[0]
    src = lk.from_socket
    lp = nt.nodes.new("ShaderNodeLightPath")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    big = nt.nodes.new("ShaderNodeMath")            # 玻璃：漫反射光线也直接穿过去，不吃掉一半天光（同 出图/脚本/室内光.py 的 _透）
    big.operation = "MAXIMUM"
    big.inputs[1].default_value = 0.0
    nt.links.new(lp.outputs["Is Shadow Ray"], big.inputs[0])
    b = principled(m)
    tw = b.inputs.get("Transmission Weight") if b is not None else None
    if "灯罩" not in m.name and ("玻璃" in m.name or "glass" in m.name.lower() or (tw is not None and not tw.is_linked and tw.default_value > 0.5)):
        nt.links.new(lp.outputs["Is Diffuse Ray"], big.inputs[1])
    nt.links.new(big.outputs[0], mx.inputs[0])
    nt.links.new(src, mx.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    return (m, out, src, (lp, tr, mx, big))


def shadow_undo(rec):
    m, out, src, nodes = rec
    nt = m.node_tree
    for x in nodes:
        nt.nodes.remove(x)
    nt.links.new(src, out.inputs["Surface"])


def setup_device(sc):
    sc.render.engine = "CYCLES"
    if DEVICE == "CPU":
        sc.cycles.device = "CPU"
        return "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = DEVICE
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == DEVICE
    sc.cycles.device = "GPU"
    return DEVICE + ":" + ",".join(d.name for d in prefs.devices if d.use)


def world(sc):
    w = bpy.data.worlds.new("烘焙天空")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value[2] = math.radians(HDRI_ROT)
    tx = nt.nodes.new("ShaderNodeTexEnvironment")
    tx.image = bpy.data.images.load(HDRI)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = SKY_K
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 2048
    sc.world = w


def import_pkg(path, tag):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o["_src"] = tag
    return new


def denoise(img, tag=0):
    """照抄 DEMO：临时场景合成器 Image → Denoise，工作台引擎渲一帧，存 EXR 再读回。"""
    src_exr = os.path.join(OUTD, "_未降噪_%s.exr" % tag)
    dst_exr = os.path.join(OUTD, "_降噪_%s.exr" % tag)
    img.filepath_raw = src_exr
    img.file_format = "OPEN_EXR"
    img.save()
    sc = bpy.data.scenes.new("降噪")
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x = img.size[0]
    sc.render.resolution_y = img.size[1]
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.display_settings.display_device = "sRGB"
    cd = bpy.data.cameras.new("降噪相机")
    co = bpy.data.objects.new("降噪相机", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    ng = bpy.data.node_groups.new("光照降噪", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    im_node = ng.nodes.new("CompositorNodeImage")
    im_node.image = bpy.data.images.load(src_exr, check_existing=False)
    dn = ng.nodes.new("CompositorNodeDenoise")
    if "HDR" in dn.inputs:
        dn.inputs["HDR"].default_value = True
    if "Prefilter" in dn.inputs:
        for val in ("ACCURATE", "Accurate"):
            try:
                dn.inputs["Prefilter"].default_value = val
                break
            except (TypeError, ValueError):
                pass
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(im_node.outputs["Image"], dn.inputs["Image"])
    ng.links.new(dn.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.render.filepath = dst_exr
    bpy.ops.render.render(scene=sc.name, write_still=True)
    out_img = bpy.data.images.load(dst_exr, check_existing=False)
    out_img.colorspace_settings.name = "Non-Color"
    return out_img


def save_png(px, w, h, path):
    import numpy as np
    q = px.copy()
    q[:, :3] = np.clip(q[:, :3] / SCALE, 0, 1) ** (1 / 2.2)
    q[:, 3] = 1.0
    enc = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    enc.pixels.foreach_set(q.ravel())
    enc.filepath_raw = path
    enc.file_format = "PNG"
    enc.save()


RELEASE = "--release" in argv                # 「放光」：包住灯的金属灯具对阴影光线透明（出图 的做法）
PARTS = arg("--parts", 1, int)            # 一间拆几张图：1 全间；2 墙吊顶 / 地面家具；3 墙吊顶 / 地面家具左半 / 右半
RES0 = arg("--res0", RES // 2, int)       # 分张时第 0 张（墙和吊顶，大面、光变化慢）用一半边长……
SAMPLES0 = arg("--samples0", SAMPLES * 3, int)   # ……纹素少 4 倍，采样加 3 倍，吊顶不再起云斑（主卧吊顶有斑）


def release_lights(min_blocked=45):
    # 照 渲染/脚本/连出.py 的 release_lights（「放光」），只改：返回改过的物体，好在导出前还原槽位
    from mathutils import Vector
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
    return n_l, sorted(fix)



POLY = json.load(open(arg("--poly", "烘焙/in/_多边形.json"), encoding="utf-8"))[ROOM]   # 房间平面，只用来撒「人会站的点」
PLANS = arg("--plans", "A:2048:1024:512")      # 方案，逗号分开：名:大面边长:家具边长:采样
ONLY = arg("--only", "")                        # lamp = 只重烘灯光层
NEAR = arg("--near", "")                        # 和这间上下通着的家具包（中庭三层）：挡光、反光、灯照旧，不展不烘不导出
OCC = arg("--occ", "")                          # 只挡光的邻间外壳，逗号分开
LOCK = arg("--lock", "烘焙/in/.gpu.lock")


class GpuLock:
    """只在真正烘的那几十秒拿显卡锁，准备和收尾不占。
    一次拿锁把几层连着烘完，省得每层重排一次队（量过：自己只占一分多钟，排队倒要十分钟）；拿着超过 100 秒就先放一次，让别人，一次总不过三分钟。"""
    held, since = None, 0.0

    def __enter__(self):
        if DEVICE != "CPU" and GpuLock.held is None:
            import fcntl
            t = time.time()
            GpuLock.held = open(LOCK, "a")
            fcntl.flock(GpuLock.held, fcntl.LOCK_EX)
            GpuLock.since = time.time()
            T["等显卡"] = round(T.get("等显卡", 0) + time.time() - t, 1)
        self.t = time.time()
        return self

    def __exit__(self, *a):
        T["占显卡"] = round(T.get("占显卡", 0) + time.time() - self.t, 1)
        if time.time() - GpuLock.since > 100:
            GpuLock.free()

    @staticmethod
    def free():
        if GpuLock.held:
            GpuLock.held.close()
            GpuLock.held = None


def in_poly(x, y):
    c = False
    for i in range(len(POLY)):
        (x1, y1), (x2, y2) = POLY[i], POLY[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def edge_dist(x, y, i):
    """离第 i 条墙边多远。"""
    (x1, y1), (x2, y2) = POLY[i], POLY[i - 1]
    dx, dy = x2 - x1, y2 - y1
    s = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(x - x1 - s * dx, y - y1 - s * dy)


def pack(dims, res):
    """dims：[(宽米, 高米)]。二分找最大的「每米几个点」，天际线摆大块、按行摆小块。
    返回 (每米点数, [(x, y, 宽px, 高px, 留边, 转没转)])。"""
    import numpy as np
    dims = np.asarray(dims, float)
    rot = dims[:, 1] > dims[:, 0]
    L = np.where(rot[:, None], dims[:, ::-1], dims)

    def attempt(d):
        w = np.maximum(np.ceil(L[:, 0] * d) + 1, 3).astype(int)
        h = np.maximum(np.ceil(L[:, 1] * d) + 1, 3).astype(int)
        pad = np.where(h >= 8, 2, 1)
        W, H = w + 2 * pad - (pad == 1), h + 2 * pad - (pad == 1)
        if W.max() > res or (W * H).sum() > res * res:
            return None
        out = [None] * len(W)
        big = [i for i in np.lexsort((-W, -H)) if H[i] >= 14 or W[i] > 90]
        small = [i for i in np.lexsort((-W, -H)) if H[i] < 14 and W[i] <= 90]
        sky = [[0, 0, res]]                     # [x, y, 宽]
        for i in big:
            best = None
            for a in range(len(sky)):
                x = sky[a][0]
                if x + W[i] > res:
                    break
                y, b, left = 0, a, W[i]
                while left > 0:
                    y = max(y, sky[b][1])
                    left -= sky[b][2]
                    b += 1
                if y + H[i] <= res and (best is None or (y, x) < best[:2]):
                    best = (y, x, a)
            if best is None:
                return None
            y, x, a = best
            out[i] = (x, y)
            new, end = [[x, y + H[i], W[i]]], x + W[i]
            rest = []
            for s in sky:
                sx, sy, sw = s
                if sx + sw <= x or sx >= end:
                    rest.append(s)
                elif sx + sw > end:
                    rest.append([end, sy, sx + sw - end])
            sky = sorted(rest + new)
            k = 0
            while k < len(sky) - 1:
                if sky[k][1] == sky[k + 1][1]:
                    sky[k][2] += sky.pop(k + 1)[2]
                else:
                    k += 1
        # 小块：在天际线上方每一段各自按行摆，用掉凹处
        it, n = 0, len(small)
        for sx, sy, sw in sorted(sky, key=lambda s: s[1]):
            y = sy
            while it < n and y + H[small[it]] <= res:
                rowh, x, first = H[small[it]], sx, it
                while it < n and x + W[small[it]] <= sx + sw:
                    out[small[it]] = (x, y)
                    x += W[small[it]]
                    it += 1
                if it == first:
                    break
                y += rowh
        if it < n:
            return None
        return [(out[i][0], out[i][1], int(w[i]), int(h[i]), int(pad[i]), bool(rot[i])) for i in range(len(W))]

    lo, hi, best = 0.05, 400.0, None
    for _ in range(18):
        mid = (lo * hi) ** 0.5
        r = attempt(mid)
        if r:
            lo, best = mid, (mid, r)
        else:
            hi = mid
    if best is None:
        raise RuntimeError("小块太多，%d 边摆不下 %d 块" % (res, len(dims)))
    return best


def smooth_thin(raw, cover, lab, spots=None):
    """去噪器管不到的地方先抹匀，只在同一块里抹，明暗差得多的（太阳斑边、影子边）不混。raw 就地改，返回两档各改了多少点。
    窄（不到 9 点宽：墙线、沙发木框）：顺着长边抹，横着只带一点；中（9–24 点宽：窗帘褶、小件）：四周小范围抹。"""
    import numpy as np
    res = cover.shape[0]
    solid = np.where(cover, lab, -2)              # 窄条在图里一条挨一条，要认块号，不能只看有没有点

    def wide(half):
        """不小于 2×half+1 见方的地方；再长回去，宽面的边不算窄条。"""
        ok_ = cover.copy()
        for ax in (1, 0):
            b_ = ok_.copy()
            for s in range(1, half + 1):
                b_ &= np.roll(ok_, s, ax) & np.roll(ok_, -s, ax) & (np.roll(solid, s, ax) == solid) & (np.roll(solid, -s, ax) == solid)
            ok_ = b_
        for ax in (0, 1):
            b_ = ok_.copy()
            for s in range(1, half + 1):
                b_ |= (np.roll(ok_, s, ax) & (np.roll(solid, s, ax) == solid)) | (np.roll(ok_, -s, ax) & (np.roll(solid, -s, ax) == solid))
            ok_ = b_
        return ok_

    w9, w25 = (wide(4), wide(12)) if spots is None else (None, None)
    src = raw[..., :3].copy()
    lum = src.max(-1)
    n = []
    for spot, long_ in ([(spots, False)] if spots is not None else ((cover & ~w9, True), (cover & w9 & ~w25, False))):
        yy, xx = np.nonzero(spot)
        n.append(len(yy))
        if not len(yy):
            continue
        L = lab[yy, xx]

        def near(dy, dx):
            y, x = np.clip(yy + dy, 0, res - 1), np.clip(xx + dx, 0, res - 1)
            return y, x, cover[y, x] & (lab[y, x] == L)

        if long_:
            run = [sum(near(*((0, d) if a else (d, 0)))[2].astype(np.int16) for d in range(-8, 9)) for a in (1, 0)]
            flat = run[0] >= run[1]               # 长边横着还是竖着
            steps = [(np.where(flat, c, t), np.where(flat, t, c), math.exp(-0.5 * (t / 8.0) ** 2) * (1.0 if c == 0 else 0.3))
                     for t in range(-20, 21) for c in (-1, 0, 1)]
        else:
            steps = [(a, b, math.exp(-0.5 * (a * a + b * b) / 2.5 ** 2)) for a in range(-6, 7) for b in range(-6, 7) if a * a + b * b <= 36]
        guide = None
        for turn in range(3):
            acc, wsum = np.zeros((len(yy), 3), np.float32), np.zeros(len(yy), np.float32)
            for dy, dx, k in steps:
                y, x, ok = near(dy, dx)
                w, v = ok * np.float32(k), src[y, x]
                if guide is not None:
                    g0, g1 = guide[yy, xx], guide[y, x]
                    w = w * np.exp(-((g0 - g1) / (0.3 * (g0 + g1) + 1e-6)) ** 2)
                    v = v * np.minimum(1.0, (4 * g1 + 1e-6) / np.maximum(lum[y, x], 1e-9))[:, None]     # 单个亮点先压住
                acc += v * w[:, None]
                wsum += w
            out = acc / np.maximum(wsum, 1e-9)[:, None]
            guide = lum.copy()
            guide[yy, xx] = out.max(-1)
        raw[yy, xx, :3] = out
    return n


def noisy(a, cover, lab):
    """去噪后还花的地方。图里挤着上千块，去噪器有时整块不管（白钢琴侧面、床板）。每点和同块四邻比，七点见方里平均差过 4% 就算花；影子边只是一条线，平均下来不到。"""
    import numpy as np
    v = a[..., :3].max(-1)
    s_, c_ = np.zeros_like(v), np.zeros_like(v)
    for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
        ok = np.roll(cover, sh, ax) & (np.roll(lab, sh, ax) == lab)
        s_ += np.roll(v, sh, ax) * ok
        c_ += ok
    m = s_ / np.maximum(c_, 1)
    d = np.where(cover & (c_ > 0), np.abs(v - m), 0.0)

    def box(x):
        for ax in (0, 1):
            x = sum(np.roll(x, k_, ax) for k_ in range(-3, 4))
        return x
    return cover & (box(d) > 0.04 * box(np.where(cover, m, 0.0)) + 1e-7)


def main():
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from bpy_extras.mesh_utils import mesh_linked_uv_islands
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    import_pkg(SHELL, "shell")
    import_pkg(FURN, "furn")
    for p in [x for x in OCC.split(",") if x]:
        import_pkg(p, "occ")
    for p in [x for x in NEAR.split(",") if x]:
        import_pkg(p, "near")
    world(sc)
    dev = setup_device(sc)
    lap("导入", t0)

    t0 = time.time()
    for o in sc.objects:
        if o.type == "MESH" and (o.get("role") == "collider" or o.get("web_role") == "collider"):
            o.hide_render = True
            o["_collider"] = 1
    allm = [o for o in sc.objects if o.type == "MESH" and o.data.polygons and "_collider" not in o]
    occ = [o for o in allm if o.get("_src") == "occ"]
    near = [o for o in allm if o.get("_src") == "near"]
    meshes = [o for o in allm if o.get("_src") not in ("occ", "near")]
    if occ:                                       # 邻间只挡光：玻璃照旧透，其余换一种素料，不载贴图
        plain = bpy.data.materials.new("邻间素料")
        plain.use_nodes = True
        principled(plain).inputs["Base Color"].default_value = (0.7, 0.68, 0.62, 1)
        for o in occ:
            if not is_glassy(o):
                for s in o.material_slots:
                    s.link = "DATA"
                    s.material = plain
    for o in meshes:
        if o.data.users > 1:
            o.data = o.data.copy()
    cutg = [c for c in map(split_glass, list(meshes)) if c]
    meshes += cutg
    allm += cutg
    bpy.context.view_layer.update()
    log("玻璃和实料分开 %d 件" % len(cutg))
    if ONLY != "lamp":                            # 薄毯的流苏贴着地、和地板同高，网页里会被地板吃掉：抬 3 毫米。只补灯光层时不动，免得和上次的日光层对不上
        for o in meshes:
            nm = o.name + o.data.name + "".join(x.material.name for x in o.material_slots if x.material)
            if o.get("_src") == "furn" and any(k in nm for k in ("毯", "rug", "Rug", "carpet", "地垫")) and min(o.dimensions.x, o.dimensions.y) > 0.5 and o.dimensions.z < 0.03 and not o.parent:
                o.location.z += 0.003
    lights = [o for o in sc.objects if o.type == "LIGHT" and o.get("_src") != "occ"]
    for o in sc.objects:
        if o.type == "LIGHT" and o.get("_src") == "occ":
            o.hide_render = True
    flag = any("x_bake" in o or "x_bake" in o.data for o in lights)
    fake = [o.name for o in lights if "天光" in o.name]      # 装成天光的灯（琴房采光井，6200K）：白天有真天光，夜里不该亮；烘进去，夜里白琴盖会亮得发白发紫
    baked_lights = [o.name for o in lights if o.name not in fake and (not flag or bool(o.get("x_bake", o.data.get("x_bake"))))]
    for o in lights:
        o.hide_render = o.name not in baked_lights
        o["_w"] = o.data.energy                   # 白天灯调弱（--lamp-k），导出前还原
        q = o.matrix_world.translation            # 吊灯的灯泡是一个个小点，灯臂在吊顶上投出一块块灰印；离墙半米以上的把灯泡当成拳头大，影子就化开了。壁灯贴着墙，不动
        if o.data.type == "POINT" and in_poly(q.x, q.y) and min(edge_dist(q.x, q.y, a_) for a_ in range(len(POLY))) > 0.6 and "_r" not in o:
            o["_r"] = o.data.shadow_soft_size
            o.data.shadow_soft_size = max(o["_r"], 0.15)
        o.data.energy = o["_w"]
    shaded = []
    for m in set(s.material for o in allm for s in o.material_slots if s.material):
        if shade_key(m):
            r = shadow_pass(m)
            if r:
                shaded.append(r)
    glassy = set(o for o in meshes if is_glassy(o) and not all(
        s.material and getattr(s.material, "surface_render_method", "") == "BLENDED" for s in o.material_slots))
    targets = [o for o in meshes if o not in glassy and o.material_slots and all(s.material for s in o.material_slots)]
    released = release_lights()
    lap("整理", t0)

    vl = bpy.context.view_layer

    def edit_all(objs, fn):
        for o in vl.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        vl.objects.active = objs[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        fn()
        bpy.ops.object.mode_set(mode="OBJECT")

    t0 = time.time()
    for o in targets:
        me = o.data
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        me.uv_layers[0].active_render = True
        me.uv_layers.active = me.uv_layers.new(name="UV_光照")
    edit_all(targets, lambda: bpy.ops.mesh.remove_doubles(threshold=0.0001, use_sharp_edge_from_normals=True))
    copies = []
    for o in targets:
        c = bpy.data.objects.new(o.name + "_世界", o.data.copy())
        for i, s in enumerate(o.material_slots):   # 放光改在物体槽上，抄进网格槽
            c.data.materials[i] = s.material
        c.data.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            c.data.flip_normals()
        sc.collection.objects.link(c)
        copies.append(c)
    vl.update()
    edit_all(copies, lambda: bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.0,
                                                     area_weight=0.0, correct_aspect=True, scale_to_bounds=False))
    lap("展开", t0)

    # 看得见的面：从人会站的点朝四面打射线，整块岛一次都没打中就算看不见
    t0 = time.time()
    V, F, own = [], [], []
    for ci, c in enumerate(copies):
        b = len(V)
        V += [tuple(v.co) for v in c.data.vertices]
        F += [tuple(b + i for i in p.vertices) for p in c.data.polygons]
        own += [(ci, p.index) for p in c.data.polygons]
    bvh = BVHTree.FromPolygons(V, F)
    hit = [np.zeros(len(c.data.polygons), int) for c in copies]
    back = [np.zeros(len(c.data.polygons), int) for c in copies]      # 其中从背面看到的次数
    zs = [v[2] for v in V]
    z0 = min(zs)
    xs, ys = [p[0] for p in POLY], [p[1] for p in POLY]
    area = abs(sum(POLY[i - 1][0] * POLY[i][1] - POLY[i][0] * POLY[i - 1][1] for i in range(len(POLY)))) / 2
    step = max(0.45, (area / 90.0) ** 0.5)
    spots = [(x, y) for x in np.arange(min(xs) + step / 2, max(xs), step) for y in np.arange(min(ys) + step / 2, max(ys), step)
             if in_poly(x, y)] or [(sum(xs) / len(xs), sum(ys) / len(ys))]
    mid_z = (z0 + max(zs)) / 2                    # 从半空往下找地面，取多数点的高度，观察点才不会站到地板下面
    down = sorted(h[0].z for h in (bvh.ray_cast(Vector((x, y, mid_z)), Vector((0, 0, -1))) for x, y in spots) if h[0] is not None)
    if down:
        z0 = down[len(down) // 2]
    up = sorted(h[0].z for h in (bvh.ray_cast(Vector((x, y, z0 + 1.2)), Vector((0, 0, 1))) for x, y in spots) if h[0] is not None)
    top = (up[len(up) // 2] - z0) if up else 3.0
    eyes = [Vector((x, y, z0 + h)) for x, y in spots for h in (0.35, 1.1, 1.7, max(2.2, top * 0.7))]
    nd = 4000
    k = np.arange(nd) + 0.5
    ph, zz = np.pi * (1 + 5 ** 0.5) * k, 1 - 2 * k / nd
    rr = np.sqrt(1 - zz * zz)
    dirs = [Vector(v) for v in np.stack([rr * np.cos(ph), rr * np.sin(ph), zz], 1)]
    for e in eyes:
        for d in dirs:
            _, nor, i, _ = bvh.ray_cast(e, d)
            if i is not None:
                ci, pi = own[i]
                hit[ci][pi] += 1
                back[ci][pi] += nor.dot(d) > 0
    turn = [np.nonzero(b_ > 0.6 * np.maximum(h_, 1))[0] for h_, b_ in zip(hit, back)]      # 薄布、单片：人多半看到背面的，烘那一面（毯子、窗帘头原来烘的是贴着沙发、墙的那面，发黑）
    log("翻到人这面烘的面 %d 个" % sum(len(x) for x in turn))
    seen0 = [h_.copy() for h_ in hit]
    for ci, o in enumerate(targets):             # 会开的门、柜门：两面都会被看到（隔壁那面本间打不中），整件都算看得见
        q = o
        while q is not None and "anim" not in q:
            q = q.parent
        if q is not None:
            hit[ci] = np.maximum(hit[ci], 1)
    lap("找看得见的面", t0)

    t0 = time.time()
    isl = []                                      # 每块岛：副本号、圈号、宽高米、面积、看不看得见
    for ci, c in enumerate(copies):
        me = c.data
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["UV_光照"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        for polys in mesh_linked_uv_islands(me):
            lp = np.concatenate([np.arange(me.polygons[p].loop_start, me.polygons[p].loop_start + me.polygons[p].loop_total)
                                 for p in polys])
            a3 = sum(me.polygons[p].area for p in polys)
            a2 = 0.0
            for p in polys:
                s, n = me.polygons[p].loop_start, me.polygons[p].loop_total
                q = uv[s:s + n]
                a2 += abs(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1))) / 2
            lo, hi = uv[lp].min(0), uv[lp].max(0)
            s = (a3 / a2) ** 0.5 if a2 > 1e-14 else 0.0
            isl.append([ci, lp, (hi - lo) * s, a3, int(hit[ci][list(polys)].sum()), uv[lp] - lo, s, int(seen0[ci][list(polys)].sum())])
    dens = sorted(i[4] / i[3] for i in isl if i[3] > 2 and i[4])
    mid = dens[len(dens) // 2] if dens else 0.0
    thin = 0
    for i in isl:
        if i[3] > 1.5 and 0 < i[4] / i[3] < 0.12 * mid:
            i[2], i[6] = i[2] * 0.3, i[6] * 0.3
            thin += 1
    big = set()
    for ci, c in enumerate(copies):
        mine = [i for i in isl if i[0] == ci and i[4]]
        if mine and max(i[3] for i in mine) >= 1.2 and len(c.data.polygons) < 3000:
            big.add(ci)
    groups = [[ci for ci in range(len(copies)) if ci in big], [ci for ci in range(len(copies)) if ci not in big]]
    zhs = ["地面、墙和吊顶（大面）", "家具和小件"]
    groups_zh = [(g, z) for g, z in zip(groups, zhs) if g]
    log("地面高 %.2f，层高 %.2f，观察点 %d" % (z0, top, len(eyes)))
    log("岛 %d（看不见 %d，占面积 %.0f%%）、大面件 %d、小件 %d、灯 %d、放出 %s、只露边 %d" % (
        len(isl), sum(not i[4] for i in isl), 100 * sum(i[3] for i in isl if not i[4]) / sum(i[3] for i in isl),
        len(groups[0]), len(groups[1]), len(baked_lights), released[0], thin))
    lap("认岛分组", t0)

    mats = set(s.material for c in copies for s in c.material_slots if s.material)
    glow = []
    for m in set(s.material for o in list(meshes) + near + copies for s in o.material_slots if s.material):
        b_ = principled(m)
        if b_ is not None and b_.inputs["Emission Strength"].default_value > 0 and (
                b_.inputs["Emission Color"].is_linked or max(b_.inputs["Emission Color"].default_value[:3]) > 0):
            glow.append((b_.inputs["Emission Strength"], b_.inputs["Emission Strength"].default_value))
    sky_node = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
    nodes = {}
    for m in mats:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.name = "烘焙目标"
        m.node_tree.nodes.active = n
        nodes[m] = n
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 6
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.sample_clamp_indirect = 5.0
    sc.cycles.caustics_reflective = False          # 太阳经亮漆、铜件反射出来的碎光点，去噪去不掉，钢琴侧面、柜门上会一片花
    b = sc.render.bake
    b.use_pass_direct, b.use_pass_indirect, b.use_pass_color, b.use_clear = True, True, False, True
    b.use_selected_to_active = False
    for o in targets:
        o.hide_render = True                      # 原件让位给世界坐标副本，免得两层叠着
    src = {o.name: o.get("_src") for o in sc.objects}
    for o in sc.objects:
        if "_src" in o:
            del o["_src"]

    recs = []
    for plan in PLANS.split(","):
        name, rb, rs, spp = plan.split(":")
        sizes = [int(rb), int(rs)] if len(groups_zh) == 2 else [int(rb)]
        sc.cycles.samples = int(spp)
        outd = os.path.join(OUTD, name)
        os.makedirs(outd, exist_ok=True)
        rec = {"room": ROOM, "batch": arg("--batch", ""), "tier": TIER, "plan": name, "samples": int(spp), "device": dev, "parts": [],
               "lights_off": baked_lights + fake, "released_lights": released[0], "occ": len(occ), "near": len(near), "lamp_k": LAMP_K, "sky_k": SKY_K}
        later = []                                 # 四层连着烘完就放锁；抹匀、去噪、存图不占显卡，放到后头
        metal = []                                 # 金属没有漫反射，照实烘出来是黑的：游戏页的金栏杆、铜灯全黑。烘的时候当成同色的漆，导出前还原
        for m in mats:
            p_ = principled(m)
            if p_ is None:
                continue
            k_ = p_.inputs["Metallic"]
            if k_.is_linked or k_.default_value > 0:
                metal.append((m, k_, k_.default_value, k_.links[0].from_socket if k_.is_linked else None))
                for l_ in list(k_.links):
                    m.node_tree.links.remove(l_)
                k_.default_value = 0.0
        for gi, ((g, zh), res) in enumerate(zip(groups_zh, sizes)):
            t0 = time.time()
            gs = set(g)
            mine = [i for i in isl if i[0] in gs]
            vis = [i for i in mine if i[4]]
            d, place = pack([i[2] for i in vis] + [(0.0, 0.0)], res)       # 末尾一格给所有看不见的岛共用
            keep = np.zeros((res, res), bool)      # 大到能去噪的岛
            lab = np.full((res, res), -1, np.int32)   # 每个点归哪块岛
            nl = 0
            side = {}                              # 会开的门：哪几块岛朝本间、哪几块朝隔壁
            uvs = {ci: np.empty((len(copies[ci].data.loops), 2), np.float32) for ci in g}
            for i, (x, y, w, h, pad, rot) in list(zip(vis, place)) + [(i, place[-1]) for i in mine if not i[4]]:
                q = i[5] * i[6]
                q = q[:, ::-1] * (1, -1) + (0, i[2][0]) if rot else q
                ext = np.maximum(q.max(0), 1e-9)
                # 实尺寸够 3 个点就按真比例放，不够就撑到 3 个点，保证烘得到
                px = np.where((ext * d >= 2) & (i[4] > 0), q * d, q / ext * 2)
                uvs[i[0]][i[1]] = (px + (x + pad - (pad == 1) + 0.5, y + pad - (pad == 1) + 0.5)) / res
                nl += 1
                if i[4]:
                    side.setdefault(i[0], ([], []))[0 if i[7] else 1].append(nl)
                lab[y:y + h + 2 * pad - (pad == 1), x:x + w + 2 * pad - (pad == 1)] = nl
                if h >= 8:
                    keep[max(y - 1, 0):y + h + 2 * pad + 1, max(x - 1, 0):x + w + 2 * pad + 1] = True
            for ci in g:
                for me in (copies[ci].data, targets[ci].data):
                    assert len(me.loops) == len(uvs[ci])
                    me.uv_layers["UV_光照"].data.foreach_set("uv", uvs[ci].ravel())
                targets[ci]["x_lm"] = gi
            # 并成一件再烘：省掉每件重开一次的时间
            for o in vl.objects:
                o.select_set(False)
            dup = []
            for ci in g:
                c = copies[ci].copy()
                c.data = copies[ci].data.copy()
                if len(turn[ci]):
                    bm = bmesh.new()
                    bm.from_mesh(c.data)
                    bm.faces.ensure_lookup_table()
                    bmesh.ops.reverse_faces(bm, faces=[bm.faces[int(k_)] for k_ in turn[ci]], flip_multires=False)
                    bm.to_mesh(c.data)
                    bm.free()
                sc.collection.objects.link(c)
                c.select_set(True)
                copies[ci].hide_render = True
                dup.append(c)
            vl.objects.active = dup[0]
            if len(dup) > 1:
                bpy.ops.object.join()
            one = vl.objects.active
            one.data.uv_layers[0].active_render = True
            one.data.uv_layers.active = one.data.uv_layers["UV_光照"]
            prep = time.time() - t0
            part = {"index": gi, "part_zh": zh, "res": res, "texel_per_m": round(d, 1), "islands": len(vis),
                    "area_m2": round(sum(i[3] for i in vis), 1), "prep_s": round(prep, 1), "layers": {}}
            dark = False
            for layer in ("day", "lamp"):          # 日光层：太阳加天光；灯光层：灯和发光的灯罩
                if layer == "day" and ONLY == "lamp":      # 只补灯光层：日光层照抄上次的，摆法是定死的，对得上
                    was = json.load(open(os.path.join(outd, "记录.json"), encoding="utf-8"))["parts"][gi]
                    assert was["islands"] == len(vis) and abs(was["texel_per_m"] - round(d, 1)) < 0.05, "摆法变了，不能只补灯光层"
                    part["layers"]["day"] = was["layers"]["day"]
                    dark = was["layers"]["day"]["res"] <= 8
                    continue
                if layer == "lamp" and not (baked_lights or glow):
                    continue
                for o in lights:
                    o.hide_render = layer == "day" or o.name not in baked_lights
                for sock, v in glow:
                    sock.default_value = 0.0 if layer == "day" else v
                sky_node.inputs["Strength"].default_value = 1.0 if layer == "day" else 0.0
                img = bpy.data.images.new("%s_%s_%d_%s" % (ROOM, name, gi, layer), res, res, float_buffer=True, alpha=True)
                for n in nodes.values():
                    n.image = img
                with GpuLock() as lk:
                    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0, use_clear=True)
                    bake_s = time.time() - lk.t
                raw = np.empty(res * res * 4, np.float32)
                img.pixels.foreach_get(raw)
                raw = raw.reshape(res, res, 4)
                cover = raw[..., 3] > 0.5          # 真烘到的点（透明度是 1）
                bpy.data.images.remove(img)
                later.append((part, gi, layer, res, raw, cover, lab, keep, side, bake_s, dark))
            for sock, v in glow:
                sock.default_value = v
            bpy.data.objects.remove(one, do_unlink=True)
            for ci in g:
                copies[ci].hide_render = False
            part["all_s"] = round(time.time() - t0, 1)
            rec["parts"].append(part)
            log("%s 第 %d 张 %d：每米 %.1f 点，烘好 %.1f 秒" % (name, gi, res, d, part["all_s"]))
        GpuLock.free()
        t0, darks = time.time(), {}
        for part, gi, layer, res, raw, cover, lab, keep, side, bake_s, dark in later:
            dark = dark or darks.get(gi, False)    # 没窗的房间日光层是空的，灯光层就不缩小
            img = bpy.data.images.new("%s_%s_%d_%s" % (ROOM, name, gi, layer), res, res, float_buffer=True, alpha=True)
            raw[..., 3] = 1.0
            for hot, cold in side.values():    # 隔壁烘的时候没点灯，门朝隔壁那面是黑的；门一开就露出来。照朝本间那面的平均补上
                if hot and cold:
                    a_ = np.isin(lab, hot) & cover
                    if a_.any():
                        raw[np.isin(lab, cold) & cover, :3] = raw[a_, :3].mean(0)
            t1 = time.time()
            n_thin = smooth_thin(raw, cover, lab)
            log("抹匀：窄 %d 点、中 %d 点（一共占 %.0f%%），%.1f 秒" % (n_thin[0], n_thin[1], 100 * sum(n_thin) / max(int(cover.sum()), 1), time.time() - t1))
            done = cover.copy()
            for _ in range(8):                 # 空隙先用邻点填上，去噪时边上不会吃进黑
                acc_, cnt = np.zeros((res, res, 3), np.float32), np.zeros((res, res), np.float32)
                for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
                    ok = np.roll(done, sh, ax)
                    acc_ += np.roll(raw[..., :3], sh, ax) * ok[..., None]
                    cnt += ok
                f = ~done & (cnt > 0)
                raw[..., :3][f] = acc_[f] / cnt[f][:, None]
                done |= f
            img.pixels.foreach_set(raw.ravel())
            dimg = denoise(img, "%s_%d_%s" % (name, gi, layer))
            den = np.empty(res * res * 4, np.float32)
            dimg.pixels.foreach_get(den)
            den = den.reshape(res, res, 4)
            den[~keep] = raw[~keep]            # 小到几个点的件不去噪，免得和旁边串色
            t1, spots = time.time(), noisy(den, cover, lab)
            smooth_thin(den, cover, lab, spots)
            log("去噪后还花，再抹 %d 点（%.0f%%），%.1f 秒" % (spots.sum(), 100 * spots.sum() / max(int(cover.sum()), 1), time.time() - t1))
            out = np.maximum(den[..., :3], 0)
            rr = res
            if layer == "lamp" and not dark:   # 灯光层小一半：四个点并一个，空点不算
                w4 = cover.astype(np.float32) + 1e-4
                s4 = lambda a: a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]
                out = np.stack([s4(out[..., k_] * w4) for k_ in range(3)], -1) / s4(w4)[..., None]
                rr = res // 2
            # 满格：最亮的 0.3% 和「中位的若干倍」取小的。太阳斑比屋里亮几十倍，照它定满格，墙面只剩很暗的几档，一压就起斑（客厅窗帘边、墙线）
            val = out.max(-1)
            seen = val[cover if rr == res else s4(w4) > 0.5]
            lit = seen[seen > 1e-3 * max(float(seen.mean()), 1e-6)]      # 贴着墙、藏在里头的面全黑，不算进中位
            mid = float(np.median(lit)) if lit.size else 0.0
            if layer == "day" and np.percentile(seen, 99.7) < 0.003:   # 没窗的房间：日光层是黑的，只留一张 8 点的小图占位
                out, rr, mid, dark = np.zeros((8, 8, 3), np.float32), 8, 0.0, True
                val, seen = out.max(-1), np.zeros(1)
            full = float(np.clip(min(np.percentile(seen, 99.7), mid * (10 if layer == "day" else 24)), 0.002, 16.0))
            out *= np.minimum(1.0, full / np.maximum(val, 1e-6))[..., None]   # 超满格的整体压，颜色不偏
            base = os.path.join(outd, "lm_%s_%d.%s.%s" % (ROOM, gi, layer, TIER))
            rgba = np.ones((rr * rr, 4), np.float32)
            rgba[:, :3] = out.reshape(-1, 3) * (SCALE / full)
            save_png(rgba, rr, rr, base + ".png")
            part["layers"][layer] = {"png": base + ".png", "res": rr, "full": round(full, 5), "mid": round(mid, 5), "bake_s": round(bake_s, 1),
                                     "mean": round(float(out.mean()), 4), "used": round(float(cover.mean()), 3)}
            bpy.data.images.remove(img)
            bpy.data.images.remove(dimg)
            darks[gi] = dark
        later.clear()
        log("抹匀、去噪、存图 %.1f 秒" % (time.time() - t0))
        # 导出：原件、原材质，不带副本
        t0 = time.time()
        for m, n in nodes.items():
            n.image = None
        for m, k_, v_, from_ in metal:
            k_.default_value = v_
            if from_ is not None:
                m.node_tree.links.new(from_, k_)
        und = [shadow_undo(r) for r in shaded] and None
        linkback = []
        for nm in released[1]:
            for s in bpy.data.objects[nm].material_slots:
                linkback.append((s, s.link, s.material))
                s.link = "DATA"
        for o in lights:
            o.hide_render = False
            o.data.energy = o["_w"]
            del o["_w"]
            if "_r" in o:
                o.data.shadow_soft_size = o["_r"]
        for tag in ("shell", "furn"):
            for o in vl.objects:
                o.select_set(src.get(o.name) == tag and "_collider" not in o)
            bpy.ops.export_scene.gltf(
                filepath=os.path.join(outd, "%s_%s.lm.%s.glb" % (tag, ROOM, TIER)), export_format="GLB", use_selection=True,
                export_yup=True, export_apply=True, export_extras=True, export_lights=True, export_gpu_instances=False,
                export_animations=True, export_image_format="AUTO", export_cameras=False, export_materials="EXPORT",
                export_texcoords=True, export_normals=True)
        for s, l, m in linkback:
            s.link = l
            s.material = m
        shaded = [r for r in (shadow_pass(x[0]) for x in shaded) if r]
        for m, n in nodes.items():
            m.node_tree.nodes.active = n
        for o in lights:
            o.hide_render = o.name not in baked_lights
            o["_w"] = o.data.energy
            o.data.energy = o["_w"]
        rec["export_s"] = round(time.time() - t0, 1)
        with open(os.path.join(outd, "记录.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        recs.append(rec)
    json.dump({"seconds": T, "total_s": round(time.time() - t_all, 1), "recs": recs},
              open(os.path.join(OUTD, "总记录.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("完：%s 秒 %s" % (round(time.time() - t_all, 1), json.dumps(T, ensure_ascii=False)))


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(3)

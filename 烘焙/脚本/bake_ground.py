# -*- coding: utf-8 -*-
"""
bake_ground.py —— 室外地面阴影图 ground（约定 v2 第三节）：按地面网格高度铺一张接光网格，平面投影 UV，只烘光照。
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
    nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0])
    nt.links.new(src, mx.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    return (m, out, src, (lp, tr, mx))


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


PKGS = (arg("--pkgs", "") or "").split(",")       # 挡光的包（默认首屏简化版 first.d.glb：室外各块和外立面的简化版）
BOUNDS = [float(x) for x in arg("--bounds", "-130,-112,130,140").split(",")]
GROUND_Z = arg("--ground-z", 0.0, float)
STEP = arg("--step", 1.0, float)                     # 高度网格间距（米）


def main():
    import numpy as np
    import bmesh
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for p in PKGS:
        if p:
            import_pkg(p, "occ")
    world(sc)
    dev = setup_device(sc)
    lap("导入", t0)

    t0 = time.time()
    for o in sc.objects:                          # 会转、会跑的件（转盘、过山车车厢、动物）不留影子
        if o.type == "MESH" and (o.get("anim") in ("spin", "animal", "bird", "butterfly", "fish") or o.get("web_role") == "coaster_car"
                                 or o.get("role") == "collider"):
            o.hide_render = True
    meshes = [o for o in sc.objects if o.type == "MESH" and o.data.polygons and not o.hide_render]
    for o in sc.objects:
        if o.type == "LIGHT":
            o.hide_render = True                  # 白天，室外夜灯不烘
    shaded = []
    for m in set(s.material for o in meshes for s in o.material_slots if s.material):
        if shade_key(m):
            r = shadow_pass(m)
            if r:
                shaded.append(r)
    floors = [o for o in meshes if o.get("web_role") == "floor" or o.get("role") == "floor"]
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in floors:
        me = o.data
        base = len(verts)
        mw = o.matrix_world
        verts += [tuple(mw @ v.co) for v in me.vertices]
        polys += [tuple(base + i for i in p.vertices) for p in me.polygons]
    bvh = BVHTree.FromPolygons(verts, polys) if polys else None
    x0, y0, x1, y1 = BOUNDS
    nx = int(round((x1 - x0) / STEP)) + 1
    ny = int(round((y1 - y0) / STEP)) + 1
    bm = bmesh.new()
    hit = 0
    grid = []
    for j in range(ny):
        row = []
        for i in range(nx):
            x = x0 + (x1 - x0) * i / (nx - 1)
            y = y0 + (y1 - y0) * j / (ny - 1)
            z = GROUND_Z
            if bvh:
                loc, nrm, idx, d = bvh.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1)))
                if loc is not None:
                    z = loc.z
                    hit += 1
            row.append(bm.verts.new((x, y, z + 0.03)))
        grid.append(row)
    uvl = bm.loops.layers.uv.new("UV_光照")
    for j in range(ny - 1):
        for i in range(nx - 1):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for lp in f.loops:
                x, y = lp.vert.co.x, lp.vert.co.y
                # 约定 v2：u = (x − xmin)/(xmax − xmin)，v = (y − ymin)/(ymax − ymin)（glTF 的 v）；Blender 的 v 是 1 − v
                lp[uvl].uv = ((x - x0) / (x1 - x0), 1.0 - (y - y0) / (y1 - y0))
    me = bpy.data.meshes.new("地面接光")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("地面接光", me)
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new("地面接光")
    mat.use_nodes = True
    ob.data.materials.append(mat)
    # 地面原网格不渲染（接光面在它上面 3 cm，免得自己挡自己）；别的东西照常挡光
    for o in floors:
        o.hide_render = True
    lap("高度网格", t0)
    log("挡光网格 %d、地面网格 %d、高度网格 %d×%d、打中地面 %d/%d" % (len(meshes), len(floors), nx, ny, hit, nx * ny))

    t0 = time.time()
    img = bpy.data.images.new("ground_光照", RES, RES, float_buffer=True, alpha=False)
    n = mat.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = img
    mat.node_tree.nodes.active = n
    sc.cycles.samples = SAMPLES
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 4
    sc.render.bake.margin = 4
    sc.render.bake.use_pass_direct = True
    sc.render.bake.use_pass_indirect = True
    sc.render.bake.use_pass_color = False
    sc.render.bake.use_clear = True
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    ob.select_set(True)
    vl.objects.active = ob
    rb = bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=4, use_clear=True)
    lap("烘光照", t0)
    log("烘：%s，图 %s" % (rb, tuple(img.size)))

    t0 = time.time()
    try:
        dimg = denoise(img)
        den_ok = True
    except Exception as e:  # noqa: BLE001
        log("降噪失败：%s" % e)
        dimg, den_ok = img, False
    w, h = dimg.size[0], dimg.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    dimg.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    stats = {"mean": float(px[:, :3].mean()), "p50": float(np.percentile(px[:, :3], 50)),
             "p99": float(np.percentile(px[:, :3], 99)), "max": float(px[:, :3].max()),
             "clip_frac": float((px[:, :3].max(1) > SCALE).mean())}
    png = os.path.join(OUTD, "ground.d.png")
    exr = os.path.join(OUTD, "ground.d.exr")
    save_png(px, w, h, png)
    dimg.filepath_raw = exr
    dimg.file_format = "OPEN_EXR"
    dimg.save()
    lap("降噪存图", t0)
    rec = {"kind": "ground", "device": dev, "res": RES, "samples": SAMPLES, "bounds": BOUNDS, "step_m": STEP,
           "grid": [nx, ny], "floor_hits": hit, "floors": len(floors), "occluders": len(meshes),
           "pkgs": [os.path.basename(p) for p in PKGS if p], "shadow_transparent_mats": len(shaded),
           "stats": stats, "denoised": den_ok, "png": png, "exr": exr, "seconds": T,
           "total_s": round(time.time() - t_all, 1), "scale": SCALE, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(OUTD, "记录.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    log("完：%s" % json.dumps({k: rec[k] for k in ("seconds", "total_s", "stats", "floor_hits")}, ensure_ascii=False))


try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(3)

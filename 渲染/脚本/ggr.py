# -*- coding: utf-8 -*-
"""
ggr.py —— 梦想城堡别墅 · 合装出图公用库（Blender 里用）

一个镜头只载它要的块：load_blocks(["SHELL_A", "SITE_A", ...]) 从 ROOT/blender/out/<代码>.blend 追加（append）
各块的顶层集合进当前场景（模块 .blend 只读，不存回去）。灯光、色彩、采样照 00-设计/研究/渲染/render_preset.py。

    import ggr
    ggr.new_scene()
    ggr.load_blocks(["SHELL_A", "SHELL_B", "SITE_A", "FTN"])
    ggr.sky("晴天正午_少云")
    cam = ggr.camera_from(pos, target, lens=35, fstop=11)
    p = ggr.preset("exterior_day", res=(1920, 1080), time_limit=300)
    ggr.dress(water=True)            # 不完美材质、叶片透光、玻璃不挡光、喷泉水
    rec = ggr.render(png_path, label="C01")
"""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

ROOT = os.environ.get("CASTLE_ROOT") or (os.environ.get("CASTLE_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
OUT_DIR = os.path.join(ROOT, "blender", "out")
REND = os.path.join(ROOT, "渲染")
for _p in (os.path.join(ROOT, "blender", "lib"), os.path.join(ROOT, "00-设计", "研究", "渲染")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import render_preset as rp  # noqa: E402

SKIP_COLL = ("glTF_not_exported", "_构件临时", "_外壳预览", "_素材库")
HIDE_COLL = ("碰撞",)
LOADED = {}


def log(msg):
    print("[ggr %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


# ----------------------------------------------------------------------------- 场景和块
def new_scene():
    """清成空场景（米制、AgX），删掉工厂场景的方块、相机、灯。"""
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.view_settings.view_transform = "AgX"
    sc.render.fps = 24
    sc.frame_start, sc.frame_end, sc.frame_current = 1, 48, 12
    return sc


def block_path(code):
    return os.path.join(OUT_DIR, code + ".blend")


def _scene_defaults(sc):
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.view_settings.view_transform = "AgX"
    sc.render.fps = 24
    sc.frame_start, sc.frame_end, sc.frame_current = 1, 48, 12


def load_blocks(codes, hide=(), base="auto"):
    """载块：最大的那块直接打开当底场景（追加 3 万多个物体的块是平方级的慢：SITE_A 追加 4 分钟没完，打开只要 2.4 秒），
    其余块追加它们的顶层集合。模块 .blend 只读：本库不往底场景的路径存盘（splat_views 只存到 渲染/ 下自己的路径）。
    返回 {代码: {集合, 物体数, 用时}}。跳过 glTF_not_exported、_构件临时；名字带「碰撞」的集合不渲染；hide 里的集合名（前缀）也不渲染。"""
    codes = [c for c in codes]
    res = {}
    if base == "auto":
        # 按物体数挑底场景：文件大小不准，FTN 39 MB 只有 1576 个物体，SITE_A 28 MB 有 3.4 万个。
        # 只读名字表数物体，不载数据，几十毫秒。
        ex = [c for c in codes if os.path.exists(block_path(c))]
        counts = {}
        for c in ex:
            with bpy.data.libraries.load(block_path(c), link=False) as (src, dst):
                counts[c] = len(src.objects)
        base = max(ex, key=lambda c: counts[c]) if ex else None
        log("各块物体数 %s，底场景取 %s" % (counts, base))
    if base:
        t0 = time.time()
        bpy.ops.wm.open_mainfile(filepath=block_path(base), load_ui=False)
        sc = bpy.context.scene
        _scene_defaults(sc)
        for o in list(sc.objects):
            if o.type == "CAMERA":
                bpy.data.objects.remove(o, do_unlink=True)
        allc = list(sc.collection.children_recursive)
        for c in allc:
            if any(s in c.name for s in SKIP_COLL + HIDE_COLL) or any(c.name.startswith(h) for h in hide):
                c.hide_render = True
        roots = [c for c in sc.collection.children if not c.hide_render]
        n = len({o.name for c in roots for o in c.all_objects})
        res[base] = {"collections": [c.name for c in roots], "objects": n, "seconds": round(time.time() - t0, 1),
                     "mtime": os.path.getmtime(block_path(base)), "opened_as_base": True}
        LOADED[base] = res[base]
        log("底场景 %s：%d 个物体，顶层集合 %s，%.1f 秒" % (base, n, [c.name for c in roots], time.time() - t0))
        codes.remove(base)
    sc = bpy.context.scene
    for code in codes:
        p = block_path(code)
        if not os.path.exists(p):
            log("警告：块 %s 没有 .blend，跳过" % code)
            res[code] = {"missing": True}
            continue
        t0 = time.time()
        with bpy.data.libraries.load(p, link=False) as (src, dst):
            dst.collections = [n for n in src.collections if not any(s in n for s in SKIP_COLL)]
        got = [c for c in dst.collections if c is not None]
        kids = set()
        for c in got:
            for ch in c.children_recursive:
                kids.add(ch.name)
        roots = [c for c in got if c.name not in kids]
        for c in roots:
            if c.name not in [x.name for x in sc.collection.children]:
                sc.collection.children.link(c)
        for c in got:
            if any(h in c.name for h in HIDE_COLL) or any(c.name.startswith(h) for h in hide):
                c.hide_render = True
        n = len({o.name for c in roots for o in c.all_objects})
        res[code] = {"collections": [c.name for c in roots], "objects": n, "seconds": round(time.time() - t0, 1),
                     "mtime": os.path.getmtime(p)}
        LOADED[code] = res[code]
        log("载入块 %s：%d 个物体，顶层集合 %s，%.1f 秒" % (code, n, [c.name for c in roots], time.time() - t0))
    fix_images()
    return res


def fix_images():
    """追加后贴图相对路径对不上时，按 blender/out/ 重新找；返回还缺的贴图名。"""
    fixed, miss = 0, []
    for im in bpy.data.images:
        if im.source not in ("FILE", "TILED") or im.packed_file or not im.filepath:
            continue
        if os.path.exists(bpy.path.abspath(im.filepath)):
            continue
        fp = im.filepath
        cand = os.path.normpath(os.path.join(OUT_DIR, fp[2:])) if fp.startswith("//") else None
        if cand and os.path.exists(cand):
            im.filepath = cand
            fixed += 1
        else:
            miss.append(im.name)
    if fixed or miss:
        log("贴图路径：改了 %d 张，还缺 %d 张 %s" % (fixed, len(miss), miss[:6]))
    return miss


# ----------------------------------------------------------------------------- 天空、相机
def sky(name="晴天正午_少云", strength=None, rotation_deg=None):
    import mat
    w = mat.world(name, strength=strength, rotation_deg=rotation_deg)
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 4096
    return w


def sky_split(view="晴天正午_少云", light="晴天上午_柔和", view_rot=None, light_rot=None,
              tint=(1.0, 0.89, 0.78), light_strength=1.1):
    """相机直接看到的天用 view（有云好看），照明和反射用 light（太阳角合适），照明再乘暖色 tint（约 5300 K 对 6500 K）。
    rot 不给按 catalog（太阳落到 catalog 的方位）；方位角 = 未转方位 + rot。"""
    import mat
    cat = json.load(open(os.path.join(mat.HDRI_DIR, "catalog.json"), encoding="utf-8"))
    items = {h["name"]: h for h in cat["hdris"]}
    w = bpy.data.worlds.new("渲染_天空分开")
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")

    def env(h, rot, strength, col=None):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value[2] = math.radians(h.get("rotation_deg", 0.0) if rot is None else rot)
        tx = nt.nodes.new("ShaderNodeTexEnvironment")
        tx.image = bpy.data.images.load(os.path.join(mat.HDRI_DIR, h["file_4k"]), check_existing=True)
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = strength
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        if col:
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
            mx.inputs[0].default_value = 1.0
            nt.links.new(tx.outputs["Color"], mx.inputs[6])
            mx.inputs[7].default_value = (col[0], col[1], col[2], 1.0)
            nt.links.new(mx.outputs[2], bg.inputs["Color"])
        else:
            nt.links.new(tx.outputs["Color"], bg.inputs["Color"])
        return bg
    hv, hl = items[view], items[light]
    bv = env(hv, view_rot, hv.get("strength", 1.0))
    bl = env(hl, light_rot, hl.get("strength", 1.0) * light_strength, tint)
    ms = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], ms.inputs[0])
    nt.links.new(bl.outputs["Background"], ms.inputs[1])
    nt.links.new(bv.outputs["Background"], ms.inputs[2])
    nt.links.new(ms.outputs["Shader"], out.inputs["Surface"])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = 4096
    bpy.context.scene.world = w
    rot = hl.get("rotation_deg", 0.0) if light_rot is None else light_rot
    az = (hl.get("sun_azimuth_unrotated_deg", 0.0) + rot) % 360
    log("天空分开：看得见的 %s，照明 %s（太阳高 %.1f°、方位约 %.0f°，乘暖色 %s）" % (
        view, light, hl.get("sun_elevation_deg", 0), az, tint))
    return w


def hide_near(cam_xy, radius=22.0, max_dim=1.5):
    """近处草丛出画：相机水平距离 radius 内、尺寸 <max_dim、材质全是草类的小物体不渲染（只改本场景副本）。返回个数。"""
    n = 0
    cx, cy = cam_xy
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render or not o.material_slots:
            continue
        if not all(s.material and any(w in s.material.name for w in GRASS_WORDS) for s in o.material_slots):
            continue
        if max(o.dimensions) >= max_dim:
            continue
        p = o.matrix_world.translation
        if math.hypot(p.x - cx, p.y - cy) < radius:
            o.hide_render = True
            n += 1
    log("近处草丛出画 %d 个（%.0f m 内）" % (n, radius))
    return n


def camera_from(pos, target, lens=24.0, fstop=8.0, focus=None, level=True, shift_y=None, name="出图相机"):
    """照片相机：俯仰摆平（竖线直），用 shift_y 把原来的俯仰补回来；focus 不给就对焦目标点距离。"""
    sc = bpy.context.scene
    cd = bpy.data.cameras.new(name)
    cd.clip_start = 0.05
    cd.clip_end = 12000.0                         # 远山在 3.5 公里外
    o = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(o)
    pos, target = Vector(pos), Vector(target)
    d = target - pos
    o.location = pos
    pitch = math.atan2(d.z, Vector((d.x, d.y)).length)
    # 原来用 to_track_quat 换欧拉角，正朝南（d.x = 0、d.y < 0）时角度换了个写法，摆平俯仰后就转成朝北了（C22 正好朝南）。直接算。
    o.rotation_euler = (math.radians(90.0) + pitch, 0.0, math.atan2(-d.x, d.y))
    if shift_y is None:
        shift_y = max(-0.35, min(0.35, math.tan(pitch) * lens / 36.0)) if level else 0.0
    rp.camera_photo(o, lens=lens, fstop=fstop, focus=(focus if focus is not None else d.length),
                    level=level, shift_y=shift_y)
    sc.camera = o
    return o


def panorama(pos, heading_deg=0.0):
    """等距柱状全景相机：heading_deg 从北顺时针（项目约定）→ Blender 绕 Z 逆时针取负。"""
    return rp.panorama_camera(pos, yaw_deg=-heading_deg)


def preset(kind="exterior_day", res=None, time_limit=None, **kw):
    return rp.apply(bpy.context.scene, kind=kind, res=res, time_limit=time_limit, **kw)


# ----------------------------------------------------------------------------- 照片级整理
def mesh_objects():
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render]


def dress(water=True, ground_detile=("草坪", "草地", "石材", "砾石", "地砖", "铺地", "石板")):
    """不完美材质 + 叶片透光 + 玻璃不挡光 + 喷泉水。返回各项个数。"""
    objs = mesh_objects()
    # 每种材质组合只留一个代表物体：rp.foliage_translucency 对每个物体取 children_recursive（要扫全场物体），
    # SITE_A 3.4 万物体时是平方级，载入试跑卡在这一步 4 分钟以上。材质是共用的，改代表物体就够了。
    reps, seen = [], set()
    for o in objs:
        key = tuple(s.material.name if s.material else "" for s in o.material_slots)
        if key and key not in seen:
            seen.add(key)
            reps.append(o)
    n_mat = rp.realism_materials(reps, detile_names=ground_detile)
    leaves = rp.foliage_translucency(reps)
    n_glass = rp.glass_no_shadow(objs)
    log("代表物体 %d / %d" % (len(reps), len(objs)))
    w = water_upgrade() if water else {}
    ng = grass_tone()
    log("整理：不完美材质 %d、叶片透光 %d、玻璃不挡光 %d、草地降饱和 %d、水 %s" % (n_mat, len(leaves), n_glass, ng, w))
    return {"realism": n_mat, "leaf_mats": len(leaves), "glass_no_shadow": n_glass, "grass_tone": ng, "water": w}


GRASS_WORDS = ("草坪", "草地", "草丛", "grass", "lawn", "Grass", "Lawn")


def grass_tone(sat=0.8, val=0.9):
    """草地太匀太艳（渲染研究自评）：草类材质底色过一个色相/饱和度节点，饱和度 ×0.8、明度 ×0.9。返回改了几种。"""
    n = 0
    for m in bpy.data.materials:
        if not any(w in m.name for w in GRASS_WORDS) or m.get("ggr_grass") or m.node_tree is None:
            continue
        b, _ = rp._principled(m)
        if b is None:
            continue
        nt = m.node_tree
        bc = b.inputs["Base Color"]
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = sat
        hsv.inputs["Value"].default_value = val
        if bc.is_linked:
            nt.links.new(bc.links[0].from_socket, hsv.inputs["Color"])
        else:
            hsv.inputs["Color"].default_value = bc.default_value
        nt.links.new(hsv.outputs["Color"], bc)
        m["ggr_grass"] = 1
        n += 1
    return n


def add_haze(strength=0.35, start=20.0, depth=380.0, color=(0.74, 0.80, 0.88)):
    """空气薄雾：开雾效通道，合成器开头按距离把画面往天边色拉（天空像素不动）。只给室外用。
    20 m 内不加；90 m 处约 +7%；230 m 外的树林约 +19%。"""
    sc = bpy.context.scene
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    if sc.world:
        ms = sc.world.mist_settings
        ms.start, ms.depth, ms.falloff = start, depth, "LINEAR"
    ng = sc.compositing_node_group
    if ng is None:
        return False
    rl = next((n for n in ng.nodes if n.bl_idname == "CompositorNodeRLayers"), None)
    if rl is None or "Mist" not in rl.outputs:
        log("警告：合成器里没有雾效通道，薄雾跳过")
        return False
    users = [l.to_socket for l in rl.outputs["Image"].links]

    def math(op, v=None):
        for idn in ("ShaderNodeMath", "CompositorNodeMath"):
            try:
                n = ng.nodes.new(idn)
                n.operation = op
                if v is not None:
                    n.inputs[1].default_value = v
                return n
            except RuntimeError:
                continue
        raise RuntimeError("合成器里建不了数学节点")
    # 原来「雾值 <0.999 才加」，400 米外的东西和天空分不开，地上会划出一条线。
    # 改成雾值 0.75 以前照旧，0.75–1（305–400 米）平滑收到 0；天空（=1）仍一点不加。再远靠 远景.py 自己变淡。
    inv = math("MULTIPLY_ADD")
    inv.inputs[1].default_value, inv.inputs[2].default_value = -4.0, 4.0
    ng.links.new(rl.outputs["Mist"], inv.inputs[0])
    lt = math("MINIMUM", 1.0)
    ng.links.new(inv.outputs[0], lt.inputs[0])
    mul = math("MULTIPLY", strength)
    ng.links.new(rl.outputs["Mist"], mul.inputs[0])
    fac = math("MULTIPLY")
    ng.links.new(mul.outputs[0], fac.inputs[0])
    ng.links.new(lt.outputs[0], fac.inputs[1])
    mix = ng.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    ng.links.new(fac.outputs[0], mix.inputs[0])
    ng.links.new(rl.outputs["Image"], mix.inputs[6])
    mix.inputs[7].default_value = (color[0], color[1], color[2], 1.0)
    for u in users:
        ng.links.new(mix.outputs[2], u)
    log("薄雾：%.0f–%.0f m，强度 %.2f" % (start, start + depth, strength))
    return True


def _aerated_water_mat():
    """白色带气泡的喷泉水：玻璃（IOR 1.33）和白色半透光按噪声混合，带竖向细纹，看起来是翻滚的白水。"""
    m = bpy.data.materials.get("渲染_喷泉白水")
    if m:
        return m
    m = bpy.data.materials.new("渲染_喷泉白水")
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    gl = nt.nodes.new("ShaderNodeBsdfPrincipled")
    gl.inputs["Base Color"].default_value = (0.92, 0.96, 1.0, 1)
    gl.inputs["Roughness"].default_value = 0.05
    gl.inputs["IOR"].default_value = 1.33
    gl.inputs["Transmission Weight"].default_value = 1.0
    wh = nt.nodes.new("ShaderNodeBsdfTranslucent")
    wh.inputs["Color"].default_value = (0.9, 0.93, 0.95, 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (18.0, 18.0, 2.5)        # 竖向拉长的噪声 = 竖纹
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 3.0
    ns.inputs["Detail"].default_value = 8.0
    ns.inputs["Roughness"].default_value = 0.65
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.35
    mr.inputs["From Max"].default_value = 0.65
    mr.inputs["To Min"].default_value = 0.25
    mr.inputs["To Max"].default_value = 0.85
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mr2 = nt.nodes.new("ShaderNodeMapRange")                  # 边上更透：按噪声再挖掉一点
    mr2.inputs["From Min"].default_value = 0.25
    mr2.inputs["From Max"].default_value = 0.55
    mix2 = nt.nodes.new("ShaderNodeMixShader")
    L = nt.links
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], ns.inputs["Vector"])
    L.new(ns.outputs["Fac"], mr.inputs["Value"])
    L.new(mr.outputs["Result"], mix.inputs[0])
    L.new(gl.outputs["BSDF"], mix.inputs[1])
    L.new(wh.outputs["BSDF"], mix.inputs[2])
    L.new(ns.outputs["Fac"], mr2.inputs["Value"])
    L.new(mr2.outputs["Result"], mix2.inputs[0])
    L.new(tr.outputs["BSDF"], mix2.inputs[1])
    L.new(mix.outputs["Shader"], mix2.inputs[2])
    L.new(mix2.outputs["Shader"], out.inputs["Surface"])
    m["rp_realism"] = 1
    return m


def water_upgrade(fps=24):
    """喷泉的喷水、水弧换成白色翻滚水材质；水珠类按下落速度做两帧位移，开运动模糊拉出水线；顶上加一团薄雾。
    只动当前场景里追加来的副本，不碰 FTN.blend。"""
    sc = bpy.context.scene
    jets, drops = [], []
    for o in sc.objects:
        if o.type != "MESH" or not o.name.startswith("FTN_喷泉"):
            continue
        nm = o.name
        if any(k in nm for k in ("落珠", "水珠", "水花", "溅")):
            drops.append(o)
        elif any(k in nm for k in ("喷水", "水弧", "水柱")):
            jets.append(o)
    if not jets and not drops:
        return {}
    wm = _aerated_water_mat()
    for o in jets:
        for s in o.material_slots:
            s.material = wm
        o.visible_shadow = False
    # 水珠：两帧之间往下落（约 4 m/s）并略向外散，运动模糊拉成水线
    f = sc.frame_current
    for o in drops:
        o.visible_shadow = False
        base = o.location.copy()
        v = Vector((0.0, 0.0, -4.0)) / fps
        o.location = base - v
        o.keyframe_insert("location", frame=f - 1)
        o.location = base + v
        o.keyframe_insert("location", frame=f + 1)
        o.location = base
        o.keyframe_insert("location", frame=f)
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.motion_blur_position = "CENTER"
    # 只给水珠开运动模糊，而且只要位移不要变形：C01 第一版全场开着，3.4 万物体同步 11 分 10 秒、峰值 13.67 GB
    dset = {o.name for o in drops}
    n_off = 0
    for o in sc.objects:
        cy = getattr(o, "cycles", None)
        if cy is None or not hasattr(cy, "use_motion_blur"):
            continue
        on = o.name in dset
        cy.use_motion_blur = on
        if hasattr(cy, "use_deform_motion"):
            cy.use_deform_motion = False
        n_off += (not on)
    log("运动模糊只开水珠 %d 个，关掉 %d 个" % (len(dset), n_off))
    # 薄雾：喷泉顶上一团很淡的体积散射
    fc = None
    for o in jets:
        if "主喷水" in o.name or "中央" in o.name:
            fc = o
            break
    mist = 0
    if fc is not None:
        bb = [fc.matrix_world @ Vector(c) for c in fc.bound_box]
        c = sum(bb, Vector()) / 8.0
        top = max(v.z for v in bb)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(c.x, c.y, top - 1.2), segments=24, ring_count=12)
        s = bpy.context.active_object
        s.name = "渲染_喷泉薄雾"
        s.scale = (2.6, 2.6, 2.2)
        m = bpy.data.materials.new("渲染_薄雾")
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        vs = nt.nodes.new("ShaderNodeVolumePrincipled")
        vs.inputs["Color"].default_value = (1, 1, 1, 1)
        grad = nt.nodes.new("ShaderNodeTexGradient")
        grad.gradient_type = "SPHERICAL"
        tco = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 2.5
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
        mul2 = nt.nodes.new("ShaderNodeMath"); mul2.operation = "MULTIPLY"
        mul2.inputs[1].default_value = 0.06
        nt.links.new(tco.outputs["Object"], grad.inputs["Vector"])
        nt.links.new(tco.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(grad.outputs["Fac"], mul.inputs[0])
        nt.links.new(ns.outputs["Fac"], mul.inputs[1])
        nt.links.new(mul.outputs["Value"], mul2.inputs[0])
        nt.links.new(mul2.outputs["Value"], vs.inputs["Density"])
        nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])
        s.data.materials.append(m)
        s.visible_shadow = False
        mist = 1
        sc.cycles.volume_bounces = 1
    return {"jets": len(jets), "drops": len(drops), "mist": mist}


def far_trees(center=(0.0, 0.0), r0=170.0, r1=260.0, step=11.0, seed=7, ids=None):
    """地平线树林（渲染研究第五节第 6 条）：围一圈大树，只在出图场景里加，链接复制不占内存。
    ids：素材库树的 id 列表；kit.place 读素材清单。返回棵数。"""
    import random
    try:
        import kit
    except Exception as e:  # noqa: BLE001
        log("警告：载不进 kit，跳过远景树林：%s" % e)
        return 0
    man = kit.manifests()
    ids = [i for i in (ids or []) if i in man] or [i for i in man if i.startswith("tree_")][:4]
    if not ids:
        log("警告：素材库里没有 tree_ 开头的树，跳过远景树林")
        return 0
    rnd = random.Random(seed)
    coll = bpy.data.collections.new("渲染_远景树林")
    bpy.context.scene.collection.children.link(coll)
    n = 0
    ang = 0.0
    while ang < 2 * math.pi:
        r = rnd.uniform(r0, r1)
        x, y = center[0] + r * math.cos(ang), center[1] + r * math.sin(ang)
        kit.place(rnd.choice(ids), (x, y, 0.0), rnd.uniform(0, 360), rnd.uniform(1.4, 2.2), coll=coll)
        n += 1
        ang += step / r
    log("远景树林 %d 棵（%s）" % (n, ids))
    return n


# ----------------------------------------------------------------------------- 出图
def render(png, label="", log_json=None):
    os.makedirs(os.path.dirname(png), exist_ok=True)
    rec = rp.render(png, label=label, log_json=log_json or os.path.join(REND, "日志", "出图记录.json"),
                    jpeg_copy=False)
    rec["blocks"] = {k: {"objects": v.get("objects"), "mtime": v.get("mtime")} for k, v in LOADED.items()}
    rec["device"] = bpy.context.scene.cycles.device
    rec["slot_kind"] = os.environ.get("CASTLE_SLOT_KIND")
    return rec

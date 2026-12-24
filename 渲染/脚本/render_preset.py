# -*- coding: utf-8 -*-
"""
render_preset.py —— 梦想城堡别墅 · 照片级出图设置（Blender 5.2 Cycles，Mac M5 Metal）

出图脚本里：
    import sys; sys.path.insert(0, ROOT + "/00-设计/研究/渲染")
    import render_preset as rp
    rp.apply(scene, kind="interior", res=(1920, 1080), time_limit=300)   # 引擎、采样、降噪、色彩、合成一次设好
    rp.camera_photo(cam, lens=24, fstop=5.6, focus=目标物体或距离米)      # 相机：水平、真实焦距光圈
    rp.portals_for_windows([...])                                          # 室内：每个窗洞放门户光
    rp.glass_no_shadow()                                                   # 窗玻璃不挡阳光（少噪点）
    rp.realism_materials(objs, bevel=0.004)                                # 材质不完美：粗糙度起伏、大尺度色差、倒角着色
    rp.foliage_translucency(plant_objs)                                    # 叶片透光
    info = rp.render("…/x.jpg")                                            # 出图并返回用时、采样

kind 取值（每类的数见 PRESETS 和 00-结论.md）：
    exterior_day  室外白天     dusk  黄昏/夜景     interior  室内     panorama  360° 全景（等距柱状 2:1）
    basic         「普通设置」对照（照搬工具库 qa_render 的思路：无门户、无后期、相机俯视），只用来做对比图。

只用 bpy 和标准库；不依赖 mat.py / kit.py，谁都能调用。

【内存规矩】（和画质一样重要）
    正式出图默认 GPU（Metal）：全机同一时刻只许 1 个 GPU 出图进程（run_blender 的 GPU 槽由工具库加），物理占用峰值 ≤13 GB；
    小活和 CPU 退路（环境变量 CASTLE_RENDER_DEVICE=CPU）：≤4 GB。
    apply() 默认就做：Simplify 开、Cycles 贴图上限 2048（全景也是）、关 persistent data；
    render() 出图前估贴图内存、出图后记峰值内存（Blender 自报 + 进程最大常驻），超 4 GB 记 mem_ok=False 并大声警告。
    调用方还要做到：一次只跑一张图；重复素材用链接复制（kit.place/dup 默认就是）；渲完马上退出 Blender（-b 跑脚本，脚本末尾不留）。
    【样板实测】Metal 显卡出图有约 6 GB 固定开销，和分辨率、贴图、树多少都无关：
        GPU 480×270 普通设置物理占用 8.53 GB；全景 1024×512 9.04 GB；全景 4096×2048 12.81 GB。
        CPU 全景 1024×512 物理占用 2.58 GB（Cycles 自报 838 MB）。
        CPU 1080p 照片级：降噪高档 4.79 GB（超）、快档 2.71 GB、不降噪 1.87 GB；限时 240 秒整张 247 秒。
    所以：DEVICE 默认 GPU（上限 13 GB）；CASTLE_RENDER_DEVICE=CPU 时走 CPU + 快档降噪（上限 4 GB）。
    全景 4096×2048 用 CPU 的内存没实测（按上面估 4–6 GB）：第一张全景出图看 出图记录.json 的 footprint_max_gb，
    超了就左右两半分开出（render.use_border + use_crop_to_border），再拼。
"""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

# ----------------------------------------------------------------------------- 每类场景的推荐参数
# threshold：自适应采样噪声阈值；max_samples：上限；time_limit：秒（不含载入，0=不限）
# exposure：档（+1 = 亮一倍）；wb：白平衡色温 K（6500 = 不改）；look：AgX 对比度
# glare/ca/vignette：辉光强度、色差（镜头色散）、暗角强度；0 = 不加
PRESETS = {
    "exterior_day": dict(threshold=0.03, max_samples=512, time_limit=300, exposure=0.0, wb=6500,
                         look="Medium High Contrast", diffuse=4, glossy=4, clamp_ind=10.0,
                         glare=0.04, glare_threshold=1.5, ca=0.004, vignette=0.12, fstop=11.0),
    "dusk": dict(threshold=0.02, max_samples=1024, time_limit=420, exposure=0.5, wb=6500,
                 look="Medium High Contrast", diffuse=6, glossy=4, clamp_ind=5.0,
                 glare=0.10, glare_threshold=1.0, ca=0.004, vignette=0.15, fstop=8.0),
    "interior": dict(threshold=0.02, max_samples=1024, time_limit=360, exposure=0.6, wb=5000,
                     look="Medium High Contrast", diffuse=6, glossy=4, clamp_ind=10.0,
                     glare=0.05, glare_threshold=1.2, ca=0.004, vignette=0.14, fstop=5.6),
    "panorama": dict(threshold=0.03, max_samples=768, time_limit=300, exposure=0.6, wb=5000,
                     look="Medium High Contrast", diffuse=6, glossy=4, clamp_ind=10.0,
                     glare=0.04, glare_threshold=1.2, ca=0.0, vignette=0.0, fstop=0.0),
    # 对照用：常见「一上来就渲」的设置
    "basic": dict(threshold=0.0, max_samples=128, time_limit=0, exposure=0.0, wb=6500,
                  look="Base Contrast", diffuse=4, glossy=4, clamp_ind=10.0,
                  glare=0.0, glare_threshold=1.0, ca=0.0, vignette=0.0, fstop=0.0),
}

def log(msg):
    print("[render_preset %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


# ----------------------------------------------------------------------------- 引擎和显卡
def setup_gpu(scene=None, device=None):
    """出图设备。device 不写按 DEVICE（默认 GPU，环境变量 CASTLE_RENDER_DEVICE=CPU 改 CPU）。
    GPU：Cycles + Metal（只开 GPU，不和 CPU 混算）；CPU：只用 CPU。返回设备名列表。"""
    sc = scene or bpy.context.scene
    sc.render.engine = "CYCLES"
    if (device or DEVICE) == "CPU":
        sc.cycles.device = "CPU"
        return ["CPU"]
    prefs = bpy.context.preferences.addons["cycles"].preferences
    # Linux 上用 OptiX（CASTLE_GPU_KIND=CUDA 可改），Mac 照旧 Metal
    kind = os.environ.get("CASTLE_GPU_KIND") or ("METAL" if sys.platform == "darwin" else "OPTIX")
    prefs.compute_device_type = kind
    prefs.get_devices()
    used = []
    for d in prefs.devices:
        d.use = (d.type == kind)
        if d.use:
            used.append("%s:%s" % (kind, d.name))
    sc.cycles.device = "GPU" if used else "CPU"
    if not used:
        raise RuntimeError("没有 %s 显卡设备" % kind)
    return used


def _set_look(vs, look):
    for nm in ("AgX - " + look, look, "AgX - Base Contrast", "None"):
        try:
            vs.look = nm
            return nm
        except TypeError:
            continue
    return None


def apply(scene=None, kind="interior", res=None, time_limit=None, threshold=None, max_samples=None,
          exposure=None, wb=None, post=True, percent=100, tex_limit=None, device=None):
    """一次设好：引擎、采样、降噪、光线反弹、色彩管理、合成（辉光/色差/暗角）。返回实际用的参数 dict。
    res=(宽, 高)；全景默认 (4096, 2048)，其余默认 (1920, 1080)。其余参数不写就按 PRESETS[kind]。"""
    sc = scene or bpy.context.scene
    p = dict(PRESETS[kind])
    for k, v in (("time_limit", time_limit), ("threshold", threshold), ("max_samples", max_samples),
                 ("exposure", exposure), ("wb", wb)):
        if v is not None:
            p[k] = v
    p["kind"] = kind
    p["devices"] = setup_gpu(sc, device)
    r = sc.render
    r.resolution_x, r.resolution_y = res or ((4096, 2048) if kind == "panorama" else (1920, 1080))
    r.resolution_percentage = percent
    r.film_transparent = False
    cy = sc.cycles
    cy.samples = p["max_samples"]
    cy.use_adaptive_sampling = p["threshold"] > 0
    if p["threshold"] > 0:
        cy.adaptive_threshold = p["threshold"]
        cy.adaptive_min_samples = 0
    # 限时按块算：图比块大（4096 宽的全景 = 2 块）时 Cycles 每块各计一次限时，所以按块数平分。
    # 样板实测：全景限时 420/300 秒时整张都超过 9–11 分钟被强停。
    tile = getattr(cy, "tile_size", 2048) if getattr(cy, "use_auto_tile", True) else max(r.resolution_x, r.resolution_y)
    p["tile_size"] = tile
    pw, ph = r.resolution_x * percent // 100, r.resolution_y * percent // 100
    p["tiles"] = -(-pw // tile) * -(-ph // tile)
    cy.time_limit = float(p["time_limit"]) / p["tiles"]
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "ACCURATE"
    cy.denoising_quality = "HIGH"
    cy.denoising_use_gpu = sc.cycles.device == "GPU"
    if sc.cycles.device == "CPU":
        # 内存：CPU 上 OIDN 高档在 1080p 要多吃约 2.9 GB（实测 4.79 GB 超线），快档 2.71 GB、不降噪 1.87 GB
        cy.denoising_quality = "FAST"
        cy.denoising_prefilter = "FAST"
    cy.use_light_tree = True
    cy.max_bounces = 12
    cy.diffuse_bounces = p["diffuse"]
    cy.glossy_bounces = p["glossy"]
    cy.transmission_bounces = 12
    cy.transparent_max_bounces = 32          # 树叶透明贴图层层叠，少了会出黑块
    cy.volume_bounces = 0
    cy.sample_clamp_direct = 0.0
    cy.sample_clamp_indirect = p["clamp_ind"]
    cy.blur_glossy = 1.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.use_fast_gi = False
    cy.seed = 0
    cy.use_animated_seed = False
    cy.pixel_filter_type = "BLACKMAN_HARRIS"
    cy.filter_width = 1.5
    # 内存：Simplify + 贴图上限 2048（4K 贴图在显存/统一内存里按 4 倍算），关 persistent data（不留上一张的场景）
    r.use_simplify = True
    cy.texture_limit_render = tex_limit or TEX_LIMIT
    if hasattr(cy, "texture_limit"):
        cy.texture_limit = tex_limit or TEX_LIMIT
    r.use_persistent_data = False
    vs = sc.view_settings
    vs.view_transform = "AgX"
    p["look_used"] = _set_look(vs, p["look"])
    vs.exposure = p["exposure"]
    vs.gamma = 1.0
    vs.use_white_balance = abs(p["wb"] - 6500) > 1
    vs.white_balance_temperature = p["wb"]
    vs.white_balance_tint = 10.0              # 5.x 默认值；10 = 不偏绿不偏品
    sc.display_settings.display_device = "sRGB"
    if post and (p["glare"] or p["ca"] or p["vignette"]):
        compositor(sc, glare=p["glare"], glare_threshold=p["glare_threshold"], ca=p["ca"], vignette=p["vignette"])
    else:
        sc.compositing_node_group = None
        r.use_compositing = False
    log("分块 %d 块，每块限时 %.0f 秒" % (p["tiles"], cy.time_limit))
    log("设置 %s：%dx%d 阈值 %s 上限 %d 限时 %ss 曝光 %+.1f 白平衡 %dK look=%s 设备=%s" % (
        kind, r.resolution_x, r.resolution_y, p["threshold"], p["max_samples"], p["time_limit"], p["exposure"],
        p["wb"], p["look_used"], p["devices"]))
    return p


# ----------------------------------------------------------------------------- 合成：辉光、色差、暗角
def _menu(sock, *vals):
    for v in vals:
        try:
            sock.default_value = v
            return v
        except (TypeError, ValueError):
            continue
    return None


def compositor(scene=None, glare=0.05, glare_threshold=1.2, ca=0.004, vignette=0.14):
    """合成器（5.x：scene.compositing_node_group + 组输出）。都在场景线性空间里做，之后才过 AgX。
    glare：Bloom 强度（0.03–0.1，看不出来才对）；ca：镜头色散 0.003–0.006；vignette：边角压暗比例 0.1–0.2。"""
    sc = scene or bpy.context.scene
    ng = bpy.data.node_groups.new("照片级合成", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers"); rl.location = (-900, 0); rl.scene = sc
    cur = rl.outputs["Image"]
    x = -650
    if glare > 0:
        g = N.new("CompositorNodeGlare"); g.location = (x, 0); x += 250
        _menu(g.inputs["Type"], "BLOOM", "Bloom")
        _menu(g.inputs["Quality"], "HIGH", "High")
        g.inputs["Threshold"].default_value = glare_threshold
        g.inputs["Strength"].default_value = glare
        g.inputs["Size"].default_value = 0.6
        L.new(cur, g.inputs["Image"]); cur = g.outputs["Image"]
    if ca > 0:
        ld = N.new("CompositorNodeLensdist"); ld.location = (x, 0); x += 250
        _menu(ld.inputs["Type"], "RADIAL", "Radial")
        ld.inputs["Distortion"].default_value = 0.0
        ld.inputs["Dispersion"].default_value = ca
        ld.inputs["Fit"].default_value = False
        L.new(cur, ld.inputs["Image"]); cur = ld.outputs["Image"]
    if vignette > 0:
        em = N.new("CompositorNodeEllipseMask"); em.location = (x, -350)
        em.inputs["Position"].default_value = (0.5, 0.5)
        em.inputs["Size"].default_value = (0.95, 0.95)
        bl = N.new("CompositorNodeBlur"); bl.location = (x + 220, -350)
        w = sc.render.resolution_x * sc.render.resolution_percentage / 100.0
        bl.inputs["Size"].default_value = (w * 0.22, w * 0.22)
        _menu(bl.inputs["Type"], "FAST_GAUSS", "Fast Gaussian", "GAUSS")
        L.new(em.outputs["Mask"], bl.inputs["Image"])
        dark = N.new("ShaderNodeMix"); dark.location = (x + 250, 0)          # 整体压暗 vignette
        dark.data_type = "RGBA"; dark.blend_type = "MULTIPLY"
        dark.inputs[0].default_value = vignette
        dark.inputs[7].default_value = (0, 0, 0, 1)
        L.new(cur, dark.inputs[6])
        mix = N.new("ShaderNodeMix"); mix.location = (x + 500, 0)            # 中间用原图，边角用压暗版
        mix.data_type = "RGBA"; mix.blend_type = "MIX"
        L.new(bl.outputs["Image"], mix.inputs[0])
        L.new(dark.outputs[2], mix.inputs[6])
        L.new(cur, mix.inputs[7])
        cur = mix.outputs[2]
        x += 750
    out = N.new("NodeGroupOutput"); out.location = (x, 0)
    L.new(cur, out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
    return ng


# ----------------------------------------------------------------------------- 相机
def camera_photo(cam, lens=24.0, fstop=5.6, focus=None, level=True, shift_y=0.0, sensor=36.0):
    """照片相机：全画幅 36 mm、真实焦距；level=True 把俯仰摆平（竖线不汇聚，构图用 shift_y 上下移）；
    fstop>0 开景深，focus = 物体（对焦它）或距离（米）。室内 20–28 mm f/5.6–8，外景 24–50 mm f/8–11。"""
    cd = cam.data
    cd.type = "PERSP"
    cd.lens = lens
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = sensor
    cd.shift_y = shift_y
    if level:
        e = cam.rotation_euler.copy()
        cam.rotation_euler = (math.radians(90.0), 0.0, e.z)
    cd.dof.use_dof = fstop > 0
    if fstop > 0:
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 7
        if isinstance(focus, bpy.types.Object):
            cd.dof.focus_object = focus
        elif focus is not None:
            cd.dof.focus_distance = float(focus)
    return cam


def panorama_camera(loc, yaw_deg=0.0, name="全景相机"):
    """360° 全景相机：等距柱状（2:1），离地 1.5–1.6 m，俯仰必须水平。yaw_deg = 画面正中朝向（0 = 看向 +Y/北）。"""
    cd = bpy.data.cameras.new(name)
    cd.type = "PANO"
    cd.panorama_type = "EQUIRECTANGULAR"
    cd.clip_start = 0.05
    cd.clip_end = 12000.0                        # 远山在 3.5 公里外
    o = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector(loc)
    o.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
    bpy.context.scene.camera = o
    return o


# ----------------------------------------------------------------------------- 天空
def world_hdri(path, strength=1.0, rotation_deg=0.0, map_res=4096):
    """HDRI 天光（Cycles 用 4K）。太阳就在 HDRI 里：不要再加太阳灯（双太阳）。返回 world。"""
    w = bpy.data.worlds.new("照片级_HDRI")
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    env.image = bpy.data.images.load(path, check_existing=True)
    mp.inputs["Rotation"].default_value[2] = math.radians(rotation_deg)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    w.cycles.sampling_method = "MANUAL"
    w.cycles.sample_map_resolution = map_res      # 太阳小而亮：重要性图要细，阴影才干净
    bpy.context.scene.world = w
    return w


def world_sky(sun_elevation_deg=8.0, sun_azimuth_deg=245.0, strength=1.0, sun_intensity=1.0, air=1.0, aerosol=1.0):
    """物理天空（5.x Multiple Scattering，最准），黄昏晨曦想要精确太阳角时用。
    方位角按项目约定：从北(+Y)顺时针量到东(+X)。返回 world。"""
    w = bpy.data.worlds.new("照片级_物理天空")
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(sun_elevation_deg)
    # Blender 天空的 sun_rotation 从 +Y 起逆时针；项目方位角是顺时针
    sky.sun_rotation = math.radians(-sun_azimuth_deg) % (2 * math.pi)
    sky.sun_intensity = sun_intensity
    sky.air_density = air
    sky.aerosol_density = aerosol
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bpy.context.scene.world = w
    return w


# ----------------------------------------------------------------------------- 室内光
def portal(center, normal_in, width, height, name="门户"):
    """窗洞门户光：面光开 Portal，大小 = 洞口，朝向屋里（normal_in 是指向屋里的水平向量）。不加光，只帮 Cycles 找窗。"""
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = width
    ld.size_y = height
    ld.cycles.is_portal = True
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector(center)
    n = Vector(normal_in).normalized()
    o.rotation_euler = n.to_track_quat("-Z", "Y").to_euler()   # 面光沿自身 -Z 发光；自身 Y = 竖直（size_y 是洞高）
    return o


def portals_for_windows(openings):
    """openings：[{center:(x,y,z), normal_in:(nx,ny,0), width, height}, ...]，每个窗洞一个门户。"""
    return [portal(o["center"], o["normal_in"], o["width"], o["height"], name="门户_%d" % i)
            for i, o in enumerate(openings)]


def area_fill(loc, target, size=1.2, power_w=40.0, kelvin=5500, name="补光"):
    """柔光补光（面光，看不见、不进反射），只在暗角用，功率 20–80 W。"""
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "DISK"
    ld.size = size
    ld.energy = power_w
    ld.use_temperature = True
    ld.temperature = kelvin
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector(loc)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    o.visible_glossy = False
    return o


def lamp_light(loc, power_w=40.0, kelvin=2700, radius=0.06, name="灯泡"):
    """灯具里的真灯泡（点光，半径 ≥5 cm 防萤火虫），色温用 5.x 灯的黑体温度。"""
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = power_w
    ld.shadow_soft_size = radius
    ld.use_temperature = True
    ld.temperature = kelvin
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = Vector(loc)
    return o


# ----------------------------------------------------------------------------- 材质：玻璃、不完美、倒角、去重复、叶片透光
def _principled(m):
    if m is None or m.node_tree is None:
        return None, None
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    o = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or \
        next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    return b, o


def _is_glassy(m):
    b, _ = _principled(m)
    if b is None:
        return False
    tw = b.inputs["Transmission Weight"]
    return (not tw.is_linked) and tw.default_value > 0.5


def glass_no_shadow(objs=None):
    """透射材质（玻璃、水）的物体关掉「投影」：相机照样看得见、照样反射，阳光直接穿过去，不出焦散噪点。返回个数。"""
    n = 0
    for o in (objs or bpy.context.scene.objects):
        if o.type != "MESH":
            continue
        ms = [s.material for s in o.material_slots if s.material]
        if ms and all(_is_glassy(m) for m in ms):
            o.visible_shadow = False
            n += 1
    return n


def _noise(nt, scale, detail=3.0, coord="Object", loc=(-1400, -700)):
    tc = next((n for n in nt.nodes if n.type == "TEX_COORD" and n.label == "rp坐标"), None)
    if tc is None:
        tc = nt.nodes.new("ShaderNodeTexCoord"); tc.label = "rp坐标"; tc.location = (loc[0] - 250, loc[1])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.location = loc
    ns.inputs["Scale"].default_value = scale
    ns.inputs["Detail"].default_value = detail
    ns.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs[coord], ns.inputs["Vector"])
    return ns


def _maprange(nt, src, lo, hi, loc):
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.location = loc
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 0.7
    mr.inputs["To Min"].default_value = lo
    mr.inputs["To Max"].default_value = hi
    mr.clamp = True
    nt.links.new(src, mr.inputs["Value"])
    return mr


def _skip_realism(m, b):
    if b is None:
        return True
    if b.inputs["Transmission Weight"].default_value > 0.5 and not b.inputs["Transmission Weight"].is_linked:
        return True                                   # 玻璃、水
    if b.inputs["Emission Strength"].default_value > 0.0 and (
            b.inputs["Emission Color"].is_linked or max(b.inputs["Emission Color"].default_value[:3]) > 0):
        return True                                   # 灯罩
    return bool(m.get("rp_realism"))


ALBEDO_CAP = 0.8


def realism_material(m, rough_var=0.25, macro_var=0.07, bevel=0.0, detile=False):
    """给一个材质加「不完美」（只加一次）：
    rough_var  粗糙度按 30 cm 级噪声上下浮动 ±rough_var（指纹、磨损、擦痕的感觉）；
    macro_var  颜色按 3–4 m 级大噪声明暗浮动 ±macro_var（打破贴图重复、像真材料的批次色差）；
    bevel      倒角着色半径（米，0.003–0.006），没做几何倒角的硬边也有一条高光；
    detile     True 时颜色和粗糙度贴图再按旋转 37°、缩放 0.81 的第二套坐标采一次，按噪声混合（大面积地面用）。"""
    b, out = _principled(m)
    if _skip_realism(m, b):
        return False
    nt, L = m.node_tree, m.node_tree.links
    # 0) 反照率上限 0.8：真实漆面反射不到 80%，纯白墙会让室内反弹光偏多、噪点多
    bc0 = b.inputs["Base Color"]
    if not bc0.is_linked:
        c = list(bc0.default_value)
        mx = max(c[:3])
        if mx > ALBEDO_CAP:
            bc0.default_value = (c[0] * ALBEDO_CAP / mx, c[1] * ALBEDO_CAP / mx, c[2] * ALBEDO_CAP / mx, c[3])
    # 草地：高光整个关掉（Specular IOR Level=0 连掠射角的菲涅尔反射也没了）。
    # 样板实测：只压到 0.2 时，远处草坪掠射角反射天空，一片灰白像水面；真草坪是叶片堆，基本只有漫反射
    low = m.name.lower()
    if any(w in low for w in ("草坪", "草地", "grass", "lawn")):
        b.inputs["Specular IOR Level"].default_value = 0.0
    if detile:
        _detile(nt)
    # 1) 粗糙度起伏
    if rough_var > 0:
        ns = _noise(nt, 3.0, 4.0, loc=(-1400, -700))
        ri = b.inputs["Roughness"]
        if ri.is_linked:
            src = ri.links[0].from_socket
            mr = _maprange(nt, ns.outputs["Fac"], 1.0 - rough_var, 1.0 + rough_var, (-1150, -700))
            mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.use_clamp = True
            mul.location = (-150, -100)
            L.new(src, mul.inputs[0]); L.new(mr.outputs["Result"], mul.inputs[1])
            L.new(mul.outputs["Value"], ri)
        else:
            v = ri.default_value
            mr = _maprange(nt, ns.outputs["Fac"], max(0.0, v * (1 - rough_var)), min(1.0, v * (1 + rough_var) + 0.03),
                           (-1150, -700))
            L.new(mr.outputs["Result"], ri)
    # 2) 大尺度色差
    if macro_var > 0:
        ns2 = _noise(nt, 0.28, 2.0, loc=(-1400, -1000))
        mr2 = _maprange(nt, ns2.outputs["Fac"], 1.0 - macro_var, 1.0 + macro_var * 0.5, (-1150, -1000))
        bc = b.inputs["Base Color"]
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.location = (-150, 300)
        mix.inputs[0].default_value = 1.0
        if bc.is_linked:
            L.new(bc.links[0].from_socket, mix.inputs[6])
        else:
            mix.inputs[6].default_value = bc.default_value
        L.new(mr2.outputs["Result"], mix.inputs[7])
        L.new(mix.outputs[2], bc)
    # 3) 倒角着色
    if bevel > 0:
        bv = nt.nodes.new("ShaderNodeBevel"); bv.location = (-150, -400)
        bv.samples = 4
        bv.inputs["Radius"].default_value = bevel
        ni = b.inputs["Normal"]
        if ni.is_linked:
            L.new(ni.links[0].from_socket, bv.inputs["Normal"])
        L.new(bv.outputs["Normal"], ni)
    m["rp_realism"] = 1
    return True


def _detile(nt):
    """颜色、粗糙度贴图：第二套坐标（转 37°、缩 0.81、错开）再采一次，按 1/7 m 级噪声混合，消掉一眼能看出的重复。"""
    texs = [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.inputs["Vector"].is_linked
            and n.image is not None and n.image.colorspace_settings.name == "sRGB"]
    texs += [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.inputs["Vector"].is_linked
             and n.label in ("粗糙度",)]
    if not texs:
        return
    src_vec = texs[0].inputs["Vector"].links[0].from_socket
    mp2 = nt.nodes.new("ShaderNodeMapping"); mp2.location = (-1150, 600)
    mp2.inputs["Rotation"].default_value[2] = math.radians(37.0)
    mp2.inputs["Scale"].default_value = (0.81, 0.81, 1.0)
    mp2.inputs["Location"].default_value = (0.37, 0.61, 0.0)
    nt.links.new(src_vec, mp2.inputs["Vector"])
    ns = _noise(nt, 0.6, 2.0, coord="UV", loc=(-1400, 900))
    mr = _maprange(nt, ns.outputs["Fac"], 0.0, 1.0, (-1150, 900))
    mr.inputs["From Min"].default_value = 0.42
    mr.inputs["From Max"].default_value = 0.58
    for t in texs:
        t2 = nt.nodes.new("ShaderNodeTexImage"); t2.image = t.image; t2.location = (t.location.x, t.location.y + 120)
        t2.interpolation = t.interpolation
        nt.links.new(mp2.outputs["Vector"], t2.inputs["Vector"])
        users = [l.to_socket for l in t.outputs["Color"].links]
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MIX"
        mix.location = (t.location.x + 250, t.location.y)
        nt.links.new(mr.outputs["Result"], mix.inputs[0])
        nt.links.new(t.outputs["Color"], mix.inputs[6])
        nt.links.new(t2.outputs["Color"], mix.inputs[7])
        for u in users:
            nt.links.new(mix.outputs[2], u)


SOFT_WORDS = ("fabric", "cloth", "velvet", "linen", "cushion", "pillow", "rug", "carpet", "布", "绒", "毯", "leaf",
              "leaves", "foliage", "grass", "叶", "草", "flower", "petal", "bark", "树皮")


def realism_materials(objs=None, rough_var=0.25, macro_var=0.07, bevel=0.004, detile_names=(), no_bevel_names=()):
    """对一批物体的材质加不完美。布料、植物、地毯不加倒角着色；detile_names 里的材质名（前缀匹配）做去重复。返回处理个数。"""
    seen, n = set(), 0
    for o in (objs or bpy.context.scene.objects):
        if o.type != "MESH":
            continue
        for s in o.material_slots:
            m = s.material
            if m is None or m.name in seen:
                continue
            seen.add(m.name)
            low = m.name.lower()
            soft = any(w in low for w in SOFT_WORDS) or m.get("castle_cat") == "布料皮革" or \
                any(m.name.startswith(x) for x in no_bevel_names)
            dt = any(m.name.startswith(x) for x in detile_names)
            if realism_material(m, rough_var, macro_var, 0.0 if soft else bevel, dt):
                n += 1
    return n


LEAF_WORDS = ("leaf", "leaves", "foliage", "petal", "flower", "grass", "needle", "frond", "叶", "花", "草", "blossom",
              "plant", "ivy", "monstera", "fern", "hedge", "bush", "boxwood")
NOT_LEAF = ("bark", "trunk", "wood", "pot", "soil", "dirt", "stem", "branch", "树皮", "盆", "土")


def foliage_translucency(objs, amount=0.3):
    """叶片双面透光：Principled 和半透明 BSDF 按 amount 混合；有透明贴图的保留镂空。
    只动名字像叶子、或带透明通道的材质；树皮、花盆不动。返回处理的材质名列表。"""
    done = []
    for o in objs:
        for oo in [o] + list(o.children_recursive):
            if oo.type != "MESH":
                continue
            for s in oo.material_slots:
                m = s.material
                if m is None or m.get("rp_leaf") or m.name in done:
                    continue
                b, out = _principled(m)
                if b is None or out is None:
                    continue
                low = m.name.lower()
                alpha = b.inputs["Alpha"]
                leafy = (any(w in low for w in LEAF_WORDS) or alpha.is_linked) and not any(w in low for w in NOT_LEAF)
                if not leafy:
                    continue
                nt, L = m.node_tree, m.node_tree.links
                tr = nt.nodes.new("ShaderNodeBsdfTranslucent"); tr.location = (b.location.x, b.location.y - 700)
                bc = b.inputs["Base Color"]
                if bc.is_linked:
                    # 透过叶子的光更黄绿更亮一点
                    hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.location = (b.location.x - 250, b.location.y - 700)
                    hsv.inputs["Hue"].default_value = 0.52
                    hsv.inputs["Saturation"].default_value = 1.15
                    hsv.inputs["Value"].default_value = 1.25
                    L.new(bc.links[0].from_socket, hsv.inputs["Color"])
                    L.new(hsv.outputs["Color"], tr.inputs["Color"])
                else:
                    tr.inputs["Color"].default_value = bc.default_value
                if b.inputs["Normal"].is_linked:
                    L.new(b.inputs["Normal"].links[0].from_socket, tr.inputs["Normal"])
                mx = nt.nodes.new("ShaderNodeMixShader"); mx.location = (out.location.x - 200, out.location.y - 150)
                mx.inputs[0].default_value = amount
                L.new(b.outputs["BSDF"], mx.inputs[1])
                L.new(tr.outputs["BSDF"], mx.inputs[2])
                final = mx.outputs["Shader"]
                if alpha.is_linked:
                    tp = nt.nodes.new("ShaderNodeBsdfTransparent"); tp.location = (out.location.x - 200, out.location.y + 150)
                    mx2 = nt.nodes.new("ShaderNodeMixShader"); mx2.location = (out.location.x - 50, out.location.y)
                    L.new(alpha.links[0].from_socket, mx2.inputs[0])
                    L.new(tp.outputs["BSDF"], mx2.inputs[1])
                    L.new(final, mx2.inputs[2])
                    final = mx2.outputs["Shader"]
                L.new(final, out.inputs["Surface"])
                m["rp_leaf"] = 1
                done.append(m.name)
    return done


# ----------------------------------------------------------------------------- 出图
_T = {}
DEVICE = os.environ.get("CASTLE_RENDER_DEVICE", "GPU").upper()   # 出图设备：默认 GPU；CPU 是退路（见文件头）
MEM_BUDGET = {"GPU": 13.0, "CPU": 4.0}                         # 物理占用峰值上限（GB）
if sys.platform.startswith("linux"):                            # 上限看作业的内存上限
    MEM_BUDGET = {"GPU": float(os.environ.get("CASTLE_MEM_BUDGET_GB", "40")), "CPU": 40.0}
MEM_BUDGET_GB = MEM_BUDGET.get(DEVICE, 4.0)
TEX_LIMIT = "2048"       # Cycles 贴图上限（Simplify）


def _mark(name):
    def h(*a):
        _T[name] = time.time()
    h.__name__ = "rp_mark_" + name
    return h


def _png_text(path):
    """读 PNG 里的文字块（Blender 把 Cycles 的采样数、同步/渲染用时写在这里）。"""
    import struct
    import zlib
    out = {}
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return out
    i = 8
    while i + 8 <= len(data):
        n, typ = struct.unpack(">I4s", data[i:i + 8])
        body = data[i + 8:i + 8 + n]
        if typ == b"tEXt":
            k, _, v = body.partition(b"\0")
            out[k.decode("latin-1")] = v.decode("latin-1", "replace")
        elif typ == b"zTXt":
            k, _, v = body.partition(b"\0")
            out[k.decode("latin-1")] = zlib.decompress(v[1:]).decode("latin-1", "replace")
        elif typ == b"iTXt":
            k, _, rest = body.partition(b"\0")
            comp = rest[0]
            rest = rest[2:]
            _, _, rest = rest.partition(b"\0")
            _, _, txt = rest.partition(b"\0")
            out[k.decode("latin-1")] = (zlib.decompress(txt) if comp else txt).decode("utf-8", "replace")
        elif typ == b"IEND":
            break
        i += 12 + n
    return out


def _others_running():
    """同一时刻别的 Blender（项目 run_blender 槽位）——测时要注明，显卡是共用的。"""
    root = os.environ.get("CASTLE_ROOT")
    res = []
    if not root:
        return res
    d = os.path.join(root, "blender", ".locks")
    try:
        for s in sorted(os.listdir(d)):
            f = os.path.join(d, s, "owner.json")
            if os.path.isfile(f):
                o = json.load(open(f, encoding="utf-8"))
                if o.get("pid") != os.getppid():
                    res.append("%s:%s" % (s, os.path.basename(str(o.get("script")))))
    except OSError:
        pass
    return res


def footprint_gb():
    """本进程的物理占用（活动监视器里的「内存」，含 Metal 统一内存）：(当前, 一生最大)，单位 GB。
    macOS 的 proc_pid_rusage(自己的 pid, RUSAGE_INFO_V4)；取不到返回 (None, None)。
    Linux 读 /proc/self/status 的 VmRSS / VmHWM（不含显卡驱动另分的内存，那块看 nvidia-smi）。"""
    if sys.platform.startswith("linux"):
        try:
            st = {}
            for ln in open("/proc/self/status"):
                k, _, v = ln.partition(":")
                st[k] = v.strip()
            kb = lambda s: float(s.split()[0]) / 1024.0 ** 2  # noqa: E731
            return kb(st["VmRSS"]), kb(st["VmHWM"])
        except Exception:
            return None, None
    try:
        import ctypes
        lib = ctypes.CDLL("/usr/lib/libproc.dylib")
        buf = (ctypes.c_uint64 * 80)()
        if lib.proc_pid_rusage(os.getpid(), 4, ctypes.byref(buf)) != 0:
            return None, None
        v = list(buf)[2:]            # 前 16 字节是 uuid
        return v[7] / 1024.0 ** 3, v[28] / 1024.0 ** 3
    except Exception:
        return None, None


def texture_estimate_mb(scene=None):
    """估算 Cycles 要装进内存的贴图（按贴图上限缩小后；8 位图按 4 通道 1 字节、浮点图 4 通道 4 字节）。"""
    sc = scene or bpy.context.scene
    lim = sc.cycles.texture_limit_render if sc.render.use_simplify else "OFF"
    cap = None if lim == "OFF" else int(lim)
    tot = 0.0
    for im in bpy.data.images:
        if im.users == 0 or im.source not in ("FILE", "TILED") or not im.size[0]:
            continue
        w, h = im.size[0], im.size[1]
        if cap and max(w, h) > cap and im.name not in [getattr(getattr(n, "image", None), "name", "") for n in
                                                       (sc.world.node_tree.nodes if sc.world and sc.world.node_tree else [])]:
            k = cap / float(max(w, h))
            w, h = int(w * k), int(h * k)
        tot += w * h * 4 * (4 if im.is_float else 1)
    return tot / 1024.0 ** 2


def render(path, scene=None, log_json=None, label="", jpeg_copy=True):
    """出图存 PNG（path 写 .png；写 .jpg 也先出 PNG 再用 sips 转一份 JPEG）。
    返回 {总秒数, Cycles 同步秒数, 路径追踪秒数, 达到的采样, 同时在跑的别家 Blender…}；log_json 给了就追加一条记录。"""
    sc = scene or bpy.context.scene
    stem, ext = os.path.splitext(path)
    png = stem + ".png"
    st = sc.render.image_settings
    st.file_format = "PNG"
    st.color_depth = "8"
    st.compression = 40
    st.color_mode = "RGB"
    sc.render.use_stamp = False                     # 不往图上印字，只写元数据
    sc.render.use_stamp_render_time = True
    sc.render.use_stamp_memory = True               # 元数据里写 Blender 自报的峰值内存
    tex_mb = texture_estimate_mb(sc)
    if tex_mb > MEM_BUDGET.get(sc.cycles.device, 4.0) * 1024 * 0.25:
        log("警告：贴图估计 %.0f MB，超过内存上限的一半；先降贴图上限或减素材" % tex_mb)
    sc.render.filepath = png
    for nm in ("render_init", "render_pre", "render_post", "render_complete"):
        hl = getattr(bpy.app.handlers, nm)
        for h in [h for h in hl if getattr(h, "__name__", "").startswith("rp_mark_")]:
            hl.remove(h)
        hl.append(_mark(nm))
    _T.clear()
    others = _others_running()
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    import resource
    rss_gb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0 ** 3   # macOS 单位是字节
    if sys.platform.startswith("linux"):                                         # Linux 单位是 KB
        rss_gb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0 ** 2
    fp_now, fp_max = footprint_gb()
    meta = _png_text(png)
    cyc = {k: v for k, v in meta.items() if k.lower().startswith("cycles") or "time" in k.lower()}

    def mget(suffix):
        for k, v in cyc.items():
            if k.endswith(suffix):
                return v
        return None
    jpg = None
    if jpeg_copy and ext.lower() in (".jpg", ".jpeg"):
        import subprocess
        jpg = stem + ".jpg"
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "90", png, "--out", jpg],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rec = dict(label=label, png=png, jpg=jpg, seconds=round(dt, 1), minutes=round(dt / 60.0, 2),
               res=[sc.render.resolution_x * sc.render.resolution_percentage // 100,
                    sc.render.resolution_y * sc.render.resolution_percentage // 100],
               max_samples=sc.cycles.samples,
               threshold=sc.cycles.adaptive_threshold if sc.cycles.use_adaptive_sampling else 0,
               time_limit=sc.cycles.time_limit,
               cycles_samples=mget(".samples"), cycles_sync_time=mget(".synchronization_time"),
               cycles_render_time=mget(".render_time"), cycles_total_time=mget(".total_time"),
               stage_seconds={k: round(v - t0, 1) for k, v in _T.items()},
               tex_limit=sc.cycles.texture_limit_render if sc.render.use_simplify else "OFF",
               texture_estimate_mb=round(tex_mb), blender_peak_mem=meta.get("Memory") or meta.get("PeakMemory"),
               process_max_rss_gb=round(rss_gb, 2),
               footprint_max_gb=round(fp_max, 2) if fp_max else None,
               mem_budget_gb=MEM_BUDGET.get(sc.cycles.device, 4.0),
               mem_ok=(fp_max if fp_max else rss_gb) <= MEM_BUDGET.get(sc.cycles.device, 4.0),
               others_running=others, meta_keys=sorted(cyc)[:30],
               when=time.strftime("%Y-%m-%d %H:%M:%S"))
    log("出图 %s：%.1f 秒；Cycles 采样 %s，同步 %s，追踪 %s；贴图估 %d MB，Blender 自报峰值 %s，进程最大常驻 %.2f GB，"
        "物理占用峰值 %s GB；同时在跑：%s" % (
            os.path.basename(png), dt, rec["cycles_samples"], rec["cycles_sync_time"], rec["cycles_render_time"],
            tex_mb, rec["blender_peak_mem"], rss_gb, rec["footprint_max_gb"], others or "无"))
    if not rec["mem_ok"]:
        log("！！超内存上限：物理占用峰值 %s GB / 常驻 %.2f GB > %.1f GB（%s）。改小贴图上限/分辨率/素材数后重出，这张不算合格" % (
            rec["footprint_max_gb"], rss_gb, rec["mem_budget_gb"], sc.cycles.device))
    if log_json:
        old = []
        if os.path.exists(log_json):
            try:
                old = json.load(open(log_json, encoding="utf-8"))
            except Exception:
                old = []
        old.append(rec)
        with open(log_json + ".tmp", "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False, indent=1)
        os.replace(log_json + ".tmp", log_json)
    return rec

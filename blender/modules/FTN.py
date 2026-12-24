# -*- coding: utf-8 -*-
"""
FTN.py —— 梦想城堡别墅 · 水景 建模脚本（照 _template.py 抄的）

范围：总图 modules[FTN].zones 三块
  1) 前庭巴洛克三层大喷泉（圆心 (0,-46)，水池直径 18 m，水深 0.35，池壁 0.45，顶高 7.0）
  2) 有鱼的大泳池（x -15~15、y 58~72）+ 北侧 30×4×2.2 m 大鱼缸（亚克力上下嵌槽、上口有梁）
     + 东侧触摸浅池（0.3 m 深）+ 西侧泳池小屋 + 1.3 m 玻璃护栏和自闭门 + 鱼缸上方花架
  3) 锦鲤池（椭圆中心 (52,100)、半轴 20×11）：岸边 2 m 卵石浅滩+水草、小岛、两座 8 m 红色拱桥（栏杆 1.05）
三个版本：
  高精版 FTN.blend（finish 存）→ 网页版 FTN.glb（减面到 ≤10 万三角）→ 手机版 FTN-手机.glb（≤2.9 万三角）
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/FTN.py" -- [--quick] [--no-render]
"""
import os
import sys
import json
import math
import re
import random
import types

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import parts    # noqa: E402
import plan     # noqa: E402
import FTN_fountain  # noqa: E402
import FTN_tex       # noqa: E402
import FTN_tank      # noqa: E402
import FTN_garden    # noqa: E402
import FTN_pbr       # noqa: E402
import FTN_lod       # noqa: E402
import FTN_reef      # noqa: E402
import FTN_deco      # noqa: E402
import FTN_v8        # noqa: E402
import FTN_v8b       # noqa: E402

CODE = "FTN"
NAME_ZH = "水景"
RNG = random.Random(20261222)

# ------------------------------------------------------------------ 材质（贴图套：石灰岩_光面、泳池马赛克、鹅卵石、岩石_青苔；其余常数）
M_STONE = "石灰岩_光面"
M_FSTONE = "白大理石"          # 喷泉用带纹理的白大理石
M_MOSAIC = "泳池马赛克"
M_PEBBLE = "鹅卵石"
M_ROCK = "岩石_青苔"
M_GOLD = "金属_金色_亮"
M_W_POOL = "水_泳池"
M_W_POND = "水_鱼池"
M_GLASS = "玻璃_清"


def P(hexc, rough=0.5, **kw):
    return mat.paint(hexc, rough, **kw)


def m_red():
    return P("#A3271B", 0.28, coat=0.6)          # 朱红漆（桥）


def m_wood_dark():
    return P("#5A3B28", 0.6)                     # 桥面深色木


def m_sand():
    return P("#D8CDB4", 0.9)                     # 鱼缸白沙


def m_mud():
    return P("#27382C", 0.95)                    # 锦鲤池深区底泥


def m_basin_floor():
    return P("#6FA8A2", 0.6)                     # 喷泉池底（青绿石，看得见底）


def m_tank_back():
    return P("#24424B", 0.8)                     # 鱼缸后墙深蓝灰


def m_steel():
    return P("#B8BCC0", 0.25, metallic=1.0)      # 不锈钢夹具、扶梯


def m_channel():
    return P("#2C3034", 0.4, metallic=0.6)       # 嵌槽金属压条


def m_white_wood():
    return P("#ECE8DF", 0.45)                    # 花架白漆木


def m_stucco():
    return P("#EFE7D8", 0.85, plaster=True)      # 泳池小屋灰泥墙


def m_leaf():
    return P("#3F6E2C", 0.55)                    # 水草


def m_lily():
    return P("#2F5A22", 0.35)                    # 睡莲叶


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _ripple(m, scale=40.0, strength=0.2, stretch=(1.0, 1.0, 1.0)):
    """给自建材质加细波纹（噪声→凹凸→法线；只影响 Blender 出图，网页按 web_role 换水着色器）。"""
    nt = m.node_tree
    bs = _bsdf(m)
    if bs.inputs["Normal"].is_linked:
        return m
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = 0.01
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bs.inputs["Normal"])
    return m


def own_mat(name, base, rough, trans=0.0, ior=1.33, ripple=None, web_role=None, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    bs = _bsdf(m)
    bs.inputs["Base Color"].default_value = (*base, 1.0)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["IOR"].default_value = ior
    bs.inputs["Transmission Weight"].default_value = trans
    bs.inputs["Alpha"].default_value = alpha
    if ripple:
        _ripple(m, *ripple)
    if web_role:
        m["web_role"] = web_role
    return m


def water_variant(base_name):
    """共享水材质的本块副本 + 细波纹（不改共享材质）。"""
    nm = "FTN_" + base_name + "_细纹"
    m = bpy.data.materials.get(nm)
    if m:
        return m
    m = mat.get(base_name).copy()
    m.name = nm
    try:
        _ripple(m, 18.0, 0.12, (1.0, 1.0, 1.0))
    except Exception as e:  # noqa: BLE001
        kit.warn("水材质加波纹没成：%s" % e)
    return m


def m_foam():      # 白色气泡和溅落
    m = own_mat("FTN_水花", (0.9, 0.94, 0.96), 0.5, 0.0, 1.33, (120.0, 0.5), "water", 0.7)
    bs = _bsdf(m)
    bs.inputs["Emission Color"].default_value = (0.85, 0.93, 1.0, 1.0)
    bs.inputs["Emission Strength"].default_value = 0.22
    return m


def m_grate():
    """水下安全格栅：不锈钢条 + 透明网眼（贴图在脚本里生成，1 m 一张 10×10 格，条宽约 1.6 cm）。"""
    m = bpy.data.materials.get("FTN_安全格栅")
    if m:
        return m
    import numpy as np
    n = 256
    img = bpy.data.images.new("FTN_安全格栅网眼", n, n, alpha=True)
    a = np.zeros((n, n, 4), dtype=np.float32)
    a[..., 0:3] = (0.30, 0.40, 0.36)
    idx = np.arange(n)
    bar = (idx % (n // 10)) < 2
    mask = bar[:, None] | bar[None, :]
    a[..., 3] = 0.0 * mask        # 第七版：格栅不画出来（自然池塘），几何、碰撞、高度不变
    img.pixels.foreach_set(a.ravel())
    img.pack()
    m = bpy.data.materials.new("FTN_安全格栅")
    nt = m.node_tree
    bs = _bsdf(m)
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    tx.interpolation = "Closest"
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"])
    bs.inputs["Metallic"].default_value = 0.85
    bs.inputs["Roughness"].default_value = 0.35
    return m


def m_bar_panel():
    """手机版桥栏杆板：朱红竖杆 + 透明缝（1 m 一张 10 根，杆宽 0.022 m，净缝 0.078 m）。"""
    m = bpy.data.materials.get("FTN_桥竖杆板")
    if m:
        return m
    import numpy as np
    n = 256
    img = bpy.data.images.new("FTN_桥竖杆网眼", n, 64, alpha=True)
    a = np.zeros((64, n, 4), dtype=np.float32)
    a[..., 0:3] = (0.37, 0.03, 0.02)
    col = (np.arange(n) % (n // 10)) < 6
    a[..., 3] = np.where(col[None, :], 1.0, 0.0)
    img.pixels.foreach_set(a.ravel())
    img.pack()
    m = bpy.data.materials.new("FTN_桥竖杆板")
    nt = m.node_tree
    bs = _bsdf(m)
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    tx.interpolation = "Closest"
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tx.outputs["Alpha"], bs.inputs["Alpha"])
    bs.inputs["Roughness"].default_value = 0.3
    return m


def bridge_bar_panels():
    """手机版：每座桥两侧各一片竖杆贴图板，代替一根根竖杆（底杆 0.1 到顶扶手 1.1）。"""
    x = KC[0]
    for tag_zh, y0, y1 in (("一", 89.0, 97.0), ("二", 103.0, 111.0)):
        L = y1 - y0
        S = [L * k / 24 for k in range(25)]
        for sgn in (-1, 1):
            xs = x + sgn * 0.8
            path = [(xs, y0 + t, 0.06 + 0.9 * math.sin(math.pi * t / L) + 0.1) for t in S]
            o = kit.sweep(path, [(-0.006, 0.0), (0.006, 0.0), (0.006, 1.0), (-0.006, 1.0)], mat=m_bar_panel(),
                          name="FTN_拱桥%s_竖杆板_手机" % tag_zh)
            tg(o, role="railing", float_ok=True, label_zh="桥栏杆竖杆（手机版贴图板，缝 0.078 m）")


def m_acrylic():   # 亚克力：近乎不折射（去掉 EEVEE 多层折射的灰边）
    return own_mat("FTN_亚克力", (0.85, 0.95, 0.98), 0.0, 0.0, 1.49, None, "glass", 0.07)


# ------------------------------------------------------------------ 小工具
def set_origin(obj, pivot):
    """把物体原点挪到 pivot（世界坐标），网格不动。"""
    pv = Vector(pivot)
    d = obj.location - pv
    obj.data.transform(Matrix.Translation(d))
    obj.location = pv
    return obj


def tg(obj, **kw):
    return kit.tag(obj, **kw)


def ellipsoid(bm, c, r, seg=10, rings=6, rot=None):
    """往 bm 里加一个椭球（中心 c，半径 r=(rx,ry,rz)），rot=Matrix 3x3 可选。"""
    res = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    M = Matrix.Diagonal((r[0], r[1], r[2], 1.0))
    if rot is not None:
        M = rot.to_4x4() @ M
    M = Matrix.Translation(Vector(c)) @ M
    bmesh.ops.transform(bm, matrix=M, verts=res["verts"])
    return res["verts"]


def cyl_bm(bm, p0, p1, r0, r1, seg=8):
    """往 bm 里加一段圆台（p0→p1）。"""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=L)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=res["verts"])
    return res["verts"]


def mesh_obj(name, bm, m, smooth=40.0):
    bm.normal_update()
    kit._smooth_by_angle(bm, smooth)
    return kit._from_bm(name, bm, None, (0, 0, 0), None, m, uv=True)


def lathe2(profile, seg, loc, m, name, flutes=0, smooth=35.0):
    """旋转体（带竖向凹凸棱）：profile=[(r, z, amp), ...] 从下往上；amp 为该点凹凸幅度（相对半径），
    flutes 为棱数。r=0 收口。"""
    pts = [(p[0], p[1], p[2] if len(p) > 2 else 0.0) for p in profile]
    bm = bmesh.new()
    rings = []
    for r, z, a in pts:
        if r < 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z))] * seg)
            continue
        ring = []
        for k in range(seg):
            t = 2 * math.pi * k / seg
            f = 1.0
            if flutes and a:
                f = 1.0 + a * (abs(math.cos(flutes * t / 2.0)) ** 0.7 - 0.5)
            ring.append(bm.verts.new((r * f * math.cos(t), r * f * math.sin(t), z)))
        rings.append(ring)
    for j in range(len(pts) - 1):
        for k in range(seg):
            k1 = (k + 1) % seg
            vs = []
            for v in (rings[j][k], rings[j][k1], rings[j + 1][k1], rings[j + 1][k]):
                if v not in vs:
                    vs.append(v)
            if len(vs) >= 3:
                try:
                    bm.faces.new(vs)
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    kit._smooth_by_angle(bm, smooth)
    return kit._from_bm(name, bm, None, loc, None, m, uv=True)


def prism_yz(profile, x0, x1, m, name):
    """YZ 平面多边形（从 +X 看逆时针）沿 X 从 x0 拉到 x1 的棱柱。"""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in profile]
    b = [bm.verts.new((x1, y, z)) for y, z in profile]
    bm.faces.new(list(reversed(a)))
    bm.faces.new(b)
    n = len(profile)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, m, 30.0)


def bx(name, x0, x1, y0, y1, z0, z1, m, bev=0.0):
    o = kit.box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, z0), None, m, name, anchor="bottom")
    if bev:
        kit.bevel(o, bev, 2)
    return o


def ellipse_ring(cx, cy, a, b, d, n=96, z=None):
    """椭圆向内偏移 d 米的点列（d<0 向外）。"""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        ex, ey = cx + a * math.cos(t), cy + b * math.sin(t)
        nx, ny = b * math.cos(t), a * math.sin(t)
        L = math.hypot(nx, ny)
        nx, ny = nx / L, ny / L
        p = (ex - d * nx, ey - d * ny)
        pts.append(p if z is None else (p[0], p[1], z))
    return pts


def parabola(p0, p1, apex_h, n=12):
    """三维抛物线弧：p0→p1，中点比直线高 apex_h。"""
    p0, p1 = Vector(p0), Vector(p1)
    out = []
    for i in range(n + 1):
        t = i / n
        p = p0.lerp(p1, t)
        p.z += 4 * apex_h * t * (1 - t)
        out.append(tuple(p))
    return out


WATER_OBJS = []
FISH = []          # (物体, 种类, 范围多边形, z 范围, 所在水体)
LIGHTS = []


def water(o, node_label, kind="pool"):
    tg(o, role="water", web_role="water", anim="water", label_zh=node_label, x_water_kind=kind)
    o.visible_shadow = False        # 水不挡水下灯
    WATER_OBJS.append(o.name)
    return o


def fish(asset, loc, yaw, species, rng_poly, zr, label, body, scale=1.0):
    o = kit.place(asset, loc, yaw, scale, name="FTN_鱼_%s_%02d" % (species, len([f for f in FISH if f[1] == species]) + 1))
    if o.type == "MESH":
        o.data = o.data.copy()      # 单独网格：导出时不合成实例，每条鱼的游动范围标签留得住
    tg(o, anim="fish", species=species, label_zh=label, float_ok=True, role="fish",
       x_swim_range=json.dumps([[round(x, 2), round(y, 2)] for x, y in rng_poly]), x_swim_z=json.dumps(list(zr)),
       x_water=body)
    FISH.append((o, species, rng_poly, zr, body))
    return o


def nlight(kind, loc, w, k, target=None, name="灯", spot=50, size=0.05, **tags):
    li = kit.light(kind, loc, w, k, size=size, name=name, target=target, spot_deg=spot, web_role="night_light", **tags)
    LIGHTS.append(li.name)
    return li


# ================================================================== 1 巴洛克三层喷泉
FC = Vector((0.0, -46.0, 0.0))


# ---------------------------------------------------------------- 第三版：真雕塑素材（Objaverse 扫描/雕刻，贴金）
OBJ = os.path.join(ROOT, "_work_ftn", "glb")
ASSETS = {   # 键：(文件 uid, 名字, 作者, 许可, 出处)
    "venus": ("2983d92ac4e744f485492580ca7629f2", "Venus de Milo #StatuesTexturingChallenge [SMK]", "SMK（丹麦国家美术馆扫描）",
              "CC0", "https://sketchfab.com/3d-models/2983d92ac4e744f485492580ca7629f2"),
    "frog": ("91b66666487140f586dcf16de0ac54b4", "Frog Garden Statue", "见出处页", "CC-BY-4.0",
             "https://sketchfab.com/3d-models/91b66666487140f586dcf16de0ac54b4"),
    "turtle": ("bff537fb09b641c59b2ad123da0ca3dc", "Sea Turtle", "见出处页", "CC-BY-4.0",
               "https://sketchfab.com/3d-models/bff537fb09b641c59b2ad123da0ca3dc"),
    "dolphin": ("2ec20f15b08c4c2fb16e4df5d837b893", "Model 61A - Bottlenose Dolphin", "见出处页", "CC-BY-4.0",
                "https://sketchfab.com/3d-models/2ec20f15b08c4c2fb16e4df5d837b893"),
}
YAW_FIX = {"venus": 0.0, "frog": 180.0, "turtle": 90.0, "dolphin": 0.0}   # 让素材正面朝 +X（雕像朝 -Y）


def m_gilt():
    """金箔：金色金属，略带粗糙（不是镜面），雕塑起伏看得清。"""
    return FTN_tex.m_gold_patina()


def gilt_material(m):
    bs = _bsdf(m)
    bs.inputs["Metallic"].default_value = 1.0
    return m


def asset_proto(key, size, by="height", tris=6000, largest_only=False):
    """导入素材 glb → 合成一个网格、烘变换 → 减面到 tris → 底面中心落原点、按 size 缩放 → 贴金箔。"""
    uid = ASSETS[key][0]
    path = os.path.join(OBJ, uid + ".glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if largest_only:
        meshes = [max(meshes, key=lambda o: len(o.data.vertices))]
    bpy.context.view_layer.update()
    bm = bmesh.new()
    for o in meshes:
        me = o.data
        b2 = bmesh.new()
        b2.from_mesh(me)
        b2.transform(o.matrix_world)
        tmp = bpy.data.meshes.new("_t")
        b2.to_mesh(tmp)
        b2.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx_, cy_, z0_ = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    dim = (max(zs) - min(zs)) if by == "height" else max(max(xs) - min(xs), max(ys) - min(ys))
    k = size / dim
    M = Matrix.Rotation(math.radians(YAW_FIX[key]), 4, "Z") @ Matrix.Diagonal((k, k, k, 1.0)) @ \
        Matrix.Translation((-cx_, -cy_, -z0_))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    me = bpy.data.meshes.new("FTN_素材_" + key)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("FTN_素材_" + key, me)
    kit._coll(None).objects.link(o)
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    if n > tris:
        d = o.modifiers.new("减面", "DECIMATE")
        d.ratio = tris / n
        d.use_collapse_triangulate = True
        kit.apply_modifiers(o)
    me = o.data
    for p in me.polygons:
        p.use_smooth = True
    me.materials.clear()
    me.materials.append(gilt_material(m_gilt()))
    kit.uv_world_box(o)
    kit.log("素材 %s：原 %d 三角 → %d" % (key, n, sum(len(p.vertices) - 2 for p in me.polygons)))
    return o


def dolphin_upright(length):
    """导入海豚素材，自动认头尾（尾鳍那头更宽），转成头朝下、尾朝上、背朝本地 +X；头尖落原点。"""
    o = asset_proto("dolphin", length, "length", 5000, largest_only=True)
    me = o.data
    vs = [v.co.copy() for v in me.vertices]
    ex = max(v.x for v in vs) - min(v.x for v in vs)
    ey = max(v.y for v in vs) - min(v.y for v in vs)
    ax = 0 if ex >= ey else 1
    ot = 1 - ax
    lo = min(v[ax] for v in vs)
    hi = max(v[ax] for v in vs)
    L = hi - lo

    def span(sel):
        q = [v[ot] for v in vs if sel(v[ax])]
        return (max(q) - min(q)) if q else 0.0
    w_lo = span(lambda a: a < lo + 0.12 * L)
    w_hi = span(lambda a: a > hi - 0.12 * L)
    h = Vector((0, 0, 0))
    h[ax] = 1.0 if w_lo > w_hi else -1.0          # 宽的那头是尾鳍，头在另一头
    up = Vector((0, 0, 1))
    side = h.cross(up)
    S = Matrix((h, up, side)).transposed()
    T = Matrix(((0, 0, -1), (1, 0, 0), (0, -1, 0))).transposed()
    Rm = T @ S.inverted()
    me.transform(Rm.to_4x4())
    vs = [v.co for v in me.vertices]
    c = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2, (min(v.y for v in vs) + max(v.y for v in vs)) / 2,
                min(v.z for v in vs)))
    me.transform(Matrix.Translation(-c))
    me.update()
    kit.log("顶饰海豚：长轴 %s，两端宽 %.3f / %.3f，头在 %s 端" % ("xy"[ax], w_lo, w_hi, "大" if h[ax] > 0 else "小"))
    return o


def build_fountain():
    FTN_fountain.build(types.SimpleNamespace(**globals()))


# ================================================================== 2 有鱼的大泳池 + 大鱼缸 + 触摸浅池 + 小屋 + 护栏
ZW = -0.08          # 泳池/鱼缸水面
POOL = (-15.0, 15.0, 58.0, 72.0)
TANK_Y = (72.3, 76.3)
TANK_FLOOR = ZW - 2.2


def pool_floor_z(y):
    if y <= 60.0:
        return ZW - 0.6
    if y >= 68.0:
        return ZW - 1.6
    return ZW - 0.6 - (y - 60.0) / 8.0


def seaweed_proto(name, n=11, hmin=0.5, hmax=1.3, spread=0.25, m=None, wid=(0.025, 0.045)):
    """一丛水草（苦草式带状叶），原点在根部。"""
    bm = bmesh.new()
    rr = random.Random(hash(name) & 0xffff)
    for i in range(n):
        a = rr.uniform(0, 2 * math.pi)
        bx0, by0 = spread * rr.random() * math.cos(a), spread * rr.random() * math.sin(a)
        h = rr.uniform(hmin, hmax)
        w = rr.uniform(*wid)
        lean = rr.uniform(-0.25, 0.25)
        yaw = rr.uniform(0, math.pi)
        dx, dy = math.cos(yaw), math.sin(yaw)
        segs = 6
        prev = None
        for k in range(segs + 1):
            t = k / segs
            wx = bx0 + lean * t * t * math.cos(a) + 0.06 * math.sin(t * 5 + i)
            wy = by0 + lean * t * t * math.sin(a)
            ww = w * (1 - 0.7 * t)
            v1 = bm.verts.new((wx - dx * ww / 2, wy - dy * ww / 2, h * t))
            v2 = bm.verts.new((wx + dx * ww / 2, wy + dy * ww / 2, h * t))
            if prev:
                bm.faces.new((prev[0], prev[1], v2, v1))
            prev = (v1, v2)
    return mesh_obj(name, bm, m or m_leaf(), 80)


def rock_proto(name, r=(1.0, 0.8, 0.7), seed=1, sub=5):
    """置石原型。v6b：细分到 5 级（约 2 万三角），大形之外叠两层噪声位移（起伏 + 细碎凹凸），整块光滑着色。
    网页、手机版在 main 里先单独减面（pre_decimate），不占别的件的三角。"""
    from mathutils import noise as mnoise
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    rr = random.Random(seed)
    ph = [rr.uniform(0, 6.28) for _ in range(6)]
    off = Vector((rr.uniform(-40, 40), rr.uniform(-40, 40), rr.uniform(-40, 40)))
    nd = []                     # 每个顶点位移前的椭球法向（变化慢），铺 UV 时用它选投影方向
    for v in bm.verts:
        c = v.co
        nd.append(Vector((c.x / r[0], c.y / r[1], c.z / r[2])))
        n = 1 + 0.18 * math.sin(3 * c.x + ph[0]) * math.cos(2 * c.y + ph[1]) + 0.1 * math.sin(5 * c.z + ph[2]) \
            + 0.06 * math.sin(7 * c.x + 5 * c.y + ph[3])
        n += 0.07 * mnoise.fractal(c * 2.2 + off, 0.7, 2.0, 4) + 0.02 * mnoise.noise(c * 9.0 + off)
        v.co = Vector((c.x * r[0] * n, c.y * r[1] * n, c.z * r[2] * n))
    zmin = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= zmin * 0.75          # 底部埋进地里一点
        if v.co.z < 0:
            v.co.z = 0.0
    o = mesh_obj(name, bm, M_ROCK, 75)          # 只有贴地那圈底边是硬边，其余全光滑
    rock_uv(o, nd)
    return o


def rock_uv(o, nd):
    """石头 UV（1 单位 = 1 m）：三向盒投影，但每个面按位移前的椭球法向选方向，
    整块只分 6 大片，不会因为细碎凹凸一面一个方向、拼成三角马赛克。贴图还是同一张。"""
    me = o.data
    uv = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    co = [v.co.copy() for v in me.vertices]
    for p in me.polygons:
        d = Vector()
        for i in p.vertices:
            d += nd[i]
        ax = max(range(3), key=lambda i: abs(d[i]))
        for li in p.loop_indices:
            c = co[me.loops[li].vertex_index]
            if ax == 0:
                uv.data[li].uv = (c.y * (1 if d.x > 0 else -1), c.z)
            elif ax == 1:
                uv.data[li].uv = (c.x * (-1 if d.y > 0 else 1), c.z)
            else:
                uv.data[li].uv = (c.x, c.y * (1 if d.z > 0 else -1))


def coral_proto(name, col, seed, kind="branch"):
    """珊瑚石景：branch 鹿角状分枝，brain 脑纹圆团。原点在底。"""
    bm = bmesh.new()
    rr = random.Random(seed)
    if kind == "brain":
        v = ellipsoid(bm, (0, 0, 0.12), (0.3, 0.26, 0.2), 16, 10)
        for x in v:
            x.co.z = max(x.co.z, 0.0)
            k = 1 + 0.06 * math.sin(14 * math.atan2(x.co.y, x.co.x)) * math.sin(10 * x.co.z)
            x.co.x *= k
            x.co.y *= k
    else:
        def branch(p, d, L, r, depth):
            q = p + d * L
            cyl_bm(bm, tuple(p), tuple(q), r, r * 0.7, 6)
            ellipsoid(bm, tuple(q), (r * 0.75, r * 0.75, r * 0.75), 6, 4)
            if depth == 0:
                return
            for _ in range(2 if depth > 1 else 3):
                nd = (d + Vector((rr.uniform(-0.7, 0.7), rr.uniform(-0.7, 0.7), rr.uniform(0.1, 0.6)))).normalized()
                branch(q, nd, L * rr.uniform(0.6, 0.8), r * 0.7, depth - 1)
        branch(Vector((0, 0, 0)), Vector((0, 0, 1)), 0.18, 0.035, 3)
    return mesh_obj(name, bm, P(col, 0.65), 50)


def tropical_school(name, c, col, fin, seed, tank_rng, zr, n=12):
    """程序做的一群热带小鱼（合成一个网格，网页按游动范围整群游）：身子扁椭球、尾鳍、背鳍。"""
    bm_b = bmesh.new()
    bm_f = bmesh.new()
    rr = random.Random(seed)
    yaw0 = rr.uniform(0, 2 * math.pi)
    for i in range(n):
        p = Vector((rr.gauss(0, 0.7), rr.gauss(0, 0.35), rr.gauss(0, 0.35)))
        s = rr.uniform(1.4, 2.0)
        R = Matrix.Rotation(yaw0 + rr.uniform(-0.25, 0.25), 3, "Z")
        ellipsoid(bm_b, tuple(p), (0.07 * s, 0.018 * s, 0.045 * s), 10, 6, R)
        ax = R @ Vector((1, 0, 0))
        up = Vector((0, 0, 1))
        t0 = p - ax * 0.065 * s
        for tri in ((t0, t0 - ax * 0.05 * s + up * 0.035 * s, t0 - ax * 0.05 * s - up * 0.035 * s),
                    (p + up * 0.04 * s - ax * 0.02 * s, p + up * 0.075 * s - ax * 0.045 * s, p + up * 0.035 * s - ax * 0.05 * s)):
            vs = [bm_f.verts.new(tuple(v)) for v in tri]
            bm_f.faces.new(vs)
    bmesh.ops.join_triangles if False else None
    body = mesh_obj(name, bm_b, P(col, 0.35), 60)
    fins = mesh_obj(name + "_鳍", bm_f, P(fin, 0.4), 80)
    body.location = c
    fins.parent = body
    tg(fins, float_ok=True, role="fish")
    tg(body, anim="fish", species="tropical", label_zh="鱼缸里的热带鱼群", float_ok=True, role="fish",
       x_swim_range=json.dumps([[round(x, 2), round(y, 2)] for x, y in tank_rng]), x_swim_z=json.dumps(list(zr)),
       x_water="FISHPOOL_WATER")
    FISH.append((body, "tropical", tank_rng, zr, "FISHPOOL_WATER"))
    return body


def glass_fence(path_pts, gaps, height=1.3, panel=1.55):
    """1.3 m 无框玻璃护栏：每片 12 mm 玻璃（离地 0.07–1.32，比平台高 1.30）+ 两个不锈钢驳接底座；
    gaps=[(x,y,半宽)] 是门洞（含两根门柱）。每条边先扣掉门洞，剩下的段再均分铺板，
    板和板、板和门柱、板和角柱的缝都 ≤0.04 m；四角各一根不锈钢角柱。"""
    kit.use(kit.collection("FTN_护栏", "FTN_泳池"))
    protos = {}
    spig = None
    cnt = 0
    z0 = 0.07
    hgt = 0.02 + height - z0          # 顶 = 平台面 0.02 + 1.30
    for (a, b) in zip(path_pts, path_pts[1:]):
        a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
        d = b - a
        L = d.length
        dirn = d.normalized()
        yaw = math.degrees(math.atan2(d.y, d.x))
        cuts = []
        for gx, gy, gh in gaps:
            g = Vector((gx, gy, 0))
            s_ = (g - a).dot(dirn)
            if 0 <= s_ <= L and (a + dirn * s_ - g).length < 0.05:
                cuts.append((s_ - gh, s_ + gh))
        cuts.sort()
        segs, cur = [], 0.0
        for c0, c1 in cuts:
            segs.append((cur, c0))
            cur = c1
        segs.append((cur, L))
        for s0, s1 in segs:
            ln = s1 - s0
            if ln < 0.05:
                continue
            n = max(1, int(math.ceil(ln / panel)))
            w = ln / n
            key = round(w, 4)
            for i in range(n):
                c = a + dirn * (s0 + w * (i + 0.5))
                if key not in protos:
                    pr = kit.box((w - 0.04, 0.012, hgt), (0, 0, 0), None, M_GLASS, "FTN_泳池护栏_玻璃板", anchor="bottom")
                    tg(pr, role="glass", web_role="glass", label_zh="1.3 m 玻璃泳池护栏")
                    pr.location = (c.x, c.y, z0)
                    pr.rotation_euler = (0, 0, math.radians(yaw))
                    protos[key] = pr
                else:
                    kit.dup(protos[key], (c.x, c.y, z0), yaw)
                for sg in (-1, 1):
                    p = c + dirn * (sg * max(0.15, w / 2 - 0.3))
                    if spig is None:
                        spig = kit.box((0.06, 0.06, 0.2), (p.x, p.y, 0.02), yaw, m_steel(), "FTN_泳池护栏_驳接座",
                                       anchor="bottom")
                    else:
                        kit.dup(spig, (p.x, p.y, 0.02), yaw)
                cnt += 1
    corner = None
    for q in path_pts[:-1]:          # 四角不锈钢角柱，把两边玻璃板收口
        if corner is None:
            corner = kit.box((0.06, 0.06, 0.02 + height - 0.02), (q[0], q[1], 0.02), None, m_steel(), "FTN_泳池护栏_角柱",
                             anchor="bottom")
            tg(corner, role="railing")
        else:
            kit.dup(corner, (q[0], q[1], 0.02))
    kit.use(kit.collection("FTN_泳池", CODE))
    return cnt


def pool_gate(x, y, yaw, name):
    """外开自闭自锁玻璃门：两根不锈钢门柱（1.5 m，门闩在 1.5 m）、玻璃门扇（原点在铰链轴）、两个自闭铰链。"""
    dirv = Vector((math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0))
    c = Vector((x, y, 0.02))
    w = 1.0
    hp = c - dirv * (w / 2 + 0.04)
    lp = c + dirv * (w / 2 + 0.04)
    kit.box((0.07, 0.07, 1.55), tuple(hp), yaw, m_steel(), name + "_铰链柱", anchor="bottom")
    o = kit.box((0.07, 0.07, 1.55), tuple(lp), yaw, m_steel(), name + "_门闩柱", anchor="bottom")
    tg(o, label_zh="门闩高 1.5 m（孩子够不着）")
    o = kit.box((0.1, 0.09, 0.12), tuple(lp - dirv * 0.02 + Vector((0, 0, 1.44))), yaw, m_channel(), name + "_门闩",
                anchor="bottom")
    tg(o, role="wall_mounted")
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res["verts"]:
        v.co = Vector(((v.co.x + 0.5) * (w - 0.02) + 0.01, v.co.y * 0.012, (v.co.z + 0.5) * 1.25 + 0.05))
    leaf = kit._from_bm(name + "_门扇", bm, None, tuple(hp + dirv * 0.035), yaw, M_GLASS)
    tg(leaf, role="door", web_role="glass", label_zh="泳池自闭自锁门（外开）", x_hinge_axis="z", x_self_closing=True,
       x_open_out=True, clickable=True)
    for zz in (0.25, 1.05):
        o = kit.box((0.05, 0.05, 0.1), tuple(hp + dirv * 0.04 + Vector((0, 0, zz))), yaw, m_steel(), name + "_自闭铰链",
                    anchor="bottom")
        tg(o, role="wall_mounted")
    return leaf


def build_pool():
    kit.use(kit.collection("FTN_泳池", CODE))
    x0, x1, y0, y1 = POOL
    # 池边平台（石灰华，护栏范围内，挖掉池、鱼缸、触摸浅池、小屋）
    outer = [(-30.95, 53.05), (23.95, 53.05), (23.95, 79.95), (-30.95, 79.95)]
    holes = [[(-15.45, 57.55), (15.45, 57.55), (15.45, 76.75), (-15.45, 76.75)],
             [(15.7, 59.7), (22.3, 59.7), (22.3, 70.3), (15.7, 70.3)],
             [(-30.0, 58.0), (-22.0, 58.0), (-22.0, 68.0), (-30.0, 68.0)]]
    o = kit.extrude_polygon(outer, -0.15, 0.02, M_STONE, "FTN_泳池_池边平台", holes=holes)
    tg(o, role="floor", label_zh="泳池平台（防滑石灰华）", collide=True)
    # 压顶石（U 形，北边是鱼缸梁）
    cop = [(-15.45, 57.55), (15.45, 57.55), (15.45, 71.85), (15.0, 71.85), (15.0, 58.0), (-15.0, 58.0),
           (-15.0, 71.85), (-15.45, 71.85)]
    o = kit.extrude_polygon(cop, -0.06, 0.06, M_STONE, "FTN_泳池_压顶石")
    kit.bevel(o, 0.012, 2)
    tg(o, label_zh="泳池压顶石", collide=True)
    cop2 = [(-15.45, 72.45), (-15.0, 72.45), (-15.0, 76.3), (15.0, 76.3), (15.0, 72.45), (15.45, 72.45),
            (15.45, 76.75), (-15.45, 76.75)]
    o = kit.extrude_polygon(cop2, -0.06, 0.06, M_STONE, "FTN_鱼缸_压顶石")
    kit.bevel(o, 0.012, 2)
    # 池壳：马赛克池壁和斜池底（浅端 0.6 → 深端 1.6）
    bx("FTN_泳池_东池壁", 15.0, 15.3, 57.7, 72.0, ZW - 1.9, -0.06, M_MOSAIC)
    bx("FTN_泳池_西池壁", -15.3, -15.0, 57.7, 72.0, ZW - 1.9, -0.06, M_MOSAIC)
    bx("FTN_泳池_南池壁", -15.3, 15.3, 57.7, 58.0, ZW - 1.9, -0.06, M_MOSAIC)
    fl = prism_yz([(58.0, ZW - 1.9), (72.0, ZW - 1.9), (72.0, ZW - 1.6), (68.0, ZW - 1.6), (60.0, ZW - 0.6),
                   (58.0, ZW - 0.6)], x0, x1, M_MOSAIC, "FTN_泳池_池底")
    tg(fl, role="floor", label_zh="泳池池底（浅端 0.6 m，深端 1.6 m）")
    # 南端入水台阶（石灰华踏面）
    for i, (ya, yb, zt) in enumerate([(58.0, 58.42, ZW - 0.22), (58.42, 58.84, ZW - 0.37), (58.84, 59.26, ZW - 0.5)]):
        o = bx("FTN_泳池_入水台阶_%d" % (i + 1), -4.0, 4.0, ya, yb, ZW - 0.62, zt, M_STONE, 0.01)
        tg(o, label_zh="入水台阶")
    o = bx("FTN_泳池_入水台阶_0", -3.997, 3.997, 58.0, 58.21, -0.303, -0.12, M_STONE, 0.01)   # v8：第一级分两级
    tg(o, role="floor", label_zh="入水台阶", collide=True)
    # 深端两侧不锈钢扶梯
    for s in (-1, 1):
        xx = s * 14.82
        for dy in (-0.25, 0.25):
            path = [(xx, 69.5 + dy, ZW - 1.2), (xx, 69.5 + dy, 0.55), (xx - s * 0.35, 69.5 + dy, 0.78),
                    (xx - s * 0.62, 69.5 + dy, 0.55), (xx - s * 0.62, 69.5 + dy, 0.02)]
            kit.sweep(path, [(0.022 * math.cos(t), 0.022 * math.sin(t)) for t in [2 * math.pi * k / 8 for k in range(8)]],
                      mat=m_steel(), name="FTN_泳池_扶梯扶手")
        for k in range(3):
            bx("FTN_泳池_扶梯踏板", xx - 0.04, xx + 0.04, 69.2, 69.8, ZW - 0.35 - 0.3 * k - 0.02, ZW - 0.35 - 0.3 * k,
               m_steel())
    FTN_tank.build(types.SimpleNamespace(**globals()))

    # 鱼缸上方花架（白漆木）：南柱立在压梁上，北柱立在检修走道上
    kit.use(kit.collection("FTN_花架", "FTN_泳池"))
    wm = m_white_wood()
    pS = kit.beveled_box((0.2, 0.2, 2.50), (-15.0, 72.15, 0.42), None, wm, "FTN_花架_柱", anchor="bottom", width=0.008)
    kit.apply_modifiers(pS)
    pT = kit.beveled_box((0.2, 0.2, 0.98), (-5.0, 72.15, 1.94), None, wm, "FTN_花架_短柱", anchor="bottom", width=0.008)
    kit.apply_modifiers(pT)
    pN = kit.beveled_box((0.2, 0.2, 2.92), (-15.0, 77.2, 0.0), None, wm, "FTN_花架_北柱", anchor="bottom", width=0.008)
    kit.apply_modifiers(pN)
    for i, xx in enumerate([-15 + 5 * k for k in range(7)]):
        if i:
            if abs(xx) > 9.5:
                kit.dup(pS, (xx, 72.15, 0.40))
            elif xx > -5:
                kit.dup(pT, (xx, 72.15, 1.94))
            kit.dup(pN, (xx, 77.2, 0.0))
    for yy in (72.15, 77.2):
        bx("FTN_花架_主梁", -15.3, 15.3, yy - 0.08, yy + 0.08, 2.92, 3.14, wm, 0.006)
    raf = kit.beveled_box((0.07, 6.2, 0.18), (-15.0, 74.7, 3.14), None, wm, "FTN_花架_椽", anchor="bottom",
                          width=0.005)
    kit.apply_modifiers(raf)
    xx = -14.4
    while xx < 15.2:
        kit.dup(raf, (xx, 74.7, 3.14))
        xx += 0.6
    for i in range(6):
        o = kit.place("rf_ivy", (-12.5 + i * 5.0, 77.1, 2.24), 0, 0.45, name="FTN_花架_垂藤_%d" % i)
        tg(o, float_ok=True, role="hanging", label_zh="花架垂藤")

    # 触摸浅池（0.3 m 深，砂石+水草，孩子坐边上伸脚）
    kit.use(kit.collection("FTN_触摸浅池", "FTN_泳池"))
    tz = -0.05
    ring = [(15.7, 59.7), (22.3, 59.7), (22.3, 70.3), (15.7, 70.3)]
    o = kit.extrude_polygon(ring, -0.06, 0.06, M_STONE, "FTN_触摸浅池_池沿",
                            holes=[[(16.0, 60.0), (22.0, 60.0), (22.0, 70.0), (16.0, 70.0)]])
    kit.bevel(o, 0.015, 2)
    tg(o, label_zh="触摸浅池池沿（坐在边上伸脚，小鱼来亲脚）", clickable=True, collide=True)
    bx("FTN_触摸浅池_池底", 15.7, 22.3, 59.7, 70.3, tz - 0.45, tz - 0.3, M_PEBBLE)
    for args_ in [(15.7, 16.0, 59.7, 70.3), (22.0, 22.3, 59.7, 70.3), (16.0, 22.0, 59.7, 60.0), (16.0, 22.0, 70.0, 70.3)]:
        bx("FTN_触摸浅池_池壁", *args_, tz - 0.3, -0.06, M_STONE)
    o = bx("FTN_触摸浅池_台阶", 18.4, 19.6, 60.0, 60.36, tz - 0.3, -0.15, M_STONE, 0.01)    # v8
    tg(o, role="floor", label_zh="触摸池小台阶", collide=True)
    o = bx("FTN_TOUCH_WATER", 16.005, 21.995, 60.005, 69.995, tz - 0.3, tz, water_variant(M_W_POND))
    water(o, "触摸浅池（0.3 m 深，不放消毒水）", "touch_pond")
    sw = seaweed_proto("FTN_触摸浅池_水草", 9, 0.15, 0.32, 0.18)
    for i, (xx, yy) in enumerate([(16.4, 60.5), (21.5, 60.6), (16.5, 69.4), (21.4, 69.3), (19.0, 64.8), (17.2, 66.0)]):
        if i == 0:
            sw.location = (xx, yy, tz - 0.3)
        else:
            kit.dup(sw, (xx, yy, tz - 0.3), RNG.uniform(0, 360))
    for i in range(5):
        fish("koi", (RNG.uniform(16.8, 21.2), RNG.uniform(61, 69), tz - 0.2), RNG.uniform(0, 360),
             "koi_small", [(16.2, 60.2), (21.8, 60.2), (21.8, 69.8), (16.2, 69.8)], (tz - 0.27, tz - 0.08),
             "触摸浅池的小锦鲤", "FTN_TOUCH_WATER", scale=0.35)

    # 泳池小屋（更衣 2、淋浴 2、厕所 1、过滤机房）
    build_cabana()

    # 玻璃护栏 + 两扇自闭门
    fp = [(-30.85, 53.15), (23.85, 53.15), (23.85, 79.85), (-30.85, 79.85), (-30.85, 53.15)]
    n = glass_fence(fp, [(0.0, 53.15, 0.585), (23.85, 75.0, 0.585)])
    kit.use(kit.collection("FTN_护栏", "FTN_泳池"))
    pool_gate(0.0, 53.15, 0.0, "FTN_泳池南门")
    pool_gate(23.85, 75.0, 90.0, "FTN_泳池东门")
    kit.log("玻璃护栏 %d 片" % n)

    # 池边家具：躺椅、遮阳伞、绿植
    kit.use(kit.collection("FTN_池边家具", "FTN_泳池"))
    chairs = []
    for i, xx in enumerate([-12.6, -11.4, -6.6, -5.4, 5.4, 6.6, 11.4, 12.6]):
        o = kit.place("deck_chair", (xx, 55.42, 0.02), 180, 1.0, name="FTN_躺椅_%d" % (i + 1))
        tg(o, label_zh="泳池躺椅")
        chairs.append(o)
    for i, xx in enumerate([-9.0, 0.0, 9.0]):
        FTN_deco.umbrella(types.SimpleNamespace(**globals()), "FTN_遮阳伞_%d" % (i + 1), xx, 55.0, True)
    for i, yy in enumerate([60.5, 64.5]):
        o = kit.place("deck_chair", (-18.6, yy, 0.02), 90, 1.0, name="FTN_躺椅_西_%d" % (i + 1))
    FTN_deco.umbrella(types.SimpleNamespace(**globals()), "FTN_遮阳伞_西", -18.6, 62.5, False)
    FTN_deco.lounger_things(types.SimpleNamespace(**globals()), chairs)
    for i, (ux, uy) in enumerate([(-9.0, 55.0), (0.0, 55.0), (9.0, 55.0), (-18.6, 62.5)]):   # 合装 A6：伞杆
        pole = kit.cylinder(0.024, 2.28, (ux, uy, 0.02), None, P("#EDEDEA", 0.35), "FTN_遮阳伞_伞杆_%d" % (i + 1),
                            segments=10)
        tg(pole, label_zh="遮阳伞杆", x_keep_web=True)
    for i, (xx, yy) in enumerate([(-21.3, 58.6), (-21.3, 67.4), (-16.2, 74.0), (16.4, 74.0)]):
        kit.place("pot_pachira", (xx, yy, 0.02), RNG.uniform(0, 360), 1.0, name="FTN_池边绿植_%d" % (i + 1))
    o = kit.place("bench_painted", (19.0, 72.5, 0.02), 180, 1.0, name="FTN_触摸池长凳")
    tg(o, label_zh="长凳")

    FTN_garden.pool_garden(types.SimpleNamespace(**globals()))
    FTN_deco.pergola_vines(types.SimpleNamespace(**globals()))

    # 夜景：池壁水下灯（东西各 4）、鱼缸顶灯
    kit.use(kit.collection("FTN_泳池_灯", "FTN_泳池"))
    lamp = kit.cylinder(0.14, 0.03, (0, 0, 0), (0, 90, 0), mat.lamp(8, 3500), "FTN_泳池_池壁灯", segments=20)
    tg(lamp, role="wall_mounted", web_role="lamp", x_kelvin=3500)
    for i, yy in enumerate([60.5, 63.5, 66.5, 69.5]):
        for s in (-1, 1):
            xx = s * 14.985
            if i == 0 and s == -1:
                lamp.location = (xx, yy, ZW - 0.45)
            else:
                kit.dup(lamp, (xx, yy, ZW - 0.45))
            nlight("point", (xx - s * 0.25, yy, ZW - 0.45), 250, 3500, name="FTN_泳池_水下灯_%d%s" % (i, "东" if s > 0 else "西"),
                   size=0.08)
    for i in range(6):
        xx = -12.5 + 5 * i
        nlight("spot", (xx, 75.4, 2.85), 110, 4000, target=(xx, 75.2, TANK_FLOOR), name="FTN_鱼缸_顶灯_%d" % i, spot=60,
               size=0.06)
    kit.use(kit.collection(CODE))


def build_cabana():
    kit.use(kit.collection("FTN_泳池小屋", "FTN_泳池"))
    t = 0.25
    zf = 0.02
    H = 2.6
    stucco = m_stucco()
    a, b, c, d = (-29.875, 58.125), (-22.125, 58.125), (-22.125, 67.875), (-29.875, 67.875)
    ex = (t / 2, -t / 2)
    walls = [
        (a, b, [dict(offset=3.875, width=1.0, height=0.9, sill=1.4)], "南"),
        (b, c, [dict(offset=2.5, width=1.4, height=2.3, sill=0.0), dict(offset=7.25, width=1.4, height=2.3, sill=0.0)],
         "东"),
        (c, d, [dict(offset=3.875, width=1.0, height=0.9, sill=1.4)], "北"),
        (d, a, [dict(offset=8.625, width=1.0, height=2.2, sill=0.0)], "西"),   # v8：门洞对准机房门
    ]
    for p0, p1, ops, nm in walls:
        o = kit.wall(p0, p1, zf, zf + H, t, ops, (stucco, stucco, M_STONE, stucco), "FTN_泳池小屋_%s墙" % nm, extend=ex)
        tg(o, role="wall", label_zh="泳池小屋（更衣 2、淋浴 2、厕所、过滤机房）", clickable=True, collide=True)
    # 内隔墙（更衣、淋浴、厕所、机房）
    for yy in (61.3, 64.6):
        o = kit.wall((-29.75, yy), (-24.6, yy), zf, zf + H, 0.12, [], stucco, "FTN_泳池小屋_隔墙")
    o = kit.wall((-24.6, 58.25), (-24.6, 64.6), zf, zf + H, 0.12, [dict(offset=1.6, width=0.8, height=2.1, sill=0),
                                                                     dict(offset=4.8, width=0.8, height=2.1, sill=0)],
                 stucco, "FTN_泳池小屋_隔墙_走道")
    bx("FTN_泳池小屋_地面", -29.75, -22.25, 58.25, 67.75, 0.0, zf + 0.01, M_STONE)
    # v8：门洞脚下补门槛石（外面平台在墙下挖空了）
    for nm_, x0_, x1_, n0_, n1_, z1_ in (("法式门_1", -22.26, -22.09, 59.925, 61.325, 0.030), ("法式门_2", -22.26, -22.09, 64.675, 66.075, 0.030),
                                         ("机房门", -30.0, -29.74, 58.75, 59.75, 0.027)):
        o = bx("FTN_泳池小屋_%s_门槛" % nm_, x0_, x1_, n0_, n1_, 0.0, z1_, M_STONE)
        tg(o, role="floor", label_zh="门槛石", collide=True)
    # 门窗（东面两樘法式落地门朝泳池，南北磨砂小窗，西面机房门）
    parts.french_door(1.4, 2.3, t, loc=(-22.0, 58.125 + 2.5, zf), rot_deg=parts.yaw_for_outward(1, 0),
                      name="FTN_泳池小屋_法式门_1", label_zh="泳池小屋落地门")
    parts.french_door(1.4, 2.3, t, loc=(-22.0, 58.125 + 7.25, zf), rot_deg=parts.yaw_for_outward(1, 0),
                      name="FTN_泳池小屋_法式门_2", label_zh="泳池小屋落地门")
    parts.castle_window(1.0, 0.9, t, loc=(-26.0, 58.0, zf + 1.4), rot_deg=0, transom=False, name="FTN_泳池小屋_窗南")
    parts.castle_window(1.0, 0.9, t, loc=(-26.0, 68.0, zf + 1.4), rot_deg=parts.yaw_for_outward(0, 1), transom=False,
                        name="FTN_泳池小屋_窗北")
    parts.interior_door(1.0, 2.2, t, loc=(-30.0, 58.125 + 1.125, zf), rot_deg=parts.yaw_for_outward(-1, 0),
                        name="FTN_泳池小屋_机房门", label_zh="过滤机房门")
    # 门窗玻璃换磨砂（只换本物体的槽位，不动构件库共享网格和共享材质）
    frost = mat.get("玻璃_磨砂")
    for o in list(kit.collection("FTN_泳池小屋").all_objects):
        if o.type == "MESH" and ("法式门" in o.name or "窗" in o.name):
            for sl in o.material_slots:
                if sl.material and sl.material.name.startswith("玻璃"):
                    sl.link = "OBJECT"
                    sl.material = frost
    # 室内：吊顶、更衣长凳、毛巾架和毛巾、储物柜、淋浴、马桶
    o = bx("FTN_泳池小屋_吊顶", -29.75, -22.25, 58.25, 67.75, 2.49, 2.51, P("#F1EEE8", 0.8))   # v8：低于屋顶底面 2.52
    tg(o, role="ceiling")
    for i, yy in enumerate((59.0, 62.0)):
        dy = 0.6 if i == 0 else 0.0          # v8：让出机房门洞
        lk = FTN_v8b.locker(types.SimpleNamespace(**globals()), "FTN_泳池小屋_储物柜_%d" % (i + 1), yy + 0.9 + dy)
        tg(lk, label_zh="储物柜")
    for i, yy in enumerate((59.3, 62.3)):
        bar = kit.cylinder(0.015, 0.9, (-24.75, yy - 0.45, 1.5), (-90, 0, 0), m_steel(), "FTN_泳池小屋_毛巾架")
        tg(bar, role="wall_mounted")
        for j, c in enumerate(("#F4F1EA", "#7FB3C8", "#F4F1EA")):
            t_ = bx("FTN_泳池小屋_毛巾", -24.79, -24.71, yy - 0.4 + 0.28 * j, yy - 0.16 + 0.28 * j, 1.05, 1.52,
                    P(c, 0.95), 0.01)
            tg(t_, role="hanging")
    for i, yy in enumerate((65.4, 66.9)):
        o = kit.cylinder(0.012, 1.0, (-29.68, yy, 1.1), None, m_steel(), "FTN_泳池小屋_淋浴立管")
        tg(o, role="wall_mounted")
        hd = kit.cylinder(0.1, 0.02, (-29.5, yy, 2.08), None, m_steel(), "FTN_泳池小屋_淋浴花洒", segments=20)
        tg(hd, role="wall_mounted", label_zh="淋浴")
        o = bx("FTN_泳池小屋_淋浴隔板", -29.75, -28.7, yy + 0.7, yy + 0.72, zf + 0.01, 2.0, frost)
        tg(o, role="glass")
    wc = lathe2([(0, 0.0), (0.18, 0.0), (0.2, 0.3), (0.22, 0.4), (0.2, 0.42), (0, 0.42)], 20,
                (-26.0, 66.9, zf + 0.01), P("#F7F7F5", 0.2), "FTN_泳池小屋_马桶")
    bx("FTN_泳池小屋_马桶水箱", -26.18, -25.82, 67.12, 67.32, zf + 0.01, zf + 0.82, P("#F7F7F5", 0.2), 0.01)
    # 檐口线脚、勒脚
    loop = [(-30.0, 58.0, zf + H - 0.27), (-22.0, 58.0, zf + H - 0.27), (-22.0, 68.0, zf + H - 0.27),
            (-30.0, 68.0, zf + H - 0.27)]
    parts.moulding(loop, "檐口", closed=True, scale=0.6, center=(-26.0, 63.0))
    parts.moulding([(x, y, zf) for x, y, _ in loop], "勒脚", closed=True, scale=0.45, center=(-26.0, 63.0))
    cab = kit.collection("FTN_泳池小屋")
    FTN_v8.cut_plinth(cab, [(-22.0, 59.925, 61.325), (-22.0, 64.675, 66.075), (-30.0, 58.75, 59.75)])
    FTN_v8.split_cabana(cab)                 # v8：门扇拆出来，做成会开的
    FTN_v8b.furnish(types.SimpleNamespace(**globals()))   # v8b：更衣小屋、两格木门
    # 四坡板岩屋顶（檐口 2.62、屋脊 3.92，总高 ≤ 4.0）
    ze = zf + H + 0.02
    ov = 0.32
    xa, xb, ya, yb = -30.0 - ov, -22.0 + ov, 58.0 - ov, 68.0 + ov
    hx = (xb - xa) / 2
    zr = 3.92
    bm = bmesh.new()
    B = [bm.verts.new(p) for p in ((xa, ya, ze - 0.12), (xb, ya, ze - 0.12), (xb, yb, ze - 0.12), (xa, yb, ze - 0.12))]
    T = [bm.verts.new(p) for p in ((xa, ya, ze), (xb, ya, ze), (xb, yb, ze), (xa, yb, ze))]
    R = [bm.verts.new(p) for p in ((xa + hx, ya + hx, zr), (xa + hx, yb - hx, zr))]
    bm.faces.new(list(reversed(B)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((B[i], B[j], T[j], T[i]))
    bm.faces.new((T[0], T[1], R[0]))                 # 南三角
    bm.faces.new((T[1], T[2], R[1], R[0]))           # 东坡
    bm.faces.new((T[2], T[3], R[1]))                 # 北三角
    bm.faces.new((T[3], T[0], R[0], R[1]))           # 西坡
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj("FTN_泳池小屋_屋顶", bm, "板岩瓦_蓝灰", 20)
    tg(o, role="roof", label_zh="泳池小屋板岩屋顶")
    rg = parts.roof_ridge(yb - ya - 2 * hx, loc=(xa + hx, ya + hx, zr - 0.02), rot_deg=90, name="FTN_泳池小屋_屋脊")
    # 夜景：门边壁灯
    for yy in (58.125 + 1.4, 58.125 + 6.15):
        lt = kit.box((0.14, 0.14, 0.32), (-21.92, yy, 1.85), None, mat.lamp(6, 2700), "FTN_泳池小屋_壁灯", anchor="bottom")
        tg(lt, role="wall_mounted", web_role="lamp", x_kelvin=2700)
        nlight("point", (-21.7, yy, 2.0), 25, 2700, name="FTN_泳池小屋_壁灯光", size=0.06)
    kit.use(kit.collection("FTN_泳池", CODE))


# ================================================================== 3 锦鲤池 + 小岛 + 两座红色拱桥
KC = (52.0, 100.0)
KA, KB = 20.0, 11.0
KW = -0.15


def build_koi():
    kit.use(kit.collection("FTN_锦鲤池", CODE))
    cx, cy = KC
    # 池底：岸外 0.8 m 卵石 → 水边 → 1.5 m 内深 0.3 → 2 m 处深 0.5 → 中间深 1.5
    rings = [(-2.2, -0.085), (-1.8, -0.065), (-1.6, 0.0), (-0.8, -0.06), (-0.35, -0.11), (0.0, KW), (0.7, KW - 0.18), (1.5, KW - 0.3), (2.0, KW - 0.5),
             (2.6, KW - 1.1), (3.2, KW - 1.5), (4.5, KW - 1.5)]
    N = 120
    bm = bmesh.new()
    vr = []
    for d, z in rings:
        vr.append([bm.verts.new(p) for p in ellipse_ring(cx, cy, KA, KB, d, N, z)])
    faces_peb, faces_mud = [], []
    for j in range(len(rings) - 1):
        for i in range(N):
            i1 = (i + 1) % N
            f = bm.faces.new((vr[j][i], vr[j][i1], vr[j + 1][i1], vr[j + 1][i]))
            (faces_peb if rings[j + 1][0] <= 2.0 else faces_mud).append(f)
            if rings[j + 1][0] <= -0.35:
                f.material_index = 2
            elif rings[j + 1][0] > 2.0:
                f.material_index = 3 if rings[j + 1][0] <= 2.6 else 1
    fc = bm.faces.new(vr[-1])
    faces_mud.append(fc)
    fc.material_index = 4
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bmesh.ops.triangulate(bm, faces=[fc])
    o = mesh_obj("FTN_锦鲤池_池岸池底", bm, [FTN_garden.tinted(mat.get(M_PEBBLE), "FTN_池底卵石", (0.34, 0.42, 0.3)), m_mud(), FTN_garden.moss_ground_mat(), P("#40543E", 0.95), P("#101D18", 0.95)], 40)
    tg(o, role="floor", label_zh="锦鲤池卵石浅滩（岸边 2 m 内水深 ≤0.5 m）", collide=True)
    tg(o, x_no_auto_grass=True)      # 岸边花草自己种了，新细草别再长一层
    # 水面（单独成对象）
    o = kit.extrude_polygon(ellipse_ring(cx, cy, KA, KB, -0.03, N), KW - 1.52, KW, water_variant(M_W_POND), "KOI_WATER")
    # 第六版（改动）：整池水下承重安全格栅，顶面在水面下 0.05（z −0.20），网眼 0.1 m；锦鲤在格栅下面游
    gr = kit.extrude_polygon(ellipse_ring(cx, cy, KA, KB, 0.12, N), KW - 0.08, KW - 0.05, m_grate(), "FTN_锦鲤池_水下安全格栅",
                             holes=[[(cx + 3.28 * math.cos(2 * math.pi * k / 48), cy + 3.28 * math.sin(2 * math.pi * k / 48))
                                     for k in range(48)]])
    kit.uv_world_box(gr)
    tg(gr, role="floor", label_zh="锦鲤池水下安全格栅（水面下 5 cm，能托住大人）", collide=True,
       x_note="可踩面 z -0.20，水面 -0.15，积水 0.05；网眼 0.1 m 不锈钢")
    water(o, "锦鲤池", "koi_pond")
    # 小岛：中心 (52,100)，岸线半径 3.0
    isl = [(0, KW - 1.55), (5.2, KW - 1.55), (4.7, KW - 1.2), (4.0, KW - 0.6), (3.45, KW - 0.12), (3.2, KW),
           (3.0, 0.0), (2.4, 0.16), (1.5, 0.34), (0.6, 0.46), (0, 0.48)]
    o = kit.lathe(isl, 64, (cx, cy, 0), None, M_PEBBLE, "FTN_锦鲤池_小岛")
    tg(o, role="floor", label_zh="锦鲤池小岛", collide=True)
    o = kit.lathe([(0, 0.0), (2.3, 0.0), (2.3, 0.17), (1.5, 0.35), (0.6, 0.47), (0, 0.49)], 48, (cx, cy, 0.0), None,
                  "苔藓" if False else P("#4E6B33", 0.9), "FTN_锦鲤池_小岛草皮")
    tg(o, role="floor")
    try:
        o = kit.place("tree_sakura", (cx + 0.6, cy + 0.4, 0.44), 30, 0.42, name="FTN_锦鲤池_小岛樱花树")
        tg(o, label_zh="小岛上的樱花树")
    except Exception as e:  # noqa: BLE001
        kit.warn("樱花树没摆上：%s" % e)
    # 石灯笼
    o = FTN_garden.lantern(types.SimpleNamespace(**globals()), "FTN_锦鲤池_石灯笼", (cx - 1.3, cy - 0.9, 0.25))
    tg(o, label_zh="石灯笼")
    nlight("point", (cx - 1.3, cy - 0.9, 0.25 + 0.95), 15, 2400, name="FTN_锦鲤池_石灯笼光", size=0.05)
    # 护岸苔石、鸢尾、菖蒲、蕨、苔藓
    FTN_garden.koi_bank(types.SimpleNamespace(**globals()))
    # 睡莲叶 + 花（浮在水面）
    bm = bmesh.new()
    n = 18
    c0 = bm.verts.new((0, 0, 0))
    ring = []
    for k in range(n + 1):
        t = math.radians(12) + (2 * math.pi - math.radians(24)) * k / n
        ring.append(bm.verts.new((0.28 * math.cos(t), 0.28 * math.sin(t), 0)))
    for k in range(n):
        bm.faces.new((c0, ring[k], ring[k + 1]))
    pad = mesh_obj("FTN_锦鲤池_睡莲叶", bm, m_lily(), 80)
    flower = FTN_garden.lotus_proto(types.SimpleNamespace(**globals()), "FTN_锦鲤池_睡莲花", "#F29CBB")
    lily_spots = []
    for i in range(26):
        a = RNG.uniform(0, 2 * math.pi)
        s = RNG.uniform(0.35, 0.8)
        x, y = cx + KA * s * math.cos(a), cy + KB * s * math.sin(a)
        if abs(x - cx) < 2.0 or math.hypot(x - cx, y - cy) < 4.2:
            continue
        lily_spots.append((x, y))
    for i, (x, y) in enumerate(lily_spots):
        for j in range(3):
            px, py = x + RNG.uniform(-0.6, 0.6), y + RNG.uniform(-0.6, 0.6)
            sc = RNG.uniform(0.7, 1.3)
            if i == 0 and j == 0:
                pad.location = (px, py, KW + 0.004)
                pad.scale = (sc, sc, sc)
            else:
                kit.dup(pad, (px, py, KW + 0.004), RNG.uniform(0, 360), sc)
        if i % 2 == 0:
            if i == 0:
                flower.location = (x, y, KW + 0.006)
            else:
                kit.dup(flower, (x, y, KW + 0.006), RNG.uniform(0, 360))
    for o_ in (pad, flower):
        tg(o_, float_ok=True, label_zh="睡莲")
    # 锦鲤（深区游）
    FTN_garden.pond_life(types.SimpleNamespace(**globals()))
    # 两座红色小拱桥
    build_bridge("一", 89.0, 97.0)
    build_bridge("二", 103.0, 111.0)
    # 夜景：水下 4 盏暖灯
    for i, (dx, dy) in enumerate([(-10, -3), (10, -3), (-10, 3), (10, 3)]):
        nlight("spot", (cx + dx, cy + dy, KW - 1.3), 300, 3000, target=(cx + dx * 0.6, cy + dy * 0.6, KW),
               name="FTN_锦鲤池_水下灯_%d" % i, spot=60)
    kit.use(kit.collection(CODE))


def build_bridge(tag_zh, y0, y1):
    """红色小拱桥：跨 8 m、拱高 0.9、净宽 1.5；两侧朱红栏杆高 1.05（竖杆间距 0.1）；桥头石墩。"""
    kit.use(kit.collection("FTN_拱桥" + tag_zh, "FTN_锦鲤池"))
    x = KC[0]
    L = y1 - y0
    z0, h = 0.06, 0.9
    W = 1.7
    red, wood = m_red(), m_wood_dark()

    def zd(s):
        return z0 + h * math.sin(math.pi * s / L)

    S = [L * k / 24 for k in range(25)]
    # 桥头石墩
    for yy in (y0, y1):
        o = bx("FTN_拱桥%s_桥墩" % tag_zh, x - 1.1, x + 1.1, yy - 0.6, yy + 0.6, -0.6, z0, M_STONE, 0.012)
        tg(o, collide=True)
    # 两根拱形边梁（朱红）
    for s in (-1, 1):
        path = [(x + s * 0.78, y0 + t, zd(t) - 0.2) for t in S]
        o = kit.sweep(path, [(-0.09, -0.18), (0.09, -0.18), (0.09, 0.16), (-0.09, 0.16)], mat=red,
                      name="FTN_拱桥%s_拱梁" % tag_zh)
        tg(o, label_zh="红色小拱桥%s（跨 8 m，护栏全长离桥面 1.15 m）" % tag_zh, clickable=True, x_keep_web=True)
    # 桥面木板（随拱倾斜）
    plank = None
    t = 0.0
    while t <= L + 1e-6:
        ang = math.degrees(math.atan(h * math.pi / L * math.cos(math.pi * t / L)))
        loc = (x, y0 + t, zd(t) - 0.02)
        if plank is None:
            plank = kit.beveled_box((W, 0.15, 0.05), (0, 0, 0), None, wood, "FTN_拱桥%s_桥面板" % tag_zh, width=0.006)
            kit.apply_modifiers(plank)
            plank.location = loc
            plank.rotation_euler = (math.radians(ang), 0, 0)
            tg(plank, role="floor", collide=True)
        else:
            kit.dup(plank, loc, (ang, 0, 0))
        t += 0.165
    # 栏杆：望柱每 1 m、上中下三道扶手、竖杆间距 0.1
    post = kit.beveled_box((0.12, 0.12, 1.57), (0, 0, 0), None, red, "FTN_拱桥%s_望柱" % tag_zh, anchor="bottom",
                           width=0.008)
    kit.apply_modifiers(post)
    tg(post, role="railing", float_ok=True, x_note="望柱下端插进拱梁")
    fin = lathe2([(0, 0), (0.07, 0), (0.08, 0.04), (0.06, 0.08), (0.075, 0.14, 0.2), (0.04, 0.2), (0.012, 0.26),
                  (0, 0.27)], 16, (0, 0, 0), M_GOLD, "FTN_拱桥%s_宝珠" % tag_zh, flutes=6)
    bar = kit.box((0.022, 0.022, 0.97), (0, 0, 0), None, red, "FTN_拱桥%s_竖杆" % tag_zh, anchor="bottom")
    first_post = True
    first_bar = True
    for s in (-1, 1):
        xs = x + s * 0.8
        for k in range(9):
            tt = L * k / 8
            loc = (xs, y0 + tt, zd(tt) - 0.36)
            if first_post:
                post.location = loc
                fin.location = (xs, y0 + tt, zd(tt) + 1.21)
                first_post = False
            else:
                kit.dup(post, loc)
                kit.dup(fin, (xs, y0 + tt, zd(tt) + 1.21))
        for zz, sec in ((1.15 - 0.05, (0.05, 0.1)), (0.1, (0.04, 0.06))):   # 只留顶扶手和底杆，中间不设横杆（免得踩）
            path = [(xs, y0 + t_, zd(t_) + zz) for t_ in S]
            o = kit.sweep(path, [(-sec[0], -sec[1] / 2), (sec[0], -sec[1] / 2), (sec[0], sec[1] / 2),
                                 (-sec[0], sec[1] / 2)], mat=red, name="FTN_拱桥%s_扶手" % tag_zh)
            tg(o, role="railing", float_ok=True, x_keep_web=True)
        tt = 0.05
        while tt < L - 0.04:          # 竖杆 0.1 m 等距、不在望柱处跳空：杆宽 0.022，净缝 0.078 ≤ 0.09
            loc = (xs, y0 + tt, zd(tt) + 0.13)
            if first_bar:
                bar.location = loc
                first_bar = False
            else:
                kit.dup(bar, loc)
            tt += 0.1
    tg(bar, role="railing", float_ok=True)
    tg(fin, float_ok=True)
    tg(post, role="railing", float_ok=True, x_note="望柱下端插进拱梁")
    FTN_v8b.vertical_grain(post)             # v8b：立柱木纹竖着走
    FTN_v8b.vertical_grain(bar)
    kit.use(kit.collection("FTN_锦鲤池", CODE))


# ================================================================== 减面（网页版、手机版）
def _all_mesh(coll):
    return [o for o in kit._objs(coll) if o.type == "MESH"]


def tri_count(coll):
    return kit.stats(coll)["tris_total"]


def bake_modifiers(coll):
    for o in _all_mesh(coll):
        if o.modifiers and not any(m.type == "ARMATURE" for m in o.modifiers):
            if o.data.users > 1:
                o.data = o.data.copy()
            kit.apply_modifiers(o)


def decimate_to(coll, target, keep_roles=("water", "glass"), min_tris=200, keep_flag=None, once=False):
    """把集合减到约 target 个三角（实例按份数算）。共用网格只减一次，所有使用者换新网格。
    once=True（v6c 手机档用）：没减到数要再迭代时，回到进来时的原网格、按累乘比例重减，每份网格只减一轮。"""
    bake_modifiers(coll)
    src_of, cum = {}, {}
    def ntri(me):
        return sum(len(p.vertices) - 2 for p in me.polygons)

    for it in range(6):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        users, arms = {}, []
        for o in _all_mesh(coll):
            if any(m.type == "ARMATURE" for m in o.modifiers):
                arms.append(o)
            else:
                users.setdefault(o.data, []).append(o)
        tri = {me: ntri(me) for me in users}
        at = {o: ntri(o.evaluated_get(dg).data) for o in arms}
        total = sum(tri[me] * len(us) for me, us in users.items()) + sum(at.values())
        if total <= target * 1.02:
            return total
        heavy = {me: us for me, us in users.items()      # 只留水面（x_water_kind）和玻璃不减；水柱水花照减
                 if tri[me] > min_tris and not any(u.get("x_water_kind") or u.get("role") == "glass"
                                                   or (keep_flag and u.get(keep_flag)) for u in us)}
        harm = [o for o in arms if at[o] > min_tris and not (keep_flag and o.get(keep_flag))]
        hv = sum(tri[me] * len(us) for me, us in heavy.items()) + sum(at[o] for o in harm)
        fixed = total - hv
        if hv <= 0:
            return total
        r = max(0.02, min(1.0, (target - fixed) / hv))
        kit.log("减面第 %d 轮：现 %d，固定 %d，可减 %d，比例 %.3f" % (it + 1, total, fixed, hv, r))
        for u in harm:   # 带骨骼的鱼：减面修改器放在最前面（导出时应用，骨骼保留）
            ds = [m for m in u.modifiers if m.type == "DECIMATE"]
            if not ds:
                d = u.modifiers.new("减面", "DECIMATE")
                d.ratio = r
                u.modifiers.move(len(u.modifiers) - 1, 0)
            else:
                ds[0].ratio = max(0.005, ds[0].ratio * r)
        for me, us in heavy.items():
            src = src_of.get(me, me) if once else me
            rr = cum.get(src, 1.0) * r if once else r
            tmp = bpy.data.objects.new("_减面临时", src)
            bpy.context.scene.collection.objects.link(tmp)
            d = tmp.modifiers.new("减面", "DECIMATE")
            d.ratio = rr
            d.use_collapse_triangulate = True
            dg = bpy.context.evaluated_depsgraph_get()
            nm = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            nm.name = src.name + "_减"
            if once:
                src_of[nm], cum[src] = src, rr
            for u in us:
                u.data = nm
            bpy.data.objects.remove(tmp, do_unlink=True)
    return eval_tris(coll)


def thin_islands(coll, keep_every, keys=("滴水", "落珠", "喷水弧", "落点水花", "海豚吐水"), max_verts=40):
    """把水珠一类的小连通块只留 1/keep_every（水柱管子这种大块不动）。共用网格只处理一次。"""
    done = set()
    for o in _all_mesh(coll):
        if not any(k in o.name for k in keys) or o.data.name in done:
            continue
        done.add(o.data.name)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        seen = set()
        kill = []
        idx = 0
        for v in bm.verts:
            if v.index in seen:
                continue
            comp, stack = [], [v]
            seen.add(v.index)
            while stack:
                x = stack.pop()
                comp.append(x)
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if y.index not in seen:
                        seen.add(y.index)
                        stack.append(y)
            if len(comp) < max_verts:
                if idx % keep_every:
                    kill += comp
                idx += 1
        bmesh.ops.delete(bm, geom=kill, context="VERTS")
        bm.to_mesh(o.data)
        bm.free()


def pre_decimate(coll, key, ratio, flag="x_keep_web", pick=None, min_tris=0):
    """名字含 key（或 pick(o) 为真）的物体（共用网格只处理一次）先单独减到 ratio，并标 flag，后面统一减面时不再动。
    网格不超过 min_tris 三角的只标 flag、不减。"""
    done = set()
    for o in _all_mesh(coll):
        if not (pick(o) if pick else key in o.name):
            continue
        o[flag] = True
        if o.data.name in done:
            continue
        done.add(o.data.name)
        me = o.data
        if sum(len(q.vertices) - 2 for q in me.polygons) <= min_tris:
            continue
        tmp = bpy.data.objects.new("_预减临时", me)
        bpy.context.scene.collection.objects.link(tmp)
        d = tmp.modifiers.new("减面", "DECIMATE")
        d.ratio = ratio
        d.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        nm = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        nm.name = me.name + "_预减"
        done.add(nm.name)             # v6b 修：换上新网格后别的使用者不再重复减
        bpy.data.objects.remove(tmp, do_unlink=True)
        for u in _all_mesh(coll):
            if u.data is me:
                u.data = nm


def eval_tris(coll):
    """按导出效果数三角（带骨骼鱼的减面修改器也算进去）。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    t = 0
    for o in _all_mesh(coll):
        t += sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
    return t


def qa_ground():
    """只给检查图用的草地（放在场景根集合，不进 FTN 集合：不统计、不导出）。"""
    sc = bpy.context.scene.collection
    outer = [(-70, -90), (100, -90), (100, 130), (-70, 130)]
    holes = [[(FC.x + 9.06 * math.cos(2 * math.pi * k / 96), FC.y + 9.06 * math.sin(2 * math.pi * k / 96))
              for k in range(96)],
             [(-30.95, 53.05), (23.95, 53.05), (23.95, 79.95), (-30.95, 79.95)],
             ellipse_ring(KC[0], KC[1], KA, KB, -1.58, 96)]
    g = kit.extrude_polygon(outer, -0.05, -0.002, "草坪", "_QA地面_不导出", coll=sc, holes=holes)
    return g


def zone_check_vertex(coll, code, tol=0.05, cap=4000):
    """按网格顶点（世界坐标）查越界：库的 zone_check 用包围盒角点，圆形/椭圆物体角点会落到圆外误报。"""
    zones = plan.zones(code)
    dg = bpy.context.evaluated_depsgraph_get()
    bad = []
    for o in kit._objs(coll):
        if o.type == "MESH":
            me = o.evaluated_get(dg).data
            vs = me.vertices
            step = max(1, len(vs) // cap)
            pts = [o.matrix_world @ vs[i].co for i in range(0, len(vs), step)]
        elif o.type == "LIGHT":
            pts = [o.matrix_world.translation]
        else:
            continue
        out = 0
        for p in pts:
            if not any(z["z"][0] - tol <= p.z <= z["z"][1] + tol and plan.point_in_polygon((p.x, p.y), z["polygon"], tol)
                       for z in zones):
                out += 1
        if out:
            bad.append(dict(name=o.name, verts_out=out, of=len(pts)))
    return dict(ok=not bad, outside=bad, method="顶点")


# ================================================================== 主程序
def keep_fish(coll, flag):
    """鱼、海龟、蝠鲼打上保留标记：最后一轮整体减面不许再动（分档时已经单独减过一次）。"""
    def isfish(o):
        while o:
            if o.get("anim") == "fish" or any(k in o.name for k in ("鱼群", "海龟", "蝠鲼")):
                return True
            o = o.parent
        return False
    n = 0
    for o in _all_mesh(coll):
        if isfish(o):
            o[flag] = True
            n += 1
    kit.log("保住鱼 %d 件" % n)


def light_arcs(coll, flag, rows=(0, 3, 6, 10, 14)):
    """蛙龟喷水弧：整体减面会把细水管压成三角锥。按建法（每条 15 圈、每圈 6 点）抽成 5 圈 3 点的轻管，并保住。"""
    o = next((o for o in _all_mesh(coll) if o.name == "FTN_喷泉_蛙龟喷水弧"), None)
    if not o or len(o.data.vertices) % 90:
        kit.log("水弧轻版没做（顶点数对不上）")
        return
    me = o.data
    co = [v.co.copy() for v in me.vertices]
    verts, faces, uvs = [], [], []
    for a in range(len(co) // 90):
        b = len(verts)
        verts += [co[a * 90 + r * 6 + k] for r in rows for k in (0, 2, 4)]
        for i in range(len(rows) - 1):
            for k in range(3):
                k1 = (k + 1) % 3
                faces.append((b + i * 3 + k, b + i * 3 + k1, b + i * 3 + 3 + k1, b + i * 3 + 3 + k))
                v0, v1 = rows[i] / 14, rows[i + 1] / 14
                uvs.append(((k / 3, v0), ((k + 1) / 3, v0), ((k + 1) / 3, v1), (k / 3, v1)))
    nm = bpy.data.meshes.new(me.name + "_轻")
    nm.from_pydata(verts, [], faces)
    uvl = nm.uv_layers.new(name=me.uv_layers.active.name if me.uv_layers.active else "UVMap")
    for poly, uv in zip(nm.polygons, uvs):
        poly.use_smooth = True
        for li, c in zip(poly.loop_indices, uv):
            uvl.data[li].uv = c
    for m in me.materials:
        nm.materials.append(m)
    o.data = nm
    o[flag] = True


def keep_shape(coll, flag, want=360):
    """带洞的地面、池壁、压顶：整体减面会把面拉过水面盖住水。超过 want 面的单独减到 want，之后保住。"""
    names = ("泳池_压顶石", "鱼缸_压顶石", "泳池_池边平台", "锦鲤池_池岸池底", "喷泉_外池壁", "锦鲤池_小岛", "锦鲤池_小岛草皮")
    for o in [o for o in _all_mesh(coll) if o.name.split(".")[0] in ["FTN_" + k for k in names]]:
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        kit.log("保形 %s %d 面" % (o.name, n))
        pre_decimate(coll, None, want / max(n, want), flag=flag, pick=lambda q, t=o: q == t, min_tris=want)


SOFT_PAT = ("苔|蕨|绣球|草丛|薰衣草|鸢尾|菖蒲|小花(?!环)|花盆花|花箱花|藤叶|花架_玫瑰|紫藤|藤干|樱花|水草|睡莲|珊瑚|气泡|水珠|主喷水|落珠|水花|滴水|吐水|"
            "顶雾|水帘|白沫|水膜|涟漪|水纹|鱼_|鱼群|海龟|蝠鲼|水柱|水面|海星|喷水弧|卵石|置石|池石|礁石|远礁|棕榈(?!花盆)|绿植|垂藤|pachira|fern|flower|grass|leaf|ivy|hydrangea|shrub|rose")
WHOLE_PAT = "法式门|泳池小屋_机房门|泳池小屋_窗|铺地|平台|压顶|压梁|池岸|池底|池沿|小岛|池壁|层台|台阶|墙"   # 形状一动就露窟窿、盖水
ORN_PAT = "浮雕|扇贝纹|大扇贝|凸圆饰|卷叶|花环|花托|串珠|素材_|蛙|海豚"


def mesh_area(me):
    return sum(p.area for p in me.polygons)


def is_hard(o):
    s = o.name + " " + o.data.name
    return not (o.get("x_water_kind") or o.get("role") == "water" or o.get("anim") == "fish"
                or re.search(SOFT_PAT, s) or re.search(ORN_PAT, s))


def hard_refs(coll):
    """减任何面之前：记下每件硬件的原网格。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ref = {}
    for o in _all_mesh(coll):
        if is_hard(o):
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg) if o.modifiers else o.data
            ref[o.name] = me
    return ref


def keep_hard(coll, flag, ref):
    """硬件整体减面会被吃破。逐个网格单独减，面积留在原件的 0.93～1.03 倍，之后打保留标记不许再动。"""
    done = set()
    for o in _all_mesh(coll):
        if o.name not in ref or o.data.name in done:
            continue
        cur, src = o.data, ref[o.name]
        a0 = mesh_area(src)
        ok = lambda m: 0.93 * a0 <= mesh_area(m) <= 1.03 * a0
        ntri = lambda m: sum(len(p.vertices) - 2 for p in m.polygons)
        users = sum(1 for u in _all_mesh(coll) if u.data is cur)
        whole = "池岸池底" in o.name or bool(re.search("锦鲤池_小岛(草皮)?$", o.name)) or ntri(src) * users <= 500 or (bool(re.search(WHOLE_PAT, o.name)) and ntri(src) <= 500)
        floor = 700 if re.search("层台|外池壁", o.name) else 0
        best = src if whole or not ok(cur) or ntri(cur) > ntri(src) or ntri(cur) < floor else cur
        base = best
        if a0 > 0 and not whole and ntri(base) > 48:
            lo, hi = 0.02, 1.0
            for _ in range(6):
                mid = (lo + hi) / 2
                m = FTN_lod.G._deci(base, mid, base.name + "_硬")
                if len(m.polygons) >= 4 and ntri(m) >= floor and ok(m):
                    best, hi = m, mid
                else:
                    lo = mid
        for u in _all_mesh(coll):
            if u.data is cur:
                u.data = best
                u[flag] = True
        done.add(best.name)


def hard_report(coll, ref):
    now = {o.name: o for o in _all_mesh(coll)}
    gone = [n for n in ref if n not in now]
    low = sorted((mesh_area(now[n].data) / max(mesh_area(ref[n]), 1e-9), n) for n in ref if n in now)
    bad = [(round(r, 3), n) for r, n in low if r < 0.9]
    kit.log("硬件账：%d 件，没了 %d，面积不足九成 %d，最小 %.3f" % (len(ref), len(gone), len(bad), low[0][0] if low else 0))
    kit.log("硬件没了：%s" % gone[:40])
    kit.log("硬件不足：%s" % bad[:40])


def thin_cards(coll):
    """手机档：卡片小鱼群每三条去一条，整条删，留下的鱼形不变。"""
    for o in _all_mesh(coll):
        if "鱼群_大" not in o.name:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        per = 6 if all(len(f.verts) == 4 for f in bm.faces) else 12      # 每条鱼 6 个四边面
        kill = [f for i, f in enumerate(bm.faces) if (i // per) % 3 == 2]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(o.data)
        bm.free()


def build_web(code, coll, out_dir):
    thin_islands(coll, 3)
    thin_islands(coll, 3, keys=("中央主喷水芯", "溅珠"))
    FTN_lod.apply(types.SimpleNamespace(**globals()), coll, 1)
    keep_fish(coll, "x_keep_web")
    light_arcs(coll, "x_keep_web")
    pre_decimate(coll, "顶饰金海豚", 0.2)          # 检查 P2：顶饰海豚网页比例 0.2，之后保住不再减
    pre_decimate(coll, "喷泉_凹底_", 1.0, min_tris=10**9)   # 凹带整圈不减：一减弦就陷进台壁
    fz_ = bpy.data.collections.get("FTN_喷泉")
    if fz_:
        decimate_to(fz_, 40000, min_tris=100, keep_flag="x_keep_web")
        for o_ in fz_.all_objects:
            if o_.type == "MESH":
                o_["x_keep_web"] = True
    pre_decimate(coll, "樱花树", 0.11)
    if eval_tris(coll) > 142000:
        decimate_to(coll, 140000, min_tris=100, keep_flag="x_keep_web")
    web_t = eval_tris(coll)
    web = kit.export_glb(os.path.join(out_dir, code + ".glb"), coll, root=code)
    web["tris"] = web_t
    return web


def build_mobile(code, out_dir, qa=True):
    """v6c：手机档重开刚存的高精 FTN.blend（不存盘），从高精网格只减一轮：
    原来是网页减过的网格再减、减面函数里还会迭代重减，名字成了「_减_减_减」。"""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out_dir, code + ".blend"))
    coll = bpy.data.collections[code]
    kit.use(coll)
    lights = [o for o in kit._objs(coll) if o.type == "LIGHT"]
    for li in lights:
        li.hide_render = False
    ref = hard_refs(coll)
    FTN_lod.apply(types.SimpleNamespace(**globals()), coll, 2)
    thin_islands(coll, 3)            # 同网页档：水珠先留 1/3
    thin_islands(coll, 6, keys=("主喷水",))
    # 去掉竖杆、驳接座、垂藤、绿植等小件（鱼全留，网页要让鱼游）
    drop = ("涟漪", "水下水草", "远礁", "海星", "竖杆", "垂藤", "池边绿植", "睡莲花", "浅滩水草", "顶部水花", "串珠", "落点水花", "落点涟漪")
    for o in list(kit._objs(coll)):
        if any(k in o.name for k in drop) or ("毛巾" in o.name and "毛巾架" not in o.name):
            bpy.data.objects.remove(o, do_unlink=True)
    bridge_bar_panels()              # 合装 A5：手机版也要有竖杆（贴图板代替一根根竖杆）
    thin_islands(coll, 2)
    bake_modifiers(coll)
    K = "x_keep_mob"
    for o in kit._objs(coll):
        if "气泡" in o.name:          # v8：气泡不减面，和电脑档一样
            o[K] = True
    light_arcs(coll, K, rows=(0, 7, 14))
    keep_fish(coll, K)
    thin_cards(coll)
    keep_hard(coll, K, ref)
    thin_islands(coll, 2, keys=("喷水弧_水珠",))
    pre_decimate(coll, "顶饰金海豚", 0.06, flag=K)        # 检查 v6b P2-1：高精 5000 → 约 500，只减一轮
    # 网页档保住不减的件（扇贝杯、金柱、主喷水、桥扶手拱梁、伞杆）：手机按约 0.28 一轮减，≤60 三角的不减
    pre_decimate(coll, None, 0.28, flag=K, pick=lambda o: o.get("x_keep_web") and not o.get(K), min_tris=60)
    if eval_tris(coll) > 37500:
        decimate_to(coll, 36800, min_tris=40, keep_flag=K, once=True)
    # 兜底：还超就只抽这轮新加的小件，隔一个删一个（鱼和旧节点名不动）
    for keys in (("苔团",), ("锦鲤池_蕨",), ("锦鲤池_绣球",), ("浮雕_立柱花托",), ("浮雕_小花环",),
                 ("锦鲤池_草丛", "锦鲤池_薰衣草"), ("鸢尾", "菖蒲"), ("水草丛",), ("置石",)):
        if eval_tris(coll) <= 37900:
            break
        hit = sorted((o for o in kit._objs(coll) if o.type == "MESH" and any(k in o.name for k in keys)), key=lambda o: o.name)
        for i, o in enumerate(hit):
            if i % 2:
                bpy.data.objects.remove(o, do_unlink=True)
        kit.log("手机兜底抽稀 %s，现 %d" % (keys[0], eval_tris(coll)))
    FTN_pbr.slim_mobile(types.SimpleNamespace(**globals()), coll)
    hard_report(coll, ref)
    mob_t = eval_tris(coll)
    mob = kit.export_glb(os.path.join(out_dir, code + "-手机.glb"), coll, root=code)
    mob["tris"] = mob_t
    if qa:
        for li in lights:
            li.hide_render = True
        kit.qa_render(os.path.join(ROOT, "qa", "modules", code, "手机档顶饰近景_v6c.png"), (2.6, -49.6, 6.3),
                      (0.0, -46.0, 6.25), 40.0, world="day")
    return mob


def settle(coll, code):
    """清悬空和越界。和别的网格真相交的＝插在上面，记 float_ok；离空的落到下面的面上；出界的岸边花草往池心挪。"""
    from mathutils.bvhtree import BVHTree

    def world(o):
        me = o.data
        M = o.matrix_world
        return [M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]

    bpy.context.view_layer.update()
    meshes = [o for o in kit._objs(coll) if o.type == "MESH"]
    box = {}
    for o in meshes:
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        box[o.name] = [min(p[i] for p in ws) for i in range(3)] + [max(p[i] for p in ws) for i in range(3)]
    trees = {}

    def tree(o):
        if o.name not in trees:
            trees[o.name] = BVHTree.FromPolygons(*world(o))
        return trees[o.name]

    stuck = moved = 0
    for it in kit.floating_check(coll):
        o = bpy.data.objects[it["name"]]
        a = box[o.name]
        near = [q for q in meshes if q is not o and q.get("anim") != "fish" and not q.get("x_water_kind")
                and q.get("role") not in ("water", "glass") and q.get("web_role") not in ("water", "glass")
                and all(box[q.name][i] <= a[i + 3] and box[q.name][i + 3] >= a[i] for i in range(3))]
        if any(tree(o).overlap(tree(q)) for q in near):
            o["float_ok"] = True
            stuck += 1
        elif it["gap"] < 2.0:
            o.location.z -= it["gap"] + 0.004
            moved += 1
    pulled = dropped = 0
    keys = ("苔团", "蕨", "绣球", "菖蒲", "鸢尾", "草丛", "薰衣草", "小花")
    for step in range(9):
        bpy.context.view_layer.update()
        bad = [bpy.data.objects[n["name"]] for n in zone_check_vertex(coll, code)["outside"]]
        bad = [o for o in bad if "锦鲤池" in o.name and any(k in o.name for k in keys) and o.parent is None]
        if not bad:
            break
        for o in bad:
            if step == 8:
                bpy.data.objects.remove(o, do_unlink=True)
                dropped += 1
                continue
            v = Vector((KC[0] - o.location.x, KC[1] - o.location.y, 0)).normalized() * 0.2
            o.location.x += v.x
            o.location.y += v.y
            pulled += 1
    kit.log("收边：插在别的件上 %d，落到面上 %d，岸草内挪 %d 步次、删 %d" % (stuck, moved, pulled, dropped))


def main():
    args = kit.parse_args([("code", CODE)])
    code = args.code
    if os.environ.get("FTN_ONLY_MOBILE"):
        # v6c：只重出手机档（高精 blend、网页 glb 不动），统计里只改 mobile_glb 一项
        mob = build_mobile(code, args.out, qa=not args.no_render)
        p = os.path.join(args.out, code + ".stats.json")
        with open(p, encoding="utf-8") as f:
            S = json.load(f)
        S["mobile_glb"] = mob
        with open(p, "w", encoding="utf-8") as f:
            json.dump(S, f, ensure_ascii=False, indent=1)
        kit.log("只出手机档：%s 三角" % mob.get("tris"))
        return
    if os.environ.get("FTN_ONLY_TIERS"):
        # 只从已存的高精 blend 重出网页、手机两档；anim.json 和高精不动
        bpy.ops.wm.open_mainfile(filepath=os.path.join(args.out, code + ".blend"))
        coll = bpy.data.collections[code]
        kit.use(coll)
        for li in [o for o in kit._objs(coll) if o.type == "LIGHT"]:
            li.hide_render = False
        web = build_web(code, coll, args.out)
        mob = build_mobile(code, args.out, qa=False)
        p = os.path.join(args.out, code + ".stats.json")
        with open(p, encoding="utf-8") as f:
            S = json.load(f)
        S["web_glb"], S["mobile_glb"] = web, mob
        with open(p, "w", encoding="utf-8") as f:
            json.dump(S, f, ensure_ascii=False, indent=1)
        kit.log("只出两档：网页 %s；手机 %s" % (web.get("tris"), mob.get("tris")))
        return
    part = os.environ.get("FTN_PART")
    if part:
        kit.reset_scene()
        coll = kit.use(kit.collection(code))
        for p_ in part.split(","):
            {"fountain": build_fountain, "pool": build_pool, "koi": build_koi}[p_]()
            kit.use(coll)
        for li in [o for o in kit._objs(coll) if o.type == "LIGHT"]:
            li.hide_render = True
        FTN_pbr.apply(types.SimpleNamespace(**globals()), coll)
        qa_ground()
        d_ = os.path.join(ROOT, "blender", "out", "r5草稿")
        os.makedirs(d_, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d_, "FTN-%s.blend" % part.replace(",", "-")), compress=True)
        kit.log("草稿 %s：%d 三角" % (part, eval_tris(coll)))
        return
    kit.reset_scene()
    coll = kit.use(kit.collection(code))
    build_fountain()
    kit.use(coll)
    build_pool()
    kit.use(coll)
    build_koi()
    kit.use(coll)
    # 对象名一律加 FTN_ 前缀（和 ROOF 等别的块不重名）；鱼的 x_water 跟着改
    for o in list(kit._objs(coll)):
        if not o.name.startswith("FTN_"):
            o.name = "FTN_" + o.name
        xw = o.get("x_water")
        if xw and not xw.startswith("FTN_"):
            o["x_water"] = "FTN_" + xw
    FISH[:] = [(o, sp, poly, zr, ("FTN_" + b) if not b.startswith("FTN_") else b) for o, sp, poly, zr, b in FISH]
    WATER_OBJS[:] = [o.name for o in kit._objs(coll) if o.get("x_water_kind")]
    night = [o for o in kit._objs(coll) if o.type == "LIGHT"]
    for li in night:
        li.hide_render = True      # 白天检查图不开夜灯
    settle(coll, code)
    FTN_pbr.apply(types.SimpleNamespace(**globals()), coll)
    qa_ground()
    zcv = zone_check_vertex(coll, code)
    kit.log("按顶点查越界：%d 个" % len(zcv["outside"]))
    cams = {c["name_zh"]: c for c in plan.module(code)["check_cams"]}
    views = [(nm, tuple(c["pos"]), tuple(c["target"]), 24.0) for nm, c in cams.items()]
    views += [("近景_喷泉金青蛙", (9.5, -53.5, 1.7), (2.5, -47.5, 1.9), 35.0),
              ("近景_锦鲤池红桥", (44.0, 86.0, 1.7), (52.0, 95.0, 0.6), 24.0),
              ("近景_鱼缸墙", (9.0, 69.0, 1.6), (2.0, 74.0, -0.6), 24.0),
              ("近景_喷泉顶部雕塑", (5.5, -53.0, 5.2), (0.0, -46.0, 5.6), 35.0),
              ("顶饰近景_v5", (2.6, -49.6, 6.3), (0.0, -46.0, 6.25), 40.0),
              ("锦鲤池和桥_v6b", (40.0, 83.5, 2.3), (52.0, 97.0, -0.1), 24.0),     # v6b：同 v6 机位；v6 两张图不重出
              ("石头近景_v6b", (40.5, 87.0, 1.3), (44.5, 91.0, -0.1), 35.0),
              ("近景_泳池小屋", (-16.5, 60.0, 1.6), (-22.0, 62.8, 1.2), 24.0)]
    ne_, args.no_export = args.no_export, True
    st = kit.finish(code, coll, args, views=views)
    args.no_export = ne_
    for li in night:
        li.hide_render = False
    out_dir = args.out
    # 夜景检查图
    if not args.no_render:
        kit.qa_render(os.path.join(ROOT, "qa", "modules", code, "夜景_喷泉.png"), (18, -66, 2.2), (0, -46, 3), 24.0,
                      world="night")
        if not args.quick:
            kit.qa_render(os.path.join(ROOT, "qa", "modules", code, "夜景_泳池.png"), (26, 50, 2.5), (0, 66, 0), 24.0,
                          world="night")
    hi_tris = st["tris_total"]
    FN = [(o.name, sp, poly, zr, body) for o, sp, poly, zr, body in FISH]
    # 网页版
    web = None
    mob = None
    if not args.no_export:
        web = build_web(code, coll, out_dir)
        mob = build_mobile(code, out_dir, qa=not args.no_render)
    # 网页动画用的旁注（鱼游动范围、水面节点）
    anim = {
        "fountains": [{"node": "FTN_FOUNTAIN_WATER", "center": [FC.x, FC.y, 7.85], "basin_radius": 9.0, "tiers": 3,
                       "kind": "tiered"}],
        "waters": [{"node": n, "kind": k} for n, k in (("FTN_FOUNTAIN_BASIN_WATER", "pond"), ("FTN_POOL_WATER", "pool"),
                                                         ("FTN_FISHPOOL_WATER", "pond"), ("FTN_TOUCH_WATER", "pond"),
                                                         ("FTN_KOI_WATER", "pond"))],
        "fish": [],
    }
    groups = {}
    for fn, sp, poly, zr, body in FN:
        groups.setdefault((sp, body, str([tuple(p_) for p_ in poly]), str(tuple(zr))), dict(nodes=[], range=[[round(x, 2), round(y, 2)] for x, y in poly],
                                           z=[round(zr[0], 2), round(zr[1], 2)]))["nodes"].append(fn)
    for (sp, body, _p, _z), g in groups.items():
        anim["fish"].append(dict(species=sp, water=body, count=len(g["nodes"]), nodes=g["nodes"], range=g["range"],
                                 z=g["z"]))
    with open(os.path.join(out_dir, code + ".anim.json"), "w", encoding="utf-8") as f:
        json.dump(anim, f, ensure_ascii=False, indent=1)
    # 统计补写
    p = os.path.join(out_dir, code + ".stats.json")
    with open(p, encoding="utf-8") as f:
        S = json.load(f)
    S["hi_tris"] = hi_tris
    S["zone_check_vertex"] = zcv
    S["web_glb"] = web
    S["mobile_glb"] = mob
    S["water_nodes"] = WATER_OBJS
    S["night_lights"] = len(LIGHTS)
    S["fish"] = [dict(name=fn, species=sp, water=body) for fn, sp, poly, zr, body in FN]
    S["budget"] = dict(desktop=145000, mobile=38000, tex_sets=6)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(S, f, ensure_ascii=False, indent=1)
    kit.log("高精 %d 三角；网页 %s；手机 %s" % (hi_tris, web and web.get("tris"), mob and mob.get("tris")))
    if st["zone_check"].get("outside"):
        print("越界物体：", [o["name"] for o in st["zone_check"]["outside"]][:30])
    if st["floating"]:
        print("悬空物体：", st["floating"][:30])


main()

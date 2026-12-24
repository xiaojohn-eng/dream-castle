# -*- coding: utf-8 -*-
"""
ROOF.py —— 梦想城堡别墅 · 屋顶层 建模脚本（照 _template.py 抄的）

范围：总图 modules[ROOF]（RF_GATE、RF_DECK_S/W/E、RF_POOLHOUSE、RF_POOLDECK、POOL_OVER）。
做的：架空层（支墩+面板）和平台面层、抬高无边泳池（池体、池壁 WRF_012/013/014、溢水堰、E14 中间台、
下沉接水台、透明池底、池壁灯、水面）、E5/E31 池侧玻璃挡板和接水台护栏、池南 y=19.2 玻璃泳池护栏和两扇
外开自闭自锁门、星星镂空顶棚（三层错开、8 根柱；高精版真开洞，网页版带透明度贴图薄板）、琴房采光井和栏杆、
西平台躺椅区、东平台户外餐桌、泳池更衣淋浴间（两更衣、两淋浴、一卫生间、毛巾柜，架空层平衡水箱）、
门楼塔钟房（十二生肖大钟机芯、梯井护栏）、塔顶观星台（垛口内侧透明护栏、梯井护栏和门禁小门、望远镜）。

跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/ROOF.py" -- [--quick] [--no-render] [--no-export]
     [--views 01,02] [--ronly 1]
产物：blender/out/ROOF.blend（高精）、ROOF.glb（网页桌面）、ROOF-手机.glb、ROOF.stats.json；检查图 qa/modules/ROOF/
"""
import os
import sys
import math
import json
import random

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
from mathutils import Vector, Matrix   # noqa: E402
from mathutils.bvhtree import BVHTree   # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402
import parts    # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ROOF_r5 as r5   # noqa: E402  第 5 版：度假泳池（马赛克、星星顶棚、躺椅花树、小黄鸭）


class _Glob:
    """让 ROOF_r5 读写本脚本的全局量。"""
    def __getattr__(self, k):
        return globals()[k]

    def __setattr__(self, k, v):
        globals()[k] = v


r5.R = _Glob()

CODE = "ROOF"
NAME_ZH = "屋顶层"
NORTH_TOP = 11.95  # 接水台北护栏顶，和两侧挡板齐（v4；原 是 11.10）
P = "ROOF_"
SZ = 9.15          # 屋面结构板顶
FZ = 10.35         # 平台完成面
WZ = 10.75         # 水面
OUT = os.path.join(ROOT, "blender", "out")
TEX = os.path.join(OUT, "ROOF_tex")
DEV = []           # 我定的、和总图写法不一样的地方
HI_ONLY = []       # 只进高精版的物体（藏在架空层里、看不见的）
SMALL = []         # 手机版去掉的小件
FENCE = []         # 池南护栏所有件（扫缝用）
OBS_GUARD = []     # 观星台垛口护栏
BAFFLE = []        # 池侧挡板 + 接水台北护栏
PANELS = []        # 顶棚星星板实例 (物体, 类型)
OBS_FIXED = []     # 观星台上能站能踩的固定件（量离护栏）
ROOT_COLL = None


def dev(s):
    DEV.append(s)
    kit.log("【定】" + s)


# =========================================================================== 材质
def img_mat(name, img, rough=0.3, metal=0.0, alpha=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    if alpha:
        rd = nt.nodes.new("ShaderNodeMath")
        rd.operation = "ROUND"
        nt.links.new(tx.outputs["Alpha"], rd.inputs[0])
        nt.links.new(rd.outputs[0], bs.inputs["Alpha"])
        m.surface_render_method = "DITHERED"
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    return m


def save_img(name, w, h, arr, path):
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(arr.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    im.filepath = path
    return im


def make_mosaic():
    """自制深灰玻璃马赛克：1 m × 1 m 一张，2.5 cm 一块（40×40），浅灰缝，块与块明暗冷暖略不同。"""
    import numpy as np
    os.makedirs(TEX, exist_ok=True)
    N = 1024
    t = N / 40.0
    rng = np.random.default_rng(11)
    base = np.array([[0.20, 0.215, 0.23], [0.17, 0.18, 0.195], [0.25, 0.26, 0.27], [0.19, 0.22, 0.25],
                     [0.14, 0.15, 0.16]])
    pick = rng.choice(len(base), size=(40, 40), p=[0.34, 0.28, 0.14, 0.14, 0.10])
    var = rng.normal(0, 0.018, size=(40, 40, 1))
    tile = base[pick] + var
    yy, xx = np.mgrid[0:N, 0:N]
    ix = (xx / t).astype(int).clip(0, 39)
    iy = (yy / t).astype(int).clip(0, 39)
    gx = xx - ix * t
    gy = yy - iy * t
    col = tile[iy, ix]
    edge = np.minimum(np.minimum(gx, t - gx), np.minimum(gy, t - gy))
    shade = np.clip(edge / 4.0, 0, 1)[..., None] * 0.08 + 0.94          # 块边略暗（圆边）
    col = col * shade
    grout = (edge < 1.6)[..., None]
    col = np.where(grout, np.array([0.47, 0.47, 0.46]), col)
    rgba = np.concatenate([np.clip(col, 0, 1), np.ones((N, N, 1))], axis=2).astype(np.float32)
    im = save_img("ROOF_深灰马赛克", N, N, rgba, os.path.join(TEX, "深灰马赛克_1m.png"))
    return img_mat("ROOF_深灰马赛克", im, rough=0.16)


def build_materials():
    global MOSAIC, STONE, WOOD, GOLD, STEEL, TEAK, WHITE, GLASS, FROST, WATER, BRASS, IRON, CONC, CANVAS
    global NAVY, LAMP, LAMP_RED, SOIL, HDPE, GRATE, SOFT, PAPER
    MOSAIC = make_mosaic()
    STONE = mat.finish("火烧面浅灰石材")
    WOOD = mat.finish("防滑户外木")
    GOLD = mat.paint("#C8AB72", 0.30, name="ROOF_香槟金铝", metallic=1.0)
    STEEL = mat.paint("#C9CDD0", 0.22, name="ROOF_不锈钢", metallic=1.0)
    TEAK = mat.paint("#B27E50", 0.55, name="ROOF_柚木")
    WHITE = mat.paint("#F1EFE9", 0.6, name="ROOF_白漆")
    GLASS = mat.get("玻璃_清")
    FROST = mat.get("玻璃_磨砂")
    WATER = mat.get("水_泳池")
    BRASS = mat.get("黄铜_拉丝")
    IRON = mat.get("漆金属_黑")
    CONC = mat.paint("#9C9A95", 0.85, name="ROOF_混凝土")
    CANVAS = mat.paint("#EFE9DC", 0.85, name="ROOF_白帆布")
    NAVY = mat.paint("#22385A", 0.85, name="ROOF_藏青毛巾")
    SOIL = mat.paint("#3B2C22", 0.95, name="ROOF_种植土")
    HDPE = mat.paint("#5C6870", 0.6, name="ROOF_水箱灰")
    GRATE = mat.paint("#8E9396", 0.35, name="ROOF_格栅", metallic=1.0)
    SOFT = mat.paint("#E8E1D2", 0.9, name="ROOF_软垫米白")
    PAPER = mat.paint("#F7F5EF", 0.8, name="ROOF_纸白")
    LAMP = mat.lamp(10.0, 2700)
    LAMP_RED = mat.lamp(3.0, 1200, name="ROOF_观星红灯", shade_hex="#FF3A2A")
    global POOL_LAMP, SHOWCASE, ULTRA, IVORY, BRONZE
    # 超白玻璃（低铁）：比清玻璃少一点绿边，用常数色，不加贴图
    # 拷材质库清玻璃（带好 EEVEE 折射设置），底色再调白一点 = 低铁超白
    ULTRA = mat.get("玻璃_清").copy()
    ULTRA.name = "ROOF_超白玻璃"
    for _n in ULTRA.node_tree.nodes:
        if _n.type == "BSDF_PRINCIPLED":
            _n.inputs["Base Color"].default_value = (0.985, 0.995, 0.995, 1.0)
    IVORY = mat.paint("#EDE5D3", 0.85, name="ROOF_象牙帆布")
    BRONZE = mat.paint("#6E5233", 0.4, name="ROOF_古铜", metallic=1.0)
    POOL_LAMP = mat.lamp(45.0, 4600, name="ROOF_池壁灯发光")
    # 机芯防护罩：五面玻璃前后叠两层，EEVEE 折射只算一层会发白 → 用不折射的半透明玻璃（导出 alphaMode=BLEND）
    SHOWCASE = bpy.data.materials.new("ROOF_展柜玻璃")
    bs = SHOWCASE.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.92, 0.95, 0.96, 1.0)
    bs.inputs["Roughness"].default_value = 0.04
    bs.inputs["Alpha"].default_value = 0.12
    SHOWCASE.surface_render_method = "BLENDED"
    r5.materials()


# =========================================================================== 小工具
def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def circle(c, r, n=48, a0=0.0):
    return [(c[0] + r * math.cos(a0 + 2 * math.pi * i / n), c[1] + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def T(o, **kw):
    kit.tag(o, **kw)
    return o


def bx(size, loc, m, name, rot=None, bevel=0.0, anchor="center", **tags):
    if bevel > 0:
        o = kit.beveled_box(size, loc, rot, m, P + name, anchor=anchor, width=bevel, segments=2)
    else:
        o = kit.box(size, loc, rot, m, P + name, anchor=anchor)
    if tags:
        kit.tag(o, **tags)
    return o


def rod(p0, p1, r, m, name, seg=8, **tags):
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    up = (1, 0, 0) if abs(d.z) > 0.9 else (0, 0, 1)
    prof = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    o = kit.sweep([tuple(p0), tuple(p1)], prof, mat=m, name=P + name, up=up)
    if tags:
        kit.tag(o, **tags)
    return o


def round_path(pts, r=0.18, n=10):
    """折线的每个拐角换成 n 段圆弧（二次曲线，两头和直段相切）。r＝切点离拐角的最大距离。"""
    out = [Vector(pts[0])]
    for i in range(1, len(pts) - 1):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[i + 1])
        ta = min(r, (a - b).length * 0.48)
        tc = min(r, (c - b).length * 0.48)
        p0, p2 = b + (a - b).normalized() * ta, b + (c - b).normalized() * tc
        for j in range(n + 1):
            t = j / n
            out.append(p0 * (1 - t) ** 2 + b * 2 * t * (1 - t) + p2 * t ** 2)
    out.append(Vector(pts[-1]))
    return [tuple(v) for v in out]


def tube_path(path, r, m, name, seg=10, **tags):
    prof = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    o = kit.sweep(path, prof, mat=m, name=P + name, smooth_deg=60)
    if tags:
        kit.tag(o, **tags)
    return o


def prism_xz(prof, y0, y1, m, name):
    """xz 平面上的多边形（逆时针）沿 y 从 y0 拉到 y1。"""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in prof]
    b = [bm.verts.new((x, y1, z)) for x, z in prof]
    f0 = bm.faces.new(a)
    f1 = bm.faces.new(b[::-1])
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[j], a[i], b[i], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=[f0, f1])
    return kit._from_bm(P + name, bm, None, m=m)


def join(objs, name):
    objs = [o for o in objs if o is not None]
    for o in objs:
        if o.modifiers:
            kit.apply_modifiers(o)
    with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.object.join()
    o = objs[0]
    o.data.transform(o.matrix_basis)
    o.matrix_basis = Matrix.Identity(4)
    o.name = P + name
    o.data.name = P + name
    return o


def hide_hi(o):
    HI_ONLY.append(o)
    kit.tag(o, x_hi_only=True)
    return o


def small(o):
    SMALL.append(o)
    return o


def rotz(pt, deg):
    a = math.radians(deg)
    return (pt[0] * math.cos(a) - pt[1] * math.sin(a), pt[0] * math.sin(a) + pt[1] * math.cos(a))


# =========================================================================== 1 架空层和平台面
WOOD_POLY = [(-13.85, 5.15), (-4.6, 5.15), (-4.6, 5.3), (4.6, 5.3), (4.6, 5.15), (7.85, 5.15), (7.85, 11.15),
             (13.85, 11.15), (13.85, 18.0), (6.575, 18.0), (6.575, 6.225), (-6.575, 6.225), (-6.575, 18.0),
             (-13.85, 18.0)]
STONE_POLY = [(-13.85, 18.0), (-6.575, 18.0), (-6.575, 18.075), (6.575, 18.075), (6.575, 18.0), (13.85, 18.0),
              (13.85, 24.85), (13.0, 24.85), (13.0, 20.4), (-13.0, 20.4), (-13.0, 24.8), (-13.85, 24.8)]
HOUSE_POLY = rect(8.15, 5.15, 13.85, 10.85)
WELL = (-13.5, 6.5, -9.5, 8.5)                      # 琴房采光井（rooflights）
WELL_OUT = rect(WELL[0] - 0.15, WELL[1] - 0.15, WELL[2] + 0.15, WELL[3] + 0.15)
GATE_C = (-2.4, 2.0)                                 # 门楼塔螺旋梯圆心（SHELL_A）
GATE_HOLE = circle(GATE_C, 1.55, 48)


def decks():
    k = kit.collection(P + "平台", CODE)
    kit.use(k)
    areas = [("木平台", WOOD_POLY, WOOD, [WELL_OUT], "RF_DECK_W"),
             ("泳池平台", STONE_POLY, WOOD, [], "RF_POOLDECK"),
             ("更衣间地面", HOUSE_POLY, STONE, [], "RF_POOLHOUSE")]
    post = None
    for nm, poly, m, holes, room in areas:
        fin = kit.extrude_polygon(poly, FZ - 0.03, FZ, m, P + nm + "_面层", holes=holes or None)
        T(fin, role="floor", room=room, collide=True, label_zh={"木平台": "防滑户外木平台", "泳池平台": "防滑户外柚木泳池平台",
                                                              "更衣间地面": "防滑石材地面"}[nm])
        slab = kit.extrude_polygon(poly, FZ - 0.18, FZ - 0.03, CONC, P + nm + "_架空面板", holes=holes or None)
        T(slab, role="floor", room=room, label_zh="架空层面板")
        # 架空层支墩：1.2 m 方格，立在屋面结构板 9.15 上（看不见，只进高精版）
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        x = min(xs) + 0.4
        while x < max(xs) - 0.2:
            y = min(ys) + 0.4
            while y < max(ys) - 0.2:
                inside = plan.point_in_polygon((x, y), poly) and not any(plan.point_in_polygon((x, y), h) for h in holes)
                if nm == "更衣间地面" and 8.8 < x < 13.3 and 5.4 < y < 7.6:
                    inside = False                     # 平衡水箱位置
                if inside:
                    if post is None:
                        post = kit.cylinder(0.09, FZ - 0.18 - SZ, (x, y, SZ), mat=CONC, name=P + "架空支墩", segments=8)
                        o = post
                    else:
                        o = kit.dup(post, (x, y, SZ))
                    hide_hi(o)
                    T(o, role="pier", label_zh="架空层支墩")
                y += 1.2
            x += 1.2
    # 门楼塔钟房地面、观星台地面（结构板 SHELL_A 已做，顶 10.32 / 17.97）
    f = kit.extrude_polygon(rect(-4.0, -0.9, 4.0, 4.7), FZ - 0.03, FZ, STONE, P + "钟房_面层", holes=[GATE_HOLE])
    T(f, role="floor", room="RF_GATE", collide=True, label_zh="钟房防滑石材地面")
    f = kit.extrude_polygon(obs_poly(), 17.97, 18.0, STONE, P + "观星台_面层", holes=[GATE_HOLE])
    T(f, role="floor", room="RF_GATE", collide=True, label_zh="观星台防滑石材地面")
    dev("平台：屋面结构板 9.15 上 1.2 m 架空层 = 1.2 m 方格支墩（φ0.18，高精版有、网页版去掉）+ 0.15 架空面板（10.17–10.32）"
        "+ 0.03 面层（10.32–10.35）；面层都收在墙、女儿墙、玻璃墙的面上，不压墙")
    kit.use(ROOT_COLL)


def obs_poly():
    """观星台面层：垛口内皮（中线往里 0.15）围成的矩形，四角被小角塔（r0.9）切成内凹弧。"""
    x0, y0, x1, y1 = -4.15, -1.05, 4.15, 4.85
    r = 0.9
    cs = [(-4.3, -1.2), (4.3, -1.2), (4.3, 5.0), (-4.3, 5.0)]
    pts = []
    for i, c in enumerate(cs):
        if i == 0:     # 西南：进 = 西边 x=x0，出 = 南边 y=y0
            pin = (x0, c[1] + math.sqrt(r * r - (x0 - c[0]) ** 2))
            pout = (c[0] + math.sqrt(r * r - (y0 - c[1]) ** 2), y0)
        elif i == 1:   # 东南：进 = 南边，出 = 东边
            pin = (c[0] - math.sqrt(r * r - (y0 - c[1]) ** 2), y0)
            pout = (x1, c[1] + math.sqrt(r * r - (x1 - c[0]) ** 2))
        elif i == 2:   # 东北：进 = 东边，出 = 北边
            pin = (x1, c[1] - math.sqrt(r * r - (x1 - c[0]) ** 2))
            pout = (c[0] - math.sqrt(r * r - (y1 - c[1]) ** 2), y1)
        else:          # 西北：进 = 北边，出 = 西边
            pin = (c[0] + math.sqrt(r * r - (y1 - c[1]) ** 2), y1)
            pout = (x0, c[1] - math.sqrt(r * r - (x0 - c[0]) ** 2))
        a0 = math.atan2(pin[1] - c[1], pin[0] - c[0])
        a1 = math.atan2(pout[1] - c[1], pout[0] - c[0])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(9):
            a = a0 + d * k / 8
            pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return pts


# =========================================================================== 2 无边泳池
POOL_IN = (-12.6, 20.8, 12.6, 25.8)                 # 池内皮
FLOOR_PROF_TOP = [(-12.6, 9.75), (4.0, 9.75), (7.0, 10.25), (12.6, 10.25)]   # 西深 1.0、东浅 0.5（儿童区）


def pool():
    k = kit.collection(P + "泳池", CODE)
    kit.use(k)
    stone_top = (MOSAIC, LIME, LIME, LIME)
    # 池壁：南壁 + 东西壁（WRF_012/013 在北段），按池多边形外皮往里 0.4
    w = kit.wall((-13.0, 20.6), (13.0, 20.6), 9.45, WZ, 0.4, (), stone_top, P + "池壁_南")
    T(w, role="wall", room="RF_POOLDECK", collide=True, label_zh="泳池南壁（池沿可坐）")
    w = kit.wall((12.8, 20.8), (12.8, 26.2), 9.45, WZ, 0.4, (), stone_top, P + "池壁_东_WRF_013")
    T(w, role="wall", room="RF_POOLDECK", collide=True, label_zh="泳池东壁")
    w = kit.wall((-12.8, 26.2), (-12.8, 20.8), 9.45, WZ, 0.4, (), stone_top, P + "池壁_西_WRF_012")
    T(w, role="wall", room="RF_POOLDECK", collide=True, label_zh="泳池西壁")
    # 溢水堰 WRF_014：北面（朝大花园）无边，堰顶 = 水面
    w = kit.wall((12.6, 26.0), (-12.6, 26.0), 9.45, WZ, 0.4, (), MOSAIC, P + "溢水堰_WRF_014")
    T(w, role="wall", room="RF_POOLDECK", collide=True, label_zh="无边溢水堰（顶 +10.75）")
    sof = bx((25.2, 0.4, 0.45), (0, 26.0, 9.0), CONC, "溢水堰下封边梁", anchor="bottom", role="wall")
    # 池底：西深东浅，3 m 缓坡；北边 0.5 m 一条透明池底（挑出外墙那段）
    prof = [(-12.6, 9.45), (12.6, 9.45)] + FLOOR_PROF_TOP[::-1]
    fl = prism_xz(prof, 20.8, 25.3, MOSAIC, "池底")
    T(fl, role="floor", room="RF_POOLDECK", collide=True, label_zh="深灰马赛克池底（西深 1.0 m、东头 0.5 m 儿童区）")
    gprof = [(x, z - 0.08) for x, z in FLOOR_PROF_TOP] + FLOOR_PROF_TOP[::-1]
    gl = prism_xz(gprof, 25.28, 25.82, GLASS, "透明池底")
    T(gl, role="glass", web_role="glass", room="RF_POOLDECK", label_zh="透明池底（夹层亚克力，花园里抬头看得到水波）")
    # 池底下 y 向梁（9 道，中距约 3.2 m，跨 y19→北外墙，再挑出到接水台）
    for i in range(9):
        x = -12.75 + i * 3.1875
        b1 = bx((0.25, 6.3, 0.3), (x, 22.15, SZ), CONC, "池下梁_%d" % i, anchor="bottom", role="pier")
        b2 = bx((0.25, 2.4, 0.45), (x, 26.5, 9.0), CONC, "池下挑梁_%d" % i, anchor="bottom", role="pier")
    dev("池体按 infinity_pool.polygon 当外皮：池壁 0.4 往里放（内皮 x ±12.6、y 20.8–25.8），WRF_012/013/014 不出 ROOF 范围"
        "（同意）；池底下 9 道 y 向梁 9.15–9.45，挑出段梁底 9.0")
    # 台阶（总图 steps：(±8, 20.4) 各 3 级，池外加一级 0.2 石踏步上池沿）+ 不锈钢扶手
    for sx, floor_z in ((-8.0, 9.75), (8.0, 10.25)):
        h = (WZ - floor_z) / 4.0
        for j in range(3):
            top = WZ - h * (j + 1)
            s = bx((1.6, 0.3, top - floor_z), (sx, 20.95 + 0.3 * j, floor_z), MOSAIC, "池内台阶_%s_%d" % ("西" if sx < 0 else "东", j),
                   anchor="bottom", role="stair", collide=True)
            n = bx((1.6, 0.04, 0.012), (sx, 21.08 + 0.3 * j, top - 0.006), STONE, "台阶防滑边", role="trim")
            small(n)
        o = bx((1.6, 0.35, 0.2), (sx, 20.225, FZ), LIME, "池外踏步_%s" % ("西" if sx < 0 else "东"), anchor="bottom",
               role="stair", collide=True, room="RF_POOLDECK")
        for dx in (-0.62, 0.62):
            x = sx + dx
            pth = [(x, 20.15, FZ + 0.2), (x, 20.15, 11.2), (x, 20.35, 11.42), (x, 20.6, 11.48), (x, 20.85, 11.42),
                   (x, 21.05, 11.2), (x, 21.3, floor_z + 0.4)]
            hr = tube_path(round_path(pth), 0.021, STEEL, "入池扶手", role="railing", label_zh="入池扶手")
            hr["float_ok"] = True
    # 中间台 + 下沉接水台（格栅）+ 东西封墙
    st = bx((25.2, 0.5, 9.95 - 9.0), (0, 26.45, 9.0), MOSAIC, "E14中间台", anchor="bottom", role="wall", collide=True,
            label_zh="溢水中间台（+9.95，改动）")
    tr = bx((25.2, 0.8, 0.05), (0, 27.1, 9.0), CONC, "接水槽底板", anchor="bottom", role="floor")
    nw = bx((26.0, 0.2, 0.25), (0, 27.6, 9.0), MOSAIC, "接水槽北壁", anchor="bottom", role="wall")
    for sx in (-1, 1):
        sw = bx((0.4, 1.5, 0.25), (sx * 12.8, 26.95, 9.0), MOSAIC, "接水台端墙_%s" % ("东" if sx > 0 else "西"), anchor="bottom",
                role="wall")
        sw2 = bx((0.4, 0.5, 0.70), (sx * 12.8, 26.45, 9.25), MOSAIC, "中间台端墙_%s" % ("东" if sx > 0 else "西"),
                 anchor="bottom", role="wall")
    gr = bx((25.2, 0.5, 0.03), (0, 27.25, 9.17), GRATE, "接水台格栅盖板", anchor="bottom", role="floor",
            label_zh="接水台格栅（台面 +9.20）")
    # 水
    water = kit.extrude_polygon(rect(*POOL_IN), WZ - 0.002, WZ, WATER, P + "泳池水面")
    T(water, role="water", web_role="water", room="RF_POOLDECK", label_zh="无边泳池水面（+10.75）", x_water_z=WZ)
    films = [("溢水膜", (0, 26.0, WZ + 0.004), (25.2, 0.4, 0.004)),
             ("落水帘一", (0, 26.212, (WZ + 9.955) / 2), (25.2, 0.008, WZ - 9.955)),
             ("中间台水膜", (0, 26.45, 9.954), (25.2, 0.5, 0.006)),
             ("落水帘二", (0, 26.712, (9.955 + 9.17) / 2), (25.2, 0.008, 9.955 - 9.17)),
             ("接水槽水面", (0, 27.1, 9.15), (25.2, 0.8, 0.01))]
    for nm, loc, sz in films:
        o = kit.box(sz, loc, None, WATER, P + nm)
        T(o, role="water", web_role="water", room="RF_POOLDECK", label_zh=nm)
    # 池壁暖光灯（南壁 10 盏、东西各 2 盏，水下 0.3 m）
    lampd = kit.cylinder(0.11, 0.02, (0, 0, 0), (90, 0, 0), POOL_LAMP, P + "池壁灯", segments=20)
    lamps = []
    for i in range(10):
        lamps.append(((-11.25 + 2.5 * i, 20.81, WZ - 0.32), 0))       # 圆片往 -y 长 2 cm：一半埋进南壁
    for y in (22.3, 24.3):
        lamps.append(((12.59, y, WZ - 0.32), 90))                     # 往 +x 长，埋进东壁
        lamps.append(((-12.59, y, WZ - 0.32), -90))                   # 往 -x 长，埋进西壁
    for i, (loc, rz) in enumerate(lamps):
        o = lampd if i == 0 else kit.dup(lampd)
        o.location = loc
        o.rotation_euler = (math.radians(90), 0, math.radians(rz))
        T(o, role="light", room="RF_POOLDECK", label_zh="池壁暖光灯")
    for i, x in enumerate((-10.0, -5.0, 0.0, 5.0, 10.0)):
        kit.light("point", (x, 21.1, WZ - 0.35), 350, 4600, size=0.08, name=P + "池灯光_%d" % i, room="RF_POOLDECK")
    for i, x in enumerate((-7.5, 0.0, 7.5)):
        kit.light("point", (x, 24.6, WZ - 0.45), 250, 4600, size=0.08, name=P + "池灯光北_%d" % i, room="RF_POOLDECK")
    kit.use(ROOT_COLL)


# =========================================================================== 3 池侧挡板、接水台护栏
def baffles():
    k = kit.collection(P + "池侧挡板", CODE)
    kit.use(k)
    for sx in (-1, 1):
        x = sx * 12.98
        side = "东" if sx > 0 else "西"
        ga = kit.box((0.02, 26.2 - 24.85 - 0.005, 11.95 - 10.30), (x, (24.85 + 26.195) / 2, 10.30), None, GLASS, P + "g",
                     anchor="bottom")
        ca = rod((x, 24.85, 11.965), (x, 26.195, 11.965), 0.02, STEEL, "c")
        a = join([ga, ca], "池侧挡板_%s" % side)
        T(a, role="glass", web_role="glass", room="RF_POOLDECK", label_zh="池侧夹层玻璃挡板（顶 +11.95，改动）")
        gb = kit.box((0.02, 27.7 - 26.2 - 0.005, 11.95 - 9.20), (x, (26.205 + 27.7) / 2, 9.20), None, GLASS, P + "g",
                     anchor="bottom")
        cb = rod((x, 26.205, 11.965), (x, 27.7, 11.965), 0.02, STEEL, "c")
        b = join([gb, cb], "池侧挡板_%s_接水段" % side)
        T(b, role="glass", web_role="glass", room="RF_POOLDECK", label_zh="接水台侧玻璃挡板（顶 +11.95）")
        BAFFLE.extend([a, b])
        for y in (25.3, 26.0, 27.0):
            c = bx((0.06, 0.12, 0.10), (x - sx * 0.03, y, 11.3 if y < 26.2 else 10.6), STEEL, "挡板驳接夹", role="railing")
            c["float_ok"] = True
            small(c)
    # 改动 E36②：北护栏顶抬到 11.10（比 中间台 +9.95 高 1.15），无框超白玻璃、边缘抛光、不加压顶；
    # 底照旧插在接水槽北壁里（壁顶 9.25）
    ar = ULTRA.copy()                                   # 北面这一块用增透超白：普通玻璃的反光会在上沿画出一道横线
    ar.name = "ROOF_增透超白玻璃"
    for _n in ar.node_tree.nodes:
        if _n.type == "BSDF_PRINCIPLED":
            _n.inputs["IOR"].default_value = 1.1
    n = bx((25.94, 0.02, NORTH_TOP - 9.20), (0, 27.66, 9.20), ar, "接水台北护栏", anchor="bottom", role="glass",
           web_role="glass", room="RF_POOLDECK",
           label_zh="接水台北护栏（无框超白玻璃，顶 +11.95，和两侧挡板齐）")
    BAFFLE.append(n)
    dev("改动/E31：池侧玻璃挡板顶 +11.95 沿 x=±12.98 从 y 24.85（接女儿墙）一直到 y 27.7；y 26.2–27.7 两块挡板是准许的越界。"
        "改动：接水台北护栏顶 %.2f（中间台 +9.95 上 %.2f），无框超白玻璃，和两侧齐，上沿不加扶手、不加金属条" % (NORTH_TOP, NORTH_TOP - 9.95))
    kit.use(ROOT_COLL)


# =========================================================================== 4 星星镂空顶棚
PW, PD = 1.65, 1.575                                  # 板（两鳍之间净宽 × 一格深）
FIN_X = [-13.6 + 1.7 * i for i in range(17)]
BAY_Y = [18.3 + 1.575 * j for j in range(5)]


def star(cx, cy, R, rot, n=5, ratio=0.42):
    return [(cx + (R if k % 2 == 0 else R * ratio) * math.cos(rot + math.pi * k / n),
             cy + (R if k % 2 == 0 else R * ratio) * math.sin(rot + math.pi * k / n)) for k in range(2 * n)]


def moon(cx, cy, R, rot, seg=12):
    d, r2 = 0.42 * R, 0.85 * R
    xi = (R * R - r2 * r2 + d * d) / (2 * d)
    yi = math.sqrt(max(R * R - xi * xi, 1e-9))
    ao = math.atan2(yi, xi)
    ai = math.atan2(yi, xi - d)
    pts = []
    for i in range(seg + 1):
        a = ao + (2 * math.pi - 2 * ao) * i / seg
        pts.append((R * math.cos(a), R * math.sin(a)))
    for i in range(1, seg):
        a = (2 * math.pi - ai) - (2 * math.pi - 2 * ai) * i / seg
        pts.append((d + r2 * math.cos(a), r2 * math.sin(a)))
    return [(cx + p[0] * math.cos(rot) - p[1] * math.sin(rot), cy + p[0] * math.sin(rot) + p[1] * math.cos(rot)) for p in pts]


def quatrefoil(cx, cy, R, n=40):
    return [(cx + R * (0.74 + 0.26 * math.cos(4 * t)) * math.cos(t), cy + R * (0.74 + 0.26 * math.cos(4 * t)) * math.sin(t))
            for t in [2 * math.pi * i / n for i in range(n)]]


def pattern(kind):
    rnd = random.Random({"A": 3, "B": 5, "C": 9}[kind])
    sh = []

    def ok(cx, cy, R):
        if abs(cx) + R > PW / 2 - 0.07 or abs(cy) + R > PD / 2 - 0.07:
            return False
        return all(math.hypot(cx - a, cy - b) > R + r + 0.05 for a, b, r, _ in sh)

    def add(fn, R, tries=400, **kw):
        for _ in range(tries):
            cx = rnd.uniform(-PW / 2, PW / 2)
            cy = rnd.uniform(-PD / 2, PD / 2)
            if ok(cx, cy, R):
                sh.append((cx, cy, R, fn(cx, cy, R, **kw)))
                return True
        return False
    if kind == "A":
        sh.append((0, 0, 0.27, quatrefoil(0, 0, 0.27)))
        for _ in range(2):
            add(lambda cx, cy, R: moon(cx, cy, R, rnd.uniform(0, 6.28)), 0.13)
        for i in range(30):
            add(lambda cx, cy, R: star(cx, cy, R, rnd.uniform(0, 1.3)), rnd.uniform(0.07, 0.15))
    elif kind == "B":
        sh.append((0.28, 0.12, 0.23, moon(0.28, 0.12, 0.23, 0.5)))
        for i in range(34):
            add(lambda cx, cy, R: star(cx, cy, R, rnd.uniform(0, 1.3)), rnd.uniform(0.06, 0.14))
    else:
        for _ in range(4):
            add(lambda cx, cy, R: moon(cx, cy, R, rnd.uniform(0, 6.28)), rnd.uniform(0.09, 0.13))
        for i in range(40):
            add(lambda cx, cy, R: star(cx, cy, R, rnd.uniform(0, 1.3)), rnd.uniform(0.05, 0.11))
    return [s[3] for s in sh]


PATTERNS = {}


def pergola():
    k = kit.collection(P + "星星顶棚", CODE)
    kit.use(k)
    pg = plan.rooftop()["pergola"]
    cols = pg["columns"]
    top = float(pg["top_z"])                              # 13.75
    # 柱：0.25 方钢管外包香槟金铝，柱础板、柱帽
    c0 = None
    for i, (x, y) in enumerate(cols):
        h = 12.75 - FZ
        if c0 is None:
            body = kit.beveled_box((0.25, 0.25, h), (0, 0, FZ), None, GOLD, P + "顶棚柱身", anchor="bottom", width=0.012)
            base = kit.beveled_box((0.42, 0.42, 0.04), (0, 0, FZ), None, GOLD, P + "柱础", anchor="bottom", width=0.006)
            capm = kit.beveled_box((0.36, 0.36, 0.06), (0, 0, 12.69), None, GOLD, P + "柱帽", anchor="bottom", width=0.006)
            c0 = join([body, base, capm], "顶棚柱")
            c0.location = (x, y, 0)
            o = c0
        else:
            o = kit.dup(c0, (x, y, 0))
        T(o, role="column", room="RF_POOLDECK", collide=True, label_zh="顶棚柱（8 根）")
    # 主梁：南梁 y18.3、北梁 y24.6（北边中间不落柱，跨 27.2 m，用 0.7 深箱梁）、东西边梁
    bx((27.45, 0.24, 0.40), (0, 18.3, 12.75), GOLD, "顶棚南主梁", anchor="bottom", bevel=0.01, role="trim", label_zh="顶棚主梁")
    bx((27.45, 0.30, 0.70), (0, 24.6, 12.45), GOLD, "顶棚北箱梁", anchor="bottom", bevel=0.01, role="trim",
       label_zh="北边无柱箱梁（跨 27.2 m）")
    for sx in (-1, 1):
        bx((0.24, 6.3, 0.40), (sx * 13.6, 21.45, 12.75), GOLD, "顶棚边梁", anchor="bottom", bevel=0.01, role="trim")
    # 竖鳍（17 道，中距 1.7），三层星星板挂在鳍之间
    fin = None
    for x in FIN_X:
        if fin is None:
            fin = kit.beveled_box((0.05, 6.3, top - 13.15), (x, 21.45, 13.15), None, GOLD, P + "顶棚竖鳍", anchor="bottom",
                                  width=0.006)
            o = fin
        else:
            o = kit.dup(fin, (x, 21.45, 13.15))
        T(o, role="trim", label_zh="顶棚竖鳍")
    dev("星星顶棚：8 根柱（总图位置）上南北主梁和东西边梁，17 道竖鳍（中距 1.7）挂三层 3 cm 香槟金铝板，"
        "A 层（13.30）和 B 层（13.52）棋盘格互补、合起来满铺，C 层（13.72–13.75，顶 = top_z）错开半格只铺一部分；"
        "北梁跨 27.2 m 用 0.7 深箱梁，结构要专业核")
    # 三种板（高精版真开洞，同类型共用网格 → 实例）
    src = {}
    for kd in "ABC":
        holes = pattern(kd)
        PATTERNS[kd] = holes
        plate = kit.extrude_polygon(rect(-PW / 2, -PD / 2, PW / 2, PD / 2), 0, 0.03, GOLD, P + "星星板_" + kd, holes=holes)
        frame = kit.extrude_polygon(rect(-PW / 2, -PD / 2, PW / 2, PD / 2), -0.02, 0.04, GOLD, P + "星星板框_" + kd,
                                    holes=[rect(-PW / 2 + 0.035, -PD / 2 + 0.035, PW / 2 - 0.035, PD / 2 - 0.035)])
        src[kd] = join([plate, frame], "星星板_" + kd)
        src[kd].location = (0, 0, -50)
    zs = {"A": 13.30, "B": 13.52, "C": top - 0.03}
    n = 0
    for i in range(16):
        cx = (FIN_X[i] + FIN_X[i + 1]) / 2
        for j in range(4):
            cy = 18.3 + PD * (j + 0.5)
            kd = "A" if (i + j) % 2 == 0 else "B"
            o = kit.dup(src[kd], (cx, cy, zs[kd]))
            T(o, role="trim", label_zh="星星镂空板", x_panel=kd)
            PANELS.append((o, kd))
            n += 1
        for j in range(3):
            if (i + j) % 3 == 0:
                cy = 18.3 + PD * (j + 1.0)
                o = kit.dup(src["C"], (cx, cy, zs["C"]))
                T(o, role="trim", label_zh="星星镂空板（顶层）", x_panel="C")
                PANELS.append((o, "C"))
                n += 1
    for kd in "ABC":
        bpy.data.objects.remove(src[kd], do_unlink=True)
    kit.log("顶棚星星板 %d 块" % n)
    # 夜里：鳍下 6 盏向下的暖光
    for i, x in enumerate((-10.2, -6.8, -3.4, 3.4, 6.8, 10.2)):
        kit.light("spot", (x, 21.45, 13.1), 220, 2700, size=0.04, name=P + "顶棚筒灯_%d" % i, target=(x, 21.45, FZ),
                  spot_deg=50, room="RF_POOLDECK")
    kit.use(ROOT_COLL)


def star_atlas():
    """网页版用：四格 512×512 透明度图（A、B、C、空），金色，洞 = 透明。"""
    import numpy as np
    N = 512
    W4 = N * 4
    arr = np.zeros((N, W4, 4), np.float32)
    gold = np.array([0.80, 0.68, 0.45], np.float32)
    arr[..., :3] = gold
    arr[..., 3] = 1.0
    xs = (np.arange(N) + 0.5) / N * PW - PW / 2
    ys = (np.arange(N) + 0.5) / N * PD - PD / 2
    X, Y = np.meshgrid(xs, ys)
    for ci, kd in enumerate("ABC"):
        inside = np.zeros((N, N), bool)
        for pts in PATTERNS[kd]:
            Pp = np.array(pts)
            x0, y0 = Pp.min(0)
            x1, y1 = Pp.max(0)
            c0 = max(0, int((x0 + PW / 2) / PW * N) - 1)
            c1 = min(N, int((x1 + PW / 2) / PW * N) + 2)
            r0 = max(0, int((y0 + PD / 2) / PD * N) - 1)
            r1 = min(N, int((y1 + PD / 2) / PD * N) + 2)
            sx = X[r0:r1, c0:c1]
            sy = Y[r0:r1, c0:c1]
            res = np.zeros(sx.shape, bool)
            m = len(Pp)
            for i in range(m):
                xa, ya = Pp[i]
                xb, yb = Pp[(i + 1) % m]
                if ya == yb:
                    continue
                cond = (ya > sy) != (yb > sy)
                xint = xa + (sy - ya) * (xb - xa) / (yb - ya)
                res ^= cond & (sx < xint)
            inside[r0:r1, c0:c1] |= res
        arr[:, ci * N:(ci + 1) * N, 3] = np.where(inside, 0.0, 1.0)
    return save_img("ROOF_星星板透明度", W4, N, arr, os.path.join(TEX, "星星镂空板_图集.png"))


def pergola_web():
    """网页版：高精星星板换成带透明度贴图的薄板（每块 2 个三角面，同类型实例化）。"""
    im = star_atlas()
    m = img_mat("ROOF_星星镂空板_网页", im, rough=0.32, metal=1.0, alpha=True)
    k = bpy.data.collections.get(P + "星星顶棚")
    srcs = {}
    for ci, kd in enumerate("ABC"):
        bm = bmesh.new()
        v = [bm.verts.new((x, y, 0.015)) for x, y in rect(-PW / 2, -PD / 2, PW / 2, PD / 2)]
        f = bm.faces.new(v)
        uvl = bm.loops.layers.uv.new("UVMap")
        u0, u1 = ci / 4.0, (ci + 1) / 4.0
        for lp, uv in zip(f.loops, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]):
            lp[uvl].uv = uv
        srcs[kd] = kit._from_bm(P + "星星板网页_" + kd, bm, k, m=m, uv=False)
        # 合装小修 A2：合并前不挪 −50（原来挪了，join 把位移烘进薄板，网页薄板掉到地下 −36.7）；合并后再挪
        fr = kit.extrude_polygon(rect(-PW / 2, -PD / 2, PW / 2, PD / 2), -0.02, 0.04, GOLD, P + "星星板框网页_" + kd,
                                 holes=[rect(-PW / 2 + 0.035, -PD / 2 + 0.035, PW / 2 - 0.035, PD / 2 - 0.035)], coll=k)
        srcs[kd] = join([srcs[kd], fr], "星星板网页_" + kd)
        srcs[kd].location = (0, 0, -50)
    for o, kd in PANELS:
        loc = o.location.copy()
        bpy.data.objects.remove(o, do_unlink=True)
        n = kit.dup(srcs[kd], loc, coll=k)
        T(n, role="trim", label_zh="星星镂空板", x_panel=kd)
    for kd in "ABC":
        bpy.data.objects.remove(srcs[kd], do_unlink=True)


# =========================================================================== 5 池南玻璃护栏 + 两扇自闭自锁门
FENCE_Y = 19.2
GATES = [(-9.0, "西", "left"), (9.0, "东", "right")]


def gate_leaf(xh, side, hinge):
    """门扇：原点在铰链轴（底端），关着时朝门洞方向伸；外开 = 往南（离开泳池）。"""
    w = 0.98
    parts_ = []
    z0, z1 = FZ + 0.05, FZ + 1.20
    parts_.append(kit.box((w - 0.06, 0.012, z1 - z0 - 0.06), (w / 2, 0, (z0 + z1) / 2), None, GLASS, P + "门扇玻璃"))
    for zz in (z0 + 0.015, z1 - 0.015):
        parts_.append(kit.box((w, 0.03, 0.03), (w / 2, 0, zz), None, STEEL, P + "门扇横框"))
    parts_.append(kit.box((0.03, 0.03, z1 - z0), (0.015, 0, (z0 + z1) / 2), None, STEEL, P + "门扇铰链边"))
    # 锁边立框伸到 1.5 m 高，顶上是磁吸门闩的磁铁块
    parts_.append(kit.box((0.03, 0.03, FZ + 1.52 - z0), (w - 0.015, 0, (z0 + FZ + 1.52) / 2), None, STEEL, P + "门扇锁边"))
    parts_.append(kit.box((0.05, 0.05, 0.08), (w - 0.035, 0, FZ + 1.46), None, IRON, P + "门闩磁铁块"))
    o = join(parts_, "泳池门_%s" % side)
    o.location = (xh, FENCE_Y, 0)
    o.rotation_euler = (0, 0, 0 if hinge == "left" else math.pi)
    T(o, role="door", anim="door", x_hinge_axis="z", room="RF_POOLDECK", clickable=True, collide=True,
      label_zh="泳池门（外开、自闭、自锁，门闩高 1.5 m）", x_open_deg=-90 if hinge == "left" else 90,
      x_opens="南（离开泳池）", x_self_closing=True, x_latch_h=1.5)
    FENCE.append(o)
    return o


def fence():
    k = kit.collection(P + "泳池护栏", CODE)
    kit.use(k)
    segs = []
    x = -13.845
    for gx, side, hinge in GATES:
        segs.append((x, gx - 0.53))
        x = gx + 0.53
    segs.append((x, 13.845))
    shoe_h = 0.10
    for si, (a, b) in enumerate(segs):
        L = b - a
        s = bx((L, 0.08, shoe_h), ((a + b) / 2, FENCE_Y, FZ), STEEL, "护栏底槽_%d" % si, anchor="bottom", role="railing",
               room="RF_POOLDECK")
        FENCE.append(s)
        n = max(1, int(math.ceil(L / 1.5)))
        pw = L / n
        for i in range(n):
            g = bx((pw - 0.01, 0.012, 1.17), (a + pw * (i + 0.5), FENCE_Y, FZ + 0.03), GLASS,
                   "护栏玻璃_%d_%d" % (si, i), anchor="bottom", role="glass", web_role="glass", room="RF_POOLDECK",
                   label_zh="1.2 m 夹层玻璃泳池护栏")
            FENCE.append(g)
        c = rod((a, FENCE_Y, FZ + 1.21), (b, FENCE_Y, FZ + 1.21), 0.02, STEEL, "护栏压顶_%d" % si, role="railing")
        FENCE.append(c)
    # 门柱、门扇、自闭铰链、门闩
    for gx, side, hinge in GATES:
        xa, xb = gx - 0.53, gx + 0.53                     # 两根门柱中心
        hx = xa if hinge == "left" else xb
        lx = xb if hinge == "left" else xa
        p1 = bx((0.06, 0.06, 1.25), (hx, FENCE_Y, FZ), STEEL, "门柱铰链_%s" % side, anchor="bottom", bevel=0.004,
                role="railing", room="RF_POOLDECK")
        p2 = bx((0.06, 0.06, 1.56), (lx, FENCE_Y, FZ), STEEL, "门柱门闩_%s" % side, anchor="bottom", bevel=0.004,
                role="railing", room="RF_POOLDECK", label_zh="门闩柱（门闩高 1.5 m）")
        FENCE.extend([p1, p2])
        lt = bx((0.08, 0.09, 0.15), (lx, FENCE_Y, FZ + 1.43), IRON, "磁吸门闩_%s" % side, anchor="bottom",
                role="railing", label_zh="磁吸自锁门闩（上提开锁，离地 1.5 m）")
        lt["float_ok"] = True                              # 卡在门闩柱顶上
        kn = kit.cylinder(0.018, 0.05, (lx, FENCE_Y, FZ + 1.58), mat=IRON, name=P + "门闩提钮")
        small(kn)
        for zz in (FZ + 0.25, FZ + 1.0):
            hg = kit.cylinder(0.025, 0.12, (hx + (0.03 if hinge == "left" else -0.03), FENCE_Y, zz), mat=STEEL,
                              name=P + "自闭铰链")
            T(hg, role="railing", label_zh="自闭铰链")
            hg["float_ok"] = True                          # 装在门柱侧面
        xh = hx + (0.04 if hinge == "left" else -0.04)        # 铰链轴：门柱内侧
        gate_leaf(xh, side, hinge)
        # 救生圈（门内侧）
        ring = kit.lathe([(0.21 + 0.05 * math.cos(2 * math.pi * i / 12), 0.05 * math.sin(2 * math.pi * i / 12)) for i in range(13)],
                         40, (0, 0, 0), (90, 0, 0), mat.paint("#E8542F", 0.5, name="ROOF_救生圈橙"), P + "救生圈")
        ring.location = (gx + (2.5 if gx < 0 else -2.5), FENCE_Y + 0.07, FZ + 0.85)      # v5：离开池外踏步正对面
        T(ring, role="wall_mounted", label_zh="救生圈", room="RF_POOLDECK")
        ring["float_ok"] = True
        ring.data.transform(ring.rotation_euler.to_matrix().to_4x4())     # 原点放到自己底部正中（游戏要抱起来扔）
        ring.rotation_euler = (0, 0, 0)
        low = min(v.co.z for v in ring.data.vertices)
        ring.data.transform(Matrix.Translation((0, 0, -low)))
        ring.location.z += low
        ring["x_grab"] = True
    dev("池南泳池护栏：y=19.2 从西女儿墙内皮 -13.85 到东女儿墙内皮 13.85，底槽 + 12 mm 夹层玻璃（顶 +11.55 = 1.2 m）+ 不锈钢压顶；"
        "两扇门 0.98 宽在 x=±9，铰链在外侧门柱、往南外开（离开泳池），自闭铰链 2 个，磁吸自锁门闩装在 1.56 m 门闩柱顶（1.5 m）")
    kit.use(ROOT_COLL)


# =========================================================================== 6 琴房采光井（西平台）
def lightwell():
    k = kit.collection(P + "采光井", CODE)
    kit.use(k)
    x0, y0, x1, y1 = WELL
    curb = kit.extrude_polygon(WELL_OUT, SZ, FZ + 0.20, STONE, P + "采光井井圈", holes=[rect(x0, y0, x1, y1)])
    T(curb, role="wall", room="RF_DECK_W", collide=True, label_zh="琴房采光井井圈")
    g = bx((x1 - x0 + 0.1, y1 - y0 + 0.1, 0.03), ((x0 + x1) / 2, (y0 + y1) / 2, FZ + 0.20), GLASS, "采光井玻璃顶", anchor="bottom",
           role="glass", web_role="glass", room="RF_DECK_W", label_zh="琴房采光井夹层玻璃顶")
    for xx in (x0 + 1.0, x0 + 2.0, x0 + 3.0):
        bx((0.04, y1 - y0 + 0.1, 0.05), (xx, (y0 + y1) / 2, FZ + 0.15), STEEL, "采光井玻璃托梁", anchor="bottom", role="trim")
    path = [(-13.845, 6.0), (-9.0, 6.0), (-9.0, 9.0), (-13.845, 9.0)]
    for si, (a, b) in enumerate(zip(path, path[1:])):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        n = max(1, int(math.ceil(L / 1.5)))
        for i in range(n):
            t = (i + 0.5) / n
            bx((L / n - 0.01, 0.012, 1.07), (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, FZ + 0.03), GLASS,
               "采光井栏杆玻璃", rot=ang, anchor="bottom", role="glass", web_role="glass", room="RF_DECK_W",
               label_zh="采光井四周 1.1 m 玻璃栏杆")
        bx((L + 0.04, 0.07, 0.08), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, FZ), STEEL, "采光井栏杆底槽", rot=ang,
           anchor="bottom", role="railing")
    tube_path([(x, y, FZ + 1.11) for x, y in path], 0.02, STEEL, "采光井栏杆压顶", role="railing")
    dev("琴房采光井：井圈 0.15 厚到 +10.55，夹层玻璃顶；北东南三面 1.1 m 玻璃栏杆（底槽 + 12 mm 玻璃 + 不锈钢压顶），"
        "西面靠女儿墙（顶 11.65）")
    kit.use(ROOT_COLL)


# =========================================================================== 7 家具（平台）
def planter(loc, rot, n_lav=6, name="花箱"):
    """自做柚木花箱 1.2×0.45×0.5，里面种薰衣草和玫瑰。"""
    x, y = loc
    box = kit.beveled_box((1.2, 0.45, 0.48), (0, 0, FZ), None, TEAK, P + name, anchor="bottom", width=0.01)
    lip = kit.extrude_polygon(rect(-0.62, -0.245, 0.62, 0.245), FZ + 0.48, FZ + 0.51, TEAK, P + name + "压边",
                              holes=[rect(-0.56, -0.185, 0.56, 0.185)])
    soil = kit.box((1.12, 0.37, 0.02), (0, 0, FZ + 0.44), None, SOIL, P + name + "土", anchor="bottom")
    o = join([box, lip, soil], name)
    o.location = (x, y, 0)
    o.rotation_euler = (0, 0, math.radians(rot))
    T(o, role="planter", collide=True, label_zh="柚木花箱（薰衣草、玫瑰）")
    for i in range(n_lav):
        lx = -0.48 + 0.96 * i / max(1, n_lav - 1)
        for ly in (-0.08, 0.08):
            if (i + (ly > 0)) % 2 == 0:
                pid = "flower_lavender"
            else:
                pid = "flower_rose"
            px, py = rotz((lx, ly), rot)
            kit.place(pid, (x + px, y + py, FZ + 0.46), rot_deg=random.Random(i * 7 + int(ly * 100)).uniform(0, 360),
                      label_zh="花箱植物")
    for i in range(5):                                  # 底下一层密草，盖住土面，近看不稀
        px, py = rotz((-0.44 + 0.22 * i, 0.0), rot)
        g = kit.place("grass_clump", (x + px, y + py, FZ + 0.46), rot_deg=i * 67, scale=1.5, label_zh="花箱草丛")
        SMALL.append(g)
    return o


PARASOL = []


def parasol(loc, scale, room):
    """自做方形帆布遮阳伞（改动 后换掉彩虹沙滩伞）：象牙白帆布 2.5 m 方顶 + 一圈垂边、柚木杆、古铜伞骨和底座。
    同一个网格，各处链接复制（实例）。"""
    if not PARASOL:
        ps = []
        H, A, h0 = 2.55, 1.25, 2.12                    # 伞尖、半边长、伞面下沿
        bm = bmesh.new()
        tip = bm.verts.new((0, 0, H))
        cs = [bm.verts.new((sx * A, sy * A, h0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        tip2 = bm.verts.new((0, 0, H - 0.012))
        cs2 = [bm.verts.new((v.co.x * 0.995, v.co.y * 0.995, h0 - 0.012)) for v in cs]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((cs[i], cs[j], tip))
            bm.faces.new((cs2[j], cs2[i], tip2))
            bm.faces.new((cs[i], cs2[i], cs2[j], cs[j]))
        ps.append(kit._from_bm(P + "伞面", bm, None, m=IVORY))
        for (x0, y0, x1, y1) in ((-A, -A, A, -A), (A, -A, A, A), (A, A, -A, A), (-A, A, -A, -A)):
            L = math.hypot(x1 - x0, y1 - y0)
            ps.append(kit.box((L, 0.006, 0.14), ((x0 + x1) / 2, (y0 + y1) / 2, h0 - 0.07),
                              math.degrees(math.atan2(y1 - y0, x1 - x0)), IVORY, P + "伞垂边"))
        ps.append(kit.cylinder(0.024, H + 0.05, (0, 0, 0), mat=TEAK, name=P + "伞杆", segments=12))
        ps.append(kit.cylinder(0.26, 0.06, (0, 0, 0), mat=BRONZE, name=P + "伞座", segments=24))
        ps.append(kit.cylinder(0.05, 0.10, (0, 0, H - 0.02), mat=BRONZE, name=P + "伞顶帽", segments=12))
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            ps.append(rod((0, 0, H - 0.03), (sx * A * 0.98, sy * A * 0.98, h0 - 0.005), 0.008, BRONZE, "伞骨", seg=6))
            ps.append(rod((0, 0, 1.75), (sx * 0.7, sy * 0.7, h0 + 0.21), 0.006, BRONZE, "伞撑", seg=6))
        src = join(ps, "方形帆布遮阳伞")
        PARASOL.append(src)
        o = src
    else:
        o = kit.dup(PARASOL[0])
    o.location = (loc[0], loc[1], FZ)
    o.scale = (scale, scale, scale)
    T(o, role="furniture", room=room, label_zh="象牙白帆布方伞（柚木杆、古铜骨）")
    return o


def table_small(loc, name="边几"):
    top = kit.cylinder(0.25, 0.03, (0, 0, FZ + 0.47), mat=TEAK, name=P + name + "面", segments=40)
    leg = kit.cylinder(0.03, 0.47, (0, 0, FZ), mat=STEEL, name=P + name + "腿", segments=12)
    base = kit.cylinder(0.18, 0.015, (0, 0, FZ), mat=STEEL, name=P + name + "座", segments=40)
    o = join([top, leg, base], name)
    o.location = (loc[0], loc[1], 0)
    return T(o, role="furniture", collide=True, label_zh="边几")


def dining_chair():
    ps = []
    for dx in (-0.2, 0.2):
        for dy in (-0.2, 0.2):
            ps.append(kit.box((0.04, 0.04, 0.44), (dx, dy, FZ + 0.22), None, TEAK, P + "椅腿"))
    for i in range(5):
        ps.append(kit.box((0.46, 0.07, 0.025), (0, -0.2 + 0.1 * i, FZ + 0.45), None, TEAK, P + "椅面条"))
    for dx in (-0.2, 0.2):
        ps.append(kit.box((0.04, 0.04, 0.45), (dx, 0.22, FZ + 0.68), (8, 0, 0), TEAK, P + "椅背腿"))
        ps.append(kit.box((0.04, 0.42, 0.03), (dx + (0.0), 0.0, FZ + 0.66), None, TEAK, P + "扶手"))
    for i in range(3):
        ps.append(kit.box((0.40, 0.025, 0.07), (0, 0.24, FZ + 0.62 + 0.12 * i), (8, 0, 0), TEAK, P + "椅背条"))
    ps.append(kit.beveled_box((0.42, 0.42, 0.05), (0, 0, FZ + 0.465), None, SOFT, P + "椅垫", anchor="bottom", width=0.015))
    o = join(ps, "户外餐椅")
    return T(o, role="furniture", collide=True, label_zh="柚木户外餐椅")


def furniture():
    k = kit.collection(P + "家具", CODE)
    kit.use(k)
    # 西平台躺椅区：两组 2+2 躺椅、伞、边几；北边再一组 2 张（离女儿墙都 ≥0.6 m）
    spots = [(-12.55, 12.0), (-11.45, 12.0), (-9.75, 12.0), (-8.65, 12.0), (-12.55, 15.3), (-11.45, 15.3)]
    for i, (x, y) in enumerate(spots):
        kit.place("deck_chair", (x, y, FZ), rot_deg=180, room="RF_DECK_W", label_zh="泳池躺椅", collide=True)
    for x, y in ((-12.0, 13.4), (-9.2, 13.4), (-12.0, 16.7)):
        table_small((x, y))
        parasol((x, y + 0.55), 1.0, "RF_DECK_W")
    for i, y in enumerate((9.9, 11.6, 14.4, 16.9)):
        planter((-7.15, y), 90, name="花箱_西_%d" % i)
    # 东平台户外餐桌（柚木 2.4×1.0，6 把椅）+ 大伞
    tx, ty = 10.9, 14.6
    tt = kit.beveled_box((2.4, 1.0, 0.04), (0, 0, FZ + 0.71), None, TEAK, P + "餐桌面", anchor="bottom", width=0.006)
    legs = [kit.box((0.08, 0.08, 0.71), (dx, dy, FZ + 0.355), None, TEAK, P + "餐桌腿") for dx in (-1.1, 1.1) for dy in (-0.4, 0.4)]
    ap = kit.box((2.2, 0.06, 0.08), (0, 0.0, FZ + 0.62), None, TEAK, P + "餐桌横撑")
    tb = join([tt, ap] + legs, "户外餐桌")
    tb.location = (tx, ty, 0)
    T(tb, role="furniture", collide=True, clickable=True, room="RF_DECK_E", label_zh="户外餐桌（6 人）")
    ch = dining_chair()
    ch.location = (tx - 0.75, ty - 0.78, 0)
    first = True
    for dx in (-0.75, 0.0, 0.75):
        for sy, rz in ((-0.78, 0), (0.78, 180)):
            if first:
                first = False
                ch.location = (tx + dx, ty + sy, 0)
                ch.rotation_euler = (0, 0, math.radians(rz))
                continue
            kit.dup(ch, (tx + dx, ty + sy, 0), rz)
    parasol((tx, ty + 1.15), 1.2, "RF_DECK_E")
    for i, (x, y, r) in enumerate(((7.2, 12.9, 90), (7.2, 16.6, 90), (9.7, 11.6, 0), (12.4, 11.6, 0))):
        planter((x, y), r, name="花箱_东_%d" % i)
    # 南走道：门楼塔门两边各一盆
    # 南走道只宽 0.93 m，不放盆栽（压缩规矩第 5 条：素材盆栽一盆带 4 张图，去掉）
    # 门楼塔门边刷卡门禁（屋顶第二出口，大人刷卡）
    cr = bx((0.09, 0.03, 0.14), (0.95, 5.315, FZ + 1.35), IRON, "门楼塔门禁读卡器", anchor="bottom", role="wall_mounted",
            label_zh="刷卡门禁（大人刷卡）", room="RF_DECK_S")
    # 平台矮地灯（夜里）
    for i, (x, y) in enumerate(((-13.2, 10.5), (-13.2, 17.4), (-7.0, 5.7), (7.0, 5.7), (13.2, 12.0), (13.2, 17.4))):
        b = kit.cylinder(0.06, 0.35, (x, y, FZ), mat=IRON, name=P + "庭院矮灯", segments=12)
        g = kit.cylinder(0.055, 0.06, (x, y, FZ + 0.27), mat=LAMP, name=P + "庭院矮灯罩", segments=12)
        o = join([b, g], "庭院矮灯_%d" % i)
        T(o, role="light_fixture", label_zh="平台矮地灯")
        kit.light("point", (x, y, FZ + 0.3), 12, 2700, size=0.03, name=P + "矮灯光_%d" % i)
    dev("平台家具离女儿墙内皮都 ≥0.6 m（躺椅、花箱、餐桌不当孩子翻墙的垫脚）；花箱靠玻璃亭墙和更衣间墙摆")
    kit.use(ROOT_COLL)


# =========================================================================== 8 泳池更衣淋浴间
def pool_door(i, x, name, label, room):
    """更衣间、卫生间门（v5：会开）。门框、门套是一件（三扇共用网格）；门扇单独一件，各用各的网格，
    原点在西侧合页的门底（门扇朝屋里那一面），关着建模，往屋里（北）开。洞口 0.9，框内净宽 0.86。"""
    W, H, TW = 0.9, 2.1, 0.1

    def frame():
        path = kit.arch_outline(W, H, 8, "rect", 0.0)
        prof = parts.profile("室内套线", 1.0, "near")
        parts._frame_sweep(path, prof, 0.0, parts.FRAME, "门套线")
        parts._frame_sweep(path, prof, TW, parts.FRAME, "门套线", outward=1.0)
        outer = [(-W / 2, 0), (-W / 2, H), (W / 2, H), (W / 2, 0)]
        lin = [(-W / 2 + 0.02, 0), (-W / 2 + 0.02, H - 0.02), (W / 2 - 0.02, H - 0.02), (W / 2 - 0.02, 0)]
        parts._xz_plate(outer + list(reversed(lin)), 0.0, TW, parts.FRAME, "包框")
    parts._component(P + "室内门_%d" % i, parts._k("roofdoorframe", W, H, TW), frame, (x, 8.55, FZ), 0, None,
                     "trim", "near", dict(room=room, label_zh=label + "框"))

    lw, lh, yc = W - 0.05, H - 0.03, -0.02              # 门扇本地坐标：x 从合页朝东，y=0 是朝屋里那面
    prev = kit._DEFAULT_COLL
    kit.use(parts._tmp())
    try:
        parts._bx((lw, 0.04, lh), (lw / 2, yc, lh / 2 + 0.008), parts.FRAME, "门扇", bevel=0.003)
        for side in (-1, 1):
            for z0, z1 in ((0.18, lh * 0.42), (lh * 0.42 + 0.14, lh - 0.16)):
                for xs in (-1, 1):
                    pw = (lw - 0.36) / 2
                    parts._bx((pw, 0.01, z1 - z0), (lw / 2 + xs * (pw / 2 + 0.06), yc + side * 0.022, (z0 + z1) / 2),
                              parts.FRAME, "凸板", bevel=0.004)
            hx = lw - 0.075
            parts._bx((0.035, 0.012, 0.16), (hx, yc + side * 0.026, 1.0), "黄铜_拉丝", "执手座")
            kit.cylinder(0.009, 0.11, (hx, yc + side * 0.05, 1.03), (0, -90, 0), "黄铜_拉丝", "执手", segments=8)
        for z in (0.25, H / 2, H - 0.25):
            kit.cylinder(0.008, 0.1, (0.004, 0.004, z - 0.05), None, "黄铜_拉丝", "合页", segments=8)
        me = parts._join_tmp(P + name + "_扇")
    finally:
        kit._DEFAULT_COLL = prev
    o = bpy.data.objects.new(P + name + "_扇", me)
    kit._coll(None).objects.link(o)
    o.location = (x - lw / 2, 8.62, FZ)
    return T(o, role="door", anim="door", x_hinge_axis="z", x_open_deg=92, room=room, clickable=True, label_zh=label)


def poolhouse():
    k = kit.collection(P + "更衣淋浴间", CODE)
    kit.use(k)
    CZ = 12.75                                         # 吊顶底
    room = "RF_POOLHOUSE"
    wm = (WHITE, WHITE, WHITE, WHITE)
    # 北排：更衣一、更衣二、卫生间（前墙 y=8.6 带 3 个门洞）
    ops = [dict(offset=x - 8.15, width=0.9, height=2.1, sill=0) for x in (9.1, 10.9, 12.85)]
    w = kit.wall((8.15, 8.6), (13.85, 8.6), FZ, CZ, 0.1, ops, wm, P + "隔墙_北排前墙")
    T(w, role="wall", room=room, label_zh="隔墙")
    for x in (10.0, 11.85):
        w = kit.wall((x, 8.65), (x, 10.85), FZ, CZ, 0.1, (), wm, P + "隔墙_北排")
        T(w, role="wall", room=room)
    for i, (x, nm, lab) in enumerate(((9.1, "更衣室一", "更衣室一门"), (10.9, "更衣室二", "更衣室二门"),
                                      (12.85, "卫生间", "卫生间门"))):
        pool_door(i, x, nm, lab, room)
    # 南排：毛巾柜角、淋浴一、淋浴二（马赛克墙，玻璃门对走廊）
    for x in (10.15, 12.0):
        # kit.wall 从 p0 看 p1：左 = 西侧、右 = 东侧；10.15 西侧是毛巾柜角（白墙），其余贴马赛克
        w = kit.wall((x, 5.15), (x, 7.4), FZ, CZ, 0.1, (), (WHITE if x < 11 else MOSAIC_DARK, MOSAIC_DARK, WHITE, WHITE),
                     P + "隔墙_淋浴")
        T(w, role="wall", room=room)
    # 淋浴间外墙内侧贴马赛克（南墙高窗 sill 1.8 以上不贴，留白墙）
    for x0, x1 in ((10.2, 11.95), (12.05, 13.85)):
        o = bx((x1 - x0, 0.01, 1.78), ((x0 + x1) / 2, 5.155, FZ), MOSAIC_DARK, "淋浴墙面马赛克", anchor="bottom", role="wall")
    o = bx((0.01, 2.25, CZ - FZ), (13.845, 6.275, FZ), MOSAIC_DARK, "淋浴墙面马赛克东", anchor="bottom", role="wall")
    for i, (x0, x1) in enumerate(((10.2, 11.95), (12.05, 13.85))):
        cx = (x0 + x1) / 2
        L = x1 - x0
        fixed = bx((L - 0.82, 0.01, 2.0), (x0 + (L - 0.82) / 2, 7.4, FZ + 0.02), GLASS, "淋浴玻璃固定扇", anchor="bottom",
                   role="glass", web_role="glass", room=room)
        door = bx((0.8, 0.01, 2.0), (x1 - 0.41, 7.4, FZ + 0.02), GLASS, "淋浴玻璃门_%d" % i, anchor="bottom",
                  role="glass", web_role="glass", room=room, anim="door", label_zh="淋浴玻璃门")
        bar = rod((x1 - 0.75, 7.36, FZ + 0.9), (x1 - 0.75, 7.36, FZ + 1.3), 0.012, BRASS, "淋浴门拉手", role="wall_mounted")
        small(bar)
        rail = bx((L, 0.03, 0.03), (cx, 7.4, FZ + 2.03), BRASS, "淋浴玻璃顶框", anchor="bottom", role="trim")
        # 顶喷、手持花洒、混水阀、置物架、地漏
        arm = rod((cx, 5.16, 12.55), (cx, 5.55, 12.55), 0.012, BRASS, "顶喷支管", role="wall_mounted")
        head = kit.cylinder(0.15, 0.012, (cx, 5.7, 12.53), mat=BRASS, name=P + "顶喷花洒")
        T(head, role="wall_mounted", label_zh="顶喷花洒")
        hs_rail = rod((x0 + 0.3, 5.18, FZ + 0.9), (x0 + 0.3, 5.18, FZ + 1.9), 0.01, BRASS, "花洒升降杆", role="wall_mounted")
        valve = kit.cylinder(0.07, 0.02, (cx, 5.16, FZ + 1.1), (-90, 0, 0), BRASS, P + "混水阀")
        T(valve, role="wall_mounted", label_zh="恒温混水阀")
        shelf = bx((0.5, 0.12, 0.012), (x1 - 0.45, 5.22, FZ + 1.25), BRASS, "淋浴置物架", role="wall_mounted")
        for j, c in enumerate(("#2F6E8E", "#F2EFE6", "#C9A66B")):
            b = kit.cylinder(0.03, 0.18, (x1 - 0.62 + j * 0.09, 5.22, FZ + 1.256), mat=mat.paint(c, 0.4, name="ROOF_瓶" + c),
                             name=P + "洗浴瓶", segments=12)
            small(b)
        drain = bx((L - 0.2, 0.06, 0.004), (cx, 5.35, FZ), STEEL, "线性地漏", anchor="bottom", role="floor")
        kit.light("point", (cx, 6.3, 12.6), 25, 3000, size=0.04, name=P + "淋浴灯_%d" % i, room=room)
    # 毛巾柜（南墙，白橡开放格 + 卷毛巾）+ 长凳
    OAK = mat.paint("#CDB48E", 0.55, name="ROOF_白橡")
    cp = [kit.box((1.8, 0.02, 2.2), (9.15, 5.17, FZ), None, OAK, P + "毛巾柜背板", anchor="bottom")]
    for xx in (8.26, 10.04):
        cp.append(kit.beveled_box((0.02, 0.56, 2.2), (xx, 5.45, FZ), None, OAK, P + "毛巾柜侧板", anchor="bottom", width=0.003))
    cp.append(kit.beveled_box((1.8, 0.56, 0.03), (9.15, 5.45, FZ + 2.17), None, OAK, P + "毛巾柜顶板", anchor="bottom",
                              width=0.003))
    cp.append(kit.beveled_box((1.76, 0.54, 0.86), (9.15, 5.45, FZ), None, OAK, P + "毛巾柜下柜", anchor="bottom", width=0.004))
    for zz in (0.98, 1.34, 1.70):
        cp.append(kit.box((1.76, 0.54, 0.025), (9.15, 5.45, FZ + zz - 0.025), None, OAK, P + "毛巾柜层板", anchor="bottom"))
    for xx in (8.7, 9.6):
        cp.append(kit.box((0.012, 0.02, 0.12), (xx, 5.735, FZ + 0.7), None, BRASS, P + "毛巾柜拉手"))
    cab = join(cp, "毛巾柜")
    T(cab, role="furniture", collide=True, clickable=True, room=room, label_zh="毛巾柜（上层开放格放卷毛巾）")
    for r_, zz in enumerate((0.98, 1.34, 1.70)):
        for c_ in range(7):
            x = 8.43 + 0.235 * c_
            col = WHITE if (c_ + r_) % 3 else NAVY
            t = kit.cylinder(0.08, 0.42, (x, 5.69, FZ + zz + 0.08), (90, 0, 0), col, P + "卷毛巾", segments=12)
            small(t)
    bench_parts = [kit.box((0.4, 1.3, 0.04), (8.42, 6.55, FZ + 0.44), None, TEAK, P + "长凳面")]
    for yy in (6.0, 7.1):
        bench_parts.append(kit.box((0.36, 0.05, 0.44), (8.42, yy, FZ + 0.22), None, TEAK, P + "长凳腿"))
    bench = join(bench_parts, "更衣长凳_走廊")
    T(bench, role="furniture", collide=True, room=room, label_zh="长凳")
    # 更衣室：长凳、挂钩、镜子
    for i, (x0, x1) in enumerate(((8.15, 9.95), (10.05, 11.80))):
        cx = (x0 + x1) / 2
        bp = [kit.box((1.3, 0.4, 0.04), (cx, 10.6, FZ + 0.44), None, TEAK, P + "更衣凳面")]
        for dx in (-0.55, 0.55):
            bp.append(kit.box((0.05, 0.36, 0.44), (cx + dx, 10.6, FZ + 0.22), None, TEAK, P + "更衣凳腿"))
        b = join(bp, "更衣凳_%d" % i)
        T(b, role="furniture", collide=True, room=room, label_zh="更衣凳")
        for j in range(3):
            hk = kit.cylinder(0.012, 0.07, (cx - 0.4 + 0.4 * j, 10.84, FZ + 1.75), (90, 0, 0), BRASS, P + "挂钩")
            T(hk, role="wall_mounted")
            small(hk)
        mr = bx((0.6, 0.012, 1.2), (x0 + 0.02 + 0.006, 9.7, FZ + 0.6), mat.get("镜面"), "更衣镜", anchor="bottom",
                rot=90, role="wall_mounted", label_zh="穿衣镜")
        mt = bx((1.0, 0.6, 0.01), (cx, 9.6, FZ), SOFT, "更衣地垫", anchor="bottom", role="floor")
        kit.light("point", (cx, 9.75, 12.6), 25, 3000, size=0.04, name=P + "更衣灯_%d" % i, room=room)
    # 卫生间：马桶（素材）、台盆柜、镜子、毛巾环
    kit.place("toilet_modern", (13.2, 10.46, FZ), rot_deg=0, room=room, label_zh="马桶", collide=True)
    vt = kit.beveled_box((0.55, 0.9, 0.08), (12.2, 10.35, FZ + 0.78), None, mat.paint("#ECEAE4", 0.25, name="ROOF_白石台面"),
                         P + "台盆台面",
                         anchor="bottom", width=0.004)
    vb = kit.beveled_box((0.5, 0.85, 0.5), (12.2, 10.35, FZ + 0.28), None, TEAK, P + "台盆柜", anchor="bottom", width=0.006)
    bowl = kit.lathe([(0, 0), (0.16, 0.0), (0.2, 0.06), (0.21, 0.13), (0.195, 0.13), (0.18, 0.06), (0.0, 0.02)], 32,
                     (12.2, 10.35, FZ + 0.86), mat=mat.paint("#F4F3EF", 0.15, name="ROOF_白瓷"), name=P + "台上盆")
    tap = tube_path([(12.0, 10.35, FZ + 0.86), (12.0, 10.35, FZ + 1.12), (12.12, 10.35, FZ + 1.14)], 0.012, BRASS, "龙头")
    van = join([vt, vb, bowl, tap], "台盆柜")
    T(van, role="furniture", collide=True, room=room, label_zh="台盆柜（挂墙）")
    van["float_ok"] = True                                 # 挂墙柜，柜底离地 0.28
    bx((0.012, 0.8, 0.9), (11.906, 10.35, FZ + 1.1), mat.get("镜面"), "卫生间镜", anchor="bottom", role="wall_mounted")
    rr = kit.lathe([(0.09 + 0.008 * math.cos(2 * math.pi * i / 8), 0.008 * math.sin(2 * math.pi * i / 8)) for i in range(9)], 20,
                   (13.82, 9.3, FZ + 1.2), (0, 90, 0), BRASS, P + "毛巾环")
    T(rr, role="wall_mounted")
    small(rr)
    kit.light("point", (12.85, 9.75, 12.6), 25, 3000, size=0.04, name=P + "卫生间灯", room=room)
    # 吊顶 + 筒灯 + 走廊灯
    ce = kit.extrude_polygon(HOUSE_POLY, CZ, CZ + 0.02, WHITE, P + "更衣间吊顶")
    T(ce, role="ceiling", room=room, label_zh="吊顶")
    dl = None
    for i, (x, y) in enumerate(((9.1, 9.75), (10.9, 9.75), (12.85, 9.75), (11.0, 6.3), (12.9, 6.3), (9.2, 8.0), (11.0, 8.0),
                                (12.9, 8.0))):
        if dl is None:
            dl = kit.cylinder(0.06, 0.01, (x, y, CZ - 0.01), mat=LAMP, name=P + "筒灯", segments=16)
            o = dl
        else:
            o = kit.dup(dl, (x, y, CZ - 0.01))
        T(o, role="light", room=room)
    for i, x in enumerate((9.2, 11.6)):
        kit.light("point", (x, 8.0, 12.6), 30, 3000, size=0.04, name=P + "走廊灯_%d" % i, room=room)
    # 架空层里：8 m³ 平衡水箱、砂缸过滤器、水泵、管（看不见，只进高精版）
    tank = bx((4.0, 2.0, 1.0), (11.05, 6.5, SZ), HDPE, "平衡水箱", anchor="bottom", role="equipment",
              label_zh="平衡水箱 8 m³（4×2×1 m）")
    hide_hi(tank)
    flt = kit.cylinder(0.35, 0.85, (9.3, 9.6, SZ), mat=HDPE, name=P + "砂缸过滤器")
    hide_hi(T(flt, role="equipment", label_zh="砂缸过滤器"))
    pump = bx((0.5, 0.3, 0.35), (10.3, 9.6, SZ), mat.get("漆金属_白"), "循环水泵", anchor="bottom", role="equipment")
    hide_hi(pump)
    pipe = tube_path([(10.3, 9.75, SZ + 0.6), (10.3, 11.4, SZ + 0.6), (10.3, 20.0, SZ + 0.6)], 0.04, HDPE, "回水管")
    hide_hi(T(pipe, role="equipment", float_ok=True))      # 管子挂在架空层支墩间的管卡上
    pipe2 = tube_path([(11.05, 7.5, SZ + 0.85), (11.05, 20.3, SZ + 0.85)], 0.05, HDPE, "溢水回水管")
    hide_hi(T(pipe2, role="equipment", float_ok=True))
    hatch = bx((0.8, 0.8, 0.005), (12.9, 8.0, FZ), STEEL, "检修口盖板", anchor="bottom", role="floor",
               label_zh="架空层检修口")
    dev("更衣淋浴间：走廊 y 7.4–8.6 从西门通到东窗；北排更衣一、更衣二、卫生间（门洞 0.9，三扇门会往屋里开），南排毛巾柜角、两间淋浴"
        "（深灰马赛克墙、玻璃门、顶喷+手持+恒温阀）；吊顶 12.75；架空层里 8 m³ 平衡水箱（总图 balance_tank_m3=8）、砂缸、水泵")
    kit.use(ROOT_COLL)


# =========================================================================== 9 门楼塔：钟房、观星台
def ring_rail(c, r, z, a0, a1, h, name, room, step_deg=None):
    """沿圆弧的栏杆：上扶手、下横杆、竖杆净距 ≤0.09。角度按度，逆时针 a0→a1。"""
    n = max(2, int(abs(a1 - a0) / 6.0))
    arc = [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
           for i in range(n + 1)]
    top = tube_path([(x, y, z + h) for x, y in arc], 0.022, STEEL, name + "_扶手", role="railing", room=room)
    bot = tube_path([(x, y, z + 0.06) for x, y in arc], 0.012, STEEL, name + "_下横杆", role="railing", room=room)
    top["float_ok"] = True
    bot["float_ok"] = True
    L = math.radians(abs(a1 - a0)) * r
    nb = math.ceil(L / 0.098)                                     # 净缝 ≤0.088
    bar = None
    for i in range(nb + 1):
        a = math.radians(a0 + (a1 - a0) * i / nb)
        p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a), z)
        if bar is None:
            bar = kit.cylinder(0.008, h, p, mat=STEEL, name=P + name + "_竖杆", segments=6)
            o = bar
        else:
            o = kit.dup(bar, p)
        T(o, role="railing", room=room)
    for a in (a0, a1):
        p = (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)), z)
        o = kit.cylinder(0.025, h + 0.02, p, mat=STEEL, name=P + name + "_端柱", segments=12)
        T(o, role="railing", room=room)
    return arc


def gear(r, teeth, th, m, name):
    pts = []
    da = 2 * math.pi / teeth
    rt = r + min(0.018, r * 0.1)
    for k in range(teeth):
        a = da * k
        for f, rr in ((0.0, r), (0.2, rt), (0.5, rt), (0.7, r)):
            pts.append((rr * math.cos(a + da * f), rr * math.sin(a + da * f)))
    holes = [circle((0, 0), max(0.008, r * 0.08), 12)]
    if r > 0.1:
        for s in range(4):
            a0 = s * math.pi / 2 + 0.18
            a1 = (s + 1) * math.pi / 2 - 0.18
            win = [(r * 0.3 * math.cos(a0 + (a1 - a0) * i / 6), r * 0.3 * math.sin(a0 + (a1 - a0) * i / 6)) for i in range(7)]
            win += [(r * 0.78 * math.cos(a1 - (a1 - a0) * i / 6), r * 0.78 * math.sin(a1 - (a1 - a0) * i / 6)) for i in range(7)]
            holes.append(win)
    return kit.extrude_polygon(pts, -th / 2, th / 2, m, P + name, holes=holes)


def clockroom():
    k = kit.collection(P + "门楼塔", CODE)
    kit.use(k)
    room = "RF_GATE"
    # 梯井护栏（钟房层）：西边贴墙那段不用；楼梯上下口 202°–285° 留开
    ring_rail(GATE_C, 1.62, FZ, 285.0, 360.0 + 163.0, 1.1, "钟房梯井护栏", room)
    end = bx((0.06, 0.06, 1.12), (-3.97, GATE_C[1] + 1.62 * math.sin(math.radians(163)), FZ), STEEL, "钟房梯井护栏_贴墙端柱",
             anchor="bottom", role="railing", room=room)
    # 十二生肖大钟机芯：钢架台、平床铸铁机芯、黄铜齿轮、摆、重锤、引出轴通到南墙钟心 (0,-0.9,12.3)
    mz = FZ + 1.25
    legs = []
    for dx in (-0.5, 0.5):
        for dy in (-0.25, 0.25):
            legs.append(kit.box((0.05, 0.05, mz - FZ), (dx, -0.15 + dy, (FZ + mz) / 2), None, IRON, P + "机芯台腿"))
    legs.append(kit.box((1.1, 0.6, 0.04), (0, -0.15, mz - 0.02), None, IRON, P + "机芯台面"))
    stand = join(legs, "机芯钢架台")
    T(stand, role="furniture", room=room, collide=True, label_zh="机芯钢架台")
    bed = [kit.beveled_box((0.9, 0.36, 0.06), (0, -0.15, mz), None, IRON, P + "机芯床身", anchor="bottom", width=0.005)]
    for dx in (-0.42, 0.42):
        bed.append(kit.beveled_box((0.04, 0.36, 0.55), (dx, -0.15, mz + 0.06), None, IRON, P + "机芯侧架", anchor="bottom",
                                   width=0.004))
    for dz in (0.2, 0.45):
        bed.append(kit.box((0.84, 0.02, 0.02), (0, -0.15, mz + 0.06 + dz), (90, 0, 0), STEEL, P + "机芯轴"))
    mv = join(bed, "钟机芯架")
    T(mv, role="furniture", room=room, clickable=True, label_zh="十二生肖大钟机芯")
    for i, (x, z, r, n) in enumerate(((-0.2, 0.26, 0.20, 60), (0.12, 0.51, 0.13, 40), (0.28, 0.26, 0.09, 24),
                                       (-0.05, 0.50, 0.07, 18), (0.30, 0.50, 0.11, 30))):
        g = gear(r, n, 0.012, BRASS, "机芯齿轮_%d" % i)
        g.location = (x, -0.15 + (0.05 if i % 2 else -0.05), mz + 0.06 + z)
        g.rotation_euler = (math.radians(90), 0, math.radians(i * 7))
        T(g, role="furniture", room=room, label_zh="黄铜齿轮")
        g["float_ok"] = True
    esc = gear(0.06, 30, 0.006, BRASS, "擒纵轮")
    esc.location = (0.0, -0.15, mz + 0.62)
    esc.rotation_euler = (math.radians(90), 0, 0)
    T(esc, role="furniture", room=room)
    esc["float_ok"] = True
    prod = rod((0.0, -0.05, mz + 0.62), (0.0, -0.05, FZ + 0.35), 0.008, STEEL, "钟摆杆", role="hanging")
    bob = kit.cylinder(0.12, 0.04, (0.0, -0.03, FZ + 0.3), (90, 0, 0), BRASS, P + "钟摆锤", segments=32)
    T(bob, role="hanging", room=room, label_zh="钟摆（1 m，2 秒一摆）", anim="pendulum", x_period_s=2.0)
    drum = kit.cylinder(0.08, 0.3, (-0.34, -0.15, mz + 0.2), (0, 90, 0), IRON, P + "重锤卷筒")
    drum.location = (-0.49, -0.15, mz + 0.2)
    T(drum, role="furniture", room=room)
    drum["float_ok"] = True
    rod((-0.47, -0.07, mz + 0.12), (-0.47, -0.07, FZ + 0.65), 0.004, STEEL, "重锤钢丝", role="hanging")
    wt = kit.cylinder(0.08, 0.38, (-0.47, -0.07, FZ + 0.25), mat=IRON, name=P + "重锤")
    T(wt, role="hanging", room=room, label_zh="走时重锤")
    # 引出轴：机芯 → 南墙钟心（12.3），墙上黄铜过桥齿轮箱
    rod((0.12, -0.15, mz + 0.57), (0.12, -0.6, 12.3), 0.012, STEEL, "引出轴斜段", role="hanging")
    rod((0.12, -0.6, 12.3), (0.0, -0.86, 12.3), 0.012, STEEL, "引出轴", role="hanging")
    mw = bx((0.34, 0.08, 0.34), (0, -0.86, 12.3), BRASS, "钟心过桥齿轮箱", role="wall_mounted", label_zh="钟心齿轮箱（带动外面的时针分针）")
    # 玻璃防护罩（孩子够不着齿轮）
    gx0, gx1, gy0, gy1, gz1 = -0.66, 0.66, -0.85, 0.24, FZ + 2.15      # v5：罩子收窄，去石梯的口子 ≥0.80
    glass_parts = []
    for (cx, cy, sx, sy) in (((gx0 + gx1) / 2, gy0, gx1 - gx0, 0.01), ((gx0 + gx1) / 2, gy1, gx1 - gx0, 0.01),
                             (gx0, (gy0 + gy1) / 2, 0.01, gy1 - gy0), (gx1, (gy0 + gy1) / 2, 0.01, gy1 - gy0)):
        glass_parts.append(kit.box((sx, sy, gz1 - FZ - 0.05), (cx, cy, FZ + 0.05), None, SHOWCASE, P + "机芯防护罩玻璃",
                                   anchor="bottom"))
    glass_parts.append(kit.box((gx1 - gx0, gy1 - gy0, 0.01), ((gx0 + gx1) / 2, (gy0 + gy1) / 2, gz1), None, SHOWCASE,
                               P + "机芯防护罩顶"))
    gc = join(glass_parts, "机芯玻璃防护罩")
    T(gc, role="glass", web_role="glass", room=room, collide=True, label_zh="机芯玻璃防护罩")
    fr = []
    for (x, y) in ((gx0, gy0), (gx1, gy0), (gx0, gy1), (gx1, gy1)):
        fr.append(kit.box((0.03, 0.03, gz1 - FZ), (x, y, (FZ + gz1) / 2), None, BRASS, P + "防护罩立框"))
    fr.append(kit.box((gx1 - gx0, 0.03, 0.05), ((gx0 + gx1) / 2, gy1, FZ + 0.025), None, BRASS, P + "防护罩踢脚"))
    frm = join(fr, "机芯防护罩框")
    T(frm, role="trim", room=room)
    plq = bx((0.3, 0.008, 0.12), (0.0, gy1 + 0.01, FZ + 1.1), BRASS, "机芯铭牌", role="wall_mounted", label_zh="铭牌：十二生肖大钟")
    small(plq)
    # 长凳、壁灯、吊灯
    bp = [kit.box((0.42, 1.6, 0.05), (3.7, 1.9, FZ + 0.43), None, TEAK, P + "钟房长凳面")]
    for yy in (1.3, 2.5):
        bp.append(kit.box((0.38, 0.06, 0.43), (3.7, yy, FZ + 0.215), None, IRON, P + "钟房长凳腿"))
    b = join(bp, "钟房长凳")
    T(b, role="furniture", room=room, collide=True, label_zh="长凳")
    sc0 = None
    for i, (x, y, rz) in enumerate(((3.985, 0.4, -90), (3.985, 3.4, -90), (-3.985, -0.3, 90), (1.4, 4.685, 0))):
        if sc0 is None:
            pl = kit.box((0.12, 0.03, 0.2), (0, 0, 0), None, BRASS, P + "壁灯底板")
            sh = kit.cylinder(0.07, 0.16, (0, -0.1, -0.05), mat=LAMP, name=P + "壁灯罩", segments=16)
            sc0 = join([pl, sh], "壁灯")
            o = sc0
        else:
            o = kit.dup(sc0)
        o.location = (x, y, FZ + 2.2)
        o.rotation_euler = (0, 0, math.radians(rz))
        T(o, role="wall_mounted", room=room, label_zh="壁灯")
        nx, ny = rotz((0, -0.12), rz)
        kit.light("point", (x + nx, y + ny, FZ + 2.15), 35, 2700, size=0.04, name=P + "钟房壁灯光_%d" % i, room=room)
    ch = rod((1.4, 1.9, 17.67), (1.4, 1.9, 14.6), 0.006, IRON, "吊灯链", role="hanging")
    lan = kit.lathe([(0, 0), (0.18, 0.05), (0.22, 0.3), (0.2, 0.55), (0.08, 0.65), (0, 0.7)], 8, (1.4, 1.9, 13.9), mat=LAMP,
                    name=P + "灯笼吊灯")
    T(lan, role="hanging", room=room, label_zh="灯笼吊灯", x_switch="lamp")
    kit.light("point", (1.4, 1.9, 14.2), 120, 2700, size=0.1, name=P + "钟房吊灯光", room=room)
    # 保养工具柜（油壶、扳手放里面）、小凳、盆栽
    tc = [kit.beveled_box((1.0, 0.42, 1.1), (-3.3, -0.66, FZ), None, TEAK, P + "工具柜体", anchor="bottom", width=0.006)]
    for xx in (-3.52, -3.08):
        tc.append(kit.box((0.012, 0.02, 0.12), (xx, -0.445, FZ + 0.75), None, BRASS, P + "工具柜拉手"))
    tc.append(kit.box((0.96, 0.01, 0.005), (-3.3, -0.445, FZ + 0.55), None, IRON, P + "工具柜门缝"))
    tcab = join(tc, "钟房工具柜")
    T(tcab, role="furniture", collide=True, room=room, label_zh="机芯保养工具柜")
    can = kit.lathe([(0, 0), (0.07, 0), (0.07, 0.12), (0.03, 0.16), (0.012, 0.26), (0, 0.26)], 16, (-3.6, -0.66, FZ + 1.1),
                    mat=mat.paint("#2E5E3A", 0.4, name="ROOF_油壶绿"), name=P + "油壶")
    T(can, role="furniture", room=room, label_zh="钟油壶")
    small(can)
    st_ = [kit.cylinder(0.17, 0.04, (0, 0, FZ + 0.44), mat=TEAK, name=P + "小凳面")]
    for a in (0, 120, 240):
        fx, fy = rotz((0.13, 0), a)
        st_.append(rod((fx, fy, FZ), (fx * 0.6, fy * 0.6, FZ + 0.44), 0.016, IRON, "小凳腿"))
    stool = join(st_, "钟房小凳")
    stool.location = (2.0, 0.6, 0)
    T(stool, role="furniture", collide=True, room=room, label_zh="小凳")
    dev("钟房：机芯放在钟心正后方（钢架台 + 平床铸铁机芯 + 黄铜齿轮 + 1 m 摆 + 重锤），引出轴到南墙钟心 (0,-0.9,12.3)；"
        "外加 1.7×1.4 黄铜框玻璃防护罩（孩子够不着齿轮）；梯井 r1.62 护栏，楼梯上下口 202°–285° 留开，西边贴墙段不用")
    # ---- 观星台
    oz = 18.0
    # 垛口内侧透明护栏：玻璃离垛口内皮 0.05，顶 19.15（台面 +1.15），两头插到小角塔
    sides = [((-3.43, -1.0), (3.43, -1.0)), ((4.10, -0.33), (4.10, 4.13)), ((3.43, 4.80), (-3.43, 4.80)),
             ((-4.10, 4.13), (-4.10, -0.33))]
    for i, (a, b) in enumerate(sides):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        n = max(1, int(math.ceil(L / 1.6)))
        for j in range(n):
            t0, t1 = j / n, (j + 1) / n
            cx = a[0] + (b[0] - a[0]) * (t0 + t1) / 2
            cy = a[1] + (b[1] - a[1]) * (t0 + t1) / 2
            g = bx((L / n - 0.01, 0.012, 1.15), (cx, cy, oz), GLASS, "观星台护栏玻璃_%d_%d" % (i, j), rot=ang, anchor="bottom",
                   role="glass", web_role="glass", room=room, label_zh="垛口内侧透明护栏（台面 +1.15）")
            OBS_GUARD.append(g)
        c = rod((a[0], a[1], oz + 1.16), (b[0], b[1], oz + 1.16), 0.018, STEEL, "观星台护栏压顶_%d" % i, role="railing")
        OBS_GUARD.append(c)
    dev("观星台：SHELL_A 垛口缺口底只比台面高 0.9 m，按它的说明要求在垛口内侧 0.05 m 加 12 mm 夹层玻璃护栏，顶 19.15"
        "（台面 +1.15），四段两头都插进小角塔")
    # 梯井护栏 + 门禁小门（顶门带儿童门禁）：开口 45°–100°
    ring_rail(GATE_C, 1.62, oz, 100.0, 405.0, 1.1, "观星台梯井护栏", room)
    pa = (GATE_C[0] + 1.62 * math.cos(math.radians(45)), GATE_C[1] + 1.62 * math.sin(math.radians(45)))
    pb = (GATE_C[0] + 1.62 * math.cos(math.radians(100)), GATE_C[1] + 1.62 * math.sin(math.radians(100)))
    L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    ang = math.degrees(math.atan2(pb[1] - pa[1], pb[0] - pa[0]))
    w = L - 0.07
    # 改动 E36③：小门顶 ≥ 台面 + 1.10 → 上框中心 oz+1.13，顶 oz+1.1425
    gp = [kit.box((w, 0.025, 0.025), (w / 2 + 0.035, 0, oz + 1.13), None, STEEL, P + "门禁小门上框"),
          kit.box((w, 0.025, 0.025), (w / 2 + 0.035, 0, oz + 0.08), None, STEEL, P + "门禁小门下框")]
    nbar = math.ceil(w / 0.098)                                   # 净缝 ≤0.088
    for i in range(nbar + 1):
        gp.append(kit.box((0.012, 0.012, 1.05), (0.035 + w * i / nbar, 0, oz + 0.605), None, STEEL, P + "门禁小门竖杆"))
    leaf = join(gp, "观星台门禁小门")
    leaf.location = (pa[0], pa[1], 0)
    leaf.rotation_euler = (0, 0, math.radians(ang))
    T(leaf, role="door", anim="door", x_hinge_axis="z", room=room, clickable=True, label_zh="观星台梯口门禁小门（大人刷卡）",
      x_open_deg=-150, x_self_closing=True)
    rd_ = bx((0.08, 0.03, 0.13), (pb[0] + 0.05, pb[1], oz + 1.2), IRON, "观星台读卡器", anchor="bottom", role="railing",
             label_zh="刷卡门禁")
    rd_["float_ok"] = True
    # 望远镜（折射镜 + 三脚架 + 赤道仪）、长凳、星图牌、红色夜灯
    tx, ty = 1.38, 2.46                                   # v5：离长凳远一点，中间 ≥0.80
    tp = []
    for a in (0, 120, 240):
        fx, fy = rotz((0.55, 0), a)
        tp.append(rod((tx + fx, ty + fy, oz), (tx, ty, oz + 1.12), 0.018, mat.paint("#2B2B2E", 0.4, name="ROOF_脚架黑"),
                      "望远镜脚架"))
    tp.append(kit.cylinder(0.07, 0.12, (tx, ty, oz + 1.1), mat=mat.paint("#EDEDEA", 0.35, name="ROOF_仪器白"),
                           name=P + "赤道仪"))
    tube = kit.cylinder(0.065, 1.05, (0, 0, 0), (0, 0, 0), mat.paint("#F3F3F0", 0.25, name="ROOF_镜筒白"), P + "镜筒")
    tube.rotation_euler = (math.radians(-55), 0, math.radians(200))
    tube.location = (tx - 0.25, ty + 0.12, oz + 1.25)
    tp.append(tube)
    dew = kit.cylinder(0.075, 0.18, (0, 0, 0), (0, 0, 0), mat.paint("#1E1E20", 0.5, name="ROOF_遮光罩黑"), P + "遮光罩")
    dew.rotation_euler = tube.rotation_euler
    dew.location = Vector(tube.location) + (tube.matrix_basis.to_3x3() @ Vector((0, 0, 1.0)))
    tp.append(dew)
    tel = join(tp, "望远镜")
    T(tel, role="furniture", room=room, clickable=True, collide=True, label_zh="望远镜")
    OBS_FIXED.append(tel)
    # 改动 E36①：长凳在台东侧，南北走向（x 2.45–2.87、y 0.22–1.82），离玻璃 ≥1.20（站上去翻不过），离梯井护栏 ≥0.6；
    # 一条长凳（原北边那条去掉），望远镜三脚架也 ≥0.6
    bp = [kit.box((0.42, 1.6, 0.05), (2.66, 1.02, oz + 0.43), None, TEAK, P + "观星长凳面")]
    for yy in (0.42, 1.62):
        bp.append(kit.box((0.38, 0.06, 0.43), (2.66, yy, oz + 0.215), None, IRON, P + "观星长凳腿"))
    b = join(bp, "观星长凳")
    T(b, role="furniture", room=room, collide=True, label_zh="长凳（离护栏 ≥1.2 m）", x_obs_fixed=True)
    OBS_FIXED.append(b)
    for i, (x, y) in enumerate(((-3.2, -0.9), (3.2, -0.9), (3.2, 4.7), (-0.8, 4.7))):
        o = kit.cylinder(0.05, 0.03, (x, y, oz + 0.3), (90, 0, 0), LAMP_RED, P + "观星红色夜灯")
        T(o, role="light", room=room, label_zh="观星红色夜灯")
        small(o)
    kit.light("point", (0.0, 1.9, oz + 0.4), 8, 1500, size=0.05, name=P + "观星台红光", room=room)
    kit.use(ROOT_COLL)


# =========================================================================== 检查：扫缝
def bvh_of(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in objs:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        M = o.matrix_world
        base = len(verts)
        verts += [M @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def runs(misses, step):
    """连续没挡住的射线 → 缝宽（米）。"""
    out, cur = [], 0
    for m_ in misses + [False]:
        if m_:
            cur += 1
        elif cur:
            out.append(round(cur * step, 3))
            cur = 0
    return out


def sweeps():
    bpy.context.view_layer.update()
    res = {}
    # 1 池南护栏：从护栏南侧 0.3 m 往北打，x 从女儿墙内皮到内皮，每 1 cm 一根，三个高度
    t = bvh_of(FENCE)
    step = 0.01
    xs = [-13.85 + step * (i + 0.5) for i in range(int(27.7 / step))]
    r1 = {}
    for z in (FZ + 0.07, FZ + 0.45, FZ + 0.9, FZ + 1.15):
        miss = [t.ray_cast(Vector((x, FENCE_Y - 0.3, z)), Vector((0, 1, 0)), 0.6)[0] is None for x in xs]
        rr = runs(miss, step)
        r1["z+%.2f" % (z - FZ)] = dict(gaps=len(rr), max_gap_m=max(rr) if rr else 0.0)
    res["池南护栏"] = r1
    # 2 观星台：台中心往外 360° 每 0.25°，两个高度；打到玻璃或小角塔圆（解析）算挡住
    t2 = bvh_of(OBS_GUARD)
    cs = [(-4.3, -1.2), (4.3, -1.2), (4.3, 5.0), (-4.3, 5.0)]
    r2 = {}
    for z in (18.3, 18.95):
        miss = []
        for i in range(1440):
            a = math.radians(i * 0.25)
            d = Vector((math.cos(a), math.sin(a), 0))
            o = Vector((0.0, 1.9, z))
            hit = t2.ray_cast(o, d, 8.0)[0] is not None
            if not hit:                              # 小角塔
                for c in cs:
                    oc = Vector((o.x - c[0], o.y - c[1], 0))
                    b = oc.dot(d)
                    cc = oc.dot(oc) - 0.81
                    if b * b - cc >= 0 and -b - math.sqrt(b * b - cc) > 0:
                        hit = True
                        break
            miss.append(not hit)
        rr = runs(miss, 0.25)
        r2["z%.2f" % z] = dict(gaps=len(rr), max_gap_deg=max(rr) if rr else 0.0)
    res["观星台垛口护栏"] = r2
    # 3 池侧挡板 + 接水台北护栏：池里往东西打（y 24.9–27.7），接水台往北打
    t3 = bvh_of(BAFFLE)
    r3 = {}
    ys = [24.86 + 0.01 * i for i in range(int((27.68 - 24.86) / 0.01))]
    for sx in (-1, 1):
        for z in (10.0, 10.9, 11.5, 11.9):
            miss = [t3.ray_cast(Vector((sx * 12.0, y, z)), Vector((sx, 0, 0)), 1.5)[0] is None for y in ys]
            if z < 10.75:
                miss = [m_ for m_, y in zip(miss, ys) if y > 26.2]        # 池壁以下只看接水段
            rr = runs(miss, 0.01)
            r3["%s_z%.2f" % ("东" if sx > 0 else "西", z)] = dict(gaps=len(rr), max_gap_m=max(rr) if rr else 0.0)
    xs3 = [-12.95 + 0.01 * i for i in range(2590)]
    for z in (9.4, 9.9, 10.3, 10.7, 11.05):
        miss = [t3.ray_cast(Vector((x, 27.2, z)), Vector((0, 1, 0)), 1.0)[0] is None for x in xs3]
        rr = runs(miss, 0.01)
        r3["北_z%.2f" % z] = dict(gaps=len(rr), max_gap_m=max(rr) if rr else 0.0)
    res["池侧挡板和接水台护栏"] = r3
    kit.log("扫缝：" + json.dumps(res, ensure_ascii=False))
    return res


def obs_clearance():
    """改动 E36①：观星台上能站能踩的固定件，逐件量到五道护栏的最近水平距离（按真顶点）。
    护栏面：东 x=4.094、西 x=−4.094、南 y=−0.994、北 y=4.794（12 mm 玻璃内皮）；梯井栏杆外皮 = 圆心 (−2.4, 2.0)、r 1.642。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in OBS_FIXED:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        M = o.matrix_world
        pts = [M @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        d = dict(东护栏=min(4.094 - p.x for p in pts), 西护栏=min(p.x + 4.094 for p in pts),
                 南护栏=min(p.y + 0.994 for p in pts), 北护栏=min(4.794 - p.y for p in pts),
                 梯井护栏=min(math.hypot(p.x - GATE_C[0], p.y - GATE_C[1]) - 1.642 for p in pts))
        d = {k: round(v, 3) for k, v in d.items()}
        d["最小"] = min(d.values())
        d["顶高（离台面）"] = round(max(p.z for p in pts) - 18.0, 3)
        out[o.name] = d
    kit.log("观星台固定件离护栏：" + json.dumps(out, ensure_ascii=False))
    return out


def prefix_nodes(path):
    """合装按前缀找件：glb 里不带 ROOF_ 的节点名（导出器起的实例节点 ROOF.0…、素材 LIB_…）一律加前缀。
    只改 JSON 块里的 nodes[].name，二进制块原样；模块根节点 ROOF 不改。"""
    import struct
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, _ = struct.unpack("<III", data[:12])
    jl, jt = struct.unpack("<II", data[12:20])
    js = json.loads(data[20:20 + jl].decode("utf-8"))
    rest = data[20 + jl:]
    n = 0
    for nd in js.get("nodes", []):
        nm = nd.get("name") or ""
        if nm == CODE or nm.startswith(P):
            continue
        if nm.startswith(CODE + "."):
            nd["name"] = P + "实例组_" + nm[len(CODE) + 1:]
        elif nm.startswith("LIB_"):
            nd["name"] = P + nm[4:]
        else:
            nd["name"] = P + (nm or "节点")
        n += 1
    jb = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    jb += b" " * ((4 - len(jb) % 4) % 4)
    total = 12 + 8 + len(jb) + len(rest)
    tmp = path + ".new"
    with open(tmp, "wb") as f:
        f.write(struct.pack("<III", magic, ver, total))
        f.write(struct.pack("<II", len(jb), jt))
        f.write(jb)
        f.write(rest)
    os.replace(tmp, path)
    left = [nd.get("name") for nd in js.get("nodes", []) if not (nd.get("name") == CODE or (nd.get("name") or "").startswith(P))]
    kit.log("节点加前缀 %d 个，%s 剩下不带前缀 %d 个" % (n, os.path.basename(path), len(left)))
    return dict(renamed=n, left=left)


def mesh_tris(coll):
    out = {}
    for o in kit._objs(coll):
        if o.type == "MESH":
            out[o.data.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return out


def compare01():
    """01 池里看无边：改前（_v1）和改后左右拼一张。"""
    import numpy as np
    qa = os.path.join(ROOT, "qa", "modules", CODE)
    nm = "01_池里看无边和大花园"
    pa, pb = os.path.join(qa, "_v1", nm + ".png"), os.path.join(qa, nm + ".png")
    if not (os.path.exists(pa) and os.path.exists(pb)):
        return None
    ia, ib = bpy.data.images.load(pa), bpy.data.images.load(pb)
    w, h = ia.size
    a = np.empty(w * h * 4, np.float32)
    b = np.empty(w * h * 4, np.float32)
    ia.pixels.foreach_get(a)
    ib.pixels.foreach_get(b)
    c = np.concatenate([a.reshape(h, w, 4), np.ones((h, 8, 4), np.float32), b.reshape(h, w, 4)], axis=1)
    out = bpy.data.images.new("cmp01", w * 2 + 8, h, alpha=True)
    out.pixels.foreach_set(c.ravel())
    p = os.path.join(qa, "对比_01_左改前右改后.png")
    out.filepath_raw = p
    out.file_format = "PNG"
    out.save()
    return p


# =========================================================================== 检查图上下文
def append_blend(path, prefix, keep, c):
    if not os.path.exists(path):
        kit.warn("上下文：没找到 " + path)
        return 0
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        names = [n for n in src.objects if n.startswith(prefix) and "碰撞" not in n]
        dst.objects = names
    n = 0
    for o in dst.objects:
        if o is None:
            continue
        c.objects.link(o)
        n += 1
    bpy.context.view_layer.update()
    drop = []
    for o in dst.objects:
        if o is None or o.type != "MESH" or o.children:
            continue
        bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
        zmax = max(v.z for v in bb)
        if not keep(o, bb, zmax) or o.hide_render:
            drop.append(o)
    for o in drop:
        bpy.data.objects.remove(o, do_unlink=True)
    return n - len(drop)


def build_context(shell=False):
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    srcs = []
    if shell:
        na = append_blend(os.path.join(OUT, "SHELL_A.blend"), "SHELL_A", lambda o, bb, z: z > 4.0, c)
        nb = append_blend(os.path.join(OUT, "SHELL_B.blend"), "SHELL_B", lambda o, bb, z: z > 4.0, c)
        srcs.append("SHELL_A.blend %d 件、SHELL_B.blend %d 件（只取 z>4 的）" % (na, nb))
        try:
            nt = append_blend(os.path.join(OUT, "ATR.blend"), "ATR", lambda o, bb, z: min(v.z for v in bb) > 10.2, c)
            srcs.append("ATR.blend %d 件（只取 10.2 以上：玻璃亭、穹顶）" % nt)
        except Exception as e:      # noqa: BLE001
            kit.warn("上下文 ATR 没载进来：%s" % e)
    else:
        # 出检查图只载 ROOF 本块，不载外壳 → 屋顶层的墙、女儿墙、玻璃亭墙用 room_preview 当场生成
        kit.room_preview(level="RF", ceiling=False)
        # 预览楼板顶 10.32 会横穿池子；WRF_012/013/014 是本块自己做的池壁 → 这几件预览删掉
        drop = [o for o in bpy.data.objects if o.name.startswith("预览_楼板_")
                or o.name.startswith(("预览_墙_WRF_012", "预览_墙_WRF_013", "预览_墙_WRF_014"))]
        for o in drop:
            bpy.data.objects.remove(o, do_unlink=True)
        srcs.append("kit.room_preview(level=RF)：屋顶层墙、女儿墙、玻璃墙当场生成（不载外壳 blend/glb；预览楼板和池壁删掉 %d 件）"
                    % len(drop))
    g = kit.box((700, 700, 0.1), (0, 60, -0.05), None, mat.get("草坪"), "ctx_草地", coll=c)
    fc = kit.box((70, 80, 0.02), (0, -50, 0.0), None, mat.get("砾石路"), "ctx_前庭", coll=c)
    rnd = random.Random(4)
    pts = kit.scatter_points(rect(-110, 36, 110, 200), 15.0, seed=2, max_count=140)
    n_tree = 0
    for i, (x, y) in enumerate(pts):
        if abs(x) < 7 + (y - 36) * 0.08 and y < 150:      # 中轴留一条渐宽的草坪视廊
            continue
        kit.place("tree_oak_large" if i % 3 else "tree_ash_large", (x, y, 0), rot_deg=rnd.uniform(0, 360),
                  scale=rnd.uniform(0.75, 1.2), coll=c)
        n_tree += 1
    for y in range(44, 140, 9):                           # 视廊两边一对意大利柏
        for sx in (-1, 1):
            kit.place("tree_cypress", (sx * (8 + (y - 36) * 0.08), y, 0), rot_deg=0, scale=0.75, coll=c)
    path = kit.box((3.0, 110, 0.03), (0, 95, 0.0), None, mat.get("砾石路"), "ctx_中轴小路", coll=c)
    for x in (-24, -16, 16, 24):
        for y in (-30, -55, -80):
            kit.place("tree_cypress", (x, y, 0), rot_deg=0, scale=0.7, coll=c)
    srcs.append("草地 + 北面大花园 %d 棵树、中轴草坪视廊和意大利柏列、前庭砾石 + 意大利柏（示意，不是 SITE 正式件）" % n_tree)
    return srcs


VIEWS = [
    ("01_池里看无边和大花园", (0, 21.0, 11.2), (0, 75, 2), 22, "day", 0.0),
    ("02_屋顶泳池黄昏", (-13.4, 18.6, 12.0), (6, 24, 10.75), 20, "dusk", 0.4),
    ("03_观星台看前庭", (0, 1.9, 19.6), (0, -40, 2), 22, "day", 0.0),
    ("04_近景_泳池护栏与自闭门", (-11.0, 16.9, 11.9), (-9.0, 19.2, 10.9), 24, "day", 0.0),
    ("05_近景_星星光斑", (13.4, 19.7, 12.7), (6.0, 23.4, 10.1), 20, "day", 0.0),
    ("06_近景_溢水堰与接水台", (12.2, 24.4, 11.9), (2.0, 27.2, 9.6), 22, "day", 0.0),
    ("07_近景_西平台躺椅", (-7.4, 17.4, 12.0), (-12.0, 9.5, 10.4), 20, "day", 0.0),
    ("08_近景_更衣淋浴间", (8.5, 8.0, 12.05), (13.4, 6.3, 11.0), 16, "day", 0.8),
    ("09_近景_钟房机芯", (2.7, 3.7, 12.3), (0.0, -0.4, 11.7), 18, "day", 0.8),
    ("10_近景_观星台望远镜", (-3.0, 4.3, 19.8), (1.5, 0.3, 18.6), 20, "day", 0.0),
    ("11_屋顶夜景", (-13.4, 18.6, 12.0), (6, 24, 10.75), 20, "night", 1.0),
    ("12_鸟瞰屋顶", (-24, 40, 30), (0, 16, 10.5), 28, "day", 0.0),
    ("13_近景_观星台长凳与护栏", (-2.6, 4.2, 19.65), (3.4, 0.3, 18.4), 20, "day", 0.0),
]


def render_views(args):
    sc = bpy.context.scene
    out = []
    qa = os.path.join(ROOT, "qa", "modules", CODE)
    only = getattr(args, "views", "all")
    for (nm, loc, tgt, lens, world, expo) in VIEWS:
        if only != "all" and nm[:2] not in only.split(","):
            continue
        sc.view_settings.exposure = expo
        wname = world
        if world == "day":
            # 白天另放一盏太阳灯（方向照 HDRI），光源角 0.6°，星星洞投下的光斑边才清楚
            kit.world("day", sun=True, sun_strength=4.5)
            for o in bpy.data.objects:
                if o.get("role") == "sun" and o.type == "LIGHT":
                    o.data.angle = math.radians(0.6)
            wname = None
        p = kit.qa_render(os.path.join(qa, nm + ".png"), loc, tgt, lens, world=wname, samples=16 if args.quick else 24)
        out.append(p)
        kit.log("出图 " + nm)
        if args.quick:
            break
    sc.view_settings.exposure = 0.0
    for o in [o for o in bpy.data.objects if o.get("role") == "sun"]:
        bpy.data.objects.remove(o, do_unlink=True)
    return out


# =========================================================================== 网页版、手机版
def decimate(coll, pick, suffix):
    seen = {}
    for o in kit._objs(coll):
        if o.type != "MESH":
            continue
        me = o.data
        t = sum(len(p.vertices) - 2 for p in me.polygons)
        if me.name in seen:
            if seen[me.name] is not None:
                o.data = seen[me.name]
            continue
        ratio = pick(o, t)
        if ratio is None:
            seen[me.name] = None
            continue
        tmp = bpy.data.objects.new("tmp_dec", me)
        bpy.context.scene.collection.objects.link(tmp)
        md = tmp.modifiers.new("dec", "DECIMATE")
        md.ratio = ratio
        md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        new.name = me.name + suffix
        bpy.data.objects.remove(tmp, do_unlink=True)
        seen[me.name] = new
        seen[new.name] = new        # 共用网格只减一次（新网格名也记进 seen，后面的使用者不再减）
        for q in [q for q in bpy.data.objects if q.data is me]:
            q.data = new
    return len([v for v in seen.values() if v is not None])


def web_version(coll):
    n_hi = 0
    for o in list(kit._objs(coll)):
        if o.get("x_hi_only"):
            bpy.data.objects.remove(o, do_unlink=True)
            n_hi += 1
    r5.pergola_web()
    r5.give_maps()
    r5.slim_web(coll)

    def pick(o, t):
        if o.data.name in r5.NODEC:
            return None
        if o.get("asset") and t > 1500:
            return 0.3
        if t > 3000:
            return 0.5
        return None
    n = decimate(coll, pick, "_网页")
    kit.log("网页版：去掉架空层看不见的 %d 件，星星板换透明贴图薄板，减面网格 %d 个" % (n_hi, n))


def mobile_version(coll):
    removed = r5.mobile(coll)
    names = {o.name for o in SMALL if o and o.name in bpy.data.objects}
    for o in list(kit._objs(coll)):
        if o.name in names or o.name.startswith((P + "台阶防滑边", P + "挡板驳接夹", P + "卷毛巾", P + "洗浴瓶", P + "挂钩")) \
                or o.get("asset") in ("flower_rose", "grass_clump"):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    for o in kit._objs(coll):
        for md in list(getattr(o, "modifiers", [])):
            if md.type in ("BEVEL", "WEIGHTED_NORMAL"):
                o.modifiers.remove(md)
    # 每个共用网格手机版 ≥ 高精的 10%：素材网页版已是 30%，再乘 0.4 = 12%；自做件网页版 ≥50%，再乘 0.25 ≥ 12.5%
    def pick(o, t):
        if o.data.name in r5.NODEC or o.data.name.replace("_网页", "") in r5.NODEC:
            return None
        # 圆的东西和果汁杯手机档不减面：减了花盆柱子成八九边形，杯子的吸管橙片会没掉（v4）
        if any(k in o.name for k in ("顶棚柱", "花箱_", "花盆_", "边几", "甜甜圈", "水果盘", "西瓜盘", "救生圈", "凉棚柱", "庭院矮灯", "果汁杯", "果汁_", "_扇", "入池扶手")):
            return None
        if "竖杆" in o.data.name:                       # 栏杆竖杆手机版只减棱数不减根数：高度和缝不变
            return None
        if "躺椅" in o.data.name:
            return 0.2 if t >= 250 else None
        if "小黄鸭" in o.data.name:
            return 0.21 if t >= 250 else None
        return (0.4 if o.get("asset") else 0.25) if t >= 250 else None
    n = decimate(coll, pick, "_手机")
    kit.log("手机版：去掉 %d 个小件，减面网格 %d 个" % (removed, n))


# =========================================================================== 主程序
def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("ronly", "0"), ("stage", "all"), ("shell", "0")])
    stage = args.stage                 # build = 建模+检查+存高精；qa = 只出检查图；export = 只导网页版和手机版
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    random.seed(1)
    build_materials()
    decks()
    pool()
    baffles()
    r5.pergola()
    fence()
    lightwell()
    r5.furniture()
    poolhouse()
    clockroom()
    r5.pool_decor()
    r5.observatory()
    kit.use(ROOT_COLL)
    r5.infinity_lip()
    r5.guard_edges()
    r5.give_maps()
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="RF")
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"
    user_no_render = getattr(args, "no_render", False)
    user_no_export = getattr(args, "no_export", False)
    args.no_render = True
    if args.ronly == "1":
        build_context()
        render_views(args)
        return
    args.no_export = True
    global OUT
    OUT = args.out                              # 试跑写 blender/out/r5草稿/
    stp = os.path.join(OUT, CODE + ".stats.json")
    if stage in ("all", "build"):
        st = kit.finish(CODE, ROOT_COLL, args, ground_z=SZ)          # 统计、越界、悬空、存高精 .blend
        st["tris_total_hi"] = st.get("tris_total")
        st["tris_unique_hi"] = st.get("tris_unique")
        st["x_sweeps"] = sweeps()
        st["x_r5_clearance"] = r5.clearance()
        st["x_obs_clearance"] = obs_clearance()
        st["x_dev"] = DEV
    else:
        with open(stp, encoding="utf-8") as f:
            st = json.load(f)
        kit.tag_all(ROOT_COLL, module=CODE)
    if stage in ("all", "qa") and not user_no_render:
        st["x_context"] = build_context(shell=(args.shell == "1"))
        st["renders"] = sorted(set((st.get("renders") or []) + render_views(args)))   # 分批出图：累加
        if "01" in getattr(args, "views", "all").split(","):
            st["x_compare_01"] = compare01()
    if stage in ("all", "export") and not user_no_export:
        for c in list(bpy.data.collections):
            if c.name == "上下文_检查图用":
                for o in list(c.all_objects):
                    bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.collections.remove(c)
        kit.clear_preview()
        hi_t = mesh_tris(ROOT_COLL)
        web_version(ROOT_COLL)
        winfo = kit.export_glb(os.path.join(OUT, CODE + ".glb"), ROOT_COLL, root=CODE, image_format="WEBP")
        sw = kit.stats(ROOT_COLL)
        st["tris_total"] = sw["tris_total"]
        st["tris_unique"] = sw["tris_unique"]
        st["n_images"] = sw.get("n_images")
        st["web"] = dict(tris_total=sw["tris_total"], tris_unique=sw["tris_unique"], images=sw.get("images"), glb=winfo,
                         prefix=prefix_nodes(os.path.join(OUT, CODE + ".glb")))
        kit.log("网页版三角形 %d（去重 %d）" % (sw["tris_total"], sw["tris_unique"]))
        mobile_version(ROOT_COLL)
        info = kit.export_glb(os.path.join(OUT, CODE + "-手机.glb"), ROOT_COLL, root=CODE, image_format="WEBP")
        sm = kit.stats(ROOT_COLL)
        st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info,
                            prefix=prefix_nodes(os.path.join(OUT, CODE + "-手机.glb")))
        # 每个共用网格：手机版三角 / 高精三角（检查要 ≥10%）
        rat = {}
        for nm, t in mesh_tris(ROOT_COLL).items():
            base = nm.replace("_手机", "").replace("_网页", "")
            if base in hi_t and hi_t[base] >= 50:
                rat[base] = (hi_t[base], t, round(t / hi_t[base], 3))
        low = {k: v for k, v in rat.items() if v[2] < 0.10}
        st["x_mobile_ratio"] = dict(min=min((v[2] for v in rat.values()), default=None), below_10pct=low,
                                     n_meshes=len(rat),
                                     assets={k: v for k, v in rat.items() if k.startswith("LIB_")})
        kit.log("手机版共用网格最小比 %s，低于 10%% 的 %d 个" % (st["x_mobile_ratio"]["min"], len(low)))
        kit.log("手机版三角形 %d（去重 %d）" % (sm["tris_total"], sm["tris_unique"]))
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    pk = round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)
    runs_ = st.get("x_peak_rss_runs") or []
    runs_.append(dict(stage=stage, peak_mb=pk, views=getattr(args, "views", "all")))
    st["x_peak_rss_runs"] = runs_
    st["x_peak_rss_mb"] = pk
    kit.log("本进程（%s）峰值内存 %.1f MB" % (stage, pk))
    with open(stp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    zo = st["zone_check"].get("outside") or []
    print("ROOF 完成：高精三角 %s，网页三角 %s，越界 %d %s，悬空 %d %s，替身 %d" % (
        st.get("tris_total_hi"), st.get("tris_total"), len(zo), [o.get("name") if isinstance(o, dict) else o for o in zo][:12],
        len(st.get("floating") or []), (st.get("floating") or [])[:12], len(st.get("placeholders") or [])))


main()

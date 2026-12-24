# -*- coding: utf-8 -*-
"""
ATR.py —— 梦想城堡别墅 · 中庭（第 2 版建模，第 1 波）

范围：F1_HALL 中庭圆厅、F2_GALLERY 二楼环廊、RF_PAVILION 屋顶玻璃亭（总图 modules[ATR].zones）。
建：玻璃压花旋转楼梯（夹层玻璃踏步、压花夹层、磨砂防滑边、香槟金螺旋钢梁、不锈钢圆片夹具、内 0.9 扶手、外 1.2 护栏）、
    通高玻璃花柱（真花真叶、柱内暖光）、透明观光电梯（井道玻璃+香槟金框、导轨配重外露、轿厢 ELEV_CAB 单独成对象）、
    圆厅（12 根白大理石柱、黑白放射拼花、四个弧形壁龛、墙面饰面、吊顶）、二楼回廊（无立柱夹层玻璃栏板+铜扶手）、
    屋顶玻璃亭（地面、圆洞金色立柱栏杆、平顶玻璃、玻璃穹顶和金色肋、顶上排风窗）。
跑：python3 "ROOT/blender/run_blender.py" "ROOT/blender/modules/ATR.py" -- [--quick] [--no-render]
"""
import os
import sys
import math
import json

sys.stdout.reconfigure(line_buffering=True)
ROOT = os.environ.get("CASTLE_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "blender", "lib"))
import bpy      # noqa: E402
import bmesh    # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402
import kit      # noqa: E402
import mat      # noqa: E402
import plan     # noqa: E402,F401
import parts    # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "blender", "modules"))
import ATR_paint as PT     # noqa: E402
import ATR_palace as PAL   # noqa: E402
import ATR_inlay as INL    # noqa: E402
import ATR_flora as F_     # noqa: E402
import ATR_mobile as AM    # noqa: E402

CODE = "ATR"
NAME_ZH = "中庭"


class _NS:
    """给 ATR_palace 用：读这里的全局（COLL 会随 grp() 变，所以要现读）。"""

    def __getattr__(self, k):
        return globals()[k]


NS = _NS()

# ---------------------------------------------------------------- 总图（直接读 json，不依赖 plan.py 的字段适配）
P = json.load(open(os.path.join(ROOT, "00-设计", "master_plan.json"), encoding="utf-8"))
B = P["building"]
AT, ST, EL = B["atrium"], B["stair"], B["elevator"]
LV = {l["id"]: l for l in P["levels"]}
F1, F2, RF = LV["F1"]["floor_z"], LV["F2"]["floor_z"], LV["RF"]["floor_z"]
CE1, CE2 = LV["F1"]["ceiling_z"], LV["F2"]["ceiling_z"]
CX, CY = AT["center"]
HOLE = AT["radius"]                       # 5.2
RI, RO = ST["r_inner"], ST["r_outer"]     # 1.1 / 2.9
A0 = ST["start_angle_deg"]                # 105，逆时针上
T = 0.044                                 # 踏步玻璃总厚（三层夹层）
FC = ST["flower_column"]
TEXDIR = os.path.join(ROOT, "blender", "modules", "ATR_tex")
COLL = None
GROUPS = {}
FLOAT_OK = dict(float_ok=True)

# 房间内皮（墙中线 ±7 / 5 / 19，墙厚 0.2 → 内皮 ±6.9、5.1、18.9）
HX0, HX1, HY0, HY1 = -6.9, 6.9, 5.1, 18.9
# 玻璃亭内皮（玻璃墙中线 ±6.5 / 6.3 / 18，厚 0.15）
PX0, PX1, PY0, PY1 = -6.425, 6.425, 6.375, 17.925

# 电梯
EX, EY = EL["center"]
ESW, ESD = EL["size"]                     # 1.8 × 1.8 井道
SX0, SX1, SY0, SY1 = EX - ESW / 2, EX + ESW / 2, EY - ESD / 2, EY + ESD / 2   # 3.3–5.1 / 11.1–12.9
CAB_D, CAB_W = 1.4, 1.1                    # 轿厢：x 向进深 1.4，y 向宽 1.1（门朝东）
CAB_X = SX1 - 0.08 - CAB_D / 2             # 轿厢中心 x（门面离井道东面 8 cm）
CAB_Y = EY
STOPS = [("F1", F1), ("F2", F2), ("RF", RF)]


# ================================================================ 小工具
def M(m):
    return m if isinstance(m, bpy.types.Material) else mat.get(m)


def grp(name):
    """切换子集合（ATR 下面分组，方便统计各组三角形）。"""
    global COLL
    c = GROUPS.get(name)
    if c is None:
        c = kit.collection("ATR_" + name, ROOT_COLL)
        GROUPS[name] = c
    COLL = c
    kit.use(c)
    return c


def pc(r, a_deg, z, cx=None, cy=None):
    cx = CX if cx is None else cx
    cy = CY if cy is None else cy
    a = math.radians(a_deg)
    return (cx + r * math.cos(a), cy + r * math.sin(a), z)


def circle(r, n=96, cx=None, cy=None, a0=0.0):
    return [pc(r, a0 + 360.0 * i / n, 0, cx, cy)[:2] for i in range(n)]


def mk(name, verts, faces, m=None, mats=None, mids=None, smooth=False, recalc=True, uv=True, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    o = bpy.data.objects.new(name, me)
    (coll or COLL).objects.link(o)
    for mm in (mats or ([m] if m is not None else [])):
        me.materials.append(M(mm))
    if mids:
        me.polygons.foreach_set("material_index", mids)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    if uv:
        kit.uv_world_box(o)
    return o


def loft(name, profs, m, cap=True, closed=False, smooth=False, **kw):
    """profs：若干截面（点数相同），相邻截面连四边面；closed=首尾相连成环（不封口）。"""
    n = len(profs[0])
    K = len(profs)
    vs = [p for pr in profs for p in pr]
    fs = []
    for i in range(K if closed else K - 1):
        i2 = (i + 1) % K
        for j in range(n):
            fs.append((i * n + j, i * n + (j + 1) % n, i2 * n + (j + 1) % n, i2 * n + j))
    if cap and not closed:
        fs.append(tuple(range(n)))
        fs.append(tuple(range((K - 1) * n, K * n)))
    return mk(name, vs, fs, m, smooth=smooth, **kw)


def sector(name, r0, r1, a0, a1, z0, z1, m, step=2.5, cx=None, cy=None, smooth=False):
    n = max(1, int(math.ceil(abs(a1 - a0) / step)))
    profs = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        profs.append([pc(r, a, z, cx, cy) for r, z in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))])
    return loft(name, profs, m, smooth=smooth)


def ring(name, r0, r1, z0, z1, m, seg=96, cx=None, cy=None, bevel=False):
    profs = [[pc(r, 360.0 * i / seg, z, cx, cy) for r, z in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))]
             for i in range(seg)]
    o = loft(name, profs, m, closed=True, smooth=True)
    o.data.set_sharp_from_angle(angle=math.radians(46.0))
    if bevel:
        kit.bevel(o, 0.002, 1)
    return o


def cyls(name, specs, m, seg=12, smooth=True):
    """多根圆柱合成一个网格。specs：(x, y, z0, z1, r) 竖直，或 (Matrix, r, h) 任意朝向（矩阵给圆柱中心和轴向 Z）。"""
    bm = bmesh.new()
    for s in specs:
        if isinstance(s[0], Matrix):
            mtx, r, h = s
        else:
            x, y, z0, z1, r = s
            h = z1 - z0
            mtx = Matrix.Translation((x, y, (z0 + z1) / 2))
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=h,
                              matrix=mtx)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    COLL.objects.link(o)
    me.materials.append(M(m))
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.update()
    kit.uv_world_box(o)
    return o


def radial_mtx(r, a_deg, z, cx=None, cy=None):
    """圆柱轴朝径向（玻璃夹具圆片用）。"""
    x, y, _ = pc(r, a_deg, z, cx, cy)
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(a_deg), 4, "Z") @ Matrix.Rotation(
        math.radians(90), 4, "Y")


def tube(name, path, r, m, seg=8):
    prof = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    o = kit.sweep(path, prof, mat=m, name=name, smooth_deg=70.0)
    return o


def set_uv(o, fn):
    me = o.data
    if "UVMap" in me.uv_layers:
        uvl = me.uv_layers["UVMap"]
    elif len(me.uv_layers):
        uvl = me.uv_layers[0]
    else:
        uvl = me.uv_layers.new(name="UVMap")
    for li, lp in enumerate(me.loops):
        uvl.data[li].uv = fn(me.vertices[lp.vertex_index].co)


def notched_hole(r, n=120):
    """中庭圆洞轮廓 + 东侧电梯井口（x 到 CX+5.12，|Δy| ≤ 0.92），给面层挖洞用。"""
    half, nx = 0.92, 5.12
    an = math.degrees(math.asin(half / r))
    am = math.degrees(math.asin(math.sqrt(max(r * r - nx * nx, 0)) / r)) if r > nx else 0.0
    pts = []
    for i in range(n):
        a = -180 + 360.0 * i / n
        if -an < a < an:
            continue
        if a > an and not pts_has_notch[0]:
            pass
        pts.append((a, pc(r, a, 0)[:2]))
    # 按角度插入缺口
    out = []
    inserted = False
    for a, p in pts:
        if a > an and not inserted:
            notch = [(CX + math.sqrt(r * r - half * half), CY - half), (CX + nx, CY - half)]
            if am > 0:
                notch.append((CX + nx, CY - math.sqrt(r * r - nx * nx)))
                k = 6
                for j in range(k + 1):
                    aa = -am + 2 * am * j / k
                    notch.append(pc(r, aa, 0)[:2])
                notch.append((CX + nx, CY + math.sqrt(r * r - nx * nx)))
            notch += [(CX + nx, CY + half), (CX + math.sqrt(r * r - half * half), CY + half)]
            out += notch
            inserted = True
        out.append(p)
    # 去掉相邻重合点
    res = []
    for p in out:
        if not res or (abs(p[0] - res[-1][0]) > 1e-4 or abs(p[1] - res[-1][1]) > 1e-4):
            res.append(p)
    return res


pts_has_notch = [False]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def obj_dims(o):
    bpy.context.view_layer.update()
    pts = []
    stack = [o]
    while stack:
        q = stack.pop()
        if q.type == "MESH":
            pts += [q.matrix_world @ Vector(c) for c in q.bound_box]
        stack += list(q.children)
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


_ASSET_SCALE = {}


def place_fit(asset, loc, rot=0.0, height=None, span=None, **tags):
    """摆素材并按目标高度（或最大水平尺寸）缩放；同一素材同一目标只量一次。底面落到 loc 的 z。"""
    key = (asset, height, span)
    if key not in _ASSET_SCALE:
        probe = kit.place(asset, (0, 0, 0), 0)
        lo, hi = obj_dims(probe)
        d = hi - lo
        ss = []
        if height:
            ss.append(height / max(d.z, 1e-3))
        if span:
            ss.append(span / max(d.x, d.y, 1e-3))
        s = min(ss)
        _ASSET_SCALE[key] = (s, lo.z * s)
        kit.log("素材 %s 原尺寸 %.2f×%.2f×%.2f → 缩放 %.3f" % (asset, d.x, d.y, d.z, s))
        bpy.data.objects.remove(probe, do_unlink=True)
    s, zoff = _ASSET_SCALE[key]
    x, y, z = loc
    o = kit.place(asset, (x, y, z - zoff), rot, s, name="ATR_" + asset, **tags)   # 素材对象补 ATR_ 前缀
    return o


# ================================================================ 材质
def build_materials():
    G = {}
    G["gold"] = mat.paint("#EBCB8A", 0.13, name="香槟金_ATR", metallic=1.0)
    G["brass"] = M("黄铜_拉丝")
    G["steel"] = M("不锈钢_拉丝")
    cg = M("玻璃_清").copy()                      # 超白低反射夹层玻璃：清到几乎看不见，只剩反光和边
    cg.name = "玻璃_清_超白_ATR"
    cg.node_tree.nodes.get("Principled BSDF").inputs["IOR"].default_value = 1.12
    G["glass"] = cg
    eg = M("玻璃_清").copy()                      # 玻璃的侧边是绿的
    eg.name = "玻璃_踏步绿边_ATR"
    eb = eg.node_tree.nodes.get("Principled BSDF")
    eb.inputs["Base Color"].default_value = (0.36, 0.72, 0.56, 1)
    eb.inputs["Roughness"].default_value = 0.04
    eb.inputs["Emission Color"].default_value = (0.18, 0.55, 0.4, 1)
    eb.inputs["Emission Strength"].default_value = 0.06
    G["tread_edge"] = eg
    # 花柱：减反射镀膜超白玻璃，用「透明度」不用「透射」——EEVEE 仰看时透射找不到后面的花会退回天空；
    # 薄壁圆筒的折射本来很小，透明度玻璃在 Cycles、网页里也都对
    ar = bpy.data.materials.new("减反射超白玻璃_ATR")
    bsa = ar.node_tree.nodes.get("Principled BSDF")
    bsa.inputs["Base Color"].default_value = (0.8, 0.87, 0.85, 1)
    bsa.inputs["Roughness"].default_value = 0.03
    bsa.inputs["Specular IOR Level"].default_value = 0.25
    bsa.inputs["Alpha"].default_value = 0.035
    ar.surface_render_method = "BLENDED"
    ar.use_backface_culling = False
    ar["x_note"] = "花柱玻璃：减反射镀膜超白玻璃（透明度 0.1，不用透射）"
    G["glass_ar"] = ar
    tg = M("玻璃_防滑").copy()                     # 釉点还在，只是压浅：原来的凹凸太深，近看像纱窗
    tg.name = "玻璃_防滑_踏步_ATR"
    tbs = tg.node_tree.nodes.get("Principled BSDF")
    for l in list(tbs.inputs["Roughness"].links):
        tg.node_tree.links.remove(l)
    tbs.inputs["Roughness"].default_value = 0.035
    for nd in tg.node_tree.nodes:
        if nd.type == "NORMAL_MAP":
            nd.inputs["Strength"].default_value = 0.18
    G["tread"] = tg
    G["white"] = marble_mat("暖白大理石_ATR", "暖白大理石.png", 3, "#F3EADB", "#C4A474", "#D9CBB4", 0.18)
    G["rose_marble"] = marble_mat("玫瑰大理石_ATR", "玫瑰大理石.png", 11, "#D9A99C", "#A85F58", "#EBCFC2", 0.16)
    G["green_marble"] = marble_mat("翠绿大理石_ATR", "翠绿大理石.png", 23, "#3F7462", "#B9D3BE", "#2A5446", 0.16)
    G["wall_warm"] = mat.paint("#F0E2C6", 0.8, name="暖米墙_ATR")
    G["led_soft"] = mat.paint("#FFF1CF", 0.4, name="按钮灯_ATR")
    G["black"] = M("深色大理石")
    G["plaster"] = M("乳胶漆_白")
    G["stone"] = M("石灰岩_光面")
    led_s = mat.paint("#FFE6B8", 0.5, name="踏步边灯_ATR")
    bse = led_s.node_tree.nodes.get("Principled BSDF")
    bse.inputs["Emission Color"].default_value = (1.0, 0.72, 0.4, 1)
    bse.inputs["Emission Strength"].default_value = 2.2
    G["tread_led"] = led_s
    G["soil"] = mat.paint("#3A2B20", 0.92, name="花柱土_ATR")
    G["led"] = M("灯泡_暖白")
    lb = G["led"].node_tree.nodes.get("Principled BSDF")     # 灯带原来 30，在花里是一圈刺眼的白环
    if lb is not None:
        lb.inputs["Emission Strength"].default_value = 3.0
    else:
        for nd in G["led"].node_tree.nodes:
            if nd.type == "EMISSION":
                nd.inputs["Strength"].default_value = 3.0
    G["lamp"] = M("灯罩_暖白")
    G["dark"] = M("漆金属_黑")
    # 磨砂防滑边：半透明白（网页里也能表现，不靠程序纹理）
    fm = bpy.data.materials.new("磨砂防滑边_ATR")
    bs = fm.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.86, 0.89, 0.89, 1)
    bs.inputs["Roughness"].default_value = 0.62
    bs.inputs["Alpha"].default_value = 0.38
    fm.surface_render_method = "DITHERED"
    fm.use_backface_culling = False
    G["frost"] = fm
    # 压花夹层：程序画一张真花瓣样的压花贴图（带透明），夹在两层玻璃中间
    pmat = F_.petal_mat("踏步花_ATR", rough=0.48, emit=0.16)
    built = [INL.build(v, 0.0, 10.0, RI, RO) for v in range(INL.NV)]
    G["inlay3"] = [b[0] for b in built]
    G["inlay_mat"] = pmat
    PAL.seen_from_below(pmat, 0.16, 0.6)          # 从楼梯底下抬头看：花瓣透光，不是一片黑点
    img, shade = INL.atlases([b[1] for b in built], pmat, os.path.join(TEXDIR, "压花图集.png"),
                             os.path.join(TEXDIR, "压花影.png"))
    pm = bpy.data.materials.new("压花夹层_ATR")
    nt = pm.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = shade                             # 高精：这层只有花落下的淡影，花本身是实体
    tx.name = "压花贴图"
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(tx.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 0.0
    PAL.only_from_above(nt, tx.outputs["Alpha"], bs.inputs["Alpha"])    # 影子只在俯看时有，仰看不挡花
    bs.inputs["Roughness"].default_value = 0.6
    bs.inputs["Specular IOR Level"].default_value = 0.0
    pm.surface_render_method = "DITHERED"
    pm.use_backface_culling = False
    pm["x_note"] = "踏步夹层：ATR 自制小花（程序建模）和它们的影子，CC0"
    img.use_fake_user = True                     # 网页版换图时还要用
    G["flower"] = pm
    return G


def make_pressed_flowers(path, S=1024, seed=11):
    """画一张 0.6 m 见方、可无缝平铺的压花贴图：五六瓣小花（粉、玫红、淡紫、勿忘我蓝、浅黄、白）、
    带叶脉的叶子、细茎；花瓣根深梢浅、有瓣脉和细斑，半透明。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rng = np.random.default_rng(seed)
    rgb = np.zeros((S, S, 3), np.float32)
    al = np.zeros((S, S), np.float32)

    def paint(cx, cy, rad, fn):
        r = int(rad) + 3
        ys = np.arange(int(cy) - r, int(cy) + r + 1)
        xs = np.arange(int(cx) - r, int(cx) + r + 1)
        Y, X = np.meshgrid(ys.astype(np.float32), xs.astype(np.float32), indexing="ij")
        col, a = fn(X - cx, Y - cy)
        iy, ix = ys % S, xs % S
        ii = np.ix_(iy, ix)
        sr, sa = rgb[ii], al[ii]
        rgb[ii] = sr * (1 - a[..., None]) + col * a[..., None]
        al[ii] = sa * (1 - a) + a

    def flower(R, n, base, tip, ctr, rot, pw):
        base, tip, ctr = np.array(base, np.float32), np.array(tip, np.float32), np.array(ctr, np.float32)

        def fn(dx, dy):
            rho = np.hypot(dx, dy)
            th = np.arctan2(dy, dx)
            m = np.zeros_like(rho)
            sh = np.zeros_like(rho)
            for k in range(n):
                ph = rot + 2 * np.pi * k / n + rng.normal(0, 0.08)
                u = rho * np.cos(th - ph)
                v = rho * np.sin(th - ph)
                a, b, uc = R * 0.52, R * pw * (1 + rng.normal(0, 0.06)), R * 0.5
                e = ((u - uc) / a) ** 2 + (v / b) ** 2
                mm = np.clip((1 - e) * 5, 0, 1)
                vein = 0.9 + 0.1 * np.cos(v / max(b, 1) * 10) * np.clip(u / R, 0, 1)
                t = np.clip(u / R, 0, 1) * vein
                newer = mm > m
                sh = np.where(newer, t, sh)
                m = np.maximum(m, mm)
            col = base[None, None, :] * (1 - sh[..., None]) + tip[None, None, :] * sh[..., None]
            cm = np.clip((R * 0.2 - rho) * 0.6, 0, 1)
            dots = (rng.random(rho.shape) > 0.7).astype(np.float32) * 0.25
            cc = ctr[None, None, :] * (1 - dots[..., None])
            col = col * (1 - cm[..., None]) + cc * cm[..., None]
            col = col * (0.9 + 0.1 * rng.random(rho.shape))[..., None]
            return col, np.maximum(m * 0.86, cm * 0.95)
        return fn

    def leaf(L, W, rot, green):
        green = np.array(green, np.float32)

        def fn(dx, dy):
            u = dx * math.cos(rot) + dy * math.sin(rot) + L / 2
            v = -dx * math.sin(rot) + dy * math.cos(rot)
            t = np.clip(u / L, 0, 1)
            w = W * np.sin(np.pi * t) ** 0.8
            m = np.clip((w - np.abs(v)) * 0.8, 0, 1) * ((u > 0) & (u < L))
            rib = np.clip(1.4 - np.abs(v), 0, 1)
            side = 0.94 + 0.06 * np.cos((u - np.abs(v) * 1.6) / L * 40)
            col = green[None, None, :] * (side * (1 - 0.25 * rib))[..., None]
            col = col * (0.9 + 0.1 * rng.random(u.shape))[..., None]
            return col, m * 0.9
        return fn

    # 茎
    for _ in range(50):
        x0, y0 = rng.uniform(0, S, 2)
        ang = rng.uniform(0, 2 * np.pi)
        ln = rng.uniform(40, 110)
        for s in np.linspace(0, 1, 40):
            cx = x0 + math.cos(ang + 0.5 * s) * ln * s
            cy = y0 + math.sin(ang + 0.5 * s) * ln * s
            paint(cx, cy, 2, lambda dx, dy: (np.full(dx.shape + (3,), (0.35, 0.45, 0.22), np.float32),
                                              np.clip(1.6 - np.hypot(dx, dy), 0, 1) * 0.85))
    for _ in range(85):
        L = rng.uniform(30, 75)
        g = [(0.36, 0.52, 0.26), (0.45, 0.58, 0.3), (0.3, 0.45, 0.28), (0.52, 0.6, 0.34)][rng.integers(4)]
        paint(rng.uniform(0, S), rng.uniform(0, S), L / 2 + 2, leaf(L, L * rng.uniform(0.16, 0.26),
                                                                  rng.uniform(0, 2 * np.pi), g))
    pal = [((0.88, 0.5, 0.62), (0.98, 0.78, 0.84), (0.95, 0.85, 0.4)),
           ((0.72, 0.22, 0.45), (0.9, 0.52, 0.68), (0.98, 0.9, 0.5)),
           ((0.6, 0.48, 0.8), (0.84, 0.76, 0.95), (0.98, 0.92, 0.6)),
           ((0.96, 0.82, 0.36), (1.0, 0.94, 0.62), (0.8, 0.5, 0.2)),
           ((0.9, 0.88, 0.82), (1.0, 0.99, 0.96), (0.95, 0.8, 0.3)),
           ((0.92, 0.5, 0.32), (1.0, 0.75, 0.55), (0.6, 0.3, 0.15)),
           ((0.82, 0.25, 0.25), (0.95, 0.5, 0.45), (0.3, 0.2, 0.1))]
    for _ in range(125):
        R = rng.uniform(12, 30)
        b, t, c = pal[rng.integers(len(pal))]
        paint(rng.uniform(0, S), rng.uniform(0, S), R + 2,
              flower(R, int(rng.choice([5, 5, 6, 8])), b, t, c, rng.uniform(0, 2 * np.pi), rng.uniform(0.28, 0.4)))
    for _ in range(130):   # 勿忘我小花
        R = rng.uniform(5, 9)
        paint(rng.uniform(0, S), rng.uniform(0, S), R + 2,
              flower(R, 5, (0.42, 0.55, 0.88), (0.6, 0.72, 0.96), (0.98, 0.9, 0.4), rng.uniform(0, 6.3), 0.42))
    st = rgb / np.maximum(al, 1e-4)[..., None]
    st = np.where(al[..., None] > 1e-3, st, np.array((0.9, 0.85, 0.8), np.float32))
    px = np.dstack([np.clip(st, 0, 1), np.clip(al, 0, 1)]).astype(np.float32)
    img = bpy.data.images.new("ATR_压花夹层", S, S, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    img.colorspace_settings.name = "sRGB"
    kit.log("压花贴图 %s" % path)
    return img


def marble_mat(name, fname, seed, base, vein, vein2, rough):
    img = PT.warm_marble(os.path.join(TEXDIR, fname), seed=seed, base=base, vein=vein, vein2=vein2)
    img.name = name
    return PT.tex_mat(img, name, rough=rough)


def tile_uv(k):
    """压花图集第 k 格（2 列 × 6 行）：u = 半径方向 1.8 m，v = 弧长 0.6 m。"""
    return (k % 2) * 0.5, (k // 2) / 6.0


def tread_uv(c, k, cx=0.0, cy=0.0, a_off=0.0):
    dx, dy = c.x - cx, c.y - cy
    r = math.hypot(dx, dy)
    a = math.atan2(dy, dx) - a_off
    a = (a + math.pi) % (2 * math.pi) - math.pi
    u0, v0 = tile_uv(k)
    u = min(0.999, max(0.001, (r - RI) / (RO - RI)))
    v = min(0.999, max(0.001, (r * a) / 0.6))
    return (u0 + 0.5 * u, v0 + v / 6.0)


# ================================================================ 楼梯几何
def stair_schedule():
    treads, lands = [], []
    a, z = A0, F1
    fl = ST["flights"]
    for fi, f in enumerate(fl):
        h = f["riser_h"]
        for ri, nrun in enumerate(f["runs"]):
            for _ in range(nrun):
                z += h
                treads.append((a, z, fi))
                a += 10.0
            if ri < len(f["runs"]) - 1:
                lands.append((a, a + f["landing_deg"], z, "mid"))
                a += f["landing_deg"]
        lv = ST["landings"][fi]
        lands.append((a, a + 30.0, z, lv["level"]))
        a += 30.0
    knots = [(A0, F1 - T)]
    t_end = {}
    for (ta, tz, fi) in treads:
        knots.append((ta + 10.0, tz - T))
    for (la, lb, lz, kind) in lands:
        knots.append((la, lz - T))
        knots.append((lb, lz - T))
    knots = sorted(set((round(k[0], 4), round(k[1], 5)) for k in knots))
    # 每段梯段：从段起点线性升到该段每个踏步末端
    return treads, lands, knots


def zs_fn(knots):
    xs = np.array([k[0] for k in knots])
    ys = np.array([k[1] for k in knots])
    # 段内取各踏步末端点连线（就是直线），平台是平段；起点在一层地面以下 T，夹到地面
    def f(th):
        return float(np.interp(th, xs, ys))
    return f


def green_edge(o, G):
    """玻璃板的四个侧面换成带绿的料（超白玻璃的边也发绿）。"""
    me = o.data
    me.materials.append(G["tread_edge"])
    idx = len(me.materials) - 1
    me.update()
    for p in me.polygons:
        if abs(p.normal.z) < 0.5:
            p.material_index = idx


def build_stair(G):
    grp("楼梯")
    treads, lands, knots = stair_schedule()
    zs = zs_fn(knots)
    a_end = lands[-1][1]
    kit.log("楼梯：踏步 %d，平台 %d，终点角 %.1f，到屋顶 %.3f" % (len(treads), len(lands), a_end, lands[-1][2]))
    PL = lambda th: zs(th) + T + 0.08          # 坡度线（踏步中部顶面附近）

    # --- 踏步（4 种压花错位，实例化）
    angs = [0, 2.5, 5, 7.5, 10]
    slab = loft("ATR_踏步玻璃", [[pc(r, a, z, 0, 0) for r, z in ((RI, -T), (RO, -T), (RO, 0), (RI, 0))]
                               for a in angs], G["tread"])
    green_edge(slab, G)
    kit.bevel(slab, 0.0025, 1)
    inter = []
    for v in range(12):
        vs, fs = [], []
        ia = [0.5 + 9.0 * i / 6 for i in range(7)]
        for i, a in enumerate(ia):
            vs += [pc(RI + 0.035, a, -0.034, 0, 0), pc(RO - 0.035, a, -0.034, 0, 0)]
        for i in range(len(ia) - 1):
            fs.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
        o = mk("ATR_踏步压花层_%d" % v, vs, fs, G["flower"], recalc=False, uv=False)
        set_uv(o, lambda c, v=v: tread_uv(c, v))
        inter.append(o)
    flo = []
    for v in range(12):
        o = bpy.data.objects.new("ATR_踏步压花朵_%d" % v, G["inlay3"][v].mesh("ATR_踏步压花朵_%d" % v, G["inlay_mat"]))
        COLL.objects.link(o)
        flo.append(o)
    zf = 0.0004
    frost = mk("ATR_踏步磨砂防滑边", [(RI + 0.012, 0.006, zf), (RO - 0.012, 0.006, zf), (RO - 0.012, 0.038, zf),
                                    (RI + 0.012, 0.038, zf)], [(0, 1, 2, 3)], G["frost"], recalc=False)
    hw_specs = []
    for r in (1.15, 2.84):
        x, y, _ = pc(r, 5.0, 0, 0, 0)
        hw_specs.append((x, y, -T - 0.006, -T, 0.036))       # 不锈钢圆片夹具
        hw_specs.append((x, y, -T - 0.0795, -T - 0.006, 0.014))  # 托杆
    hw = cyls("ATR_踏步夹具", hw_specs, G["steel"], seg=8)
    sk = loft("ATR_踏步内沿挡边", [[pc(r, a, z, 0, 0) for r, z in ((1.090, -T), (1.1076, -T), (1.1076, 0.15), (1.090, 0.15))]
                                for a in angs], G["glass"])
    kit.tag(sk, role="glass", label_zh="踏步内沿夹层玻璃挡边（15 cm 高，缝 ≤9 cm）")
    # v3 / 改动：每级踏步前沿下面挂一条 12 mm 超白玻璃挡条，往下 3.5 cm，上下踏步空档 0.116 → 约 0.081（≤0.09）
    RB = 0.035
    xa, xb = RI + 0.004, RO - 0.004
    rb = mk("ATR_踏步挡条", [(xa, 0.0, -T - RB), (xb, 0.0, -T - RB), (xb, 0.012, -T - RB), (xa, 0.012, -T - RB),
                          (xa, 0.0, -T), (xb, 0.0, -T), (xb, 0.012, -T), (xa, 0.012, -T)],
            [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], G["glass"])
    kit.tag(rb, role="glass", label_zh="踏步前沿玻璃挡条（改动，空档 ≤0.09）")
    led = mk("ATR_踏步边灯", [pc(r, a, -T / 2 - 0.004, 0, 0) for r in (1.125, 1.143) for a in (0.8, 5.0, 9.2)] +
             [pc(r, a, -T / 2 - 0.004, 0, 0) for r in (2.855, 2.873) for a in (0.8, 5.0, 9.2)],
             [(0, 3, 4, 1), (1, 4, 5, 2), (6, 9, 10, 7), (7, 10, 11, 8)], G["tread_led"], recalc=False, uv=False)
    srcs = [slab, frost, hw, sk, rb, led]
    for o in srcs + inter + flo:
        kit.tag(o, role="stair", label_zh="玻璃压花踏步", **FLOAT_OK)
    used = set()
    for i, (a, z, fi) in enumerate(treads):
        for o in srcs + [inter[(i * 5) % 12], flo[(i * 5) % 12]]:
            if o.name not in used:
                o.location = (CX, CY, z)
                o.rotation_euler = (0, 0, math.radians(a))
                used.add(o.name)
            else:
                d = kit.dup(o, (CX, CY, z), a, name=o.name)
                kit.tag(d, **FLOAT_OK)

    # --- 平台（含二层、屋顶的连桥）
    for li, (la, lb, lz, kind) in enumerate(lands):
        if kind == "mid":
            s = sector("ATR_楼梯平台_%d" % li, RI, RO, la, lb, lz - T, lz, G["tread"])
            green_edge(s, G)
            kit.bevel(s, 0.0025, 1)
        else:
            bdir = la + 15.0
            info = ST["landings"][0 if kind == "F2" else 1]
            bdir = info["bridge_dir_deg"]
            u_end = math.sqrt(5.16 ** 2 - 0.75 ** 2) + 0.005
            loc = []
            for j in range(9):
                aa = 15 - 30.0 * j / 8
                loc.append(pc(RI, bdir + aa, 0)[:2])
            loc += [pc(RO, bdir - 15, 0)[:2]]
            ca, sa = math.cos(math.radians(bdir)), math.sin(math.radians(bdir))
            for (u, v) in ((u_end, -0.75), (u_end, 0.75)):
                loc.append((CX + u * ca - v * sa, CY + u * sa + v * ca))
            loc.append(pc(RO, bdir + 15, 0)[:2])
            s = kit.extrude_polygon(loc, lz - T, lz, G["tread"], name="ATR_楼梯平台连桥_%s" % kind)
            kit.bevel(s, 0.0025, 1)
            # 连桥钢梁、横梁、门槛钢板
            L = u_end - 2.72
            for v in (-0.70, 0.70):
                um = 2.72 + L / 2
                kit.beveled_box((L, 0.08, 0.26), (CX + um * ca - v * sa, CY + um * sa + v * ca, lz - T - 0.13),
                                bdir, G["gold"], "ATR_连桥钢梁_%s" % kind, width=0.004)
            for u in (3.3, 4.1, 4.85):
                kit.box((0.06, 1.32, 0.12), (CX + u * ca, CY + u * sa, lz - T - 0.06), bdir, G["gold"],
                        "ATR_连桥横梁_%s" % kind)
            um = u_end + 0.08
            kit.beveled_box((0.24, 1.5, 0.008), (CX + um * ca, CY + um * sa, lz + 0.004), bdir, G["steel"],
                            "ATR_连桥门槛_%s" % kind, width=0.002)
            # 连桥两侧护栏
            for v in (-0.76, 0.76):
                um = (2.82 + u_end) / 2
                Lg = u_end - 2.82
                gx, gy = CX + um * ca - v * sa, CY + um * sa + v * ca
                g = kit.box((Lg, 0.0176, 1.24), (gx, gy, lz - 0.12 + 0.62), bdir, G["glass"],
                            "ATR_连桥护栏玻璃_%s" % kind)
                kit.tag(g, role="glass")
                p0 = (CX + 2.82 * ca - v * sa, CY + 2.82 * sa + v * ca, lz + 1.2)
                p1 = (CX + u_end * ca - v * sa, CY + u_end * sa + v * ca, lz + 1.2)
                tube("ATR_连桥扶手_%s" % kind, [p0, p1], 0.027, G["gold"])
                if kind == "RF":     # 屋顶层离地 10 m：金色立柱
                    specs = []
                    sg = 1.0 if v > 0 else -1.0
                    for t in np.linspace(0, 1, 4):
                        px, py = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
                        specs.append((px - 0.035 * sa * sg, py + 0.035 * ca * sg, lz - 0.05, lz + 1.2, 0.022))
                    cyls("ATR_连桥立柱_%s" % kind, specs, G["gold"])
        skl = sector("ATR_平台内沿挡边_%d" % li, 1.090, 1.1076, la, lb, lz - T, lz + 0.15, G["glass"], step=3.0)
        kit.tag(skl, role="glass", label_zh="平台内沿夹层玻璃挡边", **FLOAT_OK)
        # 平台压花层
        if True:
            n = 12
            vs, fs = [], []
            a0, a1 = (la + 0.4, lb - 0.4)
            for i in range(n + 1):
                a = a0 + (a1 - a0) * i / n
                vs += [pc(RI + 0.035, a, lz - 0.034), pc(RO - 0.035, a, lz - 0.034)]
            for i in range(n):
                fs.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
            o = mk("ATR_平台压花层_%d" % li, vs, fs, G["flower"], recalc=False, uv=False)
            mid_a = math.radians((la + lb) / 2)
            set_uv(o, lambda c, li=li, mid_a=mid_a: tread_uv(c, (li * 3 + 2) % 12, CX, CY, mid_a - 0.2))
            kit.tag(o, role="stair", **FLOAT_OK)
            lb3 = INL.build(20 + li, a0, a1, RI, RO, flat=False)[0]
            fo = bpy.data.objects.new("ATR_平台压花朵_%d" % li, lb3.mesh("ATR_平台压花朵_%d" % li, G["inlay_mat"]))
            COLL.objects.link(fo)
            fo.location = (CX, CY, lz)
            kit.tag(fo, role="stair", label_zh="玻璃压花踏步", **FLOAT_OK)
            fr = mk("ATR_平台磨砂边_%d" % li, [pc(RI + 0.012, la + 0.12, lz + 0.0004), pc(RO - 0.012, la + 0.12, lz + 0.0004),
                                            pc(RO - 0.012, la + 1.0, lz + 0.0004), pc(RI + 0.012, la + 1.0, lz + 0.0004)],
                    [(0, 1, 2, 3)], G["frost"], recalc=False)
            kit.tag(fr, role="stair", **FLOAT_OK)

    # --- 屋顶平台末端护栏：楼梯到顶后这条径向边原来是敞的，下面就是楼梯井
    lz_end = lands[-1][2]
    ea = a_end - 0.3
    ex, ey, _ = pc(2.005, ea, 0)
    g = kit.box((1.80, 0.0176, 1.27), (ex, ey, lz_end - 0.12 + 0.635), ea, G["glass"], "ATR_楼梯端护栏玻璃_RF")
    kit.tag(g, role="glass", label_zh="屋顶平台末端夹层玻璃护栏", **FLOAT_OK)
    tube("ATR_楼梯端护栏扶手_RF", [pc(1.2, ea, lz_end + 1.2), pc(2.92, a_end, lz_end + 1.2)], 0.027, G["gold"])
    cyls("ATR_楼梯端护栏立柱_RF", [(pc(r, ea - 0.5, 0)[0], pc(r, ea - 0.5, 0)[1], lz_end - 0.05, lz_end + 1.2, 0.022)
                               for r in (1.2, 2.05, 2.86)], G["gold"])

    # --- 螺旋钢梁（内外两条，香槟金）
    ths = list(np.arange(A0, a_end + 0.01, 4.0))
    if ths[-1] < a_end:
        ths.append(a_end)

    def stringer(name, r0, r1, depth):
        profs = []
        for th in ths:
            top = max(zs(th), F1 + 0.10)
            bot = max(zs(th) - depth, F1)
            profs.append([pc(r, th, z) for r, z in ((r0, bot), (r1, bot), (r1, top), (r0, top))])
        o = loft(name, profs, G["gold"], smooth=True)
        kit.bevel(o, 0.004, 1)
        return o
    stringer("ATR_楼梯内钢梁", 1.12, 1.18, 0.24)
    stringer("ATR_楼梯外钢梁", 2.80, 2.88, 0.30)

    # --- 外侧护栏：一层到二层无立柱夹层玻璃（≥17.52 mm），二层以上金色立柱+扶手+夹层玻璃嵌板
    f2_land = [l for l in lands if l[3] == "F2"][0]
    rf_land = [l for l in lands if l[3] == "RF"][0]
    segA = (A0, f2_land[0])               # 105 → 435
    segB = (f2_land[1], rf_land[0])       # 465 → 835
    GUARD = 1.25                          # 外侧护栏从 PL 量 1.2 时踏面上只有 1.15–1.17，整体抬 0.05，踏面上 ≥1.2

    def gpanel(name, ta, tb, zb_off, zt_off):
        n = max(2, int(math.ceil((tb - ta) / 2.5)))
        profs = []
        for i in range(n + 1):
            th = ta + (tb - ta) * i / n
            zb = max(zs(th) - zb_off, F1 + 0.02)
            zt = PL(th) + zt_off
            profs.append([pc(r, th, z) for r, z in ((2.900, zb), (2.9176, zb), (2.9176, zt), (2.900, zt))])
        o = loft(name, profs, G["glass"], smooth=False)
        kit.tag(o, role="glass", label_zh="楼梯外侧夹层玻璃护栏")
        return o
    clamps = []
    th = segA[0]
    i = 0
    while th < segA[1] - 1:
        tb = min(th + 30.0, segA[1])
        gpanel("ATR_楼梯护栏玻璃_A%02d" % i, th + 0.12, tb - 0.12, 0.24, GUARD - 0.035)
        for tc in (th + 6, tb - 6):
            zc_ = max(zs(tc) - 0.12, F1 + 0.08)
            clamps.append((radial_mtx(2.9226, tc, zc_), 0.03, 0.01))
            clamps.append((radial_mtx(2.89, tc, zc_), 0.022, 0.02))
        th = tb
        i += 1
    cl = cyls("ATR_楼梯护栏圆片夹具", clamps, G["steel"], seg=48)
    cl.data.set_sharp_from_angle(angle=math.radians(46.0))
    AM.CYLS[cl.data.name] = clamps
    tube("ATR_楼梯外扶手_一二层", [pc(2.909, t, PL(t) + GUARD) for t in np.arange(segA[0], segA[1] + 0.01, 4.0)],
         0.026, G["gold"])
    # 二层以上
    posts = []
    pth = list(np.arange(segB[0] + 0.5, segB[1], 20.0)) + [segB[1] - 0.5]
    for k in range(len(pth) - 1):
        ta, tb = pth[k], pth[k + 1]
        gpanel("ATR_楼梯护栏嵌板_B%02d" % k, ta + 0.8, tb - 0.8, 0.20, GUARD - 0.10)
    for t in pth:
        x, y, _ = pc(2.95, t, 0)
        posts.append((x, y, zs(t) - 0.22, PL(t) + GUARD, 0.02))
    cyls("ATR_楼梯护栏金色立柱", posts, G["gold"])
    tube("ATR_楼梯外扶手_二层以上", [pc(2.935, t, PL(t) + GUARD) for t in np.arange(segB[0], segB[1] + 0.01, 4.0)],
         0.028, G["gold"])
    # --- 内侧扶手 0.9 m（金色），立柱每三级一根，站在踏步上
    ip = []
    for i, (a, z, fi) in enumerate(treads):
        if i % 3 == 0:
            x, y, _ = pc(1.2, a + 5, 0)
            ip.append((x, y, z, PL(a + 5) + 0.9, 0.016))
    for (la, lb, lz, kind) in lands:
        x, y, _ = pc(1.2, (la + lb) / 2, 0)
        ip.append((x, y, lz, PL((la + lb) / 2) + 0.9, 0.016))
    x, y, _ = pc(1.2, A0 + 0.5, 0)
    ip.append((x, y, F1, PL(A0 + 0.5) + 0.9, 0.025))
    cyls("ATR_楼梯内扶手立柱", ip, G["gold"], seg=10)
    tube("ATR_楼梯内扶手", [pc(1.2, t, PL(t) + 0.9) for t in np.arange(A0 + 0.5, a_end + 0.01, 4.0)], 0.024, G["gold"])
    # 起步端外侧立柱
    x, y, _ = pc(2.95, A0 + 0.5, 0)
    cyls("ATR_楼梯起步立柱", [(x, y, F1, PL(A0 + 0.5) + GUARD, 0.03)], G["gold"])
    return treads, lands, zs, PL


_HV, _PM, _PMESH = {}, {}, {}
_HUE = {"粉": (0.33, 0.9, 1.05), "紫": (0.12, 1.0, 0.95), "白": (0.0, 0.12, 1.3)}   # 色相偏移、饱和度倍数、明度倍数


def _recolor_image(img, col):
    key = (img.name, col)
    if key in _PM:
        return _PM[key]
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    d = mx - mn + 1e-6
    hh = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6.0
    ss = np.where(mx > 1e-6, d / (mx + 1e-6), 0)
    vv = mx
    dh, ks, kv = _HUE[col]
    hh = (hh + dh) % 1.0
    ss = np.clip(ss * ks, 0, 1)
    vv = np.clip(vv * kv, 0, 1)
    i = np.floor(hh * 6).astype(int) % 6
    f = hh * 6 - np.floor(hh * 6)
    p_, q_, t_ = vv * (1 - ss), vv * (1 - ss * f), vv * (1 - ss * (1 - f))
    rr = np.choose(i, [vv, q_, p_, p_, t_, vv])
    gg = np.choose(i, [t_, vv, vv, q_, p_, p_])
    bb = np.choose(i, [p_, p_, t_, vv, vv, q_])
    out = np.stack([rr, gg, bb, px[:, 3]], 1).astype(np.float32)
    ni = bpy.data.images.new("ATR_绣球花瓣_" + col, w, h, alpha=True)
    ni.pixels.foreach_set(out.ravel())
    path = os.path.join(TEXDIR, "绣球花瓣_%s.png" % col)
    ni.filepath_raw = path
    ni.file_format = "PNG"
    ni.save()
    _PM[key] = ni
    return ni


def _petal_mat(m, col):
    key = (m.name, col)
    if key in _PM:
        return _PM[key]
    m2 = m.copy()
    m2.name = m.name + "_" + col
    bs = [n for n in m2.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    lk = bs.inputs["Base Color"].links
    node = lk[0].from_node if lk else None
    while node is not None and node.type != "TEX_IMAGE":
        ins = [l for inp in node.inputs for l in inp.links]
        node = ins[0].from_node if ins else None
    if node is not None and node.image is not None:
        node.image = _recolor_image(node.image, col)
    _PM[key] = m2
    return m2


def hydrangea_variant(me, col):
    """绣球换花色：复制网格，花瓣材质换成改色贴图（网页也认）。"""
    if col in _HV:
        return _HV[col]
    m2 = me.copy()
    m2.name = me.name + "_" + col
    for i, mm in enumerate(m2.materials):
        if mm and "petal" in mm.name:
            m2.materials[i] = _petal_mat(mm, col)
    _HV[col] = m2
    return m2


def petal_mesh(col):
    """只要绣球素材里的花瓣面（做垂吊的花头）。"""
    if col in _PMESH:
        return _PMESH[col]
    base = _HV.get(col)
    if base is None:
        lib = bpy.data.objects.get("LIB_shrub_hydrangea")
        src = lib.data if lib else [o for o in bpy.data.objects if o.get("asset") == "shrub_hydrangea"][0].data
        base = hydrangea_variant(src, col) if col != "蓝" else src
    me = base.copy()
    me.name = "ATR_垂吊花头_" + col
    pi = [i for i, mm in enumerate(me.materials) if mm and "petal" in mm.name]
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in pi], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    _PMESH[col] = me
    return me


def decimate_mesh(me, ratio):
    tmp = bpy.data.objects.new("tmp_dec", me)
    bpy.context.scene.collection.objects.link(tmp)
    md = tmp.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    new.name = me.name + "_低面"
    new.validate()
    bpy.data.objects.remove(tmp, do_unlink=True)
    return new


def lowpoly_assets(ratios):
    """花多了：素材植物网格按比例降面（共用网格只降一次，实例保住）。"""
    done = {}
    for o in kit._objs(ROOT_COLL):
        a = o.get("asset")
        if o.type != "MESH" or a not in ratios:
            continue
        me = o.data
        if me.name not in done:
            done[me.name] = decimate_mesh(me, ratios[a])
        o.data = done[me.name]
    kit.log("素材降面：%d 个网格" % len(done))



# ================================================================ 花柱
def build_column(G):
    """通高玻璃花柱：玻璃筒、金箍照旧；里面是一整条花瀑布（ATR_palace.flower_column），旧花盘缩成藏在花里的细托圈。"""
    grp("花柱")
    z0 = F1
    ztop = FC["z"][1]
    base_prof = [(0, z0), (1.06, z0), (1.06, z0 + 0.06), (1.03, z0 + 0.09), (1.03, z0 + 0.4), (1.05, z0 + 0.43),
                 (1.05, z0 + 0.47), (0, z0 + 0.47)]
    bs_ = kit.lathe(base_prof, 64, (CX, CY, 0), mat=G["white"], name="ATR_花柱底座")
    AM.PROF[bs_.data.name] = (base_prof, 48)
    zb = z0 + 0.47
    tubeg = ring("ATR_花柱玻璃筒", 0.976, 1.0, zb, ztop - 0.2, G["glass_ar"], seg=64)
    kit.tag(tubeg, role="glass", label_zh="通高玻璃花柱", **FLOAT_OK)
    top_prof = [(0, ztop - 0.2), (1.025, ztop - 0.2), (1.025, ztop - 0.15), (0.75, ztop - 0.06), (0.25, ztop),
                (0, ztop)]
    tp_ = kit.lathe(top_prof, 64, (CX, CY, 0), mat=G["gold"], name="ATR_花柱顶盖")
    AM.PROF[tp_.data.name] = (top_prof, 36)
    m = kit.cylinder(0.045, ztop - 0.2 - zb, (CX, CY, zb), mat=G["gold"], name="ATR_花柱芯杆", segments=16)
    kit.tag(m, **FLOAT_OK)
    tiers = [2.15, 4.1, 6.05, 8.0, 9.95, 11.9, 13.75]
    for z in [zb + 0.02] + tiers + [ztop - 0.25]:
        b = ring("ATR_花柱金箍_%.2f" % z, 1.0, 1.01, z - 0.01, z + 0.01, G["gold"], seg=64)
        kit.tag(b, **FLOAT_OK)
    soil0 = kit.cylinder(0.97, 0.02, (CX, CY, zb), mat=G["soil"], name="ATR_花柱底土", segments=48)
    kit.tag(soil0, role="floor")
    for ti, z in enumerate(tiers):
        tr = ring("ATR_花柱花盘_%d" % ti, 0.05, 0.42, z - 0.04, z, G["gold"], seg=24)
        kit.tag(tr, label_zh="花柱花盘", **FLOAT_OK)
        sl = ring("ATR_花柱花盘土_%d" % ti, 0.08, 0.40, z, z + 0.008, G["soil"], seg=24)
        kit.tag(sl, role="floor")
        led = ring("ATR_花柱灯带_%d" % ti, 0.352, 0.368, z - 0.05, z - 0.043, G["led"], seg=24)
        kit.tag(led, role="light", web_role="lamp", **FLOAT_OK)
        a_l = 97 * ti
        kit.light("point", pc(0.92, a_l, z - 0.7), 16, 2700, size=0.06, name="ATR_花柱暖光_%d" % ti,
                  web_role="night_light")
    kit.light("point", pc(0.9, 250, zb + 0.9), 18, 2700, size=0.08, name="ATR_花柱暖光_底", web_role="night_light")
    PAL.flower_column(NS)
    fern = place_fit("rf_fern", pc(0.18, 90, zb + 0.02), 40, height=0.6, span=0.6, label_zh="花柱里的花")
    orch = place_fit("rf_orchid", pc(0.24, 270, zb + 0.02), 10, height=0.45, span=0.35, label_zh="花柱里的花")
    orch.name = "ATR_rf_orchid.002"          # 现版手机档就有这个名字，网页按名字认


# ================================================================ 电梯
def build_elevator(G):
    grp("电梯")
    ztop = EL["shaft_z"][1]
    zb = F1
    zpit = -0.35                          # 改动：坑底
    ins = 0.04
    corners = [(SX0 + ins, SY0 + ins), (SX1 - ins, SY0 + ins), (SX0 + ins, SY1 - ins), (SX1 - ins, SY1 - ins)]
    for i, (x, y) in enumerate(corners):
        kit.beveled_box((0.08, 0.08, ztop - zpit), (x, y, zpit), None, G["gold"], "ATR_电梯井立柱_%d" % i,
                        anchor="bottom", width=0.004)
    beams = [zb, zb + 2.3, F2 - 0.12, F2 + 2.3, RF - 0.12, RF + 2.3, ztop - 0.1]
    xin0, xin1, yin0, yin1 = SX0 + 0.08, SX1 - 0.08, SY0 + 0.08, SY1 - 0.08
    for z in beams:
        h = 0.10
        kit.box((xin1 - xin0, 0.06, h), ((xin0 + xin1) / 2, SY0 + ins, z + h / 2), None, G["gold"], "ATR_电梯井横梁")
        kit.box((xin1 - xin0, 0.06, h), ((xin0 + xin1) / 2, SY1 - ins, z + h / 2), None, G["gold"], "ATR_电梯井横梁")
        kit.box((0.06, yin1 - yin0, h), (SX0 + ins, (yin0 + yin1) / 2, z + h / 2), None, G["gold"], "ATR_电梯井横梁")
        east = (SX1 - ins, (yin0 + yin1) / 2, z + h / 2)
        if z == zb:
            # 一层东面这根高出地面 10 cm，横在门洞里：门洞那段（层门框立柱之间 0.94）断开，仍是一件、名字不变
            bm = bmesh.new()
            for ya, yb in ((yin0, CAB_Y - 0.47), (CAB_Y + 0.47, yin1)):
                for v in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
                    v.co = Vector((v.co.x * 0.06, v.co.y * (yb - ya) + (ya + yb) / 2 - east[1], v.co.z * h))
            kit._from_bm("ATR_电梯井横梁", bm, None, east, None, G["gold"])
        else:
            kit.box((0.06, yin1 - yin0, h), east, None, G["gold"], "ATR_电梯井横梁")
    # 井道玻璃：南、北、西三面整块分段；东面避开三层门洞
    gl = []
    for k in range(len(beams) - 1):
        za, zbb = beams[k] + 0.10, beams[k + 1]
        hh = zbb - za
        if hh <= 0.05:
            continue
        zc = (za + zbb) / 2
        gl.append(kit.box((xin1 - xin0, 0.012, hh), ((xin0 + xin1) / 2, SY0 + ins, zc), None, G["glass"], "ATR_电梯井玻璃"))
        gl.append(kit.box((xin1 - xin0, 0.012, hh), ((xin0 + xin1) / 2, SY1 - ins, zc), None, G["glass"], "ATR_电梯井玻璃"))
        gl.append(kit.box((0.012, yin1 - yin0, hh), (SX0 + ins, (yin0 + yin1) / 2, zc), None, G["glass"], "ATR_电梯井玻璃"))
        door_band = any(abs(za - (s + 0.0)) < 0.15 or abs(za - (s - 0.02)) < 0.15 for _, s in STOPS)
        dy0, dy1 = CAB_Y - 0.5, CAB_Y + 0.5
        xe = SX1 - ins
        if door_band:
            gl.append(kit.box((0.012, dy0 - yin0, hh), (xe, (yin0 + dy0) / 2, zc), None, G["glass"], "ATR_电梯井玻璃"))
            gl.append(kit.box((0.012, yin1 - dy1, hh), (xe, (dy1 + yin1) / 2, zc), None, G["glass"], "ATR_电梯井玻璃"))
        else:
            gl.append(kit.box((0.012, yin1 - yin0, hh), (xe, (yin0 + yin1) / 2, zc), None, G["glass"], "ATR_电梯井玻璃"))
    for o in gl:
        kit.tag(o, role="glass", label_zh="观光电梯井道玻璃")
    # 各层门：金色门框 + 两扇玻璃门（关着，网页开门时一起滑开 0.45 m）+ 不锈钢门槛
    for lv, s in STOPS:
        xe = SX1 - ins
        for y in (CAB_Y - 0.5, CAB_Y + 0.5):
            kit.box((0.08, 0.06, 2.3), (xe, y, s + 1.15), None, G["gold"], "ATR_电梯层门框_%s" % lv)
        kit.box((0.08, 1.06, 0.08), (xe, CAB_Y, s + 2.26), None, G["gold"], "ATR_电梯层门框_%s" % lv)
        for side, yc in (("L", CAB_Y - 0.235), ("R", CAB_Y + 0.235)):
            gg = kit.box((0.012, 0.41, 2.12), (xe + 0.03, yc, s + 0.045 + 1.06), None, G["glass"],
                         "ATR_电梯层门玻璃_%s_%s" % (lv, side))
            # 门扇框：四根金色细框条围一圈，中间是玻璃
            for (sx, sy, sz, ox, oy, oz) in ((0.03, 0.03, 2.2, 0, -0.22, 1.1), (0.03, 0.03, 2.2, 0, 0.22, 1.1),
                                             (0.03, 0.47, 0.04, 0, 0, 0.02), (0.03, 0.47, 0.04, 0, 0, 2.18)):
                q = kit.box((sx, sy, sz), (xe + 0.03 + ox, yc + oy, s + oz), None, G["gold"],
                            "ATR_电梯层门框条_%s_%s" % (lv, side))
                # 挂到同一扇门玻璃下面，跟着玻璃一起滑（玻璃中心高 s + 1.105）
                q.parent = gg
                q.location = (ox, oy, oz - (0.045 + 1.06))
            kit.tag(gg, role="glass", anim="elevator_door", x_landing_door=True, x_level=lv, x_open_dist=0.45,
                    x_open_dir=-1 if side == "L" else 1, label_zh="电梯层门")
        sill = kit.box((0.16, 1.0, 0.03), (SX1 + 0.02, CAB_Y, s - 0.015), None, G["steel"], "ATR_电梯门槛_%s" % lv)
        kit.tag(sill, collide=True)
    # 导轨（轿厢导轨在西侧，配重在北侧缝里）
    zr = zpit + 0.02
    for y in (CAB_Y - 0.32, CAB_Y + 0.32):
        kit.box((0.036, 0.012, ztop - 0.2 - zr), (SX0 + 0.2, y, zr), None, G["gold"], "ATR_电梯导轨", anchor="bottom")
        kit.box((0.008, 0.05, ztop - 0.2 - zr), (SX0 + 0.16, y, zr), None, G["gold"], "ATR_电梯导轨底板", anchor="bottom")
        kit.beveled_box((0.2, 0.2, 0.02), (SX0 + 0.2, y, zpit), None, G["dark"], "ATR_电梯导轨底座", anchor="bottom",
                        width=0.003)
    for x in (CAB_X - 0.42, CAB_X + 0.42):
        kit.box((0.03, 0.01, ztop - 0.2 - zr), (x, SY1 - 0.2, zr), None, G["gold"], "ATR_配重导轨", anchor="bottom")
        kit.beveled_box((0.14, 0.1, 0.02), (x, SY1 - 0.2, zpit), None, G["dark"], "ATR_配重导轨底座", anchor="bottom",
                        width=0.003)
    # 坑底缓冲器：轿厢两只、配重一只（底座 + 缸体 + 顶垫），坑底 −0.35
    bsp = []
    for (x, y, h) in ((CAB_X - 0.3, CAB_Y, 0.26), (CAB_X + 0.3, CAB_Y, 0.26), (CAB_X, SY1 - 0.2, 0.2)):
        bsp += [(x, y, zpit, zpit + 0.02, 0.07), (x, y, zpit + 0.02, zpit + h - 0.03, 0.045),
                (x, y, zpit + h - 0.03, zpit + h, 0.06)]
    bf = cyls("ATR_电梯缓冲器", bsp, G["dark"], seg=12)
    kit.tag(bf, label_zh="电梯缓冲器（底坑，改动）")
    cw = kit.beveled_box((0.78, 0.12, 1.5), (CAB_X, SY1 - 0.2, RF + 0.4), None, G["dark"], "ATR_电梯配重",
                         anchor="bottom", width=0.006)
    kit.tag(cw, label_zh="电梯配重（露出来的）", **FLOAT_OK)
    for k in range(6):
        kit.box((0.8, 0.13, 0.015), (CAB_X, SY1 - 0.2, RF + 0.45 + 0.24 * k), None, G["gold"], "ATR_配重铭条")
    mach = kit.beveled_box((0.42, 1.1, 0.34), (SX0 + 0.32, EY, ztop - 0.45), None, G["dark"], "ATR_电梯曳引机",
                           anchor="bottom", width=0.01)
    kit.tag(mach, label_zh="曳引机", **FLOAT_OK)
    top = kit.box((ESW, ESD, 0.02), (EX, EY, ztop - 0.01), None, G["glass"], "ATR_电梯井顶玻璃")
    kit.tag(top, role="glass")
    # 钢丝绳：配重到顶
    cyls("ATR_配重钢丝绳", [(CAB_X + dx, SY1 - 0.2, RF + 1.9, ztop - 0.1, 0.005) for dx in (-0.06, -0.02, 0.02, 0.06)],
         G["steel"], seg=6)

    # ---------------- 轿厢（ELEV_CAB，原点 = 轿厢地板顶面中心，停一层）
    hw, hd = CAB_D / 2, CAB_W / 2
    cab = kit.beveled_box((CAB_D, CAB_W, 0.045), (CAB_X, CAB_Y, F1 - 0.045), None, G["black"], "ELEV_CAB",
                          anchor="bottom", width=0.004)
    kit.apply_modifiers(cab)
    # 把网格原点移到地板顶面中心（先烘成世界坐标再减去目标原点）
    bpy.context.view_layer.update()
    Mw = cab.matrix_world.copy()
    tgt = Vector((CAB_X, CAB_Y, F1))
    for v in cab.data.vertices:
        v.co = (Mw @ v.co) - tgt
    cab.location = tgt
    cab.rotation_euler = (0, 0, 0)
    cab.scale = (1, 1, 1)
    cab.data.update()
    kit.tag(cab, role="elevator_cab", anim="elevator_cab", label_zh="透明观光电梯", clickable=True,
            x_stops=json.dumps([{"level": l, "z": round(s, 3)} for l, s in STOPS]),
            x_stops_z="%.2f,%.2f,%.2f" % tuple(s for _, s in STOPS), x_center=json.dumps([round(CAB_X, 3), CAB_Y]),
            x_size=json.dumps([CAB_D, CAB_W]), x_door_angle_deg=0.0, x_speed_mps=EL["speed_mps"],
            x_load_kg=EL["load_kg"], x_door_open_dist=0.45, **FLOAT_OK)

    def child(o, name=None):
        o.parent = cab
        if name:
            o.name = name
        kit.tag(o, **FLOAT_OK)
        return o
    H = 2.35
    for sx in (-1, 1):
        for sy in (-1, 1):
            child(kit.box((0.05, 0.05, H), (sx * (hw - 0.025), sy * (hd - 0.025), H / 2), None, G["gold"], "ATR_轿厢立柱"))
    child(kit.beveled_box((CAB_D, CAB_W, 0.08), (0, 0, H), None, G["gold"], "ATR_轿厢顶", anchor="bottom", width=0.004))
    lp = child(kit.box((0.9, 0.6, 0.01), (0, 0, H - 0.004), None, G["lamp"], "ATR_轿厢灯板"))
    kit.tag(lp, web_role="lamp")
    for (sx, sy, lx, ly) in ((0, -1, CAB_D - 0.1, 0.012), (0, 1, CAB_D - 0.1, 0.012), (-1, 0, 0.012, CAB_W - 0.1)):
        g = child(kit.box((lx, ly, H - 0.16), (sx * (hw - 0.025), sy * (hd - 0.025), 0.08 + (H - 0.16) / 2), None,
                          G["glass"], "ATR_轿厢玻璃"))
        kit.tag(g, role="glass")
        # 踢脚和顶框
        child(kit.box((max(lx, 0.05), max(ly, 0.05) if ly > 0.05 else 0.04, 0.08),
                      (sx * (hw - 0.025), sy * (hd - 0.025), 0.04), None, G["gold"], "ATR_轿厢踢脚"))
        child(kit.box((max(lx, 0.05), max(ly, 0.05) if ly > 0.05 else 0.04, 0.05),
                      (sx * (hw - 0.025), sy * (hd - 0.025), H - 0.025), None, G["gold"], "ATR_轿厢上框"))
    # 扶手（三面，离壁 5 cm，高 0.9）
    rp = [(hw - 0.12, -hd + 0.08, 0.9), (-hw + 0.08, -hd + 0.08, 0.9), (-hw + 0.08, hd - 0.08, 0.9),
          (hw - 0.12, hd - 0.08, 0.9)]
    child(tube("ATR_轿厢扶手", rp, 0.018, G["gold"]))
    # 门楣和操纵盘
    child(kit.box((0.06, CAB_W, 0.16), (hw - 0.03, 0, H - 0.08), None, G["gold"], "ATR_轿厢门楣"))
    child(kit.box((0.02, 0.1, 0.4), (hw - 0.06, hd - 0.06, 1.05), None, G["gold"], "ATR_轿厢操纵盘"))
    # 门扇（ELEV_DOOR_L / _R：轿厢子物体，本地 x 沿世界 +Y，往两边滑 0.45）
    for nm, yc in (("ELEV_DOOR_L", -0.225), ("ELEV_DOOR_R", 0.225)):
        dfr = kit.box((0.45, 0.03, 0.04), (0, 0, 0.02), None, G["gold"], nm)
        dfr.parent = cab
        dfr.location = (hw - 0.01, yc, 0.0)
        dfr.rotation_euler = (0, 0, math.radians(90))
        # 门框条和玻璃作为门扇的子物体（随门滑动）
        for (sx, sz, ox, oz) in ((0.03, 2.16, -0.21, 1.1), (0.03, 2.16, 0.21, 1.1), (0.45, 0.04, 0, 2.18)):
            q = kit.box((sx, 0.03, sz), (ox, 0, oz), None, G["gold"], nm + "_框")
            q.parent = dfr
        gq = kit.box((0.39, 0.012, 2.1), (0, 0, 1.1), None, G["glass"], nm + "_玻璃")
        gq.parent = dfr
        kit.tag(gq, role="glass", **FLOAT_OK)
        kit.tag(dfr, anim="elevator_door", label_zh="电梯门", x_open_dist=0.45, **FLOAT_OK)
    kit.light("point", (CAB_X, CAB_Y, F1 + H - 0.2), 12, 3000, size=0.15, name="ATR_轿厢灯光",
              web_role="night_light").parent = cab
    lt = bpy.data.objects["ATR_轿厢灯光"]
    lt.location = (0, 0, H - 0.2)
    return cab


# ================================================================ 圆厅
def finish_walls(level, room, z0, z1, m, G):
    walls = [w for w in B["walls"] if w["level"] == level and room in w.get("rooms", [])
             and w["kind"] in ("interior", "exterior")]
    pieces = []
    for w in walls:
        p0, p1 = Vector((*w["p0"], 0)), Vector((*w["p1"], 0))
        d = (p1 - p0)
        L = d.length
        d /= L
        n = Vector((-d.y, d.x, 0))
        if (Vector((CX, CY, 0)) - p0).dot(n) < 0:
            n = -n
        # 夹到房间内皮范围
        if abs(d.x) < 1e-6:
            lo, hi = HY0, HY1
            a0, a1 = p0.y, p1.y
        else:
            lo, hi = HX0, HX1
            a0, a1 = p0.x, p1.x
        sgn = 1 if a1 > a0 else -1
        c0 = min(max(a0, lo), hi)
        c1 = min(max(a1, lo), hi)
        s0 = abs(c0 - a0)
        Lc = abs(c1 - c0)
        if Lc < 0.05:
            continue
        q0 = p0 + d * s0 + n * (w["thickness"] / 2 + 0.01)
        q1 = q0 + d * Lc
        ops = []
        for op in B["openings"]:
            if op["wall"] != w["id"]:
                continue
            off = op["center_offset"] - s0
            ops.append(dict(offset=off, width=op["width"], height=op["height"], sill=op.get("sill", 0.0),
                            shape=op.get("shape", "rect")))
        o = kit.wall((q0.x, q0.y), (q1.x, q1.y), z0, z1, 0.02, ops, m, "ATR_墙面饰面_%s" % w["id"],
                     arch_segments=AM.ARCH_SEG)
        if any(op["shape"] == "arch" for op in ops):     # v6b：拱洞做圆
            o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
            o.data.set_sharp_from_angle(angle=math.radians(46.0))
            AM.ASIS.add(o.data.name)
        kit.tag(o, role="wall", room=room)
        pieces.append((q0, q1, d, n, ops, w))
    # 踢脚线：按门洞断开
    for (q0, q1, d, n, ops, w) in pieces:
        L = (q1 - q0).length
        cuts = sorted([(op["offset"] - op["width"] / 2, op["offset"] + op["width"] / 2) for op in ops
                       if op.get("sill", 0) < 0.05])
        segs = []
        s = 0.0
        for a, b in cuts:
            if a - s > 0.15:
                segs.append((s, a))
            s = max(s, b)
        if L - s > 0.15:
            segs.append((s, L))
        for a, b in segs:
            pa = q0 + d * a + n * 0.01
            pb = q0 + d * b + n * 0.01
            parts.skirting([(pa.x, pa.y, z0), (pb.x, pb.y, z0)], center=(CX, CY), name="ATR_踢脚线_%s" % w["id"])
    return pieces


def _niche_mobile(desk, xc, yf, s, R, sill, Hc):
    """手机档龛壁：球顶一圈圈往里收点数（前沿 36 段），下面半圆柱竖着一段；法线朝里，贴图投影照电脑档。"""
    vs, fs = [], []
    rings = []
    for k, n in enumerate((36, 24, 18, 12, 9, 6, 0)):
        b = math.radians(15.0 * k)
        ring = []
        for j in range(n + 1):
            t = math.pi * j / n if n else 0.0
            ring.append(len(vs))
            vs.append(Vector((xc + R * math.cos(t) * math.cos(b) if n else xc, yf - s * R * math.sin(b),
                              Hc + R * math.sin(t) * math.cos(b) if n else Hc)))
        rings.append(ring)
    for a, c in zip(rings, rings[1:]):              # 两圈点数不同，按角度交错连三角
        i = j = 0
        na, nc = len(a) - 1, len(c) - 1
        while i < na or j < nc:
            if i < na and (j >= nc or (i + 1) / na <= (j + 1) / nc):
                fs.append((a[i], a[i + 1], c[j]))
                i += 1
            else:
                fs.append((a[i], c[j + 1], c[j]))
                j += 1
    rim = [r[0] for r in rings[:-1]] + [rings[-1][0]] + [r[-1] for r in rings[:-1]][::-1]   # 起拱线那半圈
    low = []
    for i in rim:
        low.append(len(vs))
        vs.append(Vector((vs[i].x, vs[i].y, sill)))
    for k in range(len(rim) - 1):
        fs.append((low[k], low[k + 1], rim[k + 1], rim[k]))
    out = []
    for f in fs:                                     # 全部朝龛里
        p = [vs[i] for i in f]
        c = sum(p, Vector()) / len(p)
        nn = (p[1] - p[0]).cross(p[2] - p[0])
        out.append(f if nn.dot(Vector((xc, yf, min(c.z, Hc))) - c) > 0 else f[::-1])
    me = bpy.data.meshes.new(desk.name + "_手机")
    me.from_pydata([tuple(v) for v in vs], [], out)
    for m in desk.materials:
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new("tmp_niche", me)
    bpy.context.scene.collection.objects.link(o)
    kit.uv_world_box(o)
    bpy.data.objects.remove(o, do_unlink=True)
    return me


def niche(xc, yw, s, G, idx):
    """弧形壁龛：贴墙的大理石龛体（底座、两侧墩、上部拱券块、顶部压檐），里面是半圆柱+四分之一球的深色大理石龛壁。
    s = 朝房间的方向（北墙 -1，南墙 +1）。龛里放大理石花瓶插绣球。"""
    W, D, R = 1.7, 0.62, 0.5
    sill, Hc, Htop = F1 + 0.95, F1 + 2.6, F1 + 3.35
    yf = yw + s * D        # 龛前面
    # 底座
    kit.beveled_box((W, D, sill - F1 - 0.06), (xc, yw + s * D / 2, F1), None, G["white"], "ATR_壁龛底座_%d" % idx,
                    anchor="bottom", width=0.006)
    kit.beveled_box((W + 0.08, D + 0.04, 0.06), (xc, yw + s * (D + 0.04) / 2, sill - 0.06), None, G["white"],
                    "ATR_壁龛台面_%d" % idx, anchor="bottom", width=0.006)
    # 两侧墩
    for sx in (-1, 1):
        wcx = xc + sx * (R + (W / 2 - R) / 2)
        kit.beveled_box(((W / 2 - R), D, Hc - sill), (wcx, yw + s * D / 2, sill), None, G["white"],
                        "ATR_壁龛侧墩_%d" % idx, anchor="bottom", width=0.006)
    # 拱券块：外轮廓矩形，下沿挖半圆
    arc = [(xc - W / 2, Hc), (xc - R, Hc)]
    for j in range(1, AM.ARCH_SEG):
        t = math.pi - math.pi * j / AM.ARCH_SEG
        arc.append((xc + R * math.cos(t), Hc + R * math.sin(t)))
    arc += [(xc + R, Hc), (xc + W / 2, Hc), (xc + W / 2, Htop), (xc - W / 2, Htop)]
    blk = kit.extrude_polygon(arc, 0, D, G["white"], name="ATR_壁龛拱块_%d" % idx)
    AM.ASIS.add(blk.data.name)
    # 拉伸体的 (x, y=高, z=进深) → 世界 (x, 墙面 + s·进深, 高)
    bpy.context.view_layer.update()
    Mw = blk.matrix_world.copy()
    Mi = Mw.inverted()
    for v in blk.data.vertices:
        w = Mw @ v.co
        v.co = Mi @ Vector((w.x, yw + s * w.z, w.y))
    blk.data.update()
    bm = bmesh.new()
    bm.from_mesh(blk.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(blk.data)
    bm.free()
    kit.uv_world_box(blk)
    kit.bevel(blk, 0.004, 1)
    kit.tag(blk, role="wall_mounted")
    kit.beveled_box((W + 0.14, D + 0.08, 0.08), (xc, yw + s * (D + 0.08) / 2, Htop), None, G["white"],
                    "ATR_壁龛压檐_%d" % idx, anchor="bottom", width=0.008)
    # 龛壁：半圆柱 + 四分之一球，法线朝里
    nph, nz = 16, 6
    vs, fs = [], []
    for k in range(nz + 1):                      # 竖直段
        z = sill + (Hc - sill) * k / nz
        for j in range(nph + 1):
            ph = math.pi * j / nph
            vs.append((xc + R * math.cos(ph), yf - s * R * math.sin(ph), z))
    for k in range(1, 7):                        # 球顶
        el = (math.pi / 2) * k / 6
        rr = R * math.cos(el)
        z = Hc + R * math.sin(el)
        for j in range(nph + 1):
            ph = math.pi * j / nph
            vs.append((xc + rr * math.cos(ph), yf - s * rr * math.sin(ph), z))
    rows = nz + 1 + 6
    for k in range(rows - 1):
        for j in range(nph):
            a = k * (nph + 1) + j
            f = (a, a + 1, a + nph + 2, a + nph + 1)
            fs.append(f if s < 0 else f[::-1])
    sh = mk("ATR_壁龛龛壁_%d" % idx, vs, fs, G["black"], recalc=False, smooth=True)
    # 检查法线朝向龛的轴心（朝房间里看得见）
    me = sh.data
    p = me.polygons[len(me.polygons) // 3]
    ctr = Vector((xc, yf, p.center.z))
    if (ctr - p.center).dot(p.normal) < 0:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    kit.tag(sh, role="wall_mounted")
    AM.LEAF[sh.data.name] = lambda me=sh.data: _niche_mobile(me, xc, yf, s, R, sill, Hc)
    # 龛里的大理石花瓶 + 绣球
    urn(xc, yf - s * 0.28, sill, G, "ATR_壁龛花瓶_%d" % idx, 0.62)
    PAL.bouquet(NS, xc, yf - s * 0.28, sill + FILL(0.62), idx + 1, r=0.11, s=0.9, name="ATR_壁龛花束")
    # 龛顶小射灯
    kit.light("spot", (xc, yf - s * 0.25, Hc + 0.35), 25, 2900, size=0.03, name="ATR_壁龛射灯_%d" % idx,
              target=(xc, yf - s * 0.28, sill + 0.5), spot_deg=40, web_role="night_light")


def FILL(h):
    """花瓶土面高（相对瓶底），植物落在土面上。"""
    return 0.55 * h / 0.6 - 0.004


def urn(x, y, z, G, name, h=0.6, m=None):
    k = h / 0.6
    prof = [(0, 0), (0.13, 0), (0.14, 0.02), (0.09, 0.06), (0.08, 0.12), (0.16, 0.22), (0.2, 0.34), (0.19, 0.46),
            (0.14, 0.52), (0.15, 0.56), (0.2, 0.6), (0.17, 0.6), (0.12, 0.55), (0, 0.55)]
    prof = [(r * k, zz * k) for r, zz in prof]
    o = kit.lathe(prof, 48, (x, y, z), mat=m or G["white"], name=name)
    AM.PROF[o.data.name] = (prof, 24)
    return o


def build_hall(G):
    grp("圆厅")
    # ---- 地面：黑白大理石放射拼花（白心、黑环、24 道放射、黑环、铜线、白场、黑边带）
    zb, zt = F1 - 0.03, F1
    kit.tag(kit.extrude_polygon(circle(3.1, 96), zb, zt, G["white"], name="ATR_圆厅地面_中心"), role="floor", room="F1_HALL")
    kit.tag(kit.extrude_polygon(circle(3.25, 96), zb, zt, G["black"], name="ATR_圆厅地面_内黑环",
                                holes=[circle(3.1, 96)[::-1]]), role="floor", room="F1_HALL")
    cut = kit.box((ESW, ESD, 0.2), (EX, EY, F1 - 0.05), None, G["white"], "tmp_cut")     # 整个井道是底坑
    for col, mm in ((0, G["white"]), (1, G["black"])):
        vs, fs = [], []
        for k in range(24):
            if k % 2 != col:
                continue
            a0, a1 = 7.5 + 15 * k, 7.5 + 15 * (k + 1)
            base = len(vs)
            n = 4
            for i in range(n + 1):
                a = a0 + (a1 - a0) * i / n
                for r, z in ((3.25, zb), (5.4, zb), (5.4, zt), (3.25, zt)):
                    vs.append(pc(r, a, z))
            for i in range(n):
                for j in range(4):
                    a = base + i * 4 + j
                    b = base + i * 4 + (j + 1) % 4
                    fs.append((a, b, b + 4, a + 4))
            fs.append(tuple(base + j for j in range(4)))
            fs.append(tuple(base + n * 4 + j for j in range(4)))
        o = mk("ATR_圆厅地面_放射%s" % ("白黑"[col]), vs, fs, mm)
        md = o.modifiers.new("切电梯", "BOOLEAN")
        md.operation = "DIFFERENCE"
        md.object = cut
        md.solver = "EXACT"
        kit.apply_modifiers(o)
        kit.uv_world_box(o)
        kit.tag(o, role="floor", room="F1_HALL")
    bpy.data.objects.remove(cut, do_unlink=True)
    kit.tag(kit.extrude_polygon(circle(5.55, 120), zb, zt, G["black"], name="ATR_圆厅地面_外黑环",
                                holes=[circle(5.4, 120)[::-1]]), role="floor", room="F1_HALL")
    kit.tag(kit.extrude_polygon(circle(5.58, 120), zb, zt, G["brass"], name="ATR_圆厅地面_铜嵌线",
                                holes=[circle(5.55, 120)[::-1]]), role="floor", room="F1_HALL")
    inner = rect(HX0 + 0.38, HY0 + 0.38, HX1 - 0.38, HY1 - 0.38)
    kit.tag(kit.extrude_polygon(inner, zb, zt, G["white"], name="ATR_圆厅地面_白场", holes=[circle(5.58, 120)[::-1]]),
            role="floor", room="F1_HALL")
    kit.tag(kit.extrude_polygon(rect(HX0, HY0 - 0.1, HX1, HY1), zb, zt, G["black"], name="ATR_圆厅地面_黑边带",
                                holes=[inner[::-1]]), role="floor", room="F1_HALL")
    # ---- 12 根白大理石柱（起始角 15°，正南北东西都是柱间）
    cr = AT["rotunda_columns"]
    lathe0 = kit.lathe                      # v6：lib 的圆柱写死 24 段，建柱时顶到 48 段
    kit.lathe = lambda prof, seg=48, *a_, **k_: lathe0(prof, max(seg, 48), *a_, **k_)
    for i in range(cr["count"]):
        a = cr["start_angle_deg"] + 360.0 / cr["count"] * i
        x, y, _ = pc(cr["radius"], a, 0)
        c = parts.column(cr["z"][1] - cr["z"][0], cr["diameter"] / 2, loc=(x, y, cr["z"][0]), name="ATR_圆厅大理石柱",
                         room="F1_HALL", label_zh="白色大理石柱")
        for k, ms in enumerate(c.data.materials):
            if ms and ms.name.startswith("石灰岩"):
                c.data.materials[k] = G["white"]
    kit.lathe = lathe0
    # ---- 墙面饰面（石灰华）+ 踢脚 + 顶角线
    finish_walls("F1", "F1_HALL", F1, CE1, G["stone"], G)
    parts.crown([(HX0 + 0.02, HY0 + 0.02, CE1), (HX1 - 0.02, HY0 + 0.02, CE1), (HX1 - 0.02, HY1 - 0.02, CE1),
                 (HX0 + 0.02, HY1 - 0.02, CE1), (HX0 + 0.02, HY0 + 0.02, CE1)], center=(CX, CY), name="ATR_圆厅顶角线")
    # ---- 吊顶（圆洞外一圈）+ 洞口金边
    ce = kit.extrude_polygon(rect(HX0, HY0, HX1, HY1), CE1, CE1 + 0.02, G["plaster"], name="ATR_圆厅吊顶",
                             holes=[circle(5.186, 120)[::-1]])
    kit.tag(ce, role="ceiling")
    fa = ring("ATR_圆洞口饰面_一层", 5.186, 5.198, CE1, F2 - 0.03, G["plaster"], seg=120)
    kit.tag(fa, role="wall")
    tube("ATR_圆洞口金线_一层", [pc(5.183, a, CE1 + 0.2) for a in np.arange(0, 360.01, 5)], 0.016, G["gold"], seg=6)
    # ---- 四个弧形壁龛（北墙、南墙各两个，避开拱门）
    for i, (xc, yw, s) in enumerate(((-4.9, HY1 - 0.02, -1), (4.9, HY1 - 0.02, -1), (-5.5, HY0 + 0.02, 1),
                                     (5.5, HY0 + 0.02, 1))):
        niche(xc, yw, s, G, i)
    # ---- 吊顶筒灯（一圈 8 盏）
    for i in range(8):
        a = 22.5 + 45 * i
        x, y, _ = pc(6.4, a, 0)
        if HX0 + 0.3 < x < HX1 - 0.3 and HY0 + 0.3 < y < HY1 - 0.3:
            cyls("ATR_圆厅筒灯", [(x, y, CE1 - 0.012, CE1, 0.07)], G["lamp"], seg=16)
            kit.light("spot", (x, y, CE1 - 0.03), 60, 3000, size=0.04, name="ATR_圆厅筒灯光_%d" % i,
                      target=(x, y, F1), spot_deg=70, web_role="night_light")
    # ---- 客厅拱门两侧大花瓶


# ================================================================ 二楼回廊
def guard_glass_ring(name, r, z, skips, G, posts=False):
    """圆洞边护栏：posts=False 无立柱夹层玻璃栏板（底部铜色卡槽 + 顶部铜扶手）；
    posts=True 金色立柱 + 扶手 + 底横杆 + 夹层玻璃嵌板。skips=[(a0,a1)] 留口（电梯、连桥）。"""
    spans = []
    a = -180.0
    edges = sorted(skips)
    cur = edges[-1][1] - 360
    for (s0, s1) in edges:
        spans.append((cur, s0))
        cur = s1
    out = []
    for (a0, a1) in spans:
        if a1 - a0 < 1:
            continue
        n = max(2, int(math.ceil((a1 - a0) / 15.0)))
        step = (a1 - a0) / n
        if not posts:
            sector(name + "_卡槽", r - 0.05, r + 0.05, a0, a1, z, z + 0.11, G["brass"], step=3.0, smooth=True)
            for i in range(n):
                g = sector(name + "_玻璃", r - 0.0088, r + 0.0088, a0 + step * i + 0.08, a0 + step * (i + 1) - 0.08,
                           z + 0.03, z + 1.17, G["glass"], step=2.0)
                kit.tag(g, role="glass", label_zh="无立柱钢化夹层玻璃栏板")
            tube(name + "_扶手", [pc(r, t, z + 1.2 - 0.03) for t in np.arange(a0, a1 + 0.01, 3.0)], 0.032, G["brass"])
        else:
            pp = []
            for i in range(n + 1):
                t = a0 + step * i
                x, y, _ = pc(r + 0.03, t, 0)
                pp.append((x, y, z, z + 1.2, 0.025))
                if i < n:
                    g = sector(name + "_嵌板", r - 0.0088, r + 0.0088, t + 0.6, t + step - 0.6, z + 0.12, z + 1.08,
                               G["glass"], step=2.0)
                    kit.tag(g, role="glass", label_zh="夹层玻璃嵌板")
            cyls(name + "_立柱", pp, G["gold"], seg=12)
            tube(name + "_扶手", [pc(r + 0.03, t, z + 1.2) for t in np.arange(a0, a1 + 0.01, 3.0)], 0.03, G["gold"])
            tube(name + "_底杆", [pc(r + 0.03, t, z + 0.1) for t in np.arange(a0, a1 + 0.01, 3.0)], 0.016, G["gold"])
        out.append((a0, a1))
    return out


def build_gallery(G):
    grp("回廊")
    z = F2
    hole = notched_hole(5.16)
    kit.tag(kit.extrude_polygon(circle(5.45, 120), z - 0.03, z, G["black"], name="ATR_回廊地面_黑边",
                                holes=[hole[::-1]]), role="floor", room="F2_GALLERY")
    kit.tag(kit.extrude_polygon(rect(HX0, HY0 - 0.2, HX1, HY1), z - 0.03, z, G["white"], name="ATR_回廊地面",
                                holes=[circle(5.45, 120)[::-1]]), role="floor", room="F2_GALLERY")
    an = math.degrees(math.asin(0.95 / 5.27))
    br = math.degrees(math.asin(0.80 / 5.27))
    guard_glass_ring("ATR_回廊栏板", 5.27, z, [(-an, an), (90 - br, 90 + br)], G, posts=False)
    finish_walls("F2", "F2_GALLERY", F2, CE2, G["wall_warm"], G)
    parts.crown([(HX0 + 0.02, HY0 + 0.02, CE2), (HX1 - 0.02, HY0 + 0.02, CE2), (HX1 - 0.02, HY1 - 0.02, CE2),
                 (HX0 + 0.02, HY1 - 0.02, CE2), (HX0 + 0.02, HY0 + 0.02, CE2)], center=(CX, CY), name="ATR_回廊顶角线")
    ce = kit.extrude_polygon(rect(HX0, HY0, HX1, HY1), CE2, CE2 + 0.02, G["plaster"], name="ATR_回廊吊顶",
                             holes=[circle(5.186, 120)[::-1]])
    kit.tag(ce, role="ceiling")
    dr = ring("ATR_圆洞口饰面_二层到屋顶", 5.186, 5.198, CE2, RF - 0.03, G["plaster"], seg=120)
    kit.tag(dr, role="wall")
    for zz in (CE2 + 0.15, RF - 0.2):
        tube("ATR_圆洞口金线", [pc(5.183, a, zz) for a in np.arange(0, 360.01, 5)], 0.016, G["gold"], seg=6)
    for i in range(8):
        a = 22.5 + 45 * i
        x, y, _ = pc(6.4, a, 0)
        if HX0 + 0.3 < x < HX1 - 0.3 and HY0 + 0.3 < y < HY1 - 0.3:
            cyls("ATR_回廊筒灯", [(x, y, CE2 - 0.012, CE2, 0.07)], G["lamp"], seg=16)
            kit.light("spot", (x, y, CE2 - 0.03), 45, 3000, size=0.04, name="ATR_回廊筒灯光_%d" % i,
                      target=(x, y, F2), spot_deg=70, web_role="night_light")
    # 家具：北墙两张古典玄关桌 + 花瓶插花，南侧两张丝绒长凳，两角大盆栽
    for sx in (-1, 1):
        cx_, cy_ = sx * 4.3, HY1 - 0.3
        top_z = F2 + 0.86
        t_ = kit.beveled_box((1.4, 0.44, 0.04), (cx_, cy_, top_z - 0.04), None, G["white"], "ATR_回廊玄关桌_台面",
                             anchor="bottom", width=0.008, segments=2)
        kit.tag(t_, room="F2_GALLERY", label_zh="大理石玄关桌", clickable=True)
        kit.beveled_box((1.32, 0.38, 0.09), (cx_, cy_, top_z - 0.13), None, G["gold"], "ATR_回廊玄关桌_牙板",
                        anchor="bottom", width=0.004)
        for lx in (-0.62, 0.62):
            for ly in (-0.15, 0.15):
                kit.cylinder(0.022, 0.73, (cx_ + lx, cy_ + ly, F2), mat=G["gold"], name="ATR_回廊玄关桌_腿",
                             segments=10, r_top=0.016)
        urn(cx_, cy_, top_z, G, "ATR_回廊桌上花瓶", 0.32)
        PAL.bouquet(NS, cx_, cy_, top_z + FILL(0.32), 2 if sx < 0 else 3, r=0.07, s=0.62, name="ATR_桌上花束")
        # 长凳
        bx, by = sx * 3.3, HY0 + 0.55
        kit.beveled_box((1.4, 0.42, 0.12), (bx, by, F2 + 0.33), None, M("天鹅绒_香槟金"), "ATR_回廊长凳_坐垫",
                        anchor="bottom", width=0.03, segments=3)
        kit.beveled_box((1.36, 0.38, 0.04), (bx, by, F2 + 0.29), None, G["gold"], "ATR_回廊长凳_框", anchor="bottom",
                        width=0.006)
        for lx in (-0.62, 0.62):
            for ly in (-0.15, 0.15):
                kit.cylinder(0.018, 0.29, (bx + lx, by + ly, F2), mat=G["gold"], name="ATR_回廊长凳_腿", segments=10,
                             r_top=0.013)
        urn(sx * 6.25, 16.4, F2, G, "ATR_回廊大花盆", 0.55, m=G["white"])
        PAL.bouquet(NS, sx * 6.25, 16.4, F2 + FILL(0.55), 4 if sx < 0 else 5, r=0.1, s=0.95, name="ATR_盆里花束")


# ================================================================ 屋顶玻璃亭
def build_pavilion(G):
    grp("玻璃亭")
    z = RF
    hole = notched_hole(5.16)
    kit.tag(kit.extrude_polygon(circle(5.45, 120), z - 0.03, z, G["black"], name="ATR_玻璃亭地面_黑边",
                                holes=[hole[::-1]]), role="floor", room="RF_PAVILION")
    kit.tag(kit.extrude_polygon(rect(PX0, PY0, PX1, PY1), z - 0.03, z, G["white"], name="ATR_玻璃亭地面",
                                holes=[circle(5.45, 120)[::-1]]), role="floor", room="RF_PAVILION")
    an = math.degrees(math.asin(0.95 / 5.27))
    br = math.degrees(math.asin(0.80 / 5.27))
    rb = ST["landings"][1]["bridge_dir_deg"]
    guard_glass_ring("ATR_玻璃亭洞口栏杆", 5.27, z, [(-an, an), (rb - br, rb + br)], G, posts=True)
    build_dome(G)
    # 家具：西南、西北角各两把单椅 + 边几；东北、东南角大盆蕨
    for (cx, cy, yaw) in ((-5.0, 7.3, 40),):
        for k, dx in enumerate((-0.6, 0.6)):
            place_fit("green_chair_01", (cx + dx, cy, z), yaw + (10 if k else -10) + 180, height=0.85,
                      room="RF_PAVILION", label_zh="单人椅")
        tx_, ty_ = cx, cy + (0.55 if cy < 12 else -0.55)
        kit.lathe([(0, z), (0.2, z), (0.2, z + 0.02), (0.04, z + 0.06), (0.03, z + 0.5), (0.05, z + 0.52), (0, z + 0.52)],
                  24, (tx_, ty_, 0), mat=G["gold"], name="ATR_玻璃亭圆几_座")
        kit.lathe([(0, z + 0.52), (0.28, z + 0.52), (0.28, z + 0.55), (0, z + 0.55)], 32, (tx_, ty_, 0),
                  mat=G["white"], name="ATR_玻璃亭圆几_面")
        fx, fy = cx - 1.15, cy
        kit.lathe([(0, z), (0.16, z), (0.16, z + 0.03), (0.018, z + 0.05), (0.014, z + 1.45), (0, z + 1.45)], 16,
                  (fx, fy, 0), mat=G["gold"], name="ATR_玻璃亭落地灯_杆")
        sh_ = kit.lathe([(0.17, z + 1.28), (0.12, z + 1.55), (0.115, z + 1.55), (0.165, z + 1.28)], 24, (fx, fy, 0),
                        mat=G["lamp"], name="ATR_玻璃亭落地灯_罩")
        kit.tag(sh_, web_role="lamp", float_ok=True)
        kit.light("point", (fx, fy, z + 1.42), 25, 2700, size=0.06, name="ATR_玻璃亭落地灯光", web_role="night_light")
    for (x, y) in ((5.9, 17.3),):
        urn(x, y, z, G, "ATR_玻璃亭大花盆", 0.55)
        PAL.bouquet(NS, x, y, z + FILL(0.55), 6, r=0.1, s=0.95, name="ATR_盆里花束")
    for k, dx in enumerate((-0.6, 0.6)):
        place_fit("green_chair_01", (-5.0 + dx, 16.95, z), -40 + (10 if k else -10) + 180, height=0.85,
                  room="RF_PAVILION", label_zh="单人椅")


def build_dome(G):
    """玻璃墙（SHELL_A）顶 13.95；穹顶在墙顶上起拱：金色座框压在墙顶，玻璃壳从矩形墙顶线收到顶上圆形排风窗，
    剖面是四分之一椭圆（墙顶处竖直、顶上平缓），16 条金色铁艺肋落在墙顶座框上；南面四格玻璃之间放半拉的遮阳帘。"""
    gold = G["gold"]
    zw = 13.95                    # 墙顶
    zb = zw + 0.10                # 座框顶 = 玻璃起点
    z_ocu = 15.5                  # 排风窗座
    zt = AT["dome"]["top_z"]      # 15.8
    ro = 1.9                      # 排风窗半径
    H = z_ocu - zb
    X0, X1, Y0, Y1 = -6.5, 6.5, 6.3, 18.0     # 玻璃墙中线

    def d_rect(th):
        c, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
        ts = []
        if c > 1e-9:
            ts.append((X1 - CX) / c)
        if c < -1e-9:
            ts.append((X0 - CX) / c)
        if s_ > 1e-9:
            ts.append((Y1 - CY) / s_)
        if s_ < -1e-9:
            ts.append((Y0 - CY) / s_)
        return min(ts)

    def P(th, u, off=0.0, dd=None):
        d = d_rect(th) if dd is None else dd
        rho = ro + (d - ro) * u
        z = zb + H * math.sqrt(max(0.0, 1 - u * u))
        uu = min(u, 0.995)
        dr, dz = d - ro, -H * uu / math.sqrt(1 - uu * uu)
        nr, nz = -dz, dr
        L = math.hypot(nr, nz)
        nr, nz = nr / L, nz / L
        rho2, z2 = rho - off * nr, z - off * nz
        a = math.radians(th)
        return (CX + rho2 * math.cos(a), CY + rho2 * math.sin(a), z2)

    corners = [math.degrees(math.atan2(y - CY, x - CX)) % 360 for x, y in ((X1, Y0), (X1, Y1), (X0, Y1), (X0, Y0))]
    ribs = []
    cs = sorted(corners)
    mids = [0.0, 90.0, 180.0, 270.0]
    key = sorted(cs + mids)
    for k in range(len(key)):
        a, b = key[k], key[(k + 1) % len(key)] + (360 if k == len(key) - 1 else 0)
        ribs += [a, (a + b) / 2]
    ribs = sorted(r % 360 for r in ribs)
    ths = sorted(set([round(360.0 * i / 64, 4) for i in range(64)] + [round(c, 4) for c in cs] +
                     [round(r, 4) for r in ribs]))
    us = [0.0, 0.12, 0.25, 0.38, 0.5, 0.6, 0.7, 0.78, 0.85, 0.9, 0.94, 0.97, 0.99, 1.0]
    # 玻璃壳（外皮 + 内皮 24 mm，上下口封边）
    na, nu = len(ths), len(us)
    vs, fs = [], []
    for off in (0.0, 0.024):
        for u in us:
            for th in ths:
                vs.append(P(th, u, off))
    lay = na * nu
    for L_ in (0, 1):
        for i in range(nu - 1):
            for j in range(na):
                a = L_ * lay + i * na + j
                b = L_ * lay + i * na + (j + 1) % na
                fs.append((a, b, b + na, a + na))
    for i in (0, nu - 1):
        for j in range(na):
            a = i * na + j
            b = i * na + (j + 1) % na
            fs.append((a, b, lay + b, lay + a))
    dg = mk("ATR_穹顶玻璃", vs, fs, G["glass"], smooth=True)
    kit.tag(dg, role="glass", label_zh="玻璃穹顶（双层玻璃，中间夹遮阳帘）", room="RF_PAVILION", **FLOAT_OK)
    # 座框：压在四面玻璃墙顶上的金色框（墙顶 13.95 → 14.05），内外各出一点
    for (x0, y0, x1, y1) in ((X0, Y0, X1, Y0 + 0.12), (X0, Y1 - 0.12, X1, Y1),
                             (X0, Y0 + 0.12, X0 + 0.12, Y1 - 0.12), (X1 - 0.12, Y0 + 0.12, X1, Y1 - 0.12)):
        kit.beveled_box((x1 - x0, y1 - y0, zb - zw), ((x0 + x1) / 2, (y0 + y1) / 2, zw), None, gold, "ATR_穹顶座框",
                        anchor="bottom", width=0.004)
    # 16 条金色铁艺肋：截面 6×13 cm，沿穹顶内皮；脚落在座框上，脚下一块金色托板
    for th in ribs:
        profs = []
        t = (-math.sin(math.radians(th)), math.cos(math.radians(th)), 0)
        for u in us:
            pr = []
            for (o_, w_) in ((0.024, -0.03), (0.024, 0.03), (0.15, 0.03), (0.15, -0.03)):
                x, y, z = P(th, u, o_)
                pr.append((x + t[0] * w_, y + t[1] * w_, z))
            profs.append(pr)
        o = loft("ATR_穹顶金肋", profs, gold, smooth=False)
        kit.tag(o, label_zh="金色铁艺肋", **FLOAT_OK)
        x, y, _ = P(th, 0.965, 0.09)
        kit.beveled_box((0.16, 0.12, 0.02), (x, y, zb), th, gold, "ATR_穹顶肋脚托板", anchor="bottom", width=0.003)
        # 铁艺卷草：隔一条肋，肋脚上方一对 C 形涡卷（小扫掠）
        for sgn in ((-1, 1) if ribs.index(th) % 2 == 0 else ()):
            pts = []
            for k in range(9):
                ang = math.pi * 1.6 * k / 8
                rr = 0.16 * (1 - 0.55 * k / 8)
                uu = 0.93 - 0.06 * (k / 8)
                bx, by, bz = P(th, uu, 0.09)
                pts.append((bx + t[0] * sgn * (0.05 + rr * (1 - math.cos(ang)) * 0.5),
                            by + t[1] * sgn * (0.05 + rr * (1 - math.cos(ang)) * 0.5), bz + rr * math.sin(ang) * 0.5))
            tube("ATR_穹顶铁艺卷草", pts, 0.008, gold, seg=6)
    # 两道纬环
    for u0 in (0.45, 0.8):
        profs = []
        for th in ths:
            a = P(th, u0, 0.024)
            b = P(th, u0, 0.12)
            profs.append([(a[0], a[1], a[2] - 0.03), (a[0], a[1], a[2] + 0.03), (b[0], b[1], b[2] + 0.03),
                          (b[0], b[1], b[2] - 0.03)])
        o = loft("ATR_穹顶纬环", profs, gold, closed=True, smooth=True)
        o.data.set_sharp_from_angle(angle=math.radians(46.0))
        kit.tag(o, **FLOAT_OK)
    # 遮阳帘：夹在两层玻璃之间（南面四格半拉开）
    bl = mat.paint("#EFE8DA", 0.9, name="遮阳帘_ATR")
    bl.surface_render_method = "DITHERED"
    bl.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = 0.72
    bl.use_backface_culling = False
    south = [r for r in ribs if 225 <= r <= 315]
    for k in range(len(south) - 1):
        a0_, a1_ = south[k] + 0.6, south[k + 1] - 0.6
        tt = [a0_ + (a1_ - a0_) * i / 6 for i in range(7)]
        uu = [0.55 + 0.4 * i / 6 for i in range(7)]
        vs2 = [P(th, u, 0.012) for u in uu for th in tt]
        fs2 = [(i * 7 + j, i * 7 + j + 1, (i + 1) * 7 + j + 1, (i + 1) * 7 + j) for i in range(6) for j in range(6)]
        o = mk("ATR_穹顶遮阳帘", vs2, fs2, bl, recalc=False, smooth=True)
        kit.tag(o, label_zh="遮阳帘（在两层玻璃中间）", **FLOAT_OK)
    # 排风窗：一圈 16 扇半开玻璃百叶 + 金框，顶上玻璃盖到 15.8，再一个金色小尖顶
    o = ring("ATR_排风窗座圈", ro - 0.08, ro + 0.04, z_ocu - 0.08, z_ocu + 0.02, gold, seg=64)
    kit.tag(o, **FLOAT_OK)
    o = ring("ATR_排风窗顶圈", ro - 0.06, ro + 0.08, zt - 0.06, zt - 0.02, gold, seg=64)
    kit.tag(o, **FLOAT_OK)
    mull = []
    for j in range(16):
        x, y, _ = pc(ro - 0.02, 360.0 / 16 * j, 0)
        mull.append((x, y, z_ocu + 0.02, zt - 0.06, 0.018))
    o = cyls("ATR_排风窗竖框", mull, gold, seg=8)
    kit.tag(o, **FLOAT_OK)
    for j in range(16):
        a = 360.0 / 16 * (j + 0.5)
        x, y, _ = pc(ro - 0.02, a, 0)
        w = 2 * math.pi * ro / 16 - 0.06
        fl = kit.box((0.008, w, zt - z_ocu - 0.12), (x, y, (z_ocu + zt) / 2 - 0.02), (0, -25, a), G["glass"],
                     "ATR_排风窗百叶")
        kit.tag(fl, role="glass", label_zh="电动排风窗（夏夜打开拔风）", **FLOAT_OK)
    cap = kit.cylinder(ro + 0.06, 0.02, (CX, CY, zt - 0.02), mat=G["glass"], name="ATR_排风窗玻璃盖", segments=48)
    kit.tag(cap, role="glass", **FLOAT_OK)
    kit.lathe([(0, zt), (0.12, zt), (0.08, zt + 0.06), (0.1, zt + 0.12), (0.03, zt + 0.2), (0, zt + 0.32)], 24,
              (CX, CY, 0), mat=gold, name="ATR_穹顶金尖")
    # 灯：座框内侧 8 盏向上打肋的洗墙灯
    for th in ribs[::2]:
        x, y, z = P(th, 0.97, 0.3)
        kit.light("spot", (x, y, zb + 0.02), 35, 3000, size=0.03, name="ATR_穹顶洗墙灯",
                  target=P(th, 0.4, 0.2), spot_deg=35, web_role="night_light")
    return ribs



# ================================================================ 碰撞体（网页漫游用，不出图）
def build_colliders(G, zs, lands):
    grp("碰撞")
    cm = mat.paint("#FF00FF", 0.9, name="碰撞体_ATR")
    out = []
    out.append(kit.box((HX1 - HX0, HY1 - HY0, 0.05), (CX, (HY0 + HY1) / 2, F1 - 0.025), None, cm, "ATR_碰撞_一层地面"))
    hole = notched_hole(5.16, 48)
    out.append(kit.extrude_polygon(rect(HX0, HY0, HX1, HY1), F2 - 0.05, F2, cm, name="ATR_碰撞_二层回廊",
                                   holes=[hole[::-1]]))
    out.append(kit.extrude_polygon(rect(PX0, PY0, PX1, PY1), RF - 0.05, RF, cm, name="ATR_碰撞_屋顶玻璃亭",
                                   holes=[hole[::-1]]))
    ths = list(np.arange(A0, A0 + 760.01, 10.0))
    profs = [[pc(r, th, z) for r, z in ((RI, zs(th) + T - 0.05), (RO, zs(th) + T - 0.05), (RO, zs(th) + T + 0.04),
                                         (RI, zs(th) + T + 0.04))] for th in ths]
    out.append(loft("ATR_碰撞_楼梯坡道", profs, cm, uv=False))
    for (r0, h, a0, a1) in ((2.90, 1.2, A0, 435), (2.90, 1.2, 465, 835), (1.10, 0.9, A0, A0 + 760)):
        tt = list(np.arange(a0, a1 + 0.01, 10.0))
        pr = [[pc(r, th, z) for r, z in ((r0, zs(th)), (r0 + 0.03, zs(th)), (r0 + 0.03, zs(th) + T + h),
                                         (r0, zs(th) + T + h))] for th in tt]
        out.append(loft("ATR_碰撞_楼梯栏杆", pr, cm, uv=False))
    for (z, skips) in ((F2, [(-11, 11), (81, 99)]), (RF, [(-11, 11), (121, 139)])):
        sk = sorted(skips)
        cur = sk[-1][1] - 360
        for s0, s1 in sk:
            out.append(sector("ATR_碰撞_洞口栏杆", 5.25, 5.3, cur, s0, z, z + 1.2, cm, step=6))
            cur = s1
    out.append(kit.cylinder(1.0, 14.35, (CX, CY, F1), mat=cm, name="ATR_碰撞_花柱", segments=16))
    u_end = math.sqrt(5.16 ** 2 - 0.75 ** 2) + 0.005
    for (la, lb, lz, kind) in lands:
        if kind == "mid":
            continue
        bdir = ST["landings"][0 if kind == "F2" else 1]["bridge_dir_deg"]
        ca, sa = math.cos(math.radians(bdir)), math.sin(math.radians(bdir))
        um, L = (2.80 + u_end) / 2, u_end - 2.80
        out.append(kit.box((L, 1.50, 0.05), (CX + um * ca, CY + um * sa, lz - 0.025), bdir, cm, "ATR_碰撞_连桥面"))
        for v in (-0.76, 0.76):
            out.append(kit.box((L, 0.03, 1.2), (CX + um * ca - v * sa, CY + um * sa + v * ca, lz + 0.6), bdir, cm,
                               "ATR_碰撞_连桥栏杆"))
    a_end, lz_end = lands[-1][1], lands[-1][2]
    ex, ey, _ = pc(2.0, a_end - 0.3, 0)
    out.append(kit.box((1.82, 0.03, 1.2), (ex, ey, lz_end + 0.6), a_end - 0.3, cm, "ATR_碰撞_楼梯端栏"))
    for (sx, sy, lx, ly) in ((0, -1, ESW, 0.05), (0, 1, ESW, 0.05), (-1, 0, 0.05, ESD)):
        out.append(kit.box((lx, ly, EL["shaft_z"][1] - F1), (EX + sx * ESW / 2, EY + sy * ESD / 2, F1), None, cm,
                           "ATR_碰撞_电梯井", anchor="bottom"))
    cr = AT["rotunda_columns"]
    for i in range(cr["count"]):
        x, y, _ = pc(cr["radius"], cr["start_angle_deg"] + 30 * i, 0)
        out.append(kit.cylinder(0.3, CE1 - F1, (x, y, F1), mat=cm, name="ATR_碰撞_柱", segments=8))
    for o in out:
        kit.tag(o, role="collider", **FLOAT_OK)
        o.hide_render = True
        o.display_type = "WIRE"


# ================================================================ 检查图用的上下文（不导出、不进说明 .blend）
def build_context():
    """检查图在完整房间里出：载入 SHELL_A 已交的 glb（墙、楼板、玻璃亭玻璃墙）；没有就用 kit.room_preview。"""
    shp = os.path.join(ROOT, "blender", "out", "SHELL_A.glb")
    c = bpy.data.collections.new("上下文_检查图用")
    bpy.context.scene.collection.children.link(c)
    kit.use(c)
    if os.path.exists(shp):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=shp)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            for cc in list(o.users_collection):
                cc.objects.unlink(o)
            c.objects.link(o)
        kit.log("上下文：载入 SHELL_A.glb，%d 个物体" % len(new))
        kit.box((120, 120, 0.1), (0, 12, -0.06), None, M("草坪"), "ctx_地面", coll=c)
        return c, new, "SHELL_A.glb"
    kit.room_preview(["F1_HALL", "F2_GALLERY", "RF_PAVILION", "F1_FOYER"])
    return c, [], "room_preview"


def shell_check(objs):
    """用射线核和 SHELL_A 的约定：楼板顶、圆洞、电梯井角、玻璃亭墙顶。"""
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    ids = set(o.name for o in objs)

    def hit(x, y, z0, dist=3.0):
        org = Vector((x, y, z0))
        for _ in range(40):
            h, loc, n, i, ob, m = sc.ray_cast(dg, org, Vector((0, 0, -1)), distance=dist)
            if not h:
                return None
            if ob is not None and ob.original.name in ids:
                return round(loc.z, 3)
            dist -= (org.z - loc.z) + 1e-4
            org = loc - Vector((0, 0, 1e-4))
            if dist <= 0:
                return None
        return None
    pts = [
        ("一层结构板顶（圆厅里 x6,y8），应 0.12", (6.0, 8.0, 0.6), 1.0),
        ("二层结构板顶（圆洞外 r5.6 北），应 4.92", (0.0, CY + 5.6, 5.3), 1.0),
        ("二层圆洞内 r5.1 北，应无板", (0.0, CY + 5.1, 5.3), 1.0),
        ("二层电梯井东北角 (5.07,12.87)，应无板", (5.07, 12.87, 5.3), 1.0),
        ("屋顶板（圆洞外 r5.6 北，10.9 往下 2 m 内）", (0.0, CY + 5.6, 10.9), 2.0),
        ("屋顶圆洞内 r5.1 北，应无板", (0.0, CY + 5.1, 10.9), 2.0),
        ("屋顶电梯井东北角，应无板", (5.07, 12.87, 10.9), 2.0),
        ("玻璃亭东墙顶 (6.5,12)，应 13.95", (6.5, 12.0, 15.0), 2.0),
        ("玻璃亭南墙顶 (0,6.3)，应 13.95", (0.0, 6.3, 15.0), 2.0),
    ]
    out = []
    for nm, (x, y, z), d in pts:
        out.append(dict(item=nm, hit_z=hit(x, y, z, d)))
        kit.log("约定核对：%s → %s" % (nm, out[-1]["hit_z"]))
    return out


# ================================================================ 主程序
def render_views(args, views):
    sc = bpy.context.scene
    out = []
    qa = os.path.join(ROOT, "qa", "modules", CODE)
    for (nm, loc, tgt, lens, world, expo) in views:
        sc.view_settings.exposure = expo
        p = kit.qa_render(os.path.join(qa, nm + ".png"), loc, tgt, lens, world=world,
                          samples=16 if args.quick else 48)
        out.append(p)
        if args.quick:
            break
    sc.view_settings.exposure = 0.0
    return out


LIMIT = 65900                             # 手机档三角上限 66000


def mobile_version(coll):
    """手机版：弯件、立柱、走道边按段数重做（ATR_mobile.protect，不走自动减面）；其余大网格减面；植物隔株去掉；超预算从花卡省。"""
    seen = {}
    dg = bpy.context.evaluated_depsgraph_get()
    removed = 0
    plants = [o for o in kit._objs(coll) if o.get("asset") in ("shrub_hydrangea", "rf_ivy", "rf_fern", "rf_orchid")]
    for i, o in enumerate(sorted(plants, key=lambda q: q.name)):
        if i % 3 != 0 and o.name != "ATR_rf_orchid.002":
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    late = []                           # v6：要做圆的件整批绕开下面的删减、减面和超预算，末尾做圆后放回
    for o in list(kit._objs(coll)):
        if AM.is_round(o):
            late.append((o, list(o.users_collection)))
            for c_ in late[-1][1]:
                c_.objects.unlink(o)
    desk = {o.name: o.data for o in kit._objs(coll) if o.type == "MESH"}
    desk.update({o.name: o.data for o, _ in late})
    for o in kit._objs(coll):
        if o.name.startswith(("ATR_踏步夹具", "ATR_穹顶铁艺卷草", "ATR_楼梯护栏圆片夹具", "ATR_穹顶肋脚托板",
                              "ATR_排风窗百叶", "ATR_电梯角花", "ATR_电梯花格_1", "ATR_电梯花格_3", "ATR_圆厅地花内圈_铜边",
                              "ATR_圆厅壁柱_金叶", "ATR_圆厅拱券金线", "ATR_壁灯")):
            bpy.data.objects.remove(o, do_unlink=True)
            removed += 1
    held = AM.protect(kit, kit._objs(coll), (CX, CY), kit.log)
    for o in kit._objs(coll):
        if o.type != "MESH" or o.get("role") == "collider" or o.name in held:
            continue
        me = o.data
        t = sum(len(p.vertices) - 2 for p in me.polygons)
        if t < 250:
            continue
        if me.name in seen:
            o.data = seen[me.name]
            continue
        ratio = (0.15 if t > 3000 else 0.3) * 0.85     # 乘 0.85 压回手机预算；网页版不减面，共用件仍 ≥0.1275
        tmp = bpy.data.objects.new("tmp_dec", me)
        bpy.context.scene.collection.objects.link(tmp)
        md = tmp.modifiers.new("dec", "DECIMATE")
        md.ratio = ratio
        md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        new.name = me.name + "_手机"
        new.validate()
        bpy.data.objects.remove(tmp, do_unlink=True)
        seen[me.name] = new
        seen[new.name] = new        # 共用网格只减一次（新网格名也记进 seen，后面的使用者不再减）
        for q in [q for q in bpy.data.objects if q.data is me]:
            q.data = new
    cards = lambda: sorted((o for o in kit._objs(coll) if o.type == "MESH" and o.data.name.startswith("ATR_花卡手机")),
                           key=lambda q: q.name)
    flat = {}
    for o in cards():                    # v5b：花团薄片压平（花卡允许省面）
        me = o.data
        if me.name not in flat:
            flat[me.name] = AM.flat_card(me) or me
            flat[flat[me.name].name] = flat[me.name]
        o.data = flat[me.name]
    # v6：圆件绕开后，超预算的两轮减面比例照线上版（v5b）定死，别的件一面不变
    for f in (0.35, 1.0 - 636 * 1.2 / 2691):
        cnt = {}
        for o in kit._objs(coll):
            if o.type == "MESH":
                cnt[o.data.name] = cnt.get(o.data.name, 0) + 1
        cand = [o for o in kit._objs(coll) if o.type == "MESH" and o.get("role") != "collider" and o.name not in held
                and cnt.get(o.data.name, 0) < 2 and sum(len(p.vertices) - 2 for p in o.data.polygons) >= 60]
        for o in cand:
            o.data = decimate_mesh(o.data, f)
        kit.log("手机版：非共用件再减到 %.2f（%d 个）" % (f, len(cand)))
    tot = kit.stats(coll)["tris_total"]
    if tot > LIMIT:                      # 还超：花卡均匀抽掉几张
        cs = cards()
        each = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in cs) / max(len(cs), 1)
        need = int((tot - LIMIT) / max(each, 1)) + 1
        step = len(cs) / max(need, 1)
        gone = {int(k * step) for k in range(need) if int(k * step) < len(cs)}
        for i in sorted(gone, reverse=True):
            bpy.data.objects.remove(cs[i], do_unlink=True)
        kit.log("手机版超预算 %d > %d：花卡 %d 张里抽掉 %d 张" % (tot, LIMIT, len(cs), len(gone)))
    kit.log("手机版：去掉植物 %d 株，减面网格 %d 个" % (removed, len(seen)))
    for o, cs_ in late:
        for c_ in cs_:
            c_.objects.link(o)
    AM.round_off(kit, kit._objs(coll), desk, (CX, CY), kit.log)


def mark_supported():
    """螺旋梯、电梯井、屋面钢构、线脚这些是挂在别的构件上（钢梁、立柱、墙），射线查悬空查不准：标 float_ok，说明页写明。
    家具、花瓶、植物、柱子、壁龛不标，照常查。"""
    pre = ("ATR_楼梯", "ATR_踏步", "ATR_平台", "ATR_连桥", "ATR_电梯", "ATR_配重", "ATR_轿厢", "ELEV_", "ATR_穹顶",
           "ATR_排风", "ATR_圆洞口", "ATR_回廊栏板", "ATR_玻璃亭洞口栏杆",
           "ATR_花柱", "ATR_圆厅顶角线", "ATR_回廊顶角线", "ATR_圆厅筒灯", "ATR_回廊筒灯")
    n = 0
    for o in kit._objs(ROOT_COLL):
        if o.get("float_ok"):
            continue
        if o.name.startswith(pre) or o.get("role") == "trim":
            o["float_ok"] = True
            o["x_float_ok_why"] = "挂在钢梁/立柱/墙/吊顶上"
            n += 1
    kit.log("标为挂件（不查悬空）%d 个" % n)


def measure_riser_gaps(treads):
    """改动：逐级打射线量上下踏步之间的竖向空档。每级在前沿两侧取点：
    前沿外 0.2° 往下打到下面那级（或地面、平台）的顶面 z_lo；前沿内 0.15°（挡条里）从 z_lo 往上打到挡条底 z_hi，空档 = z_hi − z_lo；
    再在前沿内 0.9°（挡条外）往上打到踏步玻璃底，作「不算挡条」的对照。碰撞体先藏起来。"""
    hid = []
    for o in kit._objs(ROOT_COLL):
        if o.get("role") == "collider" and not o.hide_viewport:
            o.hide_viewport = True
            hid.append(o)
    bpy.context.view_layer.update()
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()

    def cast(x, y, z, up):
        h, loc, n, i, ob, m = sc.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, 1 if up else -1)), distance=0.5)
        return (round(loc.z, 4), ob.name) if h else (None, None)
    rows = []
    for k, (a, z, fi) in enumerate(treads):
        for r in (1.15, 1.5, 2.0, 2.5, 2.85):
            x0, y0, _ = pc(r, a - 0.2, 0)
            zlo, olo = cast(x0, y0, z + 0.03, False)
            if zlo is None:
                rows.append(dict(k=k + 1, r=r, err="下面没打到"))
                continue
            x1, y1, _ = pc(r, a + 0.15, 0)
            zhi, ohi = cast(x1, y1, zlo + 0.001, True)
            x2, y2, _ = pc(r, a + 0.9, 0)
            zhi2, ohi2 = cast(x2, y2, zlo + 0.001, True)
            rows.append(dict(k=k + 1, r=r, ang=round(a % 360, 1), z_lo=zlo, lo=olo, z_hi=zhi, hi=ohi,
                             gap=None if zhi is None else round(zhi - zlo, 4),
                             gap_no_bar=None if zhi2 is None else round(zhi2 - zlo, 4)))
    for o in hid:
        o.hide_viewport = False
    bpy.context.view_layer.update()
    g = [r_["gap"] for r_ in rows if r_.get("gap") is not None]
    g0 = [r_["gap_no_bar"] for r_ in rows if r_.get("gap_no_bar") is not None]
    bad = [r_ for r_ in rows if r_.get("gap") is None or r_["gap"] > 0.09]
    path = os.path.join(OUTDIR[0], "ATR-踏步空档-v4.csv")
    with open(path + ".new", "w", encoding="utf-8") as f:
        f.write("级,半径,前沿角,下面顶z,下面物体,上面底z,上面物体,空档,不算挡条的空档\n")
        for r_ in rows:
            f.write("%s,%s,%s,%s,%s,%s,%s,%s,%s\n" % (r_["k"], r_["r"], r_.get("ang"), r_.get("z_lo"), r_.get("lo"),
                                                     r_.get("z_hi"), r_.get("hi"), r_.get("gap"), r_.get("gap_no_bar")))
    os.replace(path + ".new", path)
    res = dict(n_rays=len(rows), n_ok=len(g), gap_min=min(g) if g else None, gap_max=max(g) if g else None,
               gap_no_bar_max=max(g0) if g0 else None, over_009=len(bad), csv=path)
    kit.log("踏步空档：%s" % json.dumps(res, ensure_ascii=False))
    return res


def measure_egg(treads, lands):
    """游戏里的蛋形小人高 1.10、宽 0.72：量楼梯净宽、头顶高、外侧和端头护栏有没有掉得出去的缝。碰撞体先藏起来，量的是看得见的实物。"""
    hid = []
    for o in kit._objs(ROOT_COLL):
        if o.get("role") == "collider" and not o.hide_viewport:
            o.hide_viewport = True
            hid.append(o)
    bpy.context.view_layer.update()
    # 只把楼梯走道附近（离花柱中心 0.95–3.6 m）的实物收进一棵查询树；花柱里的花和踏步夹层里的花不算障碍
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    V, F, names, cache = [], [], [], {}
    for o in kit._objs(ROOT_COLL):
        if o.type != "MESH" or o.get("role") == "collider" or "压花" in o.name:
            continue
        key = o.data.name if not o.modifiers else o.name
        if key not in cache:
            me = o.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            cache[key] = ([v.co.copy() for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles])
            o.evaluated_get(dg).to_mesh_clear()
        vs, ts = cache[key]
        if not ts:
            continue
        M_ = o.matrix_world
        ws = [M_ @ v for v in vs]
        rr = [math.hypot(w.x - CX, w.y - CY) for w in ws]
        base = None
        for t in ts:
            if max(rr[i] for i in t) < 0.95 or min(rr[i] for i in t) > 3.6:
                continue
            if base is None:
                base = len(V)
                V.extend(ws)
            F.append((base + t[0], base + t[1], base + t[2]))
            names.append(o.name)
    bvh = BVHTree.FromPolygons(V, F, all_triangles=True)
    kit.log("蛋形小人查询树：%d 个三角" % len(F))

    def cast(p, d, dist):
        loc, n, i, dd = bvh.ray_cast(Vector(p), Vector(d).normalized(), dist)
        return (dd, names[i]) if loc is not None else (None, None)
    surf = sorted([(a, a + 10.0, z) for a, z, _ in treads] + [(la, lb, lz) for la, lb, lz, _ in lands])
    a_end = surf[-1][1]
    open_side = [(la, lb) for la, lb, _, kind in lands if kind != "mid"]      # 这两段外侧接连桥
    head, who_head = 99.0, None
    wmin, who_w = 99.0, None
    miss = {}                                                            # 外侧打空的 (角度序号, 高度序号)
    heights = [0.03 + 0.05 * i for i in range(22)]                       # 到 1.08
    n_ang = 0
    for s0, s1, z in surf:
        for t in (0.2, 0.5, 0.8):
            th = s0 + (s1 - s0) * t
            for r in (1.27, 1.45, 1.75, 2.0, 2.3, 2.6, 2.84):
                d, nm = cast(pc(r, th, z + 0.02), (0, 0, 1), 8.0)
                if d is not None and d + 0.02 < head:
                    head, who_head = d + 0.02, "%s（角 %.0f 半径 %.2f）" % (nm, th % 360, r)
        th = s0 + 0.25
        while th < s1:
            c, sn = math.cos(math.radians(th)), math.sin(math.radians(th))
            side = any(la <= th <= lb for la, lb in open_side)
            ri, ro = 0.0, 9.0
            for k, h in enumerate(heights):
                p = pc(2.0, th, z + h)
                di, _ = cast(p, (-c, -sn, 0), 1.3)
                if di is not None:
                    ri = max(ri, 2.0 - di)
                if side:
                    continue
                do, _ = cast(p, (c, sn, 0), 1.3)
                if do is None:
                    miss.setdefault(k, []).append(th)
                else:
                    ro = min(ro, 2.0 + do)
            if not side and ro - ri < wmin:
                wmin, who_w = ro - ri, "角 %.0f" % (th % 360)
            n_ang += 1
            th += 0.5
    # 外侧的缝：小人要钻出去得有约 0.72 × 0.72 的洞。量两样：竖向最高的连续空当；竖向空当超过 0.6 m 的地方，连起来有多长
    per = {}
    for k, ths in miss.items():
        for x in ths:
            per.setdefault(round(x, 2), set()).add(k)
    vmax, big = 0.0, []
    for th in sorted(per):
        run = best = 0
        for k in range(len(heights)):
            run = run + 1 if k in per[th] else 0
            best = max(best, run)
        vmax = max(vmax, best * 0.05)
        if best * 0.05 >= 0.6:
            big.append(th)
    worst, run = 0.0, []
    for x in big + [1e9]:
        if run and x - run[1] > 0.75:
            worst = max(worst, math.radians(run[1] - run[0] + 0.5) * 2.9)
            run = []
        run = [run[0], x] if run else [x, x]
    # 端头：从屋顶平台往前（角度增大方向）打
    z_end = surf[-1][2]
    n_end = n_open = 0
    for r in (1.3, 1.5, 1.8, 2.1, 2.4, 2.7):
        for h in heights:
            th = a_end - 5.0
            c, sn = math.cos(math.radians(th)), math.sin(math.radians(th))
            d, _ = cast(pc(r, th, z_end + h), (-sn, c, 0), r * math.radians(5.0) + 0.25)
            n_end += 1
            n_open += d is None
    for o in hid:
        o.hide_viewport = False
    bpy.context.view_layer.update()
    res = dict(clear_width_min=round(wmin, 3), clear_width_at=who_w, headroom_min=round(head, 3), headroom_at=who_head,
               outer_hole_max_height=round(vmax, 3), outer_hole_tall_arc=round(worst, 3), end_edge_rays=n_end, end_edge_open=n_open, angles=n_ang)
    kit.log("蛋形小人（高 1.10 宽 0.72）：%s" % json.dumps(res, ensure_ascii=False))
    return res


def rename_instance_nodes(path):
    """glb 里导出器起的实例组节点 ATR.N → ATR_实例组_N（只改 JSON 里的节点名，二进制块原样）。"""
    import re
    import struct
    b = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", b[:12])
    jl, jt = struct.unpack("<II", b[12:20])
    j = json.loads(b[20:20 + jl])
    rest = b[20 + jl:]
    n = 0
    for nd in j.get("nodes", []):
        mm = re.match(r"^ATR\.(\d+)$", nd.get("name", ""))
        if mm:
            nd["name"] = "ATR_实例组_%s" % mm.group(1)
            n += 1
    js = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    out = struct.pack("<III", magic, ver, 20 + len(js) + len(rest)) + struct.pack("<II", len(js), jt) + js + rest
    with open(path + ".new", "wb") as f:
        f.write(out)
    os.replace(path + ".new", path)
    kit.log("实例节点改名 %d 个：%s" % (n, path))
    return n


def main():
    global ROOT_COLL
    args = kit.parse_args([("code", CODE), ("views", "all"), ("ronly", "0")])
    OUTDIR[0] = args.out
    os.makedirs(args.out, exist_ok=True)
    kit.reset_scene()
    ROOT_COLL = kit.use(kit.collection(CODE))
    G = build_materials()
    PAL.build_library()
    treads, lands, zs, PL = build_stair(G)
    build_column(G)
    cab = build_elevator(G)
    build_hall(G)
    build_gallery(G)
    build_pavilion(G)
    vines = PAL.stair_vines(NS, treads, lands, zs)
    PAL.capitals(NS, G)
    PAL.sconces(NS, G)
    PAL.quiet_lamps()
    PAL.arches(NS, G)
    PAL.walls_dress(NS, G)
    PAL.ceilings(NS, G, TEXDIR)
    PAL.floor_inlay(NS, G)
    PAL.elevator_filigree(NS, G)
    PAL.cab_decor(NS, G, cab, TEXDIR)
    build_colliders(G, zs, lands)
    lowpoly_assets({"shrub_hydrangea": 0.5, "rf_ivy": 0.6, "rf_fern": 0.5, "rf_orchid": 0.2, "rf_anthurium": 0.1})
    mark_supported()
    # 素材自带的「混合透明」叶片花瓣：EEVEE 隔着玻璃折射画不出来、网页排序也乱 → 本场景里改成抖动透明（素材文件不动）
    nfix = set()
    for o in kit._objs(ROOT_COLL):
        if o.get("asset") and o.type == "MESH":
            for m_ in o.data.materials:
                if m_ and m_.surface_render_method == "BLENDED":
                    m_.surface_render_method = "DITHERED"
                    nfix.add(m_.name)
    kit.log("素材材质改抖动透明：%s" % sorted(nfix))
    kit.use(ROOT_COLL)
    kit.tag_all(ROOT_COLL, level="F1")
    for o in kit._objs(ROOT_COLL):
        z = o.matrix_world.translation.z
        o["level"] = "RF" if z >= RF - 0.5 else ("F2" if z >= F2 - 0.3 else "F1")
    grp_tris = {k: kit.stats(c)["tris_total"] for k, c in GROUPS.items()}
    kit.log("各组三角形：%s" % json.dumps(grp_tris, ensure_ascii=False))
    args.no_render_user = getattr(args, "no_render", False)
    args.no_render = True
    if args.ronly == "1":                      # 只出图（分批出检查图用）：不存盘、不导出、不写统计
        ctx, ctx_objs, ctx_src = build_context()
        render_views(args, [v for v in VIEWS if args.views == "all" or v[0][:2] in args.views.split(",")])
        return
    gaps = measure_riser_gaps(treads)
    egg = measure_egg(treads, lands)
    export_web = not args.no_export
    PT.texture_pass(kit._objs(ROOT_COLL), TEXDIR)
    args.no_export = True                     # 先只存高精 .blend
    st = kit.finish(CODE, ROOT_COLL, args)
    args.no_export = not export_web
    st["group_tris_high"] = grp_tris
    st["x_high"] = dict(tris_total=st["tris_total"], tris_unique=st["tris_unique"],
                        objects=len(kit._objs(ROOT_COLL)))
    st["x_riser_gaps"] = gaps
    st["x_egg"] = egg
    st["x_vines"] = vines
    for o in [o for o in bpy.data.objects if o.type == "LIGHT" and o.get("x_bake_only")]:
        bpy.data.objects.remove(o, do_unlink=True)      # 补光和壁灯光只给出图 / 烘焙（已存进 .blend），网页 glb 不带
    if export_web:
        PAL.make_cards(TEXDIR)
        PAL.web_swap(NS)
        kit.tag_all(ROOT_COLL, module=CODE)
        sw = kit.stats(ROOT_COLL)
        for k in ("tris_total", "tris_unique", "n_materials"):
            if k in sw:
                st[k] = sw[k]
        st["group_tris"] = {k: kit.stats(c)["tris_total"] for k, c in GROUPS.items()}
        kit.log("网页版三角形 %d，各组 %s" % (st["tris_total"], json.dumps(st["group_tris"], ensure_ascii=False)))
        st["glb"] = kit.export_glb(os.path.join(args.out, CODE + ".glb"), ROOT_COLL, root=CODE)
        st["x_renamed_instances_desktop"] = rename_instance_nodes(os.path.join(args.out, CODE + ".glb"))
    # 检查图（加上下文墙板，只为出图；.blend 已存，不含上下文）
    renders = []
    if not args.no_render_user:
        ctx, ctx_objs, ctx_src = build_context()
        st["x_context"] = ctx_src
        if ctx_objs:
            lc = bpy.context.view_layer.layer_collection.children[CODE]
            lc.exclude = True                  # 核约定时不让射线打到本块自己的面层
            st["x_shell_check"] = shell_check(ctx_objs)
            lc.exclude = False
        views = [v for v in VIEWS if args.views == "all" or v[0][:2] in args.views.split(",")]
        _unused = [
            ("01_门厅看楼梯电梯", (0, 1.2, 1.6), (0, 12, 5.5), 24, "day", 0.6),
            ("02_二楼回廊俯看花柱", (4.5, 7.5, 6.6), (0, 12, 3), 22, "day", 0.6),
            ("03_屋顶玻璃亭", (-5.6, 7.0, 11.9), (0, 12, 9), 22, "day", 0.3),
            ("04_近景_压花踏步", (0.0, 9.9, 4.15), (-1.62, 10.9, 2.05), 30, "day", 0.6),
            ("05_近景_观光电梯", (6.75, 11.2, 1.6), (4.3, 12.1, 1.5), 24, "day", 0.6),
            ("06_夜景_花柱", (-2.8, 6.3, 1.6), (0, 12, 5.0), 20, "night", 1.8),
        ]
        renders = render_views(args, views)
    st["renders"] = renders
    # 手机版
    if not getattr(args, "no_export", False):
        kit.clear_preview()
        for c in list(bpy.data.collections):
            if c.name == "上下文_检查图用":
                for o in list(c.objects):
                    bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.collections.remove(c)
        PAL.mobile_swap(NS)
        mobile_version(ROOT_COLL)
        PT.mobile_textures(kit._objs(ROOT_COLL), TEXDIR)
        info = kit.export_glb(os.path.join(args.out, CODE + "-手机.glb"), ROOT_COLL, root=CODE)
        st["x_renamed_instances_mobile"] = rename_instance_nodes(os.path.join(args.out, CODE + "-手机.glb"))
        info = kit.glb_info(os.path.join(args.out, CODE + "-手机.glb"))
        sm = kit.stats(ROOT_COLL)
        st["mobile"] = dict(tris_total=sm["tris_total"], tris_unique=sm["tris_unique"], glb=info)
        st["x_mobile_groups"] = {k: kit.stats(c)["tris_total"] for k, c in GROUPS.items()}
        kit.log("手机版各组 %s" % json.dumps(st["x_mobile_groups"], ensure_ascii=False))
        kit.log("手机版三角形 %d（去重 %d），%.2f MB" % (sm["tris_total"], sm["tris_unique"], info["size_mb"]))
    p = os.path.join(args.out, CODE + ".stats.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1, default=str)
    zc = st["zone_check"]
    print("越界：", [o["name"] for o in zc.get("outside", [])][:30])
    print("悬空：", st["floating"][:30])
    print("替身：", st["placeholders"][:30])


VIEWS = [
    ("01_门厅看楼梯电梯", (0, 1.2, 1.6), (0, 12, 5.5), 24, "day", 0.6),
    ("02_二楼回廊俯看花柱", (4.5, 7.5, 6.6), (0, 12, 3), 22, "day", 0.6),
    ("03_屋顶玻璃亭", (-5.6, 7.0, 11.9), (0, 12, 9), 22, "day", 0.3),
    ("04_近景_压花踏步", (0.0, 9.9, 4.15), (-1.62, 10.9, 2.05), 30, "day", 0.6),
    ("05_近景_观光电梯", (6.75, 11.2, 1.6), (4.3, 12.1, 1.5), 24, "day", 0.6),
    ("06_夜景_花柱", (-2.8, 6.3, 1.6), (0, 12, 5.0), 20, "night", 1.8),
    ("07_近景_花柱", (1.9, 8.3, 3.2), (0.0, 12.0, 4.6), 26, "day", 0.6),
    ("08_近景_踏步挡条", (0.3, 9.25, 1.0), (-2.0, 10.7, 1.85), 26, "day", 0.6),
]
ROOT_COLL = None
OUTDIR = [os.path.join(ROOT, "blender", "out")]
main()
